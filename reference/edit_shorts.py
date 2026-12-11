#!/usr/bin/env python3
"""Inspect, narrate and render v9 Shorts in the production workspace."""

import argparse
import base64
import html
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from fractions import Fraction
from pathlib import Path
from shutil import which
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFont

from build_v9 import FPS, H, W, wav_dur, timeline


HERE = Path(__file__).resolve().parent
TTS_URL = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"
GAP = 0.08
TAIL = 0.25


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=1800)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip()[-1800:])
    return result.stdout, result.stderr.decode(errors="replace")


def probe(path):
    data, _ = command(
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path,
    )
    return json.loads(data)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def inspect(source, destination):
    duration = float(probe(source)["format"]["duration"])
    _, log = command(
        "ffmpeg", "-hide_banner", "-nostats", "-i", source, "-an",
        "-vf", "scale=320:-2,select='gt(scene,0.25)',showinfo", "-f", "null", "-",
    )
    cuts = [float(time) for time in re.findall(r"pts_time:(\d+(?:\.\d+)?)", log)]
    starts = [0.0, *[time for time in cuts if 0 < time < duration]]
    intervals = list(zip(starts, [*starts[1:], duration]))
    frame_times = {round(start + min(0.12, (end - start) / 2), 3) for start, end in intervals}
    stride = max(1.0, duration / 18)
    frame_times.update(round(stride * n, 3) for n in range(math.ceil(duration / stride)))
    times = sorted(frame_times)
    destination.mkdir(parents=True, exist_ok=True)
    for page, offset in enumerate(range(0, len(times), 24), start=1):
        group = times[offset:offset + 24]
        sheet = Image.new("RGB", (6 * 152, math.ceil(len(group) / 6) * 276), "#202020")
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.truetype(str(HERE / "fonts" / "Pretendard-Bold.otf"), 16)
        for index, time in enumerate(group):
            frame, _ = command(
                "ffmpeg", "-v", "error", "-ss", str(time), "-i", source,
                "-frames:v", "1", "-vf", "scale=144:240:force_original_aspect_ratio=decrease",
                "-c:v", "png", "-f", "image2pipe", "-",
            )
            if not frame:
                continue
            with Image.open(io.BytesIO(frame)) as image:
                x, y = (index % 6) * 152, (index // 6) * 276
                sheet.paste(image.convert("RGB"), (x + (152 - image.width) // 2, y + 4))
                draw.text((x + 13, y + 248), f"{time:.2f}s", font=font, fill="white")
        sheet.save(destination / f"frames-{page}.jpg", quality=88)
    write_json(destination / "scenes.json", {
        "duration": duration, "scenes": [{"start": start, "end": end} for start, end in intervals],
        "frame_times": times,
    })


def google_headers():
    headers = {"Content-Type": "application/json"}
    if token := os.environ.get("GOOGLE_TTS_ACCESS_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    elif key := os.environ.get("GOOGLE_TTS_API_KEY"):
        headers["x-goog-api-key"] = key
    else:
        try:
            import google.auth
            from google.auth.exceptions import DefaultCredentialsError, GoogleAuthError
            from google.auth.transport.requests import Request
        except ImportError as error:
            raise ValueError("Google TTS 인증이 설정되지 않았습니다.") from error
        try:
            credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            credentials.refresh(Request())
            credentials.apply(headers)
        except (DefaultCredentialsError, GoogleAuthError) as error:
            raise ValueError("Google TTS의 애플리케이션 기본 자격 증명을 사용할 수 없습니다.") from error
    if project := os.environ.get("GOOGLE_CLOUD_QUOTA_PROJECT"):
        headers["x-goog-user-project"] = project
    return headers


def synthesize(lines, voice, headers, output):
    ssml = "<speak>" + " ".join(
        (f'<mark name="line{index}"/>' if index else "") + html.escape(line)
        for index, line in enumerate(lines)
    ) + "</speak>"
    payload = {
        "input": {"ssml": ssml}, "voice": {"languageCode": "ko-KR", "name": voice},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000, "speakingRate": 1.02},
    }
    if len(lines) > 1:
        payload["enableTimePointing"] = ["SSML_MARK"]
    request = urllib.request.Request(TTS_URL, json.dumps(payload).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise ValueError(f"Google TTS 합성 실패 (HTTP {error.code}).") from error
    except urllib.error.URLError as error:
        raise ValueError(f"Google TTS 연결 실패 ({error.reason}).") from error

    output.write_bytes(base64.b64decode(result["audioContent"], validate=True))
    marks = {item["markName"]: float(item["timeSeconds"]) for item in result.get("timepoints", [])}
    switches = [marks.get(f"line{index}") for index in range(1, len(lines))]
    duration = wav_dur(str(output))
    if any(time is None for time in switches):
        raise ValueError("Google TTS가 모든 자막 전환 시각을 반환하지 않았습니다.")
    bounds = [0, *switches, duration]
    if not all(left < right for left, right in zip(bounds, bounds[1:])):
        raise ValueError("Google TTS 자막 전환 시각이 WAV 범위를 벗어났습니다.")
    return switches


def checked_script(path):
    script = json.loads(path.read_text(encoding="utf-8"))
    shots = script["shots"]
    if not shots:
        raise ValueError("컷이 하나 이상 필요합니다.")
    keys = set()
    for shot in shots:
        key = shot["key"]
        lines = shot["lines"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or key in keys:
            raise ValueError(f"중복되거나 잘못된 컷 이름: {key}")
        keys.add(key)
        if not isinstance(lines, list) or not lines or not all(
            isinstance(line, str) and line.strip() for line in lines
        ):
            raise ValueError(f"{key} 자막이 비어 있습니다.")
        video = shot["video"]
        for label, value, minimum, maximum in (
            ("start", video.get("start", 0), 0, 86400),
            ("speed", video.get("speed", 1), .1, 8),
            ("gap", shot.get("gap", GAP), 0, 5),
        ):
            if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
                raise ValueError(f"{key} {label} 범위는 {minimum}~{maximum}입니다.")
    return script


def verify(video, total):
    streams = probe(video)["streams"]
    picture = next((stream for stream in streams if stream["codec_type"] == "video"), {})
    audio = next((stream for stream in streams if stream["codec_type"] == "audio"), {})
    duration = float(picture.get("duration", 0))
    if (picture.get("width"), picture.get("height"), picture.get("codec_name")) != (W, H, "h264"):
        raise ValueError("출력 영상의 크기 또는 코덱이 v9 규격과 다릅니다.")
    if Fraction(picture["avg_frame_rate"]) != FPS or abs(total - duration) > 1 / FPS + 0.005:
        raise ValueError("출력 프레임레이트 또는 재생 길이가 컷 타임라인과 다릅니다.")
    if audio.get("codec_name") != "aac" or abs(float(audio.get("duration", 0)) - duration) > 0.1:
        raise ValueError("AAC 내레이션 트랙과 영상 길이를 확인해 주세요.")
    _, video_log = command(
        "ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vf",
        "scale=270:-2,blackdetect=d=0.15:pix_th=0.10,freezedetect=n=-50dB:d=0.5",
        "-an", "-f", "null", "-",
    )
    _, audio_log = command(
        "ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af",
        "silencedetect=noise=-45dB:duration=0.65,volumedetect", "-f", "null", "-",
    )
    peak = re.search(r"max_volume: (-?\d+(?:\.\d+)?) dB", audio_log)
    return {
        "width": W, "height": H, "fps": FPS, "duration": duration,
        "video_flags": re.findall(r"(?:black_start|freeze_start):[^\r\n]+", video_log),
        "audio_flags": re.findall(r"silence_start:[^\r\n]+", audio_log),
        "peak_dbfs": float(peak[1]) if peak else None,
    }


def render(asset, script_path, destination, voice, reuse_audio):
    script = checked_script(script_path)
    if destination.exists():
        raise ValueError(f"새 출력 폴더를 지정해 주세요. {destination}")
    headers = None if reuse_audio else google_headers()
    if reuse_audio:
        originals = {shot["key"]: shot for shot in checked_script(asset / "script.json")["shots"]}
        for shot in script["shots"]:
            original = originals.get(shot["key"], {})
            if any(shot.get(field) != original.get(field) for field in ("tts", "lines", "audio")):
                raise ValueError(f"{shot['key']} 대사나 음성이 바뀌었습니다. Google TTS 재합성이 필요합니다.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".edit-", dir=destination.parent) as workspace:
        workspace = Path(workspace)
        bundle = workspace / "result"
        wavs = bundle / "audio"
        wavs.mkdir(parents=True)
        staged_script = bundle / "script.json"
        audio_dir = asset if reuse_audio else bundle
        if headers is not None:
            script["voice"] = f"google-cloud:{voice}"
            for shot in script["shots"]:
                output = wavs / f"{shot['key']}.wav"
                shot["caption_switches"] = synthesize(shot["lines"], voice, headers, output)
                shot["tts"] = " ".join(shot["lines"])
                shot["audio"] = f"audio/{shot['key']}.wav"
                shot.pop("duration", None)
                shot.pop("caption_start", None)
        write_json(staged_script, script)
        shots, starts, total, problems = timeline(
            str(asset), SimpleNamespace(script=str(staged_script), audio_dir=str(audio_dir), tail=TAIL, gap=GAP),
        )
        if problems:
            raise ValueError("원본 구간이 부족합니다. 컷 시작·배속·간격을 조정해 주세요.\n" + "\n".join(problems))
        video = bundle / "shorts.mp4"
        subprocess.run(
            [sys.executable, str(HERE / "build_v9.py"), str(asset), "--script", str(staged_script),
             "--audio-dir", str(audio_dir), "--work-dir", str(workspace / "render"),
             "--out", str(video), "--continuous-video"],
            check=True, timeout=1800,
        )
        report = verify(video, total)
        report["cuts"] = [
            {"key": shot["key"], "start": starts[shot["key"]], "duration": shot["frame_dur"],
             "caption_switches": shot["caption_switches"]}
            for shot in shots
        ]
        write_json(bundle / "quality.json", report)
        if reuse_audio:
            wavs.rmdir()
        bundle.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="task", required=True)
    analyze = tasks.add_parser("analyze", help="make a source timeline and timestamped frame sheets")
    analyze.add_argument("source", type=Path)
    analyze.add_argument("--out", required=True, type=Path)
    edit = tasks.add_parser("render", help="synthesize planned lines, render and validate MP4")
    edit.add_argument("asset", type=Path)
    edit.add_argument("--script", required=True, type=Path)
    edit.add_argument("--out", required=True, type=Path)
    edit.add_argument("--voice", default="ko-KR-Neural2-A")
    edit.add_argument("--reuse-audio", action="store_true", help="keep existing WAVs with identical lines")
    args = parser.parse_args()
    if not all(which(name) for name in ("ffmpeg", "ffprobe")):
        parser.error("FFmpeg와 ffprobe를 설치해 주세요.")
    try:
        if args.task == "analyze":
            inspect(args.source.resolve(), args.out.resolve())
        else:
            render(args.asset.resolve(), args.script.resolve(), args.out.resolve(), args.voice, args.reuse_audio)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

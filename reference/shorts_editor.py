#!/usr/bin/env python3
"""억배 쇼츠 v9 로컬 편집기."""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from build_v9 import wav_dur

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
EXPORTS = HERE.parent / "out" / "edits"
RENDER_LOCK = threading.Lock()


def asset_folder(number):
    if not re.fullmatch(r"[0-9]+", number):
        raise ValueError("상품 번호가 올바르지 않습니다.")
    return ASSETS / number


def asset_file(folder, name):
    file = (folder / name).resolve()
    if not file.is_relative_to(ASSETS.resolve()) or not file.is_file():
        raise ValueError(f"소재 파일을 확인해 주세요. {name}")
    return file


def load_script(folder):
    script = json.loads(asset_file(folder, "script.json").read_text(encoding="utf-8"))
    shots = script.get("shots", [])
    if not shots or any(not isinstance(shot.get("video"), dict) for shot in shots):
        raise ValueError("v9 영상 대본이 있는 상품을 선택해 주세요.")
    return script


def load_project(number):
    folder = asset_folder(number)
    script = load_script(folder)
    return {
        "shots": [
            {
                "key": shot["key"], "lines": shot["lines"],
                "audioDuration": wav_dur(str(asset_file(folder, shot["audio"]))),
                "gap": shot.get("gap", 0.08),
                "switches": shot.get("caption_switches"),
                "start": shot["video"].get("start", 0),
                "speed": shot["video"].get("speed", 1),
                "crop": shot["video"].get("crop", 1),
                "anchor": shot["video"].get("anchor", "center"),
                "focus": shot["video"].get("focus", 0.5),
            }
            for shot in script["shots"]
        ],
    }


def number_field(value, label, minimum, maximum):
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{label} 값을 확인해 주세요 ({minimum}~{maximum}).")
    return value


def edited_script(folder, changes):
    script = load_script(folder)
    originals = {shot["key"]: shot for shot in script["shots"]}
    if not isinstance(changes, list) or not 1 <= len(changes) <= len(originals):
        raise ValueError("영상에 컷이 하나 이상 필요합니다.")
    original_order = list(originals)
    previous_keys = dict(zip(original_order[1:], original_order))
    shots = []
    for change in changes:
        shot = originals.pop(change["key"], None)
        if shot is None:
            raise ValueError("중복되거나 없는 컷입니다.")
        video = shot["video"]
        asset_file(folder, video["src"])
        audio_length = wav_dur(str(asset_file(folder, shot["audio"])))
        prefix = shot["key"]
        lines = change["lines"]
        if not isinstance(lines, list) or not lines or any(
            not isinstance(line, str) or not line.strip() or len(line) > 120 for line in lines
        ):
            raise ValueError(f"{prefix} 자막을 확인해 주세요.")
        anchor = change["anchor"]
        if anchor not in ("top", "center", "bottom"):
            raise ValueError(f"{prefix} 세로 위치를 확인해 주세요.")
        video.update(
            start=number_field(change["start"], f"{prefix} 시작점", 0, 36000),
            speed=number_field(change["speed"], f"{prefix} 배속", 0.1, 8),
            crop=number_field(change["crop"], f"{prefix} 크롭", 0.1, 1),
            focus=number_field(change["focus"], f"{prefix} 가로 위치", 0, 1),
            anchor=anchor,
        )
        shot["lines"] = lines
        shot["gap"] = number_field(change["gap"], f"{prefix} 컷 간격", 0, 60)
        switches = change["switches"]
        if switches is None:
            shot.pop("caption_switches", None)
        else:
            if not isinstance(switches, list) or len(switches) != len(lines) - 1:
                raise ValueError(f"{prefix} 자막 전환점은 자막 줄 수보다 1개 적어야 합니다.")
            bounds = [0, *(number_field(t, f"{prefix} 자막 전환", 0, audio_length) for t in switches), audio_length]
            if any(left >= right for left, right in zip(bounds, bounds[1:])):
                raise ValueError(f"{prefix} 자막 전환점을 WAV 길이 안에서 오름차순으로 입력해 주세요.")
            shot["caption_switches"] = switches
        if not shots or shots[-1]["key"] != previous_keys.get(prefix):
            shot.pop("caption_start", None)
        shots.append(shot)
    script["shots"] = shots
    return script


def export(number, changes):
    folder = asset_folder(number)
    script = edited_script(folder, changes)
    if not RENDER_LOCK.acquire(blocking=False):
        raise RuntimeError("다른 영상이 렌더링 중입니다. 완료 후 다시 시도해 주세요.")
    key = f"{number}-{uuid4().hex[:12]}"
    target = EXPORTS / key
    try:
        EXPORTS.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".render-", dir=EXPORTS) as temp:
            temp = Path(temp)
            result_dir = temp / "result"
            result_dir.mkdir()
            script_path = result_dir / "script.json"
            script_path.write_text(
                json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            output = result_dir / "video.mp4"
            args = [
                sys.executable, str(HERE / "build_v9.py"), str(folder),
                "--script", str(script_path), "--work-dir", str(temp / "work"),
                "--out", str(output),
            ]
            result = subprocess.run(args, capture_output=True, text=True, timeout=1800)
            if result.returncode:
                detail = (result.stderr or result.stdout).strip()
                raise RuntimeError(f"렌더링에 실패했습니다. 시작점과 원본 영상 길이를 확인해 주세요.\n{detail[-1600:]}")
            result_dir.rename(target)
    finally:
        RENDER_LOCK.release()
    return {"video": f"/export/{key}/video.mp4", "script": f"/export/{key}/script.json"}


class EditorHandler(BaseHTTPRequestHandler):
    def allowed_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def json_response(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def stream(self, file, content_type, filename=None):
        size = file.stat().st_size
        start, end, status = 0, size - 1, 200
        if requested := self.headers.get("Range"):
            match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", requested)
            if match:
                first, last = match.groups()
                if first:
                    start, end = int(first), min(end, int(last)) if last else end
                elif last:
                    start = max(0, size - int(last))
                else:
                    start = size
            if not match or start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        with file.open("rb") as handle:
            handle.seek(start)
            while start <= end:
                chunk = handle.read(min(1 << 16, end - start + 1))
                if not chunk:
                    break
                self.wfile.write(chunk)
                start += len(chunk)

    def do_GET(self):
        if not self.allowed_host():
            self.send_error(403)
            return
        path = unquote(urlsplit(self.path).path)
        try:
            if path == "/":
                self.stream(HERE / "shorts_editor.html", "text/html; charset=utf-8")
            elif path == "/api/projects":
                projects = []
                for folder in ASSETS.iterdir():
                    if not folder.name.isascii() or not folder.name.isdecimal() or not (folder / "script.json").is_file():
                        continue
                    try:
                        load_script(folder)
                    except ValueError:
                        continue
                    projects.append(folder.name)
                self.json_response({"projects": sorted(projects, key=int, reverse=True)})
            elif match := re.fullmatch(r"/api/projects/([0-9]+)", path):
                self.json_response(load_project(match[1]))
            elif match := re.fullmatch(r"/media/([0-9]+)/([^/]+)", path):
                folder = asset_folder(match[1])
                shot = next((s for s in load_script(folder)["shots"] if s["key"] == match[2]), None)
                if shot is None:
                    raise ValueError("선택한 컷을 찾을 수 없습니다.")
                self.stream(asset_file(folder, shot["video"]["src"]), "video/mp4")
            elif match := re.fullmatch(r"/export/([0-9]+-[0-9a-f]{12})/(video\.mp4|script\.json)", path):
                file = EXPORTS / match[1] / match[2]
                if not file.is_file():
                    self.send_error(404)
                elif match[2] == "video.mp4":
                    self.stream(file, "video/mp4")
                else:
                    self.stream(file, "application/json", f"{match[1]}-script.json")
            else:
                self.send_error(404)
        except (ValueError, OSError) as error:
            if not isinstance(error, (BrokenPipeError, ConnectionResetError)):
                self.json_response({"error": str(error)}, 400)

    def do_POST(self):
        if not self.allowed_host() or self.headers.get("Origin") != f"http://{self.headers['Host']}":
            self.send_error(403)
            return
        match = re.fullmatch(r"/api/projects/([0-9]+)/export", self.path)
        if not match:
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 65536:
                raise ValueError("편집 요청 형식이 올바르지 않습니다.")
            changes = json.loads(self.rfile.read(size))
            self.json_response(export(match[1], changes))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            self.json_response({"error": str(error)}, 400)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            self.json_response({"error": str(error)}, 500)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not all(shutil.which(name) for name in ("ffmpeg", "ffprobe")):
        parser.error("FFmpeg와 ffprobe를 설치해 주세요.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), EditorHandler) as server:
        print(f"쇼츠 편집기  http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

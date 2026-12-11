#!/usr/bin/env python3
"""build_v9.py — 억배 쇼츠 v9 빌더

컷별 호흡 간격은 script.json의 "gap"을 사용한다. 없으면 --gap 기본값을 사용한다.

단계별 실행(렌더가 길어 타임아웃에 걸릴 때):
  python3 reference/build_v9.py assets/1242 --stage frames --f0 0 --f1 320
  python3 reference/build_v9.py assets/1242 --stage audio
  python3 reference/build_v9.py assets/1242 --stage encode --out out/1242.mp4
  python3 reference/build_v9.py assets/1242 --out out/1242.mp4
"""
import argparse, glob, json, os, re, shutil, subprocess, wave
from bisect import bisect_right
from itertools import accumulate
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_XB = os.path.join(HERE, "fonts", "Pretendard-ExtraBold.otf")
FONT_B = os.path.join(HERE, "fonts", "Pretendard-Bold.otf")
W, H = 1080, 1920
FPS = 30
FF = "ffmpeg"
FADE = 1
WHITE = (255, 255, 255)

BAND_TOP, BAND_BOT = 1350, 1470
BAND_TEXT_CY = 1400
BAND_ALPHA = 225
BAND_FONT = 64
BAND_MIN_FONT = 48
BAND_SAFE_L, BAND_SAFE_R = 90, 930


def font(size, xb=False):
    return ImageFont.truetype(FONT_XB if xb else FONT_B, size)


def fit_size(lines, max_w, start, floor, xb=False):
    size = start
    while size >= floor:
        f = font(size, xb)
        if max(f.getlength(l) for l in lines) <= max_w:
            return size
        size -= 1
    return floor


def speech_bounds(path, duration):
    result = subprocess.run(
        [FF, "-hide_banner", "-nostats", "-i", path,
         "-af", "silencedetect=noise=-35dB:duration=0.04", "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    )
    silence = [
        (float(start), float(end))
        for start, end in re.findall(
            r"silence_start: (\S+).*?silence_end: (\S+)", result.stderr, re.DOTALL
        )
    ]
    speech_start = silence[0][1] if silence and silence[0][0] <= 0.001 else 0.0
    speech_end = silence[-1][0] if silence and silence[-1][1] >= duration - 0.001 else duration
    if speech_start >= speech_end:
        raise ValueError(f"No speech detected in {path}")
    return speech_start, speech_end


def caption_switches(shot, audio_path, audio_duration):
    lines = shot["lines"]
    switches = shot.get("caption_switches")
    if switches is not None:
        # Seconds from the start of the same WAV used in the audio mix.
        boundaries = [0.0, *switches, audio_duration]
        if len(switches) != len(lines) - 1 or not all(
            start < end for start, end in zip(boundaries, boundaries[1:])
        ):
            raise ValueError(f"{shot['key']}: invalid caption_switches for {audio_path}")
        return switches
    if len(lines) == 1:
        return []

    speech_start, speech_end = speech_bounds(audio_path, audio_duration)
    weights = [max(1, sum(char.isalnum() for char in line)) for line in lines]
    seconds_per_weight = (speech_end - speech_start) / sum(weights)
    return [
        speech_start + seconds_per_weight * count
        for count in accumulate(weights[:-1])
    ]


def draw_band(img, line, size=BAND_FONT):
    d = ImageDraw.Draw(img, "RGBA")
    has_profile = bool(re.search(r"프로필\s*\d+번", line))
    max_text_w = (BAND_SAFE_R - BAND_SAFE_L) - 72
    size = fit_size([line], max_text_w, size, BAND_MIN_FONT, xb=has_profile)
    f = font(size, xb=has_profile)
    line_h = int(size * 1.18)
    tw = f.getlength(line)
    pad_x, pad_y = 36, 18
    box_w = tw + pad_x * 2
    box_h = line_h + pad_y * 2
    bx0 = (W - box_w) / 2
    if bx0 + box_w > BAND_SAFE_R:
        bx0 = BAND_SAFE_R - box_w
    by0 = BAND_TEXT_CY - box_h / 2
    bg = (255, 224, 0, 240) if has_profile else (255, 255, 255, BAND_ALPHA)
    d.rounded_rectangle([bx0, by0, bx0 + box_w, by0 + box_h], radius=18, fill=bg)
    tx = bx0 + pad_x
    ty = by0 + pad_y - size * 0.08
    if has_profile:
        m = re.search(r"(프로필\s*\d+번)", line)
        pre, mid, post = line[:m.start()], m.group(1), line[m.end():]
        cx = tx
        for part, col in ((pre, (17, 17, 17, 255)), (mid, (215, 35, 20, 255)), (post, (17, 17, 17, 255))):
            if part:
                d.text((cx, ty), part, font=f, fill=col)
                cx += f.getlength(part)
    else:
        d.text((tx, ty), line, font=f, fill=(17, 17, 17, 255))
    wf = font(26, xb=False)
    wm = "@eokbae_item"
    wx = (W - wf.getlength(wm)) / 2
    d.text((wx, by0 + box_h + 10), wm, font=wf, fill=(255, 255, 255, 175))
    ad_f = font(28, xb=False)
    ad_txt = "[광고]"
    ad_x = W - 48 - ad_f.getlength(ad_txt)
    ad_y = 115
    d.text((ad_x + 1, ad_y + 1), ad_txt, font=ad_f, fill=(0, 0, 0, 85))
    d.text((ad_x, ad_y), ad_txt, font=ad_f, fill=(255, 255, 255, 145))


def clip_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def prep_video_frames(shot, dur, work):
    out = os.path.join(work, f"{shot['key']}_f")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    v = shot["video"]
    crop = float(v.get("crop", 1.0))
    anchor = v.get("anchor", "center")
    focus = float(v.get("focus", 0.5))
    speed = float(v.get("speed", 1.0))
    z0, z1 = v.get("zoom", [1.0, 1.05])
    ch = f"ih*{crop:.4f}"
    cw = f"({ch})*9/16"
    cy = "0" if anchor == "top" else (f"ih-{ch}" if anchor == "bottom" else f"(ih-{ch})/2")
    cx = f"(iw-{cw})*{focus:.4f}"
    vf = (f"setpts=PTS/{speed:.4f},fps={FPS},"
          f"crop={cw}:{ch}:{cx}:{cy},scale={W}:{H}:flags=lanczos,"
          f"unsharp=5:5:0.6:5:5:0.0,"
          f"zoompan=z='{z0}+{z1 - z0:.3f}*on/({FPS}*{dur:.3f})'"
          f":x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2':d=1:s={W}x{H}:fps={FPS},setsar=1")
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(v.get("start", 0)), "-t", f"{dur * speed:.3f}",
                    "-i", shot["video_src"], "-an", "-vf", vf,
                    os.path.join(out, "%05d.png")], check=True)
    return sorted(glob.glob(os.path.join(out, "*.png")))


def timeline(asset_dir, args):
    script_path = args.script or os.path.join(asset_dir, "script.json")
    with open(script_path, encoding="utf-8") as script_file:
        script = json.load(script_file)
    shots, problems = [], []
    audio_dir = getattr(args, "audio_dir", None) or asset_dir
    for sh in script["shots"]:
        audio = os.path.normpath(os.path.join(audio_dir, sh["audio"]))
        audio_duration = wav_dur(audio)
        d = sh.get("duration") or audio_duration
        v = dict(sh["video"])
        s = dict(key=sh["key"], lines=sh["lines"], band_size=sh.get("band_size", BAND_FONT),
                 audio=audio, caption_switches=caption_switches(sh, audio, audio_duration),
                 video=v, wave=d, gap=float(sh.get("gap", args.gap)),
                 caption_start=float(sh.get("caption_start", 0.0)),
                 dur=d + float(sh.get("gap", args.gap)),
                 video_src=os.path.normpath(os.path.join(asset_dir, v["src"])),
                 fixed_dur_wave=d)
        shots.append(s)
    # 마지막 컷은 뒤 무음 tail을 자기 프레임 길이에 포함시켜 마지막까지 화면이 움직이게
    shots[-1]["frame_dur"] = shots[-1]["dur"] + args.tail
    for s in shots[:-1]:
        s["frame_dur"] = s["dur"]
    for s in shots:
        need = s["frame_dur"] * float(s["video"].get("speed", 1.0))
        have = clip_duration(s["video_src"])
        if have is not None and have < float(s["video"].get("start", 0)) + need - 0.02:
            problems.append(f"{s['key']}: needed {need:.2f}s @{s['video'].get('start')}, have {have:.2f}")
    starts, t = {}, 0.0
    for s in shots:
        starts[s["key"]] = t
        t += s["dur"]
    total = t + args.tail
    return shots, starts, total, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("asset_dir")
    ap.add_argument("--out", default=None)
    ap.add_argument("--script", help="read an edited script while keeping the asset directory")
    ap.add_argument("--work-dir", help="directory for intermediate render files")
    ap.add_argument("--audio-dir", help="base directory for narration paths in the script")
    ap.add_argument("--stage", default="all",
                    choices=["all", "prep", "frames", "audio", "encode"])
    ap.add_argument("--f0", type=int, default=0)
    ap.add_argument("--f1", type=int, default=-1)
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--gap", type=float, default=0.08)
    ap.add_argument("--tail", type=float, default=0.25)
    ap.add_argument("--bgm-gain", type=float, default=0.22)
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--continuous-video", action="store_true",
                    help="play source frames at the specified speed through each cut")
    a = ap.parse_args()

    asset_dir = os.path.abspath(a.asset_dir)
    out_path = os.path.abspath(a.out) if a.out else os.path.join(
        "/workspace/downloads", "xhs_long_clip_preview_v7.mp4")
    work = a.work_dir or os.path.join("/workspace/downloads", "_build", os.path.basename(asset_dir))
    os.makedirs(work, exist_ok=True)
    fdir = os.path.join(work, "frames")

    shots, starts, total, problems = timeline(asset_dir, a)
    nframes = int(round(total * FPS))
    print(f"total {total:.3f}s  frames {nframes}")
    for s in shots:
        switches = ", ".join(f"{offset:.3f}" for offset in s["caption_switches"])
        print(f"  {s['key']} start {starts[s['key']]:6.2f} wave {s['wave']:.3f} gap {s['gap']:.2f} "
              f"band {s['band_size']} frames {s['frame_dur']:.3f} "
              f"caption switches (WAV seconds) [{switches}]")
    if problems:
        print("WARN", problems)

    if a.stage in ("all", "prep", "frames"):
        missing_sources = sorted({s["video_src"] for s in shots if not os.path.isfile(s["video_src"])})
        if missing_sources:
            ap.error("Missing source video: " + ", ".join(missing_sources))
        for s in shots:
            s["frames"] = prep_video_frames(s, s["frame_dur"], work)
            if not s["frames"]:
                ap.error(f"{s['key']}: no source frames at {s['video'].get('start', 0)}s")
            print(f"  prep {s['key']}: {len(s['frames'])} frames")

    if a.stage in ("all", "frames"):
        os.makedirs(fdir, exist_ok=True)
        order = [s["key"] for s in shots]
        bykey = {s["key"]: s for s in shots}
        f_end = nframes if a.f1 < 0 else min(a.f1, nframes)

        def frame_of(sh, prog):
            fr = sh["frames"]
            return Image.open(fr[min(len(fr) - 1, int(prog * (len(fr) - 1)))]).convert("RGB")

        for f in range(a.f0, f_end):
            now = f / FPS
            idx = max(i for i, k in enumerate(order) if starts[k] <= now + 1e-6)
            sh = bykey[order[idx]]
            elapsed = now - starts[sh["key"]]
            if a.continuous_video:
                frames = sh["frames"]
                frame_index = min(len(frames) - 1, max(0, round(elapsed * FPS)))
                with Image.open(frames[frame_index]) as source_frame:
                    frame = source_frame.convert("RGB")
            else:
                prog = min(1.0, max(0.0, elapsed / max(1e-6, sh["wave"])))
                frame = frame_of(sh, prog)
            if idx + 1 < len(order):
                nxt = order[idx + 1]
                fs = starts[nxt] - FADE / FPS
                if now >= fs:
                    bl = min(1.0, max(0.0, (now - fs) * FPS / FADE))
                    frame = Image.blend(frame, frame_of(bykey[nxt], 0.0), bl)
            caption = sh
            line_index = bisect_right(sh["caption_switches"], elapsed)
            # Keep the previous line visible if its speech carries across the cut.
            if idx > 0 and elapsed < sh["caption_start"]:
                caption = bykey[order[idx - 1]]
                line_index = -1
            draw_band(frame, caption["lines"][line_index], caption["band_size"])
            frame.save(os.path.join(fdir, f"{f:05d}.png"), compress_level=1)
            if f % 60 == 0:
                print(f"  frame {f}/{f_end}", flush=True)
        if a.stage == "frames":
            print("frames done", a.f0, f_end, "of", nframes)
            return

    if a.stage in ("all", "audio"):
        ain, afilt = [], []
        for i, s in enumerate(shots):
            ain += ["-i", s["audio"]]
            ms = int(starts[s["key"]] * 1000)
            afilt.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
        bgm = os.path.join(asset_dir, "bgm.wav")
        nvin = len(shots)
        if os.path.exists(bgm):
            ain += ["-i", bgm]
            afilt.append(f"[{nvin}:a]volume={a.bgm_gain},aloop=loop=-1:size=2e9,"
                         f"atrim=0:{total:.2f},afade=t=in:st=0:d=0.6,"
                         f"afade=t=out:st={total - 0.8:.2f}:d=0.8[bg]")
            mixin = "".join(f"[a{i}]" for i in range(nvin)) + "[bg]"
        else:
            mixin = "".join(f"[a{i}]" for i in range(nvin))
        ninputs = nvin + (1 if os.path.exists(bgm) else 0)
        fade = 0.25 if a.tail > 0.1 else 0.06
        afilt.append(f"{mixin}amix=inputs={ninputs}:normalize=0,"
                     f"loudnorm=I=-15:TP=-1.5:LRA=11,"
                     f"afade=t=out:st={total - fade:.2f}:d={fade},"
                     f"apad=whole_dur={total:.3f},atrim=0:{total:.3f}[aout]")
        mixwav = os.path.join(work, "mix.wav")
        subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *ain,
                        "-filter_complex", ";".join(afilt), "-map", "[aout]",
                        "-ar", "48000", mixwav], check=True)
        # 나레이션만(간격 실측용)
        nfilt = []
        ain2 = []
        for i, s in enumerate(shots):
            ain2 += ["-i", s["audio"]]
            ms = int(starts[s["key"]] * 1000)
            nfilt.append(f"[{i}:a]adelay={ms}|{ms}[n{i}]")
        nfilt.append("".join(f"[n{i}]" for i in range(nvin)) +
                     f"amix=inputs={nvin}:normalize=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[nout]")
        subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *ain2,
                        "-filter_complex", ";".join(nfilt), "-map", "[nout]",
                        "-ar", "48000", os.path.join(work, "narration.wav")], check=True)
        print("audio ok", mixwav)

    if a.stage in ("all", "encode"):
        mixwav = os.path.join(work, "mix.wav")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                        "-framerate", str(FPS), "-i", os.path.join(fdir, "%05d.png"),
                        "-i", mixwav,
                        "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
                        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
                        "-c:a", "aac", "-b:a", "160k",
                        "-movflags", "+faststart", out_path], check=True)
        print("wrote", out_path, f"{total:.2f}s")


if __name__ == "__main__":
    main()

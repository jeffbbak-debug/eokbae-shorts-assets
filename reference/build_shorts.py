#!/usr/bin/env python3
"""build_shorts.py — 억배 쇼츠 빌더 (실물 이미지 컷 + 실사용 영상 클립 컷 혼합)

reference/build.py(드레텍)의 화면 구성을 그대로 유지하면서, 컷마다 둘 중 하나를 쓴다.
  - 이미지 컷 : assets/{번호}/{img}            PIL 베이스 + Ken Burns (기존 방식)
  - 영상 컷   : assets/{번호}/clips/{key}.mp4  FFmpeg로 프레임 추출 + 약한 줌

사용:
  python3 reference/build_shorts.py assets/1230 out/1230.mp4
  python3 reference/build_shorts.py assets/1230 out/1230.mp4 --strict   # 클립 길이 부족 시 중단
  python3 reference/build_shorts.py assets/1230 out/1230.mp4 --crf 18 --keep-work

script.json 확장 스키마 (기존 상품은 손대지 않아도 그대로 동작한다):
  이미지 컷:
    {"key": "s2", "img": "01.jpg", "audio": "audio/s2.wav", "duration": 4.334}
    + 선택: "fg", "top", "ftop", "fbot", "mode", "zoom", "pan" 으로 §5 값 덮어쓰기
  영상 컷:
    {"key": "s1",
     "video": {"src": "clips/s1.mp4",   # assets/{번호} 기준 상대경로 (또는 절대경로)
               "start": 16.9,           # 원본에서 잘라 쓸 시작 초 (전처리 때 자른 클립이면 0)
               "crop": 0.90,            # 남길 비율. 0.90 = 111% 확대 크롭 (기본 1.0)
               "anchor": "top",         # top | center | bottom — 세로 크롭 기준 (기본 center)
               "focus": 0.5,            # 가로 크롭 기준 0~1 (기본 0.5)
               "zoom": [1.00, 1.06]},   # 컷 안에서의 줌 변화 (기본 [1.00, 1.06])
     "lines": [...], "emph": [...], "audio": "audio/s1.wav", "duration": 3.649}

  video가 있으면 같은 컷의 img는 무시된다. 자막·강조어·음성·길이는 이미지 컷과 똑같이
  script.json 값을 쓰고, 음성은 절대 다시 만들지 않는다(§7).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib_common                                        # noqa: E402
from lib_common import W, H, draw_caption, _cover        # noqa: E402

# 폰트는 이 파일 옆 fonts/ 를 먼저 본다(어디서 실행해도 동작).
for _attr, _name in (("FONT_XB", "Pretendard-ExtraBold.otf"),
                     ("FONT_B", "Pretendard-Bold.otf")):
    _p = os.path.join(HERE, "fonts", _name)
    if os.path.exists(_p):
        setattr(lib_common, _attr, _p)

FF = os.environ.get("FFMPEG", "ffmpeg")
FPS = 30
S = 1.10                     # 슈퍼샘플 배율 (확대 화질 유지)
CW, CH = int(W * S), int(H * S)
FADE = 4                     # 컷 전환 크로스페이드 프레임
GAP = 0.30                   # 컷 사이 여백
TAIL = 0.55

# 이미지 컷 기본값 (§5 값 그대로, script.json에서 덮어쓸 수 있다)
IMG_DEFAULTS = dict(fg_portrait=1000, fg_landscape=1080, top=200,
                    ftop=170, fbot=300)


# --------------------------------------------------------------- still bases
def grad_mask(size, ftop, fbot):
    w, h = size
    a = np.full((h, w), 255, dtype=np.float32)
    if ftop > 0:
        a[:ftop, :] *= np.linspace(0, 1, ftop)[:, None]
    if fbot > 0:
        a[h - fbot:, :] *= np.linspace(1, 0, fbot)[:, None]
    return Image.fromarray(a.astype(np.uint8), "L")


def build_base(shot):
    src = Image.open(shot["src"]).convert("RGB")
    fgw = int(shot["fg"] * S)
    if shot.get("mode") == "white":
        # 마지막 컷: 사진 모서리 색으로 캔버스를 채운다(블러 띠 없이 깔끔한 엔드카드)
        bg = Image.new("RGB", (CW, CH), src.getpixel((3, 3)))
    else:
        bg = _cover(src, CW, CH).resize((CW, CH), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(34 * S))
        bg = ImageEnhance.Brightness(bg).enhance(0.74)
    fg = src.resize((fgw, int(round(src.height * fgw / src.width))), Image.LANCZOS)
    fg = fg.filter(ImageFilter.UnsharpMask(radius=1.6, percent=45, threshold=3))
    m = grad_mask(fg.size, int(shot["ftop"] * S), int(shot["fbot"] * S))
    bg.paste(fg, (int((CW - fg.width) / 2), int(shot["top"] * S)), m)
    return bg


def kenburns(base, t, zm, pan):
    bw, bh = base.size
    z = zm[0] + (zm[1] - zm[0]) * t
    win_w, win_h = 9 / 16 * bh / z, bh / z
    cx = bw / 2 + pan[0] * (bw - win_w) / 2
    cy = bh / 2 + pan[1] * (bh - win_h) / 2
    x0 = min(max(cx - win_w / 2, 0), bw - win_w)
    y0 = min(max(cy - win_h / 2, 0), bh - win_h)
    return base.crop((int(x0), int(y0), int(x0 + win_w), int(y0 + win_h))).resize((W, H), Image.LANCZOS)


# --------------------------------------------------------------- video shots
def clip_duration(path):
    out = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-i", path,
                          "-f", "null", "-"], capture_output=True, text=True)
    # ffprobe가 없을 수 있어 stderr 대신 ffprobe를 우선 사용한다.
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def prep_video_frames(shot, dur, work):
    """MP4 클립 -> 1080x1920 PNG 프레임 시퀀스 (오디오 없음).

    원본이 9:16이 아니어도 되고, crop/anchor로 불필요한 가장자리(중국어 자막·워터마크)를
    잘라낸 뒤 확대한다. 클립에 소리가 있어도 -an으로 버린다.
    """
    out = os.path.join(work, f"{shot['key']}_f")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    v = shot["video"]
    crop = float(v.get("crop", 1.0))
    anchor = v.get("anchor", "center")
    focus = float(v.get("focus", 0.5))
    z0, z1 = v.get("zoom", [1.00, 1.06])
    ch = f"ih*{crop:.4f}"
    cw = f"({ch})*9/16"
    if anchor == "top":
        cy = "0"
    elif anchor == "bottom":
        cy = f"ih-{ch}"
    else:
        cy = f"(ih-{ch})/2"
    cx = f"(iw-{cw})*{focus:.4f}"
    vf = (
        f"fps={FPS},"
        f"crop={cw}:{ch}:{cx}:{cy},"
        f"scale={W}:{H}:flags=lanczos,"
        f"zoompan=z='{z0}+{z1 - z0:.3f}*on/({FPS}*{dur:.3f})'"
        f":x='iw/2-(iw/zoom)/2':y='ih/2-(ih/zoom)/2':d=1"
        f":s={W}x{H}:fps={FPS},setsar=1"
    )
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(v.get("start", 0)), "-t", f"{dur:.3f}",
                    "-i", shot["video_src"], "-an", "-vf", vf,
                    os.path.join(out, "%05d.png")], check=True)
    return sorted(glob.glob(os.path.join(out, "*.png")))


# --------------------------------------------------------------- audio
def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


# --------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("asset_dir")
    ap.add_argument("out")
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--gap", type=float, default=GAP)
    ap.add_argument("--tail", type=float, default=TAIL)
    ap.add_argument("--strict", action="store_true",
                    help="영상 클립이 컷 길이보다 짧으면 중단한다(기본은 마지막 프레임 유지)")
    ap.add_argument("--keep-work", action="store_true", help="중간 frames/를 남긴다")
    a = ap.parse_args()

    asset_dir = os.path.abspath(a.asset_dir)
    out_path = os.path.abspath(a.out)
    work = os.path.join(os.path.dirname(out_path), "_build", os.path.basename(asset_dir))
    os.makedirs(work, exist_ok=True)
    script = json.load(open(os.path.join(asset_dir, "script.json"), encoding="utf-8"))

    shots, problems = [], []
    for i, sh in enumerate(script["shots"]):
        d = sh.get("duration") or wav_dur(os.path.join(asset_dir, sh["audio"]))
        s = dict(key=sh["key"], lines=sh["lines"], emph=sh.get("emph", []),
                 audio=os.path.normpath(os.path.join(asset_dir, sh["audio"])),
                 dur=d + a.gap)
        if sh.get("video"):
            v = dict(sh["video"])
            s["video"] = v
            s["video_src"] = os.path.normpath(os.path.join(asset_dir, v["src"]))
            have = clip_duration(s["video_src"])
            need = s["dur"] - float(v.get("start", 0))
            if have is not None and have + 0.02 < need:
                msg = (f"[{sh['key']}] 클립이 {need:.2f}초 필요한데 {have:.2f}초뿐 "
                       f"({s['video_src']})")
                problems.append(msg)
                print("WARN", msg)
        else:
            s["src"] = os.path.normpath(os.path.join(asset_dir, sh.get("img", f"0{i + 1}.jpg")))
            im = Image.open(s["src"])
            portrait = im.height >= im.width
            s["fg"] = sh.get("fg", IMG_DEFAULTS["fg_portrait"] if portrait
                             else IMG_DEFAULTS["fg_landscape"])
            s["top"] = sh.get("top", IMG_DEFAULTS["top"])
            s["ftop"] = sh.get("ftop", IMG_DEFAULTS["ftop"])
            s["fbot"] = sh.get("fbot", IMG_DEFAULTS["fbot"])
            s["zoom"] = sh.get("zoom", (1.00, 1.10) if i % 2 == 0 else (1.10, 1.00))
            s["pan"] = sh.get("pan", (0.0, 0.03) if i % 2 == 0 else (0.03, 0.0))
            if sh.get("mode"):
                s["mode"] = sh["mode"]
            if i == len(script["shots"]) - 1:
                s.setdefault("mode", "white")
                s["top"] = sh.get("top", 240)
                s["ftop"] = sh.get("ftop", 0)
                s["fbot"] = sh.get("fbot", 0)
                s["pan"] = sh.get("pan", (0.0, 0.0))
        shots.append(s)

    if problems and a.strict:
        sys.exit("클립 길이가 부족해 중단했습니다(--strict). 위 WARN을 확인하세요.")

    # ---- timing
    starts, t = {}, 0.0
    for s in shots:
        starts[s["key"]] = t
        t += s["dur"]
    total = t - a.gap + a.tail

    # ---- 컷 소스 준비
    for s in shots:
        if s.get("video"):
            print(f"{s['key']}: video {os.path.basename(s['video_src'])} "
                  f"crop={s['video'].get('crop', 1.0)} anchor={s['video'].get('anchor', 'center')}")
            s["frames"] = prep_video_frames(s, s["dur"], work)
        else:
            s["base"] = build_base(s)

    def frame_of(sh, prog):
        if sh.get("video"):
            fr = sh["frames"]
            return Image.open(fr[min(len(fr) - 1, int(prog * (len(fr) - 1)))]).convert("RGB")
        return kenburns(sh["base"], prog, sh["zoom"], sh["pan"])

    nframes = int(round(total * FPS))
    fdir = os.path.join(work, "frames")
    if os.path.isdir(fdir):
        shutil.rmtree(fdir)
    os.makedirs(fdir)
    order = [s["key"] for s in shots]
    bykey = {s["key"]: s for s in shots}

    for f in range(nframes):
        now = f / FPS
        idx = max(i for i, k in enumerate(order) if starts[k] <= now + 1e-6)
        sh = bykey[order[idx]]
        prog = min(1.0, max(0.0, (now - starts[sh["key"]]) / (sh["dur"] - a.gap)))
        frame = frame_of(sh, prog)
        if idx + 1 < len(order):
            nxt = order[idx + 1]
            fade_start = starts[nxt] - FADE / FPS
            if now >= fade_start:
                bl = min(1.0, max(0.0, (now - fade_start) * FPS / FADE))
                frame = Image.blend(frame, frame_of(bykey[nxt], 0.0), bl)
        draw_caption(frame, sh["lines"], sh["emph"])
        frame.save(os.path.join(fdir, f"{f:05d}.png"), compress_level=1)

    # ---- audio mix (컷별 wav를 시작 시각에 배치)
    ain, afilt = [], []
    for i, s in enumerate(shots):
        ain += ["-i", s["audio"]]
        ms = int(starts[s["key"]] * 1000)
        afilt.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(shots)))
    afilt.append(f"{mix}amix=inputs={len(shots)}:normalize=0,"
                 f"apad=pad_dur=0.8,loudnorm=I=-15:TP=-1.5:LRA=11,"
                 f"afade=t=out:st={total - 0.25:.2f}:d=0.25,"
                 f"atrim=0:{total:.2f}[aout]")
    mixwav = os.path.join(work, "mix.wav")
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *ain,
                    "-filter_complex", ";".join(afilt), "-map", "[aout]",
                    "-ar", "48000", mixwav], check=True)

    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", os.path.join(fdir, "%05d.png"),
                    "-i", mixwav,
                    "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
                    "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
                    "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", out_path], check=True)
    if not a.keep_work:
        shutil.rmtree(fdir, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)
    print("wrote", out_path, f"{total:.2f}s")


if __name__ == "__main__":
    main()

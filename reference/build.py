"""Build the Dretec O-257 YouTube Shorts video (1080x1920, ~23s, Korean TTS, big captions)."""
import sys, os, json, subprocess, wave
sys.path.insert(0, "work/shorts_dretec")
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont
from lib_common import W, H, draw_caption, load_font, _cover

FF = "/usr/local/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2"
FPS = 30
S = 1.10                     # supersample factor for the zoom room
CW, CH = int(W * S), int(H * S)
FADE = 4                     # frames of crossfade between shots
GAP = 0.30                   # pause after each spoken line
TAIL = 0.55

SHOTS = [
    dict(key="s1", src="work/shorts_dretec/img/dretec_O-257.jpg",
         fg=1400, top=100, ftop=110, fbot=330, zoom=(1.00, 1.10), pan=(-0.05, 0.0),
         lines=["비 오는 날", "집 눅눅할 때", "이거 하나면 끝"], emph=["이거 하나면 끝"]),
    dict(key="s2", src="work/shorts_dretec/img/raw/06.jpg",
         fg=1080, top=300, ftop=90, fbot=300, zoom=(1.10, 1.00), pan=(0.0, 0.04),
         lines=["만 원도 안 하는", "드레텍 온습도계", "손바닥만 해요"], emph=["만 원도 안 하는"]),
    dict(key="s3", src="work/shorts_dretec/img/raw/02.jpg",
         fg=1080, top=110, ftop=80, fbot=260, zoom=(1.00, 1.10), pan=(0.0, -0.05),
         lines=["온도랑 습도가 크게", "한눈에 보이고"], emph=["한눈에"]),
    dict(key="s4", src="work/coupang_media_1205/item2.jpg",
         fg=1080, top=170, ftop=80, fbot=280, zoom=(1.10, 1.00), pan=(0.05, 0.0),
         lines=["쾌적하면 웃는 표정까지", "아기방·책상 위에 딱"], emph=["웃는 표정"]),
    dict(key="s5", src="work/shorts_dretec/img/raw/05.jpg",
         fg=1080, top=180, ftop=80, fbot=280, zoom=(1.00, 1.09), pan=(0.03, 0.0),
         lines=["제습기·가습기 타이밍", "애매할 때 바로"], emph=["바로"]),
    dict(key="s6", src="work/shorts_dretec/img/cp/ec05.jpg", mode="white",
         fg=1000, top=240, ftop=0, fbot=0, zoom=(1.00, 1.07), pan=(0.0, 0.0),
         lines=["지금 쿠팡 9,900원", "고정 댓글 링크에"], emph=["9,900원"]),
]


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
        # clean product-on-background end card: fill the frame with the photo's own
        # background colour so there is no blurred band or visible box edge
        bgcol = src.getpixel((3, 3))
        bg = Image.new("RGB", (CW, CH), bgcol)
    else:
        bg = _cover(src, CW, CH).resize((CW, CH), Image.LANCZOS).filter(ImageFilter.GaussianBlur(34 * S))
        bg = ImageEnhance.Brightness(bg).enhance(0.74)
    fg = src.resize((fgw, int(round(src.height * fgw / src.width))), Image.LANCZOS)
    fg = fg.filter(ImageFilter.UnsharpMask(radius=1.6, percent=45, threshold=3))
    if shot.get("mode") == "white":
        m = grad_mask(fg.size, int(shot["ftop"] * S), int(shot["fbot"] * S))
    else:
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


def wav_dur(path):
    w = wave.open(path)
    return w.getnframes() / w.getframerate()


def main():
    # ---- timing
    starts, durs = {}, {}
    t = 0.0
    for i, sh in enumerate(SHOTS):
        d = wav_dur(f"work/shorts_dretec/audio/trim/{sh['key']}.wav")
        starts[sh["key"]] = t
        durs[sh["key"]] = d + GAP
        t += d + GAP
    total = t - GAP + TAIL

    # ---- bases
    print("building bases...")
    bases = {sh["key"]: build_base(sh) for sh in SHOTS}
    for sh in SHOTS:
        bases[sh["key"]].save(f"work/shorts_dretec/bases/{sh['key']}.png")

    nframes = int(round(total * FPS))
    print("total", round(total, 2), "s", nframes, "frames")

    os.makedirs("work/shorts_dretec/frames", exist_ok=True)
    order = [sh["key"] for sh in SHOTS]
    bykey = {sh["key"]: sh for sh in SHOTS}

    for f in range(nframes):
        t = f / FPS
        # which shot (with crossfade)
        idx = max(i for i, k in enumerate(order) if starts[k] <= t + 1e-6)
        k = order[idx]
        sh = bykey[k]
        prog = min(1.0, max(0.0, (t - starts[k]) / durs[k]))
        frame = kenburns(bases[k], prog, sh["zoom"], sh["pan"])
        # crossfade out at the end of this shot
        if idx + 1 < len(order):
            nxt = order[idx + 1]
            fade_start = starts[nxt] - FADE / FPS
            if t >= fade_start:
                a = (t - fade_start) * FPS / FADE
                nsh = bykey[nxt]
                nprog = 0.0
                nframe = kenburns(bases[nxt], nprog, nsh["zoom"], nsh["pan"])
                frame = Image.blend(frame, nframe, min(1.0, max(0.0, a)))
        # caption pop: first 3 frames scale is skipped, just fade in
        cap = frame
        if t - starts[k] < 0.10 and idx == 0:
            pass
        draw_caption(cap, sh["lines"], sh["emph"])
        cap.save(f"work/shorts_dretec/frames/{f:05d}.png", compress_level=1)
        if f % 120 == 0:
            print("frame", f)

    # ---- audio track
    inputs = []
    filters = []
    for i, sh in enumerate(SHOTS):
        inputs += ["-i", f"work/shorts_dretec/audio/trim/{sh['key']}.wav"]
        ms = int(starts[sh["key"]] * 1000)
        filters.append(f"[{i}:a]adelay={ms}|{ms},volume=1.0[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(SHOTS)))
    filters.append(f"{mix}amix=inputs={len(SHOTS)}:normalize=0,"
                   f"apad=pad_dur=0.8,loudnorm=I=-15:TP=-1.5:LRA=11,"
                   f"afade=t=out:st={total-0.25:.2f}:d=0.25,atrim=0:{total:.2f}[aout]")
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *inputs,
                    "-filter_complex", ";".join(filters), "-map", "[aout]",
                    "-ar", "48000", "work/shorts_dretec/mix.wav"], check=True)
    print("audio ok")

    # ---- mux
    out = "downloads/shorts_dretec_o257_1205.mp4"
    subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", "work/shorts_dretec/frames/%05d.png",
                    "-i", "work/shorts_dretec/mix.wav",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                    "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
                    "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", out], check=True)
    print("wrote", out)


if __name__ == "__main__":
    os.makedirs("work/shorts_dretec/bases", exist_ok=True)
    main()

"""Eokbae v9 production tools. Keep reference analysis separate from render inputs."""
import argparse
import json
import os
import subprocess as sp
import sys
import tempfile
from bisect import bisect_right
from pathlib import Path

import build_v9 as v9
from PIL import Image, ImageDraw, ImageFont

HOME = Path(os.getenv("EOKBAE_TOOLS", "~/.local/share/eokbae")).expanduser().resolve()
BIN = HOME / "venv/bin"
WATCH = HOME / "claude-video/skills/watch/scripts/watch.py"
FPS, W, H = v9.FPS, v9.W, v9.H


def run(*cmd, **kwargs):
    sp.run(list(map(str, cmd)), check=True, **kwargs)


def analyze(source, folder, listen):
    source = source.resolve(strict=True)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "watch.md").open("w") as report:
        run(sys.executable, WATCH, source, "--engine", "local", "--no-whisper",
            "--out-dir", folder.resolve(), stdout=report)
    sys.path.insert(0, str(HOME / "OpenMontage"))
    from tools.analysis.video_analyzer import VideoAnalyzer
    result = VideoAnalyzer().execute(dict(source=str(source), output_dir=str(folder.resolve()),
                                          analysis_depth="quick"))
    if not result.success or not result.data["structure_analysis"]["scenes"]:
        raise RuntimeError(f"OpenMontage analysis failed: {result}")
    print(result.data["structure_analysis"]["pacing_profile"])
    run(BIN / "earshot", "measure", source, "--out", folder / "audio.json")
    if listen:
        run(BIN / "earshot", "timeline", source, "--detail", "low",
            "--out", folder / "events.json")


def mix(shots, starts, total, asset, config, tmp):
    inputs, filters = [], []

    def add(path, at, gain):
        i = len(filters)
        inputs.extend(["-i", path])
        filters.append(f"[{i}:a]aformat=channel_layouts=mono,volume={gain},"
                       f"adelay={round(1000*at)}:all=1[a{i}]")

    for shot in shots:
        add(shot["audio"], starts[shot["key"]], 1)
    if (asset / "bgm.wav").exists():
        add(asset / "bgm.wav", 0, float(config.get("bgm_gain", 0.22)))
    for i, cue in enumerate(config.get("sfx", [])):
        fx = tmp / f"effect{i}.wav"
        if not 0 <= cue["at"] < total:
            raise ValueError(f"Effect outside timeline: {cue}")
        run(BIN / "earshot", "make", cue["sound"], "-o", fx)
        add(fx, cue["at"], float(cue.get("gain", .15)))
    n = len(filters)
    filters.append("".join(f"[a{i}]" for i in range(n)) +
                   f"amix=inputs={n}:normalize=0,apad,atrim=0:{total},"
                   f"afade=t=out:st={max(0,total-.09)}:d=0.09,"
                   "loudnorm=I=-14:TP=-1.8:LRA=8[aout]")
    run("ffmpeg", "-v", "error", *inputs, "-filter_complex", ";".join(filters),
        "-map", "[aout]", "-ar", 48000, tmp / "mix.wav")


def frames(asset, cuts, end):
    import cv2
    cv2.setNumThreads(2)
    if not cuts or cuts[0]["at"] != 0:
        raise ValueError("First cut must start at frame 0")
    for cut, nxt in zip(cuts, cuts[1:] + [{"at": end}]):
        length = nxt["at"] - cut["at"]
        first, last = cut["in"], cut["out"]
        zoom = float(cut.get("zoom", 1))
        if length <= 0 or first < 0 or last <= first or zoom < 1:
            raise ValueError(f"Invalid cut: {cut}")
        path = (asset / cut.get("src", "raw_clip.mp4")).resolve(strict=True)
        if not path.is_relative_to(asset.resolve()):
            raise ValueError("Video must be inside the product folder")
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened() or last > cap.get(cv2.CAP_PROP_FRAME_COUNT):
                raise ValueError(f"Not enough frames in {path}: {cut}")
            cap.set(cv2.CAP_PROP_POS_FRAMES, first)
            pos = first - 1
            for j in range(length):
                target = first + round((last-first-1) * j / max(1, length-1))
                while pos < target:
                    ok, frame = cap.read()
                    if not ok:
                        raise RuntimeError(f"Decode failed at {path}, frame {pos+1}")
                    pos += 1
                h, w = frame.shape[:2]
                size = min(w/W, h/H) / zoom
                cw, ch = round(W*size), round(H*size)
                x, y = (w-cw)//2, (h-ch)//2
                rgb = cv2.cvtColor(frame[y:y+ch, x:x+cw], cv2.COLOR_BGR2RGB)
                yield Image.fromarray(cv2.resize(rgb, (W, H), interpolation=cv2.INTER_CUBIC))
        finally:
            cap.release()


def render(asset, out):
    cfg = json.loads((asset / "studio.json").read_text())
    opts = argparse.Namespace(gap=cfg.get("gap", .08), tail=cfg.get("tail", .25))
    script = json.loads((asset / "script.json").read_text())
    for shot in script["shots"]:
        for filename in [shot["audio"], shot["video"]["src"]]:
            if not (asset / filename).resolve().is_relative_to(asset.resolve()):
                raise ValueError("Keep all shot media inside the asset folder")
    shots, starts, total, problems = v9.timeline(str(asset), opts)
    if len(shots) != len(starts) or (problems and "cuts" not in cfg):
        raise ValueError(f"Check script keys and clip lengths: {problems}")
    captions, cuts = [], []
    for s in shots:
        start = starts[s["key"]]
        times = [s["caption_start"], *s["caption_switches"]]
        captions.extend((start+t, line) for t, line in zip(times, s["lines"]))
        if "cuts" not in cfg:
            import cv2
            cap = cv2.VideoCapture(s["video_src"])
            rate = cap.get(cv2.CAP_PROP_FPS)
            cap.release()
            v = s["video"]
            first = round(rate*v.get("start", 0))
            cuts.append({"at": round(FPS*start), "src": v["src"], "in": first,
                         "out": first + round(rate*s["frame_dur"]*v.get("speed", 1))})
    cuts = cfg.get("cuts", cuts)
    captions.sort()
    times = [t for t, _ in captions]
    reg = str(HOME / "Pretendard-Regular.otf")
    ad = ImageFont.truetype(reg, 38)
    cover = cfg.get("cover", [])
    title = ImageFont.truetype(str(HOME / "Jua.ttf"), 117) if cover else None
    font = ImageFont.truetype(reg, int(cfg.get("font_size", 67)))
    count = round(total*FPS)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        tmp = Path(folder)
        mix(shots, starts, count/FPS, asset, cfg, tmp)
        cmd = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-s", f"{W}x{H}",
               "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-", "-i", str(tmp/"mix.wav"),
               "-vf", "unsharp=5:5:0.32:5:5:0,scale=out_color_matrix=bt709",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:v", "libx264", "-threads", "6", "-crf", "17", "-preset", "fast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
               "-movflags", "+faststart", str(tmp/"video.mp4")]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            for f, im in enumerate(frames(asset, cuts, count)):
                d = ImageDraw.Draw(im, "RGBA")
                d.text((1015, 112), "[광고]", anchor="rm", font=ad, fill=(255,255,255,190),
                       stroke_width=2, stroke_fill=(0,0,0,75))
                idx = bisect_right(times, f/FPS) - 1
                if cover and f < cfg.get("cover_frames", 18):
                    for row, line in enumerate(cover):
                        if title.getlength(line) > W-80:
                            raise ValueError(f"Cover too long: {line}")
                        d.text((W//2, 278+132*row), line, anchor="mm", font=title,
                               fill="white", stroke_width=10, stroke_fill="#161616")
                elif idx >= 0:
                    line = captions[idx][1]
                    width = font.getlength(line)
                    if width > W-130:
                        raise ValueError(f"Split this caption: {line}")
                    pad = round(width/2)+28
                    d.rounded_rectangle((540-pad,1432,540+pad,1536), radius=16, fill="white")
                    d.text((540,1484), line, font=font, anchor="mm", fill="#141414")
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg encode failed")
        (tmp/"video.mp4").replace(out)
    print(f"{out} ({count} frames, {len(cuts)} cuts)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("search").add_argument("query")
    fetch = sub.add_parser("fetch")
    fetch.add_argument("url")
    fetch.add_argument("destination", type=Path)
    analyze_cmd = sub.add_parser("analyze")
    analyze_cmd.add_argument("video", type=Path)
    analyze_cmd.add_argument("report", type=Path)
    analyze_cmd.add_argument("--listen", action="store_true")
    build = sub.add_parser("render")
    build.add_argument("asset", type=Path)
    build.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "search":
        run(BIN / "agent-reach", "youtube", "search", args.query, "--limit", 10)
    elif args.action == "fetch":
        if not args.url.startswith("https://") or args.destination.exists() or args.destination.suffix != ".mp4":
            parser.error("Use an HTTPS URL and a new .mp4 destination")
        args.destination.parent.mkdir(parents=True, exist_ok=True)
        run(HOME / "media/bin/yt-dlp", "--ignore-config", "--no-playlist", "--no-overwrites",
            "--compat-options", "no-certifi", "--js-runtimes", "node", "--remux-video", "mp4",
            "-o", str(args.destination.with_suffix(".%(ext)s")), "--", args.url)
        if not args.destination.is_file() or not v9.clip_duration(str(args.destination)):
            raise RuntimeError(f"Could not verify {args.destination}")
    elif args.action == "analyze":
        analyze(args.video, args.report, args.listen)
    elif (args.asset / "studio.json").exists():
        render(args.asset, args.out)
    else:
        run(sys.executable, Path(__file__).with_name("build_v9.py"), args.asset, "--out", args.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""cut_clip.py — 실사용 원본 영상에서 쇼츠용 클립을 잘라내는 전처리 도구

build_shorts.py에 넣기 전에, 원본 영상에서 필요한 구간만 떼어내고
  - 오디오 제거(-an)
  - 가장자리·박힌 자막(중국어 등)·워터마크를 피하는 확대 크롭(crop)
  - 1080x1920 업스케일
을 한 번에 적용해 assets/{번호}/clips/{key}.mp4로 저장한다.

사용:
  python3 reference/cut_clip.py 원본.mp4 assets/1230/clips/s1.mp4 \
      --start 16.9 --dur 4.1 --crop 0.90 --anchor top

  python3 reference/cut_clip.py 원본.mp4 out.mp4 --start 6.55 --dur 5.05 --probe

옵션:
  --start  원본에서 자를 시작 초
  --dur    자를 길이(초). 컷 길이(duration + 0.30)보다 조금 길게 잡는다.
  --crop   남길 비율. 0.90 = 111% 확대 크롭 (기본 1.0 = 그대로)
  --anchor top|center|bottom — 세로 크롭 기준 (박힌 자막은 보통 아래쪽이라 top)
  --focus  0~1, 가로 크롭 기준 (기본 0.5)
  --crf    x264 품질 (기본 18)
  --probe  자르지 않고 원본 정보만 출력

출력 후 script.json에 그대로 붙일 수 있는 video 항목을 찍어 준다.
"""
import argparse
import os
import subprocess
import sys

FF = os.environ.get("FFMPEG", "ffmpeg")


def probe(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height,r_frame_rate",
                        "-show_entries", "format=duration",
                        "-of", "default=nw=1", src], capture_output=True, text=True)
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--dur", type=float, required=True)
    ap.add_argument("--crop", type=float, default=1.0)
    ap.add_argument("--anchor", choices=["top", "center", "bottom"], default="top")
    ap.add_argument("--focus", type=float, default=0.5)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args()

    print(probe(a.src))
    if a.probe:
        return

    ch = f"ih*{a.crop:.4f}"
    cw = f"({ch})*9/16"
    cy = {"top": "0", "bottom": f"ih-{ch}", "center": f"(ih-{ch})/2"}[a.anchor]
    cx = f"(iw-{cw})*{a.focus:.4f}"
    vf = (f"crop={cw}:{ch}:{cx}:{cy},"
          f"scale=1080:1920:flags=lanczos,unsharp=5:5:0.5,setsar=1")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    cmd = [FF, "-y", "-hide_banner", "-loglevel", "error",
           "-ss", str(a.start), "-t", f"{a.dur:.3f}", "-i", a.src,
           "-an", "-vf", vf, "-c:v", "libx264", "-crf", str(a.crf),
           "-preset", "medium", "-pix_fmt", "yuv420p", a.out]
    subprocess.run(cmd, check=True)
    print("wrote", a.out)
    print(probe(a.out))
    print("\nscript.json에 이렇게 넣는다 (이미 크롭했으므로 crop/anchor는 다시 주지 않는다):")
    print('  "video": {"src": "clips/%s", "start": 0.0, "zoom": [1.00, 1.06]}'
          % os.path.basename(a.out))
    sys.exit(0)


if __name__ == "__main__":
    main()

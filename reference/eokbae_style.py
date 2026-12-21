"""억배 쇼츠 공통 오버레이와 음성 검수. 원본 프레임은 RGB 1080×1920."""
import argparse
from functools import lru_cache
import hashlib
from pathlib import Path
import subprocess
import unicodedata

FONTS = {
    "Jua-Regular.ttf": (
        "https://raw.githubusercontent.com/google/fonts/main/ofl/jua/Jua-Regular.ttf",
        "769677aef240bfc3b9965f2b50748075bff885e6c6992fc591a3fb268279f898"),
    "Pretendard-Regular.otf": (
        "https://raw.githubusercontent.com/orioncactus/pretendard/v1.3.9/packages/pretendard/dist/public/static/Pretendard-Regular.otf",
        "3ffbacde6ab8411f1d2db54bb9b1f0b3ee2a738932033722cf0388c06aed1c93"),
}
COVER_FRAMES = 18

def fonts(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, sha) in FONTS.items():
        path = folder / name
        data = path.read_bytes() if path.is_file() else subprocess.check_output(
            ["curl", "-fsSL", "--max-time", "45", url])
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"다른 버전의 서체입니다. 별도 폴더에서 다시 받으세요. {path}")
        if not path.is_file():
            path.write_bytes(data)

@lru_cache(maxsize=12)
def load(folder, name, size):
    from PIL import ImageFont
    from fontTools.ttLib import TTFont
    path = Path(folder) / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != FONTS[name][1]:
        raise ValueError(f"서체 확인 필요 {path}")
    with TTFont(path) as face:
        chars = frozenset(face.getBestCmap())
    return ImageFont.truetype(str(path), size), chars

def line(folder, name, size, text, limit):
    text = unicodedata.normalize("NFC", text).strip()
    if not text or "\n" in text:
        raise ValueError("문구는 한 줄씩 입력하세요.")
    face, chars = load(folder, name, size)
    missing = [ch for ch in text if ord(ch) not in chars]
    if missing:
        raise ValueError(f"{name} 미지원 문자 {missing}")
    if face.getlength(text) > limit:
        raise ValueError(f"크기를 유지하고 문구를 줄이거나 나누세요. {text}")
    return face, text

def overlay(frame, folder, *, title=None, caption=None):
    """새 프레임을 반환한다. title=(윗줄, 아랫줄) 또는 caption=한 줄."""
    from PIL import ImageDraw
    if frame.size != (1080, 1920) or (title is None) == (caption is None):
        raise ValueError("1080×1920 화면에 제목 또는 자막을 지정하세요.")
    out = frame.convert("RGB")
    draw = ImageDraw.Draw(out, "RGBA")
    regular = "Pretendard-Regular.otf"
    if title is not None:
        if isinstance(title, str) or len(title) != 2:
            raise ValueError("썸네일 두 줄을 각각 입력하세요.")
        for y, color, text in zip((359, 504), ("white", "#ffed68"), title):
            face, text = line(folder, "Jua-Regular.ttf", 118, text, 918)
            draw.text((540, y), text, font=face, fill=color, anchor="mm",
                      stroke_width=9, stroke_fill="#141414")
    else:
        face, text = line(folder, regular, 67, caption, 864)
        r = round(face.getlength(text)/2) + 36
        draw.rounded_rectangle((540-r, 1416, 540+r, 1539), radius=20, fill="white")
        draw.text((540, 1478), text, font=face, fill="#131416", anchor="mm")
    draw_brand(out, folder, cover=title is not None)
    return out


def draw_brand(out, folder, *, cover=False, legacy=False):
    """Draw once, after captions. Legacy masters use the older caption baseline."""
    from PIL import ImageDraw
    draw = ImageDraw.Draw(out, "RGBA")
    regular = "Pretendard-Regular.otf"
    ad, label = line(folder, regular, 36, "[광고]", 200)
    ay = 127 if legacy else (122 if cover else 118)
    draw.rounded_rectangle((885, ay-33, 1021, ay+33), radius=18, fill=(12,16,23,173))
    draw.text((953, ay), label, font=ad, anchor="mm", fill=(255,255,255,250))
    if not cover:
        mark, brand = line(folder, regular, 40, "억배 살림템", 300)
        by = 1495 if legacy else 1580
        draw.rounded_rectangle((421, by-32, 659, by+32), radius=19, fill=(12,16,23,156))
        draw.text((540, by), brand, font=mark, anchor="mm", fill=(255,255,255,198))
    return out


def pitch(path):
    import numpy as np
    import parselmouth
    buf = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path),
                                  "-ac", "1", "-ar", "24000", "-f", "f32le", "-"])
    snd = parselmouth.Sound(np.frombuffer(buf, dtype="<f4").astype(float), sampling_frequency=24000)
    p = snd.to_pitch(time_step=.01, pitch_floor=117, pitch_ceiling=420)
    hz = p.selected_array["frequency"]
    if (hz > 0).sum() < 30:
        raise ValueError("유성음이 부족합니다.")
    lo, mid, hi = np.percentile(hz[hz>0], [10, 50, 90])
    print(f"{path}  F0 P10 / P50 / P90 = {lo:.1f} / {mid:.1f} / {hi:.1f} Hz")
    if not 200 <= mid <= 220:
        print("1244번과 말투·음역을 다시 비교하세요.")
    return lo, mid, hi

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fonts", type=Path)
    parser.add_argument("--pitch", nargs="+", type=Path)
    args = parser.parse_args()
    if args.fonts:
        fonts(args.fonts)
    for path in args.pitch or []:
        pitch(path)
    if not (args.fonts or args.pitch):
        parser.print_help()

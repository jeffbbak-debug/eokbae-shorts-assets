"""Shared helpers: caption rendering + frame composition for the Dretec shorts."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import os

W, H = 1080, 1920
FONT_XB = "work/shorts_dretec/fonts/Pretendard-ExtraBold.otf"
FONT_B = "work/shorts_dretec/fonts/Pretendard-Bold.otf"

CAP_BOTTOM = 1490          # caption block bottom edge (safe zone ends 1580)
CAP_TOP_LIMIT = 1150
YELLOW = (255, 212, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def load_font(size, bold=True):
    return ImageFont.truetype(FONT_XB if bold else FONT_B, size)


def fit_size(lines, max_w=1000, start=104, minimum=84, bold=True):
    size = start
    while size > minimum:
        f = load_font(size, bold)
        widest = max(f.getlength(l) for l in lines) if lines else 0
        if widest <= max_w:
            return size, f
        size -= 2
    return minimum, load_font(minimum, bold)


def draw_caption(img, lines, emph=(), anchor_bottom=CAP_BOTTOM):
    """lines: list[str]; emph: set of substrings drawn yellow."""
    size, font = fit_size(lines)
    stroke = max(7, int(size * 0.105))
    line_h = int(size * 1.19)
    block_h = line_h * len(lines)
    top = anchor_bottom - block_h
    top = max(top, CAP_TOP_LIMIT - 8)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        # split the line into (text, is_emph) runs so emphasis words get yellow
        runs = []
        rest = line
        while rest:
            hit = None
            for e in emph:
                if e and e in rest:
                    idx = rest.index(e)
                    if hit is None or idx < hit[0]:
                        hit = (idx, e)
            if hit is None:
                runs.append((rest, False))
                break
            idx, e = hit
            if idx:
                runs.append((rest[:idx], False))
            runs.append((e, True))
            rest = rest[idx + len(e):]
        total_w = sum(font.getlength(t) for t, _ in runs)
        x = (W - total_w) / 2
        y = top + i * line_h
        for text, is_em in runs:
            fill = YELLOW if is_em else WHITE
            d.text((x, y), text, font=font, fill=fill, stroke_width=stroke,
                   stroke_fill=BLACK, anchor="la")
            x += font.getlength(text)
    return img


def _cover(im, w, h, focus=(0.5, 0.5)):
    """Crop source to the target aspect (cover), centered on focus point."""
    sw, sh = im.size
    target = w / h
    if sw / sh > target:
        ch = sh
        cw = int(round(sh * target))
    else:
        cw = sw
        ch = int(round(sw / target))
    cx, cy = focus[0] * sw, focus[1] * sh
    x0 = min(max(int(cx - cw / 2), 0), sw - cw)
    y0 = min(max(int(cy - ch / 2), 0), sh - ch)
    return im.crop((x0, y0, x0 + cw, y0 + ch))


def base_fullbleed(path, focus=(0.5, 0.5), big=1.0):
    """Full-bleed base at W x H (optionally larger by `big` for pan room)."""
    im = Image.open(path).convert("RGB")
    w, h = int(W * big), int(H * big)
    return _cover(im, w, h, focus).resize((w, h), Image.LANCZOS)


def base_blurfill(path, fg_width=1080, fg_y=0.52, blur=38, dim=0.72, feather=36):
    """Blurred full-bleed backdrop with the sharp photo laid in at native width."""
    src = Image.open(path).convert("RGB")
    bg = _cover(src, W, H).resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))
    bg = ImageEnhance.Brightness(bg).enhance(dim)
    fg = src.resize((fg_width, int(round(src.height * fg_width / src.width))), Image.LANCZOS)
    if fg.height > H:
        fg = _cover(src, fg_width, H)
    # soft alpha edges so the sharp photo melts into the backdrop
    mask = Image.new("L", fg.size, 0)
    md = ImageDraw.Draw(mask)
    f = feather
    md.rectangle([f, f, fg.width - f, fg.height - f], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(f * 0.7))
    y = int(fg_y * H - fg.height / 2)
    y = min(max(y, 0), H - fg.height) if fg.height < H else 0
    bg.paste(fg, (int((W - fg.width) / 2), y), mask)
    return bg


def kenburns(base, t, zoom_from, zoom_to, pan=(0.0, 0.0), pan_from=None):
    """Crop a window from base at progress t -> W x H frame."""
    bw, bh = base.size
    z = zoom_from + (zoom_to - zoom_from) * t
    win_w, win_h = 9 / 16 * bh / z, bh / z
    win_w, win_h = min(win_w, bw), min(win_h, bh)
    pf = pan_from or pan
    cx = bw / 2 + (pf[0] + (pan[0] - pf[0]) * t) * (bw - win_w) / 2
    cy = bh / 2 + (pf[1] + (pan[1] - pf[1]) * t) * (bh - win_h) / 2
    x0 = min(max(cx - win_w / 2, 0), bw - win_w)
    y0 = min(max(cy - win_h / 2, 0), bh - win_h)
    return base.crop((int(x0), int(y0), int(x0 + win_w), int(y0 + win_h))).resize((W, H), Image.LANCZOS)

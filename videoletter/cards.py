"""ビデオレターのタイトルカード画像を生成する。"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080

CREAM = (255, 249, 239)
SOFT_YELLOW = (255, 244, 219)
INK = (43, 43, 43)
GREEN = (46, 125, 91)
DEEP_GREEN = (30, 84, 63)
YELLOW = (245, 194, 66)
RED = (214, 69, 69)
WHITE = (255, 255, 255)

FONTS = {
    "bold": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "medium": "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "regular": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
}


def font(weight, size):
    return ImageFont.truetype(FONTS[weight], size, index=0)


def text_size(draw, s, f):
    box = draw.multiline_textbbox((0, 0), s, font=f, spacing=14, align="center")
    return box[2] - box[0], box[3] - box[1]


def fit(draw, s, weight, size, max_w):
    """max_w に収まるまでフォントサイズを落とす。"""
    while size > 20:
        f = font(weight, size)
        if text_size(draw, s, f)[0] <= max_w:
            return f
        size -= 2
    return font(weight, size)


def centered(draw, s, f, y, fill):
    w, h = text_size(draw, s, f)
    draw.multiline_text((W // 2, y), s, font=f, fill=fill,
                        anchor="ma", spacing=14, align="center")
    return h


def accent_bar(draw, y, h=12):
    """日本とブラジルの色を並べた帯。"""
    for i, c in enumerate((GREEN, YELLOW, RED)):
        draw.rectangle([W // 2 - 270 + i * 180, y, W // 2 - 270 + (i + 1) * 180, y + h],
                       fill=c)


def chip(draw, ja, pt, y, bg, fg):
    if not ja and not pt:
        return y
    label = f"{ja}　{pt}" if ja and pt else (ja or pt)
    f = font("bold", 40)
    w, h = text_size(draw, label, f)
    pad_x, pad_y = 40, 20
    x0 = W // 2 - (w + pad_x * 2) // 2
    draw.rounded_rectangle([x0, y, x0 + w + pad_x * 2, y + h + pad_y * 2],
                           radius=(h + pad_y * 2) // 2, fill=bg)
    draw.text((W // 2, y + pad_y + h // 2), label, font=f, fill=fg, anchor="mm")
    return y + h + pad_y * 2


def render(item, path):
    style = item["style"]
    bg = {"opening": CREAM, "section": DEEP_GREEN, "question": CREAM,
          "answer": SOFT_YELLOW, "ending": DEEP_GREEN}[style]
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    on_dark = style in ("section", "ending")
    ja_color = WHITE if on_dark else INK
    pt_color = YELLOW if on_dark else GREEN
    chip_bg, chip_fg = (YELLOW, DEEP_GREEN) if on_dark else (
        (GREEN, WHITE) if style == "answer" else (RED, WHITE))

    ja, pt = item["ja"], item["pt"]
    lines_ja = ja.count("\n") + 1

    # 縦位置は要素の合計高さから逆算して、常に中央に収める。
    ja_size = {"opening": 104, "section": 84, "question": 82,
               "answer": 64, "ending": 104}[style]
    pt_size = {"opening": 56, "section": 50, "question": 50,
               "answer": 42, "ending": 56}[style]
    if lines_ja >= 3:
        ja_size = int(ja_size * 0.8)

    f_ja = fit(d, ja, "bold", ja_size, W - 260)
    f_pt = fit(d, pt, "medium", pt_size, W - 300)
    h_ja = text_size(d, ja, f_ja)[1]
    h_pt = text_size(d, pt, f_pt)[1]

    has_chip = bool(item.get("label_ja") or item.get("label_pt"))
    sub_ja, sub_pt = item.get("sub_ja", ""), item.get("sub_pt", "")
    f_sja = fit(d, sub_ja, "medium", 44, W - 300) if sub_ja else None
    f_spt = fit(d, sub_pt, "regular", 36, W - 300) if sub_pt else None
    h_sja = text_size(d, sub_ja, f_sja)[1] if sub_ja else 0
    h_spt = text_size(d, sub_pt, f_spt)[1] if sub_pt else 0

    total = h_ja + 46 + h_pt
    if has_chip:
        total += 84 + 56
    if sub_ja:
        total += 70 + h_sja
    if sub_pt:
        total += 18 + h_spt
    if style in ("opening", "ending"):
        total += 60  # アクセント帯のぶん

    y = (H - total) // 2

    if has_chip:
        y = chip(d, item.get("label_ja", ""), item.get("label_pt", ""),
                 y, chip_bg, chip_fg) + 56

    y += centered(d, ja, f_ja, y, ja_color) + 46
    y += centered(d, pt, f_pt, y, pt_color)

    if sub_ja:
        y += 70
        y += centered(d, sub_ja, f_sja, y, WHITE if on_dark else (110, 110, 110))
    if sub_pt:
        y += 18
        y += centered(d, sub_pt, f_spt, y, YELLOW if on_dark else GREEN)

    if style in ("opening", "ending"):
        accent_bar(d, y + 54)

    img.save(path)
    return path

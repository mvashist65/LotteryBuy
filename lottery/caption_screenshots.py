"""
Puts a headline above each raw App Store screenshot.

Raw simulator captures live in appstore/screenshots/raw/ (1320 x 2868). This
writes the captioned versions Apple gets to appstore/screenshots/, at the same
size: a dark green panel, a two-line caption, and the screenshot scaled down
beneath it with rounded top corners, running off the bottom edge.

Needs Pillow, like user_guide.py:

    pip install pillow
    python3 lottery/caption_screenshots.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "appstore", "screenshots", "raw")
OUT = os.path.join(ROOT, "appstore", "screenshots")

SIZE = (1320, 2868)
PINE_DK = (30, 74, 65)
PAPER = (245, 245, 241)
SOFT = (176, 201, 193)
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"

CAPTIONS = {
    "01-list.png": ("Compare every\nTexas scratch-off",
                    "Ranked by how much of your money comes back"),
    "02-detail.png": ("See the real odds,\nprize by prize",
                      "How many of each prize are left today"),
    "03-ceiling.png": ("Set the biggest prize\nyou could really win",
                       "Jackpots almost nobody hits stop counting"),
    "04-aftertax.png": ("See what you keep\nafter tax",
                        "Federal tax applied to the bigger prizes"),
    "05-method.png": ("Know how the\nnumbers are made",
                      "Built from the Texas Lottery's own data"),
}


def font(size, bold):
    # index 1 is Helvetica Neue Bold, 0 is Regular
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def caption(name, head, sub):
    canvas = Image.new("RGB", SIZE, PINE_DK)
    draw = ImageDraw.Draw(canvas)

    head_font, sub_font = font(104, True), font(50, False)
    y = 150
    for line in head.split("\n"):
        w = draw.textlength(line, font=head_font)
        draw.text(((SIZE[0] - w) / 2, y), line, font=head_font, fill=PAPER)
        y += 124
    w = draw.textlength(sub, font=sub_font)
    draw.text(((SIZE[0] - w) / 2, y + 22), sub, font=sub_font, fill=SOFT)

    shot = Image.open(os.path.join(RAW, name)).convert("RGB")
    width = 1080
    shot = shot.resize((width, round(shot.height * width / shot.width)), Image.LANCZOS)
    top = 600
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, shot.width, shot.height + 200), radius=84, fill=255)
    canvas.paste(shot, ((SIZE[0] - width) // 2, top), mask)

    canvas.save(os.path.join(OUT, name), optimize=True)
    print("wrote", name)


if __name__ == "__main__":
    for name, (head, sub) in CAPTIONS.items():
        caption(name, head, sub)

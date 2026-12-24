"""Draws the game's icon from the Rustwing's sprite: assets/ui/icon.png for the window and tools/windows/starfall.ico
for the Windows program. Needs Pillow (requirements-art.txt). Run it again only when the art changes."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SIZE, TURN = 1024, -45


def draw_icon():
    sky = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    shade = Image.new('RGBA', (SIZE, SIZE))
    pen = ImageDraw.Draw(shade)
    for y in range(SIZE):                       # Dark blue, a little lighter at the bottom.
        pen.line((0, y, SIZE, y), fill=(6 + y * 14 // SIZE, 14 + y * 34 // SIZE, 34 + y * 52 // SIZE, 255))
    for x, y, r in ((170, 250, 9), (300, 130, 6), (800, 180, 10), (870, 420, 6), (130, 620, 7), (720, 90, 5), (900, 700, 8), (240, 830, 6)):
        pen.ellipse((x - r, y - r, x + r, y + r), fill=(225, 240, 255, 255))
    glow = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((262, 262, 762, 762), fill=(64, 224, 215, 120))
    shade.alpha_composite(glow.filter(ImageFilter.GaussianBlur(110)))
    mask = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle((16, 16, SIZE - 16, SIZE - 16), 200, fill=255)
    sky.paste(shade, (0, 0), mask)
    ImageDraw.Draw(sky).rounded_rectangle((28, 28, SIZE - 28, SIZE - 28), 190, outline=(74, 214, 208, 255), width=22)
    ship = Image.open(ROOT / 'assets/ships/rustwing.png').convert('RGBA')
    ship = ship.crop(ship.getbbox()).rotate(TURN, expand=True, resample=Image.Resampling.BICUBIC)
    scale = 1000 / max(ship.size)
    ship = ship.resize((round(ship.width * scale), round(ship.height * scale)), Image.Resampling.LANCZOS)
    sky.alpha_composite(ship, ((SIZE - ship.width) // 2, (SIZE - ship.height) // 2))
    return sky


if __name__ == '__main__':
    icon = draw_icon()
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(ROOT / 'assets/ui/icon.png', optimize=True)
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(ROOT / 'tools/windows/starfall.ico',
                                                           sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])

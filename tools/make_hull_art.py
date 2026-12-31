"""Builds the art of the Umbra, Hive, Paragon and Witness from parts of ships already in assets. Run tools/extract_art.py first.

    pip install -r requirements-art.txt
    python tools/make_hull_art.py [--out FOLDER]
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1] / 'assets'
SIZE = 640
WORK = SIZE * 2                  # Parts are put together at twice the size and then shrunk, for clean edges.


def load(name):
    """A picture trimmed to what is in it."""
    art = Image.open(ROOT / f'{name}.png').convert('RGBA')
    return art.crop(art.getchannel('A').point(lambda a: 255 if a > 20 else 0).getbbox())


def fit(art, width=None, height=None):
    scale = width / art.width if width else height / art.height
    return art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)


def recolor(art, plating, light, brightness=1.0, keep=0.0):
    """Tint the plating and turn saturated bright parts (lights, engines) into `light`. `keep` is the share of its own color."""
    pixels = np.asarray(art, float)
    rgb, alpha = pixels[..., :3], pixels[..., 3:]
    top, low = rgb.max(2, keepdims=True), rgb.min(2, keepdims=True)
    glow = (((top - low) / np.maximum(top, 1) - .5) * 4).clip(0, 1) * ((top - 110) / 60).clip(0, 1)
    level = (rgb @ [.3, .59, .11])[..., None] / 150 * brightness
    painted = np.asarray(plating, float) * level * (1 - keep) + rgb * brightness * keep
    # The hot middle of a light goes towards white, as it does in the drawn art.
    lit = np.asarray(light, float) * top / 255 + (255 - np.asarray(light, float)) * ((low - 120) / 135).clip(0, 1)
    result = painted * (1 - glow) + lit * glow
    return Image.fromarray(np.concatenate([result.clip(0, 255), alpha], 2).round().astype('uint8'))


def paste(canvas, art, centre, shadow=0):
    """Lay a part on the ship, with a soft shadow under it."""
    box = round(centre[0] - art.width / 2), round(centre[1] - art.height / 2)
    if shadow:
        dark = Image.new('RGBA', canvas.size)
        dark.paste((0, 0, 0, 255), box, art.getchannel('A'))
        dark = dark.filter(ImageFilter.GaussianBlur(shadow))
        dark.putalpha(Image.fromarray((np.asarray(dark.getchannel('A'), float) * .75 * (np.asarray(canvas.getchannel('A'), float) / 255)).astype('uint8')))
        canvas.alpha_composite(dark)
    layer = Image.new('RGBA', canvas.size)
    layer.paste(art, box)
    canvas.alpha_composite(layer)


def mirrored(canvas, art, x, y, shadow=0):
    middle = canvas.width / 2
    paste(canvas, art, (middle - x, y), shadow)
    paste(canvas, art.transpose(Image.FLIP_LEFT_RIGHT), (middle + x, y), shadow)


def facet(canvas, points, texture, shade, edge):
    """A flat armour plate cut from another ship's plating, lit along its edges, on both sides."""
    half = canvas.width // 2
    for side in (-1, 1):
        shape = [(half + side * x, y) for x, y in points]
        mask = Image.new('L', canvas.size)
        ImageDraw.Draw(mask).polygon(shape, fill=255)
        plate = texture if side < 0 else texture.transpose(Image.FLIP_LEFT_RIGHT)
        layer = Image.new('RGBA', canvas.size, (0, 0, 0, 255))
        layer.paste(plate.resize((half, canvas.height), Image.LANCZOS), (0 if side < 0 else half, 0))
        rgb = np.asarray(layer.convert('RGB'), float) * shade * (1 if side < 0 else .86)
        layer = Image.fromarray(rgb.clip(0, 255).astype('uint8')).convert('RGBA')
        layer.putalpha(mask)
        canvas.alpha_composite(layer)
        lines = ImageDraw.Draw(canvas)
        lines.line(shape + shape[:1], fill=(8, 9, 13, 255), width=9, joint='curve')
        lines.line(shape[:2], fill=edge + (255,), width=4)


def flame(width, height, color):
    y, x = np.mgrid[0:height, 0:width]
    across = np.abs(x - (width - 1) / 2) / (width / 2)
    along = y / height
    body = (1 - across / np.maximum(.02, (1 - along) ** .7)).clip(0, 1)
    core = ((body - .45) * 2.2).clip(0, 1) * (1 - along)
    rgb = np.asarray(color, float) * (1 - core[..., None]) + 255 * core[..., None]
    alpha = (body * 1.7).clip(0, 1) * (1 - along ** 2) * 255
    return Image.fromarray(np.dstack([rgb, alpha]).clip(0, 255).astype('uint8'))


def umbra():
    """A black flying wing with a needle of a hull: flat plates, hidden engines, few lights."""
    canvas = Image.new('RGBA', (WORK, WORK))
    texture = recolor(load('ships/bastion'), (112, 118, 134), (60, 64, 78), .8)
    texture = texture.crop((round(texture.width * .18), round(texture.height * .30), round(texture.width * .5), round(texture.height * .78)))
    blue = (70, 190, 255)
    for x, y in ((92, 1010), (206, 985)):
        mirrored(canvas, flame(64, 170, blue), x, y + 60)
    facet(canvas, [(30, 420), (560, 900), (520, 985), (330, 905), (150, 1050), (30, 1000)], texture, 1.3, (120, 134, 160))
    facet(canvas, [(30, 250), (250, 640), (300, 850), (150, 930), (30, 900)], texture, 1.75, (150, 166, 196))
    facet(canvas, [(400, 760), (560, 900), (520, 985), (430, 945)], texture, 1.6, (90, 210, 255))
    hull = recolor(load('ships/kestrel'), (88, 94, 112), (80, 215, 255), 1.15)
    hull = hull.crop((round(hull.width * .2), 0, round(hull.width * .8), hull.height))
    paste(canvas, fit(hull, height=1010), (WORK / 2, 580), 14)
    return canvas


def struts(canvas, reach, rows):
    """Beams across the ship that hold its outer parts."""
    draw, middle = ImageDraw.Draw(canvas), WORK // 2
    for y in rows:
        for up, down, color in ((17, 17, (14, 16, 21)), (11, 9, (72, 78, 88)), (11, -6, (122, 130, 142))):
            draw.rectangle((middle - reach, y - up, middle + reach, y + down), fill=color + (255,))


def hive():
    """A long carrier with fighters parked along both sides."""
    canvas = Image.new('RGBA', (WORK, WORK))
    blue = (70, 150, 255)
    struts(canvas, 330, (420, 640, 860))
    boom = load('ships/prospector')
    boom = recolor(boom.crop((0, 0, round(boom.width * .235), boom.height)), (132, 140, 154), (255, 190, 70), .85, .12)
    mirrored(canvas, fit(boom, height=900), 318, 640)
    art = load('enemies/grim_voss')
    # A hatch from further forward covers the pirates' skull.
    width, height = art.size
    hatch = art.crop((round(width * .36), round(height * .245), round(width * .64), round(height * .345)))
    mask = Image.new('L', hatch.size)
    ImageDraw.Draw(mask).rectangle((6, 6, hatch.width - 7, hatch.height - 7), fill=255)
    art.paste(hatch, (round(width * .36), round(height * .425)), mask.filter(ImageFilter.GaussianBlur(3)))
    paste(canvas, fit(recolor(art, (150, 158, 172), blue, 1.35), height=1180), (WORK / 2, 640), 16)
    drone = recolor(load('ships/viper'), (226, 150, 62), blue, 1.5, .2)
    for y in (330, 545, 760):
        mirrored(canvas, fit(drone, height=200), 330, y, 10)
    return canvas


def paragon():
    """A command ship: the Horizon's sensor deck on a broad armoured body with wing pods."""
    canvas = Image.new('RGBA', (WORK, WORK))
    blue = (80, 170, 255)
    struts(canvas, 330, (640, 760))
    pods = load('ships/shrike')
    pods = recolor(pods.crop((0, round(pods.height * .26), round(pods.width * .26), round(pods.height * .88))), (196, 158, 78), blue, 1.0, .1)
    mirrored(canvas, fit(pods, height=640), 345, 720)
    body = recolor(load('ships/bulwark'), (84, 104, 150), blue, 1.75)
    paste(canvas, fit(body, height=1130), (WORK / 2, 700), 12)
    deck = recolor(load('ships/horizon'), (200, 204, 212), blue, 1.06, .15)
    deck = fit(deck, height=930)
    # Its engines are cut away along a pointed, dark-rimmed edge.
    width, low, point = deck.width, round(deck.height * .765), round(deck.height * .85)
    edge = [(0, low), (width * .3, low), (width * .5, point), (width * .7, low), (width, low)]
    mask = Image.new('L', deck.size)
    ImageDraw.Draw(mask).polygon([(0, 0), *edge, (width, 0)], fill=255)
    deck.putalpha(Image.fromarray((np.asarray(mask, float) * np.asarray(deck.getchannel('A'), float) / 255).astype('uint8')))
    rim = Image.new('RGBA', deck.size)
    ImageDraw.Draw(rim).line(edge, fill=(12, 14, 20, 255), width=14, joint='curve')
    rim.putalpha(Image.fromarray(np.minimum(np.asarray(rim.getchannel('A')), np.asarray(deck.getchannel('A')))))
    deck.alpha_composite(rim)
    paste(canvas, deck, (WORK / 2, 515), 20)
    return canvas


def witness():
    """The last boss: the Warden's body, grown over with the Prophet's blades and a Guardian's arms, in pale stone and gold."""
    canvas = Image.new('RGBA', (WORK, WORK))
    gold = (255, 206, 120)
    blades = recolor(load('enemies/hollow_prophet'), (150, 146, 140), gold, 1.15)
    blades = blades.resize((round(blades.width * 1.5), blades.height), Image.LANCZOS)
    paste(canvas, fit(blades, height=1130), (WORK / 2, 660))
    arms = recolor(load('enemies/sentinel_guardian'), (128, 124, 120), gold, 1.05)
    arms = arms.crop((0, round(arms.height * .52), round(arms.width * .42), arms.height))
    mirrored(canvas, fit(arms, height=470), 250, 930, 12)
    body = recolor(load('enemies/warden_axiom'), (196, 190, 178), gold, 1.1)
    paste(canvas, fit(body, height=1230), (WORK / 2, 640), 16)
    return canvas


def finish(canvas):
    """Trim, centre and shrink to the final square, as sharp as the drawn ships."""
    art = canvas.crop(canvas.getchannel('A').point(lambda a: 255 if a > 20 else 0).getbbox())
    scale = SIZE * .96 / max(art.size)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    art = art.filter(ImageFilter.UnsharpMask(1.2, 60, 2))
    result = Image.new('RGBA', (SIZE, SIZE))
    result.paste(art, ((SIZE - art.width) // 2, (SIZE - art.height) // 2))
    return result


HULLS = {'umbra': umbra, 'hive': hive, 'paragon': paragon}
HOSTILES = {'witness': witness}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=ROOT)
    out = parser.parse_args().out
    for folder, pictures in (('ships', HULLS), ('enemies', HOSTILES)):
        (out / folder).mkdir(parents=True, exist_ok=True)
        for name, build in pictures.items():
            finish(build()).save(out / folder / f'{name}.png', optimize=True)
            print('Wrote', name)


if __name__ == '__main__':
    main()

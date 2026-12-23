"""Cuts the game's sprites out of assets/source_sheets at full resolution, with clean soft edges.

    pip install -r requirements-art.txt
    python tools/extract_art.py [--out FOLDER]

The sheets have a dark checkerboard painted behind the art instead of transparency. Everything that looks like
the checkerboard and can be reached from the edge of a crop is removed; black outlines and glows there become
partly transparent, with the background's share taken out of their color. The inside of a ship is never touched.
Run tools/make_hostile_art.py afterwards for the sprites made from other sprites.
"""
import argparse
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1] / 'assets'
SHEETS = {'fleet': 'sci_fi_spaceship_sprite_sheet_designs', 'hostiles': 'futuristic_spacecraft_sprite_sheet_grid',
          'bosses': 'futuristic_spacecraft_lineup_showcase', 'effects': 'sci_fi_projectile_and_effect_sprites',
          'places': 'sci_fi_game_asset_collection_sheet', 'hud': 'sci_fi_game_hud_asset_sheet'}
DOME = 20, 112            # The middle of the shield dome within its crop.
LIFT = .8                 # Gamma: the sheets are painted dark, and space is darker still.
PAD = .02                 # Clear border around each square sprite, as a share of its size.
MARGIN = 5                # Brightness above the checkerboard that still counts as background,
DARK_MARGIN = 10          # and below it.
# sprite: (sheet, crop box, keep). 'square' centres the art in a square; 'tight' only trims it.
SPRITES = {
    'ships/rustwing': ('fleet', (10, 445, 236, 790), 'square'),
    'ships/viper': ('fleet', (244, 385, 498, 800), 'square'),
    'ships/bulwark': ('fleet', (806, 315, 1118, 815), 'square'),
    'ships/horizon': ('fleet', (1126, 210, 1424, 815), 'square'),
    'enemies/raider_scout': ('hostiles', (222, 200, 442, 530), 'square'),
    'enemies/raider_gunship': ('hostiles', (460, 120, 768, 530), 'square'),
    'enemies/missile_boat': ('hostiles', (800, 84, 1046, 535), 'square'),
    'enemies/mining_drone': ('hostiles', (96, 618, 330, 940), 'square'),
    'enemies/cutter_drone': ('hostiles', (358, 612, 622, 955), 'square'),
    'enemies/cult_interceptor': ('hostiles', (656, 595, 893, 970), 'square'),
    'enemies/cult_beamship': ('hostiles', (895, 532, 1112, 975), 'square'),
    'enemies/sentinel_guardian': ('hostiles', (1126, 570, 1358, 975), 'square'),
    'enemies/grim_voss': ('bosses', (10, 200, 378, 895), 'square'),
    'enemies/excavator_prime': ('bosses', (384, 205, 750, 905), 'square'),
    'enemies/hollow_prophet': ('bosses', (756, 210, 1104, 880), 'square'),
    'enemies/warden_axiom': ('bosses', (1100, 225, 1406, 885), 'square'),
    'environment/station': ('places', (470, 395, 834, 756), 'square'),
    'environment/derelict': ('places', (28, 360, 456, 740), 'square'),
    'environment/alien_ruin': ('places', (846, 398, 1204, 738), 'square'),
    'environment/beacon': ('places', (58, 745, 250, 1000), 'square'),
    'environment/wreck': ('places', (992, 80, 1392, 362), 'tight'),
    'environment/cache': ('places', (1236, 396, 1394, 504), 'square'),
    'environment/cargo_pod': ('places', (1236, 508, 1394, 618), 'square'),
    'environment/capsule': ('places', (1226, 632, 1398, 734), 'square'),
    'environment/nebula': ('places', (286, 760, 560, 1020), 'glow'),
    'environment/nebula_teal': ('places', (560, 760, 845, 1030), 'glow'),
    'environment/nebula_red': ('places', (845, 755, 1120, 1020), 'glow'),
    'environment/nebula_green': ('places', (1120, 760, 1420, 1030), 'glow'),
    'projectiles/laser': ('effects', (30, 180, 226, 246), 'streak'),
    'projectiles/kinetic': ('effects', (258, 184, 426, 242), 'row'),
    'projectiles/missile': ('effects', (452, 172, 684, 256), 'row'),
    'projectiles/plasma': ('effects', (712, 180, 872, 246), 'streak'),
    'projectiles/rail': ('effects', (902, 192, 1052, 234), 'streak'),
    'projectiles/void': ('effects', (1078, 168, 1430, 258), 'streak'),
    'projectiles/explosion_small': ('effects', (40, 378, 232, 590), 'glow'),
    'projectiles/explosion_large': ('effects', (276, 318, 646, 632), 'glow'),
    'projectiles/shield_hit': ('effects', (690, 372, 900, 594), 'dome'),
    'projectiles/gem': ('effects', (256, 782, 299, 847), 'gem'),
    'projectiles/mine': ('effects', (460, 726, 636, 898), 'square'),
    'projectiles/warp_burst': ('effects', (752, 650, 1226, 984), 'glow'),
}

# Gaps closed in on all sides that show the checkerboard: a point in each, in sheet coordinates.
HOLES = {
    'enemies/sentinel_guardian': [(1274, 725), (1209, 729), (1279, 738)],
    'enemies/grim_voss': [(70, 584), (311, 579), (322, 590)],
    'enemies/excavator_prime': [(523, 272), (473, 351), (479, 405), (487, 438)],
    'enemies/hollow_prophet': [(909, 289), (908, 314), (900, 333), (1015, 627), (852, 625), (859, 675), (997, 674)],
    'environment/station': [(706, 457), (580, 462), (557, 637), (723, 649), (608, 680), (666, 684)],
    'environment/derelict': [(317, 521), (305, 511), (291, 559), (318, 570)],
}
# Where flames and beams are: there, anything brighter than the background counts as glow.
GLOWS = {
    'ships/rustwing': [(90, 710, 160, 790)],
    'ships/viper': [(318, 710, 426, 800)],
    'ships/bulwark': [(870, 738, 1056, 815)],
    'ships/horizon': [(1186, 744, 1364, 815)],
    'enemies/raider_scout': [(284, 478, 380, 530)],
    'enemies/raider_gunship': [(522, 462, 706, 530)],
    'enemies/missile_boat': [(828, 464, 1018, 535)],
    'enemies/cult_interceptor': [(724, 906, 832, 970)],
    'enemies/cult_beamship': [(930, 912, 1076, 975)],
    'enemies/sentinel_guardian': [(1222, 906, 1262, 975)],
    'enemies/grim_voss': [(66, 786, 118, 850), (268, 786, 322, 850)],
    'enemies/hollow_prophet': [(884, 762, 976, 852)],
    'environment/beacon': [(104, 850, 136, 864), (168, 850, 200, 864)],
    'projectiles/kinetic': [(258, 184, 361, 242)],
    'projectiles/missile': [(452, 172, 561, 256)],
}


def flood(passable, seeds):
    """Every passable pixel connected to a seed (four neighbours)."""
    height, width = passable.shape
    seen = np.zeros_like(passable)
    queue = deque(zip(*np.nonzero(seeds & passable)))
    for y, x in queue:
        seen[y, x] = True
    while queue:
        y, x = queue.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < height and 0 <= nx < width and passable[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                queue.append((ny, nx))
    return seen


def grow(mask):
    padded = np.pad(mask, 1)
    return padded[1:-1, 1:-1] | padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]


def islands(mask):
    """Connected pieces of a mask, each as its own mask."""
    left = mask.copy()
    while left.any():
        seed = np.zeros_like(left)
        seed[np.unravel_index(np.argmax(left), left.shape)] = True
        piece = flood(left, seed)
        left &= ~piece
        yield piece


def unmix(rgb, low, high):
    """Color and opacity of a pixel painted over the background: dark ones as black, bright ones as light."""
    light = ((rgb - high - MARGIN) / (255 - high - MARGIN)).max(axis=2).clip(0, 1)
    dark = ((low - DARK_MARGIN - rgb.max(axis=2)) / (low - DARK_MARGIN)).clip(0, 1)
    alpha = np.maximum(light, dark)
    back = (low + high) / 2
    safe = np.maximum(alpha, 1 / 255)[..., None]
    color = ((rgb - back * (1 - safe)) / safe).clip(0, 255)
    color[dark > light] = 0
    return color, alpha


def cut(sheet, box, glow=False, holes=(), glows=()):
    rgb = np.asarray(sheet.crop(box), dtype=float)
    edge = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).mean(axis=1)
    low, high = np.percentile(edge, 4), np.percentile(edge, 96)
    color, alpha = unmix(rgb, low, high)
    if glow:
        alpha[rgb.max(axis=2) < high] = 0
        return np.dstack([color, alpha * 255])
    value, chroma = rgb.mean(axis=2), rgb.max(axis=2) - rgb.min(axis=2)
    back = (value > low - DARK_MARGIN) & (value < high + MARGIN) & (chroma < 14)
    seeds = np.zeros_like(back)
    seeds[0] = seeds[-1] = seeds[:, 0] = seeds[:, -1] = True
    for x, y in holes:
        seeds[y - box[1], x - box[0]] = True
    # Flood through openings at least three pixels wide, so that nothing leaks through a thin spot in an outline,
    # then creep back up to the art.
    outside = flood(back & ~grow(~back), seeds)
    for _ in range(2):
        outside |= grow(outside) & back
    # Specks left from the background's own noise.
    for piece in islands(~outside):
        if piece.sum() < 12 or alpha[piece].max() < .3:
            outside |= piece
    # Glow reaches in from outside until it meets the outline or its own white-hot core.
    shine = np.zeros_like(back)
    for left, top, right, bottom in glows:
        shine[top - box[1]:bottom - box[1], left - box[0]:right - box[0]] = True
    shine &= value > low - DARK_MARGIN
    soft = flood(shine | outside, outside) & ~outside
    soft |= grow(outside) & ~outside
    rgb = 255 * (rgb / 255) ** LIFT
    out = np.dstack([rgb, np.full(value.shape, 255.)])
    out[soft] = np.dstack([color, alpha * 255])[soft]
    out[outside] = 0
    return out


def fit(pixels, how):
    image = Image.fromarray(pixels.round().astype('uint8'), 'RGBA')
    if how == 'glow':
        return image
    if how == 'dome':                    # The middle of the dome in the middle of the picture, so it turns about the ship.
        sprite = Image.new('RGBA', (380, 380))
        sprite.paste(image, (190 - DOME[0], 190 - DOME[1]))
        return sprite
    if how == 'gem':                     # Grey, for the game to color.
        shade = image.getchannel('G')
        image = Image.merge('RGBA', (shade, shade, shade, image.getchannel('A').point(lambda a: 0 if a < 110 else min(255, a * 2))))
    seen = image.getchannel('A').point(lambda a: 255 if a > 12 else 0).getbbox()
    image = image.crop(seen)
    if how == 'tight':
        return image
    width, height = image.size
    if how in ('row', 'streak'):                     # Projectiles keep their shape; the game scales them by length.
        size = width + 4, height + 4
    else:
        size = (round(max(width, height) * (1 + 2 * PAD)),) * 2
    sprite = Image.new('RGBA', size)
    sprite.paste(image, ((size[0] - width) // 2, (size[1] - height) // 2))
    return sprite


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=ROOT)
    out = parser.parse_args().out
    sheets = {key: Image.open(ROOT / 'source_sheets' / f'{name}.png').convert('RGB') for key, name in SHEETS.items()}
    for name, (sheet, box, how) in SPRITES.items():
        sprite = fit(cut(sheets[sheet], box, how in ('glow', 'streak', 'gem', 'dome'), HOLES.get(name, ()), GLOWS.get(name, ())), how)
        path = out / f'{name}.png'
        path.parent.mkdir(parents=True, exist_ok=True)
        sprite.save(path, optimize=True)
        if name == 'projectiles/laser':  # Hostile lasers are red, yours blue.
            red, green, blue, alpha = sprite.split()
            Image.merge('RGBA', (green, red.point(lambda v: v * 3 // 4 + 40), red, alpha)).save(out / 'projectiles/laser_blue.png', optimize=True)
        if name == 'projectiles/plasma':
            red, green, blue, alpha = sprite.split()
            red = Image.eval(blue, lambda v: v * 7 // 10)
            sprite = Image.merge('RGBA', (ImageChops.lighter(red, sprite.getchannel('R')), green, blue, alpha))
            sprite.save(path, optimize=True)
        print(name, *sprite.size)


if __name__ == '__main__':
    main()

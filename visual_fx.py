"""HD presentation layer: deep-space backdrops, soft stars, additive glow and particles.

Everything in this module is cosmetic. It never touches the shared ``random``
stream that saves record (each generator here owns a private RNG), never
changes gameplay state, and draws in physical pixels on the density-aware
Canvas so glows and stars stay smooth at 1440p and 4K instead of being
upscaled from 1280x720.

Graphics quality controls the cost: Performance keeps the static backdrop
but halves particle counts.
"""
import math
import random
from collections import OrderedDict
from pathlib import Path

import pygame

LOGICAL_W, LOGICAL_H = 1280, 720
BACKDROP_MARGIN = 1.12        # backdrop is larger than the view so it can drift (parallax)
GLOW_CACHE_BYTES = 64 * 1024 * 1024
MAX_PARTICLES = 900
EFFECT_ART = Path(__file__).resolve().parent / 'assets' / 'projectiles'
DOME_SCALE = 190 / 87          # The shield picture's half-width over the dome's own radius.
BLOOM_CUT = 172               # Brightness (0-255) above which light spills over.
BLOOM_STRENGTH = 235
BLOOM_SCALE = 8               # The blur is worked out at an eighth of the size,
BLOOM_TILE = 20               # and added in tiles of this many of those pixels.
BLOOM_MAX_WIDTH = 2560        # At 4K it would cost too much of a frame.

# (primary cloud, secondary cloud, starlight) per system hazard.
HAZARD_PALETTES = {
    'Clear': ((30, 52, 112), (64, 36, 100), (170, 200, 255)),
    'Nebula': ((104, 46, 150), (26, 100, 150), (220, 170, 255)),
    'Asteroid Belt': ((118, 78, 46), (50, 62, 108), (255, 214, 168)),
    'Radiation': ((104, 132, 36), (138, 62, 28), (226, 255, 160)),
    'Ancient Signal': ((26, 118, 118), (136, 108, 44), (170, 255, 240)),
    'Gravity Wells': ((120, 48, 22), (58, 40, 52), (255, 170, 110)),
}
CLOUD_STRENGTH = {'Clear': .55, 'Nebula': .8, 'Asteroid Belt': .42, 'Radiation': .4, 'Ancient Signal': .5}
CLOUD_CAP = {'Clear': 22, 'Nebula': 34, 'Asteroid Belt': 26, 'Radiation': 26, 'Ancient Signal': 26}
STAR_TINTS = ((255, 255, 255), (200, 220, 255), (170, 196, 255), (255, 236, 200), (255, 210, 170))
PLANET_KINDS = {
    'gas': ((196, 150, 104), (120, 70, 50), (255, 200, 150)),
    'ice': ((150, 196, 224), (60, 96, 150), (170, 220, 255)),
    'rock': ((150, 120, 104), (70, 56, 52), (200, 190, 255)),
    'ocean': ((60, 120, 190), (30, 70, 60), (140, 200, 255)),
}
FACTION_ENGINE = {
    'raider': (255, 140, 60), 'missile': (255, 140, 60), 'grim': (255, 120, 50),
    'mining': (255, 214, 90), 'cutter': (255, 214, 90), 'drone': (255, 214, 90), 'excavator': (255, 200, 80),
    'cult': (230, 90, 255), 'hollow': (220, 80, 255),
    'sentinel': (90, 255, 230), 'warden': (110, 255, 240),
    'ashen': (255, 110, 40), 'stoker': (255, 120, 40), 'witness': (255, 214, 140),
}
CIVILIAN_ENGINE = {'union': (130, 190, 255), 'helix': (100, 255, 220), 'belt': (255, 190, 100)}
PLAYER_ENGINE = (110, 185, 255)


def density_of(surface):
    return getattr(surface, 'density', 1)


def effects_level(quality):
    return 1 if quality == 'performance' else 2


def engine_color(kind):
    faction = kind.rpartition('_')[2]
    if faction in CIVILIAN_ENGINE:
        return CIVILIAN_ENGINE[faction]
    return next((color for prefix, color in FACTION_ENGINE.items() if kind.startswith(prefix)), (255, 160, 90))


REDUCED = {'flashes': False}


def set_reduced_flashes(on):
    """Accessibility: draw explosions, hits and muzzles without their bright flash."""
    REDUCED['flashes'] = bool(on)


def flashes_reduced():
    return REDUCED['flashes']


def scaled(color, amount):
    return tuple(max(0, min(255, int(c * amount))) for c in color)


# ----------------------------------------------------------------------
# Cached sprites
# ----------------------------------------------------------------------
class SpriteCache:
    def __init__(self, limit=GLOW_CACHE_BYTES):
        self.items = OrderedDict()
        self.bytes = 0
        self.limit = limit

    def get(self, key, build):
        image = self.items.get(key)
        if image is not None:
            self.items.move_to_end(key)
            return image
        image = build()
        cost = image.get_pitch() * image.get_height()
        while self.items and self.bytes + cost > self.limit:
            _, old = self.items.popitem(last=False)
            self.bytes -= old.get_pitch() * old.get_height()
        self.items[key] = image
        self.bytes += cost
        return image


SPRITES = SpriteCache()


def build_glow(radius, color, falloff):
    """Black-backed radial gradient for BLEND_ADD: bright centre, zero at the rim."""
    size = radius * 2 + 2
    image = pygame.Surface((size, size))
    image.fill((0, 0, 0))
    steps = max(3, min(radius, 48))
    centre = (size / 2, size / 2)
    for i in range(steps, 0, -1):
        k = (1 - (i - .5) / steps) ** falloff
        pygame.draw.circle(image, scaled(color, k), centre, radius * i / steps)
    return image


def glow_sprite(radius, color, falloff=2.0):
    color = tuple(color)[:3]  # palette colors are mutable pygame.Color objects
    return SPRITES.get(('glow', radius, color, falloff), lambda: build_glow(radius, color, falloff))


def build_smoke(radius):
    size = radius * 2 + 2
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    steps = max(3, min(radius, 32))
    for i in range(steps, 0, -1):
        k = (1 - (i - .5) / steps) ** 1.6
        pygame.draw.circle(image, (34, 36, 44, int(150 * k)), (size / 2, size / 2), radius * i / steps)
    return image


def quantize_radius(radius):
    if radius > 64:
        return radius // 8 * 8
    if radius > 24:
        return radius // 4 * 4
    if radius > 8:
        return radius // 2 * 2
    return max(1, radius)


def add_glow(surface, pos, radius, color, intensity=1.0, falloff=2.0):
    """Additive soft light at a logical position, rendered at the surface's real density."""
    d = density_of(surface)
    r = quantize_radius(max(1, round(radius * d)))
    # Fades and many colours would otherwise mint a new sprite per frame: quantize
    # intensity to 16 levels and colour channels to 16 steps.
    q = round(max(0.0, min(1.0, intensity)) * 16) / 16
    col = tuple(min(255, int(c * q)) // 16 * 16 for c in tuple(color)[:3])
    if not any(col):
        return
    image = glow_sprite(r, col, falloff)
    pygame.Surface.blit(surface, image, (round(pos[0] * d - r - 1), round(pos[1] * d - r - 1)),
                        special_flags=pygame.BLEND_ADD)


def add_smoke(surface, pos, radius, alpha):
    d = density_of(surface)
    r = quantize_radius(max(2, round(radius * d)))
    image = SPRITES.get(('smoke', r), lambda: build_smoke(r))
    image.set_alpha(max(0, min(255, int(alpha))))
    pygame.Surface.blit(surface, image, (round(pos[0] * d - r - 1), round(pos[1] * d - r - 1)))


def turned_art(name, radius, angle):
    """Painted light from assets/projectiles on black, for BLEND_ADD: turned and scaled."""
    source = SPRITES.get(('art', name), lambda: pygame.image.load(EFFECT_ART / f'{name}.png').convert_alpha())
    scale = radius * 2 / max(source.get_size())
    image = pygame.transform.rotozoom(source, angle, scale)
    result = pygame.Surface(image.get_size())
    result.blit(image, (0, 0))
    return result


def light_art(name, radius, angle, level):
    """The same at one of its brightness levels. Turning is slow, so the turned picture is kept for the other levels."""
    image = SPRITES.get(('turned', name, radius, angle), lambda: turned_art(name, radius, angle))
    if level < 1:
        image = image.copy()
        image.fill((round(255 * level),) * 3, special_flags=pygame.BLEND_RGB_MULT)
    return image


def add_art(surface, pos, name, radius, angle=0.0, intensity=1.0):
    """Painted light at a logical position. ``angle`` is in screen degrees, like a ship's."""
    d = density_of(surface)
    r = quantize_radius(max(4, round(radius * d)))
    level = round(max(0.0, min(1.0, intensity)) * 12) / 12
    if not level:
        return
    turn = round(-angle / 6) * 6 % 360
    image = SPRITES.get(('art', name, r, turn, level), lambda: light_art(name, r, turn, level))
    pygame.Surface.blit(surface, image, (round(pos[0] * d - image.get_width() / 2), round(pos[1] * d - image.get_height() / 2)),
                        special_flags=pygame.BLEND_ADD)


def build_spark(dx, dy, width, color):
    image = pygame.Surface((abs(dx) + width * 2, abs(dy) + width * 2))
    start = (width if dx >= 0 else width - dx, width if dy >= 0 else width - dy)
    pygame.draw.aaline(image, color, start, (start[0] + dx, start[1] + dy), width)
    return image


def add_spark(surface, head, tail, color, intensity):
    """A short streak of light, added to what is behind it."""
    d = density_of(surface)
    width = max(1, round(d * 1.2))
    dx, dy = (round((b - a) * d / 3) * 3 for a, b in zip(head, tail))
    col = tuple(int(c * intensity) // 16 * 16 for c in tuple(color)[:3])
    image = SPRITES.get(('spark', dx, dy, width, col), lambda: build_spark(dx, dy, width, col))
    pygame.Surface.blit(surface, image, (round(head[0] * d + min(0, dx) - width), round(head[1] * d + min(0, dy) - width)),
                        special_flags=pygame.BLEND_ADD)


def bloom(surface, quality='native'):
    """Bright lights spill over: a blurred copy of what is brighter than BLOOM_CUT is added to the picture.

    Only the parts of the screen that have such lights are worked on, which in space is usually less than half.
    """
    columns, rows = (n // BLOOM_SCALE for n in surface.get_size())
    if quality == 'performance' or surface.get_width() > BLOOM_MAX_WIDTH:
        return
    whole = surface.subsurface((0, 0, columns * BLOOM_SCALE, rows * BLOOM_SCALE))
    small = pygame.transform.smoothscale(whole, (columns, rows))
    small.fill((BLOOM_CUT,) * 3, special_flags=pygame.BLEND_RGB_SUB)
    wide = pygame.transform.smoothscale(pygame.transform.smoothscale(small, (columns // 4, rows // 4)), (columns, rows))
    small.blit(wide, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    small.fill((BLOOM_STRENGTH,) * 3, special_flags=pygame.BLEND_RGB_MULT)
    light = pygame.Surface((columns + 4, rows + 4))      # A dark border, so that every tile has surroundings.
    light.blit(small, (2, 2))
    light.set_colorkey((0, 0, 0))
    edge = 2 * BLOOM_SCALE        # Lined up so that light spreads evenly to both sides.
    for y in range(0, rows, BLOOM_TILE):
        for x in range(0, columns, BLOOM_TILE):
            width, height = min(BLOOM_TILE, columns - x), min(BLOOM_TILE, rows - y)
            source = light.subsurface((x, y, width + 4, height + 4))
            if not source.get_bounding_rect().w:
                continue
            # smoothscale steps through one pixel fewer than the source has; at this size that is exactly
            # BLOOM_SCALE a pixel, so neighbouring tiles meet without a seam.
            image = pygame.transform.smoothscale(source, ((width + 3) * BLOOM_SCALE, (height + 3) * BLOOM_SCALE))
            pygame.Surface.blit(surface, image, (x * BLOOM_SCALE, y * BLOOM_SCALE),
                                (edge, edge, width * BLOOM_SCALE, height * BLOOM_SCALE), pygame.BLEND_RGB_ADD)


def engine_glow(surface, centre, angle, offset, size, color, intensity, flicker=1.0):
    """Exhaust plume behind a ship facing ``angle`` degrees (screen coordinates)."""
    if intensity <= 0:
        return
    rad = math.radians(angle)
    back = (-math.cos(rad), -math.sin(rad))
    base = (centre[0] + back[0] * offset, centre[1] + back[1] * offset)
    tail = (base[0] + back[0] * size * .9, base[1] + back[1] * size * .9)
    add_glow(surface, tail, size * 1.25 * (.8 + .4 * flicker), color, .32 * intensity)
    add_glow(surface, base, size * 1.5, color, .5 * intensity)
    add_glow(surface, base, size * .55, (255, 255, 255), .75 * intensity * flicker)


# ----------------------------------------------------------------------
# Procedural backdrop
# ----------------------------------------------------------------------
def fractal(rng, size, cells, octaves, persistence):
    """Smooth fractal value noise (grayscale) built entirely from pygame scaling and blending."""
    width, height = size
    result = pygame.Surface(size)
    result.fill((0, 0, 0))
    weights = [persistence ** o for o in range(octaves)]
    total = sum(weights)
    for octave, weight in enumerate(weights):
        cw, ch = cells[0] * 2 ** octave, cells[1] * 2 ** octave
        small = pygame.Surface((cw + 2, ch + 2))
        for y in range(ch + 2):
            for x in range(cw + 2):
                v = rng.randint(0, 255)
                small.set_at((x, y), (v, v, v))
        # Two bilinear passes soften the creases of single-step upscaling.
        mid = pygame.transform.smoothscale(small, ((cw + 2) * 4, (ch + 2) * 4))
        layer = pygame.transform.smoothscale(mid, (round(width * (cw + 2) / cw), round(height * (ch + 2) / ch)))
        level = round(255 * weight / total)
        layer.fill((level, level, level), special_flags=pygame.BLEND_MULT)
        ox = round(layer.get_width() / (cw + 2) * rng.uniform(.3, 1.2))
        oy = round(layer.get_height() / (ch + 2) * rng.uniform(.3, 1.2))
        result.blit(layer, (-ox, -oy), special_flags=pygame.BLEND_ADD)
    return result


def shape(surface, threshold, doublings):
    """Contrast: subtract a floor, then double the remainder ``doublings`` times."""
    surface.fill((threshold,) * 3, special_flags=pygame.BLEND_SUB)
    for _ in range(doublings):
        surface.blit(surface.copy(), (0, 0), special_flags=pygame.BLEND_ADD)
    return surface


def tint(surface, color):
    surface.fill(tuple(max(0, min(255, int(c))) for c in color), special_flags=pygame.BLEND_MULT)
    return surface


def antialiased_disc(diameter, inside, outside):
    big = pygame.Surface((diameter * 2, diameter * 2))
    big.fill(outside)
    pygame.draw.circle(big, inside, (diameter, diameter), diameter)
    return pygame.transform.smoothscale(big, (diameter, diameter))


def wrap_sphere(texture, diameter):
    """Bend a flat square texture around a ball seen from outside: detail crowds together towards the edge."""
    middle, side = diameter / 2, texture.get_width()
    across = pygame.Surface((diameter, side))
    for x in range(diameter):
        at = .5 + math.asin(max(-1, min(1, (x + .5 - middle) / middle))) / math.pi
        across.blit(texture, (x, 0), (min(side - 1, int(at * side)), 0, 1, side))
    ball = pygame.Surface((diameter, diameter))
    for y in range(diameter):
        high = (y + .5 - middle) / middle
        half = math.sqrt(max(0, 1 - high * high)) * middle
        row = across.subsurface((0, min(side - 1, int((.5 + math.asin(high) / math.pi) * side)), diameter, 1))
        ball.blit(pygame.transform.scale(row, (max(1, round(half * 2)), 1)), (round(middle - half), y))
    return ball


def add_craters(texture, rng, count):
    side = texture.get_width()
    for _ in range(count):
        r = side * rng.uniform(.012, .055) * rng.uniform(.5, 1)
        x, y = rng.uniform(0, side), rng.uniform(.12, .88) * side
        size = max(4, round(r * 2.6))
        for color, reach, shift, flag in (((26, 24, 22), 1.18, 0, pygame.BLEND_ADD), ((44, 42, 40), 1.0, .08, pygame.BLEND_SUB)):
            big = pygame.Surface((size * 4, size * 4))
            pygame.draw.circle(big, color, (size * (2 + shift),) * 2, size * reach / 2.6 * 4)
            texture.blit(pygame.transform.smoothscale(big, (size, size)), (x - size / 2, y - size / 2), special_flags=flag)


def planet_texture(rng, kind, side):
    """The flat surface of a planet, in color."""
    bright, dark, _ = PLANET_KINDS[kind]
    if kind == 'gas':                   # Bands of cloud, some of them torn.
        texture = shape(fractal(rng, (side, side), (1, 9), 5, .62), 62, 1)
        texture.blit(tint(shape(fractal(rng, (side, side), (3, 14), 5, .6), 96, 1), (120, 120, 120)), (0, 0), special_flags=pygame.BLEND_ADD)
    else:
        texture = shape(fractal(rng, (side, side), (4, 4), 6, .62), 84, 1)
    tint(texture, bright)
    texture.fill(scaled(dark, .5), special_flags=pygame.BLEND_ADD)
    if kind == 'ocean':
        land = shape(fractal(rng, (side, side), (3, 3), 6, .55), 128, 3)
        texture.blit(tint(land, (70, 62, 20)), (0, 0), special_flags=pygame.BLEND_ADD)
        texture.blit(tint(land.copy(), (150, 150, 255)), (0, 0), special_flags=pygame.BLEND_SUB)
    if kind == 'rock':
        add_craters(texture, rng, 46)
    if kind in ('ocean', 'ice'):        # Weather.
        clouds = shape(fractal(rng, (side, side), (3, 6), 6, .62), 122, 2)
        texture.blit(tint(clouds, (150, 156, 164)), (0, 0), special_flags=pygame.BLEND_ADD)
    return texture


def planet_rings(rng, radius, color):
    """(a tilted ring system, the half of it that is in front of the planet), centred, with alpha."""
    outer, size = radius * 2.15, 1024
    flat = pygame.Surface((size, size), pygame.SRCALPHA)
    flat.fill((*color, 0))
    steps, inner = 90, .60
    for i in range(steps):              # From the outside in; each circle replaces what is inside it.
        share = 1 - i / steps * (1 - inner)
        gap = .79 < share < .815
        alpha = 0 if gap else int(105 * rng.uniform(.45, 1) * min(1, (1 - share) * 14 + .2))
        pygame.draw.circle(flat, (*scaled(color, rng.uniform(.75, 1)), alpha), (size / 2, size / 2), size / 2 * share)
    pygame.draw.circle(flat, (*color, 0), (size / 2, size / 2), size / 2 * inner)
    flat = pygame.transform.smoothscale(flat, (round(outer * 2), round(outer * 2 * rng.uniform(.2, .34))))
    near = flat.copy()
    near.fill((*color, 0), (0, 0, near.get_width(), near.get_height() // 2))
    angle = rng.uniform(-28, 28)
    return [pygame.transform.rotozoom(part, angle, 1) for part in (flat, near)]


def draw_planet(target, rng, centre, radius, light, cloud_color, kind=None):
    kind = kind or rng.choice(sorted(PLANET_KINDS))
    atmosphere = PLANET_KINDS[kind][2]
    diameter = radius * 2
    rings = planet_rings(rng, radius, scaled(atmosphere, .8)) if kind == 'gas' and rng.random() < .6 else None
    if rings:
        target.blit(rings[0], rings[0].get_rect(center=centre))
    texture = wrap_sphere(planet_texture(rng, kind, min(720, max(128, round(diameter * 1.2)))), diameter)
    # Sphere lighting: concentric discs brightening toward the lit limb.
    shade = pygame.Surface((diameter, diameter))
    shade.fill((0, 0, 0))
    lx, ly = light
    focus = (radius + lx * radius * .62, radius + ly * radius * .62)
    steps = 96
    for i in range(steps, 0, -1):
        v = int(218 * (1 - (i / steps) ** 1.8) ** 1.3)
        pygame.draw.circle(shade, (v, v, v), focus, radius * 1.56 * i / steps)
    texture.blit(shade, (0, 0), special_flags=pygame.BLEND_MULT)
    # Air catches the light along the lit edge.
    air = pygame.Surface((diameter, diameter))
    air.fill(scaled(atmosphere, .85))
    inner = round(diameter * .96)
    soft = pygame.Surface((diameter, diameter))
    soft.fill((255, 255, 255))
    for i in range(10):
        size = round(diameter - (diameter - inner) * i / 9 * 2)
        level = round(255 * (1 - i / 9) ** 1.6)
        pygame.draw.circle(soft, (level,) * 3, (radius, radius), size / 2)
    air.blit(pygame.transform.smoothscale(soft, (diameter, diameter)), (0, 0), special_flags=pygame.BLEND_MULT)
    air.blit(shade, (0, 0), special_flags=pygame.BLEND_MULT)
    texture.blit(air, (0, 0), special_flags=pygame.BLEND_ADD)
    texture.blit(antialiased_disc(diameter, (255, 255, 255), (0, 0, 0)), (0, 0), special_flags=pygame.BLEND_MULT)
    top_left = (round(centre[0] - radius), round(centre[1] - radius))
    # The night side hides the clouds and stars behind it.
    target.blit(antialiased_disc(diameter, (0, 0, 0), (255, 255, 255)), top_left, special_flags=pygame.BLEND_MULT)
    target.blit(texture, top_left, special_flags=pygame.BLEND_ADD)
    halo = round(radius * 1.12)
    rim = (centre[0] + lx * radius * .18, centre[1] + ly * radius * .18)
    target.blit(build_glow(halo, scaled(atmosphere, .22), 3.2),
                (round(rim[0] - halo - 1), round(rim[1] - halo - 1)), special_flags=pygame.BLEND_ADD)
    if rings:                           # Only over the planet: the rest is there already.
        front = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
        front.fill((*scaled(atmosphere, .8), 0))
        front.blit(rings[1], rings[1].get_rect(center=(radius, radius)))
        disc = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
        disc.fill((255, 255, 255, 0))
        pygame.draw.circle(disc, (255, 255, 255, 255), (radius, radius), radius - 1)
        front.blit(disc, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        target.blit(front, top_left)


def build_backdrop(size, density, hazard, seed, planets=True):
    width, height = size
    rng = random.Random(f'backdrop:{seed}:{hazard}')
    primary, secondary, starlight = HAZARD_PALETTES.get(hazard, HAZARD_PALETTES['Clear'])
    strength = CLOUD_STRENGTH.get(hazard, .45)
    work = (min(width, 1024), max(1, round(height * min(width, 1024) / width)))
    mask = shape(fractal(rng, work, (2, 1), 3, .5), 96, 2)
    clouds = shape(fractal(rng, work, (3, 2), 6, .56), 104, 1)
    clouds.blit(mask, (0, 0), special_flags=pygame.BLEND_MULT)
    tint(clouds, scaled(primary, strength * 1.6))
    wisps = shape(fractal(rng, work, (5, 3), 6, .6), 118, 1)
    wisps.blit(mask, (0, 0), special_flags=pygame.BLEND_MULT)
    tint(wisps, scaled(secondary, strength * 1.3))
    sky = pygame.Surface(work)
    sky.fill((3, 4, 10))
    sky.blit(clouds, (0, 0), special_flags=pygame.BLEND_ADD)
    sky.blit(wisps, (0, 0), special_flags=pygame.BLEND_ADD)
    dust = shape(fractal(rng, work, (6, 3), 5, .62), 140, 2)
    tint(dust, (16, 16, 20))
    sky.blit(dust, (0, 0), special_flags=pygame.BLEND_SUB)
    # Keep every system's clouds a backdrop: cap their average brightness.
    brightest = max(pygame.transform.average_color(sky)[:3])
    cap = CLOUD_CAP.get(hazard, 24)
    if brightest > cap:
        level = int(255 * cap / brightest)
        sky.fill((level, level, level), special_flags=pygame.BLEND_MULT)
    image = pygame.transform.smoothscale(sky, size)
    # A distant sun washes one side of the view with soft light.
    sun = (rng.choice((-.08, 1.08)) * width, rng.uniform(.0, 1.0) * height)
    sun_radius = round(height * rng.uniform(.55, .8))
    image.blit(build_glow(sun_radius, scaled(starlight, .16), 2.4),
               (round(sun[0] - sun_radius - 1), round(sun[1] - sun_radius - 1)), special_flags=pygame.BLEND_ADD)
    # Far stars are baked in: dense, faint, colour-tinted, softly round at any density.
    stars = int((width / density) * (height / density) / 620)
    for _ in range(stars):
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        b = rng.random() ** 3.2
        color = scaled(rng.choice(STAR_TINTS), .25 + .75 * b)
        r = max(1, round(density * (.45 + 1.1 * b)))
        if r == 1:
            image.set_at((int(x), int(y)), color)
        else:
            image.blit(glow_sprite(r, color, 1.6), (round(x - r - 1), round(y - r - 1)), special_flags=pygame.BLEND_ADD)
    for _ in range(max(1, stars // 180)):   # a few bright stars with halos
        x, y = rng.uniform(0, width), rng.uniform(0, height)
        color = rng.choice(STAR_TINTS)
        halo = max(3, round(density * rng.uniform(5, 9)))
        image.blit(glow_sprite(halo, scaled(color, .45), 3.0), (round(x - halo - 1), round(y - halo - 1)), special_flags=pygame.BLEND_ADD)
        core = max(1, round(density * 1.4))
        image.blit(glow_sprite(core, color, 1.2), (round(x - core - 1), round(y - core - 1)), special_flags=pygame.BLEND_ADD)
    planet = rng.random() < .6
    if planet and planets:
        radius = round(height * rng.uniform(.13, .26))
        corner_x = rng.choice((rng.uniform(.06, .3), rng.uniform(.7, .94)))
        centre = (width * corner_x, height * rng.uniform(.15, .85))
        lx, ly = sun[0] - centre[0], sun[1] - centre[1]
        length = math.hypot(lx, ly) or 1
        draw_planet(image, rng, centre, radius, (lx / length, ly / length), primary)
    # The vignette is baked into the sky (not the whole frame) so it costs nothing per
    # frame and never dims ships, sites or the HUD.
    image.blit(vignette(size), (0, 0), special_flags=pygame.BLEND_MULT)
    return image


TITLE_CACHE = {}


def title_backdrop(size, density):
    """Main-menu sky: a fixed nebula with a large lit planet behind the hero ship."""
    image = TITLE_CACHE.get(size)
    if image is None:
        image = build_backdrop(size, density, 'Nebula', 31337, planets=False)
        rng = random.Random('title-planet')
        # Lit from the upper right so the title side of the planet stays in shadow.
        draw_planet(image, rng, (440 * density, 455 * density), round(215 * density), (.62, -.78), (104, 46, 150), 'ocean')
        TITLE_CACHE.clear()
        TITLE_CACHE[size] = image
    return image


class Backdrop:
    """Per-system sky, cached for the current and previous system at the current resolution."""
    def __init__(self):
        self.cache = OrderedDict()

    def image(self, size, density, hazard, seed):
        key = (size, hazard, seed)
        image = self.cache.get(key)
        if image is None:
            image = build_backdrop(size, density, hazard, seed)
            self.cache[key] = image
            while len(self.cache) > 2:
                self.cache.popitem(last=False)
        else:
            self.cache.move_to_end(key)
        return image

    def draw(self, surface, camera, world_size, hazard, seed):
        width, height = surface.get_size()
        size = (round(width * BACKDROP_MARGIN), round(height * BACKDROP_MARGIN))
        image = self.image(size, density_of(surface), hazard, seed)
        fx = min(1, max(0, camera[0] / max(1, world_size[0] - LOGICAL_W)))
        fy = min(1, max(0, camera[1] / max(1, world_size[1] - LOGICAL_H)))
        pygame.Surface.blit(surface, image, (-round((size[0] - width) * fx), -round((size[1] - height) * fy)))


def vignette(size, strength=.5):
    small = pygame.Surface((96, 54))
    for y in range(54):
        for x in range(96):
            dx, dy = (x - 47.5) / 47.5, (y - 26.5) / 26.5
            v = int(255 * (1 - strength * min(1, (dx * dx + dy * dy) / 2) ** 1.3))
            small.set_at((x, y), (v, v, v))
    return pygame.transform.smoothscale(small, size)


# ----------------------------------------------------------------------
# Particles
# ----------------------------------------------------------------------
class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'life', 'max_life', 'size', 'grow', 'color', 'kind', 'drag', 'layer', 'angle')

    def __init__(self, x, y, vx, vy, life, size, color, kind, grow=0.0, drag=0.0, layer=1, angle=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.size, self.grow, self.color, self.kind, self.drag, self.layer = size, grow, color, kind, drag, layer
        self.angle = angle


class ParticleField:
    """Short-lived cosmetic particles: exhaust, sparks, explosions. Never saved."""
    def __init__(self):
        self.items = []
        self.rng = random.Random(90210)
        self.time = 0.0
        self.level = 2

    def clear(self):
        self.items = []

    def add(self, *args, **kwargs):
        if len(self.items) < MAX_PARTICLES:
            self.items.append(Particle(*args, **kwargs))

    def update(self, dt):
        self.time += dt
        alive = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.drag:
                fade = max(0.0, 1 - p.drag * dt)
                p.vx *= fade
                p.vy *= fade
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.items = alive

    def count(self, n):
        return max(1, int(n * (1 if self.level >= 2 else .5)))

    # Emitters ----------------------------------------------------------
    def exhaust(self, pos, angle, offset, color, amount=1.0):
        rng = self.rng
        rad = math.radians(angle)
        back = (-math.cos(rad), -math.sin(rad))
        x, y = pos[0] + back[0] * offset, pos[1] + back[1] * offset
        speed = rng.uniform(60, 120)
        self.add(x + rng.uniform(-3, 3), y + rng.uniform(-3, 3),
                 back[0] * speed + rng.uniform(-14, 14), back[1] * speed + rng.uniform(-14, 14),
                 rng.uniform(.22, .42) * amount, rng.uniform(5, 8), color, 'glow', grow=.6, drag=2.5, layer=0)

    def impact(self, pos, color, strength=1.0):
        rng = self.rng
        if not flashes_reduced():
            self.add(pos[0], pos[1], 0, 0, .14, 16 * strength, color, 'glow', grow=.8)
        for _ in range(self.count(7 * strength)):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(140, 380)
            self.add(pos[0], pos[1], math.cos(a) * s, math.sin(a) * s, rng.uniform(.12, .3), 2, color, 'spark', drag=4)

    def muzzle(self, pos, angle, color):
        if flashes_reduced():
            return
        rad = math.radians(angle)
        self.add(pos[0], pos[1], math.cos(rad) * 60, math.sin(rad) * 60, .08, 13, color, 'glow', grow=.4)

    def shield_hit(self, centre, hit, radius, velocity=(0, 0)):
        """The shield lights up on the side of the ship that was hit, and moves with it."""
        if flashes_reduced():
            return
        angle = math.degrees(math.atan2(hit[1] - centre[1], hit[0] - centre[0]))
        self.add(centre[0], centre[1], velocity[0], velocity[1], .24, radius * DOME_SCALE, 'shield_hit', 'art', angle=angle)

    def arrival(self, pos):
        """Coming out of a jump."""
        if not flashes_reduced():
            self.add(pos[0], pos[1], 0, 0, .8, 120, 'warp_burst', 'art', grow=.9)
            self.add(pos[0], pos[1], 0, 0, .3, 90, (150, 190, 255), 'glow', grow=.5)

    def explosion(self, pos, size, color):
        rng = self.rng
        x, y = pos
        calm, spark = flashes_reduced(), scaled(color, .6)
        if calm:
            color = scaled(color, .16)     # Puffs overlap and add up.
        else:
            self.add(x, y, 0, 0, .16, size * 2.2, (255, 236, 200), 'glow', grow=.25)
            self.add(x, y, 0, 0, .55, size * 1.5, 'explosion_large' if size > 26 else 'explosion_small', 'art', grow=.7,
                     angle=rng.uniform(0, 360))
        self.add(x, y, 0, 0, .55, size * 1.7, color if calm else scaled(color, .5), 'glow', grow=.6)
        self.add(x, y, 0, 0, .5, size * .6, (120, 105, 85) if calm else (255, 220, 170), 'ring', grow=4.2)
        for _ in range(self.count(10 + size / 4)):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(20, 90) * size / 34
            self.add(x + math.cos(a) * size * .3, y + math.sin(a) * size * .3, math.cos(a) * s, math.sin(a) * s,
                     rng.uniform(.35, .75), rng.uniform(.4, .75) * size, color if calm else scaled(color, .4), 'glow', grow=.9, drag=1.6)
        for _ in range(self.count(18 + size / 2)):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(160, 520) * (.7 + size / 120)
            self.add(x, y, math.cos(a) * s, math.sin(a) * s, rng.uniform(.25, .7), 2,
                     spark if calm else rng.choice(((255, 230, 170), color, (255, 180, 90))), 'spark', drag=2.2)
        for _ in range(self.count(6 + size / 8)):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(10, 45)
            self.add(x, y, math.cos(a) * s, math.sin(a) * s, rng.uniform(.9, 1.8), rng.uniform(.35, .6) * size,
                     (0, 0, 0), 'smoke', grow=1.2, drag=.8, layer=0)

    # Drawing -------------------------------------------------------------
    def draw(self, surface, camera, layer):
        cx, cy = camera[0], camera[1]
        for p in self.items:
            if p.layer != layer:
                continue
            t = p.life / p.max_life
            sx, sy = p.x - cx, p.y - cy
            if not (-200 <= sx <= LOGICAL_W + 200 and -200 <= sy <= LOGICAL_H + 200):
                continue
            radius = p.size * (1 + p.grow * (1 - t))
            if p.kind == 'glow':
                add_glow(surface, (sx, sy), radius, p.color, t ** 1.3)
            elif p.kind == 'art':
                add_art(surface, (sx, sy), p.color, radius, p.angle, t ** .8)
            elif p.kind == 'smoke':
                add_smoke(surface, (sx, sy), radius, 120 * t)
            elif p.kind == 'spark':
                tail = (sx - p.vx * .035, sy - p.vy * .035)
                add_spark(surface, (sx, sy), tail, p.color, t)
            elif p.kind == 'ring' and t > .2:     # Any later it would be darker than the sky.
                d = density_of(surface)
                pygame.draw.circle(surface, scaled(p.color, t * .8), (sx * d, sy * d), radius * d, max(1, round(d * 2 * t)))

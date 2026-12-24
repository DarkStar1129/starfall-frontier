"""Ship paint: each hull's own color, marking, engine color and trail. Free, cosmetic, and changed at any station.

``self.paint`` holds one record for every hull that is not in its factory finish. The painted picture is made from the
hull's own art when it is first drawn: the plating is greyed out and tinted, the marking is laid over it in a shape cut to
the ship's outline, and lights, windows and engine flames go back on top. ``Livery`` keeps the results.
"""
from __future__ import annotations

import copy

import pygame

from fleet_data import HULL_ROLES
from interface import CYAN, DIM, EDGE
from rendering import Artwork, draw
from visual_fx import PLAYER_ENGINE, engine_glow, scaled

COLORS = {
    'factory': ('Factory', None), 'white': ('White', (222, 226, 230)), 'steel': ('Steel', (128, 138, 152)), 'black': ('Black', (58, 60, 68)),
    'red': ('Red', (188, 44, 40)), 'orange': ('Orange', (226, 116, 36)), 'gold': ('Gold', (224, 176, 60)), 'green': ('Green', (62, 142, 74)),
    'teal': ('Teal', (44, 158, 156)), 'blue': ('Blue', (52, 98, 186)), 'violet': ('Violet', (122, 74, 180)), 'pink': ('Pink', (218, 104, 158)),
}
MARK_COLORS = {key: value for key, value in COLORS.items() if key != 'factory'}
ENGINES = {
    'blue': ('Blue', PLAYER_ENGINE), 'white': ('White', (225, 235, 255)), 'cyan': ('Cyan', (70, 255, 235)), 'green': ('Green', (100, 255, 120)),
    'gold': ('Gold', (255, 205, 80)), 'orange': ('Orange', (255, 140, 50)), 'red': ('Red', (255, 75, 60)), 'pink': ('Pink', (255, 110, 200)),
    'violet': ('Violet', (170, 110, 255)),
}
PATTERNS = {'none': 'None', 'stripes': 'Stripes', 'wings': 'Wings', 'nose': 'Nose', 'bands': 'Bands', 'arrows': 'Arrows'}
TRAILS = {'standard': 'Normal', 'long': 'Long', 'twin': 'Twin', 'sparks': 'Sparks'}
FACTORY = {'hull': 'factory', 'pattern': 'none', 'mark': 'white', 'engine': 'blue', 'trail': 'standard'}
CHOICES = {'hull': COLORS, 'pattern': PATTERNS, 'mark': MARK_COLORS, 'engine': ENGINES, 'trail': TRAILS}

WORK_SIZE = 420          # Pixels: enough for a 4K screen in flight, and for the paint page.
PLATE_LEVEL = 128        # Brightness every hull's plating is brought to before it is tinted, so that dark hulls take paint too.
WEAR = .2                # Share of bare metal that shows through.
ENGINES_FROM, FLAMES_FROM = .8, .82      # Shares of the picture's height below which nozzles and open flame are.
BLUE_PLATING = ('shrike', 'paragon')      # Hulls whose own paint is blue, which must not be taken for glass.


def empty_paint():
    return {}


def validate_paint(raw):
    if not isinstance(raw, dict) or not set(raw) <= set(HULL_ROLES):
        raise ValueError('Invalid ship paint.')
    for record in raw.values():
        if not isinstance(record, dict) or set(record) != set(FACTORY) or record == FACTORY \
                or any(type(value) is not str or value not in CHOICES[key] for key, value in record.items()):
            raise ValueError('Invalid ship paint.')
    return copy.deepcopy(raw)


# ----------------------------------------------------------------------
# Painting
# ----------------------------------------------------------------------
def ramp(value, start, width):
    return max(0.0, min(1.0, (value - start) / width))


def split_lights(art, blue_plating=False):
    """The parts that paint must not cover: (windows and lights, engine flames as a grey picture to tint)."""
    width, height = art.get_size()
    lights, flames = (pygame.Surface((width, height), pygame.SRCALPHA) for _ in range(2))
    pixels = art.convert_alpha()
    for y in range(height):
        rear = y >= height * ENGINES_FROM
        for x in range(width):
            r, g, b, a = pixels.get_at((x, y))
            if a < 8:
                continue
            top, low = max(r, g, b), min(r, g, b)
            colorful = (top - low) / max(1, top)
            flame = y >= height * FLAMES_FROM and (b == top and colorful > .15 or top > 225)     # Its core is white.
            if flame or rear and colorful > .35 and top > 120 and (b == top or top > 200):
                share = ramp(top, 70, 60) if flame else ramp(colorful, .35, .2) * ramp(top, 120, 60)
                flames.set_at((x, y), (top, top, top, round(a * share)))
                if flame:
                    lights.set_at((x, y), (255, 255, 255, round(a * ramp(top, 215, 30) * ramp(.5 - colorful, 0, .3))))
            elif b == top or g == top and b > r:       # Glass and lamps are blue or teal on every hull.
                share = ramp(colorful, .5, .12) * ramp(top, 150, 40) if blue_plating else ramp(colorful, .24, .1) * ramp(top, 15, 20) if top < 190 else ramp(colorful, .08, .06)
                if share:
                    lights.set_at((x, y), (r, g, b, round(a * share)))
    return lights, flames


def tint(grey, color, average):
    """Grey plating in a color. ``average`` is the grey's own mean brightness."""
    result = grey.copy()
    result.fill((round(255 * WEAR),) * 3 + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    gain = PLATE_LEVEL / max(30, average)
    while gain > 0:            # Multiplying can only darken, so a gain above 1 takes several coats.
        coat = grey.copy()
        coat.fill(tuple(round(c * min(1, gain) * (1 - WEAR)) for c in color) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        result.blit(coat, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        gain -= 1
    return result


def marking(pattern, size, box):
    """The marking's shape in opaque white, over the ship's bounding box."""
    shape = pygame.Surface(size, pygame.SRCALPHA)
    white = (255, 255, 255, 255)

    def area(*points):
        pygame.draw.polygon(shape, white, [(box.x + x * box.w, box.y + y * box.h) for x, y in points])
    if pattern == 'stripes':
        for x in (.4, .53):
            area((x, 0), (x + .07, 0), (x + .07, 1), (x, 1))
    elif pattern == 'wings':
        area((0, 0), (.24, 0), (.24, 1), (0, 1)); area((.76, 0), (1, 0), (1, 1), (.76, 1))
    elif pattern == 'nose':
        area((0, 0), (1, 0), (1, .22), (.5, .34), (0, .22))
    elif pattern == 'bands':
        for y in (.3, .5, .7):
            area((0, y), (1, y), (1, y + .08), (0, y + .08))
    elif pattern == 'arrows':
        for y in (.18, .4, .62):
            area((.5, y), (1, y + .25), (1, y + .35), (.5, y + .1), (0, y + .35), (0, y + .25))
    return shape


class Livery:
    """Every hull's painted picture, made on demand. ``records`` is the campaign's ``self.paint``."""
    def __init__(self, ships):
        self.ships = ships
        self.records = {}
        self.layers = {}
        self.made = {}

    def engine(self, ship_id):
        return ENGINES[self.records.get(ship_id, FACTORY)['engine']][1]

    def trail(self, ship_id):
        return self.records.get(ship_id, FACTORY)['trail']

    def sprite(self, ship_id, size=None):
        """The hull as it is painted, at its flight size or another."""
        factory = self.ships[ship_id]
        record = self.records.get(ship_id)
        look = tuple(record[key] for key in ('hull', 'pattern', 'mark', 'engine')) if record else None
        if look and look[0] == 'factory' and look[1] == 'none' and look[3] == 'blue':
            look = None                      # Only its trail differs.
        size = tuple(size or factory.get_size())
        if look is None and size == factory.get_size():
            return factory
        key = (ship_id, look, size)
        if key not in self.made:
            if len(self.made) > 40:
                self.made.clear()
            source = getattr(factory, 'original', factory)
            self.made[key] = Artwork(self.painted(ship_id, *look) if look else source, size)
        return self.made[key]

    def base(self, ship_id):
        """The hull's art at working size, its grey plating with its mean brightness, its lights and its flames."""
        if ship_id not in self.layers:
            source = getattr(self.ships[ship_id], 'original', self.ships[ship_id])
            scale = min(1, WORK_SIZE / max(source.get_size()))
            art = pygame.transform.smoothscale(source, [round(n * scale) for n in source.get_size()]).convert_alpha()
            grey = pygame.transform.grayscale(art)
            average = pygame.transform.average_color(grey, consider_alpha=True)[0]
            self.layers[ship_id] = (art, grey, average, *split_lights(art, ship_id in BLUE_PLATING))
        return self.layers[ship_id]

    def painted(self, ship_id, hull, pattern, mark, engine):
        art, grey, average, lights, flames = self.base(ship_id)
        result = art.copy() if hull == 'factory' else tint(grey, COLORS[hull][1], average)
        if pattern != 'none':
            layer = tint(grey, COLORS[mark][1], average)
            layer.blit(marking(pattern, art.get_size(), art.get_bounding_rect(40)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            result.blit(layer, (0, 0))
        if engine == 'blue':                 # The flame as it was drawn, which may be orange on some hulls.
            flame = art.copy()
            flame.blit(flames_mask(flames), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        else:
            flame = flames.copy()
            flame.fill(ENGINES[engine][1] + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        result.blit(flame, (0, 0))
        result.blit(lights, (0, 0))
        return result


def flames_mask(flames):
    """White wherever there is flame, as opaque as the flame is."""
    mask = flames.copy()
    mask.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return mask


def emit_trail(fx, style, pos, angle, color):
    """One puff of the player's exhaust in a trail's style. Cosmetic: it uses the effects' own random stream."""
    back = pygame.Vector2(-1, 0).rotate(angle)
    if style == 'long':
        fx.exhaust(pos, angle, 32, color, 2.4)
    elif style == 'twin':
        for side in (-13, 13):
            x, y = pygame.Vector2(pos) + back * (26 + fx.rng.uniform(0, 5)) + back.rotate(90) * side
            fx.add(x, y, back.x * 12, back.y * 12, .7, 3.6, color, 'glow', drag=2, layer=0)
    elif style == 'sparks':
        fx.exhaust(pos, angle, 32, color, .8)
        if fx.rng.random() < .4:
            away = back.rotate(fx.rng.uniform(-26, 26)) * fx.rng.uniform(130, 260)
            x, y = pygame.Vector2(pos) + back * 34
            fx.add(x, y, away.x, away.y, fx.rng.uniform(.35, .7), 2, color, 'spark', drag=1.6, layer=0)
    else:
        fx.exhaust(pos, angle, 32, color)


# ----------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------
SECTIONS = (('hull', 'Hull', 6), ('pattern', 'Marking', 6), ('mark', 'Marking color', 6), ('engine', 'Engine', 6), ('trail', 'Trail', 6))


class PaintMixin:
    paint_return = 'shipyard'

    def paint_record(self, ship_id):
        return dict(self.paint.get(ship_id, FACTORY))

    def set_paint(self, ship_id, **changes):
        """Change parts of a hull's finish. Returns False if a value does not exist."""
        if ship_id not in HULL_ROLES or any(key not in CHOICES or value not in CHOICES[key] for key, value in changes.items()):
            return False
        record = {**self.paint_record(ship_id), **changes}
        if record == FACTORY:
            self.paint.pop(ship_id, None)
        else:
            self.paint[ship_id] = record
        return True

    def paint_fleet(self, ship_id):
        """Give every hull you own the same finish."""
        for other in self.player.owned_ships:
            self.set_paint(other, **self.paint_record(ship_id))
        self.notify('Every ship you own now has this finish.', 4, CYAN)

    def paintable_ships(self):
        return [sid for sid in self.catalog['ships'] if sid in self.player.owned_ships]

    def open_paint(self, ship_id=None):
        self.paint_ship = ship_id if ship_id in self.player.owned_ships else self.player.ship_id
        self.open_menu('paint')

    def step_paint_ship(self, step):
        ships = self.paintable_ships()
        self.paint_ship = ships[(ships.index(self.paint_ship) + step) % len(ships)]

    def menu_paint(self):
        if getattr(self, 'paint_ship', None) not in self.player.owned_ships:
            self.paint_ship = self.player.ship_id
        sid, ships = self.paint_ship, self.paintable_ships()
        record = self.paint_record(sid)
        self.page_panel('Paint shop', 'Paint is free and changes nothing but looks. Each ship keeps its own. Esc returns.')
        draw.rect(self.screen, (6, 10, 20), (76, 132, 380, 396), border_radius=10)
        draw.rect(self.screen, EDGE, (76, 132, 380, 396), 1, border_radius=10)
        self.text(self.catalog['ships'][sid]['name'], 92, 142, 350, CYAN)
        self.text('Current ship' if sid == self.player.ship_id else 'In your fleet', 92, 170, 350, DIM, self.small)
        color = self.assets.livery.engine(sid)
        engine_glow(self.screen, (266, 344), -90, 110, 18, color, .8, .9)
        sprite = self.assets.livery.sprite(sid, (270, 270))
        self.screen.blit(sprite, sprite.get_rect(center=(266, 344)))
        small = self.assets.livery.sprite(sid)
        self.screen.blit(small, small.get_rect(center=(410, 482)))
        self.button((76, 540, 184, 40), 'Previous ship', lambda: self.step_paint_ship(-1), enabled=len(ships) > 1)
        self.button((272, 540, 184, 40), 'Next ship', lambda: self.step_paint_ship(1), enabled=len(ships) > 1)
        y = 128
        for part, title, columns in SECTIONS:
            idle = part == 'mark' and record['pattern'] == 'none'
            self.text(title + (' (choose a marking first)' if idle else ''), 480, y, 700, DIM if idle else CYAN, self.small)
            for i, (key, value) in enumerate(CHOICES[part].items()):
                rect = pygame.Rect(480 + i % columns * 120, y + 23 + i // columns * 37, 114, 33)
                name, swatch = (value, None) if isinstance(value, str) else value
                self.button(rect, name, lambda p=part, k=key: self.set_paint(sid, **{p: k}), enabled=not idle, accent=record[part] == key)
                if swatch:
                    draw.rect(self.screen, scaled(swatch, .35) if idle else swatch, (rect.x + 14, rect.bottom - 6, rect.w - 28, 3), border_radius=1)
            y += 27 + 37 * ((len(CHOICES[part]) + columns - 1) // columns)
        self.button((76, 604, 184, 44), 'Back [Esc]', self.back)
        self.button((272, 604, 372, 44), 'Factory finish', lambda: self.set_paint(sid, **FACTORY), enabled=sid in self.paint)
        self.button((656, 604, 542, 44), 'Use on every ship I own', lambda: self.paint_fleet(sid), enabled=len(ships) > 1)

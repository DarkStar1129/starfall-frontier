"""Smooth panels, outlines and line icons for the interface.

``rendering.draw.rect`` sends every rounded card and outline on the game's canvas through here, so all screens share
one look: a soft gradient from top to bottom and corners without steps. ``icon`` draws the small pictures on buttons.
Everything is worked out once for each size and color and then kept, so it costs no more than a plain rectangle.
"""
from collections import OrderedDict

import pygame

LIGHT, DARK = 1.16, .88          # Brightness of a card at its top and bottom edge.
MIN_CARD = (40, 20)              # Smaller shapes stay plain.
CACHE_BYTES = 48 * 1024 * 1024


class Cache:
    def __init__(self, limit=CACHE_BYTES):
        self.items, self.bytes, self.limit = OrderedDict(), 0, limit

    def get(self, key, build):
        image = self.items.get(key)
        if image is not None:
            self.items.move_to_end(key)
            return image
        image = self.items[key] = build()
        self.bytes += image.get_pitch() * image.get_height()
        while self.bytes > self.limit and len(self.items) > 1:
            _, old = self.items.popitem(last=False)
            self.bytes -= old.get_pitch() * old.get_height()
        return image


CACHE = Cache()


def shaded(color, amount):
    return tuple(max(0, min(255, round(c * amount))) for c in tuple(color)[:3])


def gradient(size, top, bottom):
    """A picture that goes from one color (with or without alpha) at the top to another at the bottom."""
    steps = 32
    strip = pygame.Surface((1, steps), pygame.SRCALPHA)
    for y in range(steps):
        share = y / (steps - 1)
        strip.set_at((0, y), tuple(round(a + (b - a) * share) for a, b in zip(top, bottom)))
    return pygame.transform.smoothscale(strip, size)


def build_corner(radius, width):
    """A white disc or ring of this radius with soft edges; its quarters are the corners of a card or outline."""
    scale, size = 4, radius * 2
    big = pygame.Surface((size * scale, size * scale), pygame.SRCALPHA)
    pygame.draw.circle(big, (255, 255, 255), (radius * scale, radius * scale), radius * scale, width * scale)
    return pygame.transform.smoothscale(big, (size, size))


def quarters(rect, radius):
    """(where it goes, which part of the corner picture) for the four corners."""
    for right in (0, 1):
        for low in (0, 1):
            yield (rect.right - radius if right else rect.x, rect.bottom - radius if low else rect.y), (right * radius, low * radius, radius, radius)


def build_card(size, color, radius):
    image = gradient(size, (*shaded(color, LIGHT), 255), (*shaded(color, DARK), 255))
    mask = pygame.Surface(size, pygame.SRCALPHA)
    mask.fill((255, 255, 255, 255))
    corner = build_corner(radius, 0)
    for spot, part in quarters(mask.get_rect(), radius):
        mask.fill((0, 0, 0, 0), (spot, (radius, radius)))
        mask.blit(corner, spot, part)
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def card(surface, color, rect, radius):
    """A filled card. ``rect`` and ``radius`` are in real pixels."""
    color = tuple(pygame.Color(color))[:3]
    radius = min(radius, rect.w // 2, rect.h // 2)
    image = CACHE.get(('card', rect.size, color, radius), lambda: build_card(rect.size, color, radius))
    return pygame.Surface.blit(surface, image, rect)


def tinted_corner(radius, width, color):
    image = build_corner(radius, width)
    image.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def outline(surface, color, rect, radius, width):
    """The edge of a card."""
    color = tuple(pygame.Color(color))[:3]
    radius = min(radius, rect.w // 2, rect.h // 2)
    corner = CACHE.get(('corner', radius, width, color), lambda: tinted_corner(radius, width, color))
    for spot, part in quarters(rect, radius):
        pygame.Surface.blit(surface, corner, spot, part)
    for side in ((rect.x + radius, rect.y, rect.w - 2 * radius, width), (rect.x + radius, rect.bottom - width, rect.w - 2 * radius, width),
                 (rect.x, rect.y + radius, width, rect.h - 2 * radius), (rect.right - width, rect.y + radius, width, rect.h - 2 * radius)):
        pygame.Surface.fill(surface, color, side)
    return rect


def build_fade(size, alpha):
    small = pygame.Surface((32, 16), pygame.SRCALPHA)
    for x in range(32):
        for y in range(16):
            small.set_at((x, y), (4, 8, 16, round(alpha * (1 - x / 31) ** .8 * min(1, (15 - y) / 6))))
    return pygame.transform.smoothscale(small, size)


def fade(surface, rect, alpha=170):
    """A shadow at the top of the screen that fades to the right and downwards, to keep text readable in front of space."""
    rect = surface.rect(rect)
    pygame.Surface.blit(surface, CACHE.get(('fade', rect.size, alpha), lambda: build_fade(rect.size, alpha)), rect)


# ----------------------------------------------------------------------
# Icons: strokes on a 24 by 24 grid. ('l', points) line, ('p', points) filled, ('c', x, y, r) ring, ('d', x, y, r) disc.
# ----------------------------------------------------------------------
ICONS = {
    'repair': (('l', (5, 19), (13, 11)), ('l', (13, 11), (13, 7), (17, 3)), ('l', (13, 11), (17, 11), (21, 7))),
    'research': (('l', (9, 3), (15, 3)), ('l', (10, 3), (10, 10), (4, 20), (20, 20), (14, 10), (14, 3)), ('l', (7, 15), (17, 15))),
    'equipment': (('c', 12, 12, 4), *(('l', a, b) for a, b in (((12, 2), (12, 6)), ((12, 18), (12, 22)), ((2, 12), (6, 12)), ((18, 12), (22, 12)),
                                                               ((5, 5), (8, 8)), ((16, 16), (19, 19)), ((5, 19), (8, 16)), ((16, 8), (19, 5))))),
    'missions': (('l', (5, 3), (19, 3), (19, 21), (5, 21), (5, 3)), ('l', (9, 9), (15, 9)), ('l', (9, 13), (15, 13)), ('l', (9, 17), (13, 17))),
    'ship': (('l', (12, 2), (16, 12), (22, 18), (14, 17), (12, 21), (10, 17), (2, 18), (8, 12), (12, 2)),),
    'travel': (('d', 5, 18, 2.5), ('d', 19, 6, 2.5), ('l', (7, 16), (17, 8)), ('c', 19, 6, 5)),
    'save': (('l', (12, 3), (12, 14)), ('l', (7, 9), (12, 14), (17, 9)), ('l', (4, 16), (4, 21), (20, 21), (20, 16))),
    'load': (('l', (12, 14), (12, 3)), ('l', (7, 8), (12, 3), (17, 8)), ('l', (4, 16), (4, 21), (20, 21), (20, 16))),
    'cargo': (('l', (12, 2), (21, 7), (21, 17), (12, 22), (3, 17), (3, 7), (12, 2)), ('l', (3, 7), (12, 12), (21, 7)), ('l', (12, 12), (12, 22))),
    'hangar': (('l', (3, 21), (3, 9), (12, 3), (21, 9), (21, 21)), ('l', (7, 21), (7, 13), (17, 13), (17, 21)), ('l', (7, 17), (17, 17))),
    'wing': (('l', (12, 3), (15, 11), (12, 9), (9, 11), (12, 3)), ('l', (5, 12), (8, 20), (5, 18), (2, 20), (5, 12)), ('l', (19, 12), (22, 20), (19, 18), (16, 20), (19, 12))),
    'freighter': (('l', (2, 7), (14, 7), (14, 18), (2, 18), (2, 7)), ('l', (14, 10), (19, 10), (22, 14), (22, 18), (14, 18)), ('l', (8, 7), (8, 18))),
    'news': (('d', 6, 18, 2), ('l', (4, 11), (8, 12), (12, 16), (13, 20)), ('l', (4, 5), (11, 7), (17, 13), (19, 20))),
    'upgrade': (('l', (5, 12), (12, 5), (19, 12)), ('l', (5, 19), (12, 12), (19, 19))),
    'people': (('c', 9, 7, 4), ('l', (2, 21), (3, 15), (9, 13), (15, 15), (16, 21)), ('l', (16, 4), (19, 7), (16, 10)), ('l', (18, 14), (21, 16), (22, 21))),
    'simulator': (('c', 12, 12, 8), ('l', (12, 1), (12, 7)), ('l', (12, 17), (12, 23)), ('l', (1, 12), (7, 12)), ('l', (17, 12), (23, 12))),
    'signal': (('d', 12, 12, 3), ('c', 12, 12, 7), ('c', 12, 12, 11)),
    'undock': (('l', (10, 4), (4, 4), (4, 20), (10, 20)), ('l', (9, 12), (21, 12)), ('l', (16, 7), (21, 12), (16, 17))),
    'journal': (('l', (12, 6), (3, 4), (3, 18), (12, 21), (21, 18), (21, 4), (12, 6), (12, 21)),),
    'warlord': (('l', (3, 8), (8, 13), (12, 5), (16, 13), (21, 8), (19, 19), (5, 19), (3, 8)),),
    'story': (('l', (12, 2), (15, 9), (22, 9), (16, 14), (18, 21), (12, 17), (6, 21), (8, 14), (2, 9), (9, 9), (12, 2)),),
    'pilot': (('c', 12, 8, 5), ('l', (3, 22), (5, 16), (12, 14), (19, 16), (21, 22))),
    'standing': (('l', (5, 22), (5, 3), (19, 3), (15, 8), (19, 13), (5, 13)),),
    'battle': (('l', (4, 4), (19, 19)), ('l', (20, 4), (5, 19)), ('l', (15, 20), (20, 15)), ('l', (4, 15), (9, 20))),
    'play': (('p', (7, 4), (20, 12), (7, 20)),),
    'new': (('l', (12, 4), (12, 20)), ('l', (4, 12), (20, 12))),
    'medal': (('c', 12, 15, 6), ('l', (7, 2), (10, 9)), ('l', (17, 2), (14, 9))),
    'settings': (('l', (3, 6), (21, 6)), ('l', (3, 12), (21, 12)), ('l', (3, 18), (21, 18)), ('d', 8, 6, 3), ('d', 16, 12, 3), ('d', 10, 18, 3)),
    'quit': (('l', (5, 5), (19, 19)), ('l', (19, 5), (5, 19))),
}


def build_icon(name, size, color):
    scale = max(2, round(96 / size)) * size / 24         # Drawn larger, then made small, for smooth edges.
    big = pygame.Surface((round(24 * scale),) * 2, pygame.SRCALPHA)
    big.fill((*color, 0))
    width = max(1, round(1.8 * scale))
    for kind, *data in ICONS[name]:
        if kind in ('c', 'd'):
            x, y, r = (n * scale for n in data)
            pygame.draw.circle(big, color, (x, y), r, width if kind == 'c' else 0)
            continue
        points = [(x * scale, y * scale) for x, y in data]
        if kind == 'p':
            pygame.draw.polygon(big, color, points)
            continue
        for start, end in zip(points, points[1:]):
            way = pygame.Vector2(end) - start
            side = way.normalize().rotate(90) * width / 2
            pygame.draw.polygon(big, color, [start + side, end + side, end - side, start - side])
        for point in points:
            pygame.draw.circle(big, color, point, width / 2)
    return pygame.transform.smoothscale(big, (size, size))


def icon(surface, name, pos, size, color):
    """An icon with its top left corner at a logical position."""
    color, real = tuple(color)[:3], max(8, round(size * getattr(surface, 'density', 1)))
    image = CACHE.get(('icon', name, real, color), lambda: build_icon(name, real, color))
    pygame.Surface.blit(surface, image, surface.point(pos) if hasattr(surface, 'point') else pos)

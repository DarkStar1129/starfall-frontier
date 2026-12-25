"""Render a stable 1280x720 layout at display density, without scaling gameplay.

Canvas is a real Surface (screenshots and SDL still work). Only drawing calls
use logical coordinates. The draw adapter never modifies pygame globally.
"""
from collections import OrderedDict
from pathlib import Path
import weakref

import pygame

import ui_style

LOGICAL_SIZE = (1280, 720)
QUALITY_LABELS = {'native': 'Native / up to 4K', 'balanced': 'Balanced / up to 1440p',
                  'performance': 'Performance / 720p'}
CACHE_BYTES = 96 * 1024 * 1024
# The game brings its own font, so that text has the same size and fits on every system.
FONT_DIR = Path(__file__).resolve().parent / 'assets' / 'fonts'


def render_size(viewport_size, quality='native'):
    cap = {'native': 3, 'balanced': 2, 'performance': 1}.get(quality, 3)
    scale = max(1, min(cap, viewport_size[0]/1280, viewport_size[1]/720))
    return tuple(round(n*scale) for n in LOGICAL_SIZE)


class Artwork(pygame.Surface):
    """Logical sprite plus its original, unshrunk source pixels."""
    def __init__(self, source, size):
        super().__init__(size, pygame.SRCALPHA)
        self.blit(pygame.transform.smoothscale(source, size), (0, 0))
        self.original = source
        self.base_size = tuple(size)
        self.rotation = 0

    def copy(self):
        """A copy to fade with set_alpha. To recolor one, use ``dyed``: at high resolutions the original is drawn."""
        result = super().copy()
        result.original, result.base_size, result.rotation = self.original, self.base_size, self.rotation
        return result


def dyed(source, color):
    """The same sprite with every color multiplied by this one."""
    original = source.original.copy()
    original.fill(color, special_flags=pygame.BLEND_RGB_MULT)
    return Artwork(original, source.base_size)


TURNED = weakref.WeakKeyDictionary()     # Sprite: {degrees: the turned sprite}. Goes when the sprite does.
TURNS_KEPT = 90                          # For each sprite.


def rotate_artwork(source, angle):
    """The sprite turned to the nearest degree. Turned sprites are shared: copy one before changing it."""
    angle = round(angle) % 360
    turned = TURNED.setdefault(source, {})
    image = turned.get(angle)
    if image is None:
        if len(turned) >= TURNS_KEPT:
            del turned[next(iter(turned))]
        image = turned[angle] = turn_artwork(source, angle)
    return image


def turn_artwork(source, angle):
    # Keep the same logical bounds/heading as the original game.
    rotated = pygame.transform.rotate(source, angle)
    if not isinstance(source, Artwork):
        return rotated
    result = Artwork.__new__(Artwork)
    pygame.Surface.__init__(result, rotated.get_size(), pygame.SRCALPHA)
    result.blit(rotated, (0, 0))
    result.original = source.original
    result.base_size = source.base_size
    result.rotation = source.rotation + angle
    return result


class Font:
    """Stable layout metrics with glyphs rasterized at the current density."""
    def __init__(self, size, bold=False, density=1):
        path = FONT_DIR / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
        self.logical = pygame.font.Font(path, size)
        self.high = pygame.font.Font(path, max(1, round(size*density)))
        self.density = density
        self.cache = OrderedDict()

    def size(self, text):
        return self.logical.size(text)

    def get_linesize(self):
        return self.logical.get_linesize()

    def render(self, text, antialias, color, background=None):
        key = (text, antialias, tuple(pygame.Color(color)),
               tuple(pygame.Color(background)) if background is not None else None)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        low = self.logical.render(text, antialias, color, background)
        result = (Artwork(self.high.render(text, antialias, color, background), low.get_size())
                  if self.density > 1 and low.get_width() else low)
        self.cache[key] = result
        if len(self.cache) > 256:
            self.cache.popitem(last=False)
        return result


class Canvas(pygame.Surface):
    def __init__(self, size):
        super().__init__(size)
        self.density = size[0] / 1280
        self.cache = OrderedDict()
        self.cache_bytes = 0
        self.veil = None
        self.logical_clip = pygame.Rect(0, 0, *LOGICAL_SIZE)

    def point(self, point):
        density = self.density
        return round(point[0]*density), round(point[1]*density)

    def rect(self, rect):
        rect = pygame.Rect(rect)
        x, y = self.point(rect.topleft)
        right, bottom = self.point(rect.bottomright)
        return pygame.Rect(x, y, right-x, bottom-y)

    def width(self, width):
        return max(1, round(width*self.density)) if width else 0

    def fill(self, color, rect=None, special_flags=0):
        return super().fill(color, self.rect(rect) if rect is not None else None, special_flags)

    def shade(self, color, alpha):
        """Darken or tint the whole picture."""
        if self.veil is None:
            self.veil = pygame.Surface(self.get_size()).convert()
        self.veil.fill(color)
        self.veil.set_alpha(alpha)
        super().blit(self.veil, (0, 0))

    def set_clip(self, rect=None):
        self.logical_clip = pygame.Rect(rect) if rect is not None else pygame.Rect(0, 0, *LOGICAL_SIZE)
        return super().set_clip(self.rect(self.logical_clip))

    def get_clip(self):
        return self.logical_clip.copy()

    def blit(self, source, dest, area=None, special_flags=0):
        position = dest.topleft if isinstance(dest, pygame.Rect) else dest[:2]
        size = self.point(source.get_size())
        size = (max(1, size[0]), max(1, size[1]))
        if self.density == 1:
            image = source
        elif isinstance(source, Artwork):
            # Quantizing to one degree bounds rotation churn; zero remains exact.
            angle = round(source.rotation) % 360
            key = (source.original, source.base_size, angle, size)
            image = self.cache.get(key)
            if image is None:
                base = self.point(source.base_size)
                image = pygame.transform.smoothscale(source.original, base)
                if angle:
                    image = (pygame.transform.rotate(image, angle) if angle % 90 == 0
                             else pygame.transform.rotozoom(image, angle, 1))
                if image.get_size() != size:
                    image = pygame.transform.smoothscale(image, size)
                cost = image.get_pitch()*image.get_height()
                while self.cache and self.cache_bytes + cost > CACHE_BYTES:
                    _, old = self.cache.popitem(last=False)
                    self.cache_bytes -= old.get_pitch()*old.get_height()
                if cost <= CACHE_BYTES:
                    self.cache[key] = image
                    self.cache_bytes += cost
            else:
                self.cache.move_to_end(key)
            alpha = source.get_alpha()
            if alpha not in (None, 255):          # A ghost: the kept picture is only faded for a moment.
                image.set_alpha(alpha)
                area = super().blit(image, self.point(position), self.rect(area) if area is not None else None, special_flags)
                image.set_alpha(255)
                return area
        else:
            image = pygame.transform.smoothscale(source, size)
        return super().blit(image, self.point(position), self.rect(area) if area is not None else None, special_flags)


class Draw:
    """The four primitives used by the game, also compatible with plain Surfaces."""
    @staticmethod
    def rect(surface, color, rect, width=0, **corners):
        if isinstance(surface, Canvas):
            rect, width = surface.rect(rect), surface.width(width)
            corners = {key: round(value*surface.density) if value > 0 else value for key, value in corners.items()}
            radius = corners.get('border_radius', 0)
            if radius >= 4 * surface.density and rect.w >= ui_style.MIN_CARD[0] * surface.density and rect.h >= ui_style.MIN_CARD[1] * surface.density:
                return ui_style.outline(surface, color, rect, radius, width) if width else ui_style.card(surface, color, rect, radius)
        return pygame.draw.rect(surface, color, rect, width, **corners)

    @staticmethod
    def circle(surface, color, center, radius, width=0):
        if isinstance(surface, Canvas):
            center, radius, width = surface.point(center), max(0, round(radius*surface.density)), surface.width(width)
        if width and hasattr(pygame.draw, 'aacircle'):     # Smooth rings; filled discs are cheaper without.
            return pygame.draw.aacircle(surface, color, center, radius, width)
        return pygame.draw.circle(surface, color, center, radius, width)

    @staticmethod
    def line(surface, color, start, end, width=1):
        if isinstance(surface, Canvas):
            start, end, width = surface.point(start), surface.point(end), surface.width(width)
        if isinstance(surface, Canvas) and start[0] != end[0] and start[1] != end[1]:
            return pygame.draw.aaline(surface, color, start, end, width)
        return pygame.draw.line(surface, color, start, end, width)

    @staticmethod
    def polygon(surface, color, points, width=0):
        if isinstance(surface, Canvas):
            points, width = [surface.point(p) for p in points], surface.width(width)
        return pygame.draw.polygon(surface, color, points, width)


draw = Draw()

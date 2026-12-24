"""Small math, drawing and formatting helpers shared across the game."""
from __future__ import annotations

import random
from typing import List, Tuple

import pygame

from game_data import Vec2, WORLD_H, WORLD_W
from rendering import Artwork, draw, rotate_artwork


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def distance(a: Vec2, b: Vec2) -> float:
    return (a - b).length()


def normalized(v: Vec2) -> Vec2:
    if v.length_squared() <= 0.0001:
        return Vec2(0, 0)
    return v.normalize()


def weighted_choice(options: List[Tuple[str, int]]) -> str:
    total = sum(weight for _, weight in options)
    roll = random.randint(1, total)
    current = 0
    for value, weight in options:
        current += weight
        if roll <= current:
            return value
    return options[-1][0]


def random_point_away_from(center: Vec2, min_dist: float, margin: int = 420) -> Vec2:
    for _ in range(200):
        p = Vec2(random.randint(margin, WORLD_W - margin), random.randint(margin, WORLD_H - margin))
        if p.distance_to(center) >= min_dist:
            return p
    return Vec2(random.randint(margin, WORLD_W - margin), random.randint(margin, WORLD_H - margin))


def safe_load(path: str, size: Tuple[int, int], color: Tuple[int, int, int]) -> pygame.Surface:
    try:
        image = pygame.image.load(path).convert_alpha()
        return Artwork(image, size)
    except Exception:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        draw.polygon(surf, color, [(size[0]//2, 2), (size[0]-4, size[1]-5), (size[0]//2, size[1]-12), (4, size[1]-5)])
        draw.circle(surf, (255, 255, 255, 160), (size[0]//2, size[1]//2), max(2, min(size)//8), 1)
        return surf


def resized(sprite, size):
    """The same art at another logical size, still from its full-resolution source."""
    return Artwork(sprite.original, size) if isinstance(sprite, Artwork) else pygame.transform.smoothscale(sprite, size)


def rotate_sprite(surface: pygame.Surface, angle_degrees: float) -> pygame.Surface:
    # Art faces up (-90 in screen coordinates). Pygame rotates counterclockwise,
    # while atan2 on screen coordinates increases clockwise toward down.
    return rotate_artwork(surface, -angle_degrees - 90)


def resource_label(kind: str) -> str:
    return kind.replace("_", " ").title()

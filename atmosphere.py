"""Quiet procedural background haze, rendered once behind the stars."""
from functools import lru_cache
import math
import pygame
from rendering import Artwork


@lru_cache(maxsize=1)
def nebula_haze():
    """An irregular, smoothly fading gas band with no disc or opaque edge.

    Low-contrast RGB pixels already include the space background. This is an
    atmospheric backdrop, not an interactable object or navigation marker.
    """
    width, height = 384, 216
    image = pygame.Surface((width, height))
    for y in range(height):
        v = y / (height - 1)
        for x in range(width):
            u = x / (width - 1)
            band = v - (.28 + .18*math.sin(u*5.4) - .17*u)
            envelope = math.exp(-((u-.60)/.46)**2 - (band/.24)**2)
            wisps = .56 + .22*math.sin(u*17+v*9) + .12*math.sin(u*31-v*19)
            strength = max(0, envelope*wisps)
            image.set_at((x,y), (5+round(9*strength), 8+round(4*strength), 14+round(17*strength)))
    return Artwork(image, (1280,720))

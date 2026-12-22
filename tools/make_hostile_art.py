"""Builds the specialist hostiles' sprites (hostile_roles.py) and your outpost's by recoloring art already in assets.

    python tools/make_hostile_art.py
"""
import os
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / 'assets'
# sprite: (source ship, hull tint, light tint, brightness)
SPRITES = {
    'raider_stalker': ('kestrel', (150, 78, 62), (255, 120, 50), .8),
    'drone_tender': ('magpie', (205, 165, 75), (150, 255, 150), 1.0),
    'cult_siphoner': ('shrike', (112, 84, 150), (215, 100, 255), .85),
    'sentinel_aegis': ('bastion', (105, 135, 135), (80, 255, 225), 1.15),
}


def recolor(image, hull, light, brightness):
    """Grey the art out, tint it, and turn its saturated bright parts (lights, engines) into `light`."""
    for y in range(image.get_height()):
        for x in range(image.get_width()):
            r, g, b, a = image.get_at((x, y))
            if not a:
                continue
            top, low = max(r, g, b), min(r, g, b)
            glow = max(0.0, min(1.0, ((top - low) / max(1, top) - .55) * 4)) * max(0.0, min(1.0, (top - 130) / 60))
            level = (r * .3 + g * .59 + b * .11) / 150 * brightness
            image.set_at((x, y), [min(255, int(h * level * (1 - glow) + c * top / 255 * glow)) for h, c in zip(hull, light)] + [a])
    return image


def main():
    pygame.display.init(); pygame.display.set_mode((1, 1))
    for name, (ship, *colors) in SPRITES.items():
        source = pygame.image.load(ROOT / 'ships' / f'{ship}.png').convert_alpha()
        source = source.subsurface(source.get_bounding_rect(20))
        scale = 144 / max(source.get_size())
        small = pygame.transform.smoothscale(source, (round(source.get_width() * scale), round(source.get_height() * scale)))
        sprite = pygame.Surface((150, 150), pygame.SRCALPHA)
        sprite.blit(recolor(small, *colors), small.get_rect(center=(75, 75)))
        pygame.image.save(sprite, ROOT / 'enemies' / f'{name}.png')
        print('Wrote', name)
    station = pygame.image.load(ROOT / 'environment' / 'station.png').convert_alpha()
    station = pygame.transform.smoothscale(station, (200, 200))
    pygame.image.save(recolor(station, (150, 168, 190), (255, 205, 110), 2.1), ROOT / 'environment' / 'outpost.png')
    print('Wrote outpost')


if __name__ == '__main__':
    main()

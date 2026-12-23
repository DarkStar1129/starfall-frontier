"""Builds the specialist hostiles' sprites (hostile_roles.py), civilian traffic's (traffic.py), the cult minelayer's, the
sentinel probe's and your outpost's from art already in assets. Run tools/extract_art.py first.

    python tools/make_hostile_art.py
"""
import os
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame  # noqa: E402

SIZE = 320      # Enough for a 4K screen at the largest size any of these is drawn.
ROOT = Path(__file__).resolve().parents[1] / 'assets'
# sprite: (source ship, hull tint, light tint, brightness)
SPRITES = {
    'raider_stalker': ('kestrel', (150, 78, 62), (255, 120, 50), .8),
    'drone_controller': ('prospector', (178, 150, 92), (255, 96, 60), .8),
    'drone_tender': ('magpie', (205, 165, 75), (150, 255, 150), 1.0),
    'cult_siphoner': ('shrike', (112, 84, 150), (215, 100, 255), .85),
    'cult_minelayer': ('mule', (98, 80, 132), (215, 100, 255), .8),
    'ashen_raker': ('viper', (122, 112, 112), (255, 120, 40), 1.05),
    'ashen_anchor': ('horizon', (112, 100, 98), (255, 150, 60), .95),
    'stoker': ('bastion', (112, 92, 88), (255, 120, 40), 1.0),
    'sentinel_aegis': ('bastion', (105, 135, 135), (80, 255, 225), 1.15),
}

# Civilian traffic: each role's hull in each faction's colors.
TRAFFIC = {'trader': 'mule', 'miner': 'prospector', 'patrol': 'bulwark'}
FACTION_COLORS = {
    'union': ((112, 142, 196), (120, 190, 255), 1.15),
    'helix': ((178, 206, 204), (90, 255, 220), 1.05),
    'belt': ((214, 150, 84), (255, 190, 90), 1.1),
}

MINE_RACKS = ((82, 106), (238, 106), (82, 206), (238, 206))
PROBE_SHAPE = ((0, 0), (1, 0), (1, .37), (.655, .37), (.655, .6), (.56, .77), (.44, .77), (.345, .6), (.345, .37), (0, .37))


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


def place(art, size=SIZE):
    """The art, trimmed and centred in a square sprite."""
    art = art.subsurface(art.get_bounding_rect(20))
    scale = size * .96 / max(art.get_size())
    small = pygame.transform.smoothscale(art, (round(art.get_width() * scale), round(art.get_height() * scale)))
    sprite = pygame.Surface((size, size), pygame.SRCALPHA)
    sprite.blit(small, small.get_rect(center=(size // 2, size // 2)))
    return sprite


def load(folder, name):
    return pygame.image.load(ROOT / folder / f'{name}.png').convert_alpha()


def main():
    pygame.display.init(); pygame.display.set_mode((1, 1))
    for name, (ship, *colors) in SPRITES.items():
        sprite = recolor(place(load('ships', ship)), *colors)
        if name == 'cult_minelayer':     # A mine rides on each of its four pods.
            mine = recolor(pygame.transform.smoothscale(load('projectiles', 'mine'), (58, 58)), (150, 132, 176), (225, 110, 255), 1.5)
            for x, y in MINE_RACKS:
                sprite.blit(mine, mine.get_rect(center=(x, y)))
        if name == 'stoker':             # The Warden's glowing core, burning, as its furnace.
            warden = load('enemies', 'warden_axiom')
            width, height = warden.get_size()
            core = warden.subsurface((round(width * .36), round(height * .33), round(width * .28), round(height * .38))).copy()
            core = pygame.transform.smoothscale(core, (96, 128))
            for x in range(96):
                for y in range(128):
                    r, g, b, a = core.get_at((x, y))
                    fade = max(0.0, min(1.0, (1 - ((x - 47.5) / 46) ** 2 - ((y - 63.5) / 62) ** 2) * 2.4))
                    heat = max(r, g, b) / 255
                    core.set_at((x, y), (min(255, round(330 * heat)), round(215 * heat ** 1.7), round(120 * heat ** 3), round(a * fade)))
            sprite.blit(core, core.get_rect(center=(160, 176)))
        pygame.image.save(sprite, ROOT / 'enemies' / f'{name}.png')
        print('Wrote', name)
    for role, ship in TRAFFIC.items():
        for faction, colors in FACTION_COLORS.items():
            pygame.image.save(recolor(place(load('ships', ship)), *colors), ROOT / 'enemies' / f'{role}_{faction}.png')
            print('Wrote', role, faction)
    # The probe is the guardian's core and forward plates without its rear ones.
    guardian = load('enemies', 'sentinel_guardian')
    width, height = guardian.get_size()
    shape = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.polygon(shape, (255, 255, 255, 255), [(x * width, y * height) for x, y in PROBE_SHAPE])
    core = guardian.copy()
    core.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.image.save(place(core), ROOT / 'enemies' / 'sentinel_probe.png')
    print('Wrote sentinel_probe')
    station = pygame.transform.smoothscale(load('environment', 'station'), (346, 346))
    pygame.image.save(recolor(station, (150, 168, 190), (255, 205, 110), 2.1), ROOT / 'environment' / 'outpost.png')
    print('Wrote outpost')


if __name__ == '__main__':
    main()

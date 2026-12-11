"""Color palettes, including two for color vision deficiencies.

The game's semantic colors (good/bad/warning/info and the rarity, resource
and contact colors built from them) are pygame.Color objects defined in
game_data and interface. apply_palette() rewrites them in place, so every
module that imported them sees the change at once without a restart.

Red-green safe (protanopia, deuteranopia) moves "good" to blue and "bad" to
vermillion, separating them on the blue-yellow axis those players keep.
Blue-yellow safe (tritanopia) moves "good" to yellow-green and "bad" to a
pinker red, so they stay apart from the cyan accent and from each other.
The palettes were chosen by simulating each deficiency (Machado et al.
2009) and checking every pair of colors that carries a meaning; see
tests/test_palette.py.
"""
from __future__ import annotations

PALETTE_ORDER = ('standard', 'red_green', 'blue_yellow')
PALETTE_NAMES = {'standard': 'Standard', 'red_green': 'Red-green safe', 'blue_yellow': 'Blue-yellow safe'}
PALETTE_HELP = {
    'standard': 'The original colors.',
    'red_green': 'For protanopia and deuteranopia: good is blue, danger is vermillion, warnings are pale yellow.',
    'blue_yellow': 'For tritanopia: good is yellow-green, danger is pink-red, warnings are sand.',
}
# 'game' colors live in game_data (world, HUD, rarities); 'ui' colors in interface (menus, notices).
PALETTES = {
    'standard': {
        'game': {'CYAN': (75, 210, 255), 'BLUE': (76, 145, 255), 'GREEN': (95, 235, 135), 'YELLOW': (255, 223, 99),
                 'ORANGE': (255, 145, 54), 'RED': (255, 76, 70), 'PURPLE': (176, 104, 255)},
        'ui': {'CYAN': (85, 220, 218), 'GREEN': (127, 227, 155), 'YELLOW': (255, 211, 121), 'RED': (255, 127, 119)},
    },
    'red_green': {
        'game': {'CYAN': (75, 210, 255), 'BLUE': (100, 120, 255), 'GREEN': (40, 150, 255), 'YELLOW': (255, 240, 140),
                 'ORANGE': (255, 190, 0), 'RED': (225, 105, 20), 'PURPLE': (215, 125, 170)},
        'ui': {'CYAN': (85, 220, 218), 'GREEN': (90, 155, 255), 'YELLOW': (255, 240, 140), 'RED': (240, 120, 20)},
    },
    'blue_yellow': {
        'game': {'CYAN': (75, 210, 255), 'BLUE': (130, 125, 255), 'GREEN': (170, 255, 90), 'YELLOW': (250, 210, 140),
                 'ORANGE': (225, 130, 30), 'RED': (255, 70, 95), 'PURPLE': (240, 90, 225)},
        'ui': {'CYAN': (85, 220, 218), 'GREEN': (190, 255, 110), 'YELLOW': (250, 200, 120), 'RED': (255, 80, 110)},
    },
}


def apply_palette(name):
    """Recolor the shared semantic colors in place. Unknown names fall back to standard."""
    import game_data
    import interface
    palette = PALETTES.get(name, PALETTES['standard'])
    for part, module in (('game', game_data), ('ui', interface)):
        for key, rgb in palette[part].items():
            getattr(module, key).update(*rgb)
    return name if name in PALETTES else 'standard'

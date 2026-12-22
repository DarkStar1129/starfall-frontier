"""Color palettes: recoloring in place, settings, rendering, and color-vision checks.

The color-vision checks simulate protanopia, deuteranopia and tritanopia with
the Machado et al. (2009) full-severity matrices and require every pair of
colors that carries a meaning to stay clearly apart (CIE76 delta E).
"""
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import game_data
import interface
from palette import PALETTE_ORDER, PALETTES, apply_palette
from preferences import load_settings
from visual_fx import add_glow

MACHADO = {
    'protan': ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    'deutan': ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    'tritan': ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}
# Pairs whose difference means something: good/bad/warning/info, rarities, contact and resource colors.
GAME_PAIRS = [('GREEN', 'RED'), ('GREEN', 'YELLOW'), ('YELLOW', 'RED'), ('RED', 'ORANGE'), ('ORANGE', 'YELLOW'),
              ('CYAN', 'GREEN'), ('CYAN', 'BLUE'), ('BLUE', 'PURPLE'), ('GREEN', 'ORANGE')]
UI_PAIRS = [('GREEN', 'RED'), ('GREEN', 'YELLOW'), ('YELLOW', 'RED'), ('CYAN', 'GREEN'), ('CYAN', 'RED')]
TARGETS = {'red_green': ('protan', 'deutan'), 'blue_yellow': ('tritan',)}
MIN_DELTA_E, MIN_NORMAL_DELTA_E = 25, 35


def linear(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb, kind=None):
    rgb = [linear(c) for c in rgb]
    if kind:
        rgb = [max(0.0, min(1.0, sum(MACHADO[kind][i][j] * rgb[j] for j in range(3)))) for i in range(3)]
    r, g, b = rgb
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def delta_e(a, b, kind=None):
    return math.dist(lab(a, kind), lab(b, kind))


def contrast(a, b):
    lum = lambda c: 0.2126 * linear(c[0]) + 0.7152 * linear(c[1]) + 0.0722 * linear(c[2])
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def worst(name, kind):
    pal = PALETTES[name]
    return min(min(delta_e(pal['game'][a], pal['game'][b], kind) for a, b in GAME_PAIRS),
               min(delta_e(pal['ui'][a], pal['ui'][b], kind) for a, b in UI_PAIRS))


class PaletteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.addCleanup(apply_palette, 'standard')

    def test_standard_palette_is_the_original_colors(self):
        for part, module in (('game', game_data), ('ui', interface)):
            for key, rgb in PALETTES['standard'][part].items():
                self.assertEqual(tuple(getattr(module, key))[:3], rgb, (part, key))

    def test_applying_a_palette_recolors_every_reference_in_place(self):
        weapon = next(w for w in game_data.WEAPONS.values() if w['color'] is game_data.RED)
        apply_palette('red_green')
        self.assertEqual(tuple(game_data.RED)[:3], PALETTES['red_green']['game']['RED'])
        self.assertEqual(tuple(interface.GREEN)[:3], PALETTES['red_green']['ui']['GREEN'])
        self.assertEqual(tuple(game_data.RARITY_COLORS['uncommon'])[:3], PALETTES['red_green']['game']['GREEN'])
        self.assertEqual(tuple(weapon['color'])[:3], PALETTES['red_green']['game']['RED'])
        self.assertEqual(apply_palette('nonsense'), 'standard')
        self.assertEqual(tuple(game_data.RED)[:3], PALETTES['standard']['game']['RED'])

    def test_each_palette_keeps_meaningful_colors_apart_for_its_audience(self):
        for name, kinds in TARGETS.items():
            for kind in kinds:
                self.assertGreaterEqual(worst(name, kind), MIN_DELTA_E, (name, kind))
            self.assertGreaterEqual(worst(name, None), MIN_NORMAL_DELTA_E, name)
            # The standard palette is what these replace: it fails the same check.
            self.assertLess(min(worst('standard', kind) for kind in kinds), MIN_DELTA_E, name)

    def test_palette_colors_stay_readable_on_menu_panels(self):
        for name, pal in PALETTES.items():
            for part in ('game', 'ui'):
                for key, rgb in pal[part].items():
                    self.assertGreaterEqual(contrast(rgb, interface.PANEL), 4.5, (name, part, key))
        self.assertEqual(set(PALETTE_ORDER), set(PALETTES))
        for pal in PALETTES.values():
            self.assertEqual({p: set(c) for p, c in pal.items()},
                             {p: set(c) for p, c in PALETTES['standard'].items()})

    def test_settings_button_cycles_saves_and_applies_the_palette(self):
        self.g.open_menu('accessibility'); self.g.draw()
        button = next(b for b in self.g.ui_buttons if b['label'] == 'Colors: Standard')
        button['action'](); self.g.draw()
        self.assertEqual(self.g.settings['color_palette'], 'red_green')
        self.assertIn('Colors: Red-green safe', [b['label'] for b in self.g.ui_buttons])
        self.assertEqual(tuple(interface.RED)[:3], PALETTES['red_green']['ui']['RED'])
        saved = json.loads((self.path / 'settings.json').read_text())
        self.assertEqual(saved['color_palette'], 'red_green')
        # A new session starts with the saved palette.
        apply_palette('standard')
        other = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        self.assertEqual(other.settings['color_palette'], 'red_green')
        self.assertEqual(tuple(game_data.GREEN)[:3], PALETTES['red_green']['game']['GREEN'])
        (self.path / 'settings.json').write_text(json.dumps({'color_palette': 'sepia'}))
        self.assertEqual(load_settings(self.path / 'settings.json')[0]['color_palette'], 'standard')

    def test_every_screen_renders_in_every_palette(self):
        states = sorted(interface.MENU_STATES - {'confirm', 'video_confirm', 'discovery', 'survey_site',
                                                 'route_planner', 'campaign_over'})
        for name in PALETTE_ORDER:
            apply_palette(name)
            self.g.state = 'flight'; self.g.show_map = False
            self.g.update(1 / 60); self.g.draw()
            self.g.show_map = True; self.g.draw(); self.g.show_map = False
            for state in states:
                self.g.open_menu(state); self.g.draw()
            self.g.open_menu('flight')
            surface = main.pygame.Surface((64, 64), main.pygame.SRCALPHA)
            add_glow(surface, (32, 32), 12, game_data.RED, 0.8)
            add_glow(surface, (32, 32), 12, interface.GREEN, 0.8)

    def test_saves_store_palette_colors_as_plain_rgb(self):
        from persistence import encode
        apply_palette('red_green')
        self.assertEqual(encode({'c': game_data.RED}), {'c': list(PALETTES['red_green']['game']['RED'])})
        self.g.enemies = []
        self.g.spawn_enemy(next(iter(main.ENEMY_STATS)), self.g.player.pos + main.Vec2(400, 0), 1)
        self.g.player.energy = self.g.player.stats['energy_max']
        for weapon in range(len(self.g.player.weapons)):
            self.g.player.selected_weapon = weapon
            shot = self.g.player.fire()
            if shot:
                self.g.projectiles.append(shot)
        self.assertTrue(self.g.projectiles)
        self.assertTrue(self.g.save_game('slot_1'))
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertTrue(self.g.projectiles)


if __name__ == '__main__':
    unittest.main()

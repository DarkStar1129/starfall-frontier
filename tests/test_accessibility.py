"""Accessibility settings: storage, contrast, flashing, captions, message time, toggle fire, speed, clipping."""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import game_data
import interface
import main
import visual_fx
from accessibility import CAPTION_LINES, NEUTRALS, apply_contrast, direction_word
from palette import PALETTES
from preferences import load_settings

Vec2 = main.Vec2


def contrast(a, b):
    def light(rgb):
        parts = [(c / 255) / 12.92 if c / 255 <= .03928 else ((c / 255 + .055) / 1.055) ** 2.4 for c in tuple(rgb)[:3]]
        return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]
    hi, lo = sorted((light(a), light(b)), reverse=True)
    return (hi + .05) / (lo + .05)


class AccessibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.addCleanup(visual_fx.set_reduced_flashes, False); self.addCleanup(apply_contrast, False)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.enemies = []; self.g.state = 'flight'; self.g.docked = False

    def press(self, prefix):
        self.g.open_menu('accessibility'); self.g.draw()
        next(b for b in self.g.ui_buttons if b['label'].startswith(prefix))['action'](); self.g.draw()

    def test_every_option_is_reachable_saved_and_restored(self):
        self.g.open_menu('settings'); self.g.draw()
        next(b for b in self.g.ui_buttons if b['label'].startswith('Accessibility'))['action']()
        self.assertEqual(self.g.state, 'accessibility')
        for prefix in ('Text', 'Colors', 'High', 'Reduce', 'Sound', 'Messages', 'Fire', 'Flight'): self.press(prefix)
        expected = {'text_scale': 1.15, 'color_palette': 'red_green', 'high_contrast': True, 'reduce_flashes': True,
                    'captions': True, 'notice_time': 1.5, 'toggle_fire': True, 'game_speed': .85}
        loaded, error = load_settings(self.path / 'settings.json')
        self.assertEqual(error, '')
        self.assertEqual({k: loaded[k] for k in expected}, expected)
        apply_contrast(False); visual_fx.set_reduced_flashes(False)
        main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        self.assertEqual(tuple(interface.PANEL)[:3], (0, 0, 0)); self.assertTrue(visual_fx.flashes_reduced())
        self.g.back(); self.assertEqual(self.g.state, 'settings')

    def test_damaged_values_fall_back_to_defaults(self):
        path = self.path / 'settings.json'
        path.write_text(json.dumps({'high_contrast': 1, 'captions': 'yes', 'notice_time': 99, 'game_speed': 0,
                                    'toggle_fire': None, 'reduce_flashes': []}))
        loaded, _ = load_settings(path)
        self.assertEqual([loaded[k] for k in ('high_contrast', 'captions', 'notice_time', 'game_speed', 'toggle_fire',
                                              'reduce_flashes')], [False, False, 1.0, 1.0, False, False])

    def test_high_contrast_is_readable_with_every_palette_and_reverts(self):
        for part in ('interface', 'game_data'):
            colors = NEUTRALS[True][part]
            self.assertGreaterEqual(contrast(colors['DIM'], colors['PANEL']), 12)
        ui = NEUTRALS[True]['interface']
        for name in ('EDGE', 'DISABLED'):
            self.assertGreaterEqual(contrast(ui[name], ui['CARD']), 4.5)
        for palette in PALETTES.values():
            for part in palette.values():
                for rgb in part.values(): self.assertGreaterEqual(contrast(rgb, ui['CARD']), 4.5)
        self.assertGreaterEqual(contrast(interface.DISABLED, interface.CARD), 3)
        before = tuple(interface.DIM), tuple(game_data.PANEL)
        self.press('High'); self.assertNotEqual((tuple(interface.DIM), tuple(game_data.PANEL)), before)
        self.press('High'); self.assertEqual((tuple(interface.DIM), tuple(game_data.PANEL)), before)

    def test_reduced_flashing_drops_the_white_flash(self):
        def brightness():
            fx = visual_fx.ParticleField(); surface = main.pygame.Surface((1280, 720))
            fx.explosion((640, 360), 40, (255, 90, 60)); fx.impact((640, 360), (255, 90, 60)); fx.muzzle((640, 360), 0, (255, 255, 255))
            for layer in (0, 1): fx.draw(surface, (0, 0), layer)
            return sum(main.pygame.transform.average_color(surface, (540, 260, 200, 200))[:3])
        normal = brightness(); visual_fx.set_reduced_flashes(True); calm = brightness()
        self.assertGreater(calm, 0); self.assertLess(calm, normal * .4)

    def test_captions_name_the_sound_and_its_direction(self):
        g = self.g; here = g.player.pos
        g.play_sound('explosion', here + Vec2(300, 0)); self.assertEqual(g.captions, [])
        g.settings['captions'] = True
        g.play_sound('explosion', here + Vec2(300, 0)); g.play_sound('explosion', here + Vec2(300, 0))
        self.assertEqual([c[:2] for c in g.captions], [['Explosion', 'right']])
        g.play_sound('explosion', here + Vec2(5000, 0)); g.play_sound('laser', here + Vec2(30, 0))
        self.assertEqual(len(g.captions), 1, 'Distant sounds and your own shots are not captioned.')
        g.play_sound('boss_charge', here + Vec2(-200, -200))
        for x in (-300, 300): g.play_sound('laser', here + Vec2(0, x))
        self.assertEqual(len(g.captions), CAPTION_LINES)
        self.assertEqual(g.captions[0][:2], ['Boss charging a shot', 'upper left'])
        g.draw(); g.tick_captions(3); self.assertEqual(g.captions, [])
        g.player.hull = 5; g.tick_captions(.1); self.assertEqual(g.captions[0][0], 'Hull alarm')
        self.assertEqual([direction_word(Vec2(*p)) for p in ((0, -99), (0, 99), (-99, 0), (99, 99), (1, 1))],
                         ['above', 'below', 'left', 'lower right', ''])

    def test_messages_stay_longer(self):
        self.g.settings['notice_time'] = 2.0; self.g.notify('Hello', 3)
        self.assertEqual(self.g.notifications[0].time, 6)

    def test_toggle_fire_latches_and_menus_stop_it(self):
        g = self.g; g.suppress_fire = False
        self.assertEqual([g.fire_active(p) for p in (True, True, False)], [True, True, False])
        g.settings['toggle_fire'] = True
        self.assertEqual([g.fire_active(p) for p in (True, True, False, False, True, False)],
                         [True, True, True, True, False, False])
        self.assertTrue(g.fire_active(True)); g.fire_active(False)
        g.open_pause(); g.back()
        self.assertFalse(g.fire_active(False)); self.assertFalse(g.fire_active(False))
        g.open_pause(); g.back()
        self.assertFalse(g.fire_active(True), 'The click that closed the menu does not fire.')

    def test_slow_motion_applies_to_flight_only(self):
        self.g.settings['game_speed'] = .5
        self.assertEqual(self.g.paced(.02), .01)
        self.g.open_pause(); self.assertEqual(self.g.paced(.02), .02)

    def test_no_text_is_cut_off_at_130_percent(self):
        g = self.g; g.settings['text_scale'] = 1.3; g.refresh_fonts()
        for key in g.player.inventory: g.player.inventory[key] = 47
        for system in g.systems: system.discovered = True
        g.player.credits = 98765; g.player.pos = g.station_pos.copy(); g.docked = True
        cut = []
        for font in (g.font, g.small, g.big):
            real = font.render
            font.render = lambda s, *a, _r=real, **k: (cut.append(s) if s.endswith('...') else None, _r(s, *a, **k))[1]
        for tab in ('ship', 'hangar', 'buy'):
            g.open_menu('cargo'); g.select_cargo_tab(tab); g.draw()
        for toggled in (False, True):
            g.settings.update(dict.fromkeys(('high_contrast', 'reduce_flashes', 'captions', 'toggle_fire'), toggled))
            for palette in PALETTES:
                g.settings['color_palette'] = palette; g.open_menu('accessibility'); g.draw()
        self.assertEqual([c for c in cut if not c.startswith(('Accessibility:', 'Sell reserved'))], [])


if __name__ == '__main__':
    unittest.main()

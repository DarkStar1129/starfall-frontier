"""Controller: remapping flight buttons, and the cursor that drives the system map."""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from gamepad import AXIS_MAX, CURSOR_SPEED, MAP_AREA, layout_rows
from navigation import MAP_RECT
from pad_layout import (DEFAULT_PAD_BUTTONS, FIXED_ACTIONS, PAD_ACTIONS, assign_pad_button,
                        validate_pad_buttons)
from preferences import DEFAULT_BINDINGS, load_settings

pg = main.pygame
Vec2 = main.Vec2


class PadRemapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=True, audio_enabled=False)
        self.g.settings['autosave'] = False
        pg.event.clear(); self.addCleanup(pg.quit)

    def press(self, button):
        pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=button, instance_id=0))
        pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONUP, button=button, instance_id=0))
        self.g.handle_events()

    def axis(self, axis, value):
        pg.event.post(pg.event.Event(pg.CONTROLLERAXISMOTION, axis=axis, value=int(value * AXIS_MAX), instance_id=0))
        self.g.handle_events()

    def labels(self):
        self.g.draw()
        return [b['label'] for b in self.g.ui_buttons]

    def fly(self):
        self.g.new_game()
        self.g.enemies = []
        self.g.player.pos = Vec2(1200, 1200); self.g.player.vel = Vec2()

    # ------------------------------------------------------------------
    def test_layout_covers_every_bindable_action_once(self):
        self.assertEqual(set(PAD_ACTIONS) | set(FIXED_ACTIONS), set(DEFAULT_BINDINGS))
        self.assertFalse(set(PAD_ACTIONS) & set(FIXED_ACTIONS))
        self.assertEqual(validate_pad_buttons(DEFAULT_PAD_BUTTONS), DEFAULT_PAD_BUTTONS)
        rows = layout_rows()
        self.assertEqual(len(rows), 18)
        self.assertIn(('Start', 'Pause', 'Back'), rows)
        self.assertIn(('X', 'Scan', '-'), rows)

    def test_assigning_swaps_and_never_duplicates(self):
        buttons = dict(DEFAULT_PAD_BUTTONS)
        assign_pad_button(buttons, 'a', 'Scan')           # Scan was on X.
        self.assertEqual((buttons['a'], buttons['x']), ('Scan', 'Interact'))
        assign_pad_button(buttons, 'ls', 'Orbit')         # Orbit had no button: Stop ship loses its button.
        self.assertEqual(buttons['ls'], 'Orbit')
        self.assertNotIn('Stop ship', buttons.values())
        assign_pad_button(buttons, 'ls', 'Orbit')         # Same again changes nothing.
        self.assertEqual(buttons['ls'], 'Orbit')
        actions = [a for a in buttons.values() if a]
        self.assertEqual(len(actions), len(set(actions)))
        for button, action in (('start', 'Scan'), ('a', 'Fire'), ('a', 'Pause'), ('a', 'Nonsense')):
            with self.assertRaises(ValueError):
                assign_pad_button(buttons, button, action)

    def test_remap_page_takes_a_button_and_flight_follows_it(self):
        g = self.g
        g.open_menu('gamepad')
        self.assertIn('Remap buttons', self.labels())
        g.open_pad_buttons()
        labels = self.labels()
        self.assertEqual(len([label for label in labels if ':  ' in label]), len(PAD_ACTIONS))
        self.assertIn('Scan:  X', labels)
        self.assertIn('Orbit:  -', labels)
        # Choose Orbit with the controller itself: the A that selects is not captured.
        g.ui_focus = labels.index('Orbit:  -')
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(g.pad_capture, 'Orbit')
        self.assertIn('Orbit:  PRESS A BUTTON...', self.labels())
        self.press(pg.CONTROLLER_BUTTON_LEFTSTICK)
        self.assertIsNone(g.pad_capture)
        self.assertEqual(g.settings['pad_buttons']['ls'], 'Orbit')
        self.assertIn('Stop ship now has no button', g.notifications[0].text)
        # Swapping onto a used button moves the old action.
        g.start_pad_capture('Scan')
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(g.settings['pad_buttons']['a'], 'Scan')
        self.assertIn('Interact moved to X', g.notifications[0].text)
        saved = json.loads((self.path / 'settings.json').read_text())['pad_buttons']
        self.assertEqual((saved['a'], saved['x'], saved['ls']), ('Scan', 'Interact', 'Orbit'))
        self.assertEqual(load_settings(self.path / 'settings.json')[0]['pad_buttons'], saved)
        # In flight the buttons do their new jobs.
        g.open_menu('main_menu')
        self.fly()
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertGreater(g.player.scan_cooldown, 0)
        self.press(pg.CONTROLLER_BUTTON_START)
        self.assertEqual(g.state, 'pause')
        self.assertIn(('A', 'Scan', 'Select'), layout_rows(g.settings['pad_buttons']))

    def test_start_esc_and_b_on_the_page(self):
        g = self.g
        g.open_pad_buttons()
        g.start_pad_capture('Help')
        self.press(pg.CONTROLLER_BUTTON_START)          # Start cancels: it always pauses.
        self.assertIsNone(g.pad_capture)
        self.assertEqual(g.settings['pad_buttons'], DEFAULT_PAD_BUTTONS)
        self.assertEqual(g.state, 'pad_buttons')
        g.start_pad_capture('Help')
        g.back()                                        # Esc cancels first, then leaves.
        self.assertEqual((g.pad_capture, g.state), (None, 'pad_buttons'))
        g.back()
        self.assertEqual(g.state, 'gamepad')
        # B is assignable, so it is captured like any button while waiting...
        g.open_pad_buttons(); g.start_pad_capture('Help')
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertEqual(g.settings['pad_buttons']['b'], 'Help')
        # ...and goes back when nothing is waiting.
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertEqual(g.state, 'gamepad')
        g.open_pad_buttons()
        self.assertIn('Reset buttons', self.labels())
        g.reset_pad_buttons()
        self.assertEqual(g.settings['pad_buttons'], DEFAULT_PAD_BUTTONS)

    def test_bad_saved_assignments_fall_back_to_the_standard_layout(self):
        good = dict(DEFAULT_PAD_BUTTONS, a='Scan', x='Interact')
        broken = [dict(good, a='Fire'), dict(good, a='Scan', x='Scan'), {'a': 'Scan'}, dict(good, start='Help'),
                  dict(good, a=5), 'layout', dict(good, ls=None)]
        for raw in broken:
            (self.path / 'settings.json').write_text(json.dumps({'pad_buttons': raw}))
            expected = raw if raw == dict(good, ls=None) else DEFAULT_PAD_BUTTONS
            self.assertEqual(load_settings(self.path / 'settings.json')[0]['pad_buttons'], expected, raw)
        # Defaults are copied, not shared.
        loaded = load_settings(self.path / 'missing.json')[0]
        loaded['pad_buttons']['a'] = 'Scan'
        self.assertEqual(DEFAULT_PAD_BUTTONS['a'], 'Interact')

    def test_first_flight_names_the_remapped_buttons(self):
        g = self.g
        g.new_game(first_flight=True)
        g.first_flight['step'] = 2                       # Pulse the scanner.
        g.pad_active = True
        self.assertIn('X', g.first_flight_step()[2])
        assign_pad_button(g.settings['pad_buttons'], 'rb', 'Scan')
        self.assertIn('RB', g.first_flight_step()[2])
        assign_pad_button(g.settings['pad_buttons'], 'rb', 'Orbit')   # Scan now has no button.
        self.assertIn('[Q]', g.first_flight_step()[2])

    def test_map_cursor_sets_waypoints_selects_targets_and_presses_map_buttons(self):
        g = self.g
        self.fly()
        g.spawn_enemy('raider_scout', g.player.pos + Vec2(600, 0), 1)
        enemy = g.enemies[-1]
        self.press(pg.CONTROLLER_BUTTON_DPAD_UP)
        self.assertTrue(g.show_map)
        g.update(1 / 60); g.draw()
        start = Vec2(g.map_cursor)
        self.assertEqual(start, Vec2(g.map_view.project(g.player.pos)))
        # Full tilt right for half a second moves the cursor at its speed.
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 1.0)
        for _ in range(30):
            g.update(1 / 60)
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 0.0)
        self.assertAlmostEqual(g.map_cursor.x - start.x, CURSOR_SPEED * 0.5, delta=12)
        # The game is paused under the map, so the ship did not fly.
        self.assertEqual(g.player.pos, Vec2(1200, 1200))
        # X on a hostile selects it; A on empty space sets a waypoint there.
        g.map_cursor = Vec2(g.map_view.project(enemy.pos)) + Vec2(4, 3)
        self.press(pg.CONTROLLER_BUTTON_X)
        self.assertIs(g.selected_contact().obj, enemy)
        spot = Vec2(MAP_RECT.centerx - 100, MAP_RECT.centery + 80)
        g.map_cursor = Vec2(spot)
        self.press(pg.CONTROLLER_BUTTON_A)
        world = g.map_view.unproject(spot)
        self.assertEqual(g.waypoint['label'], 'Map waypoint')
        self.assertAlmostEqual(g.waypoint['x'], world.x, delta=1); self.assertAlmostEqual(g.waypoint['y'], world.y, delta=1)
        # A on a layer button presses it.
        g.draw()
        g.map_cursor = Vec2(g.map_buttons[0][0].center)
        labels = g.settings['map_labels']
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(g.settings['map_labels'], not labels)
        self.assertTrue(g.show_map)
        # The cursor stays on the map's area.
        g.map_cursor = Vec2(MAP_AREA.right - 2, MAP_AREA.bottom - 2)
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 1.0); self.axis(pg.CONTROLLER_AXIS_LEFTY, 1.0)
        for _ in range(20):
            g.update(1 / 60)
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 0.0); self.axis(pg.CONTROLLER_AXIS_LEFTY, 0.0)
        self.assertTrue(MAP_AREA.collidepoint(g.map_cursor))
        # B closes the map; the next map starts the cursor on the ship again.
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertFalse(g.show_map)
        g.update(1 / 60)
        self.assertIsNone(g.map_cursor)

    def test_map_zoom_pan_and_center_with_the_controller(self):
        g = self.g
        self.fly()
        self.press(pg.CONTROLLER_BUTTON_DPAD_UP)
        g.update(1 / 60)
        self.press(pg.CONTROLLER_BUTTON_RIGHTSHOULDER)
        self.press(pg.CONTROLLER_BUTTON_RIGHTSHOULDER)
        self.assertAlmostEqual(g.map_view.zoom, 1.5625)
        self.press(pg.CONTROLLER_BUTTON_LEFTSHOULDER)
        self.assertAlmostEqual(g.map_view.zoom, 1.25)
        center = Vec2(g.map_view.center)
        self.axis(pg.CONTROLLER_AXIS_RIGHTY, 1.0)
        for _ in range(10):
            g.update(1 / 60)
        self.axis(pg.CONTROLLER_AXIS_RIGHTY, 0.0)
        self.assertNotEqual(g.map_view.center, center)
        self.press(pg.CONTROLLER_BUTTON_Y)
        self.assertLess(g.map_view.project(g.player.pos).distance_to(g.map_cursor), 1)
        # The map help line switches to controller wording, and the cursor draws.
        g.draw()
        self.press(pg.CONTROLLER_BUTTON_DPAD_UP)
        self.assertFalse(g.show_map)
        # Moving the mouse hands the map back to the pointer: no cursor drawn.
        pg.event.post(pg.event.Event(pg.MOUSEMOTION, pos=(10, 10), rel=(1, 1), buttons=(0, 0, 0)))
        g.handle_events()
        self.assertFalse(g.pad_active)


if __name__ == '__main__':
    unittest.main()

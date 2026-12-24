"""Gamepad support: menus, flight buttons, analog sticks, triggers, settings and hot-plugging."""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from gamepad import AXIS_MAX, REPEAT_DELAY, layout_rows
from preferences import load_settings

pg = main.pygame
Vec2 = main.Vec2


class GamepadTests(unittest.TestCase):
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

    def focused(self):
        self.g.update(0.016); self.g.draw()
        return self.g.ui_buttons[self.g.ui_focus]['label']

    def fly(self):
        self.g.new_game()
        self.g.enemies = []
        self.g.player.pos = Vec2(1200, 1200); self.g.player.vel = Vec2()
        self.assertEqual(self.g.state, 'flight')

    # ------------------------------------------------------------------
    def test_a_whole_new_game_can_be_started_with_the_controller(self):
        self.press(pg.CONTROLLER_BUTTON_A)           # first press only shows the focus
        self.assertEqual(self.focused(), 'New game')
        self.press(pg.CONTROLLER_BUTTON_DPAD_DOWN)
        self.assertEqual(self.focused(), 'Load game')
        self.press(pg.CONTROLLER_BUTTON_DPAD_UP)
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(self.g.state, 'new_campaign')
        self.assertEqual(self.focused(), 'Start: Standard')
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertEqual(self.g.state, 'main_menu')
        self.press(pg.CONTROLLER_BUTTON_A); self.focused(); self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(self.g.state, 'new_campaign')
        self.assertEqual(self.focused(), 'Start: Standard')
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(self.g.state, 'flight')
        self.assertTrue(self.g.session_active)

    def test_confirmations_focus_cancel_first(self):
        self.fly()
        self.g.request_new_game()
        self.assertEqual(self.g.state, 'confirm')
        self.press(pg.CONTROLLER_BUTTON_DPAD_DOWN)  # any pad input
        self.assertEqual(self.focused(), 'Cancel')
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertNotEqual(self.g.state, 'confirm')
        self.assertTrue(self.g.session_active)

    def test_flight_buttons_send_their_bound_actions(self):
        self.fly()
        weapons = len(self.g.player.weapons)
        self.press(pg.CONTROLLER_BUTTON_X)
        self.assertGreater(self.g.player.scan_cooldown, 0)
        self.press(pg.CONTROLLER_BUTTON_Y)
        self.assertEqual(self.g.player.selected_weapon, 1 % weapons)
        self.press(pg.CONTROLLER_BUTTON_DPAD_UP)
        self.assertTrue(self.g.show_map)
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertFalse(self.g.show_map)
        self.press(pg.CONTROLLER_BUTTON_START)
        self.assertEqual(self.g.state, 'pause')
        self.press(pg.CONTROLLER_BUTTON_START)
        self.assertEqual(self.g.state, 'flight')
        self.press(pg.CONTROLLER_BUTTON_RIGHTSTICK)
        self.assertIn('Your hull is whole.', [n.text for n in self.g.notifications])
        self.press(pg.CONTROLLER_BUTTON_BACK)
        self.assertEqual(self.g.state, 'flight')
        self.assertTrue(self.g.waypoint)
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertEqual(self.g.state, 'flight')
        self.press(pg.CONTROLLER_BUTTON_DPAD_DOWN)
        self.assertEqual(self.g.state, 'navigation')

    def test_buttons_follow_rebound_keys(self):
        self.fly()
        self.g.settings['bindings']['Scan'], self.g.settings['bindings']['Clear target'] = pg.K_u, pg.K_q
        self.press(pg.CONTROLLER_BUTTON_X)
        self.assertGreater(self.g.player.scan_cooldown, 0)

    def test_left_stick_gives_analog_thrust_with_a_dead_zone(self):
        self.fly()
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 0.2)     # inside the 25% dead zone
        self.g.update(0.1)
        self.assertLess(self.g.player.vel.length(), 1)
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 0.5)
        self.g.update(0.1)
        half = self.g.player.vel.x
        self.assertGreater(half, 0)
        self.g.player.vel = Vec2()
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 1.0)
        self.g.update(0.1)
        self.assertGreater(self.g.player.vel.x, half * 1.5)
        self.assertAlmostEqual(self.g.player.vel.y, 0, places=3)

    def test_right_stick_aims_until_the_mouse_moves(self):
        self.fly()
        self.axis(pg.CONTROLLER_AXIS_RIGHTY, -1.0)   # straight up
        self.g.update(0.016)
        self.assertAlmostEqual(self.g.player.angle, -90, places=3)
        self.axis(pg.CONTROLLER_AXIS_RIGHTY, 0.0)
        self.g.update(0.016)
        self.assertAlmostEqual(self.g.player.angle, -90, places=3)  # keeps the last aim
        self.g.draw()
        pg.event.post(pg.event.Event(pg.MOUSEMOTION, pos=(10, 10), rel=(1, 1), buttons=(0, 0, 0)))
        self.g.handle_events()
        self.assertIsNone(self.g.pad_aim_point())

    def test_without_the_right_stick_the_ship_faces_where_it_flies(self):
        self.fly()
        self.axis(pg.CONTROLLER_AXIS_LEFTY, 1.0)
        self.g.update(0.016)
        self.assertAlmostEqual(self.g.player.angle, 90, places=3)

    def test_triggers_fire_and_boost(self):
        self.fly()
        self.g.suppress_fire = False
        self.g.player.energy = self.g.player.stats['energy_max']
        before = len(self.g.projectiles)
        self.axis(pg.CONTROLLER_AXIS_TRIGGERRIGHT, 1.0)
        self.g.update(0.016)
        self.assertGreater(len(self.g.projectiles), before)
        self.axis(pg.CONTROLLER_AXIS_TRIGGERRIGHT, 0.0)
        self.axis(pg.CONTROLLER_AXIS_TRIGGERLEFT, 1.0)
        self.assertIn(self.g.settings['bindings']['Boost'], self.g.pad_held_keys())

    def test_moving_the_stick_cancels_a_flight_command(self):
        self.fly()
        self.g.maneuver = {'mode': 'stop', 'distance': 0}
        self.g.player.vel = Vec2(200, 0)
        self.axis(pg.CONTROLLER_AXIS_LEFTY, -1.0)
        self.g.update(0.016)
        self.assertIsNone(self.g.maneuver)

    def test_holding_the_stick_in_a_menu_repeats(self):
        self.g.open_menu('settings')
        self.press(pg.CONTROLLER_BUTTON_A)
        start = self.g.ui_focus
        self.axis(pg.CONTROLLER_AXIS_LEFTY, 1.0)
        self.g.update(0.016)
        self.assertEqual(self.g.ui_focus, start + 1)
        self.g.update(REPEAT_DELAY / 2)
        self.assertEqual(self.g.ui_focus, start + 1)
        self.g.update(REPEAT_DELAY)
        self.assertEqual(self.g.ui_focus, start + 2)
        self.axis(pg.CONTROLLER_AXIS_LEFTY, 0.0); self.g.update(0.016)
        self.axis(pg.CONTROLLER_AXIS_LEFTY, -1.0); self.g.update(0.016)
        self.assertEqual(self.g.ui_focus, start + 1)

    def test_settings_page_switches_the_controller_off_and_sets_the_dead_zone(self):
        self.g.open_menu('settings'); self.g.draw()
        self.assertIn('Controller / gamepad', [b['label'] for b in self.g.ui_buttons])
        self.g.open_menu('gamepad'); self.g.draw()
        labels = [b['label'] for b in self.g.ui_buttons]
        self.assertIn('Controller: On', labels); self.assertIn('Stick dead zone: 25%', labels)
        self.g.setting('stick_deadzone', [0.15, 0.25, 0.35])
        self.g.setting('gamepad', [True, False])
        saved = json.loads((self.path / 'settings.json').read_text())
        self.assertEqual((saved['gamepad'], saved['stick_deadzone']), (False, 0.35))
        self.assertEqual(load_settings(self.path / 'settings.json')[0]['stick_deadzone'], 0.35)
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertEqual(self.g.state, 'gamepad')       # ignored while switched off
        self.g.open_menu('main_menu')
        (self.path / 'settings.json').write_text(json.dumps({'gamepad': 'yes', 'stick_deadzone': 0.9}))
        loaded = load_settings(self.path / 'settings.json')[0]
        self.assertEqual((loaded['gamepad'], loaded['stick_deadzone']), (True, 0.25))
        self.assertEqual(len(layout_rows()), 18)

    def test_rebinding_takes_keys_and_b_cancels(self):
        self.g.open_menu('controls')
        self.g.rebinding = 'Scan'
        self.press(pg.CONTROLLER_BUTTON_A)
        self.assertEqual(self.g.rebinding, 'Scan')
        self.press(pg.CONTROLLER_BUTTON_B)
        self.assertIsNone(self.g.rebinding)
        self.assertEqual(self.g.state, 'controls')

    def test_unplugging_the_controller_pauses_flight(self):
        self.fly()
        self.g.pad_devices[7] = 'Test pad'
        self.axis(pg.CONTROLLER_AXIS_LEFTX, 1.0)
        pg.event.post(pg.event.Event(pg.CONTROLLERDEVICEREMOVED, instance_id=7))
        self.g.handle_events()
        self.assertEqual(self.g.state, 'pause')
        self.assertIsNone(self.g.pad_move())
        # A device that cannot be opened is reported, not fatal.
        pg.event.post(pg.event.Event(pg.CONTROLLERDEVICEADDED, device_index=99))
        self.g.handle_events()
        self.assertEqual(self.g.pad_devices, {})


if __name__ == '__main__':
    unittest.main()

"""Guided first flight: opt-in from the New game screen, goal checks, bonus, skip, card and saves."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from first_flight import COMPLETION_BONUS, LEAVE_DISTANCE, SKIP_RECT, STEPS, validate_first_flight
from game_data import Vec2


class FirstFlightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    def press(self, label):
        button = self.labels()[label]
        self.assertTrue(button['enabled'], label)
        button['action']()

    def start(self):
        self.g.new_game(first_flight=True)
        self.assertEqual(self.g.first_flight, {'state': 'active', 'step': 0})

    def tick(self, frames=1):
        for _ in range(frames):
            self.g.update(1 / 60)

    def step(self):
        return STEPS[self.g.first_flight['step']][0] if self.g.first_flight_active() else self.g.first_flight['state']

    # ------------------------------------------------------------------
    def test_new_game_screen_offers_it_on_by_default(self):
        g = self.g
        g.open_new_campaign()
        self.assertIn('First flight: On', self.labels())
        self.press('Start: Standard')
        self.assertTrue(g.first_flight_active())
        g.open_new_campaign()
        self.press('First flight: On')
        self.assertIn('First flight: Off', self.labels())
        self.press('Start: Standard')
        self.assertEqual(g.first_flight['state'], 'off')

    def test_plain_new_game_and_startup_leave_it_off(self):
        self.assertEqual(self.g.first_flight['state'], 'off')
        self.g.new_game()
        self.assertEqual(self.g.first_flight['state'], 'off')
        self.assertIsNone(self.g.first_flight_step())
        self.assertFalse(self.g.draw_first_flight())

    def test_walkthrough_advances_each_goal_and_pays_the_bonus(self):
        g = self.g
        self.start()
        g.state = 'flight'
        self.tick(5)
        self.assertEqual(self.step(), 'fly', 'the start position is not far enough out')
        g.player.pos = Vec2(g.station_pos) + Vec2(0, LEAVE_DISTANCE + 10); g.player.vel = Vec2(200, 0)
        self.tick()
        self.assertEqual(self.step(), 'stop')
        g.player.vel = Vec2()
        self.tick()
        self.assertEqual(self.step(), 'scan')
        g.player.scan_cooldown = 0
        g.scan(); self.tick()
        self.assertEqual(self.step(), 'reach_log')
        log = g.first_flight_log()
        self.assertIsNotNone(log)
        g.player.pos = Vec2(log.pos) + Vec2(log.radius, 0)
        self.tick()
        self.assertEqual(self.step(), 'recover_log')
        g.player.scan_cooldown = 0
        g.scan(); self.tick()
        g.open_discovery(log); g.recover_discovery()
        g.state = 'flight'; self.tick()
        self.assertEqual(self.step(), 'dock')
        g.player.pos = Vec2(g.station_pos); g.docked = True; g.open_menu('station')
        self.tick()
        self.assertEqual(self.step(), 'contract')
        credits = g.player.credits
        board = g.board_missions()
        offer = next(i for i, m in enumerate(board) if not m.active and m.mission_type == 'kill')
        g.accept_or_claim_mission(offer)
        self.tick()
        self.assertEqual(g.first_flight, {'state': 'done', 'step': len(STEPS)})
        self.assertEqual(g.player.credits, credits + COMPLETION_BONUS)
        self.tick(3)
        self.assertEqual(g.player.credits, credits + COMPLETION_BONUS, 'the bonus is paid once')

    def test_goals_do_not_advance_out_of_order_or_while_inactive(self):
        g = self.g
        g.state = 'flight'
        g.player.pos = Vec2(g.station_pos) + Vec2(0, LEAVE_DISTANCE + 10)
        self.tick()
        self.assertEqual(g.first_flight['state'], 'off')
        self.start(); g.state = 'flight'
        g.player.scan_cooldown = 0; g.scan()        # a scan before the scan goal does not count later
        g.player.pos = Vec2(g.station_pos) + Vec2(0, 100); g.player.vel = Vec2()
        self.tick(3)
        self.assertEqual(self.step(), 'fly')
        g.player.pos = Vec2(g.station_pos) + Vec2(0, LEAVE_DISTANCE + 10)
        self.tick()
        self.assertEqual(self.step(), 'scan')

    def test_skip_from_the_card_and_from_pause(self):
        g = self.g
        self.start(); g.state = 'flight'
        g.draw()
        rect = g.viewport(); cx, cy = SKIP_RECT.center
        pos = (round(rect.x + cx / 1280 * rect.w), round(rect.y + cy / 720 * rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        g.handle_events()
        self.assertEqual(g.state, 'confirm')
        g.confirm_action()
        self.assertEqual(g.first_flight['state'], 'skipped')
        self.assertEqual(g.state, 'flight')
        self.assertFalse(g.draw_first_flight())
        self.start(); g.open_menu('pause')
        self.assertIn('Skip first flight', self.labels())
        self.press('Skip first flight'); g.confirm_action()
        self.assertEqual(g.first_flight['state'], 'skipped')
        g.open_menu('pause')
        self.assertNotIn('Skip first flight', self.labels())

    def test_card_uses_bindings_and_controller_wording(self):
        g = self.g
        self.start(); g.state = 'flight'
        g.first_flight['step'] = 2
        self.assertIn('[Q]', g.first_flight_step()[2])
        g.settings['bindings']['Scan'] = main.pygame.K_v
        self.assertIn('[V]', g.first_flight_step()[2])
        g.pad_active = True
        self.assertIn('Press X.', g.first_flight_step()[2])
        g.first_flight['step'] = 0
        self.assertIn('left stick', g.first_flight_step()[2])
        g.pad_active = False
        number, title, text = g.first_flight_step()
        self.assertEqual((number, title), (1, 'Take the controls'))
        self.assertTrue(text.startswith('Fly with WASD'))
        for step in range(len(STEPS)):
            g.first_flight['step'] = step
            self.assertNotIn('{', g.first_flight_step()[2])

    def test_saves_keep_progress_and_older_saves_load_with_it_off(self):
        g = self.g
        self.start(); g.first_flight['step'] = 3
        self.assertTrue(g.save_game())
        g.new_game()
        self.assertTrue(g.load_game())
        self.assertEqual(g.first_flight, {'state': 'active', 'step': 3})
        data = copy.deepcopy(g.snapshot())
        data['version'] = 21; del data['first_flight']
        self.assertTrue(g.validate_save(data))
        self.assertEqual(g.prepare_load(data)['first_flight'], {'state': 'off', 'step': 0})
        data['version'] = main.SAVE_VERSION
        with self.assertRaises(ValueError):
            g.prepare_load(data)
        for bad in (None, {'state': 'active'}, {'state': 'maybe', 'step': 0}, {'state': 'active', 'step': len(STEPS)},
                    {'state': 'done', 'step': -1}, {'state': 'off', 'step': 1.5}, {'state': 'off', 'step': 0, 'x': 1}):
            with self.assertRaises(ValueError):
                validate_first_flight(bad)


if __name__ == '__main__':
    unittest.main()

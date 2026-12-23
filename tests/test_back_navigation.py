"""Back leads somewhere valid from every screen, and each screen has exactly one rule for it."""
import os
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from interface import BACK_ACTIONS, BACK_TO, BACK_TO_CALLER, MENU_STATES


class BackNavigationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = main.Game((960, 540), data_dir=temp.name, start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False

    def test_tables_name_real_screens_methods_and_targets(self):
        tables = [set(t) for t in (BACK_TO, BACK_TO_CALLER, BACK_ACTIONS)]
        self.assertEqual(sum(map(len, tables)), len(set().union(*tables)), 'A screen has two Back rules.')
        self.assertLessEqual(set().union(*tables), MENU_STATES)
        self.assertLessEqual(set(BACK_TO.values()), MENU_STATES | {'flight'})
        for name in BACK_ACTIONS.values(): self.assertTrue(callable(getattr(self.g, name)), name)

    def test_repeated_back_always_reaches_flight_or_a_question(self):
        for start in sorted(MENU_STATES - {'confirm', 'video_confirm', 'main_menu', 'campaign_over', 'new_campaign', 'challenge_setup'}):
            for docked in (True, False):
                with self.subTest(start=start, docked=docked):
                    self.g.docked = docked; self.g.state = start; self.g.pause_return = 'flight'
                    for name in BACK_TO_CALLER.values():
                        if name != 'pause_return': setattr(self.g, name, 'station' if docked else 'pause')
                    for _ in range(6):
                        if self.g.state == 'flight': break
                        self.g.back()
                    self.assertEqual(self.g.state, 'flight')


if __name__ == '__main__':
    unittest.main()

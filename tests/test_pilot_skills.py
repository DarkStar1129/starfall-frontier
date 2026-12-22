import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from pilot_skills import (BATTLE_XP, MAX_LEVEL, MAX_RANK, RETRAIN_COST, SKILLS, empty_pilot, level_for,  # noqa: E402
                          validate_pilot, xp_for_level)
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2


class PilotSkillTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.session_active = True

    def press(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0)); self.g.handle_events()

    def dock(self):
        g = self.g
        g.docked = True; g.player.pos = g.station_pos.copy(); g.player.vel = Vec2()
        g.open_menu('station')

    def labels(self):
        self.g.draw_interface()
        return {b['label']: b for b in self.g.ui_buttons}

    def test_levels(self):
        self.assertEqual([xp_for_level(n) for n in (1, 2, 3, 4)], [0, 250, 750, 1500])
        self.assertEqual([level_for(x) for x in (0, 249, 250, 749, 750)], [1, 1, 2, 2, 3])
        self.assertEqual(level_for(10**9), MAX_LEVEL)
        self.assertGreaterEqual(MAX_LEVEL - 1, len(SKILLS) * MAX_RANK)     # Every skill can be maxed.

    def test_experience_comes_from_play(self):
        g = self.g
        g.enemies = [Enemy('raider_scout', g.player.pos + Vec2(900, 0), 1)]
        g.enemies[0].take_damage(10**6)
        g.update(1 / 60)
        self.assertEqual(g.pilot['xp'], 12)
        g.record_stat('missions'); self.assertEqual(g.pilot['xp'], 62)
        g.record_stat('jumps'); self.assertEqual(g.pilot['xp'], 66)
        g.record_stat('ore_mined', 1); self.assertEqual(g.pilot['xp'], 66)       # Fractions carry...
        g.record_stat('ore_mined', 1); self.assertEqual(g.pilot['xp'], 67)       # ...until they add up.
        g.record_stat('scans'); self.assertEqual(g.pilot['xp'], 67)              # Not everything pays.
        g.record_stat('elites'); self.assertEqual(g.pilot['xp'], 107)
        g.record_stat('bosses'); self.assertEqual(g.pilot['xp'], 257)
        self.assertEqual(g.pilot_level(), 2)
        self.assertTrue(any('Pilot level 2! 1 skill point to spend' in n.text for n in g.notifications))
        # Discoveries and battles.
        before = g.pilot['xp']
        g.territory[g.systems[0].system_id] = {'owner': 'union', 'hold': 4}
        g.shift_territory(g.systems[0].system_id, 'helix')
        self.dock(); g.choose_offensive_side('defend'); g.settle_offensive(True)
        self.assertEqual(g.pilot['xp'], before + BATTLE_XP)
        # Nothing outside a campaign.
        g.session_active = False
        g.gain_xp(500)
        self.assertEqual(g.pilot['xp'], before + BATTLE_XP)

    def test_training_and_retraining(self):
        g = self.g
        hull = g.player.stats['hull_max']
        self.assertFalse(g.train_skill('hull'))                               # No points yet.
        g.pilot['xp'] = xp_for_level(5)
        self.assertEqual(g.skill_points(), 4)
        self.dock()
        self.assertIn('Pilot [P]', self.labels())
        self.press(main.pygame.K_p)
        self.assertEqual(g.state, 'pilot')
        g.draw_interface()
        self.assertEqual(sum(b['label'] == 'Train' and b['enabled'] for b in g.ui_buttons), len(SKILLS))
        for _ in range(MAX_RANK):
            self.assertTrue(g.train_skill('hull'))
        self.assertFalse(g.train_skill('hull'))                                # Highest rank.
        self.assertAlmostEqual(g.player.stats['hull_max'], hull * (1 + .06 * MAX_RANK))
        self.assertIn('Trained', self.labels())
        self.assertTrue(g.train_skill('gunnery'))
        self.assertEqual(g.skill_points(), 0)
        self.assertFalse(g.train_skill('piloting'))
        # Fitting previews and hull changes keep the pilot's skills.
        preview = copy.deepcopy(g.player); preview.recalculate_stats()
        self.assertAlmostEqual(preview.stats['hull_max'], g.player.stats['hull_max'])
        g.player = copy.deepcopy(g.player); g.link_pilot()
        g.pilot['xp'] = xp_for_level(6)
        g.train_skill('piloting')
        self.assertIs(g.player.skills, g.pilot['skills'])
        # Retraining at a station.
        cost = RETRAIN_COST * 5
        self.assertEqual(g.retrain_cost(), cost)
        g.player.credits = cost - 1
        g.request_retrain(); self.assertNotEqual(g.state, 'confirm')
        g.player.credits = cost
        g.request_retrain(); self.assertEqual(g.state, 'confirm')
        g.confirm_action()
        self.assertEqual((g.pilot['skills'], g.player.credits, g.skill_points()), ({}, 0, 5))
        self.assertAlmostEqual(g.player.stats['hull_max'], hull)
        g.back(); self.assertEqual(g.state, 'station')
        # From the pause menu.
        g.state, g.docked = 'flight', False
        g.open_menu('pause')
        self.labels()['Pilot skills']['action']()
        self.assertEqual(g.state, 'pilot')
        self.assertFalse(self.labels()['Retrain']['enabled'])
        g.back(); self.assertEqual(g.state, 'pause')

    def test_saves_and_new_game_plus(self):
        g = self.g
        g.pilot['xp'] = xp_for_level(4)
        g.train_skill('hull'); g.train_skill('hauling')
        expected = copy.deepcopy(g.pilot)
        stats = dict(g.player.stats)
        self.assertNotIn('skills', g.snapshot()['player'])
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(g.pilot, empty_pilot())
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(g.pilot, expected)
        self.assertIs(g.player.skills, g.pilot['skills'])
        self.assertAlmostEqual(g.player.stats['cargo_max'], stats['cargo_max'])
        data = copy.deepcopy(g.snapshot())
        data['version'] = 28; del data['pilot']
        self.assertEqual(g.prepare_load(data)['pilot'], empty_pilot())
        good = g.snapshot()['pilot']
        for bad in (None, {}, dict(good, extra=1), dict(good, xp=-1), dict(good, xp=1.5), dict(good, skills=[]),
                    dict(good, skills={'luck': 1}), dict(good, skills={'hull': 0}), dict(good, skills={'hull': MAX_RANK + 1}),
                    dict(good, xp=0)):
            with self.assertRaises((ValueError, TypeError, KeyError)):
                validate_pilot(copy.deepcopy(bad))
        data = copy.deepcopy(g.snapshot()); del data['pilot']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)
        # New Game+ keeps the pilot.
        g.unlock_blueprint_from_boss('warden_axiom')
        self.assertTrue(g.start_new_game_plus(g.player.ship_id))
        self.assertEqual(g.pilot, expected)
        self.assertIs(g.player.skills, g.pilot['skills'])


if __name__ == '__main__':
    unittest.main()

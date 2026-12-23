import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import main  # noqa: E402
from boss_gear import earned_modules  # noqa: E402
from campaign_mode import default_campaign  # noqa: E402
from challenges import (PATCH_SHARE, RULES, RUNS_FILE, TIME_LIMIT, empty_challenge, load_runs, new_challenge,  # noqa: E402
                        validate_challenge)
from wingmen import new_pilot  # noqa: E402


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.addCleanup(main.pygame.quit)
        self.g.settings['autosave'] = False

    def start(self, *rules, **campaign):
        self.g.new_game({**default_campaign(), **campaign}, challenge_rules=rules)
        self.g.player.credits = 50000
        self.g.enemies = []
        return self.g

    def dock(self):
        g = self.g; g.docked = True; g.player.pos = g.station_pos.copy(); g.open_menu('station')

    def fly(self, seconds=1 / 60):
        g = self.g; g.docked = False; g.state = 'flight'
        for _ in range(max(1, round(seconds * 60))):
            g.enemies = []; g.update(1 / 60)

    def win(self):
        self.g.trophies.update({k: 1 for k in self.g.trophies}); self.fly()

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    def test_rules_are_chosen_on_the_new_game_screen(self):
        g = self.g
        g.open_new_campaign()
        self.labels()['Challenge rules: none']['action']()
        self.assertEqual(g.state, 'challenge_setup')
        for name in ('Factory guns', 'Lone pilot', 'Patchwork', 'Patchwork'):
            label = next(k for k in self.labels() if k.startswith(name)); self.labels()[label]['action']()
        self.assertEqual(g.new_challenge_rules, ['lone', 'factory'])
        g.back(); self.assertEqual(g.state, 'new_campaign')
        self.assertIn('Challenge rules: 2', self.labels())
        self.labels()['Start: Standard / Challenge']['action']()
        self.assertEqual(g.challenge, {'rules': ['lone', 'factory'], 'state': 'running', 'result': None})
        g.open_new_campaign(); self.assertEqual(g.new_challenge_rules, [])
        self.labels()['Start: Standard']['action']()
        self.assertEqual(g.challenge, empty_challenge())

    def test_lone_pilot(self):
        for rules, blocked in ((('lone',), True), (('factory',), False)):
            g = self.start(*rules); self.dock()
            pilot = g.wingman_roster()[0]
            self.assertEqual('Lone pilot' in g.wingman_hire_problem(pilot), blocked)
            self.assertEqual(g.hire_wingman(pilot), not blocked)

    def test_old_faithful(self):
        for rules, blocked in ((('faithful',), True), (('lone',), False)):
            g = self.start(*rules); self.dock(); g.open_menu('shipyard')
            viper = list(g.catalog['ships']).index('viper')
            self.assertEqual(g.apply_fleet('shipyard', viper), not blocked)
            self.assertEqual(g.player.ship_id, 'rustwing' if blocked else 'viper')
            g.draw()

    def test_patchwork(self):
        g = self.start('patchwork'); self.dock(); full = g.player.stats['hull_max']
        g.player.hull = 10
        self.assertEqual(g.station_repair_cost(), int((full * PATCH_SHARE - 10) * .65))
        g.repair_at_station(); self.assertAlmostEqual(g.player.hull, full * PATCH_SHARE)
        g.player.hull = full * .9
        self.assertEqual(g.station_repair_cost(), 0)
        g.repair_at_station(); self.assertAlmostEqual(g.player.hull, full * .9)      # Repairs never take hull away.
        self.assertEqual(g.ship_repair_scrap(), 0)
        g.player.modules['utility'] = 'repair_nanobots'; g.player.recalculate_stats(); g.player.time_since_hit = 999
        g.player.hull = full * PATCH_SHARE - 1; self.fly(2); self.assertAlmostEqual(g.player.hull, full * PATCH_SHARE)
        g.player.hull = full * .9; self.fly(1); self.assertAlmostEqual(g.player.hull, full * .9)
        g.docked = False; g.state = 'flight'
        g.player.take_damage(10**6); g.begin_destruction(); g.update_destruction(60)
        self.assertAlmostEqual(g.player.hull, full * PATCH_SHARE)
        g.end_challenge('over'); self.dock(); g.repair_at_station(); self.assertEqual(g.player.hull, full)

    def test_factory_guns(self):
        for rules, blocked in ((('factory',), True), (('lone',), False)):
            g = self.start(*rules); self.dock()
            g.player.inventory.update(weapon_parts=99, research_data=99, alien_fragments=99)
            g.open_weapon_upgrades()
            self.assertEqual(next(b for k, b in self.labels().items() if k.startswith('Upgrade to'))['enabled'], not blocked)
            self.assertEqual(g.upgrade_weapon('pulse_laser'), not blocked)
            self.assertEqual(g.player.weapon_upgrades == {}, blocked)

    def test_the_clock_warns_and_runs_out(self):
        g = self.start('clock', 'lone'); g.notifications = []
        g.play_seconds = TIME_LIMIT - 1800.01; self.fly(.1)
        self.assertEqual(sum('30 minutes' in n.text for n in g.notifications), 1)
        g.play_seconds = TIME_LIMIT - .01; self.fly()
        self.assertEqual(g.challenge['state'], 'failed')
        self.assertEqual(g.rule_problem('lone'), '')
        self.win()
        self.assertEqual((g.challenge['state'], g.challenge_runs), ('failed', []))

    def test_finishing_records_the_run_and_lifts_the_rules(self):
        g = self.start('lone', 'faithful', 'clock', difficulty='hard')
        g.play_seconds = 5000.0; g.statistics.update(kills=40, ships_lost=2)
        g.trophies['grim_voss'] = 1; self.fly()
        self.assertTrue(g.challenge_on())
        g.cycle_difficulty(); self.assertEqual(g.campaign['difficulty'], 'hard')
        self.win()
        self.assertEqual((g.challenge['state'], g.challenge['result']['kills']), ('done', 40))
        self.assertEqual(g.rule_problem('lone'), '')
        self.assertTrue({'challenger', 'purist'} <= set(g.achievements))
        run, = load_runs(self.path / RUNS_FILE)
        self.assertEqual((run['rules'], run['difficulty'], run['kills'], run['ships_lost']), (['lone', 'faithful', 'clock'], 'hard', 40, 2))
        # The results open by themselves shortly after, but not in the middle of a fight.
        for _ in range(5 * 60):
            g.join_fight(); self.fly()
        self.assertEqual(g.state, 'flight')
        g.end_fight(); self.fly(); self.assertEqual(g.state, 'challenge')
        self.labels()['Fly on']['action'](); self.assertEqual(g.state, 'flight')
        self.fly(1); self.assertEqual(g.state, 'flight')
        g.open_menu('pause'); self.labels()['Challenge run']['action'](); g.draw(); g.back(); self.assertEqual(g.state, 'pause')
        g.player.owned_modules |= earned_modules(g.trophies)
        self.assertTrue(g.save_game('slot_1')); self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(g.challenge['result']['kills'], 40)

    def test_finishing_again_from_an_older_save_keeps_the_best_time(self):
        g = self.start('lone'); g.play_seconds = 4000.0; self.assertTrue(g.save_game('slot_1'))
        for seconds, best in ((5000.0, 5000), (4500.0, 4500), (6000.0, 4500)):
            self.assertTrue(g.load_game(g.save_path('slot_1'))); self.assertTrue(g.challenge_on())
            g.play_seconds = seconds; self.win()
            self.assertEqual([round(r['seconds']) for r in g.challenge_runs], [best])
        self.start('lone', 'factory'); g.play_seconds = 9000.0; self.win()
        self.assertEqual([len(r['rules']) for r in g.challenge_runs], [2, 1])      # More rules rank first.

    def test_giving_up(self):
        g = self.start('lone'); g.open_menu('pause'); g.open_challenge()
        self.labels()['Give up challenge']['action'](); g.confirm_action()
        self.assertEqual((g.state, g.challenge['state']), ('challenge', 'failed'))
        self.assertNotIn('Give up challenge', self.labels())

    def test_ironman_and_new_game_plus(self):
        g = self.start('lone', ironman=True)
        g.player.take_damage(10**6); g.begin_destruction(); g.update_destruction(60)
        self.assertIn('Challenge', g.campaign_summary['label'])
        g = self.start('lone'); self.win()
        self.assertTrue(g.start_new_game_plus('rustwing'))
        self.assertEqual(g.challenge, empty_challenge())

    def test_saves(self):
        g = self.start('faithful', 'clock'); self.assertTrue(g.save_game('slot_1'))
        g.refresh_saves(); self.assertIn('Standard / Challenge', g.save_description(next(r for r in g.save_rows if r['key'] == 'slot_1')))
        data = json.loads(g.save_path('slot_1').read_text())
        old = copy.deepcopy(data); del old['challenge']
        with self.assertRaises(ValueError): g.prepare_load(old)
        old['version'] = 35; self.assertEqual(g.prepare_load(old)['challenge'], empty_challenge())
        done = {**g.run_figures()}
        for bad in (None, {}, {**new_challenge(['lone']), 'state': 'none'}, {**new_challenge(['lone']), 'rules': ['fly_naked']},
                    {**new_challenge(['lone']), 'rules': ['clock', 'lone']}, {**new_challenge(['lone']), 'state': 'done'},
                    {**new_challenge(['lone']), 'result': done}, {'rules': ['lone'], 'state': 'done', 'result': {**done, 'kills': -1}},
                    {'rules': ['lone'], 'state': 'done', 'result': {**done, 'weapon': 'spoon'}}):
            with self.assertRaises((ValueError, TypeError)): validate_challenge(bad)
        validate_challenge({'rules': ['lone'], 'state': 'done', 'result': done})

    def test_a_damaged_profile_file_is_survivable(self):
        path = self.path / RUNS_FILE
        for text in ('nonsense', '[]', '{"runs": 5}', '{"runs": [1, {}, {"when": "x"}]}'):
            path.write_text(text); self.assertEqual(load_runs(path), [])

    def test_every_page_draws(self):
        for size in (1.0, 1.3):
            g = self.start(*RULES); g.settings['text_scale'] = size; g.refresh_fonts()
            g.wingmen['pilots'] = [new_pilot('Ada Quill', 'gunner', 0)]
            for step in ('running', 'done', 'failed'):
                if step == 'done': self.win()
                if step == 'failed': g.challenge.update(state='failed', result=None)
                g.open_menu('pause'); g.draw(); g.open_challenge(); g.draw(); g.open_challenge_runs(); g.draw(); g.back()
                self.assertEqual(g.state, 'challenge')


if __name__ == '__main__':
    unittest.main()

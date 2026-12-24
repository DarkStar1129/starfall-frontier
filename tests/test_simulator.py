import copy
import json
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from fleet_data import BUILDS  # noqa: E402
from simulator import BLOCKED, MAX_RUNS, STARTER  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class SimulatorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.player.credits = 50000; self.dock()

    def dock(self):
        g = self.g; g.player.pos = Vec2(g.station_pos); g.docked = True; g.state = 'station'

    def record(self):
        """The whole campaign as a save would hold it, without the time it was taken."""
        data = json.loads(json.dumps(self.g.snapshot('x'))); data.pop('saved_at'); return data

    def begin(self, **setup):
        g = self.g; g.open_simulator(); g.sim_setup.update(setup); self.assertTrue(g.start_simulation()); return g.simulation

    def kill_all(self):
        for e in self.g.enemies: e.hull = 0; e.alive = False

    def run_until_over(self, frames=120):
        for _ in range(frames):
            if not self.g.simulation: return
            self.g.update(DT)
        self.fail('the simulation did not end')

    def press(self, key): self.g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0, unicode=''))

    def files(self): return {p.name: p.read_bytes() for p in self.path.iterdir() if p.is_file()}

    def test_a_won_fight_leaves_the_campaign_exactly_as_it_was(self):
        g = self.g; g.hire_wingman(g.wingman_roster()[0]); g.player.hull -= 30; g.player.owned_weapons.add('kinetic_cannon'); g.enemies = g.enemies[:1]; g.write_log('ship', 'x'); g.fought = ['grim_voss', 'raider_gunship']
        g.check_achievements(); before, files, rng = self.record(), self.files(), random.getstate()
        self.begin(kind='raider_gunship', count=3, threat=4, elite='volatile'); self.assertFalse(g.session_active); self.assertEqual(len(g.enemies), 3); self.assertEqual(g.player.hull, g.player.stats['hull_max'])
        for _ in range(60): g.update(DT)
        g.player.credits += 5; g.player.inventory['scrap'] = 99; g.wingmen['pilots'][0]['kills'] += 3; g.record_stat('kills', 50); g.gain_xp(900); g.write_log('ship', 'y'); self.assertFalse(g.save_game('slot_1')); self.assertFalse(g.autosave('x'))
        self.kill_all(); self.run_until_over()
        self.assertEqual((g.state, g.sim_tab, g.docked, g.session_active), ('simulator', 'results', True, True)); self.assertEqual(g.sim_runs[0]['outcome'], 'won'); self.assertEqual(random.getstate(), rng); self.assertEqual(self.record(), before); self.assertEqual(self.files(), files)
        self.assertTrue(g.save_game('slot_1'))

    def test_a_lost_fight_costs_nothing_even_in_ironman(self):
        g = self.g; g.new_game({**g.campaign, 'ironman': True}); self.dock(); g.autosave('x'); before, files = self.record(), self.files()
        self.begin(); g.player.take_damage(9999); self.assertEqual(g.player.hull, 0); g.update(DT); g.draw(); self.assertEqual(g.simulation['outcome'], 'lost'); self.run_until_over()
        self.assertEqual((g.state, g.sim_runs[0]['outcome'], g.sim_runs[0]['left']), ('simulator', 'lost', 0)); self.assertEqual(self.record(), before); self.assertEqual(self.files(), files); self.assertTrue(g.ironman()); self.assertEqual(g.statistics['ships_lost'], 0)

    def test_beating_a_boss_gives_nothing(self):
        g = self.g; g.fought = ['grim_voss', 'warden_axiom']; before = self.record()
        for kind in g.fought: self.begin(kind=kind); self.assertEqual(len(g.enemies), 1); self.kill_all(); self.run_until_over(); self.assertEqual(self.record(), before)
        self.assertEqual(len(g.sim_runs), 2); self.assertNotIn('railgun', g.player.owned_weapons)

    def test_only_hostiles_you_have_fought_are_offered(self):
        g = self.g; g.fought = []; self.assertEqual(g.sim_opponents(), [STARTER]); g.log_hurt('cutter_drone', 5); g.log_hurt('mines', 5); g.docked = False; g.state = 'flight'
        g.spawn_enemy('grim_voss', g.player.pos + Vec2(500, 0), 1); e = g.enemies[-1]; e.take_damage(10, Vec2(1, 0)); g.log_wing_hit(e, 999, ''); g.fought = sorted({*g.fought, 'hush_node'}); self.assertEqual(g.sim_opponents(), [STARTER, 'cutter_drone', 'grim_voss']); self.assertTrue(g.save_game('slot_1'))
        civilian = next(k for k in main.ENEMY_STATS if k.startswith('trader')); g.log_hurt(civilian, 5); self.assertNotIn(civilian, g.fought)

    def test_borrowed_ships_and_weapons(self):
        g = self.g; before = self.record(); index = next(i for i, b in enumerate(BUILDS) if b['hull'] == 'bastion'); self.begin(ship=index)
        self.assertEqual(g.player.ship_id, 'bastion'); g.end_simulation(); self.assertEqual(self.record(), before); self.assertEqual(g.player.ship_id, 'rustwing')
        for i in range(len(BUILDS)): g.sim_setup.update(ship=i, weapons=['', '', '']); self.assertEqual(g.sim_ship()[1], [], BUILDS[i]['name'])
        g.sim_setup['ship'] = index; g.sim_setup['weapons'][0] = 'void_lance'; ship, errors = g.sim_ship(); self.assertEqual(ship.weapons[0], 'void_lance'); self.assertEqual(self.record(), before)
        g.sim_setup.update(ship=next(i for i, b in enumerate(BUILDS) if b['hull'] == 'viper'), weapons=['void_lance'] * 3); self.assertTrue(g.sim_ship()[1]); self.assertFalse(g.start_simulation()); self.assertIsNone(g.simulation); self.assertTrue(g.session_active); g.open_simulator(); g.draw()

    def test_choices_step_and_stay_valid(self):
        g = self.g; g.open_simulator(); g.fought = ['grim_voss']; self.assertEqual(g.sim_choice('threat'), g.systems[0].difficulty); g.step_sim_choice('count', -1); self.assertEqual(g.sim_choice('count'), 6); g.choose_sim_opponent('grim_voss'); self.assertEqual(g.sim_choice('count'), 1)
        self.assertEqual(g.sim_options('elite'), ['']); g.choose_sim_opponent(STARTER); g.statistics['elites'] = 1; g.step_sim_choice('elite', 1); self.assertTrue(g.sim_choice('elite')); self.assertIn('Clear', g.sim_options('hazard')); self.assertNotIn('Gravity Wells', g.sim_options('hazard'))
        g.step_sim_choice(1, 1); self.assertTrue(g.sim_setup['weapons'][1]); g.step_sim_choice('ship', 1); self.assertEqual(g.sim_setup['weapons'], ['', '', '']); self.assertEqual(g.sim_options('wing'), [False])

    def test_hazards_work_in_the_arena(self):
        g = self.g
        for system in g.systems: system.discovered = True
        before = self.record()
        for hazard in g.sim_options('hazard'):
            self.begin(hazard=hazard, kind=STARTER, count=2, threat=3); self.assertEqual(g.hazard(), hazard)
            for _ in range(20): g.update(DT)
            g.draw(); g.end_simulation(); self.assertEqual(self.record(), before, hazard)

    def test_wingmen_come_only_if_you_want(self):
        g = self.g; g.hire_wingman(g.wingman_roster()[0]); before = self.record(); self.begin(wing=True); self.assertEqual(len(g.active_wingmen()), 1); g.wingmen['pilots'][0].update(hull=0.0, shield=0.0); g.update(DT); self.assertTrue(g.wingmen['pilots'][0]['down']); g.end_simulation(); self.assertEqual(self.record(), before)
        self.begin(wing=False); self.assertEqual(g.active_wingmen(), []); g.end_simulation(); self.assertEqual(self.record(), before)

    def test_flight_controls_that_leave_the_arena_do_nothing(self):
        g = self.g; self.begin()
        for action in BLOCKED: self.press(g.settings['bindings'][action]); self.assertEqual((g.state, g.show_map), ('flight', False), action)
        self.press(main.pygame.K_F5); self.press(main.pygame.K_F9); self.assertEqual(g.state, 'flight'); self.assertEqual([label.split()[0] for _, label, _ in g.flight_buttons()], ['Orders', 'Help']); self.assertFalse(g.near_beacon()); g.draw()
        self.press(g.settings['bindings']['Nearest hostile']); self.assertIsNotNone(g.selected_hostile()); g.draw(); self.press(g.settings['bindings']['Cycle weapon']); self.assertEqual(g.player.selected_weapon, 1)

    def test_pause_offers_restart_and_end(self):
        g = self.g; before = self.record(); self.begin(count=2); self.press(main.pygame.K_ESCAPE); self.assertEqual(g.state, 'pause'); g.draw(); labels = {b['label']: b['action'] for b in g.ui_buttons}; self.assertNotIn('Save game', labels); self.assertNotIn('Main menu', labels)
        self.kill_all(); labels['Restart the fight'](); self.assertEqual((g.state, len(g.enemies), g.simulation['seconds'], g.sim_runs), ('flight', 2, 0, [])); g.open_pause(); g.draw(); next(b['action'] for b in g.ui_buttons if b['label'] == 'End the simulation')(); self.assertEqual((g.state, g.sim_runs[0]['outcome']), ('simulator', 'left')); self.assertEqual(self.record(), before); g.back(); self.assertEqual(g.state, 'station')

    def test_closing_the_window_can_still_save_the_campaign(self):
        g = self.g; before = self.record(); self.begin(); g.request_quit(); self.assertIsNone(g.simulation); self.assertEqual((g.state, g.quit_requested), ('confirm', False)); g.save_and_quit(); self.assertTrue(g.quit_requested); g.new_game(); self.assertTrue(g.load_game(g.save_path())); self.assertEqual(g.player.credits, before['player']['credits'])
        g.new_game({**g.campaign, 'ironman': True}); self.dock(); self.begin(); g.request_quit(); self.assertTrue(g.quit_requested); self.assertTrue(g.save_path('ironman').exists())

    def test_losing_focus_pauses(self):
        g = self.g; self.begin(); g.dispatch_event(main.pygame.event.Event(main.pygame.WINDOWFOCUSLOST)); self.assertEqual(g.state, 'pause')

    def test_results(self):
        g = self.g; self.begin(); g.player.energy = 999; shot = g.player.fire(); g.log_shot(shot); shot.pos = Vec2(g.enemies[0].pos); g.projectiles = [shot]; g.update(DT); g.log_hurt(STARTER, 12); g.player.hull -= 12; g.end_simulation(); run = g.sim_runs[0]
        self.assertEqual(run['weapons'][0][0], 'pulse_laser'); self.assertGreater(run['dealt'], 0); self.assertEqual((run['taken'], run['worst']), (12, 'Raider Scout')); self.assertLess(run['left'], 1); g.draw(); self.assertEqual(g.combat_stats['weapons'], {})
        for _ in range(MAX_RUNS + 1): self.begin(); g.end_simulation()
        self.assertEqual(len(g.sim_runs), MAX_RUNS); g.draw(); next(b for b in g.ui_buttons if b['label'] == 'Fight again')['action'](); self.assertTrue(g.simulation); g.end_simulation(); g.new_game(); self.assertEqual(g.sim_runs, [])

    def test_an_unsafe_campaign_does_not_start(self):
        g = self.g; g.open_simulator(); g.player.credits = -5; self.assertFalse(g.start_simulation()); self.assertIsNone(g.simulation); self.assertTrue(g.session_active); g.player.credits = 5; g.docked = False; self.assertFalse(g.start_simulation())

    def test_station_key_opens_it(self):
        g = self.g; self.press(main.pygame.K_t); self.assertEqual(g.state, 'simulator'); g.draw(); self.press(main.pygame.K_ESCAPE); self.assertEqual(g.state, 'station'); g.draw(); self.assertTrue(any(b['label'].startswith('Combat simulator') for b in g.ui_buttons))

    def test_saves_older_saves_and_bad_records(self):
        g = self.g; g.fought = ['grim_voss', 'raider_scout']; g.log_hurt('cutter_drone', 5); g.trophies['stoker'] = 0; self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); g.new_game(); self.assertTrue(g.load_game(path)); self.assertEqual(g.fought, ['cutter_drone', 'grim_voss', 'raider_scout'])
        good = json.loads(path.read_text()); old = copy.deepcopy(good); old['version'] = 42; del old['fought']; fought = g.prepare_load(old)['fought']; self.assertIn('cutter_drone', fought); self.assertNotIn('grim_voss', fought); self.assertEqual(fought, sorted(set(fought)))
        for value in (None, {}, ['ghost'], ['raider_scout', 'grim_voss'], ['raider_scout'] * 2, [3], [['raider_scout']]):
            with self.assertRaises(ValueError): g.prepare_load({**copy.deepcopy(good), 'fought': value})


if __name__ == '__main__':
    unittest.main()

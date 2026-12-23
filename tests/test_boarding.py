import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from boarding import (BLAST_RANGE, BOARD_RANGE, BRIG, DISABLE_ENERGY, FUSE, JOBS, MAX_HULKS, empty_boarding,  # noqa: E402
                      validate_boarding)
from smuggling_data import GOODS  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class BoardingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.enemies = []; g.loot = []; g.clear_traffic(); g.traffic.update(clock=600, arrivals=600)
        g.player.pos = Vec2(1500, 1500); g.player.energy = 100

    def weak(self, kind='raider_scout', offset=(120, 0), elite=''):
        g = self.g; g.spawn_enemy(kind, g.player.pos + Vec2(offset), 1, elite=False); enemy = g.enemies[-1]
        enemy.hull, enemy.shield, enemy.elite = enemy.hull_max * .3, 0, elite
        return enemy

    def hulk(self, kind='raider_scout', **kwargs):
        g = self.g; self.assertTrue(g.disable_ship(self.weak(kind, **kwargs))); return g.hulks[-1]

    def fly(self, seconds):
        for _ in range(round(seconds / DT)): self.g.update(DT)

    def do(self, hulk, job):
        self.assertTrue(self.g.start_job(hulk, job)); self.fly(JOBS[job] + .1); self.assertTrue(hulk.done(job))

    def interact(self):
        g = self.g; g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=g.settings['bindings']['Interact']))

    def click(self, label):
        self.g.draw(); button = next(b for b in self.g.ui_buttons if b['label'].startswith(label)); self.assertTrue(button['enabled'], label); button['action']()

    def save_and_load(self):
        g = self.g; self.assertTrue(g.save_game('slot_1'), [n.text for n in g.notifications]); self.assertTrue(g.load_game(g.save_path('slot_1')))

    # Disabling ------------------------------------------------------------
    def test_only_weak_ships_close_by_can_be_disabled(self):
        g = self.g; enemy = self.weak(); self.assertIs(g.ship_to_disable(), enemy)
        for change in (dict(hull=enemy.hull_max * .6), dict(shield=enemy.shield_max * .5), dict(boss=True), dict(guarded=True), dict(pos=g.player.pos + Vec2(500, 0)), dict(kind='patrol_union'), dict(alive=False)):
            old = {k: getattr(enemy, k) for k in change}
            for k, v in change.items(): setattr(enemy, k, v)
            self.assertIsNone(g.ship_to_disable(), change)
            for k, v in old.items(): setattr(enemy, k, v)
        self.assertIs(g.ship_to_disable(), enemy)

    def test_disabling_counts_as_a_kill_without_loot(self):
        g = self.g; before, sites, score = g.statistics['kills'], len(g.pois), g.player.score; mission = g.mission_factory('offer_0', 'x', 'x', 'kill', 'raider_scout', 1, {'credits': 1}, g.systems[0].system_id)
        mission.active = True; g.missions.append(mission); hulk = self.hulk()
        self.assertEqual((g.enemies, g.loot, len(g.pois)), ([], [], sites)); self.assertEqual(g.statistics['kills'], before + 1); self.assertTrue(mission.completed)
        self.assertGreater(g.player.score, score); self.assertEqual(g.player.energy, 100 - DISABLE_ENERGY); self.assertEqual(hulk.fuse, FUSE)

    def test_disabling_takes_energy_and_there_is_a_limit(self):
        g = self.g; g.player.energy = DISABLE_ENERGY - 1; enemy = self.weak(); self.assertFalse(g.disable_ship(enemy)); self.assertTrue(enemy.alive)
        for _ in range(MAX_HULKS): g.player.energy = 100; g.disable_ship(self.weak())
        g.player.energy = 100; self.assertEqual(len(g.hulks), MAX_HULKS); self.assertFalse(g.disable_ship(enemy)); self.assertIsNone(g.ship_to_disable())

    def test_elites_pay_their_bounty_and_do_not_blow_up(self):
        g = self.g; credits, hull = g.player.credits, g.player.hull + g.player.shield; hulk = self.hulk(elite='volatile'); self.assertTrue(hulk.elite)
        self.assertGreater(g.player.credits, credits); self.assertEqual(g.player.hull + g.player.shield, hull); self.assertEqual(g.statistics['elites'], 1)

    def test_the_keys(self):
        g = self.g; self.weak(); g.draw(); self.interact(); self.assertEqual(len(g.hulks), 1); self.interact(); self.assertEqual(g.state, 'board')
        self.click('Copy the computer'); self.assertEqual((g.state, g.hulks[0].job), ('flight', 'computer')); g.draw(); self.interact(); g.back(); self.assertEqual(g.state, 'flight')

    def test_your_target_comes_before_the_station(self):
        g = self.g; g.player.pos = g.station_pos + Vec2(0, 100); enemy = self.weak(); g.target = ('enemy', enemy); self.interact(); self.assertFalse(g.docked); self.assertFalse(enemy.alive)

    # Aboard ---------------------------------------------------------------
    def test_cargo(self):
        g = self.g; g.traffic_rng.random = lambda: 0; hulk = self.hulk(); self.do(hulk, 'cargo'); self.assertGreaterEqual(len(g.loot), 4)
        self.assertTrue(any(item.kind in GOODS for item in g.loot)); self.assertEqual(g.statistics['boarded'], 1); self.assertFalse(g.start_job(hulk, 'cargo'))

    def test_computer(self):
        g = self.g; data = g.player.inventory['research_data']; hidden = [p for p in g.pois if not p.discovered and not p.boss_kind and not p.story_id]; hulk = self.hulk(); self.do(hulk, 'computer')
        self.assertGreater(g.player.inventory['research_data'], data); self.assertEqual(sum(p.discovered for p in hidden), 1)
        for p in g.pois: p.discovered = True
        known = sum(s.discovered for s in g.systems); g.hulks = []; self.do(self.hulk(), 'computer'); self.assertEqual(sum(s.discovered for s in g.systems), known + 1)
        for s in g.systems: s.discovered = True
        g.hulks = []; self.do(self.hulk(), 'computer')

    def test_captives_are_paid_for_at_a_station(self):
        g = self.g; self.do(self.hulk(), 'crew'); count, worth = g.boarding['captives'], g.boarding['worth']; self.assertTrue(2 <= count <= 4); self.assertEqual(worth, count * 40)
        g.hulks = []; credits, standing = g.player.credits, g.reputation['standings']['union']; g.player.pos = Vec2(g.station_pos); self.interact(); self.assertTrue(g.docked)
        self.assertEqual(g.player.credits, credits + worth); self.assertEqual(g.boarding, empty_boarding()); self.assertGreater(g.reputation['standings']['union'], standing)

    def test_the_brig_fills_up(self):
        g = self.g; g.boarding = {'captives': BRIG - 1, 'worth': 200}; self.do(self.hulk(), 'crew'); self.assertEqual(g.boarding['captives'], BRIG)
        g.hulks = []; hulk = self.hulk(); self.assertNotIn('crew', g.open_jobs(hulk)); self.assertFalse(g.start_job(hulk, 'crew')); g.open_boarding(hulk); g.draw()
        g.player.modules['utility'] = 'boarding_bay'; self.assertEqual(g.brig_room(), 6); self.assertLess(g.job_seconds(hulk, 'crew'), JOBS['crew'])

    def test_machines_have_no_crew(self):
        for kind in ('mining_drone', 'sentinel_probe'):
            hulk = self.hulk(kind); self.assertEqual(hulk.jobs(), ['cargo', 'computer']); self.g.open_boarding(hulk); self.g.draw(); self.g.back(); self.g.hulks = []
        self.assertIn('crew', self.hulk('cult_interceptor').jobs())

    def test_work_stops_out_of_range_and_goes_on(self):
        g = self.g; hulk = self.hulk(); g.start_job(hulk, 'cargo'); self.fly(2); done = hulk.work['cargo']; self.assertGreater(done, 1.5)
        g.player.pos += Vec2(0, BOARD_RANGE + 200); self.fly(1); self.assertEqual(hulk.work['cargo'], done); self.assertIn('Too far', g.boarding_line()); g.player.pos = Vec2(hulk.pos); self.fly(1); self.assertGreater(hulk.work['cargo'], done)
        g.start_job(hulk, 'crew'); self.assertGreater(hulk.work['cargo'], done); self.assertEqual(hulk.job, 'crew')

    def test_the_explosion(self):
        for distance, hurt in ((60, True), (BLAST_RANGE + 40, False)):
            g = self.g; hulk = self.hulk(); hulk.vel = Vec2(); hulk.fuse = .1; sites = len(g.pois); g.player.pos = hulk.pos + Vec2(distance, 0); g.player.shield = g.player.stats['shield_max']; before = g.player.shield
            self.fly(.2); self.assertEqual((g.hulks, len(g.pois)), ([], sites + 1)); self.assertEqual(g.player.shield < before - 5, hurt); g.player.pos = Vec2(1500, 1500)

    def test_leaving_and_losing_your_ship(self):
        g = self.g; self.hulk(); g.boarding = {'captives': 2, 'worth': 80}; g.player.credits = 5000; g.player.pos = g.station_pos + Vec2(0, 100); g.systems[1].discovered = True; g.jump_to_system(1)
        self.assertEqual((g.current_system, g.hulks), (1, [])); self.assertEqual(g.boarding['captives'], 2); g.player.hull = 0; g.update(DT); self.assertEqual(g.boarding, empty_boarding())

    # Saves ----------------------------------------------------------------
    def test_boarding_survives_a_save(self):
        g = self.g; hulk = self.hulk(); self.do(hulk, 'crew'); g.start_job(hulk, 'cargo'); self.fly(1); record = json.loads(json.dumps(g.boarding_record())); self.save_and_load()
        self.assertEqual(g.boarding_record(), record); self.fly(JOBS['cargo']); self.assertTrue(g.hulks[0].done('cargo')); g.new_game(); self.assertEqual((g.hulks, g.boarding), ([], empty_boarding()))

    def test_older_saves_and_bad_records(self):
        g = self.g; self.hulk(); self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); data = json.loads(path.read_text()); good = data['boarding']; validate_boarding(good)
        old = copy.deepcopy(data); old['version'] = 38; del old['boarding']; del old['statistics']['boarded']; path.write_text(json.dumps(old)); self.assertTrue(g.load_game(path))
        self.assertEqual((g.hulks, g.boarding, g.statistics['boarded']), ([], empty_boarding(), 0))
        hulk = good['hulks'][0]
        for bad in (None, {}, {**good, 'captives': -1}, {**good, 'captives': 3}, {**good, 'worth': 50}, {**good, 'hulks': [hulk] * (MAX_HULKS + 1)}, {**good, 'hulks': [{**hulk, 'job': 'cargo'}] * 2},
                    *({**good, 'hulks': [{**hulk, **change}]} for change in (dict(kind='grim_voss'), dict(kind='x'), dict(fuse=99), dict(pos=[-5, 0]), dict(job='dance'), dict(work={}), dict(work={**hulk['work'], 'cargo': 99}), dict(elite='volatile'), dict(name=''), dict(kind='mining_drone', job='crew')))):
            with self.assertRaises((ValueError, KeyError)): validate_boarding(bad)


if __name__ == '__main__':
    unittest.main()

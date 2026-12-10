"""Living sector: patrols regroup, sites appear and unrest grows in systems left alone."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from living_sector import (
    MAX_EVENT_SITES, MAX_PRESSURE, empty_activity, patrol_cap, pressure_growth, unrest_level)
from persistence import read_json

STATION, WILD, OTHER = 0, 2, 4  # system 0 has a station; systems 2 and 4 do not


class LivingSectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        for system in self.g.systems:
            system.discovered = True
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def jump(self, index):
        self.g.docked = False
        self.g.jump_to_system(index)
        self.assertEqual(self.g.current_system, index)

    def wander(self, count, avoid):
        """Make `count` jumps between two systems other than `avoid`."""
        stops = [i for i in (1, 3, 5, 6, 7) if i != avoid][:2]
        for step in range(count):
            self.jump(stops[step % 2] if self.g.current_system != stops[step % 2] else stops[(step + 1) % 2])

    def record(self, index):
        return self.g.sector_activity['systems'][self.g.systems[index].system_id]

    def test_growth_rules(self):
        wild, station = self.g.systems[WILD], self.g.systems[STATION]
        self.assertEqual([pressure_growth(wild, n) for n in range(6)], [0, 0, 0, 1, 2, 3])
        self.assertEqual([pressure_growth(station, n) for n in range(7)], [0, 0, 0, 0, 1, 1, 2])
        self.assertEqual([unrest_level(p) for p in (0, 2, 3, 6, 9)], [0, 0, 1, 2, 3])
        self.assertEqual(patrol_cap(wild, 2), 4 + wild.difficulty)

    def test_quick_return_changes_nothing(self):
        self.jump(WILD)
        enemies = len(self.g.enemies)
        self.jump(OTHER)
        self.jump(WILD)
        self.assertEqual(len(self.g.enemies), enemies)
        self.assertEqual(self.record(WILD)['pressure'], 0)

    def test_unrest_grows_while_away_and_shows_on_the_map(self):
        self.jump(WILD)
        self.g.enemies.clear(); self.g.store_current_system_state()
        self.jump(OTHER)
        self.assertEqual(self.g.system_unrest(WILD)[1], 'Calm')
        self.wander(11, avoid=WILD)
        self.assertEqual(self.g.system_pressure(WILD), MAX_PRESSURE)
        self.assertEqual(self.g.system_unrest(WILD)[1], 'Overrun')
        self.assertTrue(any('Hostile activity rising' in n.text for n in self.g.notifications))
        self.g.open_menu('sector'); self.g.sector_selection = WILD; self.g.draw()
        self.jump(WILD)
        level = unrest_level(self.record(WILD)['pressure'])
        self.assertEqual(level, 3)
        self.assertEqual(len(self.g.enemies), patrol_cap(self.g.systems[WILD], level))
        self.assertTrue(any('Patrols have regrouped' in n.text for n in self.g.notifications))
        threat = max(e.hull_max / main.ENEMY_STATS[e.kind]['hull'] for e in self.g.enemies)
        self.assertGreater(threat, 1.0, 'contested patrols fly at a higher threat')

    def test_patrols_never_exceed_the_cap(self):
        self.jump(WILD)
        self.jump(OTHER); self.wander(3, avoid=WILD)
        before = len(self.g.enemies)
        self.jump(WILD)
        self.assertLessEqual(len(self.g.enemies), max(before, patrol_cap(self.g.systems[WILD], unrest_level(self.record(WILD)['pressure']))))
        self.assertTrue(all(e.pos.distance_to(self.g.player.pos) >= 500 for e in self.g.enemies[-3:]))

    def test_kills_and_cleared_sites_ease_unrest(self):
        self.jump(WILD)
        self.record(WILD)['pressure'] = 7
        enemy = self.g.enemies[0] if self.g.enemies else None
        if enemy is None:
            self.g.spawn_enemy('raider_scout', self.g.player.pos + main.Vec2(900, 0), 1)
            enemy = self.g.enemies[0]
        enemy.alive = False
        self.g.update(0.016)
        self.assertEqual(self.record(WILD)['pressure'], 6)
        site = main.POI('Smuggler Cache', self.g.player.pos + main.Vec2(120, 0), 1, 'Raiders', name='Calm Test Cache')
        self.g.pois.append(site)
        self.g.activate_poi(site)
        self.assertEqual(self.record(WILD)['pressure'], 4)
        self.assertTrue(any('unrest eased: Restless' in n.text for n in self.g.notifications))
        self.record(WILD)['pressure'] = 1
        self.g.ease_unrest(5)
        self.assertEqual(self.record(WILD)['pressure'], 0)

    def test_events_add_sites_and_are_capped(self):
        self.jump(WILD)
        self.jump(OTHER)
        spawned = []
        for _ in range(12):
            self.wander(4, avoid=WILD)
            self.jump(WILD)
            spawned.extend(self.record(WILD)['events'])
            names = [p.name for p in self.g.pois]
            self.assertEqual(len(names), len(set(names)), 'site names stay unique')
            self.assertLessEqual(len(self.record(WILD)['events']), MAX_EVENT_SITES)
            for name in self.record(WILD)['events']:
                poi = next(p for p in self.g.pois if p.name == name)
                self.assertTrue(poi.discovered)
            self.jump(OTHER)
        self.assertTrue(spawned, 'long absences bring new sites')

    def test_arrival_is_deterministic(self):
        self.jump(WILD); self.jump(OTHER); self.wander(5, avoid=WILD)
        data = copy.deepcopy(self.g.snapshot())
        self.jump(WILD)
        first = [(e.kind, round(e.pos.x), round(e.pos.y)) for e in self.g.enemies]
        sites = [p.type for p in self.g.pois]
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.jump(WILD)
        self.assertEqual([(e.kind, round(e.pos.x), round(e.pos.y)) for e in self.g.enemies], first)
        self.assertEqual([p.type for p in self.g.pois], sites)

    def test_save_round_trip_and_old_saves(self):
        self.jump(WILD); self.jump(OTHER); self.wander(4, avoid=WILD)
        activity = copy.deepcopy(self.g.sector_activity)
        self.assertTrue(self.g.save_game())
        self.g.sector_activity = empty_activity()
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.sector_activity, activity)
        data = read_json(self.g.save_path()); data['version'] = 15; data.pop('sector_activity')
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.sector_activity, empty_activity())
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_corrupt_activity_is_rejected(self):
        self.jump(WILD)
        sid = self.g.systems[WILD].system_id
        cases = [
            lambda a: a.pop('jumps'),
            lambda a: a.update(jumps=-1),
            lambda a: a['systems'].update(nowhere={'left': 0, 'pressure': 0, 'events': []}),
            lambda a: a['systems'][sid].update(pressure=MAX_PRESSURE + 1),
            lambda a: a['systems'][sid].update(left=a['jumps'] + 1),
            lambda a: a['systems'][sid].update(events=['a', 'b', 'c']),
            lambda a: a['systems'][sid].update(events=[3]),
            lambda a: a['systems'][sid].pop('events'),
        ]
        for corrupt in cases:
            data = copy.deepcopy(self.g.snapshot())
            corrupt(data['sector_activity'])
            with self.assertRaises(ValueError):
                self.g.validate_save(json.loads(json.dumps(data)))
        data = self.g.snapshot(); data.pop('sector_activity')
        with self.assertRaises(ValueError):
            self.g.validate_save(json.loads(json.dumps(data)))


if __name__ == '__main__':
    unittest.main()

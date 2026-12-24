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
from passengers import (BROKEN_SHARE, HUNTER_LEAD, HUNTER_TAG, HUNTERS, HURRY_TIME, MAX_HURT, MAX_JUMPS, OFFERS, REFRESH, SIGHT_TIME, STANDING, THRILLS, WISHES,  # noqa: E402
                        empty_passengers)

pg, Vec2 = main.pygame, main.Vec2
DT = 1 / 30


class PassengerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pg.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.enemies = []; g.traffic_ships = []; g.player.credits = 20000; g.first_flight_active = lambda: False
        for s in g.systems: s.discovered = True

    def dock(self): g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.player.vel = Vec2(); g.state = 'station'
    def place(self, station): return next(i for i, s in enumerate(self.g.systems) if s.system_id == station)

    def rider(self, wish, about='', to=None):
        g = self.g; stations = [s.system_id for s in g.systems if s.has_station]
        p = {'id': f'{stations[0]}:0:{len(g.passengers["aboard"])}', 'name': 'Mara Reyes', 'who': 'Tourist', 'wish': wish, 'about': about, 'from': stations[0],
             'to': to or stations[1], 'fare': 300, 'boarded': g.sector_activity['jumps'], 'progress': 0.0, 'broken': False}
        g.passengers['aboard'].append(p); g.docked = False; g.state = 'flight'; return p

    def arrive(self, p):
        """Go straight to the destination; the change in credits from docking there."""
        g = self.g; g.current_system = self.place(p['to']); before = g.player.credits; g.passengers_docked(); return g.player.credits - before

    def test_stations_offer_three_different_wishes(self):
        g = self.g; self.dock(); offers = g.passenger_offers(); self.assertEqual(len(offers), OFFERS); self.assertEqual(len({p['id'] for p in offers}), OFFERS)
        self.assertEqual(offers, g.passenger_offers()); names = [p['name'] for p in offers]; g.sector_activity['jumps'] += REFRESH; self.assertNotEqual(names, [p['name'] for p in g.passenger_offers()])
        seen = set()
        for i in range(60):
            g.sector_activity['jumps'] = i * REFRESH
            for p in g.passenger_offers():
                seen.add(p['wish']); self.assertNotEqual(p['to'], p['from']); self.assertTrue(80 < p['fare'] < 900, p); self.assertTrue(g.wish_text(p))
                if p['wish'] == 'hiding': self.assertNotEqual(g.area_faction(p['to']), p['about'])
        self.assertEqual(seen, set(WISHES))

    def test_boarding_fills_berths(self):
        g = self.g; self.dock(); self.assertEqual(g.berths(), 2); self.assertEqual((g.berths('mule'), g.berths('prospector'), g.berths('bulwark')), (3, 4, 3))
        first, second, third = [p['id'] for p in g.passenger_offers()]; self.assertTrue(g.board_passenger(first)); self.assertFalse(g.board_passenger(first))
        self.assertTrue(g.board_passenger(second)); self.assertFalse(g.board_passenger(third)); self.assertEqual([p['id'] for p in g.passenger_offers()], [third])
        self.assertTrue(g.drop_passenger(first)); self.assertEqual([p['id'] for p in g.passenger_offers()], [third]); self.assertTrue(g.board_passenger(third))
        g.sector_activity['jumps'] += REFRESH; g.drop_passenger(third); g.board_passenger(g.passenger_offers()[0]['id']); self.assertEqual(len(g.passengers['taken']), 1)

    def test_a_smaller_hull_must_have_room(self):
        g = self.g; self.dock(); g.player.ship_id = 'prospector'; g.player.owned_ships |= {'prospector', 'viper'}; g.player.recalculate_stats()
        for _ in range(3): self.rider('smooth')
        self.dock(); index = list(g.catalog['ships']).index('viper'); self.assertIn('berths', g.preview_fleet('shipyard', index)[1][0]); self.assertFalse(g.apply_fleet('shipyard', index))

    def test_a_happy_passenger_pays_in_full(self):
        g = self.g; p = self.rider('smooth'); before = g.reputation['standings'][g.station_faction(p['from'])]; g.update_passengers(DT)
        self.assertEqual(self.arrive(p), 300); self.assertEqual((g.passengers['aboard'], g.passengers['served']), ([], 1)); self.assertEqual(g.reputation['standings'][g.station_faction(p['from'])], before + STANDING)

    def test_a_smooth_ride_ends_with_hull_damage(self):
        g = self.g; p = self.rider('smooth'); g.update_passengers(DT); step = g.player.stats['hull_max'] * MAX_HURT * .6; g.player.shield = 0
        g.player.hull -= step; g.update_passengers(DT); self.assertFalse(p['broken']); g.player.hull += step; g.update_passengers(DT); self.assertAlmostEqual(p['progress'], MAX_HURT * .6)
        g.player.hull -= step; g.update_passengers(DT); self.assertTrue(p['broken']); self.assertEqual(self.arrive(p), round(300 * BROKEN_SHARE)); self.assertEqual(g.passengers['served'], 0)

    def test_deadlines(self):
        g = self.g; p = self.rider('hurry'); g.update_passengers(HURRY_TIME - 1); self.assertIn('0:01 left', g.passenger_line()); g.update_passengers(2); self.assertTrue(p['broken'])
        late = self.rider('smooth'); g.sector_activity['jumps'] += MAX_JUMPS; g.tick_passengers(); self.assertFalse(late['broken']); g.sector_activity['jumps'] += 1; g.tick_passengers(); self.assertTrue(late['broken'])

    def test_hiding_from_a_faction(self):
        g = self.g; here = g.systems[g.current_system].system_id; owner = g.area_faction(here); goal = next(s.system_id for s in g.systems if s.has_station and g.area_faction(s.system_id) != owner)
        p = self.rider('hiding', owner, goal); g.current_system = self.place(goal); g.tick_passengers(); self.assertFalse(p['broken']); self.assertIn('Avoid', g.passenger_mark(here)); self.assertIn('Passenger', g.passenger_mark(goal))
        g.current_system = self.place(here); g.tick_passengers(); self.assertTrue(p['broken']); self.assertNotIn('Avoid', g.passenger_mark(here))

    def test_sightseeing(self):
        g = self.g; spot = next(i for i, s in enumerate(g.systems) if not s.has_station); p = self.rider('sights', g.systems[spot].system_id); g.update_passengers(SIGHT_TIME + 1); self.assertFalse(g.wish_done(p))
        self.assertIn('Sights', g.passenger_mark(p['about'])); g.current_system = spot; g.update_passengers(SIGHT_TIME + 1); self.assertTrue(g.wish_done(p)); self.assertEqual(self.arrive(p), 300)

    def test_a_show(self):
        g = self.g; p = self.rider('thrill'); g.statistics['kills'] = 50; g.reset_ride(); g.update_passengers(DT); self.assertEqual(p['progress'], 0)
        g.statistics['kills'] += THRILLS; g.update_passengers(DT); self.assertTrue(g.wish_done(p))
        other = self.rider('thrill'); self.assertEqual(self.arrive(other), 300 + round(300 * BROKEN_SHARE))

    def test_bounty_hunters_come_and_follow(self):
        g = self.g; p = self.rider('hunted'); g.update_passengers(60); self.assertFalse(g.bounty_hunters()); g.jump_to_system(1); g.enemies = []; g.traffic_ships = []
        for _ in range(3): g.update_passengers(3)
        self.assertTrue(g.bounty_hunters()); self.assertEqual(p['progress'], 1); g.jump_to_system(2); self.assertFalse(g.bounty_hunters()); self.assertEqual(p['progress'], 0); g.enemies = []
        for _ in range(3): g.update_passengers(3)
        for e in g.bounty_hunters(): e.take_damage(10 ** 6)
        g.update_passengers(DT); self.assertEqual(p['progress'], 2); self.assertTrue(g.wish_done(p))

    def test_hunters_grow_with_the_system_and_aim_well(self):
        g = self.g; p = self.rider('hunted'); system = g.systems[g.current_system]; g.player.pos = Vec2(2000, 2000)
        for difficulty, ships in HUNTERS.items():
            g.enemies = []; system.difficulty = difficulty; p['progress'] = 1.0; g.send_bounty_hunters(p); came = g.bounty_hunters(); self.assertEqual([e.kind for e in came], list(ships))
            self.assertEqual([bool(e.elite) for e in came], [difficulty >= 2] + [False] * (len(ships) - 1)); self.assertTrue(all(e.name.startswith(HUNTER_TAG) for e in came)); g.state = 'flight'; g.docked = False; g.draw()
            self.assertAlmostEqual(g.hostile_lead(came[0]), g.hostile_lead(main.Enemy('raider_scout', Vec2(), 1)) + HUNTER_LEAD)
        self.assertTrue(g.save_game('slot_1')); names = [e.name for e in g.enemies]; self.assertTrue(g.load_game(self.path / 'slot_1.json')); self.assertEqual([e.name for e in g.enemies], names)

    def test_docking_shakes_hunters_off_but_the_wish_stays_open(self):
        g = self.g; p = self.rider('hunted'); p['progress'] = 1.0; g.send_bounty_hunters(p); self.assertEqual(self.arrive(p), round(300 * BROKEN_SHARE)); self.assertFalse(any(e.name.startswith(HUNTER_TAG) for e in g.enemies))

    def test_losing_the_ship_loses_the_passengers(self):
        g = self.g; self.rider('smooth'); g.player.hull = 0; g.begin_destruction(); self.assertEqual(g.passengers['aboard'], [])

    def test_saves(self):
        g = self.g; self.rider('hunted')['progress'] = 1.0; g.send_bounty_hunters(g.passengers['aboard'][0]); self.rider('hiding', 'belt'); self.assertTrue(g.save_game('slot_1')); kept = json.loads(json.dumps(g.passengers))
        self.assertTrue(g.load_game(self.path / 'slot_1.json')); self.assertEqual(g.passengers, kept); self.assertTrue(g.bounty_hunters())
        data = json.loads((self.path / 'slot_1.json').read_text())
        for change in ({'to': 'nowhere'}, {'wish': 'x'}, {'about': 'belt'}, {'fare': 0}, {'boarded': 99}, {'progress': -1}, {'name': ''}, {'broken': 1}, {'id': kept['aboard'][1]['id']}):
            bad = json.loads(json.dumps(data)); bad['passengers']['aboard'][0].update(change); (self.path / 'b.json').write_text(json.dumps(bad)); self.assertFalse(g.load_game(self.path / 'b.json'), change)
        old = json.loads(json.dumps(data)); old['version'] = 46; del old['passengers']; (self.path / 'c.json').write_text(json.dumps(old)); self.assertTrue(g.load_game(self.path / 'c.json')); self.assertEqual(g.passengers, empty_passengers())

    def test_screen_and_flight_display(self):
        g = self.g; self.dock(); pg.event.clear(); g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=pg.K_y, unicode='y', mod=0)); self.assertEqual(g.state, 'passengers'); g.draw()
        sight = next(s.system_id for s in g.systems if not s.has_station)
        for wish, about in (('smooth', ''), ('hurry', ''), ('hiding', 'helix'), ('sights', sight), ('thrill', ''), ('hunted', '')):
            g.passengers['aboard'] = []; p = self.rider(wish, about); self.assertIn('Mara Reyes', g.passenger_line()); g.draw(); self.dock(); g.open_passengers(); g.draw(); p['broken'] = True; g.draw(); g.open_menu('sector'); g.draw()

    def test_docking_through_the_game_delivers(self):
        g = self.g; p = self.rider('smooth', to=g.systems[1].system_id); g.jump_to_system(1); g.enemies = []; g.traffic_ships = []; g.player.pos = Vec2(g.station_pos); before = g.player.credits
        g.handle_flight_key(pg.K_e); self.assertTrue(g.docked); self.assertEqual(g.passengers['aboard'], []); self.assertEqual(g.player.credits, before + p['fare'])


if __name__ == '__main__':
    unittest.main()

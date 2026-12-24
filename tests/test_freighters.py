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
from freighters import ALLIED_SHARE, CAPTAINS, HIRE_FEE, LICENSE, RAID_NOTICE, SHARE, VISIT_LIMIT, empty_freighters  # noqa: E402
from traffic_data import HUNT_TAG  # noqa: E402

pg, Vec2 = main.pygame, main.Vec2
DT = 1 / 30


class FreighterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pg.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.enemies = []; g.traffic_ships = []; g.player.credits = 20000
        for s in g.systems: s.discovered = True

    def dock(self): g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.player.vel = Vec2(); g.state = 'station'
    def undock(self): self.g.docked = False; self.g.state = 'flight'

    def hire(self, hull='mule', standing=LICENSE):
        g = self.g; g.reputation['standings']['union'] = standing; g.player.owned_ships.add(hull); self.dock()
        self.assertTrue(g.hire_captain('union')); return g.freighter('union')

    def sail(self, **kw): entry = self.hire(**kw); self.assertTrue(self.g.set_sail('union')); entry['raid_at'] = -1.0; self.undock(); return entry

    def raid_here(self):
        """A freighter that calls for help in this system; the raiders attack at once."""
        g = self.g; entry = self.sail(); g.current_system = 0; g.first_flight = {**g.first_flight}; g.busy_skies = lambda: False
        entry['raid'] = {'system': g.systems[0].system_id, 'until': g.sector_activity['jumps'] + 3, 'active': False}
        g.freighter_delay = 0; g.update_freighters(DT); self.assertTrue(entry['raid']['active']); return entry, g.prey()

    def test_captains_must_be_earned(self):
        g = self.g; self.dock(); g.player.owned_ships.add('mule')
        self.assertIn('Needs Respected', g.hire_captain_problem('union')); self.assertFalse(g.hire_captain('union'))
        g.change_reputation('union', LICENSE, 'test'); self.assertTrue(any('freighter captain' in n.text for n in g.notifications))
        g.reputation['standings']['helix'] = 100; self.assertIn('Helix Research station', g.hire_captain_problem('helix'))
        before = g.player.credits; self.assertTrue(g.hire_captain('union')); self.assertEqual(g.player.credits, before - HIRE_FEE); self.assertFalse(g.hire_captain('union'))

    def test_a_trip_pays_and_starts_the_next(self):
        g = self.g; entry = self.sail(); trip = g.voyage('union'); before = g.player.credits
        entry['progress'] = trip['seconds'] - DT / 2; g.update_freighters(DT)
        self.assertEqual((g.player.credits - before, entry['trips'], entry['earned'], entry['state'], entry['progress']), (trip['pay'], 1, trip['pay'], 'sailing', 0.0))

    def test_voyages_move_only_while_you_fly_and_not_forever(self):
        g = self.g; entry = self.sail(); g.update_freighters(5); self.assertEqual(entry['progress'], 5)
        g.freighters['visit'] = VISIT_LIMIT; g.update_freighters(5); self.assertEqual(entry['progress'], 5)
        g.tick_freighters(); g.update_freighters(5); self.assertEqual(entry['progress'], 10)

    def test_terms_and_perks(self):
        g = self.g; entry = self.hire(); low = g.voyage('union')
        g.reputation['standings']['union'] = 80; self.assertAlmostEqual(g.voyage('union')['pay'] / low['pay'], (1 - ALLIED_SHARE) / (1 - SHARE), 2)
        for faction in CAPTAINS: g.freighters['fleet'][faction] = dict(entry); g.reputation['standings'][faction] = 50
        trips = {f: g.voyage(f) for f in CAPTAINS}
        self.assertLess(trips['union']['risk'], trips['belt']['risk']); self.assertGreater(trips['belt']['pay'], trips['helix']['pay']); self.assertGreater(trips['helix']['pay'], trips['union']['pay'])

    def test_a_hull_is_in_one_place(self):
        g = self.g; entry = self.sail(); self.dock(); index = list(g.catalog['ships']).index('mule')
        self.assertIn('is flying this hull', g.preview_fleet('shipyard', index)[1][0]); self.assertFalse(g.apply_fleet('shipyard', index)); self.assertNotIn('mule', g.spare_hulls())
        self.assertTrue(g.recall_freighter('union')); self.assertEqual(entry['state'], 'docked'); self.assertTrue(g.apply_fleet('shipyard', index)); self.assertNotIn('mule', g.spare_hulls())

    def test_two_captains_cannot_take_one_hull(self):
        g = self.g; self.hire(); g.freighters['fleet']['helix'] = {**g.freighter('union'), 'from': g.route_ends('helix', 'from')[0]}; g.reputation['standings']['helix'] = 50
        self.assertTrue(g.set_sail('union')); self.assertFalse(g.set_sail('helix')); g.settle_choices('helix'); self.assertEqual(g.freighter('helix')['ship'], '')

    def test_low_standing_or_a_lost_station_stops_after_the_trip(self):
        g = self.g; entry = self.sail(); g.reputation['standings']['union'] = 49; entry['progress'] = 9999; g.update_freighters(DT)
        self.assertEqual((entry['state'], entry['trips']), ('docked', 1)); self.dock(); self.assertFalse(g.set_sail('union'))
        g.reputation['standings']['union'] = 50; self.assertTrue(g.set_sail('union')); entry['raid_at'] = -1.0
        g.station_faction = lambda sid=None: 'belt'; entry['progress'] = 9999; g.update_freighters(DT); self.assertEqual(entry['state'], 'docked')

    def test_route_choices(self):
        g = self.g; entry = self.hire(); self.assertEqual(g.station_faction(entry['from']), 'union')
        for key in ('from', 'to', 'ship') * 4:
            g.step_freighter('union', key, 1); self.assertNotEqual(entry['from'], entry['to']); self.assertEqual(g.station_faction(entry['from']), 'union')
        g.set_sail('union'); kept = dict(entry); g.step_freighter('union', 'to', 1); self.assertEqual(entry, kept)

    def test_a_distress_call_is_announced(self):
        g = self.g; entry = self.sail(); entry['raid_at'] = 1.0; g.first_flight_active = lambda: False; g.update_freighters(2)
        self.assertEqual(entry['raid']['until'], g.sector_activity['jumps'] + RAID_NOTICE); self.assertIn('Raiders after your Mule', g.freighter_line())
        progress = entry['progress']; entry['raid']['system'] = g.systems[3].system_id; g.update_freighters(5); self.assertEqual(entry['progress'], progress)
        self.dock(); self.assertFalse(g.recall_freighter('union')); g.open_menu('sector'); g.draw()

    def test_saving_your_freighter(self):
        g = self.g; entry, ship = self.raid_here(); self.assertEqual(g.own_freighter(ship), 'union'); self.assertTrue(g.hunters()); g.draw()
        self.assertIn('your own freighter', g.hail_problem(ship)); self.assertFalse(g.rob_ship(ship)); credits = g.player.credits
        g.note_engaged(g.hunters()[0]); g.enemies = []; g.update_ambush(DT)
        self.assertEqual((entry['raid'], entry['state'], g.reputation['standings']['union'], g.player.credits), (None, 'sailing', LICENSE + 3, credits))

    def test_a_raided_freighter_cannot_run(self):
        g = self.g; _, ship = self.raid_here(); g.enemies = g.enemies[:1]
        for _ in range(60): g.fly_ship(ship, DT)
        self.assertLess(ship.vel.length(), 20)

    def test_losing_your_freighter(self):
        g = self.g; entry, ship = self.raid_here(); ship.hull = 0; g.lose_traffic(); g.update_freighters(DT)
        self.assertEqual((entry['state'], entry['raid'], g.traffic['ambush']), ('damaged', None, None)); self.assertIn('mule', g.player.owned_ships)
        self.dock(); self.assertFalse(g.set_sail('union')); self.assertTrue(g.dismiss_problem('union')); cost, before = g.freighter_repair_cost('union'), g.player.credits
        self.assertTrue(g.repair_freighter('union')); self.assertEqual((g.player.credits, entry['state']), (before - cost, 'docked')); self.assertTrue(g.set_sail('union'))

    def test_an_unanswered_call_is_settled(self):
        g = self.g; seen = set()
        entry = self.sail()
        for i in range(40):
            entry.update(state='sailing', trips=i, raid={'system': g.systems[3].system_id, 'until': g.sector_activity['jumps'] - 1, 'active': False}); g.tick_freighters()
            self.assertIsNone(entry['raid']); seen.add(entry['state'])
        self.assertEqual(seen, {'sailing', 'damaged'})

    def test_leaving_the_fight_settles_it(self):
        g = self.g; entry, _ = self.raid_here(); g.jump_to_system(1); self.assertIsNone(entry['raid']); self.assertFalse(any(e.name.startswith(HUNT_TAG) for e in g.enemies))

    def test_saves_keep_a_raid_and_reject_nonsense(self):
        g = self.g; entry, ship = self.raid_here(); self.assertTrue(g.save_game('slot_1')); kept = json.loads(json.dumps(g.freighters))
        self.assertTrue(g.load_game(self.path / 'slot_1.json')); self.assertEqual(g.freighters, kept); self.assertEqual(g.own_freighter(g.prey()), 'union')
        data = json.loads((self.path / 'slot_1.json').read_text())
        for change in ({'ship': 'viper'}, {'ship': 'rustwing'}, {'state': 'lost'}, {'to': kept['fleet']['union']['from']}, {'trips': -1}, {'raid': {}}, {'progress': 'x'}, {'captain': ''}):
            bad = json.loads(json.dumps(data)); bad['freighters']['fleet']['union'].update(change); (self.path / 'b.json').write_text(json.dumps(bad))
            self.assertFalse(g.load_game(self.path / 'b.json'), change)
        old = json.loads(json.dumps(data)); old['version'] = 45; del old['freighters']; (self.path / 'c.json').write_text(json.dumps(old))
        self.assertTrue(g.load_game(self.path / 'c.json')); self.assertEqual(g.freighters, empty_freighters())

    def test_screen_in_every_state(self):
        g = self.g; self.dock(); pg.event.clear(); g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=pg.K_f, unicode='f', mod=0)); self.assertEqual(g.state, 'freighters'); g.draw()
        entry = self.hire(); g.open_freighters(); g.draw(); g.set_sail('union'); g.draw(); self.assertIn('Recall', [b['label'] for b in g.ui_buttons])
        entry['raid'] = {'system': g.systems[0].system_id, 'until': 3, 'active': False}; g.draw(); g.dock_freighter(entry, 'damaged'); g.draw()
        self.assertTrue(any(b['label'].startswith('Repair for') for b in g.ui_buttons)); g.dock_freighter(entry); g.dismiss_captain('union'); g.draw(); self.assertIsNone(g.freighter('union'))

    def test_new_campaigns_start_without_freighters(self):
        g = self.g; self.sail(); g.new_game(); self.assertEqual(g.freighters, empty_freighters())


if __name__ == '__main__':
    unittest.main()

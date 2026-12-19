"""Faction territory: who runs each station, how contracts and unrest move it, and what it changes."""
import copy
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from industry import SELL_PRICES
from market import market_price
from reputation import FACTION_ORDER, mission_faction
from territory import (CONTESTED_HOLD, EROSION_JUMPS, FACTION_OFFER, HOLD_MAX, START_HOLD, TAKEOVER_HOLD,
                       initial_territory, nearest_station)


class TerritoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.home = self.g.systems[0].system_id

    def dock(self):
        g = self.g
        g.docked = True; g.player.pos = g.station_pos.copy(); g.player.vel = main.Vec2()
        g.open_menu('missions')

    def claim(self, faction, system_id=None):
        """Claim a finished standing contract of `faction`'s kind in a system (home by default) at the board."""
        g = self.g
        self.dock()
        kind, target = {'union': ('kill', 'raider_scout'), 'helix': ('site', 'Ancient Ruin'),
                        'belt': ('site', 'Abandoned Wreck')}[faction]
        mission = g.mission_factory(f'test_{len(g.missions)}', 'Test job', 'Done.', kind, target, 1,
                                    {'credits': 10}, system_id or self.home, progress=1, active=True, completed=True)
        self.assertEqual(mission_faction(mission), faction)
        g.missions.append(mission)
        g.accept_or_claim_mission(g.board_missions().index(mission))
        self.assertTrue(mission.claimed)
        return mission

    def entry(self, system_id=None):
        return self.g.territory[system_id or self.home]

    # ------------------------------------------------------------------
    def test_founding_layout_matches_the_old_fixed_sponsors(self):
        g = self.g
        stations = [s for s in g.systems if s.has_station]
        self.assertEqual(set(g.territory), {s.system_id for s in stations})
        for i, s in enumerate(stations):
            self.assertEqual(g.territory[s.system_id], {'owner': FACTION_ORDER[i % 3], 'hold': START_HOLD})
            self.assertEqual(g.territory_station(s.system_id), s)
        # Every system lies in exactly one station's territory, its nearest.
        covered = [s for st in stations for s in g.territory_systems(st.system_id)]
        self.assertEqual(sorted(s.system_id for s in covered), sorted(s.system_id for s in g.systems))
        for s in g.systems:
            self.assertIs(g.territory_station(s.system_id), nearest_station(g.systems, s))
        self.assertIsNone(g.station_faction(g.systems[2].system_id))

    def test_contracts_strengthen_the_owner_or_wear_it_down_until_it_falls(self):
        g = self.g
        owner = self.entry()['owner']
        self.assertEqual(owner, 'union')
        self.claim('union')
        self.assertEqual(self.entry()['hold'], START_HOLD + 1)
        for expected in range(START_HOLD, 0, -1):
            g.reputation['standings']['helix'] = 0   # Each claim adds +10; stay below Respected here.
            self.claim('helix')
            self.assertEqual(self.entry(), {'owner': 'union', 'hold': expected})
        g.reputation['standings']['helix'] = 0
        self.claim('helix')
        self.assertEqual(self.entry(), {'owner': 'helix', 'hold': TAKEOVER_HOLD})
        self.assertTrue(any('Helix Research has taken over' in n.text for n in g.notifications))
        # Respected standing doubles the shift.
        g.reputation['standings']['helix'] = 60
        self.claim('helix')
        self.assertEqual(self.entry()['hold'], TAKEOVER_HOLD + 2)
        for _ in range(5):
            self.claim('helix')
        self.assertEqual(self.entry()['hold'], HOLD_MAX)
        # Work in another system counts for the station whose territory it is.
        far = next(s for s in g.systems if not s.has_station)
        station = g.territory_station(far.system_id)
        before = dict(g.territory[station.system_id])
        g.reputation['standings'][before['owner']] = 0
        g.shift_territory(far.system_id, before['owner'])
        self.assertEqual(g.territory[station.system_id]['hold'], min(HOLD_MAX, before['hold'] + 1))

    def test_control_sets_prices_terms_and_the_extra_contract(self):
        g = self.g
        here = g.systems[0]
        union_price = {k: g.station_sell_price(k) for k in SELL_PRICES}
        self.assertEqual(union_price, {k: market_price(k, 'union', here.difficulty) for k in SELL_PRICES})
        # Offers are drawn from the session's seed; a few seeds find no fresh bounty target, so fix one.
        g.session_id = 'territory-test'
        self.dock()
        offers = g.contract_board['stations'][self.home]['offers']
        kinds = [m.mission_type for m in g.missions if m.mission_id in offers]
        self.assertEqual(len(offers), 5)
        self.assertEqual(kinds[-1], 'kill')     # The Union posts an extra bounty.
        # Belt takes over: prices follow Belt demand, and the board posts a delivery.
        g.territory[self.home] = {'owner': 'belt', 'hold': 6}
        self.assertEqual({k: g.station_sell_price(k) for k in SELL_PRICES},
                         {k: market_price(k, 'belt', here.difficulty) for k in SELL_PRICES})
        self.assertIn('Belt Cooperative', g.station_terms())
        g.reputation['standings']['belt'] = 85
        self.assertEqual(g.station_price(1000), 850)
        g.refresh_contract_board(force=True)
        offers = g.contract_board['stations'][self.home]['offers']
        self.assertEqual([m.mission_type for m in g.missions if m.mission_id == offers[-1]], [{'bounty': 'kill', 'site': 'site', 'delivery': 'delivery'}[FACTION_OFFER['belt']]])
        # A contested station pays 10% more.
        g.territory[self.home]['hold'] = CONTESTED_HOLD
        for key in SELL_PRICES:
            self.assertEqual(g.station_sell_price(key), round(market_price(key, 'belt', here.difficulty) * 1.1))
        # Faction duties follow the new owner: Belt supplies can be delivered here now.
        g.open_reputation(); g.reputation_selection = 'belt'; g.draw()
        self.assertNotIn('not run by', g.reputation_supply_problem('belt') or '')

    def test_boards_never_keep_terms_for_dropped_offers(self):
        g = self.g
        self.dock()
        for n in range(40):
            g.session_id = f'board-{n}'
            for owner in ('union', 'helix', 'belt'):
                g.territory[self.home]['owner'] = owner
                g.refresh_contract_board(force=True)
                offers = g.contract_board['stations'][self.home]['offers']
                posted = [(m.mission_type, m.target, m.system_id) for m in g.missions if m.mission_id in offers]
                self.assertEqual(len(posted), len(set(posted)))
                self.assertLessEqual(set(g.contract_board['terms']), {m.mission_id for m in g.missions})
        self.assertTrue(g.save_game())

    def test_unrest_wears_stations_down_and_a_rival_moves_in(self):
        g = self.g
        g.reputation['standings'].update(helix=30, belt=10)
        territory = g.territory_systems(self.home)
        troubled = next(s for s in territory if s.system_id != self.home) if len(territory) > 1 else g.systems[0]
        record = g.activity_record(troubled.system_id)
        record['pressure'] = 9     # Overrun.
        g.current_system = 1 if troubled is g.systems[0] else 0
        g.sector_activity['jumps'] = EROSION_JUMPS - 1
        record['left'] = g.sector_activity['jumps']
        g.note_sector_departure()
        self.assertEqual(self.entry()['hold'], START_HOLD - 2)
        g.sector_activity['jumps'] += 1
        g.note_sector_departure()            # Not a multiple of the erosion period: no change.
        self.assertEqual(self.entry()['hold'], START_HOLD - 2)
        for _ in range(2 * EROSION_JUMPS):
            g.note_sector_departure()
        self.assertEqual(self.entry(), {'owner': 'helix', 'hold': TAKEOVER_HOLD})
        self.assertTrue(any('Unrest broke Union control' in n.text for n in g.notifications))
        # The newcomer cracks down: the territory is Calm again, so it does not flip straight back.
        self.assertEqual(g.system_unrest(g.systems.index(troubled))[0], 0)
        for _ in range(2 * EROSION_JUMPS):
            g.note_sector_departure()
        self.assertEqual(self.entry()['owner'], 'helix')
        # Calm territories are left alone.
        quiet = next(s for s in g.systems if s.has_station and s.system_id != self.home
                     and all(g.system_unrest(g.systems.index(x))[0] < 2 for x in g.territory_systems(s.system_id)))
        self.assertEqual(g.territory[quiet.system_id]['hold'], START_HOLD)

    def test_saves_keep_territory_and_older_saves_start_from_the_founding_layout(self):
        g = self.g
        g.territory[self.home] = {'owner': 'belt', 'hold': 2}
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(self.entry(), {'owner': 'union', 'hold': START_HOLD})
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(self.entry(), {'owner': 'belt', 'hold': 2})
        data = copy.deepcopy(g.snapshot())
        data['version'] = 23; del data['territory']
        self.assertEqual(g.prepare_load(data)['territory'], initial_territory(g.systems))
        bad_entries = [None, {}, {'owner': 'raiders', 'hold': 5}, {'owner': 'union', 'hold': 0},
                       {'owner': 'union', 'hold': 11}, {'owner': 'union', 'hold': 5.0}, {'owner': 'union'}]
        for bad in bad_entries:
            data = copy.deepcopy(g.snapshot()); data['territory'][self.home] = bad
            with self.assertRaises((ValueError, TypeError, KeyError)):
                g.prepare_load(data)
        data = copy.deepcopy(g.snapshot()); del data['territory']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)
        data = copy.deepcopy(g.snapshot()); data['territory'][g.systems[2].system_id] = {'owner': 'union', 'hold': 5}
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)

    def test_sector_map_and_reputation_screen_show_control(self):
        g = self.g
        before = random.getstate()
        g.territory[self.home]['hold'] = 2
        g.open_menu('sector'); g.draw()
        labels = [b['label'] for b in g.ui_buttons]
        self.assertTrue(any(label.startswith('1. Vesper-9 / D1 / Union 2/10 / ') for label in labels), labels[:3])
        g.open_reputation(); g.draw()
        self.assertEqual(random.getstate(), before)
        self.assertEqual(g.territory_line(self.home), 'Frontier Union, hold 2/10 (contested)')
        self.assertEqual(g.territory_line(g.systems[2].system_id), '')


if __name__ == '__main__':
    unittest.main()

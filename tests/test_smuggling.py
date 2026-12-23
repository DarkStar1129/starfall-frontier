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
from smuggling import (BREAK_STANDING, LIMIT, LOSE_RANGE, MAX_TIME, RAN_STANDING, RESTOCK, SCAN_RANGE, SCAN_TIME,  # noqa: E402
                       SEIZED_STANDING, empty_smuggling, validate_smuggling)
from smuggling_data import GOODS  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30
CODES, STIMS = 'military_codes', 'combat_stims'      # Union and Helix goods; the union runs Vesper-9, where a campaign starts.


class SmugglingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False
        for s in g.systems: s.discovered = True
        g.player.credits = 5000; g.enemies = []; g.clear_traffic()
        g.traffic.update(clock=600, arrivals=600)

    def patrol(self, distance=300):
        g = self.g; ship = g.add_traffic_ship('patrol'); ship.pos = g.player.pos + Vec2(distance, 0)
        return ship

    def inspected(self, good=STIMS, amount=6, distance=300):
        g = self.g; g.player.inventory[good] = amount; ship = self.patrol(distance); g.update(DT)
        self.assertIs(g.inspector(), ship)
        return ship

    def found(self, **kwargs):
        ship = self.inspected(**kwargs); self.fly(SCAN_TIME + .2); self.assertEqual(self.g.state, 'inspection')
        self.assertTrue(self.g.smuggling['inspection']['found'])
        return ship

    def fly(self, seconds):
        for _ in range(round(seconds / DT)): self.g.update(DT)

    def dock(self):
        self.g.docked = True; self.g.state = 'station'

    def standing(self, faction='union'):
        return self.g.reputation['standings'][faction]

    def click(self, label):
        self.g.draw(); button = next(b for b in self.g.ui_buttons if b['label'].startswith(label)); self.assertTrue(button['enabled'], label); button['action']()

    def save_and_load(self):
        g = self.g; self.assertTrue(g.save_game('slot_1'), [n.text for n in g.notifications]); self.assertTrue(g.load_game(g.save_path('slot_1')))

    # The black market -----------------------------------------------------
    def test_a_makers_station_sells_and_the_others_buy(self):
        g = self.g; self.dock(); before = g.player.credits
        self.assertEqual(g.contraband_sell_limit(CODES), 0); self.assertEqual(g.contraband_buy_limit(STIMS), 0)
        self.assertTrue(g.buy_contraband(CODES, 5)); self.assertEqual(g.player.credits, before - 5 * GOODS[CODES]['price'])
        self.assertEqual(g.player.inventory[CODES], 5); self.assertEqual(g.player.cargo_used, 12 + 5)
        self.assertFalse(g.buy_contraband(CODES, LIMIT)); self.assertEqual(g.contraband(), {})
        g.current_system = 1; self.assertEqual(g.contraband(), {CODES: 5}); self.assertGreater(g.black_price(CODES), 2 * GOODS[CODES]['price'])
        before = g.player.credits; self.assertTrue(g.sell_contraband(CODES))
        self.assertEqual(g.player.credits, before + 5 * g.black_price(CODES)); self.assertEqual(g.statistics['smuggled'], 5)
        self.assertFalse(g.sell_contraband(CODES))

    def test_stock_and_demand_run_out_and_return(self):
        g = self.g; self.dock(); g.buy_contraband(CODES, LIMIT); self.assertEqual(g.black_shelf('stock', CODES), 0)
        g.sector_activity['jumps'] += 1; self.assertEqual(g.black_shelf('stock', CODES), RESTOCK); g.buy_contraband(CODES, 1)
        g.sector_activity['jumps'] += 50; self.assertEqual(g.black_shelf('stock', CODES), LIMIT)
        g.current_system = 1; g.player.inventory[CODES] = LIMIT + 4; g.sell_contraband(CODES)
        self.assertEqual(g.player.inventory[CODES], 4); self.assertEqual(g.contraband_sell_limit(CODES), 0)

    def test_limits_respect_money_and_space(self):
        g = self.g; self.dock(); g.player.credits = GOODS[CODES]['price'] * 2 + 1; self.assertEqual(g.contraband_buy_limit(CODES), 2)
        g.player.credits = 9999; g.player.inventory['ore'] = g.player.stats['cargo_max'] - 13; g.player.recalculate_stats()
        self.assertEqual(g.contraband_buy_limit(CODES), 1); self.assertFalse(g.buy_contraband(CODES, 2)); self.assertFalse(g.buy_contraband(CODES, 0))
        g.docked = False; self.assertFalse(g.buy_contraband(CODES, 1))

    def test_the_black_market_screen(self):
        g = self.g; self.dock(); g.open_menu('cargo'); self.click('Black market'); self.assertEqual(g.state, 'black_market')
        self.click('Buy 5'); self.assertEqual(g.player.inventory[CODES], 5); g.player.inventory[STIMS] = 3
        self.click('Sell 3'); self.assertEqual(g.player.inventory[STIMS], 0); g.back(); self.assertEqual(g.state, 'cargo')

    def test_no_known_buyer(self):
        g = self.g; self.dock()
        for s in g.systems[1:]: s.discovered = False
        self.assertIsNone(g.best_black_market(CODES)); g.state = 'black_market'; g.draw()

    # Being stopped --------------------------------------------------------
    def test_patrols_leave_honest_ships_alone(self):
        g = self.g; g.player.inventory[CODES] = 9; self.patrol(); self.fly(1); self.assertIsNone(g.inspector())       # Legal here.

    def test_a_scan_that_finds_contraband_asks_what_you_do(self):
        g = self.g; self.found(); g.back(); self.assertEqual(g.state, 'inspection'); g.draw()
        fine, credits, before = g.contraband_fine(), g.player.credits, self.standing(); self.click('Hand it over')
        self.assertEqual((g.player.credits, g.player.inventory[STIMS], self.standing()), (credits - fine, 0, before + SEIZED_STANDING))
        self.assertEqual(g.state, 'flight'); self.assertNotIn('union', g.traffic['wanted']); g.player.inventory[STIMS] = 4
        self.fly(1); self.assertIsNone(g.inspector())      # The same patrol does not ask twice.

    def test_a_fine_never_leaves_debt(self):
        g = self.g; g.player.credits = 10; self.found(); self.assertTrue(g.surrender_contraband()); self.assertEqual(g.player.credits, 0)

    def test_the_hidden_hold(self):
        g = self.g; g.player.modules['utility'] = 'smuggler_hold'; self.assertEqual(g.hidden_room(), 10)
        self.inspected(amount=10); self.fly(SCAN_TIME + .2); self.assertEqual((g.state, g.inspector()), ('flight', None)); self.assertEqual(g.player.inventory[STIMS], 10)
        g.traffic_ships = []; self.found(amount=13); self.assertEqual(g.exposed_contraband(), {STIMS: 3}); g.surrender_contraband()
        self.assertEqual(g.player.inventory[STIMS], 10)

    def test_the_best_goods_are_hidden_first(self):
        g = self.g; g.player.modules['utility'] = 'smuggler_hold'; g.player.inventory.update({STIMS: 8, 'raw_isotopes': 8})
        self.assertEqual(g.exposed_contraband(), {'raw_isotopes': 6})

    def test_outrunning_a_patrol(self):
        g = self.g; self.inspected(distance=600); before = self.standing(); g.player.pos += Vec2(-LOSE_RANGE, 0); self.fly(.1)
        self.assertIsNone(g.inspector()); self.assertEqual(self.standing(), before + RAN_STANDING); self.assertEqual(g.player.inventory[STIMS], 6)

    def test_a_patrol_gives_up_after_a_while(self):
        g = self.g; ship = self.inspected(distance=600)
        for _ in range(round((MAX_TIME + .2) / DT)):
            ship.pos = g.player.pos + Vec2(SCAN_RANGE + 80, 0); g.update(DT)
        self.assertIsNone(g.inspector()); self.assertEqual(g.player.inventory[STIMS], 6)

    def test_a_patrol_closes_in(self):
        g = self.g; ship = self.inspected(distance=600); self.fly(3); self.assertLess(ship.pos.distance_to(g.player.pos), SCAN_RANGE)

    def test_jumping_away_counts_as_running(self):
        g = self.g; self.inspected(); before = self.standing(); g.traffic_rng.random = lambda: 1; g.jump_to_system(1)
        self.assertEqual(self.standing(), before + RAN_STANDING); self.assertIsNone(g.smuggling['inspection'])

    def test_a_patrol_that_must_fight_breaks_off(self):
        g = self.g; self.inspected(); g.spawn_enemy('raider_scout', g.player.pos + Vec2(0, 400), 1); self.fly(.1); self.assertIsNone(g.inspector())

    def test_handing_goods_over_early_is_free(self):
        g = self.g; self.inspected(); before, credits = self.standing(), g.player.credits
        g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=g.settings['bindings']['Interact'])); self.assertEqual(g.state, 'inspection')
        self.assertFalse(g.docked); self.click('Hand over'); self.assertEqual((g.player.inventory[STIMS], self.standing(), g.player.credits), (0, before, credits))

    def test_waiting_goes_back_to_flight(self):
        g = self.g; self.inspected(); g.open_menu('inspection'); self.click('Wait'); self.assertEqual(g.state, 'flight'); self.assertIsNotNone(g.inspector())

    def test_bribes(self):
        g = self.g; self.found(); self.assertAlmostEqual(g.bribe_chance('union'), .5)
        g.reputation['standings']['union'] = 100; self.assertAlmostEqual(g.bribe_chance('union'), .85)
        g.reputation['standings']['union'] = -100; self.assertAlmostEqual(g.bribe_chance('union'), .15); g.reputation['standings']['union'] = 0
        cost, credits = g.bribe_cost(), g.player.credits; g.traffic_rng.random = lambda: 0; self.assertTrue(g.offer_bribe())
        self.assertEqual((g.player.credits, g.player.inventory[STIMS], self.standing()), (credits - cost, 6, 0))

    def test_a_refused_bribe(self):
        g = self.g; self.found(); cost, fine, credits = g.bribe_cost(), g.contraband_fine(), g.player.credits; g.traffic_rng.random = lambda: .99
        g.offer_bribe(); self.assertEqual((g.player.credits, g.player.inventory[STIMS]), (credits - cost - fine, 0))
        g.player.credits = 0; g.traffic_ships = []; self.found(); self.assertFalse(g.offer_bribe())

    def test_breaking_away(self):
        g = self.g; ship = self.found(); self.click('Break away'); self.assertIn('union', g.traffic['wanted']); self.assertEqual(self.standing(), BREAK_STANDING)
        self.assertEqual([e.name for e in g.enemies], [ship.name]); self.assertEqual(g.player.inventory[STIMS], 6); self.assertEqual(g.state, 'flight')
        g.traffic_ships = []; self.patrol(); g.update(DT); self.assertIsNone(g.inspector())     # Patrols that want you attack instead.

    def test_arrivals(self):
        g = self.g; g.player.inventory[CODES] = 5; g.meet_customs(); self.assertIsNone(g.inspector())      # Legal at home.
        real = g.start_traffic
        def quiet(): real(); g.traffic_rng.random = lambda: 0
        g.start_traffic = quiet; g.jump_to_system(1); self.assertIsNotNone(g.inspector()); self.assertEqual(g.inspector().faction, g.local_faction())
        g.player.inventory[CODES] = 0; g.jump_to_system(0); self.assertIsNone(g.inspector())

    def test_losing_your_ship_loses_the_goods(self):
        g = self.g; self.inspected(); g.player.hull = 0; g.update(DT); self.assertEqual(g.player.inventory[STIMS], 0); self.assertIsNone(g.smuggling['inspection'])

    def test_a_smuggler_cache_holds_contraband(self):
        g = self.g; poi = main.POI('Smuggler Cache', g.player.pos, 1, 'Raider Clans'); g.pois.append(poi); g.activate_poi(poi)
        parts = [item for item in g.loot if item.kind in GOODS]; self.assertEqual(len(parts), 2); self.assertTrue(4 <= sum(i.amount for i in parts) <= 8)
        for item in parts: g.collect_loot_item(item)
        self.assertGreaterEqual(g.player.inventory[parts[0].kind], 4); self.save_and_load()

    # Saves ----------------------------------------------------------------
    def test_an_inspection_survives_a_save(self):
        g = self.g; self.dock(); g.buy_contraband(CODES, 3); g.undock(); self.inspected(); self.fly(1); record = copy.deepcopy(g.smuggling); self.save_and_load()
        self.assertEqual(g.smuggling, record); self.assertIsNotNone(g.inspector()); self.fly(SCAN_TIME); self.assertEqual(g.state, 'inspection')
        self.save_and_load(); g.state = 'flight'; g.update(DT); self.assertEqual(g.state, 'inspection')

    def test_older_saves_and_bad_records(self):
        g = self.g; self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); data = json.loads(path.read_text())
        old = copy.deepcopy(data); old['version'] = 37; del old['smuggling']; del old['statistics']['smuggled']; path.write_text(json.dumps(old))
        self.assertTrue(g.load_game(path)); self.assertEqual(g.smuggling, empty_smuggling()); self.assertEqual(g.statistics['smuggled'], 0)
        shelf = dict.fromkeys(GOODS, 1)
        for bad in (None, {}, {**empty_smuggling(), 'checked': [-1]}, {**empty_smuggling(), 'markets': {'nowhere': {'jump': 0, 'stock': shelf, 'demand': shelf}}},
                    {**empty_smuggling(), 'markets': {'sys_0': {'jump': 9, 'stock': shelf, 'demand': shelf}}},
                    {**empty_smuggling(), 'markets': {'sys_0': {'jump': 0, 'stock': {**shelf, CODES: LIMIT + 1}, 'demand': shelf}}},
                    {**empty_smuggling(), 'inspection': {'ship': 1, 'scan': 0, 'time': 0, 'found': False}}):
            with self.assertRaises(ValueError): validate_smuggling(bad, g.systems, 0, [])

    def test_new_games_start_clean(self):
        g = self.g; self.dock(); g.buy_contraband(CODES, 3); g.new_game(); self.assertEqual(g.smuggling, empty_smuggling()); self.assertEqual(g.contraband(), {})


if __name__ == '__main__':
    unittest.main()

"""Buying goods at stations: prices, stock, limits, restocking and saves."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from industry import SELL_PRICES
from market import RESTOCK_JUMPS, empty_market_stock, stock_limit
from persistence import read_json

HOME, KHARON, DELTA = 0, 1, 3  # Vesper-9 (Union), Kharon Belt (Helix), Delta Crown (Belt)


class StationTradeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 5000
        # A random shortage (sector_news.py) takes a good off the shelf; those have their own tests.
        self.g.shortage_price = lambda key, system_id, price: price
        for system in self.g.systems:
            system.discovered = True
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.dock()

    def dock(self, index=None):
        if index is not None and index != self.g.current_system:
            self.g.docked = False
            self.g.jump_to_system(index)
        self.g.docked = True; self.g.state = 'station'
        self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = main.Vec2()

    def stations(self):
        return [s for s in self.g.systems if s.has_station]

    def test_buying_and_selling_at_one_station_always_loses(self):
        for standing in (-100, 0, 20, 50, 80, 100):
            for faction in self.g.reputation['standings']:
                self.g.reputation['standings'][faction] = standing
            for system in self.stations():
                for key in SELL_PRICES:
                    buy = self.g.station_buy_price(key, system.system_id)
                    if buy is not None:
                        self.assertGreater(buy, self.g.station_sell_price(key, system.system_id), (system.name, key))
            for key in SELL_PRICES:
                buy = self.g.station_buy_price(key)
                if buy is not None:
                    self.assertGreater(buy, self.g.station_sell_price(key))

    def test_stations_sell_what_they_do_not_need(self):
        sold = {key: 0 for key in SELL_PRICES}
        for system in self.stations():
            for key in SELL_PRICES:
                price = self.g.station_sell_price(key, system.system_id)
                limit = stock_limit(key, price)
                self.assertEqual(self.g.station_buy_price(key, system.system_id) is None, limit == 0)
                if price >= SELL_PRICES[key] * 1.2:
                    self.assertEqual(limit, 0, 'high-demand goods are not sold')
                sold[key] += limit > 0
        self.assertTrue(all(sold.values()), f'every good is sold somewhere: {sold}')
        self.assertIsNone(self.g.station_buy_price('weapon_parts'), 'Vesper-9 needs weapon parts')

    def test_hauling_can_turn_a_profit(self):
        margins = []
        for source in self.stations():
            for key in SELL_PRICES:
                buy = self.g.station_buy_price(key, source.system_id)
                if buy is None:
                    continue
                best = max(self.g.station_sell_price(key, t.system_id) for t in self.stations())
                margins.append(best - buy)
        self.assertGreaterEqual(max(margins), 8)
        self.assertGreater(sum(m > 0 for m in margins), len(margins) // 2)

    def test_buy_moves_credits_stock_and_cargo(self):
        price = self.g.station_buy_price('ore')
        credits, held = self.g.player.credits, self.g.player.inventory['ore']
        self.assertTrue(self.g.buy_goods('ore', 10))
        self.assertEqual(self.g.player.credits, credits - 10 * price)
        self.assertEqual(self.g.player.inventory['ore'], held + 10)
        self.assertEqual(self.g.market_stock('ore'), stock_limit('ore', self.g.station_sell_price('ore')) - 10)
        self.assertGreaterEqual(self.g.player.cargo_used, 10)
        self.assertTrue(any('Bought 10 ore' in n.text for n in self.g.notifications))

    def test_purchase_limits(self):
        self.assertFalse(self.g.buy_goods('weapon_parts', 1), 'not sold here')
        self.assertFalse(self.g.buy_goods('ore', 0)); self.assertFalse(self.g.buy_goods('ore', 2.5))
        self.assertFalse(self.g.buy_goods('ore', self.g.market_stock('ore') + 1))
        self.g.player.credits = self.g.station_buy_price('ore') * 3
        self.assertEqual(self.g.buy_limit('ore'), 3)
        self.assertFalse(self.g.buy_goods('ore', 4))
        self.g.player.credits = 5000
        space = int(self.g.player.stats['cargo_max'] - self.g.player.cargo_used)
        self.g.player.inventory['scrap'] += space - 5; self.g.player.recalculate_stats()
        self.assertEqual(self.g.buy_limit('ore'), 5)
        self.assertFalse(self.g.buy_goods('ore', 6))
        self.assertTrue(self.g.buy_goods('ore', 5))
        self.assertEqual(self.g.buy_limit('ore'), 0)
        self.g.docked = False; self.g.player.pos += main.Vec2(2000, 0)
        self.assertFalse(self.g.buy_goods('scrap', 1), 'only when docked')
        self.assertEqual(self.g.buy_limit('scrap'), 0)

    def test_buy_max_confirms_and_checks_the_station(self):
        limit = self.g.buy_limit('engine_parts')
        self.g.request_buy_max('engine_parts')
        self.assertIn(f'Buy {limit} engine parts', self.g.pending_confirmation['body'])
        self.assertIn('pays', self.g.pending_confirmation['body'])
        action = self.g.pending_confirmation['action']
        self.g.cancel_confirmation()
        self.dock(KHARON)
        self.assertFalse(action(), 'a stale confirmation does not buy at another station')
        self.dock(HOME)
        self.g.request_buy_max('engine_parts'); self.g.confirm_action()
        self.assertEqual(self.g.player.inventory['engine_parts'], limit)
        self.assertEqual(self.g.market_stock('engine_parts'), 0)

    def test_shelves_refill_as_you_travel(self):
        limit = self.g.market_stock('engine_parts')
        self.assertTrue(self.g.buy_goods('engine_parts', limit))
        self.assertEqual(self.g.market_stock('engine_parts'), 0)
        per_jump = -(-limit // RESTOCK_JUMPS)
        self.dock(KHARON)
        self.assertEqual(self.g.market_stock('engine_parts', self.g.systems[HOME].system_id), per_jump)
        self.dock(HOME)
        self.assertEqual(self.g.market_stock('engine_parts'), 2 * per_jump)
        for _ in range(RESTOCK_JUMPS):
            self.dock(KHARON); self.dock(HOME)
        self.assertEqual(self.g.market_stock('engine_parts'), limit)

    def test_haul_and_sell_for_profit(self):
        self.dock(DELTA)
        bought = self.g.buy_limit('shield_parts'); price = self.g.station_buy_price('shield_parts')
        self.assertTrue(self.g.buy_goods('shield_parts', bought))
        self.dock(HOME)
        credits = self.g.player.credits
        self.assertTrue(self.g.sell_cargo('shield_parts', bought))
        self.assertGreater(self.g.player.credits - credits, bought * price)

    def test_menu_renders_both_tabs(self):
        self.g.open_menu('cargo')
        self.g.select_cargo_tab('buy'); self.g.draw()
        self.assertEqual(self.g.cargo_mode, 'buy')
        self.g.select_cargo_tab('hangar'); self.g.draw()
        self.assertEqual((self.g.cargo_mode, self.g.cargo_source), ('sell', 'hangar'))
        self.g.select_cargo_tab('buy'); self.g.select_cargo_tab('ship'); self.g.draw()
        self.assertEqual((self.g.cargo_mode, self.g.cargo_source), ('sell', 'ship'))

    def test_save_round_trip_and_old_saves(self):
        self.assertTrue(self.g.buy_goods('ore', 12))
        stock = copy.deepcopy(self.g.market_stock_state)
        self.assertTrue(self.g.save_game())
        self.g.market_stock_state = empty_market_stock()
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.market_stock_state, stock)
        data = read_json(self.g.save_path()); data['version'] = 16; data.pop('market_stock')
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.market_stock_state, empty_market_stock())
        self.assertEqual(self.g.market_stock('ore'), stock_limit('ore', self.g.station_sell_price('ore')))
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_corrupt_stock_is_rejected(self):
        self.assertTrue(self.g.buy_goods('ore', 5))
        sid = self.g.systems[HOME].system_id
        cases = [
            lambda m: m.update({self.g.systems[2].system_id: copy.deepcopy(m[sid])}),  # no station there
            lambda m: m[sid].update(jump=-1),
            lambda m: m[sid].update(jump=10**6),
            lambda m: m[sid]['stock'].update(ore=-1),
            lambda m: m[sid]['stock'].update(ore=10**6),
            lambda m: m[sid]['stock'].pop('scrap'),
            lambda m: m[sid]['stock'].update(gold=1),
            lambda m: m[sid].pop('jump'),
        ]
        for corrupt in cases:
            data = copy.deepcopy(self.g.snapshot())
            corrupt(data['market_stock'])
            with self.assertRaises(ValueError):
                self.g.validate_save(json.loads(json.dumps(data)))
        data = self.g.snapshot(); data.pop('market_stock')
        with self.assertRaises(ValueError):
            self.g.validate_save(json.loads(json.dumps(data)))


if __name__ == '__main__':
    unittest.main()

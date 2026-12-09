"""Station markets: fixed per-station prices, sales, best-price hints and route trade notes."""
import os
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from industry import SELL_PRICES
from market import FACTION_DEMAND


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        self.addCleanup(main.pygame.quit)

    def index(self, name):
        return next(i for i, s in enumerate(self.g.systems) if s.name == name)

    def dock(self, name=None):
        if name is not None and self.index(name) != self.g.current_system:
            self.g.systems[self.index(name)].discovered = True
            self.g.jump_to_system(self.index(name))
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = main.Vec2()
        self.g.open_menu('cargo')

    def test_starting_station_keeps_base_ore_and_scrap_prices(self):
        for key in ('ore', 'scrap'):
            self.assertEqual(self.g.station_sell_price(key), SELL_PRICES[key])

    def test_every_material_has_a_spread_between_stations(self):
        stations = [s.system_id for s in self.g.systems if s.has_station]
        for key in SELL_PRICES:
            prices = {self.g.station_sell_price(key, sid) for sid in stations}
            self.assertGreater(max(prices), min(prices), key)
        self.assertEqual(set(FACTION_DEMAND), {'union', 'helix', 'belt'})

    def test_sales_pay_the_local_station_price(self):
        self.dock('Helix Grave')
        price = self.g.station_sell_price('ore')
        self.assertGreater(price, SELL_PRICES['ore'])
        self.g.player.inventory['ore'] = 20; self.g.player.recalculate_stats()
        credits = self.g.player.credits
        self.assertTrue(self.g.sell_cargo('ore', 20))
        self.assertEqual(self.g.player.credits - credits, 20 * price)
        self.g.draw()

    def test_best_known_market_only_uses_charted_stations(self):
        here = self.g.systems[self.g.current_system]
        for system in self.g.systems:
            system.discovered = system is here
        best, price = self.g.best_market('ore')
        self.assertIs(best, here)
        for system in self.g.systems:
            system.discovered = True
        best, price = self.g.best_market('ore')
        self.assertEqual(price, max(self.g.station_sell_price('ore', s.system_id) for s in self.g.systems if s.has_station))

    def test_route_planner_shows_cargo_value_after_fuel(self):
        self.dock()
        for system in self.g.systems:
            system.discovered = True
        for key in SELL_PRICES:
            self.g.player.inventory[key] = 0
        self.g.player.inventory['ore'] = 100; self.g.player.recalculate_stats()
        self.assertTrue(self.g.add_route_stop(self.index('Helix Grave')))
        legs, problem = self.g.route_plan()
        self.assertFalse(problem)
        last = len(legs) - 1
        line = self.g.route_trade_line(legs, last)
        value = 100 * self.g.station_sell_price('ore', self.g.systems[legs[last]['target']].system_id)
        gain = value - sum(l['cost'] for l in legs) - 100 * SELL_PRICES['ore']
        self.assertIn(f'Cargo sells for {value} cr', line)
        self.assertIn(f'{abs(gain)} cr vs here after fuel', line)
        self.g.open_menu('route_planner'); self.g.draw()

    def test_haulage_reward_uses_the_destination_price(self):
        self.dock()
        self.g.open_menu('missions')
        haul = next(m for m in self.g.board_missions() if m.mission_type == 'delivery')
        price = self.g.station_sell_price(haul.target, haul.system_id)
        self.assertGreaterEqual(haul.reward['credits'], round(haul.required * price * 1.6))

    def test_prices_add_no_save_data(self):
        snapshot = self.g.snapshot()
        self.assertFalse({'market', 'prices'} & set(snapshot))
        self.g.validate_save(snapshot)


if __name__ == '__main__':
    unittest.main()

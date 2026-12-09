"""Station markets: fixed per-station material prices that reward hauling.

Each station pays a base price (industry.SELL_PRICES) adjusted by what its
sponsoring faction needs and by how remote the station is. Prices are fixed
for a station, derived from data the game already has (faction and system
difficulty), so they add no save data. Vesper-9, the starting station, keeps
the base price for ore and scrap so the opening mining loop is unchanged.
"""
import math

from industry import SELL_PRICES

# What each sponsor's stations pay relative to the base price.
FACTION_DEMAND = {
    'union': {'ore': 1.0, 'scrap': 1.0, 'weapon_parts': 1.4, 'engine_parts': .85, 'shield_parts': 1.25},
    'helix': {'ore': 1.15, 'scrap': 1.3, 'weapon_parts': .8, 'engine_parts': 1.4, 'shield_parts': 1.1},
    'belt': {'ore': .75, 'scrap': 1.1, 'weapon_parts': 1.15, 'engine_parts': 1.3, 'shield_parts': .85},
}
REMOTE_BONUS = .06   # per difficulty step above 1


def market_price(key, faction, difficulty):
    return max(1, round(SELL_PRICES[key] * FACTION_DEMAND[faction][key] * (1 + REMOTE_BONUS * (difficulty - 1))))


def demand_label(price, base):
    ratio = price / base
    return 'high demand' if ratio >= 1.2 else 'low demand' if ratio <= .85 else 'standard'


class MarketMixin:
    def market_system(self, system_id=None):
        system_id = system_id or self.systems[self.current_system].system_id
        return next((s for s in self.systems if s.system_id == system_id), None)

    def station_sell_price(self, key, system_id=None):
        """Credits per unit a station pays; the base price where there is no station."""
        system = self.market_system(system_id)
        faction = self.station_faction(system.system_id) if system is not None else None
        if faction is None:
            return SELL_PRICES[key]
        return market_price(key, faction, system.difficulty)

    def known_markets(self):
        """Stations the player has charted, nearest first by jump fuel."""
        from route_planner import jump_cost
        here = self.systems[self.current_system]
        stations = [s for s in self.systems if s.has_station and (s.discovered or s is here)]
        return sorted(stations, key=lambda s: (0 if s is here else jump_cost(here, s), s.system_id))

    def best_market(self, key):
        markets = self.known_markets()
        best = max(markets, key=lambda s: (self.station_sell_price(key, s.system_id), -markets.index(s)))
        return best, self.station_sell_price(key, best.system_id)

    def cargo_value_at(self, system_id):
        """What the ship's unreserved trade cargo would sell for at a station."""
        return sum(self.sellable_material(key) * self.station_sell_price(key, system_id) for key in SELL_PRICES)

    def market_summary(self, system_id=None):
        prices = {key: self.station_sell_price(key, system_id) for key in SELL_PRICES}
        high = [key.replace('_', ' ') for key in SELL_PRICES if prices[key] / SELL_PRICES[key] >= 1.2]
        return 'Pays well for ' + ', '.join(high) if high else 'Standard prices'

    def route_trade_line(self, legs, index):
        """Trade note for a station stop: cargo value there, minus fuel to reach it, versus selling here."""
        leg = legs[index]
        target = self.systems[leg['target']]
        if not target.has_station:
            return ''
        fuel = sum(l['cost'] for l in legs[:index + 1])
        value = self.cargo_value_at(target.system_id)
        here = self.systems[self.current_system]
        if not value:
            return self.market_summary(target.system_id)
        local = self.cargo_value_at(here.system_id) if here.has_station else 0
        gain = value - fuel - local
        return f'Cargo sells for {value} cr; {"+" if gain >= 0 else "-"}{abs(gain)} cr vs here after fuel'

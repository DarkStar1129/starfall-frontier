"""Station markets: fixed per-station material prices that reward hauling.

Each station pays a base price (industry.SELL_PRICES) adjusted by what its
sponsoring faction needs and by how remote the station is. Prices are fixed
for a station, derived from data the game already has (faction and system
difficulty). Vesper-9, the starting station, keeps the base price for ore and
scrap so the opening mining loop is unchanged.

Stations also sell the goods they are not short of (anything but their
high-demand goods). They charge a markup over what they pay, so buying and
selling at one station always loses money; profit comes from hauling to a
station that needs the goods. Each station holds a limited stock that refills
as the player travels; only stations the player has bought from are saved.
"""
import copy
import math

from industry import SELL_PRICES
from interface import CARD, CYAN, DIM, GREEN, YELLOW
from rendering import draw

# What each sponsor's stations pay relative to the base price.
FACTION_DEMAND = {
    'union': {'ore': 1.0, 'scrap': 1.0, 'weapon_parts': 1.4, 'engine_parts': .85, 'shield_parts': 1.25},
    'helix': {'ore': 1.15, 'scrap': 1.3, 'weapon_parts': .8, 'engine_parts': 1.4, 'shield_parts': 1.1},
    'belt': {'ore': .75, 'scrap': 1.1, 'weapon_parts': 1.15, 'engine_parts': 1.3, 'shield_parts': .85},
}
REMOTE_BONUS = .06   # per difficulty step above 1
BUY_MARKUP = 1.2     # stations sell at this multiple of what they pay
# Units a station holds when full, and how many return per jump the player makes.
STOCK_LIMIT = {'ore': 60, 'scrap': 50, 'weapon_parts': 12, 'engine_parts': 12, 'shield_parts': 12}
SURPLUS_STOCK = 1.5  # low-demand goods are stocked more deeply
RESTOCK_JUMPS = 4    # an emptied shelf refills over this many jumps
MAX_COUNTER = 10**9


def market_price(key, faction, difficulty):
    return max(1, round(SELL_PRICES[key] * FACTION_DEMAND[faction][key] * (1 + REMOTE_BONUS * (difficulty - 1))))


def demand_label(price, base):
    ratio = price / base
    return 'high demand' if ratio >= 1.2 else 'low demand' if ratio <= .85 else 'standard'


def stock_limit(key, sell_price):
    """Full stock for a good at a station paying sell_price for it; 0 where it is in high demand."""
    label = demand_label(sell_price, SELL_PRICES[key])
    if label == 'high demand':
        return 0
    return round(STOCK_LIMIT[key] * (SURPLUS_STOCK if label == 'low demand' else 1))


def empty_market_stock():
    return {}


def validate_market_stock(raw, systems, jumps):
    if not isinstance(raw, dict):
        raise ValueError('Missing or invalid station market stock.')
    stations = {s.system_id for s in systems if s.has_station}
    for sid, entry in raw.items():
        if sid not in stations or not isinstance(entry, dict) or set(entry) != {'stock', 'jump'}:
            raise ValueError('Invalid station market entry.')
        if type(entry['jump']) is not int or not 0 <= entry['jump'] <= jumps:
            raise ValueError('Invalid station market restock time.')
        stock = entry['stock']
        if not isinstance(stock, dict) or set(stock) != set(SELL_PRICES):
            raise ValueError('Invalid station market goods.')
        if any(type(n) is not int or not 0 <= n <= round(STOCK_LIMIT[k] * SURPLUS_STOCK) for k, n in stock.items()):
            raise ValueError('Invalid station market stock.')
    return copy.deepcopy(raw)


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
        price = self.territory_price(market_price(key, faction, system.difficulty), system.system_id)
        return self.shortage_price(key, system.system_id, price)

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

    # ------------------------------------------------------------------
    # Buying goods
    # ------------------------------------------------------------------

    def station_buy_price(self, key, system_id=None):
        """Credits per unit a station charges, after reputation terms; None where it does not sell the good."""
        system = self.market_system(system_id)
        if system is None or not system.has_station:
            return None
        sell = self.station_sell_price(key, system.system_id)
        if not stock_limit(key, sell):
            return None
        listed = round(sell * BUY_MARKUP)
        here = system_id is None or system.system_id == self.systems[self.current_system].system_id
        return max(sell + 1, self.station_price(listed) if here else listed)

    def market_stock(self, key, system_id=None):
        """Units on the shelf now, including restocking since the last purchase."""
        system = self.market_system(system_id)
        if system is None or not system.has_station:
            return 0
        limit = stock_limit(key, self.station_sell_price(key, system.system_id))
        entry = self.market_stock_state.get(system.system_id)
        if entry is None or not limit:
            return limit
        elapsed = self.sector_activity['jumps'] - entry['jump']
        return min(limit, entry['stock'][key] + elapsed * math.ceil(limit / RESTOCK_JUMPS))

    def buy_limit(self, key):
        """Most units the player can buy now: stock, credits and free cargo space."""
        price = self.station_buy_price(key)
        if price is None or not self.at_fitting_station():
            return 0
        space = math.floor(self.player.stats['cargo_max'] - self.player.cargo_used)
        return max(0, min(self.market_stock(key), self.player.credits // price, space))

    def buy_goods(self, key, amount, station_id=None):
        current = self.systems[self.current_system].system_id
        price = self.station_buy_price(key) if key in SELL_PRICES else None
        if not self.at_fitting_station() or price is None or type(amount) is not int or amount <= 0:
            return False
        if station_id is not None and station_id != current:
            self.notify('Station changed; review the purchase again.', 3, YELLOW)
            return False
        if amount > self.market_stock(key):
            self.notify(f'Only {self.market_stock(key)} {key.replace("_", " ")} in stock here.', 3, YELLOW)
            return False
        if amount * price > self.player.credits:
            self.notify(f'Need {amount * price - self.player.credits} more credits.', 3, YELLOW)
            return False
        if amount > math.floor(self.player.stats['cargo_max'] - self.player.cargo_used):
            self.notify('Not enough free cargo space.', 3, YELLOW)
            return False
        stock = {k: self.market_stock(k) for k in SELL_PRICES}
        stock[key] -= amount
        self.market_stock_state[current] = {'stock': stock, 'jump': self.sector_activity['jumps']}
        self.player.credits -= amount * price
        self.player.inventory[key] = self.player.inventory.get(key, 0) + amount
        self.player.recalculate_stats()
        self.record_stat('goods_bought', amount)
        self.autosave('goods bought')
        self.notify(f'Bought {amount} {key.replace("_", " ")} for {amount * price} credits.', 3, GREEN)
        return True

    def request_buy_max(self, key):
        count = self.buy_limit(key)
        if count <= 0:
            return
        price = self.station_buy_price(key)
        sid = self.systems[self.current_system].system_id
        best, best_price = self.best_market(key)
        hint = (f' {best.name} pays {best_price} cr/u.' if best_price > price else
                ' No station you know pays more than this price.')
        self.ask('Buy goods?', f'Buy {count} {key.replace("_", " ")} for {count * price} credits ({price} cr/u)?' + hint,
                 lambda: self.buy_goods(key, count, station_id=sid))

    def menu_buy_goods(self):
        """Rows for the Buy goods tab of the cargo exchange."""
        space = math.floor(self.player.stats['cargo_max'] - self.player.cargo_used)
        for row, key in enumerate(SELL_PRICES):
            y = 181 + row * 75
            draw.rect(self.screen, CARD, (76, y, 1122, 67), border_radius=8)
            self.text(key.replace('_', ' ').title(), 92, y + 5, 355, CYAN, self.small)
            price = self.station_buy_price(key)
            held = math.floor(self.player.inventory.get(key, 0))
            if price is None:
                self.text('Not sold here: this station is short of it and pays well instead.', 240, y + 5, 940, DIM, self.small)
                self.text(f'{held} aboard', 92, y + 35, 375, DIM, self.small)
                continue
            stock = self.market_stock(key)
            best, best_price = self.best_market(key)
            self.text(f'{price} cr/u | {stock} in stock', 240, y + 5, 290, CYAN, self.small)
            margin = best_price - price
            self.text(f'{held} aboard | ' + (f'{best.name} pays {best_price} (+{margin}/u)' if margin > 0 else 'no known station pays more'),
                      92, y + 35, 440, GREEN if margin > 0 else DIM, self.small)
            ten = min(10, self.buy_limit(key))
            self.button((540, y + 13, 240, 40), f'Buy {ten} / {ten * price} cr', lambda k=key, n=ten: self.buy_goods(k, n), enabled=ten > 0)
            fill = self.buy_limit(key)
            self.button((792, y + 13, 385, 40), f'Buy max: {fill} / {fill * price} cr', lambda k=key: self.request_buy_max(k), enabled=fill > 0)
        self.text(f'Purchases go to your ship. Free cargo space: {space} units. Shelves refill as you travel.', 90, 571, 1100, DIM, self.small)

"""Smuggling: goods that only the faction that makes them allows, and the patrols that look for them.

Each good in GOODS is legal, and sold, at the stations of its maker. Everywhere else it is contraband: the
black market (Cargo exchange > Black market) pays more than twice the price for it. What a station has and
what its black market still wants run out, and come back as you travel.

Patrols of the faction that runs the area (traffic.py) inspect you when you carry contraband. They often
meet you as you arrive, and any patrol you pass may stop you. An inspection goes on until

* the scan is done: stay within SCAN_RANGE for SCAN_TIME seconds. If it finds nothing, you are free to go.
  Otherwise you hand the goods over and pay a fine, offer a bribe, or break away and become wanted;
* you get away: LOSE_RANGE from the patrol, or MAX_TIME without a full scan. This costs a little standing;
* you hand the goods over before they are found, which costs nothing else.

No station lets you dock during an inspection. A Smuggler's Hold (a utility module) hides some of the goods.

Contraband is ordinary cargo in the player's inventory. The rest is saved in ``self.smuggling`` (see
empty_smuggling). Everything random here comes from traffic's own random numbers.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from hazards import NEBULA_NOTICE
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from navigation import WORLD_SIZE
from objects import Loot
from rendering import draw
from reputation import FACTIONS
from smuggling_data import GOODS
from traffic import ALARM_COLOR, FINE, SHOT_COLOR
from utils import clamp

Vec2 = pygame.Vector2

LIMIT = 14                      # Units of a good a station has, or its black market wants, at most.
RESTOCK = 2                     # Units that come back with each jump you make.
BLACK_MARKET = 2.3              # What contraband sells for, times its price where it is legal ...
REMOTE_BONUS = .06              # ... and this much more for each step of difficulty above 1.

# The chance that a patrol meets you on arrival by unrest level, with a station and without one.
MEET_CHANCE = ((.6, .5, .35, .15), (.3, .25, .15, 0))
MEET_RANGE = 540
STOP_RANGE = 650                # Patrols you come this close to may stop you.
SCAN_RANGE, SCAN_TIME = 420, 6.0
LOSE_RANGE, MAX_TIME = 950, 18.0
PURSUIT_SPEED = 225
CLOSE_IN = 250

SEIZED_STANDING, RAN_STANDING, BREAK_STANDING = -4, -2, -8
FINE_SHARE, MIN_FINE = .5, 100
BRIBE_SHARE, MIN_BRIBE = .35, 75
BRIBE_CHANCE = (.15, .5, .85)   # At the lowest, a neutral and the highest standing.
CACHE = (4, 8)                  # Units of contraband in a Smuggler Cache.


def empty_smuggling():
    """markets: {station: {'jump': n, 'stock': {good: n}, 'demand': {good: n}}} as last left; checked: patrols that are done
    with you on this visit; inspection: {'ship': traffic number, 'scan': seconds, 'time': seconds, 'found': bool} or None."""
    return {'markets': {}, 'checked': [], 'inspection': None}


def _count(value, high):
    return type(value) is int and 0 <= value <= high


def validate_smuggling(raw, systems, jumps, ships):
    """ships: the traffic ships in the same save."""
    if not isinstance(raw, dict) or set(raw) != set(empty_smuggling()):
        raise ValueError('Missing or invalid smuggling record.')
    stations = {s.system_id for s in systems if s.has_station}
    if not isinstance(raw['markets'], dict) or not set(raw['markets']) <= stations:
        raise ValueError('Invalid black market.')
    for entry in raw['markets'].values():
        if not isinstance(entry, dict) or set(entry) != {'jump', 'stock', 'demand'} or not _count(entry['jump'], jumps) or not all(
                isinstance(entry[k], dict) and set(entry[k]) == set(GOODS) and all(_count(n, LIMIT) for n in entry[k].values()) for k in ('stock', 'demand')):
            raise ValueError('Invalid black market stock.')
    if not isinstance(raw['checked'], list) or len(raw['checked']) > 200 or not all(_count(n, 10**9) for n in raw['checked']):
        raise ValueError('Invalid list of patrols.')
    stop = raw['inspection']
    if stop is not None and (not isinstance(stop, dict) or set(stop) != {'ship', 'scan', 'time', 'found'} or type(stop['found']) is not bool
                             or not any(s.number == stop['ship'] and s.role == 'patrol' for s in ships)
                             or not all(type(stop[k]) in (int, float) and 0 <= stop[k] <= MAX_TIME + 5 for k in ('scan', 'time'))):
        raise ValueError('Invalid inspection.')
    return copy.deepcopy(raw)


def good_name(good):
    return GOODS[good]['name'].lower()


class SmugglingMixin:
    # ------------------------------------------------------------------
    # What is legal, and what it is worth
    # ------------------------------------------------------------------
    def banned(self, good):
        """Whether the faction that runs this area bans the good."""
        return GOODS[good]['maker'] != self.local_faction()

    def contraband(self):
        """{good: units aboard} for the goods that are banned here."""
        held = {good: math.floor(self.player.inventory.get(good, 0)) for good in GOODS if self.banned(good)}
        return {good: n for good, n in held.items() if n > 0}

    def hidden_room(self):
        from fitting import fitted_items
        return sum(item.get('hidden_cargo', 0) for item in fitted_items(self.player, self.catalog['modules']))

    def exposed_contraband(self):
        """{good: units} a scan would find: what the hidden hold has no room for. The most valuable goods are hidden first."""
        room, found = self.hidden_room(), {}
        for good, n in sorted(self.contraband().items(), key=lambda item: -GOODS[item[0]]['price']):
            hidden = min(room, n)
            room -= hidden
            if n > hidden:
                found[good] = n - hidden
        return found

    def black_price(self, good, system_id=None):
        """Credits a unit fetches on the black market of a system."""
        return round(GOODS[good]['price'] * BLACK_MARKET * (1 + REMOTE_BONUS * (self.market_system(system_id).difficulty - 1)))

    def black_shelf(self, kind, good, system_id=None):
        """Units a station has of a good ('stock'), or still wants ('demand'). A maker's station only sells it, the others only buy it."""
        system = self.market_system(system_id)
        if (kind == 'stock') != (self.station_faction(system.system_id) == GOODS[good]['maker']):
            return 0
        entry = self.smuggling['markets'].get(system.system_id)
        if entry is None:
            return LIMIT
        return min(LIMIT, entry[kind][good] + RESTOCK * (self.sector_activity['jumps'] - entry['jump']))

    def take_from_shelf(self, kind, good, amount):
        sid = self.systems[self.current_system].system_id
        old = self.smuggling['markets'].get(sid)
        since = self.sector_activity['jumps'] - old['jump'] if old else 0
        entry = {'jump': self.sector_activity['jumps'],
                 **{k: {g: min(LIMIT, old[k][g] + RESTOCK * since) if old else LIMIT for g in GOODS} for k in ('stock', 'demand')}}
        entry[kind][good] -= amount
        self.smuggling['markets'][sid] = entry

    def best_black_market(self, good):
        """The charted station that pays most for a good, or None."""
        buyers = [s for s in self.known_markets() if self.station_faction(s.system_id) != GOODS[good]['maker']]
        return max(buyers, key=lambda s: self.black_price(good, s.system_id), default=None)

    # ------------------------------------------------------------------
    # Buying and selling
    # ------------------------------------------------------------------
    def contraband_buy_limit(self, good):
        if not self.at_fitting_station():
            return 0
        space = math.floor(self.player.stats['cargo_max'] - self.player.cargo_used)
        return max(0, min(self.black_shelf('stock', good), self.player.credits // GOODS[good]['price'], space))

    def buy_contraband(self, good, amount):
        if type(amount) is not int or not 0 < amount <= self.contraband_buy_limit(good):
            return False
        self.take_from_shelf('stock', good, amount)
        self.player.credits -= amount * GOODS[good]['price']
        self.player.inventory[good] = self.player.inventory.get(good, 0) + amount
        self.player.recalculate_stats()
        self.record_stat('goods_bought', amount)
        self.autosave('goods bought')
        self.notify(f'Bought {amount} {good_name(good)}. Every other faction bans them.', 4, GREEN)
        return True

    def contraband_sell_limit(self, good):
        if not self.at_fitting_station():
            return 0
        return min(math.floor(self.player.inventory.get(good, 0)), self.black_shelf('demand', good))

    def sell_contraband(self, good):
        amount = self.contraband_sell_limit(good)
        if amount <= 0:
            return False
        pay = amount * self.black_price(good)
        self.take_from_shelf('demand', good, amount)
        self.player.inventory[good] -= amount
        self.player.recalculate_stats()
        self.player.credits += pay
        self.record_stat('credits_earned', pay)
        self.record_stat('smuggled', amount)
        self.play_sound('reward')
        self.autosave('cargo sold')
        self.notify(f'Sold {amount} {good_name(good)} for {pay} credits.', 4, GREEN)
        return True

    def lose_contraband(self, goods):
        for good, n in goods.items():
            self.player.inventory[good] = max(0, self.player.inventory.get(good, 0) - n)
        self.player.recalculate_stats()

    def fill_smuggler_cache(self, poi):
        """A Smuggler Cache you open holds some contraband too."""
        if poi.type != 'Smuggler Cache':
            return
        rng = random.Random(f'cache:{self.systems[self.current_system].seed}:{poi.pos.x:.0f}:{poi.pos.y:.0f}')
        good, amount = rng.choice(sorted(GOODS)), rng.randint(*CACHE)
        for part in (amount // 2, amount - amount // 2):
            self.loot.append(Loot(good, part, Vec2(poi.pos), 'rare', Vec2(rng.uniform(20, 60), 0).rotate(rng.uniform(0, 360))))
        self.notify(f'The cache holds {good_name(good)}: contraband, except to {FACTIONS[GOODS[good]["maker"]]["name"]}.', 5, YELLOW)

    # ------------------------------------------------------------------
    # Inspections
    # ------------------------------------------------------------------
    def inspector(self):
        """The patrol that is inspecting you, or None."""
        stop = self.smuggling['inspection']
        return next((s for s in self.traffic_ships if s.number == stop['ship']), None) if stop else None

    def reset_inspections(self):
        """On every arrival: the patrols here have not seen you yet."""
        self.smuggling['checked'] = []
        self.smuggling['inspection'] = None

    def meet_customs(self):
        """After you arrive: a patrol may be waiting for ships like yours."""
        self.reset_inspections()
        system, faction = self.systems[self.current_system], self.local_faction()
        chance = MEET_CHANCE[0 if system.has_station else 1][self.system_unrest(self.current_system)[0]]
        if not self.contraband() or faction in self.traffic['wanted'] or self.busy_skies() or self.traffic_rng.random() >= chance:
            return
        ship = next((s for s in self.traffic_ships if s.role == 'patrol'), None) or self.add_traffic_ship('patrol')
        if ship is None:
            return
        spot = self.player.pos + Vec2(MEET_RANGE, 0).rotate(self.traffic_rng.uniform(0, 360))
        ship.pos = Vec2(clamp(spot.x, 60, WORLD_SIZE.x - 60), clamp(spot.y, 60, WORLD_SIZE.y - 60))
        self.start_inspection(ship)

    def start_inspection(self, ship):
        self.smuggling['inspection'] = {'ship': ship.number, 'scan': 0.0, 'time': 0.0, 'found': False}
        self.play_sound('scan')
        self.notify(f'{FACTIONS[ship.faction]["short"]} patrol {ship.name}: "Hold for a cargo inspection." Stay to be scanned, or outrun it.', 6, ALARM_COLOR)

    def end_inspection(self, text='', color=CYAN, seconds=5):
        self.smuggling['checked'] = self.smuggling['checked'][-99:] + [self.smuggling['inspection']['ship']]
        self.smuggling['inspection'] = None
        if self.state == 'inspection':
            self.open_menu('flight')
        if text:
            self.notify(text, seconds, color)

    def pursue(self, ship):
        """The velocity an inspecting patrol wants: close to you, whatever you do."""
        gap = self.player.pos - ship.pos
        return self.player.vel * .9 if gap.length() <= CLOSE_IN else gap.normalize() * PURSUIT_SPEED

    def scan_distance(self):
        return 0 if self.hidden() else SCAN_RANGE * (NEBULA_NOTICE if self.hazard() == 'Nebula' else 1)

    def update_smuggling(self, dt):
        """Every flight frame, after traffic has moved."""
        if self.player.hull <= 0:
            return
        stop = self.smuggling['inspection']
        if stop is None:
            self.watch_for_patrols()
            return
        ship = self.inspector()
        if ship is None:
            self.end_inspection()
        elif stop['found']:
            self.open_menu('inspection')
        elif self.patrol_target(ship) is not None:
            self.end_inspection(f'The {ship.name} breaks off the inspection to fight.', GREEN)
        else:
            stop['time'] += dt
            gap = ship.pos.distance_to(self.player.pos)
            if gap <= self.scan_distance():
                stop['scan'] += dt
            if stop['scan'] >= SCAN_TIME:
                self.finish_scan(ship)
            elif gap > LOSE_RANGE or stop['time'] >= MAX_TIME:
                self.get_away(ship)

    def watch_for_patrols(self):
        """A patrol close to you stops you if you carry contraband."""
        near = [s for s in self.traffic_ships if s.role == 'patrol' and s.number not in self.smuggling['checked']
                and s.pos.distance_to(self.player.pos) <= STOP_RANGE * (NEBULA_NOTICE if self.hazard() == 'Nebula' else 1)]
        if near and not self.hidden() and self.contraband() and near[0].faction not in self.traffic['wanted'] and not self.traffic['ambush'] \
                and self.patrol_target(near[0]) is None and not self.busy_skies():
            self.start_inspection(near[0])

    def finish_scan(self, ship):
        if not self.exposed_contraband():
            hidden = ' It missed the hidden hold.' if self.contraband() else ''
            self.end_inspection(f'{ship.name}: "Your cargo is in order. Fly safe."{hidden}', GREEN)
            return
        self.smuggling['inspection']['found'] = True
        self.stop_extraction()
        self.cancel_maneuver()
        self.play_sound('alarm')
        self.open_menu('inspection')

    def get_away(self, ship):
        self.end_inspection(f'You got away from the {ship.name}.', YELLOW)
        self.change_reputation(ship.faction, RAN_STANDING, f'Ran from the patrol {ship.name}')

    def leave_during_inspection(self):
        """You jump away while a patrol inspects you."""
        ship = self.inspector()
        if ship:
            self.get_away(ship)

    def seizure_value(self):
        """What the goods a scan finds are worth here on the black market."""
        return sum(n * self.black_price(good) for good, n in self.exposed_contraband().items())

    def contraband_fine(self):
        return max(MIN_FINE, round(self.seizure_value() * FINE_SHARE))

    def bribe_cost(self):
        return max(MIN_BRIBE, round(self.seizure_value() * BRIBE_SHARE))

    def bribe_chance(self, faction):
        low, middle, high = BRIBE_CHANCE
        standing = self.reputation['standings'][faction] / 100
        return middle + standing * (high - middle if standing > 0 else middle - low)

    def surrender_contraband(self):
        """Hand over what the scan found and pay, or hand over everything before it is found."""
        stop, ship = self.smuggling['inspection'], self.inspector()
        if not stop:
            return False
        if stop['found']:
            fine = min(self.contraband_fine(), max(0, self.player.credits))
            self.player.credits -= fine
            self.lose_contraband(self.exposed_contraband())
            self.end_inspection(f'The patrol takes the contraband and fines you {fine} credits.', RED)
            self.change_reputation(ship.faction, SEIZED_STANDING, f'Caught smuggling by the {ship.name}')
        else:
            self.lose_contraband(self.contraband())
            self.end_inspection('You hand the contraband over. The patrol lets you go with a warning.', YELLOW)
        self.autosave('inspection')
        return True

    def offer_bribe(self):
        ship, cost = self.inspector(), self.bribe_cost()
        if ship is None or not self.smuggling['inspection']['found'] or self.player.credits < cost:
            return False
        if self.traffic_rng.random() < self.bribe_chance(ship.faction):
            self.player.credits -= cost
            self.end_inspection(f'The patrol takes {cost} credits and sees nothing.', GREEN)
            self.autosave('inspection')
            return True
        self.notify('The officer refuses, and adds the bribe to your fine.', 5, RED)
        self.player.credits -= cost
        return self.surrender_contraband()

    def break_away(self):
        """Keep the goods, and be wanted for it."""
        ship = self.inspector()
        if ship is None or not self.smuggling['inspection']['found']:
            return False
        self.end_inspection()
        self.change_reputation(ship.faction, BREAK_STANDING, f'Broke away from the patrol {ship.name}')
        self.make_wanted(ship.faction, FINE)
        self.target = ('enemy', self.turn_hostile(ship))
        self.autosave('inspection')
        return True

    def close_inspection(self):
        """Back: only while the scan is still running."""
        stop = self.smuggling['inspection']
        if stop and stop['found']:
            self.notify('The patrol waits for your answer.', 3, YELLOW)
        else:
            self.open_menu('flight')

    def smuggling_player_lost(self):
        """Rescuers hand any contraband aboard to the authorities."""
        self.smuggling['inspection'] = None
        goods = {good: n for good in GOODS if (n := self.player.inventory.get(good, 0))}
        if goods:
            self.lose_contraband(goods)
            self.notify('The smuggled goods aboard were lost with your ship.', 6, YELLOW)

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def inspection_line(self):
        ship = self.inspector()
        if ship is None:
            return ''
        key = pygame.key.name(self.settings['bindings']['Interact']).upper()
        share = min(1, self.smuggling['inspection']['scan'] / SCAN_TIME)
        return f'[{key}] Answer the {ship.name}: {share:.0%} scanned, {int(ship.pos.distance_to(self.player.pos))} m away'

    def draw_inspection(self):
        """The patrol's scan reach, and its beam while you are inside it."""
        ship = self.inspector()
        if ship is None or self.player.hull <= 0:
            return
        centre, you = ship.pos - self.camera, self.player.pos - self.camera
        draw.circle(self.screen, (88, 110, 140), centre, round(self.scan_distance()), 1)
        if ship.pos.distance_to(self.player.pos) <= self.scan_distance():
            side = (you - centre).normalize().rotate(90) if you != centre else Vec2(0, 1)
            sweep = 0 if self.settings['reduce_flashes'] else math.sin(self.fx.time * 5) * 30
            for edge in (-34, 34, sweep):
                draw.line(self.screen, SHOT_COLOR if edge == sweep else (70, 100, 135), centre, you + side * edge, 2 if edge == sweep else 1)
            share = min(1, self.smuggling['inspection']['scan'] / SCAN_TIME)
            bar = pygame.Rect(round(you.x) - 34, round(you.y) + 48, 68, 6)
            draw.rect(self.screen, CARD, bar, border_radius=3)
            draw.rect(self.screen, ALARM_COLOR, (bar.x, bar.y, max(1, round(bar.w * share)), bar.h), border_radius=3)

    def menu_inspection(self):
        stop, ship = self.smuggling['inspection'], self.inspector()
        if ship is None:
            self.page_panel('Cargo inspection', 'The patrol is gone.')
            self.button((76, 604, 260, 44), 'Back to flight', lambda: self.open_menu('flight'))
            return
        faction = FACTIONS[ship.faction]['name']
        self.page_panel('Cargo inspection', f'{ship.name}, {faction} patrol')
        found = stop['found']
        goods = self.exposed_contraband() if found else self.contraband()
        listed = ', '.join(f'{n} {good_name(good)}' for good, n in goods.items()) or 'nothing banned'
        draw.rect(self.screen, CARD, (76, 130, 1122, 124), border_radius=10)
        self.text('"This cargo is banned here. What do you have to say?"' if found else '"Hold still. The scan takes a few seconds."', 96, 144, 1080, CYAN)
        self.text(('The scan found ' if found else 'You carry ') + listed + '.', 96, 180, 1080, WHITE, self.small)
        spare = sum(self.contraband().values()) - sum(goods.values()) if found else min(self.hidden_room(), sum(goods.values()))
        self.text(f'The hidden hold keeps {spare} more units out of sight.' if found and spare else
                  f'Your hidden hold can hide {spare} of them.' if spare else 'You have no hidden hold. A Smuggler\'s Hold is sold at the equipment bay.' if not self.hidden_room() else '',
                  96, 212, 1080, DIM, self.small)
        if found:
            fine, bribe = min(self.contraband_fine(), max(0, self.player.credits)), self.bribe_cost()
            chance = self.bribe_chance(ship.faction)
            rows = ((f'Hand it over and pay {fine} credits', f'You lose the goods it found and {-SEIZED_STANDING} {faction} standing.', self.surrender_contraband, True),
                    (f'Offer a bribe of {bribe} credits', f'{chance:.0%} chance to keep everything. If it fails, you lose the bribe and pay the fine too.' if self.player.credits >= bribe
                     else f'You need {bribe - self.player.credits} more credits.', self.offer_bribe, self.player.credits >= bribe),
                    ('Break away', f'Keep everything, but lose {-BREAK_STANDING} standing. The patrol attacks, and {faction} wants you.', self.break_away, True))
        else:
            rows = (('Wait for the scan', 'If it finds nothing, you are free to go. You can also fly away and lose it.', self.close_inspection, True),
                    ('Hand over the contraband now', 'You lose all of it, but pay no fine and keep your standing.', self.surrender_contraband, bool(goods)))
        for i, (label, detail, action, enabled) in enumerate(rows):
            y = 274 + i * 104
            self.button((76, y, 1122, 50), label, action, enabled=enabled, accent=i == 0)
            self.text(detail, 92, y + 57, 1090, DIM, self.small)

    def open_black_market(self):
        self.open_menu('black_market')

    def menu_black_market(self):
        room, faction = self.hidden_room(), self.station_faction()
        self.page_panel('Black market', f'Credits {self.player.credits} | Cargo {self.player.cargo_used:.0f}/{self.player.stats["cargo_max"]:.0f} | '
                                        f'Hidden hold {min(room, sum(self.contraband().values()))}/{room}')
        for row, (good, data) in enumerate(GOODS.items()):
            y = 130 + row * 118
            draw.rect(self.screen, CARD, (76, y, 1122, 108), border_radius=8)
            maker = FACTIONS[data['maker']]['name']
            legal = data['maker'] == faction
            held, price = math.floor(self.player.inventory.get(good, 0)), self.black_price(good)
            self.text(data['name'], 92, y + 8, 250, CYAN)
            self.text(f'{held} aboard', 350, y + 11, 160, WHITE, self.small)
            self.text(f'Made by {maker}. ' + ('Legal and sold here.' if legal else 'Banned here.'), 92, y + 42, 520, GREEN if legal else YELLOW, self.small)
            best = self.best_black_market(good)
            offer = f'{best.name} pays {self.black_price(good, best.system_id)}' if best else 'no known buyer'
            self.text(f'{data["price"]} cr/u | {self.black_shelf("stock", good)} in stock | {offer}' if legal else
                      f'Pays {price} cr/u for {self.black_shelf("demand", good)} more', 92, y + 73, 520, DIM, self.small)
            if legal:
                fill = self.contraband_buy_limit(good)
                five = min(5, fill)
                self.button((622, y + 32, 250, 44), f'Buy {five} / {five * data["price"]} cr', lambda g=good, n=five: self.buy_contraband(g, n), enabled=five > 0)
                self.button((884, y + 32, 298, 44), f'Buy max: {fill} / {fill * data["price"]} cr', lambda g=good, n=fill: self.buy_contraband(g, n), enabled=fill > 0)
            else:
                count = self.contraband_sell_limit(good)
                self.button((622, y + 32, 560, 44), f'Sell {count} / {count * price} cr', lambda g=good: self.sell_contraband(g), enabled=count > 0)
        self.text('Patrols inspect ships that carry goods banned in their area, most often on arrival. Fast ships can outrun them. '
                  'A Smuggler\'s Hold, sold at the equipment bay, hides 10 units.', 90, 494, 1096, DIM, self.small, 3)
        self.button((76, 604, 300, 44), 'Cargo exchange', self.back)
        self.button((394, 604, 300, 44), 'Equipment bay', lambda: self.open_menu('equipment'))

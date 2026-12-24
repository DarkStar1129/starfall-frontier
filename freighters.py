"""Your own freighters: captains who run trade routes in hulls you own but are not flying.

A faction lends you one captain once it respects you (standing 50); allied factions (80) take a smaller share.
A captain sails between a station held by that faction and any other station you know, and is paid from the real
price differences between the two. Voyages advance while you fly, up to VISIT_LIMIT seconds in each system.

Raiders attack some voyages. The freighter then calls for help: fly to its system and drive them off, or leave it to
the captain. A lost fight costs the cargo and a repair bill, never the hull.

Saved state: ``self.freighters = {'visit': seconds flown in this system, 'fleet': {faction: entry}}``.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from industry import SELL_PRICES
from market import BUY_MARKUP, stock_limit
from rendering import draw
from reputation import FACTIONS, FACTION_ORDER, tier
from route_planner import jump_cost
from wingmen import FIRST_NAMES, LAST_NAMES

Vec2 = pygame.Vector2

LICENSE, ALLIED = 50, 80         # Standing for a captain, and for better terms.
HIRE_FEE = 1000
SHARE, ALLIED_SHARE = .40, .25   # Of the profit goes to the captain.
VISIT_LIMIT = 300.0              # Seconds of flight per system visit that move voyages on.
LOADING, PER_FARE, USUAL_SPEED = 120.0, 3.0, 250   # Trip time: loading, then seconds per credit of jump fare for a ship of the usual speed.
BASE_RATE, MARGIN_RATE, MAX_MARGIN = 1.0, .12, 20  # Profit per unit of hold, and per credit of price difference.
RAID_CHANCE = (.06, .12, .22, .35)                 # Per trip, by the worse unrest level at the two ends.
RAID_NOTICE = 3                  # Jumps you have to answer a distress call.
RAID_DELAY = 5.0
HOLD_BASE, HOLD_STRENGTH, HOLD_ALLIED, HOLD_MAX = .3, 1200, .1, .8
REPAIR_SHARE, REPAIR_MIN = .15, 250
STATES = ('docked', 'sailing', 'damaged')
MAX_COUNT = 10 ** 9
CAPTAINS = {
    'union': dict(title='Convoy captain', text='Half the risk of raids.', risk=.5, hold=1.0, pay=1.0),
    'helix': dict(title='Broker', text='Earns 15% more on every sale.', risk=1.0, hold=1.0, pay=1.15),
    'belt': dict(title='Hauler', text='Fits 25% more cargo in any hull.', risk=1.0, hold=1.25, pay=1.0),
}


def empty_freighters():
    return {'visit': 0.0, 'fleet': {}}


def new_entry(captain):
    return {'captain': captain, 'ship': '', 'from': '', 'to': '', 'state': 'docked', 'progress': 0.0, 'raid_at': -1.0,
            'raid': None, 'trips': 0, 'earned': 0}


def _number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_freighters(raw, systems, player, jumps):
    if not isinstance(raw, dict) or set(raw) != {'visit', 'fleet'} or not _number(raw['visit'], 0, 10 ** 7) or not isinstance(raw['fleet'], dict):
        raise ValueError('Missing or invalid freighters.')
    stations, known = {s.system_id for s in systems if s.has_station}, {s.system_id for s in systems}
    away = []
    for faction, entry in raw['fleet'].items():
        if faction not in FACTIONS or not isinstance(entry, dict) or set(entry) != set(new_entry('')):
            raise ValueError('Invalid freighter.')
        if not isinstance(entry['captain'], str) or not 1 <= len(entry['captain']) <= 40 or entry['state'] not in STATES:
            raise ValueError('Invalid freighter captain.')
        if not isinstance(entry['ship'], str) or entry['ship'] and entry['ship'] not in player.owned_ships:
            raise ValueError('Invalid freighter hull.')
        if any(not isinstance(entry[end], str) or entry[end] and entry[end] not in stations for end in ('from', 'to')):
            raise ValueError('Invalid freighter route.')
        if not _number(entry['progress'], 0, 10 ** 5) or not _number(entry['raid_at'], -1, 10 ** 5) \
                or any(type(entry[k]) is not int or not 0 <= entry[k] <= MAX_COUNT for k in ('trips', 'earned')):
            raise ValueError('Invalid freighter voyage.')
        if entry['state'] != 'docked':
            away.append(entry['ship'])
            if not entry['ship'] or not entry['from'] or not entry['to'] or entry['from'] == entry['to']:
                raise ValueError('Invalid freighter route.')
        raid = entry['raid']
        if raid is not None and (entry['state'] != 'sailing' or not isinstance(raid, dict) or set(raid) != {'system', 'until', 'active'}
                                 or type(raid['system']) is not str or raid['system'] not in known or type(raid['active']) is not bool
                                 or type(raid['until']) is not int or not 0 <= raid['until'] <= jumps + RAID_NOTICE):
            raise ValueError('Invalid freighter raid.')
    if len(set(away)) != len(away) or player.ship_id in away:
        raise ValueError('A freighter hull is in two places.')
    return copy.deepcopy(raw)


class FreightersMixin:
    def setup_freighters(self):
        self.freighters = empty_freighters()
        self.freighter_shown = FACTION_ORDER[0]
        self.freighter_delay = RAID_DELAY

    # ------------------------------------------------------------------
    # Captains and hulls
    # ------------------------------------------------------------------
    def freighter(self, faction):
        return self.freighters['fleet'].get(faction)

    def hull_captain(self, ship_id):
        """The captain who has this hull out, or ''."""
        return next((e['captain'] for e in self.freighters['fleet'].values() if e['ship'] == ship_id and e['state'] != 'docked'), '')

    def spare_hulls(self):
        """Hulls you own that nobody is flying."""
        return [sid for sid in self.catalog['ships'] if sid in self.player.owned_ships and sid != self.player.ship_id and not self.hull_captain(sid)]

    def license_problem(self, faction):
        score = self.reputation['standings'][faction]
        return '' if score >= LICENSE else f'Needs {tier(LICENSE)[1]} standing ({LICENSE}) with {FACTIONS[faction]["name"]}. You have {score}.'

    def hire_captain_problem(self, faction):
        if self.freighter(faction):
            return 'This captain already works for you.'
        if self.license_problem(faction):
            return self.license_problem(faction)
        if not self.at_fitting_station() or self.station_faction() != faction:
            return f'Hire at a {FACTIONS[faction]["name"]} station.'
        short = HIRE_FEE - self.player.credits
        return f'Need {short} more credits.' if short > 0 else ''

    def hire_captain(self, faction):
        problem = self.hire_captain_problem(faction)
        if problem:
            self.notify(problem, 4, YELLOW)
            return False
        rng = random.Random(f'{self.session_id}:captain:{faction}:{self.sector_activity["jumps"]}')
        name = f'{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}'
        self.player.credits -= HIRE_FEE
        entry = self.freighters['fleet'][faction] = new_entry(name)
        self.settle_choices(faction)
        if entry['from']:            # Suggest the best paid route.
            entry['to'] = max(self.route_ends(faction, 'to'), key=lambda sid: self.voyage(faction, to=sid)['pay'] if entry['ship'] else 0, default='')
        self.play_sound('reward')
        self.write_log('ship', f'Captain {name} of {FACTIONS[faction]["name"]} signed on to fly a freighter for you.')
        self.autosave('captain hired')
        self.notify(f'Captain {name} signed on. Choose a ship and a route.', 5, GREEN)
        return True

    # ------------------------------------------------------------------
    # Routes
    # ------------------------------------------------------------------
    def route_ends(self, faction, end):
        """Station ids a route can start from (held by the faction) or lead to (any other known one)."""
        entry = self.freighter(faction)
        ids = [s.system_id for s in self.known_markets()]
        if end == 'from':
            return [sid for sid in ids if self.station_faction(sid) == faction]
        return [sid for sid in ids if sid != entry['from']]

    def settle_choices(self, faction):
        """Replace choices of a docked captain that are no longer possible."""
        entry = self.freighter(faction)
        if entry['state'] != 'docked':
            return
        for key, options in (('ship', self.spare_hulls), ('from', lambda: self.route_ends(faction, 'from')), ('to', lambda: self.route_ends(faction, 'to'))):
            choices = options()
            if entry[key] not in choices:
                entry[key] = choices[0] if choices else ''

    def step_freighter(self, faction, key, step):
        entry = self.freighter(faction)
        if entry['state'] != 'docked':
            return
        choices = self.spare_hulls() if key == 'ship' else self.route_ends(faction, key)
        if choices:
            index = choices.index(entry[key]) if entry[key] in choices else 0
            entry[key] = choices[(index + step) % len(choices)]
        self.settle_choices(faction)

    def best_goods(self, start, end):
        """(credits per unit, good) of the best trade from one station to another; (0, '') when nothing pays."""
        best = (0, '')
        for key in SELL_PRICES:
            sell = self.station_sell_price(key, start)
            if stock_limit(key, sell):       # The list price: your own discount does not count for a captain.
                best = max(best, (self.station_sell_price(key, end) - max(sell + 1, round(sell * BUY_MARKUP)), key))
        return best

    def captain_share(self, faction):
        return ALLIED_SHARE if self.reputation['standings'][faction] >= ALLIED else SHARE

    def voyage(self, faction, to=None):
        """What one round trip takes and brings at today's prices."""
        entry, captain = self.freighter(faction), CAPTAINS[faction]
        start, end = self.market_system(entry['from']), self.market_system(to or entry['to'])
        hull = self.catalog['ships'][entry['ship']]
        out, back = self.best_goods(start.system_id, end.system_id), self.best_goods(end.system_id, start.system_id)
        rate = BASE_RATE + MARGIN_RATE * min(MAX_MARGIN, out[0] + back[0])
        profit = hull['cargo'] * captain['hold'] * rate * captain['pay']
        level = max(self.system_unrest(self.systems.index(s))[0] for s in (start, end))
        return {'seconds': LOADING + PER_FARE * (jump_cost(start, end) + jump_cost(end, start)) / 2 * USUAL_SPEED / hull['speed'],
                'pay': round(profit * (1 - self.captain_share(faction))), 'out': out[1], 'back': back[1], 'risk': RAID_CHANCE[level] * captain['risk']}

    def sail_problem(self, faction):
        entry = self.freighter(faction)
        if entry['state'] != 'docked':
            return 'Already under way.' if entry['state'] == 'sailing' else 'Pay for repairs first.'
        if self.license_problem(faction):
            return self.license_problem(faction)
        if not entry['ship'] or entry['ship'] not in self.spare_hulls():
            return 'You need a second hull. Buy one at the shipyard.'
        if entry['from'] not in self.route_ends(faction, 'from'):
            return f'You know no {FACTIONS[faction]["name"]} station to sail from.'
        return '' if entry['to'] in self.route_ends(faction, 'to') else 'You need to know a second station.'

    def set_sail(self, faction):
        problem = self.sail_problem(faction)
        if problem or not self.at_fitting_station():
            self.notify(problem or 'Dock at a station first.', 4, YELLOW)
            return False
        entry = self.freighter(faction)
        entry['state'] = 'sailing'
        self.begin_trip(faction)
        self.autosave('freighter sailed')
        self.notify(f'Captain {entry["captain"]} sails for {self.system_name(entry["to"])} in your {self.freighter_name(entry)}.', 5, GREEN)
        return True

    def begin_trip(self, faction):
        entry, trip = self.freighter(faction), self.voyage(faction)
        rng = random.Random(f'{self.session_id}:voyage:{faction}:{entry["trips"]}:{self.sector_activity["jumps"]}')
        entry['progress'], entry['raid'] = 0.0, None
        entry['raid_at'] = trip['seconds'] * rng.uniform(.2, .8) if rng.random() < trip['risk'] else -1.0

    def freighter_name(self, entry):
        return self.catalog['ships'][entry['ship']]['name']

    def recall_problem(self, faction):
        entry = self.freighter(faction)
        return 'Under attack: it cannot turn back now.' if entry['raid'] else '' if entry['state'] == 'sailing' else 'Not under way.'

    def recall_freighter(self, faction):
        entry = self.freighter(faction)
        if self.recall_problem(faction):
            self.notify(self.recall_problem(faction), 4, YELLOW)
            return False
        self.dock_freighter(entry)
        self.autosave('freighter recalled')
        self.notify(f'Captain {entry["captain"]} is back. This trip earned nothing.', 4, CYAN)
        return True

    def dock_freighter(self, entry, state='docked'):
        entry.update(state=state, progress=0.0, raid_at=-1.0, raid=None)

    def freighter_repair_cost(self, faction):
        price = self.catalog['ships'][self.freighter(faction)['ship']]['price']
        return self.station_price(max(REPAIR_MIN, round(price * REPAIR_SHARE)))

    def repair_freighter(self, faction):
        entry = self.freighter(faction)
        if entry['state'] != 'damaged' or not self.at_fitting_station():
            return False
        cost = self.freighter_repair_cost(faction)
        if self.player.credits < cost:
            self.notify(f'Need {cost - self.player.credits} more credits.', 4, YELLOW)
            return False
        self.player.credits -= cost
        self.dock_freighter(entry)
        self.autosave('freighter repaired')
        self.notify(f'Your {self.freighter_name(entry)} is repaired and ready to sail.', 4, GREEN)
        return True

    def dismiss_problem(self, faction):
        return '' if self.freighter(faction)['state'] == 'docked' else 'Recall or repair the ship first.'

    def request_dismiss_captain(self, faction):
        entry = self.freighter(faction)
        self.ask('Dismiss the captain?', f'Captain {entry["captain"]} leaves your service. Hiring another costs {HIRE_FEE:,} credits.',
                 lambda: self.dismiss_captain(faction))

    def dismiss_captain(self, faction):
        entry = self.freighter(faction)
        if not entry or self.dismiss_problem(faction):
            return False
        del self.freighters['fleet'][faction]
        self.write_log('ship', f'Captain {entry["captain"]} left after {entry["trips"]} trips.')
        self.autosave('captain dismissed')
        return True

    # ------------------------------------------------------------------
    # Voyages
    # ------------------------------------------------------------------
    def update_freighters(self, dt):
        """Every flight frame, after traffic."""
        moving = self.freighters['visit'] < VISIT_LIMIT
        self.freighters['visit'] = min(VISIT_LIMIT, self.freighters['visit'] + dt)
        for faction, entry in self.freighters['fleet'].items():
            if entry['state'] != 'sailing':
                continue
            if entry['raid']:
                self.update_freighter_raid(faction, entry, dt)
            elif moving:
                entry['progress'] += dt
                if 0 <= entry['raid_at'] <= entry['progress'] and not self.raid_elsewhere():
                    self.call_for_help(faction, entry)
                elif entry['progress'] >= self.voyage(faction)['seconds']:
                    self.finish_trip(faction, entry)

    def raid_elsewhere(self):
        """One emergency at a time."""
        return (any(e['raid'] for e in self.freighters['fleet'].values()) or bool(self.outpost and self.outpost['raid'])
                or self.first_flight_active())

    def finish_trip(self, faction, entry):
        pay = self.voyage(faction)['pay']
        self.player.credits += pay
        self.record_stat('credits_earned', pay, check=False)
        entry['trips'] = min(MAX_COUNT, entry['trips'] + 1)
        entry['earned'] = min(MAX_COUNT, entry['earned'] + pay)
        self.notify(f'Captain {entry["captain"]} completed a trip: +{pay} credits.', 4, GREEN)
        reason = ('its standing with you is too low' if self.license_problem(faction) else
                  '' if self.station_faction(entry['from']) == faction else f'{self.system_name(entry["from"])} changed hands')
        if reason:
            self.dock_freighter(entry)
            self.notify(f'{FACTIONS[faction]["name"]} keeps Captain {entry["captain"]} in dock: {reason}.', 7, YELLOW)
        else:
            self.begin_trip(faction)

    # ------------------------------------------------------------------
    # Raids
    # ------------------------------------------------------------------
    def raid_places(self, entry):
        """Known systems on or near the route, more often where there is unrest."""
        start, end = self.market_system(entry['from']), self.market_system(entry['to'])
        a, b = Vec2(start.x, start.y), Vec2(end.x, end.y)
        way = b - a
        places = []
        for index, system in enumerate(self.systems):
            spot = Vec2(system.x, system.y)
            along = max(0.0, min(1.0, (spot - a).dot(way) / max(1.0, way.length_squared())))
            if system in (start, end) or system.discovered and spot.distance_to(a + way * along) < 90:
                places += [system.system_id] * (1 + 2 * self.system_unrest(index)[0])
        return places

    def call_for_help(self, faction, entry):
        rng = random.Random(f'{self.session_id}:distress:{faction}:{entry["trips"]}')
        place = rng.choice(self.raid_places(entry))
        entry['raid_at'] = -1.0
        entry['raid'] = {'system': place, 'until': self.sector_activity['jumps'] + RAID_NOTICE, 'active': False}
        self.freighter_delay = RAID_DELAY
        self.play_sound('alarm')
        self.notify(f'Captain {entry["captain"]}: "Raiders are after your {self.freighter_name(entry)} in {self.system_name(place)}!" '
                    f'Be there within {RAID_NOTICE} jumps.', 8, RED)

    def own_freighter(self, ship):
        """The faction whose captain flies this traffic ship for you, or ''."""
        here = self.systems[self.current_system].system_id
        return next((f for f, e in self.freighters['fleet'].items() if e['raid'] and e['raid']['active'] and e['raid']['system'] == here
                     and ship is not None and ship.name == self.freighter_name(e)), '')

    def update_freighter_raid(self, faction, entry, dt):
        raid = entry['raid']
        if raid['system'] != self.systems[self.current_system].system_id:
            return
        if raid['active']:
            if not any(self.own_freighter(s) == faction for s in self.traffic_ships):
                self.settle_freighter_raid(faction, entry)
            return
        self.freighter_delay = max(0.0, self.freighter_delay - dt)
        if self.freighter_delay <= 0 and not self.traffic['ambush'] and not self.busy_skies():
            raid['active'] = True
            ship = self.place_freighter(faction, entry)
            self.send_hunters(ship, f'Your {ship.name} is crippled and under attack')

    def place_freighter(self, faction, entry):
        """Put your freighter in this system as a ship in flight."""
        from traffic import MAX_SHIPS, STATION_STOP, WORLD_SIZE, TrafficShip
        system, hull = self.systems[self.current_system], self.catalog['ships'][entry['ship']]
        if len(self.traffic_ships) >= MAX_SHIPS:
            self.traffic_ships.pop()
        rng, centre = self.traffic_rng, WORLD_SIZE / 2
        lanes = [Vec2(lane[0]) for lane in self.lanes()]
        start = min(lanes, key=lambda p: p.lerp(centre, .3).distance_to(self.player.pos))
        end = max(lanes, key=lambda p: p.distance_to(start))
        hub = centre + Vec2(170, 0).rotate(rng.uniform(0, 360))
        scale = 1 + .3 * (system.difficulty - 1)
        self.traffic['number'] += 1
        ship = TrafficShip(self.traffic['number'], f'trader_{faction}', self.freighter_name(entry), start.lerp(centre, .3),
                           (hull['hull'] + 60) * scale, hull['shield'] * scale)
        ship.route = [[hub.x, hub.y, STATION_STOP], [end.x, end.y, 0.0]]
        ship.bound, ship.spoken = self.system_name(entry['to']), True
        self.traffic_ships.append(ship)
        return ship

    def freighter_saved(self, faction, helped):
        """The raiders are gone or your freighter got away."""
        from traffic import RESCUE_STANDING
        entry = self.freighter(faction)
        entry['raid'] = None
        self.notify(f'Your {self.freighter_name(entry)} is safe and carries on.', 5, GREEN)
        if helped:
            self.play_sound('reward')
            self.record_stat('rescues')
            self.change_reputation(faction, RESCUE_STANDING, f'Saved Captain {entry["captain"]}')

    def freighter_lost(self, faction):
        entry = self.freighter(faction)
        name = self.freighter_name(entry)
        self.dock_freighter(entry, 'damaged')
        text = f'Raiders crippled your {name}. Captain {entry["captain"]} limped home without the cargo.'
        self.write_log('battle', text)
        self.post_news('battle', text)
        self.notify(text + ' Pay for repairs at Freighters [F] in any station.', 8, RED)

    def settle_freighter_raid(self, faction, entry):
        """The raid was fought without you, or you left it."""
        hull = self.catalog['ships'][entry['ship']]
        chance = min(HOLD_MAX, HOLD_BASE + (hull['hull'] + hull['shield']) / HOLD_STRENGTH
                     + (HOLD_ALLIED if self.reputation['standings'][faction] >= ALLIED else 0))
        rng = random.Random(f'{self.session_id}:held:{faction}:{entry["trips"]}:{entry["raid"]["until"]}')
        if rng.random() < chance:
            entry['raid'] = None
            self.notify(f'Captain {entry["captain"]} shook off the raiders and carries on.', 5, GREEN)
        else:
            self.freighter_lost(faction)

    def tick_freighters(self):
        """On every jump, once the new system is in place and before its traffic."""
        self.freighters['visit'] = 0.0
        self.freighter_delay = RAID_DELAY
        here = self.systems[self.current_system].system_id
        for faction, entry in self.freighters['fleet'].items():
            raid = entry['raid']
            if raid and (raid['active'] or self.sector_activity['jumps'] > raid['until'] and raid['system'] != here):
                self.settle_freighter_raid(faction, entry)

    def freighter_in_trouble(self):
        return next((e for e in self.freighters['fleet'].values() if e['raid'] and not e['raid']['active']), None)

    def freighter_line(self):
        """One line for the flight display while a freighter calls for help, or ''."""
        entry = self.freighter_in_trouble()
        if entry is None:
            return ''
        left = entry['raid']['until'] - self.sector_activity['jumps']
        here = entry['raid']['system'] == self.systems[self.current_system].system_id
        return f'Raiders after your {self.freighter_name(entry)} in {self.system_name(entry["raid"]["system"])}: ' + (
            'they are close' if here else f'{left} jump{"s" if left != 1 else ""} left' if left > 0 else 'last chance')

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_freighters(self):
        fleet = self.freighters['fleet']
        if self.freighter_shown not in fleet and fleet:
            self.freighter_shown = next(f for f in FACTION_ORDER if f in fleet)
        self.open_menu('freighters')

    def show_freighter(self, faction):
        self.freighter_shown = faction

    def freighter_status(self, faction):
        entry = self.freighter(faction)
        if entry is None:
            score = self.reputation['standings'][faction]
            return (f'Standing {score} of {LICENSE}', DIM) if score < LICENSE else ('Captain available', GREEN)
        if entry['raid']:
            return 'Under attack', RED
        if entry['state'] == 'sailing':
            return f'Under way, {min(99, int(100 * entry["progress"] / self.voyage(faction)["seconds"]))}%', CYAN
        return ('Needs repairs', RED) if entry['state'] == 'damaged' else ('In dock', YELLOW)

    def menu_freighters(self):
        self.page_panel('Freighters', f'Credits {self.player.credits} | Captains trade in hulls you own but are not flying.')
        for i, faction in enumerate(FACTION_ORDER):
            y, entry = 126 + i * 134, self.freighter(faction)
            status, color = self.freighter_status(faction)
            draw.rect(self.screen, CARD, (76, y, 430, 124), border_radius=8)
            self.button((84, y + 6, 414, 40), FACTIONS[faction]['name'], lambda f=faction: self.show_freighter(f), accent=faction == self.freighter_shown)
            self.text(status, 96, y + 52, 392, color, self.small)
            self.text(f'Captain {entry["captain"]}' if entry else CAPTAINS[faction]['title'], 96, y + 84, 392, WHITE if entry else DIM, self.small)
        self.text(f'Voyages advance while you fly, for up to {VISIT_LIMIT / 60:.0f} minutes in each system.', 80, 532, 420, DIM, self.small, 2)
        draw.rect(self.screen, CARD, (526, 126, 672, 460), border_radius=10)
        faction = self.freighter_shown
        if self.freighter(faction):
            self.draw_captain(faction)
        else:
            self.draw_captain_offer(faction)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)

    def draw_captain_offer(self, faction):
        captain, problem = CAPTAINS[faction], self.hire_captain_problem(faction)
        self.text(captain['title'], 544, 138, 636, CYAN)
        lines = ((captain['text'], GREEN), (f'Sails from {FACTIONS[faction]["name"]} stations to any other station you know, in a spare hull of yours.', WHITE),
                 (f'Keeps {SHARE:.0%} of the profit, or {ALLIED_SHARE:.0%} once you are allied ({ALLIED}).', WHITE),
                 ('Raiders attack some trips. Come to the rescue, or risk the cargo and a repair bill. You never lose the hull.', WHITE),
                 (f'{FACTIONS[faction]["name"]} lends captains only to pilots it respects. {FACTIONS[faction]["earn"]}', DIM))
        for i, (line, color) in enumerate(lines):
            self.text(line, 544, 178 + i * 66, 636, color, self.small, 2)
        self.text(problem, 544, 532, 636, YELLOW, self.small, 2)
        self.button((792, 604, 406, 44), f'Hire for {HIRE_FEE:,} credits', lambda: self.hire_captain(faction), enabled=not problem, accent=True)

    def draw_captain(self, faction):
        entry = self.freighter(faction)
        self.settle_choices(faction)
        idle = entry['state'] == 'docked'
        self.text(f'Captain {entry["captain"]}', 544, 138, 520, CYAN)
        self.text(f'{CAPTAINS[faction]["title"]}: {CAPTAINS[faction]["text"]}', 544, 170, 540, GREEN, self.small)
        self.text(f'{entry["trips"]} trips, {entry["earned"]:,} credits earned', 544, 198, 540, DIM, self.small)
        if entry['ship']:
            self.screen.blit(self.assets.livery.sprite(entry['ship'], (80, 80)), (1100, 136))
        place = lambda sid: self.system_name(sid) if sid else 'None'
        hull = self.catalog['ships'].get(entry['ship'])
        rows = (('ship', 'Ship', f'{hull["name"]}, hold {round(hull["cargo"] * CAPTAINS[faction]["hold"])}' if hull else 'No spare hull'),
                ('from', 'From', place(entry['from'])), ('to', 'To', place(entry['to'])))
        for i, (key, label, value) in enumerate(rows):
            y = 234 + i * 48
            self.text(label, 544, y + 8, 80, DIM, self.small)
            self.button((624, y, 62, 40), '<', lambda k=key: self.step_freighter(faction, k, -1), enabled=idle)
            self.text(value, 700, y + 8, 408, WHITE, self.small)
            self.button((1118, y, 62, 40), '>', lambda k=key: self.step_freighter(faction, k, 1), enabled=idle)
        if entry['ship'] and entry['from'] and entry['to']:
            trip = self.voyage(faction)
            goods = [f'{key.replace("_", " ")} {way}' for key, way in ((trip['out'], 'out'), (trip['back'], 'back')) if key]
            self.text(f'About {trip["pay"]:,} credits for you each trip, after the captain\'s {self.captain_share(faction):.0%}.', 544, 388, 636, GREEN, self.small)
            self.text(f'{max(1, round(trip["seconds"] / 60))} minutes per trip. Raid risk {trip["risk"]:.0%} per trip.', 544, 418, 636, WHITE, self.small)
            self.text('Carries ' + (' and '.join(goods) if goods else 'mixed freight; prices at the two ends are much alike') + '.', 544, 448, 636, DIM, self.small)
        problem = self.sail_problem(faction) if idle else ''
        if entry['raid']:
            problem = f'Under attack in {self.system_name(entry["raid"]["system"])}. Go there to help.'
        elif entry['state'] == 'damaged':
            problem = 'Crippled by raiders. The hull stays with the captain until you pay for repairs.'
        self.text(problem or (f'Your {self.freighter_name(entry)} comes back to you when you recall it.' if not idle else ''), 544, 486, 636,
                  YELLOW if problem else DIM, self.small, 2)
        self.button((544, 540, 250, 38), 'Dismiss captain', lambda: self.request_dismiss_captain(faction), self.dismiss_problem(faction),
                    enabled=not self.dismiss_problem(faction))
        if entry['state'] == 'damaged':
            cost = self.freighter_repair_cost(faction)
            self.button((792, 604, 406, 44), f'Repair for {cost} credits', lambda: self.repair_freighter(faction), enabled=self.player.credits >= cost, accent=True)
        elif idle:
            self.button((792, 604, 406, 44), 'Set sail', lambda: self.set_sail(faction), enabled=not problem, accent=True)
        else:
            self.button((792, 604, 406, 44), 'Recall', lambda: self.recall_freighter(faction), 'This trip earns nothing.',
                        enabled=not self.recall_problem(faction))

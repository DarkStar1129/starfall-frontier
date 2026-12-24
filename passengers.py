"""Passengers: people at stations who pay for a flight, each with a wish of their own.

Three wait at every station and others take their place every REFRESH jumps. A ship has two to four berths by the size of its
hold, so you can carry several at once, and their wishes pull in different directions: one wants a smooth ride,
another a fight. Everybody pays the full fare when their wish came true and BROKEN_SHARE of it otherwise.

Offers are worked out from the campaign, the station and the time, so only the ones already taken are saved.

Saved state: ``self.passengers = {'aboard': [passenger], 'taken': [offer ids], 'served': satisfied so far}``.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from game_data import contract_pay
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from mystery_signals import HEALER_FARE
from rendering import draw
from reputation import FACTIONS, FACTION_ORDER
from elites import ELITE_TRAITS, apply_trait
from route_planner import JUMP_REACH, jump_cost
from utils import clamp
from wingmen import FIRST_NAMES, LAST_NAMES

Vec2 = pygame.Vector2

OFFERS, REFRESH = 3, 6
MAX_BERTHS = 4
BERTHS = ((400, 4), (220, 3), (0, 2))    # Hold of the hull: berths.
MAX_JUMPS = 8                   # Everybody wants to arrive within this many jumps.
BROKEN_SHARE = .4
STANDING = 2                    # With the faction where they boarded, for a satisfied passenger.
BASE_FARE, FUEL_SHARE, DANGER_PAY = 40, .8, 15
MAX_HURT = .15                  # Of your hull: what a smooth ride allows.
HURRY_TIME, SIGHT_TIME, THRILLS = 180.0, 45.0, 3
HUNT_DELAY, HUNT_NEAR = 6.0, (750, 900)
HUNTER_TAG = 'Bounty hunter: '
HUNTER_LEAD = .3               # How much further ahead of a moving ship they aim than other hostiles.
# Who comes, by system difficulty. The first leads them, and is an elite from ELITE_HUNTERS on.
HUNTERS = {1: ('raider_gunship', 'raider_scout'), 2: ('raider_gunship', 'raider_gunship', 'raider_scout'),
           3: ('raider_gunship', 'raider_gunship', 'missile_boat'), 4: ('raider_stalker', 'raider_gunship', 'raider_gunship', 'missile_boat'),
           5: ('raider_stalker', 'raider_gunship', 'raider_gunship', 'missile_boat', 'missile_boat')}
ELITE_HUNTERS = 2
HUNTER_TRAITS = ('armored', 'deadeye', 'regenerating', 'swift')
MAX_COUNT = 10 ** 9
# kind: (who they are, extra pay)
WISHES = {
    'smooth': (('Retired admiral', 'Glass dealer', 'Nervous banker'), 60),
    'hurry': (('Surgeon', 'Courier', 'Late groom'), 70),
    'hiding': (('Runaway heir', 'Whistleblower', 'Defector'), 60),
    'sights': (('Painter', 'Tourist', 'Survey student'), 130),
    'thrill': (('Holo reporter', 'Bored heir', 'Prize fighter'), 200),
    'hunted': (('Key witness', 'Debtor', 'Rogue scientist'), 360),
}


def empty_passengers():
    return {'aboard': [], 'taken': [], 'served': 0}


def _number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_passengers(raw, systems, jumps):
    if not isinstance(raw, dict) or set(raw) != set(empty_passengers()) or type(raw['served']) is not int or not 0 <= raw['served'] <= MAX_COUNT:
        raise ValueError('Missing or invalid passengers.')
    if not isinstance(raw['taken'], list) or len(raw['taken']) > 100 or any(type(i) is not str or len(i) > 80 for i in raw['taken']):
        raise ValueError('Invalid passenger offers.')
    if not isinstance(raw['aboard'], list) or len(raw['aboard']) > MAX_BERTHS:
        raise ValueError('Too many passengers.')
    known, stations = {s.system_id for s in systems}, {s.system_id for s in systems if s.has_station}
    for p in raw['aboard']:
        if not isinstance(p, dict) or set(p) != {'id', 'name', 'who', 'wish', 'about', 'from', 'to', 'fare', 'boarded', 'progress', 'broken'}:
            raise ValueError('Invalid passenger.')
        if any(type(p[k]) is not str or not 1 <= len(p[k]) <= 80 for k in ('id', 'name', 'who')) or p['wish'] not in WISHES or type(p['broken']) is not bool:
            raise ValueError('Invalid passenger.')
        if p['from'] not in stations or p['to'] not in stations or p['from'] == p['to']:
            raise ValueError('Invalid passenger destination.')
        about = known if p['wish'] == 'sights' else FACTIONS if p['wish'] == 'hiding' else ('',)
        if type(p['about']) is not str or p['about'] not in about:
            raise ValueError('Invalid passenger wish.')
        if type(p['fare']) is not int or not 0 < p['fare'] <= 10 ** 5 or type(p['boarded']) is not int or not 0 <= p['boarded'] <= jumps \
                or not _number(p['progress'], 0, 10 ** 7):
            raise ValueError('Invalid passenger fare.')
    if len({p['id'] for p in raw['aboard']}) != len(raw['aboard']):
        raise ValueError('Duplicate passengers.')
    return copy.deepcopy(raw)


class PassengersMixin:
    def setup_passengers(self):
        self.passengers = empty_passengers()
        self.reset_ride()

    def reset_ride(self):
        """On arrival and after loading: compare hull and kills with what they are from now on."""
        self.ride_hull = self.ride_kills = None
        self.hunt_delay = HUNT_DELAY

    # ------------------------------------------------------------------
    # Who wants to go where
    # ------------------------------------------------------------------
    def berths(self, ship_id=None):
        hold = self.catalog['ships'][ship_id or self.player.ship_id]['cargo']
        return next(n for least, n in BERTHS if hold >= least)

    def area_faction(self, system_id):
        """The faction that runs the area around a system."""
        return self.station_faction(self.territory_station(system_id).system_id)

    def passenger_period(self):
        return self.sector_activity['jumps'] // REFRESH

    def passenger_offers(self):
        """The people waiting at this station."""
        here = self.systems[self.current_system]
        goals = [s for s in self.known_markets() if s is not here]
        if not here.has_station or not goals:
            return []
        offers, wishes = [], list(WISHES)
        rng = random.Random(f'{self.session_id}:wishes:{here.system_id}:{self.passenger_period()}')
        rng.shuffle(wishes)
        rng.shuffle(goals)           # Different destinations as far as you know enough stations.
        for i in range(OFFERS):
            key = f'{here.system_id}:{self.passenger_period()}:{i}'
            if key not in self.passengers['taken']:
                offers.append(self.make_passenger(key, wishes[i], here, goals[i % len(goals)]))
        return offers

    def make_passenger(self, key, wish, here, goal):
        rng = random.Random(f'{self.session_id}:passenger:{key}')
        about = ''
        if wish == 'hiding':
            about = rng.choice([f for f in FACTION_ORDER if f != self.area_faction(goal.system_id)])
        elif wish == 'sights':
            places = [s for s in self.systems if not s.has_station and s is not here and s.discovered
                      and math.hypot(s.x - here.x, s.y - here.y) <= JUMP_REACH * 2]
            wish, about = ('sights', rng.choice(places).system_id) if places else ('smooth', '')
        who, extra = WISHES[wish]
        detour = 0
        if about and wish == 'sights':
            stop = self.market_system(about)
            detour = jump_cost(here, stop) + jump_cost(stop, goal) - jump_cost(here, goal)
        fare = contract_pay(BASE_FARE + extra + DANGER_PAY * goal.difficulty) + round(FUEL_SHARE * (jump_cost(here, goal) + max(0, detour)))
        if self.mark('healer'):
            fare = round(fare * HEALER_FARE)
        return {'id': key, 'name': f'{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}', 'who': rng.choice(who), 'wish': wish, 'about': about,
                'from': here.system_id, 'to': goal.system_id, 'fare': fare, 'boarded': 0, 'progress': 0.0, 'broken': False}

    def wish_text(self, p):
        """What a passenger asks for."""
        return {'smooth': f'A smooth ride: lose no more than {MAX_HURT:.0%} of your hull.',
                'hurry': f'In a hurry: arrive within {HURRY_TIME / 60:.0f} minutes of flight.',
                'hiding': f'In hiding: do not enter {FACTIONS[p["about"]]["name"]} territory.' if p['wish'] == 'hiding' else '',
                'sights': f'Sightseeing: fly around {self.system_name(p["about"])} for {SIGHT_TIME:.0f} seconds.' if p['wish'] == 'sights' else '',
                'thrill': f'Wants a show: destroy {THRILLS} hostiles.',
                'hunted': 'Hunted: beat the bounty hunters who follow.'}[p['wish']]

    def wish_done(self, p):
        """Whether the wish holds or has come true, so that the full fare is due."""
        return not p['broken'] and {'sights': p['progress'] >= SIGHT_TIME, 'thrill': p['progress'] >= THRILLS, 'hunted': p['progress'] >= 2}.get(p['wish'], True)

    def wish_status(self, p):
        if p['broken']:
            return f'Disappointed: pays {BROKEN_SHARE:.0%}', RED
        if p['wish'] == 'smooth':
            return f'Hull lost {p["progress"]:.0%} of {MAX_HURT:.0%}', GREEN if p['progress'] < MAX_HURT * .6 else YELLOW
        if p['wish'] == 'hurry':
            left = max(0, math.ceil(HURRY_TIME - p['progress']))
            return f'{left // 60}:{left % 60:02d} left', GREEN if left > 60 else YELLOW
        if p['wish'] == 'hiding':
            return 'Unseen so far', GREEN
        if self.wish_done(p):
            return 'Happy: wants to go to the station now', GREEN
        if p['wish'] == 'sights':
            return f'Seen {int(p["progress"])} of {SIGHT_TIME:.0f} seconds', YELLOW
        if p['wish'] == 'thrill':
            return f'{int(p["progress"])} of {THRILLS} destroyed', YELLOW
        return 'The hunters are here' if p['progress'] else 'The hunters are still looking', YELLOW

    def jumps_aboard(self, p):
        return self.sector_activity['jumps'] - p['boarded']

    # ------------------------------------------------------------------
    # Boarding and arriving
    # ------------------------------------------------------------------
    def board_problem(self):
        if not self.at_fitting_station():
            return 'Dock at a station first.'
        return 'No free berth.' if len(self.passengers['aboard']) >= self.berths() else ''

    def board_passenger(self, key):
        offer = next((p for p in self.passenger_offers() if p['id'] == key), None)
        if offer is None or self.board_problem():
            self.notify(self.board_problem() or 'They have left.', 3, YELLOW)
            return False
        offer['boarded'] = self.sector_activity['jumps']
        self.passengers['taken'] = [i for i in self.passengers['taken'] if i.rsplit(':', 2)[1] == str(self.passenger_period())] + [key]
        self.passengers['aboard'].append(offer)
        self.autosave('passenger boarded')
        self.notify(f'{offer["name"]} is aboard, bound for {self.system_name(offer["to"])}.', 4, GREEN)
        return True

    def drop_passenger(self, key):
        """Let somebody off here, without pay."""
        if not self.at_fitting_station():
            return False
        p = next((p for p in self.passengers['aboard'] if p['id'] == key), None)
        if p is None:
            return False
        self.passengers['aboard'].remove(p)
        self.notify(f'{p["name"]} gets off here and pays nothing.', 4, YELLOW)
        self.autosave('passenger left')
        return True

    def passengers_docked(self):
        """At a station: everybody bound for it pays and leaves."""
        here = self.systems[self.current_system].system_id
        self.leave_hunters()
        for p in [p for p in self.passengers['aboard'] if p['to'] == here]:
            self.passengers['aboard'].remove(p)
            happy = self.wish_done(p)
            pay = p['fare'] if happy else round(p['fare'] * BROKEN_SHARE)
            self.player.credits += pay
            self.record_stat('credits_earned', pay, check=False)
            if happy:
                self.passengers['served'] = min(MAX_COUNT, self.passengers['served'] + 1)
                self.play_sound('reward')
                faction = self.station_faction(p['from'])
                self.notify(f'{p["name"]} thanks you and pays {pay} credits.', 5, GREEN)
                self.change_reputation(faction, STANDING, f'Satisfied passenger: {p["name"]}')
                self.check_achievements()
            else:
                self.notify(f'{p["name"]} did not get what they asked for and pays only {pay} credits.', 5, YELLOW)

    def break_wish(self, p, why):
        if not p['broken']:
            p['broken'] = True
            self.notify(f'{p["name"]}: "{why}" The fare drops to {round(p["fare"] * BROKEN_SHARE)} credits.', 6, YELLOW)

    def tick_passengers(self):
        """On every jump, once the new system is current."""
        self.reset_ride()
        here = self.systems[self.current_system].system_id
        for p in self.passengers['aboard']:
            if p['wish'] == 'hunted' and p['progress'] == 1:
                p['progress'] = 0.0          # They follow you.
            if self.jumps_aboard(p) > MAX_JUMPS:
                self.break_wish(p, 'I should have been there long ago.')
            elif p['wish'] == 'hiding' and here != p['to'] and self.area_faction(here) == p['about']:
                self.break_wish(p, f'You took me to {FACTIONS[p["about"]]["short"]} space!')

    def passengers_player_lost(self):
        if self.passengers['aboard']:
            self.passengers['aboard'] = []
            self.notify('Your passengers were rescued by another ship. They will not pay.', 6, YELLOW)

    # ------------------------------------------------------------------
    # The ride
    # ------------------------------------------------------------------
    def update_passengers(self, dt):
        """At the end of a flight frame, once damage and kills are counted."""
        hull, kills = self.player.hull, self.statistics['kills']
        hurt = max(0.0, (self.ride_hull if self.ride_hull is not None else hull) - hull) / max(1.0, self.player.stats['hull_max'])
        fresh = kills - (self.ride_kills if self.ride_kills is not None else kills)
        self.ride_hull, self.ride_kills = hull, kills
        here = self.systems[self.current_system].system_id
        for p in self.passengers['aboard']:
            if p['broken']:
                continue
            done = self.wish_done(p)
            if p['wish'] == 'smooth':
                p['progress'] += hurt
                if p['progress'] > MAX_HURT:
                    self.break_wish(p, 'You call this a smooth ride?')
            elif p['wish'] == 'hurry':
                p['progress'] += dt
                if p['progress'] > HURRY_TIME:
                    self.break_wish(p, 'Too late. It is over.')
            elif p['wish'] == 'sights' and here == p['about'] and not done:
                p['progress'] += dt
            elif p['wish'] == 'thrill' and not done:
                p['progress'] = min(float(THRILLS), p['progress'] + max(0, fresh))
            elif p['wish'] == 'hunted' and not done:
                self.update_hunt(p, dt)
            if not done and self.wish_done(p):
                self.play_sound('reward')
                self.notify(f'{p["name"]} got what they asked for. Next stop: {self.system_name(p["to"])}.', 5, GREEN)

    def bounty_hunters(self):
        return [e for e in self.enemies if e.alive and e.name.startswith(HUNTER_TAG)]

    def update_hunt(self, p, dt):
        if p['progress']:
            if not self.bounty_hunters():
                p['progress'] = 2.0
            return
        if self.systems[self.current_system].system_id == p['from'] and not self.jumps_aboard(p):
            return                           # They catch up after your first jump.
        self.hunt_delay = max(0.0, self.hunt_delay - dt)
        if self.hunt_delay <= 0 and not self.busy_skies() and not self.bounty_hunters():
            p['progress'] = 1.0
            self.send_bounty_hunters(p)

    def send_bounty_hunters(self, p):
        from game_data import WORLD_H, WORLD_W
        difficulty = max(1, min(len(HUNTERS), self.systems[self.current_system].difficulty))
        rng = random.Random(f'{self.session_id}:hunters:{p["id"]}:{self.sector_activity["jumps"]}')
        heading = rng.uniform(0, 360)
        for i, kind in enumerate(HUNTERS[difficulty]):
            spot = self.player.pos + Vec2(rng.uniform(*HUNT_NEAR), 0).rotate(heading + i * 35)
            spot.update(clamp(spot.x, 60, WORLD_W - 60), clamp(spot.y, 60, WORLD_H - 60))
            self.spawn_enemy(kind, spot, difficulty + 1, elite=False)
            hunter = self.enemies[-1]
            if i == 0 and difficulty >= ELITE_HUNTERS:
                apply_trait(hunter, rng.choice(HUNTER_TRAITS))
                hunter.name = f'{ELITE_TRAITS[hunter.elite][0]} leader'
            hunter.name = HUNTER_TAG + hunter.name
        self.play_sound('alarm')
        self.notify(f'Bounty hunters! They have come for {p["name"]}.', 6, RED)

    def leave_hunters(self):
        """You jumped or docked: the hunters lose you for now."""
        gone = self.bounty_hunters()
        if gone:
            self.enemies = [e for e in self.enemies if e not in gone]
            if self.target and self.target[0] == 'enemy' and self.target[1] in gone:
                self.target = None
        for p in self.passengers['aboard']:
            if gone and p['wish'] == 'hunted' and p['progress'] == 1:
                p['progress'] = 0.0
        self.hunt_delay = HUNT_DELAY

    def passenger_line(self):
        """One line for the flight display about the passenger who needs you most, or ''."""
        here = self.systems[self.current_system].system_id
        waiting = [p for p in self.passengers['aboard'] if not p['broken']] or self.passengers['aboard']
        if not waiting:
            return ''
        order = {'hurry': 0, 'sights': 1 if any(p['about'] == here for p in waiting) else 3, 'hunted': 2}
        p = min(waiting, key=lambda p: (self.wish_done(p) and p['wish'] != 'hurry', order.get(p['wish'], 4)))
        return f'{p["name"]} to {self.system_name(p["to"])}: {self.wish_status(p)[0]}'

    def passenger_mark(self, system_id):
        """Tags for the travel chart."""
        aboard = self.passengers['aboard']
        avoid = any(p['wish'] == 'hiding' and not p['broken'] and p['to'] != system_id and self.area_faction(system_id) == p['about'] for p in aboard)
        sights = any(p['wish'] == 'sights' and not self.wish_done(p) and p['about'] == system_id for p in aboard)
        return ('Passenger / ' if any(p['to'] == system_id for p in aboard) else '') + ('Sights / ' if sights else '') + ('Avoid / ' if avoid else '')

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_passengers(self):
        self.open_menu('passengers')

    def menu_passengers(self):
        aboard, room = self.passengers['aboard'], self.berths()
        self.page_panel('Passengers', f'Credits {self.player.credits} | {len(aboard)} of {room} berths taken | They pay {BROKEN_SHARE:.0%} if you break their wish.')
        self.text('Aboard', 76, 122, 540, WHITE)
        for slot in range(max(room, len(aboard))):
            y = 154 + slot * 110
            draw.rect(self.screen, CARD, (76, y, 548, 102), border_radius=8)
            if slot >= len(aboard):
                self.text('Free berth', 92, y + 10, 500, DIM, self.small)
                continue
            p = aboard[slot]
            status, color = self.wish_status(p)
            self.text(f'{p["name"]} to {self.system_name(p["to"])}', 92, y + 6, 410, WHITE, self.small)
            self.text(f'{p["fare"]} cr', 520, y + 6, 96, CYAN, self.small)
            self.text(self.wish_text(p), 92, y + 30, 520, DIM, self.small, 1)
            self.text(status, 92, y + 66, 380, color, self.small)
            self.button((490, y + 62, 126, 34), 'Let off', lambda k=p['id']: self.drop_passenger(k), 'They get off here and pay nothing.')
        self.text('Waiting here', 640, 122, 300, WHITE)
        offers, problem = self.passenger_offers(), self.board_problem()
        for i, p in enumerate(offers):
            y = 154 + i * 146
            draw.rect(self.screen, CARD, (640, y, 558, 138), border_radius=8)
            self.text(f'{p["name"]}, {p["who"].lower()}', 656, y + 6, 526, WHITE, self.small)
            self.text(f'To {self.system_name(p["to"])} for {p["fare"]} credits', 656, y + 32, 526, CYAN, self.small)
            self.text(self.wish_text(p), 656, y + 58, 526, YELLOW, self.small, 1)
            self.button((656, y + 92, 526, 38), 'Take aboard', lambda k=p['id']: self.board_passenger(k), problem, enabled=not problem)
        if not offers:
            self.text('Nobody is waiting. Others arrive as you travel. You need to know a second station.', 656, 164, 526, DIM, self.small, 3)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        self.text(f'Everybody wants to arrive within {MAX_JUMPS} jumps. New people arrive every {REFRESH} jumps.', 304, 614, 890, DIM, self.small)

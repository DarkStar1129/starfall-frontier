"""Special board contracts: convoy escorts, rush deliveries and timed strikes.

Each station board posts one special contract next to its bounty, site and
haulage offers. The extra terms live in ``contract_board['terms']`` keyed by the
mission id, so ``Mission`` records keep their shape:

* rush delivery (``delivery`` mission): the cargo must be handed in within a
  number of jumps counted from acceptance; late means failure.
* strike (``kill`` mission): destroy the named hostiles within a time limit; the
  clock starts on arrival in the target system and only runs while you are there.
* escort (``escort`` mission): a freighter waits beside the station. Fly close to
  start it, then keep it alive on its run to the outer lane. Two ambushes strike
  on the way. Leaving the system, losing your ship or losing the freighter fails
  the contract.

A failed contract is withdrawn and costs 5 standing with its sponsor, the same
as abandoning one.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from game_data import CYAN, GREEN, ORANGE, RED, Vec2, WORLD_H, WORLD_W, YELLOW, contract_pay
from rendering import draw
from utils import rotate_sprite

SPECIAL_KINDS = ('escort', 'rush', 'strike')
KIND_TYPES = {'escort': 'escort', 'rush': 'delivery', 'strike': 'kill'}
ESCORT_STATES = ('waiting', 'moving', 'arrived')
ESCORT_SPEED = 115
ESCORT_START_RANGE = 350
ESCORT_LEASH = 900
ESCORT_RADIUS = 40
ESCORT_WAVES = (0.3, 0.65)
ESCORT_DISTANCE = 2600
STRIKE_BASE_SECONDS = 150
STRIKE_SECONDS_PER_KILL = 25
RUSH_SLACK = 2
MAX_ALLOWANCE = 20
MAX_SECONDS = 3600
MAX_HULL = 10**6
FREIGHTER = 'mule'


def escort_ratio(terms):
    start, end, pos = Vec2(terms['start']), Vec2(terms['end']), Vec2(terms['pos'])
    total = start.distance_to(end)
    return 1.0 if total <= 0 else max(0.0, min(1.0, 1 - pos.distance_to(end) / total))


def clock(seconds):
    seconds = max(0, int(math.ceil(seconds)))
    return f'{seconds // 60}:{seconds % 60:02d}'


def _number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def _point(value):
    return (isinstance(value, list) and len(value) == 2 and _number(value[0], 0, WORLD_W)
            and _number(value[1], 0, WORLD_H))


def validate_terms(raw, missions, board_jumps):
    """Shape and range checks for contract_board['terms']."""
    if not isinstance(raw, dict):
        raise ValueError('Invalid special contract terms.')
    by_id = {m.mission_id: m for m in missions}
    for mid, terms in raw.items():
        mission = by_id.get(mid)
        if mission is None or not isinstance(terms, dict) or terms.get('kind') not in SPECIAL_KINDS:
            raise ValueError('Special contract terms without a contract.')
        kind = terms['kind']
        if mission.mission_type != KIND_TYPES[kind]:
            raise ValueError('Special contract terms do not match the contract.')
        if kind == 'rush':
            if set(terms) != {'kind', 'allowance', 'deadline'} or type(terms['allowance']) is not int \
                    or not 1 <= terms['allowance'] <= MAX_ALLOWANCE:
                raise ValueError('Invalid rush delivery terms.')
            deadline = terms['deadline']
            if mission.active != (deadline is not None) or (deadline is not None and (
                    type(deadline) is not int or not 0 <= deadline <= board_jumps + terms['allowance'])):
                raise ValueError('Invalid rush delivery deadline.')
        elif kind == 'strike':
            if set(terms) != {'kind', 'limit', 'left', 'started'} or not _number(terms['limit'], 1, MAX_SECONDS) \
                    or not _number(terms['left'], 0, terms['limit']) or type(terms['started']) is not bool \
                    or (terms['started'] and not mission.active):
                raise ValueError('Invalid strike terms.')
        else:
            if set(terms) != {'kind', 'state', 'start', 'end', 'pos', 'hull', 'hull_max', 'waves'} \
                    or terms['state'] not in ESCORT_STATES or not all(_point(terms[k]) for k in ('start', 'end', 'pos')) \
                    or not _number(terms['hull_max'], 1, MAX_HULL) or not _number(terms['hull'], 0, terms['hull_max']) \
                    or type(terms['waves']) is not int or not 0 <= terms['waves'] <= len(ESCORT_WAVES):
                raise ValueError('Invalid escort terms.')
            if (terms['state'] != 'waiting' and not mission.active) or (terms['state'] == 'arrived') != mission.completed:
                raise ValueError('Escort state does not match the contract.')
    for mission in missions:
        if mission.mission_type == 'escort' and raw.get(mission.mission_id, {}).get('kind') != 'escort':
            raise ValueError('Escort contract without a freighter.')
    return copy.deepcopy(raw)


class Freighter:
    """Stand-in target for hostiles that go after the escorted freighter (Enemy.update reads pos/hull)."""

    def __init__(self, terms):
        self.terms = terms
        self.pos = Vec2(terms['pos'])

    @property
    def hull(self):
        return self.terms['hull']

    def take_damage(self, amount):
        self.terms['hull'] = max(0.0, self.terms['hull'] - amount)
        return amount


class SpecialContractsMixin:
    # ------------------------------------------------------------------
    # Offers
    # ------------------------------------------------------------------
    def contract_terms(self, mission):
        return self.contract_board['terms'].get(mission.mission_id)

    def make_special_offer(self, rng, station, mission_id):
        kind = rng.choice(SPECIAL_KINDS)
        maker = {'escort': self.make_escort_offer, 'rush': self.make_rush_offer, 'strike': self.make_strike_offer}[kind]
        return maker(rng, station, mission_id)

    def make_escort_offer(self, rng, station, mission_id):
        home = Vec2(WORLD_W / 2, WORLD_H / 2)
        start = home + Vec2(150, 130)
        margin = 420
        for _ in range(50):
            end = home + Vec2(ESCORT_DISTANCE, 0).rotate(rng.uniform(0, 360))
            if margin <= end.x <= WORLD_W - margin and margin <= end.y <= WORLD_H - margin:
                break
        end = Vec2(max(margin, min(WORLD_W - margin, end.x)), max(margin, min(WORLD_H - margin, end.y)))
        hull = 260 + 60 * station.difficulty
        self.contract_board['terms'][mission_id] = {
            'kind': 'escort', 'state': 'waiting', 'start': [start.x, start.y], 'end': [end.x, end.y],
            'pos': [start.x, start.y], 'hull': float(hull), 'hull_max': float(hull), 'waves': 0}
        reward = {'credits': contract_pay(240 + 110 * station.difficulty), 'research_data': 1 + station.difficulty // 2}
        return self.mission_factory(
            mission_id, f'Escort: freighter out of {station.name}',
            f'A freighter at {station.name} station needs an escort to the outer lane. Undock and fly close to it to '
            f'set off, stay within {ESCORT_LEASH} m, and keep it alive through two ambushes. Leaving the system fails the contract.',
            'escort', 'convoy', 1, reward, station.system_id)

    def make_rush_offer(self, rng, station, mission_id):
        from route_planner import JUMP_REACH, jump_cost
        others = [s for s in self.systems if s.has_station and s.system_id != station.system_id]
        if not others:
            return None
        destination = min(rng.sample(others, min(3, len(others))), key=lambda s: math.hypot(s.x - station.x, s.y - station.y))
        good = rng.choice(self.wanted_goods(destination))
        bulk = good in ('ore', 'scrap')
        required = (rng.randint(5, 10) + destination.difficulty) if bulk else (rng.randint(2, 4) + destination.difficulty // 2)
        hops = max(1, math.ceil(math.hypot(destination.x - station.x, destination.y - station.y) / JUMP_REACH))
        allowance = min(MAX_ALLOWANCE, hops + RUSH_SLACK)
        label = good.replace('_', ' ')
        price = self.station_sell_price(good, destination.system_id)
        reward = {'credits': round(required * price * 2.2) + 2 * jump_cost(station, destination) + 40 * destination.difficulty}
        self.contract_board['terms'][mission_id] = {'kind': 'rush', 'allowance': allowance, 'deadline': None}
        return self.mission_factory(
            mission_id, f'Rush: {label} to {destination.name}',
            f'{destination.name} station needs {required} {label} within {allowance} jumps of accepting. Late '
            f'delivery fails the contract.', 'delivery', good, required, reward, destination.system_id)

    def make_strike_offer(self, rng, station, mission_id):
        choices = [s for s in self.nearby_systems(station) if s.system_id != station.system_id] or self.nearby_systems(station)
        rng.shuffle(choices)
        for system in choices:
            target = self.enemy_for_system(system, rng)
            if self.duplicate_contract('kill', target, system.system_id):
                continue
            required = 3 + system.difficulty // 2
            limit = float(STRIKE_BASE_SECONDS + STRIKE_SECONDS_PER_KILL * required)
            name = self.enemy_name(target)
            reward = {'credits': contract_pay(80 * required + 70 * system.difficulty) + self.travel_bonus(station, system),
                      'research_data': 2 + system.difficulty // 2}
            self.contract_board['terms'][mission_id] = {'kind': 'strike', 'limit': limit, 'left': limit, 'started': False}
            return self.mission_factory(
                mission_id, f'Strike: {name}s in {system.name}',
                f'Destroy {required} {name}s in {system.name} within {clock(limit)} of arriving there. The clock runs '
                f'only while you are in that system.', 'kill', target, required, reward, system.system_id)
        return None

    # ------------------------------------------------------------------
    # Status, acceptance and failure
    # ------------------------------------------------------------------
    def special_status(self, mission):
        """Status text for an accepted special contract, or None for ordinary ones."""
        terms = self.contract_terms(mission)
        if terms is None or not mission.active or mission.completed:
            return None
        if terms['kind'] == 'rush':
            aboard = math.floor(self.player.inventory.get(mission.target, 0))
            left = terms['deadline'] - self.contract_board['jumps']
            return f'{min(aboard, mission.required)}/{mission.required} aboard | {left} jump{"s" if left != 1 else ""} left'
        if terms['kind'] == 'strike':
            timing = f'{clock(terms["left"])} left' if terms['started'] else f'clock starts on arrival ({clock(terms["limit"])})'
            return f'{mission.progress}/{mission.required} destroyed | {timing}'
        if terms['state'] == 'waiting':
            return 'Freighter waiting beside the station: fly close to set off'
        return f'Escorting: {round(100 * escort_ratio(terms))}% of the way | freighter hull {round(100 * terms["hull"] / terms["hull_max"])}%'

    def special_accepted(self, mission):
        terms = self.contract_terms(mission)
        if terms is None:
            return
        if terms['kind'] == 'rush':
            terms['deadline'] = self.contract_board['jumps'] + terms['allowance']
        elif terms['kind'] == 'escort':
            self.set_waypoint('Escort freighter', Vec2(terms['pos']))

    def fail_contract(self, mission, reason):
        from reputation import mission_faction
        self.notify(f'Contract failed: {mission.title}. {reason}', 5, RED)
        mission.active = False
        self.retire_offer(mission)
        self.change_reputation(mission_faction(mission), -5, 'Failed: ' + mission.title)

    def open_special(self, kind):
        for mission in list(self.missions):
            terms = self.contract_terms(mission)
            if terms and terms['kind'] == kind and mission.active and not mission.completed and not mission.claimed:
                yield mission, terms

    def special_jump_checks(self):
        """Called after every jump (the board's jump counter has already advanced)."""
        for mission, terms in list(self.open_special('rush')):
            if self.contract_board['jumps'] > terms['deadline']:
                self.fail_contract(mission, 'The delivery window closed.')
        for mission, terms in list(self.open_special('escort')):
            if terms['state'] == 'moving':
                self.fail_contract(mission, 'You left the freighter unescorted.')

    def special_player_lost(self):
        for mission, terms in list(self.open_special('escort')):
            if terms['state'] == 'moving':
                self.fail_contract(mission, 'The freighter was lost without an escort.')

    # ------------------------------------------------------------------
    # Flight
    # ------------------------------------------------------------------
    def active_freighter(self):
        here = self.systems[self.current_system].system_id
        for mission, terms in self.open_special('escort'):
            if mission.system_id == here:
                return mission, terms
        return None, None

    def escort_target(self, enemy):
        """You, or the moving freighter when it is closer to the hostile than you are (wingmen.py adds the wing)."""
        _, terms = self.active_freighter()
        if terms is None or terms['state'] != 'moving' or self.player.hull <= 0:
            return self.player
        freighter = Vec2(terms['pos'])
        gap = enemy.pos.distance_to(freighter)
        if gap < 900 and gap < enemy.pos.distance_to(self.player.pos):
            return Freighter(terms)
        return self.player

    def update_special_contracts(self, dt):
        here = self.systems[self.current_system].system_id
        for mission, terms in list(self.open_special('strike')):
            if mission.system_id != here:
                continue
            if not terms['started']:
                terms['started'] = True
                self.notify(f'Strike clock started: {clock(terms["left"])} to destroy {mission.required - mission.progress} more.', 4, ORANGE)
            terms['left'] = max(0.0, terms['left'] - dt)
            if terms['left'] <= 0:
                self.fail_contract(mission, 'Time ran out.')
        mission, terms = self.active_freighter()
        if terms is not None:
            self.update_freighter(mission, terms, dt)

    def update_freighter(self, mission, terms, dt):
        pos, end = Vec2(terms['pos']), Vec2(terms['end'])
        gap = self.player.pos.distance_to(pos)
        if terms['state'] == 'waiting':
            if gap <= ESCORT_START_RANGE and not self.docked:
                terms['state'] = 'moving'
                self.set_waypoint('Escort destination', end)
                self.notify('Freighter underway. Stay close and keep it alive.', 4, CYAN)
            return
        # Enemy shots that reach the freighter hit it.
        for proj in self.projectiles:
            if proj.owner == 'enemy' and proj.life > 0 and proj.pos.distance_to(pos) < ESCORT_RADIUS + proj.radius:
                terms['hull'] = max(0.0, terms['hull'] - proj.damage)
                proj.life = 0
                self.fx.impact(proj.pos, proj.color)
        if terms['hull'] <= 0:
            self.fx.explosion(pos, 60, ORANGE)
            self.play_sound('explosion', pos)
            self.fail_contract(mission, 'The freighter was destroyed.')
            return
        if gap > ESCORT_LEASH:
            if not getattr(self, 'freighter_holding', False):
                self.notify(f'Freighter holding position: come back within {ESCORT_LEASH} m.', 3.5, YELLOW)
            self.freighter_holding = True
            return
        self.freighter_holding = False
        step = ESCORT_SPEED * dt
        if pos.distance_to(end) <= step:
            terms['pos'] = [end.x, end.y]
            terms['state'] = 'arrived'
            mission.progress = mission.required
            mission.completed = True
            self.waypoint = None
            self.notify(f'Freighter safe at the outer lane. Return to {self.system_name(mission.system_id)} station for your reward.', 5, GREEN)
            self.play_sound('reward')
            return
        pos += (end - pos).normalize() * step
        terms['pos'] = [pos.x, pos.y]
        ratio = escort_ratio(terms)
        if terms['waves'] < len(ESCORT_WAVES) and ratio >= ESCORT_WAVES[terms['waves']]:
            self.spawn_escort_ambush(mission, terms, pos, end)

    def spawn_escort_ambush(self, mission, terms, pos, end):
        system = self.systems[self.current_system]
        rng = random.Random(f'{mission.mission_id}:ambush:{terms["waves"]}')
        heading = (end - pos).normalize() if (end - pos).length_squared() else Vec2(1, 0)
        count = 2 + system.difficulty // 2 + terms['waves']
        for i in range(count):
            spot = pos + heading.rotate(rng.uniform(-50, 50)) * rng.uniform(550, 750)
            spot.x = max(60, min(WORLD_W - 60, spot.x)); spot.y = max(60, min(WORLD_H - 60, spot.y))
            self.spawn_enemy(self.vary_patrol(self.enemy_for_system(system, rng), spot), spot, max(1, system.difficulty))
        terms['waves'] += 1
        self.notify('Ambush! Hostiles are closing on the freighter.', 4, RED)

    def draw_freighter(self):
        mission, terms = self.active_freighter()
        if terms is None or terms['state'] == 'arrived':
            return
        pos = Vec2(terms['pos'])
        screen = pos - self.camera
        if not (-120 <= screen.x <= self.screen.get_width() + 120 and -120 <= screen.y <= self.screen.get_height() + 120):
            return
        heading = Vec2(terms['end']) - pos
        angle = math.degrees(math.atan2(heading.y, heading.x)) if heading.length_squared() else 0
        sprite = rotate_sprite(self.assets.ships.get(FREIGHTER), angle)
        self.screen.blit(sprite, sprite.get_rect(center=(int(screen.x), int(screen.y))))
        ratio = terms['hull'] / terms['hull_max']
        bar = pygame.Rect(int(screen.x) - 40, int(screen.y) - 54, 80, 6)
        draw.rect(self.screen, (35, 42, 58), bar, border_radius=3)
        draw.rect(self.screen, GREEN if ratio > .5 else YELLOW if ratio > .25 else RED,
                  (bar.x, bar.y, int(bar.w * ratio), bar.h), border_radius=3)
        label = 'Freighter: fly close to set off' if terms['state'] == 'waiting' else 'Escorted freighter'
        text = self.small.render(label, True, CYAN)
        self.screen.blit(text, (int(screen.x - text.get_width() / 2), int(screen.y + 44)))

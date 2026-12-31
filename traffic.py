"""Living traffic: civilian ships that fly their own routes through every system.

* Traders come in from a neighbouring system's lane, call at the station (or the jump beacon) and leave
  by another lane. They sell part of their cargo without a station's markup.
* Miners fly from the station to a deposit, drill for a while and fly back.
* Patrols circle the station and fight hostiles near them. They mark an uncharted site when asked.

Each ship flies for one of the civilian factions (reputation.FACTIONS), mostly the one that runs the
nearest station. The more unrest in a system (living_sector.py), the fewer ships dare to cross it.

Now and then hostiles ambush a trader or miner near you. Help destroy them and its faction pays you. If
the ship is lost, its cargo is left behind.

You can also rob traders and miners: hail one and demand its cargo. It gives in or runs. Your shots only
ever hit a ship that runs, because it, or a patrol that comes after you, becomes an ordinary hostile (an
Enemy of the same kind). Robbery costs standing and makes you wanted: that faction's patrols attack you on
sight until you pay the fine at a station, enough jumps have passed, or you lose your ship.

Saved in ``self.traffic`` (see empty_traffic) with the ships in flight (``self.traffic_ships``). Patrol shots
and what the patrols are aiming at are not. Traffic uses its own random numbers, apart from the hostiles it
brings in, so it does not change the loot and other chances of the rest of the game.
"""
from __future__ import annotations

import copy
import math
import random
from weakref import WeakSet

import pygame

from hazards import NEBULA_NOTICE
from industry import SELL_PRICES
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from navigation import TRAFFIC_COLOR, WORLD_SIZE, edge_indicator
from objects import FloatingText, Loot, Projectile
from persistence import object_data, restore_object
from rendering import draw
from reputation import FACTIONS, tier
from traffic_data import HUNT_TAG, KINDS, ROLES, civilian
from utils import clamp, rotate_sprite
from visual_fx import engine_color, engine_glow

Vec2 = pygame.Vector2

HULL_STEP = .3                  # More hull and shields per step of system difficulty.
# Ships in a system by unrest level (Calm to Overrun): with a station, and without one.
TRADERS = ((3, 2, 1, 0), (2, 2, 1, 0))
MINERS = ((1, 1, 0, 0), (1, 0, 0, 0))
PATROLS = ((1, 1, 2, 1), (0, 1, 1, 0))
MAX_SHIPS = 12
LANES = 4                       # Routes lead towards this many of the nearest systems.
EDGE = 90
LOCAL_SHARE = .65               # Of the ships belong to the faction that runs the area.
CARGO = {'ore': (12, 24), 'scrap': (12, 24), 'weapon_parts': (5, 10), 'engine_parts': (5, 10), 'shield_parts': (5, 10)}
STATION_STOP, BEACON_STOP, DIG_TIME = 9.0, 3.0, 30.0
DIG_RANGE = 130
ARRIVAL_GAP = (9.0, 20.0)       # Seconds between new ships while there is room for them.
HAIL_RANGE = 230
LABEL_RANGE = 420

FIRST_AMBUSH, AMBUSH_GAP, AMBUSH_RETRY = (45.0, 80.0), (150.0, 240.0), 10.0
AMBUSH_REACH = (450, 2700)      # How far from you the ship under attack is.
AMBUSH_LEFT = 2200              # It still has at least this far to go.
HUNT_OFFSET = (560, 700)
HUNTED_SPEED = .5
CRIPPLED_SPEED = .15            # Your own freighter, its engines hit: it cannot outrun its hunters.
HUNTER_LEAVES = 1300            # Hunters with nothing left to hunt go when they are this far from you.
RESCUE_STANDING = 3
ARMOUR = .9                     # Share of hostile damage that traffic takes.

PATROL_REACH, PATROL_RANGE, PATROL_DAMAGE, PATROL_DELAY = 750, 560, 9, .55
SHOT_SPEED = 780
SHOT_COLOR = (150, 205, 255)
STRAY_REACH = 420               # A hostile fighting you turns on traffic closer to it than this and than you.

ROB_STANDING, KILL_STANDING, PATROL_STANDING = -10, -8, -6
FINE, PATROL_FINE, MAX_FINE = 250, 150, 5000
WANTED_JUMPS = 10
WANTED_SIGHT = 850
GIVE_IN_CHANCE = .4
GIVE_IN_HULL = .5               # A ship on the run gives up its cargo at this share of its hull.
RUN_AWAY = 1080

ALARM_COLOR = (255, 170, 80)
FIRST = ('Dusty', 'Patient', 'Northern', 'Quiet', 'Second', 'Copper', 'Honest', 'Wandering', 'Early', 'Silver', 'Steady', 'Distant',
         'Lucky', 'Tall', 'Winter', 'Amber')
LAST = ('Meridian', 'Lantern', 'Heron', 'Bargain', 'Harvest', 'Compass', 'Sparrow', 'Promise', 'Anchor', 'Ember', 'Ferry', 'Marigold',
        'Juniper', 'Kettle', 'Orchard', 'Tide')


def empty_traffic():
    """wanted: {faction: {'until': jump, 'fine': credits}}; ambush: {'prey': ship number, 'helped': bool} or None;
    runners: {name: [good, amount]} carried by ships that are running from you; alarm: you robbed a ship on this visit."""
    return {'wanted': {}, 'number': 0, 'arrivals': 2.0, 'clock': FIRST_AMBUSH[1], 'alarm': False, 'ambush': None, 'runners': {}}


class TrafficShip:
    radius = 30

    def __init__(self, number=0, kind='trader_union', name='', pos=(0, 0), hull=1.0, shield=0.0):
        self.number = number
        self.kind = kind
        self.name = name
        self.pos = Vec2(pos)
        self.vel = Vec2()
        self.hull = self.hull_max = float(hull)
        self.shield = self.shield_max = float(shield)
        self.route = []         # [x, y, seconds to wait there], next stop first.
        self.wait = 0.0
        self.bound = ''         # Where it is going, in words.
        self.site = []          # [x, y] of the deposit a miner works.
        self.good = 'ore'
        self.amount = 0
        self.spoken = False     # It has sold to you or answered you.
        self.angle = 0.0
        self.cooldown = 0.0

    @property
    def role(self):
        return self.kind.split('_')[0]

    @property
    def faction(self):
        return self.kind.split('_')[1]

    def digging(self):
        return self.wait > 0 and bool(self.site) and self.pos.distance_to(self.site) <= DIG_RANGE

    def take_damage(self, amount):
        amount = max(0.0, amount) * ARMOUR
        absorbed = min(self.shield, amount)
        self.shield -= absorbed
        self.hull = max(0.0, self.hull - (amount - absorbed))
        return amount


def _number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def _cargo(good, amount):
    return good in SELL_PRICES and type(amount) is int and 0 <= amount <= 100


def validate_ship(raw):
    ship = restore_object(TrafficShip(), raw)
    size = WORLD_SIZE.x
    if type(ship.number) is not int or ship.kind not in KINDS or not all(isinstance(t, str) and len(t) <= 60 for t in (ship.name, ship.bound)):
        raise ValueError('Invalid traffic ship.')
    if not ship.name or type(ship.spoken) is not bool or not _cargo(ship.good, ship.amount):
        raise ValueError('Invalid traffic ship.')
    if not all(_number(v, 0, size) for v in ship.pos) or not all(_number(v, -2000, 2000) for v in ship.vel):
        raise ValueError('Invalid traffic position.')
    if not _number(ship.hull_max, 1, 10**5) or not _number(ship.hull, 0, ship.hull_max) or not _number(ship.shield_max, 0, 10**5) \
            or not _number(ship.shield, 0, ship.shield_max) or not _number(ship.wait, 0, 120) or not _number(ship.angle, -10**4, 10**4) \
            or not _number(ship.cooldown, 0, 60):
        raise ValueError('Invalid traffic condition.')
    if not isinstance(ship.route, list) or len(ship.route) > 12 or not all(
            isinstance(s, list) and len(s) == 3 and _number(s[0], 0, size) and _number(s[1], 0, size) and _number(s[2], 0, 120) for s in ship.route):
        raise ValueError('Invalid traffic route.')
    if not isinstance(ship.site, list) or len(ship.site) not in (0, 2) or not all(_number(v, 0, size) for v in ship.site):
        raise ValueError('Invalid traffic site.')
    return ship


def validate_traffic(raw, jumps):
    """The saved record and the ships in flight."""
    if not isinstance(raw, dict) or set(raw) != {*empty_traffic(), 'ships'}:
        raise ValueError('Missing or invalid traffic.')
    if not isinstance(raw['ships'], list) or len(raw['ships']) > MAX_SHIPS:
        raise ValueError('Invalid traffic ships.')
    ships = [validate_ship(s) for s in raw['ships']]
    numbers = {s.number for s in ships}
    if len(numbers) != len(ships) or len({s.name for s in ships}) != len(ships):
        raise ValueError('Duplicate traffic ships.')
    if type(raw['number']) is not int or raw['number'] < max(numbers, default=0) or type(raw['alarm']) is not bool \
            or not _number(raw['arrivals'], 0, 600) or not _number(raw['clock'], 0, 600):
        raise ValueError('Invalid traffic clocks.')
    if not isinstance(raw['wanted'], dict):
        raise ValueError('Invalid wanted list.')
    for faction, entry in raw['wanted'].items():
        if faction not in FACTIONS or not isinstance(entry, dict) or set(entry) != {'until', 'fine'} \
                or type(entry['until']) is not int or not 0 <= entry['until'] <= jumps + WANTED_JUMPS \
                or type(entry['fine']) is not int or not 0 < entry['fine'] <= MAX_FINE:
            raise ValueError('Invalid wanted list.')
    ambush = raw['ambush']
    if ambush is not None and (not isinstance(ambush, dict) or set(ambush) != {'prey', 'helped'} or type(ambush['prey']) is not int
                               or ambush['prey'] not in numbers or type(ambush['helped']) is not bool):
        raise ValueError('Invalid ambush.')
    if not isinstance(raw['runners'], dict) or len(raw['runners']) > MAX_SHIPS or not all(
            isinstance(c, list) and len(c) == 2 and _cargo(*c) for c in raw['runners'].values()):
        raise ValueError('Invalid cargo on the run.')
    record = copy.deepcopy(raw)
    del record['ships']
    return record, ships


class TrafficMixin:
    # ------------------------------------------------------------------
    # Arriving, leaving and saving
    # ------------------------------------------------------------------
    def clear_traffic(self):
        """No ships in flight; what you are wanted for stays."""
        self.traffic = {**empty_traffic(), 'wanted': getattr(self, 'traffic', empty_traffic())['wanted']}
        self.traffic_ships = []
        self.reset_traffic_flight()

    def reset_traffic_flight(self):
        """Forget everything about traffic that is not saved."""
        self.traffic_shots = []
        self.engaged = WeakSet()          # Hostiles that you, your wing or your turrets have hit.
        self.patrol_kills = WeakSet()     # Hostiles that patrols destroyed on their own: no loot or credit for you.
        self.hail_ship = None
        self.traffic_rng = random.Random(f'traffic:{self.systems[self.current_system].seed}:{self.sector_activity["jumps"]}:{self.traffic["number"]}')

    def traffic_record(self):
        return {**copy.deepcopy(self.traffic), 'ships': [object_data(s) for s in self.traffic_ships]}

    def start_traffic(self):
        """Fill the system you have just arrived in with ships already on their way."""
        self.clear_traffic()
        rng = self.traffic_rng
        self.traffic['clock'] = rng.uniform(*FIRST_AMBUSH)
        self.traffic['arrivals'] = rng.uniform(*ARRIVAL_GAP)
        for role, count in self.traffic_plan().items():
            for _ in range(count):
                self.add_traffic_ship(role, underway=True)
        local = self.local_faction()
        if local in self.traffic['wanted']:
            self.notify(f'{FACTIONS[local]["name"]} runs this area, and you are wanted. Its patrols will attack you.', 6, RED)

    def leave_traffic(self):
        """Before you jump: hunters, runners and patrols after you do not wait for your return."""
        self.enemies = [e for e in self.enemies if not civilian(e.kind) and not e.name.startswith(HUNT_TAG)]
        self.clear_traffic()

    def tick_traffic(self):
        """On every jump: factions stop looking for you after a while."""
        jumps = self.sector_activity['jumps']
        for faction in [f for f, entry in self.traffic['wanted'].items() if jumps >= entry['until']]:
            del self.traffic['wanted'][faction]
            self.notify(f'{FACTIONS[faction]["name"]} is no longer looking for you.', 5, GREEN)

    # ------------------------------------------------------------------
    # Who flies where
    # ------------------------------------------------------------------
    def traffic_plan(self):
        """How many ships of each role belong in this system now."""
        system = self.systems[self.current_system]
        level = self.system_unrest(self.current_system)[0]
        column = 0 if system.has_station else 1
        plan = {'trader': TRADERS[column][level], 'miner': MINERS[column][level] if self.mining_spots() else 0, 'patrol': PATROLS[column][level]}
        if self.local_faction() in self.traffic['wanted']:
            plan['patrol'] += 1
        if self.traffic['alarm']:       # Word gets around.
            plan['trader'] = plan['miner'] = 0
        return plan

    def local_faction(self):
        return self.station_faction(self.territory_station(self.systems[self.current_system].system_id).system_id)

    def mining_spots(self):
        return [p for p in self.pois if not p.resolved and (p.resource_kind == 'mining' or p.type == 'Asteroid Field')]

    def lanes(self):
        """[(point at the edge of the system, name of the system it leads to)] for the nearest systems."""
        here = self.systems[self.current_system]
        others = sorted((s for s in self.systems if s is not here), key=lambda s: math.hypot(s.x - here.x, s.y - here.y))[:LANES]
        centre, reach = WORLD_SIZE / 2, WORLD_SIZE.x / 2 - EDGE
        lanes = []
        for system in others:
            way = Vec2(system.x - here.x, system.y - here.y)
            lanes.append((centre + way * (reach / max(abs(way.x), abs(way.y), 1)), system.name))
        return lanes

    def traffic_name(self):
        taken = {s.name for s in self.traffic_ships} | {e.name for e in self.enemies} | set(self.traffic['runners'])
        names = [f'{a} {b}' for a in FIRST for b in LAST]
        return self.traffic_rng.choice([n for n in names if n not in taken])

    def add_traffic_ship(self, role, underway=False):
        """A new ship at the start of its route, or somewhere along it. None when there is no room or work for it."""
        if len(self.traffic_ships) >= MAX_SHIPS:
            return None
        rng, system = self.traffic_rng, self.systems[self.current_system]
        local = self.local_faction()
        faction = local if role == 'patrol' or rng.random() < LOCAL_SHARE else rng.choice(sorted(FACTIONS))
        centre = WORLD_SIZE / 2
        hub = centre + Vec2(rng.uniform(150, 190), 0).rotate(rng.uniform(0, 360))
        place = f'{system.name} station' if system.has_station else 'the jump beacon'
        scale = 1 + HULL_STEP * (system.difficulty - 1)
        self.traffic['number'] += 1
        ship = TrafficShip(self.traffic['number'], f'{role}_{faction}', self.traffic_name(), hub, ROLES[role]['hull'] * scale, ROLES[role]['shield'] * scale)
        ship.good = 'ore' if role == 'miner' else rng.choice(sorted(CARGO))
        ship.amount = 0 if role == 'patrol' else rng.randint(*CARGO[ship.good])
        if role == 'trader':
            (start, _), (end, bound) = rng.sample(self.lanes(), 2)
            ship.pos = Vec2(start)
            ship.route = [[hub.x, hub.y, STATION_STOP if system.has_station else BEACON_STOP], [end.x, end.y, 0.0]]
            ship.bound = f'{bound}, calling at {place}'
        elif role == 'miner':
            spots = self.mining_spots()
            if not spots:
                return None
            spot = rng.choice(spots)
            side = centre - spot.pos
            stand = spot.pos + (side.normalize() if side.length_squared() > 1 else Vec2(1, 0)) * (DIG_RANGE - 25)
            home = hub if system.has_station else Vec2(rng.choice(self.lanes())[0])
            ship.pos = Vec2(home)
            ship.site = [spot.pos.x, spot.pos.y]
            ship.route = [[stand.x, stand.y, DIG_TIME], [home.x, home.y, 0.0]]
            ship.bound = 'a deposit in this system'
            ship.amount = 0
        else:
            turn = rng.choice((-1, 1)) * 72
            heading = rng.uniform(0, 360)
            loop = [centre + Vec2(rng.uniform(700, 1500), 0).rotate(heading + turn * i) for i in range(5)]
            ship.route = [[p.x, p.y, 0.0] for p in loop] + [[hub.x, hub.y, 0.0]]
            ship.bound = f'on patrol around {place}'
        if underway:
            self.advance_ship(ship, rng)
        first = Vec2(ship.route[0][:2]) - ship.pos
        ship.angle = math.degrees(math.atan2(first.y, first.x))
        self.traffic_ships.append(ship)
        return ship

    def advance_ship(self, ship, rng):
        """Put a new ship part of the way along its route, sometimes past its first stop."""
        if len(ship.route) > 1 and rng.random() < .4:
            ship.pos = Vec2(ship.route.pop(0)[:2])
            if ship.role == 'miner':
                ship.amount = rng.randint(*CARGO['ore'])
        ship.pos = ship.pos.lerp(Vec2(ship.route[0][:2]), rng.uniform(.1, .75))

    # ------------------------------------------------------------------
    # Every flight frame
    # ------------------------------------------------------------------
    def update_traffic(self, dt):
        """After shots have hit you and your wing, before destroyed hostiles are counted."""
        self.traffic_arrivals(dt)
        for ship in self.traffic_ships:
            self.fly_ship(ship, dt)
        self.update_patrol_shots(dt)
        self.hit_traffic()
        self.lose_traffic()
        self.traffic_ships = [s for s in self.traffic_ships if s.route or s.wait > 0]
        self.update_ambush(dt)
        self.update_runners()
        self.watch_for_wanted()
        self.update_smuggling(dt)

    def traffic_arrivals(self, dt):
        self.traffic['arrivals'] = max(0.0, self.traffic['arrivals'] - dt)
        if self.traffic['arrivals'] > 0:
            return
        self.traffic['arrivals'] = self.traffic_rng.uniform(*ARRIVAL_GAP)
        roles = [s.role for s in self.traffic_ships] + [civilian(e.kind) for e in self.enemies]
        short = [role for role, count in self.traffic_plan().items() if roles.count(role) < count]
        if short:
            ship = self.add_traffic_ship(self.traffic_rng.choice(short))
            if ship and ship.pos.distance_to(self.player.pos) < 1100 and ship.role == 'trader':
                self.fx.arrival(ship.pos)

    def fly_ship(self, ship, dt):
        ship.cooldown = max(0.0, ship.cooldown - dt)
        ship.shield = min(ship.shield_max, ship.shield + 3 * dt)
        speed = ROLES[ship.role]['speed'] * (CRIPPLED_SPEED if self.own_freighter(ship) else HUNTED_SPEED if ship is self.prey() else 1)
        target = self.patrol_target(ship) if ship.role == 'patrol' else None
        if target is not None:
            gap = target.pos - ship.pos
            way = gap.normalize() if gap.length_squared() > 1 else Vec2(1, 0)
            desired = way * speed if gap.length() > PATROL_RANGE * .7 else way.rotate(80) * speed * .7
            if gap.length() <= PATROL_RANGE and ship.cooldown <= 0:
                self.patrol_fire(ship, target)
        elif ship.wait > 0:
            ship.wait = max(0.0, ship.wait - dt)
            desired = Vec2()
            if ship.site and not ship.wait and ship.pos.distance_to(ship.site) <= DIG_RANGE:
                ship.amount = self.traffic_rng.randint(*CARGO['ore'])
                ship.bound = f'{self.systems[self.current_system].name} station' if self.systems[self.current_system].has_station else 'home'
        elif ship.route:
            goal = Vec2(ship.route[0][:2])
            gap = goal - ship.pos
            if gap.length() < 22:
                ship.wait = ship.route.pop(0)[2]
                if ship.role == 'trader' and ship.route:
                    ship.bound = ship.bound.split(',')[0]
            aim = self.steer_clear(ship, goal) - ship.pos
            desired = aim.normalize() * min(speed, 25 + gap.length()) if aim.length_squared() > 1 else Vec2()
        else:
            desired = Vec2()
        if target is None and ship is self.inspector():
            desired = self.pursue(ship)
        ship.vel = ship.vel.lerp(desired, min(1.0, dt * 2))
        ship.pos += ship.vel * dt
        ship.pos.update(clamp(ship.pos.x, 40, WORLD_SIZE.x - 40), clamp(ship.pos.y, 40, WORLD_SIZE.y - 40))
        facing = target.pos - ship.pos if target is not None else ship.vel
        if ship.digging():
            facing = Vec2(ship.site) - ship.pos
        if facing.length() > 6:
            turn = (math.degrees(math.atan2(facing.y, facing.x)) - ship.angle + 180) % 360 - 180
            ship.angle = (ship.angle + clamp(turn, -160 * dt, 160 * dt)) % 360

    # ------------------------------------------------------------------
    # Fighting
    # ------------------------------------------------------------------
    def patrol_target(self, ship):
        """The nearest hostile in reach that is hunting traffic or fighting you."""
        foes = [e for e in self.enemies if e.alive and not e.cloaked and not civilian(e.kind) and e.pos.distance_to(ship.pos) <= PATROL_REACH
                and (e.name.startswith(HUNT_TAG) or e.pos.distance_to(self.player.pos) < 1100)]
        return min(foes, key=lambda e: e.pos.distance_to(ship.pos), default=None)

    def patrol_fire(self, ship, target):
        aim = target.pos + target.vel * (target.pos.distance_to(ship.pos) / SHOT_SPEED) * .8 - ship.pos
        if aim.length_squared() < 1:
            return
        aim = aim.normalize().rotate(self.traffic_rng.uniform(-3, 3))
        damage = PATROL_DAMAGE * (1 + .25 * (self.systems[self.current_system].difficulty - 1))
        self.traffic_shots.append(Projectile(ship.pos + aim * 34, aim * SHOT_SPEED, damage, 'traffic', SHOT_COLOR, PATROL_RANGE / SHOT_SPEED, 3, 'pulse_laser'))
        ship.cooldown = PATROL_DELAY * self.traffic_rng.uniform(.9, 1.2)
        self.play_sound('laser', ship.pos)

    def update_patrol_shots(self, dt):
        for shot in self.traffic_shots:
            shot.update(dt)
            enemy = next((e for e in self.enemies if e.alive and not civilian(e.kind) and shot.pos.distance_to(e.pos) < e.radius + shot.radius), None)
            if enemy is None:
                continue
            enemy.take_damage(shot.damage, shot.vel)
            shot.life = 0
            self.fx.impact(shot.pos, shot.color, .8)
            if not enemy.alive and enemy not in self.engaged:
                self.patrol_kills.add(enemy)
        self.traffic_shots = [s for s in self.traffic_shots if s.life > 0]

    def note_engaged(self, enemy):
        """You, your wing or your turrets hit this hostile."""
        self.engaged.add(enemy)
        if self.traffic['ambush'] and enemy.name.startswith(HUNT_TAG):
            self.traffic['ambush']['helped'] = True

    def traffic_target(self, enemy, target):
        """Hunters go for their prey. A hostile fighting you turns on traffic that gets in its way."""
        if civilian(enemy.kind) or enemy.boss:
            return target
        if enemy.name.startswith(HUNT_TAG):
            prey = self.prey()
            busy = enemy in self.engaged and enemy.pos.distance_to(target.pos) < STRAY_REACH
            return target if prey is None or busy else prey
        gap = enemy.pos.distance_to(target.pos)
        if target is not self.player or gap > 1100:
            return target
        near = min(self.traffic_ships, key=lambda s: enemy.pos.distance_to(s.pos), default=None)
        return near if near and enemy.pos.distance_to(near.pos) < min(gap, STRAY_REACH) else target

    def hit_traffic(self):
        """Hostile fire that reaches a civilian ship."""
        scale = self.hostile_damage_scale()
        for shot in self.projectiles:
            if shot.owner != 'enemy' or shot.life <= 0 or civilian(shot.source):
                continue
            ship = next((s for s in self.traffic_ships if shot.pos.distance_to(s.pos) < s.radius + shot.radius), None)
            if ship is None:
                continue
            if ship.shield > 0:
                self.fx.shield_hit(ship.pos, shot.pos, 44, ship.vel)
            self.fx.impact(shot.pos, shot.color)
            ship.take_damage(shot.damage * scale)
            shot.life = 0
        self.projectiles = [p for p in self.projectiles if p.life > 0]

    def lose_traffic(self):
        for ship in [s for s in self.traffic_ships if s.hull <= 0]:
            mine = self.own_freighter(ship)
            self.traffic_ships.remove(ship)
            self.fx.explosion(ship.pos, 40, engine_color(ship.kind))
            self.play_sound('explosion', ship.pos)
            self.spill_cargo(ship.pos, ship.good, ship.amount // 2)
            if self.traffic['ambush'] and self.traffic['ambush']['prey'] == ship.number:
                self.traffic['ambush'] = None
                if mine:
                    self.freighter_lost(mine)
                    continue
                self.notify(f'The {ship.name} was destroyed.' + (' Some of its cargo is adrift.' if ship.amount > 1 else ''), 5, RED)
                self.post_news('unrest', f'Hostiles destroyed the {FACTIONS[ship.faction]["short"]} {ship.role} {ship.name} in {self.systems[self.current_system].name}.')

    def spill_cargo(self, pos, good, amount):
        rng = self.traffic_rng
        while amount > 0:
            part = min(amount, rng.randint(3, 6))
            amount -= part
            self.loot.append(Loot(good, part, Vec2(pos) + Vec2(rng.uniform(20, 60), 0).rotate(rng.uniform(0, 360)), 'uncommon' if 'parts' in good else 'common',
                                  Vec2(rng.uniform(10, 45), 0).rotate(rng.uniform(0, 360))))

    # ------------------------------------------------------------------
    # Ambushes
    # ------------------------------------------------------------------
    def prey(self):
        """The ship under attack, or None."""
        ambush = self.traffic['ambush']
        return next((s for s in self.traffic_ships if s.number == ambush['prey']), None) if ambush else None

    def hunters(self):
        return [e for e in self.enemies if e.alive and e.name.startswith(HUNT_TAG)]

    def busy_skies(self):
        """Whether something else already needs you here."""
        _, terms = self.active_freighter()
        battle = self.offensive()
        here = self.systems[self.current_system].system_id
        return (self.first_flight_active() or self.finale['active'] or self.raid_active() or terms is not None and terms['state'] == 'moving'
                or battle is not None and battle['side'] is not None and battle['station'] == here
                or any(record['groups'] for _, record, _, _ in self.story_steps_here('guard'))
                or any(e.alive and e.boss and e.pos.distance_to(self.player.pos) < 1500 for e in self.enemies)
                or len(self.enemies) > 18)

    def update_ambush(self, dt):
        if self.traffic['ambush']:
            prey = self.prey()
            if prey is None:
                self.end_ambush('It got away.')
            elif not self.hunters():
                self.end_ambush('It is safe.', prey)
            return
        self.enemies = [e for e in self.enemies if not e.name.startswith(HUNT_TAG) or e.pos.distance_to(self.player.pos) < HUNTER_LEAVES]
        self.traffic['clock'] = max(0.0, self.traffic['clock'] - dt)
        if self.traffic['clock'] <= 0:
            self.traffic['clock'] = self.traffic_rng.uniform(*AMBUSH_GAP) if self.start_ambush() else AMBUSH_RETRY

    def distance_left(self, ship):
        points = [ship.pos] + [Vec2(s[:2]) for s in ship.route]
        return sum(a.distance_to(b) for a, b in zip(points, points[1:]))

    def start_ambush(self):
        """Hostiles set on a trader or miner within your reach. True when they did."""
        low, high = AMBUSH_REACH
        if self.busy_skies() or self.hunters():
            return False
        choices = [s for s in self.traffic_ships if s.role != 'patrol' and s.wait <= 0 and low <= s.pos.distance_to(self.player.pos) <= high
                   and self.distance_left(s) >= AMBUSH_LEFT and s.pos.distance_to(WORLD_SIZE / 2) > 700]
        if not choices:
            return False
        prey = min(choices, key=lambda s: s.pos.distance_to(self.player.pos))
        self.send_hunters(prey, f'Distress call: the {prey.name} is under attack')
        return True

    def send_hunters(self, prey, call):
        from game_data import ENEMY_STATS
        rng, system = self.traffic_rng, self.systems[self.current_system]
        self.traffic['ambush'] = {'prey': prey.number, 'helped': False}
        heading = rng.uniform(0, 360)
        for i in range(2 + (system.difficulty >= 4)):
            spot = prey.pos + Vec2(rng.uniform(*HUNT_OFFSET), 0).rotate(heading + i * 40)
            spot.update(clamp(spot.x, 60, WORLD_SIZE.x - 60), clamp(spot.y, 60, WORLD_SIZE.y - 60))
            kind = self.enemy_for_system(system, rng)
            if kind == 'cult_minelayer':      # Its mines only catch your ship.
                kind = 'cult_beamship'
            self.spawn_enemy(kind, spot, max(1, system.difficulty - 1), elite=False)
            self.enemies[-1].name = HUNT_TAG + ENEMY_STATS[kind]['name']
        self.play_sound('alarm')
        self.notify(f'{call} {self.bearing_to(prey.pos)}. Follow the orange marker to help.', 7, ALARM_COLOR)

    def bearing_to(self, pos):
        offset = Vec2(pos) - self.player.pos
        names = ('east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east')
        return f'{int(offset.length())} m {names[round(math.degrees(math.atan2(offset.y, offset.x)) / 45) % 8]}'

    def end_ambush(self, how, prey=None):
        helped = self.traffic['ambush']['helped']
        self.traffic['ambush'] = None
        mine = next((f for f, e in self.freighters['fleet'].items() if e['raid'] and e['raid']['active']), '')
        if mine and (prey is None or self.own_freighter(prey)):
            self.freighter_saved(mine, helped)
            return
        if prey is None:
            self.notify('The ship under attack reached safety.', 4, CYAN)
            return
        if not helped:
            self.notify(f'The attack on the {prey.name} is over. {how}', 4, CYAN)
            return
        difficulty = self.systems[self.current_system].difficulty
        reward = 60 + 40 * difficulty
        self.player.credits += reward
        self.record_stat('credits_earned', reward, check=False)
        self.record_stat('rescues')
        self.play_sound('reward')
        self.floaters.append(FloatingText('Thank you!', Vec2(prey.pos), GREEN, 2.0))
        self.change_reputation(prey.faction, RESCUE_STANDING, f'Saved the {prey.name}')
        self.notify(f'You saved the {prey.name}. {FACTIONS[prey.faction]["name"]} pays {reward} credits.', 5, GREEN)
        self.post_news('battle', f'An independent pilot saved the {FACTIONS[prey.faction]["short"]} {prey.role} {prey.name} in {self.systems[self.current_system].name}.')

    # ------------------------------------------------------------------
    # Hailing
    # ------------------------------------------------------------------
    def ship_in_reach(self, chosen=False):
        """The traffic ship Interact would hail: your selected one, or the nearest unless chosen is set."""
        near = [s for s in self.traffic_ships if s.pos.distance_to(self.player.pos) <= HAIL_RANGE]
        if self.target and self.target[0] == 'traffic' and any(s is self.target[1] for s in near):
            return self.target[1]
        return None if chosen else min(near, key=lambda s: s.pos.distance_to(self.player.pos), default=None)

    def open_hail(self, ship):
        self.hail_ship = ship
        self.stop_extraction()
        self.open_menu('hail')

    def hail_problem(self, ship):
        """Why this crew will not deal with you, or ''."""
        name = FACTIONS[ship.faction]['name']
        if ship.faction in self.traffic['wanted']:
            return f'You are wanted by {name}. The crew will not talk to you.'
        if tier(self.reputation['standings'][ship.faction])[1] == 'Disfavored':
            return f'{name} distrusts you. The crew will not talk to you.'
        if self.own_freighter(ship):
            return 'This is your own freighter.'
        if ship is self.prey():
            return 'They are under attack and have no time to talk.'
        return ''

    def ship_offer(self, ship):
        """Units you can buy from this ship now."""
        space = math.floor(self.player.stats['cargo_max'] - self.player.cargo_used)
        return max(0, min(ship.amount, self.player.credits // SELL_PRICES[ship.good], space))

    def buy_from_ship(self):
        ship = self.hail_ship
        count = self.ship_offer(ship)
        if self.hail_problem(ship) or ship.role == 'patrol' or count <= 0:
            return False
        ship.amount -= count
        ship.spoken = True
        self.player.credits -= count * SELL_PRICES[ship.good]
        self.player.inventory[ship.good] = self.player.inventory.get(ship.good, 0) + count
        self.player.recalculate_stats()
        self.record_stat('goods_bought', count)
        self.notify(f'Bought {count} {ship.good.replace("_", " ")} for {count * SELL_PRICES[ship.good]} credits.', 3, GREEN)
        return True

    def ask_patrol(self):
        """A patrol marks the nearest site you have not found yet."""
        ship = self.hail_ship
        if ship.role != 'patrol' or ship.spoken or self.hail_problem(ship):
            return False
        ship.spoken = True
        self.open_menu('flight')
        poi = self.mark_hidden_site()
        if poi is None:
            self.notify('Patrol: "Nothing out there that you have not found already."', 4, CYAN)
            return True
        self.notify(f'Patrol: "We passed {poi.name}, {self.bearing_to(poi.pos)}. It is on your map now."', 5, GREEN)
        return True

    def mark_hidden_site(self):
        """Put the nearest site you have not found on your map. Returns it, or None."""
        hidden = [p for p in self.pois if not p.discovered and not p.boss_kind and not p.story_id]
        poi = min(hidden, key=lambda p: p.pos.distance_to(self.player.pos), default=None)
        if poi:
            poi.discovered = True
        return poi

    # ------------------------------------------------------------------
    # Piracy
    # ------------------------------------------------------------------
    def request_robbery(self):
        ship = self.hail_ship
        faction = FACTIONS[ship.faction]['name']
        self.ask('Demand its cargo?', f'Piracy costs {-ROB_STANDING} {faction} standing. Its patrols attack you for {WANTED_JUMPS} jumps, or until you '
                 f'pay a fine of {self.fine_owed(ship.faction) + FINE} credits at a station.',
                 lambda: self.rob_ship(ship))

    def rob_ship(self, ship):
        if ship not in self.traffic_ships or ship.role == 'patrol' or ship.amount <= 0 or self.own_freighter(ship):
            return False
        self.open_menu('flight')
        self.traffic['alarm'] = True
        self.record_stat('robberies')
        self.change_reputation(ship.faction, ROB_STANDING, f'Robbed the {ship.name}')
        self.post_news('unrest', f'Piracy in {self.systems[self.current_system].name}: the {FACTIONS[ship.faction]["short"]} {ship.role} {ship.name} was robbed.')
        self.make_wanted(ship.faction, FINE)
        if self.traffic_rng.random() < GIVE_IN_CHANCE:
            self.give_in(ship)
        else:
            self.traffic['runners'][ship.name] = [ship.good, ship.amount]
            self.target = ('enemy', self.turn_hostile(ship))
            self.notify(f'The {ship.name} is running! Damage it to half its hull and it gives up the cargo.', 6, ALARM_COLOR)
        self.autosave('piracy')
        return True

    def give_in(self, ship):
        self.spill_cargo(ship.pos, ship.good, ship.amount)
        ship.amount = 0
        self.notify(f'The {ship.name} drops its cargo and leaves.', 5, YELLOW)

    def fine_owed(self, faction):
        entry = self.traffic['wanted'].get(faction)
        return entry['fine'] if entry else 0

    def make_wanted(self, faction, fine):
        fresh = faction not in self.traffic['wanted']
        self.traffic['wanted'][faction] = {'until': self.sector_activity['jumps'] + WANTED_JUMPS, 'fine': min(MAX_FINE, self.fine_owed(faction) + fine)}
        if fresh:
            self.notify(f'You are wanted by {FACTIONS[faction]["name"]}.', 6, RED)

    def turn_hostile(self, ship):
        """Swap a traffic ship for a hostile one that you can fight."""
        enemy = self.scale_hostile(self.enemy_factory(ship.kind, ship.pos, max(1, self.systems[self.current_system].difficulty - 1)))
        enemy.name = ship.name
        enemy.vel = Vec2(ship.vel)
        enemy.hull *= ship.hull / ship.hull_max
        enemy.angle = ship.angle
        self.traffic_ships = [s for s in self.traffic_ships if s is not ship]
        self.enemies.append(enemy)
        return enemy

    def turn_civil(self, enemy, good='ore', amount=0):
        """The opposite: a ship that has stopped fighting or fleeing heads for the nearest way out."""
        self.enemies = [e for e in self.enemies if e is not enemy]
        ways = [lane[0] for lane in self.lanes()]
        away = max(ways, key=lambda w: (Vec2(w) - enemy.pos).normalize().dot((enemy.pos - self.player.pos).normalize())
                   if w != enemy.pos and enemy.pos != self.player.pos else 0)
        self.traffic['number'] += 1
        ship = TrafficShip(self.traffic['number'], enemy.kind, enemy.name, enemy.pos, enemy.hull_max, enemy.shield_max)
        ship.hull = max(1.0, min(enemy.hull_max, enemy.hull))
        ship.shield = max(0.0, min(enemy.shield_max, enemy.shield))
        ship.vel, ship.angle = Vec2(enemy.vel), enemy.angle % 360
        ship.good, ship.amount, ship.spoken = good, amount, True
        ship.route, ship.bound = [[away.x, away.y, 0.0]], 'the next system'
        if len(self.traffic_ships) < MAX_SHIPS:
            self.traffic_ships.append(ship)
        return ship

    def update_runners(self):
        """Traders and miners on the run from you give up, get away or are destroyed."""
        for enemy in [e for e in self.enemies if e.alive and civilian(e.kind) in ('trader', 'miner')]:
            if enemy.goal is None:
                ways = [Vec2(lane[0]) for lane in self.lanes()]
                enemy.goal = max(ways, key=lambda w: w.distance_to(self.player.pos) - w.distance_to(enemy.pos))
            if enemy.hull <= enemy.hull_max * GIVE_IN_HULL:
                good, amount = self.traffic['runners'].pop(enemy.name, ['ore', 0])
                self.give_in(self.turn_civil(enemy, good, amount))
            elif enemy.pos.distance_to(self.player.pos) > RUN_AWAY or enemy.pos.distance_to(enemy.goal) < 60:
                self.traffic['runners'].pop(enemy.name, None)
                self.enemies = [e for e in self.enemies if e is not enemy]
                self.notify(f'The {enemy.name} got away.', 4, YELLOW)

    def civilian_destroyed(self, enemy):
        """You destroyed a runner or a patrol. True when the hostile was a civilian ship: no score or kill credit for it."""
        role = civilian(enemy.kind)
        if not role:
            return False
        faction = enemy.kind.split('_')[1]
        if role == 'patrol':
            self.change_reputation(faction, PATROL_STANDING, f'Destroyed the patrol ship {enemy.name}')
            self.make_wanted(faction, PATROL_FINE)
        else:
            good, amount = self.traffic['runners'].pop(enemy.name, ['ore', 0])
            self.spill_cargo(enemy.pos, good, amount // 2)
            self.change_reputation(faction, KILL_STANDING, f'Destroyed the {enemy.name}')
        return True

    def watch_for_wanted(self):
        """Patrols of a faction that wants you attack when they see you."""
        for ship in [s for s in self.traffic_ships if s.role == 'patrol' and s.faction in self.traffic['wanted'] and not s.spoken]:
            if ship.pos.distance_to(self.player.pos) <= WANTED_SIGHT * (NEBULA_NOTICE if self.hazard() == 'Nebula' else 1):
                self.turn_hostile(ship)
                self.notify(f'The {FACTIONS[ship.faction]["short"]} patrol {ship.name} recognizes you and attacks!', 5, RED)

    def clear_wanted(self, faction):
        """The faction stops looking for you, and its patrols here break off."""
        self.traffic['wanted'].pop(faction, None)
        for enemy in [e for e in self.enemies if e.alive and e.kind == f'patrol_{faction}']:
            self.turn_civil(enemy)

    def traffic_player_lost(self):
        """Losing your ship settles what you owe."""
        for faction in list(self.traffic['wanted']):
            self.clear_wanted(faction)
            self.notify(f'{FACTIONS[faction]["name"]} considers your debt settled.', 6, CYAN)

    def fine_problem(self, faction):
        if faction not in self.traffic['wanted']:
            return 'You are not wanted by this faction.'
        if not self.at_fitting_station():
            return 'Dock at any station to pay.'
        short = self.fine_owed(faction) - self.player.credits
        return f'Need {short} more credits.' if short > 0 else ''

    def pay_fine(self, faction):
        problem = self.fine_problem(faction)
        if problem:
            self.notify(problem, 4, YELLOW)
            return False
        fine = self.fine_owed(faction)
        self.player.credits -= fine
        self.clear_wanted(faction)
        self.autosave('fine paid')
        self.notify(f'Fine of {fine} credits paid. {FACTIONS[faction]["name"]} is no longer looking for you.', 5, GREEN)
        return True

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def traffic_detail(self, ship):
        condition = 'UNDER ATTACK' if ship is self.prey() else f'Hull {math.ceil(100 * ship.hull / ship.hull_max)}%'
        doing = 'Drilling' if ship.digging() else ship.bound[:1].upper() + ship.bound[1:] if ship.role == 'patrol' else 'Bound for ' + ship.bound
        return f'{FACTIONS[ship.faction]["short"]} {ship.role} | {condition} | {doing}'

    def traffic_color(self, ship):
        return ALARM_COLOR if ship is self.prey() else TRAFFIC_COLOR

    def traffic_line(self):
        """One line for the flight display while a ship here is under attack, or ''."""
        prey = self.prey()
        return f'The {prey.name} is under attack {self.bearing_to(prey.pos)}: {len(self.hunters())} hostiles' if prey else ''

    def draw_traffic(self):
        selected = self.target[1] if self.target and self.target[0] == 'traffic' else None
        prey = self.prey()
        for shot in self.traffic_shots:
            shot.draw(self.screen, self.camera, self.assets)
        for ship in self.traffic_ships:
            screen = ship.pos - self.camera
            if not (-90 <= screen.x <= self.screen.get_width() + 90 and -90 <= screen.y <= self.screen.get_height() + 90):
                continue
            if ship.digging():
                site = Vec2(ship.site) - self.camera
                pulse = 0 if self.settings['reduce_flashes'] else math.sin(self.fx.time * 21) * 5
                draw.line(self.screen, (255, 190, 90), screen, site + Vec2(pulse, -pulse), 2)
                draw.circle(self.screen, (255, 225, 150), site + Vec2(pulse, -pulse), 5)
            thrust = min(1.0, ship.vel.length() / ROLES[ship.role]['speed'])
            engine_glow(self.screen, screen, ship.angle, 26, 7, engine_color(ship.kind), .25 + .6 * thrust)
            mine = self.freighter(self.own_freighter(ship))
            sprite = rotate_sprite(self.assets.livery.sprite(mine['ship']) if mine else self.assets.enemies[ship.kind], ship.angle)
            self.screen.blit(sprite, sprite.get_rect(center=screen))
            if ship.hull < ship.hull_max or ship is prey:
                ratio = ship.hull / ship.hull_max
                bar = pygame.Rect(int(screen.x) - 30, int(screen.y) - 46, 60, 5)
                draw.rect(self.screen, (35, 42, 58), bar, border_radius=2)
                draw.rect(self.screen, GREEN if ratio > .5 else YELLOW if ratio > .25 else RED, (bar.x, bar.y, max(1, int(bar.w * ratio)), bar.h), border_radius=2)
            if ship is prey or ship is selected or ship.pos.distance_to(self.player.pos) <= LABEL_RANGE:
                label = self.small.render(ship.name + (' / UNDER ATTACK' if ship is prey else f' / {ROLES[ship.role]["name"]}'), True, ALARM_COLOR if ship is prey else TRAFFIC_COLOR)
                self.screen.blit(label, (int(screen.x - label.get_width() / 2), int(screen.y + 40)))

    def draw_distress_marker(self):
        """An orange arrow towards the ship under attack while it is off the screen."""
        prey = self.prey()
        if prey is None:
            return
        point, offscreen = edge_indicator(prey.pos - self.camera, self.player.pos - self.camera, pygame.Rect(28, 145, 890, 394))
        if not offscreen:
            return
        way = (prey.pos - self.player.pos).normalize()
        side = way.rotate(90)
        draw.polygon(self.screen, ALARM_COLOR, [point + way * 16, point - way * 8 + side * 10, point - way * 8 - side * 10])
        self.text(f'SOS {int(prey.pos.distance_to(self.player.pos))} m', clamp(point.x - 34, 28, 830), clamp(point.y + 14, 145, 530), 130, ALARM_COLOR, self.small)

    def menu_hail(self):
        ship = self.hail_ship
        if ship is None or ship not in self.traffic_ships:
            self.page_panel('Hail', 'That ship is out of reach.')
            self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
            return
        faction = FACTIONS[ship.faction]
        problem = self.hail_problem(ship)
        self.page_panel(ship.name, f'{faction["name"]} {ROLES[ship.role]["name"].lower()}')
        draw.rect(self.screen, CARD, (76, 130, 300, 300), border_radius=10)
        art = self.assets.enemies[ship.kind]
        art = pygame.transform.smoothscale(getattr(art, 'original', art), (260, 260))
        self.screen.blit(art, (96, 150))
        rank = tier(self.reputation['standings'][ship.faction])[1]
        doing = 'Drilling a deposit' if ship.digging() else ship.bound[:1].upper() + ship.bound[1:] if ship.role == 'patrol' else 'Bound for ' + ship.bound
        cargo = f'{ship.amount} {ship.good.replace("_", " ")}' if ship.amount else 'none'
        for i, (label, value) in enumerate((('Course', doing), ('Condition', f'Hull {math.ceil(100 * ship.hull / ship.hull_max)}%'),
                                            ('Cargo', 'Weapons and ammunition' if ship.role == 'patrol' else cargo), ('Your standing', rank))):
            draw.rect(self.screen, CARD, (396, 130 + i * 58, 802, 50), border_radius=8)
            self.text(label, 412, 142 + i * 58, 200, DIM, self.small)
            self.text(value, 620, 142 + i * 58, 566, WHITE, self.small)
        note = problem or ('"Fly safe out there."' if ship.role == 'patrol' and ship.spoken else
                           '"We know this area. Ask, and we mark something you have not found."' if ship.role == 'patrol' else
                           '"Our hold is empty."' if not ship.amount else '"We sell at the base price, without a station\'s markup."')
        self.text(note, 396, 376, 802, YELLOW if problem else CYAN, lines=2)
        if ship.role == 'patrol':
            self.button((396, 446, 802, 48), 'Ask what they have seen', self.ask_patrol, 'They mark the nearest site you have not discovered.',
                        enabled=not problem and not ship.spoken, accent=True)
        else:
            count, price = self.ship_offer(ship), SELL_PRICES[ship.good]
            best, best_price = self.best_market(ship.good)
            self.button((396, 446, 802, 48), f'Buy {count} {ship.good.replace("_", " ")} / {count * price} credits', self.buy_from_ship,
                        f'{price} credits each. {best.name} pays {best_price}.', enabled=not problem and count > 0, accent=True)
            self.button((396, 506, 802, 48), 'Demand its cargo...', self.request_robbery, 'Piracy: you see what it costs before you confirm.', enabled=ship.amount > 0)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)

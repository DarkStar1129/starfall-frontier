"""Hired wingmen: pilots who fly beside you for a signing fee and a wage per minute of flight.

Stations list three pilots for hire (the roster changes every ten jumps). The
faction running the station puts its own kind of pilot first:

* Gunner (Frontier Union): the strongest guns.
* Support (Helix Research): recharges your shields while close to you.
* Salvager (Belt Cooperative): tows loot near it over to you.

Up to two wingmen fly in formation, engage hostiles near you and draw some of
their fire. Kills earn promotion (Veteran, Ace): tougher ships, harder hits and
higher wages. A wingman whose hull fails is disabled and limps back to the
nearest station; dock anywhere to pay for their recovery. Wages are paid for
each minute of flight (time docked or in menus is free); a pilot you cannot pay
leaves.

Orders (Wingman orders key, default 4, or Flight commands) change what the wing
does until you jump, dock or load: Escort (the default: fight hostiles near
you under the stance set at the station), Attack target (everyone on your
selected hostile), Guard (stay with a freighter, site or outpost), Hold position (stay put and fight what comes in range) and
Form up (stay in formation and hold fire).

Saved state lives in ``self.wingmen`` (``validate_wingmen``); ships in flight,
their positions and their shots are rebuilt from it and never saved.
"""
import math
import random

import pygame

from combat_log import vitality
from game_data import Vec2
from objects import FloatingText, Projectile
from rendering import draw
from reputation import FACTIONS, tier
from utils import clamp, resized, rotate_sprite
from wing_tactics import GUARD_REACH
from visual_fx import engine_glow

MAX_WINGMEN = 2
ROSTER_SIZE = 3
ROSTER_JUMPS = 10
RANKS = ((0, 'Rookie'), (12, 'Veteran'), (35, 'Ace'))
RANK_POWER = (1.0, 1.25, 1.5)    # Hull, shields and damage.
RANK_FEE = (1.0, 1.8, 3.0)
RANK_WAGE = (1.0, 1.5, 2.2)
RECOVERY_SHARE = 0.3             # Of the current hire fee.
STANCES = {'engage': ('Engage', 700), 'defend': ('Defend', 380)}
LEASH = 900                      # Wingmen break off when this far from you.
REGROUP = 1400                   # ...and jump back into formation from further.
SHIELD_DELAY = 3.0
SHOT_COLOR = (120, 255, 170)
SUPPORT_RANGE = 450
SALVAGE_RANGE = 450
MAX_KILLS = 100000
WAGE_PERIOD = 60.0               # Seconds of flight per wage payment.
ORDERS = {'escort': 'Escort', 'attack': 'Attack target', 'guard': 'Guard', 'hold': 'Hold position', 'form_up': 'Form up'}
ORDER_HELP = {'escort': 'Fight hostiles near you (the stance set at a station decides how near).',
              'attack': 'Everyone attacks your selected hostile, then returns to escort.',
              'guard': 'Stay with a freighter, site or outpost within 1000 m of you and protect it.',
              'hold': 'Stay where you are now and fight whatever comes within weapon range.',
              'form_up': 'Keep formation and hold fire: slip away from a fight or save the wing.'}
ATTACK_REACH = 1300              # How far from you the wing will chase an attack target.

ROLES = {
    'gunner': dict(name='Gunner', faction='union', hull_id='viper', hull=130, shield=60, damage=8, cooldown=0.4,
                   range=600, speed=280, fee=400, wage=4,
                   desc='Twice the firepower of other pilots.'),
    'support': dict(name='Support', faction='helix', hull_id='horizon', hull=150, shield=110, damage=5, cooldown=0.5,
                    range=560, speed=270, fee=450, wage=5,
                    desc=f'Recharges your shields (3/s, {SUPPORT_RANGE} m), then the wing.'),
    'salvager': dict(name='Salvager', faction='belt', hull_id='mule', hull=180, shield=70, damage=5, cooldown=0.5,
                     range=540, speed=260, fee=350, wage=3,
                     desc=f'Tows loot within {SALVAGE_RANGE} m of it over to you.'),
}
FACTION_ROLE = {data['faction']: role for role, data in ROLES.items()}
FIRST_NAMES = ('Mara', 'Jun', 'Teo', 'Iris', 'Sol', 'Rhea', 'Ash', 'Nika', 'Ozan', 'Lena', 'Kit', 'Ravi',
               'Edda', 'Bram', 'Yara', 'Cass', 'Dov', 'Hana', 'Pell', 'Suri')
LAST_NAMES = ('Okoye', 'Varga', 'Lindqvist', 'Moreau', 'Achebe', 'Tanaka', 'Novak', 'Reyes', 'Haddad', 'Quill',
              'Brannock', 'Sato', 'Ferro', 'Kaur', 'Dunmore', 'Ilves', 'Marsh', 'Oduya', 'Petrov', 'Calder')
PILOT_KEYS = {'name', 'role', 'kills', 'hull', 'shield', 'down'}


def empty_wingmen():
    return {'pilots': [], 'stance': 'engage', 'wages_paid': 0}


def rank_index(kills):
    return max(i for i, (needed, _) in enumerate(RANKS) if kills >= needed)


def rank_name(kills):
    return RANKS[rank_index(kills)][1]


def pilot_stats(pilot):
    role, power = ROLES[pilot['role']], RANK_POWER[rank_index(pilot['kills'])]
    return {'hull_max': round(role['hull'] * power), 'shield_max': round(role['shield'] * power),
            'damage': role['damage'] * power, 'cooldown': role['cooldown'], 'range': role['range'],
            'speed': role['speed']}


def hire_fee(pilot):
    return round(ROLES[pilot['role']]['fee'] * RANK_FEE[rank_index(pilot['kills'])])


def wage(pilot):
    return round(ROLES[pilot['role']]['wage'] * RANK_WAGE[rank_index(pilot['kills'])])


def recovery_fee(pilot):
    return round(hire_fee(pilot) * RECOVERY_SHARE)


def new_pilot(name, role, rank):
    pilot = {'name': name, 'role': role, 'kills': RANKS[rank][0], 'down': False}
    stats = pilot_stats(pilot)
    pilot.update(hull=float(stats['hull_max']), shield=float(stats['shield_max']))
    return pilot


def validate_wingmen(raw):
    if not isinstance(raw, dict) or set(raw) != {'pilots', 'stance', 'wages_paid'}:
        raise ValueError('Missing or invalid wingmen.')
    if raw['stance'] not in STANCES or type(raw['wages_paid']) is not int or not 0 <= raw['wages_paid'] <= 10**9:
        raise ValueError('Invalid wingman settings.')
    pilots = raw['pilots']
    if not isinstance(pilots, list) or len(pilots) > MAX_WINGMEN:
        raise ValueError('Invalid wingman list.')
    names = set()
    for pilot in pilots:
        if not isinstance(pilot, dict) or set(pilot) != PILOT_KEYS or pilot['role'] not in ROLES:
            raise ValueError('Invalid wingman.')
        if not isinstance(pilot['name'], str) or not 0 < len(pilot['name']) <= 40 or pilot['name'] in names:
            raise ValueError('Invalid wingman name.')
        names.add(pilot['name'])
        if type(pilot['kills']) is not int or not 0 <= pilot['kills'] <= MAX_KILLS or type(pilot['down']) is not bool:
            raise ValueError('Invalid wingman record.')
        stats = pilot_stats(pilot)
        for key in ('hull', 'shield'):
            value = pilot[key]
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= stats[key + '_max']:
                raise ValueError('Invalid wingman condition.')
            pilot[key] = float(value)
        if pilot['down'] != (pilot['hull'] <= 0):
            raise ValueError('Invalid wingman condition.')
    return raw


class Wingman:
    """A hired pilot's ship in flight. Hull, shields and kills live in the saved pilot record."""

    def __init__(self, pilot, pos):
        self.pilot = pilot
        self.pos = Vec2(pos)
        self.vel = Vec2()
        self.angle = -90.0
        self.cooldown = random.uniform(0.2, 0.6)
        self.time_since_hit = 99.0
        self.target = None
        self.state = ''              # What they are doing (wing_tactics.STATE_TEXT).
        self.falling_back = False
        self.turn, self.turn_left = 1, random.uniform(1, 4)

    @property
    def hull(self):
        return self.pilot['hull']

    @property
    def shield(self):
        return self.pilot['shield']

    @property
    def name(self):
        return self.pilot['name']

    def take_damage(self, amount):
        if self.pilot['down'] or amount <= 0 or not math.isfinite(amount):
            return 0.0
        self.time_since_hit = 0.0
        absorbed = min(self.pilot['shield'], amount)
        self.pilot['shield'] -= absorbed
        self.pilot['hull'] = max(0.0, self.pilot['hull'] - (amount - absorbed))
        return amount


class WingmenMixin:
    # ------------------------------------------------------------------
    # Roster and hiring
    # ------------------------------------------------------------------
    def wingmen_station(self):
        return self.systems[self.current_system] if self.at_fitting_station() else None

    def wingman_roster(self):
        """The three pilots for hire at this station now (none away from a station)."""
        station = self.wingmen_station()
        if station is None:
            return []
        rng = random.Random(f'{self.session_id}:wingmen:{station.system_id}:{self.contract_board["jumps"] // ROSTER_JUMPS}')
        owner = self.station_faction(station.system_id)
        hired = {p['name'] for p in self.wingmen['pilots']}
        roster, taken = [], set()
        for i in range(ROSTER_SIZE):
            role = FACTION_ROLE.get(owner, 'gunner') if i == 0 else rng.choice(sorted(ROLES))
            difficulty = station.difficulty
            rank = 0 if difficulty <= 2 else (1 if rng.random() < .5 else 0) if difficulty <= 4 else (2 if rng.random() < .25 else 1)
            name = f'{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}'
            if name in hired or name in taken:
                continue
            taken.add(name)
            roster.append(new_pilot(name, role, rank))
        return roster

    def wingman_hire_price(self, pilot):
        return self.station_price(hire_fee(pilot))

    def wingman_hire_problem(self, pilot):
        station = self.wingmen_station()
        if station is None:
            return 'Dock at a station to hire pilots.'
        if self.rule_problem('lone'):
            return self.rule_problem('lone')
        if len(self.wingmen['pilots']) >= MAX_WINGMEN:
            return f'You already fly with {MAX_WINGMEN} wingmen. Dismiss one first.'
        owner = self.station_faction(station.system_id)
        if owner and tier(self.reputation['standings'][owner])[1] == 'Disfavored':
            return f'Pilots here will not fly for someone {FACTIONS[owner]["name"]} distrusts.'
        price = self.wingman_hire_price(pilot)
        if self.player.credits < price:
            return f'Need {price} credits to hire {pilot["name"]}.'
        return ''

    def request_hire_wingman(self, index):
        roster = self.wingman_roster()
        if not 0 <= index < len(roster):
            return
        pilot = roster[index]
        problem = self.wingman_hire_problem(pilot)
        if problem:
            self.notify(problem, 3, (255, 120, 120))
            return
        role = ROLES[pilot['role']]
        self.ask(f'Hire {pilot["name"]}?',
                 f'{rank_name(pilot["kills"])} {role["name"]}. Signing fee {self.wingman_hire_price(pilot)} credits, then '
                 f'{wage(pilot)} credits a minute in flight. {role["desc"]}',
                 lambda: self.hire_wingman(pilot))

    def hire_wingman(self, pilot):
        from game_data import GREEN
        if self.wingman_hire_problem(pilot):
            return False
        price = self.wingman_hire_price(pilot)
        self.player.credits -= price
        self.wingmen['pilots'].append(pilot)
        self.write_log('ship', f'{pilot["name"]} joined your wing as {ROLES[pilot["role"]]["name"].lower()}.')
        self.notify(f'{pilot["name"]} signed on as your {ROLES[pilot["role"]]["name"].lower()} for {price} credits.', 4, GREEN)
        self.play_sound('reward')
        return True

    def request_dismiss_wingman(self, index):
        if not 0 <= index < len(self.wingmen['pilots']):
            return
        pilot = self.wingmen['pilots'][index]
        self.ask(f'Dismiss {pilot["name"]}?', 'They leave your wing for good. The signing fee is not refunded.',
                 lambda: self.dismiss_wingman(pilot))

    def dismiss_wingman(self, pilot):
        from game_data import DIM
        if pilot in self.wingmen['pilots']:
            self.wingmen['pilots'].remove(pilot)
            self.wing_ships.pop(pilot['name'], None)
            self.write_log('ship', f'{pilot["name"]} left your wing after {pilot["kills"]} kills.')
            self.notify(f'{pilot["name"]} has left your wing.', 3, DIM)

    def toggle_wingman_stance(self):
        self.wingmen['stance'] = 'defend' if self.wingmen['stance'] == 'engage' else 'engage'

    def recover_wingman(self, pilot, quiet=False):
        """Pay to bring a disabled wingman back at this station."""
        from game_data import GREEN, YELLOW
        if not pilot['down'] or self.wingmen_station() is None:
            return False
        fee = self.station_price(recovery_fee(pilot))
        if self.player.credits < fee:
            if not quiet:
                self.notify(f'{pilot["name"]} needs {fee} credits of repairs before flying again.', 4, YELLOW)
            return False
        self.player.credits -= fee
        stats = pilot_stats(pilot)
        pilot.update(down=False, hull=float(stats['hull_max']), shield=float(stats['shield_max']))
        self.notify(f'{pilot["name"]} is repaired and back on your wing ({fee} credits).', 4, GREEN)
        return True

    def wingmen_docked(self):
        """Docking repairs wingmen for free; disabled ones are recovered if you can pay."""
        for pilot in self.wingmen['pilots']:
            if pilot['down']:
                self.recover_wingman(pilot)
            else:
                stats = pilot_stats(pilot)
                pilot.update(hull=float(stats['hull_max']), shield=float(stats['shield_max']))
        self.reset_wingmen_flight()

    def wingmen_wages(self):
        return sum(wage(p) for p in self.wingmen['pilots'])

    def pay_wingmen(self):
        """One minute's wages, after each minute of flight. Pilots you cannot pay leave."""
        from game_data import YELLOW
        paid = 0
        for pilot in list(self.wingmen['pilots']):
            due = wage(pilot)
            if self.player.credits >= due:
                self.player.credits -= due
                paid += due
            else:
                self.wingmen['pilots'].remove(pilot)
                self.wing_ships.pop(pilot['name'], None)
                self.notify(f'{pilot["name"]} left your wing: you could not pay their {due} credit wage.', 5, YELLOW)
        self.wingmen['wages_paid'] = min(10**9, self.wingmen['wages_paid'] + paid)
        return paid

    def tick_wages(self, dt):
        if not self.wingmen['pilots']:
            self.wage_clock = 0.0
            return
        self.wage_clock += dt
        while self.wage_clock >= WAGE_PERIOD:
            self.wage_clock -= WAGE_PERIOD
            self.pay_wingmen()

    # ------------------------------------------------------------------
    # Orders
    # ------------------------------------------------------------------
    def selected_hostile(self):
        contact = self.selected_contact()
        if contact is not None and contact.kind == 'enemy' and getattr(contact.obj, 'alive', False):
            return contact.obj
        return None

    def order_problem(self, order):
        if not any(not p['down'] for p in self.wingmen['pilots']):
            return 'No wingmen flying with you. Hire pilots at a station (Wingmen [9]).'
        if order == 'attack' and self.selected_hostile() is None:
            return 'Select a hostile first (right-click it or use Nearest hostile).'
        if order == 'guard':
            return self.guard_problem()
        return ''

    def give_wing_order(self, order, quiet=False):
        from game_data import CYAN, YELLOW
        problem = self.order_problem(order)
        if problem:
            if not quiet:
                self.notify(problem, 3, YELLOW)
            return False
        self.wing_order = order
        self.wing_attack = self.selected_hostile() if order == 'attack' else None
        self.wing_holds = {}
        if order == 'hold':
            self.wing_holds = {ship.name: Vec2(ship.pos) for _, ship in self.active_wingmen()}
        if not quiet:
            detail = f': {self.wing_attack.name}' if order == 'attack' else f' {self.wing_ward()[0]}' if order == 'guard' else ''
            self.notify(f'Wing order: {ORDERS[order]}{detail}.', 2.5, CYAN)
        return True

    def order_from_menu(self, order):
        if self.give_wing_order(order):
            self.open_menu('flight')

    def cycle_wing_order(self):
        """The Wingman orders key: Escort, Attack target (when a hostile is selected), Guard (when
        there is something to guard), Hold position, Form up."""
        order = list(ORDERS)
        start = order.index(self.wing_order)
        for step in range(1, len(order) + 1):
            candidate = order[(start + step) % len(order)]
            if not self.order_problem(candidate):
                return self.give_wing_order(candidate)
        return self.give_wing_order('escort')     # Explains why there is nobody to order.

    def wing_order_label(self):
        if self.wing_order == 'attack' and self.wing_attack is not None:
            return f'Attack {self.wing_attack.name}'
        return ORDERS[self.wing_order]

    # ------------------------------------------------------------------
    # Flight
    # ------------------------------------------------------------------
    def formation_point(self, slot):
        # Behind you relative to where you fly, not where you aim, so the wing does not swing with the cursor.
        if self.player.vel.length() > 40:
            self.wing_heading = math.degrees(math.atan2(self.player.vel.y, self.player.vel.x))
        return self.player.pos + Vec2(-85, (-90, 90)[slot % 2]).rotate(self.wing_heading)

    def active_wingmen(self):
        ships = []
        for slot, pilot in enumerate(self.wingmen['pilots']):
            if pilot['down']:
                continue
            ship = self.wing_ships.get(pilot['name'])
            if ship is None or ship.pilot is not pilot:
                ship = self.wing_ships[pilot['name']] = Wingman(pilot, self.formation_point(slot))
            ships.append((slot, ship))
        return ships

    def enemy_target(self, enemy):
        """Hostiles go after whichever is closest: you, an escorted freighter, a wingman, a raided outpost, a guarded site
        or civilian traffic."""
        target = self.escort_target(enemy)
        best = math.inf if target is self.player and self.hidden() else enemy.pos.distance_to(target.pos)
        for _, ship in self.active_wingmen():
            gap = enemy.pos.distance_to(ship.pos)
            if gap < best and gap < 900:
                target, best = ship, gap
        target = self.traffic_target(enemy, self.story_target(enemy, self.raid_target(enemy, target)))
        return self.ability_target(enemy, target)

    def wingman_pick_target(self, ship):
        if self.wing_order == 'form_up':
            return None
        if self.wing_order == 'attack':
            return self.wing_attack
        if self.wing_order == 'hold':
            reach, centre = pilot_stats(ship.pilot)['range'], ship.pos
        elif self.wing_order == 'guard' and self.wing_ward():
            reach, centre = GUARD_REACH, self.wing_ward()[1]
        else:
            reach, centre = STANCES[self.wingmen['stance']][1], self.player.pos
        return self.pick_wing_target(ship, reach, centre)

    def check_attack_order(self):
        """An attack order ends when its target is destroyed, lost or too far away; a guard order when there is nothing to guard."""
        from game_data import CYAN
        if self.wing_order == 'guard' and self.guard_problem():
            self.wing_order = 'escort'
            self.notify(f'Wing: {"too far from it to guard" if self.wing_ward() else "nothing left to guard"}. Back to escort.', 2.5, CYAN)
        if self.wing_order != 'attack':
            return
        target = self.wing_attack
        if target is None or not target.alive or target not in self.enemies:
            self.wing_order, self.wing_attack = 'escort', None
            self.notify('Wing: target down. Back to escort.', 2.5, CYAN)
        elif target.pos.distance_to(self.player.pos) > ATTACK_REACH:
            self.wing_order, self.wing_attack = 'escort', None
            self.notify('Wing: target out of reach. Back to escort.', 2.5, CYAN)

    def update_wingmen(self, dt):
        from game_data import ORANGE, WORLD_H, WORLD_W
        alive = self.player.hull > 0
        self.tick_wages(dt)
        self.check_attack_order()
        order = self.wing_order
        for slot, ship in self.active_wingmen():
            pilot, stats = ship.pilot, pilot_stats(ship.pilot)
            ship.time_since_hit += dt
            ship.cooldown = max(0.0, ship.cooldown - dt)
            if order not in ('hold', 'guard') and ship.pos.distance_to(self.player.pos) > REGROUP:
                ship.pos, ship.vel = self.formation_point(slot), Vec2()
            target = self.wingman_pick_target(ship) if alive else None
            if target is not None and order == 'escort' and ship.pos.distance_to(self.escort_ward() or self.player.pos) > LEASH:
                target = None
            ship.target = target
            goal = self.steer_clear(ship, self.wing_goal(ship, slot, stats, target, dt))
            speed = max(stats['speed'], self.player.stats['speed'] * (1.3 if order == 'form_up' else 1.15))
            gap = goal - ship.pos
            desired = gap.normalize() * min(speed, gap.length() * 2.5) if gap.length() > 6 else Vec2()
            ship.vel = ship.vel.lerp(desired, min(1.0, dt * 3.0))
            ship.pos += ship.vel * dt
            ship.pos.x = clamp(ship.pos.x, 40, WORLD_W - 40)
            ship.pos.y = clamp(ship.pos.y, 40, WORLD_H - 40)
            facing = (target.pos - ship.pos) if target is not None else ship.vel
            if facing.length_squared() > 1:
                ship.angle = math.degrees(math.atan2(facing.y, facing.x))
            if target is not None and ship.falling_back and ship.pos.distance_to(target.pos) > stats['range']:
                ship.target = None
            if ship.time_since_hit > SHIELD_DELAY:
                pilot['shield'] = min(stats['shield_max'], pilot['shield'] + 5 * dt)
            if target is not None and ship.cooldown <= 0 and ship.pos.distance_to(target.pos) <= stats['range']:
                self.wingman_fire(ship, target, stats)
            role = pilot['role']
            if alive and role == 'support' and ship.pos.distance_to(self.player.pos) <= SUPPORT_RANGE:
                self.player.shield = min(self.player.stats['shield_max'],
                                         self.player.shield + 3 * dt * RANK_POWER[rank_index(pilot['kills'])])
            if alive and role == 'support':
                self.mend_wing(ship, RANK_POWER[rank_index(pilot['kills'])], dt)
            if alive and role == 'salvager':
                for item in self.loot:
                    to_player = self.player.pos - item.pos
                    if item.pos.distance_to(ship.pos) <= SALVAGE_RANGE and to_player.length_squared() > 1:
                        item.vel += to_player.normalize() * 270 * dt
        self.update_wing_shots(dt)
        # Hostile fire that reaches a wingman hits it.
        scale = self.hostile_damage_scale()
        for proj in self.projectiles:
            if proj.owner != 'enemy' or proj.life <= 0:
                continue
            for _, ship in self.active_wingmen():
                if proj.pos.distance_to(ship.pos) < 26 + proj.radius:
                    before = vitality(ship)
                    ship.take_damage(proj.damage * scale)
                    self.log_wing_hurt(ship, before - vitality(ship))
                    self.fx.impact(proj.pos, (90, 190, 255) if ship.pilot['shield'] > 0 else proj.color)
                    if ship.pilot['shield'] > 0:
                        self.fx.shield_hit(ship.pos, proj.pos, 34, ship.vel)
                    proj.life = 0
                    break
        self.projectiles = [p for p in self.projectiles if p.life > 0]
        for _, ship in self.active_wingmen():
            if ship.pilot['hull'] <= 0:
                ship.pilot.update(down=True, hull=0.0, shield=0.0)
                self.wing_ships.pop(ship.name, None)
                self.fx.explosion(ship.pos, 30, ORANGE)
                self.play_sound('explosion', ship.pos)
                self.notify(f'{ship.name} is disabled and limping back to the station. Dock to pay for repairs.', 5, ORANGE)

    def wingman_fire(self, ship, target, stats):
        aim = self.wing_aim(ship, target, stats, rank_index(ship.pilot['kills']))
        if aim is None:
            return
        life = stats['range'] / 780
        self.wing_shots.append([Projectile(ship.pos + aim * 30, aim * 780, stats['damage'] * self.wing_power(), 'wingman', SHOT_COLOR,
                                           life, 3, 'pulse_laser'), ship.pilot])
        ship.cooldown = stats['cooldown'] * random.uniform(0.9, 1.15)
        self.play_sound('laser', ship.pos)

    def update_wing_shots(self, dt):
        from game_data import GREEN, WHITE
        for shot, pilot in self.wing_shots:
            shot.update(dt)
            for enemy in self.enemies:
                if enemy.alive and shot.pos.distance_to(enemy.pos) < enemy.radius + shot.radius:
                    passed = enemy.damage_taken(shot.vel)
                    before = vitality(enemy)
                    enemy.take_damage(shot.damage, shot.vel)
                    if pilot.get('drone'):
                        self.log_ability_hit(enemy, before)
                    else:
                        self.log_wing_hit(enemy, before, pilot.get('name'))
                    self.note_engaged(enemy)
                    self.fx.impact(shot.pos, shot.color, 0.8)
                    self.floaters.append(FloatingText(str(int(shot.damage * passed)), Vec2(enemy.pos), WHITE, 0.6))
                    shot.life = 0
                    if not enemy.alive and pilot in self.wingmen['pilots']:
                        before, old = rank_index(pilot['kills']), pilot_stats(pilot)
                        pilot['kills'] = min(MAX_KILLS, pilot['kills'] + 1)
                        if rank_index(pilot['kills']) > before:
                            new = pilot_stats(pilot)    # A promotion comes with the tougher ship's extra hull and shields.
                            pilot['hull'] += new['hull_max'] - old['hull_max']
                            pilot['shield'] += new['shield_max'] - old['shield_max']
                            self.notify(f'{pilot["name"]} promoted to {rank_name(pilot["kills"])}: tougher and deadlier, '
                                        f'wage now {wage(pilot)} credits a minute.', 5, GREEN)
                    break
        self.wing_shots = [s for s in self.wing_shots if s[0].life > 0]

    def reset_wingmen_flight(self):
        """Forget ships in flight and their shots (on jumps, loads and new games)."""
        self.wing_ships = {}
        self.wing_shots = []
        self.wing_heading = -90.0
        self.wing_order, self.wing_attack, self.wing_holds = 'escort', None, {}
        self.wage_clock = getattr(self, 'wage_clock', 0.0)

    def draw_wingmen(self):
        from game_data import GREEN, YELLOW
        for shot, _ in self.wing_shots:
            shot.draw(self.screen, self.camera, self.assets)
        for _, ship in self.active_wingmen():
            screen = ship.pos - self.camera
            if not (-80 <= screen.x <= self.screen.get_width() + 80 and -80 <= screen.y <= self.screen.get_height() + 80):
                continue
            hull_id = ROLES[ship.pilot['role']]['hull_id']
            sprite = self.wing_sprites.get(hull_id)
            if sprite is None:
                sprite = self.wing_sprites[hull_id] = resized(self.assets.ships[hull_id], (56, 56))
            engine_glow(self.screen, screen, ship.angle, 22, 6, (110, 230, 170), 0.6)
            rotated = rotate_sprite(sprite, ship.angle)
            self.screen.blit(rotated, rotated.get_rect(center=(int(screen.x), int(screen.y))))
            stats = pilot_stats(ship.pilot)
            ratio = (ship.pilot['hull'] + ship.pilot['shield']) / max(1, stats['hull_max'] + stats['shield_max'])
            bar = pygame.Rect(int(screen.x) - 26, int(screen.y) - 40, 52, 4)
            draw.rect(self.screen, (35, 42, 58), bar, border_radius=2)
            draw.rect(self.screen, GREEN if ratio > .5 else YELLOW if ratio > .25 else (232, 72, 72),
                             (bar.x, bar.y, int(bar.w * ratio), bar.h), border_radius=2)
            label = self.small.render(ship.name.split()[0], True, GREEN)
            self.screen.blit(label, (int(screen.x - label.get_width() / 2), int(screen.y + 30)))

    def draw_wingmen_hud(self):
        """A line per wingman under the ship status panel."""
        from game_data import GREEN, YELLOW
        from interface import CARD, DIM, PANEL
        pilots = self.wingmen['pilots']
        if not pilots:
            return
        rect = pygame.Rect(16, 117, 238, 34 + 26 * len(pilots))
        draw.rect(self.screen, PANEL, rect, border_radius=8)
        self.text(f'Order: {ORDERS[self.wing_order]}', 26, rect.bottom - 29, 218, DIM, self.small)
        for i, pilot in enumerate(pilots):
            y = rect.y + 4 + i * 26
            if pilot['down']:
                self.text(f'{pilot["name"].split()[0]}: disabled', 26, y, 212, DIM, self.small)
                continue
            stats = pilot_stats(pilot)
            ratio = (pilot['hull'] + pilot['shield']) / max(1, stats['hull_max'] + stats['shield_max'])
            state = self.wing_state_text(pilot['name'])
            self.text(pilot['name'].split()[0] + (f': {state}' if state else ''), 26, y, 168, YELLOW if state == 'retreating' else GREEN, self.small)
            draw.rect(self.screen, CARD, (200, y + 9, 44, 6), border_radius=3)
            draw.rect(self.screen, GREEN if ratio > .5 else YELLOW, (200, y + 9, int(44 * ratio), 6), border_radius=3)

    def draw_wing_orders(self, y):
        """The Wingmen row of the Flight commands screen."""
        from interface import CARD, CYAN, DIM
        draw.rect(self.screen, CARD, (76, y, 1122, 72), border_radius=8)
        key = pygame.key.name(self.settings['bindings']['Wingman orders']).upper()
        flying = self.order_problem('escort') == ''
        self.text(f'Wingmen [{key}]', 92, y + 6, 300, CYAN)
        self.text(self.wing_order_label() if flying else 'None flying', 92, y + 38, 300, DIM, self.small)
        for i, order in enumerate(ORDERS):
            problem = self.order_problem(order)
            self.button((330 + i * 174, y + 14, 166, 44), ORDERS[order].split(' target')[0].split(' position')[0], lambda o=order: self.order_from_menu(o),
                        problem or ORDER_HELP[order], enabled=not problem, accent=flying and self.wing_order == order)

    # ------------------------------------------------------------------
    # Station screen
    # ------------------------------------------------------------------
    def open_wingmen(self):
        if self.wingmen_station() is None:
            self.notify('Dock at a station to manage wingmen.', 2.5, (150, 165, 185))
            return
        self.open_menu('wingmen')

    def menu_wingmen(self):
        from game_data import ORANGE, YELLOW
        from interface import CARD, CYAN, DIM, WHITE, EDGE
        pilots = self.wingmen['pilots']
        stance, reach = STANCES[self.wingmen['stance']]
        self.page_panel('Wingmen', f'Credits {self.player.credits} | {len(pilots)}/{MAX_WINGMEN} hired | '
                                   f'Wages {self.wingmen_wages()} credits per minute of flight | Stance: {stance}')
        self.text('Your wing', 76, 134, 520, WHITE)
        for slot in range(MAX_WINGMEN):
            rect = pygame.Rect(76, 170 + slot * 206, 520, 192)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            if slot >= len(pilots):
                self.text('Empty slot. Hire a pilot from the list.', rect.x + 16, rect.y + 16, 488, DIM, self.small, 2)
                continue
            pilot = pilots[slot]
            role, stats = ROLES[pilot['role']], pilot_stats(pilot)
            self.text(pilot['name'], rect.x + 16, rect.y + 10, 488, WHITE)
            self.text(f'{rank_name(pilot["kills"])} {role["name"]} | {pilot["kills"]} kills | wage {wage(pilot)}/min',
                      rect.x + 16, rect.y + 44, 488, CYAN, self.small)
            status = ('Disabled: repairs ' + str(self.station_price(recovery_fee(pilot))) + ' credits' if pilot['down']
                      else f'Hull {int(pilot["hull"])}/{stats["hull_max"]} | Shields {int(pilot["shield"])}/{stats["shield_max"]}')
            self.text(status, rect.x + 16, rect.y + 72, 488, ORANGE if pilot['down'] else DIM, self.small)
            next_rank = next((r for r in RANKS if r[0] > pilot['kills']), None)
            self.text(role['desc'] + (f' {next_rank[1]} at {next_rank[0]} kills.' if next_rank else ''),
                      rect.x + 16, rect.y + 98, 488, DIM, self.small, 2)
            self.button((rect.x + 16, rect.y + 152, 230, 32), 'Dismiss', lambda i=slot: self.request_dismiss_wingman(i),
                        'They leave for good; no refund.')
            if pilot['down']:
                fee = self.station_price(recovery_fee(pilot))
                self.button((rect.x + 262, rect.y + 152, 242, 32), f'Repair ({fee})', lambda p=pilot: self.recover_wingman(p),
                            'Pay to bring them back now.', enabled=self.player.credits >= fee)
        station = self.wingmen_station()
        self.text(f'Pilots for hire at {station.name if station else "this station"}', 620, 134, 578, WHITE)
        roster = self.wingman_roster()
        for i, pilot in enumerate(roster):
            rect = pygame.Rect(620, 170 + i * 136, 578, 124)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            role = ROLES[pilot['role']]
            self.text(f'{pilot["name"]} | {rank_name(pilot["kills"])} {role["name"]}', rect.x + 14, rect.y + 8, 550,
                      WHITE, self.small)
            self.text(role['desc'], rect.x + 14, rect.y + 36, 550, DIM, self.small)
            problem = self.wingman_hire_problem(pilot)
            self.text(f'Fee {self.wingman_hire_price(pilot)} | wage {wage(pilot)}/min', rect.x + 14, rect.y + 76, 300,
                      CYAN, self.small)
            self.button((rect.x + 330, rect.y + 70, 234, 40), 'Hire', lambda n=i: self.request_hire_wingman(n),
                        problem or 'Review the terms before signing.', enabled=not problem)
        draw.line(self.screen, EDGE, (606, 160), (606, 580))
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        self.button((304, 604, 440, 44), f'Stance: {stance} ({reach} m)', self.toggle_wingman_stance,
                    f'Engage: attack hostiles within {STANCES["engage"][1]} m of you. Defend: only within {STANCES["defend"][1]} m.')
        self.text(self.rule_problem('lone') or f'Wages paid so far: {self.wingmen["wages_paid"]} credits. Roster changes every {ROSTER_JUMPS} jumps.',
                  764, 604, 434, YELLOW if self.player.credits < self.wingmen_wages() else DIM, self.small, 2)

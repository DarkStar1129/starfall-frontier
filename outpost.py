"""Your outpost: one base of your own, beside the jump beacon of a system without a station.

Build it from Sector travel > Outpost while you are in the system. Fly up to it and press Interact
to store materials, repair, save and add modules:

    storage    room for more ore, scrap and parts (research data and fragments need none)
    refinery   turns stored ore into parts on every jump you make
    turrets    fire at hostiles near the outpost
    plating    more hull

Every so many jumps raiders head for it. Be in its system within RAID_NOTICE jumps to fight them, or
the turrets decide it without you. A lost raid costs hull and part of the stock, never the outpost or
its modules. At zero hull it is offline: no turrets, refinery or new raids until you repair it.

Saved as ``outpost``: None, or a dict (see new_outpost). Raiders are ordinary hostiles whose names
start with RAID_TAG. Turret shots join the wingmen's shots and are not saved.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from fitting import cargo_usage
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from logistics import MATERIALS, MAX_STOCK
from rendering import draw

Vec2 = pygame.Vector2

BUILD_COST = {'credits': 4000, 'ore': 80, 'scrap': 60}
# module: (name, what each level does, cost of level 1; level n costs n times as much)
MODULES = {
    'storage': ('Storage', 'Holds 200, 400, 800 or 1,600 units.', {'credits': 800, 'scrap': 30}),
    'refinery': ('Refinery', 'Each jump: 10 stored ore into 6 parts per level.', {'credits': 1500, 'ore': 40, 'engine_parts': 8}),
    'turrets': ('Turrets', 'One per level. They can beat raids alone.', {'credits': 1200, 'scrap': 30, 'weapon_parts': 8}),
    'plating': ('Plating', '+400 outpost hull per level.', {'credits': 1000, 'ore': 40, 'shield_parts': 8}),
}
MAX_LEVEL = 3
CAPACITY = (200, 400, 800, 1600)
PARTS = ('weapon_parts', 'engine_parts', 'shield_parts')
REFINE_ORE, REFINE_PARTS = 10, 6
HULL, HULL_STEP = 800, 400
HULL_PER_SCRAP = 10            # Outpost hull repaired with one scrap.
SHIP_HULL_PER_SCRAP = 4
DOCK_RANGE = 190
RADIUS = 62
TURRET_RANGE, TURRET_DAMAGE, TURRET_DELAY = 900, 14, .7
ARMOUR = .3                    # Share of a shot's damage that reaches the outpost's hull.

FIRST_RAID, RAID_GAP, RAID_NOTICE = 10, (9, 13), 3
RAID_TAG = 'Raid: '
RAID_DELAY = 6.0               # Seconds between your arrival and theirs.
HOLD_CHANCE = (0.0, .35, .6, .8)     # Turret levels holding off a raid without you.
LOSS_SHARE = .2                # Of the stock.


def new_outpost(system_id, pos, jumps):
    return {'system': system_id, 'pos': [float(pos.x), float(pos.y)], 'hull': float(HULL), 'modules': dict.fromkeys(MODULES, 0),
            'stock': dict.fromkeys(MATERIALS, 0), 'product': 'engine_parts', 'next_raid': jumps + FIRST_RAID, 'raid': None, 'raids': 0}


def hull_max(record):
    return HULL + HULL_STEP * record['modules']['plating']


def stock_used(record):
    return cargo_usage(record['stock'])


def module_cost(module, level):
    return {k: n * level for k, n in MODULES[module][2].items()}


def cost_text(cost):
    return ', '.join(f'{n:,} {k.replace("_", " ")}' for k, n in cost.items())


def validate_outpost(raw, systems):
    if raw is None:
        return None
    fields = set(new_outpost('', Vec2(), 0))
    if not isinstance(raw, dict) or set(raw) != fields:
        raise ValueError('Invalid outpost.')
    if raw['system'] not in {s.system_id for s in systems if not s.has_station}:
        raise ValueError('Outpost in an invalid system.')
    pos, modules, stock, raid = raw['pos'], raw['modules'], raw['stock'], raw['raid']
    if not isinstance(pos, list) or len(pos) != 2 or not all(type(n) in (int, float) and 0 <= n <= 5600 for n in pos):
        raise ValueError('Invalid outpost position.')
    if not isinstance(modules, dict) or set(modules) != set(MODULES) or any(type(n) is not int or not 0 <= n <= MAX_LEVEL for n in modules.values()):
        raise ValueError('Invalid outpost modules.')
    if type(raw['hull']) not in (int, float) or not 0 <= raw['hull'] <= hull_max(raw):
        raise ValueError('Invalid outpost hull.')
    if not isinstance(stock, dict) or set(stock) != set(MATERIALS) or any(type(n) is not int or not 0 <= n <= MAX_STOCK for n in stock.values()) \
            or stock_used(raw) > CAPACITY[modules['storage']]:
        raise ValueError('Invalid outpost storage.')
    if raw['product'] not in PARTS or any(type(raw[k]) is not int or raw[k] < 0 for k in ('next_raid', 'raids')):
        raise ValueError('Invalid outpost schedule.')
    if raid is not None and (not isinstance(raid, dict) or set(raid) != {'until', 'active'} or type(raid['until']) is not int
                             or raid['until'] < 0 or type(raid['active']) is not bool):
        raise ValueError('Invalid outpost raid.')
    return copy.deepcopy(raw)


class OutpostTarget:
    """What raiders aim at (Enemy.update reads pos, vel and hull)."""
    def __init__(self, record):
        self.record = record
        self.pos = Vec2(record['pos'])
        self.vel = Vec2()

    @property
    def hull(self):
        return self.record['hull']

    def take_damage(self, amount):
        self.record['hull'] = max(0.0, self.record['hull'] - amount * ARMOUR)
        return amount


class OutpostMixin:
    # ------------------------------------------------------------------
    # Where it is
    # ------------------------------------------------------------------
    def outpost_here(self):
        """The outpost's record when it is in this system, else None."""
        return self.outpost if self.outpost and self.outpost['system'] == self.systems[self.current_system].system_id else None

    def near_outpost(self):
        record = self.outpost_here()
        return record is not None and self.player.pos.distance_to(record['pos']) <= DOCK_RANGE

    def outpost_site(self):
        """A clear spot beside the beacon."""
        from game_data import WORLD_H, WORLD_W
        centre = Vec2(WORLD_W / 2, WORLD_H / 2)
        spots = [centre + Vec2(reach, 0).rotate(angle) for reach in (480, 620, 780) for angle in (180, 0, 270, 225, 315, 135, 45)]
        return max(spots, key=lambda s: min([260.0] + [s.distance_to(p.pos) for p in self.pois]))

    def open_outpost(self):
        self.outpost_return = 'sector' if self.state == 'sector' else 'flight'
        if self.near_outpost() and self.state == 'flight':
            self.stop_extraction()
            self.cancel_maneuver()
            self.player.vel = Vec2()
            self.clear_waypoint()
        self.open_menu('outpost')

    # ------------------------------------------------------------------
    # Building and modules
    # ------------------------------------------------------------------
    def build_problem(self):
        """Why an outpost cannot be built here now, or ''."""
        if self.outpost:
            return 'You already have an outpost.'
        if self.systems[self.current_system].has_station:
            return 'Outposts are built in systems without a station. Travel to one, then open this screen again.'
        ok, missing = self.affordable_resources(BUILD_COST)
        return '' if ok else f'Still needed aboard: {missing}.'

    def build_outpost(self):
        problem = self.build_problem()
        if problem or not self.spend_resources(BUILD_COST):
            self.notify(problem or 'Could not pay for the outpost.', 4, YELLOW)
            return False
        system = self.systems[self.current_system]
        self.outpost = new_outpost(system.system_id, self.outpost_site(), self.sector_activity['jumps'])
        self.rock_field = None      # Asteroid belts keep clear of it.
        self.set_waypoint('Your outpost', Vec2(self.outpost['pos']))
        self.play_sound('reward')
        self.write_log('ship', f'Built an outpost in {system.name}.')
        self.autosave('outpost built')
        self.notify(f'Outpost built in {system.name}. Fly to it and press Interact to use it.', 6, GREEN)
        return True

    def outpost_balance(self, key):
        """What you can spend at the outpost: its stock and your unreserved cargo."""
        if key == 'credits':
            return self.player.credits
        return self.outpost['stock'].get(key, 0) + max(0, math.floor(self.player.inventory.get(key, 0)) - self.reserved_material(key))

    def pay_at_outpost(self, cost):
        """Spend from the outpost's stock first, then from the ship. All or nothing."""
        short = {k: n - self.outpost_balance(k) for k, n in cost.items() if self.outpost_balance(k) < n}
        if short or not self.near_outpost():
            self.notify('Fly to your outpost first.' if not short else f'Still needed: {cost_text(short)}.', 4, YELLOW)
            return False
        for key, amount in cost.items():
            if key == 'credits':
                self.player.credits -= amount
                continue
            stored = min(amount, self.outpost['stock'][key])
            self.outpost['stock'][key] -= stored
            if amount > stored:
                self.player.inventory[key] -= amount - stored
        self.player.recalculate_stats()
        return True

    def upgrade_outpost(self, module):
        level = self.outpost['modules'][module] + 1
        if level > MAX_LEVEL or not self.pay_at_outpost(module_cost(module, level)):
            return False
        self.outpost['modules'][module] = level
        if module == 'plating':
            self.outpost['hull'] += HULL_STEP
        self.play_sound('reward')
        self.autosave('outpost module')
        self.notify(f'{MODULES[module][0]} is now level {level}.', 3, GREEN)
        return True

    def outpost_repair_scrap(self):
        return math.ceil((hull_max(self.outpost) - self.outpost['hull']) / HULL_PER_SCRAP)

    def repair_outpost(self):
        scrap = min(self.outpost_repair_scrap(), self.outpost_balance('scrap'))
        if scrap <= 0 or self.raid_active():
            self.notify('Repairs wait until the raid is over.' if self.raid_active() else 'Repairs need scrap.', 3, YELLOW)
            return False
        if not self.pay_at_outpost({'scrap': scrap}):
            return False
        if self.outpost['hull'] <= 0:      # Time to rebuild before the next raid.
            self.outpost['next_raid'] = max(self.outpost['next_raid'], self.sector_activity['jumps'] + RAID_GAP[0])
        self.outpost['hull'] = min(float(hull_max(self.outpost)), self.outpost['hull'] + scrap * HULL_PER_SCRAP)
        self.notify(f'Outpost repaired with {scrap} scrap.', 3, GREEN)
        return True

    def ship_repair_scrap(self):
        return math.ceil(max(0, self.repair_limit() - self.player.hull) / SHIP_HULL_PER_SCRAP)

    def repair_ship_at_outpost(self):
        scrap = min(self.ship_repair_scrap(), self.outpost_balance('scrap'))
        if self.ship_repair_scrap() and scrap <= 0:
            self.notify('Repairs need scrap.', 3, YELLOW)
            return False
        if not self.pay_at_outpost({'scrap': scrap}):
            return False
        self.player.hull = max(self.player.hull, min(self.repair_limit(), self.player.hull + scrap * SHIP_HULL_PER_SCRAP))
        self.player.shield = self.player.stats['shield_max']
        self.notify(f'Ship repaired with {scrap} scrap.', 3, GREEN)
        return True

    def cycle_product(self):
        self.outpost['product'] = PARTS[(PARTS.index(self.outpost['product']) + 1) % len(PARTS)]

    def request_dismantle(self):
        self.ask('Dismantle the outpost?', f'You get {BUILD_COST["credits"] // 2:,} credits back and can build again elsewhere. Its modules are lost.',
                 self.dismantle_outpost)

    def dismantle_outpost(self):
        if not self.outpost or any(self.outpost['stock'].values()) or self.outpost['raid'] or not self.near_outpost():
            self.notify('Fly to it, empty its storage and wait out any raid first.', 4, YELLOW)
            return False
        self.outpost = None
        self.rock_field = None
        if self.target and self.target[0] == 'outpost':
            self.target = None
        self.player.credits += BUILD_COST['credits'] // 2
        self.open_menu('flight')
        self.write_log('ship', 'Dismantled the outpost.')
        self.autosave('outpost dismantled')
        self.notify('Outpost dismantled.', 4, CYAN)
        return True

    # ------------------------------------------------------------------
    # Storage
    # ------------------------------------------------------------------
    def outpost_limit(self, key, direction):
        record = self.outpost_here()
        if record is None or not self.near_outpost():
            return 0
        bulky = bool(cargo_usage({key: 1}))
        if direction == 'deposit':
            room = CAPACITY[record['modules']['storage']] - stock_used(record) if bulky else MAX_STOCK - record['stock'][key]
            return max(0, min(math.floor(self.player.inventory.get(key, 0)), math.floor(room)))
        free = max(0, math.floor(self.player.stats['cargo_max'] - self.player.cargo_used))
        return min(record['stock'][key], free) if bulky else record['stock'][key]

    def move_outpost_stock(self, key, direction, amount=None):
        limit = self.outpost_limit(key, direction)
        amount = limit if amount is None else min(limit, amount)
        if amount <= 0:
            return 0
        delta = amount if direction == 'deposit' else -amount
        self.outpost['stock'][key] += delta
        self.player.inventory[key] = self.player.inventory.get(key, 0) - delta
        self.player.recalculate_stats()
        return amount

    def store_all_at_outpost(self):
        """Everything except cargo reserved for the story."""
        moved = sum(self.move_outpost_stock(k, 'deposit', max(0, math.floor(self.player.inventory.get(k, 0)) - self.reserved_material(k)))
                    for k in MATERIALS)
        self.notify(f'Stored {moved} units.' if moved else 'Nothing could be stored.', 3, GREEN if moved else YELLOW)

    # ------------------------------------------------------------------
    # Every jump: refining and raids
    # ------------------------------------------------------------------
    def tick_outpost(self):
        """Called on every jump, once the new system is in place."""
        record = self.outpost
        if not record:
            return
        jumps = self.sector_activity['jumps']
        if record['hull'] > 0:
            self.refine(record)
        raid = record['raid']
        if raid and (raid['active'] or (jumps > raid['until'] and not self.outpost_here())):
            self.settle_raid_away()
        elif not raid and jumps >= record['next_raid'] and record['hull'] > 0:
            record['raid'] = {'until': jumps + RAID_NOTICE, 'active': False}
            self.notify(f'Raiders are heading for your outpost in {self.system_name(record["system"])}. Be there within {RAID_NOTICE} jumps.', 7, RED)
        self.raid_delay = RAID_DELAY

    def refine(self, record):
        stock = record['stock']
        batches = min(record['modules']['refinery'], stock['ore'] // REFINE_ORE)
        stock['ore'] -= batches * REFINE_ORE
        stock[record['product']] += batches * REFINE_PARTS

    def end_raid(self, record):
        record['raid'] = None
        record['raids'] += 1
        rng = random.Random(f'{self.session_id}:raid:{record["raids"]}')
        record['next_raid'] = self.sector_activity['jumps'] + rng.randint(*RAID_GAP)

    def settle_raid_away(self):
        """The raid was fought without you, or you left it."""
        record = self.outpost
        state = self.system_states.get(record['system'])
        if state and isinstance(state.get('enemies'), list):
            state['enemies'] = [e for e in state['enemies'] if not str(e.get('name', '')).startswith(RAID_TAG)]
        rng = random.Random(f'{self.session_id}:held:{record["raids"]}')
        held = record['hull'] > 0 and rng.random() < HOLD_CHANCE[record['modules']['turrets']]
        name = self.system_name(record['system'])
        self.end_raid(record)
        if held:
            record['hull'] = max(1.0, record['hull'] - hull_max(record) * .2)
            self.report_raid(f'Your outpost in {name} held off a raid on its own.', GREEN)
        else:
            record['hull'] = max(0.0, record['hull'] - hull_max(record) * .5)
            self.report_raid(f'Raiders hit your outpost in {name}. {self.lose_stock(record)}', RED)

    def lose_stock(self, record):
        lost = 0
        for key in MATERIALS:
            share = math.floor(record['stock'][key] * LOSS_SHARE)
            record['stock'][key] -= share
            lost += share
        return f'They took {lost} units from storage.' if lost else 'Its storage was empty.'

    def report_raid(self, text, color):
        self.post_news('battle', text)
        self.write_log('battle', text)
        self.notify(text, 7, color)

    # ------------------------------------------------------------------
    # In flight
    # ------------------------------------------------------------------
    def raid_active(self):
        record = self.outpost_here()
        return bool(record and record['raid'] and record['raid']['active'])

    def raiders(self):
        return [e for e in self.enemies if e.alive and e.name.startswith(RAID_TAG)]

    def raid_target(self, enemy, target):
        """Raiders go for the outpost unless their other target is closer."""
        if not self.raid_active() or not enemy.name.startswith(RAID_TAG):
            return target
        post = OutpostTarget(self.outpost)
        return post if enemy.pos.distance_to(post.pos) < enemy.pos.distance_to(target.pos) else target

    def update_outpost(self, dt):
        record = self.outpost_here()
        if record is None:
            return
        raid = record['raid']
        if raid and not raid['active']:
            self.raid_delay = getattr(self, 'raid_delay', RAID_DELAY) - dt
            if self.raid_delay <= 0:
                self.start_raid(record)
        elif raid:
            post = Vec2(record['pos'])
            for shot in self.projectiles:
                if shot.owner == 'enemy' and shot.life > 0 and shot.pos.distance_to(post) < RADIUS + shot.radius:
                    record['hull'] = max(0.0, record['hull'] - shot.damage * ARMOUR)
                    shot.life = 0
                    self.fx.impact(shot.pos, shot.color)
            if record['hull'] <= 0:
                self.fx.explosion(post, 60, (255, 160, 80))
                self.play_sound('explosion', post)
                self.end_raid(record)
                self.report_raid(f'Your outpost is offline. {self.lose_stock(record)} Repair it to restore turrets and refinery.', RED)
            elif not self.raiders():
                self.end_raid(record)
                reward = 120 + 80 * self.systems[self.current_system].difficulty
                self.player.credits += reward
                self.record_stat('credits_earned', reward, check=False)
                self.play_sound('reward')
                self.report_raid(f'You beat the raid on your outpost. The sector pays {reward} credits.', GREEN)
        if record['hull'] > 0:
            self.fire_turrets(record, dt)

    def start_raid(self, record):
        from game_data import ENEMY_STATS, WORLD_H, WORLD_W
        system = self.systems[self.current_system]
        rng = random.Random(f'{self.session_id}:raiders:{record["raids"]}')
        post, heading = Vec2(record['pos']), rng.uniform(0, 360)
        count = 2 + system.difficulty // 2 + min(2, record['raids'] // 2)
        for _ in range(count):
            spot = post + Vec2(rng.uniform(750, 950), 0).rotate(heading + rng.uniform(-35, 35))
            spot = Vec2(max(60, min(WORLD_W - 60, spot.x)), max(60, min(WORLD_H - 60, spot.y)))
            kind = self.vary_patrol(self.enemy_for_system(system, rng), spot)
            if kind == 'cult_minelayer':     # Its mines only catch your ship, so it would never harm an outpost.
                kind = 'cult_beamship'
            self.spawn_enemy(kind, spot, max(1, system.difficulty - 1), elite=False)
            self.enemies[-1].name = RAID_TAG + ENEMY_STATS[kind]['name']
        record['raid']['active'] = True
        self.play_sound('alarm')
        self.notify(f'Raid! {count} hostiles are attacking your outpost.', 5, RED)

    def fire_turrets(self, record, dt):
        from objects import Projectile
        level = record['modules']['turrets']
        self.turret_delay = max(0.0, getattr(self, 'turret_delay', 0.0) - dt)
        if not level or self.turret_delay > 0:
            return
        post = Vec2(record['pos'])
        targets = [e for e in self.enemies if e.alive and not e.cloaked and e.pos.distance_to(post) <= TURRET_RANGE]
        if not targets:
            return
        enemy = min(targets, key=lambda e: e.pos.distance_to(post))
        offset = enemy.pos - post
        aim = offset + enemy.vel * (offset.length() / 780) * .8
        if aim.length_squared() < 1:
            return
        aim = aim.normalize()
        self.turret_aim = aim
        self.wing_shots.append([Projectile(post + aim * RADIUS, aim * 780, TURRET_DAMAGE, 'wingman', (140, 220, 255), TURRET_RANGE / 780, 3, 'pulse_laser'), {}])
        self.turret_delay = TURRET_DELAY / level
        self.play_sound('laser', post)

    def outpost_line(self):
        """One line for the flight display while a raid is coming or under way, or ''."""
        record = self.outpost
        if not record or not record['raid']:
            return ''
        if record['raid']['active']:
            return f'Raid on your outpost: {len(self.raiders())} raiders left, outpost hull {self.outpost_condition()}'
        left = record['raid']['until'] - self.sector_activity['jumps']
        return f'Raiders heading for your outpost in {self.system_name(record["system"])}: ' + (
            'arriving now' if self.outpost_here() else f'{left} jump{"s" if left != 1 else ""} left' if left > 0 else 'last chance')

    def outpost_condition(self):
        return f'{math.ceil(100 * self.outpost["hull"] / hull_max(self.outpost))}%'

    def draw_outpost(self):
        record = self.outpost_here()
        if record is None:
            return
        screen = Vec2(record['pos']) - self.camera
        self.screen.blit(self.assets.outpost, self.assets.outpost.get_rect(center=screen))
        aim = getattr(self, 'turret_aim', Vec2(1, 0))
        if record['hull'] > 0:
            for i in range(record['modules']['turrets']):
                base = screen + Vec2(0, -46).rotate(i * 120)
                draw.circle(self.screen, (70, 92, 112), base, 7)
                draw.line(self.screen, (170, 215, 240), base, base + aim * 15, 4)
        draw.circle(self.screen, CYAN if record['hull'] > 0 else RED, screen, RADIUS + 26, 1)
        if record['hull'] < hull_max(record):
            draw.rect(self.screen, (52, 24, 30), (screen.x - 50, screen.y - 92, 100, 6), border_radius=2)
            draw.rect(self.screen, GREEN, (screen.x - 50, screen.y - 92, 100 * record['hull'] / hull_max(record), 6), border_radius=2)
        key = pygame.key.name(self.settings['bindings']['Interact']).upper()
        self.text(f'Your outpost [{key}]' + ('' if record['hull'] > 0 else ' / OFFLINE'), screen.x - 95, screen.y + 92, 400, CYAN, self.small)

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def menu_outpost(self):
        if not self.outpost:
            return self.menu_build_outpost()
        record = self.outpost
        near = self.near_outpost()
        state = self.outpost_line() or ('Offline: repair it to restore turrets and refinery' if record['hull'] <= 0 else 'Quiet')
        self.page_panel('Your outpost', f'{self.system_name(record["system"])} | {state}')
        self.text(f'Storage {stock_used(record):.0f}/{CAPACITY[record["modules"]["storage"]]} | Ship {self.player.cargo_used:.0f}/{self.player.stats["cargo_max"]:.0f}'
                  + ('' if near else ' | Fly to it to use it'), 76, 124, 560, CYAN if near else YELLOW, self.small)
        for row, key in enumerate(MATERIALS):
            y = 152 + row * 50
            draw.rect(self.screen, CARD, (76, y, 560, 44), border_radius=7)
            self.text(key.replace('_', ' ').title(), 88, y + 3, 240, CYAN, self.small)
            self.text(f'Ship {self.player.inventory.get(key, 0):g} | Stored {record["stock"][key]}', 88, y + 22, 300, WHITE, self.small)
            for x, direction, label in ((400, 'deposit', 'Store'), (518, 'withdraw', 'Take')):
                self.button((x, y + 4, 110, 36), label, lambda k=key, d=direction: self.move_outpost_stock(k, d),
                            f'{label} as much as fits.', enabled=self.outpost_limit(key, direction) > 0)
        for row, (module, (name, effect, _)) in enumerate(MODULES.items()):
            y = 124 + row * 84
            level = record['modules'][module]
            draw.rect(self.screen, CARD, (656, y, 542, 78), border_radius=7)
            self.text(f'{name} {level}/{MAX_LEVEL}', 670, y + 6, 340, CYAN)
            self.text(effect, 670, y + 31, 516, DIM, self.small)
            cost = module_cost(module, level + 1)
            self.text('Fully upgraded' if level == MAX_LEVEL else cost_text(cost), 670, y + 53, 516, GREEN if level == MAX_LEVEL else WHITE, self.small)
            self.button((1050, y + 4, 140, 28), 'Upgrade', lambda m=module: self.upgrade_outpost(m),
                        enabled=near and level < MAX_LEVEL and all(self.outpost_balance(k) >= n for k, n in cost.items()))
        self.button((656, 462, 542, 40), f'Refinery makes: {record["product"].replace("_", " ")}', self.cycle_product, 'Click to change.',
                    enabled=record['modules']['refinery'] > 0)
        self.button((76, 512, 270, 40), 'Store all materials', self.store_all_at_outpost, 'Cargo reserved for the story stays aboard.', enabled=near)
        self.button((366, 512, 270, 40), f'Repair ship / {self.ship_repair_scrap()} scrap', self.repair_ship_at_outpost,
                    enabled=near and (self.ship_repair_scrap() > 0 or self.player.shield < self.player.stats['shield_max']))
        self.button((656, 512, 542, 40), f'Repair outpost ({self.outpost_condition()}) / {self.outpost_repair_scrap()} scrap', self.repair_outpost,
                    enabled=near and self.outpost_repair_scrap() > 0)
        self.button((76, 604, 170, 44), 'Back [Esc]', self.back, accent=True)
        self.button((266, 604, 170, 44), 'Save game', lambda: self.open_saves('save'))
        self.button((928, 604, 270, 44), 'Dismantle...', self.request_dismantle, 'Its storage must be empty.',
                    enabled=near and not any(record['stock'].values()) and not record['raid'])
        self.text('Upgrades and repairs use the outpost\'s stock first, then your cargo.', 76, 566, 1100, DIM, self.small)

    def menu_build_outpost(self):
        problem = self.build_problem()
        self.page_panel('Outpost', 'A base of your own, beside the jump beacon of a system without a station.')
        lines = ('Store ore, salvage and parts, repair with scrap, and save there.',
                 'Add storage, a refinery that turns ore into parts, turrets and plating.',
                 'Hostiles raid it now and then. A lost raid costs hull and some stock, never the outpost itself.',
                 'You can have one outpost at a time.')
        for i, line in enumerate(lines):
            self.text(line, 76, 140 + i * 40, 1110, WHITE)
        free = [s.name for s in self.systems if s.discovered and not s.has_station]
        self.text('Charted systems without a station: ' + (', '.join(free) or 'none yet') + '.', 76, 320, 1110, CYAN, lines=2)
        self.text(f'Cost: {cost_text(BUILD_COST)}.', 76, 400, 1110, CYAN)
        self.text(problem or f'Ready to build in {self.systems[self.current_system].name}.', 76, 440, 1110, YELLOW if problem else GREEN, lines=2)
        self.button((76, 604, 170, 44), 'Back [Esc]', self.back)
        self.button((760, 604, 438, 44), 'Build outpost here', self.build_outpost, enabled=not problem, accent=not problem)

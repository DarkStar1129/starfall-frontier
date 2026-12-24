"""Ship abilities: the special move of each hull (ability_data.py), on its own key.

``self.ability_wait`` (saved) holds the seconds until each ability slot is ready. Docking and changing ships make them
ready. Everything else lasts for a moment and is never saved: ``ability_on`` ({ability: seconds left}), the decoy, blast
charges, drones and the ship held by a tractor beam. Jumping, docking, loading and losing the ship clear them.

``Player.effects`` carries the multipliers of what is running (fitting.py and ships.py apply them). Hostiles ask
``ability_target`` and ``hidden`` where you are, and ``jam`` spoils their aim. Chance here uses ``ability_rng``, so
sites, loot and income do not depend on whether you use abilities.
"""
from __future__ import annotations

import math
import random

import pygame

from ability_data import ABILITIES, HULL_ABILITIES, SIGNATURE, SLOTS, WING_DAMAGE
from combat_log import vitality
from interface import CARD, CYAN, DIM, EDGE, GREEN, PANEL, WHITE, YELLOW
from objects import FloatingText, Projectile
from rendering import draw
from utils import clamp, resized, rotate_sprite
from visual_fx import add_glow, engine_glow, flashes_reduced

Vec2 = pygame.Vector2

ACTIONS = ('Ship ability', 'Second ability')
PATCH_LIMIT, PATCH_RATE = .7, .1           # Shares of the full hull: where it stops, and mended a second.
DECOY_HULL, DECOY_REACH, DECOY_RADIUS = 160, 950, 30
FLASH_RANGE, FLASH_SILENCE = 800, 5.0
BLINK_RANGE, BLINK_SHIELD = 420, .15       # The share of the full shield that a blink restores.
CHARGE_FUSE, CHARGE_RANGE, CHARGE_DAMAGE = 1.5, 210, 170
CHARGE_SPEED, CHARGE_TOUCH = 480, 60       # How fast it is thrown, and how close to a hostile it goes off early.
TRACTOR_RANGE, TRACTOR_PULL, HOLD_RANGE = 1200, 620, 650
HOLD_SILENCE = .3                          # A held hostile cannot fire, nor for this long after.
SALVO_SHOTS, SALVO_RANGE, SALVO_ARC = 6, 900, 70
AMBUSH = 2.0                               # Damage of the shot that ends a cloak.
JAM_RANGE, JAM_SPREAD = 900, (7, 20)       # Degrees that shots go wide, to either side.
DRONES, DRONE_HULL, DRONE_DAMAGE, DRONE_COOLDOWN, DRONE_REACH, DRONE_SPEED, DRONE_RANGE = 3, 45, 7, .55, 800, 390, 420
RALLY_SHIELD, RALLY_WING = .35, 1.6
VIOLET, SMOKE = (170, 130, 255), (120, 200, 255)
CHIP = pygame.Rect(620, 622, 160, 38)
CHIP_GAP = 4


def empty_waits():
    return [0.0] * SLOTS


def validate_waits(raw):
    if not isinstance(raw, list) or len(raw) != SLOTS or any(
            type(n) not in (int, float) or not math.isfinite(n) or not 0 <= n <= 120 for n in raw):
        raise ValueError('Missing or invalid ship ability timers.')
    return [float(n) for n in raw]


class Decoy:
    """Looks like your ship to hostiles. Has what Enemy.update needs of a target."""
    def __init__(self, pos, vel, angle, hull):
        self.pos, self.vel, self.angle, self.hull = Vec2(pos), Vec2(vel) * .3, angle, float(hull)

    def take_damage(self, amount):
        self.hull -= amount
        return amount


class Drone:
    def __init__(self, pos, turn):
        self.pos, self.vel, self.angle = Vec2(pos), Vec2(), -90.0
        self.hull, self.cooldown, self.turn = DRONE_HULL, .3 + .15 * turn, turn


class AbilitiesMixin:
    def setup_abilities(self):
        """On new games."""
        self.ability_wait = empty_waits()
        self.ability_rng = random.Random()
        self.clear_abilities()

    def clear_abilities(self):
        """End whatever is running. Waiting times go on."""
        self.ability_on = {}
        self.decoy = None
        self.blast_charges = []       # [position, seconds left, velocity]
        self.drones = []
        self.held = None              # (hostile, where the tractor beam holds it)
        self.player.effects = self.arena_effects()

    def ready_abilities(self):
        """At a station, or in another ship."""
        self.clear_abilities()
        self.ability_wait = empty_waits()

    # ------------------------------------------------------------------
    # Using them
    # ------------------------------------------------------------------
    def ability_in(self, slot):
        keys = HULL_ABILITIES[self.player.ship_id]
        return keys[slot] if slot < len(keys) else None

    def ability_problem(self, slot):
        key = self.ability_in(slot)
        if key is None:
            return 'This ship has no second ability.'
        if self.player.hull <= 0:
            return 'Your ship is lost.'
        if self.ability_wait[slot] > 0:
            return f'{ABILITIES[key]["name"]} is ready in {math.ceil(self.ability_wait[slot])} s.'
        if self.player.energy < ABILITIES[key]['energy']:
            return f'{ABILITIES[key]["name"]} needs {ABILITIES[key]["energy"]} energy.'
        if key == 'patch' and self.player.hull >= self.patch_limit() - .5:
            return f'Patch up works only below {PATCH_LIMIT:.0%} hull.' if self.player.hull < self.player.stats['hull_max'] else 'Your hull is whole.'
        if key == 'salvo' and not self.salvo_targets():
            return 'No hostile within 900 m in front of you.'
        return ''

    def use_ability(self, slot=0):
        """The ability keys. The same key ends an ability that can be ended early. Returns whether anything happened."""
        key = self.ability_in(slot)
        if key in self.ability_on and ABILITIES[key].get('stops'):
            self.end_ability(key)
            return True
        problem = self.ability_problem(slot)
        if problem:
            self.notify(problem, 1.8, DIM)
            return False
        data = ABILITIES[key]
        self.player.energy -= data['energy']
        self.ability_wait[slot] = data['wait'] * self.player.ability_wait_factor()
        if data['time']:
            self.ability_on[key] = data['time']
        self.link_effects()
        getattr(self, f'start_{key}', lambda: self.play_sound('cycle'))()
        return True

    def end_ability(self, key):
        self.ability_on.pop(key, None)
        self.link_effects()
        if key == 'tractor':
            self.held = None
        elif key == 'drones':
            for drone in self.drones:
                self.fx.impact(drone.pos, SMOKE, .8)
            self.drones = []
        elif key == 'cloak':
            self.play_sound('cycle')

    def link_effects(self):
        """Give the ship the multipliers of everything that is running, and of upgrades in the survival arena."""
        effects = self.arena_effects()
        for key in self.ability_on:
            for name, factor in ABILITIES[key]['effects'].items():
                effects[name] = effects.get(name, 1.0) * factor
        self.player.effects = effects
        self.player.recalculate_stats()

    def ability_running(self, key):
        return key in self.ability_on

    # ------------------------------------------------------------------
    # What happens when each starts
    # ------------------------------------------------------------------
    def patch_limit(self):
        return min(self.repair_limit(), self.player.stats['hull_max'] * PATCH_LIMIT)

    def start_overdrive(self):
        self.play_sound('boost')

    def start_decoy(self):
        self.decoy = Decoy(self.player.pos, self.player.vel, self.player.angle, DECOY_HULL)
        self.play_sound('dock')

    def start_flash(self):
        self.play_sound('jump')
        self.reveal_cloaked(FLASH_RANGE)
        self.ability_ring(FLASH_RANGE, (190, 225, 255))
        self.interrupt_moves()
        for enemy in self.enemies:
            if enemy.alive and enemy.pos.distance_to(self.player.pos) <= FLASH_RANGE:
                enemy.cooldown += FLASH_SILENCE / (2 if enemy.boss else 1)
                enemy.charge_time = 0.0
                self.floaters.append(FloatingText('silenced', Vec2(enemy.pos), SMOKE, 1.0))

    def start_blink(self):
        from game_data import WORLD_H, WORLD_W
        player = self.player
        way = player.vel.normalize() if player.vel.length() > 60 else Vec2(1, 0).rotate(player.angle)
        start, rocks = Vec2(player.pos), self.rocks()
        for step in range(20, -1, -1):        # The furthest clear spot along the way.
            spot = start + way * BLINK_RANGE * step / 20
            spot = Vec2(clamp(spot.x, 38, WORLD_W - 38), clamp(spot.y, 38, WORLD_H - 38))
            if all(spot.distance_to(rock.pos) > rock.radius + 34 for rock in rocks):
                break
        player.pos = spot
        player.shield = max(player.shield, min(player.stats['shield_max'], player.shield + player.stats['shield_max'] * BLINK_SHIELD))
        self.play_sound('jump')
        for part in range(6):
            self.fx.impact(start.lerp(spot, part / 6), SMOKE, 1.2 if part in (0, 5) else .6)

    def start_charge(self):
        way = Vec2(1, 0).rotate(self.player.angle)
        self.blast_charges.append([self.player.pos + way * 30, CHARGE_FUSE, way * CHARGE_SPEED + self.player.vel * .25])
        self.play_sound('mining')

    def start_tractor(self):
        near = [e for e in self.enemies if e.alive and not e.boss and e.pos.distance_to(self.player.pos) <= HOLD_RANGE]
        contact = self.selected_hostile()
        target = contact if contact in near else min(near, key=lambda e: e.pos.distance_to(self.player.pos), default=None)
        self.held = (target, Vec2(target.pos)) if target else None
        self.play_sound('salvage')

    def start_siege(self):
        self.cancel_maneuver()
        self.play_sound('dock')

    def salvo_targets(self):
        ahead = Vec2(1, 0).rotate(self.player.angle)
        near = [e for e in self.enemies if e.alive and not e.cloaked and 0 < e.pos.distance_to(self.player.pos) <= SALVO_RANGE
                and abs((ahead.angle_to(e.pos - self.player.pos) + 180) % 360 - 180) <= SALVO_ARC]
        chosen = self.selected_hostile()
        return sorted(near, key=lambda e: (e is not chosen, e.pos.distance_to(self.player.pos)))

    def start_salvo(self):
        from game_data import WEAPONS
        from navigation import intercept_aim
        player, targets = self.player, self.salvo_targets()
        speed, reach = player.projectile_speed('missile_rack'), max(SALVO_RANGE, player.weapon_range('missile_rack'))
        for i in range(SALVO_SHOTS):
            enemy = targets[i % len(targets)]
            solution = intercept_aim(player.pos, player.vel, enemy.pos, enemy.vel, speed, reach / speed)
            aim = (solution[0] if solution else enemy.pos) - player.pos
            # Missiles at the same target fly side by side.
            side = i // len(targets) - (SALVO_SHOTS - 1) // len(targets) / 2
            way = aim.normalize().rotate(side * 3.5) if aim.length_squared() else Vec2(1, 0).rotate(player.angle)
            shot = Projectile(player.pos + way * 44 + way.rotate(90) * side * 9, way * speed + player.vel * .25, player.weapon_damage('missile_rack'),
                              'player', WEAPONS['missile_rack']['color'], reach / speed, 6, 'missile_rack')
            self.projectiles.append(shot)
            self.log_shot(shot)
        self.play_sound('missile', player.pos)

    def start_cloak(self):
        self.play_sound('void')
        self.fx.impact(self.player.pos, SMOKE, 1.6)

    def start_jammer(self):
        self.play_sound('scan')
        self.ability_ring(JAM_RANGE, VIOLET)

    def start_drones(self):
        self.drones = [Drone(self.player.pos + Vec2(0, 40).rotate(120 * i), i) for i in range(DRONES)]
        self.play_sound('boost')

    def start_rally(self):
        self.play_sound('reward')
        self.ability_ring(500, (255, 215, 120))
        from wingmen import pilot_stats
        limit = self.player.stats['shield_max']
        self.player.shield = min(limit, self.player.shield + limit * RALLY_SHIELD)
        for _, ship in self.active_wingmen():
            limit = pilot_stats(ship.pilot)['shield_max']
            ship.pilot['shield'] = min(limit, ship.pilot['shield'] + limit * RALLY_SHIELD)

    def wing_power(self):
        """What the ship you fly adds to your wingmen's damage."""
        return WING_DAMAGE.get(self.player.ship_id, 1.0) * (RALLY_WING if self.ability_running('rally') else 1.0)

    # ------------------------------------------------------------------
    # What hostiles see
    # ------------------------------------------------------------------
    def hidden(self):
        return self.ability_running('cloak')

    def signature(self):
        """The share of the usual range at which hostiles notice your ship."""
        return SIGNATURE.get(self.player.ship_id, 1.0)

    def ability_target(self, enemy, target):
        """What a hostile goes for, given what it would: a decoy takes your place."""
        if self.decoy and target is self.player and not enemy.boss and enemy.pos.distance_to(self.decoy.pos) <= DECOY_REACH:
            return self.decoy
        return target

    def jammed(self, enemy):
        return self.ability_running('jammer') and enemy.pos.distance_to(self.player.pos) <= JAM_RANGE

    def jam(self, enemy, shot):
        """Turn a shot from a jammed hostile away from where it was aimed."""
        if self.jammed(enemy):
            shot.vel = shot.vel.rotate(self.ability_rng.uniform(*JAM_SPREAD) * self.ability_rng.choice((-1, 1)))

    def leave_cloak(self, shot):
        """Firing gives you away, but the first shot comes as a surprise."""
        if self.hidden():
            shot.damage *= AMBUSH
            self.end_ability('cloak')

    # ------------------------------------------------------------------
    # Every flight frame
    # ------------------------------------------------------------------
    def update_abilities(self, dt):
        """Runs after hostiles and shots have moved."""
        self.ability_wait = [max(0.0, wait - dt) for wait in self.ability_wait]
        for key in list(self.ability_on):
            self.ability_on[key] -= dt
            if self.ability_on[key] <= 0:
                self.end_ability(key)
        player = self.player
        if self.ability_running('patch') and player.hull > 0:
            limit = self.patch_limit()
            if player.hull < limit:
                player.hull = min(limit, player.hull + player.stats['hull_max'] * PATCH_RATE * dt)
        if self.ability_running('tractor'):
            self.update_tractor(dt)
        self.update_decoy(dt)
        self.update_charges(dt)
        if self.drones:
            self.update_drones(dt)

    def update_tractor(self, dt):
        for item in self.loot:
            gap = self.player.pos - item.pos
            if 1 < gap.length() <= TRACTOR_RANGE:
                item.pos += gap.normalize() * min(gap.length(), TRACTOR_PULL * dt)
        if self.held:
            enemy, spot = self.held
            if enemy.alive and enemy in self.enemies:
                enemy.pos, enemy.vel = Vec2(spot), Vec2()
                enemy.cooldown, enemy.charge_time = max(enemy.cooldown, HOLD_SILENCE), 0.0
            else:
                self.held = None

    def update_decoy(self, dt):
        decoy = self.decoy
        if not decoy:
            return
        decoy.pos += decoy.vel * dt
        scale = self.hostile_damage_scale()
        for shot in self.projectiles:
            if shot.owner == 'enemy' and shot.life > 0 and shot.pos.distance_to(decoy.pos) < DECOY_RADIUS + shot.radius:
                decoy.take_damage(shot.damage * scale)
                self.fx.impact(shot.pos, shot.color)
                shot.life = 0
        if decoy.hull <= 0 or not self.ability_running('decoy'):
            self.ability_on.pop('decoy', None)
            self.fx.explosion(decoy.pos, 26, SMOKE)
            self.play_sound('explosion', decoy.pos)
            self.decoy = None

    def strike(self, enemy, damage, source, heading=None):
        """Damage from something other than a gun, noted in the combat log under your ship."""
        before = vitality(enemy)
        enemy.take_damage(damage, heading)
        self.log_ability_hit(enemy, before)
        self.note_engaged(enemy)
        self.floaters.append(FloatingText(str(int(before - vitality(enemy))), Vec2(enemy.pos), source, .75))

    def update_charges(self, dt):
        for charge in self.blast_charges:
            charge[0] += charge[2] * dt
            charge[1] -= dt
            if any(e.alive and e.pos.distance_to(charge[0]) <= CHARGE_TOUCH + e.radius for e in self.enemies):
                charge[1] = 0.0
            if charge[1] <= 0:
                self.fx.explosion(charge[0], CHARGE_RANGE * .5, (255, 190, 90))
                self.play_sound('explosion', charge[0])
                for enemy in self.enemies:
                    if enemy.alive and enemy.pos.distance_to(charge[0]) <= CHARGE_RANGE + enemy.radius:
                        self.strike(enemy, CHARGE_DAMAGE, YELLOW)
        self.blast_charges = [c for c in self.blast_charges if c[1] > 0]

    def update_drones(self, dt):
        scale = self.hostile_damage_scale()
        for drone in self.drones:
            near = [e for e in self.enemies if e.alive and not e.cloaked and e.pos.distance_to(self.player.pos) <= DRONE_REACH]
            target = min(near, key=lambda e: e.pos.distance_to(drone.pos), default=None)
            centre, circle = (target.pos, 170) if target else (self.player.pos, 95)
            offset = drone.pos - centre
            spot = centre + (offset.normalize() if offset.length_squared() > 1 else Vec2(1, 0)).rotate(40) * (circle + 22 * drone.turn)
            gap = spot - drone.pos
            speed = max(DRONE_SPEED, self.player.vel.length() * 1.2)
            drone.vel = drone.vel.lerp(gap.normalize() * min(speed, gap.length() * 4) if gap.length() > 2 else Vec2(), min(1.0, dt * 5))
            drone.pos += drone.vel * dt
            facing = target.pos - drone.pos if target else drone.vel
            if facing.length_squared() > 1:
                drone.angle = math.degrees(math.atan2(facing.y, facing.x))
            drone.cooldown -= dt
            if target and drone.cooldown <= 0 and facing.length() <= DRONE_RANGE:
                drone.cooldown = DRONE_COOLDOWN
                aim = (facing + target.vel * facing.length() / 780).normalize()
                self.wing_shots.append([Projectile(drone.pos + aim * 16, aim * 780, DRONE_DAMAGE * self.player.stats['damage_mult'], 'wingman',
                                                   SMOKE, DRONE_RANGE / 780, 3, 'pulse_laser'), {'drone': True}])
                self.play_sound('laser', drone.pos)
            for shot in self.projectiles:
                if shot.owner == 'enemy' and shot.life > 0 and shot.pos.distance_to(drone.pos) < 16 + shot.radius:
                    drone.hull -= shot.damage * scale
                    self.fx.impact(shot.pos, shot.color, .8)
                    shot.life = 0
            if drone.hull <= 0:
                self.fx.explosion(drone.pos, 16, SMOKE)
                self.play_sound('explosion', drone.pos)
        self.drones = [d for d in self.drones if d.hull > 0]
        if not self.drones:
            self.ability_on.pop('drones', None)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def ability_ring(self, reach, color):
        """A ring of sparks that shows how far something reached."""
        for i in range(0, 360, 12):
            self.fx.impact(self.player.pos + Vec2(reach, 0).rotate(i), color, .5)

    def draw_ship(self, flicker):
        """The player's ship, with whatever its ability shows."""
        surf, camera, player = self.screen, self.camera, self.player
        centre = player.pos - camera
        if self.hidden():
            ghost = rotate_sprite(self.assets.livery.sprite(player.ship_id), player.angle).copy()
            ghost.set_alpha(120)
            surf.blit(ghost, ghost.get_rect(center=centre))
            draw.circle(surf, SMOKE, centre, 46, 1)
            return
        player.draw(surf, camera, self.assets, flicker)
        if self.ability_running('overdrive'):
            engine_glow(surf, centre, player.angle, 30, 17, (255, 170, 80), 1.0, flicker)
        if self.ability_running('brace') or self.ability_running('siege'):
            color = (120, 200, 255) if self.ability_running('brace') else (255, 170, 90)
            points = [centre + Vec2(50, 0).rotate(60 * i) for i in range(6)]
            draw.polygon(surf, color, points, 3)
            if not flashes_reduced():
                add_glow(surf, centre, 62, color, .3)
        if self.ability_running('patch'):
            for i in (0, 120, 240):
                spot = centre + Vec2(40, 0).rotate(i + self.fx.time * 90)
                draw.line(surf, GREEN, spot - (6, 0), spot + (6, 0), 3)
                draw.line(surf, GREEN, spot - (0, 6), spot + (0, 6), 3)
        if self.ability_running('rally'):
            draw.circle(surf, (255, 215, 120), centre, 50, 2)
        if self.ability_running('jammer'):
            for i in range(0, 360, 45):
                at = i + self.fx.time * 40
                draw.line(surf, VIOLET, centre + Vec2(46, 0).rotate(at), centre + Vec2(56, 0).rotate(at + 18), 2)

    def draw_abilities(self):
        """What abilities put into space around the ship. Drawn under it."""
        surf, camera = self.screen, self.camera
        if self.held:
            draw.line(surf, (110, 255, 200), self.player.pos - camera, self.held[0].pos - camera, 3)
            draw.circle(surf, (110, 255, 200), self.held[0].pos - camera, self.held[0].radius + 14, 2)
        for spot, left, _ in self.blast_charges:
            at = spot - camera
            draw.circle(surf, YELLOW, at, CHARGE_RANGE, 1)
            draw.circle(surf, YELLOW, at, int(CHARGE_RANGE * left / CHARGE_FUSE), 2)
            draw.circle(surf, (255, 190, 90), at, 9)
        if self.decoy:
            at = self.decoy.pos - camera
            ghost = rotate_sprite(self.assets.livery.sprite(self.player.ship_id), self.decoy.angle).copy()
            ghost.set_alpha(150)
            surf.blit(ghost, ghost.get_rect(center=at))
            draw.circle(surf, SMOKE, at, 44, 2)
            draw.rect(surf, (35, 42, 58), (at.x - 26, at.y - 56, 52, 4))
            draw.rect(surf, SMOKE, (at.x - 26, at.y - 56, int(52 * max(0, self.decoy.hull) / DECOY_HULL), 4))
        if self.ability_running('jammer'):
            for enemy in self.enemies:
                if enemy.alive and self.jammed(enemy) and not enemy.cloaked:
                    at = enemy.pos - camera
                    for i in (-1, 0, 1):
                        x, y = at.x + i * 9, at.y - enemy.radius - 34
                        for start, end in (((x - 4, y), (x, y - 5)), ((x, y - 5), (x, y + 5)), ((x, y + 5), (x + 4, y))):
                            draw.line(surf, VIOLET, start, end, 2)
        if self.drones:
            sprite = self.wing_sprites.get('drone')
            if sprite is None:
                sprite = self.wing_sprites['drone'] = resized(self.assets.ships['viper'], (34, 34))
            for drone in self.drones:
                at = drone.pos - camera
                rotated = rotate_sprite(sprite, drone.angle)
                engine_glow(surf, at, drone.angle, 13, 4, SMOKE, .6)
                surf.blit(rotated, rotated.get_rect(center=at))

    def ability_chips(self):
        """(slot, where its button is) in the flight display."""
        slots = range(len(HULL_ABILITIES[self.player.ship_id]))
        return [(slot, CHIP.move(slot * (CHIP.w + CHIP_GAP), 0)) for slot in slots]

    def ability_key_name(self, slot):
        if getattr(self, 'pad_active', False) and self.pad_button_name(ACTIONS[slot]):
            return self.pad_button_name(ACTIONS[slot]).replace(' click', '')
        return pygame.key.name(self.settings['bindings'][ACTIONS[slot]]).upper()

    def draw_ability_chips(self):
        for slot, rect in self.ability_chips():
            key = self.ability_in(slot)
            data, left, wait = ABILITIES[key], self.ability_on.get(key, 0), self.ability_wait[slot]
            short = self.player.energy < data['energy']
            state = f'{left:.0f} s' if left > 0 else f'{math.ceil(wait)} s' if wait > 0 else 'energy' if short else ''
            color = GREEN if left > 0 else DIM if wait > 0 or short else WHITE
            draw.rect(self.screen, CARD if left > 0 else PANEL, rect, border_radius=6)
            draw.rect(self.screen, GREEN if left > 0 else EDGE if wait > 0 or short else CYAN, rect, 1, border_radius=6)
            share = left / data['time'] if left > 0 else 1 - wait / data['wait']
            draw.rect(self.screen, color, (rect.x + 6, rect.bottom - 5, int((rect.w - 12) * clamp(share, 0, 1)), 2))
            self.text(f'{self.ability_key_name(slot)} {data["short"]}', rect.x + 8, rect.y + 8,
                      rect.w - (60 if state else 14), color, self.small)
            if state:
                self.text(state, rect.right - 52, rect.y + 8, 48, color, self.small)

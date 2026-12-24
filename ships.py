"""The player ship and hostile ships."""
from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Tuple

import pygame

from combat import DESTRUCTION_SECONDS, RECOVERY_SECONDS, enemy_fire_delay
from fitting import calculate_stats, cargo_usage, fitted_items
from hostile_roles import AEGIS_ARC, AEGIS_PASS, AEGIS_TURN, CLOAK_TIME, SIPHON_RANGE, STRIKE_TIME
from game_data import (
    CYAN, DIM, ENEMY_STATS, MODULES, PURPLE, SHIP_HULLS, Vec2, WEAPONS, WHITE, WORLD_H, WORLD_W, YELLOW)
from maneuvers import limited
from objects import Assets, Mine, Projectile
from rendering import draw
from utils import clamp, normalized, rotate_sprite
from weapon_upgrades import extra_passes, upgrade_factor, weapon_title
from visual_fx import add_glow, engine_color, engine_glow, flashes_reduced


class Player:
    def __init__(self) -> None:
        self.pos = Vec2(WORLD_W / 2, WORLD_H / 2 + 180)
        self.vel = Vec2(0, 0)
        self.angle = -90.0
        self.ship_id = "rustwing"
        self.owned_ships = {"rustwing"}
        self.owned_weapons = {"pulse_laser", "kinetic_cannon", "missile_rack"}
        self.weapons = ["pulse_laser", "kinetic_cannon", "missile_rack"]
        self.selected_weapon = 0
        self.modules = {"engine": "ion_thruster", "shield": "civilian_shield", "utility": "basic_scanner"}
        self.owned_modules = {"ion_thruster", "civilian_shield", "basic_scanner"}
        self.extra_utilities = ["", ""]
        self.rigs = ["", ""]
        self.unlocked_research: set[str] = set()
        self.credits = 160
        self.inventory: Dict[str, int] = {"scrap": 12, "ore": 0, "weapon_parts": 0, "engine_parts": 0, "shield_parts": 0, "research_data": 0, "alien_fragments": 0}
        self.cargo_used = 0.0
        self.score = 0
        self.hull = 1.0
        self.shield = 1.0
        self.energy = 1.0
        self.weapon_cooldowns = {wid: 0.0 for wid in WEAPONS}
        self.scan_cooldown = 0.0
        self.dash_cooldown = 0.0
        self.dead_timer = 0.0
        self.recovery_timer = 0.0
        self.time_since_hit = 999.0
        self.stats: Dict[str, float] = {}
        self.skills: Dict[str, int] = {}   # Pilot skill ranks (pilot_skills); saved with the pilot, not the ship.
        self.effects: Dict[str, float] = {}   # What a running ship ability multiplies (abilities); never saved.
        self.weapon_upgrades: Dict[str, Dict[str, Any]] = {}   # Marks and specialties (weapon_upgrades).
        self.recalculate_stats(reset=True)

    def recalculate_stats(self, reset: bool = False) -> None:
        self.stats = calculate_stats(self, SHIP_HULLS, MODULES)
        self.cargo_used = float(cargo_usage(self.inventory))
        if reset:
            self.hull = self.stats["hull_max"]
            self.shield = self.stats["shield_max"]
            self.energy = self.stats["energy_max"]
        else:
            self.hull = max(0, min(self.hull, self.stats["hull_max"]))
            self.shield = max(0, min(self.shield, self.stats["shield_max"]))
            self.energy = min(self.energy, self.stats["energy_max"])

    def current_weapon(self) -> str:
        return self.weapons[self.selected_weapon % len(self.weapons)]

    def ability_wait_factor(self) -> float:
        """What Mk III trophies do to the waiting time of ship abilities."""
        return math.prod(item.get('ability_wait_mult', 1.0) for item in fitted_items(self, MODULES))

    def has_module_trait(self, trait: str) -> bool:
        return any(item.get(trait) for item in fitted_items(self, MODULES))

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, mouse_world: Vec2, in_combat: bool, desired_velocity=None, analog_move=None) -> None:
        self.recalculate_stats(reset=False)
        if self.hull <= 0:
            self.vel = Vec2()
            return
        self.recovery_timer = max(0, self.recovery_timer-dt)
        move = Vec2(0, 0)
        if keys[pygame.K_w] or keys[pygame.K_UP]: move.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]: move.y += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]: move.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]: move.x += 1
        accel = 570
        if desired_velocity is not None:
            self.vel += limited(desired_velocity - self.vel, accel * dt)
        elif analog_move is not None and analog_move.length_squared():
            # A controller stick: thrust in proportion to how far it is pushed.
            move = Vec2(analog_move)
            self.vel += move * accel * dt
        elif move.length_squared():
            self.vel += move.normalize() * accel * dt
        boosting = (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and self.has_module_trait("dash") and self.dash_cooldown <= 0 and self.energy > 12
        if boosting:
            aim = normalized(mouse_world - self.pos)
            if aim.length_squared():
                self.vel += aim * 620
                self.energy -= 12
                self.dash_cooldown = 1.15 if self.modules["engine"] == "micro_warp" else 1.8
        max_speed = self.stats["speed"]
        if self.vel.length() > max_speed:
            self.vel.scale_to_length(max_speed)
        if desired_velocity is None and not move.length_squared():
            self.vel *= 0.965 ** (dt * 60)
        self.pos += self.vel * dt
        self.pos.x = clamp(self.pos.x, 38, WORLD_W - 38)
        self.pos.y = clamp(self.pos.y, 38, WORLD_H - 38)
        aim = mouse_world - self.pos
        if aim.length_squared() > 1:
            self.angle = math.degrees(math.atan2(aim.y, aim.x))
        self.shield = min(self.stats["shield_max"], self.shield + self.stats["shield_regen"] * dt)
        self.energy = min(self.stats["energy_max"], self.energy + self.stats["energy_regen"] * dt)
        if self.has_module_trait("repair") and not in_combat and self.hull < self.stats["hull_max"]:
            self.hull = min(self.stats["hull_max"], self.hull + 1.5 * dt)
        self.scan_cooldown = max(0, self.scan_cooldown - dt)
        self.dash_cooldown = max(0, self.dash_cooldown - dt)
        self.time_since_hit += dt
        for wid in self.weapon_cooldowns:
            self.weapon_cooldowns[wid] = max(0, self.weapon_cooldowns[wid] - dt)
        if self.dead_timer > 0:
            self.dead_timer -= dt

    def weapon_damage(self, wid: str) -> float:
        dmg = WEAPONS[wid]["damage"] * self.stats.get("damage_mult", 1.0)
        dmg *= self.stats[WEAPONS[wid]["slot"] + "_damage_mult"]
        if wid == "pulse_laser" and "improved_laser" in self.unlocked_research: dmg *= 1.35
        if wid == "kinetic_cannon" and "kinetic_barrels" in self.unlocked_research: dmg *= 1.30
        if wid == "missile_rack" and "missile_guidance" in self.unlocked_research: dmg *= 1.25
        return dmg * upgrade_factor(self, wid, "damage")

    def projectile_speed(self, wid: str) -> float:
        spd = WEAPONS[wid]["speed"]
        if wid == "missile_rack": spd *= self.stats["missile_speed_mult"]
        if wid == "missile_rack" and "missile_guidance" in self.unlocked_research: spd *= 1.2
        return spd * upgrade_factor(self, wid, "speed")

    def weapon_title(self, wid: str) -> str:
        return weapon_title(self, wid)

    def weapon_cooldown(self, wid: str) -> float:
        return WEAPONS[wid]["cooldown"] * upgrade_factor(self, wid, "cooldown") * self.effects.get("reload", 1)

    def weapon_range(self, wid: str) -> float:
        return WEAPONS[wid]["range"] * upgrade_factor(self, wid, "range") * self.effects.get("range", 1)

    def weapon_energy_cost(self, wid: str) -> float:
        return WEAPONS[wid]["energy"] * self.stats.get("weapon_energy_mult", 1.0) * upgrade_factor(self, wid, "energy")

    def can_fire(self) -> bool:
        wid = self.current_weapon()
        return self.hull > 0 and self.dead_timer <= 0 and self.weapon_cooldowns[wid] <= 0 and self.energy >= self.weapon_energy_cost(wid)

    def fire(self) -> Optional[Projectile]:
        if not self.can_fire(): return None
        wid = self.current_weapon()
        data = WEAPONS[wid]
        self.energy -= self.weapon_energy_cost(wid)
        self.weapon_cooldowns[wid] = self.weapon_cooldown(wid)
        angle_rad = math.radians(self.angle)
        direction = Vec2(math.cos(angle_rad), math.sin(angle_rad))
        spd = self.projectile_speed(wid)
        life = self.weapon_range(wid) / max(1, spd)
        radius = 4
        if wid == "missile_rack": radius = 6
        if wid in ("railgun", "void_lance"): radius = 5
        return Projectile(self.pos + direction * 44, direction * spd + self.vel * 0.25, self.weapon_damage(wid), "player", data["color"], life, radius, wid, pierce=1 if wid in ("railgun", "void_lance") else 0, passes=extra_passes(self, wid))

    def take_damage(self, amount: float) -> float:
        if self.hull <= 0:
            self.hull = 0
            return 0.0
        if self.dead_timer > 0 or self.recovery_timer > 0 or not math.isfinite(amount) or amount <= 0:
            return 0.0
        amount *= self.effects.get("taken", 1)
        before = self.hull + self.shield
        self.time_since_hit = 0
        absorbed = min(self.shield, amount)
        self.shield = max(0, self.shield-absorbed)
        self.hull = max(0, self.hull-(amount-absorbed))
        if self.hull == 0:
            self.dead_timer = DESTRUCTION_SECONDS
            self.vel = Vec2()
        return before-self.hull-self.shield

    def respawn(self, protected_scrap=0) -> int:
        self.pos = Vec2(WORLD_W / 2, WORLD_H / 2 + 180)
        self.vel = Vec2(0, 0)
        self.hull = self.stats["hull_max"]
        self.shield = self.stats["shield_max"]
        self.energy = self.stats["energy_max"]
        lost = min(max(0, self.inventory.get("scrap", 0)-protected_scrap), 10)
        self.inventory["scrap"] = self.inventory.get("scrap", 0)-lost
        self.cargo_used = max(0, self.cargo_used - lost)
        self.dead_timer = 0
        self.recovery_timer = RECOVERY_SECONDS
        self.time_since_hit = 999.0
        self.recalculate_stats()
        return lost

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Assets, flicker: float = 1.0) -> None:
        img = assets.livery.sprite(self.ship_id)
        rotated = rotate_sprite(img, self.angle)
        centre = (self.pos.x - camera.x, self.pos.y - camera.y)
        thrust = min(1.0, self.vel.length() / max(1.0, self.stats["speed"]))
        engine_glow(surf, centre, self.angle, 30, 9, assets.livery.engine(self.ship_id), 0.35 + 0.65 * thrust, flicker)
        surf.blit(rotated, rotated.get_rect(center=centre))
        if self.shield > 0 and self.time_since_hit < 0.25:
            fade = 1 - self.time_since_hit / 0.25
            add_glow(surf, centre, 58, (60, 170, 255), 0.35 * fade, 0.8)
            if flashes_reduced():     # Otherwise the shield's own picture shows the hit.
                draw.circle(surf, CYAN, (int(centre[0]), int(centre[1])), 44, 2)



ELITE_GOLD = (255, 196, 80)
GUARDED_DAMAGE = 0.2

class Enemy:
    def __init__(self, kind: str, pos: Vec2, threat: int = 1) -> None:
        self.kind = kind
        data = ENEMY_STATS[kind]
        scale = 1 + (threat - 1) * 0.18
        if data.get("boss"):
            scale *= 1 + (threat - 1) * 0.12
        self.name = data["name"]
        self.pos = Vec2(pos)
        self.vel = Vec2(0, 0)
        self.angle = 0.0
        self.hull_max = data["hull"] * scale
        self.hull = self.hull_max
        self.shield_max = data["shield"] * scale
        self.shield = self.shield_max
        self.speed = data["speed"] * (1 + threat * 0.025)
        self.weapon_id = data["weapon"]
        self.fire_range = data["range"]
        self.cooldown_mult = data["cooldown_mult"]
        self.damage_mult = data["damage_mult"] * (1 + threat * 0.045)
        self.loot_table = data["loot"]
        self.behavior = data["behavior"]
        self.score = int(data["score"] * scale)
        self.boss = bool(data.get("boss"))
        self.radius = 42 if self.boss else 28
        self.cooldown = random.uniform(.8, 1.6)
        self.special_cd = 1.0 if kind == "forge_warden" else random.uniform(2.5, 5.0)
        self.charge_time = 0.0
        self.alive = True
        self.hit_flash = 0.0
        self.guarded = False   # Protected by live Hush nodes (long_echo); recomputed in flight, never saved.
        self.goal = None       # Where a tender or cloaked stalker is heading (hostile_roles), or a ship on the run (traffic); never saved.
        self.elite = ""   # An elites.ELITE_TRAITS key for elite hostiles.
        self.rank = 0     # Above 0 for a warlord in a rematch (warlords.py), which then has two phases.
        self.phase = 1

    @property
    def cloaked(self) -> bool:
        return self.behavior == "stalker" and self.special_cd > 0

    def update(self, dt: float, player: Player, damage_scale=1.0, lead=0.0, notice=1.0) -> Tuple[Optional[Projectile], List["Enemy"], List[Mine]]:
        """Move, act and maybe fire. `lead` (0-1) is how far ahead of a moving target shots are aimed;
        `notice` scales how close the target must be before the ship engages (see hazards.py)."""
        to_player = player.pos - self.pos
        dist = to_player.length()
        if not self.alive or player.hull <= 0:
            return None, [], []
        if dist > (1400 if self.boss else 1100) * notice:
            self.vel = Vec2()
            self.cooldown = max(0, self.cooldown-dt)
            self.charge_time = 0
            if self.behavior == "stalker":
                self.special_cd = -STRIKE_TIME     # In plain sight until it engages, then it cloaks.
            return None, [], []
        direction = normalized(to_player)
        desired = Vec2(0, 0)
        summons: List[Enemy] = []
        mines: List[Mine] = []

        if self.behavior == "rammer":
            desired = direction * self.speed * 1.15
            if dist < self.radius + 28:
                player.take_damage(20 * dt * damage_scale)
        elif self.behavior == "artillery":
            desired = -direction * self.speed if dist < self.fire_range * 0.62 else direction * self.speed * 0.75
        elif self.behavior == "kiter":
            desired = direction * self.speed if dist > self.fire_range * 0.82 else -direction * self.speed * 0.65 if dist < self.fire_range * 0.45 else direction.rotate(90) * self.speed * 0.35
        elif self.behavior == "flanker":
            desired = direction.rotate(75 if math.sin(pygame.time.get_ticks()/800 + self.pos.x) > 0 else -75) * self.speed * 0.75 + direction * self.speed * 0.25
        elif self.behavior == "guard":
            desired = direction * self.speed if dist > self.fire_range * 0.6 else direction.rotate(90) * self.speed * 0.25
        elif self.behavior in ("beamer", "boss_cult", "forge_warden"):
            desired = direction * self.speed * 0.35 if dist > self.fire_range * 0.8 else direction.rotate(70) * self.speed * 0.35
        elif self.behavior in ("teleporter", "boss_sentinel"):
            desired = direction * self.speed * 0.55 if dist > self.fire_range * 0.85 else direction.rotate(90) * self.speed * 0.45
            self.special_cd -= dt
            if self.special_cd <= 0 and dist < 820:
                self.pos += direction.rotate(random.choice([-90, 90])) * random.randint(160, 260)
                self.pos.x = clamp(self.pos.x, 80, WORLD_W - 80)
                self.pos.y = clamp(self.pos.y, 80, WORLD_H - 80)
                self.special_cd = random.uniform(3.0, 5.5)
        elif self.behavior in ("summoner", "boss_drone", "boss_raider", "boss_stoker"):
            desired = direction * self.speed if dist > self.fire_range * 0.72 else direction.rotate(65) * self.speed * 0.28
            self.special_cd -= dt
            if self.special_cd <= 0:
                summon_kind = "cutter_drone" if "drone" in self.behavior else "ashen_raker" if self.behavior == "boss_stoker" else "raider_scout"
                if self.behavior == "boss_raider" and random.random() < 0.35:
                    summon_kind = "missile_boat"
                summons.append(Enemy(summon_kind, self.pos + Vec2(random.randint(-90, 90), random.randint(-90, 90)), 2 if self.boss else 1))
                self.special_cd = random.uniform(10.0, 15.0)
        elif self.behavior == "stalker":
            self.special_cd -= dt
            if self.special_cd <= -STRIKE_TIME:
                self.special_cd = CLOAK_TIME
            side = direction.rotate(90)
            if side.dot(Vec2(WORLD_W / 2, WORLD_H / 2) - self.pos) < 0:
                side = -side      # Circle towards the middle of the system, not into its edge.
            if self.cloaked:
                desired = normalized(self.goal - self.pos) * self.speed if self.goal else direction.rotate(50) * self.speed if dist > 330 else side * self.speed * 0.7
            else:
                desired = direction * self.speed * 0.8 if dist > self.fire_range * 0.7 else side * self.speed * 0.7
        elif self.behavior == "tender":
            if dist < 450:
                desired = -direction * self.speed
            elif self.goal and self.goal.distance_to(self.pos) > 40:
                desired = normalized(self.goal - self.pos) * self.speed
        elif self.behavior == "runner":
            desired = (normalized(self.goal - self.pos) if self.goal else -direction) * self.speed
        elif self.behavior == "siphoner":
            desired = direction * self.speed if dist > SIPHON_RANGE * 0.75 else direction.rotate(90) * self.speed * 0.5
        elif self.behavior == "aegis":
            desired = direction * self.speed if dist > self.fire_range * 0.55 else Vec2(0, 0)
        elif self.behavior == "minelayer":
            desired = direction.rotate(90) * self.speed * 0.45
            self.special_cd -= dt
            if self.special_cd <= 0 and dist < 650:
                mines.append(Mine(Vec2(self.pos), damage=30))
                self.special_cd = 8.0
        else:
            desired = direction * self.speed

        if self.kind == "forge_warden" and self.hull <= self.hull_max * .5 and self.special_cd > 0:
            summons.extend(Enemy("mining_drone", self.pos + Vec2(x, 60), 1) for x in (-100, 100))
            self.special_cd = 0.0
        self.vel = self.vel.lerp(desired, min(1, dt * 1.8))
        self.pos += self.vel * dt
        inside = Vec2(clamp(self.pos.x, 40, WORLD_W - 40), clamp(self.pos.y, 40, WORLD_H - 40))
        # A ship held at the edge is not moving that way; aim assist and wingmen lead by its velocity.
        if inside.x != self.pos.x:
            self.vel.x = 0.0
        if inside.y != self.pos.y:
            self.vel.y = 0.0
        self.pos = inside
        if direction.length_squared():
            bearing = math.degrees(math.atan2(direction.y, direction.x))
            if self.behavior == "aegis":
                turn = (bearing - self.angle + 180) % 360 - 180
                self.angle += clamp(turn, -AEGIS_TURN * dt, AEGIS_TURN * dt)
            else:
                self.angle = bearing if self.behavior != "runner" else math.degrees(math.atan2(self.vel.y, self.vel.x))

        self.shield = min(self.shield_max, self.shield + (3 if self.kind == "forge_warden" else 4 if not self.boss else 7) * dt)
        self.cooldown = max(0, self.cooldown - dt)
        self.hit_flash = max(0, self.hit_flash - dt)

        shot = None
        aim = self.aim_direction(player, to_player, lead)
        # Beamships visibly charge before firing.
        if self.behavior in ("beamer", "boss_cult", "forge_warden") and dist < self.fire_range:
            if self.charge_time > 0:
                self.charge_time -= dt
                if self.charge_time <= 0:
                    shot = self.make_projectile(aim, charge_bonus=1.65)
                    base_delay = (1.5 if self.hull > self.hull_max*.5 else .9) if self.kind == "forge_warden" else WEAPONS[self.weapon_id]["cooldown"] * self.cooldown_mult + 1.0
                    self.cooldown = enemy_fire_delay(base_delay, self.boss)
            elif self.cooldown <= 0:
                self.charge_time = (1.1 if self.hull > self.hull_max*.5 else .7) if self.kind == "forge_warden" else .75 if not self.boss else .55
        elif dist < self.fire_range and self.cooldown <= 0 and not self.cloaked and self.faces(direction):
            shot = self.make_projectile(aim)
            self.cooldown = enemy_fire_delay(WEAPONS[self.weapon_id]["cooldown"] * self.cooldown_mult, self.boss)
            if self.boss and random.random() < 0.38:
                # Boss spread shot: return one now, spawn extras by special summons not here.
                pass
        return shot, summons, mines

    def faces(self, direction: Vec2) -> bool:
        """Whether something in this direction is in front. Only an Aegis cares: every other ship turns at once."""
        return self.behavior != "aegis" or abs((Vec2(1, 0).rotate(self.angle).angle_to(direction) + 180) % 360 - 180) <= AEGIS_ARC

    def aim_direction(self, target, offset: Vec2, lead: float) -> Vec2:
        """Unit vector to fire along: straight at the target, or `lead` of the way to where it will be."""
        velocity = getattr(target, 'vel', None)
        if lead <= 0 or velocity is None or not velocity.length_squared():
            return normalized(offset)
        flight = offset.length() / max(1.0, self.projectile_speed())
        return normalized(offset + Vec2(velocity) * flight * min(1.0, lead))

    def projectile_speed(self) -> float:
        return WEAPONS[self.weapon_id]["speed"] * (0.9 if self.weapon_id == "plasma_launcher" else 1.0)

    def make_projectile(self, direction: Vec2, charge_bonus: float = 1.0) -> Projectile:
        data = WEAPONS[self.weapon_id]
        spread = 0.03 if self.boss else 0.08
        aim = direction.rotate_rad(random.uniform(-spread, spread))
        dmg = data["damage"] * self.damage_mult * charge_bonus
        spd = self.projectile_speed()
        life = data["range"] / max(1, spd)
        radius = 6 if self.weapon_id in ("missile_rack", "plasma_launcher") else 4
        return Projectile(self.pos + aim * (self.radius + 6), aim * spd, dmg, "enemy", data["color"], life, radius, self.weapon_id, source=self.kind)

    def take_damage(self, amount: float, heading: Optional[Vec2] = None) -> float:
        """`heading` is the direction the shot flies in, for ships that block shots from the front."""
        self.hit_flash = 0.11
        amount *= self.damage_taken(heading)
        if self.cloaked:
            self.special_cd = 0.0
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
        if amount > 0:
            self.hull -= amount
        if self.hull <= 0:
            self.alive = False
        return amount

    def damage_taken(self, heading: Optional[Vec2] = None) -> float:
        """Share of incoming damage that gets through."""
        if self.behavior == "aegis" and heading and self.faces(-heading):
            return AEGIS_PASS
        return GUARDED_DAMAGE if self.guarded else 1.0

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Assets, font: pygame.font.Font) -> None:
        img = assets.enemies.get(self.kind)
        rotated = rotate_sprite(img, self.angle)
        screen = self.pos - camera
        if self.cloaked:
            ghost = rotated.copy()
            ghost.set_alpha(38)
            surf.blit(ghost, ghost.get_rect(center=screen))
            return
        if self.behavior == "aegis":
            points = [screen + Vec2(self.radius + 14, 0).rotate(self.angle + a) for a in range(-AEGIS_ARC, AEGIS_ARC + 1, 12)]
            for start, end in zip(points, points[1:]):
                draw.line(surf, (110, 255, 240), start, end, 4)
        engine_glow(surf, screen, self.angle, self.radius * 0.78, 6 + self.radius * 0.1, engine_color(self.kind), 0.8)
        surf.blit(rotated, rotated.get_rect(center=(self.pos.x - camera.x, self.pos.y - camera.y)))
        if self.hit_flash > 0:
            if not flashes_reduced():
                add_glow(surf, screen, self.radius + 14, (255, 235, 210), 0.35)
            draw.circle(surf, DIM if flashes_reduced() else WHITE, (int(screen.x), int(screen.y)), self.radius + 8, 2)
        if self.charge_time > 0:
            add_glow(surf, screen, self.radius + 30 * self.charge_time, PURPLE, 0.5)
            draw.circle(surf, PURPLE, (int(screen.x), int(screen.y)), self.radius + int(16 * self.charge_time), 2)
        w = 90 if self.boss else 62
        sx, sy = int(screen.x - w / 2), int(screen.y - self.radius - 20)
        rows = 2 if self.shield_max > 0 else 1
        draw.rect(surf, (6, 10, 18), (sx - 2, sy - (7 if rows == 2 else 0) - 2, w + 4, 6 + (7 if rows == 2 else 0) + 4), border_radius=3)
        draw.rect(surf, (52, 24, 30), (sx, sy, w, 5), border_radius=2)
        hull = int(w * clamp(self.hull / self.hull_max, 0, 1))
        if hull:
            draw.rect(surf, (232, 72, 72), (sx, sy, hull, 5), border_radius=2)
            draw.rect(surf, (255, 150, 140), (sx + 1, sy, max(0, hull - 2), 1))
        if self.shield_max > 0:
            draw.rect(surf, (18, 36, 52), (sx, sy - 7, w, 4), border_radius=2)
            shield = int(w * clamp(self.shield / self.shield_max, 0, 1))
            if shield:
                draw.rect(surf, CYAN, (sx, sy - 7, shield, 4), border_radius=2)
        if self.elite:
            # Elites: a gold ring and their name, so the mark never depends on color alone.
            draw.circle(surf, ELITE_GOLD, (int(screen.x), int(screen.y)), self.radius + 12, 2)
            label = font.render("Elite " + self.name, True, ELITE_GOLD)
            surf.blit(label, (int(screen.x - label.get_width()/2), sy - 25))
        if self.boss:
            label = font.render(self.name, True, YELLOW)
            surf.blit(label, (int(screen.x - label.get_width()/2), sy - 25))

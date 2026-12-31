"""One frame of the game: timers, your ship, hostiles, shots, losses, loot and the autosave clock.

``update`` is the only entry point. The steps run in a fixed order that saves, tests and combat
balance rely on, and they share the seeded random stream, so move or reorder them with care.
"""
from __future__ import annotations

from typing import List

import pygame

from audio_system import WEAPON_SOUNDS
from combat_log import vitality
from elites import ELITE_LOOT_BONUS
from hostile_roles import ROLE_LOOT_BONUS, ROLE_STATS
from game_data import GREEN, HEIGHT, RED, Vec2, WHITE, WIDTH, WORLD_H, WORLD_W, YELLOW
from gamepad import PadPressed
from objects import FloatingText, Mine
from paint import emit_trail
from preferences import FlightKeys
from ships import Enemy
from utils import clamp, resource_label
from visual_fx import effects_level, engine_color

MAX_HOSTILES = 24           # Summoned ships stop arriving above this.
SHIP_HIT_RADIUS = 34
PICKUP_RADIUS = 42
HOLD_FULL = "Cargo hold full. Return to station or research Expanded Cargo."
HEAVY_IMPACTS = ("railgun", "void_lance", "missile_rack")
PIERCING = ("railgun", "void_lance")
PIERCE_KEEP = .6             # Share of its damage that a rail or void shot has left for the ship behind.


class FlightLoopMixin:
    def update(self, dt: float) -> None:
        self.update_timers(dt)
        if self.state != "flight" or self.show_map:
            return
        self.tick_extraction_feedback(dt)
        self.fx.level = effects_level(self.settings["graphics_quality"])
        self.fx.update(dt)
        if self.simulation:
            self.update_simulation(dt)
            return
        if self.player.hull <= 0:
            self.update_destruction(dt)
            return
        shield, hull = self.player.shield, self.player.hull
        firing = self.update_player_ship(dt)
        self.update_hazard(dt)
        self.update_roles(dt)
        self.update_hostiles(dt)
        self.update_warlord(dt)
        self.update_elites(dt)
        self.update_operation(dt)
        self.update_mines(dt)
        self.update_rocks(dt)
        self.update_gravity(dt)
        self.update_outpost(dt)
        self.update_stories(dt)
        self.update_projectiles(dt)
        self.update_abilities(dt)
        self.update_wingmen(dt)
        self.update_traffic(dt)
        self.update_freighters(dt)
        self.update_boarding(dt)
        self.resolve_destroyed_hostiles()
        if self.player.hull <= 0:
            self.begin_destruction()
            return
        self.update_passengers(dt)
        self.update_mystery(dt)
        self.update_ashfall(dt)
        self.update_finale(dt)
        self.tick_combat_log(dt)
        self.update_special_contracts(dt)
        self.update_offensive(dt)
        self.update_industry(dt, firing=firing)
        self.update_loot(dt)
        self.play_hit_sounds(shield, hull)
        self.update_navigation()
        self.update_clocks(dt)
        self.tick_challenge(dt)

    # ------------------------------------------------------------------
    # Every frame, in menus too
    # ------------------------------------------------------------------
    def update_timers(self, dt: float) -> None:
        self.tick_interface(dt)
        self.tick_gamepad(dt)
        self.tick_first_flight()
        self.audio.update(self, dt)
        for n in self.notifications: n.time -= dt
        self.notifications = [n for n in self.notifications if n.time > 0]
        self.tick_captions(dt)
        for ft in self.floaters: ft.update(dt)
        self.floaters = [f for f in self.floaters if f.time > 0]

    def update_clocks(self, dt: float) -> None:
        self.play_seconds += dt
        self.autosave_elapsed += dt
        if self.autosave_elapsed >= self.settings["autosave_minutes"] * 60:
            self.autosave("timed checkpoint")

    # ------------------------------------------------------------------
    # Your ship
    # ------------------------------------------------------------------
    def aim_camera(self) -> None:
        self.camera = self.player.pos - Vec2(WIDTH/2, HEIGHT/2)
        self.camera.x = clamp(self.camera.x, 0, WORLD_W - WIDTH)
        self.camera.y = clamp(self.camera.y, 0, WORLD_H - HEIGHT)

    def update_player_ship(self, dt: float) -> bool:
        """Fly, aim and fire. Returns whether the fire control is active."""
        mouse_screen = self.mouse_position()
        self.aim_camera()
        mouse_world = self.pad_aim_point() or mouse_screen + self.camera
        keys = FlightKeys(PadPressed(pygame.key.get_pressed(), self.pad_held_keys()), self.settings["bindings"])
        desired_velocity = self.maneuver_velocity(dt, keys)
        old_boost = self.player.dash_cooldown
        hull = self.player.hull
        self.player.update(dt, keys, mouse_world, in_combat=bool(self.enemies), desired_velocity=desired_velocity,
                           analog_move=self.pad_move())
        self.player.hull = max(hull, min(self.player.hull, self.repair_limit())) if self.player.hull > hull else self.player.hull
        self.count_distance(dt)
        self.emit_engine_trail(dt)
        if self.player.dash_cooldown > old_boost:
            self.play_sound("boost")
        self.apply_aim_assist()
        firing = self.fire_active(bool(pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]))
        if firing and self.player.can_fire():
            shot = self.player.fire()
            if shot:
                self.leave_cloak(shot)
                self.projectiles.append(shot)
                self.log_shot(shot)
                self.fx.muzzle(shot.pos, self.player.angle, shot.color)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
        if self.scan_ring > 0:
            self.scan_ring = max(0, self.scan_ring - self.scan_reach() * dt * 1.4)
        return firing

    def emit_engine_trail(self, dt: float) -> None:
        speed = self.player.vel.length()
        if speed < 40 or self.hidden():
            return
        livery, sid = self.assets.livery, self.player.ship_id
        self._trail_debt = getattr(self, "_trail_debt", 0.0) + dt * (70 if self.fx.level >= 2 else 35) * min(1.0, speed / 300)
        while self._trail_debt >= 1:
            self._trail_debt -= 1
            emit_trail(self.fx, livery.trail(sid), self.player.pos, self.player.angle, livery.engine(sid))

    def count_distance(self, dt: float) -> None:
        self.distance_carry += self.player.vel.length() * dt
        if self.distance_carry >= 1:
            whole = int(self.distance_carry)
            self.distance_carry -= whole
            self.record_stat("distance", whole, check=False)

    # ------------------------------------------------------------------
    # Hostiles, mines and shots
    # ------------------------------------------------------------------
    def update_hostiles(self, dt: float) -> None:
        new_enemies: List[Enemy] = []
        new_mines: List[Mine] = []
        for enemy in self.enemies:
            old_charge = enemy.charge_time
            target = self.enemy_target(enemy)
            before = vitality(target) if target is self.player or target in self.wing_ships.values() else None
            shot, summons, mines = enemy.update(dt, target, self.hostile_damage_scale(), 0.0 if self.jammed(enemy) else self.hostile_lead(enemy),
                                                self.notice_factor(enemy, target))
            if before is not None:             # Ramming hurts during the hostile's own update.
                self.log_contact(enemy, target, before - vitality(target))
            if enemy.boss and enemy.charge_time > old_charge:
                self.play_sound("boss_charge", enemy.pos)
            if shot:
                self.jam(enemy, shot)
                self.projectiles.append(shot)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
            room = max(0, (self.arena_room() if self.arena else MAX_HOSTILES) - len(self.enemies) - len(new_enemies))
            new_enemies.extend(self.scale_hostile(s) for s in summons[:room])
            new_mines.extend(mines)
        self.enemies.extend(new_enemies)
        self.mines.extend(new_mines)

    def update_mines(self, dt: float) -> None:
        for mine in self.mines:
            mine.update(dt)
            if mine.armed <= 0 and self.player.pos.distance_to(mine.pos) < mine.radius:
                actual = self.take_hostile_damage(mine.damage)
                self.log_hurt('mines', actual)
                self.show_player_damage(actual, 1.0)
                mine.life = 0
        self.mines = [m for m in self.mines if m.life > 0]

    def update_projectiles(self, dt: float) -> None:
        for proj in self.projectiles:
            proj.update(dt)
            if proj.owner == "player":
                self.hit_hostile(proj)
            elif proj.pos.distance_to(self.player.pos) < SHIP_HIT_RADIUS + proj.radius:
                actual = self.take_hostile_damage(proj.damage)
                self.log_hurt(proj.source, actual)
                self.fx.impact(proj.pos, (90, 190, 255) if self.player.shield > 0 else proj.color)
                if self.player.shield > 0:
                    self.fx.shield_hit(self.player.pos, proj.pos, 46, self.player.vel)
                self.show_player_damage(actual, 0.8)
                proj.life = 0
        self.projectiles = [p for p in self.projectiles if p.life > 0 and -100 <= p.pos.x <= WORLD_W + 100 and -100 <= p.pos.y <= WORLD_H + 100]

    def hit_hostile(self, proj) -> None:
        """Damage the first hostile this shot of yours touches."""
        enemy = next((e for e in self.enemies if e.alive and not any(e is p for p in proj.passed) and proj.pos.distance_to(e.pos) < e.radius + proj.radius), None)
        if enemy is None:
            return
        passed = enemy.damage_taken(proj.vel)
        before = vitality(enemy)
        enemy.take_damage(proj.damage, proj.vel)
        self.log_hit(enemy, before, proj)
        self.note_engaged(enemy)
        if enemy.shield > 0:
            self.fx.shield_hit(enemy.pos, proj.pos, enemy.radius * 1.35 + 6, enemy.vel)
        self.fx.impact(proj.pos, proj.color, 1.4 if proj.weapon_id in HEAVY_IMPACTS else 1.0)
        self.play_sound("impact", enemy.pos)
        self.floaters.append(FloatingText(str(int(proj.damage * passed)), Vec2(enemy.pos),
                                          YELLOW if proj.weapon_id in PIERCING else WHITE, 0.75))
        proj.passed.append(enemy)            # A shot that flies on never hits the same ship again.
        if proj.pierce > 0:
            proj.pierce -= 1
            proj.damage *= PIERCE_KEEP
        elif proj.passes > 0:
            proj.passes -= 1
        else:
            proj.life = 0

    def play_hit_sounds(self, shield: float, hull: float) -> None:
        """`shield` and `hull` are what the ship had at the start of the frame."""
        if self.player.hull < hull:
            self.play_sound("hull_hit")
        elif self.player.shield < shield:
            self.play_sound("shield_hit")

    def show_player_damage(self, amount: float, seconds: float) -> None:
        if amount:
            self.floaters.append(FloatingText(f"-{int(amount)}", Vec2(self.player.pos), RED, seconds))

    def resolve_destroyed_hostiles(self, disabled=None) -> None:
        """Wrecks, loot, score and progress for every hostile destroyed this frame. `disabled` is one that you have just
        disabled instead (boarding.py): it counts the same, but does not explode or drop anything yet."""
        dead = [e for e in self.enemies if not e.alive]
        for e in dead:
            system = self.systems[self.current_system]
            if e is not disabled:
                self.fx.explosion(e.pos, e.radius * (1.4 if e.boss else 1.0), engine_color(e.kind))
                self.play_sound("explosion", e.pos)
            if self.civilian_destroyed(e):
                continue
            yours = e not in self.patrol_kills
            if yours:
                self.reward_kill(e, system, drops=e is not disabled)
            self.progress_missions("kill", e.kind, 1, system.system_id)
            self.ease_unrest(1)
            if e.rank:
                self.win_rematch(e)
            else:
                self.unlock_blueprint_from_boss(e.kind)
            if e.boss:
                self.log_boss(e)
            self.expedition_enemy_defeated(e)
            self.operation_enemy_defeated(e)
            self.story_enemy_defeated(e)
            self.ashfall_enemy_defeated(e)
            self.finale_hears_of(e)
            if yours:
                self.record_stat("kills", check=False)
            if e.boss:
                self.record_stat("bosses", check=False)
        if dead:
            self.check_achievements()
        self.enemies = [e for e in self.enemies if e.alive]

    def reward_kill(self, e, system, drops=True) -> None:
        """Wreck, loot and score, except for hostiles a patrol destroyed on its own."""
        if drops:
            self.spawn_salvage_wreck(e)
            bonus = 2 + e.rank if e.boss else (ELITE_LOOT_BONUS if e.elite else 0) + (ROLE_LOOT_BONUS if e.kind in ROLE_STATS else 0)
            self.spawn_loot_bundle(e.pos, e.loot_table, system.difficulty, bonus)
        self.elite_destroyed(e, blast=drops)
        self.player.score += e.score
        self.floaters.append(FloatingText(f"+{e.score}", Vec2(e.pos), GREEN, 1.2))

    # ------------------------------------------------------------------
    # Loot and rewards
    # ------------------------------------------------------------------
    def update_loot(self, dt: float) -> None:
        magnet = self.player.has_module_trait("magnet")
        for item in self.loot:
            item.update(dt, self.player.pos, magnet)
            if item.pos.distance_to(self.player.pos) < PICKUP_RADIUS:
                self.collect_loot_item(item)
        self.loot = [l for l in self.loot if not l.picked]

    def collect_loot_item(self, item) -> None:
        if item.cargo_cost() != 0 and self.player.cargo_used + item.cargo_cost() > self.player.stats["cargo_max"]:
            if not any(n.text == HOLD_FULL for n in self.notifications):     # Not every frame beside the item.
                self.notify(HOLD_FULL, 2.2, RED)
            return
        item.picked = True
        self.play_sound("pickup", item.pos)
        if item.kind == "credits":
            self.player.credits += item.amount
            self.record_stat("credits_earned", item.amount)
        elif item.kind.endswith("blueprint"):
            self.apply_blueprint(item.kind)
        else:
            self.player.inventory[item.kind] = self.player.inventory.get(item.kind, 0) + item.amount
        self.player.cargo_used += item.cargo_cost()
        self.floaters.append(FloatingText(f"+{item.amount} {resource_label(item.kind)}", Vec2(item.pos), item.color(), 0.9))

    def unlock_blueprint_from_boss(self, kind: str) -> None:
        if kind == "grim_voss":
            self.player.owned_weapons.add("railgun")
            self.notify("Boss defeated: Railgun prototype added to your weapon inventory.", 4, YELLOW)
        elif kind == "excavator_prime":
            self.player.unlocked_research.add("salvage_drone")
            self.notify("Boss defeated: Salvage Drone research unlocked.", 4, YELLOW)
        elif kind == "hollow_prophet":
            self.player.unlocked_research.add("phase_shield")
            self.notify("Boss defeated: Phase Shield research unlocked.", 4, YELLOW)
        elif kind == "warden_axiom":
            self.player.unlocked_research.add("void_lance_research")
            self.player.owned_weapons.add("void_lance")
            self.notify("Final guardian defeated: Void Lance unlocked.", 5, YELLOW)
        elif kind == "stoker":
            self.notify("The Stoker is beaten. Its fires go out one by one.", 5, YELLOW)
        self.award_boss_trophy(kind)
        if kind == "warden_axiom":
            self.announce_new_game_plus()

    def apply_blueprint(self, kind: str) -> None:
        if kind == "reaver_blueprint": self.player.owned_weapons.add("railgun")
        elif kind == "salvage_blueprint": self.player.unlocked_research.add("salvage_drone")
        elif kind == "phase_blueprint": self.player.unlocked_research.add("phase_shield")
        elif kind == "void_blueprint": self.player.owned_weapons.add("void_lance"); self.player.unlocked_research.add("void_lance_research")
        self.notify(f"Blueprint recovered: {resource_label(kind)}", 3.5, YELLOW)

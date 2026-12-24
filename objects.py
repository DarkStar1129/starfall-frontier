"""Art loading and simple world objects: notifications, projectiles, mines, loot, starfield."""
from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import pygame

from game_data import (
    ASSET_DIR, BLACK, BLUE, CYAN, DIM, ENEMY_STATS, HEIGHT, ORANGE, PURPLE, RARITY_COLORS, RED,
    SHIP_HULLS, TEAL, Vec2, WEAPONS, WHITE, WIDTH, WORLD_H, WORLD_W, YELLOW)
from paint import Livery
from rendering import Artwork, draw, dyed, rotate_artwork
from gravity import WELL_ART, well_art
from hazards import ROCK_SIZES, ROCK_SPRITE
from utils import resized, safe_load
from visual_fx import Backdrop, STAR_TINTS, add_glow, scaled


class Assets:
    def __init__(self) -> None:
        self.ships = {sid: safe_load(os.path.join(ASSET_DIR, "ships", data["sprite"]), (76, 76), BLUE) for sid, data in SHIP_HULLS.items()}
        self.livery = Livery(self.ships)      # The player's ships as they are painted; `ships` is the factory art.
        self.enemies = {eid: safe_load(os.path.join(ASSET_DIR, "enemies", data["sprite"]), (98 if data.get("boss") else 68, 98 if data.get("boss") else 68), RED) for eid, data in ENEMY_STATS.items()}
        self.dark: Dict[str, pygame.Surface] = {}
        self.outpost = safe_load(os.path.join(ASSET_DIR, "environment", "outpost.png"), (150, 150), CYAN)
        self.station = safe_load(os.path.join(ASSET_DIR, "environment", "station.png"), (190, 190), CYAN)
        self.asteroid = safe_load(os.path.join(ASSET_DIR, "environment", "asteroid.png"), (82, 82), (135, 120, 105))
        self.field_rocks = [resized(self.asteroid, (size, size)) for size in (82, 64, 74, 54)]
        self.well = Artwork(well_art(512), (WELL_ART,) * 2)
        self.rocks = {r: safe_load(os.path.join(ASSET_DIR, "environment", "asteroid.png"), (round(r * ROCK_SPRITE),) * 2, (135, 120, 105)) for r in ROCK_SIZES}
        self.ore = safe_load(os.path.join(ASSET_DIR, "environment", "ore_asteroid.png"), (92, 92), ORANGE)
        self.wreck = safe_load(os.path.join(ASSET_DIR, "environment", "wreck.png"), (112, 78), DIM)
        self.cache = safe_load(os.path.join(ASSET_DIR, "environment", "cache.png"), (64, 64), YELLOW)
        self.ruin = safe_load(os.path.join(ASSET_DIR, "environment", "alien_ruin.png"), (112, 112), PURPLE)
        self.beacon = safe_load(os.path.join(ASSET_DIR, "environment", "beacon.png"), (78, 78), TEAL)
        self.nebula = safe_load(os.path.join(ASSET_DIR, "environment", "nebula.png"), (190, 180), PURPLE)
        self.nebulae = [self.nebula] + [safe_load(os.path.join(ASSET_DIR, "environment", f"nebula_{name}.png"), (190, 180), PURPLE)
                                        for name in ("teal", "red", "green")]
        self.derelict = safe_load(os.path.join(ASSET_DIR, "environment", "derelict.png"), (190, 190), DIM)
        self.containers = [self.cache] + [safe_load(os.path.join(ASSET_DIR, "environment", f"{name}.png"), (64, 64), YELLOW)
                                          for name in ("cargo_pod", "capsule")]
        self.mine = safe_load(os.path.join(ASSET_DIR, "projectiles", "mine.png"), (30, 30), PURPLE)
        self.gem = safe_load(os.path.join(ASSET_DIR, "projectiles", "gem.png"), (22, 22), WHITE)
        self.gems: Dict[Tuple[Tuple[int, ...], int], pygame.Surface] = {}
        self.projectiles = {
            "laser": safe_load(os.path.join(ASSET_DIR, "projectiles", "laser_blue.png"), (62, 18), CYAN),
            "hostile_laser": safe_load(os.path.join(ASSET_DIR, "projectiles", "laser.png"), (62, 18), RED),
            "kinetic": safe_load(os.path.join(ASSET_DIR, "projectiles", "kinetic.png"), (52, 16), ORANGE),
            "missile": safe_load(os.path.join(ASSET_DIR, "projectiles", "missile.png"), (66, 23), RED),
            "plasma": safe_load(os.path.join(ASSET_DIR, "projectiles", "plasma.png"), (68, 24), PURPLE),
            "rail": safe_load(os.path.join(ASSET_DIR, "projectiles", "rail.png"), (90, 18), YELLOW),
            "void": safe_load(os.path.join(ASSET_DIR, "projectiles", "void.png"), (118, 25), TEAL),
        }

    def disabled(self, kind) -> pygame.Surface:
        """A hostile with its lights out."""
        if kind not in self.dark:
            self.dark[kind] = dyed(self.enemies[kind], (120, 128, 145))
        return self.dark[kind]

    def crystal(self, color, turn: int) -> pygame.Surface:
        """A loot crystal in a color, at one of 16 steps of its spin."""
        color = tuple(color)[:3]
        turn = min(turn % 16, -turn % 16)
        image = self.gems.get((color, turn))
        if image is None:
            source = getattr(self.gem, "original", self.gem).copy()
            source.fill(tuple(min(255, c + 40) for c in color) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            image = self.gems[color, turn] = Artwork(source, (max(4, round(22 * abs(math.cos(turn * math.pi / 16)))), 22))
        return image


@dataclass
class Notification:
    text: str
    time: float = 3.2
    color: Tuple[int, int, int] = WHITE


@dataclass
class FloatingText:
    text: str
    pos: Vec2
    color: Tuple[int, int, int]
    time: float = 1.0

    def update(self, dt: float) -> None:
        self.time -= dt
        self.pos.y -= 36 * dt


@dataclass
class Projectile:
    pos: Vec2
    vel: Vec2
    damage: float
    owner: str
    color: Tuple[int, int, int]
    life: float
    radius: int
    weapon_id: str
    pierce: int = 0          # Ships that a rail or void shot flies on through, with PIERCE_KEEP of its damage left.
    passes: int = 0          # The same from an Overpenetrator, on top.
    passed: list = field(default_factory=list)      # What it has hit, which it no longer hits. Never saved.
    source: str = ''         # The kind of hostile that fired it (combat log).
    landed: bool = False     # Whether it has hit anything yet (combat log).

    def update(self, dt: float) -> None:
        self.pos += self.vel * dt
        self.life -= dt

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Optional[Assets] = None) -> None:
        screen = self.pos - camera
        projectile_key = WEAPONS.get(self.weapon_id, {}).get("projectile", self.weapon_id)
        if self.owner == "enemy" and projectile_key == "laser":
            projectile_key = "hostile_laser"
        if assets is not None and projectile_key in getattr(assets, "projectiles", {}):
            sprite = assets.projectiles[projectile_key]
            if self.vel.length_squared():
                angle = math.degrees(math.atan2(self.vel.y, self.vel.x))
                sprite = rotate_artwork(sprite, -angle)
            surf.blit(sprite, sprite.get_rect(center=(int(screen.x), int(screen.y))))
            self.draw_glow(surf, screen)
            return
        if self.weapon_id in ("missile_rack",):
            draw.circle(surf, self.color, (int(screen.x), int(screen.y)), self.radius + 2)
            draw.circle(surf, YELLOW, (int(screen.x), int(screen.y)), max(2, self.radius - 1))
        elif self.weapon_id in ("railgun", "void_lance"):
            if self.vel.length_squared():
                tail = screen - self.vel.normalize() * 34
                draw.line(surf, self.color, screen, tail, self.radius * 2 + 1)
                draw.circle(surf, WHITE, (int(screen.x), int(screen.y)), max(2, self.radius - 1))
        else:
            if self.vel.length_squared():
                tail = screen - self.vel.normalize() * 22
                draw.line(surf, self.color, screen, tail, self.radius * 2)
            draw.circle(surf, self.color, (int(screen.x), int(screen.y)), self.radius)
        self.draw_glow(surf, screen)

    def draw_glow(self, surf: pygame.Surface, screen: Vec2) -> None:
        heavy = self.weapon_id in ("railgun", "void_lance", "missile_rack", "plasma_launcher")
        add_glow(surf, screen, self.radius * (6 if heavy else 4.5), RED if self.owner == "enemy" and self.weapon_id == "pulse_laser" else self.color, .85 if heavy else .7)


@dataclass
class Mine:
    pos: Vec2
    radius: float = 95
    armed: float = 0.65
    life: float = 9.0
    damage: float = 28

    def update(self, dt: float) -> None:
        self.armed -= dt
        self.life -= dt

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Optional[Assets] = None) -> None:
        screen = self.pos - camera
        color = PURPLE if self.armed <= 0 else DIM
        if self.armed <= 0:
            add_glow(surf, screen, 26, PURPLE, .45 + .25 * math.sin(self.life * 9))
        if assets is None:
            draw.circle(surf, color, (int(screen.x), int(screen.y)), 10)
        else:
            surf.blit(assets.mine, assets.mine.get_rect(center=(int(screen.x), int(screen.y))))
        draw.circle(surf, color, (int(screen.x), int(screen.y)), int(self.radius), 1)


@dataclass
class Loot:
    kind: str
    amount: int
    pos: Vec2
    rarity: str = "common"
    vel: Vec2 = field(default_factory=lambda: Vec2(0, 0))
    picked: bool = False

    def cargo_cost(self) -> int:
        if self.kind in ("credits", "research_data", "alien_fragments") or self.kind.endswith("blueprint"):
            return 0
        return max(1, self.amount)

    def update(self, dt: float, player_pos: Vec2, magnet: bool) -> None:
        if magnet:
            to_player = player_pos - self.pos
            if 0 < to_player.length() < 450:
                self.vel += to_player.normalize() * 270 * dt
        self.vel *= 0.95
        self.pos += self.vel * dt

    def color(self) -> Tuple[int, int, int]:
        if self.rarity in RARITY_COLORS:
            return RARITY_COLORS[self.rarity]
        return {
            "credits": YELLOW, "scrap": DIM, "ore": ORANGE, "weapon_parts": RED,
            "engine_parts": BLUE, "shield_parts": CYAN, "research_data": PURPLE,
            "alien_fragments": TEAL,
        }.get(self.kind, WHITE)

    def draw(self, surf: pygame.Surface, camera: Vec2, font: pygame.font.Font, assets: Assets) -> None:
        screen = self.pos - camera
        color = self.color()
        spin = pygame.time.get_ticks() / 700 + (self.pos.x + self.pos.y) * 0.01
        add_glow(surf, screen, 26 if self.rarity in ("rare", "epic", "legendary") else 20, color, .75)
        crystal = assets.crystal(color, int(spin * 5))
        surf.blit(crystal, crystal.get_rect(center=(round(screen.x), round(screen.y))))
        if self.rarity in ("rare", "epic", "legendary"):
            draw.circle(surf, self.color(), (int(screen.x), int(screen.y)), 17, 1)
        if self.kind in ("research_data", "alien_fragments") or self.kind.endswith("blueprint"):
            label = font.render(str(self.amount) if not self.kind.endswith("blueprint") else "BP", True, WHITE)
            surf.blit(label, (int(screen.x + 10), int(screen.y - 8)))


class Starfield:
    """Per-system painted sky (visual_fx.Backdrop) plus drifting foreground stars for depth."""
    def __init__(self) -> None:
        self.backdrop = Backdrop()
        rng = random.Random(4461)
        self.stars = []
        for _ in range(320):
            self.stars.append((rng.randint(0, WORLD_W), rng.randint(0, WORLD_H), rng.choice([1, 1, 1, 2]), rng.choice([0.35, 0.5, 0.7, 1.0])))

    def draw(self, surf: pygame.Surface, camera: Vec2, hazard="Clear", seed=None) -> None:
        if seed is None:
            surf.fill(BLACK)
        else:
            self.backdrop.draw(surf, camera, (WORLD_W, WORLD_H), hazard, seed)
        for x, y, r, parallax in self.stars:
            sx = (x - camera.x * parallax) % WORLD_W
            sy = (y - camera.y * parallax) % WORLD_H
            if -5 <= sx <= WIDTH + 5 and -5 <= sy <= HEIGHT + 5:
                tint = STAR_TINTS[(x + y) % len(STAR_TINTS)]
                add_glow(surf, (sx, sy), 1.1 + r * 0.9, scaled(tint, 0.45 + 0.55 * parallax), 1.0, 0.8)

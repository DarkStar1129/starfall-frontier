"""
Starfall Frontier - Linux-ready space exploration/combat prototype.

Controls
========
Flight:
  W/A/S/D or Arrow Keys   Move/strafe
  Mouse                   Aim
  Left Mouse or Space     Fire selected weapon
  1/2/3                   Select weapon slot
  Tab                     Cycle weapon
  Q                       Scanner pulse
  E                       Interact with station or nearby POI
  M                       Toggle map overlay
  G                       Travel / sector map (jump near station or beacon)
  J                       Local contacts / waypoints
  K                       Exploration journal and blueprints
  O                       Operation Silent Forge mission journal
  B / N / I               Approach / orbit / keep at range
  X / Z                   Stop ship / flight command options
  F                       Start / stop mining or salvaging
  Right Mouse             Select a contact
  T / Y / U               Nearest hostile / next hostile / clear target
  L                       Toggle optional aim assist
  R / V / C               Route home / waypoint to target / clear waypoint
  Esc                     Pause menu / back
  F11                     Toggle fullscreen
  P                       Pause
  H                       Open / close paused flight help
  F5 / F9                 Quick save / quick load

Station:
  R Repair, 1 Research, 2 Equipment, 3 Mission Board, 4 Shipyard, 5 Sector Map
  6 Cargo exchange, 7 Station hangar, O Silent Forge, S Save, L Load, Esc Back/Undock

Install:
  bash setup_linux.sh
  bash run_linux.sh
"""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
import math
import os
import random
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from platform_support import BASE_DIR, save_directory

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame
except ImportError:
    print("Pygame is required to run Starfall Frontier.")
    print("On Linux run: bash setup_linux.sh, then bash run_linux.sh")
    sys.exit(1)

from rendering import draw, Artwork, Canvas, rotate_artwork, render_size
from version import VERSION, APP_TITLE, SAVE_VERSION
from video import VideoMixin
from visual_fx import Backdrop, ParticleField, STAR_TINTS, PLAYER_ENGINE, add_glow, effects_level, engine_color, engine_glow, scaled
from persistence import SLOTS, encode, object_data, restore_object, read_json, write_slot, list_slots
from preferences import FlightKeys, load_settings
from interface import InterfaceMixin
from navigation import NavigationMixin
from expedition import (ExpeditionMixin, STORY_FIELDS, empty_expedition, install_expedition_data,
                        add_expedition_sites, validate_story_fields, validate_expedition)
from reputation import (ReputationMixin, FACTIONS, empty_reputation, install_reputation_data,
                        validate_reputation, migrate_reputation, mission_faction, discovery_faction)
from fleet import FleetMixin
from fleet_data import install_fleet_data
from maneuvers import ManeuverMixin, validate_maneuver, limited
from logistics import LogisticsMixin, empty_hangars, validate_hangars
from industry import (IndustryMixin, RESOURCE_FIELDS, install_industry_data, add_resource_sites,
                      validate_resource_fields, validate_resource_systems, resource_summary)
from fitting import (FittingMixin, HULL_FITTING, install_fitting_data, calculate_stats,
                     fitted_items, cargo_usage, validate_fitting_shape, fitting_errors, validate_presets)
from discovery_content import install_modules, TYPES
from route_planner import RoutePlannerMixin, empty_route, validate_route, jump_cost, JUMP_REACH, REVEAL_RADIUS
from contracts import ContractMixin
from market import MarketMixin
from contract_board import MAX_OPEN_OFFERS, ContractBoardMixin, empty_board, is_offer, validate_board, validate_mission_records
from varied_sites import (VariedSitesMixin, SITE_FIELDS, SITES, add_varied_sites,
                          validate_site_fields, validate_site_systems, site_status)
from exploration import (ExplorationMixin, DISCOVERY_FIELDS, empty_exploration,
                         add_discovery_sites, validate_discovery_fields, validate_exploration)

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

WIDTH, HEIGHT = 1280, 720
FPS = 60
WORLD_W, WORLD_H = 5600, 5600
ASSET_DIR = os.path.join(BASE_DIR, "assets")

WHITE = (238, 245, 255)
DIM = (145, 160, 184)
CYAN = (75, 210, 255)
BLUE = (76, 145, 255)
GREEN = (95, 235, 135)
YELLOW = (255, 223, 99)
ORANGE = (255, 145, 54)
RED = (255, 76, 70)
PURPLE = (176, 104, 255)
TEAL = (84, 255, 214)
BLACK = (5, 8, 14)
PANEL = (13, 20, 34)
PANEL_2 = (22, 32, 52)
PANEL_3 = (31, 43, 68)

Vec2 = pygame.math.Vector2

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def distance(a: Vec2, b: Vec2) -> float:
    return (a - b).length()


def normalized(v: Vec2) -> Vec2:
    if v.length_squared() <= 0.0001:
        return Vec2(0, 0)
    return v.normalize()


def weighted_choice(options: List[Tuple[str, int]]) -> str:
    total = sum(weight for _, weight in options)
    roll = random.randint(1, total)
    current = 0
    for value, weight in options:
        current += weight
        if roll <= current:
            return value
    return options[-1][0]


def random_point_away_from(center: Vec2, min_dist: float, margin: int = 420) -> Vec2:
    for _ in range(200):
        p = Vec2(random.randint(margin, WORLD_W - margin), random.randint(margin, WORLD_H - margin))
        if p.distance_to(center) >= min_dist:
            return p
    return Vec2(random.randint(margin, WORLD_W - margin), random.randint(margin, WORLD_H - margin))


def draw_bar(surf: pygame.Surface, rect: pygame.Rect, value: float, max_value: float, color: Tuple[int, int, int], label: str, font: pygame.font.Font) -> None:
    draw.rect(surf, (35, 42, 58), rect, border_radius=5)
    ratio = clamp(value / max_value if max_value else 0, 0, 1)
    fill = pygame.Rect(rect.x, rect.y, int(rect.w * ratio), rect.h)
    draw.rect(surf, color, fill, border_radius=5)
    draw.rect(surf, (82, 98, 130), rect, 1, border_radius=5)
    text = font.render(f"{label}: {int(value)}/{int(max_value)}", True, WHITE)
    surf.blit(text, (rect.x + 8, rect.y + 2))


def safe_load(path: str, size: Tuple[int, int], color: Tuple[int, int, int]) -> pygame.Surface:
    try:
        image = pygame.image.load(path).convert_alpha()
        return Artwork(image, size)
    except Exception:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        draw.polygon(surf, color, [(size[0]//2, 2), (size[0]-4, size[1]-5), (size[0]//2, size[1]-12), (4, size[1]-5)])
        draw.circle(surf, (255, 255, 255, 160), (size[0]//2, size[1]//2), max(2, min(size)//8), 1)
        return surf


def rotate_sprite(surface: pygame.Surface, angle_degrees: float) -> pygame.Surface:
    # Art faces up (-90 in screen coordinates). Pygame rotates counterclockwise,
    # while atan2 on screen coordinates increases clockwise toward down.
    return rotate_artwork(surface, -angle_degrees - 90)


def resource_label(kind: str) -> str:
    return kind.replace("_", " ").title()


def fmt_cost(cost: Dict[str, int]) -> str:
    return ", ".join(f"{v} {resource_label(k)}" for k, v in cost.items()) if cost else "Free"


# -----------------------------------------------------------------------------
# Data tables
# -----------------------------------------------------------------------------

RARITY_COLORS = {
    "common": DIM,
    "uncommon": GREEN,
    "rare": BLUE,
    "epic": PURPLE,
    "legendary": YELLOW,
}

WEAPONS: Dict[str, Dict[str, Any]] = {
    "pulse_laser": {
        "name": "Light Pulse Laser", "damage": 9, "cooldown": 0.18, "speed": 780, "energy": 2,
        "range": 680, "color": CYAN, "rarity": "common", "projectile": "laser", "slot": "energy"
    },
    "kinetic_cannon": {
        "name": "Kinetic Cannon", "damage": 18, "cooldown": 0.48, "speed": 650, "energy": 1,
        "range": 760, "color": ORANGE, "rarity": "common", "projectile": "kinetic", "slot": "kinetic"
    },
    "missile_rack": {
        "name": "Missile Rack", "damage": 35, "cooldown": 1.05, "speed": 470, "energy": 5,
        "range": 900, "color": RED, "rarity": "uncommon", "projectile": "missile", "slot": "missile"
    },
    "plasma_launcher": {
        "name": "Plasma Launcher", "damage": 31, "cooldown": 0.62, "speed": 560, "energy": 8,
        "range": 640, "color": PURPLE, "rarity": "rare", "projectile": "plasma", "slot": "energy"
    },
    "railgun": {
        "name": "Railgun", "damage": 58, "cooldown": 1.25, "speed": 1050, "energy": 9,
        "range": 1180, "color": YELLOW, "rarity": "epic", "projectile": "rail", "slot": "kinetic"
    },
    "void_lance": {
        "name": "Void Lance", "damage": 88, "cooldown": 1.8, "speed": 1100, "energy": 18,
        "range": 1240, "color": TEAL, "rarity": "legendary", "projectile": "void", "slot": "energy"
    },
}

SHIP_HULLS: Dict[str, Dict[str, Any]] = {
    "rustwing": {
        "name": "Rustwing Scout", "price": 0, "hull": 125, "shield": 65, "energy": 110, "speed": 250,
        "cargo": 180, "weapon_slots": 3, "sprite": "rustwing.png", "description": "Balanced starter craft."
    },
    "viper": {
        "name": "Viper Interceptor", "price": 900, "hull": 105, "shield": 70, "energy": 125, "speed": 325,
        "cargo": 128, "weapon_slots": 3, "sprite": "viper.png", "description": "Fast combat scout with weak cargo."
    },
    "mule": {
        "name": "Mule Salvager", "price": 1100, "hull": 170, "shield": 70, "energy": 105, "speed": 205,
        "cargo": 380, "weapon_slots": 3, "sprite": "mule.png", "description": "Slow salvage ship with a large hold."
    },
    "bulwark": {
        "name": "Bulwark Gunship", "price": 1700, "hull": 245, "shield": 110, "energy": 145, "speed": 185,
        "cargo": 220, "weapon_slots": 3, "sprite": "bulwark.png", "description": "Heavy combat hull with strong defenses."
    },
    "horizon": {
        "name": "Horizon Explorer", "price": 2100, "hull": 150, "shield": 125, "energy": 165, "speed": 270,
        "cargo": 280, "weapon_slots": 3, "sprite": "horizon.png", "description": "Advanced explorer with sensor bonuses."
    },
}

MODULES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "engine": {
        "ion_thruster": {"name": "Basic Ion Thruster", "price": 0, "speed_mult": 1.0, "desc": "Reliable baseline engine."},
        "efficient_thruster": {"name": "Efficient Thruster", "price": 260, "speed_mult": 1.12, "energy_regen": 2, "requires": "efficient_thrusters", "desc": "+12% speed, slight energy regen."},
        "afterburner": {"name": "Afterburner", "price": 520, "speed_mult": 1.05, "dash": True, "requires": "afterburner", "desc": "Hold Shift for short speed bursts."},
        "micro_warp": {"name": "Micro-Warp Burst Drive", "price": 1100, "speed_mult": 1.18, "dash": True, "requires": "micro_warp", "desc": "High speed and stronger bursts."},
    },
    "shield": {
        "civilian_shield": {"name": "Civilian Shield", "price": 0, "shield_bonus": 0, "desc": "Baseline shield generator."},
        "capacitor_shield": {"name": "Shield Capacitor", "price": 330, "shield_bonus": 45, "requires": "shield_capacitor", "desc": "+45 shield capacity."},
        "fast_recharge": {"name": "Fast-Recharge Shield", "price": 580, "shield_bonus": 25, "shield_regen": 8, "requires": "fast_recharge", "desc": "+25 shield and faster recharge."},
        "phase_shield": {"name": "Phase Shield", "price": 1300, "shield_bonus": 80, "shield_regen": 11, "requires": "phase_shield", "desc": "Rare cult-derived shield."},
    },
    "utility": {
        "basic_scanner": {"name": "Basic Scanner", "price": 0, "scan_mult": 1.0, "desc": "Standard scanner."},
        "long_range_scanner": {"name": "Long-Range Scanner", "price": 280, "scan_mult": 1.35, "requires": "long_range_scanner", "desc": "+35% scan range."},
        "salvage_drone": {"name": "Salvage Drone", "price": 620, "magnet": True, "requires": "salvage_drone", "desc": "Pulls nearby loot automatically."},
        "targeting_computer": {"name": "Targeting Computer", "price": 760, "damage_mult": 1.10, "requires": "targeting_computer", "desc": "+10% player weapon damage."},
        "repair_nanobots": {"name": "Repair Nanobots", "price": 950, "repair": True, "requires": "repair_nanobots", "desc": "Slow hull repair outside combat."},
    }
}

install_modules(MODULES)
install_fitting_data(MODULES, WEAPONS)
install_industry_data(MODULES)
install_fleet_data(SHIP_HULLS, MODULES)

RESEARCH_NODES: Dict[str, Dict[str, Any]] = {
    "improved_laser": {"name": "Improved Laser Focusing", "cost": {"research_data": 8, "weapon_parts": 3}, "desc": "+35% pulse laser damage."},
    "kinetic_barrels": {"name": "Reinforced Kinetic Barrels", "cost": {"research_data": 10, "weapon_parts": 5}, "desc": "+30% kinetic cannon damage."},
    "missile_guidance": {"name": "Missile Guidance", "cost": {"research_data": 12, "weapon_parts": 6}, "desc": "+25% missile damage and speed."},
    "plasma_research": {"name": "Plasma Containment", "cost": {"research_data": 18, "weapon_parts": 8, "alien_fragments": 1}, "desc": "Unlocks Plasma Launcher."},
    "railgun_research": {"name": "Railgun Engineering", "cost": {"research_data": 26, "weapon_parts": 14, "ore": 16}, "desc": "Unlocks Railgun."},
    "void_lance_research": {"name": "Void Lance Theory", "cost": {"research_data": 40, "alien_fragments": 16}, "desc": "Unlocks the legendary Void Lance."},
    "efficient_thrusters": {"name": "Efficient Thrusters", "cost": {"research_data": 7, "engine_parts": 3}, "desc": "Unlocks Efficient Thruster and +5% base speed."},
    "afterburner": {"name": "Afterburner Systems", "cost": {"research_data": 12, "engine_parts": 6}, "desc": "Unlocks Afterburner module."},
    "micro_warp": {"name": "Micro-Warp Burst Drive", "cost": {"research_data": 24, "engine_parts": 13, "alien_fragments": 4}, "desc": "Unlocks Micro-Warp Burst Drive."},
    "shield_capacitor": {"name": "Shield Capacitor", "cost": {"research_data": 9, "shield_parts": 4}, "desc": "Unlocks shield capacitor module."},
    "fast_recharge": {"name": "Fast Shield Recharge", "cost": {"research_data": 14, "shield_parts": 7}, "desc": "Unlocks Fast-Recharge Shield."},
    "phase_shield": {"name": "Phase Shield", "cost": {"research_data": 24, "shield_parts": 12, "alien_fragments": 5}, "desc": "Unlocks Phase Shield module."},
    "long_range_scanner": {"name": "Long-Range Scanner", "cost": {"research_data": 6, "scrap": 12}, "desc": "Unlocks scanner module and reveals farther sites."},
    "hidden_sites": {"name": "Hidden Site Detection", "cost": {"research_data": 12, "scrap": 20}, "desc": "Scanner can reveal hidden rare POIs."},
    "salvage_drone": {"name": "Salvage Drone", "cost": {"research_data": 11, "ore": 10}, "desc": "Unlocks utility salvage drone."},
    "targeting_computer": {"name": "Targeting Computer", "cost": {"research_data": 14, "weapon_parts": 5, "scrap": 12}, "desc": "Unlocks utility targeting computer."},
    "repair_nanobots": {"name": "Repair Nanobots", "cost": {"research_data": 18, "ore": 18, "alien_fragments": 2}, "desc": "Unlocks slow out-of-combat repair."},
    "expanded_cargo": {"name": "Expanded Cargo Hold", "cost": {"research_data": 6, "scrap": 15}, "desc": "+100 cargo capacity to all ships."},
    "advanced_cargo": {"name": "Advanced Cargo Frames", "cost": {"research_data": 16, "scrap": 30, "ore": 12}, "desc": "+180 additional cargo capacity."},
}

ENEMY_STATS: Dict[str, Dict[str, Any]] = {
    "raider_scout": {"name": "Raider Scout", "hull": 44, "shield": 12, "speed": 155, "weapon": "pulse_laser", "range": 520, "cooldown_mult": 1.25, "damage_mult": 0.75, "sprite": "raider_scout.png", "loot": "raider", "behavior": "flanker", "score": 45},
    "raider_gunship": {"name": "Raider Gunship", "hull": 100, "shield": 32, "speed": 95, "weapon": "kinetic_cannon", "range": 570, "cooldown_mult": 1.15, "damage_mult": 0.9, "sprite": "raider_gunship.png", "loot": "raider", "behavior": "kiter", "score": 90},
    "missile_boat": {"name": "Raider Missile Boat", "hull": 62, "shield": 24, "speed": 110, "weapon": "missile_rack", "range": 760, "cooldown_mult": 1.45, "damage_mult": 0.75, "sprite": "missile_boat.png", "loot": "raider", "behavior": "artillery", "score": 115},
    "mining_drone": {"name": "Mining Drone", "hull": 60, "shield": 0, "speed": 120, "weapon": "pulse_laser", "range": 390, "cooldown_mult": 1.65, "damage_mult": 0.55, "sprite": "mining_drone.png", "loot": "drone", "behavior": "guard", "score": 58},
    "cutter_drone": {"name": "Cutter Drone", "hull": 80, "shield": 10, "speed": 175, "weapon": "pulse_laser", "range": 230, "cooldown_mult": 2.1, "damage_mult": 0.45, "sprite": "cutter_drone.png", "loot": "drone", "behavior": "rammer", "score": 75},
    "drone_controller": {"name": "Drone Controller", "hull": 150, "shield": 70, "speed": 72, "weapon": "kinetic_cannon", "range": 620, "cooldown_mult": 1.0, "damage_mult": 1.0, "sprite": "drone_controller.png", "loot": "drone", "behavior": "summoner", "score": 180},
    "cult_interceptor": {"name": "Cult Interceptor", "hull": 70, "shield": 60, "speed": 170, "weapon": "pulse_laser", "range": 560, "cooldown_mult": 0.9, "damage_mult": 0.95, "sprite": "cult_interceptor.png", "loot": "cult", "behavior": "flanker", "score": 130},
    "cult_beamship": {"name": "Cult Beamship", "hull": 90, "shield": 88, "speed": 85, "weapon": "plasma_launcher", "range": 700, "cooldown_mult": 1.4, "damage_mult": 1.0, "sprite": "cult_beamship.png", "loot": "cult", "behavior": "beamer", "score": 160},
    "cult_minelayer": {"name": "Cult Mine Layer", "hull": 115, "shield": 80, "speed": 82, "weapon": "pulse_laser", "range": 520, "cooldown_mult": 1.2, "damage_mult": 0.8, "sprite": "cult_minelayer.png", "loot": "cult", "behavior": "minelayer", "score": 170},
    "sentinel_probe": {"name": "Sentinel Probe", "hull": 82, "shield": 95, "speed": 135, "weapon": "kinetic_cannon", "range": 650, "cooldown_mult": 0.82, "damage_mult": 1.15, "sprite": "sentinel_probe.png", "loot": "sentinel", "behavior": "teleporter", "score": 200},
    "sentinel_guardian": {"name": "Sentinel Guardian", "hull": 190, "shield": 170, "speed": 105, "weapon": "railgun", "range": 760, "cooldown_mult": 1.1, "damage_mult": 1.1, "sprite": "sentinel_guardian.png", "loot": "sentinel", "behavior": "teleporter", "score": 340},
    "grim_voss": {"name": "Grim Voss, Clan Reaver", "hull": 480, "shield": 210, "speed": 75, "weapon": "kinetic_cannon", "range": 650, "cooldown_mult": 0.55, "damage_mult": 1.15, "sprite": "grim_voss.png", "loot": "boss_raider", "behavior": "boss_raider", "score": 900, "boss": True},
    "excavator_prime": {"name": "Excavator Prime", "hull": 620, "shield": 160, "speed": 50, "weapon": "plasma_launcher", "range": 650, "cooldown_mult": 0.9, "damage_mult": 1.25, "sprite": "excavator_prime.png", "loot": "boss_drone", "behavior": "boss_drone", "score": 1050, "boss": True},
    "hollow_prophet": {"name": "The Hollow Prophet", "hull": 520, "shield": 360, "speed": 88, "weapon": "plasma_launcher", "range": 760, "cooldown_mult": 0.75, "damage_mult": 1.2, "sprite": "hollow_prophet.png", "loot": "boss_cult", "behavior": "boss_cult", "score": 1250, "boss": True},
    "warden_axiom": {"name": "Warden of Axiom", "hull": 780, "shield": 520, "speed": 75, "weapon": "void_lance", "range": 900, "cooldown_mult": 0.8, "damage_mult": 1.35, "sprite": "warden_axiom.png", "loot": "boss_sentinel", "behavior": "boss_sentinel", "score": 2000, "boss": True},
}

install_expedition_data(MODULES, ENEMY_STATS)
install_reputation_data(MODULES)

LOOT_TABLES: Dict[str, List[Tuple[str, int]]] = {
    "raider": [("scrap", 38), ("credits", 28), ("weapon_parts", 18), ("research_data", 9), ("engine_parts", 7)],
    "drone": [("ore", 38), ("scrap", 32), ("engine_parts", 18), ("shield_parts", 7), ("research_data", 5)],
    "cult": [("credits", 22), ("shield_parts", 24), ("research_data", 24), ("weapon_parts", 15), ("alien_fragments", 15)],
    "sentinel": [("alien_fragments", 34), ("research_data", 30), ("shield_parts", 15), ("weapon_parts", 11), ("credits", 10)],
    "cache": [("credits", 30), ("scrap", 25), ("weapon_parts", 16), ("engine_parts", 12), ("shield_parts", 10), ("research_data", 7)],
    "boss_raider": [("credits", 30), ("weapon_parts", 30), ("research_data", 24), ("reaver_blueprint", 16)],
    "boss_drone": [("ore", 32), ("engine_parts", 26), ("research_data", 24), ("salvage_blueprint", 18)],
    "boss_cult": [("shield_parts", 30), ("alien_fragments", 25), ("research_data", 25), ("phase_blueprint", 20)],
    "boss_sentinel": [("alien_fragments", 45), ("research_data", 30), ("void_blueprint", 25)],
}

POI_TYPES = [
    "Abandoned Wreck", "Asteroid Field", "Distress Signal", "Smuggler Cache", "Pirate Ambush Zone",
    "Derelict Station", "Nebula Anomaly", "Ancient Ruin", "Drone Mining Complex", "Cult Signal Shrine",
    "Ancient Defense Grid", "Boss Site"
]

PREFIXES = ["Silent", "Broken", "Forgotten", "Ashen", "Cold", "Lost", "Crimson", "Hollow", "Drifting", "Shattered", "Vesper", "Iron", "Ghost"]
CODES = ["XR-17", "K9", "Delta-4", "113-A", "Vesper", "Black-6", "Helix", "Theta-9", "Axiom", "Crown", "Mara", "Sable"]
SYSTEM_NAMES = ["Vesper-9", "Kharon Belt", "Ebon Reach", "Delta Crown", "Axiom Gate", "Riftward", "Kestrel Drift", "Mara's Wake", "Helix Grave", "Black-6", "Ardent Spur", "Silent Halo"]

# -----------------------------------------------------------------------------
# Assets and simple visual objects
# -----------------------------------------------------------------------------


class Assets:
    def __init__(self) -> None:
        self.ships = {sid: safe_load(os.path.join(ASSET_DIR, "ships", data["sprite"]), (76, 76), BLUE) for sid, data in SHIP_HULLS.items()}
        self.ship_portraits = {sid: Artwork(image.original, (64, 64)) if isinstance(image, Artwork)
                              else pygame.transform.smoothscale(image, (64, 64))
                              for sid, image in self.ships.items()}
        self.enemies = {eid: safe_load(os.path.join(ASSET_DIR, "enemies", data["sprite"]), (98 if data.get("boss") else 68, 98 if data.get("boss") else 68), RED) for eid, data in ENEMY_STATS.items()}
        self.station = safe_load(os.path.join(ASSET_DIR, "environment", "station.png"), (190, 190), CYAN)
        self.asteroid = safe_load(os.path.join(ASSET_DIR, "environment", "asteroid.png"), (82, 82), (135, 120, 105))
        self.ore = safe_load(os.path.join(ASSET_DIR, "environment", "ore_asteroid.png"), (92, 92), ORANGE)
        self.wreck = safe_load(os.path.join(ASSET_DIR, "environment", "wreck.png"), (112, 78), DIM)
        self.cache = safe_load(os.path.join(ASSET_DIR, "environment", "cache.png"), (64, 64), YELLOW)
        self.ruin = safe_load(os.path.join(ASSET_DIR, "environment", "alien_ruin.png"), (112, 112), PURPLE)
        self.beacon = safe_load(os.path.join(ASSET_DIR, "environment", "beacon.png"), (78, 78), TEAL)
        self.nebula = safe_load(os.path.join(ASSET_DIR, "environment", "nebula.png"), (190, 150), PURPLE)
        self.projectiles = {
            "laser": safe_load(os.path.join(ASSET_DIR, "projectiles", "laser.png"), (64, 24), CYAN),
            "kinetic": safe_load(os.path.join(ASSET_DIR, "projectiles", "kinetic.png"), (52, 26), ORANGE),
            "missile": safe_load(os.path.join(ASSET_DIR, "projectiles", "missile.png"), (70, 32), RED),
            "plasma": safe_load(os.path.join(ASSET_DIR, "projectiles", "plasma.png"), (70, 28), PURPLE),
            "rail": safe_load(os.path.join(ASSET_DIR, "projectiles", "rail.png"), (90, 18), YELLOW),
            "void": safe_load(os.path.join(ASSET_DIR, "projectiles", "void.png"), (118, 28), TEAL),
        }
        self.ui = {name: safe_load(os.path.join(ASSET_DIR, "ui", f"{name}.png"), (28, 28), CYAN) for name in ("hull", "shield", "energy", "cargo", "credits", "research")}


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
    pierce: int = 0

    def update(self, dt: float) -> None:
        self.pos += self.vel * dt
        self.life -= dt

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Optional[Assets] = None) -> None:
        screen = self.pos - camera
        projectile_key = WEAPONS.get(self.weapon_id, {}).get("projectile", self.weapon_id)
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
        add_glow(surf, screen, self.radius * (6 if heavy else 4.5), self.color, .85 if heavy else .7)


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

    def draw(self, surf: pygame.Surface, camera: Vec2) -> None:
        screen = self.pos - camera
        color = PURPLE if self.armed <= 0 else DIM
        if self.armed <= 0:
            add_glow(surf, screen, 26, PURPLE, .45 + .25 * math.sin(self.life * 9))
        draw.circle(surf, color, (int(screen.x), int(screen.y)), 10)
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

    def draw(self, surf: pygame.Surface, camera: Vec2, font: pygame.font.Font) -> None:
        screen = self.pos - camera
        color = self.color()
        spin = pygame.time.get_ticks() / 700 + (self.pos.x + self.pos.y) * 0.01
        add_glow(surf, screen, 26 if self.rarity in ("rare", "epic", "legendary") else 20, color, .75)
        # A small spinning crystal instead of a flat disc.
        points = [(screen.x + math.cos(spin + k * math.pi / 2) * (9 if k % 2 == 0 else 6),
                   screen.y + math.sin(spin + k * math.pi / 2) * (9 if k % 2 == 0 else 6)) for k in range(4)]
        draw.polygon(surf, color, points)
        draw.polygon(surf, tuple(min(255, c + 90) for c in color), [points[0], points[1], (screen.x, screen.y)])
        draw.polygon(surf, WHITE, points, 1)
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

# -----------------------------------------------------------------------------
# World data
# -----------------------------------------------------------------------------


@dataclass
class SectorSystem:
    system_id: str
    name: str
    difficulty: int
    faction: str
    hazard: str
    has_station: bool
    x: int
    y: int
    discovered: bool = False
    seed: int = 0


@dataclass
class Mission:
    mission_id: str
    title: str
    text: str
    mission_type: str
    target: str
    required: int
    reward: Dict[str, int]
    system_id: str
    progress: int = 0
    active: bool = False
    completed: bool = False
    claimed: bool = False

    def status(self) -> str:
        if self.claimed:
            return "Claimed"
        if self.completed:
            return "Complete - return to station"
        if self.active:
            return f"Active {self.progress}/{self.required}"
        return f"Available {self.progress}/{self.required}"


class POI:
    def __init__(self, poi_type: str, pos: Vec2, threat: int, faction: str, hidden: bool = False, boss_kind: Optional[str] = None, name: Optional[str] = None) -> None:
        self.type = poi_type
        self.pos = Vec2(pos)
        self.threat = threat
        self.faction = faction
        self.hidden = hidden
        self.boss_kind = boss_kind
        self.discovered = not hidden
        self.resolved = False
        self.radius = 92 if poi_type != "Asteroid Field" else 145
        self.name = name or self.make_name()
        self.reward_hint = self.choose_reward_hint()
        self.discovery_id = ""
        self.discovery_key = ""
        self.surveyed = False
        self.resource_id = ""
        self.resource_kind = ""
        self.resource_stock = {}
        self.resource_initial = {}
        self.resource_progress = 0.0
        self.story_id = ""
        self.survey_site = {}

    def make_name(self) -> str:
        object_word = {
            "Abandoned Wreck": "Wreck", "Asteroid Field": "Belt", "Distress Signal": "Signal", "Smuggler Cache": "Cache",
            "Pirate Ambush Zone": "Beacon", "Derelict Station": "Station", "Nebula Anomaly": "Anomaly", "Ancient Ruin": "Ruin",
            "Drone Mining Complex": "Complex", "Cult Signal Shrine": "Shrine", "Ancient Defense Grid": "Grid", "Boss Site": "Stronghold",
        }.get(self.type, "Site")
        return f"{random.choice(PREFIXES)} {object_word} {random.choice(CODES)}"

    def choose_reward_hint(self) -> str:
        if self.boss_kind:
            return "boss blueprint and rare loot"
        if self.type == "Asteroid Field":
            return "ore and engine parts"
        if self.type in ("Ancient Ruin", "Ancient Defense Grid"):
            return "alien fragments"
        if self.type in ("Nebula Anomaly", "Cult Signal Shrine"):
            return "research and shield parts"
        if self.type == "Smuggler Cache":
            return "credits and parts"
        if self.type == "Pirate Ambush Zone":
            return "weapon parts"
        return "scrap and research"

    def to_dict(self) -> Dict[str, Any]:
        return {"type": self.type, "pos": [self.pos.x, self.pos.y], "threat": self.threat, "faction": self.faction, "hidden": self.hidden, "boss_kind": self.boss_kind, "name": self.name, "discovered": self.discovered, "resolved": self.resolved}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "POI":
        poi = cls(data["type"], Vec2(data["pos"]), data["threat"], data.get("faction", "Raiders"), data.get("hidden", False), data.get("boss_kind"), data.get("name"))
        poi.discovered = data.get("discovered", not poi.hidden)
        poi.resolved = data.get("resolved", False)
        return poi

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Assets, font: pygame.font.Font, show_details=True) -> None:
        screen = self.pos - camera
        if not self.discovered:
            draw.circle(surf, (38, 64, 88), (int(screen.x), int(screen.y)), 13, 2)
            return
        color = GREEN if self.resolved else CYAN if self.discovery_id else (RED if self.boss_kind else ORANGE)
        if not self.resolved and self.type in ("Nebula Anomaly", "Cult Signal Shrine", "Unusual Signal", "Ancient Ruin", "Ancient Defense Grid", "Forge Relay"):
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 520 + self.pos.x)
            glow = PURPLE if self.type in ("Nebula Anomaly", "Cult Signal Shrine") else TEAL
            add_glow(surf, screen, 70, glow, 0.18 + 0.14 * pulse)
        if self.survey_site:
            site = SITES[self.survey_site['key']]
            art = getattr(assets, site['asset'])
            surf.blit(art, art.get_rect(center=screen))
            color = GREEN if self.resolved else site['color']
            # Small corner markers distinguish optional surveys without a large aura.
            for dx,dy in ((-45,-45),(45,-45),(-45,45),(45,45)):
                draw.line(surf,color,(screen.x+dx,screen.y+dy),(screen.x+dx*0.75,screen.y+dy),2)
        elif self.type == "Forge Relay":
            surf.blit(assets.beacon, assets.beacon.get_rect(center=screen))
        elif self.type == "Abandoned Research Station":
            surf.blit(assets.station, assets.station.get_rect(center=screen))
        elif self.resource_id and ":lost:" in self.resource_id:
            add_glow(surf, screen, 46, CYAN, 0.22 + 0.12 * math.sin(pygame.time.get_ticks() / 300))
            surf.blit(assets.wreck, assets.wreck.get_rect(center=screen))
        elif self.type in ("Rare Material Deposit", "Mineable Asteroid"):
            surf.blit(assets.ore, assets.ore.get_rect(center=screen))
        elif self.type == "Asteroid Field":
            for i in range(6):
                off = Vec2(math.cos(i * 1.08), math.sin(i * 1.08)) * (38 + (i % 2) * 27)
                img = assets.ore if i == 1 else assets.asteroid
                surf.blit(img, img.get_rect(center=(screen.x + off.x, screen.y + off.y)))
        elif self.type in ("Abandoned Wreck", "Derelict Station", "Distress Signal", "Pirate Ambush Zone", "Ship Log", "Salvage Wreck"):
            surf.blit(assets.wreck, assets.wreck.get_rect(center=screen))
        elif self.type in ("Ancient Ruin", "Ancient Defense Grid"):
            surf.blit(assets.ruin, assets.ruin.get_rect(center=screen))
        elif self.type in ("Nebula Anomaly", "Cult Signal Shrine", "Unusual Signal"):
            surf.blit(assets.nebula, assets.nebula.get_rect(center=screen))
            surf.blit(assets.beacon, assets.beacon.get_rect(center=screen))
        else:
            surf.blit(assets.cache, assets.cache.get_rect(center=screen))
        if not show_details:
            return
        draw.circle(surf, color, (int(screen.x), int(screen.y)), self.radius, 1)
        label = font.render(self.name, True, WHITE)
        surf.blit(label, (int(screen.x - label.get_width() / 2), int(screen.y + self.radius * 0.58)))
        status = ("Recovered" if self.resolved else "Surveyed: interact to investigate" if self.surveyed else "Scan to decode") if self.discovery_id else f"Threat {self.threat} | {self.reward_hint}"
        if self.survey_site:
            status = site_status(self)
        if self.resource_id:
            status = resource_summary(self)
        sub = font.render(status, True, DIM)
        surf.blit(sub, (int(screen.x - sub.get_width() / 2), int(screen.y + self.radius * 0.58 + font.get_linesize()+2)))

# -----------------------------------------------------------------------------
# Player and enemies
# -----------------------------------------------------------------------------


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

    def has_module_trait(self, trait: str) -> bool:
        return any(item.get(trait) for item in fitted_items(self, MODULES))

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, mouse_world: Vec2, in_combat: bool, desired_velocity=None) -> None:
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
        return dmg

    def projectile_speed(self, wid: str) -> float:
        spd = WEAPONS[wid]["speed"]
        if wid == "missile_rack": spd *= self.stats["missile_speed_mult"]
        if wid == "missile_rack" and "missile_guidance" in self.unlocked_research: spd *= 1.2
        return spd

    def weapon_energy_cost(self, wid: str) -> float:
        return WEAPONS[wid]["energy"] * self.stats.get("weapon_energy_mult", 1.0)

    def can_fire(self) -> bool:
        wid = self.current_weapon()
        return self.hull > 0 and self.dead_timer <= 0 and self.weapon_cooldowns[wid] <= 0 and self.energy >= self.weapon_energy_cost(wid)

    def fire(self) -> Optional[Projectile]:
        if not self.can_fire(): return None
        wid = self.current_weapon()
        data = WEAPONS[wid]
        self.energy -= self.weapon_energy_cost(wid)
        self.weapon_cooldowns[wid] = data["cooldown"]
        angle_rad = math.radians(self.angle)
        direction = Vec2(math.cos(angle_rad), math.sin(angle_rad))
        spd = self.projectile_speed(wid)
        life = data["range"] / max(1, spd)
        radius = 4
        if wid == "missile_rack": radius = 6
        if wid in ("railgun", "void_lance"): radius = 5
        return Projectile(self.pos + direction * 44, direction * spd + self.vel * 0.25, self.weapon_damage(wid), "player", data["color"], life, radius, wid, pierce=1 if wid in ("railgun", "void_lance") else 0)

    def take_damage(self, amount: float) -> float:
        if self.hull <= 0:
            self.hull = 0
            return 0.0
        if self.dead_timer > 0 or self.recovery_timer > 0 or not math.isfinite(amount) or amount <= 0:
            return 0.0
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
        img = assets.ships.get(self.ship_id)
        rotated = rotate_sprite(img, self.angle)
        centre = (self.pos.x - camera.x, self.pos.y - camera.y)
        thrust = min(1.0, self.vel.length() / max(1.0, self.stats["speed"]))
        engine_glow(surf, centre, self.angle, 30, 9, PLAYER_ENGINE, 0.35 + 0.65 * thrust, flicker)
        surf.blit(rotated, rotated.get_rect(center=centre))
        if self.shield > 0 and self.time_since_hit < 0.25:
            fade = 1 - self.time_since_hit / 0.25
            add_glow(surf, centre, 58, (60, 170, 255), 0.35 * fade, 0.8)
            draw.circle(surf, CYAN, (int(centre[0]), int(centre[1])), 44, 2)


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

    def update(self, dt: float, player: Player, damage_scale=1.0) -> Tuple[Optional[Projectile], List["Enemy"], List[Mine]]:
        to_player = player.pos - self.pos
        dist = to_player.length()
        if not self.alive or player.hull <= 0:
            return None, [], []
        if dist > (1400 if self.boss else 1100):
            self.vel = Vec2()
            self.cooldown = max(0, self.cooldown-dt)
            self.charge_time = 0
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
        elif self.behavior in ("summoner", "boss_drone", "boss_raider"):
            desired = direction * self.speed if dist > self.fire_range * 0.72 else direction.rotate(65) * self.speed * 0.28
            self.special_cd -= dt
            if self.special_cd <= 0:
                summon_kind = "cutter_drone" if "drone" in self.behavior else "raider_scout"
                if self.behavior == "boss_raider" and random.random() < 0.35:
                    summon_kind = "missile_boat"
                summons.append(Enemy(summon_kind, self.pos + Vec2(random.randint(-90, 90), random.randint(-90, 90)), 2 if self.boss else 1))
                self.special_cd = random.uniform(10.0, 15.0)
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
        self.pos.x = clamp(self.pos.x, 40, WORLD_W - 40)
        self.pos.y = clamp(self.pos.y, 40, WORLD_H - 40)
        if direction.length_squared():
            self.angle = math.degrees(math.atan2(direction.y, direction.x))

        self.shield = min(self.shield_max, self.shield + (3 if self.kind == "forge_warden" else 4 if not self.boss else 7) * dt)
        self.cooldown = max(0, self.cooldown - dt)
        self.hit_flash = max(0, self.hit_flash - dt)

        shot = None
        # Beamships visibly charge before firing.
        if self.behavior in ("beamer", "boss_cult", "forge_warden") and dist < self.fire_range:
            if self.charge_time > 0:
                self.charge_time -= dt
                if self.charge_time <= 0:
                    shot = self.make_projectile(direction, charge_bonus=1.65)
                    base_delay = (1.5 if self.hull > self.hull_max*.5 else .9) if self.kind == "forge_warden" else WEAPONS[self.weapon_id]["cooldown"] * self.cooldown_mult + 1.0
                    self.cooldown = enemy_fire_delay(base_delay, self.boss)
            elif self.cooldown <= 0:
                self.charge_time = (1.1 if self.hull > self.hull_max*.5 else .7) if self.kind == "forge_warden" else .75 if not self.boss else .55
        elif dist < self.fire_range and self.cooldown <= 0:
            shot = self.make_projectile(direction)
            self.cooldown = enemy_fire_delay(WEAPONS[self.weapon_id]["cooldown"] * self.cooldown_mult, self.boss)
            if self.boss and random.random() < 0.38:
                # Boss spread shot: return one now, spawn extras by special summons not here.
                pass
        return shot, summons, mines

    def make_projectile(self, direction: Vec2, charge_bonus: float = 1.0) -> Projectile:
        data = WEAPONS[self.weapon_id]
        spread = 0.03 if self.boss else 0.08
        aim = direction.rotate_rad(random.uniform(-spread, spread))
        dmg = data["damage"] * self.damage_mult * charge_bonus
        spd = data["speed"] * (0.9 if self.weapon_id == "plasma_launcher" else 1.0)
        life = data["range"] / max(1, spd)
        radius = 6 if self.weapon_id in ("missile_rack", "plasma_launcher") else 4
        return Projectile(self.pos + aim * (self.radius + 6), aim * spd, dmg, "enemy", data["color"], life, radius, self.weapon_id)

    def take_damage(self, amount: float) -> float:
        self.hit_flash = 0.11
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
        if amount > 0:
            self.hull -= amount
        if self.hull <= 0:
            self.alive = False
        return amount

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Assets, font: pygame.font.Font) -> None:
        img = assets.enemies.get(self.kind)
        rotated = rotate_sprite(img, self.angle)
        screen = self.pos - camera
        engine_glow(surf, screen, self.angle, self.radius * 0.78, 6 + self.radius * 0.1, engine_color(self.kind), 0.8)
        surf.blit(rotated, rotated.get_rect(center=(self.pos.x - camera.x, self.pos.y - camera.y)))
        if self.hit_flash > 0:
            add_glow(surf, screen, self.radius + 14, (255, 235, 210), 0.35)
            draw.circle(surf, WHITE, (int(screen.x), int(screen.y)), self.radius + 8, 2)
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
        if self.boss:
            label = font.render(self.name, True, YELLOW)
            surf.blit(label, (int(screen.x - label.get_width()/2), sy - 25))

# -----------------------------------------------------------------------------
# Game
# -----------------------------------------------------------------------------


from audio_system import AudioEngine, AudioMixin, WEAPON_SOUNDS
from flight_hud import FlightHudMixin
from travel import TravelMixin, DEPARTURE_RANGE
from combat import CombatMixin, DESTRUCTION_SECONDS, RECOVERY_SECONDS, enemy_fire_delay


class Game(MarketMixin, ContractBoardMixin, ContractMixin, RoutePlannerMixin, VariedSitesMixin, CombatMixin, FlightHudMixin, TravelMixin, AudioMixin, VideoMixin, ReputationMixin, FleetMixin, ManeuverMixin, LogisticsMixin, ExpeditionMixin, IndustryMixin, FittingMixin, ExplorationMixin, NavigationMixin, InterfaceMixin):
    resource_factory = staticmethod(POI)
    enemy_factory = staticmethod(Enemy)
    mission_factory = staticmethod(Mission)
    def __init__(self, window_size=None, data_dir=None, start_menu=True, safe_video=False, audio_enabled=None) -> None:
        pygame.display.init()
        pygame.font.init()
        self.data_dir = Path(data_dir) if data_dir is not None else save_directory()
        self.settings, preference_warning = load_settings(self.data_dir / "settings.json")
        video_warning = self.initialize_video(window_size, safe_video)
        self.screen = Canvas(render_size(self.viewport().size, self.settings["graphics_quality"]))
        pygame.display.set_caption(APP_TITLE)
        self.clock = pygame.time.Clock()
        self.catalog = {"weapons": WEAPONS, "ships": SHIP_HULLS, "research": RESEARCH_NODES, "modules": MODULES}
        self.save_labels = SLOTS
        self.session_id = str(uuid.uuid4())
        self.play_seconds = 0.0
        self.autosave_elapsed = 0.0
        self.waypoint = None
        self.tracked_mission = None
        self.contract_board = empty_board()
        self.docked = False
        self.session_active = not start_menu
        self.assets = Assets()
        self.starfield = Starfield()
        self.fx = ParticleField()
        self.player = Player()
        self.camera = Vec2(0, 0)
        self.systems = self.generate_sector()
        self.current_system = 0
        self.systems[0].discovered = True
        self.station_pos = Vec2(WORLD_W/2, WORLD_H/2)
        self.pois: List[POI] = []
        self.system_states: Dict[str, Dict[str, Any]] = {}
        self.travel_route = empty_route()
        self.route_page = 0
        self.reputation = empty_reputation()
        self.exploration = empty_exploration()
        self.expedition = empty_expedition(self.systems)
        self.hangars = empty_hangars(self.systems)
        self.loadout_presets = {}
        self.enemies: List[Enemy] = []
        self.projectiles: List[Projectile] = []
        self.mines: List[Mine] = []
        self.loot: List[Loot] = []
        self.floaters: List[FloatingText] = []
        self.notifications: List[Notification] = []
        self.missions: List[Mission] = []
        self.show_map = False
        self.research_page = 0
        self.state = "main_menu" if start_menu else "flight"
        self.scan_ring = 0.0
        self.rng = random.Random(1234)
        self.generate_system_contents(self.systems[self.current_system])
        self.generate_missions()
        self.setup_interface()
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.defeat_active = False
        self.audio = AudioEngine(self.settings, pygame.display.get_driver() != "dummy" if audio_enabled is None else audio_enabled)
        if preference_warning:
            self.notify(preference_warning, 6, YELLOW)
        if video_warning:
            self.notify(video_warning, 8, YELLOW)

    def viewport(self) -> pygame.Rect:
        width, height = self.window.get_size()
        scale = min(width / WIDTH, height / HEIGHT)
        rect = pygame.Rect(0, 0, max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale)))
        rect.center = (width // 2, height // 2)
        return rect

    def mouse_position(self) -> Vec2:
        return self.window_to_game(pygame.mouse.get_pos())

    def window_to_game(self, position):
        x, y = position
        rect = self.viewport()
        return Vec2((x - rect.x) * WIDTH / rect.w, (y - rect.y) * HEIGHT / rect.h)

    def present(self) -> None:
        rect = self.viewport()
        self.window.fill(BLACK)
        if rect.size == self.screen.get_size():
            self.window.blit(self.screen, rect)
        else:
            pygame.transform.smoothscale(self.screen, rect.size, self.window.subsurface(rect))
        pygame.display.flip()

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def generate_sector(self) -> List[SectorSystem]:
        rng = random.Random(88231)
        systems: List[SectorSystem] = []
        factions = ["Raiders", "Drones", "Cult", "Sentinels", "Mixed"]
        hazards = ["Clear", "Asteroid Belt", "Nebula", "Radiation", "Ancient Signal"]
        for i, name in enumerate(SYSTEM_NAMES):
            diff = clamp(1 + i // 2 + rng.choice([-1, 0, 0, 1]), 1, 5)
            faction = factions[min(len(factions)-1, max(0, int(diff)-1))] if rng.random() < 0.55 else rng.choice(factions)
            if i == 0:
                diff, faction = 1, "Raiders"
            systems.append(SectorSystem(f"sys_{i}", name, int(diff), faction, rng.choice(hazards), i in (0, 1, 3, 5, 8, 10), 90 + (i % 4) * 250 + rng.randint(-35, 35), 90 + (i // 4) * 170 + rng.randint(-20, 20), i == 0, rng.randint(10000, 99999)))
        return systems

    def generate_system_contents(self, system: SectorSystem) -> None:
        state = self.system_states.get(system.system_id)
        # Also restore the station before returning from the cached-state branch.
        self.station_pos = Vec2(WORLD_W/2, WORLD_H/2) if system.has_station else Vec2(-99999, -99999)
        self.enemies.clear(); self.projectiles.clear(); self.mines.clear(); self.loot.clear(); self.floaters.clear()
        random.seed(system.seed)
        if state and "pois" in state:
            restored = self.decode_system(state)
            for key in ("pois", "enemies", "loot", "mines", "projectiles"):
                setattr(self, key, restored[key])
            self.player.pos = restored["player_entry"]
            add_discovery_sites(system, self.pois, POI)
            add_resource_sites(system, self.pois, POI)
            add_expedition_sites(system, self.pois, self.systems, POI)
            add_varied_sites(system, self.pois, self.systems, POI)
            return
        self.pois = []
        margin = 450
        count = 8 + system.difficulty * 3
        poi_choices = self.poi_pool_for_system(system)
        for _ in range(count):
            poi_type = random.choice(poi_choices)
            hidden = random.random() < (0.18 + system.difficulty * 0.04)
            pos = random_point_away_from(self.station_pos if system.has_station else Vec2(WORLD_W/2, WORLD_H/2), 650 if system.has_station else 0, margin)
            dist = pos.distance_to(Vec2(WORLD_W/2, WORLD_H/2))
            threat = int(clamp(system.difficulty + dist / 1700 + random.choice([-1, 0, 0, 1]), 1, 5))
            self.pois.append(POI(poi_type, pos, threat, system.faction, hidden=hidden))
        # Add a boss site in harder systems and a final boss in highest-tier sentinel systems.
        if system.difficulty >= 3:
            boss = self.boss_for_system(system)
            btype = "Boss Site" if boss else random.choice(["Drone Mining Complex", "Cult Signal Shrine", "Ancient Defense Grid"])
            self.pois.append(POI(btype, random_point_away_from(Vec2(WORLD_W/2, WORLD_H/2), 900), system.difficulty, system.faction, hidden=True, boss_kind=boss))
        add_discovery_sites(system, self.pois, POI)
        add_resource_sites(system, self.pois, POI)
        add_expedition_sites(system, self.pois, self.systems, POI)
        add_varied_sites(system, self.pois, self.systems, POI)
        # Reveal starting area.
        for poi in self.pois:
            if poi.pos.distance_to(self.player.pos) < self.player.stats["scan_range"] * 1.25:
                poi.discovered = True
        for _ in range(4 + system.difficulty * 2):
            pos = random_point_away_from(self.station_pos if system.has_station else Vec2(WORLD_W/2, WORLD_H/2), 800 if system.has_station else 350)
            if random.random() < 0.62:
                self.spawn_enemy(self.enemy_for_system(system), pos, max(1, system.difficulty - 1))
        # Accepted contracts always have a target in their system (see contracts.py).
        self.supply_system_contracts(system, self.pois, self.enemies)
        self.store_current_system_state()

    def poi_pool_for_system(self, system: SectorSystem) -> List[str]:
        base = ["Abandoned Wreck", "Asteroid Field", "Distress Signal", "Smuggler Cache", "Pirate Ambush Zone", "Derelict Station"]
        if system.faction == "Drones" or system.difficulty >= 2:
            base += ["Drone Mining Complex"]
        if system.faction == "Cult" or system.difficulty >= 3:
            base += ["Nebula Anomaly", "Cult Signal Shrine"]
        if system.faction == "Sentinels" or system.difficulty >= 4:
            base += ["Ancient Ruin", "Ancient Defense Grid"]
        return base

    def enemy_for_system(self, system: SectorSystem, rng=None) -> str:
        choice = (rng or random).choice
        if system.faction == "Drones": return choice(["mining_drone", "cutter_drone", "drone_controller"])
        if system.faction == "Cult": return choice(["cult_interceptor", "cult_beamship", "cult_minelayer"])
        if system.faction == "Sentinels": return choice(["sentinel_probe", "sentinel_guardian"])
        if system.faction == "Mixed": return choice(["raider_scout", "raider_gunship", "mining_drone", "cult_interceptor", "sentinel_probe"])
        return choice(["raider_scout", "raider_gunship", "missile_boat"])

    def enemy_name(self, kind: str) -> str:
        return ENEMY_STATS[kind]["name"]

    def boss_for_system(self, system: SectorSystem) -> Optional[str]:
        if system.difficulty >= 5 and system.faction in ("Sentinels", "Mixed"):
            return "warden_axiom"
        if system.faction == "Drones": return "excavator_prime"
        if system.faction == "Cult": return "hollow_prophet"
        if system.faction == "Sentinels": return "warden_axiom" if system.difficulty >= 5 else "hollow_prophet"
        return "grim_voss"

    def generate_missions(self) -> None:
        self.missions = []
        rng = random.Random(4412)
        for sys in self.systems:
            # one kill mission and one site mission for each station-bearing system and nearby starter systems
            if sys.has_station or sys.difficulty <= 2:
                enemy_target = self.enemy_for_system(sys)
                reward = {"credits": 140 + sys.difficulty * 95, "research_data": 2 + sys.difficulty}
                self.missions.append(Mission(f"kill_{sys.system_id}", f"Suppress {ENEMY_STATS[enemy_target]['name']}s", f"Destroy hostile {ENEMY_STATS[enemy_target]['name']} ships in {sys.name}.", "kill", enemy_target, 3 + sys.difficulty, reward, sys.system_id))
                site_target = rng.choice(["Pirate Ambush Zone", "Drone Mining Complex", "Cult Signal Shrine", "Ancient Ruin", "Abandoned Wreck"])
                reward2 = {"credits": 180 + sys.difficulty * 115, "scrap": 5 + sys.difficulty * 2, "research_data": 2 + sys.difficulty}
                self.missions.append(Mission(f"site_{sys.system_id}", f"Clear {site_target}", f"Find and resolve a {site_target} in {sys.name}.", "site", site_target, 1, reward2, sys.system_id))
        self.missions = self.missions[:22]

    def store_current_system_state(self) -> None:
        sysid = self.systems[self.current_system].system_id
        self.system_states[sysid] = self.snapshot_system()

    # ------------------------------------------------------------------
    # Spawning and interactions
    # ------------------------------------------------------------------

    def spawn_enemy(self, kind: str, pos: Vec2, threat: int) -> None:
        self.enemies.append(Enemy(kind, pos, threat))

    def spawn_loot_bundle(self, pos: Vec2, table: str, threat: int, bonus: int = 0) -> None:
        drops = random.randint(2, 4) + threat + bonus
        for _ in range(drops):
            kind = weighted_choice(LOOT_TABLES.get(table, LOOT_TABLES["cache"]))
            rarity = "common"
            if kind.endswith("blueprint"):
                rarity = "legendary"
                amount = 1
            elif kind == "alien_fragments":
                rarity = "epic" if threat >= 4 else "rare"
                amount = random.randint(1, 3) + threat // 2
            elif kind == "research_data":
                rarity = "rare"
                amount = random.randint(1, 4) + threat // 2
            elif kind in ("weapon_parts", "engine_parts", "shield_parts"):
                rarity = "uncommon"
                amount = random.randint(2, 8) + threat
            elif kind == "credits":
                amount = random.randint(18, 48) * max(1, threat)
            else:
                amount = random.randint(2, 9) + threat
            self.loot.append(Loot(kind, amount, Vec2(pos) + Vec2(random.uniform(-40, 40), random.uniform(-40, 40)), rarity, Vec2(random.uniform(-80, 80), random.uniform(-80, 80))))

    def activate_poi(self, poi: POI) -> None:
        if poi.survey_site:
            self.open_survey(poi)
            return
        if poi.story_id:
            if self.player.pos.distance_to(poi.pos) < poi.radius + 75:
                self.open_expedition()
            return
        if poi.resource_id:
            self.toggle_extraction(poi)
            return
        if poi.discovery_id:
            self.open_discovery(poi)
            return
        if poi.resolved:
            self.notify(f"{poi.name} has already been cleared.", 2.5, DIM)
            return
        poi.discovered = True
        poi.resolved = True
        sys = self.systems[self.current_system]
        threat = max(1, poi.threat)
        self.notify(f"Entering {poi.name}: {poi.type} Threat {threat}", 3.0, ORANGE)
        if poi.boss_kind:
            self.spawn_enemy(poi.boss_kind, poi.pos + Vec2(0, -100), threat)
            for _ in range(threat):
                self.spawn_enemy(self.enemy_for_system(sys), poi.pos + Vec2(random.randint(-320, 320), random.randint(-320, 320)), threat)
            self.spawn_loot_bundle(poi.pos, ENEMY_STATS[poi.boss_kind]["loot"], threat, bonus=3)
        elif poi.type == "Smuggler Cache":
            self.spawn_loot_bundle(poi.pos, "cache", threat, 2)
            if random.random() < 0.5:
                self.notify("Trap sprung! Raiders warped in.", 2.8, RED)
                for _ in range(1 + threat): self.spawn_enemy(random.choice(["raider_scout", "raider_gunship"]), poi.pos + Vec2(random.randint(-280, 280), random.randint(-280, 280)), threat)
        elif poi.type == "Asteroid Field":
            self.spawn_loot_bundle(poi.pos, "drone", threat, 1)
            for _ in range(3 + threat): self.spawn_enemy(random.choice(["mining_drone", "cutter_drone"]), poi.pos + Vec2(random.randint(-350, 350), random.randint(-350, 350)), threat)
        elif poi.type == "Drone Mining Complex":
            for kind in ["mining_drone"] * (2 + threat) + ["cutter_drone"] * max(1, threat // 2) + ["drone_controller"]:
                self.spawn_enemy(kind, poi.pos + Vec2(random.randint(-360, 360), random.randint(-360, 360)), threat)
            self.spawn_loot_bundle(poi.pos, "drone", threat, 3)
        elif poi.type in ("Cult Signal Shrine", "Nebula Anomaly"):
            for kind in ["cult_interceptor"] * (1 + threat) + ["cult_beamship"] * max(1, threat // 2):
                self.spawn_enemy(kind, poi.pos + Vec2(random.randint(-320, 320), random.randint(-320, 320)), threat)
            if threat >= 3: self.spawn_enemy("cult_minelayer", poi.pos + Vec2(180, -120), threat)
            self.spawn_loot_bundle(poi.pos, "cult", threat, 2)
        elif poi.type in ("Ancient Ruin", "Ancient Defense Grid"):
            for kind in ["sentinel_probe"] * (1 + threat) + (["sentinel_guardian"] if threat >= 3 else []):
                self.spawn_enemy(kind, poi.pos + Vec2(random.randint(-330, 330), random.randint(-330, 330)), threat)
            self.spawn_loot_bundle(poi.pos, "sentinel", threat, 2)
        elif poi.type == "Pirate Ambush Zone" or (poi.type == "Distress Signal" and random.random() < 0.58):
            if poi.type == "Distress Signal": self.notify("The distress call was a pirate lure.", 2.8, RED)
            waves = ["raider_scout"] * (2 + threat) + ["raider_gunship"] * max(1, threat // 2)
            if threat >= 3: waves.append("missile_boat")
            for kind in waves:
                self.spawn_enemy(kind, poi.pos + Vec2(random.randint(-360, 360), random.randint(-360, 360)), threat)
            self.spawn_loot_bundle(poi.pos, "raider", threat, 2)
        elif poi.type == "Distress Signal":
            self.notify("You rescued survivors. They shared credits and research logs.", 3.5, GREEN)
            self.player.credits += 75 * threat
            self.player.inventory["research_data"] += 2 + threat
            self.spawn_loot_bundle(poi.pos, "cache", threat, 1)
        else:
            for _ in range(1 + threat): self.spawn_enemy(self.enemy_for_system(sys), poi.pos + Vec2(random.randint(-300, 300), random.randint(-300, 300)), threat)
            self.spawn_loot_bundle(poi.pos, random.choice(["raider", "drone", "cache"]), threat, 1)
        self.add_encounter_resource(poi)
        self.progress_missions("site", poi.type, 1, sys.system_id)
        self.store_current_system_state()

    def nearest_interactable(self) -> Tuple[Optional[POI], bool]:
        station_near = self.systems[self.current_system].has_station and self.player.pos.distance_to(self.station_pos) <= DEPARTURE_RANGE
        nearest = None
        nearest_dist = 10**9
        for poi in self.pois:
            # Unscanned deposits and survey sites cannot be used yet; do not reveal them.
            if not poi.discovered and (poi.resource_id or poi.survey_site):
                continue
            dist = self.player.pos.distance_to(poi.pos)
            if dist < poi.radius + 75 and dist < nearest_dist:
                nearest, nearest_dist = poi, dist
        return nearest, station_near

    def scan(self) -> None:
        if self.player.scan_cooldown > 0:
            self.notify(f"Scanner recharging: {self.player.scan_cooldown:.1f}s", 1.5, DIM)
            return
        self.player.scan_cooldown = 4.0 * self.player.stats["scan_cooldown_mult"]
        self.play_sound("scan")
        self.scan_ring = self.player.stats["scan_range"]
        found = 0
        surveyed = 0
        hidden_allowed = "hidden_sites" in self.player.unlocked_research
        for poi in self.pois:
            if poi.survey_site and poi.pos.distance_to(self.player.pos) <= self.player.stats["scan_range"]:
                surveyed += not poi.survey_site["scanned"]
                found += not poi.discovered
                poi.discovered = True
                poi.survey_site["scanned"] = True
            elif poi.resource_id and poi.pos.distance_to(self.player.pos) <= self.player.stats["scan_range"]:
                found += not poi.discovered
                poi.discovered = True
            elif poi.discovery_id and poi.pos.distance_to(self.player.pos) <= self.player.stats["scan_range"]:
                if not poi.surveyed:
                    surveyed += 1
                    found += not poi.discovered
                    poi.discovered = True
                    poi.surveyed = True
            elif not poi.discovered and poi.pos.distance_to(self.player.pos) <= self.player.stats["scan_range"]:
                if not poi.hidden or hidden_allowed or random.random() < 0.35:
                    poi.discovered = True
                    found += 1
        for loot in self.loot:
            if loot.pos.distance_to(self.player.pos) <= self.player.stats["scan_range"] * 0.8:
                to_player = self.player.pos - loot.pos
                if to_player.length_squared(): loot.vel += to_player.normalize() * 95
        if surveyed:
            self.notify(f"Surveyed {surveyed} discovery site(s). Approach and interact to investigate.", 4, CYAN)
        elif found:
            self.notify(f"Scanner found {found} new signature(s).", 2.8, CYAN)
        else:
            self.notify("Scanner pulse complete. No new signatures in range.", 2.2, DIM)
        self.scan_expedition_relay()
        self.store_current_system_state()

    # ------------------------------------------------------------------
    # Menus: research, equipment, shipyard, missions, travel
    # ------------------------------------------------------------------

    def can_afford(self, cost: Dict[str, int], for_mission=False) -> Tuple[bool, str]:
        return self.affordable_resources(cost, for_mission)

    def pay_cost(self, cost: Dict[str, int], for_mission=False) -> bool:
        return self.spend_resources(cost, for_mission)

    def try_research(self, index: int) -> None:
        keys = list(RESEARCH_NODES.keys())
        page_size = 4
        real_index = self.research_page * page_size + index
        if real_index < 0 or real_index >= len(keys): return
        node_id = keys[real_index]
        node = RESEARCH_NODES[node_id]
        if node_id in self.player.unlocked_research:
            self.notify("Research already unlocked.", 2, DIM); return
        ok, missing = self.can_afford(node["cost"])
        if not ok:
            self.notify("Need: " + missing, 3, RED); return
        if not self.pay_cost(node["cost"]): return
        self.player.unlocked_research.add(node_id)
        # Research can unlock owned weapons/modules immediately in some cases.
        if node_id == "plasma_research": self.player.owned_weapons.add("plasma_launcher")
        if node_id == "railgun_research": self.player.owned_weapons.add("railgun")
        if node_id == "void_lance_research": self.player.owned_weapons.add("void_lance")
        self.player.recalculate_stats()
        self.play_sound("reward")
        self.autosave("research completed")
        self.notify(f"Research unlocked: {node['name']}", 3, GREEN)

    def available_module_items(self) -> List[Tuple[str, str, Dict[str, Any]]]:
        items = []
        for category, mods in MODULES.items():
            for mid, data in mods.items():
                if data.get("requires_reputation") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_expedition") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_discovery") and mid not in self.player.owned_modules:
                    continue
                req = data.get("requires")
                if req and req not in self.player.unlocked_research and mid not in self.player.owned_modules:
                    continue
                items.append((category, mid, data))
        return items

    def try_buy_or_equip_module(self, index: int) -> None:
        items = self.available_module_items()
        if not 0 <= index < len(items): return
        category, key, _ = items[index]
        slot = self.fitting_slot[1] if category == self.fitting_slot[0] else 0
        self.apply_fitting(key, category, slot)

    def weapon_unlock_visible(self, wid: str) -> bool:
        if wid in self.player.owned_weapons: return True
        if wid == "plasma_launcher": return "plasma_research" in self.player.unlocked_research
        if wid == "railgun": return "railgun_research" in self.player.unlocked_research
        if wid == "void_lance": return "void_lance_research" in self.player.unlocked_research
        return False

    def available_weapons(self) -> List[str]:
        return [wid for wid in WEAPONS if self.weapon_unlock_visible(wid)]

    def try_equip_weapon(self, index: int) -> None:
        items = self.available_weapons()
        if 0 <= index < len(items):
            self.apply_fitting(items[index], "weapon", self.player.selected_weapon)

    def try_buy_ship(self, index: int) -> None:
        return self.apply_fleet("shipyard", index)

    def repair_at_station(self) -> None:
        if not self.at_fitting_station():
            self.notify("Dock at a station to repair.", 3, YELLOW)
            return
        cost = self.station_repair_cost()
        if cost == 0:
            self.player.hull = self.player.stats["hull_max"]
            self.player.shield = self.player.stats["shield_max"]
            self.notify("Ship already fully repaired.", 2, DIM)
            return
        ok, missing = self.can_afford({"credits": cost})
        if not ok:
            self.notify(f"Need {cost} credits to repair.", 2.5, RED); return
        self.pay_cost({"credits": cost})
        self.player.hull = self.player.stats["hull_max"]
        self.player.shield = self.player.stats["shield_max"]
        self.notify(f"Ship repaired for {cost} credits.", 2.5, GREEN)

    def accept_or_claim_mission(self, index: int) -> None:
        if not self.at_fitting_station():
            self.notify("Dock at a station to use the mission board.", 3, YELLOW)
            return
        available = self.board_missions()
        if not (0 <= index < len(available)): return
        m = available[index]
        if m.mission_type == "delivery" and m.active and not m.completed:
            if not self.deliver_contract(m):
                return
        if m.completed:
            for kind, amount in m.reward.items():
                if kind == "credits": self.player.credits += amount
                else: self.player.inventory[kind] = self.player.inventory.get(kind, 0) + amount
            self.player.recalculate_stats()
            m.claimed = True
            self.change_reputation(mission_faction(m), 10, "Claimed: " + m.title)
            self.play_sound("reward")
            self.autosave("mission reward claimed")
            self.notify(f"Mission reward claimed: {m.title}", 3, GREEN)
        elif not m.active:
            if is_offer(m) and self.open_offer_count() >= MAX_OPEN_OFFERS:
                self.notify(f"Contract limit reached: finish or abandon one of your {MAX_OPEN_OFFERS} open board contracts.", 4, YELLOW)
                return
            m.active = True
            for entry in self.contract_board["stations"].values():
                if m.mission_id in entry["offers"]:
                    entry["offers"].remove(m.mission_id)
            # Reveal target system so user can travel there.
            for sys in self.systems:
                if sys.system_id == m.system_id: sys.discovered = True
            self.ensure_contract_targets(m)
            self.notify(f"Mission accepted: {m.title}", 3, CYAN)
        else:
            self.notify(self.contract_status(m), 2.5, DIM)

    def progress_missions(self, mtype: str, target: str, amount: int, system_id: str) -> None:
        for m in self.missions:
            if not m.active or m.completed or m.claimed: continue
            if m.mission_type == mtype and m.target == target and m.system_id == system_id:
                m.progress = min(m.required, m.progress + amount)
                if m.progress >= m.required:
                    m.completed = True
                    self.notify(f"Mission complete: {m.title}. Return to station for reward.", 4, GREEN)
                else:
                    self.notify(f"Mission progress: {m.title} {m.progress}/{m.required}", 2.5, CYAN)

    def jump_to_system(self, index: int) -> None:
        if not (0 <= index < len(self.systems)): return
        target = self.systems[index]
        if index == self.current_system:
            self.notify("Already in that system.", 2, DIM); return
        # Starter-friendly: permit discovered systems, and reveal nearby systems from any station.
        current = self.systems[self.current_system]
        current_distance = math.hypot(target.x - current.x, target.y - current.y)
        if not target.discovered and current_distance > JUMP_REACH:
            self.notify("System is too far or undiscovered. Accept missions or explore adjacent routes.", 3, RED)
            return
        fuel_cost = jump_cost(current, target)
        if self.player.credits < fuel_cost:
            self.notify(f"Need {fuel_cost} credits for fuel and docking fees.", 2.5, RED); return
        self.store_current_system_state()
        self.stop_extraction()
        self.cancel_maneuver()
        self.player.credits -= fuel_cost
        self.current_system = index
        self.note_contract_jump()
        target.discovered = True
        # Reveal adjacent systems to create a sector progression feel.
        for sys in self.systems:
            if math.hypot(target.x - sys.x, target.y - sys.y) < REVEAL_RADIUS:
                sys.discovered = True
        self.player.pos = Vec2(WORLD_W/2, WORLD_H/2 + 210)
        self.fx.clear()
        self.generate_system_contents(target)
        self.player.vel = Vec2()
        self.state = "flight"
        self.docked = False
        self.waypoint = None
        self.target = None
        self.waypoint_arrived = False
        self.map_view.reset()
        self.audio.reset()
        self.play_sound("jump")
        self.advance_route()
        self.autosave("system travel")
        self.notify(f"Jumped to {target.name}. Difficulty {target.difficulty}, Faction {target.faction}, Hazard {target.hazard}.", 4, CYAN)

    # ------------------------------------------------------------------
    # Save/load
    # ------------------------------------------------------------------

    def snapshot_system(self):
        return {
            "pois": [object_data(p) for p in self.pois],
            "player_entry": list(self.player.pos),
            "enemies": [object_data(e) for e in self.enemies if e.alive],
            "loot": [object_data(item) for item in self.loot if not item.picked],
            "mines": [object_data(m) for m in self.mines if m.life > 0],
            "projectiles": [object_data(p) for p in self.projectiles if p.life > 0],
        }

    def decode_system(self, data, complete=True, resources_required=True, stories_required=True, sites_required=True):
        if not isinstance(data, dict) or not isinstance(data.get("pois"), list):
            raise ValueError("Invalid system snapshot.")
        result = {"pois": []}
        for record in data["pois"]:
            if not isinstance(record, dict):
                raise ValueError("Invalid point of interest.")
            poi = POI.from_dict(record)
            if complete:
                poi = restore_object(poi, record, exclude=DISCOVERY_FIELDS + RESOURCE_FIELDS + STORY_FIELDS + SITE_FIELDS)
            validate_discovery_fields(poi, record)
            validate_resource_fields(poi, record, required=resources_required)
            validate_story_fields(poi, record, required=stories_required)
            validate_site_fields(poi, record, required=sites_required)
            if not 1 <= poi.threat <= 10 or poi.radius <= 0 or (poi.boss_kind and poi.boss_kind not in ENEMY_STATS):
                raise ValueError("Invalid site data.")
            result["pois"].append(poi)
        for category in ("enemies", "loot", "mines", "projectiles"):
            records = data.get(category, [])
            if complete and category not in data or not isinstance(records, list):
                raise ValueError("Missing encounter data.")
            result[category] = []
            for record in records:
                if not isinstance(record, dict):
                    raise ValueError("Invalid encounter record.")
                if category == "enemies":
                    if record.get("kind") not in ENEMY_STATS:
                        raise ValueError("Unknown enemy type.")
                    template = Enemy(record["kind"], Vec2())
                elif category == "loot":
                    template = Loot("scrap", 1, Vec2())
                elif category == "mines":
                    template = Mine(Vec2())
                else:
                    template = Projectile(Vec2(), Vec2(), 1.0, "player", WHITE, 1.0, 4, "pulse_laser")
                item = restore_object(template, record)
                if category in ("enemies", "projectiles") and item.weapon_id not in WEAPONS:
                    raise ValueError("Unknown weapon in encounter.")
                if category == "loot" and (item.amount < 0 or item.rarity not in RARITY_COLORS):
                    raise ValueError("Invalid loot data.")
                if category == "enemies" and (item.hull_max <= 0 or item.radius <= 0):
                    raise ValueError("Invalid enemy statistics.")
                if category == "projectiles" and item.owner not in ("player", "enemy"):
                    raise ValueError("Invalid projectile owner.")
                result[category].append(item)
        entry = data.get("player_entry", [WORLD_W/2, WORLD_H/2 + 190])
        if not isinstance(entry, list) or len(entry) != 2 or not all(type(n) in (int, float) for n in entry):
            raise ValueError("Invalid arrival position.")
        result["player_entry"] = Vec2(entry)
        return result

    def save_path(self, slot="quicksave"):
        if slot not in {key for key, _ in SLOTS}:
            raise ValueError("Unknown save slot.")
        return self.data_dir / f"{slot}.json"

    def refresh_saves(self):
        legacy = [self.data_dir / "save_data_v2.json"]
        if not os.environ.get("STARFALL_SAVE_DIR"):
            legacy.append(BASE_DIR / "save_data_v2.json")
        self.save_rows = list_slots(self.data_dir, legacy)

    def snapshot(self, reason="Manual save"):
        self.store_current_system_state()
        return {
            "version": SAVE_VERSION, "game_version": VERSION, "saved_at": datetime.now(timezone.utc).isoformat(),
            "reason": reason, "session_id": self.session_id, "play_seconds": self.play_seconds,
            "current_system": self.current_system, "systems": [object_data(s) for s in self.systems],
            "system_states": self.system_states, "missions": [object_data(m) for m in self.missions],
            "player": object_data(self.player, exclude=("stats",)),
            "rng_state": encode(random.getstate()), "waypoint": self.waypoint,
            "tracked_mission": self.tracked_mission, "docked": self.docked,
            "target_ref": self.target_record(),
            "exploration": self.exploration,
            "reputation": self.reputation,
            "loadout_presets": self.loadout_presets,
            "expedition": self.expedition,
            "hangars": self.hangars,
            "maneuver": self.maneuver_record(),
            "travel_route": self.travel_route,
            "contract_board": self.contract_board,
        }

    def validate_save(self, data):
        previous_rng = random.getstate()
        try:
            return self.prepare_load(data)
        finally:
            random.setstate(previous_rng)

    def save_game(self, slot="quicksave", reason="Quicksave", quiet=False):
        """Write a slot only if the snapshot passes the same checks a later load will apply.

        quiet suppresses the success message (autosaves); failures are always reported.
        """
        if not self.session_active:
            self.notify("Start or load a game before saving.", 3, DIM)
            return False
        data = self.snapshot(reason)
        try:
            self.validate_save(json.loads(json.dumps(data, allow_nan=False)))
        except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError) as exc:
            print(f"Save blocked: the current game state failed its load check: {exc}", file=sys.stderr)
            self.notify("Save blocked: the game state failed its load check. Your previous save is retained.", 6, RED)
            return False
        try:
            write_slot(self.save_path(slot), data, validator=self.validate_save)
        except (OSError, ValueError, TypeError) as exc:
            print(f"Save failed: {exc}", file=sys.stderr)
            self.notify("Save failed. Your previous save is retained. Check free space and permissions.", 6, RED)
            return False
        self.refresh_saves()
        self.last_saved = datetime.now().strftime("%H:%M")
        if not quiet:
            self.notify(f"{reason} saved at {self.last_saved}.", 3, GREEN)
        return True

    def autosave(self, reason):
        if not self.settings["autosave"] or not self.session_active:
            return False
        keys = ["autosave_1", "autosave_2", "autosave_3"]
        try:
            slot = min(keys, key=lambda key: self.save_path(key).stat().st_mtime if self.save_path(key).exists() else 0)
            success = self.save_game(slot, f"Autosave: {reason}", quiet=True)
        except OSError as exc:
            print(f"Autosave failed: {exc}", file=sys.stderr)
            self.notify("Autosave failed. Use Save / Load to try a manual save.", 5, RED)
            success = False
        self.autosave_elapsed = 0.0
        return success

    def prepare_load(self, data):
        version = data.get("version", 2)
        if type(version) is not int or version not in range(2, SAVE_VERSION + 1):
            raise ValueError("Unsupported save version.")
        complete = version >= 4
        raw_systems = data.get("systems")
        if not isinstance(raw_systems, list) or not 1 <= len(raw_systems) <= 100:
            raise ValueError("Invalid star systems.")
        systems = [restore_object(SectorSystem("", "", 1, "", "", False, 0, 0), s, required=complete) for s in raw_systems]
        ids = {s.system_id for s in systems}
        if len(ids) != len(systems) or any(not s.system_id or not 1 <= s.difficulty <= 10 for s in systems):
            raise ValueError("Invalid star-system identifiers.")
        current = data.get("current_system", 0)
        if type(current) is not int or not 0 <= current < len(systems):
            raise ValueError("Invalid current system.")
        player = restore_object(Player(), data.get("player"), required=complete, exclude=("stats", "recovery_timer") if version >= 6 else ("stats", "recovery_timer", "extra_utilities", "rigs"))
        recovery = data['player'].get('recovery_timer', 0.0)
        if type(recovery) not in (int, float) or not math.isfinite(recovery) or not 0 <= recovery <= RECOVERY_SECONDS:
            raise ValueError('Invalid recovery shield timer.')
        player.recovery_timer = float(recovery)
        player.dead_timer = min(DESTRUCTION_SECONDS,max(0,player.dead_timer)) if player.hull <= 0 else 0.0
        if version < 6 and 0 < len(player.weapons) < 3:
            player.weapons += ["pulse_laser"] * (3-len(player.weapons))
            player.owned_weapons.add("pulse_laser")
        if player.ship_id not in SHIP_HULLS or not player.weapons or len(player.weapons) > 3 or any(w not in WEAPONS for w in player.weapons):
            raise ValueError("Unknown ship or weapon.")
        validate_fitting_shape(player, MODULES, WEAPONS)
        if fitting_errors(player, MODULES, WEAPONS):
            raise ValueError("Invalid ship fitting in save.")
        loadout_presets = validate_presets(data.get("loadout_presets", {} if version < 6 else None), player, MODULES, WEAPONS)
        if player.ship_id not in player.owned_ships or not player.owned_ships <= set(SHIP_HULLS) or not player.owned_weapons <= set(WEAPONS) or not player.unlocked_research <= set(RESEARCH_NODES):
            raise ValueError("Unknown unlocks in save.")
        if not 0 <= player.selected_weapon < len(player.weapons):
            raise ValueError("Invalid weapon slot.")
        for mapping in (player.inventory, player.weapon_cooldowns):
            if any(type(v) not in (int, float) or v < 0 for v in mapping.values()):
                raise ValueError("Invalid inventory or cooldown.")
        if not set(WEAPONS) <= set(player.weapon_cooldowns):
            raise ValueError("Missing weapon cooldowns.")
        if player.credits < 0 or player.cargo_used < 0:
            raise ValueError("Invalid player balances.")
        player.recalculate_stats(reset=False)
        raw_missions = data.get("missions", [])
        if not isinstance(raw_missions, list):
            raise ValueError("Invalid mission list.")
        missions = [restore_object(Mission("", "", "", "kill", "", 1, {}, ""), m, required=complete) for m in raw_missions]
        if len({m.mission_id for m in missions}) != len(missions):
            raise ValueError("Duplicate mission identifiers.")
        validate_mission_records(missions, systems, ENEMY_STATS)
        for mission in missions:
            if mission.system_id not in ids or mission.required < 1 or not 0 <= mission.progress <= mission.required or any(type(v) is not int or v < 0 for v in mission.reward.values()):
                raise ValueError("Invalid mission data.")
        raw_states = data.get("system_states", {})
        if not isinstance(raw_states, dict) or any(sid not in ids for sid in raw_states):
            raise ValueError("Invalid system history.")
        decoded = {sid: self.decode_system(state, complete=complete, resources_required=version >= 7, stories_required=version >= 8, sites_required=version >= 13) for sid, state in raw_states.items()}
        if systems[current].system_id not in decoded:
            raise ValueError("The current system has no snapshot.")
        if version < 5:
            for system in systems:
                if system.system_id in decoded:
                    add_discovery_sites(system, decoded[system.system_id]["pois"], POI)
        if version < 7:
            for system in systems:
                if system.system_id in decoded:
                    add_resource_sites(system, decoded[system.system_id]["pois"], POI)
        validate_resource_systems(decoded)
        exploration = validate_exploration(data.get("exploration", empty_exploration() if version < 5 else None), decoded, systems, player)
        if version < 8:
            for system in systems:
                if system.system_id in decoded:
                    add_expedition_sites(system, decoded[system.system_id]["pois"], systems, POI)
        expedition = validate_expedition(data.get("expedition", empty_expedition(systems) if version < 8 else None), decoded, systems, player, exploration)
        if version < 13:
            for system in systems:
                if system.system_id in decoded:
                    add_varied_sites(system, decoded[system.system_id]["pois"], systems, POI)
        validate_site_systems(decoded, systems)
        reputation = validate_reputation(data.get("reputation") if version >= 12 else
                                         migrate_reputation(missions, exploration, expedition), player)
        hangars = validate_hangars(data.get("hangars", empty_hangars(systems) if version < 9 else None), systems)
        # Normalize legacy snapshots to the new shape. Old saves cannot recover
        # encounters that their original format never stored.
        states = {sid: {**{k: [object_data(obj) for obj in value] for k, value in state.items() if k != "player_entry"},
                        "player_entry": list(state["player_entry"])} for sid, state in decoded.items()}
        rng_state = random.getstate()
        if complete:
            def tuples(value):
                return tuple(tuples(v) for v in value) if isinstance(value, list) else value
            rng_state = tuples(data["rng_state"])
            random.Random().setstate(rng_state)
        waypoint = data.get("waypoint")
        if waypoint is not None:
            if not isinstance(waypoint, dict) or waypoint.get("system_id") not in ids or not isinstance(waypoint.get("label"), str) or not all(type(waypoint.get(axis)) in (int, float) for axis in ("x", "y")):
                raise ValueError("Invalid navigation marker.")
            radius = waypoint.get("arrival_radius", 75)
            if type(radius) not in (int, float) or not 1 <= radius <= 1000 or not 0 <= waypoint["x"] <= WORLD_W or not 0 <= waypoint["y"] <= WORLD_H:
                raise ValueError("Invalid navigation coordinates.")
        target_ref = self.validate_target_record(data.get("target_ref"), decoded[systems[current].system_id], systems[current].has_station)
        play_seconds = data.get("play_seconds", 0.0)
        if type(play_seconds) not in (int, float) or play_seconds < 0:
            raise ValueError("Invalid play time.")
        tracked = data.get("tracked_mission")
        if tracked is not None and tracked not in {m.mission_id for m in missions}:
            raise ValueError("Invalid tracked mission.")
        docked = data.get("docked", False)
        if type(docked) is not bool:
            raise ValueError("Invalid docking status.")
        if docked and (not systems[current].has_station or player.pos.distance_to(Vec2(WORLD_W/2, WORLD_H/2)) > 250):
            raise ValueError("Invalid docked position.")
        if version >= 10 and "maneuver" not in data:
            raise ValueError("Missing flight command state.")
        if player.hull <= 0: docked = False
        maneuver = validate_maneuver(None if player.hull <= 0 else data.get("maneuver"), target_ref, decoded[systems[current].system_id], player, docked)
        travel_route = validate_route(data.get("travel_route", empty_route() if version < 14 else None), systems, current)
        contract_board = validate_board(data.get("contract_board", empty_board() if version < 15 else None), missions, systems)
        session = data.get("session_id", str(uuid.uuid4()))
        if not isinstance(session, str):
            raise ValueError("Invalid session identifier.")
        return dict(systems=systems, current_system=current, player=player, missions=missions,
                    system_states=states, entities=decoded[systems[current].system_id],
                    rng_state=rng_state, waypoint=waypoint, play_seconds=play_seconds,
                    tracked_mission=tracked, docked=docked, session_id=session, target_ref=target_ref, exploration=exploration, loadout_presets=loadout_presets, expedition=expedition, hangars=hangars, maneuver=maneuver, reputation=reputation, travel_route=travel_route, contract_board=contract_board)

    def load_game(self, path=None):
        if path is None:
            path = self.save_path()
        path = Path(path)
        previous_rng = random.getstate()
        candidate = None
        error = "No save found."
        recovered = False
        for source in (path, Path(str(path) + ".bak")):
            try:
                candidate = self.prepare_load(read_json(source))
                recovered = source != path
                break
            except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError) as exc:
                error = str(exc)
            finally:
                random.setstate(previous_rng)
        if candidate is None:
            print(f"Load failed ({path}): {error}", file=sys.stderr)
            self.notify("Could not load this save or its backup. Current game unchanged.", 6, RED)
            return False
        self.audio.reset()
        self.defeat_active = False
        entities = candidate.pop("entities")
        rng_state = candidate.pop("rng_state")
        target_ref = candidate.pop("target_ref")
        maneuver = candidate.pop("maneuver")
        for key, value in candidate.items():
            setattr(self, key, value)
        for key in ("pois", "enemies", "loot", "mines", "projectiles"):
            setattr(self, key, entities[key])
        self.fx.clear()
        self.station_pos = Vec2(WORLD_W/2, WORLD_H/2) if self.systems[self.current_system].has_station else Vec2(-99999, -99999)
        random.setstate(rng_state)
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.restore_target(target_ref)
        self.restore_maneuver(maneuver)
        # Older campaigns can hold contracts whose target never existed; supply them now.
        self.ensure_all_contract_targets()
        self.floaters = []
        self.notifications = []
        self.scan_ring = 0.0
        self.show_map = False
        self.session_active = True
        self.autosave_elapsed = 0.0
        self.state = "station" if self.docked else "flight"
        self.pending_confirmation = None
        self.suppress_fire = True
        self.notify("Backup recovered. Save to a manual slot to keep this recovery." if recovered else "Game loaded.", 5, GREEN)
        self.refresh_saves()
        return True

    def continue_game(self):
        self.refresh_saves()
        candidates = sorted((row for row in self.save_rows if row["exists"] or row["backup"]), key=lambda row: row["mtime"], reverse=True)
        for row in candidates:
            if self.load_game(row["path"]):
                return True
        self.notify("No usable save found. Choose New Game to begin.", 5, DIM)
        return False

    def new_game(self):
        self.defeat_active = False
        self.audio.reset()
        self.player = Player()
        self.systems = self.generate_sector()
        self.current_system = 0
        self.systems[0].discovered = True
        self.system_states = {}
        self.travel_route = empty_route()
        self.route_page = 0
        self.reputation = empty_reputation()
        self.exploration = empty_exploration()
        self.expedition = empty_expedition(self.systems)
        self.hangars = empty_hangars(self.systems)
        self.loadout_presets = {}
        self.enemies, self.loot, self.mines, self.projectiles, self.floaters, self.pois = [], [], [], [], [], []
        self.fx.clear()
        self.notifications = []
        self.session_id = str(uuid.uuid4())
        self.play_seconds = 0.0
        self.autosave_elapsed = 0.0
        self.waypoint = None
        self.tracked_mission = None
        self.contract_board = empty_board()
        self.docked = False
        self.show_map = False
        self.scan_ring = 0.0
        self.session_active = True
        self.state = "flight"
        self.pending_confirmation = None
        self.suppress_fire = True
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.generate_system_contents(self.systems[0])
        self.generate_missions()
        keys = {action: pygame.key.name(self.settings["bindings"][action]).upper() for action in
                ("Move up", "Move left", "Move down", "Move right", "Sector map", "Interact")}
        self.notify(f"Welcome, pilot. {keys['Move up']}{keys['Move left']}{keys['Move down']}{keys['Move right']} / arrows fly. "
                    f"[{keys['Sector map']}] Travel to other systems, or [{keys['Interact']}] to dock here.", 6, CYAN)

    # ------------------------------------------------------------------
    # Loop and event handling
    # ------------------------------------------------------------------

    def notify(self, text: str, time: float = 3.2, color: Tuple[int, int, int] = WHITE) -> None:
        self.notifications.insert(0, Notification(text, time, color))
        self.notifications = self.notifications[:7]

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            running = self.handle_events()
            if not running:
                break
            self.update(dt)
            self.draw()
        self.audio.close()
        pygame.quit()

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if self.route_destruction_event(event):
                continue
            if self.route_interface_event(event):
                continue
            if self.route_flight_hud(event):
                continue
            if self.route_maneuver_event(event):
                continue
            if self.route_navigation_event(event):
                continue
            if event.type == pygame.KEYDOWN and self.state == "flight":
                action = next((name for name, key in self.settings["bindings"].items() if key == event.key), None)
                if action == "Pause":
                    self.open_pause()
                elif action == "Help":
                    self.toggle_help()
                elif action == "Expedition":
                    self.open_expedition()
                elif action == "Mine / salvage":
                    self.toggle_extraction()
                elif action == "Discovery journal":
                    self.open_journal()
                elif action == "Navigation":
                    self.navigation_page = 0
                    self.open_menu("navigation")
                elif action or event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    from preferences import DEFAULT_BINDINGS
                    self.handle_flight_key(DEFAULT_BINDINGS[action] if action else event.key)
        return not self.quit_requested

    def handle_flight_key(self, key: int) -> None:
        if key == pygame.K_TAB:
            self.player.selected_weapon = (self.player.selected_weapon + 1) % len(self.player.weapons)
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3):
            idx = key - pygame.K_1
            if idx < len(self.player.weapons): self.player.selected_weapon = idx
        elif key == pygame.K_q:
            self.scan()
        elif key == pygame.K_m:
            self.show_map = not self.show_map
        elif key == pygame.K_e:
            poi, station = self.nearest_interactable()
            if station:
                self.open_menu("station")
                self.stop_extraction()
                self.cancel_maneuver()
                self.docked = True
                self.player.vel = Vec2()
                self.refresh_contract_board()
                self.autosave("docked at station")
                self.notify("Docked at station. Repair, research, fit modules, accept missions, or jump systems.", 3.5, CYAN)
            elif poi:
                self.activate_poi(poi)
            else:
                self.notify("No interactable site nearby.", 1.8, DIM)
        elif key == pygame.K_g:
            self.open_travel()

    def update(self, dt: float) -> None:
        self.tick_interface(dt)
        self.audio.update(self, dt)
        for n in self.notifications: n.time -= dt
        self.notifications = [n for n in self.notifications if n.time > 0]
        for ft in self.floaters: ft.update(dt)
        self.floaters = [f for f in self.floaters if f.time > 0]
        if self.state != "flight" or self.show_map:
            return
        self.tick_extraction_feedback(dt)
        self.fx.level = effects_level(self.settings["graphics_quality"])
        self.fx.update(dt)
        if self.player.hull <= 0:
            self.update_destruction(dt)
            return
        mouse_screen = self.mouse_position()
        self.camera = self.player.pos - Vec2(WIDTH/2, HEIGHT/2)
        self.camera.x = clamp(self.camera.x, 0, WORLD_W - WIDTH)
        self.camera.y = clamp(self.camera.y, 0, WORLD_H - HEIGHT)
        mouse_world = mouse_screen + self.camera
        keys = FlightKeys(pygame.key.get_pressed(), self.settings["bindings"])
        desired_velocity = self.maneuver_velocity(dt, keys)
        old_boost = self.player.dash_cooldown
        old_health = (self.player.shield, self.player.hull)
        self.player.update(dt, keys, mouse_world, in_combat=bool(self.enemies), desired_velocity=desired_velocity)
        self.emit_engine_trail(dt)
        if self.player.dash_cooldown > old_boost:
            self.play_sound("boost")
        self.apply_aim_assist()
        firing = pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]
        if not firing:
            self.suppress_fire = False
        if firing and not self.suppress_fire and self.player.can_fire():
            shot = self.player.fire()
            if shot:
                self.projectiles.append(shot)
                self.fx.muzzle(shot.pos, self.player.angle, shot.color)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
        if self.scan_ring > 0:
            self.scan_ring -= self.player.stats["scan_range"] * dt * 1.4
            if self.scan_ring < 0: self.scan_ring = 0
        # Hazard effects.
        sys = self.systems[self.current_system]
        if sys.hazard == "Radiation" and self.player.shield <= 1 and random.random() < 0.01:
            self.player.take_damage(4)
            self.floaters.append(FloatingText("radiation", Vec2(self.player.pos), ORANGE, 0.8))
        # Enemies.
        new_enemies: List[Enemy] = []
        new_mines: List[Mine] = []
        for enemy in self.enemies:
            old_charge = enemy.charge_time
            shot, summons, mines = enemy.update(dt, self.player, self.hostile_damage_scale())
            if enemy.boss and enemy.charge_time > old_charge:
                self.play_sound("boss_charge", enemy.pos)
            if shot:
                self.projectiles.append(shot)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
            new_enemies.extend(summons[:max(0, 24-len(self.enemies)-len(new_enemies))])
            new_mines.extend(mines)
        self.enemies.extend(new_enemies)
        self.mines.extend(new_mines)
        # Mines.
        for mine in self.mines:
            mine.update(dt)
            if mine.armed <= 0 and self.player.pos.distance_to(mine.pos) < mine.radius:
                actual = self.take_hostile_damage(mine.damage)
                if actual: self.floaters.append(FloatingText(f"-{int(actual)}", Vec2(self.player.pos), RED, 1.0))
                mine.life = 0
        self.mines = [m for m in self.mines if m.life > 0]
        # Projectiles.
        for proj in self.projectiles:
            proj.update(dt)
            if proj.owner == "player":
                for enemy in self.enemies:
                    if enemy.alive and proj.pos.distance_to(enemy.pos) < enemy.radius + proj.radius:
                        enemy.take_damage(proj.damage)
                        self.fx.impact(proj.pos, proj.color, 1.4 if proj.weapon_id in ("railgun", "void_lance", "missile_rack") else 1.0)
                        self.play_sound("impact", enemy.pos)
                        self.floaters.append(FloatingText(str(int(proj.damage)), Vec2(enemy.pos), YELLOW if proj.weapon_id in ("railgun", "void_lance") else WHITE, 0.75))
                        if proj.pierce > 0:
                            proj.pierce -= 1
                        else:
                            proj.life = 0
                        break
            else:
                if proj.pos.distance_to(self.player.pos) < 34 + proj.radius:
                    actual = self.take_hostile_damage(proj.damage)
                    self.fx.impact(proj.pos, (90, 190, 255) if self.player.shield > 0 else proj.color)
                    if actual: self.floaters.append(FloatingText(f"-{int(actual)}", Vec2(self.player.pos), RED, 0.8))
                    proj.life = 0
        self.projectiles = [p for p in self.projectiles if p.life > 0 and -100 <= p.pos.x <= WORLD_W + 100 and -100 <= p.pos.y <= WORLD_H + 100]
        # Enemy death.
        dead = [e for e in self.enemies if not e.alive]
        for e in dead:
            self.fx.explosion(e.pos, e.radius * (1.4 if e.boss else 1.0), engine_color(e.kind))
            self.play_sound("explosion", e.pos)
            self.spawn_salvage_wreck(e)
            self.spawn_loot_bundle(e.pos, e.loot_table, self.systems[self.current_system].difficulty, 2 if e.boss else 0)
            self.player.score += e.score
            self.floaters.append(FloatingText(f"+{e.score}", Vec2(e.pos), GREEN, 1.2))
            self.progress_missions("kill", e.kind, 1, self.systems[self.current_system].system_id)
            self.unlock_blueprint_from_boss(e.kind)
            self.expedition_enemy_defeated(e)
        self.enemies = [e for e in self.enemies if e.alive]
        if self.player.hull <= 0:
            self.begin_destruction()
            return
        self.update_industry(dt, firing=firing and not self.suppress_fire)
        # Loot pickup.
        magnet = self.player.has_module_trait("magnet")
        for item in self.loot:
            item.update(dt, self.player.pos, magnet)
            if item.pos.distance_to(self.player.pos) < 42:
                if item.cargo_cost() == 0 or self.player.cargo_used + item.cargo_cost() <= self.player.stats["cargo_max"]:
                    item.picked = True
                    self.play_sound("pickup", item.pos)
                    if item.kind == "credits": self.player.credits += item.amount
                    elif item.kind.endswith("blueprint"):
                        self.apply_blueprint(item.kind)
                    else:
                        self.player.inventory[item.kind] = self.player.inventory.get(item.kind, 0) + item.amount
                    self.player.cargo_used += item.cargo_cost()
                    self.floaters.append(FloatingText(f"+{item.amount} {resource_label(item.kind)}", Vec2(item.pos), item.color(), 0.9))
                else:
                    self.notify("Cargo hold full. Return to station or research Expanded Cargo.", 2.2, RED)
        self.loot = [l for l in self.loot if not l.picked]
        if self.player.hull < old_health[1]:
            self.play_sound("hull_hit")
        elif self.player.shield < old_health[0]:
            self.play_sound("shield_hit")
        self.update_navigation()
        self.play_seconds += dt
        self.autosave_elapsed += dt
        if self.autosave_elapsed >= self.settings["autosave_minutes"] * 60:
            self.autosave("timed checkpoint")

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

    def apply_blueprint(self, kind: str) -> None:
        if kind == "reaver_blueprint": self.player.owned_weapons.add("railgun")
        elif kind == "salvage_blueprint": self.player.unlocked_research.add("salvage_drone")
        elif kind == "phase_blueprint": self.player.unlocked_research.add("phase_shield")
        elif kind == "void_blueprint": self.player.owned_weapons.add("void_lance"); self.player.unlocked_research.add("void_lance_research")
        self.notify(f"Blueprint recovered: {resource_label(kind)}", 3.5, YELLOW)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def emit_engine_trail(self, dt: float) -> None:
        speed = self.player.vel.length()
        if speed < 40:
            return
        self._trail_debt = getattr(self, "_trail_debt", 0.0) + dt * (70 if self.fx.level >= 2 else 35) * min(1.0, speed / 300)
        while self._trail_debt >= 1:
            self._trail_debt -= 1
            self.fx.exhaust(self.player.pos, self.player.angle, 32, PLAYER_ENGINE)

    def draw_station_lights(self, centre: Vec2) -> None:
        t = self.fx.time
        for i, (dx, dy) in enumerate(((-70, -58), (70, -58), (-70, 58), (70, 58))):
            pulse = max(0.0, math.sin(t * 2.4 + i * 1.6))
            add_glow(self.screen, (centre.x + dx, centre.y + dy), 12, (255, 90, 70) if i < 2 else (90, 220, 255), 0.25 + 0.6 * pulse)
        add_glow(self.screen, centre, 120, (60, 140, 220), 0.12)

    def prepare_renderer(self):
        size = render_size(self.viewport().size, self.settings['graphics_quality'])
        if self.screen.get_size() != size:
            self.screen = Canvas(size)
            self.refresh_fonts()

    def draw(self) -> None:
        self.prepare_renderer()
        self.camera = self.player.pos - Vec2(WIDTH/2, HEIGHT/2)
        self.camera.x = clamp(self.camera.x, 0, WORLD_W - WIDTH)
        self.camera.y = clamp(self.camera.y, 0, WORLD_H - HEIGHT)
        sys = self.systems[self.current_system]
        self.starfield.draw(self.screen, self.camera, sys.hazard, sys.seed)
        # station
        if sys.has_station:
            screen = self.station_pos - self.camera
            self.screen.blit(self.assets.station, self.assets.station.get_rect(center=screen))
            self.draw_station_lights(screen)
            draw.circle(self.screen, CYAN, (int(screen.x), int(screen.y)), 126, 1)
            interact_key = pygame.key.name(self.settings["bindings"]["Interact"]).upper()
            label = self.font.render(f"Frontier Station [{interact_key}]", True, CYAN)
            self.screen.blit(label, (int(screen.x - label.get_width()/2), int(screen.y + 105)))
        self.draw_jump_beacon()
        # POIs and objects
        selected = self.selected_contact()
        nearest, _ = self.nearest_interactable()
        for poi in self.pois:
            details = (selected is not None and selected.obj is poi) or poi is nearest
            poi.draw(self.screen, self.camera, self.assets, self.small, show_details=details)
        for mine in self.mines:
            mine.draw(self.screen, self.camera)
        for loot in self.loot:
            loot.draw(self.screen, self.camera, self.small)
        self.fx.draw(self.screen, self.camera, 0)
        for proj in self.projectiles:
            proj.draw(self.screen, self.camera, self.assets)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera, self.assets, self.small)
        self.draw_extraction_effects()
        if self.player.hull > 0:
            self.player.draw(self.screen, self.camera, self.assets, 0.75 + 0.25 * math.sin(self.fx.time * 37))
        self.fx.draw(self.screen, self.camera, 1)
        if self.scan_ring > 0:
            draw.circle(self.screen, CYAN, (int(self.player.pos.x - self.camera.x), int(self.player.pos.y - self.camera.y)), int(self.player.stats["scan_range"] - self.scan_ring), 2)
        for ft in self.floaters:
            text = self.small.render(ft.text, True, ft.color)
            self.screen.blit(text, (int(ft.pos.x - self.camera.x), int(ft.pos.y - self.camera.y)))
        self.draw_hud()
        if self.show_map:
            self.draw_map_overlay()
        elif self.state == "flight":
            self.draw_navigation()
            self.draw_industry()
            self.draw_maneuvers()
            self.draw_help_launcher()
        self.draw_interface()
        self.draw_notifications()
        self.draw_combat_status()
        self.present()

    def draw_panel(self, rect: pygame.Rect, title: str) -> None:
        draw.rect(self.screen, PANEL, rect, border_radius=10)
        draw.rect(self.screen, (70, 92, 125), rect, 2, border_radius=10)
        title_s = self.big.render(title, True, WHITE)
        self.screen.blit(title_s, (rect.x + 18, rect.y + 14))

    def draw_hud(self) -> None:
        self.draw_compact_hud()


HEADLESS_DRIVERS = ("offscreen", "dummy")


def parse_window_size(value):
    try:
        width, height = (int(part) for part in value.lower().split("x"))
        if not 320 <= width <= 7680 or not 180 <= height <= 4320:
            raise ValueError
        return width, height
    except ValueError:
        raise argparse.ArgumentTypeError("Use WIDTHxHEIGHT from 320x180 through 7680x4320 (for example 1920x1080).")


def main():
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--version", action="version", version=APP_TITLE)
    parser.add_argument("--window-size", type=parse_window_size, metavar="WIDTHxHEIGHT")
    parser.add_argument("--safe-video", action="store_true", help="Start in a safe 960x540 window, ignoring saved fullscreen settings.")
    parser.add_argument("--no-audio", action="store_true", help="Run without opening an audio device.")
    parser.add_argument("--smoke-test", action="store_true", help="Render gameplay and menus headlessly, then exit; does not read/write saves.")
    args = parser.parse_args()
    if args.smoke_test:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    try:
        import tempfile
        temporary = tempfile.TemporaryDirectory(prefix="starfall-smoke-") if args.smoke_test else None
        game = Game(args.window_size, data_dir=temporary.name if temporary else None, start_menu=not args.smoke_test, safe_video=args.safe_video, audio_enabled=False if args.no_audio or args.smoke_test else None)
        if args.smoke_test:
            game.settings["autosave"] = False
        elif pygame.display.get_driver() in HEADLESS_DRIVERS and os.environ.get("SDL_VIDEODRIVER") not in HEADLESS_DRIVERS:
            # SDL silently falls back to an invisible driver when no desktop session is reachable.
            print(f"No desktop display found (SDL chose '{pygame.display.get_driver()}'). "
                  "Start the game from your desktop session, where DISPLAY or WAYLAND_DISPLAY is set.", file=sys.stderr)
            return 1
        print(APP_TITLE)
        print(f"Python {sys.version.split()[0]} | Pygame {pygame.version.ver} | SDL {pygame.get_sdl_version()}")
        print(f"Display: {pygame.display.get_driver()} | Save folder: {game.data_dir}")
        if args.smoke_test:
            for _ in range(120):
                game.handle_events()
                game.update(1 / FPS)
                game.draw()
            for state in ("main_menu", "station", "research", "equipment", "weapon_select", "missions", "shipyard", "sector", "pause", "settings", "controls", "saves", "navigation", "journal", "loadouts", "cargo", "expedition", "hangar", "flight_commands", "builds", "flight_help", "reputation", "video", "audio"):
                game.state = state
                game.draw()
            game.open_route_planner()
            game.draw()
            game.open_journal()
            game.journal_tab = 'Sites'
            game.draw()
            survey = next(p for p in game.pois if p.survey_site and p.discovered)
            game.open_survey(survey)
            game.draw()
            game.state = "flight"
            game.show_map = True
            game.draw()
            print("PASS: 120 gameplay frames, 27 menu views (including exploration sites and route planner), and the tactical map rendered.")
            temporary.cleanup()
        else:
            game.run()
        return 0
    except pygame.error as exc:
        print(f"Pygame error: {exc}", file=sys.stderr)
        print("Run from your desktop session. See README.md for Wayland/X11 troubleshooting.", file=sys.stderr)
        return 1
    finally:
        pygame.quit()


if __name__ == "__main__":
    sys.exit(main())

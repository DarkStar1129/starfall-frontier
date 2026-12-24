"""Configuration, colors and the catalog tables (weapons, modules, hulls, enemies, research, loot)."""
from __future__ import annotations

import os
from typing import Any, Dict, List, Tuple

import pygame

from boss_gear import install_boss_gear
from warlord_data import install_rematch_gear
from discovery_content import install_modules
from expedition import install_expedition_data
from long_echo import install_operation_data
from faction_stories import install_story_data
from fitting import install_fitting_data
from fleet_data import install_fleet_data
from hostile_roles import install_role_data
from industry import install_industry_data
from platform_support import BASE_DIR
from reputation import install_reputation_data
from ashfall_data import install_ashfall_data
from boarding_data import install_boarding_data
from smuggling_data import install_smuggling_data
from traffic_data import install_traffic_data


WIDTH, HEIGHT = 1280, 720
FPS = 60
WORLD_W, WORLD_H = 5600, 5600
ASSET_DIR = os.path.join(BASE_DIR, "assets")

WHITE = (238, 245, 255)
DIM = pygame.Color(145, 160, 184)
# Semantic colors are mutable pygame.Color objects: palette.apply_palette recolors them in place.
CYAN = pygame.Color(75, 210, 255)
BLUE = pygame.Color(76, 145, 255)
GREEN = pygame.Color(95, 235, 135)
YELLOW = pygame.Color(255, 223, 99)
ORANGE = pygame.Color(255, 145, 54)
RED = pygame.Color(255, 76, 70)
PURPLE = pygame.Color(176, 104, 255)
TEAL = (84, 255, 214)
BLACK = (5, 8, 14)
PANEL = pygame.Color(13, 20, 34)
PANEL_2 = (22, 32, 52)
PANEL_3 = (31, 43, 68)

Vec2 = pygame.math.Vector2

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
install_boss_gear(MODULES)
install_rematch_gear(MODULES)
install_smuggling_data(MODULES)
install_boarding_data(MODULES)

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
install_operation_data(MODULES, ENEMY_STATS)
install_role_data(ENEMY_STATS)
install_traffic_data(ENEMY_STATS)
install_reputation_data(MODULES)
install_story_data(MODULES)

# Board contracts and sector missions pay their base credits times this (travel bonuses excluded).
CONTRACT_PAY = 1.5


def contract_pay(base):
    return round(base * CONTRACT_PAY)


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

install_ashfall_data(MODULES, ENEMY_STATS, LOOT_TABLES)

POI_TYPES = [
    "Abandoned Wreck", "Asteroid Field", "Distress Signal", "Smuggler Cache", "Pirate Ambush Zone",
    "Derelict Station", "Nebula Anomaly", "Ancient Ruin", "Drone Mining Complex", "Cult Signal Shrine",
    "Ancient Defense Grid", "Boss Site"
]

PREFIXES = ["Silent", "Broken", "Forgotten", "Ashen", "Cold", "Lost", "Crimson", "Hollow", "Drifting", "Shattered", "Vesper", "Iron", "Ghost"]
CODES = ["XR-17", "K9", "Delta-4", "113-A", "Vesper", "Black-6", "Helix", "Theta-9", "Axiom", "Crown", "Mara", "Sable"]
SYSTEM_NAMES = ["Vesper-9", "Kharon Belt", "Ebon Reach", "Delta Crown", "Axiom Gate", "Riftward", "Kestrel Drift", "Mara's Wake", "Helix Grave", "Black-6", "Ardent Spur", "Silent Halo"]

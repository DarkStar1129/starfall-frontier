"""Sector systems, missions and points of interest (sites)."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Dict, Optional

import pygame

from ashfall import ashfall_art
from faction_stories import site_art
from game_data import CODES, CYAN, DIM, GREEN, ORANGE, PREFIXES, PURPLE, RED, TEAL, Vec2, WHITE
from industry import resource_summary
from objects import Assets
from rendering import draw, rotate_artwork
from varied_sites import SITES, site_status
from visual_fx import add_glow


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
        self.intel = False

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

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "POI":
        poi = cls(data["type"], Vec2(data["pos"]), data["threat"], data.get("faction", "Raiders"), data.get("hidden", False), data.get("boss_kind"), data.get("name"))
        poi.discovered = data.get("discovered", not poi.hidden)
        poi.resolved = data.get("resolved", False)
        return poi

    @staticmethod
    def lay(surf, image, centre) -> None:
        surf.blit(image, image.get_rect(center=centre))

    def draw(self, surf: pygame.Surface, camera: Vec2, assets: Assets, font: pygame.font.Font, show_details=True, status=None) -> None:
        screen = self.pos - camera
        if not self.discovered:
            draw.circle(surf, (38, 64, 88), (int(screen.x), int(screen.y)), 13, 2)
            return
        color = GREEN if self.resolved else CYAN if self.discovery_id else (RED if self.boss_kind else ORANGE)
        if not self.resolved and self.type in ("Nebula Anomaly", "Cult Signal Shrine", "Unusual Signal", "Ancient Ruin", "Ancient Defense Grid", "Forge Relay", "Echo Buoy", "Echo Array", "Jamming Site", "Story Site", "Ashfall Site"):
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 520 + self.pos.x)
            glow = PURPLE if self.type in ("Nebula Anomaly", "Cult Signal Shrine") else TEAL
            add_glow(surf, screen, 70, glow, 0.18 + 0.14 * pulse)
        # Rocks and wrecks lie at an angle of their own, so that no two sites look alike.
        turn = round(self.pos.x * 7 + self.pos.y * 13) % 360
        if self.survey_site:
            site = SITES[self.survey_site['key']]
            art = getattr(assets, site['asset'])
            surf.blit(art, art.get_rect(center=screen))
            color = GREEN if self.resolved else site['color']
            # Small corner markers distinguish optional surveys without a large aura.
            for dx,dy in ((-45,-45),(45,-45),(-45,45),(45,45)):
                draw.line(surf,color,(screen.x+dx,screen.y+dy),(screen.x+dx*0.75,screen.y+dy),2)
        elif self.type in ("Forge Relay", "Echo Buoy", "Echo Array", "Jamming Site"):
            surf.blit(assets.beacon, assets.beacon.get_rect(center=screen))
        elif self.type == "Finale Site":
            surf.blit(assets.ruin, assets.ruin.get_rect(center=screen))
        elif self.type in ("Story Site", "Ashfall Site"):
            name = (site_art if self.type == "Story Site" else ashfall_art)(self.story_id)
            art = assets.ships.get(name) or getattr(assets, name)
            surf.blit(art, art.get_rect(center=screen))
        elif self.type in ("Abandoned Research Station", "Derelict Station"):
            surf.blit(assets.derelict, assets.derelict.get_rect(center=screen))
        elif self.resource_id and ":lost:" in self.resource_id:
            add_glow(surf, screen, 46, CYAN, 0.22 + 0.12 * math.sin(pygame.time.get_ticks() / 300))
            self.lay(surf, rotate_artwork(assets.wreck, turn), screen)
        elif self.type in ("Rare Material Deposit", "Mineable Asteroid"):
            self.lay(surf, rotate_artwork(assets.ore, turn), screen)
        elif self.type == "Asteroid Field":
            for i in range(6):
                off = Vec2(38 + (i % 2) * 27, 0).rotate(i * 62 + turn)
                image = assets.ore if i == 1 else assets.field_rocks[(i + turn) % len(assets.field_rocks)]
                self.lay(surf, rotate_artwork(image, turn * (i + 1) + i * 77), screen + off)
        elif self.type in ("Abandoned Wreck", "Distress Signal", "Pirate Ambush Zone", "Ship Log", "Salvage Wreck"):
            self.lay(surf, rotate_artwork(assets.wreck, turn), screen)
        elif self.type in ("Ancient Ruin", "Ancient Defense Grid"):
            surf.blit(assets.ruin, assets.ruin.get_rect(center=screen))
        elif self.type in ("Nebula Anomaly", "Cult Signal Shrine", "Unusual Signal"):
            nebula = assets.nebulae[int(self.pos.x) % 4 if self.type == "Nebula Anomaly" else 0]
            surf.blit(nebula, nebula.get_rect(center=screen))
            surf.blit(assets.beacon, assets.beacon.get_rect(center=screen))
        else:
            container = assets.containers[int(self.pos.x) % 3]
            self.lay(surf, rotate_artwork(container, turn), screen)
        if not show_details:
            return
        draw.circle(surf, color, (int(screen.x), int(screen.y)), self.radius, 1)
        label = font.render(self.name, True, WHITE)
        surf.blit(label, (int(screen.x - label.get_width() / 2), int(screen.y + self.radius * 0.58)))
        encounter_status = status
        status = ("Recovered" if self.resolved else "Surveyed: interact to investigate" if self.surveyed else "Scan to decode") if self.discovery_id else f"Threat {self.threat} | {self.reward_hint}"
        if self.survey_site:
            status = site_status(self)
        if self.resource_id:
            status = resource_summary(self)
        if encounter_status:
            status = encounter_status
        sub = font.render(status, True, DIM)
        surf.blit(sub, (int(screen.x - sub.get_width() / 2), int(screen.y + self.radius * 0.58 + font.get_linesize()+2)))

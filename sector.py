"""SectorMixin: system generation, spawning, site activation and the scanner pulse."""
from __future__ import annotations

import random
from typing import List, Optional, Tuple

from expedition import add_expedition_sites
from exploration import add_discovery_sites
from faction_stories import site_faction
from game_data import (
    CYAN, DIM, ENEMY_STATS, GREEN, LOOT_TABLES, ORANGE, RED, SYSTEM_NAMES, Vec2, WORLD_H, WORLD_W,
    YELLOW, contract_pay)
from hazards import SYSTEM_HAZARDS
from industry import add_resource_sites
from objects import Loot
from scan_intel import describe_plan
from ships import Enemy
from travel import DEPARTURE_RANGE
from utils import clamp, random_point_away_from, weighted_choice
from varied_sites import add_varied_sites
from world import Mission, POI, SectorSystem


class SectorMixin:
    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def generate_sector(self) -> List[SectorSystem]:
        rng = random.Random(88231)
        systems: List[SectorSystem] = []
        factions = ["Raiders", "Drones", "Cult", "Sentinels", "Mixed"]
        for i, name in enumerate(SYSTEM_NAMES):
            diff = clamp(1 + i // 2 + rng.choice([-1, 0, 0, 1]), 1, 5)
            faction = factions[min(len(factions)-1, max(0, int(diff)-1))] if rng.random() < 0.55 else rng.choice(factions)
            if i == 0:
                diff, faction = 1, "Raiders"
            rng.choice(range(5))     # Hazards were once drawn here; kept so everything after stays the same.
            systems.append(SectorSystem(f"sys_{i}", name, int(diff), faction, SYSTEM_HAZARDS[f"sys_{i}"], i in (0, 1, 3, 5, 8, 10), 90 + (i % 4) * 250 + rng.randint(-35, 35), 90 + (i // 4) * 170 + rng.randint(-20, 20), i == 0, rng.randint(10000, 99999)))
        return systems

    def generate_system_contents(self, system: SectorSystem) -> None:
        """Enter a system: restore it, or lay it out the same way in every campaign.

        The layout seeds the shared random numbers. They are put back afterwards, or loot and
        every other chance event would repeat on each visit.
        """
        self.reset_hazards()
        previous_rng = random.getstate()
        try:
            self.build_system_contents(system)
        finally:
            random.setstate(previous_rng)

    def generate_campaign_start(self) -> None:
        """The first system and the standing missions, which are the same in every campaign."""
        self.reset_hazards()
        previous_rng = random.getstate()
        try:
            self.build_system_contents(self.systems[0])
            self.generate_missions()     # Continues the system's random numbers.
        finally:
            random.setstate(previous_rng)

    def build_system_contents(self, system: SectorSystem) -> None:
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
            self.add_operation_sites(system, self.pois)
            self.add_story_sites(system, self.pois)
            self.add_ashfall_sites(system, self.pois)
            self.add_finale_sites(system, self.pois)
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
            boss = self.boss_for_system(system) if system.faction != "Ashen" else None     # The Stoker has one home (ashfall.py).
            btype = "Boss Site" if boss else random.choice(["Drone Mining Complex", "Cult Signal Shrine", "Ancient Defense Grid"])
            self.pois.append(POI(btype, random_point_away_from(Vec2(WORLD_W/2, WORLD_H/2), 900), system.difficulty, system.faction, hidden=True, boss_kind=boss))
        add_discovery_sites(system, self.pois, POI)
        add_resource_sites(system, self.pois, POI)
        add_expedition_sites(system, self.pois, self.systems, POI)
        add_varied_sites(system, self.pois, self.systems, POI)
        self.add_operation_sites(system, self.pois)
        self.add_story_sites(system, self.pois)
        self.add_ashfall_sites(system, self.pois)
        self.add_finale_sites(system, self.pois)
        # Reveal starting area.
        for poi in self.pois:
            if poi.pos.distance_to(self.player.pos) < self.player.stats["scan_range"] * 1.25:
                poi.discovered = True
        for _ in range(4 + system.difficulty * 2):
            pos = random_point_away_from(self.station_pos if system.has_station else Vec2(WORLD_W/2, WORLD_H/2), 800 if system.has_station else 350)
            if random.random() < 0.62:
                self.spawn_enemy(self.vary_patrol(self.enemy_for_system(system), pos), pos, max(1, system.difficulty - 1))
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
        if system.faction == "Ashen": return choice(["ashen_raker", "ashen_raker", "ashen_anchor", "raider_gunship"])
        return choice(["raider_scout", "raider_gunship", "missile_boat"])

    def enemy_name(self, kind: str) -> str:
        return ENEMY_STATS[kind]["name"]

    def boss_for_system(self, system: SectorSystem) -> Optional[str]:
        if system.difficulty >= 5 and system.faction in ("Sentinels", "Mixed"):
            return "warden_axiom"
        if system.faction == "Ashen":     # Raiders hold these systems until you have met the Stoker.
            return "stoker" if self.ashfall["stage"] > 4 else "grim_voss"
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
                reward = {"credits": contract_pay(140 + sys.difficulty * 95), "research_data": 2 + sys.difficulty}
                self.missions.append(Mission(f"kill_{sys.system_id}", f"Suppress {ENEMY_STATS[enemy_target]['name']}s", f"Destroy hostile {ENEMY_STATS[enemy_target]['name']} ships in {sys.name}.", "kill", enemy_target, 3 + sys.difficulty, reward, sys.system_id))
                site_target = rng.choice(["Pirate Ambush Zone", "Drone Mining Complex", "Cult Signal Shrine", "Ancient Ruin", "Abandoned Wreck"])
                reward2 = {"credits": contract_pay(180 + sys.difficulty * 115), "scrap": 5 + sys.difficulty * 2, "research_data": 2 + sys.difficulty}
                self.missions.append(Mission(f"site_{sys.system_id}", f"Clear {site_target}", f"Find and resolve a {site_target} in {sys.name}.", "site", site_target, 1, reward2, sys.system_id))
        self.missions = self.missions[:22]

    def store_current_system_state(self) -> None:
        sysid = self.systems[self.current_system].system_id
        self.system_states[sysid] = self.snapshot_system()

    # ------------------------------------------------------------------
    # Spawning and interactions
    # ------------------------------------------------------------------

    def spawn_enemy(self, kind: str, pos: Vec2, threat: int, elite: bool = True) -> None:
        enemy = self.scale_hostile(Enemy(kind, pos, threat))
        if elite:
            self.roll_elite(enemy)
        self.enemies.append(enemy)

    def spawn_loot_bundle(self, pos: Vec2, table: str, threat: int, bonus: int = 0) -> None:
        # Economy pass (v3.36): the number of drops no longer grows with threat and sellable amounts
        # grow slowly, so combat loot no longer outearns contracts. Research data and alien fragments
        # are scaled up to keep their average yield per kill what it was before.
        drops = random.randint(2, 4) + bonus
        research_scale = (3 + threat) / 3
        for _ in range(drops):
            kind = weighted_choice(LOOT_TABLES.get(table, LOOT_TABLES["cache"]))
            rarity = "common"
            if kind.endswith("blueprint"):
                rarity = "legendary"
                amount = 1
            elif kind == "alien_fragments":
                rarity = "epic" if threat >= 4 else "rare"
                amount = max(1, round((random.randint(1, 3) + threat // 2) * research_scale))
            elif kind == "research_data":
                rarity = "rare"
                amount = max(1, round((random.randint(1, 4) + threat // 2) * research_scale))
            elif kind in ("weapon_parts", "engine_parts", "shield_parts"):
                rarity = "uncommon"
                amount = random.randint(1, 5) + threat // 2
            elif kind == "credits":
                amount = random.randint(8, 20) * max(1, threat)
            else:
                amount = random.randint(2, 6) + threat // 2
            self.loot.append(Loot(kind, amount, Vec2(pos) + Vec2(random.uniform(-40, 40), random.uniform(-40, 40)), rarity, Vec2(random.uniform(-80, 80), random.uniform(-80, 80))))

    def activate_poi(self, poi: POI) -> None:
        if poi.survey_site:
            self.open_survey(poi)
            return
        if poi.story_id:
            if self.player.pos.distance_to(poi.pos) < poi.radius + 75:
                if ':finale:' in poi.story_id:
                    self.open_finale()
                    return
                if ':ashfall:' in poi.story_id:
                    self.open_ashfall()
                    return
                if ':story:' in poi.story_id:
                    self.open_faction_story(site_faction(poi.story_id))
                    return
                (self.open_operation if ":echo:" in poi.story_id else self.open_expedition)()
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
        plan = self.encounter_plan(poi)
        self.notify(f"Entering {poi.name}: {poi.type} Threat {threat}", 3.0, ORANGE)
        spread = 340
        for i, kind in enumerate(plan["hostiles"]):
            if i == 0 and poi.boss_kind:
                offset = Vec2(0, -100)
            else:
                offset = Vec2(random.randint(-spread, spread), random.randint(-spread, spread))
            self.spawn_enemy(kind, poi.pos + offset, threat)
        event = plan["event"]
        if event == "trap":
            self.notify("Trap sprung! Raiders warped in.", 2.8, RED)
        elif event == "lure":
            self.notify("The distress call was a pirate lure.", 2.8, RED)
        elif event == "rescue":
            self.notify("You rescued survivors. They shared credits and research logs.", 3.5, GREEN)
            self.player.credits += 75 * threat
            self.player.inventory["research_data"] += 2 + threat
        if poi.boss_kind:
            self.spawn_loot_bundle(poi.pos, ENEMY_STATS[poi.boss_kind]["loot"], threat, bonus=3)
        else:
            bundle = {"Smuggler Cache": ("cache", 2), "Asteroid Field": ("drone", 1), "Drone Mining Complex": ("drone", 3),
                      "Cult Signal Shrine": ("cult", 2), "Nebula Anomaly": ("cult", 2), "Ancient Ruin": ("sentinel", 2),
                      "Ancient Defense Grid": ("sentinel", 2), "Pirate Ambush Zone": ("raider", 2)}.get(poi.type)
            if poi.type == "Distress Signal":
                bundle = ("raider", 2) if event == "lure" else ("cache", 1)
            if bundle is None:
                bundle = (random.choice(["raider", "drone", "cache"]), 1)
            self.spawn_loot_bundle(poi.pos, bundle[0], threat, bundle[1])
        self.fill_smuggler_cache(poi)
        self.add_encounter_resource(poi)
        self.progress_missions("site", poi.type, 1, sys.system_id)
        self.ease_unrest(2)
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
        self.note_first_flight("scan")
        self.play_sound("scan")
        self.record_stat("scans")
        self.scan_ring = self.scan_reach()
        found = 0
        surveyed = 0
        hidden_allowed = "hidden_sites" in self.player.unlocked_research
        for poi in self.pois:
            if poi.survey_site and poi.pos.distance_to(self.player.pos) <= self.scan_reach():
                surveyed += not poi.survey_site["scanned"]
                found += not poi.discovered
                poi.discovered = True
                poi.survey_site["scanned"] = True
            elif poi.resource_id and poi.pos.distance_to(self.player.pos) <= self.scan_reach():
                found += not poi.discovered
                poi.discovered = True
            elif poi.discovery_id and poi.pos.distance_to(self.player.pos) <= self.scan_reach():
                if not poi.surveyed:
                    surveyed += 1
                    found += not poi.discovered
                    poi.discovered = True
                    poi.surveyed = True
            elif not poi.discovered and poi.pos.distance_to(self.player.pos) <= self.scan_reach():
                if not poi.hidden or hidden_allowed or random.random() < 0.35:
                    poi.discovered = True
                    found += 1
        self.reveal_cloaked(self.scan_reach())
        intel = self.gather_intel(self.scan_reach())
        for loot in self.loot:
            if loot.pos.distance_to(self.player.pos) <= self.scan_reach() * 0.8:
                to_player = self.player.pos - loot.pos
                if to_player.length_squared(): loot.vel += to_player.normalize() * 95
        if surveyed:
            self.notify(f"Surveyed {surveyed} discovery site(s). Approach and interact to investigate.", 4, CYAN)
        elif found:
            self.notify(f"Scanner found {found} new signature(s).", 2.8, CYAN)
        elif not intel:
            self.notify("Scanner pulse complete. No new signatures in range.", 2.2, DIM)
        if len(intel) == 1:
            self.notify(f"Intel: {intel[0].name}: {describe_plan(self.encounter_plan(intel[0]), self.enemy_name)}", 5, YELLOW)
        elif intel:
            self.notify(f"Intel gathered on {len(intel)} sites. Check Contacts or the map before engaging.", 4, YELLOW)
        self.scan_expedition_relay()
        self.scan_operation_sites()
        self.scan_story_sites()
        self.scan_ashfall_sites()
        self.scan_finale_sites()
        self.store_current_system_state()

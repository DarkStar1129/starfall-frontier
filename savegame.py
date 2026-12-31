"""SaveGameMixin: snapshots, validated save/load staging, autosaves and new games."""
from __future__ import annotations

import json
import math
import os
import random
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pygame

from abilities import empty_waits, validate_waits
from achievements import empty_statistics, validate_statistics
from first_flight import empty_first_flight, validate_first_flight
from boss_gear import empty_trophies, validate_trophies
from campaign_mode import IRONMAN_SLOT, campaign_label, default_campaign, upgrade_campaign, validate_campaign
from combat import DESTRUCTION_SECONDS, RECOVERY_SECONDS
from contract_board import empty_board, validate_board, validate_mission_records
from expedition import (
    STORY_FIELDS, add_expedition_sites, empty_expedition, validate_expedition, validate_story_fields)
from exploration import (
    DISCOVERY_FIELDS, add_discovery_sites, empty_exploration, validate_discovery_fields,
    validate_exploration)
from fitting import fitting_errors, validate_fitting_shape, validate_presets
from game_data import (
    CYAN, DIM, ENEMY_STATS, GREEN, MODULES, RARITY_COLORS, RED, RESEARCH_NODES, SHIP_HULLS, Vec2,
    WEAPONS, WHITE, WORLD_H, WORLD_W, YELLOW)
from industry import RESOURCE_FIELDS, add_resource_sites, validate_resource_fields, validate_resource_systems
from living_sector import empty_activity, validate_activity
from logistics import empty_hangars, validate_hangars
from maneuvers import validate_maneuver
from market import empty_market_stock, validate_market_stock
from objects import Loot, Mine, Projectile
from persistence import SLOTS, encode, list_slots, object_data, read_json, restore_object, write_slot
from platform_support import BASE_DIR
from reputation import empty_reputation, migrate_reputation, validate_reputation
from route_planner import empty_route, validate_route
from territory import initial_territory, validate_territory
from wingmen import empty_wingmen, validate_wingmen
from offensives import empty_offensives, validate_offensives
from combat_log import empty_combat_stats, validate_combat_stats
from captains_log import older_log, validate_log
from challenges import empty_challenge, new_challenge, validate_challenge
from sector_news import empty_news, validate_news
from elites import ELITE_TRAITS
from hazards import SYSTEM_HAZARDS
from faction_stories import empty_stories, validate_stories
from outpost import validate_outpost
from paint import empty_paint, validate_paint
from ashfall import empty_ashfall, validate_ashfall
from finale import empty_finale, older_finale, validate_finale
from boarding import empty_boarding, validate_boarding
from simulator import older_fought, validate_fought
from smuggling import empty_smuggling, validate_smuggling
from traffic import empty_traffic, validate_traffic
from pilot_skills import empty_pilot, validate_pilot
from weapon_upgrades import validate_upgrades
from long_echo import empty_operation, validate_operation
from scan_intel import INTEL_FIELD, validate_intel_field
from ships import Enemy, Player
from varied_sites import SITE_FIELDS, add_varied_sites, validate_site_fields, validate_site_systems
from version import SAVE_VERSION, VERSION
from mystery_signals import empty_mystery, validate_mystery
from passengers import empty_passengers, validate_passengers
from freighters import empty_freighters, validate_freighters
from warlords import empty_rematches, valid_marks, validate_rematches
from world import Mission, POI, SectorSystem


class SaveGameMixin:
    # ------------------------------------------------------------------
    # Save/load
    # ------------------------------------------------------------------

    def snapshot_system(self):
        return {
            "pois": [object_data(p) for p in self.pois],
            "player_entry": list(self.player.pos),
            "enemies": [object_data(e, exclude=("guarded", "goal")) for e in self.enemies if e.alive],
            "loot": [object_data(item) for item in self.loot if not item.picked],
            "mines": [object_data(m) for m in self.mines if m.life > 0],
            "projectiles": [object_data(p, exclude=("passed")) for p in self.projectiles if p.life > 0],
        }

    def decode_system(self, data, complete=True, resources_required=True, stories_required=True, sites_required=True, elites_required=True, combat_log_required=True, ranks_required=True):
        if not isinstance(data, dict) or not isinstance(data.get("pois"), list):
            raise ValueError("Invalid system snapshot.")
        result = {"pois": []}
        for record in data["pois"]:
            if not isinstance(record, dict):
                raise ValueError("Invalid point of interest.")
            poi = POI.from_dict(record)
            if complete:
                poi = restore_object(poi, record, exclude=DISCOVERY_FIELDS + RESOURCE_FIELDS + STORY_FIELDS + SITE_FIELDS + (INTEL_FIELD,))
            validate_discovery_fields(poi, record)
            validate_resource_fields(poi, record, required=resources_required)
            validate_story_fields(poi, record, required=stories_required)
            validate_site_fields(poi, record, required=sites_required)
            validate_intel_field(poi, record)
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
                    if not elites_required:
                        record = {"elite": "", **record}   # Saves before format 28 have no elites.
                    if not ranks_required:
                        record = {"rank": 0, "phase": 1, **record}   # Saves before format 45 have no rematches.
                elif category == "loot":
                    template = Loot("scrap", 1, Vec2())
                elif category == "mines":
                    template = Mine(Vec2())
                else:
                    template = Projectile(Vec2(), Vec2(), 1.0, "player", WHITE, 1.0, 4, "pulse_laser")
                    # Saves before format 31 have no Overpenetrator, and before 35 no combat log.
                    record = {"passes": 0, **({} if combat_log_required else {"source": "", "landed": False}), **record}
                item = restore_object(template, record, exclude=("guarded", "goal", "passed"))
                if category in ("enemies", "projectiles") and item.weapon_id not in WEAPONS:
                    raise ValueError("Unknown weapon in encounter.")
                if category == "loot" and (item.amount < 0 or item.rarity not in RARITY_COLORS):
                    raise ValueError("Invalid loot data.")
                if category == "enemies" and item.elite and (item.elite not in ELITE_TRAITS or item.boss):
                    raise ValueError("Invalid elite hostile.")
                if category == "enemies" and not valid_marks(item):
                    raise ValueError("Invalid rematch warlord.")
                if category == "enemies" and (item.hull_max <= 0 or item.radius <= 0):
                    raise ValueError("Invalid enemy statistics.")
                if category == "projectiles" and item.source and item.source not in ENEMY_STATS:
                    raise ValueError("Unknown hostile behind a projectile.")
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
        self.save_rows = self.apply_slot_names(list_slots(self.data_dir, legacy))

    def snapshot(self, reason="Manual save"):
        self.store_current_system_state()
        return {
            "version": SAVE_VERSION, "game_version": VERSION, "saved_at": datetime.now(timezone.utc).isoformat(),
            "reason": reason, "session_id": self.session_id, "play_seconds": self.play_seconds,
            "current_system": self.current_system, "systems": [object_data(s) for s in self.systems],
            "system_states": self.system_states, "missions": [object_data(m) for m in self.missions],
            "player": object_data(self.player, exclude=("stats", "skills", "effects")),
            "rng_state": encode(random.getstate()), "waypoint": self.waypoint,
            "tracked_mission": self.tracked_mission, "docked": self.docked,
            "target_ref": self.target_record(),
            "exploration": self.exploration,
            "reputation": self.reputation,
            "loadout_presets": self.loadout_presets,
            "expedition": self.expedition,
            "operation": self.operation,
            "hangars": self.hangars,
            "maneuver": self.maneuver_record(),
            "travel_route": self.travel_route,
            "contract_board": self.contract_board,
            "sector_activity": self.sector_activity,
            "market_stock": self.market_stock_state,
            "territory": self.territory,
            "wingmen": self.wingmen,
            "offensives": self.offensives,
            "news": self.news,
            "outpost": self.outpost,
            "traffic": self.traffic_record(),
            "smuggling": self.smuggling,
            "boarding": self.boarding_record(),
            "ashfall": self.ashfall,
            "finale": self.finale,
            "paint": self.paint,
            "log": self.log,
            "fought": self.fought,
            "ability_wait": self.ability_wait,
            "rematches": self.rematches,
            "freighters": self.freighters,
            "passengers": self.passengers,
            "mystery": self.mystery,
            "faction_stories": self.faction_stories,
            "pilot": self.pilot,
            "trophies": self.trophies,
            "campaign": self.campaign,
            "statistics": self.statistics,
            "combat_stats": self.combat_stats,
            "challenge": self.challenge,
            "first_flight": self.first_flight,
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
        if self.ironman() and slot != IRONMAN_SLOT:
            self.notify("Ironman campaigns save only to their own slot, automatically.", 4, YELLOW)
            return False
        if not self.ironman() and slot == IRONMAN_SLOT:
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
        # Checkpoints mark progress (docking, discoveries, purchases): a good moment to check achievements.
        self.check_achievements()
        if self.session_active and self.ironman():
            self.autosave_elapsed = 0.0
            return self.save_game(IRONMAN_SLOT, f"Ironman: {reason}", quiet=True)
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
        for system in systems:
            system.hazard = SYSTEM_HAZARDS.get(system.system_id, system.hazard)     # Changed in v3.51.
        ids = {s.system_id for s in systems}
        if len(ids) != len(systems) or any(not s.system_id or not 1 <= s.difficulty <= 10 for s in systems):
            raise ValueError("Invalid star-system identifiers.")
        current = data.get("current_system", 0)
        if type(current) is not int or not 0 <= current < len(systems):
            raise ValueError("Invalid current system.")
        player = restore_object(Player(), data.get("player"), required=complete, exclude=("stats", "recovery_timer", "skills", "effects") + (() if version >= 6 else ("extra_utilities", "rigs")) + (() if version >= 31 else ("weapon_upgrades",)))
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
        player.weapon_upgrades = validate_upgrades(player.weapon_upgrades, player.owned_weapons)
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
        decoded = {sid: self.decode_system(state, complete=complete, resources_required=version >= 7, stories_required=version >= 8, sites_required=version >= 13, elites_required=version >= 28, combat_log_required=version >= 35, ranks_required=version >= 45) for sid, state in raw_states.items()}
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
        operation = validate_operation(data.get("operation", empty_operation() if version < 30 else None), decoded, player, expedition)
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
        states = {sid: {**{k: [object_data(obj, exclude=("guarded", "goal")) for obj in value] for k, value in state.items() if k != "player_entry"},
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
        log = validate_log(data.get("log", older_log(systems, current, play_seconds, len(decoded)) if version < 42 else None), systems, play_seconds)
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
        raw_board = data.get("contract_board", empty_board() if version < 15 else None)
        if version < 18 and isinstance(raw_board, dict) and "terms" not in raw_board:
            raw_board = {**raw_board, "terms": {}}
        contract_board = validate_board(raw_board, missions, systems)
        sector_activity = validate_activity(data.get("sector_activity", empty_activity() if version < 16 else None), systems)
        campaign = data.get("campaign", default_campaign() if version < 20 else None)
        campaign = validate_campaign(upgrade_campaign(campaign) if version < 23 else campaign)
        raw_statistics = data.get("statistics", empty_statistics() if version < 21 else None)
        if version < 28 and isinstance(raw_statistics, dict):
            raw_statistics = {"elites": 0, **raw_statistics}      # Elites arrived with format 28.
        if version < 37 and isinstance(raw_statistics, dict):
            raw_statistics = {"rescues": 0, "robberies": 0, **raw_statistics}
        if version < 39 and isinstance(raw_statistics, dict):
            raw_statistics = {"boarded": 0, **raw_statistics}
        if version < 38 and isinstance(raw_statistics, dict):
            raw_statistics = {"smuggled": 0, **raw_statistics}
        statistics = validate_statistics(raw_statistics)
        combat_stats = validate_combat_stats(data.get("combat_stats", empty_combat_stats() if version < 35 else None), systems)
        challenge = validate_challenge(data.get("challenge", empty_challenge() if version < 36 else None))
        if challenge["state"] == "running" and "faithful" in challenge["rules"] and player.ship_id != "rustwing":
            raise ValueError("The ship breaks a challenge rule.")
        first_flight = validate_first_flight(data.get("first_flight", empty_first_flight() if version < 22 else None))
        raw_trophies = data.get("trophies", empty_trophies() if version < 19 else None)
        if version < 40 and isinstance(raw_trophies, dict):
            raw_trophies = {"stoker": 0, **raw_trophies}
        trophies = validate_trophies(raw_trophies, player)
        fought = validate_fought(data.get("fought", older_fought(combat_stats, trophies, decoded) if version < 43 else None))
        ability_wait = validate_waits(data.get("ability_wait", empty_waits() if version < 44 else None))
        rematches = validate_rematches(data.get("rematches", empty_rematches() if version < 45 else None), trophies, decoded, systems, current, sector_activity["jumps"], player)
        freighters = validate_freighters(data.get("freighters", empty_freighters() if version < 46 else None), systems, player, sector_activity["jumps"])
        passengers = validate_passengers(data.get("passengers", empty_passengers() if version < 47 else None), systems, sector_activity["jumps"])
        mystery = validate_mystery(data.get("mystery", {**empty_mystery(), "next": sector_activity["jumps"] + 2} if version < 48 else None))
        paint = validate_paint(data.get("paint", empty_paint() if version < 41 else None))
        ashfall = validate_ashfall(data.get("ashfall", empty_ashfall() if version < 40 else None), decoded, systems, player)
        finale = validate_finale(data.get("finale", older_finale(raw_trophies) if version < 49 else None), decoded, systems, current, player)
        territory = validate_territory(data.get("territory", initial_territory(systems) if version < 24 else None), systems)
        wingmen = validate_wingmen(data.get("wingmen", empty_wingmen() if version < 25 else None))
        offensives = validate_offensives(data.get("offensives", empty_offensives() if version < 26 else None), systems)
        # Saves older than format 27 hold no news (and their jump counter may predate any report).
        news = empty_news() if version < 27 else validate_news(data.get("news"), systems, sector_activity["jumps"])
        stories = validate_stories(data.get("faction_stories", empty_stories() if version < 34 else None), decoded, player)
        if version >= 33 and "outpost" not in data:
            raise ValueError("Missing outpost.")
        outpost = validate_outpost(data.get("outpost") if version >= 33 else None, systems)
        if target_ref and target_ref["kind"] == "outpost" and (not outpost or outpost["system"] != systems[current].system_id):
            raise ValueError("Selected outpost is not in this system.")
        # Systems in older saves have no traffic yet: load_game fills the current one.
        traffic, traffic_ships = validate_traffic(data.get("traffic"), sector_activity["jumps"]) if version >= 37 else (empty_traffic(), None)
        if target_ref and target_ref["kind"] == "traffic" and not 0 <= target_ref["index"] < len(traffic_ships or []):
            raise ValueError("Selected ship no longer exists in this save.")
        smuggling = validate_smuggling(data.get("smuggling", empty_smuggling() if version < 38 else None), systems, sector_activity["jumps"], traffic_ships or [])
        boarding, hulks = validate_boarding(data.get("boarding", {**empty_boarding(), "hulks": []} if version < 39 else None))
        pilot = validate_pilot(data.get("pilot", empty_pilot() if version < 29 else None))
        market_stock = validate_market_stock(data.get("market_stock", empty_market_stock() if version < 17 else None), systems, sector_activity["jumps"])
        session = data.get("session_id", str(uuid.uuid4()))
        if not isinstance(session, str):
            raise ValueError("Invalid session identifier.")
        return dict(systems=systems, current_system=current, player=player, missions=missions,
                    system_states=states, entities=decoded[systems[current].system_id],
                    rng_state=rng_state, waypoint=waypoint, play_seconds=play_seconds,
                    tracked_mission=tracked, docked=docked, session_id=session, target_ref=target_ref, exploration=exploration, loadout_presets=loadout_presets, expedition=expedition, operation=operation, hangars=hangars, maneuver=maneuver, reputation=reputation, travel_route=travel_route, contract_board=contract_board, sector_activity=sector_activity, market_stock_state=market_stock, territory=territory, wingmen=wingmen, offensives=offensives, news=news, outpost=outpost, traffic=traffic, traffic_ships=traffic_ships, smuggling=smuggling, boarding=boarding, hulks=hulks, ashfall=ashfall, finale=finale, paint=paint, log=log, fought=fought, ability_wait=ability_wait, rematches=rematches, freighters=freighters, passengers=passengers, mystery=mystery, faction_stories=stories, pilot=pilot, trophies=trophies, campaign=campaign, statistics=statistics, combat_stats=combat_stats, challenge=challenge, first_flight=first_flight)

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
        self.setup_simulator()
        self.install_save(candidate)
        self.check_achievements()
        self.notify("Backup recovered. Save to a manual slot to keep this recovery." if recovered else "Game loaded.", 5, GREEN)
        self.refresh_saves()
        return True

    def install_save(self, candidate):
        """Replace the campaign with one that prepare_load has checked."""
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
        self.link_pilot()
        self.reset_hazards()
        self.reset_fight()
        self.results_due = None
        self.fx.clear()
        self.reset_wingmen_flight()
        self.station_pos = Vec2(WORLD_W/2, WORLD_H/2) if self.systems[self.current_system].has_station else Vec2(-99999, -99999)
        if self.traffic_ships is None:
            self.traffic_ships = []
            self.start_traffic()
        else:
            self.reset_traffic_flight()
        random.setstate(rng_state)
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_operation_ui()
        self.reset_story_ui()
        self.reset_ashfall_ui()
        self.reset_finale_ui()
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
        self.distance_carry = 0.0
        self.state = "station" if self.docked else "flight"
        self.pending_confirmation = None
        self.suppress_fire = True

    def continue_game(self):
        self.refresh_saves()
        candidates = sorted((row for row in self.save_rows if row["exists"] or row["backup"]), key=lambda row: row["mtime"], reverse=True)
        for row in candidates:
            if self.load_game(row["path"]):
                return True
        self.notify("No usable save found. Choose New Game to begin.", 5, DIM)
        return False

    def new_game(self, campaign=None, first_flight=False, challenge_rules=()):
        self.challenge = new_challenge(challenge_rules)
        self.results_due = None
        self.campaign = validate_campaign(campaign or default_campaign())
        self.first_flight = empty_first_flight(first_flight)
        self.first_flight_scanned = False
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
        self.territory = initial_territory(self.systems)
        self.wingmen = empty_wingmen()
        self.offensives = empty_offensives()
        self.news = empty_news()
        self.outpost = None
        self.traffic = empty_traffic()
        self.smuggling = empty_smuggling()
        self.reset_boarding()
        self.ashfall = empty_ashfall()
        self.finale = empty_finale()
        self.paint = empty_paint()
        self.fought = []
        self.setup_simulator()
        self.setup_abilities()
        self.setup_warlords()
        self.setup_freighters()
        self.setup_passengers()
        self.setup_mystery()
        self.faction_stories = empty_stories()
        self.pilot = empty_pilot()
        self.player.skills = self.pilot['skills']
        self.wave_lull = 0.0
        self.reset_wingmen_flight()
        self.exploration = empty_exploration()
        self.expedition = empty_expedition(self.systems)
        self.operation = empty_operation()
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
        self.sector_activity = empty_activity()
        self.market_stock_state = empty_market_stock()
        self.trophies = empty_trophies()
        self.statistics = empty_statistics()
        self.setup_combat_log()
        self.distance_carry = 0.0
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
        self.reset_operation_ui()
        self.reset_story_ui()
        self.reset_ashfall_ui()
        self.reset_finale_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.generate_campaign_start()
        self.begin_log()
        self.start_traffic()
        keys = {action: pygame.key.name(self.settings["bindings"][action]).upper() for action in
                ("Move up", "Move left", "Move down", "Move right", "Sector map", "Interact")}
        if self.ironman():
            self.autosave("campaign start")
        self.notify(f"Welcome, pilot ({campaign_label(self.campaign)}{self.challenge_label()}). {keys['Move up']}{keys['Move left']}{keys['Move down']}{keys['Move right']} / arrows fly. "
                    f"[{keys['Sector map']}] Travel to other systems, or [{keys['Interact']}] to dock here.", 6, CYAN)

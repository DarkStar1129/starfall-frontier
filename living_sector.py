"""LivingSectorMixin: patrols regroup, new sites appear and unrest grows in systems left alone.

The sector keeps a jump counter. Each system the player has visited records the jump
on which they last left it and a pressure value (0-9). Pressure rises while the
system is left alone and falls as the player destroys hostiles and clears sites
there. Its level (pressure // 3) is shown on the sector map:

    0 Calm, 1 Restless, 2 Contested, 3 Overrun

On a return visit the system's patrols regroup towards a cap that grows with
unrest, and after a longer absence a new site may appear. Where patrols appear,
how many and which event happens are rolled from a generator seeded by the system
and the jump count, so the same campaign plays out the same way.
"""
from __future__ import annotations

import copy
import random

from game_data import CYAN, GREEN, ORANGE, RED, Vec2, WORLD_H, WORLD_W, YELLOW

MAX_PRESSURE = 9
MAX_COUNTER = 10**9
MAX_EVENT_SITES = 2
# Overrun systems can be taken over by their faction's boss (a repeatable boss fight).
WARLORD_LEVEL = 3
UNREST_LEVELS = ("Calm", "Restless", "Contested", "Overrun")
UNREST_COLORS = (GREEN, YELLOW, ORANGE, RED)
# Jumps elsewhere before anything changes: a quick out-and-back trip (elapsed 1) leaves a system
# as it was, patrols start regrouping after a longer trip and pressure builds after that.
GRACE_JUMPS = 2
# Faction staging sites that appear in contested systems.
STAGING_SITES = {"Raiders": "Pirate Ambush Zone", "Drones": "Drone Mining Complex", "Cult": "Cult Signal Shrine",
                 "Sentinels": "Ancient Defense Grid", "Mixed": "Pirate Ambush Zone", "Ashen": "Pirate Ambush Zone"}
EVENT_TEXT = {
    "salvage": ("Abandoned Wreck", "A fresh wreck is drifting near {where}. Salvage it before scavengers do.", CYAN),
    "distress": ("Distress Signal", "A new distress call is broadcasting near {where}.", YELLOW),
    "cache": ("Smuggler Cache", "Smugglers left a cache near {where}.", CYAN),
    "staging": (None, "Hostiles have set up a staging point near {where}. Clear it to calm the system.", RED),
    "warlord": ("Boss Site", "A warlord has taken over {where}. Scan it before you go in.", RED),
}


def empty_activity():
    return {"jumps": 0, "systems": {}}


def unrest_level(pressure):
    return max(0, min(len(UNREST_LEVELS) - 1, int(pressure) // 3))


def pressure_growth(system, elapsed):
    """Pressure gained by a system left alone for `elapsed` jumps. Station systems grow at half rate."""
    away = max(0, elapsed - GRACE_JUMPS)
    return away // 2 if system.has_station else away


def patrol_cap(system, level):
    return 2 + system.difficulty + level


def validate_activity(raw, systems):
    if not isinstance(raw, dict) or set(raw) != {"jumps", "systems"}:
        raise ValueError("Missing or invalid sector activity.")
    jumps, records = raw["jumps"], raw["systems"]
    if type(jumps) is not int or not 0 <= jumps <= MAX_COUNTER or not isinstance(records, dict):
        raise ValueError("Invalid sector activity counters.")
    ids = {s.system_id for s in systems}
    for sid, record in records.items():
        if sid not in ids or not isinstance(record, dict) or set(record) != {"left", "pressure", "events"}:
            raise ValueError("Invalid sector activity record.")
        if type(record["left"]) is not int or not 0 <= record["left"] <= jumps:
            raise ValueError("Invalid sector activity departure.")
        if type(record["pressure"]) is not int or not 0 <= record["pressure"] <= MAX_PRESSURE:
            raise ValueError("Invalid sector unrest.")
        events = record["events"]
        if not isinstance(events, list) or len(events) > MAX_EVENT_SITES or any(type(n) is not str or not n for n in events):
            raise ValueError("Invalid sector event sites.")
    return copy.deepcopy(raw)


class LivingSectorMixin:
    def activity_record(self, system_id):
        return self.sector_activity["systems"].setdefault(
            system_id, {"left": self.sector_activity["jumps"], "pressure": 0, "events": []})

    def system_pressure(self, index):
        """Current pressure, including growth since the player last left the system."""
        system = self.systems[index]
        record = self.sector_activity["systems"].get(system.system_id)
        if record is None:
            return 0
        if index == self.current_system:
            return record["pressure"]
        elapsed = self.sector_activity["jumps"] - record["left"]
        return min(MAX_PRESSURE, record["pressure"] + pressure_growth(system, elapsed))

    def system_unrest(self, index):
        """(level, label, color) for a system; uncharted or unvisited systems are Calm."""
        level = unrest_level(self.system_pressure(index))
        return level, UNREST_LEVELS[level], UNREST_COLORS[level]

    def note_sector_departure(self):
        """Called as the player leaves the current system: start its absence clock and advance time."""
        record = self.activity_record(self.systems[self.current_system].system_id)
        before = {i: self.system_unrest(i)[0] for i in range(len(self.systems)) if i != self.current_system}
        activity = self.sector_activity
        activity["jumps"] = min(MAX_COUNTER, activity["jumps"] + 1)
        record["left"] = activity["jumps"]
        self.erode_territory()
        rising = [self.systems[i] for i, level in before.items() if self.system_unrest(i)[0] > level and self.system_unrest(i)[0] >= 2]
        for system in rising[:2]:
            label = UNREST_LEVELS[unrest_level(self.system_pressure(self.systems.index(system)))]
            self.notify(f"Hostile activity rising in {system.name}: {label}.", 4, ORANGE)
            self.post_news("unrest", f"Hostile activity is rising in {system.name}: it is now {label}.")

    def revive_system(self, index):
        """Apply what happened while the player was away. Call after the system's contents are restored."""
        system = self.systems[index]
        record = self.activity_record(system.system_id)
        jumps = self.sector_activity["jumps"]
        elapsed = jumps - record["left"]
        record["pressure"] = min(MAX_PRESSURE, record["pressure"] + pressure_growth(system, elapsed))
        record["left"] = jumps
        names = {p.name for p in self.pois}
        record["events"] = [n for n in record["events"] if n in names and not self.poi_named(n).resolved]
        if elapsed < GRACE_JUMPS:
            return
        rng = random.Random(f"living:{system.seed}:{jumps}")
        level = unrest_level(record["pressure"])
        regrouped = self.regroup_patrols(system, level, elapsed, rng)
        if regrouped:
            self.notify(f"Patrols have regrouped in {system.name}: {regrouped} hostile ship(s) on scanners.", 4, ORANGE if level < 2 else RED)
        if level:
            self.notify(f"{system.name} unrest: {UNREST_LEVELS[level]}. Destroy hostiles and clear sites to calm it.", 4.5, UNREST_COLORS[level])
        if elapsed >= GRACE_JUMPS + 1 and len(record["events"]) < MAX_EVENT_SITES and rng.random() < 0.45 + 0.12 * level:
            self.spawn_sector_event(system, record, level, rng)

    def poi_named(self, name):
        return next(p for p in self.pois if p.name == name)

    def living_spawn_point(self, rng, min_station=800, min_player=700, margin=420):
        anchor = self.station_pos if self.systems[self.current_system].has_station else Vec2(WORLD_W / 2, WORLD_H / 2)
        for _ in range(200):
            p = Vec2(rng.randint(margin, WORLD_W - margin), rng.randint(margin, WORLD_H - margin))
            if p.distance_to(anchor) >= min_station and p.distance_to(self.player.pos) >= min_player:
                return p
        return Vec2(rng.randint(margin, WORLD_W - margin), rng.randint(margin, WORLD_H - margin))

    def regroup_patrols(self, system, level, elapsed, rng):
        room = patrol_cap(system, level) - len(self.enemies)
        count = max(0, min(room, 1 + elapsed // 2 + level))
        threat = max(1, system.difficulty - 1) + (1 if level >= 2 else 0)
        spawned = 0
        while spawned < count:
            leader = self.living_spawn_point(rng)
            for _ in range(min(count - spawned, rng.choice((1, 2, 2, 3)))):
                offset = Vec2(rng.randint(-120, 120), rng.randint(-120, 120))
                self.spawn_enemy(self.vary_patrol(self.enemy_for_system(system, rng), leader + offset), leader + offset, threat)
                spawned += 1
        return spawned

    def spawn_sector_event(self, system, record, level, rng):
        from world import POI
        options = ["salvage", "distress", "cache"] + ["staging"] * (level * 2)
        boss_waiting = any(p.boss_kind and not p.resolved for p in self.pois)
        if level >= WARLORD_LEVEL and not boss_waiting:
            options += ["warlord"] * 3
        event = rng.choice(options)
        site_type, text, color = EVENT_TEXT[event]
        threat = max(1, min(5, system.difficulty + (1 if event in ("staging", "warlord") else 0)))
        if event == "staging":
            site_type = STAGING_SITES.get(system.faction, "Pirate Ambush Zone")
        pos = self.living_spawn_point(rng, min_station=900, min_player=600)
        names = {p.name for p in self.pois}
        boss = self.boss_for_system(system) if event == "warlord" else None
        poi = POI(site_type, pos, max(2, threat) if boss else threat, system.faction, boss_kind=boss)
        for _ in range(20):
            if poi.name not in names:
                break
            poi.name = poi.make_name()
        if poi.name in names:
            return None
        poi.discovered = True
        self.pois.append(poi)
        record["events"].append(poi.name)
        self.notify(text.format(where=poi.name), 5, color)
        return poi

    def ease_unrest(self, amount):
        """Lower the current system's pressure after kills or cleared sites."""
        system = self.systems[self.current_system]
        record = self.activity_record(system.system_id)
        before = unrest_level(record["pressure"])
        record["pressure"] = max(0, record["pressure"] - amount)
        after = unrest_level(record["pressure"])
        if after < before:
            self.notify(f"{system.name} unrest eased: {UNREST_LEVELS[after]}.", 3.5, UNREST_COLORS[after])

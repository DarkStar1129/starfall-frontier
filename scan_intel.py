"""Scan intel: learn what an encounter site holds before committing to it.

Each encounter site (a wreck, cache, signal, ambush beacon, shrine, ruin or
stronghold) has a fixed encounter plan, derived from the system seed and the
site's identity. A scanner pulse in range reveals that plan, so the contact
list, target panel and in-world label can show the hostiles waiting there and
whether a distress call is genuine or a cache is rigged. Interacting with the
site always plays out the same plan, scanned or not, so the intel is never
wrong and reloading a save cannot reroll it.

Only one boolean per site (`intel`) is saved. Saves written before this
feature simply load with no intel gathered.
"""
import random
from collections import Counter

from hostile_roles import vary_site

INTEL_FIELD = 'intel'

EVENT_TEXT = {
    'lure': 'pirate lure',
    'rescue': 'genuine distress call, survivors aboard',
    'trap': 'rigged: raiders warp in',
    'unguarded': 'unguarded',
}


def is_encounter_site(poi):
    """Sites resolved by the generic encounter in Game.activate_poi."""
    return not (poi.resource_id or poi.discovery_id or poi.story_id or poi.survey_site)


def site_rng(system, poi):
    pos = poi.pos
    return random.Random(f'intel:{system.seed}:{poi.type}:{poi.name}:{round(pos.x)}:{round(pos.y)}:'
                         f'{poi.threat}:{poi.boss_kind or ""}')


def plan_encounter(poi, system, enemy_for_system):
    """The hostiles and outcome waiting at an encounter site (same every time)."""
    rng = site_rng(system, poi)
    threat = max(1, poi.threat)
    kind = poi.type
    event = ''
    if poi.boss_kind:
        hostiles = [poi.boss_kind] + [enemy_for_system(system, rng) for _ in range(threat)]
    elif kind == 'Smuggler Cache':
        trapped = rng.random() < 0.5
        event = 'trap' if trapped else 'unguarded'
        hostiles = [rng.choice(['raider_scout', 'raider_gunship']) for _ in range(1 + threat)] if trapped else []
    elif kind == 'Asteroid Field':
        hostiles = [rng.choice(['mining_drone', 'cutter_drone']) for _ in range(3 + threat)]
    elif kind == 'Drone Mining Complex':
        hostiles = ['mining_drone'] * (2 + threat) + ['cutter_drone'] * max(1, threat // 2) + ['drone_controller']
    elif kind in ('Cult Signal Shrine', 'Nebula Anomaly'):
        hostiles = ['cult_interceptor'] * (1 + threat) + ['cult_beamship'] * max(1, threat // 2)
        hostiles += ['cult_minelayer'] if threat >= 3 else []
    elif kind in ('Ancient Ruin', 'Ancient Defense Grid'):
        hostiles = ['sentinel_probe'] * (1 + threat) + (['sentinel_guardian'] if threat >= 3 else [])
    elif kind == 'Pirate Ambush Zone' or kind == 'Distress Signal':
        lure = kind == 'Pirate Ambush Zone' or rng.random() < 0.58
        if kind == 'Distress Signal':
            event = 'lure' if lure else 'rescue'
        hostiles = []
        if lure:
            hostiles = ['raider_scout'] * (2 + threat) + ['raider_gunship'] * max(1, threat // 2)
            hostiles += ['missile_boat'] if threat >= 3 else []
    else:
        hostiles = [enemy_for_system(system, rng) for _ in range(1 + threat)]
    hostiles = vary_site(hostiles, threat, f'{system.seed}:{poi.name}:{round(poi.pos.x)}:{round(poi.pos.y)}')
    return {'hostiles': hostiles, 'event': event}


def describe_plan(plan, enemy_name, brief=False):
    """'pirate lure | 7 hostiles (5 Raider Scout, ...)'; brief drops the breakdown and the hint."""
    counts = Counter(plan['hostiles'])
    total = sum(counts.values())
    text = f"{total} hostile{'s' if total != 1 else ''}" if total else 'no hostiles'
    if total and not brief:
        text += ' (' + ', '.join(f'{n} {enemy_name(k)}' for k, n in counts.items()) + ')'
    if plan['event']:
        text = EVENT_TEXT[plan['event']] + (', ' if brief else ' | ') + text
    return text


def validate_intel_field(poi, record):
    value = record.get(INTEL_FIELD, False)
    if type(value) is not bool:
        raise ValueError('Invalid scan intel flag.')
    if value and (not poi.discovered or not is_encounter_site(poi)):
        raise ValueError('Scan intel recorded for a site that cannot hold it.')
    poi.intel = value


class ScanIntelMixin:
    def encounter_plan(self, poi):
        return plan_encounter(poi, self.systems[self.current_system], self.enemy_for_system)

    def contract_wants_site(self, poi):
        system_id = self.systems[self.current_system].system_id
        return any(m.active and not m.completed and not m.claimed and m.mission_type == 'site'
                   and m.target == poi.type and m.system_id == system_id for m in self.missions)

    def encounter_status(self, poi, brief=False):
        """Status for an encounter site: threat, intel (if scanned), contract and reward.

        The brief form fits under the site in flight: no hostile breakdown, no reward hint."""
        if poi.resolved:
            return 'Cleared' if brief else 'Cleared | ' + poi.reward_hint
        parts = [f'Threat {poi.threat}']
        parts.append('Intel: ' + describe_plan(self.encounter_plan(poi), self.enemy_name, brief) if poi.intel else 'Scan for intel')
        if self.contract_wants_site(poi) and 'contract' not in poi.reward_hint:
            parts.append('contract target')
        if not brief:
            parts.append(poi.reward_hint)
        return ' | '.join(parts)

    def gather_intel(self, scan_range):
        """Reveal the plan of every discovered, unresolved encounter site in range. Returns the newly read sites."""
        fresh = []
        for poi in self.pois:
            if (poi.discovered and not poi.resolved and not poi.intel and is_encounter_site(poi)
                    and poi.pos.distance_to(self.player.pos) <= scan_range):
                poi.intel = True
                fresh.append(poi)
        return fresh

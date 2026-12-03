"""Keep accepted mission-board contracts completable.

Enemies never respawn and every site resolves once, so a contract could name a
site type its system never generates, or a hostile type the player already
cleared out. Whenever a contract is active, this module makes sure its target
exists in the named system: one unresolved site of the requested type, or
enough living hostiles of the requested kind to cover the remaining kills.

Placement uses a private RNG so the game's shared random stream is untouched.
"""
import random

import pygame

from persistence import object_data

WORLD = 5600
CONTRACT_MARGIN = 450
CONTRACT_MIN_HOME_DISTANCE = 900
CONTRACT_SITE_SPACING = 250
PATROL_SPREAD = 220


def contract_open(mission):
    return mission.active and not mission.completed and not mission.claimed


def contract_site_available(mission, pois):
    return any(p.type == mission.target and not p.resolved and not p.resource_id and not p.discovery_id
               and not p.story_id and not p.survey_site for p in pois)


def contract_kill_shortfall(mission, enemies):
    alive = sum(1 for e in enemies if e.alive and e.kind == mission.target)
    return max(0, mission.required - mission.progress - alive)


class ContractMixin:
    def contract_point(self, rng, pois):
        """A position away from the station/beacon and from existing sites."""
        home = pygame.Vector2(WORLD / 2, WORLD / 2)
        point = home
        for _ in range(200):
            point = pygame.Vector2(rng.randint(CONTRACT_MARGIN, WORLD - CONTRACT_MARGIN),
                                   rng.randint(CONTRACT_MARGIN, WORLD - CONTRACT_MARGIN))
            if (point.distance_to(home) >= CONTRACT_MIN_HOME_DISTANCE
                    and all(point.distance_to(p.pos) > CONTRACT_SITE_SPACING for p in pois)):
                break
        return point

    def supply_contract(self, mission, system, pois, enemies):
        """Add whatever the open contract still needs. Returns True if anything was added."""
        if not contract_open(mission) or mission.system_id != system.system_id:
            return False
        rng = random.Random(f'{mission.mission_id}:{system.seed}:{mission.progress}:{len(pois)}:{len(enemies)}')
        if mission.mission_type == 'site':
            if contract_site_available(mission, pois):
                return False
            code = f"{rng.choice('ABCDEFGHJKMNPRSTVX')}-{rng.randint(10, 99)}"
            site = self.resource_factory(mission.target, self.contract_point(rng, pois), max(1, system.difficulty),
                                         system.faction, hidden=False, name=f'{mission.target} {code}')
            site.discovered = True
            site.reward_hint = 'mission-board contract site'
            pois.append(site)
            return True
        if mission.mission_type == 'kill':
            missing = contract_kill_shortfall(mission, enemies)
            if not missing:
                return False
            center = self.contract_point(rng, pois)
            threat = max(1, system.difficulty - 1)
            for _ in range(missing):
                offset = pygame.Vector2(rng.uniform(-PATROL_SPREAD, PATROL_SPREAD), rng.uniform(-PATROL_SPREAD, PATROL_SPREAD))
                enemies.append(self.enemy_factory(mission.target, center + offset, threat))
            return True
        return False

    def ensure_contract_targets(self, mission):
        """Supply one contract wherever its system currently lives: live, stored, or not yet generated."""
        system = next((s for s in self.systems if s.system_id == mission.system_id), None)
        if system is None or not contract_open(mission):
            return False
        if system.system_id == self.systems[self.current_system].system_id:
            return self.supply_contract(mission, system, self.pois, self.enemies)
        state = self.system_states.get(system.system_id)
        if not state or 'pois' not in state:
            return False  # generate_system_contents supplies it on the first visit.
        decoded = self.decode_system(state)
        if not self.supply_contract(mission, system, decoded['pois'], decoded['enemies']):
            return False
        state['pois'] = [object_data(p) for p in decoded['pois']]
        state['enemies'] = [object_data(e) for e in decoded['enemies'] if e.alive]
        return True

    def supply_system_contracts(self, system, pois, enemies):
        changed = False
        for mission in self.missions:
            changed |= self.supply_contract(mission, system, pois, enemies)
        return changed

    def ensure_all_contract_targets(self):
        changed = False
        for mission in self.missions:
            changed |= self.ensure_contract_targets(mission)
        return changed

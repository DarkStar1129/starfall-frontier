"""Boss trophies: signature equipment earned by defeating each major boss.

The first defeat of a boss kind adds its Mk I module to your owned equipment;
the second adds Mk II. They cost nothing to fit and appear in the equipment bay
once earned. ``trophies`` (saved) counts defeats per boss kind, and owned trophy
modules must match it, the same way fabricated exploration gear is checked.

Bosses can be fought again: an Overrun system (see living_sector.py) can be
taken over by its faction's warlord, which appears as a new boss site. Rematches,
with new moves and a Mk III trophy, are in warlords.py.
"""
from __future__ import annotations

import copy

MAX_DEFEATS = 10**6

# boss kind -> (category, Mk I key, Mk II key)
TROPHIES = {
    'grim_voss': ('utility', 'reaver_fire_control', 'reaver_fire_control_mk2'),
    'excavator_prime': ('engine', 'excavator_core', 'excavator_core_mk2'),
    'hollow_prophet': ('shield', 'hollow_veil', 'hollow_veil_mk2'),
    'warden_axiom': ('rig', 'axiom_lattice', 'axiom_lattice_mk2'),
    'stoker': ('utility', 'gravity_anchor', 'gravity_anchor_mk2'),
}
FRONTIER_WARLORDS = tuple(TROPHIES)[:4]     # The Stoker is met only in the Ashfall, so no goal of the old frontier asks for it.

TROPHY_MODULES = {
    'reaver_fire_control': dict(name='Reaver Fire Control', power=12, cpu=22, kinetic_damage_mult=1.20,
                                missile_damage_mult=1.15, desc='Grim Voss trophy. +20% kinetic and +15% missile damage.'),
    'reaver_fire_control_mk2': dict(name='Reaver Fire Control Mk II', power=14, cpu=24, kinetic_damage_mult=1.30,
                                    missile_damage_mult=1.25, desc='Grim Voss trophy. +30% kinetic and +25% missile damage.'),
    'excavator_core': dict(name='Excavator Drive Core', power=18, cpu=10, speed_mult=1.15, energy_regen=6,
                           mining_rate_mult=1.20, salvage_rate_mult=1.20,
                           desc='Excavator Prime trophy. +15% speed, +6 energy/s, +20% mining and salvage rate.'),
    'excavator_core_mk2': dict(name='Excavator Drive Core Mk II', power=20, cpu=12, speed_mult=1.22, energy_regen=9,
                               mining_rate_mult=1.30, salvage_rate_mult=1.30,
                               desc='Excavator Prime trophy. +22% speed, +9 energy/s, +30% mining and salvage rate.'),
    'hollow_veil': dict(name='Hollow Veil', power=20, cpu=14, shield_bonus=110, shield_regen=10, energy_damage_mult=1.10,
                        desc='Hollow Prophet trophy. +110 shield, +10 shield/s, +10% energy weapon damage.'),
    'hollow_veil_mk2': dict(name='Hollow Veil Mk II', power=22, cpu=16, shield_bonus=150, shield_regen=14,
                            energy_damage_mult=1.15,
                            desc='Hollow Prophet trophy. +150 shield, +14 shield/s, +15% energy weapon damage.'),
    'axiom_lattice': dict(name='Axiom Lattice', power=30, cpu=20, hull_bonus=110, damage_mult=1.10, speed_penalty=.04,
                          desc='Warden of Axiom trophy. +110 hull, +10% weapon damage; -4% base speed.'),
    'axiom_lattice_mk2': dict(name='Axiom Lattice Mk II', power=32, cpu=22, hull_bonus=160, damage_mult=1.16,
                              speed_penalty=.04,
                              desc='Warden of Axiom trophy. +160 hull, +16% weapon damage; -4% base speed.'),
    'gravity_anchor': dict(name='Stoker\'s Ballast', power=14, cpu=16, well_proof=True, energy_cost_bonus=-.12,
                           desc='Stoker trophy. Gravity wells and tethers do not move you; -12% shot energy.'),
    'gravity_anchor_mk2': dict(name='Stoker\'s Ballast Mk II', power=16, cpu=18, well_proof=True, energy_cost_bonus=-.18,
                               energy_regen=5, desc='Stoker trophy. As Mk I, with -18% shot energy and +5 energy/s.'),
}


def install_boss_gear(modules):
    for boss, (category, mk1, mk2) in TROPHIES.items():
        for key in (mk1, mk2):
            modules[category][key] = dict(TROPHY_MODULES[key], price=0, requires_trophy=boss)


def trophy_keys():
    return {key for _, mk1, mk2 in TROPHIES.values() for key in (mk1, mk2)}


def earned_modules(trophies):
    earned = set()
    for boss, (_, mk1, mk2) in TROPHIES.items():
        count = trophies.get(boss, 0)
        if count >= 1:
            earned.add(mk1)
        if count >= 2:
            earned.add(mk2)
    return earned


def empty_trophies():
    return dict.fromkeys(TROPHIES, 0)


def validate_trophies(raw, player):
    if not isinstance(raw, dict) or set(raw) != set(TROPHIES):
        raise ValueError('Missing or invalid boss trophies.')
    if any(type(n) is not int or not 0 <= n <= MAX_DEFEATS for n in raw.values()):
        raise ValueError('Invalid boss defeat count.')
    if player.owned_modules & trophy_keys() != earned_modules(raw):
        raise ValueError('Boss trophy equipment does not match defeats.')
    return copy.deepcopy(raw)


class BossGearMixin:
    def award_boss_trophy(self, kind, rematch=False):
        """Count a boss defeat and grant the next trophy module. Returns the module key granted, if any."""
        from game_data import MODULES, YELLOW
        if kind not in TROPHIES:
            return None
        self.trophies[kind] = min(MAX_DEFEATS, self.trophies[kind] + 1)
        category, mk1, mk2 = TROPHIES[kind]
        count = self.trophies[kind]
        key = mk1 if count == 1 else mk2 if count == 2 else None
        if count == 1:
            self.rest_warlord(kind)
        if key is None and rematch:
            return None      # Rematches pay for themselves (warlords.py).
        if key is None:
            self.player.credits += 400
            self.notify('Boss defeated again: 400 credit bounty paid. Both trophies already earned.', 4, YELLOW)
            return None
        self.player.owned_modules.add(key)
        self.notify(f'Trophy earned: {MODULES[category][key]["name"]}. Fit it free in the equipment bay.', 6, YELLOW)
        return key

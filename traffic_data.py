"""The civilian ships of traffic.py: their roles, and their numbers as ordinary hostiles once they fight or flee."""
from __future__ import annotations

from reputation import FACTIONS

ROLES = {
    'trader': dict(name='Trader', hull=230, shield=60, speed=105),
    'miner': dict(name='Miner', hull=210, shield=40, speed=95),
    'patrol': dict(name='Patrol', hull=260, shield=140, speed=170),
}
KINDS = tuple(f'{role}_{faction}' for role in ROLES for faction in FACTIONS)
# The same ships once they fight or flee: ordinary hostiles.
HOSTILE_STATS = {
    'trader': {'hull': 190, 'shield': 45, 'speed': 150, 'weapon': 'kinetic_cannon', 'range': 430, 'cooldown_mult': 2.2,
               'damage_mult': .6, 'loot': 'cache', 'behavior': 'runner', 'score': 0},
    'miner': {'hull': 170, 'shield': 30, 'speed': 135, 'weapon': 'pulse_laser', 'range': 380, 'cooldown_mult': 2.4,
              'damage_mult': .6, 'loot': 'cache', 'behavior': 'runner', 'score': 0},
    'patrol': {'hull': 125, 'shield': 85, 'speed': 165, 'weapon': 'pulse_laser', 'range': 560, 'cooldown_mult': .9,
               'damage_mult': 1.0, 'loot': 'raider', 'behavior': 'kiter', 'score': 0},
}

HUNT_TAG = 'Hunter: '            # Hostiles in an ambush carry this before their name.


def install_traffic_data(enemies):
    for role, stats in HOSTILE_STATS.items():
        for faction, data in FACTIONS.items():
            kind = f'{role}_{faction}'
            enemies[kind] = {'name': f'{data["short"]} {ROLES[role]["name"]}', 'sprite': f'{kind}.png', **stats}


def civilian(kind):
    """'trader', 'miner' or 'patrol' for a civilian ship's kind, else ''."""
    return kind.split('_')[0] if kind in KINDS else ''

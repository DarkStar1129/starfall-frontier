"""Elite hostiles: rare, tougher ships with a trait, a bounty and better loot.

Outside the starting systems (difficulty 2 and up), a newly spawned hostile has an
elite_chance(difficulty) chance of being an elite, at most one alive per system. Bosses,
summoned ships and offensive waves are never elite. An elite gets ELITE_TOUGHNESS times the
hull and shields, ELITE_SCORE times the score, and one trait:

    armored       twice the hull and half as much shield again
    swift         faster, and fires more often
    deadeye       harder hitting, longer range
    regenerating  repairs its hull once it has not been hit for a few seconds
    volatile      explodes when destroyed, damaging you if you are close

Elites are marked with a gold ring and their name, show as "Elite" on the contacts list,
and are announced when they appear. Destroying one pays a bounty (credits and research data)
and drops extra loot. The trait is saved with the hostile (``Enemy.elite``); stat changes are
applied once, when the hostile appears, so saved hostiles keep their values.
"""
from __future__ import annotations

import random

from game_data import ENEMY_STATS

ELITE_TOUGHNESS = 1.5
ELITE_SCORE = 3
ELITE_LOOT_BONUS = 2
REGEN_DELAY = 3.0          # Seconds without a hit before an elite starts repairing.
REGEN_RATE = 0.03          # Share of its hull repaired per second.
BLAST_RADIUS = 200
BLAST_DAMAGE = 30
ELITE_COLOR = (255, 196, 80)

# trait: (name, description)
ELITE_TRAITS = {
    'armored': ('Armored', 'Twice the hull, half as much shield again.'),
    'swift': ('Swift', '40% faster and fires a third more often.'),
    'deadeye': ('Deadeye', '40% more damage and 20% more range.'),
    'regenerating': ('Regenerating', f'Repairs {round(REGEN_RATE * 100)}% of its hull a second after '
                                     f'{REGEN_DELAY:g} s without a hit.'),
    'volatile': ('Volatile', f'Explodes when destroyed: {BLAST_DAMAGE} damage within {BLAST_RADIUS} m.'),
}


def elite_chance(difficulty):
    """Chance that a new hostile is elite in a system of this difficulty."""
    return 0.0 if difficulty < 2 else 0.05 + 0.025 * (difficulty - 2)


def elite_bounty(difficulty):
    return {'credits': 120 + 80 * difficulty, 'research_data': 2 + difficulty // 2}


def apply_trait(enemy, trait):
    """Turn a newly made hostile into an elite with this trait."""
    enemy.elite = trait
    enemy.name = f'{ELITE_TRAITS[trait][0]} {ENEMY_STATS[enemy.kind]["name"]}'
    enemy.hull_max *= ELITE_TOUGHNESS * (2 if trait == 'armored' else 1)
    enemy.shield_max *= ELITE_TOUGHNESS * (1.5 if trait == 'armored' else 1)
    enemy.hull, enemy.shield = enemy.hull_max, enemy.shield_max
    enemy.score = int(enemy.score * ELITE_SCORE)
    if trait == 'swift':
        enemy.speed *= 1.4
        enemy.cooldown_mult *= 0.75
    elif trait == 'deadeye':
        enemy.damage_mult *= 1.4
        enemy.fire_range *= 1.2
    return enemy


class EliteMixin:
    def roll_elite(self, enemy, rng=None):
        """Called as a hostile is spawned: maybe make it elite. Returns the hostile."""
        rng = rng or random
        system = self.systems[self.current_system]
        if enemy.boss or any(e.elite and e.alive for e in self.enemies):
            return enemy
        if rng.random() >= elite_chance(system.difficulty):
            return enemy
        trait = rng.choice(sorted(ELITE_TRAITS))
        apply_trait(enemy, trait)
        self.notify(f'Elite hostile on scanners: {enemy.name}. {ELITE_TRAITS[trait][1]}', 5, ELITE_COLOR)
        return enemy

    def elites(self):
        return [e for e in self.enemies if e.alive and e.elite]

    def update_elites(self, dt):
        """Regenerating elites repair after a quiet spell (the timer is not saved)."""
        calm = self.elite_calm
        for enemy in self.elites():
            if enemy.elite != 'regenerating':
                continue
            key = id(enemy)
            if enemy.hit_flash > 0:
                calm[key] = 0.0
                continue
            calm[key] = calm.get(key, 0.0) + dt
            if calm[key] >= REGEN_DELAY:
                enemy.hull = min(enemy.hull_max, enemy.hull + enemy.hull_max * REGEN_RATE * dt)
        alive = {id(e) for e in self.enemies if e.alive}
        for key in [k for k in calm if k not in alive]:
            del calm[key]

    def elite_blast(self, enemy):
        """A volatile elite blows up as it is destroyed."""
        from game_data import RED
        from objects import FloatingText
        if enemy.elite == 'volatile':
            self.fx.explosion(enemy.pos, BLAST_RADIUS * 0.45, (255, 150, 70))
            if self.player.hull > 0 and self.player.pos.distance_to(enemy.pos) <= BLAST_RADIUS:
                actual = self.take_hostile_damage(BLAST_DAMAGE)
                self.log_hurt('blast', actual)
                if actual:
                    self.floaters.append(FloatingText(f'-{int(actual)}', self.player.pos.copy(), RED, 1.0))

    def elite_destroyed(self, enemy, blast=True):
        """Called for every destroyed hostile: pays an elite's bounty and sets off a volatile one, unless you disabled it."""
        from game_data import GREEN
        if not enemy.elite:
            return None
        difficulty = self.systems[self.current_system].difficulty
        if blast:
            self.elite_blast(enemy)
        bounty = elite_bounty(difficulty)
        self.player.credits += bounty['credits']
        self.record_stat('credits_earned', bounty['credits'], check=False)
        self.player.inventory['research_data'] = self.player.inventory.get('research_data', 0) + bounty['research_data']
        self.record_stat('elites', check=False)
        self.notify(f'Elite {enemy.name} {"destroyed" if blast else "disabled"}: bounty of {bounty["credits"]} credits and '
                    f'{bounty["research_data"]} research data.', 5, GREEN)
        return bounty

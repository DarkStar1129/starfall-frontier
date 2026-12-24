"""Specialist hostiles: one ship for each hostile family that calls for a different answer.

* Raider Stalker    cloaks, slips closer (behind rocks in an asteroid belt), then shows itself to strike.
                    A scan or any hit breaks its cloak.
* Repair Tender     stays back and repairs damaged ships near it, except bosses. Destroy it first.
* Cult Siphoner     drains your energy into its own shields while close. Break away or destroy it.
* Sentinel Aegis    a front shield stops over half of every shot. It turns slowly, so get round behind it.

Specialists replace a few ordinary hostiles of their family in systems of difficulty 2 and up and at
sites of threat 2 and up, so there are as many hostiles as before. Contracts never ask for them.
Swaps use their own random numbers, so nothing else about a system changes. How each ship moves is in
ships.Enemy.update; this module gives them their goals and runs what they do to others. A stalker's
cloak runs on its saved ``special_cd``: above zero it is cloaked, below zero it is striking.
"""
from __future__ import annotations

import random
from weakref import WeakSet

import pygame

from rendering import draw

Vec2 = pygame.Vector2

STALKER, TENDER, SIPHONER, AEGIS = 'raider_stalker', 'drone_tender', 'cult_siphoner', 'sentinel_aegis'
ROLE_STATS = {
    STALKER: dict(name='Raider Stalker', hull=66, shield=28, speed=185, weapon='kinetic_cannon', range=480, cooldown_mult=.8,
                  damage_mult=.85, sprite='raider_stalker.png', loot='raider', behavior='stalker', score=140),
    TENDER: dict(name='Repair Tender', hull=85, shield=35, speed=130, weapon='pulse_laser', range=420, cooldown_mult=2.0,
                 damage_mult=.5, sprite='drone_tender.png', loot='drone', behavior='tender', score=130),
    SIPHONER: dict(name='Cult Siphoner', hull=80, shield=75, speed=165, weapon='pulse_laser', range=420, cooldown_mult=1.6,
                   damage_mult=.65, sprite='cult_siphoner.png', loot='cult', behavior='siphoner', score=170),
    AEGIS: dict(name='Sentinel Aegis', hull=105, shield=75, speed=90, weapon='kinetic_cannon', range=580, cooldown_mult=1.3,
                damage_mult=.9, sprite='sentinel_aegis.png', loot='sentinel', behavior='aegis', score=260),
}
ROLE_TIPS = {
    STALKER: 'Raider Stalker: it cloaks between attacks. Scan or hit it to break the cloak.',
    TENDER: 'Repair Tender: it repairs the ships around it. Destroy it first.',
    SIPHONER: 'Cult Siphoner: it drains your energy up close. Keep 380 m away or destroy it.',
    AEGIS: 'Sentinel Aegis: its front shield stops over half of every shot. It turns slowly, so attack from behind.',
}
FAMILY = (('raider', STALKER), ('missile', STALKER), ('mining', TENDER), ('cutter', TENDER), ('drone', TENDER),
          ('cult', SIPHONER), ('sentinel', AEGIS))
PATROL_CHANCE = .2
SITE_CHANCE = .45
SAME_LIMIT = 2          # Patrols never add a third living specialist of one kind.
TIP_RANGE = 1000
ROLE_LOOT_BONUS = 2     # Extra drops, as they take longer to destroy.

CLOAK_TIME, STRIKE_TIME = 5.5, 5.0
REVEAL_PAUSE = .8       # A stalker that has just appeared waits this long before firing.
REPAIR_RANGE = 420
REPAIR_RATE = .05       # Share of its hull and shields a ship gets back each second.
SIPHON_RANGE = 380
SIPHON_RATE = 20        # Energy a second.
SIPHON_FLOOR = .35      # It never takes the last of your energy, so you can always fire back.
AEGIS_ARC = 60          # Degrees each side of its nose.
AEGIS_TURN = 26         # Degrees a second.
AEGIS_PASS = .4         # Share of a blocked shot that gets through.


def install_role_data(enemies):
    enemies.update(ROLE_STATS)


def specialist_for(kind):
    return next((role for prefix, role in FAMILY if kind.startswith(prefix)), None)


def vary_site(hostiles, threat, key):
    """An encounter site's hostiles, sometimes with one swapped for a specialist. The same for the same key."""
    rng = random.Random(f'specialist:{key}')
    from game_data import ENEMY_STATS
    ordinary = [i for i, kind in enumerate(hostiles) if specialist_for(kind) and not ENEMY_STATS[kind].get('boss')]
    if threat < 2 or len(ordinary) < 2 or rng.random() >= SITE_CHANCE:
        return hostiles
    index = rng.choice(ordinary)
    return [specialist_for(kind) if i == index else kind for i, kind in enumerate(hostiles)]


class HostileRolesMixin:
    def reset_roles(self):
        self.role_tips = getattr(self, 'role_tips', set())
        self.cloaked_ships = WeakSet()
        self.cloaked_target = None

    def vary_patrol(self, kind, pos):
        """The hostile to spawn here: usually `kind`, now and then its family's specialist."""
        system = self.systems[self.current_system]
        role = specialist_for(kind)
        if system.difficulty < 2 or role is None or sum(e.alive and e.kind == role for e in self.enemies) >= SAME_LIMIT:
            return kind
        rng = random.Random(f'specialist:{system.seed}:{pos.x:.1f}:{pos.y:.1f}')
        return role if rng.random() < PATROL_CHANCE else kind

    def update_roles(self, dt):
        """Runs just before hostiles move."""
        for enemy in self.enemies:
            if enemy.kind not in ROLE_STATS or not enemy.alive:
                continue
            if enemy.kind not in self.role_tips and not enemy.cloaked and enemy.pos.distance_to(self.player.pos) < TIP_RANGE:
                self.role_tips.add(enemy.kind)
                self.notify(ROLE_TIPS[enemy.kind], 7, (255, 196, 80))
            if enemy.kind == STALKER:
                self.update_stalker(enemy)
            elif enemy.kind == TENDER:
                self.update_tender(enemy, dt)
            elif enemy.kind == SIPHONER and self.siphoning(enemy):
                spare = self.player.energy - self.player.stats['energy_max'] * SIPHON_FLOOR
                drained = max(0.0, min(spare, SIPHON_RATE * dt))
                self.player.energy -= drained
                enemy.shield = min(enemy.shield_max, enemy.shield + drained * .5)

    def update_stalker(self, enemy):
        enemy.goal = self.cover_point(enemy) if enemy.cloaked else None
        if enemy.cloaked:
            self.cloaked_ships.add(enemy)
            if self.target is not None and self.target[1] is enemy:
                self.cloaked_target = enemy     # Selected again once it shows itself.
        elif enemy in self.cloaked_ships:
            self.cloaked_ships.discard(enemy)
            enemy.cooldown = max(enemy.cooldown, REVEAL_PAUSE)
            if enemy.pos.distance_to(self.player.pos) < TIP_RANGE:
                self.play_sound('cycle', enemy.pos)
            if self.cloaked_target is enemy:
                self.cloaked_target = None
                if self.target is None:
                    self.target = ('enemy', enemy)

    def cover_point(self, enemy):
        """Behind the nearest rock, as you see it; None without one."""
        rocks = [r for r in self.rocks() if r.pos.distance_to(enemy.pos) < 500 and 150 < r.pos.distance_to(self.player.pos) < enemy.fire_range]
        if not rocks:
            return None
        rock = min(rocks, key=lambda r: r.pos.distance_to(enemy.pos))
        return rock.pos + (rock.pos - self.player.pos).normalize() * (rock.radius + 50)

    def reveal_cloaked(self, reach):
        """A scan breaks the cloak of every stalker it reaches."""
        for enemy in self.enemies:
            if enemy.cloaked and enemy.pos.distance_to(self.player.pos) <= reach:
                enemy.special_cd = 0.0

    def repair_target(self, tender):
        """The most damaged ship near a tender. Bosses and other tenders look after themselves."""
        near = [e for e in self.enemies if e.alive and not e.boss and e.kind != TENDER and e.pos.distance_to(tender.pos) <= REPAIR_RANGE
                and e.hull + e.shield < e.hull_max + e.shield_max - .5]
        return min(near, key=lambda e: (e.hull + e.shield) / (e.hull_max + e.shield_max), default=None)

    def update_tender(self, tender, dt):
        patient = self.repair_target(tender)
        if patient:
            patient.hull = min(patient.hull_max, patient.hull + patient.hull_max * REPAIR_RATE * dt)
            patient.shield = min(patient.shield_max, patient.shield + patient.shield_max * REPAIR_RATE * dt)
        friends = [e for e in self.enemies if e.alive and e.kind != TENDER and e.pos.distance_to(tender.pos) < 900]
        friend = patient or min(friends, key=lambda e: e.pos.distance_to(tender.pos), default=None)
        away = friend.pos - self.player.pos if friend else Vec2()
        tender.goal = friend.pos + away.normalize() * 220 if away.length_squared() > 1 else None

    def siphoning(self, enemy):
        return (enemy.alive and self.player.hull > 0 and self.player.recovery_timer <= 0 and not self.hidden()
                and enemy.pos.distance_to(self.player.pos) <= SIPHON_RANGE)

    def draw_roles(self):
        """Repair and siphon beams. Dots move towards whoever gains, so the beams do not depend on color."""
        for enemy in self.enemies:
            if enemy.kind == TENDER and enemy.alive:
                patient = self.repair_target(enemy)
                if patient:
                    self.draw_role_beam(enemy.pos, patient.pos, (120, 235, 130))
            elif enemy.kind == SIPHONER and self.siphoning(enemy):
                self.draw_role_beam(self.player.pos, enemy.pos, (225, 110, 255))

    def draw_role_beam(self, start, end, color):
        a, b = start - self.camera, end - self.camera
        draw.line(self.screen, color, a, b, 2)
        for i in range(4):
            draw.circle(self.screen, color, a.lerp(b, (self.fx.time * .8 + i / 4) % 1), 4)

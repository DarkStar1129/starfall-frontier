"""Gravity: the wells of the Ashfall, the Stoker's thrown wells and the tether of an Ashen Anchor.

* Wells    what is left of burned-out stars. They pull ships in, bend every shot that passes and crush whatever
           reaches the middle, hostiles included. They keep clear of stations and sites.
* Thrown   the Stoker throws a small one where you are heading. It opens after a warning, pulls, then bursts.
* Tethers  an Ashen Anchor drags you towards it while you are within TETHER_RANGE.

A pull moves a ship directly and is always weaker than its engines, so you can fly out of anything here. Equipment
with the ``well_proof`` trait stops the pull but not the crushing. Wingmen and civilian ships know the currents and
are left alone. Nothing here is saved: wells come from the system's seed, and thrown ones last seconds.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from ashfall_data import ANCHOR, STOKER
from rendering import draw, rotate_artwork
from traffic_data import civilian
from visual_fx import add_glow

Vec2 = pygame.Vector2

HAZARD = 'Gravity Wells'
WELL_COUNT = 8
WELL_REACH, WELL_CORE = 360, 44
WELL_ART = 373           # Drawn size: the dark middle is then as wide as WELL_CORE.
WELL_GAP = 820
SITE_GAP = 330           # From sites, so that work there is never pulled off.
PULL = 150               # Metres a second at the middle, falling to nothing at the edge.
HOSTILE_PULL = .55
BEND = 1100              # Sideways pull on shots, in metres a second squared at the middle.
CRUSH = 16               # Damage a second in the middle.
CRUSH_STEP = .5          # Seconds between hits, so that sounds and numbers stay readable.
NEAR = 1500              # Wells further from you than this are left out.
AWAKE = 1100             # Hostiles this close to you are pulled; the rest hold their places.

THROW_EVERY, THROW_FAST = 7.5, 5.0      # The second is for a Stoker below half hull.
THROW_RANGE = 900
THROWN_REACH, THROWN_BURST = 330, 130
THROWN_WARNING, THROWN_PULL = 1.3, 2.6
THROWN_DAMAGE = 42

TETHER_RANGE = 390
TETHER_PULL = 70

EMBER = (255, 140, 60)
TIPS = {ANCHOR: 'Ashen Anchor: its tether drags you in. Get 390 m away or destroy it first.',
        STOKER: 'The Stoker throws gravity wells at you. Cross them sideways and be out before they burst.'}


@dataclass
class Thrown:
    pos: Vec2
    age: float = 0.0

    @property
    def open(self):
        return self.age >= THROWN_WARNING


def place_wells(system, center_gap, keep_clear):
    """The system's wells: the same every visit, apart from any too close to `keep_clear` points."""
    from game_data import WORLD_H, WORLD_W
    rng = random.Random(f'wells:{system.seed}')
    wells = []
    for _ in range(900):
        spot = Vec2(rng.randint(500, WORLD_W - 500), rng.randint(500, WORLD_H - 500))
        if (spot.distance_to((WORLD_W / 2, WORLD_H / 2)) > center_gap and all(spot.distance_to(p) > SITE_GAP for p in keep_clear)
                and all(spot.distance_to(w) > WELL_GAP for w in wells)):
            wells.append(spot)
            if len(wells) == WELL_COUNT:
                break
    return wells


def pull_at(pos, well, reach):
    """(direction, strength 0-1) of a well's pull on something at `pos`."""
    offset = well - pos
    distance = offset.length()
    if distance >= reach:
        return Vec2(), 0.0
    if distance < 1:
        return Vec2(), 1.0
    return offset / distance, 1 - distance / reach


class GravityMixin:
    def reset_gravity(self):
        self.well_field = None
        self.thrown_wells = []
        self.throw_timer = THROW_EVERY / 2
        self.crush_debt = 0.0
        self.pulled_by = ''
        self.gravity_tips = getattr(self, 'gravity_tips', set())

    def all_wells(self):
        if self.hazard() != HAZARD:
            return []
        if self.well_field is None:
            self.well_field = place_wells(self.systems[self.current_system], 900, [*(p.pos for p in self.pois), *self.shelters()])
        return self.well_field

    def wells(self):
        """The wells near you."""
        return [w for w in self.all_wells() if w.distance_to(self.player.pos) <= NEAR]

    def pulls(self):
        """(position, reach) of everything that pulls right now."""
        return [(w, WELL_REACH) for w in self.wells()] + [(t.pos, THROWN_REACH) for t in self.thrown_wells if t.open]

    def tethers(self):
        return [e for e in self.enemies if e.kind == ANCHOR and e.alive and e.pos.distance_to(self.player.pos) <= TETHER_RANGE]

    def update_gravity(self, dt):
        """Every flight frame, before shots look for ships to hit."""
        self.pulled_by = ''
        self.gravity_hints()
        self.update_thrown(dt)
        pulls, tethers = self.pulls(), self.tethers()
        if not pulls and not tethers:
            return
        player = self.player
        drift = Vec2()
        for well, reach in pulls:
            direction, strength = pull_at(player.pos, well, reach)
            if strength:
                drift += direction * PULL * strength
                self.pulled_by = 'well'
        for ship in tethers:
            if ship.pos.distance_to(player.pos) > 90:
                drift += (ship.pos - player.pos).normalize() * TETHER_PULL
                self.pulled_by = self.pulled_by or 'tether'
        if player.has_module_trait('well_proof'):
            self.pulled_by = ''
        elif drift.length_squared():
            limit = min(drift.length(), player.stats['speed'] * .65)     # Your engines always win.
            player.pos += drift.normalize() * limit * dt
            self.keep_inside(player)
        for enemy in self.enemies:
            if enemy.boss or civilian(enemy.kind) or enemy.pos.distance_to(player.pos) > AWAKE:
                continue
            for well, reach in pulls:
                direction, strength = pull_at(enemy.pos, well, reach)
                enemy.pos += direction * PULL * HOSTILE_PULL * strength * dt
        self.bend_shots(pulls, dt)
        self.crush(dt)

    @staticmethod
    def keep_inside(ship):
        from game_data import WORLD_H, WORLD_W
        ship.pos.x, ship.pos.y = max(38, min(WORLD_W - 38, ship.pos.x)), max(38, min(WORLD_H - 38, ship.pos.y))

    def bend_shots(self, pulls, dt):
        for shot in [*self.projectiles, *(record[0] for record in self.wing_shots)]:
            for well, reach in pulls:
                direction, strength = pull_at(shot.pos, well, reach)
                speed = shot.vel.length()
                if not strength or not speed:
                    continue
                shot.vel += direction * BEND * strength * dt
                shot.vel.scale_to_length(speed)
                if reach == WELL_REACH and shot.pos.distance_to(well) < WELL_CORE:
                    shot.life = 0
        self.projectiles = [p for p in self.projectiles if p.life > 0]
        self.wing_shots = [record for record in self.wing_shots if record[0].life > 0]

    def crush(self, dt):
        """The middle of a well hurts whoever is in it. Loot is pushed out, so that you can still collect it."""
        wells = self.wells()
        if not wells:
            return
        for item in self.loot:
            for well in wells:
                if item.pos.distance_to(well) < WELL_CORE + 70:
                    away = item.pos - well
                    item.pos = well + (away.normalize() if away.length_squared() > 1 else Vec2(1, 0)) * (WELL_CORE + 70)
        self.crush_debt += dt
        if self.crush_debt < CRUSH_STEP:
            return
        self.crush_debt = 0.0
        for well in wells:
            if self.player.pos.distance_to(well) < WELL_CORE:
                actual = self.player.take_damage(CRUSH * CRUSH_STEP)
                self.log_hurt('gravity', actual)
                self.show_player_damage(actual, .7)
            for enemy in self.enemies:
                if enemy.alive and not enemy.boss and not civilian(enemy.kind) and enemy.pos.distance_to(well) < WELL_CORE:
                    enemy.take_damage(CRUSH * CRUSH_STEP * 2)

    # ------------------------------------------------------------------
    # The Stoker's thrown wells
    # ------------------------------------------------------------------
    def update_thrown(self, dt):
        boss = next((e for e in self.enemies if e.kind == STOKER and e.alive and e.pos.distance_to(self.player.pos) < THROW_RANGE), None)
        if boss and not self.hidden():
            self.throw_timer -= dt
            if self.throw_timer <= 0:
                self.throw_timer = THROW_EVERY if boss.hull > boss.hull_max / 2 else THROW_FAST
                self.thrown_wells.append(Thrown(self.player.pos + self.player.vel * (1.1 if boss.rank else .5)))
                self.play_sound('boss_charge', boss.pos)
        for well in self.thrown_wells:
            well.age += dt
            if well.age >= THROWN_WARNING + THROWN_PULL:
                self.burst(well)
        self.thrown_wells = [w for w in self.thrown_wells if w.age < THROWN_WARNING + THROWN_PULL]

    def burst(self, well):
        self.fx.explosion(well.pos, 70, EMBER)
        self.play_sound('explosion', well.pos)
        if self.player.pos.distance_to(well.pos) < THROWN_BURST:
            actual = self.take_hostile_damage(THROWN_DAMAGE)
            self.log_hurt(STOKER, actual)
            self.show_player_damage(actual, 1.0)

    def gravity_hints(self):
        for enemy in self.enemies:
            if enemy.kind in TIPS and enemy.kind not in self.gravity_tips and enemy.alive and enemy.pos.distance_to(self.player.pos) < 1000:
                self.gravity_tips.add(enemy.kind)
                self.notify(TIPS[enemy.kind], 7, (255, 196, 80))

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def gravity_status(self):
        """(text, color) for the hazard label while something pulls at you, else None."""
        from interface import RED, YELLOW
        if self.pulled_by == 'tether':
            return 'Tethered: an Anchor is pulling you in', YELLOW
        if self.pulled_by == 'well':
            near = min((w.distance_to(self.player.pos) for w in self.wells()), default=NEAR)
            return ('GRAVITY WELL: you are being crushed', RED) if near < WELL_CORE else ('Gravity well: pulling you in', YELLOW)
        return None

    def draw_gravity(self):
        """Under the ships. Wells turn slowly and never flash."""
        turn = self.fx.time
        for well in self.wells():
            at = well - self.camera
            if -WELL_REACH < at.x < 1280 + WELL_REACH and -WELL_REACH < at.y < 720 + WELL_REACH:
                art = rotate_artwork(self.assets.well, round(-turn * 14 / 3) * 3 % 360)
                self.screen.blit(art, art.get_rect(center=(int(at.x), int(at.y))))
                draw.circle(self.screen, (92, 58, 44), at, WELL_REACH, 1)
        for well in self.thrown_wells:
            at = well.pos - self.camera
            if not well.open:
                left = 1 - well.age / THROWN_WARNING
                draw.circle(self.screen, EMBER, at, THROWN_BURST, 1)
                draw.circle(self.screen, EMBER, at, int(THROWN_BURST + 110 * left), 3)
                continue
            left = 1 - (well.age - THROWN_WARNING) / THROWN_PULL
            add_glow(self.screen, at, 90, EMBER, .5)
            draw.circle(self.screen, (8, 6, 10), at, 24)
            draw.circle(self.screen, EMBER, at, THROWN_BURST, 2)
            for i in range(3):       # Rings that close in: the direction of the pull.
                draw.circle(self.screen, (170, 92, 52), at, int(THROWN_REACH * ((left * 3 + i / 3) % 1)) + 24, 1)
        for ship in self.tethers():
            self.draw_role_beam(self.player.pos, ship.pos, EMBER)


def well_art(size):
    """A dark star with a ring of embers spiralling in, drawn once and turned in flight."""
    art = pygame.Surface((size, size), pygame.SRCALPHA)
    middle, rng = size / 2, random.Random('well-art')
    for _ in range(2600):
        share = rng.random() ** 1.5
        radius = size * (.13 + .35 * share)
        arm = rng.randrange(3) * math.tau / 3 + share * 3.6 + rng.gauss(0, .3)
        heat = 1 - share
        color = (255, round(90 + 130 * heat), round(40 + 90 * heat * heat), round(25 + 150 * heat * rng.random()))
        spot = (middle + math.cos(arm) * radius, middle + math.sin(arm) * radius)
        dot = pygame.Surface((8, 8), pygame.SRCALPHA)
        pygame.draw.circle(dot, color, (4, 4), rng.choice((1, 1, 2, 2, 3)))
        art.blit(dot, (spot[0] - 4, spot[1] - 4))
    for i in range(10):
        pygame.draw.circle(art, (255, 190 - i * 9, 120 - i * 8, 210 - i * 18), (middle, middle), size * .118 + i * size * .003, 2)
    pygame.draw.circle(art, (5, 4, 8, 255), (middle, middle), size * .118)
    return art

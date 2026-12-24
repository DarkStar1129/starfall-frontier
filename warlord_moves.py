"""The moves of a warlord in a rematch, each with a warning you can act on.

A move is a ``Move`` in ``self.warlord_moves``: it is made at its warning, aimed there and then, and ``update_moves`` runs
it until ``advance`` says it is over. Moves, like the shots of an ability, are not saved: loading a save in the middle of
one ends it. ``self.warlord_rng`` keeps their chance apart from the rest of the game.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pygame

from rendering import draw
from visual_fx import add_glow

Vec2 = pygame.Vector2

WARN = (255, 128, 82)
# Seconds of warning, then seconds the move takes.
TIMES = {'broadside': (.95, .1), 'charge': (.95, .8), 'mines': (0, .1), 'ring': (1.15, .1), 'rain': (0, 3.6), 'lance': (1.15, 2.2),
         'cross': (1.25, 3.6), 'firestorm': (0, 3.0)}
FAN, FAN_SHOTS = 56, 7                        # Degrees across.
RING_SHOTS, RING_GAP, RING_SPEED = 26, 62, 260
CHARGE_SPEED, CHARGE_REACH = 900, 74
MINES, MINE_RING = 5, 235
RAIN_DROPS, RAIN_EVERY = 7, .38
BURST_WARNING, BURST_RADIUS = 1.1, 112
STORM_LINES, STORM_STEPS, STORM_STEP = (-19, 0, 19), 6, 125
BEAM_LENGTH, BEAM_WIDTH = 820, 24
LANCE_SWEEP, CROSS_RATE = 110, 25             # Degrees in all, and degrees a second.
IMMUNE = .7                                   # Seconds before the same beam can hurt again.
LEAD = {'broadside': 1.2, 'firestorm': 1.5}      # Seconds ahead of you that these are aimed.
DAMAGE = {'broadside': 17, 'charge': 44, 'mines': 30, 'ring': 17, 'rain': 36, 'lance': 34, 'cross': 34, 'firestorm': 32}


@dataclass
class Move:
    kind: str
    aim: float                                # Degrees; the direction it was aimed in.
    side: int = 1
    age: float = 0.0
    immune: float = 0.0
    hit: bool = False
    spots: list = field(default_factory=list)       # [position, age at which it bursts, burst yet]

    @property
    def warning(self):
        return self.age < TIMES[self.kind][0]

    @property
    def over(self):
        return self.age >= sum(TIMES[self.kind]) and all(done for _, _, done in self.spots)

    def beams(self):
        """The angles of its beams now, in degrees."""
        since = max(0.0, self.age - TIMES[self.kind][0])
        if self.kind == 'lance':
            return [self.aim + self.side * LANCE_SWEEP * (since / TIMES['lance'][1] - .5)]
        if self.kind == 'cross':
            return [self.aim + 45 + 90 * i + self.side * CROSS_RATE * since for i in range(4)]
        return []


def bearing(offset):
    return math.degrees(math.atan2(offset.y, offset.x))


def turn_between(a, b):
    return (a - b + 180) % 360 - 180


class WarlordMovesMixin:
    def start_move(self, boss, kind):
        offset = self.player.pos - boss.pos
        lead = LEAD.get(kind, 0)
        move = Move(kind, bearing(offset + (self.player.vel - boss.vel) * lead), self.warlord_rng.choice((-1, 1)))
        ahead = self.player.pos + self.player.vel * .55
        if kind == 'ring':           # The gap is somewhere to the side: there is always a reason to move.
            move.aim += move.side * self.warlord_rng.uniform(50, 110)
        elif kind == 'mines':
            from objects import Mine
            turn = self.warlord_rng.uniform(0, 360)
            for i in range(MINES):
                spot = self.in_world(ahead + Vec2(MINE_RING, 0).rotate(turn + 360 * i / MINES))
                self.mines.append(Mine(spot, armed=1.3, life=9.0, damage=DAMAGE['mines'] * self.move_power(boss)))
        elif kind == 'firestorm':
            for line in STORM_LINES:
                for step in range(STORM_STEPS):
                    spot = boss.pos + Vec2(150 + STORM_STEP * step, 0).rotate(move.aim + line)
                    move.spots.append([spot, BURST_WARNING + .16 * step, False])
        self.warlord_moves.append(move)
        self.play_sound('boss_charge', boss.pos)

    @staticmethod
    def in_world(pos):
        from game_data import WORLD_H, WORLD_W
        return Vec2(max(60, min(WORLD_W - 60, pos.x)), max(60, min(WORLD_H - 60, pos.y)))

    @staticmethod
    def move_power(boss):
        return 1 + .08 * (boss.rank - 1)

    def update_moves(self, boss, dt):
        for move in self.warlord_moves:
            warned = move.warning
            move.age += dt
            move.immune = max(0.0, move.immune - dt)
            if warned and not move.warning:
                self.release_move(boss, move)
            if not move.warning:
                if move.kind == 'charge':
                    self.run_charge(boss, move, dt)
                for angle in move.beams():
                    self.sweep_beam(boss, move, angle)
            if move.kind == 'rain':
                fallen = len(move.spots)
                if fallen < RAIN_DROPS and move.age >= fallen * RAIN_EVERY:
                    aim = self.player.pos + self.player.vel * self.warlord_rng.uniform(.5, 1.15)
                    move.spots.append([self.in_world(aim + Vec2(self.warlord_rng.uniform(0, 70), 0).rotate(self.warlord_rng.uniform(0, 360))),
                                       move.age + BURST_WARNING, False])
            for spot in move.spots:
                if not spot[2] and move.age >= spot[1]:
                    spot[2] = True
                    self.fx.explosion(spot[0], 46, WARN)
                    self.play_sound('explosion', spot[0])
                    if self.player.pos.distance_to(spot[0]) < BURST_RADIUS:
                        self.move_hits(boss, move)
        self.warlord_moves = [m for m in self.warlord_moves if not m.over]

    def release_move(self, boss, move):
        """The warning is over."""
        if move.kind == 'broadside':
            self.move_shots(boss, move, [move.aim + FAN * (i / (FAN_SHOTS - 1) - .5) for i in range(FAN_SHOTS)], 520)
        elif move.kind == 'ring':
            step = 360 / RING_SHOTS
            self.move_shots(boss, move, [a for a in (move.aim + step * i for i in range(RING_SHOTS))
                                         if abs(turn_between(a, move.aim)) > RING_GAP / 2], RING_SPEED)
        elif move.kind == 'charge':
            self.play_sound('boost', boss.pos)
        elif move.beams():
            self.play_sound('laser', boss.pos)

    def move_shots(self, boss, move, angles, speed):
        from game_data import WEAPONS
        from objects import Projectile
        weapon = 'kinetic_cannon' if boss.weapon_id == 'void_lance' else boss.weapon_id
        for angle in angles:
            way = Vec2(1, 0).rotate(angle)
            self.projectiles.append(Projectile(boss.pos + way * (boss.radius + 8), way * speed, DAMAGE[move.kind] * self.move_power(boss),
                                               'enemy', WEAPONS[weapon]['color'], 900 / speed, 5, weapon, source=boss.kind))
        self.play_sound('cannon', boss.pos)

    def run_charge(self, boss, move, dt):
        boss.vel = Vec2(1, 0).rotate(move.aim) * 60
        boss.pos = self.in_world(boss.pos + Vec2(CHARGE_SPEED * dt, 0).rotate(move.aim))
        boss.angle = move.aim
        if not move.hit and boss.pos.distance_to(self.player.pos) < CHARGE_REACH:
            move.hit = True
            self.move_hits(boss, move)
            away = self.player.pos - boss.pos
            self.player.vel += (away.normalize() if away.length_squared() > 1 else Vec2(0, 1)) * 260

    def sweep_beam(self, boss, move, angle):
        offset = self.player.pos - boss.pos
        way = Vec2(1, 0).rotate(angle)
        along = offset.dot(way)
        if move.immune <= 0 and 0 < along < BEAM_LENGTH and abs(offset.cross(way)) < BEAM_WIDTH / 2 + 16:
            move.immune = IMMUNE
            self.move_hits(boss, move)

    def move_hits(self, boss, move):
        actual = self.take_hostile_damage(DAMAGE[move.kind] * self.move_power(boss))
        self.log_hurt(boss.kind, actual)
        self.fx.shield_hit(self.player.pos, self.player.pos + Vec2(20, 0), 46, self.player.vel)
        self.show_player_damage(actual, 1.0)

    # ------------------------------------------------------------------
    # Drawing: warnings are outlines that close in; nothing flashes
    # ------------------------------------------------------------------
    def draw_moves(self, boss):
        at = boss.pos - self.camera
        for move in self.warlord_moves:
            left = 1 - move.age / TIMES[move.kind][0] if move.warning else 0.0
            if move.warning:
                self.draw_warning(move, at, left)
            for angle in move.beams():
                end = at + Vec2(BEAM_LENGTH, 0).rotate(angle)
                if move.warning:
                    draw.line(self.screen, WARN, at, end, 1)
                    continue
                draw.line(self.screen, (120, 44, 40), at, end, BEAM_WIDTH)
                draw.line(self.screen, WARN, at, end, BEAM_WIDTH // 2)
                draw.line(self.screen, (255, 236, 214), at, end, 4)
                add_glow(self.screen, end, 40, WARN, .5)
            for pos, due, done in move.spots:
                if not done and move.age >= due - BURST_WARNING:
                    spot, left = pos - self.camera, min(1.0, (due - move.age) / BURST_WARNING)
                    draw.circle(self.screen, WARN, spot, BURST_RADIUS, 1)
                    draw.circle(self.screen, WARN, spot, max(4, int(BURST_RADIUS * (1 - left))), 2)

    def draw_warning(self, move, at, left):
        if move.kind == 'broadside':
            for side in (-1, 1):
                draw.line(self.screen, WARN, at, at + Vec2(700, 0).rotate(move.aim + side * FAN / 2), 2)
            reach = 60 + 640 * (1 - left)
            points = [at + Vec2(reach, 0).rotate(move.aim + FAN * (i / 8 - .5)) for i in range(9)]
            for start, end in zip(points, points[1:]):
                draw.line(self.screen, WARN, start, end, 2)
        elif move.kind == 'charge':
            way, length = Vec2(1, 0).rotate(move.aim), CHARGE_SPEED * TIMES['charge'][1]
            edge = way.rotate(90) * CHARGE_REACH * .8
            for shift in (-edge, edge):
                draw.line(self.screen, WARN, at + shift, at + shift + way * length, 2)
            tip = at + way * length * (1 - left)
            draw.line(self.screen, WARN, tip - edge, tip + edge, 3)
        elif move.kind == 'ring':
            radius = 70 + 90 * left
            points = [at + Vec2(radius, 0).rotate(move.aim + RING_GAP / 2 + (360 - RING_GAP) * i / 30) for i in range(31)]
            for start, end in zip(points, points[1:]):
                draw.line(self.screen, WARN, start, end, 3)
            for side in (-1, 1):       # The safe side.
                way = Vec2(1, 0).rotate(move.aim + side * RING_GAP / 2)
                draw.line(self.screen, (127, 227, 155), at + way * 70, at + way * 420, 1)

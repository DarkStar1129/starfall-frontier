"""System hazards: what a system's hazard label does while you fly there.

* Asteroid Belt   drifting rocks stop every shot, so they are cover; hitting one fast hurts.
* Nebula          scans and sensors reach less far, but hostiles notice you later (`notice_factor`, which also covers stealthy hulls).
* Radiation       waves after a warning: shields drain, then hull. Stations shelter ships near them.
* Ancient Signal  pulses after a warning: your energy is drained and every gun nearby falls silent.

* Gravity Wells   see gravity.py: the hazard of the Ashfall.

SYSTEM_HAZARDS says which of the old frontier's systems has which; it also corrects older saves when they load. Nothing
here is saved. Waves and pulses run on ``hazard_time``, which starts again whenever you arrive or
load, so the first one always comes with its full calm and warning. Rocks are placed from the
system's seed and drift with ``play_seconds``, so a loaded game finds them where they were.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from weakref import WeakSet

import pygame

from rendering import draw, rotate_artwork
from finale_data import GATE_TAG
from traffic_data import HUNT_TAG, civilian

Vec2 = pygame.Vector2

SYSTEM_HAZARDS = {
    'sys_0': 'Clear', 'sys_1': 'Asteroid Belt', 'sys_2': 'Clear', 'sys_3': 'Nebula', 'sys_4': 'Nebula', 'sys_5': 'Radiation',
    'sys_6': 'Asteroid Belt', 'sys_7': 'Ancient Signal', 'sys_8': 'Nebula', 'sys_9': 'Radiation', 'sys_10': 'Ancient Signal',
    'sys_11': 'Clear',
}
HAZARD_TEXT = {
    'Clear': 'No hazard.',
    'Asteroid Belt': 'Rocks stop shots from both sides. Use them as cover, and slow down near them.',
    'Nebula': 'Your scans and sensors reach 25% less, and hostiles notice you at about half the distance.',
    'Radiation': 'Waves drain shields, then hull. Stations shelter you; hostile shields drain too.',
    'Ancient Signal': 'Pulses drain your energy and silence hostile guns for a moment.',
    'Gravity Wells': 'Dead stars pull ships in, bend shots and crush whatever reaches the middle, hostiles too.',
}

# Nebula
NEBULA_SCAN = .75
NOTICE_RANGE = 1100      # Where hostiles normally engage (Enemy.update).
NEBULA_NOTICE = .55
# Radiation: seconds of calm, warning and wave.
WAVE_CALM, WAVE_WARNING, WAVE_LENGTH = 34.0, 6.0, 6.0
WAVE_DRAIN = 3.0         # Shield lost a second, after recharge.
WAVE_HULL = 4.0          # Hull lost a second without shields.
SHELTER = 340            # From a station.
# Ancient Signal
PULSE_EVERY, PULSE_WARNING = 40.0, 5.0
PULSE_ENERGY = .35       # Share of your energy that is left.
PULSE_SILENCE = 4.0      # Seconds added to hostile and wingman cooldowns.
PULSE_RANGE = 1400
# Asteroid Belt
ROCKS = 170             # Places tried; about half have room.
ROCK_SIZES = (34, 48, 64)
ROCK_DRIFT = 45
ROCK_SPRITE = 2.5        # Sprite size for a radius of 1.
ROCK_ACTIVE = 1500       # Rocks further from you than this are left out.
CRASH_SPEED = 140        # Slower contact does no damage.
CRASH_DAMAGE = .10       # For each m/s above that.
CRASH_PAUSE = 1.0
SHIP_RADIUS = 28
LOOT_RADIUS = 10


@dataclass
class Rock:
    base: Vec2
    radius: int
    phase: float
    spin: float
    pos: Vec2

    def move(self, seconds):
        angle = self.phase + seconds * self.spin
        self.pos = self.base + Vec2(math.cos(angle), math.sin(angle)) * ROCK_DRIFT


def place_rocks(system, keep_clear):
    """The system's rocks: the same every visit, apart from any too close to (position, radius) pairs."""
    from game_data import WORLD_H, WORLD_W
    rng = random.Random(f'rocks:{system.seed}')
    rocks = []
    for _ in range(ROCKS):
        base = Vec2(rng.randint(150, WORLD_W - 150), rng.randint(150, WORLD_H - 150))
        rock = Rock(base, rng.choice(ROCK_SIZES), rng.uniform(0, math.tau), rng.choice((-1, 1)) * rng.uniform(.03, .07), Vec2(base))
        gap = rock.radius + ROCK_DRIFT
        if (all(base.distance_to(p) > gap + r for p, r in keep_clear)
                and all(base.distance_to(o.base) > gap + o.radius + ROCK_DRIFT + 70 for o in rocks)):
            rocks.append(rock)
    return rocks


def push_out(pos, vel, radius, rock, dt):
    """Move a ship out of a rock and slide it round. Returns (pos, vel, speed it hit with) or None."""
    offset = pos - rock.pos
    reach = rock.radius + radius
    if offset.length_squared() >= reach * reach:
        return None
    normal = offset.normalize() if offset.length_squared() > 1e-6 else Vec2(0, -1)
    into = max(0.0, -vel.dot(normal))
    side = Vec2(-normal.y, normal.x)
    if vel.dot(side) < 0:
        side = -side
    # The nudge sideways keeps ships that head straight for the middle from sticking.
    return rock.pos + normal * reach + side * 60 * dt, vel + normal * into, into


class HazardsMixin:
    def reset_hazards(self):
        """Call on arriving in a system and after loading."""
        self.hazard_time = 0.0
        self.crash_pause = 0.0
        self.rock_field = None
        self.reset_gravity()
        self.alerted = WeakSet()
        self.reset_roles()
        self.clear_abilities()
        self.reset_warlords()
        self.reset_ride()

    def hazard(self):
        return self.systems[self.current_system].hazard

    def scan_reach(self):
        """How far a scan reaches here: the ship's scan range, less in a nebula."""
        return self.player.stats['scan_range'] * (NEBULA_SCAN if self.hazard() == 'Nebula' else 1)

    def update_hazard(self, dt):
        before = self.hazard_time
        self.hazard_time += dt
        hazard = self.hazard()
        if hazard == 'Radiation':
            self.update_radiation(before, dt)
        elif hazard == 'Ancient Signal':
            self.update_signal(before)

    def hazard_warning(self):
        self.play_sound('cycle')
        self.caption_sound('hazard')

    # ------------------------------------------------------------------
    # Nebula
    # ------------------------------------------------------------------
    def notice_factor(self, enemy, target):
        """The share of its usual range at which a hostile engages its target."""
        yours = target is self.player and not civilian(enemy.kind) and enemy.behavior != 'runner'
        if yours and self.hidden():
            self.alerted.discard(enemy)
            return 0.0
        if enemy.name.startswith(GATE_TAG):      # They know where you are.
            self.alerted.add(enemy)
            return 1.0
        sight = (NEBULA_NOTICE if self.hazard() == 'Nebula' else 1.0) * (self.signature() if yours else 1.0)
        if sight >= 1 or enemy.boss or civilian(enemy.kind) or enemy.name.startswith(HUNT_TAG):
            return 1.0
        distance = enemy.pos.distance_to(target.pos)
        if enemy in self.alerted:
            if distance <= NOTICE_RANGE:
                return 1.0
            self.alerted.discard(enemy)     # You got away.
        hurt = enemy.hull < enemy.hull_max or enemy.shield < enemy.shield_max
        if distance <= NOTICE_RANGE * sight or (hurt and distance <= NOTICE_RANGE) or self.expected_here():
            self.alerted.add(enemy)
            return 1.0
        return sight

    def expected_here(self):
        """Battle waves, raiders, story hostiles and escort ambushes come for you, so neither a nebula nor a stealthy hull hides you from them."""
        record = self.offensive()
        if record and record['wave_active'] and record['station'] == self.systems[self.current_system].system_id:
            return True
        if self.raid_active() or self.story_encounter():
            return True
        _, terms = self.active_freighter()
        return terms is not None and terms['state'] == 'moving'

    def unnoticed(self):
        """Whether a hostile that would normally attack has not seen you."""
        return (self.hazard() == 'Nebula' or self.signature() < 1) and any(
            e.alive and not e.boss and e not in self.alerted and e.pos.distance_to(self.player.pos) <= NOTICE_RANGE for e in self.enemies)

    # ------------------------------------------------------------------
    # Radiation
    # ------------------------------------------------------------------
    def wave_phase(self, seconds=None):
        """('calm' | 'warning' | 'wave', seconds until the next)."""
        at = (self.hazard_time if seconds is None else seconds) % (WAVE_CALM + WAVE_WARNING + WAVE_LENGTH)
        if at < WAVE_CALM:
            return 'calm', WAVE_CALM - at
        if at < WAVE_CALM + WAVE_WARNING:
            return 'warning', WAVE_CALM + WAVE_WARNING - at
        return 'wave', WAVE_CALM + WAVE_WARNING + WAVE_LENGTH - at

    def sheltered(self, pos=None):
        return any(s.distance_to(pos or self.player.pos) <= SHELTER for s in self.shelters())

    def shelters(self):
        """The station, and your outpost if it is here."""
        post = self.outpost_here()
        return ([self.station_pos] if self.systems[self.current_system].has_station else []) + ([Vec2(post['pos'])] if post else [])

    def update_radiation(self, before, dt):
        from game_data import ORANGE
        from objects import FloatingText
        phase, left = self.wave_phase()
        if phase == 'warning' and self.wave_phase(before)[0] == 'calm':
            self.hazard_warning()
        if phase != 'wave':
            return
        player = self.player
        if not self.sheltered() and player.recovery_timer <= 0:
            player.shield = max(0.0, player.shield - (player.stats['shield_regen'] + WAVE_DRAIN) * dt)
            # Hull burns once a second rather than every frame, so sounds and numbers stay readable.
            if player.shield <= 0 and math.floor(left) != math.floor(left + dt):
                burned = player.take_damage(WAVE_HULL)
                self.log_hurt('radiation', burned)
                if burned:
                    self.floaters.append(FloatingText(f'radiation -{WAVE_HULL:.0f}', Vec2(player.pos), ORANGE, .8))
        for enemy in self.enemies:
            if not self.sheltered(enemy.pos):
                enemy.shield = max(0.0, enemy.shield - (7 + WAVE_DRAIN) * dt)
        for _, ship in self.active_wingmen():
            if not self.sheltered(ship.pos):
                ship.pilot['shield'] = max(0.0, ship.pilot['shield'] - (5 + WAVE_DRAIN) * dt)

    # ------------------------------------------------------------------
    # Ancient Signal
    # ------------------------------------------------------------------
    def pulse_in(self):
        return PULSE_EVERY - self.hazard_time % PULSE_EVERY

    def update_signal(self, before):
        if before % PULSE_EVERY > self.hazard_time % PULSE_EVERY:
            self.signal_pulse()
        elif before % PULSE_EVERY < PULSE_EVERY - PULSE_WARNING <= self.hazard_time % PULSE_EVERY:
            self.hazard_warning()

    def signal_pulse(self):
        from game_data import TEAL
        from objects import FloatingText
        player = self.player
        self.play_sound('jump')
        if player.recovery_timer <= 0:
            player.energy = min(player.energy, player.stats['energy_max'] * PULSE_ENERGY)
            self.floaters.append(FloatingText('energy drained', Vec2(player.pos), TEAL, 1.2))
        for enemy in self.enemies:
            if enemy.pos.distance_to(player.pos) <= PULSE_RANGE:
                enemy.cooldown += PULSE_SILENCE
                enemy.charge_time = 0.0
        for _, ship in self.active_wingmen():
            ship.cooldown += PULSE_SILENCE

    # ------------------------------------------------------------------
    # Asteroid Belt
    # ------------------------------------------------------------------
    def rocks(self):
        """Rocks near you, at their positions now."""
        if self.hazard() != 'Asteroid Belt':
            return []
        if self.rock_field is None:
            from game_data import WORLD_H, WORLD_W
            clear = [(Vec2(WORLD_W / 2, WORLD_H / 2), 420), *((poi.pos, 150) for poi in self.pois), *((s, 300) for s in self.shelters())]
            self.rock_field = place_rocks(self.systems[self.current_system], clear)
        near = [r for r in self.rock_field if r.base.distance_to(self.player.pos) <= ROCK_ACTIVE]
        for rock in near:
            rock.move(self.play_seconds)
        return near

    def update_rocks(self, dt):
        """Stop shots, ships and loot that touch a rock. Runs just before shots look for ships to hit."""
        self.crash_pause = max(0.0, self.crash_pause - dt)
        rocks = self.rocks()
        if not rocks:
            return
        for shot in [*self.projectiles, *(record[0] for record in self.wing_shots)]:
            if any(shot.pos.distance_to(r.pos) < r.radius + shot.radius for r in rocks):
                shot.life = 0
                self.fx.impact(shot.pos, (190, 165, 135), .7)
        self.projectiles = [p for p in self.projectiles if p.life > 0]
        self.wing_shots = [record for record in self.wing_shots if record[0].life > 0]
        for rock in rocks:
            for item in self.loot:     # Loot inside a rock would be out of reach.
                moved = push_out(item.pos, item.vel, LOOT_RADIUS, rock, dt)
                if moved:
                    item.pos, item.vel = moved[0], moved[1]
            for ship in [*self.enemies, *(s for _, s in self.active_wingmen())]:
                moved = push_out(ship.pos, ship.vel, SHIP_RADIUS, rock, dt)
                if moved:
                    ship.pos, ship.vel = moved[0], moved[1]
            moved = push_out(self.player.pos, self.player.vel, SHIP_RADIUS, rock, dt)
            if moved:
                self.player.pos, self.player.vel, speed = moved
                self.crash(speed)

    def crash(self, speed):
        if speed <= CRASH_SPEED or self.crash_pause > 0:
            return
        self.crash_pause = CRASH_PAUSE
        actual = self.player.take_damage((speed - CRASH_SPEED) * CRASH_DAMAGE)
        self.log_hurt('collision', actual)
        self.fx.impact(self.player.pos, (190, 165, 135), 1.4)
        self.play_sound('impact', self.player.pos)
        self.show_player_damage(actual, .9)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw_rocks(self):
        for rock in self.rocks():
            screen = rock.pos - self.camera
            if -120 < screen.x < 1400 and -120 < screen.y < 840:
                art = rotate_artwork(self.assets.rocks[rock.radius], round(math.degrees(rock.phase + self.play_seconds * rock.spin * 1.5) / 3) * 3)
                self.screen.blit(art, art.get_rect(center=(int(screen.x), int(screen.y))))

    def draw_hazard(self):
        """The wave's tint and the pulse's ring. Both are steady, so they suit reduced flashing."""
        from game_data import TEAL
        hazard = self.hazard()
        if hazard == 'Radiation' and self.wave_phase()[0] == 'wave':
            self.screen.shade((150, 190, 40), 26)
            for shelter in self.shelters():
                draw.circle(self.screen, (150, 190, 40), shelter - self.camera, SHELTER, 2)
        elif hazard == 'Ancient Signal' and self.hazard_time > PULSE_EVERY and self.hazard_time % PULSE_EVERY < .9:
            draw.circle(self.screen, TEAL, self.player.pos - self.camera, int(self.hazard_time % PULSE_EVERY / .9 * 760) + 1, 3)

    def hazard_status(self):
        """(text, color) for the flight display: the label, or what is happening now."""
        from interface import CYAN, GREEN, RED, YELLOW
        hazard = self.hazard()
        pulled = self.gravity_status()
        if pulled:
            return pulled
        if hazard == 'Nebula' and self.unnoticed():
            return 'Nebula: hostiles have not noticed you', GREEN
        if hazard == 'Clear' and self.unnoticed():
            return 'Hostiles have not noticed you', GREEN
        if hazard == 'Radiation':
            phase, left = self.wave_phase()
            if phase != 'calm' and self.sheltered():
                return 'Radiation: you are sheltered', GREEN
            if phase == 'warning':
                return f'Radiation wave in {math.ceil(left)} s', YELLOW
            if phase == 'wave':
                return f'RADIATION WAVE: {math.ceil(left)} s left', RED
        if hazard == 'Ancient Signal' and self.pulse_in() <= PULSE_WARNING:
            return f'Signal pulse in {math.ceil(self.pulse_in())} s', YELLOW
        return hazard, CYAN

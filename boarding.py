"""Boarding: knock out a hostile's engines, then take what it carries before its crew blows it up.

A raider, drone, cult or sentinel ship with its shields down and its hull at DISABLE_HULL or less can be disabled
with Interact. That counts as destroying it in every way (contracts, score, unrest, an elite's bounty), except that
it leaves no loot. Instead it drifts, as a Hulk, for FUSE seconds, then explodes and leaves its usual wreck.

Within BOARD_RANGE you can do three jobs aboard, one at a time and in any order:

* cargo:    its loot, a little more than it would have dropped, and sometimes contraband on raiders;
* computer: research data and the place of a site you have not found, or else of a system you have not charted;
* crew:     captives (raiders and cultists only), for whom the next station you dock at pays.

Work stops when you drift out of range and goes on when you return. Bosses, story ships and civilian ships cannot be
boarded. ``self.boarding`` holds {'captives', 'worth'}; the hulks here are in ``self.hulks``. Both are saved. Hulks do
not wait for you when you jump away.
"""
from __future__ import annotations

import math

import pygame

from game_data import ENEMY_STATS, ORANGE
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from navigation import WORLD_SIZE
from objects import FloatingText, Loot
from persistence import object_data, restore_object
from rendering import draw
from reputation import FACTIONS
from smuggling_data import GOODS
from traffic_data import HUNT_TAG, civilian
from utils import clamp, rotate_sprite
from visual_fx import engine_color

Vec2 = pygame.Vector2

DISABLE_HULL, DISABLE_SHIELD = .45, .1      # A ship this weak, as shares of its hull and shields, can be disabled ...
DISABLE_RANGE = 340                         # ... from this close ...
DISABLE_ENERGY = 25                         # ... for this much energy.
MAX_HULKS = 4
FUSE = 32.0
WARNING = 6.0                               # Seconds before the explosion when the alarm sounds.
BOARD_RANGE = 170
SEEN_RANGE = 700                            # The flight display speaks of hulks within this range.
BLAST_RANGE, BLAST_DAMAGE = 230, 35
JOBS = {'cargo': 7.0, 'computer': 6.0, 'crew': 9.0}      # Seconds of work.
CREWED = ('raider', 'cult')
FAMILIES = CREWED + ('drone', 'sentinel')                # The loot tables of ships that can be boarded.
CAPTIVES = (2, 4)
BRIG = 6                                    # Captives your ship can hold.
CONTRABAND_CHANCE, CONTRABAND = .35, (2, 4)
MAX_WORTH = 10**6


class Hulk:
    """A disabled ship."""

    def __init__(self, kind='raider_scout', name='', pos=(0, 0), elite=False):
        self.kind = kind
        self.name = name
        self.pos = Vec2(pos)
        self.vel = Vec2()
        self.angle = 0.0
        self.elite = bool(elite)
        self.fuse = FUSE
        self.job = ''                             # The job under way.
        self.work = {job: 0.0 for job in JOBS}    # Seconds of work done on each.

    @property
    def family(self):
        return ENEMY_STATS[self.kind]['loot']

    def jobs(self):
        return [job for job in JOBS if job != 'crew' or self.family in CREWED]

    def done(self, job):
        return self.work[job] >= JOBS[job]


def empty_boarding():
    return {'captives': 0, 'worth': 0}


def _number(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def validate_hulk(raw):
    from game_data import ENEMY_STATS
    hulk = restore_object(Hulk(), raw)
    if hulk.kind not in ENEMY_STATS or hulk.family not in FAMILIES or not isinstance(hulk.name, str) or not 0 < len(hulk.name) <= 80 \
            or type(hulk.elite) is not bool:
        raise ValueError('Invalid disabled ship.')
    if not all(_number(v, 0, WORLD_SIZE.x) for v in hulk.pos) or not all(_number(v, -2000, 2000) for v in hulk.vel) \
            or not _number(hulk.angle, -10**6, 10**6) or not _number(hulk.fuse, 0, FUSE):
        raise ValueError('Invalid disabled ship position.')
    if not isinstance(hulk.work, dict) or set(hulk.work) != set(JOBS) or not all(_number(v, 0, JOBS[k]) for k, v in hulk.work.items()) \
            or hulk.job not in ('', *hulk.jobs()):
        raise ValueError('Invalid boarding job.')
    return hulk


def validate_boarding(raw):
    """The saved record and the disabled ships in flight."""
    if not isinstance(raw, dict) or set(raw) != {*empty_boarding(), 'hulks'} or not isinstance(raw['hulks'], list) or len(raw['hulks']) > MAX_HULKS:
        raise ValueError('Missing or invalid boarding record.')
    if type(raw['captives']) is not int or not 0 <= raw['captives'] <= 100 or type(raw['worth']) is not int or not 0 <= raw['worth'] <= MAX_WORTH \
            or bool(raw['captives']) != bool(raw['worth']):
        raise ValueError('Invalid captives.')
    hulks = [validate_hulk(h) for h in raw['hulks']]
    if sum(bool(h.job) for h in hulks) > 1:
        raise ValueError('Two boarding jobs at once.')
    return {key: raw[key] for key in empty_boarding()}, hulks


class BoardingMixin:
    def boarding_record(self):
        return {**self.boarding, 'hulks': [object_data(h) for h in self.hulks]}

    def reset_boarding(self):
        self.boarding = empty_boarding()
        self.hulks = []
        self.board_hulk = None

    # ------------------------------------------------------------------
    # Disabling
    # ------------------------------------------------------------------
    def can_disable(self, enemy):
        return (enemy.alive and not enemy.boss and not enemy.cloaked and not enemy.guarded and not civilian(enemy.kind)
                and ENEMY_STATS[enemy.kind]['loot'] in FAMILIES and enemy.speed > 0
                and enemy.hull <= enemy.hull_max * DISABLE_HULL and enemy.shield <= enemy.shield_max * DISABLE_SHIELD
                and enemy.pos.distance_to(self.player.pos) <= DISABLE_RANGE)

    def ship_to_disable(self, chosen=False):
        """The hostile Interact would disable: your target, or the nearest unless chosen is set."""
        if len(self.hulks) >= MAX_HULKS or self.first_flight_active():
            return None
        if self.target and self.target[0] == 'enemy' and self.can_disable(self.target[1]):
            return self.target[1]
        return None if chosen else min((e for e in self.enemies if self.can_disable(e)), key=lambda e: e.pos.distance_to(self.player.pos), default=None)

    def disable_ship(self, enemy):
        if not self.can_disable(enemy) or len(self.hulks) >= MAX_HULKS:
            return False
        if self.player.energy < DISABLE_ENERGY:
            self.notify(f'Disabling a ship takes {DISABLE_ENERGY} energy.', 3, YELLOW)
            return False
        self.player.energy -= DISABLE_ENERGY
        self.note_engaged(enemy)
        fight = self.join_fight()
        fight['kills'][enemy.kind] = fight['kills'].get(enemy.kind, 0) + 1
        name = enemy.name.removeprefix(HUNT_TAG)
        hulk = Hulk(enemy.kind, name, enemy.pos, enemy.elite)
        hulk.vel, hulk.angle = enemy.vel * .25, enemy.angle % 360
        self.hulks.append(hulk)
        enemy.alive = False
        if self.target and self.target[1] is enemy:
            self.target = None
        self.resolve_destroyed_hostiles(disabled=enemy)
        for spot in (enemy.pos, enemy.pos.lerp(self.player.pos, .5)):
            self.fx.impact(spot, (120, 200, 255), 1.6)
        self.play_sound('shield_hit', enemy.pos)
        self.floaters.append(FloatingText('Disabled', enemy.pos + Vec2(-30, -44), CYAN, 1.4))
        self.notify(f'{name} disabled. It explodes in {FUSE:.0f} seconds: fly within {BOARD_RANGE} m to board it.', 5, CYAN)
        return True

    # ------------------------------------------------------------------
    # Aboard
    # ------------------------------------------------------------------
    def hulk_in_reach(self):
        """The nearest disabled ship you can board and still have work on."""
        near = [h for h in self.hulks if h.pos.distance_to(self.player.pos) <= BOARD_RANGE and self.open_jobs(h)]
        return min(near, key=lambda h: h.pos.distance_to(self.player.pos), default=None)

    def open_jobs(self, hulk):
        return [job for job in hulk.jobs() if not hulk.done(job) and (job != 'crew' or self.brig_room() > 0)]

    def module_sum(self, trait):
        from fitting import fitted_items
        return sum(item.get(trait, 0) for item in fitted_items(self.player, self.catalog['modules']))

    def brig_room(self):
        return max(0, BRIG + self.module_sum('brig') - self.boarding['captives'])

    def job_seconds(self, hulk, job):
        return (JOBS[job] - hulk.work[job]) / (1 + self.module_sum('boarding_speed'))

    def open_boarding(self, hulk):
        self.board_hulk = hulk
        self.stop_extraction()
        self.open_menu('board')

    def start_job(self, hulk, job):
        if hulk not in self.hulks or job not in self.open_jobs(hulk):
            return False
        for other in self.hulks:
            other.job = ''
        hulk.job = job
        self.open_menu('flight')
        return True

    def update_boarding(self, dt):
        """Every flight frame: disabled ships drift, are worked on and blow up."""
        for hulk in list(self.hulks):
            hulk.pos += hulk.vel * dt
            hulk.vel *= max(0.0, 1 - .4 * dt)
            hulk.pos.update(clamp(hulk.pos.x, 40, WORLD_SIZE.x - 40), clamp(hulk.pos.y, 40, WORLD_SIZE.y - 40))
            hulk.angle = (hulk.angle + 7 * dt) % 360
            if hulk.job and hulk.pos.distance_to(self.player.pos) <= BOARD_RANGE:
                job = hulk.job
                hulk.work[job] = min(JOBS[job], hulk.work[job] + dt * (1 + self.module_sum('boarding_speed')))
                if hulk.done(job):
                    hulk.job = ''
                    self.finish_job(hulk, job)
            before, hulk.fuse = hulk.fuse, max(0.0, hulk.fuse - dt)
            if before > WARNING >= hulk.fuse and hulk.pos.distance_to(self.player.pos) <= SEEN_RANGE:
                self.play_sound('alarm')
                self.notify(f'The {hulk.name} is about to blow up. Get {BLAST_RANGE} m away!', WARNING, RED)
            if hulk.fuse <= 0:
                self.scuttle(hulk)

    def finish_job(self, hulk, job):
        if sum(hulk.done(j) for j in hulk.jobs()) == 1:
            self.record_stat('boarded')
        self.play_sound('reward')
        text = {'cargo': self.take_cargo, 'computer': self.take_data, 'crew': self.take_crew}[job](hulk)
        self.notify(text + (' Press Interact for the next job.' if self.open_jobs(hulk) else ' Nothing else to do here: get clear.'), 5, GREEN)

    def take_cargo(self, hulk):
        self.spawn_loot_bundle(hulk.pos, hulk.family, self.systems[self.current_system].difficulty, 1 + 2 * hulk.elite)
        rng = self.traffic_rng
        if hulk.family == 'raider' and rng.random() < CONTRABAND_CHANCE:
            good = rng.choice(sorted(GOODS))
            self.loot.append(Loot(good, rng.randint(*CONTRABAND), Vec2(hulk.pos), 'rare', Vec2(40, 0).rotate(rng.uniform(0, 360))))
            return f'Its cargo is adrift, with some {GOODS[good]["name"].lower()}.'
        return 'Its cargo is adrift.'

    def take_data(self, hulk):
        data = 2 + self.systems[self.current_system].difficulty + 2 * hulk.elite
        poi = self.mark_hidden_site()
        found = f', and a site: {poi.name}, {self.bearing_to(poi.pos)}' if poi else ''
        if poi is None:
            here = self.systems[self.current_system]
            unknown = [s for s in self.systems if not s.discovered]
            if unknown:
                system = min(unknown, key=lambda s: math.hypot(s.x - here.x, s.y - here.y))
                system.discovered = True
                found = f', and a course to {system.name}'
        self.player.inventory['research_data'] = self.player.inventory.get('research_data', 0) + data
        return f'Its computer holds {data} research data{found}.'

    def take_crew(self, hulk):
        count = min(self.brig_room(), self.traffic_rng.randint(*CAPTIVES) + 2 * hulk.elite)
        self.boarding['captives'] += count
        self.boarding['worth'] += count * (25 + 15 * self.systems[self.current_system].difficulty)
        return f'{count} captives aboard. Any station pays for them.'

    def scuttle(self, hulk):
        self.hulks.remove(hulk)
        self.fx.explosion(hulk.pos, 46, engine_color(hulk.kind))
        self.play_sound('explosion', hulk.pos)
        self.salvage_wreck(hulk.pos, hulk.name, hulk.family)
        if self.player.hull > 0 and hulk.pos.distance_to(self.player.pos) <= BLAST_RANGE:
            actual = self.take_hostile_damage(BLAST_DAMAGE)
            self.log_hurt('blast', actual)
            self.show_player_damage(actual, 1.0)

    def hand_over_captives(self):
        """On docking: the station pays for your captives."""
        count, worth = self.boarding['captives'], self.boarding['worth']
        if not count:
            return
        self.boarding = empty_boarding()
        self.player.credits += worth
        self.record_stat('credits_earned', worth)
        faction = self.station_faction()
        self.change_reputation(faction, 1 + count // 3, f'Handed over {count} captives')
        self.play_sound('reward')
        self.notify(f'{FACTIONS[faction]["name"]} takes your {count} captives and pays {worth} credits.', 6, GREEN)

    def boarding_player_lost(self):
        for hulk in self.hulks:
            hulk.job = ''
        if self.boarding['captives']:
            self.boarding = empty_boarding()
            self.notify('Your captives escaped when your ship was lost.', 6, YELLOW)

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def boarding_line(self):
        """What the flight display says about disabled ships and about disabling your target."""
        key = pygame.key.name(self.settings['bindings']['Interact']).upper()
        busy = next((h for h in self.hulks if h.job), None)
        if busy:
            share = f'{busy.name}: {busy.job} {busy.work[busy.job] / JOBS[busy.job]:.0%}, explodes in {math.ceil(busy.fuse)} s'
            return share if busy.pos.distance_to(self.player.pos) <= BOARD_RANGE else share + ' | Too far'
        hulk = self.hulk_in_reach()
        if hulk:
            return f'[{key}] Board the {hulk.name}, explodes in {math.ceil(hulk.fuse)} s'
        weak = self.ship_to_disable(chosen=True)
        if weak:
            return self.disable_line(weak)
        near = min((h for h in self.hulks if self.open_jobs(h)), key=lambda h: h.pos.distance_to(self.player.pos), default=None)
        if near and near.pos.distance_to(self.player.pos) <= SEEN_RANGE:
            return f'{near.name}: disabled, {int(near.pos.distance_to(self.player.pos))} m away, explodes in {math.ceil(near.fuse)} s'
        return ''

    def disable_line(self, enemy):
        return f'[{pygame.key.name(self.settings["bindings"]["Interact"]).upper()}] Disable the {enemy.name.removeprefix(HUNT_TAG)}'

    def draw_hulks(self):
        for hulk in self.hulks:
            at = hulk.pos - self.camera
            if not (-120 <= at.x <= self.screen.get_width() + 120 and -120 <= at.y <= self.screen.get_height() + 120):
                continue
            if hulk.job and hulk.pos.distance_to(self.player.pos) <= BOARD_RANGE:
                draw.line(self.screen, CYAN, self.player.pos - self.camera, at, 2)
            sprite = rotate_sprite(self.assets.enemies[hulk.kind], hulk.angle).copy()
            sprite.fill((120, 128, 145), special_flags=pygame.BLEND_RGB_MULT)
            self.screen.blit(sprite, sprite.get_rect(center=at))
            danger = hulk.fuse <= WARNING
            if danger:
                draw.circle(self.screen, RED, at, BLAST_RANGE, 1)
            elif self.open_jobs(hulk):
                draw.circle(self.screen, (70, 110, 140), at, BOARD_RANGE, 1)
            if not self.settings['reduce_flashes'] and self.fx.rng.random() < .06:
                self.fx.impact(hulk.pos + Vec2(self.fx.rng.uniform(-16, 16), self.fx.rng.uniform(-16, 16)), (150, 210, 255), .5)
            if hulk.job:
                bar = pygame.Rect(round(at.x) - 34, round(at.y) - 48, 68, 6)
                draw.rect(self.screen, CARD, bar, border_radius=3)
                draw.rect(self.screen, GREEN, (bar.x, bar.y, max(1, round(bar.w * hulk.work[hulk.job] / JOBS[hulk.job])), bar.h), border_radius=3)
            label = self.small.render(f'{hulk.name} / {math.ceil(hulk.fuse)} s', True, RED if danger else ORANGE)
            self.screen.blit(label, (round(at.x - label.get_width() / 2), round(at.y + 38)))

    def menu_board(self):
        hulk = self.board_hulk
        if hulk is None or hulk not in self.hulks:
            self.page_panel('Boarding', 'That ship is gone.')
            self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
            return
        self.page_panel(f'Board the {hulk.name}', f'It explodes in {math.ceil(hulk.fuse)} seconds of flight. This screen stops the clock.')
        draw.rect(self.screen, CARD, (76, 130, 300, 300), border_radius=10)
        art = self.assets.enemies[hulk.kind]
        art = pygame.transform.smoothscale(getattr(art, 'original', art), (260, 260))
        self.screen.blit(art, (96, 150))
        difficulty = self.systems[self.current_system].difficulty
        texts = {'cargo': ('Empty the hold', 'Everything it carries drifts free, more than it would have dropped.'),
                 'computer': ('Copy the computer', 'Research data, and the way to a site or system you have not found.'),
                 'crew': ('Capture the crew', f'{25 + 15 * difficulty} credits a head at any station. You have room for {self.brig_room()}.')}
        for i, (job, (label, detail)) in enumerate(texts.items()):
            y = 130 + i * 104
            if job not in hulk.jobs():
                label, detail = 'No crew', 'Machines fly this ship.'
            elif hulk.done(job):
                label += ': done'
            else:
                label += f' ({self.job_seconds(hulk, job):.0f} s)'
                if job == 'crew' and not self.brig_room():
                    detail = 'Your brig is full. Dock at a station to hand your captives over.'
            self.button((396, y, 802, 50), label, lambda j=job: self.start_job(hulk, j), enabled=job in self.open_jobs(hulk), accent=job == hulk.job)
            self.text(detail, 412, y + 57, 780, DIM, self.small)
        left = sum(self.job_seconds(hulk, job) for job in self.open_jobs(hulk))
        self.text(f'Everything here takes {left:.0f} more seconds.' + (' There is no time for all of it.' if left > hulk.fuse else ''),
                  396, 446, 802, YELLOW if left > hulk.fuse else WHITE, self.small)
        self.text(f'Stay within {BOARD_RANGE} m while you work. When it explodes, be {BLAST_RANGE} m away. '
                  f'Captives aboard: {self.boarding["captives"]}.', 396, 480, 802, DIM, self.small, 2)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)

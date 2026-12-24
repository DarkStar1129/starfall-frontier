"""Mystery signals: rare finds in space with a choice to make and consequences that last.

A few jumps apart, an unknown signal turns up in the system you arrive in. Fly to it and press Interact to see what it
is, scan it for a clue if you like, and choose. Some of it happens at once, some comes back to you jumps later, and
some stays: see MARKS in signal_data.py, which holds every event.

Saved state: ``self.mystery`` (see empty_mystery). Everything random here has its own random numbers.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from rendering import draw
from reputation import FACTIONS
from signal_data import CULTISTS, ECHOES, EVENTS, MARKS, RAIDERS
from utils import clamp

Vec2 = pygame.Vector2

FIRST, GAP = 4, (6, 9)           # Jumps before the first signal, and between them.
REACH = 220
FAR = (900, 1500)                # From the middle of the system.
SCAN_ENERGY = 40
VIOLET = (200, 150, 255)
SQUAD_TAG = 'Avenger: '
SQUAD_DELAY, SQUAD_NEAR = 9.0, (650, 800)
HUNT_GAP = 5                     # Jumps between attacks for a grudge or the relic.
RELIC_DATA = 3
REPAIR_RATE, REPAIR_SHARE = 1.2, .6
HEALER_FARE = 1.15
SAVED_HULL = .4
SAVED_SHIELD = 2.5               # Seconds in which nothing can hurt the ship after that.


def empty_mystery():
    """signal: {'event', 'pos', 'honest', 'scanned'} or None; next: the jump from which another may come; seen: events so far;
    echoes: [[jump, key]]; marks: {name: strength}; hunt: the jump of the next attack; squad: 'ambush', 'grudge' or 'relic' while one is here."""
    return {'signal': None, 'next': FIRST, 'seen': [], 'echoes': [], 'marks': {}, 'hunt': 0, 'squad': ''}


def validate_mystery(raw):
    if not isinstance(raw, dict) or set(raw) != set(empty_mystery()):
        raise ValueError('Missing or invalid mystery signals.')
    if any(type(raw[k]) is not int or not 0 <= raw[k] <= 10 ** 9 + 100 for k in ('next', 'hunt')) or type(raw['squad']) is not str \
            or raw['squad'] not in ('', 'ambush', 'grudge', 'relic'):
        raise ValueError('Invalid signal times.')
    if not isinstance(raw['seen'], list) or any(type(e) is not str or e not in EVENTS for e in raw['seen']) or len(set(raw['seen'])) != len(raw['seen']):
        raise ValueError('Invalid signal history.')
    if not isinstance(raw['echoes'], list) or len(raw['echoes']) > len(ECHOES) or any(
            not isinstance(e, list) or len(e) != 2 or type(e[0]) is not int or not 0 <= e[0] <= 10 ** 9 + 100 or type(e[1]) is not str or e[1] not in ECHOES
            for e in raw['echoes']):
        raise ValueError('Invalid signal consequences.')
    if not isinstance(raw['marks'], dict) or any(m not in MARKS or type(n) is not int or not 1 <= n <= 5 for m, n in raw['marks'].items()):
        raise ValueError('Invalid lasting consequences.')
    signal = raw['signal']
    if signal is not None:
        if not isinstance(signal, dict) or set(signal) != {'event', 'pos', 'honest', 'scanned'} or type(signal['event']) is not str \
                or signal['event'] not in raw['seen'] or type(signal['honest']) is not bool or type(signal['scanned']) is not bool:
            raise ValueError('Invalid signal.')
        if not isinstance(signal['pos'], list) or len(signal['pos']) != 2 or not all(
                type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 10 ** 5 for v in signal['pos']):
            raise ValueError('Invalid signal position.')
    return copy.deepcopy(raw)


def effect_text(effect):
    """An effect in a few words, or '' when it is a surprise."""
    kind = effect[0]
    if kind == 'credits':
        return f'{effect[1]:+,} credits'
    if kind == 'item':
        return f'{effect[2]} {effect[1].replace("_", " ")} adrift'
    if kind == 'stand':
        return f'{FACTIONS[effect[1]]["name"]} {effect[2]:+d}'
    if kind == 'hurt':
        return 'hull damaged'
    if kind == 'mark':
        return f'{MARKS[effect[1]][0]}: {MARKS[effect[1]][1]}'
    return ''


class MysteryMixin:
    def setup_mystery(self):
        self.mystery = empty_mystery()
        self.mystery_result = None       # (title, text, [effects in words]) on the screen after a choice.
        self.mystery_return = 'station'
        self.squad_delay = SQUAD_DELAY

    def mark(self, name):
        return self.mystery['marks'].get(name, 0)

    # ------------------------------------------------------------------
    # Arriving and leaving
    # ------------------------------------------------------------------
    def leave_signal(self):
        """Before you jump: no answer is an answer, and attackers lose you."""
        signal = self.mystery['signal']
        if signal:
            choices = EVENTS[signal['event']]['choices']
            self.apply_outcome(self.outcome_of(choices[-1]), quiet=True)
            self.mystery['signal'] = None
        if self.mystery['squad']:
            self.enemies = [e for e in self.enemies if not e.name.startswith(SQUAD_TAG)]
            self.mystery['squad'] = ''

    def tick_mystery(self):
        """At the end of every jump, with the new system in place."""
        jumps, state = self.sector_activity['jumps'], self.mystery
        self.squad_delay = SQUAD_DELAY
        for echo in [e for e in state['echoes'] if e[0] <= jumps]:
            state['echoes'].remove(echo)
            text, effects = ECHOES[echo[1]]
            self.apply_outcome((text, effects))
            words = '. '.join(w for w in (effect_text(e) for e in effects if e[0] != 'mark') if w)
            self.notify(text + (f' ({words})' if words else ''), 10, VIOLET)
        if self.mark('relic'):
            self.player.inventory['research_data'] = self.player.inventory.get('research_data', 0) + RELIC_DATA
        if self.mark('navigator'):
            poi = self.mark_hidden_site()
            if poi:
                self.notify(f'The ship\'s mind: "There is something {self.bearing_to(poi.pos)}. I marked {poi.name}."', 5, VIOLET)
        if jumps >= state['next'] and not self.first_flight_active():
            self.place_signal(jumps)

    def place_signal(self, jumps):
        state = self.mystery
        rng = random.Random(f'{self.session_id}:signal:{len(state["seen"])}')
        fresh = [e for e in EVENTS if e not in state['seen']]
        if not fresh:
            return
        event = rng.choice(fresh)
        state['next'] = jumps + rng.randint(*GAP)
        state['seen'].append(event)
        state['signal'] = {'event': event, 'pos': self.signal_spot(rng), 'honest': rng.random() < EVENTS[event]['honest'], 'scanned': False}
        self.play_sound('scan')
        self.notify(f'Unknown signal {self.bearing_to(Vec2(state["signal"]["pos"]))}. It is gone once you leave this system.', 8, VIOLET)
        if self.waypoint is None:
            self.set_waypoint('Unknown signal', Vec2(state['signal']['pos']))

    def signal_spot(self, rng):
        """Somewhere clear of the sites here."""
        from game_data import WORLD_H, WORLD_W
        centre = Vec2(WORLD_W / 2, WORLD_H / 2)
        spots = [centre + Vec2(rng.uniform(*FAR), 0).rotate(rng.uniform(0, 360)) for _ in range(12)]
        spot = max(spots, key=lambda s: min([400.0] + [s.distance_to(p.pos) for p in self.pois]))
        return [round(clamp(spot.x, 150, WORLD_W - 150), 1), round(clamp(spot.y, 150, WORLD_H - 150), 1)]

    def near_signal(self):
        signal = self.mystery['signal']
        return bool(signal) and self.player.pos.distance_to(signal['pos']) <= REACH

    # ------------------------------------------------------------------
    # Choosing
    # ------------------------------------------------------------------
    def scan_signal(self):
        signal = self.mystery['signal']
        if not signal or signal['scanned'] or self.player.energy < SCAN_ENERGY:
            return False
        self.player.energy -= SCAN_ENERGY
        signal['scanned'] = True
        self.play_sound('scan')
        return True

    def outcome_of(self, choice):
        return choice['good'] if self.mystery['signal']['honest'] else choice.get('bad', choice['good'])

    def choose_signal(self, index):
        signal = self.mystery['signal']
        if not signal or not 0 <= index < len(EVENTS[signal['event']]['choices']):
            return False
        event = EVENTS[signal['event']]
        choice = event['choices'][index]
        if self.player.credits < choice.get('cost', 0):
            return False
        self.player.credits -= choice.get('cost', 0)
        outcome = self.outcome_of(choice)
        pos = signal['pos']
        self.mystery['signal'] = None
        if self.waypoint and [self.waypoint['x'], self.waypoint['y']] == pos:
            self.clear_waypoint()
        self.apply_outcome(outcome)
        self.write_log('story', f'{event["title"]}: {choice["label"].split(" (")[0].lower()}. {outcome[0]}')
        self.mystery_result = (event['title'], outcome[0], [w for w in map(effect_text, outcome[1]) if w])
        self.check_achievements()
        return True

    def apply_outcome(self, outcome, quiet=False):
        jumps, state = self.sector_activity['jumps'], self.mystery
        for effect in outcome[1]:
            kind = effect[0]
            if kind == 'credits':
                amount = max(-self.player.credits, effect[1])
                self.player.credits += amount
                if amount > 0:
                    self.record_stat('credits_earned', amount, check=False)
            elif kind == 'item':
                self.spill_cargo(self.player.pos, effect[1], effect[2])
            elif kind == 'stand':
                self.change_reputation(effect[1], effect[2], 'Mystery signal')
            elif kind == 'hurt':
                self.player.hull = max(1.0, self.player.hull - self.player.stats['hull_max'] * effect[1])
                self.play_sound('explosion')
            elif kind == 'echo':
                state['echoes'].append([jumps + effect[1], effect[2]])
            elif kind == 'mark':
                state['marks'][effect[1]] = effect[2]
                if effect[1] in ('grudge', 'relic'):
                    state['hunt'] = jumps + HUNT_GAP - 2
            elif kind == 'unmark':
                state['marks'].pop(effect[1], None)
            elif kind == 'ambush' and not quiet:
                self.send_squad('ambush', effect[1])

    # ------------------------------------------------------------------
    # In flight
    # ------------------------------------------------------------------
    def squad(self):
        return [e for e in self.enemies if e.alive and e.name.startswith(SQUAD_TAG)]

    def send_squad(self, why, kinds):
        from game_data import ENEMY_STATS, WORLD_H, WORLD_W
        system = self.systems[self.current_system]
        rng = random.Random(f'{self.session_id}:squad:{self.sector_activity["jumps"]}')
        heading = rng.uniform(0, 360)
        for i, kind in enumerate(kinds):
            spot = self.player.pos + Vec2(rng.uniform(*SQUAD_NEAR), 0).rotate(heading + i * 120)
            spot.update(clamp(spot.x, 60, WORLD_W - 60), clamp(spot.y, 60, WORLD_H - 60))
            self.spawn_enemy(kind, spot, max(1, system.difficulty), elite=False)
            self.enemies[-1].name = SQUAD_TAG + ENEMY_STATS[kind]['name']
        self.mystery['squad'] = why
        self.play_sound('alarm')

    def update_mystery(self, dt):
        state = self.mystery
        if state['squad'] and not self.squad():
            self.squad_beaten(state)
        why = 'grudge' if self.mark('grudge') else 'relic' if self.mark('relic') else ''
        if why and not state['squad'] and self.sector_activity['jumps'] >= state['hunt']:
            self.squad_delay = max(0.0, self.squad_delay - dt)
            if self.squad_delay <= 0 and not self.busy_skies():
                state['hunt'] = self.sector_activity['jumps'] + HUNT_GAP
                self.squad_delay = SQUAD_DELAY
                self.send_squad(why, RAIDERS if why == 'grudge' else CULTISTS)
                self.notify('Raiders with a grudge have found you!' if why == 'grudge' else 'Cultists have followed the song of the relic!', 6, RED)
        limit = self.player.stats['hull_max'] * REPAIR_SHARE
        if self.mark('engineer') and self.player.hull < limit and self.player.hull < self.repair_limit() \
                and not any(e.alive and e.pos.distance_to(self.player.pos) < 900 for e in self.enemies):
            self.player.hull = min(limit, self.repair_limit(), self.player.hull + REPAIR_RATE * dt)

    def squad_beaten(self, state):
        why, state['squad'] = state['squad'], ''
        if why == 'grudge' and self.mark('grudge'):
            state['marks']['grudge'] -= 1
            if not state['marks']['grudge']:
                del state['marks']['grudge']
            self.notify('The raiders have had enough of you. The grudge is settled.' if not self.mark('grudge') else
                        'You beat them off. They will try once more.', 6, GREEN)

    def second_chance(self):
        """The recording: the ship that would be lost survives, once."""
        if not self.mark('foresight'):
            return False
        del self.mystery['marks']['foresight']
        self.player.hull = max(1.0, self.repair_limit() * SAVED_HULL)
        self.player.shield = self.player.stats['shield_max']
        self.player.dead_timer, self.player.recovery_timer = 0.0, SAVED_SHIELD
        self.projectiles = [p for p in self.projectiles if p.owner == 'player']
        self.fx.arrival(self.player.pos)
        self.play_sound('reward')
        self.write_log('story', 'Turned the way the recording said, and lived.')
        self.notify('You have heard this moment before. You turn the other way, and live.', 8, VIOLET)
        return True

    def signal_prompt(self):
        key = pygame.key.name(self.settings['bindings']['Interact']).upper()
        return f'[{key}] Look at the signal' if self.near_signal() else ''

    def signal_line(self):
        signal = self.mystery['signal']
        return f'Unknown signal {self.bearing_to(Vec2(signal["pos"]))}' if signal else ''

    def draw_signal(self):
        signal = self.mystery['signal']
        if not signal:
            return
        screen = Vec2(signal['pos']) - self.camera
        width, height = self.screen.get_size()
        if not (-120 <= screen.x <= width + 120 and -120 <= screen.y <= height + 120):
            return
        beat = 0 if self.settings['reduce_flashes'] else self.fx.time * .5 % 1
        for i in range(3):
            share = (beat + i / 3) % 1
            draw.circle(self.screen, tuple(round(c * (1 - share * .75)) for c in VIOLET), screen, round(16 + 58 * share), 2)
        draw.polygon(self.screen, VIOLET, [screen + Vec2(0, -13), screen + Vec2(9, 0), screen + Vec2(0, 13), screen + Vec2(-9, 0)])
        label = self.small.render('Unknown signal', True, VIOLET)
        self.screen.blit(label, (int(screen.x - label.get_width() / 2), int(screen.y + 82)))

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_signal(self):
        """The signal beside you, or from a station what past signals have left you with."""
        self.mystery_return = 'station' if self.docked else 'flight'
        self.mystery_result = None
        if not self.docked:
            self.stop_extraction()
            self.cancel_maneuver()
            self.player.vel = Vec2()
        self.open_menu('mystery')

    def menu_mystery(self):
        if self.mystery_result:
            self.draw_signal_result()
        elif self.mystery['signal'] and not self.docked:
            self.draw_signal_choice()
        else:
            self.draw_consequences()

    def draw_signal_choice(self):
        signal = self.mystery['signal']
        event = EVENTS[signal['event']]
        self.page_panel(event['title'], 'What you decide here can come back to you later.')
        draw.rect(self.screen, CARD, (76, 130, 1122, 112), border_radius=10)
        self.text(event['text'], 96, 146, 1082, WHITE, lines=3)
        clue = event['scan'][0 if signal['honest'] else 1] if signal['scanned'] else ''
        draw.rect(self.screen, CARD, (76, 256, 1122, 74), border_radius=10)
        if clue:
            self.text('Scan: ' + clue, 96, 268, 1082, VIOLET, self.small, 2)
        else:
            self.text('A close scan may tell you more.', 96, 280, 640, DIM, self.small)
            self.button((820, 272, 362, 42), f'Scan it ({SCAN_ENERGY} energy)', self.scan_signal, enabled=self.player.energy >= SCAN_ENERGY)
        for i, choice in enumerate(event['choices']):
            self.button((76, 350 + i * 68, 1122, 56), choice['label'], lambda n=i: self.choose_signal(n), enabled=self.player.credits >= choice.get('cost', 0))
        self.button((76, 604, 300, 44), 'Decide later [Esc]', self.back)
        self.text('Jumping away without an answer counts as the last choice.', 396, 614, 800, DIM, self.small)

    def draw_signal_result(self):
        title, text, words = self.mystery_result
        self.page_panel(title, 'What came of it')
        draw.rect(self.screen, CARD, (76, 130, 1122, 420), border_radius=10)
        self.text(text, 96, 150, 1082, WHITE, lines=3)
        for i, line in enumerate(words):
            self.text(line, 96, 262 + i * 58, 1082, CYAN, self.small, 2)
        self.button((76, 604, 300, 44), 'Continue [Esc]', self.back, accent=True)

    def draw_consequences(self):
        state = self.mystery
        self.page_panel('Mystery signals', f'{len(state["seen"])} of {len(EVENTS)} found in this campaign')
        marks = list(state['marks'])
        if not marks:
            self.text('Now and then an unknown signal turns up where you arrive. Fly to it and choose what to do. '
                      'What stays with you is listed here.', 80, 140, 1100, DIM, self.small, 3)
        for i, name in enumerate(marks):
            x, y = 76 + i % 2 * 566, 130 + i // 2 * 112
            draw.rect(self.screen, CARD, (x, y, 554, 100), border_radius=10)
            title, text = MARKS[name]
            self.text(title + (f' ({state["marks"][name]} more attacks)' if name == 'grudge' else ''), x + 16, y + 8, 522, RED if name == 'grudge' else VIOLET)
            self.text(text, x + 16, y + 42, 522, WHITE, self.small, 2)
        if state['echoes']:
            self.text('You have a feeling that something is still to come.', 80, 540, 1100, YELLOW, self.small)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)

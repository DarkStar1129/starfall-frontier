"""Guided first flight: a short checklist that teaches a new pilot the opening loop.

New campaigns can start with it switched on (the New game screen has a toggle).
It shows one goal at a time in the objective card: fly, stop, scan, reach the ship
log near Vesper-9, recover it, dock, and take a contract. Each goal is checked from
the game state, so it advances however the player gets there. Finishing pays a small
flight-school bonus; it can be skipped at any time from the card or the pause menu.

The state is saved with the campaign under "first_flight" (save format 22). Older
saves load with it off, so existing campaigns never see it.
"""
import copy

import pygame

from interface import CARD as CARD_COLOR, CYAN, DIM, EDGE, GREEN, PANEL, WHITE
from rendering import draw

STATES = ('off', 'active', 'done', 'skipped')
COMPLETION_BONUS = 100
LEAVE_DISTANCE = 450      # metres from the station: the start position is 180 m out
STOPPED_SPEED = 15        # m/s
CARD = pygame.Rect(16, 520, 520, 122)
SKIP_RECT = pygame.Rect(CARD.right - 104, CARD.y + 6, 92, 26)   # clicks routed in flight_hud
# (key, title, instruction). {Name} fields are filled with the player's own bindings.
STEPS = (
    ('fly', 'Take the controls',
     'Fly with {Move up}{Move left}{Move down}{Move right} or the arrow keys and aim with the mouse. Fly '
     f'{LEAVE_DISTANCE} m from the station.'),
    ('stop', 'Come to a stop',
     'Press {Stop ship} to brake until the ship is still. You drift slowly if you just let go.'),
    ('scan', 'Pulse the scanner',
     'Press {Scan}. The pulse reveals sites, resource deposits and hostiles around you.'),
    ('reach_log', 'Find the ship log',
     'Press {Navigation}, open Discoveries and pick the ship log: Approach flies you there. Stop beside it.'),
    ('recover_log', 'Recover the log',
     'Press {Scan} near the log to decode it, then {Interact}, and choose Recover record and sample.'),
    ('dock', 'Dock at the station',
     'Press {Return beacon} for a waypoint home, fly back, and press {Interact} beside the station to dock.'),
    ('contract', 'Take a contract',
     'Open the Mission board and accept a contract, or Operation Silent Forge for your first mining and '
     'salvage tools.'),
)
# The actions the goals name. With a controller in use, buttons follow Settings > Controller >
# Remap buttons; the sticks have fixed roles.
PAD_WORDS = {'Move up': 'the left stick', 'Move left': '', 'Move down': '', 'Move right': '',
             'Stop ship': None, 'Scan': None, 'Navigation': None, 'Interact': None, 'Return beacon': None}


def empty_first_flight(active=False):
    return {'state': 'active' if active else 'off', 'step': 0}


def validate_first_flight(raw):
    if (not isinstance(raw, dict) or set(raw) != {'state', 'step'} or raw['state'] not in STATES
            or type(raw['step']) is not int or not 0 <= raw['step'] <= len(STEPS)):
        raise ValueError('Missing or invalid first-flight progress.')
    if raw['state'] == 'active' and raw['step'] >= len(STEPS):
        raise ValueError('Invalid first-flight progress.')
    return copy.deepcopy(raw)


class FirstFlightMixin:
    def first_flight_active(self):
        return self.first_flight['state'] == 'active'

    def first_flight_key(self, action):
        if getattr(self, 'pad_active', False):
            if PAD_WORDS.get(action) is not None:
                return PAD_WORDS[action]
            button = self.pad_button_name(action)
            if button:
                return button
        name = pygame.key.name(self.settings['bindings'][action]).upper()
        return name if action in ('Move up', 'Move left', 'Move down', 'Move right') else f'[{name}]'

    def first_flight_step(self):
        """(number, title, instruction) of the current goal, or None when not running."""
        if not self.first_flight_active():
            return None
        step = self.first_flight['step']
        _, title, text = STEPS[step]
        names = {action: self.first_flight_key(action) for action in PAD_WORDS}
        if getattr(self, 'pad_active', False) and step == 0:
            text = f'Fly with the left stick and aim with the right stick. Fly {LEAVE_DISTANCE} m from the station.'
        return step + 1, title, text.format_map(names)

    def first_flight_log(self):
        """The discovery site the log goals point at: the nearest ship log in this system."""
        logs = [p for p in self.pois if p.discovery_id and p.type == 'Ship Log']
        return min(logs, key=lambda p: p.pos.distance_to(self.player.pos)) if logs else None

    def first_flight_goal_met(self, key):
        p = self.player
        home = self.systems[self.current_system].has_station
        if key == 'fly':
            return not self.docked and home and p.pos.distance_to(self.station_pos) >= LEAVE_DISTANCE
        if key == 'stop':
            return not self.docked and p.vel.length() < STOPPED_SPEED
        if key == 'scan':
            return getattr(self, 'first_flight_scanned', False)
        if key == 'reach_log':
            log = self.first_flight_log()
            return log is not None and (log.resolved or p.pos.distance_to(log.pos) < log.radius + 75)
        if key == 'recover_log':
            return bool(self.exploration['journal'])
        if key == 'dock':
            return self.at_fitting_station()
        if key == 'contract':
            return self.expedition['stage'] > 0 or any(m.active for m in self.missions)
        return False

    def note_first_flight(self, event):
        """Actions the state cannot show afterwards (a scanner pulse)."""
        if event == 'scan' and self.first_flight_active() and STEPS[self.first_flight['step']][0] == 'scan':
            self.first_flight_scanned = True

    def tick_first_flight(self):
        if not self.first_flight_active() or not getattr(self, 'session_active', False) or self.player.hull <= 0:
            return
        advanced = False
        while self.first_flight_active() and self.first_flight_goal_met(STEPS[self.first_flight['step']][0]):
            self.first_flight['step'] += 1
            self.first_flight_scanned = False
            advanced = True
            if self.first_flight['step'] >= len(STEPS):
                self.finish_first_flight()
                return
        if advanced:
            number, title, text = self.first_flight_step()
            self.play_sound('reward')
            self.notify(f'First flight {number}/{len(STEPS)}: {title}. {text}', 7, CYAN)

    def finish_first_flight(self):
        self.first_flight = {'state': 'done', 'step': len(STEPS)}
        self.player.credits += COMPLETION_BONUS
        self.record_stat('credits_earned', COMPLETION_BONUS)
        self.play_sound('reward')
        self.notify(f'First flight complete: +{COMPLETION_BONUS} credits flight-school bonus. Help [H] and the '
                    "player's guide cover everything else.", 8, GREEN)
        self.autosave('first flight complete')

    def request_skip_first_flight(self):
        self.ask('Skip the first flight?', 'Stop the guided first flight? The goals disappear and the completion '
                 'bonus is not paid. Help and the player\'s guide still explain everything.', self.skip_first_flight)

    def skip_first_flight(self):
        if self.first_flight_active():
            self.first_flight = {'state': 'skipped', 'step': self.first_flight['step']}
            self.notify('First flight skipped.', 3, DIM)

    def draw_first_flight(self):
        """The goal card, drawn in place of the objective card while the first flight runs."""
        current = self.first_flight_step()
        if current is None:
            return False
        number, title, text = current
        rect = CARD
        draw.rect(self.screen, PANEL, rect, border_radius=8)
        draw.rect(self.screen, EDGE, rect, 1, border_radius=8)
        draw.rect(self.screen, CYAN, (rect.x + 12, rect.y, 70, 2))
        self.text(f'First flight {number}/{len(STEPS)}: {title}', rect.x + 12, rect.y + 8, 380, CYAN, self.small)
        for i in range(len(STEPS)):
            draw.rect(self.screen, GREEN if i < number - 1 else CYAN if i == number - 1 else CARD_COLOR,
                      (rect.x + 12 + i * 20, rect.y + 34, 16, 4))
        self.text(text, rect.x + 12, rect.y + 44, rect.w - 24, WHITE, self.small, 3)
        draw.rect(self.screen, CARD_COLOR, SKIP_RECT, border_radius=6)
        draw.rect(self.screen, EDGE, SKIP_RECT, 1, border_radius=6)
        self.text('Skip', SKIP_RECT.x + 10, SKIP_RECT.y + 3, SKIP_RECT.w - 14, DIM, self.small)
        return True

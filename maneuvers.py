"""Target-relative flight assistance with bounded acceleration and manual override."""
import copy
import math

import pygame
from rendering import draw
from interface import PANEL, CARD, WHITE, DIM, CYAN, YELLOW

ACCELERATION = 570.0
COMMAND_RECT = pygame.Rect(18, 179, 450, 154)
MANEUVER_ACTIONS = {'Approach', 'Orbit', 'Keep at range', 'Stop ship', 'Flight commands'}
MODE_LABELS = {'approach': 'Approach', 'orbit': 'Orbit', 'keep_range': 'Keep at range', 'stop': 'Braking'}


def limited(vector, limit):
    vector = pygame.Vector2(vector)
    if vector.length_squared() > limit * limit:
        vector.scale_to_length(limit)
    return vector


def steering_velocity(position, target_position, target_velocity, mode, distance, speed, clockwise=True):
    """Velocity guidance; Player applies the ship's ordinary acceleration limit."""
    delta = pygame.Vector2(position) - target_position
    actual = delta.length()
    outward = delta / actual if actual > .001 else pygame.Vector2(1, 0)
    error = actual - distance
    if mode == 'approach':
        error = max(0.0, error)
    closing = min(abs(error) * 1.4, math.sqrt(2 * ACCELERATION * abs(error)), speed)
    desired = pygame.Vector2(target_velocity) - outward * math.copysign(closing, error)
    if mode == 'orbit':
        # Leave acceleration available to turn rather than demanding full speed
        # on an impossibly tight circle. Join the orbit gradually from far away.
        tangent_speed = min(speed * .8, math.sqrt(ACCELERATION * distance) * .7)
        blend = max(0, 1 - abs(error) / max(distance, 100))
        desired += outward.rotate(90 if clockwise else -90) * tangent_speed * blend
    return limited(desired, speed)


def validate_maneuver(raw, target, entities, player, docked):
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {'mode', 'distance', 'clockwise'}:
        raise ValueError('Invalid flight command.')
    mode, distance = raw['mode'], raw['distance']
    if mode not in MODE_LABELS or type(raw['clockwise']) is not bool or type(distance) is not int:
        raise ValueError('Invalid flight command settings.')
    if (mode == 'stop' and distance != 0) or (mode != 'stop' and not 25 <= distance <= 1200):
        raise ValueError('Invalid flight command distance.')
    if docked or player.hull <= 0 or player.dead_timer > 0:
        raise ValueError('Disabled or docked ship has an active flight command.')
    if mode != 'stop':
        if target is None:
            raise ValueError('Flight command has no target.')
        kind = target['kind']
        if kind in ('enemy', 'loot', 'poi'):
            obj = entities[{'enemy': 'enemies', 'loot': 'loot', 'poi': 'pois'}[kind]][target['index']]
            if ((kind == 'poi' and not obj.discovered) or (kind == 'enemy' and not obj.alive)
                    or (kind == 'loot' and obj.picked)
                    or (kind in ('enemy', 'loot') and obj.pos.distance_to(player.pos) > player.stats['scan_range'] * 2)):
                raise ValueError('Flight command target is unavailable.')
    return copy.deepcopy(raw)


class ManeuverMixin:
    def reset_maneuvers(self):
        self.maneuver = None
        self.maneuver_target = None
        self.maneuver_buttons = []

    def cancel_maneuver(self, message='', brake=False):
        active = self.maneuver is not None
        self.maneuver = {'mode': 'stop', 'distance': 0, 'clockwise': True} if active and brake else None
        self.maneuver_target = None
        if active and message:
            self.notify(message, 3, YELLOW)

    def maneuver_record(self):
        if self.docked or self.player.hull <= 0 or self.player.dead_timer > 0:
            return None
        if self.maneuver and (self.maneuver['mode'] == 'stop' or
                (self.target == self.maneuver_target and self.selected_contact() is not None)):
            return copy.deepcopy(self.maneuver)
        return None

    def restore_maneuver(self, record):
        self.reset_maneuvers()
        self.maneuver = record
        if record and record['mode'] != 'stop':
            self.maneuver_target = self.target

    def approach_distance(self, contact):
        if contact.kind in ('station', 'beacon'): return 120
        if contact.kind == 'loot': return 30
        if contact.kind == 'poi': return int(contact.obj.radius + 45)
        return max(100, int(contact.obj.radius + 45))

    def start_maneuver(self, mode):
        if mode not in MODE_LABELS or self.docked or self.player.hull <= 0 or self.player.dead_timer > 0:
            self.notify('Undock with an operational ship to issue flight commands.', 3, YELLOW)
            return False
        contact = self.selected_contact()
        if mode != 'stop' and contact is None:
            self.notify('Select a known contact first: right-click or open Contacts.', 4, YELLOW)
            return False
        distance = (0 if mode == 'stop' else self.approach_distance(contact) if mode == 'approach'
                    else self.settings['orbit_distance' if mode == 'orbit' else 'keep_distance'])
        self.maneuver = {'mode': mode, 'distance': distance, 'clockwise': self.settings['orbit_clockwise']}
        self.maneuver_target = self.target if mode != 'stop' else None
        self.stop_extraction()
        self.show_map = False
        self.open_menu('flight')
        self.notify(MODE_LABELS[mode] + (f': {contact.name}.' if mode != 'stop' else ' ship.'), 3, CYAN)
        return True

    def open_flight_commands(self):
        self.show_map = False
        self.open_menu('flight_commands')

    def adjust_maneuver_distance(self, mode, step):
        key = 'orbit_distance' if mode == 'orbit' else 'keep_distance'
        self.settings[key] = max(100, min(1200, self.settings[key] + step))
        if self.maneuver and self.maneuver['mode'] == mode:
            self.maneuver['distance'] = self.settings[key]
        self.persist_preferences()

    def toggle_orbit_direction(self):
        self.settings['orbit_clockwise'] = not self.settings['orbit_clockwise']
        if self.maneuver and self.maneuver['mode'] == 'orbit':
            self.maneuver['clockwise'] = self.settings['orbit_clockwise']
        self.persist_preferences()

    def maneuver_velocity(self, dt, keys):
        if self.maneuver is None:
            return None
        manual = any(keys[k] for k in (pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d,
            pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_LSHIFT, pygame.K_RSHIFT))
        if manual:
            self.cancel_maneuver('Manual flight control.'); return None
        if self.docked or self.player.hull <= 0 or self.player.dead_timer > 0:
            self.cancel_maneuver(); return None
        contact = self.selected_contact()
        if self.maneuver['mode'] != 'stop' and (contact is None or self.target != self.maneuver_target):
            self.cancel_maneuver('Flight command cancelled: target changed or lost.', brake=True)
        if self.maneuver['mode'] == 'stop':
            if self.player.vel.length() < 2:
                self.cancel_maneuver()
            return pygame.Vector2()
        mode, distance = self.maneuver['mode'], self.maneuver['distance']
        target_velocity = getattr(contact.obj, 'vel', pygame.Vector2())
        actual = self.player.pos.distance_to(contact.pos)
        if mode == 'approach' and actual <= distance + 5 and (self.player.vel - target_velocity).length() < 8:
            self.cancel_maneuver('Approach complete. Use Interact or start extraction when ready.')
            return pygame.Vector2(target_velocity)
        desired = steering_velocity(self.player.pos, contact.pos, target_velocity, mode,
                                    distance, self.player.stats['speed'] * .965, self.maneuver['clockwise'])
        future = self.player.pos + desired * max(.2, dt)
        if not 38 <= future.x <= 5562 or not 38 <= future.y <= 5562:
            self.cancel_maneuver('Flight command stopped at the system boundary.', brake=True)
            return pygame.Vector2()
        return desired

    def route_maneuver_event(self, event):
        if self.state != 'flight':
            return False
        if event.type == pygame.KEYDOWN:
            action = next((a for a, k in self.settings['bindings'].items() if k == event.key), None)
            if not self.show_map and (action in ('Move up', 'Move down', 'Move left', 'Move right', 'Boost')
                    or event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_RSHIFT)):
                self.cancel_maneuver('Manual flight control.')
            if action in MANEUVER_ACTIONS:
                if action == 'Flight commands': self.open_flight_commands()
                else: self.start_maneuver({'Approach': 'approach', 'Orbit': 'orbit', 'Keep at range': 'keep_range', 'Stop ship': 'stop'}[action])
                return True
        if event.type == pygame.MOUSEBUTTONDOWN and not self.show_map:
            point = self.window_to_game(event.pos)
            if any(rect.collidepoint(point) for rect, action in self.maneuver_buttons):
                if event.button == 1:
                    for rect, action in self.maneuver_buttons:
                        if rect.collidepoint(point): action(); break
                self.suppress_fire = True
                return True
        return False

    def maneuver_status(self):
        record = self.maneuver
        if not record: return 'Manual flight'
        if record['mode'] == 'stop': return 'Braking to a stop'
        suffix = (' CW' if record['clockwise'] else ' CCW') if record['mode'] == 'orbit' else ''
        return f'{MODE_LABELS[record["mode"]]} / {record["distance"]} m{suffix}'

    def draw_maneuvers(self):
        self.maneuver_buttons = []
        draw.rect(self.screen, PANEL, COMMAND_RECT, border_radius=8)
        self.text('FLIGHT COMMANDS', 32, 188, 420, CYAN, self.small)
        self.text(self.maneuver_status(), 32, 214, 420, WHITE, self.small)
        contact = self.selected_contact()
        controls = [(pygame.Rect(30+i*143, 245, 132, 34), label, lambda m=mode: self.start_maneuver(m), bool(contact))
                    for i, (label, mode) in enumerate((('Approach', 'approach'), ('Orbit', 'orbit'), ('Keep range', 'keep_range')))]
        controls += [(pygame.Rect(30, 290, 204, 32), 'Stop ['+pygame.key.name(self.settings['bindings']['Stop ship']).upper()+']', lambda: self.start_maneuver('stop'), True),
                     (pygame.Rect(248, 290, 206, 32), 'Options ['+pygame.key.name(self.settings['bindings']['Flight commands']).upper()+']', self.open_flight_commands, True)]
        for rect, label, action, enabled in controls:
            draw.rect(self.screen, CARD, rect, border_radius=6)
            self.text(label, rect.x+8, rect.y+4, rect.w-16, WHITE if enabled else DIM, self.small)
            if enabled: self.maneuver_buttons.append((rect, action))

    def menu_flight_commands(self):
        contact = self.selected_contact()
        self.page_panel('Flight commands', 'Selected: '+(contact.name if contact else 'none — right-click a contact or use Choose contact below.'))
        self.text(self.maneuver_status()+' | Distances are measured between object centers.', 76, 130, 1120, CYAN, self.small)
        for index, (mode, label, description) in enumerate((
                ('approach', 'Approach', 'Fly close enough to interact, then release control. No automatic docking or mining.'),
                ('orbit', 'Orbit', 'Circle the selected target, matching its movement within your ship speed limit.'),
                ('keep_range', 'Keep at range', 'Approach or back away to hold the requested distance from the selected target.'))):
            y = 172 + index * 132
            draw.rect(self.screen, CARD, (76, y, 1122, 118), border_radius=8)
            self.text(label, 92, y+8, 350, CYAN)
            self.text(description, 92, y+43, 590, DIM, self.small, 2)
            self.button((978, y+13, 204, 42), 'Start '+label.split()[0], lambda m=mode: self.start_maneuver(m), enabled=contact is not None and not self.docked)
            if mode != 'approach':
                value = self.settings['orbit_distance' if mode == 'orbit' else 'keep_distance']
                self.text(f'{value} m', 711, y+16, 120, WHITE)
                self.button((826, y+10, 60, 40), '-', lambda m=mode: self.adjust_maneuver_distance(m, -50), enabled=value > 100)
                self.button((897, y+10, 60, 40), '+', lambda m=mode: self.adjust_maneuver_distance(m, 50), enabled=value < 1200)
            if mode == 'orbit':
                self.button((711, y+66, 471, 40), 'Clockwise' if self.settings['orbit_clockwise'] else 'Counterclockwise', self.toggle_orbit_direction)
        self.text('Move or boost: manual override | Target change/loss: brake | Menus and map: pause', 90, 581, 1100, DIM, self.small)
        self.button((76, 613, 310, 38), 'Back to flight', self.back)
        self.button((407, 613, 380, 38), 'Stop ship', lambda: self.start_maneuver('stop'))
        self.button((808, 613, 390, 38), 'Choose contact', lambda: self.open_menu('navigation'))

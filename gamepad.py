"""Gamepad support through SDL's standard controller layout (Xbox-style names).

Controller buttons are translated into the same key events the keyboard
produces, so every menu, flight action and rebinding keeps one code path:
a flight button sends the key currently bound to its action, and a menu
button sends the menu key (arrows, Enter, Esc, Page Up/Down). Sticks and
triggers are read as held state: the left stick moves the ship with analog
thrust, the right stick aims, the right trigger fires and the left trigger
boosts. Moving the mouse hands aiming back to the pointer.

Flight buttons follow settings['pad_buttons'] (Settings > Controller > Remap
buttons); Start always pauses. With the system map open, the left stick drives
a cursor that A clicks with, so waypoints and targets need no mouse.

Axis and button state comes only from events, so the game behaves the same
with no controller connected and tests can drive it with posted events.
"""
from __future__ import annotations

import pygame

from interface import CYAN, DIM, GREEN, MENU_STATES, WHITE, YELLOW
from navigation import MAP_RECT
from pad_layout import (BUTTON_IDS, BUTTON_NAMES, DEFAULT_PAD_BUTTONS, PAD_ACTIONS,
                        assign_pad_button, pad_button_for)
from rendering import draw

try:  # SDL's game controller API; missing only on unusual pygame builds.
    from pygame._sdl2 import controller as sdl_controller
except ImportError:  # pragma: no cover
    sdl_controller = None

AXIS_MAX = 32767
DEADZONES = (0.15, 0.25, 0.35)
TRIGGER_PRESS = 0.35
MENU_STICK = 0.6
REPEAT_DELAY, REPEAT_RATE = 0.4, 0.15
AIM_DISTANCE = 320
CURSOR_SPEED, PAN_SPEED = 720, 900  # Map cursor and pan, pixels a second at full tilt.
MAP_AREA = pygame.Rect(76, 128, 1120, 499)  # The map, its layer buttons and its target panel.

# Menus: button -> key.
MENU_BUTTONS = {
    pygame.CONTROLLER_BUTTON_A: pygame.K_RETURN, pygame.CONTROLLER_BUTTON_B: pygame.K_ESCAPE,
    pygame.CONTROLLER_BUTTON_START: pygame.K_ESCAPE,
    pygame.CONTROLLER_BUTTON_DPAD_UP: pygame.K_UP, pygame.CONTROLLER_BUTTON_DPAD_DOWN: pygame.K_DOWN,
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: pygame.K_PAGEUP, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: pygame.K_PAGEDOWN,
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: pygame.K_PAGEUP, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: pygame.K_PAGEDOWN,
}
HELD_AXES = {'Fire': pygame.CONTROLLER_AXIS_TRIGGERRIGHT, 'Boost': pygame.CONTROLLER_AXIS_TRIGGERLEFT}
PAD_EVENTS = (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP, pygame.CONTROLLERAXISMOTION)


def layout_rows(pad_buttons=None):
    """(control, flight, menus) rows for the settings page and the guide."""
    pad_buttons = DEFAULT_PAD_BUTTONS if pad_buttons is None else pad_buttons
    menu_names = {pygame.K_RETURN: 'Select', pygame.K_ESCAPE: 'Back', pygame.K_UP: 'Previous item',
                  pygame.K_DOWN: 'Next item', pygame.K_PAGEUP: 'Previous page', pygame.K_PAGEDOWN: 'Next page'}
    rows = [('Left stick', 'Move (analog thrust)', 'Move focus'),
            ('Right stick', 'Aim', '-'),
            ('Right trigger', 'Fire', '-'), ('Left trigger', 'Boost', '-')]
    for button in BUTTON_NAMES:
        action = 'Pause' if button == pygame.CONTROLLER_BUTTON_START else pad_buttons.get(BUTTON_IDS[button])
        name = 'Travel / sector map' if action == 'Sector map' else action or '-'
        rows.append((BUTTON_NAMES[button], name, menu_names.get(MENU_BUTTONS.get(button), '-')))
    return rows


class PadPressed:
    """Keyboard state with the keys a controller is holding added in."""
    def __init__(self, pressed, held):
        self.pressed, self.held = pressed, held

    def __getitem__(self, key):
        return key in self.held or self.pressed[key]


def key_event(key):
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode='', scancode=0, gamepad=True)


class GamepadMixin:
    def setup_gamepad(self):
        self.pad_axes = {}
        self.pad_devices = {}
        self.pad_active = False
        self.pad_aim_dir = None
        self.pad_aim_from_stick = False
        self.pad_nav = 0
        self.pad_nav_timer = 0.0
        self.pad_capture = None      # Action waiting for a button on the Remap buttons page.
        self.pad_buttons_return = 'gamepad'
        self.map_cursor = None       # Controller cursor on the open system map (game-space point).
        if sdl_controller is None:
            return
        try:
            sdl_controller.init()
        except pygame.error as exc:
            print(f'Controller support unavailable: {exc}')

    # ------------------------------------------------------------------
    # Device and axis state
    # ------------------------------------------------------------------
    def pad_axis(self, axis):
        return self.pad_axes.get(axis, 0.0)

    def pad_stick(self, x_axis, y_axis):
        """A stick as a Vec2 with the dead zone removed and the rest rescaled to 0..1."""
        vec = pygame.Vector2(self.pad_axis(x_axis), self.pad_axis(y_axis))
        length, dead = vec.length(), self.settings['stick_deadzone']
        if length <= dead:
            return pygame.Vector2()
        return vec * (min(1.0, (length - dead) / (1 - dead)) / length)

    def pad_move(self):
        if not self.settings['gamepad']:
            return None
        move = self.pad_stick(pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY)
        return move if move.length_squared() else None

    def pad_held_keys(self):
        """Bound keys a controller is holding: triggers, and stick directions (so they cancel flight commands)."""
        held = set()
        if not self.settings['gamepad']:
            return held
        bindings = self.settings['bindings']
        for action, axis in HELD_AXES.items():
            if self.pad_axis(axis) > TRIGGER_PRESS:
                held.add(bindings[action])
        move = self.pad_move()
        if move is not None:
            for value, low, high in ((move.x, 'Move left', 'Move right'), (move.y, 'Move up', 'Move down')):
                if abs(value) > 0.3:
                    held.add(bindings[low if value < 0 else high])
        return held

    def pad_aim_point(self):
        """World point to aim at with the controller, or None to use the mouse."""
        if not self.settings['gamepad']:
            return None
        aim = self.pad_stick(pygame.CONTROLLER_AXIS_RIGHTX, pygame.CONTROLLER_AXIS_RIGHTY)
        if aim.length_squared():
            self.pad_aim_dir, self.pad_aim_from_stick = aim.normalize(), True
        elif not self.pad_aim_from_stick:
            # Until the right stick is used, the ship faces where it flies.
            move = self.pad_move()
            if move is not None:
                self.pad_aim_dir = move.normalize()
        if self.pad_aim_dir is None:
            return None
        return self.player.pos + self.pad_aim_dir * AIM_DISTANCE

    def connected_pad_names(self):
        return [name for name in self.pad_devices.values()]

    def pad_device_added(self, index):
        if sdl_controller is None:
            return
        try:
            pad = sdl_controller.Controller(index)
            joystick = pad.as_joystick()
            self.pad_devices[joystick.get_instance_id()] = pad.name or 'Controller'
            self.notify(f'Controller connected: {pad.name or "Controller"}.', 3, CYAN)
        except (pygame.error, AttributeError, TypeError) as exc:
            print(f'Could not open controller {index}: {exc}')

    def pad_device_removed(self, instance_id):
        name = self.pad_devices.pop(instance_id, None)
        self.pad_axes = {}
        self.pad_nav = 0
        if name is None:
            return
        self.notify(f'Controller disconnected: {name}.', 4, YELLOW)
        if (self.session_active or self.simulation) and self.state == 'flight' and not self.pad_devices:
            self.open_pause()

    # ------------------------------------------------------------------
    # Event translation
    # ------------------------------------------------------------------
    def in_pad_menu(self):
        return self.state in MENU_STATES or self.show_map

    def gamepad_events(self, event):
        """The events to handle for one raw event: itself, translated key presses, or nothing."""
        if event.type == pygame.CONTROLLERDEVICEADDED:
            self.pad_device_added(event.device_index)
            return []
        if event.type == pygame.CONTROLLERDEVICEREMOVED:
            self.pad_device_removed(event.instance_id)
            return []
        if event.type == pygame.MOUSEMOTION:
            self.pad_active = False
            self.pad_aim_dir, self.pad_aim_from_stick = None, False
            return [event]
        if event.type not in PAD_EVENTS:
            if event.type == pygame.KEYDOWN and not getattr(event, 'gamepad', False):
                self.pad_active = False
            return [event]
        if not self.settings['gamepad']:
            return []
        self.pad_active = True
        if event.type == pygame.CONTROLLERAXISMOTION:
            self.pad_axes[event.axis] = max(-1.0, min(1.0, event.value / AXIS_MAX))
            return []
        if event.type != pygame.CONTROLLERBUTTONDOWN:
            return []
        if self.rebinding:
            # Bindings are keyboard keys; B cancels like Esc.
            return [key_event(pygame.K_ESCAPE)] if event.button == pygame.CONTROLLER_BUTTON_B else []
        if self.pad_capture:
            self.capture_pad_button(event.button)
            return []
        if self.show_map and self.state == 'flight':
            return self.pad_map_button(event.button)
        if self.in_pad_menu():
            key = MENU_BUTTONS.get(event.button)
            if key in (pygame.K_RETURN, pygame.K_UP, pygame.K_DOWN) and self.state in MENU_STATES \
                    and not self.pad_focus_valid():
                # The first press only shows the focus, so it never lands on an unseen button.
                self.pad_focus_default()
                return []
            return [key_event(key)] if key is not None else []
        action = self.pad_action(event.button)
        if action is None or self.state != 'flight':
            return []
        return [key_event(self.settings['bindings'][action])]

    def pad_action(self, button):
        """The flight action a button carries now, or None."""
        if button == pygame.CONTROLLER_BUTTON_START:
            return 'Pause'
        button_id = BUTTON_IDS.get(button)
        return self.settings['pad_buttons'].get(button_id) if button_id else None

    def pad_button_name(self, action):
        """The controller button an action is on (for instructions), or None."""
        return pad_button_for(self.settings['pad_buttons'], action)

    # ------------------------------------------------------------------
    # System map cursor
    # ------------------------------------------------------------------
    def pad_map_cursor(self):
        if self.map_cursor is None:
            point = self.map_view.project(self.player.pos)
            self.map_cursor = pygame.Vector2(point) if MAP_RECT.collidepoint(point) else pygame.Vector2(MAP_RECT.center)
        return self.map_cursor

    def pad_map_button(self, button):
        """Controller buttons while the system map is open."""
        cursor = self.pad_map_cursor()
        if button == pygame.CONTROLLER_BUTTON_A:
            self.map_click(cursor, 1)
        elif button == pygame.CONTROLLER_BUTTON_X:
            self.map_click(cursor, 3)
        elif button == pygame.CONTROLLER_BUTTON_Y:
            self.map_view.center_on(self.player.pos)
            self.map_cursor = pygame.Vector2(self.map_view.project(self.player.pos))
        elif button in (pygame.CONTROLLER_BUTTON_LEFTSHOULDER, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER):
            factor = 1.25 if button == pygame.CONTROLLER_BUTTON_RIGHTSHOULDER else 0.8
            self.map_view.zoom_at(factor, cursor if MAP_RECT.collidepoint(cursor) else MAP_RECT.center)
        elif button in (pygame.CONTROLLER_BUTTON_B, pygame.CONTROLLER_BUTTON_START):
            return [key_event(pygame.K_ESCAPE)]
        elif button == pygame.CONTROLLER_BUTTON_DPAD_UP:
            return [key_event(self.settings['bindings']['System map'])]
        return []

    def tick_map_cursor(self, dt):
        cursor = self.pad_map_cursor()
        move = self.pad_stick(pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY)
        cursor += move * CURSOR_SPEED * dt
        cursor.x = max(MAP_AREA.left, min(MAP_AREA.right - 1, cursor.x))
        cursor.y = max(MAP_AREA.top, min(MAP_AREA.bottom - 1, cursor.y))
        pan = self.pad_stick(pygame.CONTROLLER_AXIS_RIGHTX, pygame.CONTROLLER_AXIS_RIGHTY)
        if pan.length_squared():
            # Push the view the way the stick points, like moving a camera.
            self.map_view.pan(-pan * PAN_SPEED * dt)

    def draw_pad_map_cursor(self):
        if not (self.pad_active and self.show_map and self.state == 'flight' and self.settings['gamepad']):
            return
        cursor = self.pad_map_cursor()
        if MAP_RECT.collidepoint(cursor):
            contact = self.map_contact_at(cursor, self.map_view.project)
            if contact is not None:
                draw.circle(self.screen, GREEN, self.map_view.project(contact.pos), 15, 2)
        x, y = int(cursor.x), int(cursor.y)
        for color, width in ((DIM, 4), (WHITE, 2)):
            draw.line(self.screen, color, (x - 14, y), (x - 5, y), width)
            draw.line(self.screen, color, (x + 5, y), (x + 14, y), width)
            draw.line(self.screen, color, (x, y - 14), (x, y - 5), width)
            draw.line(self.screen, color, (x, y + 5), (x, y + 14), width)
        draw.circle(self.screen, CYAN, (x, y), 3)

    # ------------------------------------------------------------------
    # Remap buttons page
    # ------------------------------------------------------------------
    def open_pad_buttons(self):
        self.pad_capture = None
        self.open_menu('pad_buttons')

    def start_pad_capture(self, action):
        self.pad_capture = None if self.pad_capture == action else action
        self.pad_nav = 0

    def cancel_pad_capture(self):
        self.pad_capture = None
        self.ui_state = None

    def capture_pad_button(self, button):
        """The button pressed while an action waits for one. Start cancels: it always pauses."""
        action, self.pad_capture = self.pad_capture, None
        self.ui_state = None
        if button == pygame.CONTROLLER_BUTTON_START or button not in BUTTON_IDS:
            return
        buttons = self.settings['pad_buttons']
        button_id = BUTTON_IDS[button]
        displaced = buttons.get(button_id)
        assign_pad_button(buttons, button_id, action)
        self.persist_preferences()
        message = f'{action}: {BUTTON_NAMES[button]}.'
        if displaced and displaced != action:
            moved = self.pad_button_name(displaced)
            message += f' {displaced} moved to {moved}.' if moved else f' {displaced} now has no button (keyboard only).'
        self.notify(message, 4, CYAN)

    def reset_pad_buttons(self):
        self.pad_capture = None
        self.settings['pad_buttons'] = dict(DEFAULT_PAD_BUTTONS)
        self.persist_preferences()
        self.notify('Controller buttons reset to the standard layout.', 3, CYAN)

    def menu_pad_buttons(self):
        self.page_panel('Controller buttons', 'Select an action, then press a button. Taking a used button swaps; Start cancels.')
        half = (len(PAD_ACTIONS) + 1) // 2
        for i, action in enumerate(PAD_ACTIONS):
            column, row = divmod(i, half)
            name = 'Travel / sector map' if action == 'Sector map' else action
            button = self.pad_button_name(action) or '-'
            label = f'{name}:  PRESS A BUTTON...' if self.pad_capture == action else f'{name}:  {button}'
            self.button((76 + column * 566, 138 + row * 35, 554, 32), label, lambda a=action: self.start_pad_capture(a),
                        accent=self.pad_capture == action)
        self.button((76, 604, 170, 44), 'Back', self.back)
        self.button((267, 604, 300, 44), 'Reset buttons', self.reset_pad_buttons)
        status = '' if self.connected_pad_names() else 'Connect a controller to assign buttons. '
        self.text(status + 'Sticks, triggers and Start (Pause) are fixed.', 590, 606, 606, DIM, self.small, 2)

    def pad_focus_valid(self):
        return 0 <= self.ui_focus < len(self.ui_buttons) and self.ui_buttons[self.ui_focus]['enabled']

    def pad_focus_default(self):
        """Put the menu focus somewhere visible: Cancel in a confirmation, else the first enabled button."""
        if self.state not in MENU_STATES:
            return
        if self.ui_state != self.state:
            self.draw_interface()
        enabled = [i for i, b in enumerate(self.ui_buttons) if b['enabled']]
        if not enabled:
            return
        cancel = [i for i in enabled if self.ui_buttons[i]['label'] == 'Cancel']
        self.ui_focus = cancel[0] if self.state == 'confirm' and cancel else enabled[0]

    def tick_gamepad(self, dt):
        """Left-stick menu navigation with key-repeat timing."""
        if self.settings['gamepad'] and self.pad_active and self.state == 'flight' and self.show_map:
            self.tick_map_cursor(dt)
            return
        if not self.show_map:
            self.map_cursor = None
        if not self.settings['gamepad'] or not self.pad_active or self.state not in MENU_STATES or self.rebinding \
                or self.pad_capture:
            self.pad_nav = 0
            return
        if not self.pad_focus_valid():
            # A controller always shows where Select will land.
            self.pad_focus_default()
        y = self.pad_axis(pygame.CONTROLLER_AXIS_LEFTY)
        direction = 1 if y > MENU_STICK else -1 if y < -MENU_STICK else 0
        if direction == 0:
            self.pad_nav = 0
            return
        if direction != self.pad_nav:
            self.pad_nav, self.pad_nav_timer = direction, REPEAT_DELAY
        else:
            self.pad_nav_timer -= dt
            if self.pad_nav_timer > 0:
                return
            self.pad_nav_timer = REPEAT_RATE
        self.dispatch_event(key_event(pygame.K_DOWN if direction > 0 else pygame.K_UP))

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw_pad_reticle(self):
        if self.pad_aim_dir is None or not self.pad_active or self.state != 'flight' or self.show_map:
            return
        point = self.player.pos + self.pad_aim_dir * AIM_DISTANCE - self.camera
        pygame.draw.circle(self.screen, CYAN, (int(point.x), int(point.y)), 12, 2)
        pygame.draw.circle(self.screen, WHITE, (int(point.x), int(point.y)), 2)

    def menu_gamepad(self):
        self.page_panel('Controller', 'Xbox-style names; other controllers use the same positions. Moving the mouse returns aiming to it.')
        names = self.connected_pad_names()
        status = ('Connected: ' + ', '.join(names)) if names else 'No controller connected. Plug one in at any time.'
        self.text(status, 76, 128, 1100, WHITE if names else DIM, self.small)
        self.button((76, 160, 360, 44), 'Controller: ' + ('On' if self.settings['gamepad'] else 'Off'),
                    lambda: self.setting('gamepad', [True, False]), accent=self.settings['gamepad'])
        self.button((456, 160, 360, 44), f"Stick dead zone: {round(self.settings['stick_deadzone']*100)}%",
                    lambda: self.setting('stick_deadzone', list(DEADZONES)))
        self.button((836, 160, 360, 44), 'Remap buttons', self.open_pad_buttons)
        rows = layout_rows(self.settings['pad_buttons'])
        half = (len(rows) + 1) // 2
        step = min(36, max(26, self.small.get_linesize() + 6))
        for column in range(2):
            x = 76 + column * 570
            self.text('Control', x, 222, 150, CYAN, self.small)
            self.text('In flight', x + 160, 222, 230, CYAN, self.small)
            self.text('In menus', x + 400, 222, 150, CYAN, self.small)
            for row, (control, flight, menu) in enumerate(rows[column * half:(column + 1) * half]):
                y = 254 + row * step
                self.text(control, x, y, 150, WHITE, self.small)
                self.text(flight, x + 160, y, 230, DIM, self.small)
                self.text(menu, x + 400, y, 150, DIM, self.small)
        self.button((76, 604, 210, 44), 'Back', self.back)
        self.text('On the system map, the left stick moves a cursor and A clicks.', 310, 614, 880, DIM, self.small)

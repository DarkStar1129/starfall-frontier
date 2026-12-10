"""Gamepad support through SDL's standard controller layout (Xbox-style names).

Controller buttons are translated into the same key events the keyboard
produces, so every menu, flight action and rebinding keeps one code path:
a flight button sends the key currently bound to its action, and a menu
button sends the menu key (arrows, Enter, Esc, Page Up/Down). Sticks and
triggers are read as held state: the left stick moves the ship with analog
thrust, the right stick aims, the right trigger fires and the left trigger
boosts. Moving the mouse hands aiming back to the pointer.

Axis and button state comes only from events, so the game behaves the same
with no controller connected and tests can drive it with posted events.
"""
from __future__ import annotations

import pygame

from interface import CYAN, DIM, MENU_STATES, WHITE, YELLOW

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

BUTTON_NAMES = {
    pygame.CONTROLLER_BUTTON_A: 'A', pygame.CONTROLLER_BUTTON_B: 'B',
    pygame.CONTROLLER_BUTTON_X: 'X', pygame.CONTROLLER_BUTTON_Y: 'Y',
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 'LB', pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 'RB',
    pygame.CONTROLLER_BUTTON_DPAD_UP: 'D-pad up', pygame.CONTROLLER_BUTTON_DPAD_DOWN: 'D-pad down',
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: 'D-pad left', pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 'D-pad right',
    pygame.CONTROLLER_BUTTON_START: 'Start', pygame.CONTROLLER_BUTTON_BACK: 'Back / View',
    pygame.CONTROLLER_BUTTON_LEFTSTICK: 'LS click', pygame.CONTROLLER_BUTTON_RIGHTSTICK: 'RS click',
}
# Flight: button -> action in the key bindings (the bound key is what gets sent).
FLIGHT_BUTTONS = {
    pygame.CONTROLLER_BUTTON_A: 'Interact', pygame.CONTROLLER_BUTTON_B: 'Mine / salvage',
    pygame.CONTROLLER_BUTTON_X: 'Scan', pygame.CONTROLLER_BUTTON_Y: 'Cycle weapon',
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 'Nearest hostile', pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 'Cycle hostile',
    pygame.CONTROLLER_BUTTON_DPAD_UP: 'System map', pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 'Sector map',
    pygame.CONTROLLER_BUTTON_DPAD_DOWN: 'Navigation', pygame.CONTROLLER_BUTTON_DPAD_LEFT: 'Flight commands',
    pygame.CONTROLLER_BUTTON_START: 'Pause', pygame.CONTROLLER_BUTTON_BACK: 'Help',
    pygame.CONTROLLER_BUTTON_LEFTSTICK: 'Stop ship', pygame.CONTROLLER_BUTTON_RIGHTSTICK: 'Return beacon',
}
# Menus (and the open system map): button -> key.
MENU_BUTTONS = {
    pygame.CONTROLLER_BUTTON_A: pygame.K_RETURN, pygame.CONTROLLER_BUTTON_B: pygame.K_ESCAPE,
    pygame.CONTROLLER_BUTTON_START: pygame.K_ESCAPE,
    pygame.CONTROLLER_BUTTON_DPAD_UP: pygame.K_UP, pygame.CONTROLLER_BUTTON_DPAD_DOWN: pygame.K_DOWN,
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: pygame.K_PAGEUP, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: pygame.K_PAGEDOWN,
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: pygame.K_PAGEUP, pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: pygame.K_PAGEDOWN,
}
HELD_AXES = {'Fire': pygame.CONTROLLER_AXIS_TRIGGERRIGHT, 'Boost': pygame.CONTROLLER_AXIS_TRIGGERLEFT}
PAD_EVENTS = (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP, pygame.CONTROLLERAXISMOTION)


def layout_rows():
    """(control, flight, menus) rows for the settings page and the guide."""
    menu_names = {pygame.K_RETURN: 'Select', pygame.K_ESCAPE: 'Back', pygame.K_UP: 'Previous item',
                  pygame.K_DOWN: 'Next item', pygame.K_PAGEUP: 'Previous page', pygame.K_PAGEDOWN: 'Next page'}
    rows = [('Left stick', 'Move (analog thrust)', 'Move focus'),
            ('Right stick', 'Aim', '-'),
            ('Right trigger', 'Fire', '-'), ('Left trigger', 'Boost', '-')]
    for button, action in FLIGHT_BUTTONS.items():
        name = 'Travel / sector map' if action == 'Sector map' else action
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
        if self.session_active and self.state == 'flight' and not self.pad_devices:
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
        if self.in_pad_menu():
            key = MENU_BUTTONS.get(event.button)
            if key in (pygame.K_RETURN, pygame.K_UP, pygame.K_DOWN) and self.state in MENU_STATES \
                    and not self.pad_focus_valid():
                # The first press only shows the focus, so it never lands on an unseen button.
                self.pad_focus_default()
                return []
            if self.show_map and self.state == 'flight' and event.button == pygame.CONTROLLER_BUTTON_DPAD_UP:
                key = self.settings['bindings']['System map']
            return [key_event(key)] if key is not None else []
        action = FLIGHT_BUTTONS.get(event.button)
        if action is None or self.state != 'flight':
            return []
        return [key_event(self.settings['bindings'][action])]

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
        if not self.settings['gamepad'] or not self.pad_active or self.state not in MENU_STATES or self.rebinding:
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
        rows = layout_rows()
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
        self.text('Bindings follow your keyboard bindings: a button sends the key bound to its action.',
                  310, 614, 880, DIM, self.small)

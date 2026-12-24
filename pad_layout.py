"""Controller button names and the remappable flight-button assignments.

Kept free of game imports so preferences.py can validate saved assignments.
Start always opens Pause and the sticks and triggers keep their roles (move,
aim, fire, boost); the other thirteen buttons can each carry one flight action (Help, Wingman orders
and Second ability have no button until you give them one).
"""
import pygame

BUTTON_NAMES = {
    pygame.CONTROLLER_BUTTON_A: 'A', pygame.CONTROLLER_BUTTON_B: 'B',
    pygame.CONTROLLER_BUTTON_X: 'X', pygame.CONTROLLER_BUTTON_Y: 'Y',
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 'LB', pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 'RB',
    pygame.CONTROLLER_BUTTON_DPAD_UP: 'D-pad up', pygame.CONTROLLER_BUTTON_DPAD_DOWN: 'D-pad down',
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: 'D-pad left', pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 'D-pad right',
    pygame.CONTROLLER_BUTTON_START: 'Start', pygame.CONTROLLER_BUTTON_BACK: 'Back / View',
    pygame.CONTROLLER_BUTTON_LEFTSTICK: 'LS click', pygame.CONTROLLER_BUTTON_RIGHTSTICK: 'RS click',
}
# Stable names for settings.json (SDL's numbers are not meant to be stored).
BUTTON_IDS = {
    pygame.CONTROLLER_BUTTON_A: 'a', pygame.CONTROLLER_BUTTON_B: 'b',
    pygame.CONTROLLER_BUTTON_X: 'x', pygame.CONTROLLER_BUTTON_Y: 'y',
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: 'lb', pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: 'rb',
    pygame.CONTROLLER_BUTTON_DPAD_UP: 'dpad_up', pygame.CONTROLLER_BUTTON_DPAD_DOWN: 'dpad_down',
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: 'dpad_left', pygame.CONTROLLER_BUTTON_DPAD_RIGHT: 'dpad_right',
    pygame.CONTROLLER_BUTTON_BACK: 'back',
    pygame.CONTROLLER_BUTTON_LEFTSTICK: 'ls', pygame.CONTROLLER_BUTTON_RIGHTSTICK: 'rs',
}
BUTTON_BY_ID = {name: button for button, name in BUTTON_IDS.items()}
DEFAULT_PAD_BUTTONS = {
    'a': 'Interact', 'b': 'Mine / salvage', 'x': 'Scan', 'y': 'Cycle weapon',
    'lb': 'Nearest hostile', 'rb': 'Cycle hostile',
    'dpad_up': 'System map', 'dpad_right': 'Sector map', 'dpad_down': 'Navigation', 'dpad_left': 'Flight commands',
    'back': 'Return beacon', 'ls': 'Stop ship', 'rs': 'Ship ability',
}
# Actions a button can carry: everything bound to a key except what sticks, triggers and Start do.
FIXED_ACTIONS = ('Move up', 'Move down', 'Move left', 'Move right', 'Fire', 'Boost', 'Pause')
PAD_ACTIONS = (
    'Interact', 'Scan', 'Mine / salvage', 'Cycle weapon', 'Nearest hostile', 'Cycle hostile', 'Clear target',
    'System map', 'Sector map', 'Navigation', 'Flight commands', 'Help', 'Stop ship', 'Return beacon',
    'Approach', 'Orbit', 'Keep at range', 'Clear waypoint', 'Waypoint to target', 'Discovery journal',
    'Expedition', 'Aim assist', 'Wingman orders',
    'Ship ability', 'Second ability',
)


def assign_pad_button(buttons, button_id, action):
    """Put an action on a button. An action lives on one button, so the button that had it
    takes this button's old action instead (a swap), and nothing else changes."""
    if button_id not in DEFAULT_PAD_BUTTONS or (action is not None and action not in PAD_ACTIONS):
        raise ValueError('Unknown controller button or action.')
    if action is not None:
        other = next((b for b, a in buttons.items() if a == action and b != button_id), None)
        if other:
            buttons[other] = buttons.get(button_id)
    buttons[button_id] = action


def validate_pad_buttons(raw):
    """Saved assignments, or None when they are not a complete, consistent set."""
    if not isinstance(raw, dict) or set(raw) != set(DEFAULT_PAD_BUTTONS):
        return None
    actions = [a for a in raw.values() if a is not None]
    if not all(isinstance(a, str) and a in PAD_ACTIONS for a in actions) or len(set(actions)) != len(actions):
        return None
    return dict(raw)


def pad_button_for(buttons, action):
    """The name of the button carrying an action (Start for Pause), or None."""
    if action == 'Pause':
        return BUTTON_NAMES[pygame.CONTROLLER_BUTTON_START]
    button_id = next((b for b, a in buttons.items() if a == action), None)
    return BUTTON_NAMES[BUTTON_BY_ID[button_id]] if button_id else None

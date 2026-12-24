"""Validated user settings and rebindable flight controls."""
import copy
import json
from pathlib import Path

import pygame
from pad_layout import DEFAULT_PAD_BUTTONS, validate_pad_buttons
from platform_support import write_save

DEFAULT_BINDINGS = {
    "Move up": pygame.K_w, "Move down": pygame.K_s,
    "Move left": pygame.K_a, "Move right": pygame.K_d,
    "Fire": pygame.K_SPACE, "Boost": pygame.K_LSHIFT,
    "Scan": pygame.K_q, "Interact": pygame.K_e,
    "System map": pygame.K_m, "Sector map": pygame.K_g,
    "Cycle weapon": pygame.K_TAB, "Help": pygame.K_h,
    "Pause": pygame.K_p, "Navigation": pygame.K_j,
    "Nearest hostile": pygame.K_t, "Cycle hostile": pygame.K_y,
    "Clear target": pygame.K_u, "Aim assist": pygame.K_l,
    "Return beacon": pygame.K_r, "Clear waypoint": pygame.K_c,
    "Waypoint to target": pygame.K_v,
    "Discovery journal": pygame.K_k,
    "Mine / salvage": pygame.K_f,
    "Expedition": pygame.K_o,
    "Approach": pygame.K_b, "Orbit": pygame.K_n, "Keep at range": pygame.K_i,
    "Stop ship": pygame.K_x, "Flight commands": pygame.K_z,
    "Wingman orders": pygame.K_4,
    "Ship ability": pygame.K_5, "Second ability": pygame.K_6,
}
DEFAULT_SETTINGS = {
    "master_volume": 70, "music_volume": 35, "ambience_volume": 45, "effects_volume": 75,
    "audio_muted": False, "mute_unfocused": True,
    "version": 1, "fullscreen": False, "window_size": [1152, 648], "fullscreen_size": [0, 0],
    "graphics_quality": "native",
    "text_scale": 1.0, "autosave": True, "autosave_minutes": 5,
    "bindings": DEFAULT_BINDINGS,
    "aim_assist": False, "map_labels": True, "map_cleared": True,
    "map_hostiles": True, "map_loot": True, "map_traffic": True,
    "orbit_distance": 300, "keep_distance": 450, "orbit_clockwise": True,
    "gamepad": True, "stick_deadzone": 0.25, "pad_buttons": DEFAULT_PAD_BUTTONS,
    "color_palette": "standard",
    "high_contrast": False, "reduce_flashes": False, "captions": False, "toggle_fire": False,
    "notice_time": 1.0, "game_speed": 1.0,
}
# These controls remain available even after rebinding; arrow keys are movement aliases.
RESERVED_KEYS = {pygame.K_ESCAPE, pygame.K_F5, pygame.K_F9, pygame.K_F11,
                 pygame.K_1, pygame.K_2, pygame.K_3,
                 pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT}


def load_settings(path):
    result = copy.deepcopy(DEFAULT_SETTINGS)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("settings must be an object")
        for key in ("audio_muted", "mute_unfocused", "fullscreen", "autosave", "aim_assist", "map_labels", "map_cleared", "map_hostiles", "map_loot", "map_traffic", "orbit_clockwise", "gamepad",
                    "high_contrast", "reduce_flashes", "captions", "toggle_fire"):
            if type(data.get(key)) is bool:
                result[key] = data[key]
        if data.get("graphics_quality") in ("native", "balanced", "performance"):
            result["graphics_quality"] = data["graphics_quality"]
        if data.get("color_palette") in ("standard", "red_green", "blue_yellow"):
            result["color_palette"] = data["color_palette"]
        pad_buttons = validate_pad_buttons(data.get("pad_buttons"))
        if pad_buttons is not None:
            result["pad_buttons"] = pad_buttons
        if data.get("stick_deadzone") in (0.15, 0.25, 0.35):
            result["stick_deadzone"] = data["stick_deadzone"]
        if data.get("text_scale") in (1.0, 1.15, 1.3):
            result["text_scale"] = data["text_scale"]
        if data.get("notice_time") in (1.0, 1.5, 2.0):
            result["notice_time"] = data["notice_time"]
        if data.get("game_speed") in (1.0, 0.85, 0.7, 0.5):
            result["game_speed"] = data["game_speed"]
        if data.get("autosave_minutes") in (2, 5, 10):
            result["autosave_minutes"] = data["autosave_minutes"]
        for key in ("orbit_distance", "keep_distance"):
            value = data.get(key)
            if type(value) is int and 100 <= value <= 1200:
                result[key] = value
        for key in ("master_volume", "music_volume", "ambience_volume", "effects_volume"):
            if type(data.get(key)) is int and 0 <= data[key] <= 100:
                result[key] = data[key]
        size = data.get("window_size", [])
        if isinstance(size, list) and len(size) == 2 and all(type(n) is int for n in size) and 320 <= size[0] <= 7680 and 180 <= size[1] <= 4320:
            result["window_size"] = size
        fullscreen_size = data.get("fullscreen_size")
        if isinstance(fullscreen_size, list) and len(fullscreen_size) == 2 and all(type(n) is int for n in fullscreen_size):
            if fullscreen_size == [0, 0] or (320 <= fullscreen_size[0] <= 7680 and 180 <= fullscreen_size[1] <= 4320):
                result["fullscreen_size"] = fullscreen_size
        bindings = data.get("bindings", {})
        if isinstance(bindings, dict) and set(bindings) <= set(DEFAULT_BINDINGS):
            values = list(bindings.values())
            if all(type(k) is int and k not in RESERVED_KEYS and pygame.key.name(k) for k in values) and len(set(values)) == len(values):
                # Keep older custom bindings while assigning the new actions
                # unused keys through the same collision-safe swap as the UI.
                for action, key in bindings.items():
                    rebind(result, action, key)
    except FileNotFoundError:
        return result, ""
    except (OSError, ValueError, TypeError, pygame.error):
        return result, "Settings could not be read; defaults are in use."
    return result, ""


def save_settings(path, settings):
    write_save(path, settings)


def rebind(settings, action, key):
    if key in RESERVED_KEYS or not pygame.key.name(key):
        raise ValueError("That key is reserved. Choose another key; Esc cancels.")
    bindings = settings["bindings"]
    other = next((a for a, current in bindings.items() if current == key and a != action), None)
    if other:
        # Swapping retains a unique, usable binding for both actions.
        bindings[other] = bindings[action]
    bindings[action] = key


class FlightKeys:
    """Translate the game's original continuous inputs through user bindings."""
    def __init__(self, pressed, bindings):
        self.pressed, self.bindings = pressed, bindings

    def __getitem__(self, key):
        action = next((a for a, k in DEFAULT_BINDINGS.items() if k == key), None)
        if action:
            return self.pressed[self.bindings[action]]
        return self.pressed[key]

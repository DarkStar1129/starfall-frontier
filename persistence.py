"""JSON-only snapshots and atomic save slots. No pickle or executable save data."""
import json
import math
from pathlib import Path

import pygame
from platform_support import write_save
from version import SAVE_VERSION

SLOTS = [("slot_1", "Manual slot 1"), ("slot_2", "Manual slot 2"), ("slot_3", "Manual slot 3"),
         ("quicksave", "Quicksave"), ("autosave_1", "Autosave 1"),
         ("autosave_2", "Autosave 2"), ("autosave_3", "Autosave 3"), ("ironman", "Ironman campaign")]


def encode(value):
    if isinstance(value, pygame.Vector2):
        return [value.x, value.y]
    if isinstance(value, pygame.Color):
        # Palette colors are mutable Color objects; saves keep the plain RGB triple they always had.
        return [value.r, value.g, value.b]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [encode(item) for item in (sorted(value) if isinstance(value, set) else value)]
    return value


def object_data(obj, exclude=()):
    return {key: encode(value) for key, value in vars(obj).items() if key not in exclude}


def validate_tree(value, depth=0):
    if depth > 24:
        raise ValueError("Save is nested too deeply.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Save contains a non-finite number.")
    if type(value) in (int, float) and abs(value) > 1e12:
        raise ValueError("Save contains an out-of-range number.")
    if isinstance(value, (list, dict)):
        if len(value) > 20000:
            raise ValueError("Save contains too many records.")
        for item in (value.values() if isinstance(value, dict) else value):
            validate_tree(item, depth + 1)


def read_json(path):
    path = Path(path)
    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Save exceeds the 20 MiB limit.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Save must contain an object.")
    validate_tree(data)
    return data


def restore_object(template, data, required=True, exclude=()):
    """Decode only known fields, preserving vector/set/tuple types from templates."""
    if not isinstance(data, dict):
        raise ValueError("Invalid object in save.")
    for key, default in vars(template).items():
        if key in exclude:
            continue
        if key not in data:
            if required:
                raise ValueError(f"Missing field: {key}")
            continue
        value = data[key]
        if isinstance(default, pygame.Vector2):
            if not isinstance(value, list) or len(value) != 2 or not all(type(n) in (int, float) for n in value):
                raise ValueError(f"Invalid vector: {key}")
            value = pygame.Vector2(value)
        elif isinstance(default, set):
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError(f"Invalid collection: {key}")
            value = set(value)
        elif isinstance(default, (tuple, pygame.Color)):
            size = 3 if isinstance(default, pygame.Color) else len(default)
            if not isinstance(value, list) or len(value) != size or not all(type(v) is int and 0 <= v <= 255 for v in value):
                raise ValueError(f"Invalid color: {key}")
            value = tuple(value)
        elif type(default) is bool:
            if type(value) is not bool:
                raise ValueError(f"Invalid boolean: {key}")
        elif type(default) in (int, float):
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Invalid number: {key}")
            if type(default) is int and not float(value).is_integer():
                raise ValueError(f"Invalid integer: {key}")
            value = type(default)(value)
        elif not isinstance(value, type(default)):
            raise ValueError(f"Invalid field: {key}")
        setattr(template, key, value)
    return template


def write_slot(path, data, validator=None):
    """Keep the prior readable version before atomically replacing this slot."""
    path = Path(path)
    if path.exists():
        try:
            previous = read_json(path)
            if previous.get("version") in range(2, SAVE_VERSION + 1) and "player" in previous and "systems" in previous:
                if validator is not None:
                    validator(previous)
                write_save(Path(str(path) + ".bak"), previous)
        except (ValueError, UnicodeError, TypeError, KeyError, IndexError, OverflowError, AttributeError):
            pass  # Retain the last good backup if this primary is damaged.
    write_save(path, data)


def list_slots(directory, legacy_paths=()):
    results = []
    paths = [(Path(directory) / f"{key}.json", title, key) for key, title in SLOTS]
    paths += [(Path(path), "Legacy v2/v3 save", "legacy") for path in legacy_paths]
    seen = set()
    for path, title, key in paths:
        if path in seen:
            continue
        seen.add(path)
        if key == "legacy" and not path.exists():
            continue
        row = {"key": key, "title": title, "path": path, "exists": path.exists(),
               "backup": Path(str(path) + ".bak").exists(), "data": None, "error": "", "mtime": 0}
        if path.exists():
            try:
                row["mtime"] = path.stat().st_mtime
                row["data"] = read_json(path)
            except (OSError, ValueError, UnicodeError) as exc:
                row["error"] = str(exc)
        elif row["backup"]:
            try:
                row["mtime"] = Path(str(path) + ".bak").stat().st_mtime
            except OSError:
                pass
        results.append(row)
    return results

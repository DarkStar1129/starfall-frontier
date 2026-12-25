"""Portable save storage; this module does not require a display or Pygame."""

import json
import os
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EDITION = 'Windows edition' if sys.platform == 'win32' else 'Linux edition'
LEGACY_SAVE_FILE = BASE_DIR / "save_data_v2.json"


def save_directory():
    override = os.environ.get("STARFALL_SAVE_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform.startswith("linux"):
        xdg = os.environ.get("XDG_DATA_HOME", "")
        base = Path(xdg) if xdg and Path(xdg).is_absolute() else Path.home() / ".local/share"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path.home() / ".local/share"
    return base / "starfall-frontier"


def write_save(path, data):
    """Replace a save only after the complete JSON has been written to disk."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".save-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_save(path):
    path = Path(path)
    # Read older v2/v3 saves in place; the next successful save uses the new path.
    if not path.exists() and not os.environ.get("STARFALL_SAVE_DIR"):
        path = LEGACY_SAVE_FILE
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict) or not isinstance(data.get("player"), dict):
        raise ValueError("This is not a Starfall Frontier save.")
    systems = data.get("systems")
    index = data.get("current_system", 0)
    if not isinstance(systems, list) or not systems or not isinstance(index, int) or not 0 <= index < len(systems):
        raise ValueError("The save has invalid star-system data.")
    return data

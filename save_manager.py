"""Save management from the Save / Load screen: rename manual slots, copy a save into a
manual slot, and delete a slot with its backup.

Names live in save_names.json beside the saves, so the save format itself is unchanged and a
name survives saving over its slot.
"""
import json
import sys
from pathlib import Path

import pygame

from campaign_mode import IRONMAN_SLOT
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from rendering import draw
from persistence import SLOTS, read_json, write_slot
from platform_support import write_save

NAMES_FILE = "save_names.json"
NAME_LIMIT = 32
MANUAL_SLOTS = ("slot_1", "slot_2", "slot_3")
DEFAULT_TITLES = dict(SLOTS)


def clean_name(value):
    """A name as typed, made safe to show: printable, single-spaced, at most NAME_LIMIT long."""
    if not isinstance(value, str):
        return ""
    text = "".join(ch if ch.isprintable() else " " for ch in value)
    return " ".join(text.split())[:NAME_LIMIT].strip()


def read_names(directory):
    """Custom names for manual slots; anything unreadable or unknown is ignored."""
    path = Path(directory) / NAMES_FILE
    try:
        if not path.exists() or path.stat().st_size > 64 * 1024:
            return {}
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    names = {}
    for key, value in raw.items():
        name = clean_name(value)
        if key in MANUAL_SLOTS and name:
            names[key] = name
    return names


def write_names(directory, names):
    write_save(Path(directory) / NAMES_FILE, {key: names[key] for key in MANUAL_SLOTS if names.get(key)})


class SaveManagerMixin:
    """Manage mode of the Save / Load screen and its Rename and Copy pages."""

    # -- names ---------------------------------------------------------
    def slot_names(self):
        return read_names(self.data_dir)

    def slot_title(self, key):
        """The name a slot shows: its custom name, else its built-in title."""
        return self.slot_names().get(key) or DEFAULT_TITLES.get(key, key.replace("_", " ").title())

    def apply_slot_names(self, rows):
        names = self.slot_names()
        for row in rows:
            row["default_title"] = row["title"]
            if row["key"] in names:
                row["title"] = names[row["key"]]
        return rows

    def set_slot_name(self, key, name):
        """Store a name (empty restores the built-in title). True when written."""
        if key not in MANUAL_SLOTS:
            return False
        names = self.slot_names()
        name = clean_name(name)
        if name:
            names[key] = name
        else:
            names.pop(key, None)
        try:
            write_names(self.data_dir, names)
        except OSError as exc:
            print(f"Save names could not be written: {exc}", file=sys.stderr)
            self.notify("The name could not be saved. Check free space and permissions.", 5, RED)
            return False
        self.refresh_saves()
        return True

    # -- what each row allows -----------------------------------------
    def save_row(self, key):
        return next((row for row in self.save_rows if row["key"] == key), None)

    def can_rename(self, row):
        return row["key"] in MANUAL_SLOTS

    def can_copy(self, row):
        # Ironman runs keep one save; copying it out (or in) would allow reloading past a loss.
        return row["key"] != IRONMAN_SLOT and row["exists"] and not row["error"] and row["data"] is not None

    def can_delete(self, row):
        return row["key"] != "legacy" and (row["exists"] or row["backup"])

    # -- rename --------------------------------------------------------
    def open_rename(self, key):
        if key not in MANUAL_SLOTS:
            return
        self.rename_slot = key
        self.rename_text = self.slot_names().get(key, "")
        try:
            pygame.key.start_text_input()
        except pygame.error:
            pass
        self.open_menu("save_rename")

    def close_rename(self):
        try:
            pygame.key.stop_text_input()
        except pygame.error:
            pass
        self.rename_slot = None
        self.open_menu("saves")

    def commit_rename(self):
        key = getattr(self, "rename_slot", None)
        if key and self.set_slot_name(key, self.rename_text):
            name = clean_name(self.rename_text)
            self.notify(f"Renamed to {name}." if name else f"{DEFAULT_TITLES[key]} uses its built-in name again.", 3, GREEN)
        self.close_rename()

    def reset_rename(self):
        self.rename_text = ""
        self.commit_rename()

    def route_rename_event(self, event):
        """Typing on the Rename page. Mouse events fall through to the page's buttons."""
        if self.state != "save_rename":
            return False
        if event.type == pygame.TEXTINPUT:
            self.rename_text = (self.rename_text + event.text)[:NAME_LIMIT]
            return True
        if event.type != pygame.KEYDOWN:
            return False
        if event.key == pygame.K_ESCAPE:
            self.close_rename()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            focused = self.ui_buttons[self.ui_focus] if 0 <= self.ui_focus < len(self.ui_buttons) else None
            if focused and focused["enabled"] and focused["action"] != self.commit_rename:
                focused["action"]()
            else:
                self.commit_rename()
        elif event.key == pygame.K_BACKSPACE:
            self.rename_text = self.rename_text[:-1]
        elif event.key in (pygame.K_TAB, pygame.K_UP, pygame.K_DOWN):
            return False  # Keep keyboard focus moving between the page's buttons.
        self.ui_state = None
        return True

    def menu_save_rename(self):
        key = self.rename_slot
        if key not in MANUAL_SLOTS:
            self.open_menu("saves")
            return
        self.page_panel(f"Rename {DEFAULT_TITLES[key]}", "Type a name, then press Enter or Save name. Esc cancels.")
        field = pygame.Rect(225, 170, 830, 64)
        draw.rect(self.screen, CARD, field, border_radius=8)
        draw.rect(self.screen, CYAN, field, 2, border_radius=8)
        caret = "_" if (pygame.time.get_ticks() // 500) % 2 == 0 else " "
        shown = self.rename_text + caret
        self.text(shown if self.rename_text else caret + "  (empty: use the built-in name)", field.x+18, field.y+16, field.w-36,
                  WHITE if self.rename_text else DIM, self.big)
        self.text(f"{len(self.rename_text)} / {NAME_LIMIT} characters. Names are kept when you save over the slot.",
                  225, 248, 830, DIM, self.small)
        self.button((225, 300, 830, 56), "Save name", self.commit_rename, accent=True)
        self.button((225, 368, 830, 56), "Use built-in name", self.reset_rename, enabled=bool(self.slot_names().get(key)))
        self.button((225, 436, 830, 56), "Cancel", self.close_rename)
        self.text("A keyboard is needed to type a name.", 225, 510, 830, DIM, self.small)

    # -- copy ----------------------------------------------------------
    def open_copy(self, key):
        row = self.save_row(key)
        if row is None or not self.can_copy(row):
            return
        self.copy_source = key
        self.open_menu("save_copy")

    def request_copy(self, target):
        source = self.save_row(self.copy_source)
        if source is None or target not in MANUAL_SLOTS or target == source["key"]:
            return
        if self.save_path(target).exists():
            self.ask("Replace this save?", f"{self.slot_title(target)} will be replaced by a copy of {source['title']}. "
                     "Its previous readable version is kept as a backup.", lambda: self.copy_save(source["key"], target))
        else:
            self.copy_save(source["key"], target)

    def copy_save(self, source, target):
        """Copy a readable save into a manual slot. The copy must pass the full load check."""
        row = self.save_row(source)
        if row is None or target not in MANUAL_SLOTS or source == target or not self.can_copy(row):
            return False
        try:
            data = read_json(row["path"])
            self.validate_save(data)
            write_slot(self.save_path(target), data, validator=self.validate_save)
        except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError) as exc:
            print(f"Copy failed ({row['path']}): {exc}", file=sys.stderr)
            self.notify("Copy failed: that save did not pass its load check, or could not be written.", 6, RED)
            self.open_menu("saves")
            return False
        names = self.slot_names()
        if source in names:
            self.set_slot_name(target, f"{names[source]} (copy)"[:NAME_LIMIT])
        self.refresh_saves()
        self.notify(f"Copied {row['title']} to {self.slot_title(target)}.", 4, GREEN)
        self.open_menu("saves")
        return True

    def menu_save_copy(self):
        source = self.save_row(self.copy_source)
        if source is None:
            self.open_menu("saves")
            return
        self.page_panel("Copy save", f"Copy {source['title']} into a manual slot. Esc returns.")
        self.text(self.save_description(source), 76, 128, 1122, CYAN, self.small)
        targets = [key for key in MANUAL_SLOTS if key != source["key"]]
        for i, key in enumerate(targets):
            row = self.save_row(key)
            rect = pygame.Rect(76, 172+i*99, 1122, 87)
            draw.rect(self.screen, CARD, rect, border_radius=8)
            self.text(row["title"], rect.x+14, rect.y+9, 835, WHITE)
            self.text(self.save_description(row), rect.x+14, rect.y+40, 835, DIM, self.small, 2)
            occupied = row["exists"] or row["backup"]
            self.button((rect.right-235, rect.y+20, 216, 48), "Replace" if occupied else "Copy here", lambda key=key: self.request_copy(key))
        self.button((76, 604, 170, 44), "Back", lambda: self.open_menu("saves"))

    # -- delete --------------------------------------------------------
    def request_delete(self, key):
        row = self.save_row(key)
        if row is None or not self.can_delete(row):
            return
        body = f"{row['title']} and its backup will be deleted from disk. This cannot be undone."
        if key == IRONMAN_SLOT:
            body += " Deleting the ironman save ends that campaign."
        self.ask("Delete this save?", body, lambda: self.delete_save(key))

    def delete_save(self, key):
        row = self.save_row(key)
        if row is None or not self.can_delete(row):
            return False
        try:
            for path in (Path(row["path"]), Path(str(row["path"]) + ".bak")):
                path.unlink(missing_ok=True)
        except OSError as exc:
            print(f"Delete failed ({row['path']}): {exc}", file=sys.stderr)
            self.notify("The save could not be deleted. Check permissions.", 5, RED)
            self.refresh_saves()
            return False
        title = row["title"]
        if key in self.slot_names():
            self.set_slot_name(key, "")
        self.refresh_saves()
        self.save_page = min(self.save_page, max(0, (len(self.visible_save_rows())-1)//4))
        self.notify(f"Deleted {title}.", 4, YELLOW)
        return True

    # -- the Manage rows -----------------------------------------------
    def draw_manage_row(self, row, rect):
        draw.rect(self.screen, CARD, rect, border_radius=8)
        title = row["title"]
        if row.get("default_title") and row["default_title"] != title:
            title = f"{title}  ({row['default_title']})"
        self.text(title, rect.x+14, rect.y+9, 620, WHITE)
        self.text(self.save_description(row), rect.x+14, rect.y+44, 620, DIM, self.small)
        x = rect.right - 474
        for label, action, enabled, hint in (
                ("Rename", lambda key=row["key"]: self.open_rename(key), self.can_rename(row), "Give this manual slot a name."),
                ("Copy", lambda key=row["key"]: self.open_copy(key), self.can_copy(row), "Copy this save into a manual slot."),
                ("Delete", lambda key=row["key"]: self.request_delete(key), self.can_delete(row), "Delete this save and its backup.")):
            self.button((x, rect.y+20, 146, 48), label, action, hint, enabled=enabled)
            x += 154

"""Starting, saving, loading and leaving a session: the main menu, pause, save list and confirmation screens."""
import math
from datetime import datetime

import pygame

from interface import CARD, CYAN, DIM, WHITE
from platform_support import EDITION
from rendering import draw, rotate_artwork
from ui_style import CACHE
from utils import resized
from version import VERSION


MENU_ICONS = {"Resume current session": "play", "Continue latest save": "play", "New game": "new", "Load game": "load",
              "Achievements": "medal", "Settings": "settings", "Quit": "quit"}


class SessionMenusMixin:
    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def request_quit(self):
        if self.state == "confirm" and self.pending_confirmation and self.pending_confirmation["exit"]:
            return
        if self.state == "confirm" and self.pending_confirmation:
            self.state = self.pending_confirmation["return"]
            self.pending_confirmation = None
        self.end_simulation()     # Back to the real campaign first, so that it can be saved.
        if not self.session_active:
            self.quit_requested = True
        elif self.ironman():
            self.ironman_leave("quit")
            self.quit_requested = True
        else:
            self.ask("Leave the frontier?", "Save to Quicksave and quit, or quit without saving. Manual slots stay untouched.",
                     lambda: setattr(self, "quit_requested", True), exit_choices=True)

    def save_and_quit(self):
        if self.save_game("quicksave", "Save and quit"):
            self.quit_requested = True

    def request_new_game(self):
        if self.session_active and not self.ironman():
            self.ask("Start a new game?", "Unsaved progress in the current session will be lost. Existing manual saves remain available.", self.open_new_campaign)
        else:
            if self.session_active and not self.ironman_leave("new game"):
                return
            self.open_new_campaign()

    def leave_to_main_menu(self):
        """Pause > Main menu. An ironman campaign saves and closes, so it cannot be reloaded to undo."""
        if self.session_active and self.ironman():
            if not self.ironman_leave("main menu"):
                return
            self.session_active = False
            self.refresh_saves()
        self.open_menu("main_menu")

    def request_continue(self):
        if self.ironman_blocks("loading"):
            return
        if self.session_active:
            self.ask("Continue from a save?", "The newest usable save will replace your current session. Unsaved progress will be lost.", self.continue_game)
        else:
            self.continue_game()

    def request_save(self, slot="quicksave"):
        if self.ironman_blocks("saving by hand"):
            return
        def perform():
            label = next(title for key, title in self.save_labels if key == slot)
            self.save_game(slot, label)
        if self.save_path(slot).exists():
            self.ask("Replace this save?", f"{self.slot_title(slot)} will be replaced. Its previous readable version is kept as a backup.", perform)
        else:
            perform()

    def request_load(self, path):
        if self.ironman_blocks("loading"):
            return
        if self.session_active:
            self.ask("Load this save?", "Loading replaces the current session. Unsaved progress will be lost.", lambda: self.load_game(path))
        else:
            self.load_game(path)

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def menu_main_menu(self):
        from visual_fx import title_backdrop, engine_glow
        pygame.Surface.blit(self.screen, title_backdrop(self.screen.get_size(), getattr(self.screen, "density", 1)), (0, 0))
        pulse = 0.9 if self.settings["reduce_flashes"] else 0.8 + 0.2 * math.sin(pygame.time.get_ticks() / 90)
        ship = CACHE.get("hero", lambda: resized(self.assets.ships["horizon"], (168, 168)))
        turned = rotate_artwork(ship, -38)
        engine_glow(self.screen, (505, 340), -52, 66, 24, (110, 185, 255), 0.9, pulse)
        self.screen.blit(turned, turned.get_rect(center=(505, 340)))
        self.text("STARFALL", 84, 105, 600, font=self.title_font)
        self.text("FRONTIER", 84, 170, 600, CYAN, self.title_font)
        self.text("Your next expedition starts here.", 86, 480, 540, WHITE, self.big, 2)
        self.text("Explore. Upgrade. Find your way home.", 86, 590, 540, DIM)
        self.text(f"v{VERSION}  /  {EDITION}", 86, 657, 530, DIM, self.small)
        actions = []
        if self.session_active:
            actions.append(("Resume current session", lambda: self.open_menu("station" if self.docked else "flight"), True))
        actions.extend([("Continue latest save", self.request_continue, any(r["exists"] or r["backup"] for r in self.save_rows)),
                        ("New game", self.request_new_game, True),
                        ("Load game", lambda: self.open_saves("load"), True),
                        ("Achievements", self.open_statistics, True),
                        ("Settings", self.open_settings, True), ("Quit", self.request_quit, True)])
        step = 72 if len(actions) <= 6 else 64
        for index, (label, action, enabled) in enumerate(actions):
            self.button((735, 140 + index * step, 450, step - 12), label, action, enabled=enabled, accent=index == 0, icon=MENU_ICONS[label])

    def menu_pause(self):
        from campaign_mode import campaign_label
        ironman = self.session_active and self.ironman()
        self.page_panel("Simulation paused" if self.simulation else "Flight paused",
                        "Your campaign waits at the station." if self.simulation else f"{campaign_label(self.campaign)}{self.challenge_label()}. Esc resumes. " +
                        ("This ironman campaign saves itself." if ironman else "F5 quicksaves; F9 loads Quicksave."))
        actions = [("Resume", self.back, True), ("Save game", lambda: self.open_saves("save"), not ironman),
                   ("Load game", lambda: self.open_saves("load"), not ironman), ("Settings", self.open_settings, True),
                   ("Difficulty: " + self.difficulty()["name"], self.cycle_difficulty, not ironman and not self.challenge_on()),
                   ("Exploration journal", self.open_journal, True), ("Captain's log", self.open_log, True),
                   ("Statistics / achievements", self.open_statistics, True), ("Pilot skills", self.open_pilot, True),
                   ("Flight help", self.toggle_help, True), ("Faction reputation", self.open_reputation, True),
                   ("Main menu" + (" (saves)" if ironman else ""), self.leave_to_main_menu, True), ("Quit game", self.request_quit, True)]
        if self.session_active and self.first_flight_active():
            actions.insert(9, ("Skip first flight", self.request_skip_first_flight, True))
        if self.new_game_plus_unlocked():
            actions.insert(len(actions) - 2, ("New Game+", self.open_new_game_plus, True))
        if self.challenge['state'] != 'none':
            actions.insert(len(actions) - 2, ('Challenge run', self.open_challenge, True))
        if self.simulation:
            actions = self.sim_pause_actions()
        step = min(46, 520 // len(actions))
        for i, (label, action, enabled) in enumerate(actions):
            self.button((345, 132+i*step, 590, step - 6), label, action, enabled=enabled, accent=i == 0)

    def menu_confirm(self):
        pending = self.pending_confirmation
        if not pending:
            return
        self.page_panel(pending["title"], "Choose an option below. Esc cancels.")
        self.text(pending["body"], 170, 185, 940, WHITE, self.big, 4)
        if pending["exit"]:
            self.button((320, 415, 640, 58), "Save to Quicksave and quit", self.save_and_quit, accent=True)
            self.button((320, 485, 640, 58), "Quit without saving", self.confirm_action)
            self.button((320, 555, 640, 58), "Cancel", self.cancel_confirmation)
        else:
            self.button((320, 455, 640, 60), "Confirm", self.confirm_action, accent=True)
            self.button((320, 535, 640, 60), "Cancel", self.cancel_confirmation)

    def visible_save_rows(self):
        return [r for r in self.save_rows if r["key"] in ("slot_1", "slot_2", "slot_3", "quicksave")] if self.save_mode == "save" else self.save_rows

    def save_description(self, row):
        data = row["data"]
        if row["error"]:
            return "Unreadable save. " + ("A backup is available; Load will attempt recovery." if row["backup"] else "No backup available.")
        if not data:
            return "Empty slot" if not row["backup"] else "Primary missing. Backup available for recovery."
        try:
            system = data["systems"][data["current_system"]]["name"]
            ship = self.catalog["ships"][data["player"]["ship_id"]]["name"]
            date = datetime.fromisoformat(data["saved_at"]).astimezone().strftime("%b %d, %H:%M") if data.get("saved_at") else "Legacy save"
            minutes = int(data.get("play_seconds", 0)//60)
            from campaign_mode import campaign_label, upgrade_campaign, validate_campaign
            try:
                campaign = validate_campaign(upgrade_campaign(data.get("campaign")))
                challenge = " / Challenge" if (data.get("challenge") or {}).get("state") == "running" else ""
                if campaign["difficulty"] != "standard" or campaign["ironman"] or challenge:
                    system = f"{system} ({campaign_label(campaign)}{challenge})"
            except (ValueError, AttributeError):
                pass
            return f"{date} | {system} | {ship} | {minutes} min | {data.get('reason', 'Manual save')}"
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            return "Unrecognized metadata; Load will validate the complete save."

    def menu_saves(self):
        self.page_panel("Save / Load", "Three manual slots, Quicksave, and three rotating autosaves. Manage renames, copies and deletes saves.")
        self.button((76, 126, 240, 42), "Save slots", lambda: self.switch_save_mode("save"), enabled=self.session_active, accent=self.save_mode == "save")
        self.button((332, 126, 240, 42), "Load saves", lambda: self.switch_save_mode("load"), accent=self.save_mode == "load")
        self.button((588, 126, 240, 42), "Manage", lambda: self.switch_save_mode("manage"), accent=self.save_mode == "manage")
        rows = self.visible_save_rows()
        for i, row in enumerate(rows[self.save_page*4:self.save_page*4+4]):
            rect = pygame.Rect(76, 184+i*99, 1122, 87)
            if self.save_mode == "manage":
                self.draw_manage_row(row, rect)
                continue
            draw.rect(self.screen, CARD, rect, border_radius=8)
            self.text(row["title"], rect.x+14, rect.y+9, 835, WHITE)
            self.text(self.save_description(row), rect.x+14, rect.y+40, 835, DIM, self.small, 2)
            action = (lambda key=row["key"]: self.request_save(key)) if self.save_mode == "save" else (lambda path=row["path"]: self.request_load(path))
            self.button((rect.right-235, rect.y+20, 216, 48), "Save here" if self.save_mode == "save" else "Load / recover", action,
                        enabled=self.save_mode == "save" or row["exists"] or row["backup"])
        self.page_footer(self.save_page, len(rows), 4)

    def switch_save_mode(self, mode):
        self.save_mode = mode
        self.save_page = 0
        self.refresh_saves()

"""Readable menus, input routing, preferences, and navigation overlays."""
import math
from datetime import datetime

import pygame
from rendering import draw, Font
from preferences import DEFAULT_BINDINGS, rebind, save_settings
from version import VERSION

# Neutral colors are mutable too: accessibility.apply_contrast recolors them for high contrast.
BG = pygame.Color(8, 14, 24)
PANEL = pygame.Color(16, 26, 41)
CARD = pygame.Color(24, 38, 57)
EDGE = pygame.Color(56, 79, 104)
WHITE = (231, 239, 248)
DIM = pygame.Color(163, 182, 201)
DISABLED = pygame.Color(112, 134, 158)     # Labels of buttons that cannot be used now.
# Semantic colors are mutable pygame.Color objects: palette.apply_palette recolors them in place.
CYAN = pygame.Color(85, 220, 218)
GREEN = pygame.Color(127, 227, 155)
YELLOW = pygame.Color(255, 211, 121)
RED = pygame.Color(255, 127, 119)
HELP_LAUNCH_RECT = pygame.Rect(1140, 666, 124, 38)
HELP_PAGE_SIZE = 16
MENU_STATES = {"main_menu", "pause", "settings", "controls", "pad_buttons", "saves", "save_rename", "save_copy", "confirm", "navigation", "flight_help",
               "new_campaign", "new_game_plus", "campaign_over", "gamepad", "statistics", "station", "research", "equipment", "weapon_select", "missions", "shipyard", "sector", "journal", "discovery", "survey_site", "route_planner", "loadouts", "cargo", "expedition", "operation", "hangar", "flight_commands", "builds", "reputation", "wingmen", "offensive", "news", "pilot", "video", "video_confirm", "audio", "accessibility"}
CATALOGS = {"research", "equipment", "weapon_select", "missions", "shipyard", "builds"}


class InterfaceMixin:
    def setup_interface(self):
        self.ui_buttons = []
        self.ui_focus = -1
        self.ui_state = None
        self.hover_help = ""
        self.pending_confirmation = None
        self.rebinding = None
        self.catalog_page = 0
        self.save_page = 0
        self.controls_page = 0
        self.help_page = 0
        self.help_return = 'flight'
        self.navigation_page = 0
        self.save_mode = "load"
        self.modal_return = "main_menu"
        self.pause_return = "flight"
        self.settings_return = "main_menu"
        self.suppress_fire = True
        self.quit_requested = False
        self.preference_delay = 0.0
        self.last_saved = ""
        self.refresh_fonts()
        self.refresh_saves()

    def refresh_fonts(self):
        scale = self.settings["text_scale"]
        fonts = "dejavusans,liberationsans,arial"
        density = getattr(self.screen, "density", 1)
        self.font = Font(fonts, round(18 * scale), density=density)
        self.small = Font(fonts, round(15 * scale), density=density)
        self.big = Font(fonts, round(28 * scale), bold=True, density=density)
        self.title_font = Font(fonts, 52, bold=True, density=density)

    def text(self, value, x, y, width, color=WHITE, font=None, lines=1):
        """Wrap without crossing the reserved rectangle; ellipsize the final line."""
        font = font or self.font
        words = str(value).split()
        rendered = []
        while words and len(rendered) < lines:
            line = words.pop(0)
            while words and font.size(line + " " + words[0])[0] <= width:
                line += " " + words.pop(0)
            if len(rendered) == lines - 1 and words:
                line += " ..."
            while font.size(line)[0] > width and line:
                line = line[:-4].rstrip() + "..." if len(line) > 4 else line[:-1]
            rendered.append(line)
        for i, line in enumerate(rendered):
            self.screen.blit(font.render(line, True, color), (x, y + i * (font.get_linesize() + 2)))
        return len(rendered) * (font.get_linesize() + 2)

    def button(self, rect, label, action, help_text="", enabled=True, accent=False):
        rect = pygame.Rect(rect)
        index = len(self.ui_buttons)
        hover = rect.collidepoint(self.mouse_position())
        focused = index == self.ui_focus
        lit = enabled and (hover or focused)
        draw.rect(self.screen, (29, 64, 76) if accent else (30, 48, 70) if lit else CARD, rect, border_radius=8)
        # A faint top sheen and, when active, a cyan accent bar give cards depth.
        draw.rect(self.screen, ((40, 76, 90) if accent else (36, 56, 80) if lit else (29, 45, 66)),
                  (rect.x + 8, rect.y + 1, rect.w - 16, 1))
        if lit or accent:
            draw.rect(self.screen, CYAN if lit else (62, 150, 160), (rect.x + 3, rect.y + 8, 3, rect.h - 16), border_radius=2)
        draw.rect(self.screen, CYAN if lit else EDGE if enabled else CARD, rect, 2 if focused else 1, border_radius=8)
        self.text(label, rect.x + 14, rect.y + (rect.h - self.font.get_linesize()) // 2, rect.w - 28,
                  WHITE if enabled else DISABLED)
        self.ui_buttons.append({"rect": rect, "action": action, "enabled": enabled, "label": label})
        if hover and help_text:
            self.hover_help = help_text

    def page_panel(self, title, subtitle=""):
        rect = pygame.Rect(48, 28, 1184, 658)
        draw.rect(self.screen, PANEL, rect, border_radius=16)
        draw.rect(self.screen, EDGE, rect, 1, border_radius=16)
        draw.rect(self.screen, CYAN, (76, rect.y, 180, 2))
        draw.rect(self.screen, (38, 96, 110), (256, rect.y, 260, 1))
        self.text(title, 76, 49, 1100, font=self.big)
        self.text(subtitle, 76, 94, 1090, DIM, self.small)
        return rect

    def open_menu(self, state):
        self.play_sound("dock" if state == "station" else "ui")
        self.state = state
        if state == "missions":
            self.refresh_contract_board()
        if state in ("equipment", "weapon_select"):
            self.fitting_choice = None
            self.fitting_page = 0
        self.ui_focus = -1
        self.ui_state = None
        self.catalog_page = 0
        if state in ("shipyard", "builds"):
            self.catalog_page = self.fleet_selection[state] // 4
        self.research_page = 0
        self.suppress_fire = True

    def open_pause(self):
        if self.state not in ("pause", "main_menu", "confirm"):
            self.pause_return = self.state
        self.open_menu("pause")

    def open_settings(self):
        self.settings_return = self.state
        self.open_menu("settings")

    def open_saves(self, mode):
        if self.ironman_blocks("saving and loading by hand"):
            return
        self.modal_return = self.state
        self.save_mode = mode
        self.save_page = 0
        self.refresh_saves()
        self.open_menu("saves")

    def ask(self, title, body, action, exit_choices=False):
        self.pending_confirmation = {"title": title, "body": body, "action": action,
                                     "return": self.state, "exit": exit_choices}
        self.open_menu("confirm")

    def cancel_confirmation(self):
        previous = self.pending_confirmation["return"] if self.pending_confirmation else "pause"
        self.pending_confirmation = None
        self.open_menu(previous)

    def confirm_action(self):
        pending = self.pending_confirmation
        if pending:
            self.pending_confirmation = None
            self.open_menu(pending["return"])
            pending["action"]()

    def request_quit(self):
        if self.state == "confirm" and self.pending_confirmation and self.pending_confirmation["exit"]:
            return
        if self.state == "confirm" and self.pending_confirmation:
            self.state = self.pending_confirmation["return"]
            self.pending_confirmation = None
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

    def persist_preferences(self):
        try:
            settings = dict(self.settings)
            if self.video_pending:
                settings.update(self.video_pending["previous"])
            save_settings(self.data_dir / "settings.json", settings)
            return True
        except (OSError, ValueError) as exc:
            self.notify("Settings could not be saved. Changes apply to this session only.", 5, RED)
            print(f"Settings save failed: {exc}")
            return False

    def setting(self, key, values):
        self.settings[key] = values[(values.index(self.settings[key]) + 1) % len(values)]
        if key == "text_scale":
            self.refresh_fonts()
        if key == "color_palette":
            from palette import apply_palette
            apply_palette(self.settings[key])
        self.apply_accessibility()
        self.persist_preferences()
        self.ui_state = None

    def tick_interface(self, dt):
        self.tick_video()
        if self.preference_delay > 0 and not self.video_pending:
            self.preference_delay -= dt
            if self.preference_delay <= 0:
                self.persist_preferences()

    def back(self):
        if self.rebinding:
            self.rebinding = None
        elif self.state == "confirm":
            self.cancel_confirmation()
        elif self.state == "main_menu":
            self.request_quit()
        elif self.state == "flight":
            if self.show_map:
                self.show_map = False
            else:
                self.open_pause()
        elif self.state == "pause":
            self.open_menu(self.pause_return)
        elif self.state == "audio":
            self.open_menu("settings")
        elif self.state == "settings":
            self.open_menu(self.settings_return)
        elif self.state in ("controls", "gamepad", "accessibility"):
            self.open_menu("settings")
        elif self.state == "pad_buttons":
            if self.pad_capture:
                self.cancel_pad_capture()
            else:
                self.open_menu("gamepad")
        elif self.state == "video":
            self.open_menu(self.video_return)
        elif self.state == "video_confirm":
            self.revert_video()
        elif self.state == "flight_help":
            self.close_help()
        elif self.state == "saves":
            self.open_menu(self.modal_return)
        elif self.state == "save_rename":
            self.close_rename()
        elif self.state == "save_copy":
            self.open_menu("saves")
        elif self.state in ("new_campaign", "campaign_over"):
            self.open_menu("main_menu")
        elif self.state == "new_game_plus":
            self.open_menu("pause")
        elif self.state == "statistics":
            self.open_menu(self.stats_return)
        elif self.state == "expedition":
            self.open_menu(self.expedition_return)
        elif self.state == "operation":
            self.open_menu(self.operation_return)
        elif self.state == "reputation":
            self.open_menu(self.reputation_return)
        elif self.state in ("wingmen", "offensive", "news"):
            self.open_menu("station")
        elif self.state == "pilot":
            self.open_menu(getattr(self, "pilot_return", "station"))
        elif self.state == "builds":
            self.open_menu(self.fleet_return)
        elif self.state == "loadouts":
            self.open_menu(self.fitting_return)
        elif self.state == "journal":
            self.open_menu(self.journal_return)
        elif self.state == "route_planner":
            self.open_menu("sector")
        elif self.state == "survey_site":
            self.open_menu(self.survey_return)
        elif self.state == "discovery":
            self.open_menu(self.discovery_return)
        elif self.state == "flight_commands":
            self.open_menu("flight")
        elif self.state == "navigation":
            self.open_menu("flight")
        elif self.state == "station":
            self.docked = False
            self.open_menu("flight")
        else:
            self.open_menu("station" if self.docked else "flight")

    def route_interface_event(self, event):
        if event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWFOCUSGAINED):
            self.audio.focused = event.type == pygame.WINDOWFOCUSGAINED
            if not self.audio.focused and self.settings["mute_unfocused"]:
                self.audio.reset()
        if self.route_video_preview_event(event):
            return True
        if event.type == pygame.QUIT:
            self.request_quit()
            return True
        if event.type == pygame.WINDOWFOCUSLOST and self.session_active and self.state == "flight":
            self.open_pause()
            return True
        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
            if not self.settings["fullscreen"]:
                self.settings["window_size"] = list(self.window.get_size())
                self.preference_delay = 0.6
            return True
        if self.route_rename_event(event):
            return True
        if self.rebinding:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.rebinding = None
                else:
                    try:
                        rebind(self.settings, self.rebinding, event.key)
                        self.rebinding = None
                        self.persist_preferences()
                    except ValueError as exc:
                        self.notify(str(exc), 4, RED)
                self.ui_state = None
            return True
        if event.type == pygame.KEYDOWN:
            if self.state == 'flight_help' and event.key == self.settings['bindings']['Help']:
                self.close_help()
                return True
            if event.key == pygame.K_ESCAPE:
                self.back()
                return True
            if event.key == pygame.K_F11 and self.state != "confirm":
                self.toggle_fullscreen()
                return True
            if self.state != "confirm" and self.session_active:
                if event.key == pygame.K_F5:
                    self.request_save()
                    return True
                if event.key == pygame.K_F9:
                    self.request_load(self.save_path())
                    return True
        if self.state == 'flight' and not self.show_map and event.type == pygame.MOUSEBUTTONDOWN:
            if HELP_LAUNCH_RECT.collidepoint(self.window_to_game(event.pos)):
                if event.button == 1: self.toggle_help()
                self.suppress_fire = True
                return True
        if self.state not in MENU_STATES:
            return False
        # Rebuild click targets after transitions so an old page cannot activate.
        if self.ui_state != self.state:
            self.draw_interface()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.window_to_game(event.pos)
            for item in self.ui_buttons:
                if item["enabled"] and item["rect"].collidepoint(pos):
                    item["action"]()
                    self.ui_state = None
                    break
            self.suppress_fire = True
        elif event.type == pygame.MOUSEWHEEL:
            self.change_page(-1 if event.y > 0 else 1)
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_TAB, pygame.K_DOWN, pygame.K_UP):
                step = -1 if event.key == pygame.K_UP or (event.key == pygame.K_TAB and getattr(event, "mod", 0) & pygame.KMOD_SHIFT) else 1
                enabled = [i for i, b in enumerate(self.ui_buttons) if b["enabled"]]
                if enabled:
                    self.ui_focus = enabled[(enabled.index(self.ui_focus) + step) % len(enabled)] if self.ui_focus in enabled else enabled[0 if step > 0 else -1]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and 0 <= self.ui_focus < len(self.ui_buttons):
                button = self.ui_buttons[self.ui_focus]
                if button["enabled"]:
                    button["action"]()
                    self.ui_state = None
            elif event.key in (pygame.K_PAGEDOWN, pygame.K_n) and self.state != "station":
                self.change_page(1)
            elif event.key in (pygame.K_PAGEUP, pygame.K_b):
                self.change_page(-1)
            elif self.state == "station":
                actions = {pygame.K_r: self.repair_at_station, pygame.K_1: lambda: self.open_menu("research"),
                           pygame.K_2: lambda: self.open_menu("equipment"), pygame.K_3: lambda: self.open_menu("missions"),
                           pygame.K_4: lambda: self.open_menu("shipyard"), pygame.K_5: lambda: self.open_menu("sector"),
                           pygame.K_s: lambda: self.open_saves("save"), pygame.K_l: lambda: self.open_saves("load"),
                           pygame.K_k: self.open_journal, pygame.K_o: self.open_story, pygame.K_6: lambda: self.open_menu("cargo"), pygame.K_7: self.open_hangar, pygame.K_8: self.open_reputation, pygame.K_9: self.open_wingmen, pygame.K_0: self.open_offensive, pygame.K_n: self.open_news, pygame.K_p: self.open_pilot}
                if event.key in actions:
                    actions[event.key]()
            elif self.state in ("equipment", "weapon_select") and pygame.K_1 <= event.key <= pygame.K_4:
                self.select_fitting_choice(self.fitting_page*4 + event.key-pygame.K_1)
            elif self.state in CATALOGS and pygame.K_1 <= event.key <= pygame.K_4:
                items = self.catalog_items()
                index = self.catalog_page * 4 + event.key - pygame.K_1
                if index < len(items):
                    items[index][2]()
            elif self.state == "equipment" and event.key == pygame.K_w:
                self.open_menu("weapon_select")
            elif self.state == "weapon_select" and event.key == pygame.K_e:
                self.open_menu("equipment")
            elif self.state == "pause" and event.key == self.settings["bindings"]["Pause"]:
                self.back()
            elif self.state in ("sector", "route_planner"):
                keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0, pygame.K_MINUS, pygame.K_EQUALS]
                if event.key in keys:
                    index = keys.index(event.key)
                    if index < len(self.systems):
                        if self.state == "route_planner": self.route_selection = index
                        else: self.sector_selection = index
        return True

    def change_page(self, step):
        if self.state == 'video':
            self.change_video_page(step)
        elif self.state == 'flight_help':
            self.help_page = max(0, min((len(DEFAULT_BINDINGS)-1)//HELP_PAGE_SIZE, self.help_page+step))
        elif self.state in ("equipment", "weapon_select"):
            self.fitting_page = max(0, min((len(self.fitting_choices())-1)//4, self.fitting_page+step))
        elif self.state in CATALOGS:
            self.catalog_page = max(0, min((len(self.catalog_items()) - 1)//4, self.catalog_page + step))
            self.research_page = self.catalog_page
        elif self.state == "saves":
            rows = self.visible_save_rows()
            self.save_page = max(0, min((len(rows)-1)//4, self.save_page + step))
        elif self.state == "controls":
            self.controls_page = max(0, min((len(DEFAULT_BINDINGS)-1)//7, self.controls_page + step))
        elif self.state == "journal" and self.journal_tab == "Records":
            self.journal_page = max(0, min((len(self.exploration["journal"])-1)//4, self.journal_page+step))
        elif self.state == "navigation":
            self.navigation_page = max(0, min((len(self.navigation_items())-1)//5, self.navigation_page + step))
        elif self.state == "news":
            self.news_page_step(step)
        elif self.state == "statistics" and self.stats_tab == "achievements":
            from achievements import ACHIEVEMENTS, PAGE_SIZE
            self.achievement_page = max(0, min((len(ACHIEVEMENTS)-1)//PAGE_SIZE, self.achievement_page + step))
        self.ui_focus = -1
        self.ui_state = None

    def draw_interface(self):
        self.ui_buttons = []
        self.hover_help = ""
        self.ui_state = self.state
        if self.state not in MENU_STATES:
            return
        shade = pygame.Surface((1280, 720), pygame.SRCALPHA)
        shade.fill((3, 8, 16, 210))
        self.screen.blit(shade, (0, 0))
        if self.state in ("equipment", "weapon_select"):
            self.draw_fitting()
        elif self.state in ("shipyard", "builds"):
            self.draw_fleet()
        elif self.state in CATALOGS:
            self.draw_catalog()
        else:
            getattr(self, "menu_" + self.state)()
        if self.hover_help:
            self.text(self.hover_help, 78, 657, 1110, CYAN, self.small)

    def menu_main_menu(self):
        from visual_fx import title_backdrop, engine_glow
        pygame.Surface.blit(self.screen, title_backdrop(self.screen.get_size(), getattr(self.screen, "density", 1)), (0, 0))
        pulse = 0.9 if self.settings["reduce_flashes"] else 0.8 + 0.2 * math.sin(pygame.time.get_ticks() / 90)
        engine_glow(self.screen, (292, 340), -90, 34, 10, (110, 185, 255), 0.9, pulse)
        self.screen.blit(self.assets.ships["horizon"], (254, 302))
        self.text("STARFALL", 84, 105, 600, font=self.title_font)
        self.text("FRONTIER", 84, 170, 600, CYAN, self.title_font)
        self.text("Your next expedition starts here.", 86, 480, 540, WHITE, self.big, 2)
        self.text("Explore. Upgrade. Find your way home.", 86, 590, 540, DIM)
        self.text(f"v{VERSION}  /  Linux edition", 86, 657, 530, DIM, self.small)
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
            self.button((735, 140 + index * step, 450, step - 12), label, action, enabled=enabled, accent=index == 0)

    def menu_pause(self):
        from campaign_mode import campaign_label
        ironman = self.session_active and self.ironman()
        self.page_panel("Flight paused", f"{campaign_label(self.campaign)}. Esc resumes. " +
                        ("This ironman campaign saves itself." if ironman else "F5 quicksaves; F9 loads Quicksave."))
        actions = [("Resume", self.back, True), ("Save game", lambda: self.open_saves("save"), not ironman),
                   ("Load game", lambda: self.open_saves("load"), not ironman), ("Settings", self.open_settings, True),
                   ("Difficulty: " + self.difficulty()["name"], self.cycle_difficulty, not ironman),
                   ("Exploration journal", self.open_journal, True),
                   ("Statistics / achievements", self.open_statistics, True), ("Pilot skills", self.open_pilot, True),
                   ("Flight help", self.toggle_help, True), ("Faction reputation", self.open_reputation, True),
                   ("Main menu" + (" (saves)" if ironman else ""), self.leave_to_main_menu, True), ("Quit game", self.request_quit, True)]
        if self.session_active and self.first_flight_active():
            actions.insert(8, ("Skip first flight", self.request_skip_first_flight, True))
        if self.new_game_plus_unlocked():
            actions.insert(len(actions) - 2, ("New Game+", self.open_new_game_plus, True))
        step = 46 if len(actions) <= 11 else 43 if len(actions) == 12 else 40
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

    def menu_settings(self):
        self.page_panel("Settings", "Video changes require Keep. Other preferences save automatically.")
        actions = [("Video / resolution settings", self.open_video),
                   ("Sound / atmosphere", lambda: self.open_menu("audio")),
                   ("Accessibility: text size, colors, captions...", lambda: self.open_menu("accessibility")),
                   ("Autosaves: " + ("On" if self.settings["autosave"] else "Off"), lambda: self.setting("autosave", [True, False])),
                   (f"Timed autosave: every {self.settings['autosave_minutes']} minutes", lambda: self.setting("autosave_minutes", [2, 5, 10])),
                   ("Flight controls / key bindings", lambda: self.open_menu("controls")),
                   ("Controller / gamepad", lambda: self.open_menu("gamepad")),
                   ("Open flight help", self.toggle_help)]
        for i, (label, action) in enumerate(actions):
            self.button((225, 132+i*52, 830, 44), label, action)
        self.button((76, 604, 210, 44), "Back", self.back)
        self.text("Mouse aiming uses your desktop pointer speed. Menus support Tab, arrows, Enter, clicks, and a controller.", 310, 606, 870, DIM, self.small, 2)

    def draw_palette_swatches(self, x, y):
        """Good / warning / danger / info chips beside the Colors button, in the active palette."""
        for i, (color, label) in enumerate(((GREEN, "OK"), (YELLOW, "!"), (RED, "X"), (CYAN, "i"))):
            rect = pygame.Rect(x + i * 38, y + 6, 32, 32)
            draw.rect(self.screen, color, rect, border_radius=6)
            self.text(label, rect.x + 3, rect.y + 5, 31, PANEL, self.small)

    def toggle_help(self):
        if self.state == 'flight_help':
            self.close_help()
        else:
            self.help_return = self.state
            self.help_page = 0
            self.open_menu('flight_help')

    def close_help(self):
        self.open_menu(self.help_return)

    def menu_controls(self):
        self.page_panel("Flight controls", "Select an action, then press a key. Conflicting bindings swap; Esc cancels. Arrow keys also move.")
        names = list(DEFAULT_BINDINGS)
        for i, action in enumerate(names[self.controls_page*7:self.controls_page*7+7]):
            key = pygame.key.name(self.settings["bindings"][action]).upper()
            name = "Travel / sector map" if action == "Sector map" else action
            label = f"{name}:  {key}" if self.rebinding != action else f"{name}:  PRESS A KEY..."
            self.button((165, 133+i*63, 950, 51), label, lambda a=action: setattr(self, "rebinding", a), accent=self.rebinding == action)
        self.button((76, 604, 170, 44), "Back", self.back)
        self.button((267, 604, 220, 44), "Reset controls", self.reset_bindings)
        self.button((770, 604, 195, 44), "Previous", lambda: self.change_page(-1), enabled=self.controls_page > 0)
        self.button((982, 604, 215, 44), "Next page", lambda: self.change_page(1), enabled=self.controls_page < (len(DEFAULT_BINDINGS)-1)//7)

    def reset_bindings(self):
        self.settings["bindings"] = dict(DEFAULT_BINDINGS)
        self.persist_preferences()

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
                if campaign["difficulty"] != "standard" or campaign["ironman"]:
                    system = f"{system} ({campaign_label(campaign)})"
            except ValueError:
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

    def page_footer(self, page, total, page_size):
        count = max(1, math.ceil(total/page_size))
        self.button((76, 604, 170, 44), "Back", self.back)
        self.text(f"Page {page+1} / {count}", 550, 615, 180, DIM, self.small)
        self.button((770, 604, 195, 44), "Previous", lambda: self.change_page(-1), enabled=page > 0)
        self.button((982, 604, 215, 44), "Next page", lambda: self.change_page(1), enabled=page < count-1)

    def menu_station(self):
        self.page_panel("Frontier station", f"Credits {self.player.credits} | {self.station_terms()}")
        self.button((514, 45, 164, 40), "Pilot [P]", self.open_pilot, "Spend skill points and check your pilot level.",
                    accent=self.skill_points() > 0)
        if self.at_offensive_station():
            self.button((694, 45, 172, 40), "Battle [0]", self.open_offensive, "Pick a side in the battle for this station.", accent=True)
        self.button((882, 45, 316, 40), "Faction reputation [8]", self.open_reputation)
        cost = self.station_repair_cost()
        entries = [(f"Repair ship  [R]  /  {cost} credits", self.repair_at_station, "Restore hull and shields at this station."),
                   ("Research lab  [1]", lambda: self.open_menu("research"), "Spend materials to unlock equipment and improvements."),
                   ("Equipment bay  [2]", lambda: self.open_menu("equipment"), "Fit engines, shields, utilities, rigs, and weapons."),
                   ("Mission board  [3]", lambda: self.open_menu("missions"), "Accept missions, track an objective, and claim rewards."),
                   ("Shipyard  [4]", lambda: self.open_menu("shipyard"), "Compare and purchase ship hulls."),
                   ("Sector travel  [5]", lambda: self.open_menu("sector"), "Choose a destination and review the fuel cost."),
                   ("Save game  [S]", lambda: self.open_saves("save"), "Choose a manual save slot."),
                   ("Load game  [L]", lambda: self.open_saves("load"), "Open a save or recover its backup."),
                   ("Cargo exchange [6]", lambda: self.open_menu("cargo"), "Sell surplus from ship or local storage. Mission materials are reserved."),
                   ("Station hangar [7]", self.open_hangar, "Store materials locally, retrieve cargo, and inspect other station stocks."),
                   ("Wingmen [9]", self.open_wingmen, "Hire pilots to fly beside you."),
                   ("Sector news [N]" + (f"  /  {unread} new" if (unread := self.unread_news()) else ""), self.open_news,
                    "Battles, takeovers, unrest and market shortages across the frontier.")]
        for i, (label, action, help_text) in enumerate(entries):
            self.button((76+(i%2)*572, 140+(i//2)*69, 550, 59), label, action, help_text)
        self.button((76, 566, 360, 62), "Undock  [Esc]", self.back, accent=True)
        self.button((454, 566, 360, 62), "Journal / fabrication [K]", self.open_journal)
        self.button((832, 566, 366, 62), f"{self.story_label()} [O]", self.open_story)

    def catalog_items(self):
        if self.state in ("shipyard", "builds"):
            return self.fleet_rows()
        cat = self.catalog
        rows = []
        if self.state == "research":
            for idx, (key, item) in enumerate(cat["research"].items()):
                done = key in self.player.unlocked_research
                cost = ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in item["cost"].items())
                def unlock(index=idx):
                    self.research_page = index//4
                    self.try_research(index%4)
                rows.append((item["name"] + (" / UNLOCKED" if done else ""), item["desc"]+" | Cost: "+cost, unlock, item["desc"]))
        elif self.state == "equipment":
            for idx, (category, key, item) in enumerate(self.available_module_items()):
                status = "EQUIPPED" if key in list(self.player.modules.values())+self.player.extra_utilities+self.player.rigs else "OWNED" if key in self.player.owned_modules else f"{item.get('price', 0)} credits"
                rows.append((f"{item['name']} / {status}", f"{category.title()} | {item.get('desc', '')}", lambda i=idx: self.try_buy_or_equip_module(i), item.get("desc", "")))
        elif self.state == "weapon_select":
            for idx, key in enumerate(self.available_weapons()):
                item = cat["weapons"][key]
                status = "OWNED" if key in self.player.owned_weapons else str({"plasma_launcher":680,"railgun":1050}.get(key,0))+" credits"
                detail = f"Damage {item['damage']} | Cooldown {item['cooldown']}s | Energy {item['energy']} | Range {item['range']} | {status}"
                rows.append((item["name"], detail, lambda i=idx: self.try_equip_weapon(i), "Equip into the highlighted weapon slot above."))
        elif self.state == "missions":
            from contract_board import is_offer
            for idx, mission in enumerate(self.board_missions()):
                system = next(s.name for s in self.systems if s.system_id == mission.system_id)
                from reputation import FACTIONS, mission_faction
                sponsor = FACTIONS[mission_faction(mission)]["short"]
                reward = ", ".join(f"{v} {k.replace('_',' ')}" for k,v in mission.reward.items())
                reward = f"+10 {sponsor} reputation, " + reward
                def mission_action(index=idx, mid=mission.mission_id):
                    self.accept_or_claim_mission(index)
                    self.tracked_mission = mid
                tag = "Contract" if is_offer(mission) else "Standing"
                hint = (" Click to hand in the cargo here." if mission.mission_type == "delivery" and mission.active and not mission.completed
                        else " Click to accept, track, or claim.")
                where = f"Deliver to {system}" if mission.mission_type == "delivery" else system
                rows.append((f"{tag}: {mission.title} / {self.contract_status(mission)}", f"{where} | Reward: {reward}", mission_action, mission.text + hint))
        elif self.state == "shipyard":
            for idx, (key, item) in enumerate(cat["ships"].items()):
                status = "CURRENT" if self.player.ship_id == key else "OWNED" if key in self.player.owned_ships else f"{item['price']} credits"
                from fitting import HULL_FITTING
                fit = HULL_FITTING[key]
                detail = f"Hull {item['hull']} | Shield {item['shield']} | Speed {item['speed']} | Cargo {item['cargo']} | Power {fit['power']} / CPU {fit['cpu']} | {fit['utilities']} utilities / {fit['rigs']} rigs"
                rows.append((item["name"]+" / "+status, detail, lambda i=idx: self.try_buy_ship(i), item["description"]))
        return rows

    def draw_catalog(self):
        titles = {"research":"Research lab", "equipment":"Equipment bay", "weapon_select":"Weapon fitting", "missions":"Mission board", "shipyard":"Shipyard"}
        self.page_panel(titles[self.state], f"Credits {self.player.credits} | Click a card or use 1-4. N / B or mouse wheel changes pages. Esc returns.")
        if self.state == "equipment":
            self.button((76, 124, 550, 42), "Manage weapons  [W]", lambda: self.open_menu("weapon_select"))
            self.button((648, 124, 550, 42), "Exploration fabrication", lambda: (self.open_journal(), setattr(self,"journal_tab","Blueprints")))
        elif self.state == "weapon_select":
            for slot in range(3):
                self.button((76+slot*378, 124, 364, 42), f"Fit into weapon slot {slot+1}", lambda i=slot: setattr(self.player, "selected_weapon", i), accent=self.player.selected_weapon==slot)
        elif self.state == "missions":
            self.button((76, 124, 720, 42), f"Story contract: Operation {self.story_label()}", self.open_story)
            active = next((m for m in self.missions if m.mission_id == self.tracked_mission), None)
            self.button((814, 124, 384, 42), "Abandon tracked (-5 rep)", self.request_abandon_mission,
                        "Track an unfinished active mission, then abandon it with confirmation.",
                        enabled=bool(active and active.active and not active.completed and not active.claimed))
        else:
            resources = " | ".join(f"{k.replace('_',' ')}: {self.material_balance(k):g}" for k in self.player.inventory if self.material_balance(k))
            self.text("Spendable (ship + local hangar; reserves excluded): " + (resources or "none"), 76, 124, 1120, CYAN, self.small, 2)
        rows = self.catalog_items()
        self.catalog_page = max(0, min(self.catalog_page, max(0,(len(rows)-1)//4)))
        for index, (title, detail, action, help_text) in enumerate(rows[self.catalog_page*4:self.catalog_page*4+4]):
            rect = pygame.Rect(76, 182+index*100, 1122, 90)
            self.button(rect, "", action, help_text)
            self.text(f"{index+1}. {title}", rect.x+16, rect.y+8, rect.w-32)
            self.text(detail, rect.x+16, rect.y+39, rect.w-32, DIM, self.small, 2)
        if not rows:
            self.text("No available entries. Return later as you progress.", 90, 220, 1050, DIM)
        self.page_footer(self.catalog_page, len(rows), 4)

    def menu_flight_help(self):
        draw.rect(self.screen, PANEL, (160,116,960,488), border_radius=12)
        self.text('Flight controls',188,137,904,CYAN,self.big)
        key = pygame.key.name(self.settings['bindings']['Help']).upper()
        self.text(f'Paused. Close with Esc, {key}, or the Close button.',188,184,904,WHITE,self.small)
        names = list(DEFAULT_BINDINGS)
        for index, action in enumerate(names[self.help_page*HELP_PAGE_SIZE:self.help_page*HELP_PAGE_SIZE+HELP_PAGE_SIZE]):
            column,row = divmod(index,8)
            binding = pygame.key.name(self.settings['bindings'][action]).upper()
            self.text(f'{binding}: {action}',188+column*452,229+row*28,428,DIM,self.small)
        self.text('Mouse: aim / left-click fires / right-click selects targets. Arrow keys also move.',188,465,904,DIM,self.small,2)
        self.text('1-3: weapons | F5: save | F9: load | F11: fullscreen | Controller: Settings > Controller',188,511,904,DIM,self.small)
        self.button((188,548,210,38),'Previous',lambda:self.change_page(-1),enabled=self.help_page>0)
        self.text(f'{self.help_page+1} / {(len(names)+HELP_PAGE_SIZE-1)//HELP_PAGE_SIZE}',420,556,100,DIM,self.small)
        self.button((528,548,210,38),'Next page',lambda:self.change_page(1),enabled=(self.help_page+1)*HELP_PAGE_SIZE<len(names))
        self.button((814,548,278,38),'Close [Esc]',self.close_help,accent=True)

    def draw_notifications(self):
        if self.state in MENU_STATES or self.show_map:
            if self.notifications:
                draw.rect(self.screen, PANEL, (64, 651, 1150, 32), border_radius=6)
                notice = self.notifications[0]
                self.text(notice.text, 78, 657, 1110, notice.color, self.small)
            return
        y=162
        for notice in self.notifications[:1]:
            font=self.small
            height=2*(font.get_linesize()+2)+14
            draw.rect(self.screen,PANEL,(274,y,640,height),border_radius=8)
            self.text(notice.text,288,y+7,612,notice.color,font,2)
            y+=height+7

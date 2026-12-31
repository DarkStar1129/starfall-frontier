"""The interface core: colors, text, buttons, panels, moving between screens, preferences and notices.

The screens live in session_menus, menus and the feature modules; menu_input handles their input.
"""

import pygame
import ui_style
from rendering import draw, Font
from preferences import save_settings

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
               "new_campaign", "new_game_plus", "challenge_setup", "challenge_runs", "challenge", "campaign_over", "gamepad", "statistics", "station", "research", "equipment", "weapon_select", "missions", "shipyard", "sector", "journal", "discovery", "survey_site", "route_planner", "loadouts", "cargo", "expedition", "operation", "hangar", "flight_commands", "builds", "reputation", "wingmen", "outpost", "faction_story", "ashfall", "finale", "finale_allies", "epilogue", "paint", "captains_log", "simulator", "arena", "warlords", "freighters", "passengers", "mystery", "hail", "board", "inspection", "black_market", "offensive", "news", "pilot", "weapon_upgrades", "video", "video_confirm", "audio", "accessibility"}
ICON_SIZE, ICON_SPACE = 22, 32
CATALOGS = {"research", "equipment", "weapon_select", "missions", "shipyard", "builds"}

# Where Back leads from each screen; screens not listed return to the station or to flight.
BACK_TO = {"audio": "settings", "controls": "settings", "gamepad": "settings", "accessibility": "settings",
           "pad_buttons": "gamepad", "save_copy": "saves", "new_campaign": "main_menu", "campaign_over": "main_menu", "challenge_setup": "new_campaign",
           "new_game_plus": "pause", "finale_allies": "finale", "wingmen": "station", "offensive": "station", "news": "station", "simulator": "station", "warlords": "station", "freighters": "station", "passengers": "station", "black_market": "cargo",
           "route_planner": "sector", "flight_commands": "flight", "navigation": "flight"}
# Screens that return to wherever they were opened from: the attribute that remembers it.
BACK_TO_CALLER = {"pause": "pause_return", "settings": "settings_return", "video": "video_return", "saves": "modal_return",
                  "statistics": "stats_return", "challenge": "challenge_return", "challenge_runs": "runs_return", "expedition": "expedition_return", "operation": "operation_return", "outpost": "outpost_return", "mystery": "mystery_return", "faction_story": "story_return", "ashfall": "ashfall_return", "finale": "finale_return", "epilogue": "epilogue_return", "paint": "paint_return", "captains_log": "log_return",
                  "reputation": "reputation_return", "pilot": "pilot_return", "weapon_upgrades": "upgrade_return", "builds": "fleet_return",
                  "loadouts": "fitting_return", "journal": "journal_return", "survey_site": "survey_return",
                  "discovery": "discovery_return"}
# Screens where leaving does something more: the method to call.
BACK_ACTIONS = {"confirm": "cancel_confirmation", "main_menu": "request_quit", "video_confirm": "revert_video",
                "flight_help": "close_help", "save_rename": "close_rename", "station": "undock", "inspection": "close_inspection", "arena": "back_from_arena"}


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
        self.pilot_return = "station"
        self.outpost_return = "flight"
        self.upgrade_return = "station"
        self.upgrade_choice = None
        self.settings_return = "main_menu"
        self.suppress_fire = True
        self.quit_requested = False
        self.preference_delay = 0.0
        self.last_saved = ""
        self.backdrop = self.backdrop_key = self.page_picture = None
        self.refresh_fonts()
        self.refresh_saves()

    def refresh_fonts(self):
        scale = self.settings["text_scale"]
        density = getattr(self.screen, "density", 1)
        self.font = Font(round(18 * scale), density=density)
        self.small = Font(round(15 * scale), density=density)
        self.big = Font(round(28 * scale), bold=True, density=density)
        self.title_font = Font(52, bold=True, density=density)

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

    def button(self, rect, label, action, help_text="", enabled=True, accent=False, icon=""):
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
        left = 14
        if icon and self.font.size(label)[0] <= rect.w - 28 - ICON_SPACE:     # The words come first.
            ui_style.icon(self.screen, icon, (rect.x + 14, rect.centery - ICON_SIZE / 2), ICON_SIZE,
                          DISABLED if not enabled else WHITE if lit else CYAN)
            left += ICON_SPACE
        self.text(label, rect.x + left, rect.y + (rect.h - self.font.get_linesize()) // 2, rect.w - 14 - left,
                  WHITE if enabled else DISABLED)
        self.ui_buttons.append({"rect": rect, "action": action, "enabled": enabled, "label": label})
        if hover and help_text:
            self.hover_help = help_text

    def page_panel(self, title, subtitle=""):
        rect = pygame.Rect(48, 28, 1184, 658)
        self.draw_page(rect)
        draw.rect(self.screen, CYAN, (76, rect.y, 180, 2))
        draw.rect(self.screen, (38, 96, 110), (256, rect.y, 260, 1))
        self.text(title, 76, 49, 1100, font=self.big)
        self.text(subtitle, 76, 94, 1090, DIM, self.small)
        return rect

    def draw_page(self, rect):
        """The panel behind a screen. Kept as one opaque picture with what is behind it, which is quick to draw."""
        key = (self.backdrop_key, tuple(PANEL), tuple(EDGE))
        if self.page_picture is None or self.page_picture[0] != key:
            draw.rect(self.screen, PANEL, rect, border_radius=16)
            draw.rect(self.screen, EDGE, rect, 1, border_radius=16)
            self.page_picture = (key, self.screen.subsurface(self.screen.rect(rect)).copy())
        pygame.Surface.blit(self.screen, self.page_picture[1], self.screen.rect(rect))

    def draw_backdrop(self):
        """Behind screens and the map: the view outside, out of focus. It stands still, so one picture is enough."""
        size = self.screen.get_size()
        key = (size, self.session_id, self.current_system, tuple(self.player.pos), bool(self.simulation), self.settings['high_contrast'])
        if self.backdrop_key != key:
            self.draw_space()
            small = pygame.transform.smoothscale(self.screen, (size[0] // 10, size[1] // 10))
            small = pygame.transform.smoothscale(pygame.transform.smoothscale(small, (size[0] // 20, size[1] // 20)), (size[0] // 4, size[1] // 4))
            self.backdrop = pygame.transform.smoothscale(small, size)
            pygame.Surface.blit(self.screen, self.backdrop, (0, 0))
            self.screen.shade((3, 8, 16), 165)
            self.backdrop, self.backdrop_key = pygame.Surface.copy(self.screen), key
        pygame.Surface.blit(self.screen, self.backdrop, (0, 0))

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
        """Esc, the Back buttons and the controller's B button."""
        if self.rebinding:
            self.rebinding = None
        elif self.state == "pad_buttons" and self.pad_capture:
            self.cancel_pad_capture()
        elif self.state == "flight":
            if self.show_map:
                self.show_map = False
            else:
                self.open_pause()
        elif self.state in BACK_ACTIONS:
            getattr(self, BACK_ACTIONS[self.state])()
        elif self.state in BACK_TO_CALLER:
            self.open_menu(getattr(self, BACK_TO_CALLER[self.state]))
        elif self.state in BACK_TO:
            self.open_menu(BACK_TO[self.state])
        else:
            self.open_menu("station" if self.docked else "flight")

    def undock(self):
        self.docked = False
        self.open_menu("flight")

    def draw_interface(self):
        self.ui_buttons = []
        self.hover_help = ""
        self.ui_state = self.state
        if self.state not in MENU_STATES:
            return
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

    def draw_notifications(self):
        if self.state in MENU_STATES or self.show_map:
            if self.notifications:
                draw.rect(self.screen, PANEL, (64, 651, 1150, 32), border_radius=6)
                notice = self.notifications[0]
                self.text(notice.text, 78, 657, 1110, notice.color, self.small)
            return
        y=162
        for notice in self.notifications[:2]:
            font=self.small
            lines=1 if font.size(notice.text)[0]<=612 else 2
            height=lines*(font.get_linesize()+2)+12
            draw.rect(self.screen,PANEL,(274,y,640,height),border_radius=8)
            self.text(notice.text,288,y+7,612,notice.color,font,2)
            y+=height+7

"""Mouse and keyboard input for menus, and the shortcuts that work everywhere (Esc, F5, F9, F11)."""
import pygame

from interface import CATALOGS, HELP_LAUNCH_RECT, HELP_PAGE_SIZE, MENU_STATES, RED
from preferences import DEFAULT_BINDINGS, rebind

# The sector map and route planner pick a system with these, in order.
SYSTEM_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9,
               pygame.K_0, pygame.K_MINUS, pygame.K_EQUALS]


class MenuInputMixin:
    def route_interface_event(self, event):
        """Handle an event for the interface. True when flight must not see it."""
        if event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWFOCUSGAINED):
            self.audio.focused = event.type == pygame.WINDOWFOCUSGAINED
            if not self.audio.focused and self.settings["mute_unfocused"]:
                self.audio.reset()
        if self.route_video_preview_event(event) or self.route_window_event(event) or self.route_rename_event(event):
            return True
        if self.rebinding:
            if event.type == pygame.KEYDOWN:
                self.capture_binding(event.key)
            return True
        if event.type == pygame.KEYDOWN and self.route_global_key(event.key):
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
            self.click_button(self.window_to_game(event.pos))
        elif event.type == pygame.MOUSEWHEEL:
            self.change_page(-1 if event.y > 0 else 1)
        elif event.type == pygame.KEYDOWN:
            self.route_menu_key(event)
        return True

    def route_window_event(self, event):
        if event.type == pygame.QUIT:
            self.request_quit()
            return True
        if event.type == pygame.WINDOWFOCUSLOST and (self.session_active or self.simulation) and self.state == "flight":
            self.open_pause()
            return True
        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
            if not self.settings["fullscreen"]:
                self.settings["window_size"] = list(self.window.get_size())
                self.preference_delay = 0.6
            return True
        return False

    def capture_binding(self, key):
        """The key pressed while Flight controls waits for a new binding. Esc cancels."""
        if key == pygame.K_ESCAPE:
            self.rebinding = None
        else:
            try:
                rebind(self.settings, self.rebinding, key)
                self.rebinding = None
                self.persist_preferences()
            except ValueError as exc:
                self.notify(str(exc), 4, RED)
        self.ui_state = None

    def route_global_key(self, key):
        """Keys that work in flight and in every menu."""
        if self.state == 'flight_help' and key == self.settings['bindings']['Help']:
            self.close_help()
        elif key == pygame.K_ESCAPE:
            self.back()
        elif key == pygame.K_F11 and self.state != "confirm":
            self.toggle_fullscreen()
        elif key == pygame.K_F5 and self.state != "confirm" and self.session_active:
            self.request_save()
        elif key == pygame.K_F9 and self.state != "confirm" and self.session_active:
            self.request_load(self.save_path())
        else:
            return False
        return True

    def click_button(self, pos):
        for item in self.ui_buttons:
            if item["enabled"] and item["rect"].collidepoint(pos):
                item["action"]()
                self.ui_state = None
                break
        self.suppress_fire = True

    def move_focus(self, step):
        enabled = [i for i, b in enumerate(self.ui_buttons) if b["enabled"]]
        if enabled:
            self.ui_focus = (enabled[(enabled.index(self.ui_focus) + step) % len(enabled)] if self.ui_focus in enabled
                             else enabled[0 if step > 0 else -1])

    def route_menu_key(self, event):
        key = event.key
        number = key - pygame.K_1
        if key in (pygame.K_TAB, pygame.K_DOWN, pygame.K_UP):
            back = key == pygame.K_UP or (key == pygame.K_TAB and getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
            self.move_focus(-1 if back else 1)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) and 0 <= self.ui_focus < len(self.ui_buttons):
            button = self.ui_buttons[self.ui_focus]
            if button["enabled"]:
                button["action"]()
                self.ui_state = None
        elif self.state == "station" and key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.move_focus_sideways(-1 if key in (pygame.K_LEFT, pygame.K_PAGEUP) else 1)
        elif key in (pygame.K_PAGEDOWN, pygame.K_n) and self.state != "station":
            self.change_page(1)
        elif key in (pygame.K_PAGEUP, pygame.K_b):
            self.change_page(-1)
        elif self.state == "station":
            action = self.station_keys().get(key)
            if action:
                action()
        elif self.state == "arena" and 0 <= number < 9:
            self.take_upgrade(number)
        elif self.state in ("equipment", "weapon_select") and key == pygame.K_u:
            self.open_weapon_upgrades()
        elif self.state in ("equipment", "weapon_select") and 0 <= number < 4:
            self.select_fitting_choice(self.fitting_page * 4 + number)
        elif self.state in CATALOGS and 0 <= number < 4:
            items = self.catalog_items()
            index = self.catalog_page * 4 + number
            if index < len(items):
                items[index][2]()
        elif self.state == "equipment" and key == pygame.K_w:
            self.open_menu("weapon_select")
        elif self.state == "weapon_select" and key == pygame.K_e:
            self.open_menu("equipment")
        elif self.state == "pause" and key == self.settings["bindings"]["Pause"]:
            self.back()
        elif self.state in ("sector", "route_planner") and key in SYSTEM_KEYS:
            shown = self.region_indices(self.chart_region("route_selection" if self.state == "route_planner" else "sector_selection"))
            index = shown[SYSTEM_KEYS.index(key)] if SYSTEM_KEYS.index(key) < len(shown) else len(self.systems)
            if index < len(self.systems):
                if self.state == "route_planner": self.route_selection = index
                else: self.sector_selection = index

    def station_keys(self):
        return {pygame.K_r: self.repair_at_station,
                pygame.K_1: lambda: self.open_menu("research"), pygame.K_2: lambda: self.open_menu("equipment"),
                pygame.K_3: lambda: self.open_menu("missions"), pygame.K_4: lambda: self.open_menu("shipyard"),
                pygame.K_5: lambda: self.open_menu("sector"), pygame.K_6: lambda: self.open_menu("cargo"),
                pygame.K_7: self.open_hangar, pygame.K_8: self.open_reputation, pygame.K_9: self.open_wingmen,
                pygame.K_0: self.open_offensive, pygame.K_s: lambda: self.open_saves("save"),
                pygame.K_l: lambda: self.open_saves("load"), pygame.K_k: self.open_journal, pygame.K_o: self.open_story,
                pygame.K_n: self.open_news, pygame.K_p: self.open_pilot, pygame.K_u: self.open_weapon_upgrades,
                pygame.K_t: self.open_simulator, pygame.K_v: self.open_warlords, pygame.K_f: self.open_freighters, pygame.K_y: self.open_passengers, pygame.K_x: self.open_signal}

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
        elif self.state == "simulator":
            self.sim_page_step(step)
        elif self.state == "captains_log":
            self.log_page_step(step)
        elif self.state == "statistics" and self.stats_tab == "fights":
            self.fight_page_step(step)
        elif self.state == "statistics" and self.stats_tab == "achievements":
            from achievements import ACHIEVEMENTS, PAGE_SIZE
            self.achievement_page = max(0, min((len(ACHIEVEMENTS)-1)//PAGE_SIZE, self.achievement_page + step))
        self.ui_focus = -1
        self.ui_state = None

"""Settings, key bindings, flight help, the station menu and the catalog screens (research, missions...)."""
import math

import pygame

from interface import CYAN, DIM, GREEN, HELP_PAGE_SIZE, PANEL, RED, WHITE, YELLOW
from preferences import DEFAULT_BINDINGS
from rendering import draw


class MenusMixin:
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

    def page_footer(self, page, total, page_size):
        count = max(1, math.ceil(total/page_size))
        self.button((76, 604, 170, 44), "Back", self.back)
        self.text(f"Page {page+1} / {count}", 550, 615, 180, DIM, self.small)
        self.button((770, 604, 195, 44), "Previous", lambda: self.change_page(-1), enabled=page > 0)
        self.button((982, 604, 215, 44), "Next page", lambda: self.change_page(1), enabled=page < count-1)

    def menu_station(self):
        self.page_panel("Frontier station", f"Credits {self.player.credits} | {self.station_terms()}")
        self.button((514, 45, 164, 40), "Pilot [P]", self.open_pilot, "Spend skill points and check your pilot level.",
                    accent=self.skill_points() > 0, icon="pilot")
        if self.at_offensive_station():
            self.button((694, 45, 172, 40), "Battle [0]", self.open_offensive, "Pick a side in the battle for this station.", accent=True, icon="battle")
        self.button((882, 45, 316, 40), "Faction reputation [8]", self.open_reputation, icon="standing")
        cost = self.station_repair_cost()
        entries = [(f"Repair ship  [R]  /  {cost} credits", self.repair_at_station, "Restore hull and shields at this station."),
                   ("Research lab  [1]", lambda: self.open_menu("research"), "Spend materials to unlock equipment and improvements."),
                   ("Equipment bay  [2]", lambda: self.open_menu("equipment"), "Fit engines, shields, utilities, rigs, and weapons."),
                   ("Mission board  [3]", lambda: self.open_menu("missions"), "Accept missions, track an objective, and claim rewards."),
                   ("Shipyard  [4]", lambda: self.open_menu("shipyard"), "Compare and purchase ship hulls."),
                   ("Sector travel  [5]", lambda: self.open_menu("sector"), "Choose a destination and review the fuel cost."),
                   ("Save game  [S]", lambda: self.open_saves("save"), "Choose a manual save slot."),
                   ("Load game  [L]", lambda: self.open_saves("load"), "Open a save or recover its backup."),
                   ("Cargo exchange [6]", lambda: self.open_menu("cargo"), "Buy and sell goods, or visit the black market. Mission materials are reserved."),
                   ("Station hangar [7]", self.open_hangar, "Store materials locally, retrieve cargo, and inspect other station stocks."),
                   ("Wingmen [9]", self.open_wingmen, "Hire pilots to fly beside you."),
                   ("Sector news [N]" + (f"  /  {unread} new" if (unread := self.unread_news()) else ""), self.open_news,
                    "Battles, takeovers, unrest and market shortages across the frontier."),
                   ("Weapon upgrades [U]", self.open_weapon_upgrades, "Raise a weapon to Mk V and give it a specialty."),
                   ("Combat simulator [T]", self.open_simulator, "Practise against hostiles you have fought, with borrowed ships and weapons if you like.")]
        beside = {"Wingmen [9]": ("Freighters [F]", self.open_freighters, "Hire captains to trade in your spare hulls.", bool(self.freighter_in_trouble()), "freighter"),
                  "Weapon upgrades [U]": ("Passengers [Y]", self.open_passengers, "Carry people who each want something different.", False, "people"),
                  "Combat simulator [T]": ("Signals [X]", self.open_signal, "What mystery signals have left you with.", False, "signal")}
        icons = ("repair", "research", "equipment", "missions", "ship", "travel", "save", "load", "cargo", "hangar", "wing", "news", "upgrade", "simulator")
        for i, (label, action, help_text) in enumerate(entries):
            other = beside.get(label.split("  ")[0])        # Two buttons share this place.
            self.button((76+(i%2)*572, 136+(i//2)*60, 314 if other else 550, 52), label, action, help_text, icon=icons[i])
            if other:
                self.button((76+(i%2)*572+320, 136+(i//2)*60, 230, 52), *other[:3], accent=other[3], icon=other[4])
        self.button((76, 566, 216, 62), "Undock [Esc]", self.back, accent=True, icon="undock")
        self.button((304, 566, 214, 62), "Journal [K]", self.open_journal, "Exploration journal, discoveries and equipment fabrication.", icon="journal")
        self.button((530, 566, 214, 62), "Warlords [V]", self.open_warlords, "Rematches with the warlords you have beaten.",
                    accent=bool(self.rematches["challenge"]), icon="warlord")
        self.button((756, 566, 442, 62), f"{self.story_label()} [O]", self.open_story, icon="story")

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
                    self.follow_story('')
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

"""
Starfall Frontier - Linux-ready space exploration/combat prototype.

Controls
========
Flight:
  W/A/S/D or Arrow Keys   Move/strafe
  Mouse                   Aim
  Left Mouse or Space     Fire selected weapon
  1/2/3                   Select weapon slot
  Tab                     Cycle weapon
  Q                       Scanner pulse
  E                       Interact with station or nearby POI
  M                       Toggle map overlay
  G                       Travel / sector map (jump near station or beacon)
  J                       Local contacts / waypoints
  K                       Exploration journal and blueprints
  O                       Story journal: Silent Forge, then Long Echo
  B / N / I               Approach / orbit / keep at range
  X / Z                   Stop ship / flight command options
  F                       Start / stop mining or salvaging
  Right Mouse             Select a contact
  T / Y / U               Nearest hostile / next hostile / clear target
  L                       Toggle optional aim assist
  R / V / C               Route home / waypoint to target / clear waypoint
  Esc                     Pause menu / back
  F11                     Toggle fullscreen
  P                       Pause
  H                       Open / close paused flight help
  F5 / F9                 Quick save / quick load

Station:
  R Repair, 1 Research, 2 Equipment, 3 Mission Board, 4 Shipyard, 5 Sector Map
  6 Cargo exchange, 7 Station hangar, U Weapon upgrades, O Story operation, S Save, L Load, Esc Back/Undock

Install:
  bash setup_linux.sh
  bash run_linux.sh
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

from platform_support import save_directory

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:
    import pygame
except ImportError:
    print("Pygame is required to run Starfall Frontier.")
    print("On Linux run: bash setup_linux.sh, then bash run_linux.sh")
    print("For Windows there is a download that needs no setup. See README.md.")
    sys.exit(1)

from abilities import AbilitiesMixin
from audio_system import AudioEngine, AudioMixin
from boss_gear import BossGearMixin, empty_trophies
from campaign_mode import CampaignModeMixin, default_campaign
from combat import CombatMixin
from contract_board import ContractBoardMixin, empty_board
from contracts import ContractMixin
from accessibility import SKY_DIM, AccessibilityMixin
from expedition import ExpeditionMixin, empty_expedition
from long_echo import LongEchoMixin, empty_operation
from exploration import ExplorationMixin, empty_exploration
from fitting import FittingMixin
from fleet import FleetMixin
from flight_hud import FlightHudMixin
from gamepad import GamepadMixin
from achievements import AchievementsMixin
from first_flight import FirstFlightMixin, empty_first_flight
from save_manager import SaveManagerMixin
from new_game_plus import NewGamePlusMixin
from territory import TerritoryMixin, initial_territory
from wingmen import WingmenMixin, empty_wingmen
from offensives import OffensivesMixin, empty_offensives
from sector_news import SectorNewsMixin, empty_news
from elites import EliteMixin
from gravity import GravityMixin
from hazards import HazardsMixin
from freighters import FreightersMixin
from mystery_signals import MysteryMixin
from outpost import OutpostMixin
from passengers import PassengersMixin
from paint import PaintMixin, empty_paint
from ashfall import AshfallMixin, empty_ashfall
from epilogue import EpilogueMixin
from finale import FinaleMixin, empty_finale
from boarding import BoardingMixin
from simulator import SimulatorMixin
from arena import ArenaMixin
from warlord_moves import WarlordMovesMixin
from warlords import WarlordsMixin
from smuggling import SmugglingMixin, empty_smuggling
from traffic import TrafficMixin, empty_traffic
from captains_log import CaptainsLogMixin
from challenges import ChallengesMixin
from combat_log import CombatLogMixin
from wing_tactics import WingTacticsMixin
from faction_stories import FactionStoriesMixin, empty_stories
from hostile_roles import HostileRolesMixin
from pilot_skills import PilotSkillsMixin, empty_pilot
from weapon_upgrades import WeaponUpgradesMixin
from game_data import (
    BLACK, CYAN, DIM, FPS, HEIGHT, MODULES, RESEARCH_NODES, SHIP_HULLS,
    Vec2, WEAPONS, WHITE, WIDTH, WORLD_H, WORLD_W, YELLOW)
from industry import IndustryMixin
from flight_loop import FlightLoopMixin
from interface import InterfaceMixin
from menu_input import MenuInputMixin
from menus import MenusMixin
from session_menus import SessionMenusMixin
from living_sector import LivingSectorMixin, empty_activity
from logistics import LogisticsMixin, empty_hangars
from maneuvers import ManeuverMixin
from market import MarketMixin, empty_market_stock
from navigation import NavigationMixin
from objects import Assets, FloatingText, Loot, Mine, Notification, Projectile, Starfield
from persistence import SLOTS
from preferences import load_settings
from rendering import Canvas, draw, render_size
from reputation import ReputationMixin, empty_reputation
from route_planner import RoutePlannerMixin, empty_route
from savegame import SaveGameMixin
from scan_intel import ScanIntelMixin, is_encounter_site
from special_contracts import SpecialContractsMixin
from sector import SectorMixin
from ships import Enemy, Player
from station import StationMixin
from station_menu import StationMenuMixin
from travel import TravelMixin
from varied_sites import VariedSitesMixin
from version import APP_TITLE
from video import VideoMixin
from visual_fx import ParticleField, add_glow, bloom
from world import Mission, POI

# Re-exported for code and tests that use main.<name>.
from game_data import ASSET_DIR, ENEMY_STATS
from combat import DESTRUCTION_SECONDS, enemy_fire_delay
from fitting import HULL_FITTING
from version import SAVE_VERSION
from persistence import encode
from utils import rotate_sprite
REEXPORTS = (ASSET_DIR, ENEMY_STATS, DESTRUCTION_SECONDS, enemy_fire_delay, HULL_FITTING, SAVE_VERSION,
             encode, rotate_sprite)

# -----------------------------------------------------------------------------
# Game
# -----------------------------------------------------------------------------


class Game(
        FirstFlightMixin, SaveManagerMixin, NewGamePlusMixin, TerritoryMixin, WingmenMixin, OffensivesMixin,
        SectorNewsMixin, EliteMixin, PilotSkillsMixin, WeaponUpgradesMixin, HazardsMixin, GravityMixin, AshfallMixin, FinaleMixin, EpilogueMixin, PaintMixin, CaptainsLogMixin, SimulatorMixin, ArenaMixin, AbilitiesMixin, WarlordsMixin, WarlordMovesMixin, FreightersMixin, PassengersMixin, MysteryMixin, HostileRolesMixin, OutpostMixin, ChallengesMixin, CombatLogMixin, WingTacticsMixin, FactionStoriesMixin, SmugglingMixin, BoardingMixin, TrafficMixin, SectorMixin, LivingSectorMixin, SpecialContractsMixin,
        BossGearMixin, CampaignModeMixin, GamepadMixin, AchievementsMixin, StationMixin, SaveGameMixin,
        ScanIntelMixin, MarketMixin, ContractBoardMixin, ContractMixin, RoutePlannerMixin, VariedSitesMixin,
        CombatMixin, FlightHudMixin, TravelMixin, AudioMixin, VideoMixin, ReputationMixin, FleetMixin,
        ManeuverMixin, LogisticsMixin, AccessibilityMixin, ExpeditionMixin, LongEchoMixin, IndustryMixin,
        FittingMixin, ExplorationMixin, NavigationMixin, FlightLoopMixin, SessionMenusMixin, StationMenuMixin, MenusMixin,
        MenuInputMixin, InterfaceMixin):
    resource_factory = staticmethod(POI)
    enemy_factory = staticmethod(Enemy)
    mission_factory = staticmethod(Mission)

    def __init__(self, window_size=None, data_dir=None, start_menu=True, safe_video=False, audio_enabled=None) -> None:
        pygame.display.init()
        pygame.font.init()
        self.data_dir = Path(data_dir) if data_dir is not None else save_directory()
        self.settings, preference_warning = load_settings(self.data_dir / "settings.json")
        if not (self.data_dir / "settings.json").exists():
            self.settings["window_size"] = self.first_window_size()
        pygame.display.set_icon(pygame.image.load(Path(ASSET_DIR) / "ui" / "icon.png"))
        pygame.display.set_caption(APP_TITLE)
        video_warning = self.initialize_video(window_size, safe_video)
        self.screen = Canvas(render_size(self.viewport().size, self.settings["graphics_quality"]))
        self.clock = pygame.time.Clock()
        self.catalog = {"weapons": WEAPONS, "ships": SHIP_HULLS, "research": RESEARCH_NODES, "modules": MODULES}
        self.save_labels = SLOTS
        self.rename_slot = None
        self.rename_text = ""
        self.copy_source = None
        self.ng_hull = None
        self.ng_page = 0
        self.posting_offers = []
        self.session_id = str(uuid.uuid4())
        self.play_seconds = 0.0
        self.autosave_elapsed = 0.0
        self.waypoint = None
        self.tracked_mission = None
        self.contract_board = empty_board()
        self.sector_activity = empty_activity()
        self.market_stock_state = empty_market_stock()
        self.trophies = empty_trophies()
        self.campaign = default_campaign()
        self.first_flight = empty_first_flight()
        self.first_flight_scanned = False
        self.new_campaign_choice = default_campaign()
        self.docked = False
        self.session_active = not start_menu
        self.assets = Assets()
        self.starfield = Starfield()
        self.fx = ParticleField()
        self.player = Player()
        self.camera = Vec2(0, 0)
        self.systems = self.generate_sector()
        self.current_system = 0
        self.systems[0].discovered = True
        self.station_pos = Vec2(WORLD_W/2, WORLD_H/2)
        self.pois: List[POI] = []
        self.system_states: Dict[str, Dict[str, Any]] = {}
        self.travel_route = empty_route()
        self.route_page = 0
        self.reputation = empty_reputation()
        self.territory = initial_territory(self.systems)
        self.wingmen = empty_wingmen()
        self.offensives = empty_offensives()
        self.news = empty_news()
        self.outpost = None
        self.traffic = empty_traffic()
        self.smuggling = empty_smuggling()
        self.reset_boarding()
        self.ashfall = empty_ashfall()
        self.finale = empty_finale()
        self.paint = empty_paint()
        self.log = []
        self.fought = []
        self.arena = None
        self.setup_simulator()
        self.setup_abilities()
        self.setup_warlords()
        self.setup_freighters()
        self.setup_passengers()
        self.setup_mystery()
        self.clear_traffic()
        self.faction_stories = empty_stories()
        self.pilot = empty_pilot()
        self.player.skills = self.pilot['skills']
        self.elite_calm = {}
        self.wave_lull = 0.0
        self.wing_sprites = {}
        self.reset_wingmen_flight()
        self.exploration = empty_exploration()
        self.expedition = empty_expedition(self.systems)
        self.operation = empty_operation()
        self.hangars = empty_hangars(self.systems)
        self.loadout_presets = {}
        self.enemies: List[Enemy] = []
        self.projectiles: List[Projectile] = []
        self.mines: List[Mine] = []
        self.loot: List[Loot] = []
        self.floaters: List[FloatingText] = []
        self.notifications: List[Notification] = []
        self.missions: List[Mission] = []
        self.show_map = False
        self.research_page = 0
        self.state = "main_menu" if start_menu else "flight"
        self.scan_ring = 0.0
        self.rng = random.Random(1234)
        self.generate_campaign_start()
        self.begin_log()
        self.setup_interface()
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_operation_ui()
        self.reset_story_ui()
        self.reset_ashfall_ui()
        self.reset_finale_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.defeat_active = False
        self.setup_gamepad()
        self.setup_achievements()
        self.setup_combat_log()
        self.setup_challenges()
        self.setup_arena()
        self.start_traffic()
        self.distance_carry = 0.0
        from palette import apply_palette
        apply_palette(self.settings["color_palette"])
        self.setup_accessibility()
        self.audio = AudioEngine(self.settings, pygame.display.get_driver() != "dummy" if audio_enabled is None else audio_enabled)
        if preference_warning:
            self.notify(preference_warning, 6, YELLOW)
        if video_warning:
            self.notify(video_warning, 8, YELLOW)

    def viewport(self) -> pygame.Rect:
        width, height = self.window.get_size()
        scale = min(width / WIDTH, height / HEIGHT)
        rect = pygame.Rect(0, 0, max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale)))
        rect.center = (width // 2, height // 2)
        return rect

    def mouse_position(self) -> Vec2:
        return self.window_to_game(pygame.mouse.get_pos())

    def window_to_game(self, position):
        x, y = position
        rect = self.viewport()
        return Vec2((x - rect.x) * WIDTH / rect.w, (y - rect.y) * HEIGHT / rect.h)

    def present(self) -> None:
        rect = self.viewport()
        self.window.fill(BLACK)
        if rect.size == self.screen.get_size():
            self.window.blit(self.screen, rect)
        else:
            pygame.transform.smoothscale(self.screen, rect.size, self.window.subsurface(rect))
        pygame.display.flip()

    # ------------------------------------------------------------------
    # Loop and event handling
    # ------------------------------------------------------------------

    def notify(self, text: str, time: float = 3.2, color: Tuple[int, int, int] = WHITE) -> None:
        if self.notifications and self.notifications[0].text == text:     # Said again: keep it, do not repeat it.
            del self.notifications[0]
        self.notifications.insert(0, Notification(text, time * self.settings["notice_time"], color))
        self.notifications = self.notifications[:7]

    def run(self) -> None:
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            running = self.handle_events()
            if not running:
                break
            self.update(self.paced(dt))
            self.draw()
        self.audio.close()
        pygame.quit()

    def handle_events(self) -> bool:
        for raw in pygame.event.get():
            # Controller input arrives as the key events the keyboard would send.
            for event in self.gamepad_events(raw):
                self.dispatch_event(event)
        return not self.quit_requested

    def dispatch_event(self, event) -> None:
        if self.route_destruction_event(event):
            return
        if self.route_interface_event(event):
            return
        if self.route_simulator_event(event) or self.route_flight_hud(event):
            return
        if self.route_maneuver_event(event):
            return
        if self.route_navigation_event(event):
            return
        if event.type == pygame.KEYDOWN and self.state == "flight":
            action = next((name for name, key in self.settings["bindings"].items() if key == event.key), None)
            if action == "Pause":
                self.open_pause()
            elif action == "Help":
                self.toggle_help()
            elif action == "Expedition":
                self.open_story()
            elif action == "Mine / salvage":
                self.toggle_extraction()
            elif action == "Discovery journal":
                self.open_journal()
            elif action == "Navigation":
                self.navigation_page = 0
                self.open_menu("navigation")
            elif action or event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                from preferences import DEFAULT_BINDINGS
                self.handle_flight_key(DEFAULT_BINDINGS[action] if action else event.key)

    def handle_flight_key(self, key: int) -> None:
        if key == pygame.K_TAB:
            self.player.selected_weapon = (self.player.selected_weapon + 1) % len(self.player.weapons)
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3):
            idx = key - pygame.K_1
            if idx < len(self.player.weapons): self.player.selected_weapon = idx
        elif key == pygame.K_q:
            self.scan()
        elif key == pygame.K_m:
            self.show_map = not self.show_map
        elif key == pygame.K_e:
            poi, station = self.nearest_interactable()
            ship = self.ship_in_reach()
            if self.inspector():
                self.stop_extraction()
                self.open_menu("inspection")
            elif self.hulk_in_reach():
                self.open_boarding(self.hulk_in_reach())
            elif self.ship_to_disable(chosen=True):
                self.disable_ship(self.ship_to_disable(chosen=True))
            elif self.ship_in_reach(chosen=True):
                self.open_hail(ship)
            elif station:
                self.open_menu("station")
                self.stop_extraction()
                self.cancel_maneuver()
                self.docked = True
                self.ready_abilities()
                self.leave_warlord()
                self.end_fight()
                self.player.vel = Vec2()
                self.refresh_contract_board()
                self.wingmen_docked()
                self.hand_over_captives()
                self.passengers_docked()
                self.autosave("docked at station")
                self.tell_of_stories()
                self.tell_of_ashfall()
                self.tell_of_finale()
                self.tell_of_rematch()
                self.notify("Docked at station. Repair, research, fit modules, accept missions, or jump systems.", 3.5, CYAN)
            elif self.near_signal():
                self.open_signal()
            elif self.near_outpost():
                self.open_outpost()
            elif self.ship_to_disable():
                self.disable_ship(self.ship_to_disable())
            elif poi:
                self.activate_poi(poi)
            elif ship:
                self.open_hail(ship)
            else:
                self.notify("No interactable site nearby.", 1.8, DIM)
        elif key == pygame.K_g:
            self.open_travel()
        elif key == pygame.K_4:
            self.cycle_wing_order()
        elif key in (pygame.K_5, pygame.K_6):
            self.use_ability(key - pygame.K_5)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw_station_lights(self, centre: Vec2) -> None:
        t = self.fx.time
        for i, (dx, dy) in enumerate(((-70, -58), (70, -58), (-70, 58), (70, 58))):
            pulse = 0.4 if self.settings["reduce_flashes"] else max(0.0, math.sin(t * 2.4 + i * 1.6))
            add_glow(self.screen, (centre.x + dx, centre.y + dy), 12, (255, 90, 70) if i < 2 else (90, 220, 255), 0.25 + 0.6 * pulse)
        add_glow(self.screen, centre, 120, (60, 140, 220), 0.12)

    def prepare_renderer(self):
        size = render_size(self.viewport().size, self.settings['graphics_quality'])
        if self.screen.get_size() != size:
            self.screen = Canvas(size)
            self.refresh_fonts()

    def draw(self) -> None:
        self.prepare_renderer()
        self.assets.livery.records = self.paint
        self.aim_camera()
        if self.state == "main_menu":
            pass                    # It paints its own sky.
        elif self.state != "flight" or self.show_map:
            self.draw_backdrop()
        else:
            self.draw_space()
            for ft in self.floaters:
                text = self.small.render(ft.text, True, ft.color)
                self.screen.blit(text, (int(ft.pos.x - self.camera.x), int(ft.pos.y - self.camera.y)))
            self.draw_hazard()
            self.draw_hud()
        if self.show_map:
            self.draw_map_overlay()
            self.draw_pad_map_cursor()
        elif self.state == "flight":
            self.draw_navigation()
            self.draw_industry()
            self.draw_maneuvers()
            self.draw_help_launcher()
            self.draw_pad_reticle()
            self.draw_captions()
        self.draw_interface()
        self.draw_notifications()
        self.draw_combat_status()
        self.present()

    def draw_space(self) -> None:
        """The system around the ship, without the flight display."""
        sys = self.systems[self.current_system]
        self.starfield.draw(self.screen, self.camera, sys.hazard, sys.seed)
        if self.settings["high_contrast"]:
            self.screen.fill((SKY_DIM,) * 3, special_flags=pygame.BLEND_MULT)
        # station
        if sys.has_station:
            screen = self.station_pos - self.camera
            self.screen.blit(self.assets.station, self.assets.station.get_rect(center=screen))
            self.draw_station_lights(screen)
            draw.circle(self.screen, CYAN, (int(screen.x), int(screen.y)), 126, 1)
            interact_key = pygame.key.name(self.settings["bindings"]["Interact"]).upper()
            label = self.font.render(f"Frontier Station [{interact_key}]", True, CYAN)
            self.screen.blit(label, (int(screen.x - label.get_width()/2), int(screen.y + 105)))
        self.draw_jump_beacon()
        self.draw_rocks()
        self.draw_gravity()
        self.draw_outpost()
        # POIs and objects
        selected = self.selected_contact()
        nearest, _ = self.nearest_interactable()
        for poi in self.pois:
            details = (selected is not None and selected.obj is poi) or poi is nearest
            status = self.encounter_status(poi, brief=True) if details and is_encounter_site(poi) else None
            poi.draw(self.screen, self.camera, self.assets, self.small, show_details=details, status=status)
        for mine in self.mines:
            mine.draw(self.screen, self.camera, self.assets)
        for loot in self.loot:
            loot.draw(self.screen, self.camera, self.small, self.assets)
        self.fx.draw(self.screen, self.camera, 0)
        for proj in self.projectiles:
            proj.draw(self.screen, self.camera, self.assets)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera, self.assets, self.small)
        self.draw_roles()
        self.draw_operation_effects()
        self.draw_story_effects()
        self.draw_freighter()
        self.draw_hulks()
        self.draw_inspection()
        self.draw_traffic()
        self.draw_finale()
        self.draw_warlord()
        self.draw_signal()
        self.draw_abilities()
        self.draw_wingmen()
        self.draw_extraction_effects()
        if self.player.hull > 0:
            self.draw_ship(0.85 if self.settings["reduce_flashes"] else 0.75 + 0.25 * math.sin(self.fx.time * 37))
        self.fx.draw(self.screen, self.camera, 1)
        if self.scan_ring > 0:
            draw.circle(self.screen, CYAN, (int(self.player.pos.x - self.camera.x), int(self.player.pos.y - self.camera.y)), int(self.scan_reach() - self.scan_ring), 2)
        if not self.settings['reduce_flashes']:
            bloom(self.screen, self.settings['graphics_quality'])

    def draw_hud(self) -> None:
        self.draw_compact_hud()


HEADLESS_DRIVERS = ("offscreen", "dummy")


def parse_window_size(value):
    try:
        width, height = (int(part) for part in value.lower().split("x"))
        if not 320 <= width <= 7680 or not 180 <= height <= 4320:
            raise ValueError
        return width, height
    except ValueError:
        raise argparse.ArgumentTypeError("Use WIDTHxHEIGHT from 320x180 through 7680x4320 (for example 1920x1080).")


def main():
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--version", action="version", version=APP_TITLE)
    parser.add_argument("--window-size", type=parse_window_size, metavar="WIDTHxHEIGHT")
    parser.add_argument("--safe-video", action="store_true", help="Start in a safe 960x540 window, ignoring saved fullscreen settings.")
    parser.add_argument("--no-audio", action="store_true", help="Run without opening an audio device.")
    parser.add_argument("--smoke-test", action="store_true", help="Render gameplay and menus headlessly, then exit; does not read/write saves.")
    args = parser.parse_args()
    if args.smoke_test:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    try:
        import tempfile
        temporary = tempfile.TemporaryDirectory(prefix="starfall-smoke-") if args.smoke_test else None
        game = Game(args.window_size, data_dir=temporary.name if temporary else None, start_menu=not args.smoke_test, safe_video=args.safe_video, audio_enabled=False if args.no_audio or args.smoke_test else None)
        if args.smoke_test:
            game.settings["autosave"] = False
        elif pygame.display.get_driver() in HEADLESS_DRIVERS and os.environ.get("SDL_VIDEODRIVER") not in HEADLESS_DRIVERS:
            # SDL silently falls back to an invisible driver when no desktop session is reachable.
            print(f"No desktop display found (SDL chose '{pygame.display.get_driver()}'). "
                  "Start the game from your desktop session, where DISPLAY or WAYLAND_DISPLAY is set.", file=sys.stderr)
            return 1
        print(APP_TITLE)
        print(f"Python {sys.version.split()[0]} | Pygame {pygame.version.ver} | SDL {pygame.get_sdl_version()}")
        print(f"Display: {pygame.display.get_driver()} | Save folder: {game.data_dir}")
        if args.smoke_test:
            for _ in range(120):
                game.handle_events()
                game.update(1 / FPS)
                game.draw()
            for state in ("main_menu", "station", "research", "equipment", "weapon_select", "missions", "shipyard", "sector", "pause", "settings", "controls", "saves", "navigation", "journal", "loadouts", "cargo", "expedition", "operation", "hangar", "flight_commands", "builds", "flight_help", "reputation", "video", "audio", "new_campaign", "gamepad", "statistics", "accessibility", "weapon_upgrades", "outpost", "faction_story", "challenge_setup", "challenge_runs", "challenge", "hail", "inspection", "black_market", "board", "ashfall", "paint", "captains_log", "simulator", "warlords", "freighters", "passengers", "mystery", "finale", "finale_allies", "epilogue"):
                game.state = state
                game.draw()
            game.open_route_planner()
            game.draw()
            game.open_journal()
            game.journal_tab = 'Sites'
            game.draw()
            survey = next(p for p in game.pois if p.survey_site and p.discovered)
            game.open_survey(survey)
            game.draw()
            game.docked, game.player.pos = True, Vec2(game.station_pos)
            game.start_arena()
            game.offer_upgrades()
            game.draw()
            game.end_simulation()
            game.docked, game.state = False, "flight"
            game.show_map = True
            game.draw()
            print("PASS: 120 gameplay frames, 51 menu views (including exploration sites, route planner, survival arena and epilogue), and the tactical map rendered.")
            temporary.cleanup()
        else:
            game.run()
        return 0
    except pygame.error as exc:
        print(f"Pygame error: {exc}", file=sys.stderr)
        print("Try 'Safe window' in the game's folder, or update the graphics driver." if sys.platform == "win32" else
              "Run from your desktop session. See README.md for Wayland/X11 troubleshooting.", file=sys.stderr)
        return 1
    finally:
        pygame.quit()


if __name__ == "__main__":
    sys.exit(main())

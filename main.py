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
  6 Cargo exchange, 7 Station hangar, O Story operation, S Save, L Load, Esc Back/Undock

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
    sys.exit(1)

from audio_system import AudioEngine, AudioMixin, WEAPON_SOUNDS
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
from gamepad import GamepadMixin, PadPressed
from achievements import AchievementsMixin
from first_flight import FirstFlightMixin, empty_first_flight
from save_manager import SaveManagerMixin
from new_game_plus import NewGamePlusMixin
from territory import TerritoryMixin, initial_territory
from wingmen import WingmenMixin, empty_wingmen
from offensives import OffensivesMixin, empty_offensives
from sector_news import SectorNewsMixin, empty_news
from elites import ELITE_LOOT_BONUS, EliteMixin
from pilot_skills import PilotSkillsMixin, empty_pilot
from game_data import (
    BLACK, CYAN, DIM, FPS, GREEN, HEIGHT, MODULES, ORANGE, PANEL, RED, RESEARCH_NODES, SHIP_HULLS,
    Vec2, WEAPONS, WHITE, WIDTH, WORLD_H, WORLD_W, YELLOW)
from industry import IndustryMixin
from interface import InterfaceMixin
from living_sector import LivingSectorMixin, empty_activity
from logistics import LogisticsMixin, empty_hangars
from maneuvers import ManeuverMixin
from market import MarketMixin, empty_market_stock
from navigation import NavigationMixin
from objects import Assets, FloatingText, Loot, Mine, Notification, Projectile, Starfield
from persistence import SLOTS
from preferences import FlightKeys, load_settings
from rendering import Canvas, draw, render_size
from reputation import ReputationMixin, empty_reputation
from route_planner import RoutePlannerMixin, empty_route
from savegame import SaveGameMixin
from scan_intel import ScanIntelMixin, is_encounter_site
from special_contracts import SpecialContractsMixin
from sector import SectorMixin
from ships import Enemy, Player
from station import StationMixin
from travel import TravelMixin
from utils import clamp, resource_label
from varied_sites import VariedSitesMixin
from version import APP_TITLE
from video import VideoMixin
from visual_fx import PLAYER_ENGINE, ParticleField, add_glow, effects_level, engine_color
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




class Game(FirstFlightMixin, SaveManagerMixin, NewGamePlusMixin, TerritoryMixin, WingmenMixin, OffensivesMixin, SectorNewsMixin, EliteMixin, PilotSkillsMixin, SectorMixin, LivingSectorMixin, SpecialContractsMixin, BossGearMixin, CampaignModeMixin, GamepadMixin, AchievementsMixin, StationMixin, SaveGameMixin, ScanIntelMixin, MarketMixin, ContractBoardMixin, ContractMixin, RoutePlannerMixin, VariedSitesMixin, CombatMixin, FlightHudMixin, TravelMixin, AudioMixin, VideoMixin, ReputationMixin, FleetMixin, ManeuverMixin, LogisticsMixin, AccessibilityMixin, ExpeditionMixin, LongEchoMixin, IndustryMixin, FittingMixin, ExplorationMixin, NavigationMixin, InterfaceMixin):
    resource_factory = staticmethod(POI)
    enemy_factory = staticmethod(Enemy)
    mission_factory = staticmethod(Mission)
    def __init__(self, window_size=None, data_dir=None, start_menu=True, safe_video=False, audio_enabled=None) -> None:
        pygame.display.init()
        pygame.font.init()
        self.data_dir = Path(data_dir) if data_dir is not None else save_directory()
        self.settings, preference_warning = load_settings(self.data_dir / "settings.json")
        video_warning = self.initialize_video(window_size, safe_video)
        self.screen = Canvas(render_size(self.viewport().size, self.settings["graphics_quality"]))
        pygame.display.set_caption(APP_TITLE)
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
        self.generate_system_contents(self.systems[self.current_system])
        self.generate_missions()
        self.setup_interface()
        self.setup_navigation()
        self.reset_exploration_ui()
        self.reset_fitting_ui()
        self.reset_industry()
        self.reset_expedition_ui()
        self.reset_operation_ui()
        self.reset_logistics_ui()
        self.reset_reputation_ui()
        self.reset_maneuvers()
        self.defeat_active = False
        self.setup_gamepad()
        self.setup_achievements()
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
        if self.route_flight_hud(event):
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
            if station:
                self.open_menu("station")
                self.stop_extraction()
                self.cancel_maneuver()
                self.docked = True
                self.player.vel = Vec2()
                self.refresh_contract_board()
                self.wingmen_docked()
                self.autosave("docked at station")
                self.notify("Docked at station. Repair, research, fit modules, accept missions, or jump systems.", 3.5, CYAN)
            elif poi:
                self.activate_poi(poi)
            else:
                self.notify("No interactable site nearby.", 1.8, DIM)
        elif key == pygame.K_g:
            self.open_travel()
        elif key == pygame.K_4:
            self.cycle_wing_order()

    def update(self, dt: float) -> None:
        self.tick_interface(dt)
        self.tick_gamepad(dt)
        self.tick_first_flight()
        self.audio.update(self, dt)
        for n in self.notifications: n.time -= dt
        self.notifications = [n for n in self.notifications if n.time > 0]
        self.tick_captions(dt)
        for ft in self.floaters: ft.update(dt)
        self.floaters = [f for f in self.floaters if f.time > 0]
        if self.state != "flight" or self.show_map:
            return
        self.tick_extraction_feedback(dt)
        self.fx.level = effects_level(self.settings["graphics_quality"])
        self.fx.update(dt)
        if self.player.hull <= 0:
            self.update_destruction(dt)
            return
        mouse_screen = self.mouse_position()
        self.camera = self.player.pos - Vec2(WIDTH/2, HEIGHT/2)
        self.camera.x = clamp(self.camera.x, 0, WORLD_W - WIDTH)
        self.camera.y = clamp(self.camera.y, 0, WORLD_H - HEIGHT)
        mouse_world = self.pad_aim_point() or mouse_screen + self.camera
        keys = FlightKeys(PadPressed(pygame.key.get_pressed(), self.pad_held_keys()), self.settings["bindings"])
        desired_velocity = self.maneuver_velocity(dt, keys)
        old_boost = self.player.dash_cooldown
        old_health = (self.player.shield, self.player.hull)
        self.player.update(dt, keys, mouse_world, in_combat=bool(self.enemies), desired_velocity=desired_velocity,
                           analog_move=self.pad_move())
        self.distance_carry += self.player.vel.length() * dt
        if self.distance_carry >= 1:
            whole = int(self.distance_carry)
            self.distance_carry -= whole
            self.record_stat("distance", whole, check=False)
        self.emit_engine_trail(dt)
        if self.player.dash_cooldown > old_boost:
            self.play_sound("boost")
        self.apply_aim_assist()
        firing = self.fire_active(bool(pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]))
        if firing and self.player.can_fire():
            shot = self.player.fire()
            if shot:
                self.projectiles.append(shot)
                self.fx.muzzle(shot.pos, self.player.angle, shot.color)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
        if self.scan_ring > 0:
            self.scan_ring -= self.player.stats["scan_range"] * dt * 1.4
            if self.scan_ring < 0: self.scan_ring = 0
        # Hazard effects.
        sys = self.systems[self.current_system]
        if sys.hazard == "Radiation" and self.player.shield <= 1 and random.random() < 0.01:
            self.player.take_damage(4)
            self.floaters.append(FloatingText("radiation", Vec2(self.player.pos), ORANGE, 0.8))
        # Enemies.
        new_enemies: List[Enemy] = []
        new_mines: List[Mine] = []
        for enemy in self.enemies:
            old_charge = enemy.charge_time
            shot, summons, mines = enemy.update(dt, self.enemy_target(enemy), self.hostile_damage_scale(), self.hostile_lead())
            if enemy.boss and enemy.charge_time > old_charge:
                self.play_sound("boss_charge", enemy.pos)
            if shot:
                self.projectiles.append(shot)
                self.play_sound(WEAPON_SOUNDS.get(shot.weapon_id, "laser"), shot.pos)
            new_enemies.extend(self.scale_hostile(s) for s in summons[:max(0, 24-len(self.enemies)-len(new_enemies))])
            new_mines.extend(mines)
        self.enemies.extend(new_enemies)
        self.mines.extend(new_mines)
        self.update_elites(dt)
        self.update_operation(dt)
        # Mines.
        for mine in self.mines:
            mine.update(dt)
            if mine.armed <= 0 and self.player.pos.distance_to(mine.pos) < mine.radius:
                actual = self.take_hostile_damage(mine.damage)
                if actual: self.floaters.append(FloatingText(f"-{int(actual)}", Vec2(self.player.pos), RED, 1.0))
                mine.life = 0
        self.mines = [m for m in self.mines if m.life > 0]
        # Projectiles.
        for proj in self.projectiles:
            proj.update(dt)
            if proj.owner == "player":
                for enemy in self.enemies:
                    if enemy.alive and proj.pos.distance_to(enemy.pos) < enemy.radius + proj.radius:
                        enemy.take_damage(proj.damage)
                        self.fx.impact(proj.pos, proj.color, 1.4 if proj.weapon_id in ("railgun", "void_lance", "missile_rack") else 1.0)
                        self.play_sound("impact", enemy.pos)
                        self.floaters.append(FloatingText(str(int(proj.damage * enemy.damage_taken())), Vec2(enemy.pos), YELLOW if proj.weapon_id in ("railgun", "void_lance") else WHITE, 0.75))
                        if proj.pierce > 0:
                            proj.pierce -= 1
                        else:
                            proj.life = 0
                        break
            else:
                if proj.pos.distance_to(self.player.pos) < 34 + proj.radius:
                    actual = self.take_hostile_damage(proj.damage)
                    self.fx.impact(proj.pos, (90, 190, 255) if self.player.shield > 0 else proj.color)
                    if actual: self.floaters.append(FloatingText(f"-{int(actual)}", Vec2(self.player.pos), RED, 0.8))
                    proj.life = 0
        self.projectiles = [p for p in self.projectiles if p.life > 0 and -100 <= p.pos.x <= WORLD_W + 100 and -100 <= p.pos.y <= WORLD_H + 100]
        self.update_wingmen(dt)
        # Enemy death.
        dead = [e for e in self.enemies if not e.alive]
        for e in dead:
            self.fx.explosion(e.pos, e.radius * (1.4 if e.boss else 1.0), engine_color(e.kind))
            self.play_sound("explosion", e.pos)
            self.spawn_salvage_wreck(e)
            self.spawn_loot_bundle(e.pos, e.loot_table, self.systems[self.current_system].difficulty,
                                   2 if e.boss else ELITE_LOOT_BONUS if e.elite else 0)
            self.elite_destroyed(e)
            self.player.score += e.score
            self.floaters.append(FloatingText(f"+{e.score}", Vec2(e.pos), GREEN, 1.2))
            self.progress_missions("kill", e.kind, 1, self.systems[self.current_system].system_id)
            self.ease_unrest(1)
            self.unlock_blueprint_from_boss(e.kind)
            self.expedition_enemy_defeated(e)
            self.operation_enemy_defeated(e)
            self.record_stat("kills", check=False)
            if e.boss:
                self.record_stat("bosses", check=False)
        if dead:
            self.check_achievements()
        self.enemies = [e for e in self.enemies if e.alive]
        if self.player.hull <= 0:
            self.begin_destruction()
            return
        self.update_special_contracts(dt)
        self.update_offensive(dt)
        self.update_industry(dt, firing=firing)
        # Loot pickup.
        magnet = self.player.has_module_trait("magnet")
        for item in self.loot:
            item.update(dt, self.player.pos, magnet)
            if item.pos.distance_to(self.player.pos) < 42:
                if item.cargo_cost() == 0 or self.player.cargo_used + item.cargo_cost() <= self.player.stats["cargo_max"]:
                    item.picked = True
                    self.play_sound("pickup", item.pos)
                    if item.kind == "credits":
                        self.player.credits += item.amount
                        self.record_stat("credits_earned", item.amount)
                    elif item.kind.endswith("blueprint"):
                        self.apply_blueprint(item.kind)
                    else:
                        self.player.inventory[item.kind] = self.player.inventory.get(item.kind, 0) + item.amount
                    self.player.cargo_used += item.cargo_cost()
                    self.floaters.append(FloatingText(f"+{item.amount} {resource_label(item.kind)}", Vec2(item.pos), item.color(), 0.9))
                else:
                    self.notify("Cargo hold full. Return to station or research Expanded Cargo.", 2.2, RED)
        self.loot = [l for l in self.loot if not l.picked]
        if self.player.hull < old_health[1]:
            self.play_sound("hull_hit")
        elif self.player.shield < old_health[0]:
            self.play_sound("shield_hit")
        self.update_navigation()
        self.play_seconds += dt
        self.autosave_elapsed += dt
        if self.autosave_elapsed >= self.settings["autosave_minutes"] * 60:
            self.autosave("timed checkpoint")

    def unlock_blueprint_from_boss(self, kind: str) -> None:
        if kind == "grim_voss":
            self.player.owned_weapons.add("railgun")
            self.notify("Boss defeated: Railgun prototype added to your weapon inventory.", 4, YELLOW)
        elif kind == "excavator_prime":
            self.player.unlocked_research.add("salvage_drone")
            self.notify("Boss defeated: Salvage Drone research unlocked.", 4, YELLOW)
        elif kind == "hollow_prophet":
            self.player.unlocked_research.add("phase_shield")
            self.notify("Boss defeated: Phase Shield research unlocked.", 4, YELLOW)
        elif kind == "warden_axiom":
            self.player.unlocked_research.add("void_lance_research")
            self.player.owned_weapons.add("void_lance")
            self.notify("Final guardian defeated: Void Lance unlocked.", 5, YELLOW)
        self.award_boss_trophy(kind)
        if kind == "warden_axiom":
            self.announce_new_game_plus()

    def apply_blueprint(self, kind: str) -> None:
        if kind == "reaver_blueprint": self.player.owned_weapons.add("railgun")
        elif kind == "salvage_blueprint": self.player.unlocked_research.add("salvage_drone")
        elif kind == "phase_blueprint": self.player.unlocked_research.add("phase_shield")
        elif kind == "void_blueprint": self.player.owned_weapons.add("void_lance"); self.player.unlocked_research.add("void_lance_research")
        self.notify(f"Blueprint recovered: {resource_label(kind)}", 3.5, YELLOW)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def emit_engine_trail(self, dt: float) -> None:
        speed = self.player.vel.length()
        if speed < 40:
            return
        self._trail_debt = getattr(self, "_trail_debt", 0.0) + dt * (70 if self.fx.level >= 2 else 35) * min(1.0, speed / 300)
        while self._trail_debt >= 1:
            self._trail_debt -= 1
            self.fx.exhaust(self.player.pos, self.player.angle, 32, PLAYER_ENGINE)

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
        self.camera = self.player.pos - Vec2(WIDTH/2, HEIGHT/2)
        self.camera.x = clamp(self.camera.x, 0, WORLD_W - WIDTH)
        self.camera.y = clamp(self.camera.y, 0, WORLD_H - HEIGHT)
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
        # POIs and objects
        selected = self.selected_contact()
        nearest, _ = self.nearest_interactable()
        for poi in self.pois:
            details = (selected is not None and selected.obj is poi) or poi is nearest
            status = self.encounter_status(poi, brief=True) if details and is_encounter_site(poi) else None
            poi.draw(self.screen, self.camera, self.assets, self.small, show_details=details, status=status)
        for mine in self.mines:
            mine.draw(self.screen, self.camera)
        for loot in self.loot:
            loot.draw(self.screen, self.camera, self.small)
        self.fx.draw(self.screen, self.camera, 0)
        for proj in self.projectiles:
            proj.draw(self.screen, self.camera, self.assets)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera, self.assets, self.small)
        self.draw_operation_effects()
        self.draw_freighter()
        self.draw_wingmen()
        self.draw_extraction_effects()
        if self.player.hull > 0:
            self.player.draw(self.screen, self.camera, self.assets,
                             0.85 if self.settings["reduce_flashes"] else 0.75 + 0.25 * math.sin(self.fx.time * 37))
        self.fx.draw(self.screen, self.camera, 1)
        if self.scan_ring > 0:
            draw.circle(self.screen, CYAN, (int(self.player.pos.x - self.camera.x), int(self.player.pos.y - self.camera.y)), int(self.player.stats["scan_range"] - self.scan_ring), 2)
        for ft in self.floaters:
            text = self.small.render(ft.text, True, ft.color)
            self.screen.blit(text, (int(ft.pos.x - self.camera.x), int(ft.pos.y - self.camera.y)))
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

    def draw_panel(self, rect: pygame.Rect, title: str) -> None:
        draw.rect(self.screen, PANEL, rect, border_radius=10)
        draw.rect(self.screen, (70, 92, 125), rect, 2, border_radius=10)
        title_s = self.big.render(title, True, WHITE)
        self.screen.blit(title_s, (rect.x + 18, rect.y + 14))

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
            for state in ("main_menu", "station", "research", "equipment", "weapon_select", "missions", "shipyard", "sector", "pause", "settings", "controls", "saves", "navigation", "journal", "loadouts", "cargo", "expedition", "operation", "hangar", "flight_commands", "builds", "flight_help", "reputation", "video", "audio", "new_campaign", "gamepad", "statistics", "accessibility"):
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
            game.state = "flight"
            game.show_map = True
            game.draw()
            print("PASS: 120 gameplay frames, 29 menu views (including exploration sites and route planner), and the tactical map rendered.")
            temporary.cleanup()
        else:
            game.run()
        return 0
    except pygame.error as exc:
        print(f"Pygame error: {exc}", file=sys.stderr)
        print("Run from your desktop session. See README.md for Wayland/X11 troubleshooting.", file=sys.stderr)
        return 1
    finally:
        pygame.quit()


if __name__ == "__main__":
    sys.exit(main())

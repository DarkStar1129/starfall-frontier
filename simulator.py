"""The combat simulator: practice fights at a station, with nothing to lose and nothing to gain.

You choose hostiles you have fought before, their number and threat, a hazard, and the ship and weapons to fly. Ships and
weapons can be borrowed, so you can try them before you pay for them.

How your campaign stays safe: ``start_simulation`` first takes the same snapshot a save would hold and checks it. The fight
then runs in place of the campaign, with ``session_active`` off, which stops saves, statistics, achievements, experience and
the captain's log. ``finish_simulation`` puts the snapshot back exactly, the random stream included. Whatever happened in
the fight is thrown away; only a line about it stays in ``sim_runs`` until you close the game or load another campaign.

``self.simulation`` is None outside a fight. ``self.fought`` (saved, a sorted list) holds the kinds of hostile you have
fought, noted by the combat log.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import random
import sys

import pygame

from boarding import empty_boarding
from combat_log import empty_combat_stats, source_name
from elites import ELITE_TRAITS, apply_trait
from fitting import fitting_errors, with_loadout
from fleet_data import BUILDS
from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from rendering import draw
from traffic_data import civilian
from freighters import empty_freighters
from mystery_signals import empty_mystery
from passengers import empty_passengers
from warlords import empty_rematches, rank_of, rank_threat

Vec2 = pygame.Vector2

STARTER = 'raider_scout'         # Always offered, so there is something to practise against from the start.
NOT_OFFERED = {'hush_node', 'witness'}      # One does not move or fight, the other fights only for the gate.
MAX_COUNT, MAX_THREAT = 6, 10
MAX_RUNS = 5
START_DISTANCE = 850
TAIL = 1.6                       # Seconds between the end of the fight and the results.
PAGE_SIZE = 8
OUTCOMES = {'won': 'Won', 'lost': 'Ship lost', 'left': 'Stopped'}
# Flight controls that make no sense in the simulator.
BLOCKED = {'Scan', 'Interact', 'System map', 'Sector map', 'Navigation', 'Return beacon', 'Clear waypoint', 'Waypoint to target',
           'Discovery journal', 'Mine / salvage', 'Expedition'}
SHORT_NAMES = {'pulse_laser': 'Pulse laser', 'kinetic_cannon': 'Cannon', 'missile_rack': 'Missiles', 'plasma_launcher': 'Plasma',
               'railgun': 'Railgun', 'void_lance': 'Void lance'}


def known_kind(kind):
    from game_data import ENEMY_STATS
    return kind in ENEMY_STATS and not civilian(kind)


def validate_fought(raw):
    if not isinstance(raw, list) or any(type(kind) is not str or not known_kind(kind) for kind in raw) or raw != sorted(set(raw)):
        raise ValueError('Missing or invalid list of hostiles fought.')
    return list(raw)


def older_fought(stats, trophies, decoded):
    """What a campaign from before the simulator has surely met: hostiles in its combat log, bosses it has trophies for,
    and those in the systems it has visited."""
    kinds = set(stats['sources']) | {kind for fight in stats['fights'] for kind in fight['kills']}
    kinds |= {kind for kind, count in trophies.items() if count}
    kinds |= {e.kind for state in decoded.values() for e in state['enemies'] if not e.boss}
    return sorted(kind for kind in kinds if known_kind(kind))


class SimulatorMixin:
    def setup_simulator(self):
        """Forget past runs and choices (on loads and new games)."""
        self.simulation = None
        self.sim_runs = []
        self.sim_page = 0
        self.sim_tab = 'setup'
        self.sim_setup = {'kind': STARTER, 'count': 1, 'threat': 0, 'elite': '', 'hazard': 'Clear', 'wing': True, 'ship': -1,
                          'weapons': ['', '', '']}

    def note_fought(self, kind):
        if kind not in self.fought and known_kind(kind):
            self.fought = sorted([*self.fought, kind])

    # ------------------------------------------------------------------
    # Choices
    # ------------------------------------------------------------------
    def open_simulator(self):
        if not self.at_fitting_station():
            return
        if not self.sim_setup['threat']:
            self.sim_setup['threat'] = min(MAX_THREAT, self.systems[self.current_system].difficulty)
        self.sim_tab = 'setup'
        self.open_menu('simulator')

    def sim_opponents(self):
        """Kinds on offer: ordinary hostiles first, then bosses, in the order of the game's tables."""
        from game_data import ENEMY_STATS
        kinds = [k for k in ENEMY_STATS if (k in self.fought or k == STARTER) and k not in NOT_OFFERED]
        return sorted(kinds, key=lambda k: bool(ENEMY_STATS[k].get('boss')))

    def sim_boss(self):
        from game_data import ENEMY_STATS
        return bool(ENEMY_STATS[self.sim_setup['kind']].get('boss'))

    def sim_rank(self):
        """The rank of the rematch being practised, or 0."""
        choice = self.sim_choice('elite')
        return choice if type(choice) is int else 0

    def sim_options(self, field):
        """Every value a choice can take, in order."""
        if field == 'count':
            return [1] if self.sim_boss() else list(range(1, MAX_COUNT + 1))
        if field == 'threat':
            return [rank_threat(self.sim_rank())] if self.sim_rank() else list(range(1, MAX_THREAT + 1))
        if field == 'elite' and self.sim_boss():
            wins = self.rematches['wins'].get(self.sim_setup['kind'], 0)
            return ['', *(range(1, rank_of(wins) + 1) if self.trophies.get(self.sim_setup['kind']) else ())]
        if field == 'elite':
            return ['', *(ELITE_TRAITS if self.statistics['elites'] else ())]
        if field == 'hazard':
            return ['Clear', *sorted({s.hazard for s in self.systems if s.discovered} - {'Clear'})]
        if field == 'wing':
            return [True, False] if self.sim_wing_ready() else [False]
        if field == 'ship':
            return list(range(-1, len(BUILDS)))
        return ['', *self.catalog['weapons']]       # A weapon slot; '' keeps what the ship has there.

    def sim_wing_ready(self):
        return any(not p['down'] for p in self.wingmen['pilots'])

    def sim_choice(self, field):
        """The value in force: what was chosen, or the first option where that is not possible now."""
        value = self.sim_setup['weapons'][field] if type(field) is int else self.sim_setup[field]
        options = self.sim_options(field)
        return value if value in options else options[0]

    def step_sim_choice(self, field, step):
        options = self.sim_options(field)
        value = options[(options.index(self.sim_choice(field)) + step) % len(options)]
        if type(field) is int:
            self.sim_setup['weapons'][field] = value
        else:
            self.sim_setup[field] = value
            if field == 'ship':
                self.sim_setup['weapons'] = ['', '', '']
        self.ui_state = None

    def choose_sim_opponent(self, kind):
        self.sim_setup['kind'] = kind
        self.ui_state = None

    def sim_page_step(self, step):
        self.sim_page = max(0, min((len(self.sim_opponents()) - 1) // PAGE_SIZE, self.sim_page + step))

    def sim_ship(self):
        """(the ship that will fly, why it cannot). Borrowed hulls come as specialist builds, so they always fit."""
        ship = copy.deepcopy(self.player)
        index = self.sim_choice('ship')
        if index >= 0:
            ship = with_loadout(self.player, BUILDS[index]['fit'])
            ship.ship_id = BUILDS[index]['hull']
            ship.selected_weapon = 0
        for slot in range(len(ship.weapons)):
            ship.weapons[slot] = self.sim_choice(slot) or ship.weapons[slot]
        ship.recalculate_stats(reset=True)
        return ship, fitting_errors(ship, self.catalog['modules'], self.catalog['weapons'], ownership=False)

    def sim_opponent_text(self):
        from game_data import ENEMY_STATS
        count, elite = self.sim_choice('count'), self.sim_choice('elite')
        text = f'{count} x ' if count > 1 else ''
        text += ENEMY_STATS[self.sim_setup['kind']]['name'] + f', threat {self.sim_choice("threat")}'
        if self.sim_rank():
            text += f', rematch {elite}'
        elif elite:
            text += f', {ELITE_TRAITS[elite][0].lower()} {"leader" if count > 1 else "elite"}'
        return text + ('' if self.sim_choice('hazard') == 'Clear' else f', {self.sim_choice("hazard")}')

    # ------------------------------------------------------------------
    # Starting and ending
    # ------------------------------------------------------------------
    def start_simulation(self, arena=False):
        """A practice fight with the choices made, or a run in the survival arena (arena.py)."""
        if self.simulation or not self.docked or not self.at_fitting_station():
            return False
        ship, errors = self.sim_ship()
        if errors:
            self.notify(errors[0], 4, YELLOW)
            return False
        wing = not arena and self.sim_choice('wing')
        try:
            campaign = json.dumps(self.snapshot('Simulator'), allow_nan=False)
            self.validate_save(json.loads(campaign))
        except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError) as exc:
            print(f'Simulator not started: the campaign failed its load check: {exc}', file=sys.stderr)
            self.notify('The simulator could not make a safe copy of your campaign, so it did not start.', 6, RED)
            return False
        setup = ({'count': 0, 'threat': 1, 'elite': '', 'hazard': 'Clear'} if arena else
                 {field: self.sim_choice(field) for field in ('count', 'threat', 'elite', 'hazard')})
        self.simulation = {'campaign': campaign, 'clocks': (self.autosave_elapsed, self.distance_carry, self.wage_clock),
                           'text': 'Survival arena' if arena else self.sim_opponent_text(), 'seconds': 0.0, 'outcome': '', 'tail': TAIL, 'start': 0.0}
        self.session_active = False
        self.enter_arena(ship, wing, setup)
        self.simulation['start'] = max(1.0, self.player.hull + self.player.shield)
        if arena:
            self.begin_arena(self.sim_choice('ship') >= 0)
            return True
        self.open_menu('flight')
        self.notify(f'Simulation: {self.simulation["text"]}. Nothing here counts.', 5, CYAN)
        return True

    def enter_arena(self, ship, wing, setup):
        """Replace what is around the ship. Everything touched here is in the snapshot."""
        from ashfall import empty_ashfall
        from finale import empty_finale
        from contract_board import empty_board
        from expedition import empty_expedition
        from faction_stories import empty_stories
        from first_flight import empty_first_flight
        from game_data import WORLD_H, WORLD_W
        from long_echo import empty_operation
        from offensives import empty_offensives
        from route_planner import empty_route
        from ships import Enemy
        from smuggling import empty_smuggling
        random.seed()                # Fresh fights each time; the campaign's stream comes back afterwards.
        here = self.systems[self.current_system]
        self.systems = [dataclasses.replace(s, name='Simulator', hazard=setup['hazard'], difficulty=setup['threat'], has_station=False,
                                            seed=random.randrange(10**6)) if s is here else s for s in self.systems]
        self.station_pos = Vec2(-99999, -99999)
        self.pois, self.enemies, self.loot, self.mines, self.projectiles, self.floaters = [], [], [], [], [], []
        self.missions, self.tracked_mission, self.waypoint, self.outpost = [], None, None, None
        self.expedition, self.operation, self.ashfall = empty_expedition(self.systems), empty_operation(), empty_ashfall()
        self.finale = empty_finale()
        self.faction_stories, self.first_flight = empty_stories(), empty_first_flight()
        self.contract_board, self.offensives, self.smuggling = empty_board(), empty_offensives(), empty_smuggling()
        self.travel_route = empty_route()
        self.rematches = empty_rematches()
        self.freighters = empty_freighters()
        self.passengers = empty_passengers()
        self.mystery = empty_mystery()
        self.boarding, self.hulks, self.board_hulk = empty_boarding(), [], None
        self.combat_stats = empty_combat_stats()
        if not wing:
            self.wingmen['pilots'] = []
        self.docked = self.show_map = False
        self.target = None
        self.scan_ring = 0.0
        self.player = ship
        self.link_pilot()
        ship.recalculate_stats(reset=True)
        ship.hull = self.repair_limit()
        ship.pos, ship.vel, ship.angle = Vec2(WORLD_W / 2, WORLD_H / 2), Vec2(), -90.0
        ship.weapon_cooldowns = dict.fromkeys(ship.weapon_cooldowns, 0.0)
        ship.recovery_timer = ship.dead_timer = ship.dash_cooldown = 0.0
        self.fx.clear()
        self.clear_traffic()
        self.reset_wingmen_flight()
        self.reset_maneuvers()
        self.reset_industry()
        self.reset_hazards()
        self.ready_abilities()
        self.reset_fight()
        self.elite_calm = {}
        for i in range(setup['count']):
            spot = ship.pos + Vec2(0, -START_DISTANCE).rotate((i - (setup['count'] - 1) / 2) * 16)
            rank = setup['elite'] if type(setup['elite']) is int else 0
            enemy = (self.make_rematch(self.sim_setup['kind'], spot, rank) if rank
                     else self.scale_hostile(Enemy(self.sim_setup['kind'], spot, setup['threat'])))
            if setup['elite'] and i == 0 and not rank:
                apply_trait(enemy, setup['elite'])
            self.enemies.append(enemy)

    def end_simulation(self):
        """Stop early, from the pause menu or because the window is closing."""
        if self.simulation:
            self.finish_simulation(self.simulation['outcome'] or 'left')

    def restart_simulation(self):
        self.end_simulation()
        self.sim_runs = self.sim_runs[1:]
        self.start_simulation()

    def finish_simulation(self, outcome):
        """Put the campaign back as it was and show how the fight went."""
        run, arena, self.arena = self.simulation_result(outcome), self.arena, None      # Its upgrades must not reach the campaign's ship.
        campaign, clocks = json.loads(self.simulation['campaign']), self.simulation['clocks']
        self.simulation = None
        self.install_save(self.prepare_load(campaign))
        self.autosave_elapsed, self.distance_carry, self.wage_clock = clocks
        if arena:
            self.finish_arena(arena, run)
        else:
            self.sim_runs = [run, *self.sim_runs][:MAX_RUNS]
            self.sim_tab = 'results'
        self.open_menu('simulator')

    def simulation_result(self, outcome):
        sim, stats, ship = self.simulation, self.combat_stats, self.player
        hull = stats['hulls'].get(ship.ship_id, {'damage': 0.0, 'taken': 0.0})
        worst = max(stats['sources'], key=lambda k: stats['sources'][k]['damage'], default='')
        weapons = sorted(((wid, r['damage'], r['hits'] / r['shots'] if r['shots'] else 0.0) for wid, r in stats['weapons'].items()),
                         key=lambda row: -row[1])
        return {'outcome': outcome, 'text': sim['text'], 'seconds': sim['seconds'], 'ship': self.catalog['ships'][ship.ship_id]['name'], 'ship_id': ship.ship_id,
                'weapons': weapons, 'dealt': hull['damage'], 'wing': sum(r['damage'] for r in stats['wingmen'].values()),
                'taken': hull['taken'], 'worst': source_name(worst) if worst else '',
                'left': max(0.0, ship.hull + ship.shield) / sim['start'] if ship.hull > 0 else 0.0}

    # ------------------------------------------------------------------
    # The fight
    # ------------------------------------------------------------------
    def update_simulation(self, dt):
        """One frame, in place of FlightLoopMixin.update: the same steps in the same order, without the campaign's."""
        sim = self.simulation
        if sim['outcome']:
            sim['tail'] -= dt
            if sim['tail'] <= 0:
                self.finish_simulation(sim['outcome'])
            return
        shield, hull = self.player.shield, self.player.hull
        self.update_player_ship(dt)
        self.update_hazard(dt)
        self.update_roles(dt)
        self.update_hostiles(dt)
        self.update_warlord(dt)
        self.update_elites(dt)
        self.update_mines(dt)
        self.update_rocks(dt)
        self.update_gravity(dt)
        self.update_projectiles(dt)
        self.update_abilities(dt)
        self.wage_clock = 0.0
        self.update_wingmen(dt)
        self.resolve_simulated()
        sim['seconds'] += dt
        self.play_seconds += dt
        self.tick_combat_log(dt)
        if self.player.hull <= 0 and not self.arena_spared():
            self.player.hull = self.player.shield = 0
            self.player.vel = Vec2()
            self.target = None
            self.clear_abilities()
            self.fx.explosion(self.player.pos, 48, (255, 170, 90))
            self.play_sound('explosion')
            sim['outcome'] = 'lost'
        elif not self.enemies and not self.arena:
            sim['outcome'] = 'won'
        else:
            self.play_hit_sounds(shield, hull)
            if self.arena:
                self.update_arena(dt)
        self.update_navigation()

    def resolve_simulated(self):
        """Destroyed hostiles explode and are gone: no loot, score or progress."""
        from visual_fx import engine_color
        for enemy in [e for e in self.enemies if not e.alive]:
            self.fx.explosion(enemy.pos, enemy.radius * (1.4 if enemy.boss else 1.0), engine_color(enemy.kind))
            self.play_sound('explosion', enemy.pos)
            self.elite_blast(enemy)
            if self.arena:
                self.arena_kill(enemy)
        self.enemies = [e for e in self.enemies if e.alive]

    def route_simulator_event(self, event):
        """True for flight controls that do nothing in the simulator."""
        if not self.simulation or self.state != 'flight' or event.type != pygame.KEYDOWN:
            return False
        action = next((name for name, key in self.settings['bindings'].items() if key == event.key), None)
        if action in BLOCKED or event.key in (pygame.K_F5, pygame.K_F9):
            self.notify('Not in the simulator. Pause to end the fight.', 2, DIM)
            return True
        return False

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def draw_simulation_status(self):
        """In place of the navigation line and the ship-destroyed panel."""
        sim = self.simulation
        if sim['outcome']:
            won = sim['outcome'] == 'won'
            self.text('ALL HOSTILES DESTROYED' if won else 'SHIP LOST', 440, 250, 460, GREEN if won else RED, self.big)
        pause = pygame.key.name(self.settings['bindings']['Pause']).upper()
        if self.arena:
            self.draw_arena_banner()
            self.text(f'{self.arena_status()} | [{pause}] Pause', 274, 78, 650, CYAN, self.small)
            return
        self.text(f'Simulation / {len(self.enemies)} hostile{"s" if len(self.enemies) != 1 else ""} left / {sim["seconds"]:.0f} s | '
                  f'[{pause}] End or restart', 274, 78, 650, CYAN, self.small)

    def sim_pause_actions(self):
        if self.arena:
            return self.arena_pause_actions()
        return [('Resume', self.back, True), ('Restart the fight', self.restart_simulation, True),
                ('End the simulation', self.end_simulation, True), ('Settings', self.open_settings, True),
                ('Flight help', self.toggle_help, True), ('Quit game', self.request_quit, True)]

    def menu_simulator(self):
        self.page_panel('Combat simulator', 'Practice only: no loot, credits, experience or damage. Your campaign waits here.')
        for i, (tab, label) in enumerate((('setup', 'Practice fight'), ('results', f'Results ({len(self.sim_runs)})'), ('arena', 'Survival arena'))):
            self.button((560 + i * 216, 45, 206, 40), label, lambda t=tab: self.choose_sim_tab(t), accent=self.sim_tab == tab)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        {'setup': self.draw_sim_setup, 'results': self.draw_sim_results, 'arena': self.draw_arena_tab}[self.sim_tab]()

    def choose_sim_tab(self, tab):
        self.sim_tab = tab
        self.ui_state = None

    def draw_sim_setup(self):
        from game_data import ENEMY_STATS
        kinds = self.sim_opponents()
        self.sim_page_step(0)
        pages = (len(kinds) - 1) // PAGE_SIZE + 1
        self.text('Hostiles you have fought', 76, 124, 440, CYAN, self.small)
        for i, kind in enumerate(kinds[self.sim_page * PAGE_SIZE:][:PAGE_SIZE]):
            boss = ' (boss)' if ENEMY_STATS[kind].get('boss') else ''
            self.button((76, 154 + i * 48, 440, 42), ENEMY_STATS[kind]['name'] + boss, lambda k=kind: self.choose_sim_opponent(k),
                        accent=self.sim_setup['kind'] == kind)
        if pages > 1:
            self.button((76, 540, 130, 38), 'Previous', lambda: self.change_page(-1), enabled=self.sim_page > 0)
            self.text(f'{self.sim_page + 1} / {pages}', 262, 547, 90, DIM, self.small)
            self.button((386, 540, 130, 38), 'Next', lambda: self.change_page(1), enabled=self.sim_page < pages - 1)
        ship, errors = self.sim_ship()
        elite = self.sim_choice('elite')
        rows = [('Number', 'count', str(self.sim_choice('count'))), ('Threat', 'threat', str(self.sim_choice('threat'))),
                (('Rematch', 'elite', f'Rank {elite}' if elite else 'No') if self.sim_boss() else
                 ('Elite', 'elite', ELITE_TRAITS[elite][0] if elite else 'None')),
                ('Hazard', 'hazard', self.sim_choice('hazard')),
                ('Wingmen', 'wing', 'With you' if self.sim_choice('wing') else 'Alone'), *self.sim_ship_rows(ship)]
        for i, (label, field, value) in enumerate(rows):
            self.sim_choice_row((540, 124 + i * 44, 658, 40), label, field, value, 136)
        self.text(errors[0] if errors else self.sim_opponent_text() + '.', 554, 528, 640, YELLOW if errors else GREEN, self.small, 2)
        self.button((858, 604, 340, 44), 'Start the fight', self.start_simulation, enabled=not errors, accent=True)

    def sim_ship_rows(self, ship):
        """The ship and its weapons as (label, field, value) rows."""
        hull = self.catalog['ships'][ship.ship_id]['name']
        rows = [('Ship', 'ship', f'Yours: {hull}' if self.sim_choice('ship') < 0 else f'Borrowed: {hull}')]
        for slot, wid in enumerate(ship.weapons):
            loan = '' if wid in self.player.owned_weapons else ' (borrowed)'
            rows.append((f'Weapon {slot + 1}', slot, SHORT_NAMES.get(wid, wid) + loan))
        return rows

    def sim_choice_row(self, rect, label, field, value, label_width, arrow=56):
        """One choice with buttons for the previous and the next option."""
        x, y, w, h = rect
        several, middle = len(self.sim_options(field)) > 1, y + (h - self.small.get_linesize()) // 2
        left = x + label_width + 14
        draw.rect(self.screen, CARD, rect, border_radius=8)
        self.text(label, x + 14, middle, label_width, DIM, self.small)
        self.button((left, y + 2, arrow, h - 4), '<', lambda: self.step_sim_choice(field, -1), enabled=several)
        self.text(value, left + arrow + 16, middle, x + w - left - 2 * arrow - 28, WHITE, self.small)
        self.button((x + w - arrow - 4, y + 2, arrow, h - 4), '>', lambda: self.step_sim_choice(field, 1), enabled=several)

    def draw_sim_results(self):
        colors = {'won': GREEN, 'lost': RED, 'left': YELLOW}
        if not self.sim_runs:
            self.text('No fights yet. Results stay here until you close the game or load another campaign.', 88, 140, 1090, DIM, self.small)
        for i, run in enumerate(self.sim_runs):
            y = 122 + i * 94
            color = colors[run['outcome']]
            draw.rect(self.screen, CARD, (76, y, 1122, 88), border_radius=8)
            draw.rect(self.screen, color, (76, y + 8, 4, 72), border_radius=2)
            self.text(OUTCOMES[run['outcome']], 94, y + 5, 150, color, self.small)
            self.text(f'{run["seconds"]:.0f} s', 94, y + 31, 150, WHITE, self.small)
            self.text(f'{run["left"]:.0%} left' if run['outcome'] != 'lost' else '', 94, y + 57, 150, DIM, self.small)
            self.text(f'{run["ship"]} against {run["text"]}', 252, y + 5, 934, WHITE, self.small)
            wing = f', wing {run["wing"]:,.0f}' if run['wing'] >= 1 else ''
            rate = run['dealt'] / max(1.0, run['seconds'])
            worst = f', mostly from {run["worst"]}' if run['worst'] else ''
            self.text(f'Dealt {run["dealt"]:,.0f} ({rate:.0f} a second){wing}. Took {run["taken"]:,.0f}{worst}.', 252, y + 31, 934, WHITE, self.small)
            guns = ' | '.join(f'{SHORT_NAMES.get(wid, wid)} {damage:,.0f}, {hits:.0%} hit' for wid, damage, hits in run['weapons'])
            self.text(guns or 'No shots fired.', 252, y + 57, 934, DIM, self.small)
        self.button((858, 604, 340, 44), 'Fight again', self.start_simulation, enabled=not self.sim_ship()[1], accent=True)

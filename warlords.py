"""Warlord rematches: a warlord you have beaten calls you out, with new moves and a second phase.

The Warlords screen (station menu, [V]) lists the five. Accepting a challenge names a system where that warlord waits; go
there, fly to the marked spot and it attacks. Jumping, docking or losing your ship ends the fight, and the challenge stays
open. Each win raises the rank of the next rematch, up to RANKS, and pays more; the third win earns a Mk III trophy.

``self.rematches`` (saved) is ``{'wins', 'ready', 'challenge'}``: wins and the jump count at which each warlord is ready
again, and the open challenge ``{'kind', 'system', 'spot'}`` or None. ``spot`` is chosen when you first arrive. The warlord
itself is an ordinary boss with ``rank`` set, and ``phase`` 2 once badly damaged (ships.Enemy; both saved). The simulator
uses ``make_rematch`` and ``update_warlord`` too.
"""
from __future__ import annotations

import copy
import random

import pygame

from finale_data import WITNESS
from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from rendering import draw
from warlord_data import CATEGORY, ESCORT_NOTE, FIRST_REST, MK3, MK3_WINS, MOVES, PAY, RANKS, REPEAT_PAY, REST, WARLORDS, XP, rematch_modules
from warlord_moves import WARN

Vec2 = pygame.Vector2

ESCORT_TAG = 'Sworn '
MAX_WINS = 10**6
CLOSE = 850                  # Metres from the spot at which the warlord attacks.
AWAKE = 1250                 # It starts no move with you further away than this.
GATHER = 2.5                 # Seconds of the change to the second phase, during which it is nearly invulnerable.
REFILL = .6                  # Share of its shield that it regains then.
FIRST_EVERY, SECOND_EVERY = 6.0, 4.2


def empty_rematches():
    return {'wins': dict.fromkeys(WARLORDS, 0), 'ready': dict.fromkeys(WARLORDS, 0), 'challenge': None}


def rank_of(wins):
    """The rank of the next rematch after this many wins."""
    return min(RANKS, wins + 1)


def rank_threat(rank):
    return 2 + rank


def turning_point(rank):
    """The share of its hull at which the second phase begins."""
    return .5 if rank < 3 else .65


def rematch_pay(wins):
    return PAY[wins] if wins < RANKS else REPEAT_PAY


def valid_marks(enemy):
    """Whether a loaded hostile's rank and phase make sense."""
    return type(enemy.rank) is int and type(enemy.phase) is int and 0 <= enemy.rank <= RANKS and \
        (enemy.phase in (1, 2) and enemy.kind in WARLORDS if enemy.rank else enemy.phase in (1, 1 + (enemy.kind == WITNESS)))


def validate_rematches(raw, trophies, decoded, systems, current, jumps, player):
    if not isinstance(raw, dict) or set(raw) != set(empty_rematches()):
        raise ValueError('Missing or invalid rematches.')
    wins, ready, challenge = raw['wins'], raw['ready'], raw['challenge']
    for table, most in ((wins, MAX_WINS), (ready, jumps + max(REST, FIRST_REST))):
        if not isinstance(table, dict) or set(table) != set(WARLORDS) or any(type(n) is not int or not 0 <= n <= most for n in table.values()):
            raise ValueError('Invalid rematch record.')
    if any(count and not trophies[kind] for kind, count in wins.items()):
        raise ValueError('A rematch was won against a warlord that was never beaten.')
    if player.owned_modules & {key for key, _ in MK3.values()} != rematch_modules(wins):
        raise ValueError('Rematch trophies do not match the wins.')
    if challenge is not None:
        if not isinstance(challenge, dict) or set(challenge) != {'kind', 'system', 'spot'} or challenge['kind'] not in WARLORDS \
                or not trophies[challenge['kind']] or challenge['system'] not in {s.system_id for s in systems}:
            raise ValueError('Invalid challenge.')
        spot = challenge['spot']
        if spot is not None and (not isinstance(spot, list) or len(spot) != 2 or any(type(n) not in (int, float) or not 0 <= n <= 5600 for n in spot)):
            raise ValueError('Invalid place for a challenge.')
    here = systems[current].system_id
    for sid, state in decoded.items():
        ranked = [e for e in state['enemies'] if e.rank]
        if ranked and (len(ranked) > 1 or challenge is None or sid != here or challenge['system'] != here or challenge['spot'] is None
                       or ranked[0].kind != challenge['kind'] or ranked[0].rank != rank_of(wins[challenge['kind']])):
            raise ValueError('A warlord is here without its challenge.')
    return copy.deepcopy(raw)


class WarlordsMixin:
    def reset_warlords(self):
        """On arriving in a system, after loading and on entering the simulator."""
        self.warlord_moves = []
        self.next_move = 3.0
        self.last_move = ''
        self.gather = 0.0
        self.challenge_marked = False

    def setup_warlords(self):
        self.rematches = empty_rematches()
        self.warlord_rng = random.Random()
        self.warlord_shown = 'grim_voss'
        self.warlords_told = False
        self.reset_warlords()

    # ------------------------------------------------------------------
    # Challenges
    # ------------------------------------------------------------------
    def warlord_list(self):
        """Those on the screen. The Stoker stays unnamed until you have met it."""
        return [kind for kind in WARLORDS if kind != 'stoker' or self.trophies['stoker'] or self.ashfall['stage'] >= 4]

    def warlord_rest(self, kind):
        """Jumps until it is ready to fight again."""
        return max(0, self.rematches['ready'][kind] - self.sector_activity['jumps'])

    def challenge_problem(self, kind):
        """Why this challenge cannot be accepted now; '' when it can."""
        if not self.trophies[kind]:
            return 'Beat this warlord once before it will call you out.'
        if self.rematches['challenge']:
            return 'One challenge at a time: finish or withdraw from the open one.'
        rest = self.warlord_rest(kind)
        return f'Rebuilding. Ready after {rest} more jump{"s" if rest != 1 else ""}.' if rest else ''

    def rest_warlord(self, kind, jumps=FIRST_REST):
        self.rematches['ready'][kind] = self.sector_activity['jumps'] + jumps

    def challenge_system(self, kind):
        """Where this warlord waits next: a system of its own faction, never the one you are in."""
        from ashfall import region_of
        here = self.systems[self.current_system]
        region = 1 if kind == 'stoker' else 0
        away = [s for s in self.systems if s is not here and region_of(s) == region]
        own = [s for s in away if self.boss_for_system(s) == kind]
        pick = random.Random(f'{self.session_id}:{kind}:{self.rematches["wins"][kind]}')
        return pick.choice([s for s in own if s.difficulty >= 3] or own or [s for s in away if s.difficulty >= 4] or away)

    def accept_challenge(self, kind):
        problem = self.challenge_problem(kind)
        if problem:
            self.notify(problem, 4, YELLOW)
            return False
        system = self.challenge_system(kind)
        self.rematches['challenge'] = {'kind': kind, 'system': system.system_id, 'spot': None}
        self.chart_systems((system.system_id,))
        self.notify(f'{WARLORDS[kind]["short"]} waits in {system.name}.', 5, CYAN)
        self.write_log('battle', f'Accepted a challenge from {WARLORDS[kind]["short"]}, in {system.name}.')
        self.autosave('challenge accepted')
        return True

    def withdraw_challenge(self):
        """No penalty: the warlord simply waits for your next visit to this screen."""
        self.leave_warlord()
        self.rematches['challenge'] = None

    def challenge_here(self):
        challenge = self.rematches['challenge']
        return challenge if challenge and challenge['system'] == self.systems[self.current_system].system_id else None

    def challenge_spot(self):
        """Away from the station, sites, rocks and wells."""
        from game_data import WORLD_H, WORLD_W
        busy = [(Vec2(WORLD_W / 2, WORLD_H / 2), 1100), *((p.pos, 420) for p in self.pois), *((w, 620) for w in self.all_wells())]
        for _ in range(300):
            spot = Vec2(self.warlord_rng.randint(900, WORLD_W - 900), self.warlord_rng.randint(900, WORLD_H - 900))
            if all(spot.distance_to(pos) > gap for pos, gap in busy):
                break
        return [float(round(spot.x)), float(round(spot.y))]

    def track_challenge(self):
        """The screen's button: a waypoint here, or the system on the chart."""
        challenge = self.rematches['challenge']
        if self.challenge_here():
            self.docked = False
            self.mark_challenge()
            self.open_menu('flight')
        else:
            self.sector_selection = next(i for i, s in enumerate(self.systems) if s.system_id == challenge['system'])
            self.open_menu('sector')

    def mark_challenge(self):
        challenge = self.challenge_here()
        if challenge['spot'] is None:
            challenge['spot'] = self.challenge_spot()
        self.challenge_marked = True
        self.set_waypoint(f'{WARLORDS[challenge["kind"]]["short"]} waits here', Vec2(challenge['spot']), close_map=False)

    def challenge_progress(self):
        """The objective line in flight."""
        challenge, boss = self.rematches['challenge'], self.rematch_boss()
        if boss:
            return f'Phase {boss.phase} of 2 | ' + ('Destroy its choir first' if boss.guarded and self.gather <= 0 else 'Jumping or docking ends the fight')
        gap = Vec2(challenge['spot']).distance_to(self.player.pos) if challenge['spot'] else 0
        return f'{int(gap)} m away. It attacks when you come close'

    def tell_of_rematch(self):
        """On docking: say once a session that somebody wants a rematch."""
        if not self.warlords_told and not self.rematches['challenge']:
            kind = next((k for k in WARLORDS if not self.challenge_problem(k)), None)
            if kind:
                self.warlords_told = True
                self.notify(f'{WARLORDS[kind]["short"]} is back and wants a rematch: Warlords [V].', 7, CYAN)

    # ------------------------------------------------------------------
    # The fight
    # ------------------------------------------------------------------
    def rematch_boss(self):
        return next((e for e in self.enemies if e.rank and e.alive), None)

    def make_rematch(self, kind, pos, rank):
        """The warlord as it returns at this rank."""
        from ships import Enemy
        boss = self.scale_hostile(Enemy(kind, pos, rank_threat(rank)))
        boss.rank = rank
        boss.damage_mult *= WARLORDS[kind].get('guns', 1)
        bulk = WARLORDS[kind].get('bulk', 1)
        boss.hull_max, boss.shield_max = boss.hull_max * bulk, boss.shield_max * bulk
        boss.hull, boss.shield = boss.hull_max, boss.shield_max
        boss.name = f'{WARLORDS[kind]["short"]}, rematch {rank}'
        return boss

    def begin_rematch(self):
        challenge = self.challenge_here()
        kind = challenge['kind']
        self.reset_warlords()
        self.challenge_marked = True
        boss = self.make_rematch(kind, Vec2(challenge['spot']), rank_of(self.rematches['wins'][kind]))
        self.enemies.append(boss)
        if boss.rank >= 4:
            self.call_escort(boss, 1)
        self.stop_extraction()
        self.target = ('enemy', boss)
        self.play_sound('alarm')
        self.notify(f'{WARLORDS[kind]["short"]}: "{WARLORDS[kind]["call"]}"', 6, YELLOW)

    def call_escort(self, boss, count=2):
        from flight_loop import MAX_HOSTILES
        from ships import Enemy
        for i, kind in enumerate(WARLORDS[boss.kind]['escort'][:count]):
            if len(self.enemies) < MAX_HOSTILES or WARLORDS[boss.kind].get('guarded'):
                ship = self.scale_hostile(Enemy(kind, self.in_world(boss.pos + Vec2(0, 210 * (1 - 2 * i)).rotate(boss.angle)), 1 + boss.rank // 2))
                ship.name = ESCORT_TAG + ship.name
                self.enemies.append(ship)

    def escort_alive(self):
        return any(e.alive and e.name.startswith(ESCORT_TAG) for e in self.enemies)

    def update_warlord(self, dt):
        """Every flight frame, after hostiles have moved: watch for the open challenge and run the warlord's moves."""
        if self.finale['active']:
            boss = self.witness()
            if boss:
                self.run_witness(boss, dt)
            return
        boss = self.rematch_boss()
        if boss is None:
            self.warlord_moves = []
            if not self.simulation and self.challenge_here():
                if not self.challenge_marked:
                    self.mark_challenge()
                if Vec2(self.rematches['challenge']['spot']).distance_to(self.player.pos) < CLOSE:
                    self.begin_rematch()
            return
        if boss.phase == 1 and boss.hull <= boss.hull_max * turning_point(boss.rank):
            self.turn_warlord(boss)
        self.gather = max(0.0, self.gather - dt)
        choir = boss.phase == 2 and WARLORDS[boss.kind].get('guarded') and self.escort_alive()
        boss.guarded = self.gather > 0 or bool(choir)
        self.update_moves(boss, dt)
        if self.gather > 0 or self.warlord_moves or self.hidden() or self.player.hull <= 0 or boss.pos.distance_to(self.player.pos) > AWAKE:
            return
        self.next_move -= dt
        if self.next_move <= 0:
            every = FIRST_EVERY if boss.phase == 1 else SECOND_EVERY
            self.next_move = every * (1 - .07 * (boss.rank - 1)) * WARLORDS[boss.kind].get('haste', 1)
            moves = WARLORDS[boss.kind]['first' if boss.phase == 1 else 'second']
            self.last_move = moves[(moves.index(self.last_move) + 1) % len(moves)] if self.last_move in moves else moves[0]
            self.start_move(boss, self.last_move)

    def turn_warlord(self, boss):
        """The second phase: a shield, an escort and new moves."""
        boss.phase = 2
        boss.shield = max(boss.shield, boss.shield_max * REFILL)
        self.gather, self.next_move, self.last_move, self.warlord_moves = GATHER, .8, '', []
        self.call_escort(boss)
        self.play_sound('alarm')
        self.fx.explosion(boss.pos, 60, WARN)
        self.notify(f'{WARLORDS[boss.kind]["short"]}: "{WARLORDS[boss.kind]["turn"]}"', 5, YELLOW)
        if WARLORDS[boss.kind].get('guarded'):
            self.notify(ESCORT_NOTE, 6, CYAN)

    def interrupt_moves(self):
        """A flash pulse breaks off whatever a warlord is still aiming."""
        self.warlord_moves = [m for m in self.warlord_moves if not m.warning]

    def leave_warlord(self):
        """You jumped, docked or lost your ship: the warlord goes, and waits for another try."""
        boss = self.rematch_boss()
        if boss:
            self.enemies = [e for e in self.enemies if not e.rank and not e.name.startswith(ESCORT_TAG)]
            if self.target is not None and self.target[1] not in self.enemies and self.target[0] == 'enemy':
                self.target = None
            self.notify(f'{WARLORDS[boss.kind]["short"]} breaks off. The challenge stays open.', 5, YELLOW)
        self.reset_warlords()

    def win_rematch(self, boss):
        """In place of what a boss gives the first time."""
        from game_data import MODULES
        kind, record = boss.kind, self.rematches
        pay = rematch_pay(record['wins'][kind])
        record['wins'][kind] = min(MAX_WINS, record['wins'][kind] + 1)
        record['challenge'] = None
        self.rest_warlord(kind, REST)
        self.reset_warlords()
        if self.waypoint and self.waypoint['label'] == f'{WARLORDS[kind]["short"]} waits here':
            self.waypoint = None          # One that you set yourself stays.
        self.player.credits += pay
        self.record_stat('credits_earned', pay, check=False)
        self.gain_xp(XP * boss.rank)
        self.play_sound('reward')
        self.notify(WARLORDS[kind]['end'], 7, CYAN)
        self.notify(f'Rematch {boss.rank} won: {pay:,} credits.', 6, GREEN)
        self.award_boss_trophy(kind, rematch=True)
        if record['wins'][kind] == MK3_WINS:
            key = MK3[kind][0]
            self.player.owned_modules.add(key)
            self.notify(f'Trophy earned: {MODULES[CATEGORY[kind]][key]["name"]}. Fit it free in the equipment bay.', 7, YELLOW)
        self.post_news('battle', f'{WARLORDS[kind]["short"]} has been beaten again, in {self.systems[self.current_system].name}.')
        for ship in self.enemies:             # The escort has nobody left to be sworn to.
            ship.name = ship.name.removeprefix(ESCORT_TAG)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw_warlord(self):
        if self.finale['active']:
            if boss := self.witness():
                self.draw_witness(boss)
            return
        boss = self.rematch_boss()
        if boss is None:
            challenge = self.challenge_here()
            if challenge and challenge['spot'] and not self.simulation:
                at = Vec2(challenge['spot']) - self.camera
                draw.circle(self.screen, WARN, at, 60, 2)
                draw.circle(self.screen, WARN, at, 12, 2)
            return
        self.draw_moves(boss)
        at = boss.pos - self.camera
        for i in range(boss.rank):            # One mark for each rank.
            draw.circle(self.screen, WARN, at + Vec2((i - (boss.rank - 1) / 2) * 14, boss.radius + 24), 4)
        if boss.guarded:
            draw.circle(self.screen, CYAN, at, boss.radius + 16, 3)
            for ship in self.enemies if self.gather <= 0 else ():
                if ship.alive and ship.name.startswith(ESCORT_TAG):
                    self.draw_role_beam(ship.pos, boss.pos, CYAN)

    # ------------------------------------------------------------------
    # The screen
    # ------------------------------------------------------------------
    def open_warlords(self):
        challenge = self.rematches['challenge']
        if challenge:
            self.warlord_shown = challenge['kind']
        self.open_menu('warlords')

    def choose_warlord(self, kind):
        self.warlord_shown = kind
        self.ui_state = None

    def warlord_status(self, kind):
        challenge = self.rematches['challenge']
        if challenge and challenge['kind'] == kind:
            return f'Waiting in {self.system_name(challenge["system"])}', YELLOW
        if not self.trophies[kind]:
            return 'Not beaten yet', DIM
        rest = self.warlord_rest(kind)
        rank = rank_of(self.rematches['wins'][kind])
        return (f'Rebuilding: {rest} more jump{"s" if rest != 1 else ""}', DIM) if rest else (f'Wants rematch {rank}', GREEN)

    def rematch_reward(self, kind):
        from game_data import MODULES
        wins = self.rematches['wins'][kind]
        parts = [f'{rematch_pay(wins):,} credits', 'a warlord\'s loot']
        if self.trophies[kind] == 1:
            parts.append('the Mk II trophy')
        if wins + 1 == MK3_WINS:
            parts.append(MODULES[CATEGORY[kind]][MK3[kind][0]]['name'])
        return 'Reward: ' + ', '.join(parts) + '.' + (f' Win {MK3_WINS - wins} more for the Mk III trophy.' if wins + 1 < MK3_WINS else '')

    def menu_warlords(self):
        self.page_panel('Warlords', 'Warlords you have beaten come back stronger. Accept a challenge, then fly to where they wait.')
        kinds = self.warlord_list()
        if self.warlord_shown not in kinds:
            self.warlord_shown = kinds[0]
        for i, kind in enumerate(kinds):
            y = 126 + i * 92
            status, color = self.warlord_status(kind)
            draw.rect(self.screen, CARD, (76, y, 430, 84), border_radius=8)
            self.button((84, y + 6, 414, 40), WARLORDS[kind]['short'], lambda k=kind: self.choose_warlord(k), accent=kind == self.warlord_shown)
            self.text(status, 96, y + 52, 260, color, self.small)
            self.text(f'Wins {self.rematches["wins"][kind]}', 372, y + 52, 124, DIM, self.small)
        self.draw_warlord_card(self.warlord_shown)
        challenge = self.rematches['challenge']
        mine = challenge and challenge['kind'] == self.warlord_shown
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        if mine:
            self.button((526, 604, 250, 44), 'Withdraw', self.withdraw_challenge)
            self.button((792, 604, 406, 44), 'Fly there' if self.challenge_here() else 'Show on the chart', self.track_challenge, accent=True)
        else:
            self.button((792, 604, 406, 44), 'Accept the challenge', lambda: self.accept_challenge(self.warlord_shown),
                        enabled=not self.challenge_problem(self.warlord_shown), accent=True)

    def draw_warlord_card(self, kind):
        data, rank = WARLORDS[kind], rank_of(self.rematches['wins'][kind])
        draw.rect(self.screen, CARD, (526, 126, 672, 460), border_radius=10)
        image = self.assets.enemies[kind]
        self.screen.blit(image, image.get_rect(center=(1132, 186)))
        self.text(f'{data["short"]}, rematch {rank} of {RANKS}', 544, 138, 520, CYAN)
        self.text(f'"{data["call"]}"' if self.trophies[kind] else 'You have not beaten this warlord yet.', 544, 170, 520, WHITE, self.small, 2)
        y = 234
        for title, moves in (('From the start', data['first']), (f'Below {turning_point(rank):.0%} hull', data['second'])):
            self.text(title, 544, y, 630, YELLOW, self.small)
            y += 26
            for move in moves:
                if move in data['first'] and moves is data['second']:
                    self.text(f'{MOVES[move][0]} again, more often.', 544, y, 636, DIM, self.small)
                    y += 26
                else:
                    self.text(f'{MOVES[move][0]}: {MOVES[move][1]}', 544, y, 636, WHITE, self.small, 2)
                    y += 52
        self.text('It also regains its shield and calls two escorts.' + (f' {ESCORT_NOTE}' if data.get('guarded') else ''), 544, y, 636, DIM, self.small, 2)
        self.text(self.rematch_reward(kind), 544, 484, 636, GREEN, self.small, 2)
        problem = '' if self.rematches['challenge'] and self.rematches['challenge']['kind'] == kind else self.challenge_problem(kind)
        self.text(problem, 544, 540, 636, YELLOW, self.small, 2)

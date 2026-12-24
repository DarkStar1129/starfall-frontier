"""The survival arena: waves of hostiles without end, an upgrade after each, and a table of your best runs.

It runs inside the combat simulator (simulator.py), so the campaign waits in the same safe copy and nothing in the arena
touches it. ``self.arena`` is None outside a run. During one it holds the wave, the points and the upgrades; the wave's
hostiles wait in ``queue`` and arrive as others are destroyed.

Upgrades last for the run. Most are multipliers that join those of ship abilities in ``Player.effects``
(``AbilitiesMixin.link_effects``); the few that do something else are handled here.

The best runs belong to the player, not to a campaign: arena.json beside settings.json, like challenge runs.
"""
from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pygame

import ui_style
from elites import ELITE_TRAITS, apply_trait
from game_data import ENEMY_STATS, WORLD_H, WORLD_W
from interface import CARD, CYAN, DIM, EDGE, GREEN, WHITE, YELLOW
from platform_support import write_save
from rendering import draw

Vec2 = pygame.Vector2

RUNS_FILE = 'arena.json'
MAX_RUNS, RUNS_SHOWN = 50, 7
CHOICES = 3
LEADER_EVERY, WARLORD_FROM = 5, 10
MAX_HOSTILES_IN_WAVE = 16
ARRIVAL_DISTANCE = 850
ARRIVAL_GAP = 1.2                # Seconds between two hostiles that arrive in the middle of a wave.
LONG_WAVE = 120                  # Seconds after which hostiles hit harder and harder: as much again every minute.
CALM = 1.4                       # Seconds between the last shot of a wave and the upgrades.
WAVE_REPAIR = .15                # Share of the hull repaired after a wave.
WAVE_POINTS, FAST_WAVE, FAST_SHARE = 100, 60, .5
SPARE_HULL, SPARE_SHIELD = .4, 2.5
BLAST_RANGE, BLAST_SHARE = 220, .2
LIMIT = 10**9

FAMILIES = {
    'raiders': (1, ('raider_scout', 'raider_gunship', 'missile_boat', 'raider_stalker')),
    'drones': (1, ('mining_drone', 'cutter_drone', 'drone_tender', 'drone_controller')),
    'cultists': (3, ('cult_interceptor', 'cult_beamship', 'cult_minelayer', 'cult_siphoner')),
    'sentinels': (4, ('sentinel_probe', 'sentinel_aegis', 'sentinel_guardian')),
    'Ashen ships': (6, ('ashen_raker', 'ashen_anchor')),       # Only for pilots who have met them.
}
MOST = {'drone_tender': 1, 'drone_controller': 2, 'sentinel_aegis': 2, 'cult_siphoner': 2, 'cult_minelayer': 2, 'ashen_anchor': 2}
WARLORDS = ('grim_voss', 'excavator_prime', 'hollow_prophet', 'warden_axiom', 'stoker')


@dataclass(frozen=True)
class Upgrade:
    name: str
    icon: str
    text: str
    most: int                    # How often it can be taken; 0 for a repair, which is used up at once.
    total: Callable = None       # What n of them add up to, in words.
    effects: Callable = None     # The multipliers of n of them.


def percent(step):
    return lambda n: f'+{round(step * n * 100)}%'


UPGRADES = {
    'damage': Upgrade('Overcharge', 'battle', '20% more weapon damage.', 6, percent(.2), lambda n: {'damage': 1 + .2 * n}),
    'rate': Upgrade('Rapid loaders', 'upgrade', 'Weapons fire 15% more often.', 5, percent(.15), lambda n: {'reload': 1 / (1 + .15 * n)}),
    'range': Upgrade('Long barrels', 'simulator', '15% more weapon range.', 3, percent(.15), lambda n: {'range': 1 + .15 * n}),
    'hull': Upgrade('Extra plating', 'ship', '25% more hull, already repaired.', 6, percent(.25), lambda n: {'hull_max': 1 + .25 * n}),
    'shield': Upgrade('Shield capacitors', 'standing', '30% more shield.', 6, percent(.3), lambda n: {'shield_max': 1 + .3 * n}),
    'regen': Upgrade('Shield pumps', 'signal', 'The shield recharges 50% faster.', 5, percent(.5), lambda n: {'shield_regen': 1 + .5 * n}),
    'armor': Upgrade('Hardened armor', 'medal', '10% less damage from every hit.', 5, lambda n: f'-{round((1 - .9 ** n) * 100)}%', lambda n: {'taken': .9 ** n}),
    'speed': Upgrade('Engine tuning', 'travel', '10% more top speed.', 4, percent(.1), lambda n: {'speed': 1 + .1 * n}),
    'power': Upgrade('Reactor boost', 'story', '25% more energy, which also recharges faster.', 4, percent(.25),
                     lambda n: {'energy_max': 1 + .25 * n, 'energy_regen': 1 + .25 * n}),
    'wait': Upgrade('Quick systems', 'research', 'Ship abilities are ready again 20% sooner.', 3, lambda n: f'-{round((1 - .8 ** n) * 100)}%', lambda n: {'wait': .8 ** n}),
    'nanites': Upgrade('Salvage nanites', 'repair', 'Every hostile destroyed repairs 4% of your hull.', 4, lambda n: f'{4 * n}% each'),
    'siphon': Upgrade('Shield siphon', 'people', 'Every hostile destroyed restores 10% of your shield.', 3, lambda n: f'{10 * n}% each'),
    'blast': Upgrade('Chain reaction', 'new', f'Destroyed hostiles explode and deal {round(BLAST_SHARE * 100)}% of their hull as damage within {BLAST_RANGE} m.', 3, lambda n: f'{round(BLAST_SHARE * n * 100)}%'),
    'spare': Upgrade('Emergency core', 'hangar', f'Once, when your ship would be lost, it survives with {round(SPARE_HULL * 100)}% hull.', 1, lambda n: 'ready'),
    'repair': Upgrade('Full repair', 'repair', 'Restores your whole hull now.', 0),
}


# ----------------------------------------------------------------------
# Waves
# ----------------------------------------------------------------------
def wave_threat(wave):
    return 1 + .6 * (wave - 1) + .015 * (wave - 1) ** 2


def wave_damage(wave, seconds=0):
    """How hard hostiles hit. It outgrows any set of upgrades, and in a long wave it keeps growing, so every run ends."""
    return (.28 + .015 * (wave - 1) + .001 * (wave - 1) ** 2) * (1 + max(0, seconds - LONG_WAVE) / 60)


def wave_lead(wave):
    """How much better they aim ahead of a ship that moves."""
    return .03 * (wave - 1)


def wave_slots(wave):
    """How many hostiles can be around at once."""
    return min(8, 3 + wave // 2)


def plan_wave(wave, fought, rng):
    """{'names': words for the wave, 'leader': its leader's name or '', 'ships': [(kind, elite trait, leads)], in order}."""
    open_families = [name for name, (first, kinds) in FAMILIES.items()
                     if wave >= first and (name != 'Ashen ships' or any(kind in fought for kind in kinds))]
    chosen = rng.sample(open_families, 2 if wave >= 8 else 1)
    kinds = [kind for name in chosen for kind in FAMILIES[name][1] if ENEMY_STATS[kind]['score'] <= 60 + 40 * wave]
    budget, ships, leader = 130 + 55 * wave, [], ''
    if wave % LEADER_EVERY == 0:
        known = [kind for kind in WARLORDS if kind in fought]
        if wave >= WARLORD_FROM and known:
            kind, trait = rng.choice(known), ''
        else:
            kind = max((k for k in kinds if k not in MOST or k == 'drone_controller'), key=lambda k: ENEMY_STATS[k]['score'])
            trait = rng.choice(sorted(ELITE_TRAITS))
        ships.append((kind, trait, True))
        leader = (ELITE_TRAITS[trait][0] + ' ' if trait else '') + ENEMY_STATS[kind]['name']
        budget /= 2
    elites = wave // 4
    while len(ships) < MAX_HOSTILES_IN_WAVE:
        ready = [k for k in kinds if ENEMY_STATS[k]['score'] <= budget and sum(s[0] == k for s in ships) < MOST.get(k, 99)]
        if not ready:
            break
        kind = rng.choice(ready)
        trait = rng.choice(sorted(ELITE_TRAITS)) if elites and kind not in MOST and rng.random() < .3 else ''
        elites -= bool(trait)
        ships.append((kind, trait, False))
        budget -= ENEMY_STATS[kind]['score']
    return {'names': ' and '.join(chosen), 'leader': leader, 'ships': ships}


# ----------------------------------------------------------------------
# The table of best runs
# ----------------------------------------------------------------------
def sort_runs(runs):
    return sorted(runs, key=lambda r: (-r['points'], -r['waves'], r['seconds']))[:MAX_RUNS]


def valid_run(run):
    from campaign_mode import DIFFICULTIES
    from game_data import SHIP_HULLS
    whole = {'points': 0, 'waves': 1, 'kills': 0}
    datetime.fromisoformat(run['when'])
    return (set(run) == {*whole, 'seconds', 'ship', 'borrowed', 'difficulty', 'upgrades', 'when'}
            and all(type(run[k]) is int and low <= run[k] <= LIMIT for k, low in whole.items())
            and type(run['seconds']) in (int, float) and math.isfinite(run['seconds']) and 0 <= run['seconds'] <= LIMIT
            and run['ship'] in SHIP_HULLS and type(run['borrowed']) is bool and run['difficulty'] in DIFFICULTIES
            and isinstance(run['upgrades'], dict)
            and all(k in UPGRADES and type(n) is int and 1 <= n <= max(1, UPGRADES[k].most) for k, n in run['upgrades'].items()))


def load_runs(path):
    """The best runs in the profile. Malformed entries are dropped."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        print(f'Arena runs could not be read ({exc}); starting a fresh list.')
        return []
    runs = []
    for run in data.get('runs', []) if isinstance(data, dict) and isinstance(data.get('runs'), list) else []:
        try:
            if valid_run(run):
                runs.append(run)
        except (KeyError, TypeError, ValueError):
            continue
    return sort_runs(runs)


def clock(seconds):
    return f'{int(seconds) // 60}:{int(seconds) % 60:02}'


class ArenaMixin:
    def setup_arena(self):
        self.arena = None
        self.arena_runs = load_runs(self.data_dir / RUNS_FILE)
        self.arena_last = None           # The run just finished, for the screen that shows it.
        self.arena_rng = random.Random()

    # ------------------------------------------------------------------
    # A run
    # ------------------------------------------------------------------
    def start_arena(self):
        return self.start_simulation(arena=True)

    def begin_arena(self, borrowed):
        self.arena = {'wave': 0, 'cleared': 0, 'points': 0, 'kills': 0, 'upgrades': {}, 'offer': [], 'queue': [], 'ships': [],
                      'gap': 0.0, 'clock': 0.0, 'calm': None, 'bonus': 0, 'borrowed': borrowed, 'plan': plan_wave(1, self.fought, self.arena_rng)}
        self.next_wave()

    def next_wave(self):
        run = self.arena
        run['wave'] += 1
        run['queue'] = list(run['plan']['ships'])
        run.update(clock=0.0, calm=None, gap=0.0, offer=[], ships=[])
        self.player.energy, self.player.shield = self.player.stats['energy_max'], self.player.stats['shield_max']
        self.open_menu('flight')
        bearing = self.arena_rng.uniform(0, 360)
        for _ in range(min(len(run['queue']), wave_slots(run['wave']))):
            self.arrive(bearing + self.arena_rng.uniform(-35, 35))
        self.play_sound('alarm' if run['plan']['leader'] else 'jump')
        self.notify(self.wave_words(run['wave'], run['plan']) + '.', 5, YELLOW if run['plan']['leader'] else CYAN)

    def wave_words(self, wave, plan):
        n = len(plan['ships'])
        return f'Wave {wave}: {plan["names"]}, {n} hostile{"s" if n != 1 else ""}' + (f', led by {plan["leader"]}' if plan['leader'] else '')

    def arrive(self, bearing):
        """The next hostile of the wave jumps in."""
        from ships import Enemy
        kind, trait, leads = self.arena['queue'].pop(0)
        for turn in (0, 60, -60, 120, -120, 180):                # Not outside the system, nor on top of the ship.
            spot = self.player.pos + Vec2(0, -ARRIVAL_DISTANCE).rotate(bearing + turn)
            if 80 <= spot.x <= WORLD_W - 80 and 80 <= spot.y <= WORLD_H - 80:
                break
        threat = wave_threat(self.arena['wave'])
        enemy = Enemy(kind, Vec2(max(80, min(WORLD_W - 80, spot.x)), max(80, min(WORLD_H - 80, spot.y))),
                      1 + (threat - 1) / 3 if ENEMY_STATS[kind].get('boss') else threat + 2 * leads)
        if trait:
            apply_trait(enemy, trait)
        self.enemies.append(enemy)
        self.arena['ships'].append(enemy)
        self.fx.arrival(enemy.pos)

    def arena_room(self):
        """Summoned ships stop arriving above this."""
        return wave_slots(self.arena['wave']) + 3

    def update_arena(self, dt):
        """After every frame of the fight that the ship survived."""
        run = self.arena
        if run['calm'] is not None:
            run['calm'] -= dt
            if run['calm'] <= 0:
                self.offer_upgrades()
            return
        if run['clock'] <= LONG_WAVE < run['clock'] + dt:
            self.notify('This wave takes long. Hostiles now hit harder every second.', 5, YELLOW)
        run['clock'] += dt
        if run['queue']:
            run['gap'] -= dt
            if len(self.enemies) < wave_slots(run['wave']) and run['gap'] <= 0:
                self.arrive(self.arena_rng.uniform(0, 360))
                run['gap'] = ARRIVAL_GAP
        elif not self.enemies:
            self.clear_wave()

    def clear_wave(self):
        run = self.arena
        run['cleared'] = run['wave']
        run['bonus'] = round(WAVE_POINTS * run['wave'] * (1 + (FAST_SHARE if run['clock'] <= FAST_WAVE else 0)))
        run['points'] += run['bonus']
        run['calm'] = CALM
        self.projectiles, self.mines, self.target = [], [], None
        self.play_sound('reward')

    def arena_kill(self, enemy):
        """A hostile of the wave, or one that it summoned, is gone."""
        run, player = self.arena, self.player
        have = run['upgrades'].get
        if any(e is enemy for e in run['ships']):            # Summoned ships pay nothing, or a wave could be milked.
            run['points'] += enemy.score
            run['kills'] += 1
        if player.hull > 0:
            player.hull = max(player.hull, min(self.repair_limit(), player.hull + player.stats['hull_max'] * .04 * have('nanites', 0)))
            player.shield = min(player.stats['shield_max'], player.shield + player.stats['shield_max'] * .1 * have('siphon', 0))
        if have('blast'):
            self.fx.explosion(enemy.pos, BLAST_RANGE * .4, (255, 150, 70))
            for other in self.enemies:
                if other.alive and other.pos.distance_to(enemy.pos) <= BLAST_RANGE:
                    other.take_damage(enemy.hull_max * BLAST_SHARE * have('blast'))

    def arena_spared(self):
        """The emergency core: the ship that would be lost survives, once."""
        if not self.arena or not self.arena['upgrades'].pop('spare', 0):
            return False
        player = self.player
        player.hull, player.shield = max(1.0, self.repair_limit() * SPARE_HULL), player.stats['shield_max']
        player.dead_timer, player.recovery_timer = 0.0, SPARE_SHIELD
        self.projectiles = [p for p in self.projectiles if p.owner == 'player']
        self.fx.arrival(player.pos)
        self.play_sound('reward')
        self.notify('The emergency core catches your ship. It is used up.', 5, YELLOW)
        return True

    # ------------------------------------------------------------------
    # Upgrades
    # ------------------------------------------------------------------
    def arena_effects(self):
        """The multipliers of all upgrades taken in this run."""
        effects = {}
        for key, n in self.arena['upgrades'].items() if self.arena else ():
            effects.update(UPGRADES[key].effects(n) if UPGRADES[key].effects else {})
        return effects

    def offer_upgrades(self):
        run, player = self.arena, self.player
        limit = self.repair_limit()
        player.hull = max(player.hull, min(limit, player.hull + player.stats['hull_max'] * WAVE_REPAIR))
        ready = [key for key, up in UPGRADES.items() if run['upgrades'].get(key, 0) < up.most or (key == 'repair' and player.hull < limit * .7)]
        run['offer'] = self.arena_rng.sample(ready, min(CHOICES, len(ready)))
        run['plan'] = plan_wave(run['wave'] + 1, self.fought, self.arena_rng)
        player.vel = Vec2()
        self.open_menu('arena')

    def take_upgrade(self, index):
        run = self.arena
        if not run or self.state != 'arena' or not 0 <= index < max(1, len(run['offer'])):
            return False
        if not run['offer']:                                     # Everything is at its limit: only on to the next wave.
            self.next_wave()
            return True
        key, player, before = run['offer'][index], self.player, self.player.stats['hull_max']
        if key == 'repair':
            player.hull = max(player.hull, self.repair_limit())
        else:
            run['upgrades'][key] = run['upgrades'].get(key, 0) + 1
            self.link_effects()
            player.hull = max(player.hull, min(self.repair_limit(), player.hull + player.stats['hull_max'] - before))
        self.play_sound('cycle')
        self.next_wave()
        return True

    # ------------------------------------------------------------------
    # The end
    # ------------------------------------------------------------------
    def finish_arena(self, run, result):
        """Called by finish_simulation once the campaign is back."""
        entry = {'points': run['points'], 'waves': run['cleared'], 'kills': run['kills'], 'seconds': round(result['seconds'], 1),
                 'ship': result['ship_id'], 'borrowed': run['borrowed'], 'difficulty': self.campaign['difficulty'],
                 'upgrades': run['upgrades'], 'when': datetime.now(timezone.utc).isoformat()}
        self.arena_last = {'run': entry, 'result': result, 'place': 0}
        self.sim_tab = 'arena'
        if not entry['waves']:
            return
        self.arena_runs = sort_runs([entry, *self.arena_runs])
        self.arena_last['place'] = next((i + 1 for i, r in enumerate(self.arena_runs) if r is entry), 0)
        try:
            write_save(self.data_dir / RUNS_FILE, {'version': 1, 'runs': self.arena_runs})
        except OSError as exc:
            print(f'The arena run could not be saved: {exc}')

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def arena_status(self):
        """The line at the top of the screen in flight."""
        run = self.arena
        left = len(self.enemies) + len(run['queue'])
        return f'Arena / wave {run["wave"]} / {left} hostile{"s" if left != 1 else ""} left / {run["points"]:,} points'

    def menu_arena(self):
        """Between two waves: one of three upgrades."""
        run, player = self.arena, self.player
        if not run:
            self.page_panel('Survival arena', 'No run is going on.')
            self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
            return
        fast = f' ({clock(run["clock"])}, half as much again for speed)' if run['clock'] <= FAST_WAVE else f' ({clock(run["clock"])})'
        self.page_panel(f'Wave {run["wave"]} cleared', f'+{run["bonus"]:,} points{fast}. Choose one upgrade; it lasts for this run.')
        points = f'{run["points"]:,} points'
        self.text(points, 1198 - self.font.size(points)[0], 52, 400, YELLOW)
        for i, key in enumerate(run['offer']):
            self.upgrade_card(i, key, pygame.Rect(76 + i * 380, 138, 362, 196))
        if not run['offer']:
            self.button((76, 138, 362, 60), 'Next wave [1]', lambda: self.take_upgrade(0), accent=True)
            self.text('You have every upgrade there is.', 76, 212, 1122, WHITE, self.small)
        self.text(self.wave_words(run['wave'] + 1, run['plan']) + '.', 76, 350, 1122, YELLOW if run['plan']['leader'] else WHITE, self.small)
        self.text(f'Hull {player.hull:.0f} of {player.stats["hull_max"]:.0f}. Shield and energy are full again.', 76, 378, 1122, DIM, self.small)
        self.text('Your upgrades', 76, 416, 600, CYAN, self.small)
        if not run['upgrades']:
            self.text('None yet.', 76, 444, 600, DIM, self.small)
        for i, (key, n) in enumerate(run['upgrades'].items()):
            x, y = 76 + i % 3 * 380, 444 + i // 3 * 30
            self.text(f'{UPGRADES[key].name}: {UPGRADES[key].total(n)}', x, y, 366, WHITE, self.small)
        self.button((76, 604, 205, 44), 'Pause [Esc]', self.back)
        self.button((858, 604, 340, 44), 'End the run here', self.end_simulation, 'Your points count.')

    def back_from_arena(self):
        """An upgrade has to be chosen, so Esc only pauses."""
        if self.arena:
            self.open_pause()
        else:
            self.open_menu('station' if self.docked else 'flight')

    def upgrade_card(self, index, key, rect):
        up, have = UPGRADES[key], self.arena['upgrades'].get(key, 0)
        lit = rect.collidepoint(self.mouse_position()) or self.ui_focus == len(self.ui_buttons)
        self.button(rect, '', lambda: self.take_upgrade(index), accent=lit)
        self.ui_buttons[-1]['label'] = f'{up.name} [{index + 1}]'
        ui_style.icon(self.screen, up.icon, (rect.x + 18, rect.y + 18), 28, WHITE if lit else CYAN)
        number = pygame.Rect(rect.right - 40, rect.y + 16, 24, max(24, self.small.get_linesize()))
        draw.rect(self.screen, EDGE, number, 1, border_radius=4)
        self.text(str(index + 1), number.centerx - self.small.size(str(index + 1))[0] // 2, number.centery - self.small.get_linesize() // 2, 24, DIM, self.small)
        self.text(up.name, rect.x + 58, rect.y + 32 - self.font.get_linesize() // 2, rect.w - 106)
        self.text(up.text, rect.x + 18, rect.y + 64, rect.w - 34, WHITE, self.small, 3)
        if up.most:
            state = f'Now {up.total(have)}, then {up.total(have + 1)}.' if have else f'{up.most} at most.' if up.most > 1 else 'Can be taken again once used.'
            self.text(state, rect.x + 18, rect.bottom - 16 - self.small.get_linesize(), rect.w - 34, DIM, self.small)

    def draw_arena_tab(self):
        """In the simulator screen: the rules, the ship, the last run and the best ones."""
        self.text('How long can you last?', 76, 124, 482, CYAN, self.small)
        y = 152 + self.text(f'Every wave is harder than the last, and every {LEADER_EVERY}th has a leader. After each you choose one of three upgrades, '
                            f'your shield is restored and {round(WAVE_REPAIR * 100)}% of your hull is repaired. You fly alone.', 76, 152, 482, WHITE, self.small, 6)
        self.text(f'Points: each hostile pays its usual score, a wave {WAVE_POINTS} times its number, and half as much again within {FAST_WAVE} seconds.',
                  76, y + 8, 482, DIM, self.small, 4)
        ship, errors = self.sim_ship()
        rows = [('Your ship' if self.sim_choice('ship') < 0 else 'Borrowed', 'ship', self.catalog['ships'][ship.ship_id]['name']), *((label.replace('Weapon', 'Slot'), field, value) for label, field, value in self.sim_ship_rows(ship)[1:])]
        for i, (label, field, value) in enumerate(rows):
            self.sim_choice_row((76, 372 + i * 40, 482, 36), label, field, value, 100, 48)
        self.text('Best runs', 582, 124, 400, CYAN, self.small)
        if not self.arena_runs:
            self.text('No runs yet. A run counts once you have cleared a wave.', 582, 152, 616, DIM, self.small)
        for i, run in enumerate(self.arena_runs[:RUNS_SHOWN]):
            self.arena_run_row(i, run, pygame.Rect(582, 150 + i * 56, 616, 52))
        self.text(errors[0] if errors else self.last_run_words(), 76, 540, 1122, YELLOW, self.small, 2)
        self.button((858, 604, 340, 44), 'Enter the arena', self.start_arena, enabled=not errors, accent=True)

    def arena_run_row(self, index, run, rect):
        from campaign_mode import DIFFICULTIES
        new = bool(self.arena_last) and run is self.arena_last['run']
        draw.rect(self.screen, CARD, rect, border_radius=8)
        if new:
            draw.rect(self.screen, YELLOW, rect, 1, border_radius=8)
        line = self.small.get_linesize()
        self.text(f'{index + 1}.', rect.x + 12, rect.y + 26 - line // 2, 40, DIM, self.small)
        self.text(f'{run["points"]:,}', rect.x + 48, rect.y + 26 - line, 106, YELLOW if new else WHITE, self.small)
        self.text(datetime.fromisoformat(run['when']).astimezone().strftime('%d %b'), rect.x + 48, rect.y + 26, 106, DIM, self.small)
        ship = self.catalog['ships'][run['ship']]['name'] + (' (borrowed)' if run['borrowed'] else '')
        self.text(f'{run["waves"]} wave{"s" if run["waves"] != 1 else ""} in {clock(run["seconds"])}, {run["kills"]} destroyed', rect.x + 158, rect.y + 26 - line, rect.w - 164, WHITE, self.small)
        self.text(f'{ship} | {DIFFICULTIES[run["difficulty"]]["name"]}', rect.x + 158, rect.y + 26, rect.w - 164, DIM, self.small)

    def last_run_words(self):
        if not self.arena_last:
            return ''
        run, result, place = self.arena_last['run'], self.arena_last['result'], self.arena_last['place']
        if not run['waves']:
            return f'Last run: no wave cleared, {run["points"]:,} points. It is not in the table.'
        worst = f' Hurt most by: {result["worst"]}.' if result['worst'] else ''
        return (f'Last run: {run["waves"]} wave{"s" if run["waves"] != 1 else ""}, {run["points"]:,} points, '
                + ('your best so far.' if place == 1 else f'number {place} in the table.') + worst)

    def arena_pause_actions(self):
        return [('Resume', self.back, True), ('End the run (your points count)', self.end_simulation, True), ('Settings', self.open_settings, True),
                ('Flight help', self.toggle_help, True), ('Quit game', self.request_quit, True)]

    def draw_arena_banner(self):
        """Between the last shot of a wave and the upgrades."""
        if self.arena['calm'] is not None:
            self.text(f'WAVE {self.arena["wave"]} CLEARED', 440, 250, 460, GREEN, self.big)

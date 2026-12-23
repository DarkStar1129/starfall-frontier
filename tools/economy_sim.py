"""Headless economy simulation: credits per hour by difficulty and activity.

Plays scripted runs against the real game code (markets, contract board, combat,
extraction, jumps, repairs) with a simple autopilot bot, then reports how many
credits each activity earns per hour of play on each difficulty, and looks for
exploits such as trade loops that print money.

Usage (from the repository root):

    python tools/economy_sim.py                 # every activity, every difficulty
    python tools/economy_sim.py --minutes 30    # longer runs, steadier numbers
    python tools/economy_sim.py --activity trade --difficulty standard
    python tools/economy_sim.py --json report.json

Every run uses its own temporary data directory, so saves and settings on this
machine are never read or written.

Flight, combat and extraction are simulated frame by frame through Game.update.
Menu work cannot be simulated, so each menu step adds a fixed time cost (see
OVERHEAD below); change those numbers to model a faster or slower player.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import sys
import tempfile
import time
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame  # noqa: E402

from campaign_mode import DIFFICULTIES, DIFFICULTY_ORDER  # noqa: E402
from game_data import HEIGHT, WIDTH, Vec2, WORLD_H, WORLD_W  # noqa: E402
from industry import SELL_PRICES  # noqa: E402
from market import BUY_MARKUP, stock_limit  # noqa: E402
from navigation import intercept_aim  # noqa: E402
from route_planner import jump_cost  # noqa: E402

DT = 1 / 30
# Seconds of real play added for menu work the bot does instantly.
OVERHEAD = {
    'jump': 10.0,     # open the map, pick a system, confirm, travel effect
    'dock': 4.0,      # dock and later undock
    'trade': 3.0,     # one buy or sell confirmation
    'mission': 3.0,   # accept, claim or hand in a contract
    'repair': 2.0,
    'site': 2.0,      # interact with a site
}
ENGAGE_RANGE = 900    # the bot fights anything that comes this close
STANDOFF = 330        # preferred combat distance
LOOT_RANGE = 700      # loot this close is collected after a fight
REPAIR_BELOW = 0.6
# Combat movement: (sideways share, share of top speed).
STYLES = {'strafe': (.8, .9), 'casual': (.15, .35)}    # repair when hull falls under this fraction at a station


class Pressed:
    """Stand-in for pygame.key.get_pressed(): only Fire is ever held."""
    def __init__(self, bot):
        self.bot = bot

    def __getitem__(self, key):
        return key == pygame.K_SPACE and self.bot.firing


class Bot:
    """Drives a headless Game: flies, fights, extracts, trades and runs contracts."""

    def __init__(self, difficulty, seed=1, style='strafe'):
        random.seed(seed)
        self.style = style
        self.tmp = tempfile.mkdtemp(prefix='starfall-econ-')
        os.environ['STARFALL_SAVE_DIR'] = self.tmp
        from main import Game
        self.g = g = Game(data_dir=self.tmp, start_menu=False, audio_enabled=False)
        g.campaign['difficulty'] = difficulty
        g.settings['aim_assist'] = False
        g.settings['autosave_minutes'] = 10**6
        g.autosave = lambda *a, **k: None          # no disk writes during the run
        g.notify = lambda *a, **k: None
        g.play_sound = lambda *a, **k: None
        record = g.record_stat

        def counted(key, amount=1, check=True):
            if key in ('kills', 'bosses', 'ships_lost', 'missions'):
                self.events[key] += amount
            return record(key, amount, check)
        g.record_stat = counted
        self.desired = None
        self.firing = False
        self.aim = Vec2()
        g.maneuver_velocity = lambda dt, keys: self.desired
        g.mouse_position = self.aim_screen
        pygame.key.get_pressed = lambda: Pressed(self)
        pygame.mouse.get_pressed = lambda *a, **k: (False, False, False)
        g.state = 'flight'
        self.clock = 0.0
        self.ledger = Counter()          # credits by source (+) and sink (-)
        self.events = Counter()          # kills, deaths, jumps, contracts ...
        self.start_credits = g.player.credits
        self.dock()

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------
    # Low-level control
    # ------------------------------------------------------------------
    def aim_screen(self):
        p = self.g.player.pos
        camera = Vec2(min(max(p.x - WIDTH / 2, 0), WORLD_W - WIDTH), min(max(p.y - HEIGHT / 2, 0), WORLD_H - HEIGHT))
        return self.aim - camera

    def wait(self, seconds, kind):
        self.clock += seconds
        self.events['menu_seconds'] += seconds

    def step(self):
        g = self.g
        before = g.player.credits
        alive = g.player.hull > 0
        health = g.player.hull + g.player.shield
        g.state = 'flight'
        g.show_map = False
        g.update(DT)
        self.clock += DT
        if g.player.credits > before:
            self.ledger['loot credits'] += g.player.credits - before
        elif g.player.credits < before:
            self.ledger['recovery fees'] -= before - g.player.credits
        if alive:
            self.events['damage_taken'] += max(0, health - g.player.hull - g.player.shield)
        if alive and g.player.hull <= 0:
            self.events['deaths'] += 1

    def hostiles(self, radius=None):
        p = self.g.player.pos
        return [e for e in self.g.enemies if e.alive and (radius is None or e.pos.distance_to(p) <= radius)]

    def fight_tick(self, enemy):
        p = self.g.player
        wid = p.current_weapon()
        reach = p.weapon_range(wid)
        speed = p.projectile_speed(wid)
        solution = intercept_aim(p.pos, p.vel, enemy.pos, enemy.vel, speed, reach / speed)
        self.aim = Vec2(solution[0]) if solution else Vec2(enemy.pos)
        offset = p.pos - enemy.pos
        dist = offset.length() or 1
        radial = offset / dist
        tangent = Vec2(-radial.y, radial.x)
        pull = max(-1, min(1, (STANDOFF - dist) / 200))
        # 'strafe' circles the target at speed (a skilled player); 'casual' drifts slowly at range.
        sideways, throttle = STYLES[self.style]
        direction = tangent * sideways + radial * pull
        self.desired = direction.normalize() * p.stats['speed'] * throttle if direction.length_squared() > 1e-6 else Vec2()
        self.firing = dist <= reach * .95 and not getattr(enemy, 'cloaked', False)

    def fly_to(self, target, arrive=60, fight=True, timeout=240):
        """Fly towards a point, fighting anything that engages. False if it timed out or the ship died."""
        g = self.g
        start = self.clock
        g.docked = False
        while self.clock - start < timeout:
            if g.player.hull <= 0:
                self.recover()
                return False
            near = self.hostiles(ENGAGE_RANGE) if fight else []
            if near:
                self.fight_tick(min(near, key=lambda e: e.pos.distance_to(g.player.pos)))
                self.step()
                continue
            self.firing = False
            offset = Vec2(target) - g.player.pos
            dist = offset.length()
            if dist <= arrive:
                self.desired = Vec2()
                for _ in range(10):
                    self.step()
                return True
            speed = g.player.stats['speed'] * .965 * min(1, max(.2, dist / 400))
            self.desired = offset.normalize() * speed
            self.aim = Vec2(target)
            self.step()
        self.desired = None
        return False

    def recover(self):
        """Let the destruction sequence play out; the game respawns the ship."""
        self.firing = False
        self.desired = None
        while self.g.player.hull <= 0 or self.g.player.dead_timer > 0:
            self.step()

    def clear_system(self, timeout=600, only=None):
        """Hunt every hostile in the system (or only kinds in `only`), then collect loot."""
        g = self.g
        start = self.clock
        while self.clock - start < timeout:
            if g.player.hull <= 0:
                self.recover()
                return False
            targets = [e for e in self.hostiles() if only is None or e.kind in only] or self.hostiles(ENGAGE_RANGE)
            if not targets:
                break
            enemy = min(targets, key=lambda e: e.pos.distance_to(g.player.pos))
            if enemy.pos.distance_to(g.player.pos) > ENGAGE_RANGE:
                self.fly_to(enemy.pos, arrive=ENGAGE_RANGE * .8, timeout=60)
                continue
            self.fight_tick(enemy)
            self.step()
        self.firing = False
        self.collect_loot()
        return True

    def collect_loot(self):
        g = self.g
        for _ in range(40):
            free = g.player.stats['cargo_max'] - g.player.cargo_used
            items = [l for l in g.loot if l.pos.distance_to(g.player.pos) <= LOOT_RANGE and (l.cargo_cost() == 0 or l.cargo_cost() <= free)]
            if not items:
                return
            item = min(items, key=lambda l: l.pos.distance_to(g.player.pos))
            if not self.fly_to(item.pos, arrive=20, timeout=20):
                return

    # ------------------------------------------------------------------
    # Station work
    # ------------------------------------------------------------------
    def system_index(self, system_id):
        return next(i for i, s in enumerate(self.g.systems) if s.system_id == system_id)

    def here(self):
        return self.g.systems[self.g.current_system]

    def dock(self):
        g = self.g
        if not self.here().has_station:
            return False
        if g.player.pos.distance_to(g.station_pos) > 200:
            self.fly_to(g.station_pos, arrive=120)
        g.docked = True
        g.player.vel = Vec2()
        g.refresh_contract_board()
        g.wingmen_docked()
        self.wait(OVERHEAD['dock'], 'dock')
        return True

    def jump(self, system_id):
        g = self.g
        if self.here().system_id == system_id:
            return True
        target = g.systems[self.system_index(system_id)]
        target.discovered = True
        cost = jump_cost(self.here(), target)
        if g.player.credits < cost:
            return False
        g.jump_to_system(self.system_index(system_id))
        self.ledger['fuel'] -= cost
        self.events['jumps'] += 1
        self.wait(OVERHEAD['jump'], 'jump')
        return self.here().system_id == system_id

    def repair(self, always=False):
        g = self.g
        if g.player.hull >= g.player.stats['hull_max'] * (1 if always else REPAIR_BELOW):
            return
        cost = g.station_repair_cost()
        if cost and g.player.credits >= cost:
            g.repair_at_station()
            self.ledger['repairs'] -= cost
            self.wait(OVERHEAD['repair'], 'repair')

    def sell_all(self, keys=None):
        g = self.g
        for key in keys or SELL_PRICES:
            count = g.sellable_material(key)
            if count > 0:
                before = g.player.credits
                if g.sell_cargo(key, count):
                    self.ledger['sold ' + key] += g.player.credits - before
                    self.wait(OVERHEAD['trade'], 'trade')

    def cargo_value(self):
        """What the hold would fetch at the best known station (for end-of-run accounting)."""
        g = self.g
        return sum(g.sellable_material(k) * max(g.station_sell_price(k, s.system_id) for s in g.systems if s.has_station)
                   for k in SELL_PRICES)

    def result(self):
        g = self.g
        hours = self.clock / 3600
        net = g.player.credits - self.start_credits
        return {
            'hours': round(hours, 3),
            'net_credits': net,
            'credits_per_hour': round(net / hours) if hours else 0,
            'cargo_left_value': self.cargo_value(),
            'ledger': dict(self.ledger),
            'events': {k: round(v, 1) if isinstance(v, float) else v for k, v in self.events.items()},
        }


# ----------------------------------------------------------------------
# Activities
# ----------------------------------------------------------------------
def stations(g):
    return [s for s in g.systems if s.has_station]


def reveal_all(g):
    for s in g.systems:
        s.discovered = True


def run_mining(bot, seconds, kind='mining'):
    """Mine (or salvage) every known deposit in the home system, sell, then move on to the next station system."""
    g = bot.g
    reveal_all(g)
    order = [s.system_id for s in sorted(stations(g), key=lambda s: jump_cost(g.systems[0], s))]
    stop = bot.clock + seconds
    skipped = set()
    for sid in order:
        if bot.clock >= stop:
            break
        bot.jump(sid)
        bot.dock()
        bot.sell_all()
        g.scan()
        while bot.clock < stop:
            sites = [p for p in g.pois if p.resource_kind == kind and not p.resolved and p.resource_id not in skipped]
            if not sites:
                g.scan()
                bot.fly_to(g.player.pos + Vec2(random.uniform(-900, 900), random.uniform(-900, 900)), timeout=15)
                g.scan()
                sites = [p for p in g.pois if p.resource_kind == kind and not p.resolved and p.discovered and p.resource_id not in skipped]
                if not sites:
                    break
            site = min(sites, key=lambda p: p.pos.distance_to(g.player.pos))
            site.discovered = True
            if not bot.fly_to(site.pos, arrive=150):
                skipped.add(site.resource_id)
                continue
            g.player.vel = Vec2()
            bot.desired = Vec2()
            if not g.toggle_extraction(site):
                skipped.add(site.resource_id)     # gated or out of reach for this bot
                bot.events['sites_skipped'] += 1
                continue
            bot.events[kind + '_cycles'] += 1
            while g.extraction_target is not None and bot.clock < stop:
                near = bot.hostiles(ENGAGE_RANGE * .7)
                if near:
                    g.stop_extraction()
                    bot.clear_system(timeout=120)
                    break
                bot.firing = False
                bot.step()
            if g.player.cargo_used >= g.player.stats['cargo_max'] - 1:
                bot.dock()
                bot.sell_all()
                bot.repair()
        bot.dock()
        bot.sell_all()
        bot.repair()
    return bot.result()


def fit_tool(bot, tool):
    """Buy and fit an extraction tool in the first utility slot (cost counted)."""
    g = bot.g
    price = g.catalog['modules']['utility'][tool]['price']
    g.player.modules['utility'] = tool
    g.player.credits -= price
    bot.ledger['equipment'] -= price
    g.player.recalculate_stats()


def run_trade(bot, seconds, capital=3000):
    """Greedy hauler: at each station buy the goods with the best known margin, haul, sell, repeat."""
    g = bot.g
    reveal_all(g)
    g.player.credits += capital
    bot.start_credits += capital
    stop = bot.clock + seconds
    idle = 0
    while bot.clock < stop:
        bot.dock()
        bot.sell_all()
        here = bot.here()
        plans = []
        for dest in stations(g):
            if dest is here:
                continue
            fuel = jump_cost(here, dest) + 0
            profit, buys, space, cash = 0, [], math.floor(g.player.stats['cargo_max'] - g.player.cargo_used), g.player.credits - 300
            for key in sorted(SELL_PRICES, key=lambda k: g.station_sell_price(k, dest.system_id) - (g.station_buy_price(k) or 10**6), reverse=True):
                buy = g.station_buy_price(key)
                if buy is None:
                    continue
                margin = g.station_sell_price(key, dest.system_id) - buy
                if margin <= 0:
                    continue
                n = max(0, min(g.market_stock(key), space, cash // buy))
                if n:
                    buys.append((key, n))
                    profit += n * margin
                    space -= n
                    cash -= n * buy
            plans.append((profit - fuel, dest, buys))
        plans.sort(key=lambda p: p[0], reverse=True)
        best = plans[0]
        if best[0] <= 0:
            # Nothing worth hauling from here: reposition to the station with the best outgoing trade.
            idle += 1
            if idle > 30:
                break
            others = [s for s in stations(g) if s is not here]
            bot.jump(random.choice(others).system_id)
            continue
        idle = 0
        for key, n in best[2]:
            before = g.player.credits
            if g.buy_goods(key, n):
                bot.ledger['purchases'] -= before - g.player.credits
                bot.wait(OVERHEAD['trade'], 'trade')
        bot.events['trade_runs'] += 1
        bot.jump(best[1].system_id)
    bot.dock()
    bot.sell_all()
    return bot.result()


def with_boarding(run):
    """The same activity, but board the last ship of each fight."""
    def play(bot, seconds):
        g, fight = bot.g, bot.fight_tick

        def board():
            hulk = g.hulks[0]
            while hulk in g.hulks:
                near = g.hulk_in_reach()
                if near and not near.job:
                    g.start_job(near, g.open_jobs(near)[0])
                    bot.wait(OVERHEAD['trade'], 'boarding')
                offset = hulk.pos - g.player.pos
                leave = not g.open_jobs(hulk) or hulk.fuse < 2.5
                if leave and offset.length() > 240:
                    break
                foes = bot.hostiles(ENGAGE_RANGE)
                bot.firing = False
                if foes:
                    fight(min(foes, key=lambda e: e.pos.distance_to(g.player.pos)))
                speed = g.player.stats['speed'] * .96
                bot.desired = (-offset.normalize() * speed if offset.length() > 1 else Vec2(speed, 0)) if leave else \
                    offset.normalize() * min(speed, offset.length()) if offset.length() > 70 else Vec2()
                bot.step()
            bot.events['boarded'] = g.statistics['boarded']

        def tick(enemy):
            weak = g.ship_to_disable()
            if weak and len(bot.hostiles(1000)) == 1 and g.disable_ship(weak):      # The last one: nobody shoots at you.
                board()
                bot.fight_tick = fight
                bot.collect_loot()
                bot.fight_tick = tick
            else:
                fight(enemy)
        bot.fight_tick = tick
        docked = bot.dock

        def dock():
            result, before = docked(), g.player.credits
            g.hand_over_captives()
            bot.ledger['captives'] += g.player.credits - before
            return result
        bot.dock = dock
        return run(bot, seconds)
    return play


def run_ashfall(bot, seconds):
    """Contracts, starting from Lantern Rest in the Ashfall."""
    g = bot.g
    g.ashfall['stage'] = 2
    g.open_ashfall_region()
    g.finish_ashfall_step()
    reveal_all(g)
    bot.jump('sys_12')
    return run_contracts(bot, seconds)


def run_smuggling(bot, seconds, capital=3000, hidden_hold=True):
    """Haul contraband from maker to buyer, answering inspections by paying the fine or, with a fast ship, by outrunning them."""
    from smuggling import PURSUIT_SPEED
    from smuggling_data import GOODS
    g = bot.g
    reveal_all(g)
    g.player.credits += capital
    bot.start_credits += capital
    if hidden_hold:
        g.player.modules['utility'] = 'smuggler_hold'
        g.player.owned_modules.add('smuggler_hold')
    stop = bot.clock + seconds
    while bot.clock < stop:
        while (ship := g.inspector()) is not None:
            away = g.player.pos - ship.pos
            if min(*g.player.pos, WORLD_W - g.player.pos.x, WORLD_H - g.player.pos.y) < 500:      # Turn along the edge, not into it.
                away = away.normalize() + (Vec2(WORLD_W, WORLD_H) / 2 - g.player.pos).normalize() * 1.3
            run = g.player.stats['speed'] > PURSUIT_SPEED and sum(g.exposed_contraband().values()) > 0
            bot.desired = away.normalize() * g.player.stats['speed'] if run and away.length_squared() else Vec2()
            bot.step()
            if g.smuggling['inspection'] and g.smuggling['inspection']['found']:
                before = g.player.credits
                g.surrender_contraband()
                bot.ledger['fines'] -= before - g.player.credits
                bot.events['seizures'] += 1
        g.state = 'flight'
        bot.dock()
        for good in GOODS:
            before = g.player.credits
            if g.sell_contraband(good):
                bot.ledger['contraband'] += g.player.credits - before
                bot.wait(OVERHEAD['trade'], 'trade')
        here = bot.here()
        cash = g.player.credits - 300
        plans = []
        for dest in stations(g):
            if dest is here:
                continue
            gain, buys, left = -jump_cost(here, dest), {}, cash
            for good, data in GOODS.items():
                aboard = g.player.inventory.get(good, 0)
                room = max(0, g.black_shelf('demand', good, dest.system_id) - aboard)
                n = max(0, min(g.black_shelf('stock', good), room, left // data['price'], g.contraband_buy_limit(good)))
                left -= n * data['price']
                gain += min(aboard + n, g.black_shelf('demand', good, dest.system_id)) * g.black_price(good, dest.system_id) - n * data['price']
                if n:
                    buys[good] = n
            plans.append((gain, dest, buys))
        _, dest, buys = max(plans, key=lambda p: p[0])
        for good, n in buys.items():
            before = g.player.credits
            if g.buy_contraband(good, n):
                bot.ledger['purchases'] -= before - g.player.credits
                bot.wait(OVERHEAD['trade'], 'trade')
        bot.events['trade_runs'] += 1
        bot.jump(dest.system_id)
    return bot.result()


def run_bounty(bot, seconds, max_difficulty=2):
    """Patrol hunting: tour the station systems up to max_difficulty, clearing each, selling loot and repairing there."""
    g = bot.g
    reveal_all(g)
    tour = [s for s in stations(g) if s.difficulty <= max_difficulty]
    stop = bot.clock + seconds
    i = 0
    while bot.clock < stop:
        last = bot.clock
        system = tour[i % len(tour)]
        i += 1
        if not bot.jump(system.system_id):
            bot.events['stranded'] += 1
            break
        bot.events['hostiles_met'] += len(bot.hostiles())
        bot.clear_system(timeout=min(900, stop - bot.clock))
        bot.dock()
        bot.sell_all()
        bot.repair(always=True)
        if bot.clock == last:
            break
    return bot.result()


def contract_target_system(g, mission):
    return next(i for i, s in enumerate(g.systems) if s.system_id == mission.system_id)


def run_contracts(bot, seconds, allow_buy_at_destination=True):
    """Take every board contract the bot can do, from whichever station it is at, and run them."""
    g = bot.g
    reveal_all(g)
    stop = bot.clock + seconds
    from contract_board import is_offer
    abandoned = set()
    while bot.clock < stop:
        bot.dock()
        bot.sell_all()
        bot.repair()
        # Claim finished work and hand in deliveries here.
        for _ in range(8):
            board = g.board_missions()
            done = [i for i, m in enumerate(board) if m.active and not m.claimed and
                    (m.completed or (m.mission_type == 'delivery' and m.system_id == bot.here().system_id
                                     and g.affordable_resources({m.target: m.required})[0]))]
            if not done:
                break
            m = board[done[0]]
            before = g.player.credits
            g.accept_or_claim_mission(done[0])
            if m.claimed:
                bot.ledger['contract rewards'] += g.player.credits - before
                bot.events['contracts_' + m.mission_type] += 1
                bot.wait(OVERHEAD['mission'], 'mission')
            else:
                break
        # Accept new offers.
        for _ in range(6):
            board = g.board_missions()
            offers = [i for i, m in enumerate(board) if is_offer(m) and not m.active and m.mission_id not in abandoned]
            if not offers or g.open_offer_count() >= 4:
                break
            g.accept_or_claim_mission(offers[0])
            bot.wait(OVERHEAD['mission'], 'mission')
            if not board[offers[0]].active:
                abandoned.add(board[offers[0]].mission_id)
        active = [m for m in g.missions if m.active and not m.completed and not m.claimed and is_offer(m)]
        if not active:
            # Nothing to do here: hop to the next station to see a fresh board.
            nxt = min((s for s in stations(g) if s is not bot.here()), key=lambda s: jump_cost(bot.here(), s))
            bot.jump(random.choice([nxt] + stations(g)).system_id)
            continue
        m = active[0]
        terms = g.contract_board['terms'].get(m.mission_id, {})
        if m.mission_type == 'delivery':
            if not deliver(bot, m, allow_buy_at_destination):
                abandon(bot, m, abandoned)
            continue
        if m.mission_type == 'escort' or terms.get('kind') == 'escort':
            if not escort(bot, m):
                abandon(bot, m, abandoned)
            continue
        origin = bot.here().system_id
        bot.jump(m.system_id)
        if m.mission_type == 'kill':
            bot.clear_system(timeout=600, only={m.target})
        elif m.mission_type == 'site':
            run_site(bot, m)
        if not m.completed:
            abandon(bot, m, abandoned)
        bot.jump(origin if not bot.here().has_station else bot.here().system_id)
    bot.dock()
    bot.sell_all()
    return bot.result()


def abandon(bot, m, abandoned):
    g = bot.g
    abandoned.add(m.mission_id)
    terms = g.contract_board['terms'].get(m.mission_id, {})
    bot.events['abandoned_' + terms.get('kind', m.mission_type)] += 1
    m.active = False
    g.retire_offer(m)


def deliver(bot, m, allow_buy_at_destination):
    g = bot.g
    need = m.required - g.player.inventory.get(m.target, 0)
    if need > 0 and g.station_buy_price(m.target) is not None and g.market_stock(m.target) >= need:
        before = g.player.credits
        if g.buy_goods(m.target, need):
            bot.ledger['contract goods'] -= before - g.player.credits
            bot.wait(OVERHEAD['trade'], 'trade')
            need = 0
    bot.jump(m.system_id)
    bot.dock()
    need = m.required - g.player.inventory.get(m.target, 0)
    if need > 0 and allow_buy_at_destination and g.station_buy_price(m.target) is not None and g.market_stock(m.target) >= need:
        before = g.player.credits
        if g.buy_goods(m.target, need):
            bot.ledger['contract goods'] -= before - g.player.credits
            bot.events['bought_at_destination'] += 1
            bot.wait(OVERHEAD['trade'], 'trade')
    index = next((i for i, x in enumerate(g.board_missions()) if x is m), None)
    if index is None:
        return False
    before = g.player.credits
    g.accept_or_claim_mission(index)
    if m.claimed:
        bot.ledger['contract rewards'] += g.player.credits - before
        bot.events['contracts_delivery'] += 1
        bot.wait(OVERHEAD['mission'], 'mission')
        return True
    return False


def run_site(bot, m):
    g = bot.g
    for _ in range(3):
        sites = [p for p in g.pois if p.type == m.target and not p.resolved]
        if not sites:
            g.scan()
            return
        site = min(sites, key=lambda p: p.pos.distance_to(g.player.pos))
        site.discovered = True
        if not bot.fly_to(site.pos, arrive=site.radius + 40, timeout=180):
            continue
        g.activate_poi(site)
        bot.wait(OVERHEAD['site'], 'site')
        bot.clear_system(timeout=300)
        if m.completed:
            return


def escort(bot, m):
    g = bot.g
    terms = g.contract_board['terms'][m.mission_id]
    bot.jump(m.system_id)
    start = bot.clock
    while bot.clock - start < 600 and not m.completed and m.active:
        if g.player.hull <= 0:
            bot.recover()
        near = bot.hostiles(ENGAGE_RANGE)
        if near:
            bot.fight_tick(min(near, key=lambda e: e.pos.distance_to(g.player.pos)))
            bot.step()
            continue
        bot.firing = False
        pos = Vec2(terms['pos'])
        offset = pos - g.player.pos
        if offset.length() > 120:
            bot.desired = offset.normalize() * g.player.stats['speed'] * .9
        else:
            bot.desired = Vec2(terms['end']) - pos
            if bot.desired.length_squared():
                bot.desired.scale_to_length(min(g.player.stats['speed'] * .5, 120))
        bot.step()
    bot.collect_loot()
    return m.completed


def run_mining_with_tool(bot, seconds, tool, kind):
    fit_tool(bot, tool)
    return run_mining(bot, seconds, kind)


# name: (runner, combat style, what it models)
def with_wing(runner, *roles):
    """Run `runner` flying with rookie wingmen hired at the start. 2000 cr of working money (not counted as
    earnings) pays their fees, which do count against earnings, and covers the first wages."""
    def run(bot, seconds):
        from wingmen import hire_fee, new_pilot
        bot.g.player.credits += 2000
        bot.start_credits += 2000
        for i, role in enumerate(roles):
            pilot = new_pilot(f'Sim Pilot{i}', role, 0)
            bot.g.player.credits -= hire_fee(pilot)
            bot.g.wingmen['pilots'].append(pilot)
        return runner(bot, seconds)
    return run


ACTIVITIES = {
    'contracts': (run_contracts, 'strafe', 'board contracts at every station, skilled pilot'),
    'contracts-casual': (run_contracts, 'casual', 'board contracts, pilot who rarely dodges'),
    'bounty': (lambda bot, s: run_bounty(bot, s, 5), 'strafe', 'clear patrols in every station system'),
    'bounty-casual': (lambda bot, s: run_bounty(bot, s, 5), 'casual', 'same, pilot who rarely dodges'),
    'bounty-starter': (lambda bot, s: run_bounty(bot, s, 2), 'casual', 'patrols in difficulty 1-2 systems only'),
    'bounty-wing': (with_wing(lambda bot, s: run_bounty(bot, s, 5), 'gunner', 'gunner'), 'casual',
                    'bounty-casual with two rookie gunners hired'),
    'contracts-wing': (with_wing(run_contracts, 'gunner', 'support'), 'casual',
                       'contracts-casual with a rookie gunner and support hired'),
    'mining': (lambda bot, s: run_mining_with_tool(bot, s, 'mining_laser', 'mining'), 'casual', 'Mining Laser, sell ore'),
    'salvage': (lambda bot, s: run_mining_with_tool(bot, s, 'salvage_cutter', 'salvage'), 'casual', 'Salvage Cutter, sell salvage'),
    'trade': (run_trade, 'casual', 'greedy hauler with 3000 cr of stock money'),
    'boarding': (with_boarding(lambda bot, s: run_bounty(bot, s, 5)), 'strafe', 'bounty, boarding the last ship of each fight'),
    'ashfall': (run_ashfall, 'strafe', 'contracts in the Ashfall'),
    'smuggling': (run_smuggling, 'casual', "contraband hauler with 3000 cr of stock money and a Smuggler's Hold"),
    'smuggling-open': (lambda bot, s: run_smuggling(bot, s, hidden_hold=False), 'casual', 'same without the hidden hold'),
}


# ----------------------------------------------------------------------
# Static exploit checks (no flying needed)
# ----------------------------------------------------------------------
def price_table(g):
    rows = []
    for s in stations(g):
        for key in SELL_PRICES:
            sell = g.station_sell_price(key, s.system_id)
            stocked = stock_limit(key, sell)
            rows.append({'station': s.name, 'good': key, 'pays': sell,
                         'sells_at': round(sell * BUY_MARKUP) if stocked else None, 'stock': stocked})
    return rows


def arbitrage_check(g):
    """Every buy-here, sell-there pair with its margin after fuel for one full shelf."""
    found = []
    for a in stations(g):
        for b in stations(g):
            if a is b:
                continue
            fuel = jump_cost(a, b)
            for key in SELL_PRICES:
                sell_a = g.station_sell_price(key, a.system_id)
                shelf = stock_limit(key, sell_a)
                if not shelf:
                    continue
                margin = g.station_sell_price(key, b.system_id) - round(sell_a * BUY_MARKUP)
                if margin > 0:
                    found.append({'buy_at': a.name, 'sell_at': b.name, 'good': key, 'margin': margin,
                                  'shelf': shelf, 'fuel': fuel, 'net_per_full_shelf': margin * shelf - fuel})
    found.sort(key=lambda r: r['net_per_full_shelf'], reverse=True)
    return found


def same_station_loop(g):
    """Buying and selling at one station must always lose money, at every reputation tier."""
    from reputation import TIERS
    losses = []
    g.docked = True
    for s in stations(g):
        g.current_system = g.systems.index(s)
        g.player.pos = Vec2(g.station_pos)
        faction = g.station_faction(s.system_id)
        for score, _, _ in TIERS:
            g.reputation['standings'][faction] = score
            for key in SELL_PRICES:
                buy = g.station_buy_price(key)
                if buy is not None and buy <= g.station_sell_price(key):
                    losses.append({'station': s.name, 'good': key, 'tier': score, 'buy': buy})
    g.current_system = 0
    return losses


def delivery_check(g):
    """Delivery contracts that could be filled by buying the goods at the destination itself.

    Delivery offers only ask for goods the destination does not sell, so this list should be empty.
    """
    rows = []
    for b in stations(g):
        for key in g.wanted_goods(b):
            price_b = g.station_sell_price(key, b.system_id)
            if stock_limit(key, price_b):
                rows.append({'deliver_to': b.name, 'good': key, 'sold_there_at': round(price_b * BUY_MARKUP)})
    return rows


def deposit_supply(g):
    """Ore and salvage the whole sector holds. Deposits never refill, so this caps extraction income."""
    totals = Counter()
    for index, system in enumerate(g.systems):
        g.current_system = index
        g.system_states.pop(system.system_id, None)
        g.generate_system_contents(system)
        for poi in g.pois:
            if poi.resource_id:
                totals.update({f'{poi.resource_kind}:{k}': n for k, n in poi.resource_stock.items()})
            elif poi.type == 'Asteroid Field':
                totals['mining:ore'] += 32 + poi.threat * 8
            elif poi.type in ('Abandoned Wreck', 'Derelict Station'):
                totals.update({'salvage:scrap': 14 + poi.threat * 2, 'salvage:engine_parts': 4})
    value = {kind: sum(n * SELL_PRICES[key.split(':')[1]] for key, n in totals.items() if key.startswith(kind))
             for kind in ('mining', 'salvage')}
    return {'units': dict(totals), 'base_value': value}


def loot_per_kill(g, samples=3000):
    """Average credits a kill is worth by system difficulty: credit drops, sold loot and its salvage wreck."""
    from ships import Enemy
    rows = []
    kinds = {'raider': 'raider_scout', 'drone': 'mining_drone', 'cult': 'cult_interceptor', 'sentinel': 'sentinel_probe'}
    state = random.getstate()
    random.seed(7)
    for difficulty in sorted({s.difficulty for s in g.systems}):
        row = {'difficulty': difficulty}
        for table, kind in kinds.items():
            g.loot = []
            for _ in range(samples):
                g.spawn_loot_bundle(Vec2(), table, difficulty)
            value = sum(item.amount if item.kind == 'credits' else item.amount * SELL_PRICES.get(item.kind, 0) for item in g.loot)
            g.loot = []
            system = next(s for s in g.systems if s.difficulty == difficulty)
            g.current_system = g.systems.index(system)
            g.pois = []
            g.spawn_salvage_wreck(Enemy(kind, Vec2(), 1))
            wreck = sum(n * SELL_PRICES[k] for k, n in g.pois[-1].resource_stock.items())
            row[table] = round(value / samples) + wreck
        rows.append(row)
    random.setstate(state)
    g.current_system = 0
    return rows


def static_report():
    bot = Bot('standard')
    try:
        g = bot.g
        report = {'prices': price_table(g), 'arbitrage': arbitrage_check(g),
                  'same_station_profit': same_station_loop(g), 'delivery_at_destination': delivery_check(g)[:10]}
        report['loot_per_kill'] = loot_per_kill(g)
        report['deposits'] = deposit_supply(g)
        return report
    finally:
        bot.close()


# ----------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------
def run_all(activities, difficulties, minutes, seeds):
    results = {}
    for activity in activities:
        for difficulty in difficulties:
            runs = []
            for seed in range(1, seeds + 1):
                runner, style, _ = ACTIVITIES[activity]
                bot = Bot(difficulty, seed, style)
                t0 = time.time()
                try:
                    r = runner(bot, minutes * 60)
                finally:
                    bot.close()
                r['wall_seconds'] = round(time.time() - t0, 1)
                runs.append(r)
                print(f'  {activity:16s} {difficulty:9s} seed {seed}: {r["credits_per_hour"]:>7} cr/h '
                      f'(net {r["net_credits"]}, {r["hours"] * 60:.0f} min, deaths {r["events"].get("deaths", 0)}, '
                      f'{r["wall_seconds"]}s wall)', flush=True)
            results.setdefault(activity, {})[difficulty] = runs
    return results


def summary_table(results):
    lines = [f'{"activity":18s}' + ''.join(f'{d:>10s}' for d in DIFFICULTY_ORDER)]
    for activity, by_diff in results.items():
        cells = []
        for d in DIFFICULTY_ORDER:
            runs = by_diff.get(d)
            cells.append(f'{round(sum(r["credits_per_hour"] for r in runs) / len(runs)):>10d}' if runs else f'{"-":>10s}')
        lines.append(f'{activity:18s}' + ''.join(cells))
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--activity', choices=sorted(ACTIVITIES), action='append')
    parser.add_argument('--difficulty', choices=DIFFICULTY_ORDER, action='append')
    parser.add_argument('--minutes', type=float, default=20, help='simulated play per run (default 20)')
    parser.add_argument('--seeds', type=int, default=1, help='runs per activity and difficulty')
    parser.add_argument('--json', help='write the full report here')
    parser.add_argument('--static-only', action='store_true', help='only the price and exploit checks')
    args = parser.parse_args(argv)
    report = {'static': static_report(), 'difficulties': {k: v['name'] for k, v in DIFFICULTIES.items()}}
    print('Arbitrage pairs with positive margin (one full shelf, after one jump of fuel):')
    for row in report['static']['arbitrage'][:8]:
        print(f'  {row["good"]:13s} {row["buy_at"]:12s} -> {row["sell_at"]:12s} +{row["margin"]}/u x{row["shelf"]} '
              f'- fuel {row["fuel"]} = {row["net_per_full_shelf"]}')
    print(f'Same-station buy/sell profits: {len(report["static"]["same_station_profit"])}')
    print(f'Delivery contracts that can be filled at the destination: {len(report["static"]["delivery_at_destination"])}')
    dep = report['static']['deposits']
    print(f'Finite deposits in the sector: mining worth {dep["base_value"]["mining"]} cr, '
          f'salvage worth {dep["base_value"]["salvage"]} cr at base prices ({dep["units"]})')
    print('Average value of one kill (loot sold at base price + credit drops + its salvage wreck):')
    for row in report['static']['loot_per_kill']:
        print(f'  difficulty {row["difficulty"]}: ' + ', '.join(f'{k} {v}' for k, v in row.items() if k != 'difficulty'))
    if not args.static_only:
        print(f'\nSimulated runs ({args.minutes:g} min each):')
        report['runs'] = run_all(args.activity or list(ACTIVITIES), args.difficulty or DIFFICULTY_ORDER,
                                 args.minutes, args.seeds)
        print('\nCredits per hour (mean):')
        print(summary_table(report['runs']))
    if args.json:
        with open(args.json, 'w') as f:
            json.dump(report, f, indent=1, default=str)
    return 0


if __name__ == '__main__':
    sys.exit(main())

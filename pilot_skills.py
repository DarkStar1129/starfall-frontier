"""Pilot skills: experience, pilot levels and skills that improve every ship you fly.

You earn experience (XP) as you play: destroying hostiles (more for elites and bosses), claiming
contracts, winning battles for stations, recording discoveries, jumping between systems,
mining, salvaging and selling cargo. Each pilot level needs LEVEL_STEP more XP than the last;
every level after the first gives one skill point, up to MAX_LEVEL.

Spend points on SKILLS (MAX_RANK ranks each) from Pilot [P] at a station or Pause > Pilot
skills. Skill bonuses belong to the pilot, so they apply to every hull, show in fitting
previews and carry into New Game+. Retraining at a station refunds every point for
RETRAIN_COST credits a point.

Saved in ``self.pilot`` as ``{'xp', 'skills'}`` (``validate_pilot``); the ship reads the
ranks through ``Player.skills``, which is the same dictionary.
"""
from __future__ import annotations

import pygame

from rendering import draw

LEVEL_STEP = 250
MAX_LEVEL = 25
MAX_RANK = 3
MAX_XP = 10**9
RETRAIN_COST = 150

# skill: (name, effect per rank, {stat: increase per rank})
SKILLS = {
    'gunnery': ('Gunnery', '+4% weapon damage', {'damage_mult': .04}),
    'shields': ('Shield tuning', '+6% shield capacity and recharge', {'shield_max': .06, 'shield_regen': .06}),
    'hull': ('Hull engineering', '+6% hull', {'hull_max': .06}),
    'piloting': ('Piloting', '+4% top speed', {'speed': .04}),
    'capacitor': ('Capacitor management', '+6% energy capacity and recharge', {'energy_max': .06, 'energy_regen': .06}),
    'scanning': ('Scanning', '+10% scan range, 8% shorter scanner cooldown', {'scan_range': .10, 'scan_cooldown_mult': -.08}),
    'prospecting': ('Prospecting', '+10% mining and salvage rate', {'mining_rate_mult': .10, 'salvage_rate_mult': .10}),
    'hauling': ('Hauling', '+8% cargo capacity', {'cargo_max': .08}),
}
# Experience per unit of a campaign statistic (see AchievementsMixin.record_stat).
XP_RATES = {'kills': 12, 'elites': 40, 'rescues': 25, 'bosses': 150, 'missions': 50, 'special_missions': 30, 'jumps': 4,
            'ore_mined': .5, 'salvage_recovered': .5, 'cargo_sold': .4, 'smuggled': 1, 'boarded': 20}
DISCOVERY_XP = 25
BATTLE_XP = 120


def empty_pilot():
    return {'xp': 0, 'skills': {}}


def validate_pilot(raw):
    if not isinstance(raw, dict) or set(raw) != {'xp', 'skills'}:
        raise ValueError('Missing or invalid pilot record.')
    if type(raw['xp']) is not int or not 0 <= raw['xp'] <= MAX_XP or not isinstance(raw['skills'], dict):
        raise ValueError('Invalid pilot experience.')
    if not all(k in SKILLS and type(v) is int and 1 <= v <= MAX_RANK for k, v in raw['skills'].items()):
        raise ValueError('Invalid pilot skills.')
    if sum(raw['skills'].values()) > level_for(raw['xp']) - 1:
        raise ValueError('More skill ranks than pilot levels.')
    return {'xp': raw['xp'], 'skills': dict(raw['skills'])}


def xp_for_level(level):
    """Total XP needed to reach a level (level 1 needs none)."""
    return LEVEL_STEP * (level - 1) * level // 2


def level_for(xp):
    level = 1
    while level < MAX_LEVEL and xp >= xp_for_level(level + 1):
        level += 1
    return level


def apply_skills(stats, skills):
    """Raise ship statistics by the pilot's skill ranks (used by fitting.calculate_stats)."""
    for key, rank in skills.items():
        for stat, step in SKILLS[key][2].items():
            stats[stat] = stats[stat] * (1 + step * rank)
    return stats


class PilotSkillsMixin:
    def link_pilot(self):
        """Point the ship at the pilot's ranks; call whenever either is replaced."""
        self.player.skills = self.pilot['skills']
        self.player.recalculate_stats()

    def pilot_level(self):
        return level_for(self.pilot['xp'])

    def skill_points(self):
        return self.pilot_level() - 1 - sum(self.pilot['skills'].values())

    def gain_xp(self, amount):
        """Add experience, announcing new levels. Fractions carry over between calls."""
        from game_data import YELLOW
        if not self.session_active or amount <= 0:
            return 0
        self.xp_carry = getattr(self, 'xp_carry', 0.0) + amount
        whole = int(self.xp_carry)
        if not whole:
            return 0
        self.xp_carry -= whole
        before = self.pilot_level()
        self.pilot['xp'] = min(MAX_XP, self.pilot['xp'] + whole)
        after = self.pilot_level()
        if after > before:
            self.write_log('milestone', f'Pilot level {after} reached.')
            self.play_sound('reward')
            points = self.skill_points()
            self.notify(f'Pilot level {after}! {points} skill point{"s" if points != 1 else ""} to spend: '
                        'Pilot [P] at a station or Pause > Pilot skills.', 6, YELLOW)
        return whole

    def stat_xp(self, key, amount):
        rate = XP_RATES.get(key)
        if rate:
            self.gain_xp(rate * amount)

    def train_skill(self, key):
        from game_data import GREEN
        rank = self.pilot['skills'].get(key, 0)
        if key not in SKILLS or rank >= MAX_RANK or self.skill_points() <= 0:
            return False
        self.pilot['skills'][key] = rank + 1
        self.link_pilot()
        self.play_sound('ui')
        self.notify(f'{SKILLS[key][0]} rank {rank + 1}: {SKILLS[key][1]} a rank.', 3.5, GREEN)
        return True

    def retrain_cost(self):
        return RETRAIN_COST * sum(self.pilot['skills'].values())

    def request_retrain(self):
        from game_data import RED
        cost = self.retrain_cost()
        if not cost or not self.at_fitting_station():
            return
        if self.player.credits < cost:
            self.notify(f'Retraining costs {cost} credits.', 3, RED)
            return
        self.ask('Retrain your pilot?', f'Every skill rank is refunded as a point to spend again, for {cost} credits.',
                 self.retrain_skills)

    def retrain_skills(self):
        cost = self.retrain_cost()
        if not cost or self.player.credits < cost or not self.at_fitting_station():
            return False
        self.player.credits -= cost
        self.pilot['skills'].clear()
        self.link_pilot()
        self.open_menu('pilot')
        return True

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_pilot(self):
        self.pilot_return = self.state if self.state in ('station', 'pause') else 'station'
        self.open_menu('pilot')

    def menu_pilot(self):
        from game_data import GREEN, YELLOW
        from interface import CARD, CYAN, DIM, EDGE, WHITE
        level, points = self.pilot_level(), self.skill_points()
        xp = self.pilot['xp']
        if level < MAX_LEVEL:
            low, high = xp_for_level(level), xp_for_level(level + 1)
            progress = f'{xp - low:,} / {high - low:,} XP to level {level + 1}'
        else:
            low, high = 0, 1
            progress = 'Highest level'
        self.page_panel('Pilot skills', f'Level {level} | {xp:,} XP | {progress} | '
                                        f'{points} skill point{"s" if points != 1 else ""} to spend')
        draw.rect(self.screen, CARD, (76, 126, 1122, 10), border_radius=5)
        fill = 1 if level >= MAX_LEVEL else (xp - low) / (high - low)
        if fill > 0:
            draw.rect(self.screen, CYAN, (76, 126, max(10, int(1122 * fill)), 10), border_radius=5)
        for i, (key, (name, effect, _)) in enumerate(SKILLS.items()):
            rank = self.pilot['skills'].get(key, 0)
            rect = pygame.Rect(76 + (i % 2) * 572, 150 + (i // 2) * 106, 550, 96)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            self.text(name, rect.x + 16, rect.y + 10, 300, GREEN if rank == MAX_RANK else WHITE)
            for pip in range(MAX_RANK):
                # Filled squares for ranks trained, outlines for the rest: never colour alone.
                box = pygame.Rect(rect.x + 324 + pip * 26, rect.y + 16, 18, 18)
                if pip < rank:
                    draw.rect(self.screen, YELLOW, box, border_radius=3)
                else:
                    draw.rect(self.screen, EDGE, box, 2, border_radius=3)
            self.text(f'{rank} / {MAX_RANK}', rect.x + 408, rect.y + 14, 60, YELLOW if rank else DIM, self.small)
            self.text(f'{effect} a rank', rect.x + 16, rect.y + 44, 360, DIM, self.small, 2)
            self.button((rect.right - 160, rect.y + 44, 144, 40), 'Trained' if rank >= MAX_RANK else 'Train',
                        lambda k=key: self.train_skill(k), f'Spend a skill point on {name}.',
                        enabled=rank < MAX_RANK and points > 0)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        cost = self.retrain_cost()
        self.button((870, 604, 328, 44), f'Retrain / {cost} credits' if cost else 'Retrain', self.request_retrain,
                    'Refund every rank, at a station.', enabled=bool(cost) and self.at_fitting_station())
        self.text('Skills apply to every hull and carry into New Game+.', 306, 616, 550, DIM, self.small)

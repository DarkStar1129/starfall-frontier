"""Campaign statistics and profile-wide achievements.

Statistics belong to a campaign and are saved with it ("statistics"). They are
plain counters bumped at the moment something happens; a few more figures
(systems discovered, journal records, owned hulls) are read from the campaign
when shown.

Achievements belong to the player profile, not a campaign: they are kept in
achievements.json beside settings.json, survive new games, and unlock from any
campaign, including when an older save is loaded that already meets one.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pygame

from interface import CARD, CYAN, DIM, EDGE, GREEN, WHITE, YELLOW
from platform_support import write_save

STAT_KEYS = ('kills', 'bosses', 'ships_lost', 'missions', 'special_missions', 'hard_missions',
             'credits_earned', 'cargo_sold', 'goods_bought', 'ore_mined', 'salvage_recovered',
             'scans', 'jumps', 'distance', 'elites', 'rescues', 'robberies', 'smuggled', 'boarded')
STAT_LIMIT = 10**11
ACHIEVEMENTS_FILE = 'achievements.json'
PAGE_SIZE = 10


def empty_statistics():
    return {key: 0 for key in STAT_KEYS}


def validate_statistics(raw):
    if not isinstance(raw, dict) or set(raw) != set(STAT_KEYS):
        raise ValueError('Missing or invalid campaign statistics.')
    if not all(type(v) is int and 0 <= v <= STAT_LIMIT for v in raw.values()):
        raise ValueError('Invalid campaign statistic.')
    return dict(raw)


def _stat(key):
    return lambda g: g.statistics[key]


# id: (name, description, progress(game) -> int, goal)
ACHIEVEMENTS = {
    'first_blood': ('First blood', 'Destroy a hostile ship.', _stat('kills'), 1),
    'ace': ('Ace', 'Destroy 100 hostile ships in one campaign.', _stat('kills'), 100),
    'boss_hunter': ('Boss hunter', 'Defeat a boss.', _stat('bosses'), 1),
    'elite_hunter': ('Elite hunter', 'Destroy 10 elite hostiles.', _stat('elites'), 10),
    'trophy_case': ('Trophy case', 'Earn the trophies of four different warlords.',
                    lambda g: sum(1 for n in g.trophies.values() if n), 4),
    'rematch': ('Round two', 'Win a rematch against a warlord.', lambda g: max(g.rematches['wins'].values()), 1),
    'nemesis': ('Nemesis', 'Win a rank 5 rematch.', lambda g: max(g.rematches['wins'].values()), 5),
    'listener': ('Good listener', 'Find 5 mystery signals in one campaign.', lambda g: len(g.mystery['seen']), 5),
    'chauffeur': ('Five stars', 'Bring 10 satisfied passengers to their stations.', lambda g: g.passengers['served'], 10),
    'shipping_line': ('Shipping line', 'Have three freighters under way at once.',
                      lambda g: sum(e['state'] == 'sailing' for e in g.freighters['fleet'].values()), 3),
    'guardian': ('Guardian', 'Save 10 ships from ambushes.', _stat('rescues'), 10),
    'pirate': ('Pirate', 'Demand the cargo of 5 ships.', _stat('robberies'), 5),
    'smuggler': ('Smuggler', 'Sell 100 units of contraband.', _stat('smuggled'), 100),
    'boarder': ('Boarding party', 'Board 10 disabled ships.', _stat('boarded'), 10),
    'contractor': ('Contractor', 'Claim 10 contracts.', _stat('missions'), 10),
    'special_ops': ('Special operations', 'Claim 5 escort, rush or strike contracts.', _stat('special_missions'), 5),
    'hard_bargain': ('Hard bargain', 'Claim 10 contracts on Hard difficulty.', _stat('hard_missions'), 10),
    'wanderer': ('Wanderer', 'Make 25 jumps between systems.', _stat('jumps'), 25),
    'cartographer': ('Cartographer', 'Discover all twelve systems of the old frontier.',
                     lambda g: sum(1 for s in g.systems[:12] if s.discovered), 12),
    'archivist': ('Archivist', 'Record 20 discoveries in your journal.',
                  lambda g: len(g.exploration.get('journal', [])), 20),
    'prospector': ('Prospector', 'Mine 300 units of ore.', _stat('ore_mined'), 300),
    'scrapper': ('Scrapper', 'Recover 300 units of salvage.', _stat('salvage_recovered'), 300),
    'trader': ('Trader', 'Earn 25,000 credits from contracts, sales and loot.', _stat('credits_earned'), 25000),
    'merchant': ('Merchant', 'Buy 200 units of goods at stations.', _stat('goods_bought'), 200),
    'shipwright': ('Shipwright', 'Own four hulls at once.', lambda g: len(g.player.owned_ships), 4),
    'silent_forge': ('Silent Forge', 'Complete Operation Silent Forge.', lambda g: int(g.expedition.get('stage', 0) >= 8), 1),
    'long_echo': ('Long echo', 'Bring the crew of the Tern home.', lambda g: int(g.operation.get('stage', 0) >= 7), 1),
    'three_banners': ('Three banners', 'Finish the story of every faction.',
                      lambda g: sum(r['stage'] == 6 for r in g.faction_stories['stories'].values()), 3),
    'lamplighter': ('Lamplighter', 'Finish the story of the Ashfall.', lambda g: int(g.ashfall['stage'] == 6), 1),
    'last_watch': ('The last watch', 'Decide what becomes of the gate.', lambda g: int(g.finale['stage'] == 5), 1),
    'everyone': ('Everyone came', 'Hold the gate with every ally at your side.', lambda g: len(g.finale['allies']) if g.finale['stage'] >= 4 else 0, 7),
    'new_horizons': ('New horizons', 'Begin a New Game+ after defeating the Warden of Axiom.',
                     lambda g: g.campaign.get('cycle', 0), 1),
    'challenger': ('Challenger', 'Finish a challenge run.', lambda g: int(g.challenge['state'] == 'done'), 1),
    'purist': ('Purist', 'Finish a challenge run with three or more rules.',
               lambda g: len(g.challenge['rules']) if g.challenge['state'] == 'done' else 0, 3),
    'iron_will': ('Iron will', 'Play an ironman campaign for an hour.',
                  lambda g: int(g.play_seconds // 60) if g.campaign.get('ironman') else 0, 60),
}


def achievement_goal(game, key):
    goal = ACHIEVEMENTS[key][3]
    return len(game.systems) if goal is None else goal


def load_achievements(path):
    """Unlocked achievement ids with their UTC unlock dates; unknown or malformed entries are dropped."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        print(f'Achievements could not be read ({exc}); starting a fresh list.')
        return {}
    unlocked = data.get('unlocked') if isinstance(data, dict) else None
    if not isinstance(unlocked, dict):
        return {}
    result = {}
    for key, when in unlocked.items():
        if key in ACHIEVEMENTS and isinstance(when, str):
            try:
                datetime.fromisoformat(when)
            except ValueError:
                continue
            result[key] = when
    return result


class AchievementsMixin:
    def setup_achievements(self):
        self.statistics = empty_statistics()
        self.achievements = load_achievements(self.achievements_path())
        self.stats_tab = 'campaign'
        self.achievement_page = 0
        self.stats_return = 'pause'

    def achievements_path(self):
        return self.data_dir / ACHIEVEMENTS_FILE

    # ------------------------------------------------------------------
    # Counting
    # ------------------------------------------------------------------
    def record_stat(self, key, amount=1, check=True):
        if amount <= 0 or not self.session_active:
            return
        before = self.statistics[key]
        self.statistics[key] = min(STAT_LIMIT, before + int(amount))
        self.log_milestone(key, before, self.statistics[key])
        self.stat_xp(key, amount)
        if check:
            self.check_achievements()

    def achievement_progress(self, key):
        goal = achievement_goal(self, key)
        return min(goal, ACHIEVEMENTS[key][2](self)), goal

    def check_achievements(self):
        """Unlock every achievement the current campaign meets. Returns the new ids."""
        if not self.session_active:
            return []
        new = [key for key in ACHIEVEMENTS if key not in self.achievements
               and self.achievement_progress(key)[0] >= self.achievement_progress(key)[1]]
        if not new:
            return []
        now = datetime.now(timezone.utc).isoformat()
        for key in new:
            self.achievements[key] = now
            self.write_log('milestone', f'Achievement: {ACHIEVEMENTS[key][0]}. {ACHIEVEMENTS[key][1]}')
        try:
            write_save(self.achievements_path(), {'version': 1, 'unlocked': self.achievements})
        except OSError as exc:
            print(f'Achievements could not be saved: {exc}')
        if len(new) == 1:
            name, text = ACHIEVEMENTS[new[0]][:2]
            self.notify(f'Achievement unlocked: {name}. {text}', 5, YELLOW)
        else:
            self.notify(f'{len(new)} achievements unlocked: ' + ', '.join(ACHIEVEMENTS[k][0] for k in new) + '.', 6, YELLOW)
        self.play_sound('cycle')
        return new

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_statistics(self, tab=None):
        if self.state != 'statistics':
            self.stats_return = self.state
        self.stats_tab = tab or ('campaign' if self.session_active else 'achievements')
        self.achievement_page = 0
        self.open_menu('statistics')

    def campaign_rows(self):
        s = self.statistics
        minutes = int(self.play_seconds // 60)
        return [
            ('Time played', f'{minutes // 60} h {minutes % 60:02d} min'),
            ('Score', f'{self.player.score:,}'),
            ('Hostiles destroyed', f"{s['kills']:,}"), ('Elites destroyed', f"{s['elites']:,}"),
            ('Bosses defeated', f"{s['bosses']:,}"),
            ('Ships lost', f"{s['ships_lost']:,}"),
            ('Ships saved / robbed', f"{s['rescues']:,} / {s['robberies']:,}"),
            ('Ships boarded', f"{s['boarded']:,}"),
            ('Contracts claimed', f"{s['missions']:,}"),
            ('Escorts, rushes, strikes', f"{s['special_missions']:,}"),
            ('Credits earned', f"{s['credits_earned']:,}"),
            ('Cargo sold', f"{s['cargo_sold']:,} units"), ('Goods bought', f"{s['goods_bought']:,} units"),
            ('Contraband sold', f"{s['smuggled']:,} units"),
            ('Ore mined', f"{s['ore_mined']:,} units"), ('Salvage recovered', f"{s['salvage_recovered']:,} units"),
            ('Scanner pulses', f"{s['scans']:,}"), ('Jumps', f"{s['jumps']:,}"),
            ('Distance flown', f"{s['distance'] / 1000:,.1f} km"),
            ('Systems discovered', f'{sum(1 for x in self.systems if x.discovered)} / {len(self.systems)}'),
            ('Journal records', f"{len(self.exploration.get('journal', []))}"),
            ('Boss trophies', f'{sum(1 for n in self.trophies.values() if n)} / {len(self.trophies)}'),
            ('Hulls owned', f'{len(self.player.owned_ships)}'),
        ]

    def menu_statistics(self):
        from campaign_mode import campaign_label
        unlocked = len(self.achievements)
        subtitle = (f'This campaign: {campaign_label(self.campaign)}. ' if self.session_active else '') + \
            f'Achievements are kept across all campaigns: {unlocked} / {len(ACHIEVEMENTS)} unlocked.'
        self.page_panel('Statistics and achievements', subtitle)
        tabs = {'campaign': 'Campaign statistics', 'combat': 'Weapons and ships', 'fights': 'Combat log',
                'achievements': 'Achievements'}
        for i, (tab, label) in enumerate(tabs.items()):
            self.button((76 + i * 285, 128, 267, 40), label, lambda t=tab: self.set_stats_tab(t),
                        enabled=self.session_active or tab == 'achievements', accent=self.stats_tab == tab)
        if self.stats_tab == 'combat' and self.session_active:
            self.draw_combat_tables()
        elif self.stats_tab == 'fights' and self.session_active:
            self.draw_fights()
        elif self.stats_tab == 'campaign' and self.session_active:
            rows = self.campaign_rows()
            half = (len(rows) + 1) // 2
            step = min(41, 418 // half)
            for i, (label, value) in enumerate(rows):
                column, row = divmod(i, half)
                x, y = 76 + column * 570, 182 + row * step
                pygame.draw.rect(self.screen, CARD, (x, y, 550, step - 5), border_radius=6)
                self.text(label, x + 12, y + (step - 27) // 2, 300, DIM, self.small)
                self.text(value, x + 322, y + (step - 27) // 2, 220, WHITE, self.small)
        else:
            keys = list(ACHIEVEMENTS)
            pages = (len(keys) - 1) // PAGE_SIZE
            self.achievement_page = max(0, min(pages, self.achievement_page))
            for i, key in enumerate(keys[self.achievement_page * PAGE_SIZE:(self.achievement_page + 1) * PAGE_SIZE]):
                self.draw_achievement_card(key, 76 + (i % 2) * 570, 184 + (i // 2) * 82)
            self.button((770, 604, 195, 44), 'Previous', lambda: self.change_page(-1), enabled=self.achievement_page > 0)
            self.button((982, 604, 215, 44), 'Next page', lambda: self.change_page(1), enabled=self.achievement_page < pages)
        self.button((76, 604, 210, 44), 'Back', self.back)

    def set_stats_tab(self, tab):
        self.stats_tab = tab
        self.achievement_page = self.fight_page = 0

    def draw_achievement_card(self, key, x, y):
        name, text = ACHIEVEMENTS[key][:2]
        done = key in self.achievements
        rect = pygame.Rect(x, y, 550, 74)
        pygame.draw.rect(self.screen, CARD, rect, border_radius=8)
        pygame.draw.rect(self.screen, YELLOW if done else EDGE, rect, 2 if done else 1, border_radius=8)
        # A star (unlocked) or an empty ring (locked): the state never depends on color alone.
        centre = (x + 30, y + 37)
        if done:
            points = []
            for n in range(10):
                angle = -90 + n * 36
                radius = 15 if n % 2 == 0 else 6
                points.append((centre[0] + radius * pygame.math.Vector2(1, 0).rotate(angle).x,
                               centre[1] + radius * pygame.math.Vector2(1, 0).rotate(angle).y))
            pygame.draw.polygon(self.screen, YELLOW, points)
        else:
            pygame.draw.circle(self.screen, DIM, centre, 13, 2)
        self.text(name, x + 58, y + 8, 300, WHITE if done else DIM, self.font)
        self.text(text, x + 58, y + 40, 480, DIM, self.small)
        if done:
            when = datetime.fromisoformat(self.achievements[key]).astimezone().strftime('%d %b %Y')
            self.text(when, x + 400, y + 10, 140, GREEN, self.small)
        elif self.session_active:
            value, goal = self.achievement_progress(key)
            self.text(f'{value:,} / {goal:,}', x + 360, y + 10, 180, CYAN, self.small)
            bar = pygame.Rect(x + 360, y + 32, 176, 5)
            pygame.draw.rect(self.screen, (40, 56, 78), bar)
            pygame.draw.rect(self.screen, CYAN, (bar.x, bar.y, round(bar.w * value / goal), bar.h))
        else:
            self.text('Locked', x + 360, y + 10, 180, DIM, self.small)

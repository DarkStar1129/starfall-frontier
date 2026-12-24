"""Challenge runs: optional rules for a new campaign, with a goal and a results page.

Choose any of the RULES when starting a new game. The goal is the same for every run: earn a trophy
from each of the four warlords. Reaching it records the run in the player's profile
(challenges.json beside settings.json) and lifts the rules, so the campaign can go on. Giving up, or
running out of time under Against the clock, lifts them too, without a record.

The campaign saves its own part as ``self.challenge`` (``validate_challenge``): the rules, whether the
run is on, and the results once it is done. Difficulty is locked while a run is on. New Game+ starts
without a challenge.
"""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from boss_gear import FRONTIER_WARLORDS
from platform_support import write_save
from rendering import draw

RULES = {
    'lone': ('Lone pilot', 'You cannot hire wingmen.'),
    'faithful': ('Old faithful', 'You fly the Rustwing Scout and cannot change hull.'),
    'patchwork': ('Patchwork', 'All repairs stop at 60% hull, nanobots included. A recovered ship also returns at 60%.'),
    'factory': ('Factory guns', 'You cannot upgrade weapons or fit specialties.'),
    'clock': ('Against the clock', 'You have 3 hours of flight time. Time in menus and docked does not count.'),
}
STARTER = 'rustwing'
PATCH_SHARE = 0.6
TIME_LIMIT = 3 * 3600.0
TIME_WARNINGS = (3600, 1800, 600, 300)
STATES = ('none', 'running', 'done', 'failed')
RESULT_NUMBERS = {'seconds': float, 'dealt': float, 'taken': float, 'score': int, 'kills': int, 'ships_lost': int,
                  'shots': int, 'hits': int}
RUNS_FILE = 'challenges.json'
MAX_RUNS = 100
RUNS_SHOWN = 7
RESULTS_DELAY = 4.0              # Seconds between the last trophy and the results page.
LIMIT = 10**11


def empty_challenge():
    return {'rules': [], 'state': 'none', 'result': None}


def new_challenge(rules):
    rules = [key for key in RULES if key in set(rules)]
    return {'rules': rules, 'state': 'running' if rules else 'none', 'result': None}


def _valid_rules(rules):
    return isinstance(rules, list) and all(isinstance(r, str) for r in rules) and rules == [k for k in RULES if k in rules]


def _valid_numbers(row, keys):
    return all(type(row[k]) in ((int,) if kind is int else (int, float)) and math.isfinite(row[k]) and 0 <= row[k] <= LIMIT
               for k, kind in keys.items())


def validate_challenge(raw):
    from combat_log import DANGERS
    from game_data import ENEMY_STATS, WEAPONS
    if not isinstance(raw, dict) or set(raw) != {'rules', 'state', 'result'}:
        raise ValueError('Missing or invalid challenge.')
    if raw['state'] not in STATES or not _valid_rules(raw['rules']) or (raw['state'] == 'none') != (not raw['rules']):
        raise ValueError('Invalid challenge rules.')
    result = raw['result']
    if (result is None) != (raw['state'] != 'done'):
        raise ValueError('Invalid challenge result.')
    if result is not None and (not isinstance(result, dict) or set(result) != {*RESULT_NUMBERS, 'weapon', 'worst'}
                               or not _valid_numbers(result, RESULT_NUMBERS)
                               or result['weapon'] not in {'', *WEAPONS} or result['worst'] not in {'', *ENEMY_STATS, *DANGERS}):
        raise ValueError('Invalid challenge result.')
    return raw


def rule_names(rules):
    return ', '.join(RULES[r][0] for r in rules)


def flight_time(seconds):
    seconds = int(seconds)
    return f'{seconds // 3600} h {seconds // 60 % 60:02d} min' if seconds >= 3600 else f'{seconds // 60} min {seconds % 60:02d} s'


def load_runs(path):
    """Finished runs in the profile, best first. Malformed entries are dropped."""
    from campaign_mode import DIFFICULTIES
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        print(f'Challenge runs could not be read ({exc}); starting a fresh list.')
        return []
    runs = []
    keys = {'seconds': float, 'score': int, 'kills': int, 'ships_lost': int}
    for run in data.get('runs', []) if isinstance(data, dict) and isinstance(data.get('runs'), list) else []:
        try:
            datetime.fromisoformat(run['when'])
            if (set(run) == {*keys, 'rules', 'difficulty', 'ironman', 'when', 'session'} and run['rules'] and _valid_rules(run['rules'])
                    and run['difficulty'] in DIFFICULTIES and type(run['ironman']) is bool and isinstance(run['session'], str)
                    and _valid_numbers(run, keys)):
                runs.append(run)
        except (KeyError, TypeError, ValueError):
            continue
    return sort_runs(runs)


def sort_runs(runs):
    """Most rules first, then the fastest."""
    return sorted(runs, key=lambda r: (-len(r['rules']), r['seconds']))[:MAX_RUNS]


class ChallengesMixin:
    def setup_challenges(self):
        self.challenge = empty_challenge()
        self.new_challenge_rules = []
        self.challenge_runs = load_runs(self.data_dir / RUNS_FILE)
        self.challenge_return = 'pause'
        self.runs_return = 'challenge_setup'
        self.results_due = None

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------
    def challenge_on(self):
        return self.challenge['state'] == 'running'

    def rule_on(self, rule):
        return self.challenge_on() and rule in self.challenge['rules']

    def rule_problem(self, rule):
        """Why a rule of this run forbids something, or ''."""
        return f'Challenge rule, {RULES[rule][0]}: {RULES[rule][1]}' if self.rule_on(rule) else ''

    def repair_limit(self):
        """The hull that repairs can restore."""
        return self.player.stats['hull_max'] * (PATCH_SHARE if self.rule_on('patchwork') else 1)

    def challenge_label(self):
        return ' / Challenge' if self.challenge_on() else ''

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------
    def warlords_beaten(self):
        return sum(1 for kind in FRONTIER_WARLORDS if self.trophies[kind])

    def challenge_time_left(self):
        return max(0.0, TIME_LIMIT - self.play_seconds)

    def tick_challenge(self, dt):
        """Every flight frame, after the flight clock has moved on by dt."""
        from interface import YELLOW
        if self.results_due is not None:
            self.results_due -= dt
            if self.results_due <= 0 and self.fight is None:
                self.results_due = None
                self.open_challenge()
        if not self.challenge_on():
            return
        if self.warlords_beaten() == len(FRONTIER_WARLORDS):
            self.finish_challenge()
        elif self.rule_on('clock'):
            left = self.challenge_time_left()
            if left <= 0:
                self.end_challenge('Time is up. The challenge is over and its rules are lifted.')
                return
            mark = next((m for m in TIME_WARNINGS if left <= m < left + dt), None)
            if mark:
                self.notify(f'Challenge: {mark // 60} minutes of flight time left.', 5, YELLOW)

    def run_figures(self):
        """The figures of the results page, as they stand now."""
        stats = self.combat_stats
        total = lambda table, key: sum(row[key] for row in stats[table].values())
        top = lambda table: max(stats[table], key=lambda k: stats[table][k]['damage'], default='')
        return {'seconds': float(self.play_seconds), 'score': int(self.player.score), 'kills': self.statistics['kills'],
                'ships_lost': self.statistics['ships_lost'], 'shots': total('weapons', 'shots'), 'hits': total('weapons', 'hits'),
                'dealt': float(total('hulls', 'damage')), 'taken': float(total('hulls', 'taken')),
                'weapon': top('weapons'), 'worst': top('sources')}

    def finish_challenge(self):
        from interface import GREEN
        self.challenge['result'] = result = self.run_figures()
        self.challenge['state'] = 'done'
        run = {k: result[k] for k in ('seconds', 'score', 'kills', 'ships_lost')}
        run.update(rules=list(self.challenge['rules']), difficulty=self.campaign['difficulty'], ironman=self.campaign['ironman'],
                   when=datetime.now(timezone.utc).isoformat(), session=self.session_id)
        # Finishing again from an older save of the same campaign keeps only the better time.
        same = [r for r in self.challenge_runs if r['session'] == run['session']]
        if not same or run['seconds'] < same[0]['seconds']:
            self.challenge_runs = sort_runs([r for r in self.challenge_runs if r not in same] + [run])
            try:
                write_save(self.data_dir / RUNS_FILE, {'version': 1, 'runs': self.challenge_runs})
            except OSError as exc:
                print(f'The challenge run could not be saved: {exc}')
        self.results_due = RESULTS_DELAY
        self.notify('Challenge complete! All four warlords are beaten. Its rules are lifted.', 6, GREEN)
        self.play_sound('reward')
        self.check_achievements()
        self.write_log('milestone', 'Challenge complete: all four warlords beaten.')
        self.autosave('challenge complete')

    def end_challenge(self, message):
        from interface import YELLOW
        self.challenge['state'] = 'failed'
        self.notify(message, 6, YELLOW)
        self.write_log('milestone', message)
        self.autosave('challenge over')

    def request_give_up_challenge(self):
        self.ask('Give up the challenge?', 'Its rules are lifted at once and this run will not be recorded. The campaign goes on.',
                 lambda: self.end_challenge('Challenge given up. Its rules are lifted.'))

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def open_challenge_setup(self):
        self.open_menu('challenge_setup')

    def toggle_challenge_rule(self, rule):
        self.new_challenge_rules = [k for k in RULES if (k in self.new_challenge_rules) != (k == rule)]

    def menu_challenge_setup(self):
        from interface import DIM, WHITE
        self.page_panel('Challenge rules', 'Goal: earn a trophy from each of the four warlords. Reaching it lifts the rules.')
        for i, (key, (name, text)) in enumerate(RULES.items()):
            y, on = 136 + i * 90, key in self.new_challenge_rules
            self.button((76, y, 360, 74), f'{name}: ' + ('On' if on else 'Off'), lambda k=key: self.toggle_challenge_rule(k), accent=on)
            self.text(text, 460, y + 10, 735, WHITE if on else DIM, self.small, 2)
        self.button((76, 604, 210, 44), 'Back', self.back)
        self.button((760, 604, 438, 44), f'Finished runs ({len(self.challenge_runs)})', self.open_challenge_runs)

    def open_challenge_runs(self):
        self.runs_return = self.state
        self.open_menu('challenge_runs')

    def menu_challenge_runs(self):
        from campaign_mode import DIFFICULTIES
        from interface import CARD, CYAN, DIM, WHITE
        self.page_panel('Finished challenge runs', 'Most rules first, then the fastest. Kept across all campaigns.')
        if not self.challenge_runs:
            self.text('No finished runs yet. Turn on a challenge rule when you start a new game.', 88, 144, 1090, DIM, self.small)
        for i, run in enumerate(self.challenge_runs[:RUNS_SHOWN]):
            y = 132 + i * 66
            draw.rect(self.screen, CARD, (76, y, 1122, 60), border_radius=8)
            count = len(run['rules'])
            self.text(f'{i + 1}. {flight_time(run["seconds"])}', 90, y + 5, 220, CYAN, self.small)
            self.text(datetime.fromisoformat(run['when']).astimezone().strftime('%d %b %Y'), 90, y + 32, 220, DIM, self.small)
            self.text(f'{count} rule{"s" if count != 1 else ""}: {rule_names(run["rules"])}', 320, y + 5, 866, WHITE, self.small)
            self.text(DIFFICULTIES[run['difficulty']]['name'] + (' / Ironman' if run['ironman'] else '')
                      + f' | {run["kills"]:,} destroyed | {run["ships_lost"]} ships lost | score {run["score"]:,}',
                      320, y + 32, 866, DIM, self.small)
        self.button((76, 604, 210, 44), 'Back', self.back)

    def open_challenge(self):
        self.challenge_return = self.state if self.state in ('pause', 'flight') else 'pause'
        self.open_menu('challenge')

    def menu_challenge(self):
        from combat_log import short, source_name
        from game_data import WEAPONS
        from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
        state, result = self.challenge['state'], self.challenge['result']
        title = {'running': 'Challenge run', 'done': 'Challenge complete', 'failed': 'Challenge over'}.get(state, 'Challenge')
        self.page_panel(title, {'running': 'Earn a trophy from each of the four warlords.',
                                'done': 'All four warlords are beaten. The rules are lifted: fly on as you like.'
                                }.get(state, 'The rules are lifted and this run was not recorded.'))
        self.text('Rules', 76, 134, 540, CYAN)
        for i, rule in enumerate(self.challenge['rules']):
            y = 168 + i * 82
            draw.rect(self.screen, CARD, (76, y, 540, 76), border_radius=8)
            self.text(RULES[rule][0], 90, y + 4, 512, WHITE, self.small)
            self.text(RULES[rule][1], 90, y + 27, 512, DIM, self.small, 2)
        self.text('Results' if result else 'So far', 640, 134, 540, CYAN)
        now = result or self.run_figures()
        rows = [('Flight time', flight_time(now['seconds']))]
        if self.rule_on('clock'):
            rows.append(('Time left', flight_time(self.challenge_time_left())))
        rows += [('Warlords beaten', f'{self.warlords_beaten()} / {len(FRONTIER_WARLORDS)}'),
                 ('Difficulty', self.difficulty()['name'] + (' / Ironman' if self.ironman() else '')),
                 ('Hostiles destroyed', short(now['kills'])), ('Ships lost', short(now['ships_lost'])),
                 ('Shots that hit', f"{100 * now['hits'] // now['shots']}%" if now['shots'] else '-'),
                 ('Damage dealt / taken', f"{short(now['dealt'])} / {short(now['taken'])}"),
                 ('Best weapon', WEAPONS[now['weapon']]['name'] if now['weapon'] else '-'),
                 ('Hurt most by', source_name(now['worst']) if now['worst'] else '-'), ('Score', f"{now['score']:,}")]
        for i, (label, value) in enumerate(rows):
            y = 168 + i * 38
            draw.rect(self.screen, CARD, (640, y, 558, 34), border_radius=6)
            self.text(label, 654, y + 6, 240, DIM, self.small)
            self.text(value, 900, y + 6, 288, GREEN if result and i == 0 else YELLOW if label == 'Time left' else WHITE, self.small)
        self.button((76, 604, 210, 44), 'Fly on' if self.challenge_return == 'flight' else 'Back', self.back, accent=True)
        if state == 'running':
            self.button((304, 604, 312, 44), 'Give up challenge', self.request_give_up_challenge, 'Lifts the rules. The campaign goes on.')
        self.button((760, 604, 438, 44), f'Finished runs ({len(self.challenge_runs)})', self.open_challenge_runs)

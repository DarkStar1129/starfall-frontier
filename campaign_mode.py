"""Campaign difficulty and ironman mode, chosen when a new game starts.

Difficulty sets how hard hostiles hit, how much cargo a destroyed ship leaves
in its wreck, and a credit bonus on claimed missions. It can be changed later
from the pause menu, except in an ironman campaign.

Ironman campaigns keep one save, the "Ironman campaign" slot, which the game
writes at every checkpoint and whenever you leave. Manual saves and loads are
off while one is running, and losing your ship ends the campaign: its save is
deleted and a summary is shown.
"""
from __future__ import annotations

import copy
import math

from interface import CYAN, DIM, GREEN, RED, WHITE, YELLOW

IRONMAN_SLOT = 'ironman'
DIFFICULTY_ORDER = ('relaxed', 'standard', 'hard')
# damage: hostile damage multiplier; lead: how far ahead of a moving ship hostiles aim (0-1);
# recovery_fee: multiplier on the credit fee for recovering a lost ship (combat.recovery_fee);
# wreck_share: unreserved cargo left in the wreck; reward_bonus: extra mission credits.
DIFFICULTIES = {
    'relaxed': dict(name='Relaxed', damage=0.6, lead=0.0, recovery_fee=0.5, wreck_share=0.25, reward_bonus=0.0,
                    text='Hostiles hit 40% softer and fire where you are now. Recovering a lost ship costs half; '
                         'a quarter of its cargo stays in the wreck.'),
    'standard': dict(name='Standard', damage=1.0, lead=0.5, recovery_fee=1.0, wreck_share=0.5, reward_bonus=0.0,
                     text='The intended balance. Hostiles partly lead their shots; a lost ship leaves half its '
                          'cargo behind.'),
    'hard': dict(name='Hard', damage=1.4, lead=1.0, recovery_fee=1.5, wreck_share=0.75, reward_bonus=0.25,
                 text='Hostiles hit 40% harder and fully lead their shots. Recovery costs 50% more, a lost ship '
                      'leaves 3/4 of its cargo, and missions pay 25% more.'),
}


MAX_CYCLE = 99  # New Game+ cycles (new_game_plus.py); 0 is the first run.


def default_campaign():
    return {'difficulty': 'standard', 'ironman': False, 'cycle': 0}


def upgrade_campaign(raw):
    """Campaign settings from before New Game+ (save format 21 and older) have no cycle."""
    if isinstance(raw, dict) and set(raw) == {'difficulty', 'ironman'}:
        return dict(raw, cycle=0)
    return raw


def validate_campaign(raw):
    if not isinstance(raw, dict) or set(raw) != {'difficulty', 'ironman', 'cycle'}:
        raise ValueError('Missing or invalid campaign settings.')
    if raw['difficulty'] not in DIFFICULTIES or type(raw['ironman']) is not bool:
        raise ValueError('Invalid campaign difficulty.')
    if type(raw['cycle']) is not int or not 0 <= raw['cycle'] <= MAX_CYCLE:
        raise ValueError('Invalid New Game+ cycle.')
    return copy.deepcopy(raw)


def campaign_label(campaign):
    return (DIFFICULTIES[campaign['difficulty']]['name'] + (' / Ironman' if campaign['ironman'] else '')
            + (f" / NG+{campaign['cycle']}" if campaign.get('cycle') else ''))


class CampaignModeMixin:
    # ------------------------------------------------------------------
    # Effects
    # ------------------------------------------------------------------
    def difficulty(self):
        return DIFFICULTIES[self.campaign['difficulty']]

    def ironman(self):
        return self.campaign['ironman']

    def mission_bonus_credits(self, credits):
        return math.floor(credits * (self.difficulty()['reward_bonus'] + self.ng_pay_bonus()))

    def cycle_difficulty(self):
        if self.ironman():
            self.notify('Ironman campaigns keep the difficulty they started with.', 3.5, YELLOW)
            return
        if self.challenge_on():
            self.notify('Difficulty is locked until the challenge ends.', 3.5, YELLOW)
            return
        order = DIFFICULTY_ORDER
        self.campaign['difficulty'] = order[(order.index(self.campaign['difficulty']) + 1) % len(order)]
        self.notify(f'Difficulty: {self.difficulty()["name"]}. {self.difficulty()["text"]}', 5, CYAN)

    def ironman_blocks(self, action):
        """True (with a notice) when an ironman campaign forbids a manual save or load."""
        if self.session_active and self.ironman():
            self.notify(f'Ironman: {action} is off. The campaign saves itself at every checkpoint.', 4, YELLOW)
            return True
        return False

    def ironman_leave(self, reason):
        """Leaving an ironman session saves it, unless the ship is already being destroyed:
        then the loss stands, so quitting mid-explosion cannot keep the older checkpoint."""
        if getattr(self, 'defeat_active', False):
            self.end_ironman_campaign()
            return False
        self.autosave(reason)
        return True

    # ------------------------------------------------------------------
    # New campaign menu
    # ------------------------------------------------------------------
    def open_new_campaign(self):
        self.new_campaign_choice = default_campaign()
        self.new_campaign_first_flight = True
        self.new_challenge_rules = []
        self.open_menu('new_campaign')

    def start_new_campaign(self):
        choice = validate_campaign(getattr(self, 'new_campaign_choice', default_campaign()))
        self.new_game(choice, first_flight=getattr(self, 'new_campaign_first_flight', True),
                      challenge_rules=self.new_challenge_rules)

    def toggle_new_campaign_first_flight(self):
        self.new_campaign_first_flight = not getattr(self, 'new_campaign_first_flight', True)

    def menu_new_campaign(self):
        choice, rules = self.new_campaign_choice, len(self.new_challenge_rules)
        self.page_panel('New game', 'Choose a difficulty. Ironman and the guided first flight are optional. Esc returns.')
        # Start is registered first so Tab, Enter starts a Standard campaign from the keyboard.
        self.button((760, 604, 438, 44), f'Start: {campaign_label(choice)}' + (' / Challenge' if rules else ''), self.start_new_campaign, accent=True)
        for i, key in enumerate(DIFFICULTY_ORDER):
            data = DIFFICULTIES[key]
            self.button((76, 140 + i * 96, 360, 80), data['name'], lambda k=key: choice.update(difficulty=k),
                        accent=choice['difficulty'] == key)
            self.text(data['text'], 460, 150 + i * 96, 735, WHITE if choice['difficulty'] == key else DIM, self.small, 2)
        y = 140 + 3 * 96 + 10
        self.button((76, y, 360, 80), 'Ironman: ' + ('On' if choice['ironman'] else 'Off'),
                    lambda: choice.update(ironman=not choice['ironman']), accent=choice['ironman'])
        self.text('One save that the game keeps for you. Manual saves and loads are off, and losing your ship ends '
                  'the campaign and deletes its save. Difficulty is locked.', 460, y + 10, 735,
                  RED if choice['ironman'] else DIM, self.small, 3)
        guided = getattr(self, 'new_campaign_first_flight', True)
        y += 92
        self.button((76, y, 360, 64), 'First flight: ' + ('On' if guided else 'Off'),
                    self.toggle_new_campaign_first_flight, accent=guided)
        self.text('Step-by-step goals for your first minutes: fly, scan, recover a log, dock and take a contract.',
                  460, y + 6, 735, WHITE if guided else DIM, self.small, 2)
        self.button((76, 604, 210, 44), 'Back', self.back)
        self.button((304, 604, 438, 44), f'Challenge rules: {rules or "none"}', self.open_challenge_setup,
                    'Optional rules, a goal and a results page.', accent=bool(rules))

    # ------------------------------------------------------------------
    # Ironman end
    # ------------------------------------------------------------------
    def end_ironman_campaign(self):
        """The ship was lost in an ironman campaign: delete its save and show the summary."""
        self.campaign_summary = {
            'system': self.systems[self.current_system].name, 'minutes': int(self.play_seconds // 60),
            'credits': self.player.credits, 'score': self.player.score,
            'label': campaign_label(self.campaign) + self.challenge_label(),
            'trophies': sum(1 for n in self.trophies.values() if n),
            'discoveries': len(self.exploration.get('journal', [])),
        }
        for path in (self.save_path(IRONMAN_SLOT), self.save_path(IRONMAN_SLOT).with_name(IRONMAN_SLOT + '.json.bak')):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print(f'Could not delete the ironman save {path}: {exc}')
        self.session_active = False
        self.defeat_active = False
        self.refresh_saves()
        self.open_menu('campaign_over')

    def menu_campaign_over(self):
        s = getattr(self, 'campaign_summary', None) or {}
        self.page_panel('Campaign over', 'Your ship was lost. Ironman campaigns end here.')
        self.text('SHIP LOST', 120, 170, 1040, RED, self.big)
        lines = [f"Lost in {s.get('system', '?')} after {s.get('minutes', 0)} minutes ({s.get('label', '')}).",
                 f"Score {s.get('score', 0)} | Credits {s.get('credits', 0)}",
                 f"Boss trophies {s.get('trophies', 0)} | Journal records {s.get('discoveries', 0)}",
                 'The ironman save has been deleted. Your other save slots are untouched.']
        for i, line in enumerate(lines):
            self.text(line, 120, 230 + i * 48, 1040, GREEN if i == 1 else WHITE if i < 3 else DIM)
        self.button((440, 450, 400, 58), "Read the captain's log", self.open_log)
        self.button((440, 520, 400, 58), 'Main menu', lambda: self.open_menu('main_menu'), accent=True)

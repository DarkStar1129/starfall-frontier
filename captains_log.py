"""The captain's log: a record of the campaign's big moments, written as they happen.

Other modules call ``write_log(kind, text)`` where something worth remembering happens: a first visit, a warlord beaten, a
ship lost, a story step, a new hull. Counts such as kills and contracts are logged when they pass one of MILESTONES, from
``record_stat``. Nothing is ever asked of the player, and writing the log changes nothing else in the game.

``self.log`` is saved as a list, oldest first, of ``{'at': seconds of play, 'system': id, 'kind', 'text'}``. When it is full
the oldest entry after the first is dropped.
"""
from __future__ import annotations

import copy
import math

from combat_log import clock, source_name
from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from rendering import draw

LIMIT = 500
MAX_TEXT = 300
PAGE_SIZE = 7
KINDS = {'travel': 'Travel', 'battle': 'Battles', 'story': 'Stories', 'ship': 'Ship', 'milestone': 'Milestones'}
COLORS = {'travel': CYAN, 'battle': (255, 120, 90), 'story': (190, 150, 255), 'ship': GREEN, 'milestone': YELLOW}

# stat: (the counts worth an entry, its text for the first one, its text for the rest)
MILESTONES = {
    'kills': ((1, 10, 50, 100, 250, 500, 1000, 2500, 5000), 'First hostile destroyed.', '{n:,} hostiles destroyed.'),
    'missions': ((1, 10, 25, 50, 100, 250, 500), 'First contract completed.', '{n:,} contracts completed.'),
    'jumps': ((10, 50, 100, 250, 500, 1000), '', '{n:,} jumps made.'),
    'elites': ((1, 10, 50, 100), 'First elite hostile destroyed.', '{n:,} elite hostiles destroyed.'),
    'boarded': ((1, 10, 50), 'Boarded a disabled ship for the first time.', '{n:,} ships boarded.'),
    'rescues': ((1, 10, 50), 'Saved a civilian ship from hostiles for the first time.', '{n:,} civilian ships saved.'),
    'robberies': ((1, 10), 'Robbed a civilian ship.', '{n:,} civilian ships robbed.'),
    'smuggled': ((1, 100, 500), 'Sold contraband for the first time.', '{n:,} units of contraband sold.'),
    'ore_mined': ((100, 1000, 5000), '', '{n:,} ore mined.'),
    'credits_earned': ((10_000, 50_000, 100_000, 500_000, 1_000_000), '', '{n:,} credits earned.'),
}


def validate_log(raw, systems, play_seconds):
    if not isinstance(raw, list) or len(raw) > LIMIT:
        raise ValueError("Missing or invalid captain's log.")
    known, last = {s.system_id for s in systems}, 0
    for entry in raw:
        if not isinstance(entry, dict) or set(entry) != {'at', 'system', 'kind', 'text'} or entry['system'] not in known \
                or type(entry['kind']) is not str or entry['kind'] not in KINDS:
            raise ValueError("Invalid captain's log entry.")
        if type(entry['at']) not in (int, float) or not math.isfinite(entry['at']) or not last <= entry['at'] <= play_seconds:
            raise ValueError("Invalid captain's log time.")
        if type(entry['text']) is not str or not 0 < len(entry['text']) <= MAX_TEXT:
            raise ValueError("Invalid captain's log text.")
        last = entry['at']
    return copy.deepcopy(raw)


def older_log(systems, current, play_seconds, visited):
    """The first entry of a campaign that began before there was a log."""
    return [{'at': play_seconds, 'system': systems[current].system_id, 'kind': 'milestone',
             'text': f'This log begins {clock(play_seconds)} into the campaign, with {visited} system{"s" if visited != 1 else ""} visited.'}]


class CaptainsLogMixin:
    log_return = 'pause'
    log_filter = ''          # A kind, or '' for every entry.
    log_oldest_first = False
    log_page = 0

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def write_log(self, kind, text):
        if not self.session_active:
            return
        self.log.append({'at': self.play_seconds, 'system': self.systems[self.current_system].system_id, 'kind': kind, 'text': text[:MAX_TEXT]})
        if len(self.log) > LIMIT:
            del self.log[1]

    def begin_log(self, text='Campaign started'):
        self.log = []
        self.write_log('travel', f'{text} in {self.systems[self.current_system].name}, flying the {self.hull_name()}.')

    def hull_name(self):
        return self.catalog['ships'][self.player.ship_id]['name']

    def log_milestone(self, key, before, after):
        """Called by record_stat: write an entry for the highest milestone just passed."""
        if key in MILESTONES:
            counts, first, later = MILESTONES[key]
            passed = [n for n in counts if before < n <= after]
            if passed:
                self.write_log('milestone', first if passed[-1] == 1 else later.format(n=passed[-1]))

    def log_first_visit(self, system):
        hazard = '' if system.hazard == 'Clear' else f', {system.hazard}'
        self.write_log('travel', f'First visit to {system.name}: difficulty {system.difficulty}{hazard}.')

    def log_boss(self, enemy):
        from boss_gear import TROPHIES
        text, count = f'Defeated {enemy.name}.', self.trophies.get(enemy.kind, 0)
        if count in (1, 2):
            category, *marks = TROPHIES[enemy.kind]
            text += f' Trophy: {self.catalog["modules"][category][marks[count - 1]]["name"]}.'
        self.write_log('battle', text)

    def log_story(self, story, title, stage):
        """A story moved past ``stage``, whose title is ``title``."""
        self.write_log('story', f'{story}: finished "{title}".' if stage else f'New story: {story}.')

    def log_ship_lost(self):
        killer = '' if self.finished_by in (None, '', 'other') else f' Brought down by: {source_name(self.finished_by)}.'
        self.write_log('battle', f'Lost the {self.hull_name()}.{killer}')

    # ------------------------------------------------------------------
    # The screen
    # ------------------------------------------------------------------
    def open_log(self):
        self.log_return = self.state
        self.log_page = 0
        self.open_menu('captains_log')

    def log_entries(self):
        """The entries on show, in the order they are shown."""
        chosen = [e for e in self.log if not self.log_filter or e['kind'] == self.log_filter]
        return chosen if self.log_oldest_first else chosen[::-1]

    def log_page_step(self, step):
        self.log_page = max(0, min((len(self.log_entries()) - 1) // PAGE_SIZE, self.log_page + step))

    def choose_log(self, kind):
        self.log_filter, self.log_page = kind, 0

    def turn_log(self):
        self.log_oldest_first, self.log_page = not self.log_oldest_first, 0

    def menu_captains_log(self):
        self.page_panel("Captain's log", f'{len(self.log)} entries | {clock(self.play_seconds)} of flight. Written for you as things happen.')
        for i, (kind, label) in enumerate((('', 'All'), *KINDS.items())):
            self.button((76 + i * 188, 124, 182, 40), label, lambda k=kind: self.choose_log(k), accent=self.log_filter == kind)
        entries = self.log_entries()
        self.log_page_step(0)
        for i, entry in enumerate(entries[self.log_page * PAGE_SIZE:(self.log_page + 1) * PAGE_SIZE]):
            y = 176 + i * 59
            draw.rect(self.screen, CARD, (76, y, 1122, 54), border_radius=8)
            draw.rect(self.screen, COLORS[entry['kind']], (76, y + 8, 4, 38), border_radius=2)
            self.text(f'{clock(entry["at"])} | {KINDS[entry["kind"]]}', 94, y + 3, 236, WHITE, self.small)
            self.text(self.system_name(entry['system']), 94, y + 27, 230, DIM, self.small)
            single = self.small.size(entry['text'])[0] <= 846
            self.text(entry['text'], 340, y + (15 if single else 3), 846, WHITE, self.small, 2)
        if not entries:
            self.text('Nothing of this kind has happened yet.', 94, 196, 1080, DIM)
        pages = (max(1, len(entries)) - 1) // PAGE_SIZE + 1
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        self.button((297, 604, 250, 44), 'Oldest first' if not self.log_oldest_first else 'Newest first', self.turn_log)
        self.text(f'{self.log_page + 1} / {pages}', 580, 614, 170, DIM, self.small)
        self.button((770, 604, 195, 44), 'Previous', lambda: self.change_page(-1), enabled=self.log_page > 0)
        self.button((982, 604, 215, 44), 'Next page', lambda: self.change_page(1), enabled=self.log_page < pages - 1)

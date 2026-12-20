"""Sector news: a station feed of what happened across the frontier, and market shortages to act on.

Battles for stations, changes of owner and rising unrest are posted to the feed as they happen,
wherever the player is. Dock at any station and open Sector news [N] to read it, newest first;
the station menu counts the reports you have not read yet.

Traders also post market shortages. After each jump there is a SHORTAGE_CHANCE chance that a
charted station elsewhere runs short of one trade good: for SHORTAGE_JUMPS jumps it pays
SHORTAGE_FACTOR times its usual price for it (and stops selling it). At most MAX_SHORTAGES run at
once, one per station. The news screen can add a shortage station to your travel route.

Saved in ``self.news`` (``validate_news``): the last MAX_ITEMS reports, the running shortages,
how many reports were ever posted and how many of those you have read.
"""
from __future__ import annotations

import copy
import random

import pygame

from industry import SELL_PRICES
from rendering import draw

MAX_ITEMS = 40
MAX_TEXT = 300
MAX_COUNTER = 10**9
SHORTAGE_CHANCE = 0.3
SHORTAGE_FACTOR = 1.4
SHORTAGE_JUMPS = 8
MAX_SHORTAGES = 2
PAGE_SIZE = 6
KINDS = ('battle', 'territory', 'unrest', 'market')
KIND_LABELS = {'battle': 'Battle', 'territory': 'Territory', 'unrest': 'Unrest', 'market': 'Market'}


def empty_news():
    return {'items': [], 'shortages': [], 'posted': 0, 'seen': 0}


def validate_news(raw, systems, jumps):
    if not isinstance(raw, dict) or set(raw) != {'items', 'shortages', 'posted', 'seen'}:
        raise ValueError('Missing or invalid sector news.')
    posted, seen, items, shortages = raw['posted'], raw['seen'], raw['items'], raw['shortages']
    if type(posted) is not int or not 0 <= posted <= MAX_COUNTER or type(seen) is not int or not 0 <= seen <= posted:
        raise ValueError('Invalid sector news counters.')
    if not isinstance(items, list) or len(items) > min(MAX_ITEMS, posted):
        raise ValueError('Invalid sector news reports.')
    last = 0
    for item in items:
        if not isinstance(item, dict) or set(item) != {'jump', 'kind', 'text'} or item['kind'] not in KINDS:
            raise ValueError('Invalid sector news report.')
        if type(item['jump']) is not int or not last <= item['jump'] <= jumps:
            raise ValueError('Invalid sector news time.')
        if type(item['text']) is not str or not 0 < len(item['text']) <= MAX_TEXT:
            raise ValueError('Invalid sector news text.')
        last = item['jump']
    stations = {s.system_id for s in systems if s.has_station}
    if not isinstance(shortages, list) or len(shortages) > MAX_SHORTAGES:
        raise ValueError('Invalid market shortages.')
    for entry in shortages:
        if not isinstance(entry, dict) or set(entry) != {'station', 'good', 'until'} or \
                entry['station'] not in stations or entry['good'] not in SELL_PRICES:
            raise ValueError('Invalid market shortage.')
        if type(entry['until']) is not int or not jumps < entry['until'] <= jumps + SHORTAGE_JUMPS:
            raise ValueError('Invalid market shortage time.')
    if len({e['station'] for e in shortages}) != len(shortages):
        raise ValueError('Invalid market shortages.')
    return copy.deepcopy(raw)


class SectorNewsMixin:
    # ------------------------------------------------------------------
    # The feed
    # ------------------------------------------------------------------
    def post_news(self, kind, text):
        news = self.news
        news['items'].append({'jump': self.sector_activity['jumps'], 'kind': kind, 'text': str(text)[:MAX_TEXT]})
        del news['items'][:-MAX_ITEMS]
        news['posted'] = min(MAX_COUNTER, news['posted'] + 1)
        news['seen'] = min(news['seen'], news['posted'])

    def unread_news(self):
        return min(len(self.news['items']), self.news['posted'] - self.news['seen'])

    # ------------------------------------------------------------------
    # Market shortages
    # ------------------------------------------------------------------
    def shortage_at(self, key, system_id):
        return next((e for e in self.news['shortages'] if e['station'] == system_id and e['good'] == key), None)

    def shortage_price(self, key, system_id, price):
        return round(price * SHORTAGE_FACTOR) if self.shortage_at(key, system_id) else price

    def tick_news(self):
        """Called on every jump, after the new system is chosen: shortages end and new ones start."""
        from game_data import GREEN
        jumps = self.sector_activity['jumps']
        news = self.news
        news['shortages'] = [e for e in news['shortages'] if e['until'] > jumps]
        if len(news['shortages']) >= MAX_SHORTAGES:
            return None
        rng = random.Random(f'{self.session_id}:news:{jumps}')
        if rng.random() >= SHORTAGE_CHANCE:
            return None
        busy = {e['station'] for e in news['shortages']}
        here = self.systems[self.current_system].system_id
        stations = [s for s in self.systems if s.has_station and s.discovered and s.system_id != here and s.system_id not in busy]
        if not stations:
            return None
        station = rng.choice(stations)
        good = rng.choice(sorted(SELL_PRICES))
        entry = {'station': station.system_id, 'good': good, 'until': jumps + SHORTAGE_JUMPS}
        news['shortages'].append(entry)
        price = self.station_sell_price(good, station.system_id)
        text = (f'Shortage at {station.name}: it pays {price} cr a unit for {good.replace("_", " ")} '
                f'({round((SHORTAGE_FACTOR - 1) * 100)}% more) for the next {SHORTAGE_JUMPS} jumps.')
        self.post_news('market', text)
        self.notify('Sector news: ' + text, 5, GREEN)
        return entry

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_news(self):
        if not self.at_fitting_station():
            self.notify('Dock at a station to read the sector news.', 2.5, (150, 165, 185))
            return
        self.news_page = 0
        self.news_unread = self.unread_news()       # Highlighted on this visit.
        self.news['seen'] = self.news['posted']
        self.open_menu('news')

    def news_page_step(self, step):
        count = max(1, -(-len(self.news['items']) // PAGE_SIZE))
        self.news_page = max(0, min(count - 1, getattr(self, 'news_page', 0) + step))

    def news_route(self, system_id):
        index = next(i for i, s in enumerate(self.systems) if s.system_id == system_id)
        from game_data import CYAN, DIM
        if self.add_route_stop(index):
            self.notify(f'{self.systems[index].name} added to your travel route.', 3, CYAN)
        else:
            self.notify('Already on your route, or the route is full.', 3, DIM)

    def draw_news_mark(self, color, y):
        draw.rect(self.screen, color, (76, y + 8, 4, 38), border_radius=2)

    def menu_news(self):
        from game_data import GREEN, ORANGE, RED, YELLOW
        from interface import CARD, CYAN, DIM, WHITE
        from route_planner import jump_cost
        colors = {'battle': ORANGE, 'territory': YELLOW, 'unrest': RED, 'market': GREEN}
        jumps = self.sector_activity['jumps']
        self.page_panel('Sector news', 'Battles, changes of owner, unrest and market shortages across the frontier.')
        here = self.systems[self.current_system]
        shortages = self.news['shortages']
        for i in range(MAX_SHORTAGES):
            rect = pygame.Rect(76 + i * 572, 128, 550, 104)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            if i >= len(shortages):
                if i == 0:
                    self.text('No shortages reported. Traders post them as stations run short.', rect.x + 16, rect.y + 14, 518, DIM, self.small, 2)
                continue
            entry = shortages[i]
            station = next(s for s in self.systems if s.system_id == entry['station'])
            price = self.station_sell_price(entry['good'], station.system_id)
            left = entry['until'] - jumps
            self.text(f'Shortage: {entry["good"].replace("_", " ")} at {station.name}', rect.x + 16, rect.y + 10, 518, GREEN)
            self.text(f'Pays {price} cr a unit | {left} jump{"s" if left != 1 else ""} left | '
                      f'fuel from here {jump_cost(here, station)} cr', rect.x + 16, rect.y + 44, 320, DIM, self.small, 2)
            self.button((rect.right - 200, rect.y + 48, 184, 44), 'Add to route', lambda sid=station.system_id: self.news_route(sid),
                        'Add this station to your travel route.', enabled=station is not here)
        items = list(reversed(self.news['items']))
        page = getattr(self, 'news_page', 0)
        unread = getattr(self, 'news_unread', 0)
        if not items:
            self.text('Nothing to report yet. Battles, takeovers and unrest are posted here as they happen.', 76, 262, 1122, DIM, self.small)
        for row, item in enumerate(items[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]):
            index = page * PAGE_SIZE + row
            y = 248 + row * 58
            draw.rect(self.screen, CARD, (76, y, 1122, 54), border_radius=8)
            ago = jumps - item['jump']
            when = 'This jump' if not ago else f'{ago} jump{"s" if ago != 1 else ""} ago'
            self.text(KIND_LABELS[item['kind']] + (' | New' if index < unread else ''), 90, y + 4, 190,
                      CYAN if index < unread else colors[item['kind']], self.small)
            self.text(when, 90, y + 27, 190, DIM, self.small)
            self.draw_news_mark(colors[item['kind']], y)
            self.text(item['text'], 290, y + 4, 895, WHITE, self.small, 2)
        count = max(1, -(-len(items) // PAGE_SIZE))
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        self.text(f'Page {page + 1} / {count}', 550, 615, 180, DIM, self.small)
        self.button((770, 604, 195, 44), 'Newer [B]', lambda: self.news_page_step(-1), enabled=page > 0)
        self.button((982, 604, 215, 44), 'Older [N]', lambda: self.news_page_step(1), enabled=page < count - 1)

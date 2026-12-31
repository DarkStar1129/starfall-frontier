"""The epilogue of The Last Watch: what became of the gate, the stations, your old enemies and everyone you met.

``write_epilogue`` puts it together from the campaign when you decide about the gate. The pages are saved as words, so
that they stay what they were when you fly on, and can be read again from the story's screen.
"""
from __future__ import annotations

import copy
import random

import pygame

from interface import CYAN, DIM, WHITE
from rendering import draw
from utils import resized
from visual_fx import add_glow

PAGES = ('gate', 'stations', 'enemies', 'people', 'home', 'ship')      # Also the picture of each page.
PAGE_TITLES = {'gate': 'The gate', 'stations': 'The stations', 'enemies': 'Old enemies', 'people': 'The people you met',
               'home': 'What you built', 'ship': 'You'}
MAX_LINES, MAX_TEXT = 7, 400
FRIENDLY_WINS = 3

GATE = {
    'seal': ('The lock turned once, and it will never turn back. Whatever was on the other side knocked twice more, politely, and then stopped.',
             'Most of the Sentinels went back to posts that nobody living has ever seen them keep. A few still shoot first. Some habits '
             'take more than one lifetime to lose.'),
    'open': ('The gate stands open. For three days nothing happened. Then a light came through, blinked twice and waited for an answer.',
             'The Union, Helix and the Belt are still arguing about what to say to it. The light seems to find that interesting.'),
    'watch': ('You took the empty seat. You do not have to sit in it: the gate knows you now, and asks before it does anything.',
              'Now and then a Sentinel dips its bow when you pass. The others have not been told yet, or do not agree.'),
}
ALLY_WORDS = {'union': 'the Union', 'helix': 'Helix', 'belt': 'the Belt', 'tern': 'the crew of the Tern', 'lantern': 'Lantern Rest',
              'outpost': 'your outpost', 'rival': 'an old enemy'}
STATIONS = {
    'union': {'back': 'The ledger trials are over. The convoys sail under new officers, and Marshal Oduya keeps a chair free for you.',
              'betray': 'Captain Rourke retired with a pension. The Belt reads every Union route before the Union does, and nobody can say how.',
              '': 'Convoys still vanish on routes that only the Union knows. Marshal Oduya is still looking for somebody from outside the service.'},
    'helix': {'back': 'The ninth sample lies where it was dug up. Doctor Sato teaches again, and has stopped humming in lectures.',
              'betray': 'The ninth sample is in a Union vault. It gets a little louder every month, and the guards never stay for long.',
              '': 'The Helix list still says nine, and the shelf still says eight. Somebody keeps a light on in Doctor Sato\'s laboratory.'},
    'belt': {'back': 'Forty Belt crews work the deep claim. Newcomers start in the first shaft, the one with your name over it.',
             'betray': 'The deep seam is silent. Foreman Teague\'s crew found work further out. They do not send letters.',
             '': 'Somewhere in the Belt is a seam that nobody may talk about, guarded by drones that nobody may mention.'},
}
# When you beat it often, and when you did not.
ENEMIES = {
    'grim_voss': ('Grim Voss asks every new pilot whether they know you, and takes it badly when they do not.',
                  'Grim Voss tells the story of your fight in every bar. In that version it was close.'),
    'excavator_prime': ('Excavator Prime has filed you under FIXED OBSTACLES and plans its routes around you.',
                        'Excavator Prime was printed again. It has asked for a larger budget.'),
    'hollow_prophet': ('The Prophet\'s choir has a song about you. It has no words and lasts for nine hours.',
                       'The Hollow Prophet still listens to the silence. Lately it answers in your voice.'),
    'stoker': ('The Stoker sends you a lump of coal every year. Nobody can tell whether it is a threat.',
               'The Stoker burns smaller fires now, and sits closer to them.'),
}
TERN = {'open': 'The Tern\'s channel never goes quiet. Crews who have never met say good night to each other on it.',
        'keep': 'The crew of the Tern flies surveys again. They ask after the core in your ship the way others ask after a dog.',
        'sell': 'The crew of the Tern came home. The core that had silenced them was sold twice more, and then nobody could find it.',
        '': 'In quiet systems you can still hear a ship called the Tern, very faintly. Nobody has answered it.'}
LANTERN = {'light': 'The Ashfall has a sun again. Lantern Rest grows tomatoes, and sends you a crate of them every season.',
           'sell': 'Lantern Rest still counts its candles, and still knows who left with forty crates.',
           '': 'Past Silent Halo a small light went out, and the charts were folded away.'}


def names(items):
    items = list(items)
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def number(n, one, many=''):
    return f'{n:,} {one if n == 1 else many or one + "s"}'


def gate_lines(game):
    record = game.finale
    came = [words for key, words in ALLY_WORDS.items() if key in record['allies']]
    pilots = [p['name'] for p in game.wingmen['pilots']]
    lines = [*GATE[record['choice']]]
    if len(came) == len(ALLY_WORDS):
        lines.append('Everyone came. There is a picture of it in every station bar, and in every one of them somebody claims to be in it.')
    elif came:
        words = names(came)
        lines.append(f'{words[0].upper()}{words[1:]} stood with you at the gate.')
    else:
        lines.append('Nobody else came. You held it ' + (f'with {names(pilots)}' if pilots else 'alone') + ', and the stations have been a little embarrassed about it ever since.')
    return lines


def station_lines(game):
    from reputation import FACTIONS
    lines, owners = [], [entry['owner'] for entry in game.territory.values()]
    standings = game.reputation['standings']
    for faction in FACTIONS:
        lines.append(STATIONS[faction][game.faction_stories['stories'][faction]['choice']])
    for words, group in (('speak{} well of you', [f for f in FACTIONS if standings[f] >= 50]), ('would rather not speak about you', [f for f in FACTIONS if standings[f] < 0])):
        if group:
            who = names(ALLY_WORDS[f] for f in group)
            lines.append(f'{who[0].upper()}{who[1:]} {words.format("s" if len(group) == 1 else "")}.')
    union, helix, belt = (owners.count(faction) for faction in ('union', 'helix', 'belt'))
    lines.append(f'Of the {len(owners)} stations, the Union runs {union}, Helix {helix} and the Belt {belt}. By the time you read this it may be different.')
    return lines


def enemy_lines(game):
    lines = ['The Witness hangs where you left it, dark, facing the gate. Pilots leave small things on it for luck.',
             'What was left of the Warden was brought back to its seat. Somebody has put flowers there. Nobody admits to it.']
    for kind, (often, once) in ENEMIES.items():
        if game.trophies[kind]:
            lines.append(often if game.rematches['wins'][kind] >= FRIENDLY_WINS else once)
    return lines


def people_lines(game):
    lines = [TERN[game.operation['choice']], LANTERN[game.ashfall['choice']]]
    pilots = [p['name'] for p in game.wingmen['pilots']]
    if pilots:
        lines.append(f'{names(pilots)} still fl{"ies" if len(pilots) == 1 else "y"} with you. At first it was for the money.')
    captains = [entry['captain'] for entry in game.freighters['fleet'].values() if entry and entry['captain']]
    if captains:
        lines.append(f'{names(captains)} sail{"s" if len(captains) == 1 else ""} your freighters, and complain{"s" if len(captains) == 1 else ""} about your taste in hulls.')
    if game.passengers['served']:
        lines.append(f'{number(game.passengers["served"], "passenger")} got where {"they" if game.passengers["served"] > 1 else "it"} wanted to be.'
                     .replace('1 passenger got where it wanted', 'One passenger got where they wanted') + ' Somebody has named a cat after your ship.')
    if game.statistics['rescues']:
        lines.append(f'{number(game.statistics["rescues"], "crew")} came home because you turned around when you heard them call.')
    return lines


def home_lines(game):
    lines = []
    if game.outpost:
        levels, raids = sum(game.outpost['modules'].values()), game.outpost['raids']
        lines.append(f'Your outpost in {game.system_name(game.outpost["system"])} has {number(levels, "module level")}, a kettle, and people who call it home.'
                     + (f' It has seen {number(raids, "raid")}.' if raids else ''))
    else:
        lines.append('You never built anything that stays in one place. The frontier is used to that.')
    hulls = [game.catalog['ships'][sid]['name'] for sid in game.catalog['ships'] if sid in game.player.owned_ships]
    lines.append(f'You own {number(len(hulls), "ship")}: {names(hulls)}.')
    s = game.statistics
    lines.append(f'You finished {number(s["missions"], "contract")}, mined {number(s["ore_mined"], "unit")} of ore and earned {number(s["credits_earned"], "credit")}. '
                 f'{number(game.player.credits, "credit")} of it {"is" if game.player.credits == 1 else "are"} left.')
    if s['smuggled']:
        lines.append(f'Customs would like a word about {number(s["smuggled"], "unit")} of something.')
    return lines


def ship_lines(game):
    from campaign_mode import campaign_label
    s, minutes = game.statistics, int(game.play_seconds // 60)
    time = f'{number(minutes // 60, "hour")} and {number(minutes % 60, "minute")}' if minutes >= 60 else number(minutes, 'minute')
    lost = f'You lost your ship {"once" if s["ships_lost"] == 1 else "twice" if s["ships_lost"] == 2 else str(s["ships_lost"]) + " times"} and went back out each time.' \
        if s['ships_lost'] else 'You never lost a ship.'
    return [f'You flew the {game.hull_name()} to the gate. It is still the ship that people look for in the docks.',
            f'{time} of flight, {number(s["jumps"], "jump")}, {s["distance"] / 1000:,.0f} km, {number(s["kills"], "hostile")} destroyed. {lost}',
            f'Pilot level {game.pilot_level()}. Campaign: {campaign_label(game.campaign)}.',
            'The frontier is not finished. It never is. Your ship is fuelled, and somebody is already calling.']


WRITERS = {'gate': gate_lines, 'stations': station_lines, 'enemies': enemy_lines, 'people': people_lines, 'home': home_lines, 'ship': ship_lines}


def write_epilogue(game):
    return [{'page': page, 'ship': game.player.ship_id, 'lines': [line[:MAX_TEXT] for line in WRITERS[page](game)][:MAX_LINES]} for page in PAGES]


def validate_pages(raw, finished):
    from game_data import SHIP_HULLS
    if not isinstance(raw, list) or [p.get('page') if isinstance(p, dict) else None for p in raw] != (list(PAGES) if finished else []):
        raise ValueError('Missing or invalid epilogue.')
    for page in raw:
        if set(page) != {'page', 'ship', 'lines'} or page['ship'] not in SHIP_HULLS or not isinstance(page['lines'], list) or not 1 <= len(page['lines']) <= MAX_LINES \
                or not all(isinstance(line, str) and 0 < len(line) <= MAX_TEXT for line in page['lines']):
            raise ValueError('Invalid page of the epilogue.')
    return copy.deepcopy(raw)


class EpilogueMixin:
    def open_epilogue(self):
        if self.state != 'epilogue':
            self.epilogue_return = 'finale'
        self.epilogue_page = 0
        self.open_menu('epilogue')

    def turn_epilogue(self, step):
        self.epilogue_page = max(0, min(len(PAGES) - 1, self.epilogue_page + step))
        self.ui_state = None

    def fly_on(self):
        self.open_menu('station' if self.docked else 'flight')

    def menu_epilogue(self):
        pages = self.finale['story']
        if not pages:                       # Only reached by hand, or by the smoke test.
            self.page_panel('Epilogue', 'It is written when The Last Watch is finished.')
            self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
            return
        page = pages[self.epilogue_page]
        last = self.epilogue_page == len(pages) - 1
        self.page_panel(PAGE_TITLES[page['page']], f'Epilogue, page {self.epilogue_page + 1} of {len(pages)}')
        self.epilogue_picture(page, pygame.Rect(76, 128, 330, 456))
        x, width, top, room = 436, 756, 132, 452
        for font in (self.font, self.small):
            step = font.get_linesize() + 2
            heights = [step * self.lines_needed(line, font, width) for line in page['lines']]
            gap = min(18, (room - sum(heights)) // max(1, len(heights)))
            if gap >= 8:
                break
        for i, (line, height) in enumerate(zip(page['lines'], heights)):
            self.text(line, x, top, width, CYAN if i == 0 else WHITE, font, 9)
            top += height + max(4, gap)
        self.button((76, 604, 205, 44), 'Previous page', lambda: self.turn_epilogue(-1), enabled=self.epilogue_page > 0)
        if not last:
            self.button((958, 604, 240, 44), 'Next page', lambda: self.turn_epilogue(1), accent=True)
            return
        self.button((436, 604, 180, 44), 'Main menu', self.leave_to_main_menu)
        self.button((632, 604, 220, 44), 'New Game+', self.open_new_game_plus, enabled=self.new_game_plus_unlocked())
        self.button((868, 604, 330, 44), 'Keep flying', self.fly_on, accent=True)

    @staticmethod
    def lines_needed(value, font, width):
        rows, line = 1, ''
        for word in value.split():
            if line and font.size(line + ' ' + word)[0] > width:
                rows, line = rows + 1, word
            else:
                line = f'{line} {word}'.strip()
        return rows

    def epilogue_picture(self, page, rect):
        """A window onto what the page is about."""
        draw.rect(self.screen, (7, 11, 22), rect, border_radius=10)
        stars = random.Random('epilogue:' + page['page'])
        for _ in range(90):
            spot = rect.x + stars.uniform(8, rect.w - 8), rect.y + stars.uniform(8, rect.h - 8)
            shade = stars.randint(60, 200)
            draw.circle(self.screen, (shade, shade, min(255, shade + 30)), spot, stars.choice((1, 1, 1, 2)))
        a, cx, cy = self.assets, rect.centerx, rect.centery
        gold, blue = (255, 214, 140), (90, 170, 255)
        rows = {
            'gate': [(a.ruin, 210, 0, 0, gold)],
            'stations': [(a.station, 230, 0, -90, blue), (a.enemies['patrol_union'], 74, -96, 90, blue), (a.enemies['patrol_helix'], 74, 0, 140, blue),
                         (a.enemies['patrol_belt'], 74, 96, 90, gold)],
            'enemies': [(a.enemies['witness'], 230, 0, -70, gold), (a.enemies['grim_voss'], 92, -102, 130, None), (a.enemies['excavator_prime'], 92, 0, 160, None),
                        (a.enemies['hollow_prophet'], 92, 102, 130, None)],
            'people': [(a.enemies['trader_union'], 130, -70, -120, blue), (a.enemies['miner_belt'], 120, 70, -10, gold), (a.enemies['trader_helix'], 130, -60, 120, blue)],
            'home': [(a.outpost, 220, 0, -60, gold), (a.ships['mule'], 100, -70, 140, blue), (a.ships['prospector'], 100, 70, 150, blue)],
            'ship': [(None, 250, 0, 0, blue)],
        }[page['page']]
        for sprite, size, dx, dy, glow in rows:
            if glow:
                add_glow(self.screen, (cx + dx, cy + dy), round(size * .62), glow, .35)
            art = self.epilogue_art(page['page'], sprite, size) if sprite else a.livery.sprite(page['ship'], (size, size))
            self.screen.blit(art, art.get_rect(center=(cx + dx, cy + dy)))
        draw.rect(self.screen, DIM, rect, 1, border_radius=10)

    def epilogue_art(self, page, sprite, size):
        """Scaled pictures of the page on show, kept while it is."""
        cache = getattr(self, 'epilogue_cache', (None, {}))
        if cache[0] != page:
            cache = self.epilogue_cache = (page, {})
        if (id(sprite), size) not in cache[1]:
            cache[1][id(sprite), size] = resized(sprite, (size, size))
        return cache[1][id(sprite), size]

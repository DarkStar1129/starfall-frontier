"""The combat log: what your weapons, ships and wingmen do in fights, and what hurts you.

Damage is what a target really lost: shots into a nearly dead ship count only what was left, and a
Sentinel Aegis's armoured front counts only what got through. Everything is saved with the campaign
in ``self.combat_stats`` (``validate_combat_stats``):

* weapons: shots, hits (a shot counts once however many ships it passes through), damage, kills
* hulls: seconds flown, damage dealt and taken, kills, times lost
* sources: damage each kind of hostile or danger did to you, and how often it finished your ship
* wingmen and turrets: the same for the ships and guns that fight beside you
* fights: the last MAX_FIGHTS fights

A fight begins with the first damage to or from a hostile and ends when it goes quiet, when you jump
or dock, or when your ship is destroyed. The fight under way (``self.fight``) is not saved.
"""
import math

from rendering import draw

MAX_FIGHTS = 24
FIGHTS_PER_PAGE = 6
QUIET, QUIET_ALONE = 8.0, 3.0    # Seconds without damage that end a fight, with and without hostiles near.
NEAR = 1400
LIMIT = 10**11
MAX_WINGMEN_KEPT = 30
OUTCOMES = {'won': 'Won', 'left': 'Broke off', 'lost': 'Ship lost'}
DANGERS = {'mines': 'Mines', 'blast': 'Explosions', 'radiation': 'Radiation', 'collision': 'Collisions', 'gravity': 'Gravity wells',
           'other': 'Other'}
WEAPON_KEYS = {'shots': int, 'hits': int, 'damage': float, 'kills': int}
HULL_KEYS = {'seconds': float, 'damage': float, 'taken': float, 'kills': int, 'lost': int}
SOURCE_KEYS = {'damage': float, 'losses': int}
PILOT_KEYS = {'damage': float, 'taken': float, 'kills': int, 'downs': int}
TURRET_KEYS = {'damage': float, 'kills': int}
FIGHT_NUMBERS = {'at': float, 'seconds': float, 'dealt': float, 'wing': float, 'taken': float}


def blank(keys):
    return {key: kind() for key, kind in keys.items()}


def empty_combat_stats():
    return {'weapons': {}, 'hulls': {}, 'sources': {}, 'wingmen': {}, 'turrets': blank(TURRET_KEYS), 'fights': []}


def _check(row, keys, extra=()):
    if not isinstance(row, dict) or set(row) != set(keys) | set(extra):
        raise ValueError('Invalid combat record.')
    for key, kind in keys.items():
        value = row[key]
        if type(value) not in ((int,) if kind is int else (int, float)) or not math.isfinite(value) or not 0 <= value <= LIMIT:
            raise ValueError('Invalid combat figure.')


def validate_combat_stats(raw, systems):
    from game_data import ENEMY_STATS, SHIP_HULLS, WEAPONS
    if not isinstance(raw, dict) or set(raw) != set(empty_combat_stats()):
        raise ValueError('Missing or invalid combat log.')
    tables = (('weapons', WEAPON_KEYS, WEAPONS), ('hulls', HULL_KEYS, SHIP_HULLS), ('sources', SOURCE_KEYS, {**ENEMY_STATS, **DANGERS}),
              ('wingmen', PILOT_KEYS, None))
    for name, keys, known in tables:
        if not isinstance(raw[name], dict):
            raise ValueError('Invalid combat table.')
        for key, row in raw[name].items():
            if known is not None and key not in known or not 0 < len(key) <= 40:
                raise ValueError('Unknown name in the combat log.')
            _check(row, keys)
            if name == 'weapons' and row['hits'] > row['shots']:
                raise ValueError('Invalid weapon record.')
    if len(raw['wingmen']) > MAX_WINGMEN_KEPT:
        raise ValueError('Too many wingmen in the combat log.')
    _check(raw['turrets'], TURRET_KEYS)
    if not isinstance(raw['fights'], list) or len(raw['fights']) > MAX_FIGHTS:
        raise ValueError('Invalid list of fights.')
    ids = {s.system_id for s in systems}
    for fight in raw['fights']:
        _check(fight, FIGHT_NUMBERS, ('system', 'outcome', 'kills', 'worst'))
        if fight['system'] not in ids or fight['outcome'] not in OUTCOMES or fight['worst'] not in {'', *ENEMY_STATS, *DANGERS}:
            raise ValueError('Invalid fight.')
        if not isinstance(fight['kills'], dict) or not all(
                k in ENEMY_STATS and type(n) is int and 0 < n <= LIMIT for k, n in fight['kills'].items()):
            raise ValueError('Invalid kills in a fight.')
    return raw


def source_name(key):
    from game_data import ENEMY_STATS
    return DANGERS.get(key) or ENEMY_STATS[key]['name']


def short(value):
    """9,876, 12.3k, 456k or 78M: figures that fit a table column."""
    value = int(value)
    if value < 10000:
        return f'{value:,}'
    return f'{value // 100 / 10}k' if value < 10**5 else f'{value // 1000}k' if value < 10**6 else f'{value // 10**6:,}M'


def hours(seconds):
    return f'{int(seconds // 60)} min' if seconds < 3600 else f'{seconds / 3600:.1f} h' if seconds < 360000 else f'{seconds / 3600:.0f} h'


def clock(seconds):
    minutes = int(seconds // 60)
    return f'{int(seconds)} s' if minutes < 1 else f'{minutes} min' if minutes < 60 else f'{minutes // 60} h {minutes % 60:02d}'


def vitality(ship):
    return max(0.0, ship.hull) + max(0.0, ship.shield)


class CombatLogMixin:
    def setup_combat_log(self):
        self.combat_stats = empty_combat_stats()
        self.fight_page = 0
        self.reset_fight()

    def reset_fight(self):
        """Forget the fight under way (on loads and new games)."""
        self.fight = None
        self.fight_quiet = 0.0
        self.finished_by = ''

    def _row(self, table, key, keys):
        return self.combat_stats[table].setdefault(key, blank(keys))

    def _pilot_row(self, name):
        rows = self.combat_stats['wingmen']
        if name not in rows and len(rows) >= MAX_WINGMEN_KEPT:
            hired = {p['name'] for p in self.wingmen['pilots']}
            del rows[min((n for n in rows if n not in hired), key=lambda n: rows[n]['damage'])]
        return self._row('wingmen', name, PILOT_KEYS)

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------
    def log_shot(self, shot):
        self._row('weapons', shot.weapon_id, WEAPON_KEYS)['shots'] += 1

    def log_hit(self, enemy, before, shot):
        """A shot of yours hit a hostile that had `before` hull and shields."""
        row = self._row('weapons', shot.weapon_id, WEAPON_KEYS)
        if not shot.landed and row['hits'] < row['shots']:      # Shots in flight in older saves were never counted.
            row['hits'] += 1
        shot.landed = True
        self._log_dealt([row, self._row('hulls', self.player.ship_id, HULL_KEYS)], enemy, before, 'dealt')

    def log_wing_hit(self, enemy, before, name):
        """A wingman's shot, or with no name an outpost turret's, hit a hostile."""
        self._log_dealt([self._pilot_row(name) if name else self.combat_stats['turrets']], enemy, before, 'wing')

    def log_ability_hit(self, enemy, before):
        """A ship ability of yours, such as a drone or a blast charge, hurt a hostile."""
        self._log_dealt([self._row('hulls', self.player.ship_id, HULL_KEYS)], enemy, before, 'dealt')

    def _log_dealt(self, rows, enemy, before, part):
        damage = max(0.0, before - vitality(enemy))
        self.note_fought(enemy.kind)
        fight = self.join_fight()
        fight[part] += damage
        for row in rows:
            row['damage'] += damage
            row['kills'] += not enemy.alive
        if not enemy.alive:
            fight['kills'][enemy.kind] = fight['kills'].get(enemy.kind, 0) + 1

    def log_hurt(self, source, amount):
        """Your ship lost this much hull and shields to a kind of hostile or one of the DANGERS."""
        from game_data import ENEMY_STATS
        if amount <= 0:
            return
        source = source if source in ENEMY_STATS or source in DANGERS else 'other'
        self.note_fought(source)
        self._row('sources', source, SOURCE_KEYS)['damage'] += amount
        self._row('hulls', self.player.ship_id, HULL_KEYS)['taken'] += amount
        self.finished_by = source
        if self.fight is None and source in ('radiation', 'collision', 'gravity'):
            return
        fight = self.join_fight()
        fight['taken'] += amount
        fight['sources'][source] = fight['sources'].get(source, 0.0) + amount

    def log_contact(self, enemy, target, amount):
        if target is self.player:
            self.log_hurt(enemy.kind, amount)
        else:
            self.log_wing_hurt(target, amount)

    def log_wing_hurt(self, ship, amount):
        if amount > 0:
            self.join_fight()
            row = self._pilot_row(ship.name)
            row['taken'] += amount
            row['downs'] += ship.hull <= 0

    # ------------------------------------------------------------------
    # Fights
    # ------------------------------------------------------------------
    def join_fight(self):
        self.fight_quiet = 0.0
        if self.fight is None:
            self.fight = {**blank(FIGHT_NUMBERS), 'at': self.play_seconds, 'system': self.systems[self.current_system].system_id,
                          'kills': {}, 'sources': {}}
        return self.fight

    def tick_combat_log(self, dt):
        self._row('hulls', self.player.ship_id, HULL_KEYS)['seconds'] += dt
        if self.fight is None:
            return
        self.fight['seconds'] += dt
        self.fight_quiet += dt
        if self.fight_quiet >= QUIET or self.fight_quiet >= QUIET_ALONE and not self.hostiles_near():
            self.end_fight()

    def hostiles_near(self):
        return any(e.alive and e.pos.distance_to(self.player.pos) <= NEAR for e in self.enemies)

    def end_fight(self, lost=False):
        """Close the fight under way and keep it. Returns its record, or None."""
        fight, self.fight = self.fight, None
        if lost:
            self._row('hulls', self.player.ship_id, HULL_KEYS)['lost'] += 1
            self._row('sources', self.finished_by or 'other', SOURCE_KEYS)['losses'] += 1
        if fight is None:
            return None
        sources = fight.pop('sources')
        fight['worst'] = max(sources, key=sources.get, default='')
        fight['seconds'] = max(0.0, fight['seconds'] - self.fight_quiet)
        fight['outcome'] = 'lost' if lost else 'won' if fight['kills'] and not self.hostiles_near() else 'left'
        self.combat_stats['fights'] = [*self.combat_stats['fights'], fight][-MAX_FIGHTS:]
        return fight

    def destroyed_by_text(self):
        return f'Finished by: {source_name(self.finished_by)}' if self.finished_by else ''

    # ------------------------------------------------------------------
    # Screens (tabs of Statistics and achievements)
    # ------------------------------------------------------------------
    def draw_combat_table(self, x, y, title, columns, rows, empty):
        """A table 550 wide: a heading and column names, then one line per row."""
        from interface import CARD, CYAN, DIM, WHITE
        step = 105 if len(columns) == 2 else 78
        left = x + 552 - step * len(columns)
        self.text(title, x + 12, y, left - x - 18, CYAN, self.small)
        for i, name in enumerate(columns):
            self.text(name, left + i * step, y, step - 4, DIM, self.small)
        for n, (name, *values) in enumerate(rows):
            top = y + 27 + n * 28
            draw.rect(self.screen, CARD, (x, top, 550, 26), border_radius=5)
            self.text(name, x + 12, top + 2, left - x - 18, WHITE, self.small)
            for i, value in enumerate(values):
                self.text(value, left + i * step, top + 2, step - 4, WHITE, self.small)
        if not rows:
            self.text(empty, x + 12, y + 30, 520, DIM, self.small, 2)

    def combat_tables(self):
        """(title, column names, rows, text when empty) for the four tables of Weapons and ships."""
        from game_data import SHIP_HULLS, WEAPONS
        stats = self.combat_stats
        top = lambda table, key: sorted(stats[table].items(), key=lambda item: item[1][key], reverse=True)
        weapons = [(WEAPONS[k]['name'], short(r['shots']), f"{100 * r['hits'] // r['shots']}%" if r['shots'] else '-',
                    short(r['damage']), short(r['kills'])) for k, r in top('weapons', 'damage')]
        hulls = [(SHIP_HULLS[k]['name'].split()[0], hours(r['seconds']), short(r['damage']), short(r['taken']), short(r['kills']), short(r['lost']))
                 for k, r in top('hulls', 'seconds')]
        sources = [(source_name(k), short(r['damage']), short(r['losses'])) for k, r in top('sources', 'damage')]
        hired = {p['name'] for p in self.wingmen['pilots']}
        wing = [(name, short(r['damage']), short(r['taken']), short(r['kills']), short(r['downs']))
                for name, r in sorted(stats['wingmen'].items(), key=lambda item: (item[0] not in hired, -item[1]['damage']))]
        if stats['turrets']['damage']:
            wing = [*wing[:4], ('Outpost turrets', short(stats['turrets']['damage']), '-', short(stats['turrets']['kills']), '-')]
        return (('Your weapons', ('Shots', 'Hit', 'Dealt', 'Kills'), weapons[:6], 'Fire a weapon to start this table.'),
                ('Your ships', ('Flown', 'Dealt', 'Taken', 'Kills', 'Lost'), hulls[:6], 'Your ships appear here once they fly.'),
                ('What hurts you', ('Damage', 'Ships lost'), sources[:5], 'Nothing has hurt your ship yet.'),
                ('Your wing', ('Dealt', 'Taken', 'Kills', 'Down'), wing[:5], 'Hire wingmen at a station (Wingmen [9]) to see how they do.'))

    def draw_combat_tables(self):
        for i, table in enumerate(self.combat_tables()):
            self.draw_combat_table(76 + (i % 2) * 570, 182 + (i // 2) * 216, *table)

    def fight_pages(self):
        return max(1, math.ceil(len(self.combat_stats['fights']) / FIGHTS_PER_PAGE))

    def fight_page_step(self, step):
        self.fight_page = max(0, min(self.fight_pages() - 1, self.fight_page + step))

    def draw_fights(self):
        from game_data import GREEN, ORANGE, YELLOW
        from interface import CARD, DIM, WHITE
        fights = list(reversed(self.combat_stats['fights']))
        self.fight_page_step(0)
        if not fights:
            self.text('No fights yet. Each one is listed here when it is over.', 88, 190, 1090, DIM, self.small)
        colors = {'won': GREEN, 'left': YELLOW, 'lost': ORANGE}
        for i, fight in enumerate(fights[self.fight_page * FIGHTS_PER_PAGE:][:FIGHTS_PER_PAGE]):
            y = 182 + i * 69
            draw.rect(self.screen, CARD, (76, y, 1122, 64), border_radius=8)
            draw.rect(self.screen, colors[fight['outcome']], (76, y + 8, 4, 48), border_radius=2)
            system = next(s for s in self.systems if s.system_id == fight['system'])
            self.text(OUTCOMES[fight['outcome']], 92, y + 6, 150, colors[fight['outcome']], self.small)
            self.text(clock(max(0, self.play_seconds - fight['at'])) + ' ago', 92, y + 34, 150, DIM, self.small)
            self.text(system.name, 250, y + 6, 190, WHITE, self.small)
            self.text(f'Lasted {clock(fight["seconds"])}', 250, y + 34, 190, DIM, self.small)
            wing = f' | wing {short(fight["wing"])}' if fight['wing'] >= 1 else ''
            worst = f', mostly {source_name(fight["worst"])}' if fight['worst'] else ''
            self.text(f'Dealt {short(fight["dealt"])}{wing} | took {short(fight["taken"])}{worst}', 448, y + 6, 738, WHITE, self.small)
            kills = ', '.join(source_name(k) + (f' x{n}' if n > 1 else '') for k, n in fight['kills'].items())
            self.text(f'Defeated: {kills or "none"}', 448, y + 34, 738, DIM, self.small)
        pages = self.fight_pages()
        self.text(f'Page {self.fight_page + 1} / {pages}', 550, 615, 180, DIM, self.small)
        self.button((770, 604, 195, 44), 'Newer', lambda: self.fight_page_step(-1), enabled=self.fight_page > 0)
        self.button((982, 604, 215, 44), 'Older', lambda: self.fight_page_step(1), enabled=self.fight_page < pages - 1)

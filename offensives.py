"""Faction offensives: timed battles for contested stations.

When a station's hold falls to contested (territory.CONTESTED_HOLD or less), the faction that
pushed it there launches an offensive: the faction whose contract weakened it, or, when unrest
wore it down, the rival you stand best with. One offensive runs at a time, for OFFENSIVE_JUMPS
jumps.

Dock at the station and open Battle [0] to pick a side. Then fly in its system: hired raiders
fighting for the other side attack in WAVES waves near the station. Clear them all before time
runs out to settle it your way:

* defending: the owner keeps the station and its hold rises by DEFENCE_HOLD;
* attacking: the attacker takes the station over (hold ATTACK_HOLD).

Either way you earn credits, research data and standing with your side. Your standing with the
other side does not drop (helping one faction never lowers another). If nobody settles it, the
station falls when its hold is still contested at the deadline and holds otherwise, so ordinary
contracts in its territory still count. A station that has just seen an offensive gets
COOLDOWN_JUMPS jumps of peace.

Saved in ``self.offensives`` (``validate_offensives``). Wave hostiles are ordinary saved
hostiles whose name starts with the side they fight for ("Helix-hired Raider Scout").
"""
from __future__ import annotations

import random

import pygame

from game_data import ENEMY_STATS, Vec2, WORLD_H, WORLD_W
from rendering import draw
from pilot_skills import BATTLE_XP
from reputation import FACTIONS

OFFENSIVE_JUMPS = 6
WAVES = 3
WAVE_DELAY = 4.0          # Seconds of quiet between waves.
DEFENCE_HOLD = 4
ATTACK_HOLD = 5
COOLDOWN_JUMPS = 12
REWARD_STANDING = 12
MERCENARIES = ('raider_scout', 'raider_gunship', 'missile_boat')
SIDES = ('defend', 'attack')
RECORD_KEYS = {'station', 'attacker', 'defender', 'jumps_left', 'side', 'waves_done', 'wave_active'}


def empty_offensives():
    return {'active': None, 'cooldowns': {}}


def validate_offensives(raw, systems):
    if not isinstance(raw, dict) or set(raw) != {'active', 'cooldowns'}:
        raise ValueError('Missing or invalid faction offensives.')
    stations = {s.system_id for s in systems if s.has_station}
    cooldowns = raw['cooldowns']
    if not isinstance(cooldowns, dict) or not set(cooldowns) <= stations or \
            not all(type(v) is int and 0 <= v <= 10**9 for v in cooldowns.values()):
        raise ValueError('Invalid offensive cooldowns.')
    active = raw['active']
    if active is None:
        return raw
    if not isinstance(active, dict) or set(active) != RECORD_KEYS or active['station'] not in stations:
        raise ValueError('Invalid faction offensive.')
    if active['attacker'] not in FACTIONS or active['defender'] not in FACTIONS or active['attacker'] == active['defender']:
        raise ValueError('Invalid offensive sides.')
    if type(active['jumps_left']) is not int or not 1 <= active['jumps_left'] <= OFFENSIVE_JUMPS:
        raise ValueError('Invalid offensive deadline.')
    if active['side'] not in (None,) + SIDES or type(active['waves_done']) is not int or \
            not 0 <= active['waves_done'] < WAVES or type(active['wave_active']) is not bool:
        raise ValueError('Invalid offensive progress.')
    if active['side'] is None and (active['waves_done'] or active['wave_active']):
        raise ValueError('Invalid offensive progress.')
    return raw


class OffensivesMixin:
    # ------------------------------------------------------------------
    # Starting and ending
    # ------------------------------------------------------------------
    def offensive(self):
        return self.offensives['active']

    def offensive_reward(self, record=None):
        record = record or self.offensive()
        system = next(s for s in self.systems if s.system_id == record['station'])
        return {'credits': 300 + 150 * system.difficulty, 'research_data': 2 + system.difficulty // 2}

    def start_offensive(self, station, attacker):
        """A station just became contested. Returns True when an offensive begins."""
        from game_data import ORANGE
        entry = self.territory[station.system_id]
        jumps = self.contract_board['jumps']
        if (self.offensive() is not None or attacker == entry['owner'] or
                self.offensives['cooldowns'].get(station.system_id, 0) > jumps):
            return False
        self.offensives['active'] = {'station': station.system_id, 'attacker': attacker, 'defender': entry['owner'],
                                     'jumps_left': OFFENSIVE_JUMPS, 'side': None, 'waves_done': 0, 'wave_active': False}
        self.wave_lull = 0.0
        self.post_news('battle', f'{FACTIONS[attacker]["name"]} launches an offensive on {station.name} '
                                 f'(held by {FACTIONS[entry["owner"]]["name"]}). {OFFENSIVE_JUMPS} jumps to decide it.')
        self.notify(f'{FACTIONS[attacker]["name"]} launches an offensive on {station.name}! '
                    f'{OFFENSIVE_JUMPS} jumps to decide it: dock there and open Battle to pick a side.', 7, ORANGE)
        return True

    def end_offensive(self, attacker_won, message, color, headline=None):
        record = self.offensive()
        self.post_news('battle', headline or message)
        if record['side']:
            self.write_log('battle', message)
        self.offensives['active'] = None
        self.offensives['cooldowns'][record['station']] = self.contract_board['jumps'] + COOLDOWN_JUMPS
        self.remove_wave_hostiles(record)
        self.notify(message, 6, color)
        return attacker_won

    def remove_wave_hostiles(self, record):
        """Hired raiders stand down once the battle is decided (here, or in the saved system)."""
        tag = self.wave_tag(record)
        if self.systems[self.current_system].system_id == record['station']:
            self.enemies = [e for e in self.enemies if not e.name.startswith(tag)]
        state = self.system_states.get(record['station'])
        if state and isinstance(state.get('enemies'), list):
            state['enemies'] = [e for e in state['enemies'] if not str(e.get('name', '')).startswith(tag)]

    def settle_offensive(self, by_player):
        """The battle was won by the side the player fights for."""
        from game_data import CYAN, GREEN
        record = self.offensive()
        station = next(s for s in self.systems if s.system_id == record['station'])
        side = record['side']
        winner = record['attacker'] if side == 'attack' else record['defender']
        reward = self.offensive_reward(record)
        self.player.credits += reward['credits']
        self.record_stat('credits_earned', reward['credits'])
        self.player.inventory['research_data'] = self.player.inventory.get('research_data', 0) + reward['research_data']
        self.change_reputation(winner, REWARD_STANDING, f'Won the battle for {station.name}')
        self.gain_xp(BATTLE_XP)
        if side == 'attack':
            self.territory[station.system_id] = {'owner': record['attacker'], 'hold': ATTACK_HOLD}
            self.secure_territory(station)      # The new owner calms its territory, as after an unrest takeover.
            text = f'{station.name} falls to {FACTIONS[record["attacker"]]["name"]}! Its prices, terms and contracts change.'
        else:
            entry = self.territory[station.system_id]
            entry['hold'] = min(10, entry['hold'] + DEFENCE_HOLD)
            text = f'Offensive on {station.name} repelled: {FACTIONS[record["defender"]]["name"]} holds it.'
        self.play_sound('reward')
        self.end_offensive(side == 'attack', f'{text} You earn {reward["credits"]} credits, '
                                             f'{reward["research_data"]} research data and +{REWARD_STANDING} standing.',
                           GREEN if by_player else CYAN, f'{text.split("!")[0]}, with your help.' if side == 'attack'
                           else f'{text[:-1]}, with your help.')

    def tick_offensive(self):
        """Called on every jump: the clock runs down, and an unsettled battle is decided by the hold."""
        from game_data import ORANGE, YELLOW
        record = self.offensive()
        if record is None:
            return
        record['jumps_left'] -= 1
        if record['jumps_left'] > 0:
            if record['jumps_left'] == 2:
                self.notify(f'Battle for {self.system_name(record["station"])}: 2 jumps left.', 4, YELLOW)
            return
        station = next(s for s in self.systems if s.system_id == record['station'])
        entry = self.territory[station.system_id]
        from territory import CONTESTED_HOLD, TAKEOVER_HOLD
        if entry['hold'] <= CONTESTED_HOLD:
            self.territory[station.system_id] = {'owner': record['attacker'], 'hold': TAKEOVER_HOLD}
            self.secure_territory(station)
            self.end_offensive(True, f'Time is up: {FACTIONS[record["attacker"]]["name"]} has taken {station.name}. '
                                     'Its prices, terms and contracts change.', ORANGE)
        else:
            self.end_offensive(False, f'Time is up: {FACTIONS[record["defender"]]["name"]} held {station.name} '
                                      f'(hold {entry["hold"]}/10).', YELLOW)

    def offensive_station_changed(self, station):
        """Contracts or unrest handed the station over while an offensive was running."""
        from game_data import YELLOW
        record = self.offensive()
        if record is None or record['station'] != station.system_id:
            return
        owner = self.territory[station.system_id]['owner']
        self.end_offensive(owner == record['attacker'], f'The battle for {station.name} is over: '
                                                        f'{FACTIONS[owner]["name"]} now runs it.', YELLOW)

    # ------------------------------------------------------------------
    # Battle
    # ------------------------------------------------------------------
    def wave_tag(self, record):
        """Wave hostiles fight for the side opposite yours (the attacker before you choose)."""
        enemy_side = record['defender'] if record['side'] == 'attack' else record['attacker']
        return f'{FACTIONS[enemy_side]["short"]}-hired '

    def wave_hostiles(self):
        record = self.offensive()
        if record is None:
            return []
        tag = self.wave_tag(record)
        return [e for e in self.enemies if e.alive and e.name.startswith(tag)]

    def spawn_wave(self):
        from game_data import RED
        record = self.offensive()
        system = self.systems[self.current_system]
        rng = random.Random(f'{self.session_id}:battle:{record["station"]}:{self.contract_board["jumps"]}:{record["waves_done"]}')
        tag = self.wave_tag(record)
        count = 3 + system.difficulty // 2 + record['waves_done']
        heading = Vec2(1, 0).rotate(rng.uniform(0, 360))
        for i in range(count):
            spot = self.station_pos + heading.rotate(rng.uniform(-40, 40)) * rng.uniform(650, 850)
            spot.x = max(60, min(WORLD_W - 60, spot.x)); spot.y = max(60, min(WORLD_H - 60, spot.y))
            kind = self.vary_patrol(rng.choice(MERCENARIES), spot)
            self.spawn_enemy(kind, spot, max(1, system.difficulty), elite=False)
            self.enemies[-1].name = tag + ENEMY_STATS[kind]['name']
        record['wave_active'] = True
        self.notify(f'Battle for {system.name}: wave {record["waves_done"] + 1} of {WAVES} incoming '
                    f'({count} {tag.strip()} ships).', 4, RED)

    def update_offensive(self, dt):
        """Run the battle while you are in the station's system with a side chosen."""
        from game_data import CYAN
        record = self.offensive()
        if (record is None or record['side'] is None or self.docked or
                self.systems[self.current_system].system_id != record['station']):
            return
        if record['wave_active']:
            if self.wave_hostiles():
                return
            record['wave_active'] = False
            record['waves_done'] += 1
            if record['waves_done'] >= WAVES:
                record['waves_done'] = WAVES - 1     # Keeps the record valid until it is cleared.
                self.settle_offensive(True)
                return
            self.wave_lull = WAVE_DELAY
            self.notify(f'Wave cleared. {WAVES - record["waves_done"]} to go.', 3, CYAN)
            return
        self.wave_lull = max(0.0, getattr(self, 'wave_lull', 0.0) - dt)
        if self.wave_lull <= 0:
            self.spawn_wave()

    def choose_offensive_side(self, side):
        from game_data import CYAN
        record = self.offensive()
        if record is None or record['side'] is not None or side not in SIDES or not self.at_offensive_station():
            return False
        record['side'] = side
        faction = record['defender'] if side == 'defend' else record['attacker']
        self.notify(f'You fight for {FACTIONS[faction]["name"]}. Undock to meet the first wave.', 5, CYAN)
        return True

    def at_offensive_station(self):
        record = self.offensive()
        return (record is not None and self.at_fitting_station() and
                self.systems[self.current_system].system_id == record['station'])

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_offensive(self):
        if not self.at_offensive_station():
            self.notify('No battle at this station.', 2.5, (150, 165, 185))
            return
        self.open_menu('offensive')

    def offensive_line(self):
        """One line for the flight panel and travel screens, or ''."""
        record = self.offensive()
        if record is None:
            return ''
        name = self.system_name(record['station'])
        status = (f'wave {record["waves_done"] + 1}/{WAVES}' if record['side'] else 'choose a side at the station')
        return f'Battle for {name}: {record["jumps_left"]} jumps left, {status}'

    def menu_offensive(self):
        from game_data import GREEN
        from interface import CARD, CYAN, DIM, WHITE
        record = self.offensive()
        if record is None:
            self.page_panel('Battle', 'No battle is under way. Offensives begin when a station becomes contested.')
            self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
            return
        station = next(s for s in self.systems if s.system_id == record['station'])
        entry = self.territory[station.system_id]
        attacker, defender = FACTIONS[record['attacker']], FACTIONS[record['defender']]
        self.page_panel(f'Battle for {station.name}',
                        f'{attacker["name"]} attacks {defender["name"]} | hold {entry["hold"]}/10 | '
                        f'{record["jumps_left"]} jumps left')
        reward = self.offensive_reward(record)
        reward_text = (f'Win: {reward["credits"]} credits, {reward["research_data"]} research data, '
                       f'+{REWARD_STANDING} standing with your side.')
        cards = (('defend', f'Defend for {defender["name"]}',
                  f'Beat {WAVES} waves of {attacker["short"]}-hired raiders near the station. The station stays '
                  f'{defender["short"]} and its hold rises by {DEFENCE_HOLD}.'),
                 ('attack', f'Attack for {attacker["name"]}',
                  f'Beat {WAVES} waves of {defender["short"]}-hired raiders near the station. '
                  f'{attacker["name"]} takes the station over.'))
        for i, (side, title, body) in enumerate(cards):
            rect = pygame.Rect(76 + i * 572, 140, 550, 300)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            chosen = record['side'] == side
            self.text(title, rect.x + 16, rect.y + 12, 518, GREEN if chosen else WHITE)
            self.text(body, rect.x + 16, rect.y + 52, 518, DIM, self.small, 3)
            self.text(reward_text, rect.x + 16, rect.y + 140, 518, CYAN, self.small, 2)
            if record['side'] is None:
                self.button((rect.x + 16, rect.y + 234, 518, 48), f'Fight for {(defender if side == "defend" else attacker)["short"]}',
                            lambda s=side: self.choose_offensive_side(s), 'Your choice holds until the battle ends.')
            elif chosen:
                self.text(f'Your side. Waves cleared: {record["waves_done"]} of {WAVES}. '
                          + ('Undock to fight.' if not record['wave_active'] else 'A wave is waiting near the station.'),
                          rect.x + 16, rect.y + 226, 518, GREEN, self.small, 2)
        self.text('If nobody settles it, the station falls when its hold is still 3 or less at the deadline. '
                  'Contracts in its territory still move the hold. Your standing with the losing side does not drop.',
                  76, 458, 1122, DIM, self.small, 3)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)


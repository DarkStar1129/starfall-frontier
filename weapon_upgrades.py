"""Weapon upgrades: raise a weapon you own from Mk I to Mk V, then give it a specialty.

Each mark adds DAMAGE_STEP to the weapon's damage. A Mk V weapon can take one of SPECIALTIES;
choosing another later costs the same again. Work is done at a station (Weapon upgrades [U])
for credits, weapon parts and, for the later marks, research data and alien fragments.
Rarer weapons cost more credits, and faction standing discounts them like other station prices.

Saved with the ship as ``player.weapon_upgrades``: ``{weapon: {'mark': 2-5, 'specialty': key or ''}}``.
Weapons still at Mk I are absent. The marks belong to the weapon, so they apply on every hull;
New Game+ starts with new weapons. ``Player`` asks ``upgrade_factor`` for the resulting numbers.
"""
from __future__ import annotations

import copy

import pygame

from game_data import WEAPONS
from rendering import draw

MAX_MARK = 5
MARKS = ('', 'Mk I', 'Mk II', 'Mk III', 'Mk IV', 'Mk V')
DAMAGE_STEP = .05
# The price of reaching each mark.
MARK_COSTS = {
    2: {'credits': 800, 'weapon_parts': 4},
    3: {'credits': 1800, 'weapon_parts': 8},
    4: {'credits': 3500, 'weapon_parts': 12, 'research_data': 10},
    5: {'credits': 6000, 'weapon_parts': 16, 'research_data': 20},
}
SPECIALTY_COST = {'credits': 3000, 'weapon_parts': 6, 'alien_fragments': 3}
RARITY_PRICE = {'common': 1.0, 'uncommon': 1.15, 'rare': 1.3, 'epic': 1.5, 'legendary': 1.8}
# specialty: (name, effect, {number: factor}, extra ships a shot passes through)
SPECIALTIES = {
    'rapid': ('Rapid cycling', '20% shorter cooldown', {'cooldown': .80}, 0),
    'piercing': ('Overpenetrator', '+8% damage; hits one more ship behind', {'damage': 1.08}, 1),
    'reach': ('Long barrel', '+25% range, +15% shot speed', {'range': 1.25, 'speed': 1.15}, 0),
    'cold': ('Cold capacitors', '+8% damage, 40% less energy a shot', {'damage': 1.08, 'energy': .60}, 0),
}


def validate_upgrades(raw, owned):
    if not isinstance(raw, dict) or not set(raw) <= set(owned) & set(WEAPONS):
        raise ValueError('Invalid weapon upgrades.')
    for record in raw.values():
        if not isinstance(record, dict) or set(record) != {'mark', 'specialty'}:
            raise ValueError('Invalid weapon upgrade.')
        if type(record['mark']) is not int or not 2 <= record['mark'] <= MAX_MARK or type(record['specialty']) is not str:
            raise ValueError('Invalid weapon mark.')
        if record['specialty'] and (record['specialty'] not in SPECIALTIES or record['mark'] < MAX_MARK):
            raise ValueError('Invalid weapon specialty.')
    return copy.deepcopy(raw)


def weapon_mark(player, wid):
    return player.weapon_upgrades.get(wid, {}).get('mark', 1)


def weapon_specialty(player, wid):
    return player.weapon_upgrades.get(wid, {}).get('specialty', '')


def upgrade_factor(player, wid, number):
    """What a weapon's upgrades multiply 'damage', 'cooldown', 'energy', 'range' or 'speed' by."""
    factor = 1 + DAMAGE_STEP * (weapon_mark(player, wid) - 1) if number == 'damage' else 1
    key = weapon_specialty(player, wid)
    return factor * SPECIALTIES[key][2].get(number, 1) if key else factor


def extra_passes(player, wid):
    key = weapon_specialty(player, wid)
    return SPECIALTIES[key][3] if key else 0


def weapon_title(player, wid):
    """The weapon's name with its mark once upgraded: 'Railgun Mk III'."""
    mark = weapon_mark(player, wid)
    return WEAPONS[wid]['name'] + (f' {MARKS[mark]}' if mark > 1 else '')


def with_upgrade(player, wid, mark, specialty=''):
    """A stand-in for the ship with one weapon changed, for previews. Shares everything else."""
    other = copy.copy(player)
    other.weapon_upgrades = {**player.weapon_upgrades, wid: {'mark': mark, 'specialty': specialty}}
    return other


class WeaponUpgradesMixin:
    def upgradable_weapons(self):
        return [wid for wid in WEAPONS if wid in self.player.owned_weapons]

    def workshop_cost(self, wid, cost):
        price = round(cost['credits'] * RARITY_PRICE[WEAPONS[wid]['rarity']] / 10) * 10
        return {**cost, 'credits': self.station_price(price)}

    def upgrade_cost(self, wid):
        """The price of the next mark, or None at Mk V."""
        cost = MARK_COSTS.get(weapon_mark(self.player, wid) + 1)
        return self.workshop_cost(wid, cost) if cost else None

    def specialty_cost(self, wid):
        return self.workshop_cost(wid, SPECIALTY_COST)

    def pay_workshop(self, wid, cost):
        from game_data import RED
        if wid not in self.player.owned_weapons or not self.at_fitting_station():
            return False
        if self.rule_problem('factory'):
            self.notify(self.rule_problem('factory'), 4, RED)
            return False
        ready, missing = self.can_afford(cost)
        if not ready:
            self.notify(f'Still needed: {missing}.', 4, RED)
            return False
        return self.pay_cost(cost)

    def finish_workshop(self, wid, mark, specialty, message):
        from game_data import GREEN
        self.player.weapon_upgrades[wid] = {'mark': mark, 'specialty': specialty}
        self.play_sound('reward')
        if mark == 5 and not specialty:
            self.write_log('ship', f'Raised the {self.catalog["weapons"][wid]["name"]} to Mk V.')
        self.autosave('weapon upgraded')
        self.notify(message, 4, GREEN)
        self.ui_state = None
        return True

    def upgrade_weapon(self, wid):
        cost = self.upgrade_cost(wid)
        if cost is None or not self.pay_workshop(wid, cost):
            return False
        mark = weapon_mark(self.player, wid) + 1
        more = ' It can take a specialty now.' if mark == MAX_MARK else ''
        return self.finish_workshop(wid, mark, '', f"{WEAPONS[wid]['name']} is now {MARKS[mark]}.{more}")

    def request_specialty(self, wid, key):
        current = weapon_specialty(self.player, wid)
        if current and key != current:
            cost = self.specialty_cost(wid)
            self.ask('Replace this specialty?', f'{SPECIALTIES[key][0]} replaces {SPECIALTIES[current][0]} on your '
                     f"{WEAPONS[wid]['name']} for {self.cost_text(cost)}. Going back costs the same again.",
                     lambda: self.fit_specialty(wid, key))
        else:
            self.fit_specialty(wid, key)

    def fit_specialty(self, wid, key):
        if key not in SPECIALTIES or weapon_mark(self.player, wid) < MAX_MARK or weapon_specialty(self.player, wid) == key:
            return False
        if not self.pay_workshop(wid, self.specialty_cost(wid)):
            return False
        return self.finish_workshop(wid, MAX_MARK, key, f"{WEAPONS[wid]['name']}: {SPECIALTIES[key][0]} fitted.")

    @staticmethod
    def cost_text(cost):
        return ', '.join(f"{n:,} {k.replace('_', ' ')}" for k, n in cost.items())

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def open_weapon_upgrades(self):
        self.upgrade_return = self.state if self.state in ('station', 'weapon_select', 'equipment') else 'station'
        self.upgrade_choice = self.player.current_weapon()
        self.open_menu('weapon_upgrades')

    def choose_upgrade_weapon(self, wid):
        self.upgrade_choice = wid
        self.ui_state = None

    def menu_weapon_upgrades(self):
        from game_data import GREEN, YELLOW
        from interface import CARD, CYAN, DIM, EDGE, WHITE
        player = self.player
        self.page_panel('Weapon upgrades', f'{player.credits:,} credits | ' + ' | '.join(
            f"{self.material_balance(k):g} {k.replace('_', ' ')}" for k in ('weapon_parts', 'research_data', 'alien_fragments')))
        weapons = self.upgradable_weapons()
        wid = self.upgrade_choice if self.upgrade_choice in weapons else weapons[0]
        for i, key in enumerate(weapons):
            rect = pygame.Rect(76, 130 + i * 76, 300, 68)
            special = weapon_specialty(player, key)
            self.button(rect, '', lambda k=key: self.choose_upgrade_weapon(k), f"Upgrade the {WEAPONS[key]['name']}.", accent=key == wid)
            self.text(WEAPONS[key]['name'], rect.x + 12, rect.y + 7, 276, CYAN if key == wid else WHITE, self.small)
            self.text(MARKS[weapon_mark(player, key)] + (f' | {SPECIALTIES[special][0]}' if special else '')
                      + (' | fitted' if key in player.weapons and not special else ''), rect.x + 12, rect.y + 36, 276, DIM, self.small)

        mark, special, docked = weapon_mark(player, wid), weapon_specialty(player, wid), self.at_fitting_station() and not self.rule_on('factory')
        box = pygame.Rect(392, 130, 806, 204)
        draw.rect(self.screen, CARD, box, border_radius=10)
        self.text(weapon_title(player, wid), box.x + 16, box.y + 10, 440, CYAN)
        for step in range(MAX_MARK):
            pip = pygame.Rect(box.right - 166 + step * 30, box.y + 14, 20, 20)
            # Filled for marks reached, outlined for the rest: never colour alone.
            draw.rect(self.screen, YELLOW if step < mark else EDGE, pip, 0 if step < mark else 2, border_radius=3)
        after = with_upgrade(player, wid, mark + 1) if mark < MAX_MARK else player
        now_damage, new_damage = player.weapon_damage(wid), after.weapon_damage(wid)
        cooldown = player.weapon_cooldown(wid)
        lines = [f'Damage a shot: {now_damage:.1f}' + (f' -> {new_damage:.1f}' if mark < MAX_MARK else ''),
                 f'Damage a second: {now_damage / cooldown:.1f}' + (f' -> {new_damage / cooldown:.1f}' if mark < MAX_MARK else ''),
                 f'Cooldown: {cooldown:.2f} s', f'Energy a shot: {player.weapon_energy_cost(wid):.1f}',
                 f'Range: {player.weapon_range(wid):.0f} m', f'Shot speed: {player.projectile_speed(wid):.0f} m/s']
        for i, line in enumerate(lines):
            self.text(line, box.x + 16 + (i % 2) * 400, box.y + 44 + (i // 2) * 30, 380, GREEN if i < 2 and mark < MAX_MARK else WHITE, self.small)
        cost = self.upgrade_cost(wid)
        if cost:
            ready, missing = self.can_afford(cost)
            self.text(f'{MARKS[mark + 1]}: {self.cost_text(cost)}', box.x + 16, box.y + 140, 500, WHITE if ready else DIM, self.small, 2)
            self.button((box.right - 266, box.y + 142, 250, 48), f'Upgrade to {MARKS[mark + 1]}', lambda: self.upgrade_weapon(wid),
                        f'+{DAMAGE_STEP:.0%} base damage.' if ready else f'Still needed: {missing}.', enabled=ready and docked, accent=True)
        else:
            self.text('Highest mark. ' + (f'Specialty: {SPECIALTIES[special][0]}.' if special else 'Choose a specialty below.'),
                      box.x + 16, box.y + 146, 770, DIM, self.small)

        cost = self.specialty_cost(wid)
        ready, missing = self.can_afford(cost)
        self.text(f"Specialty (one, at {MARKS[MAX_MARK]}): {self.cost_text(cost)}", 392, 346, 806, WHITE, self.small)
        for i, (key, (name, effect, _, _)) in enumerate(SPECIALTIES.items()):
            rect = pygame.Rect(392 + (i % 2) * 410, 378 + (i // 2) * 110, 396, 102)
            draw.rect(self.screen, CARD, rect, border_radius=10)
            self.text(name, rect.x + 14, rect.y + 8, 250, GREEN if key == special else WHITE, self.small)
            self.text(effect, rect.x + 14, rect.y + 38, 250, DIM, self.small, 2)
            hint = ('This weapon already has it.' if key == special else f'Raise the weapon to {MARKS[MAX_MARK]} first.' if mark < MAX_MARK
                    else f'{name}: {effect}.' if ready else f'Still needed: {missing}.')
            self.button((rect.right - 116, rect.y + 28, 102, 44), 'Fitted' if key == special else 'Fit',
                        lambda k=key: self.request_specialty(wid, k), hint, enabled=mark == MAX_MARK and key != special and ready and docked)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        self.text(self.rule_problem('factory') or 'Upgrades stay with the weapon on every hull. Reserved mission materials are not used.', 306, 616, 890, DIM, self.small)

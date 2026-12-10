"""Station-local storage and computed mission material reservations."""
import copy
import math

import pygame
from rendering import draw
from fitting import cargo_usage
from interface import CARD, WHITE, DIM, CYAN, GREEN, YELLOW

MATERIALS = ('ore', 'scrap', 'weapon_parts', 'engine_parts', 'shield_parts',
             'research_data', 'alien_fragments')
MAX_STOCK = 10**12


def empty_hangars(systems):
    return {s.system_id: dict.fromkeys(MATERIALS, 0) for s in systems if s.has_station}


def validate_hangars(raw, systems):
    if not isinstance(raw, dict) or set(raw) != set(empty_hangars(systems)):
        raise ValueError('Missing or unknown station hangars.')
    for stock in raw.values():
        if not isinstance(stock, dict) or set(stock) != set(MATERIALS):
            raise ValueError('Invalid hangar materials.')
        if any(type(n) is not int or not 0 <= n <= MAX_STOCK for n in stock.values()):
            raise ValueError('Invalid hangar balance.')
    return copy.deepcopy(raw)


class LogisticsMixin:
    def reset_logistics_ui(self):
        self.transfer_quantity = 10
        self.cargo_source = 'ship'
        self.cargo_mode = 'sell'
        self.hangar_view = self.systems[self.current_system].system_id

    def local_hangar(self):
        if not self.at_fitting_station():
            return None
        return self.hangars[self.systems[self.current_system].system_id]

    def cargo_stock(self, source='ship'):
        if source == 'ship':
            return self.player.inventory
        if source == 'hangar':
            return self.local_hangar()
        return None

    def mission_reservations(self):
        """Reserve exactly the current requirement: home hangar, ship, other hangars.

        Recompute after every transfer, spend, sale or objective change; there is
        no second persistent ledger that could become stale or duplicate stock.
        """
        result = {'ship': {}, **{sid: {} for sid in self.hangars}}
        home = self.expedition['home']
        order = ([home] if home in self.hangars else []) + ['ship']
        order += sorted(sid for sid in self.hangars if sid != home)
        for key, required in self.expedition_cost().items():
            remaining = required
            for source in order:
                stock = self.player.inventory if source == 'ship' else self.hangars[source]
                count = min(remaining, math.floor(stock.get(key, 0)))
                result[source][key] = count
                remaining -= count
        return result

    def reserved_material(self, key, source='ship'):
        identity = self.systems[self.current_system].system_id if source == 'hangar' else source
        return self.mission_reservations().get(identity, {}).get(key, 0)

    def sellable_material(self, key, source='ship'):
        stock = self.cargo_stock(source)
        return max(0, math.floor(stock.get(key, 0)) - self.reserved_material(key, source)) if stock is not None else 0

    def material_balance(self, key, include_reserved=False):
        """Only the docked local hangar participates in purchases and research."""
        amount = math.floor(self.player.inventory.get(key, 0))
        if not include_reserved:
            amount -= self.reserved_material(key)
        stock = self.local_hangar()
        if stock is not None:
            amount += stock.get(key, 0)
            if not include_reserved:
                amount -= self.reserved_material(key, 'hangar')
        return amount

    def mission_material_total(self, key):
        # Used for objective routing/display; actual hand-in still requires home.
        return self.player.inventory.get(key, 0) + self.hangars.get(self.expedition['home'], {}).get(key, 0)

    def affordable_resources(self, cost, for_mission=False):
        missing = []
        for key, amount in cost.items():
            if type(amount) is not int or amount < 0:
                return False, 'Invalid resource cost.'
            have = self.player.credits if key == 'credits' else self.material_balance(key, for_mission)
            if have < amount:
                reserved = key != 'credits' and not for_mission and self.material_balance(key, True) > have
                missing.append(f'{amount - have:g} {key.replace("_", " ")}' + (' (mission reserve excluded)' if reserved else ''))
        return not missing, ', '.join(missing)

    def spend_resources(self, cost, for_mission=False):
        if not self.affordable_resources(cost, for_mission)[0]:
            return False
        stock = self.local_hangar()
        reserved = self.mission_reservations()['ship'] if not for_mission else {}
        # Validate the whole cost first, then spend from ship followed by hangar.
        for key, amount in cost.items():
            if key == 'credits':
                self.player.credits -= amount
            else:
                from_ship = min(amount, math.floor(self.player.inventory.get(key, 0)) - reserved.get(key, 0))
                self.player.inventory[key] = self.player.inventory.get(key, 0) - from_ship
                if amount > from_ship:
                    stock[key] -= amount - from_ship
        self.player.recalculate_stats()
        return True

    def transfer_limit(self, key, direction):
        stock = self.local_hangar()
        if stock is None or key not in MATERIALS:
            return 0
        if direction == 'deposit':
            return max(0, min(math.floor(self.player.inventory.get(key, 0)), MAX_STOCK - stock[key]))
        if direction == 'withdraw':
            free = max(0, math.floor(self.player.stats['cargo_max'] - self.player.cargo_used))
            return min(stock[key], free) if cargo_usage({key: 1}) else stock[key]
        return 0

    def transfer_amount(self, key, direction):
        limit = self.transfer_limit(key, direction)
        return limit if self.transfer_quantity == 'all' else min(limit, self.transfer_quantity)

    def transfer_material(self, key, amount, direction):
        if type(amount) is not int or amount <= 0 or amount > self.transfer_limit(key, direction):
            self.notify('Transfer unavailable: check docking, stock and free cargo space.', 4, YELLOW)
            return False
        stock = self.local_hangar()
        delta = amount if direction == 'deposit' else -amount
        stock[key] += delta
        self.player.inventory[key] = self.player.inventory.get(key, 0) - delta
        self.player.recalculate_stats()
        self.autosave('station hangar transfer')
        self.notify(('Stored ' if delta > 0 else 'Retrieved ') + f'{amount} {key.replace("_", " ")}.', 3, GREEN)
        return True

    def deposit_all_materials(self):
        stock = self.local_hangar()
        if stock is None:
            return False
        amounts = {k: self.transfer_limit(k, 'deposit') for k in MATERIALS}
        if not any(amounts.values()):
            return False
        for key, amount in amounts.items():
            stock[key] += amount
            self.player.inventory[key] = self.player.inventory.get(key, 0) - amount
        self.player.recalculate_stats()
        self.autosave('all materials stored')
        self.notify('Materials stored here. Mission reserves follow the materials.', 4, GREEN)
        return True

    def open_hangar(self):
        if not self.at_fitting_station():
            self.notify('Dock at a station to use its hangar.', 3, YELLOW)
            return False
        self.hangar_view = self.systems[self.current_system].system_id
        self.open_menu('hangar')
        return True

    def cycle_hangar_view(self):
        current = self.systems[self.current_system].system_id
        ids = [s.system_id for s in self.systems if s.has_station and
               (s.discovered or s.system_id == current or any(self.hangars[s.system_id].values()))]
        if ids:
            self.hangar_view = ids[(ids.index(self.hangar_view) + 1) % len(ids)] if self.hangar_view in ids else ids[0]

    def menu_hangar(self):
        current = self.systems[self.current_system].system_id
        sid = self.hangar_view if self.hangar_view in self.hangars else current
        system = next(s for s in self.systems if s.system_id == sid)
        local = sid == current and self.at_fitting_station()
        stock = self.hangars.get(sid, {})
        self.page_panel('Station hangar', f'{system.name} | Ship cargo {self.player.cargo_used:.0f}/{self.player.stats["cargo_max"]:.0f} | ' + ('Local storage' if local else 'Remote storage: view only'))
        self.text('Transfer:', 76, 142, 145, DIM, self.small)
        for i, quantity in enumerate((1, 10, 'all')):
            self.button((225+i*116, 132, 105, 36), str(quantity).title(), lambda q=quantity: setattr(self, 'transfer_quantity', q), accent=self.transfer_quantity == quantity)
        self.button((602, 132, 260, 36), 'View next station', self.cycle_hangar_view)
        self.button((882, 132, 316, 36), 'View local station', lambda: setattr(self, 'hangar_view', current))
        reserves = self.mission_reservations()
        for row, key in enumerate(MATERIALS):
            y = 181 + row * 55
            draw.rect(self.screen, CARD, (76, y, 1122, 49), border_radius=7)
            self.text(key.replace('_', ' ').title(), 90, y+13, 232, CYAN, self.small)
            self.text(f'Ship {self.player.inventory.get(key, 0):g} | Stored {stock.get(key, 0):g}', 333, y+5, 456, WHITE, self.small)
            ship_reserved = reserves['ship'].get(key, 0)
            here_reserved = reserves.get(sid, {}).get(key, 0)
            detail = f'Mission reserve: ship {ship_reserved:g} / here {here_reserved:g}' if ship_reserved or here_reserved else ('No cargo space used' if not cargo_usage({key: 1}) else 'Surplus available for sale / research')
            self.text(detail, 333, y+27, 456, YELLOW if ship_reserved or here_reserved else DIM, self.small)
            for x, direction, label in ((803, 'deposit', 'Store'), (1002, 'withdraw', 'Take')):
                count = self.transfer_amount(key, direction) if local else 0
                self.button((x, y+6, 180, 36), f'{label} {count}', lambda k=key, n=count, d=direction: self.transfer_material(k, n, d), enabled=local and count > 0)
        self.text('Mission hand-ins and research use ship + local storage. Remote stock must be collected.', 90, 573, 1100, DIM, self.small)
        self.button((76, 613, 215, 40), 'Back to station', self.back)
        self.button((313, 613, 280, 40), 'Store all materials', self.deposit_all_materials, enabled=local and any(self.transfer_limit(k, 'deposit') for k in MATERIALS))
        self.button((615, 613, 280, 40), 'Cargo exchange', lambda: self.open_menu('cargo'))
        self.button((917, 613, 280, 40), 'Mission journal', self.open_expedition)

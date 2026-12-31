"""Finite mining deposits, persistent salvage wrecks, extraction, and cargo sales."""
import hashlib
import math
import random
import uuid

import pygame
from finale_data import GATE_TAG
from rendering import draw
from mining_feedback import ExtractionFeedbackMixin, planned_yield
from fitting import fitted_items
from interface import CARD, DIM, CYAN, GREEN, YELLOW

RESOURCE_FIELDS = ('resource_id', 'resource_kind', 'resource_stock', 'resource_initial', 'resource_progress')
RESOURCE_TYPES = {'mining': 'Mineable Asteroid', 'salvage': 'Salvage Wreck'}
SELL_PRICES = {'ore': 8, 'scrap': 5, 'weapon_parts': 18, 'engine_parts': 16, 'shield_parts': 16}
TOOLS = {
    'mining_laser': dict(name='Mining Laser', price=120, power=12, cpu=14,
                         mining=dict(seconds=4.0, units=4, energy=6.0, reach=240),
                         desc='Mine 4 units / 4s, 6 energy / cycle. Range 240 m.'),
    'strip_miner': dict(name='Strip Miner', price=620, power=28, cpu=26,
                       mining=dict(seconds=3.0, units=6, energy=12.0, reach=280),
                       desc='Mine 6 units / 3s, 12 energy / cycle. Range 280 m.'),
    'salvage_cutter': dict(name='Salvage Cutter', price=100, power=12, cpu=16,
                         salvage=dict(seconds=4.0, units=3, energy=5.0, reach=220),
                         desc='Recover 3 units / 4s, 5 energy / cycle. Range 220 m.'),
}


def install_industry_data(modules):
    modules['utility'].update(TOOLS)
    modules['utility']['salvage_drone'].update(
        salvage=dict(seconds=3.0, units=4, energy=6.0, reach=300),
        desc='Loot attraction; salvage 4 units / 3s, 6 energy. Range 300 m.')
    modules['utility']['prospector_array'].update(
        salvage=dict(seconds=2.5, units=5, energy=6.0, reach=350),
        desc='Loot attraction, +25% scan; salvage 5 units / 2.5s at 350 m.')


def initialize_resource(poi, identity, kind, stock):
    poi.resource_id = identity
    poi.resource_kind = kind
    poi.resource_stock = dict(stock)
    poi.resource_initial = dict(stock)
    poi.resource_progress = 0.0
    poi.reward_hint = 'Ore for research or sale' if kind == 'mining' else 'Scrap and reusable components'
    return poi


def add_resource_sites(system, pois, factory):
    """Known starter deposits plus a hidden dense asteroid; never consume game RNG."""
    seed = int.from_bytes(hashlib.sha256(f'{system.system_id}:{system.seed}:resources'.encode()).digest()[:8], 'big')
    rng = random.Random(seed)
    component = ('weapon_parts', 'engine_parts', 'shield_parts')[system.seed % 3]
    plans = [('mining', 'Ferrite asteroid', {'ore': 48 + 8 * system.difficulty}, (2940, 3370), False),
             ('salvage', 'Abandoned industrial hulk', {'scrap': 18 + 2 * system.difficulty, component: 6}, (2240, 3110), False),
             ('mining', 'Dense ferrite asteroid', {'ore': 80 + 8 * system.difficulty}, (rng.randint(700, 4800), rng.randint(700, 4800)), True)]
    for index, (kind, name, stock, point, hidden) in enumerate(plans):
        identity = f'{system.system_id}:resource:{index}'
        if any(p.resource_id == identity for p in pois):
            continue
        point = pygame.Vector2(point)
        for _ in range(150):
            if point.distance_to((2800, 2800)) > 350 and all(point.distance_to(p.pos) > 230 for p in pois):
                break
            point = pygame.Vector2(rng.randint(700, 4800), rng.randint(700, 4800))
        poi = factory(RESOURCE_TYPES[kind], point, system.difficulty, system.faction, hidden=hidden, name=name)
        pois.append(initialize_resource(poi, identity, kind, stock))


def validate_resource_fields(poi, record, required=False):
    defaults = ('', '', {}, {}, 0.0)
    for field, default in zip(RESOURCE_FIELDS, defaults):
        if required and field not in record:
            raise ValueError('Missing resource-site metadata.')
        setattr(poi, field, record.get(field, default))
    identity, kind, stock, initial, progress = (getattr(poi, field) for field in RESOURCE_FIELDS)
    if not isinstance(identity, str) or not isinstance(kind, str) or not isinstance(stock, dict) or not isinstance(initial, dict):
        raise ValueError('Invalid resource-site metadata.')
    if type(progress) not in (int, float) or not math.isfinite(progress) or not 0 <= progress < 1:
        raise ValueError('Invalid extraction progress.')
    if not identity:
        if kind or stock or initial or progress or poi.type in RESOURCE_TYPES.values():
            raise ValueError('Resource site is missing its identity.')
        return
    if len(identity) > 150 or kind not in RESOURCE_TYPES or poi.type != RESOURCE_TYPES[kind] or poi.discovery_id or poi.boss_kind:
        raise ValueError('Invalid resource-site identity.')
    allowed = {'ore'} if kind == 'mining' else set(SELL_PRICES) - {'ore'}
    if not initial or set(stock) != set(initial) or not set(stock) <= allowed:
        raise ValueError('Invalid resource stock.')
    if any(type(initial[k]) is not int or not 1 <= initial[k] <= 1000 or type(stock[k]) is not int or not 0 <= stock[k] <= initial[k] for k in stock):
        raise ValueError('Invalid remaining resource balance.')
    depleted = not any(stock.values())
    if poi.resolved != depleted or (depleted and progress) or (progress and not poi.discovered):
        raise ValueError('Inconsistent resource depletion or progress.')


def validate_resource_systems(decoded):
    for sid, state in decoded.items():
        sites = [p for p in state['pois'] if p.resource_id]
        identities = [p.resource_id for p in sites]
        if len(identities) != len(set(identities)) or any(not identity.startswith(sid + ':') for identity in identities):
            raise ValueError('Duplicate or misplaced resource site.')
        if not {f'{sid}:resource:{i}' for i in range(3)} <= set(identities):
            raise ValueError('Missing system resource deposits.')


def resource_summary(poi):
    if poi.resolved:
        return 'Depleted / fully stripped'
    stock = ', '.join(f'{n} {key.replace("_", " ")}' for key, n in poi.resource_stock.items() if n)
    return ('Mining' if poi.resource_kind == 'mining' else 'Salvage') + ' | ' + stock


class IndustryMixin(ExtractionFeedbackMixin):
    def reset_industry(self):
        self.extraction_target = None
        self.reset_extraction_feedback()

    def resource_tool(self, kind):
        choices = [(item['name'], item[kind]) for item in fitted_items(self.player, self.catalog['modules']) if kind in item]
        if not choices: return None
        name, base = max(choices, key=lambda choice: choice[1]['units'] / choice[1]['seconds'])
        tool = dict(base)
        tool['seconds'] /= self.player.stats[kind+'_rate_mult']
        tool['energy'] *= self.player.stats[kind+'_energy_mult']
        return name, tool

    def extraction_problem(self, poi):
        if self.player.hull <= 0 or self.player.dead_timer > 0:
            return 'Ship disabled.'
        if self.docked:
            return 'Undock before extracting resources.'
        if poi not in self.pois or not poi.resource_id or not poi.discovered:
            return 'Select a known asteroid or salvage wreck.'
        gate = self.expedition_resource_problem(poi)
        if gate:
            return gate
        if poi.resolved:
            return 'This deposit is depleted or the wreck is fully stripped.'
        selected = self.resource_tool(poi.resource_kind)
        if not selected:
            return 'Fit a mining laser in a utility slot.' if poi.resource_kind == 'mining' else 'Fit a salvage cutter, salvage drone, or Prospector array.'
        _, tool = selected
        if self.player.pos.distance_to(poi.pos) > tool['reach']:
            return f'Approach within {tool["reach"]} m.'
        if self.player.vel.length() > 70:
            return 'Slow below 70 m/s to extract resources.'
        if self.player.time_since_hit < 1.0:
            return 'Incoming damage interrupted extraction.'
        if math.floor(self.player.stats['cargo_max'] - self.player.cargo_used) < 1:
            return 'Cargo full. Store or sell surplus at a station.'
        if self.player.energy <= 0:
            return 'Insufficient energy for extraction.'
        return ''

    def toggle_extraction(self, poi=None):
        if self.state != 'flight' or self.show_map:
            return False
        if self.extraction_target is not None:
            self.stop_extraction('Extraction stopped; partial progress retained.')
            return True
        if poi is None:
            contact = self.selected_contact()
            if contact and contact.kind == 'poi' and contact.obj.resource_id:
                poi = contact.obj
            else:
                nearby = [p for p in self.pois if p.resource_id and p.discovered and not p.resolved and p.pos.distance_to(self.player.pos) <= 350]
                poi = min(nearby, key=lambda p: p.pos.distance_to(self.player.pos)) if nearby else None
        if poi is None:
            key = pygame.key.name(self.settings['bindings']['Navigation']).upper()
            self.notify(f'Select an asteroid or wreck. [{key}] Contacts > Resources lists known deposits.', 4, YELLOW)
            return False
        problem = self.extraction_problem(poi)
        if problem:
            self.feedback_for(poi)['reason'] = problem
            self.notify(problem, 4, YELLOW)
            return False
        self.feedback_for(poi)['reason'] = ''
        if self.player.cargo_used < self.player.stats['cargo_max']*.9:
            self.extraction_feedback['cargo_warned'] = False
        self.cancel_maneuver(brake=True)
        self.extraction_target = poi
        self.target = ('poi', poi)
        self.notify('Mining started.' if poi.resource_kind == 'mining' else 'Salvaging started.', 2, CYAN)
        return True

    def stop_extraction(self, message=''):
        completed = self.extraction_target is not None and self.extraction_target.resolved
        if self.extraction_target is not None:
            self.feedback_for(self.extraction_target)['reason'] = message or 'Stopped. Partial cycle retained.'
        self.extraction_target = None
        if message:
            self.notify(message, 4, GREEN if completed else YELLOW)

    def update_industry(self, dt, firing=False):
        if self.state != 'flight' or self.show_map or self.extraction_target is None:
            return
        poi = self.extraction_target
        problem = 'Firing weapons interrupted extraction.' if firing else self.extraction_problem(poi)
        if problem:
            self.stop_extraction(problem)
            return
        _, tool = self.resource_tool(poi.resource_kind)
        # Stop precisely at a cycle or energy boundary; do not award unearned cycles.
        remaining = max(0, dt)
        while remaining > 1e-9 and self.extraction_target is not None:
            step = min(remaining, (1 - poi.resource_progress) * tool['seconds'], self.player.energy * tool['seconds'] / tool['energy'])
            self.player.energy = max(0, self.player.energy - step * tool['energy'] / tool['seconds'])
            poi.resource_progress += step / tool['seconds']
            remaining -= step
            if poi.resource_progress >= 1 - 1e-9:
                poi.resource_progress = 0.0
                capacity = math.floor(self.player.stats['cargo_max'] - self.player.cargo_used)
                recovered = planned_yield(poi.resource_stock, capacity, tool['units'])
                for key,count in recovered.items():
                    poi.resource_stock[key] -= count
                    self.player.inventory[key] = self.player.inventory.get(key, 0) + count
                self.player.recalculate_stats()
                self.play_sound("cycle")
                poi.resolved = not any(poi.resource_stock.values())
                self.record_extraction_yield(poi, recovered)
                self.record_stat('ore_mined', recovered.get('ore', 0))
                self.record_stat('salvage_recovered', sum(n for k, n in recovered.items() if k != 'ore'))
                if poi.resolved:
                    self.stop_extraction('Site depleted. All recoverable material collected.')
                    self.autosave('resource site depleted')
                    return
            if self.player.energy <= 1e-9:
                self.stop_extraction('Energy depleted; recharge before resuming.')
            elif self.player.cargo_used >= self.player.stats['cargo_max']:
                self.stop_extraction('Cargo full. Return to a station to store or sell surplus.')

    def spawn_salvage_wreck(self, enemy):
        self.salvage_wreck(enemy.pos, enemy.name.removeprefix(GATE_TAG), enemy.loot_table, enemy.boss)

    def salvage_wreck(self, pos, name, table, boss=False):
        component = 'shield_parts' if 'cult' in table else 'engine_parts' if 'drone' in table else 'weapon_parts'
        difficulty = self.systems[self.current_system].difficulty
        stock = {'scrap': 6 + difficulty * 2 + (12 if boss else 0), component: 2 + (4 if boss else 0)}
        self.create_resource('salvage', pos, name + ' wreck', stock)

    def create_resource(self, kind, pos, name, stock, identity=None):
        system = self.systems[self.current_system]
        identity = identity or f'{system.system_id}:wreck:{uuid.uuid4().hex}'
        if any(p.resource_id == identity for p in self.pois):
            return
        poi = self.resource_factory(RESOURCE_TYPES[kind], pos, system.difficulty, system.faction, name=name)
        self.pois.append(initialize_resource(poi, identity, kind, stock))
        return poi

    def add_encounter_resource(self, poi):
        kind = 'mining' if poi.type == 'Asteroid Field' else 'salvage' if poi.type in ('Abandoned Wreck', 'Derelict Station') else None
        if kind:
            stock = {'ore': 32 + poi.threat * 8} if kind == 'mining' else {'scrap': 14 + poi.threat * 2, 'engine_parts': 4}
            identity = f'{self.systems[self.current_system].system_id}:site:{self.pois.index(poi)}'
            self.create_resource(kind, poi.pos + pygame.Vector2(180, 0), poi.name + (' deposit' if kind == 'mining' else ' salvage'), stock, identity)

    def sell_cargo(self, key, amount, source='ship', allow_reserved=False, station_id=None):
        current = self.systems[self.current_system].system_id
        if not self.at_fitting_station() or key not in SELL_PRICES or type(amount) is not int or amount <= 0:
            return False
        if station_id is not None and station_id != current:
            self.notify('Station changed; review the sale again.', 3, YELLOW)
            return False
        stock = self.cargo_stock(source)
        if stock is None or stock.get(key, 0) < amount:
            self.notify('Cargo changed; select a quantity from the current balance.', 3, YELLOW)
            return False
        if not allow_reserved and amount > self.sellable_material(key, source):
            self.notify('Mission cargo protected. Sell surplus or explicitly confirm selling reserved material.', 5, YELLOW)
            return False
        stock[key] -= amount
        credits = amount * self.station_sell_price(key)
        self.player.credits += credits
        self.player.recalculate_stats()
        self.record_stat('cargo_sold', amount, check=False)
        self.record_stat('credits_earned', credits)
        self.autosave('cargo sold')
        self.notify(f'Sold {amount} {key.replace("_", " ")} for {credits} credits.', 3, GREEN)
        return True

    def request_sell_all(self, key, source='ship', reserved=False):
        if key not in SELL_PRICES or not self.at_fitting_station():
            return
        count = self.reserved_material(key, source) if reserved else self.sellable_material(key, source)
        stock = self.cargo_stock(source)
        if stock is None or type(count) is not int or count <= 0:
            return
        sid = self.systems[self.current_system].system_id
        location = 'ship' if source == 'ship' else 'local hangar'
        title = 'Sell mission reserve?' if reserved else 'Sell this material?'
        detail = f'Sell {count} {key.replace("_", " ")} from your {location} for {count * self.station_sell_price(key)} credits? '
        detail += ('These units are reserved for your story operation. You may need replacements before the hand-in. Protection remains on afterward.' if reserved else 'Mission reserves stay protected. These surplus materials can also be used for research.')
        self.ask(title, detail, lambda: self.sell_cargo(key, count, source, allow_reserved=reserved, station_id=sid))

    def menu_cargo(self):
        self.page_panel('Cargo exchange', f'Credits {self.player.credits} | Cargo {self.player.cargo_used:.0f}/{self.player.stats["cargo_max"]:.0f} | Mission reserves are protected.')
        for index, (source, label) in enumerate((('ship', 'Sell from ship'), ('hangar', 'Sell from hangar'), ('buy', 'Buy goods'))):
            selected = self.cargo_mode == 'buy' if source == 'buy' else self.cargo_mode == 'sell' and self.cargo_source == source
            self.button((76+index*250, 130, 240, 36), label, lambda s=source: self.select_cargo_tab(s), accent=selected)
        self.text(self.market_summary() + '.', 832, 130, 364, DIM, self.small, 2)
        if self.cargo_mode == 'buy':
            self.menu_buy_goods()
        else:
            self.menu_sell_rows()
        self.button((76, 613, 264, 40), 'Back to station', self.back)
        self.button((362, 613, 264, 40), 'Equipment bay', lambda: self.open_menu('equipment'))
        self.button((648, 613, 264, 40), 'Station hangar', self.open_hangar)
        self.button((934, 613, 264, 40), 'Black market', self.open_black_market)

    def select_cargo_tab(self, tab):
        if tab == 'buy':
            self.cargo_mode = 'buy'
        else:
            self.cargo_mode, self.cargo_source = 'sell', tab

    def menu_sell_rows(self):
        from market import demand_label
        stock = self.cargo_stock(self.cargo_source) or {}
        for row, key in enumerate(SELL_PRICES):
            price = self.station_sell_price(key)
            y = 181 + row * 75
            draw.rect(self.screen, CARD, (76, y, 1122, 67), border_radius=8)
            count = stock.get(key, 0)
            reserved = self.reserved_material(key, self.cargo_source)
            surplus = self.sellable_material(key, self.cargo_source)
            self.text(key.replace('_', ' ').title(), 92, y + 5, 355, CYAN, self.small)
            best, best_price = self.best_market(key)
            here = best.system_id == self.systems[self.current_system].system_id
            label = 'shortage' if self.shortage_at(key, self.systems[self.current_system].system_id) else demand_label(price, SELL_PRICES[key])
            self.text(f'{price} cr/u ({label})', 240, y + 5, 290, GREEN if price > SELL_PRICES[key] else DIM, self.small)
            self.text(f'{count:g} held | {reserved:g} reserved | ' + ('best known price' if here or best_price <= price else f'{best_price} at {best.name}'),
                      92, y + 35, 440, YELLOW if reserved else DIM, self.small)
            self.button((540, y + 13, 110, 40), f'Sell {min(10, surplus)}', lambda k=key, n=min(10, surplus), src=self.cargo_source: self.sell_cargo(k, n, src), enabled=surplus > 0 and self.at_fitting_station())
            label = ('Surplus' if reserved else 'Sell all') + f' / {surplus * price} cr'
            self.button((658, y + 13, 250, 40), label, lambda k=key, src=self.cargo_source: self.request_sell_all(k, src), enabled=surplus > 0 and self.at_fitting_station())
            self.button((927, y + 13, 250, 40), 'Sell reserved...', lambda k=key, src=self.cargo_source: self.request_sell_all(k, src, reserved=True), enabled=reserved > 0 and self.at_fitting_station())
        self.text('Reservations follow materials between your ship and hangars. Research also preserves them.', 90, 571, 1100, DIM, self.small)


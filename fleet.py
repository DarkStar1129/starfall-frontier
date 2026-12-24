"""Previewed, atomic station hull and specialist-build transactions."""
import copy

import pygame
from rendering import draw
from fitting import HULL_FITTING, capture_loadout, fitting_budget, fitting_errors, with_loadout
from fleet_data import HULL_ROLES, BUILDS
from ability_data import ABILITIES, HULL_ABILITIES
from interface import CARD, WHITE, DIM, CYAN, GREEN, YELLOW


class FleetMixin:
    def fleet_entries(self):
        return BUILDS if self.state == 'builds' else list(self.catalog['ships'])

    def select_fleet_entry(self, index):
        if 0 <= index < len(self.fleet_entries()):
            self.fleet_selection[self.state] = index
            self.ui_state = None

    def fleet_index(self):
        return self.fleet_selection.get(self.state, 0)

    def open_builds(self):
        hull = (list(self.catalog['ships'])[self.fleet_index()] if self.state == 'shipyard' else self.player.ship_id)
        self.fleet_return = self.state
        self.open_menu('builds')
        self.fleet_selection['builds'] = next(i for i, build in enumerate(BUILDS) if build['hull'] == hull)
        self.catalog_page = self.fleet_index() // 4

    def open_paint_here(self):
        """Paint the ship shown, or the one you fly if you do not own it."""
        sid = self.preview_fleet(self.state, self.fleet_index())[0].ship_id
        self.paint_return = self.state
        self.open_paint(sid)

    def fleet_rows(self):
        rows = []
        for index, entry in enumerate(self.fleet_entries()):
            sid = entry['hull'] if self.state == 'builds' else entry
            hull = self.catalog['ships'][sid]
            label = entry['name'] if self.state == 'builds' else hull['name']
            rows.append((label, HULL_ROLES[sid]['role'], lambda i=index: self.select_fleet_entry(i), hull['description']))
        return rows

    def preview_fleet(self, kind, index):
        entries = BUILDS if kind == 'builds' else list(self.catalog['ships'])
        if kind not in ('builds', 'shipyard') or type(index) is not int or not 0 <= index < len(entries):
            return None, ['Choose a valid hull or build.'], []
        entry = entries[index]
        sid = entry['hull'] if kind == 'builds' else entry
        hull = self.catalog['ships'][sid]
        candidate = with_loadout(self.player, entry['fit']) if kind == 'builds' else copy.deepcopy(self.player)
        candidate.ship_id = sid
        if kind == 'builds': candidate.selected_weapon = 0
        candidate.recalculate_stats()
        invoice = [(hull['name'], 0 if sid in self.player.owned_ships else self.station_price(hull['price']), '')]
        errors = []
        if kind == 'builds':
            available_modules = {key for _, key, _ in self.available_module_items()}
            pairs = list(candidate.modules.items()) + [('utility', key) for key in candidate.extra_utilities] + [('rig', key) for key in candidate.rigs]
            seen = set()
            for category, key in pairs + [('weapon', key) for key in candidate.weapons]:
                if not key or (category, key) in seen: continue
                seen.add((category, key))
                item = self.catalog['weapons'][key] if category == 'weapon' else self.catalog['modules'][category][key]
                available = self.weapon_unlock_visible(key) if category == 'weapon' else key in available_modules
                locked = ''
                if not available:
                    req = item.get('requires')
                    if req:
                        locked = 'Research ' + self.catalog['research'][req]['name'] + ' first.'
                    elif category == 'weapon':
                        locked = 'Unlock ' + item['name'] + ' through research or mission rewards first.'
                    else:
                        locked = 'Earn and fabricate ' + item['name'] + ' through discoveries first.'
                    errors.append(locked)
                invoice.append((item['name'], self.fitting_price(key, category), locked))
                (candidate.owned_weapons if category == 'weapon' else candidate.owned_modules).add(key)
        errors += fitting_errors(candidate, self.catalog['modules'], self.catalog['weapons'])
        if candidate.cargo_used > candidate.stats['cargo_max']:
            errors.append('Cargo will not fit. Store supplies in the station hangar first.')
        total = sum(cost for _, cost, _ in invoice)
        if total > self.player.credits: errors.append(f'Need {total-self.player.credits} more credits.')
        if len(self.passengers['aboard']) > self.berths(sid): errors.insert(0, f'This hull has only {self.berths(sid)} berths for your passengers.')
        if self.hull_captain(sid): errors.insert(0, f'Captain {self.hull_captain(sid)} is flying this hull. Recall it at Freighters [F].')
        if self.rule_problem('faithful') and candidate.ship_id != 'rustwing': errors.insert(0, self.rule_problem('faithful'))
        if not self.at_fitting_station(): errors.append('Dock at a station to buy or assemble ships.')
        return candidate, errors, invoice

    def apply_fleet(self, kind=None, index=None):
        kind = kind or self.state
        index = self.fleet_index() if index is None else index
        candidate, errors, invoice = self.preview_fleet(kind, index)
        if errors:
            self.notify(errors[0], 5, YELLOW)
            return False
        if candidate.ship_id == self.player.ship_id and capture_loadout(candidate) == capture_loadout(self.player):
            self.notify('This hull and fitting are already active.', 3, DIM)
            return False
        bought = candidate.ship_id not in self.player.owned_ships
        candidate.credits -= sum(cost for _, cost, _ in invoice)
        candidate.owned_ships.add(candidate.ship_id)
        # Replacing a fit preserves all owned gear, stock, damage, cooldowns and
        # custom presets. recalculate_stats only caps current health/energy.
        changed = candidate.ship_id != self.player.ship_id
        self.player = candidate
        self.link_pilot()
        self.ready_abilities()
        if bought:
            self.write_log('ship', f'Bought the {self.hull_name()}.')
        self.cancel_maneuver()
        self.stop_extraction()
        self.reset_fitting_ui(keep_fleet=True)
        self.autosave('specialist build assembled' if kind == 'builds' else 'ship hull changed')
        moves = ', '.join(f"{ABILITIES[key]['name']} [{self.ability_key_name(slot)}]" for slot, key in enumerate(HULL_ABILITIES[candidate.ship_id]))
        self.notify('Now flying ' + self.catalog['ships'][candidate.ship_id]['name'] + '. '
                    + (f'Special: {moves}.' if changed else 'Previous hull and gear remain owned.'), 6, GREEN)
        return True

    def draw_fleet(self):
        builds = self.state == 'builds'
        self.page_panel('Specialist builds' if builds else 'Shipyard',
                        f'Credits {self.player.credits} | 1-4: preview | N/B: page | Owned hulls and equipment cost nothing to reuse.')
        self.button((76, 128, 404, 38), 'Browse hulls' if builds else 'Specialist builds',
                    (lambda: self.open_menu('shipyard')) if builds else self.open_builds)
        self.text('Build recipes equip a complete fit.' if builds else 'Hull changes keep your current fit.', 504, 136, 440, DIM, self.small)
        self.button((960, 128, 238, 38), 'Paint shop', self.open_paint_here)
        entries = self.fleet_entries()
        self.catalog_page = max(0, min(self.catalog_page, (len(entries)-1)//4))
        selected = self.fleet_index()
        for row, entry in enumerate(entries[self.catalog_page*4:self.catalog_page*4+4]):
            index = self.catalog_page*4+row
            sid = entry['hull'] if builds else entry
            hull = self.catalog['ships'][sid]
            rect = pygame.Rect(76, 182+row*96, 404, 86)
            self.button(rect, '', lambda i=index: self.select_fleet_entry(i), hull['description'], accent=selected==index)
            self.text(f"{row+1}. {entry['name'] if builds else hull['name']}", 89, rect.y+7, 300, WHITE, self.small, 2)
            self.screen.blit(self.assets.livery.sprite(sid, (64, 64)), (410, rect.y+11))
            status = 'Current hull' if sid == self.player.ship_id else 'Freighter' if self.hull_captain(sid) else 'Hull owned' if sid in self.player.owned_ships else f"Hull {hull['price']} cr"
            self.text(HULL_ROLES[sid]['role']+' / '+status, 89, rect.y+58, 300, CYAN, self.small)
        self.button((76, 578, 115, 30), 'Prev', lambda: self.change_page(-1), enabled=self.catalog_page>0)
        self.text(f'{self.catalog_page+1}/{(len(entries)+3)//4}', 208, 580, 90, DIM, self.small)
        self.button((312, 578, 168, 30), 'Next page', lambda: self.change_page(1), enabled=(self.catalog_page+1)*4<len(entries))
        candidate, errors, invoice = self.preview_fleet(self.state, selected)
        entry = entries[selected]
        sid = candidate.ship_id
        hull = self.catalog['ships'][sid]
        draw.rect(self.screen, CARD, (500, 182, 698, 372), border_radius=8)
        self.text(hull['name'], 515, 190, 574, CYAN, self.font, 2)
        self.screen.blit(self.assets.livery.sprite(sid, (64, 64)), (1122, 184))
        self.button((515, 252, 220, 34), 'Role and stats', lambda: setattr(self, 'fleet_tab', 'stats'), accent=self.fleet_tab=='stats')
        self.button((743, 252, 160, 34), 'Ability', lambda: setattr(self, 'fleet_tab', 'ability'), accent=self.fleet_tab=='ability')
        self.button((911, 252, 271, 34), 'Equipment and cost', lambda: setattr(self, 'fleet_tab', 'equipment'), accent=self.fleet_tab=='equipment')
        if self.fleet_tab == 'equipment':
            if not builds:
                self.text('Your existing fitting transfers to the selected hull.', 515, 294, 660, DIM, self.small, 2)
                y = 350
            else: y = 292
            for name, cost, locked in invoice:
                self.text(name, 515, y, 490, WHITE, self.small)
                self.text('LOCKED' if locked else f'{cost} cr' if cost else 'Owned', 1030, y, 150, YELLOW if locked else GREEN, self.small)
                if pygame.Rect(515,y,660,24).collidepoint(self.mouse_position()): self.hover_help = locked or f'{name}: {cost} credits.'
                y += 24
            if not builds:
                self.text('Use Specialist builds to replace the full fitting, or adjust slots in Equipment.', 515, 401, 655, DIM, self.small, 3)
                self.button((515, 496, 667, 40), 'Open fitting', lambda: self.open_menu('equipment'))
        elif self.fleet_tab == 'ability':
            for slot, key in enumerate(HULL_ABILITIES[sid]):
                data, y = ABILITIES[key], 296 + slot * 124
                self.text(f"{data['name']} [{self.ability_key_name(slot)}]", 515, y, 660, CYAN)
                self.text(data['text'], 515, y + 30, 660, WHITE, self.small, 3)
                self.text(f"{data['energy']} energy. Ready again after {data['wait']} s, or when you dock.", 515, y + 90, 660, DIM, self.small)
        else:
            self.text(HULL_ROLES[sid]['text'], 515, 294, 660, CYAN, self.small, 2)
            self.text(entry['purpose'] if builds else hull['description'], 515, 346, 660, DIM, self.small, 2)
            a, b = self.player.stats, candidate.stats
            lines = [f"Hull {a['hull_max']:.0f} > {b['hull_max']:.0f} | Shield {a['shield_max']:.0f} > {b['shield_max']:.0f} | Energy {b['energy_max']:.0f}",
                     f"Speed {a['speed']:.0f} > {b['speed']:.0f} | Cargo {a['cargo_max']:.0f} > {b['cargo_max']:.0f} | Scan {b['scan_range']:.0f} m"]
            budget = fitting_budget(candidate, self.catalog['modules'], self.catalog['weapons'])
            fit = HULL_FITTING[sid]
            lines.append(f"Power {budget['power'][0]}/{budget['power'][1]} | CPU {budget['cpu'][0]}/{budget['cpu'][1]} | Utilities {fit['utilities']} / rigs {fit['rigs']}")
            lines.append(f"Mining x{b['mining_rate_mult']:.2f} | Salvage x{b['salvage_rate_mult']:.2f} | Scan cycle {4*b['scan_cooldown_mult']:.2f}s")
            wid = candidate.current_weapon()
            lines.append(f"Selected shot {candidate.weapon_damage(wid):.1f} damage / {candidate.weapon_energy_cost(wid):.1f} energy")
            lines.append('Current health is retained; repair at the station.')
            for row, line in enumerate(lines): self.text(line, 515, 404+row*24, 660, DIM, self.small)
        total = sum(cost for _, cost, _ in invoice)
        self.text(errors[0] if errors else 'Ready. Existing gear and saved loadouts stay owned.', 515, 564, 660, YELLOW if errors else GREEN, self.small, 2)
        self.button((76, 615, 404, 36), 'Back', self.back)
        self.button((500, 615, 698, 36), ('Assemble build' if builds else 'Buy / board hull')+f' / {total} cr',
                    self.apply_fleet, enabled=not errors and (sid != self.player.ship_id or capture_loadout(candidate)!=capture_loadout(self.player)), accent=True)

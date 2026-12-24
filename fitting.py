"""Ship fitting budgets, equipment tradeoffs, previews, and per-hull loadouts."""
import copy

import pygame
from pilot_skills import apply_skills
from rendering import draw
from fleet_data import HULL_ROLES, NEW_HULL_FITTING, BUILDS
from interface import PANEL, CARD, WHITE, DIM, CYAN, GREEN, YELLOW, RED

HULL_FITTING = {
    'rustwing': dict(power=110,cpu=115,utilities=2,rigs=1),
    'viper': dict(power=105,cpu=110,utilities=2,rigs=1),
    'mule': dict(power=110,cpu=115,utilities=2,rigs=2),
    'bulwark': dict(power=145,cpu=110,utilities=2,rigs=2),
    'horizon': dict(power=115,cpu=155,utilities=3,rigs=2),
}
HULL_FITTING.update(NEW_HULL_FITTING)
PRESET_NAMES=('Combat','Exploration','Salvage')
FIT_FIELDS=('modules','extra_utilities','rigs','weapons')
WEAPON_COSTS={'pulse_laser':(5,8),'kinetic_cannon':(8,6),'missile_rack':(10,10),
              'plasma_launcher':(10,14),'railgun':(12,14),'void_lance':(15,18)}
MODULE_COSTS={
    'ion_thruster':(8,4),'efficient_thruster':(10,6),'afterburner':(14,8),'micro_warp':(20,12),'echo_drive':(18,10),
    'civilian_shield':(8,4),'capacitor_shield':(14,8),'fast_recharge':(14,10),'phase_shield':(20,15),'lattice_shield':(18,12),
    'basic_scanner':(0,0),'long_range_scanner':(5,14),'salvage_drone':(8,18),'targeting_computer':(8,20),
    'repair_nanobots':(8,22),'survey_array':(7,25),'prospector_array':(9,25),
}
NEW_UTILITIES={
    'capacitor_support':dict(name='Capacitor Support Unit',price=380,power=18,cpu=18,energy_bonus=20,energy_regen=6,shield_regen=-3,
                             desc='+20 energy, +6 energy/s; -3 shield recharge/s.'),
    'shield_support':dict(name='Shield Support Unit',price=420,power=22,cpu=18,shield_regen=7,energy_regen=-5,
                         desc='+7 shield recharge/s; -5 energy recharge/s.'),
}
RIGS={
    'cargo_rig':dict(name='Expanded Cargo Rig',price=300,power=8,cpu=8,cargo_bonus=180,speed_penalty=.10,
                    desc='+180 cargo capacity; -10% base speed.'),
    'armor_rig':dict(name='Reinforced Armor Rig',price=450,power=20,cpu=8,hull_bonus=90,speed_penalty=.15,
                    desc='+90 hull capacity; -15% base speed.'),
    'capacitor_rig':dict(name='Capacitor Reservoir Rig',price=500,power=25,cpu=12,energy_bonus=70,energy_regen=8,speed_penalty=.08,
                        desc='+70 energy, +8 energy/s; -8% base speed.'),
    'weapon_rig':dict(name='Weapon Overcharger Rig',price=650,power=45,cpu=20,damage_mult=1.20,energy_cost_bonus=.40,
                     desc='+20% weapon damage; +40% weapon energy cost.'),
    'reactor_rig':dict(name='Auxiliary Reactor Rig',price=550,power=0,cpu=25,power_bonus=35,energy_regen=-4,
                      desc='+35 power capacity; -4 energy recharge/s.'),
    'processor_rig':dict(name='Co-Processor Rig',price=500,power=12,cpu=0,cpu_bonus=35,speed_penalty=.05,
                        desc='+35 CPU capacity; -5% base speed.'),
}


def install_fitting_data(modules,weapons):
    for category in modules.values():
        for key,item in category.items():
            item['power'],item['cpu']=MODULE_COSTS[key]
    modules['utility'].update(NEW_UTILITIES)
    modules['rig']=dict(RIGS)
    for key,(power,cpu) in WEAPON_COSTS.items():
        weapons[key]['power']=power;weapons[key]['cpu']=cpu


def fitted_items(player,modules):
    pairs=[(cat,key) for cat,key in player.modules.items()]
    pairs += [('utility',key) for key in player.extra_utilities]
    pairs += [('rig',key) for key in player.rigs]
    return [modules[cat][key] for cat,key in pairs if key]


def cargo_usage(inventory):
    return sum(value for key,value in inventory.items() if key not in ('research_data','alien_fragments','credits') and not key.endswith('blueprint'))


def calculate_stats(player,ships,modules):
    ship=ships[player.ship_id];items=fitted_items(player,modules)
    role=HULL_ROLES[player.ship_id]
    factor=lambda key:role.get(key,1)*(1+sum(item.get(key,1)-1 for item in items))
    add=lambda key:sum(item.get(key,0) for item in items)
    engine=modules['engine'][player.modules['engine']]
    speed=engine.get('speed_mult',1)*(1.05 if 'efficient_thrusters' in player.unlocked_research else 1)
    speed*=max(.25,1-add('speed_penalty'))
    effects=getattr(player,'effects',{})      # What running abilities and arena upgrades multiply (abilities.py, arena.py).
    speed*=effects.get('speed',1)
    cargo=(100 if 'expanded_cargo' in player.unlocked_research else 0)+(180 if 'advanced_cargo' in player.unlocked_research else 0)
    scanner=max((item.get('scan_mult',1) for item in items),default=1)
    stats = {
        'hull_max':float(ship['hull']+add('hull_bonus')),
        'shield_max':float(ship['shield']+add('shield_bonus')),
        'energy_max':float(ship['energy']+add('energy_bonus')),
        'speed':float(ship['speed']*speed),'cargo_max':float(ship['cargo']+cargo+add('cargo_bonus')),
        'scan_range':float(640*scanner*role.get('scan_mult',1)),
        'shield_regen':float(max(0,12+add('shield_regen'))),
        'energy_regen':float(max(0,26+add('energy_regen'))),
        'damage_mult':factor('damage_mult')*effects.get('damage',1),
        'weapon_energy_mult':(1+add('energy_cost_bonus'))*effects.get('cost',1),
    }
    for key in ('energy_damage_mult','kinetic_damage_mult','missile_damage_mult','missile_speed_mult',
                'mining_rate_mult','salvage_rate_mult','mining_energy_mult','salvage_energy_mult','scan_cooldown_mult'):
        stats[key]=factor(key)
    for key in ('hull_max','shield_max','energy_max','shield_regen','energy_regen'):
        stats[key]*=effects.get(key,1)
    return apply_skills(stats,getattr(player,'skills',{}))


def fitting_budget(player,modules,weapons):
    hull=HULL_FITTING[player.ship_id];items=fitted_items(player,modules)
    all_items=items+[weapons[key] for key in player.weapons]
    return {key:(sum(item.get(key,0) for item in all_items),hull[key]+sum(item.get(key+'_bonus',0) for item in items)) for key in ('power','cpu')}


def validate_fitting_shape(player,modules,weapons):
    if player.ship_id not in HULL_FITTING or not isinstance(player.modules,dict) or set(player.modules)!={'engine','shield','utility'}:
        raise ValueError('Invalid core fitting slots.')
    for category,key in player.modules.items():
        if type(key) is not str or (not key and category!='utility') or (key and key not in modules[category]):
            raise ValueError('Unknown module in fitting.')
    for field,category in (('extra_utilities','utility'),('rigs','rig')):
        values=getattr(player,field)
        if not isinstance(values,list) or len(values)!=2 or any(type(key) is not str or (key and key not in modules[category]) for key in values):
            raise ValueError('Invalid additional fitting slots.')
    if not isinstance(player.weapons,list) or len(player.weapons)!=3 or any(type(key) is not str or key not in weapons for key in player.weapons):
        raise ValueError('Invalid weapon hardpoints.')
    known={key for category in modules.values() for key in category}
    if not player.owned_modules<=known:
        raise ValueError('Unknown owned module.')


def fitting_errors(player,modules,weapons,ownership=True):
    errors=[];hull=HULL_FITTING[player.ship_id]
    utilities=[player.modules['utility']]+player.extra_utilities
    for values,capacity,label in ((utilities,hull['utilities'],'Utility'),(player.rigs,hull['rigs'],'Rig')):
        if any(values[capacity:]):errors.append(f'{label} slot is unavailable on this hull.')
        occupied=[key for key in values if key]
        if len(occupied)!=len(set(occupied)):errors.append(f'Duplicate {label.lower()} modules are not allowed.')
    if ownership:
        installed=set(player.modules.values())|set(player.extra_utilities)|set(player.rigs)
        if not (installed-{''})<=player.owned_modules:errors.append('A fitted module is not owned.')
        if not set(player.weapons)<=player.owned_weapons:errors.append('A fitted weapon is not owned.')
    for label,(used,total) in fitting_budget(player,modules,weapons).items():
        if used>total:errors.append(f'{label.upper()} exceeded: {used}/{total}.')
    return errors


def capture_loadout(player):
    return {field:copy.deepcopy(getattr(player,field)) for field in FIT_FIELDS}


def with_loadout(player,record):
    if not isinstance(record,dict) or set(record)!=set(FIT_FIELDS):
        raise ValueError('Invalid saved loadout.')
    candidate=copy.deepcopy(player)
    for field in FIT_FIELDS:setattr(candidate,field,copy.deepcopy(record[field]))
    return candidate


def validate_presets(raw,player,modules,weapons):
    if not isinstance(raw,dict) or not set(raw)<=set(HULL_FITTING):raise ValueError('Invalid saved-loadout collection.')
    for ship,slots in raw.items():
        if ship not in player.owned_ships or not isinstance(slots,list) or len(slots)!=3:raise ValueError('Invalid hull loadouts.')
        for record in slots:
            if record is None:continue
            candidate=with_loadout(player,record);candidate.ship_id=ship
            validate_fitting_shape(candidate,modules,weapons)
            if fitting_errors(candidate,modules,weapons):raise ValueError('Invalid stored ship fitting.')
    return copy.deepcopy(raw)


class FittingMixin:
    def reset_fitting_ui(self, keep_fleet=False):
        if not keep_fleet:
            self.fleet_selection={"shipyard":list(self.catalog['ships']).index(self.player.ship_id),
                                  "builds":next(i for i,b in enumerate(BUILDS) if b['hull']==self.player.ship_id)}
            self.fleet_tab="stats"
            self.fleet_return="shipyard"
        self.fitting_slot=('engine',0)
        self.fitting_page=0
        self.fitting_choice=None
        self.fitting_return='equipment'

    def at_fitting_station(self):
        return self.docked and self.systems[self.current_system].has_station and self.player.pos.distance_to(self.station_pos)<250

    def fitting_category(self):
        return 'weapon' if self.state=='weapon_select' else self.fitting_slot[0]

    def fitting_slot_value(self,player=None):
        player=player or self.player;category,index=self.fitting_slot
        if self.state=='weapon_select':return player.weapons[player.selected_weapon]
        if category=='utility':return ([player.modules['utility']]+player.extra_utilities)[index]
        if category=='rig':return player.rigs[index]
        return player.modules[category]

    def choose_fitting_slot(self,category,index):
        if category=='weapon':self.player.selected_weapon=index
        else:self.fitting_slot=(category,index)
        self.fitting_page=0;self.fitting_choice=None;self.ui_state=None

    def fitting_choices(self):
        category=self.fitting_category()
        if category=='weapon':return [(key,dict(self.catalog['weapons'][key],name=self.player.weapon_title(key))) for key in self.available_weapons()]
        items=[(key,data) for cat,key,data in self.available_module_items() if cat==category]
        if category in ('utility','rig'):items.insert(0,('',dict(name='Empty slot',desc='Remove the module; it stays in your owned equipment.',power=0,cpu=0,price=0)))
        return items

    def select_fitting_choice(self,index):
        choices=self.fitting_choices()
        if 0<=index<len(choices):self.fitting_choice=choices[index][0];self.ui_state=None

    def fitting_price(self,key,category):
        if not key:return 0
        owned=self.player.owned_weapons if category=='weapon' else self.player.owned_modules
        if key in owned:return 0
        base = {'plasma_launcher':680,'railgun':1050,'void_lance':0}.get(key,0) if category=='weapon' else self.catalog['modules'][category][key].get('price',0)
        return self.station_price(base)

    def preview_fitting(self,key=None,category=None,index=None):
        key=self.fitting_choice if key is None else key
        if key is None:return None,[],0
        category=category or self.fitting_category()
        index=(self.player.selected_weapon if category=='weapon' else self.fitting_slot[1]) if index is None else index
        candidate=copy.deepcopy(self.player)
        if category=='weapon':candidate.weapons[index]=key
        elif category=='utility':
            if index==0:candidate.modules['utility']=key
            else:candidate.extra_utilities[index-1]=key
        elif category=='rig':candidate.rigs[index]=key
        else:candidate.modules[category]=key
        candidate.recalculate_stats()
        errors=fitting_errors(candidate,self.catalog['modules'],self.catalog['weapons'],ownership=False)
        if candidate.stats['cargo_max']<self.player.stats['cargo_max'] and candidate.cargo_used>candidate.stats['cargo_max']:
            errors.append('Cargo will not fit. Spend materials or keep more cargo capacity.')
        cost=self.fitting_price(key,category)
        if self.player.credits<cost:errors.append(f'Need {cost-self.player.credits} more credits.')
        if not self.at_fitting_station():errors.append('Dock at a station to change fittings.')
        return candidate,errors,cost

    def apply_fitting(self,key=None,category=None,index=None):
        key=self.fitting_choice if key is None else key
        category=category or self.fitting_category()
        if key is None:return False
        # Availability is checked again at commit, so hidden blueprints cannot be bypassed.
        available=self.available_weapons() if category=='weapon' else [mid for cat,mid,_ in self.available_module_items() if cat==category]+([''] if category in ('utility','rig') else [])
        if key not in available:return False
        candidate,errors,cost=self.preview_fitting(key,category,index)
        if errors:
            self.notify(errors[0],4,YELLOW);return False
        if capture_loadout(candidate)==capture_loadout(self.player):return False
        candidate.credits-=cost
        if key:(candidate.owned_weapons if category=='weapon' else candidate.owned_modules).add(key)
        self.player=candidate
        self.autosave('ship fitting changed')
        self.notify('Fitting applied. Replaced equipment remains owned.',4,GREEN)
        self.fitting_choice=None;self.ui_state=None
        return True

    def open_loadouts(self):
        self.fitting_return=self.state
        self.open_menu('loadouts')

    def store_loadout(self,index):
        if not 0<=index<3 or not self.at_fitting_station():return False
        slots=self.loadout_presets.setdefault(self.player.ship_id,[None,None,None])
        def commit():
            slots[index]=capture_loadout(self.player)
            self.autosave('loadout stored')
            self.notify(f'{PRESET_NAMES[index]} loadout saved for this hull.',4,GREEN)
        if slots[index] is not None:
            self.ask('Replace saved loadout?',f'Replace the {PRESET_NAMES[index]} fitting for this hull with your current equipment?',commit)
        else:commit()
        return True

    def apply_loadout(self,index):
        slots=self.loadout_presets.get(self.player.ship_id,[None,None,None])
        if not 0<=index<3 or slots[index] is None or not self.at_fitting_station():return False
        candidate=with_loadout(self.player,slots[index]);candidate.recalculate_stats()
        errors=fitting_errors(candidate,self.catalog['modules'],self.catalog['weapons'])
        if candidate.stats['cargo_max']<self.player.stats['cargo_max'] and candidate.cargo_used>candidate.stats['cargo_max']:
            errors.append('Stored fit has too little cargo capacity for your current materials.')
        if errors:self.notify(errors[0],4,YELLOW);return False
        self.player=candidate
        self.autosave('saved loadout applied')
        self.notify(f'{PRESET_NAMES[index]} loadout applied.',4,GREEN)
        return True

    def draw_fitting(self):
        weapon_mode=self.state=='weapon_select'
        if not weapon_mode and self.fitting_slot[0]=='weapon':self.fitting_slot=('engine',0)
        self.page_panel('Ship fitting',f"{self.catalog['ships'][self.player.ship_id]['name']} | Credits {self.player.credits} | Select a slot, preview equipment, then Apply.")
        for rect,label,action in (
            ((76,124,266,42),'Modules [E]',lambda:self.open_menu('equipment')),
            ((358,124,266,42),'Weapons [W]',lambda:self.open_menu('weapon_select')),
            ((640,124,266,42),'Saved loadouts',self.open_loadouts),
            ((922,124,276,42),'Fabrication',lambda:(self.open_journal(),setattr(self,'journal_tab','Blueprints')))):
            self.button(rect,label,action)
        hull=HULL_FITTING[self.player.ship_id]
        slots=([('weapon',i) for i in range(3)] if weapon_mode else
               [('engine',0),('shield',0)]+[('utility',i) for i in range(3)]+[('rig',i) for i in range(2)])
        for row,(category,index) in enumerate(slots):
            enabled=category not in ('utility','rig') or index<hull['utilities' if category=='utility' else 'rigs']
            key=(self.player.weapons[index] if category=='weapon' else
                 ([self.player.modules['utility']]+self.player.extra_utilities)[index] if category=='utility' else
                 self.player.rigs[index] if category=='rig' else self.player.modules[category])
            item=self.catalog['weapons'].get(key,{}) if category=='weapon' else self.catalog['modules'][category].get(key,{})
            if category=='weapon':item=dict(item,name=self.player.weapon_title(key))
            name=item.get('name','Empty') if enabled else 'Unavailable on this hull'
            rect=pygame.Rect(76,182+row*56,268,50)
            selected=(index==self.player.selected_weapon) if weapon_mode else (category,index)==self.fitting_slot
            self.button(rect,'',lambda c=category,i=index:self.choose_fitting_slot(c,i),name,enabled=enabled,accent=selected)
            self.text(category.title()+(f' {index+1}' if category in ('utility','rig','weapon') else ''),rect.x+10,rect.y+1,248,CYAN if selected else WHITE,self.small)
            self.text(name,rect.x+10,rect.y+25,248,DIM,self.small)
        if weapon_mode:
            self.text('All three fitted weapons use power and CPU. Only the selected weapon fires.',86,388,245,DIM,self.small,5)
            self.button((76,545,268,42),'Upgrades [U]',self.open_weapon_upgrades,'Raise a weapon to Mk V and give it a specialty.')
        choices=self.fitting_choices()
        self.fitting_page=max(0,min(self.fitting_page,max(0,(len(choices)-1)//4)))
        current=self.fitting_slot_value()
        for row,(key,item) in enumerate(choices[self.fitting_page*4:self.fitting_page*4+4]):
            rect=pygame.Rect(358,182+row*93,426,85)
            absolute=self.fitting_page*4+row
            self.button(rect,'',lambda idx=absolute:self.select_fitting_choice(idx),item.get('desc',item['name']),accent=key==self.fitting_choice)
            self.text(f'{row+1}. {item["name"]}',rect.x+12,rect.y+9,402,WHITE,self.small)
            price=self.fitting_price(key,self.fitting_category())
            status='FITTED' if key==current else f'{price} credits' if price else 'Boss trophy' if item.get('requires_trophy') else 'Owned' if key else 'Unfit'
            self.text(f"Power {item.get('power',0)} | CPU {item.get('cpu',0)} | {status}",rect.x+12,rect.y+44,402,CYAN,self.small)
        self.button((358,565,122,34),'Prev',lambda:self.change_page(-1),enabled=self.fitting_page>0)
        self.text(f'{self.fitting_page+1}/{max(1,(len(choices)+3)//4)}',488,571,64,DIM,self.small)
        self.button((560,565,224,34),'Next page',lambda:self.change_page(1),enabled=(self.fitting_page+1)*4<len(choices))
        candidate,errors,cost=self.preview_fitting()
        self.draw_fit_comparison(candidate,errors)
        self.button((76,612,268,38),'Back',self.back)
        self.text('1-4: preview | N/B: page',358,619,426,DIM,self.small)
        label=f'Buy and fit / {cost} cr' if cost else 'Apply fitting'
        self.button((802,612,396,38),label,self.apply_fitting,enabled=candidate is not None and not errors and capture_loadout(candidate)!=capture_loadout(self.player),accent=True)

    def draw_fit_comparison(self,candidate,errors):
        rect=pygame.Rect(802,182,396,418);draw.rect(self.screen,PANEL,rect,border_radius=8)
        key=self.fitting_choice
        if key is None:
            title='Current fitting';desc='Select equipment to preview changes before spending credits.'
        else:
            choices=dict(self.fitting_choices());item=choices.get(key,{})
            title=item.get('name','Equipment')
            desc=item.get('desc') or f"Damage {self.player.weapon_damage(key):.0f} | Range {self.player.weapon_range(key):.0f} m | Cooldown {self.player.weapon_cooldown(key):.2f}s"
        self.text(title,816,190,367,CYAN,self.small,2)
        self.text(desc,816,248,367,DIM,self.small,3)
        proposed=candidate or self.player
        current_budget=fitting_budget(self.player,self.catalog['modules'],self.catalog['weapons'])
        budget=fitting_budget(proposed,self.catalog['modules'],self.catalog['weapons'])
        y=332
        for label in ('power','cpu'):
            used,total=budget[label];old=current_budget[label][0]
            self.text(f'{label.upper()}: {old} -> {used} / {total}',816,y,367,RED if used>total else GREEN,self.small);y+=24
        stats=(('Hull','hull_max'),('Shield','shield_max'),('Energy','energy_max'),('Speed','speed'),('Cargo','cargo_max'),('Scan','scan_range'))
        for label,stat in stats:
            before=self.player.stats[stat];after=proposed.stats[stat]
            self.text(f'{label}: {before:.0f} -> {after:.0f}',816,y,367,GREEN if after>before else YELLOW if after<before else DIM,self.small);y+=24
        wid=proposed.current_weapon()
        self.text(f'Shot: {proposed.weapon_damage(wid):.1f} dmg / {proposed.weapon_energy_cost(wid):.1f} energy',816,530,367,WHITE,self.small)
        self.text(f'Regen: {proposed.stats["shield_regen"]:.0f} shield/s, {proposed.stats["energy_regen"]:.0f} energy/s',816,554,367,DIM,self.small)
        if errors:
            self.text(errors[0],816,578,367,RED,self.small)
            self.hover_help=errors[0]

    def menu_loadouts(self):
        hull=self.catalog['ships'][self.player.ship_id]['name']
        self.page_panel('Saved loadouts',f'{hull} | Three presets per hull; uses owned gear and preserves cargo.')
        slots=self.loadout_presets.get(self.player.ship_id,[None,None,None])
        for index,label in enumerate(PRESET_NAMES):
            rect=pygame.Rect(76,155+index*135,1122,120)
            draw.rect(self.screen,CARD,rect,border_radius=8)
            self.text(label,92,rect.y+10,635,CYAN)
            record=slots[index]
            if record:
                preview=with_loadout(self.player,record);preview.recalculate_stats()
                budget=fitting_budget(preview,self.catalog['modules'],self.catalog['weapons'])
                detail=f"Power {budget['power'][0]}/{budget['power'][1]} | CPU {budget['cpu'][0]}/{budget['cpu'][1]} | Cargo {preview.stats['cargo_max']:.0f}"
            else:detail='Empty. Store your current fitting here.'
            self.text(detail,92,rect.y+49,635,DIM,self.small,2)
            self.button((770,rect.y+13,410,40),'Store current fitting',lambda i=index:self.store_loadout(i),enabled=self.at_fitting_station())
            self.button((770,rect.y+67,410,40),'Apply saved fitting',lambda i=index:self.apply_loadout(i),enabled=record is not None and self.at_fitting_station())
        self.text('Each label can hold any valid fitting. Replacing a stored preset asks for confirmation.',90,554,1100,DIM,self.small,2)
        self.button((76,604,250,44),'Back to fitting',self.back)
        self.button((350,604,420,44),'Specialist builds',self.open_builds)

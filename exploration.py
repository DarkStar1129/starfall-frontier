"""Persistent discoveries, station fabrication, and the exploration journal."""
import copy
import hashlib
import math
import random

import pygame
from pilot_skills import DISCOVERY_XP
from rendering import draw
from reputation import discovery_faction, FACTIONS
from discovery_content import KINDS, TYPES, KIND_LABELS, MATERIALS, RECORDS, PROJECTS
from interface import CARD, WHITE, DIM, CYAN, GREEN, YELLOW

DISCOVERY_FIELDS = ('discovery_id', 'discovery_key', 'surveyed')
SHORT_MATERIALS = {'data_core': 'Cores', 'living_alloy': 'Alloy', 'phase_crystal': 'Crystals'}


def empty_exploration():
    return {'version': 1, 'journal': [], 'materials': {key: 0 for key in MATERIALS}, 'fabricated': []}


def add_discovery_sites(system, pois, factory):
    """Append stable discovery sites without moving old POIs or using game RNG."""
    seed=int.from_bytes(hashlib.sha256(f'{system.system_id}:{system.seed}:discoveries'.encode()).digest()[:8], 'big')
    rng=random.Random(seed)
    variant=system.seed % 4
    for index,kind in enumerate(KINDS):
        site_id=f'{system.system_id}:{kind}'
        if any(p.discovery_id==site_id for p in pois):
            continue
        key=f'{kind}_{variant}'
        record=RECORDS[key]
        if kind=='log':
            point=pygame.Vector2(3280,3180)
        else:
            point=pygame.Vector2(rng.randint(600,5000),rng.randint(600,5000))
        for _ in range(100):
            if point.distance_to((2800,2800))>=400 and all(point.distance_to(p.pos)>300 for p in pois):
                break
            point=pygame.Vector2(rng.randint(600,5000),rng.randint(600,5000))
        poi=factory(TYPES[kind],point,system.difficulty,system.faction,hidden=True,name=record['title'])
        poi.discovery_id=site_id
        poi.discovery_key=key
        poi.surveyed=False
        poi.discovered=kind=='log'
        poi.reward_hint='Scan, then investigate | '+MATERIALS[record['material']]
        pois.append(poi)


def validate_discovery_fields(poi, record):
    for field in DISCOVERY_FIELDS:
        value=record.get(field,False if field=='surveyed' else '')
        if type(value) is not (bool if field=='surveyed' else str):
            raise ValueError('Invalid discovery site metadata.')
        setattr(poi,field,value)
    if poi.discovery_id:
        if poi.discovery_key not in RECORDS or poi.type!=TYPES[RECORDS[poi.discovery_key]['kind']] or poi.boss_kind:
            raise ValueError('Unknown discovery record.')
        if (poi.resolved and not poi.surveyed) or (poi.surveyed and not poi.discovered):
            raise ValueError('Completed discovery was never surveyed.')
    elif poi.discovery_key or poi.surveyed or poi.type in TYPES.values():
        raise ValueError('Discovery site is missing its identity.')


def validate_exploration(raw, decoded, systems, player):
    """Check the reward ledger and site references before mutating the live session."""
    if not isinstance(raw,dict) or type(raw.get('version')) is not int or raw['version']!=1:
        raise ValueError('Unsupported exploration data.')
    journal,materials,fabricated=raw.get('journal'),raw.get('materials'),raw.get('fabricated')
    if not isinstance(journal,list) or not isinstance(materials,dict) or set(materials)!=set(MATERIALS):
        raise ValueError('Invalid exploration inventory or journal.')
    if any(type(n) is not int or n<0 for n in materials.values()):
        raise ValueError('Invalid rare-material balance.')
    if not isinstance(fabricated,list) or any(type(key) is not str or key not in PROJECTS for key in fabricated) or len(set(fabricated))!=len(fabricated):
        raise ValueError('Invalid fabricated equipment.')
    sites={}
    for sid,state in decoded.items():
        for poi in state['pois']:
            if not poi.discovery_id:
                continue
            kind=RECORDS[poi.discovery_key]['kind']
            if poi.discovery_id!=f'{sid}:{kind}' or poi.discovery_id in sites:
                raise ValueError('Duplicate or misplaced discovery site.')
            sites[poi.discovery_id]=(sid,poi)
        if sum(bool(p.discovery_id) for p in state['pois'])!=4:
            raise ValueError('Incomplete discovery sites in visited system.')
    expected={key:0 for key in MATERIALS}
    seen=set();counts={kind:0 for kind in KINDS}
    for entry in journal:
        if not isinstance(entry,dict) or not isinstance(entry.get('site_id'),str) or entry['site_id'] not in sites or entry['site_id'] in seen:
            raise ValueError('Invalid or duplicate recovered discovery.')
        sid,poi=sites[entry['site_id']]
        if entry.get('system_id')!=sid or entry.get('key')!=poi.discovery_key or not poi.resolved:
            raise ValueError('Journal entry does not match its site.')
        when=entry.get('time')
        if type(when) not in (int,float) or not math.isfinite(when) or when<0:
            raise ValueError('Invalid discovery time.')
        seen.add(entry['site_id'])
        item=RECORDS[entry['key']]
        counts[item['kind']]+=1
        expected[item['material']]+=1
    if seen!={key for key,(_,poi) in sites.items() if poi.resolved}:
        raise ValueError('Recovered site is missing from the journal.')
    for key in fabricated:
        project=PROJECTS[key]
        if counts[project['kind']]<project['count']:
            raise ValueError('Equipment blueprint was not earned.')
        for material,cost in project['materials'].items():
            expected[material]-=cost
    if expected!=materials or any(n<0 for n in expected.values()):
        raise ValueError('Rare-material ledger is inconsistent.')
    if (set(player.owned_modules)&set(PROJECTS))!=set(fabricated):
        raise ValueError('Fabrication and owned equipment do not match.')
    if any(mid in PROJECTS and mid not in fabricated for mid in player.modules.values()):
        raise ValueError('Exploration equipment has not been fabricated.')
    return copy.deepcopy(raw)


class ExplorationMixin:
    def reset_exploration_ui(self):
        self.journal_tab='Records'
        self.journal_page=0
        self.journal_return='flight'
        self.discovery_return='flight'
        self.discovery_selection=None
        self.survey_selection=None
        self.survey_return='flight'

    def discovery_counts(self):
        return {kind:sum(RECORDS[e['key']]['kind']==kind for e in self.exploration['journal']) for kind in KINDS}

    def open_journal(self):
        self.journal_return=self.state
        self.journal_page=0
        self.show_map=False
        self.open_menu('journal')

    def discovery_site(self,site_id):
        return next((p for p in self.pois if p.discovery_id==site_id),None)

    def discovery_entry(self,site_id):
        return next((e for e in self.exploration['journal'] if e['site_id']==site_id),None)

    def open_discovery(self,poi):
        if not poi.surveyed:
            key=pygame.key.name(self.settings['bindings']['Scan']).upper()
            self.notify(f'Unresolved telemetry. Pulse scanner [{key}], then interact again.',4,CYAN)
            return
        self.discovery_selection=poi.discovery_id
        self.discovery_return='flight'
        self.show_map=False
        self.open_menu('discovery')

    def read_discovery(self,entry):
        self.discovery_selection=entry['site_id']
        self.discovery_return='journal'
        self.open_menu('discovery')

    def discovery_lead(self,poi):
        kind=RECORDS[poi.discovery_key]['kind']
        index=KINDS.index(kind)+1
        if index==len(KINDS):
            return None
        sid=poi.discovery_id.rsplit(':',1)[0]
        return self.discovery_site(f'{sid}:{KINDS[index]}')

    def recover_discovery(self):
        poi=self.discovery_site(self.discovery_selection)
        if not poi or not poi.surveyed or self.player.pos.distance_to(poi.pos)>=poi.radius+75:
            self.notify('Return to the surveyed site to recover its record.',3,YELLOW)
            return False
        if poi.resolved or self.discovery_entry(poi.discovery_id):
            self.notify('This discovery is already in your journal.',3,DIM)
            return False
        before=self.discovery_counts()
        record=RECORDS[poi.discovery_key]
        poi.resolved=True
        poi.discovered=True
        self.exploration['journal'].append({'site_id':poi.discovery_id,'system_id':self.systems[self.current_system].system_id,
                                            'key':poi.discovery_key,'time':self.play_seconds})
        self.exploration['materials'][record['material']]+=1
        self.gain_xp(DISCOVERY_XP)
        self.change_reputation(discovery_faction(poi.discovery_key), 4, 'Discovery: ' + record['title'])
        credits=80+20*self.systems[self.current_system].difficulty
        self.player.credits+=credits
        self.player.inventory['research_data']+=2
        self.player.score+=100
        lead=self.discovery_lead(poi)
        if lead:
            lead.discovered=True
        self.progress_missions('site',poi.type,1,self.systems[self.current_system].system_id)
        self.store_current_system_state()
        self.check_expedition_log()
        self.play_sound('reward')
        self.autosave('discovery recovered')
        after=self.discovery_counts()
        unlocked=[p['name'] for p in PROJECTS.values() if before[p['kind']]<p['count']<=after[p['kind']]]
        message=('Blueprint unlocked: '+', '.join(unlocked)) if unlocked else 'Discovery archived. Samples secured; clue added to contacts.'
        self.notify(message,6,GREEN)
        return True

    def can_fabricate(self,key):
        project=PROJECTS[key]
        return (self.docked and self.state in ('journal','station') and self.systems[self.current_system].has_station
                and self.player.pos.distance_to(self.station_pos)<250
                and key not in self.exploration['fabricated']
                and self.discovery_counts()[project['kind']]>=project['count']
                and self.player.credits>=project['credits']
                and all(self.exploration['materials'][m]>=n for m,n in project['materials'].items()))

    def fabricate(self,key):
        if key not in PROJECTS or not self.can_fabricate(key):
            self.notify('Fabrication needs docking, an earned blueprint, credits, and samples.',4,YELLOW)
            return False
        project=PROJECTS[key]
        self.player.credits-=project['credits']
        for material,cost in project['materials'].items():
            self.exploration['materials'][material]-=cost
        self.exploration['fabricated'].append(key)
        self.player.owned_modules.add(key)
        self.write_log('ship', f"Fabricated the {project['name']}.")
        self.autosave('exploration equipment fabricated')
        self.notify(f"Built {project['name']}. Fit it in the station equipment bay.",5,GREEN)
        return True

    def track_discovery(self,poi):
        if not poi or not poi.discovered:
            return
        self.docked=False
        self.set_waypoint(poi.name,poi.pos)

    def track_known_discovery(self):
        known=[p for p in self.pois if p.discovery_id and p.discovered and not p.resolved]
        if known:
            self.track_discovery(min(known,key=lambda p:p.pos.distance_to(self.player.pos)))
        else:
            self.notify('No known unresolved discoveries here. Explore or scan for new signatures.',4,DIM)

    def menu_discovery(self):
        entry=self.discovery_entry(self.discovery_selection)
        poi=self.discovery_site(self.discovery_selection)
        key=entry['key'] if entry else poi.discovery_key if poi else None
        if key is None:
            self.open_menu('journal');return
        record=RECORDS[key]
        recovered=entry is not None
        sid=entry['system_id'] if entry else self.systems[self.current_system].system_id
        system=next(s for s in self.systems if s.system_id==sid)
        self.page_panel(record['title'],f"{system.name} | {TYPES[record['kind']]} | {'ARCHIVED' if recovered else 'SURVEY COMPLETE'}")
        self.text(record['brief'],90,144,1090,CYAN,self.small,3)
        self.text(record['body'],90,239,1090,WHITE,self.small,7)
        self.text(record['clue'] if recovered else 'Recover the record to preserve this entry, secure its sample, and reveal the next clue.',90,446,1090,DIM,self.small,3)
        rewards=f"{'Recovered' if recovered else 'Recover'}: {MATERIALS[record['material']]} +1 | {80+20*system.difficulty} credits | 2 research data | 100 score"
        rewards += f" | +4 {FACTIONS[discovery_faction(key)]['short']} reputation"
        self.text(rewards,90,540,1090,GREEN,self.small,2)
        self.button((76,604,230,44),'Back',self.back)
        if not recovered:
            self.button((770,604,428,44),'Recover record and sample',self.recover_discovery,accent=True)
        elif poi:
            lead=self.discovery_lead(poi)
            if lead and lead.discovered and not lead.resolved:
                self.button((770,604,428,44),'Track the next clue',lambda:self.track_discovery(lead),accent=True)

    def menu_journal(self):
        counts=self.discovery_counts()
        scan=pygame.key.name(self.settings['bindings']['Scan']).upper()
        interact=pygame.key.name(self.settings['bindings']['Interact']).upper()
        local_sites=[p for p in self.pois if p.survey_site and p.discovered]
        self.page_panel('Exploration journal',f"{len(self.exploration['journal'])} records | {sum(p.resolved for p in local_sites)}/{len(local_sites)} local surveys complete | Scan [{scan}], approach, interact [{interact}].")
        self.button((912,45,286,40),"Captain's log",self.open_log)
        for i,tab in enumerate(('Records','Sites','Blueprints','Samples')):
            def choose(value=tab):
                self.journal_tab=value;self.journal_page=0;self.ui_state=None
            self.button((76+i*283,124,269,42),tab,choose,accent=self.journal_tab==tab)
        if self.journal_tab=='Records':
            entries=list(reversed(self.exploration['journal']))
            self.journal_page=max(0,min(self.journal_page,max(0,(len(entries)-1)//4)))
            for i,entry in enumerate(entries[self.journal_page*4:self.journal_page*4+4]):
                record=RECORDS[entry['key']]
                system=next(s.name for s in self.systems if s.system_id==entry['system_id'])
                rect=pygame.Rect(76,182+i*100,1122,90)
                self.button(rect,'',lambda item=entry:self.read_discovery(item),record['brief'])
                self.text(record['title'],92,rect.y+10,1090,WHITE)
                self.text(f"{system} | {TYPES[record['kind']]} | {int(entry['time']//60)} min into expedition",92,rect.y+47,1090,DIM,self.small)
            if not entries:
                self.text('Recover a ship log to begin. Each system has a known recorder contact; its clues lead to a research station, an unusual signal, and rare samples.',90,211,1050,WHITE,self.font,4)
                nav=pygame.key.name(self.settings['bindings']['Navigation']).upper()
                self.text(f'Open {nav} to choose a discovery waypoint. Use {scan} near a site to survey it, then {interact} to investigate. Read every recovered record here.',90,358,1050,CYAN,self.font,3)
            self.page_footer(self.journal_page,len(entries),4)
            self.button((268,604,270,44),'Track discovery',self.track_known_discovery)
        elif self.journal_tab=='Sites':
            self.journal_sites()
        elif self.journal_tab=='Blueprints':
            for i,(key,project) in enumerate(PROJECTS.items()):
                rect=pygame.Rect(76,182+i*100,1122,90)
                draw.rect(self.screen,CARD,rect,border_radius=8)
                owned=key in self.exploration['fabricated']
                unlocked=counts[project['kind']]>=project['count']
                self.text(project['name'],90,rect.y+7,870,CYAN if unlocked else WHITE)
                self.text(project['desc'],90,rect.y+35,870,DIM,self.small)
                cost=f"{KIND_LABELS[project['kind']]} {counts[project['kind']]}/{project['count']} | {project['credits']} cr"
                cost+=' | '+ ' | '.join(f"{SHORT_MATERIALS[m]} {self.exploration['materials'][m]}/{n}" for m,n in project['materials'].items())
                self.text(cost,90,rect.y+61,870,GREEN if owned else YELLOW,self.small)
                label=('Built' if owned else 'Locked' if not unlocked else 'Dock to build' if not self.docked else
                       'Need credits' if self.player.credits<project['credits'] else
                       'Need samples' if any(self.exploration['materials'][m]<n for m,n in project['materials'].items()) else 'Fabricate')
                self.button((985,rect.y+23,198,46),label,lambda mid=key:self.fabricate(mid),enabled=self.can_fabricate(key))
            self.button((76,604,230,44),'Back',self.back)
            self.text('Dock to fabricate. Built equipment becomes available in the equipment bay.',332,611,865,DIM,self.small)
        else:
            for i,(key,label) in enumerate(MATERIALS.items()):
                y=198+i*100
                draw.rect(self.screen,CARD,(76,y,1122,85),border_radius=8)
                self.text(f'{label}: {self.exploration["materials"][key]}',94,y+9,1060,CYAN)
                sources={'data_core':'Recovered from ship logs and some memory deposits.',
                         'living_alloy':'Recovered from research stations and some material deposits.',
                         'phase_crystal':'Recovered from unusual signals and some crystal deposits.'}
                self.text(sources[key],94,y+46,1060,DIM,self.small)
            self.text('Samples use a dedicated container, so a full cargo hold cannot discard them. Fabrication consumes samples. Each site pays out once per expedition.',90,516,1090,WHITE,self.small,3)
            self.button((76,604,230,44),'Back',self.back)

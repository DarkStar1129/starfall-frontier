"""Authored optional surveys, deterministic placement, and durable one-shot choices."""
import hashlib
import math
import random

import pygame
from rendering import draw
from reputation import FACTIONS
from interface import CARD, WHITE, DIM, CYAN, GREEN, YELLOW

SITE_FIELDS = ('survey_site',)

# Costs are explicit and never damage hull. Bulk rewards remain in finite world
# deposits so full cargo cannot delete rewards or bypass extraction fittings.
SITES = {
    'comet': dict(title='Fractured Comet', asset='ore', color=(117,211,244),
        brief='A slow comet has shed its outer shell. Ferrite veins lie exposed between fragile layers of ice.',
        survey='The scanner maps stable cutting paths and trapped dust. You can mark the richest seam for mining, or preserve the ice layers as a climate record.',
        choices=(
            dict(label='Mark the rich seam', tool='mining', credits=90, data=1, faction='belt', rep=4,
                 resource=('mining', {'ore':160}), result='Stable cuts are marked. A 160-unit ore seam is ready for your mining tool.'),
            dict(label='Preserve the ice record', credits=120, data=7, faction='helix', rep=4,
                 result='Layered dust reveals an ancient stellar cooling cycle. The comet remains undisturbed.'))),
    'graveyard': dict(title='Silent Convoy Graveyard', asset='wreck', color=(223,167,94),
        brief='A line of broken freighters follows an old shipping lane. Their cargo frames are cold, but several recorders still answer.',
        survey='The convoy was abandoned after a drive cascade. No life signs remain. Structural scans isolate reusable components; the recorders can instead reconstruct a safer trade route.',
        choices=(
            dict(label='Open the salvage corridor', tool='salvage', credits=100, data=1, faction='belt', rep=5,
                 resource=('salvage', {'scrap':48,'engine_parts':12,'shield_parts':8}), result='Safe access points are marked. The convoy offers scrap, engine parts, and shield components.'),
            dict(label='Reconstruct the lost route', credits=150, data=6, faction='union', rep=5,
                 result='The final flight paths are published to navigation beacons. Future convoys can avoid the debris.'))),
    'observatory': dict(title='Ion Storm Observatory', asset='station', color=(138,173,250),
        brief='An unmanned observatory sits inside a pocket of charged dust. Its instruments contain a record of the storm building around it.',
        survey='A direct link needs 30 shield charge to absorb the discharge. Passive listening is safe but recovers less complete data. Neither approach damages your hull.',
        choices=(
            dict(label='Ground the array', shield=30, credits=220, data=10, faction='helix', rep=6,
                 result='Your shields absorb the controlled discharge. The full storm record is recovered and the array powers down safely.'),
            dict(label='Collect passive readings', credits=100, data=5, faction='helix', rep=3,
                 result='You record the outer storm harmonics without making contact. The instruments retain their deeper archive.'))),
    'lifeboat': dict(title='Drifting Lifeboat Beacon', asset='beacon', color=(124,224,165),
        brief='A cluster of sealed escape pods is waiting for a recovery tender. Their beacon battery is running low.',
        survey='A 35-energy transfer can restart the tender autopilot and send the pods home. Alternatively, forward their location to a Union rescue team. The pods use no cargo space.',
        choices=(
            dict(label='Power the rescue tender', energy=35, credits=180, data=2, faction='union', rep=8,
                 result='The tender reboots and departs with the sealed pods. A settlement confirms their arrival on a secure rescue channel.'),
            dict(label='Dispatch a rescue team', credits=80, data=2, faction='union', rep=4,
                 result='The Union acknowledges the coordinates and assigns a recovery team. Your ship leaves a beacon relay behind.'))),
    'relay': dict(title='Ancient Survey Relay', asset='ruin', color=(196,180,234),
        brief='An old survey relay turns slowly above the plane of the system. Its directional antenna still tracks passing ships.',
        survey='Supplying 25 energy will restore its local catalog and reveal every site contact in this system. Raw telemetry can instead be archived for research. Remote contacts still need an on-site scan.',
        choices=(
            dict(label='Restore the local catalog', energy=25, reveal=True, credits=90, data=3, faction='helix', rep=4,
                 result='The relay broadcasts its local catalog. All site positions are visible; approach and scan them to decode their contents.'),
            dict(label='Archive the raw telemetry', credits=140, data=8, faction='helix', rep=4,
                 result='You preserve the original timing data. Researchers can study the relay without rewriting its aging systems.'))),
    'vault': dict(title='Sealed Fabrication Vault', asset='cache', color=(229,197,107),
        brief='A detached factory vault drifts behind a collapsed thermal shield. Its storage racks survived the loss of the surrounding platform.',
        survey='A salvage tool can open the material racks. The external diagnostic socket also holds fabrication records that can be copied without opening the vault.',
        choices=(
            dict(label='Open the component racks', tool='salvage', energy=15, credits=120, data=2, faction='belt', rep=5,
                 resource=('salvage', {'scrap':24,'weapon_parts':16,'shield_parts':12}), result='The racks unlock. Reusable weapon and shield components await extraction with your salvage tool.'),
            dict(label='Copy fabrication records', credits=160, data=8, faction='helix', rep=5,
                 result='You recover production tolerances and repair diagrams. The sealed material racks are preserved for a future expedition.'))),
}


def site_keys(system, systems):
    # Sector order guarantees the complete set across three neighboring systems.
    index = next(i for i,s in enumerate(systems) if s.system_id == system.system_id)
    keys = tuple(SITES)
    return (keys[(index*2)%len(keys)], keys[(index*2+1)%len(keys)])


def add_varied_sites(system, pois, systems, factory):
    rng = random.Random(int.from_bytes(hashlib.sha256(f'{system.system_id}:{system.seed}:surveys'.encode()).digest()[:8],'big'))
    for slot, key in enumerate(site_keys(system, systems)):
        identity = f'{system.system_id}:survey:{slot}'
        if any(p.survey_site.get('id') == identity for p in pois): continue
        point = pygame.Vector2(3540,2820) if slot==0 else pygame.Vector2(rng.randint(600,5000),rng.randint(600,5000))
        for _ in range(500):
            if point.distance_to((2800,2800)) > 450 and all(point.distance_to(p.pos)>310 for p in pois): break
            point = pygame.Vector2(rng.randint(600,5000),rng.randint(600,5000))
        poi = factory('Exploration Site',point,system.difficulty,system.faction,hidden=True,name=SITES[key]['title'])
        poi.survey_site = dict(id=identity,key=key,scanned=False,choice='',time=0.0)
        poi.discovered = slot == 0
        poi.reward_hint = 'Scan and investigate | Two approaches'
        pois.append(poi)


def validate_site_fields(poi, record, required=False):
    if required and 'survey_site' not in record: raise ValueError('Missing exploration-site metadata.')
    raw = record.get('survey_site', {})
    if not isinstance(raw,dict): raise ValueError('Invalid exploration-site metadata.')
    poi.survey_site = dict(raw)
    if not raw:
        if poi.type == 'Exploration Site': raise ValueError('Missing exploration-site identity.')
        return
    if (set(raw) != {'id','key','scanned','choice','time'} or type(raw['id']) is not str
            or type(raw['key']) is not str or raw['key'] not in SITES
            or type(raw['scanned']) is not bool or type(raw['choice']) is not str
            or raw['choice'] not in ('','0','1') or type(raw['time']) not in (int,float)
            or not math.isfinite(raw['time']) or raw['time'] < 0):
        raise ValueError('Invalid exploration-site progress.')
    if (poi.type != 'Exploration Site' or poi.discovery_id or poi.resource_id or poi.story_id or poi.boss_kind
            or poi.resolved != bool(raw['choice']) or (raw['scanned'] and not poi.discovered)
            or (raw['choice'] and not raw['scanned']) or (not raw['choice'] and raw['time'])):
        raise ValueError('Inconsistent exploration-site state.')


def validate_site_systems(decoded, systems):
    for system in systems:
        if system.system_id not in decoded: continue
        pois = decoded[system.system_id]['pois']
        sites = [p for p in pois if p.survey_site]
        expected = {f'{system.system_id}:survey:{i}':key for i,key in enumerate(site_keys(system, systems))}
        if len(sites)!=2 or {p.survey_site['id']:p.survey_site['key'] for p in sites} != expected:
            raise ValueError('Duplicate, misplaced, or missing exploration site.')
        allowed_resources = set()
        for p in sites:
            raw = p.survey_site
            if not raw['choice']: continue
            choice = SITES[raw['key']]['choices'][int(raw['choice'])]
            if 'resource' not in choice: continue
            identity = raw['id']+':yield'
            allowed_resources.add(identity)
            nodes = [q for q in pois if q.resource_id==identity]
            kind,stock = choice['resource']
            if len(nodes)!=1 or nodes[0].resource_kind!=kind or nodes[0].resource_initial!=stock or not nodes[0].discovered:
                raise ValueError('Exploration reward deposit does not match the completed choice.')
        if any(':survey:' in q.resource_id and q.resource_id not in allowed_resources for q in pois):
            raise ValueError('Exploration reward deposit was not earned.')


def site_status(poi):
    raw = poi.survey_site
    return 'Completed' if raw['choice'] else 'Surveyed: choose an approach' if raw['scanned'] else 'Scan to investigate'


class VariedSitesMixin:
    def selected_survey(self):
        return next((p for p in self.pois if p.survey_site.get('id')==self.survey_selection),None)

    def open_survey(self, poi, from_journal=False):
        if not poi.survey_site or not poi.discovered: return
        self.survey_selection = poi.survey_site['id']
        self.survey_return = 'journal' if from_journal else 'flight'
        self.show_map = False
        self.open_menu('survey_site')

    def survey_problem(self, poi, choice):
        if not poi or poi not in self.pois: return 'Return to this system.'
        if poi.resolved: return 'This site is complete. Its choice and rewards are recorded.'
        if self.player.hull<=0 or self.player.dead_timer>0: return 'Ship disabled.'
        if self.docked: return 'Undock to investigate.'
        if not poi.survey_site['scanned']: return 'Pulse your scanner near the site first.'
        if self.player.pos.distance_to(poi.pos)>=poi.radius+75: return 'Approach within interaction range.'
        if self.player.vel.length()>70: return 'Slow below 70 m/s before investigating.'
        if choice.get('tool') and not self.resource_tool(choice['tool']): return 'Fit a '+('mining' if choice['tool']=='mining' else 'salvage')+' tool at a station.'
        if self.player.energy < choice.get('energy',0): return 'Recharge energy before this approach.'
        if self.player.shield < choice.get('shield',0): return 'Recharge shields before this approach.'
        return ''

    def complete_survey(self, index):
        poi = self.selected_survey()
        if self.state!='survey_site' or type(index) is not int or index not in (0,1) or not poi: return False
        choice = SITES[poi.survey_site['key']]['choices'][index]
        problem = self.survey_problem(poi,choice)
        if problem:
            self.notify(problem,4,YELLOW);return False
        self.cancel_maneuver(brake=True)
        self.stop_extraction()
        self.player.energy -= choice.get('energy',0)
        self.player.shield -= choice.get('shield',0)
        self.player.credits += choice['credits']
        self.player.inventory['research_data'] += choice['data']
        self.player.score += 100
        poi.survey_site.update(choice=str(index),time=self.play_seconds)
        poi.resolved = True
        self.change_reputation(choice['faction'],choice['rep'],'Survey: '+poi.name)
        if choice.get('reveal'):
            for contact in self.pois: contact.discovered = True
        if 'resource' in choice:
            kind,stock = choice['resource']
            self.create_resource(kind,poi.pos+pygame.Vector2(180,0),poi.name+' resources',stock,poi.survey_site['id']+':yield')
        self.store_current_system_state()
        self.play_sound('reward')
        self.autosave('exploration site completed')
        self.notify('Site recorded. '+choice['result'],6,GREEN)
        return True

    def survey_reward_text(self, choice):
        text = f"{choice['credits']} cr | {choice['data']} research data | +{choice['rep']} {FACTIONS[choice['faction']]['short']} | 100 score"
        if 'resource' in choice:
            text += ' | Deposit: '+', '.join(f'{n} {k.replace("_"," ")}' for k,n in choice['resource'][1].items())
        return text

    def menu_survey_site(self):
        poi = self.selected_survey()
        if not poi: self.open_menu('flight');return
        raw = poi.survey_site;site = SITES[raw['key']]
        self.page_panel(site['title'],site_status(poi)+' | Choose once. Flight pauses while reading.')
        self.text(site['brief'],90,133,1090,CYAN,self.small,2)
        if raw['scanned']:
            self.text(site['survey'],90,197,1090,WHITE,self.small,3)
        else:
            scan=pygame.key.name(self.settings['bindings']['Scan']).upper()
            self.text(f'Approach and pulse scanner [{scan}] to decode the site. You can leave and return before choosing.',90,197,1090,WHITE,self.small,3)
        if poi.resolved:
            choice=site['choices'][int(raw['choice'])]
            self.text('Recorded approach: '+choice['label'],90,303,1090,CYAN,self.font,2)
            self.text(choice['result'],90,374,1090,WHITE,self.small,3)
            self.text(self.survey_reward_text(choice),90,486,1090,GREEN,self.small,3)
            node=next((p for p in self.pois if p.resource_id==raw['id']+':yield'),None)
            if node and not node.resolved:
                self.button((770,610,428,42),'Track remaining resources',lambda:self.track_discovery(node),accent=True)
        else:
            for i,choice in enumerate(site['choices']):
                y=300+i*146
                draw.rect(self.screen,CARD,(76,y,1122,134),border_radius=8)
                cost=[]
                if choice.get('tool'):cost.append(choice['tool'].title()+' tool fitted')
                if choice.get('energy'):cost.append(f"{choice['energy']} energy")
                if choice.get('shield'):cost.append(f"{choice['shield']} shield charge")
                self.text('Needs: '+(' | '.join(cost) or 'Ship scanner only'),92,y+10,700,CYAN,self.small,2)
                self.text(self.survey_reward_text(choice),92,y+56,700,GREEN,self.small,3)
                problem=self.survey_problem(poi,choice)
                self.button((815,y+12,364,43),choice['label'],lambda n=i:self.complete_survey(n),enabled=not problem,accent=not problem)
                self.text(problem or 'One-time choice; other approach closes.',815,y+64,364,YELLOW if problem else DIM,self.small,3)
        self.button((76,610,230,42),'Back',self.back)
        if not poi.resolved:
            self.button((328,610,350,42),'Set site waypoint',lambda:self.track_discovery(poi))

    def journal_sites(self):
        sites=[p for p in self.pois if p.survey_site and p.discovered]
        self.text('Local surveys | A known contact starts each system. Scan to find the second.',90,182,1090,DIM,self.small,2)
        for i,poi in enumerate(sites):
            y=256+i*130
            self.button((76,y,1122,112),'',lambda p=poi:self.open_survey(p,True))
            self.text(poi.name,94,y+12,1060,CYAN,self.font,2)
            self.text(site_status(poi)+' | '+SITES[poi.survey_site['key']]['brief'],94,y+57,1060,DIM,self.small,2)
        self.text('Completed approaches stay recorded here when you revisit this system. Bulk rewards stay in space until mined or salvaged; research data uses no cargo space.',90,532,1090,DIM,self.small,3)
        self.button((76,610,230,42),'Back',self.back)

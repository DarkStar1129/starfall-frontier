"""Saved itineraries and route search using actual discovery/departure rules."""
import copy
import heapq
import math
import pygame
from functools import lru_cache

from interface import CARD, WHITE, DIM, CYAN, GREEN, YELLOW
from rendering import draw

MODES = {'fewest':'Fewest jumps', 'cheapest':'Cheapest', 'safer':'Safer'}
MAX_STOPS = 6


def empty_route():
    return {'stops':[], 'mode':'fewest'}


# Single source of truth for travel rules; Travel, jumps and the planner all use these.
JUMP_REACH = 310      # an undiscovered system can be reached within this chart distance
REVEAL_RADIUS = 330   # arriving reveals systems closer than this


def jump_price(distance, difficulty):
    return int(18+distance*.11+difficulty*10)


def jump_cost(source, target):
    return jump_price(math.hypot(target.x-source.x,target.y-source.y), target.difficulty)


def validate_route(raw, systems, current):
    if not isinstance(raw,dict) or set(raw)!={'stops','mode'}:
        raise ValueError('Missing or invalid travel itinerary.')
    stops=raw['stops'];ids={s.system_id for s in systems}
    if (type(raw['mode']) is not str or raw['mode'] not in MODES or not isinstance(stops,list)
            or len(stops)>MAX_STOPS or any(type(s) is not str or s not in ids for s in stops)
            or len(set(stops))!=len(stops) or (stops and stops[0]==systems[current].system_id)):
        raise ValueError('Invalid travel stops or route preference.')
    return copy.deepcopy(raw)


@lru_cache(maxsize=128)
def find_leg(catalog, origin, goal, mode, known):
    """Dijkstra on (position, known systems). Arrival reveals neighbors within REVEAL_RADIUS.

    The first jump still honors the JUMP_REACH undiscovered range. Knowledge is part
    of the state, so a revealing detour is neither lost nor treated as free.
    Cost tuples give deterministic preference/tie breaking. Planning spends
    nothing and can include legs the player must earn credits for later.
    """
    def ranking(hops,cost,risk):
        return (hops,cost,risk) if mode=='fewest' else (cost,hops,risk) if mode=='cheapest' else (risk,cost,hops)
    reveal=[];distances=[]
    for i,s in enumerate(catalog):
        ds=[math.hypot(t[1]-s[1],t[2]-s[2]) for t in catalog]
        distances.append(ds)
        reveal.append(sum(1<<j for j,d in enumerate(ds) if d<REVEAL_RADIUS))
    heap=[((0,0,0),origin,known,(),0,0,0)]
    best={(origin,known):(0,0,0)};expanded=0
    while heap:
        rank,node,mask,path,hops,cost,risk=heapq.heappop(heap)
        if best.get((node,mask))!=rank:continue
        if node==goal:return path,mask,''
        expanded+=1
        if expanded>25000:return (),known,'Search limit reached. Add a nearer stop first.'
        for j,target in enumerate(catalog):
            distance=distances[node][j]
            if j==node or (not mask&(1<<j) and distance>JUMP_REACH):continue
            price=jump_price(distance,target[3])
            next_mask=mask|reveal[j]
            next_risk=risk+target[3]**2+(3 if target[4]=='Radiation' else 0)
            next_rank=ranking(hops+1,cost+price,next_risk)
            if next_rank>=best.get((j,next_mask),(float('inf'),)*3):continue
            best[(j,next_mask)]=next_rank
            heapq.heappush(heap,(next_rank,j,next_mask,path+(j,),hops+1,cost+price,next_risk))
    return (),known,'No chartable route. Accept a mission to reveal a destination, or choose a nearer stop.'


def plan_route(systems,current,route):
    catalog=tuple((s.system_id,s.x,s.y,s.difficulty,s.hazard) for s in systems)
    known=sum(1<<i for i,s in enumerate(systems) if s.discovered or i==current)
    indices={s.system_id:i for i,s in enumerate(systems)}
    legs=[];node=current
    for stop in route['stops']:
        goal=indices[stop]
        path,known,problem=find_leg(catalog,node,goal,route['mode'],known)
        if problem:return legs,problem
        for target in path:
            legs.append(dict(source=node,target=target,cost=jump_cost(systems[node],systems[target]),stop=target==goal))
            node=target
    return legs,''


class RoutePlannerMixin:
    def open_route_planner(self):
        self.route_page=0
        self.route_selection=getattr(self,'sector_selection',self.current_system)
        self.show_map=False
        self.open_menu('route_planner')

    def route_plan(self):
        return plan_route(self.systems,self.current_system,self.travel_route)

    def add_route_stop(self,index):
        if type(index) is not int or not 0<=index<len(self.systems):return False
        sid=self.systems[index].system_id
        stops=self.travel_route['stops']
        if len(stops)>=MAX_STOPS or sid in stops or (not stops and index==self.current_system):return False
        stops.append(sid);self.route_page=0
        self.autosave('route stop added')
        return True

    def remove_route_stop(self):
        if not self.travel_route['stops']:return
        self.travel_route['stops'].pop();self.route_page=0;self.autosave('route stop removed')

    def clear_route(self):
        self.travel_route['stops']=[];self.route_page=0;self.autosave('route cleared')

    def cycle_route_mode(self):
        modes=list(MODES);current=self.travel_route['mode']
        self.travel_route['mode']=modes[(modes.index(current)+1)%len(modes)]
        self.route_page=0;self.autosave('route preference changed')

    def advance_route(self):
        stops=self.travel_route['stops'];sid=self.systems[self.current_system].system_id
        if stops and stops[0]==sid:
            stops.pop(0)
            self.notify('Route stop reached.' if stops else 'Route complete. Final stop reached.',4,GREEN)
        self.route_page=0

    def request_route_jump(self):
        legs,problem=self.route_plan()
        if problem or not legs:
            self.notify(problem or 'Add a destination to your route first.',4,YELLOW);return
        self.request_jump(legs[0]['target'])

    def route_name(self,index):
        s=self.systems[index]
        return s.name if s.discovered or self.travel_details(index)[1] else f'Uncharted #{self.chart_number(index)}'

    def menu_route_planner(self):
        self.page_panel('Multi-system route planner','Add up to six stops in order. Every jump needs confirmation; planning costs nothing.')
        selected=getattr(self,'route_selection',self.current_system)
        self.button((76,126,444,36),'Preference: '+MODES[self.travel_route['mode']],self.cycle_route_mode)
        self.text('Safer avoids threat and radiation.',540,133,340,DIM,self.small)
        if self.ashfall_open():
            self.region_tabs((890,122,308,36),'route_selection')
        for row,i in enumerate(self.region_indices(self.chart_region('route_selection'))):
            s=self.systems[i]
            queued=self.travel_route['stops'].index(s.system_id)+1 if s.system_id in self.travel_route['stops'] else 0
            label=f'{row+1}. {self.route_name(i)}'+(f' / Stop {queued}' if queued else '')
            self.button((76,177+row*32,444,29),label,lambda n=i:setattr(self,'route_selection',n),accent=selected==i)
        stops=self.travel_route['stops'];legs,problem=self.route_plan()
        total=sum(leg['cost'] for leg in legs)
        self.text(f'{len(stops)}/{MAX_STOPS} stops | {len(legs)} jumps | '+('Partial plan' if problem else f'{total} cr total'),540,181,650,CYAN,self.font)
        funds=f'Credits {self.player.credits} / '+(f'Short {total-self.player.credits} cr for full trip' if total>self.player.credits else f'{self.player.credits-total} cr after trip')
        self.text(funds,540,216,650,YELLOW if total>self.player.credits else GREEN,self.small)
        self.route_page=max(0,min(getattr(self,'route_page',0),max(0,(len(legs)-1)//4)))
        for row,leg in enumerate(legs[self.route_page*4:self.route_page*4+4]):
            y=256+row*61;target=self.systems[leg['target']]
            draw.rect(self.screen,CARD,(538,y,660,55),border_radius=5)
            number=self.route_page*4+row+1
            self.text(f'{number}. {self.route_name(leg["target"])}'+(' / Stop' if leg['stop'] else ' / Via'),550,y+4,635,WHITE,self.small)
            trade=self.route_trade_line(legs,self.route_page*4+row) if leg['stop'] else ''
            detail=f'{leg["cost"]} cr | Difficulty {target.difficulty} | '+('Station' if target.has_station else 'Beacon')+(f' | {trade}' if trade else f' | {target.hazard}')
            self.text(detail,550,y+29,635,GREEN if trade.startswith('Cargo') and '+' in trade else DIM,self.small)
        if not legs:
            self.text('Select a system on the left, then Add stop. Intermediate hops are calculated automatically.',550,270,620,WHITE,self.font,4)
        self.button((540,510,125,32),'Prev',lambda:setattr(self,'route_page',self.route_page-1),enabled=self.route_page>0)
        self.text(f'Legs page {self.route_page+1}/{max(1,(len(legs)+3)//4)}',680,516,240,DIM,self.small)
        self.button((1030,510,168,32),'Next',lambda:setattr(self,'route_page',self.route_page+1),enabled=(self.route_page+1)*4<len(legs))
        self.text(problem or ('Depart from a station or beacon. You may earn credits between stops.' if legs else 'Choose Fewest jumps, Cheapest, or Safer to compare routes.'),540,554,650,YELLOW if problem else DIM,self.small,2)
        eligible=len(stops)<MAX_STOPS and self.systems[selected].system_id not in stops and (bool(stops) or selected!=self.current_system)
        self.button((76,570,210,32),'Add stop',lambda:self.add_route_stop(selected),enabled=eligible,accent=True)
        self.button((300,570,220,32),'Remove last',self.remove_route_stop,enabled=bool(stops))
        self.button((76,616,150,36),'Back',self.back)
        self.button((240,616,190,36),'Clear route',self.clear_route,enabled=bool(stops))
        self.button((444,616,356,36),'Approach departure',self.approach_departure,enabled=not self.departure_ready())
        cost=legs[0]['cost'] if legs else 0
        self.button((814,616,384,36),f'Next jump / {cost} cr',self.request_route_jump,enabled=bool(legs) and not problem and self.departure_ready() and self.player.credits>=cost,accent=True)

    def draw_route_status(self):
        if not self.travel_route['stops']:return
        legs,problem=self.route_plan()
        key=pygame.key.name(self.settings['bindings']['Sector map']).upper()
        if problem:self.text(f'Route needs review [{key}]',274,138,650,YELLOW,self.small)
        elif legs:self.text(f"Route: {self.route_name(legs[0]['target'])} / {len(legs)} jumps / {sum(l['cost'] for l in legs)} cr [{key}]",274,138,650,CYAN,self.small)

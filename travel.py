"""Visible sector routes and explicit departure requirements."""
import math
import pygame
from rendering import draw
from route_planner import jump_cost, JUMP_REACH
from interface import BG, WHITE, DIM, CYAN, EDGE, GREEN, YELLOW
from game_data import ORANGE
from hazards import HAZARD_TEXT
from reputation import FACTIONS

DEPARTURE_RANGE = 240

class TravelMixin:
    def departure_ready(self):
        return self.docked or self.player.pos.distance_to(self.home_contact().pos) <= DEPARTURE_RANGE

    def emergency_tow_target(self):
        """Index of the cheapest station to reach when the player is stranded, else None.

        Stranded means: no station here and too few credits for any jump to a station.
        The tow to that station is free, so running out of credits never strands a ship.
        """
        here = self.systems[self.current_system]
        if here.has_station:
            return None
        fares = [(jump_cost(here, s), i) for i, s in enumerate(self.systems)
                 if s.has_station and (s.discovered or math.hypot(s.x-here.x, s.y-here.y) <= JUMP_REACH)]
        if not fares:
            return None
        fare, index = min(fares)
        return index if self.player.credits < fare else None

    def jump_fare(self, index):
        """Credits a jump to systems[index] costs now: 0 for an emergency tow."""
        if index == self.emergency_tow_target():
            return 0
        return jump_cost(self.systems[self.current_system], self.systems[index])

    def stranding_warning(self, index):
        """Warning text when a jump would leave too few credits to reach any station from there."""
        target = self.systems[index]
        if target.has_station:
            return ''
        left = self.player.credits - self.jump_fare(index)
        fares = [jump_cost(target, s) for s in self.systems if s.has_station]
        way_out = min(fares) if fares else 0
        if left >= way_out:
            return ''
        return f'Warning: that leaves {left} credits; the cheapest jump from there to a station costs {way_out}.'

    def travel_details(self, index):
        target, current = self.systems[index], self.systems[self.current_system]
        distance = math.hypot(target.x-current.x, target.y-current.y)
        cost = self.jump_fare(index)
        reachable = target.discovered or distance <= JUMP_REACH
        reason = ('Current system' if index == self.current_system else
                  'Explore nearer systems first' if not reachable else
                  f'Need {cost-self.player.credits} more credits' if self.player.credits < cost else '')
        return cost, reachable, reason

    def open_travel(self):
        self.show_map = False
        self.open_menu('sector')
        legs,problem=self.route_plan()
        if legs and not problem:
            self.sector_selection=legs[0]['target']
            return
        if not hasattr(self,'sector_selection') or self.sector_selection == self.current_system:
            choices = [i for i in range(len(self.systems)) if i != self.current_system and self.travel_details(i)[1]]
            self.sector_selection = min(choices,key=lambda i:(self.systems[i].difficulty,self.travel_details(i)[0])) if choices else self.current_system

    def approach_departure(self):
        home = self.home_contact()
        self.select_contact(home)
        self.set_waypoint(home.name,home.pos)
        self.start_maneuver('approach')
        self.notify('Approaching departure point. Open Travel when you arrive to confirm your jump.',5,CYAN)

    def request_jump(self, index):
        if not 0 <= index < len(self.systems): return
        self.sector_selection = index
        cost, reachable, reason = self.travel_details(index)
        if reason:
            self.notify(reason,4,YELLOW)
        elif not self.departure_ready():
            self.ask('Approach departure point?', 'Travel requires a nearby station or jump beacon. Approach it now, then open Travel to confirm your destination? Movement keys cancel approach.', self.approach_departure)
        else:
            target=self.systems[index]
            if index == self.emergency_tow_target():
                self.ask('Emergency tow',f'You cannot afford a jump to any station. Take a free emergency tow to {target.name}? Difficulty {target.difficulty}.',lambda:self.jump_to_system(index))
                return
            warning=self.stranding_warning(index)
            self.ask('Confirm sector travel',f'Travel to {target.name} for {cost} credits? Difficulty {target.difficulty}. '+(warning or f'Remaining credits: {self.player.credits-cost}.'),lambda:self.jump_to_system(index))

    def menu_sector(self):
        self.page_panel('Sector travel', 'Select a destination, then Travel. Number keys 1-9, 0, -, = select routes. Esc returns.')
        selected = getattr(self,'sector_selection',self.current_system)
        shown=self.region_indices(self.chart_region())
        self.region_tabs((80,136,430,34))
        rect=pygame.Rect(80,178,430,286)
        draw.rect(self.screen,BG,rect,border_radius=12)
        chart=[self.systems[i] for i in shown]
        min_x,max_x=min(s.x for s in chart)-60,max(s.x for s in chart)+60
        min_y,max_y=min(s.y for s in chart)-60,max(s.y for s in chart)+60
        points=[pygame.Vector2(rect.x+(s.x-min_x)/(max_x-min_x)*rect.w,rect.y+(s.y-min_y)/(max_y-min_y)*rect.h) for s in self.systems]
        current=points[self.current_system]
        for i in shown if self.current_system in shown else ():
            cost,reachable,reason=self.travel_details(i)
            if reachable and i != self.current_system:
                draw.line(self.screen,EDGE,current,points[i],1)
        legs,_ = self.route_plan()
        for leg in [l for l in legs if l['source'] in shown and l['target'] in shown]:
            draw.line(self.screen,GREEN,points[leg['source']],points[leg['target']],2)
        for row,i in enumerate(shown):
            s=self.systems[i]
            cost,reachable,reason=self.travel_details(i)
            color=WHITE if i==self.current_system else CYAN if reachable else EDGE
            point=points[i]
            if i==selected:draw.circle(self.screen,CYAN,point,15,1)
            draw.circle(self.screen,color,point,6)
            self.text(str(row+1),point.x-12,point.y+10,40,color,self.small)
            level,unrest,unrest_color=self.system_unrest(i)
            if self.outpost and self.outpost['system']==s.system_id:draw.rect(self.screen,GREEN,(point.x-11,point.y-11,22,22),2)
            if level and reachable:draw.circle(self.screen,unrest_color,point,10,2)
            owner=self.station_faction(s.system_id) if s.has_station and reachable else None
            label=f'{row+1}. {s.name if reachable else "Uncharted"} / D{s.difficulty} / '+(f'{FACTIONS[owner]["short"]} {self.station_hold(s.system_id)}/10 / ' if owner else '')+('Outpost / ' if self.outpost and self.outpost['system']==s.system_id else '')+(self.passenger_mark(s.system_id) if reachable else '')+('SOS / ' if (sos:=self.freighter_in_trouble()) and sos['raid']['system']==s.system_id else '')+('Challenge / ' if self.rematches['challenge'] and self.rematches['challenge']['system']==s.system_id else '')+(f'{unrest} / ' if level and reachable else '')+('Here' if i==self.current_system else 'free tow' if i==self.emergency_tow_target() else f'{cost} cr' if reachable else 'Out of range')
            self.button((542,136+row*37,658,33),label,lambda n=i:setattr(self,'sector_selection',n),accent=i==selected)
        if self.chart_region():
            self.draw_ashfall_card()
        target=self.systems[selected];cost,reachable,reason=self.travel_details(selected)
        owner=self.station_faction(target.system_id) if target.has_station and reachable else None
        held=f' | {FACTIONS[owner]["short"]} {self.station_hold(target.system_id)}/10' if owner else ''
        if reachable and not owner:
            held=f' | {FACTIONS[self.station_faction(self.territory_station(target.system_id).system_id)]["short"]} territory'
        self.text((target.name+held) if reachable else 'Uncharted system',80,480,430,ORANGE if owner and self.station_contested(target.system_id) else CYAN)
        _,unrest,unrest_color=self.system_unrest(selected)
        self.text(f'Difficulty {target.difficulty} | {target.hazard} | {unrest}' if reachable else 'Use Route planner for uncharted systems.',80,507,430,unrest_color if reachable and unrest!='Calm' else DIM,self.small)
        if reachable and not self.notifications:
            self.text(f'{target.hazard}: {HAZARD_TEXT.get(target.hazard, "")}',80,657,1110,DIM,self.small)
        status=reason or ('Ready to depart' if self.departure_ready() else f'Approach {self.home_contact().name}: {int(self.player.pos.distance_to(self.home_contact().pos))} m')
        self.text(f'Credits: {self.player.credits} | {status}',80,568,430,GREEN if not reason and self.departure_ready() else YELLOW,self.small)
        self.button((374,532,136,30),'Outpost',self.open_outpost)
        self.button((80,532,286,30),'Route planner'+(' / Active' if self.travel_route['stops'] else ''),self.open_route_planner)
        self.button((76,604,150,44),'Back',self.back)
        self.button((244,604,400,44),'Approach departure point',self.approach_departure,enabled=not self.departure_ready())
        self.button((665,604,535,44),f'Travel / {cost} credits',lambda:self.request_jump(selected),enabled=not reason and self.departure_ready(),accent=True)

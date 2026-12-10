"""Visible sector routes and explicit departure requirements."""
import math
import pygame
from rendering import draw
from route_planner import jump_cost, JUMP_REACH
from interface import BG, WHITE, DIM, CYAN, EDGE, GREEN, YELLOW, RED

DEPARTURE_RANGE = 240

class TravelMixin:
    def departure_ready(self):
        return self.docked or self.player.pos.distance_to(self.home_contact().pos) <= DEPARTURE_RANGE

    def travel_details(self, index):
        target, current = self.systems[index], self.systems[self.current_system]
        distance = math.hypot(target.x-current.x, target.y-current.y)
        cost = jump_cost(current,target)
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
            self.ask('Confirm sector travel',f'Travel to {target.name} for {cost} credits? Difficulty {target.difficulty}. Remaining credits: {self.player.credits-cost}.',lambda:self.jump_to_system(index))

    def menu_sector(self):
        self.page_panel('Sector travel', 'Select a destination, then Travel. Number keys 1-9, 0, -, = select routes. Esc returns.')
        selected = getattr(self,'sector_selection',self.current_system)
        rect=pygame.Rect(80,142,430,322)
        draw.rect(self.screen,BG,rect,border_radius=12)
        min_x,max_x=min(s.x for s in self.systems)-60,max(s.x for s in self.systems)+60
        min_y,max_y=min(s.y for s in self.systems)-60,max(s.y for s in self.systems)+60
        points=[pygame.Vector2(rect.x+(s.x-min_x)/(max_x-min_x)*rect.w,rect.y+(s.y-min_y)/(max_y-min_y)*rect.h) for s in self.systems]
        current=points[self.current_system]
        for i,s in enumerate(self.systems):
            cost,reachable,reason=self.travel_details(i)
            if reachable and i != self.current_system:
                draw.line(self.screen,EDGE,current,points[i],1)
        legs,_ = self.route_plan()
        for leg in legs:
            draw.line(self.screen,GREEN,points[leg['source']],points[leg['target']],2)
        for i,s in enumerate(self.systems):
            cost,reachable,reason=self.travel_details(i)
            color=WHITE if i==self.current_system else CYAN if reachable else EDGE
            point=points[i]
            if i==selected:draw.circle(self.screen,CYAN,point,15,1)
            draw.circle(self.screen,color,point,6)
            self.text(str(i+1),point.x-12,point.y+10,40,color,self.small)
            level,unrest,unrest_color=self.system_unrest(i)
            if level and reachable:draw.circle(self.screen,unrest_color,point,10,2)
            label=f'{i+1}. {s.name if reachable else "Uncharted"} / D{s.difficulty} / '+(f'{unrest} / ' if level and reachable else '')+('Here' if i==self.current_system else f'{cost} cr' if reachable else 'Out of range')
            self.button((542,136+i*37,658,33),label,lambda n=i:setattr(self,'sector_selection',n),accent=i==selected)
        target=self.systems[selected];cost,reachable,reason=self.travel_details(selected)
        self.text(target.name if reachable else 'Uncharted system',80,480,430,CYAN)
        _,unrest,unrest_color=self.system_unrest(selected)
        self.text(f'Difficulty {target.difficulty} | {target.hazard} | {unrest}' if reachable else 'Use Route planner for uncharted systems.',80,507,430,unrest_color if reachable and unrest!='Calm' else DIM,self.small)
        status=reason or ('Ready to depart' if self.departure_ready() else f'Approach {self.home_contact().name}: {int(self.player.pos.distance_to(self.home_contact().pos))} m')
        self.text(f'Credits: {self.player.credits} | {status}',80,568,430,GREEN if not reason and self.departure_ready() else YELLOW,self.small)
        self.button((80,532,430,30),'Route planner'+(' / Active' if self.travel_route['stops'] else ''),self.open_route_planner)
        self.button((76,604,150,44),'Back',self.back)
        self.button((244,604,400,44),'Approach departure point',self.approach_departure,enabled=not self.departure_ready())
        self.button((665,604,535,44),f'Travel / {cost} credits',lambda:self.request_jump(selected),enabled=not reason and self.departure_ready(),accent=True)

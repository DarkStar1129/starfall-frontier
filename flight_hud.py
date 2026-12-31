"""Contextual flight HUD: keep the center clear and actions discoverable."""
import math
import pygame
import ui_style
from rendering import draw
from ashfall import TITLES as ASHFALL_TITLES
from finale_data import TITLES as FINALE_TITLES
from warlord_data import WARLORDS
from faction_stories import STORIES
from interface import PANEL, CARD, EDGE, WHITE, DIM, CYAN, GREEN, YELLOW, RED
from visual_fx import add_glow
from navigation import edge_indicator
from game_data import ORANGE

COMPACT_TARGET = pygame.Rect(948,170,318,144)
TOOL_RECT = pygame.Rect(948,390,318,262)
EXTRACT_ACTION = pygame.Rect(960,614,294,28)

class FlightHudMixin:
    def flight_buttons(self):
        buttons=[]
        entries=[('Travel','Sector map',self.open_travel),('Nav','Navigation',lambda:self.open_menu('navigation')),
                 ('Map','System map',self.toggle_system_map),('Orders','Flight commands',self.open_flight_commands),('Help','Help',self.toggle_help)]
        if self.simulation:entries[:3]=[None]*3
        for i,entry in enumerate(entries):
            if entry is None:continue
            name,key,action=entry
            rect=pygame.Rect(620+i*130,666,124,38)
            buttons.append((rect,f'{name} [{pygame.key.name(self.settings["bindings"][key]).upper()}]',action))
        return buttons

    def toggle_system_map(self):
        self.show_map=not self.show_map

    def route_flight_hud(self,event):
        if self.state!='flight' or self.show_map or event.type!=pygame.MOUSEBUTTONDOWN:return False
        point=self.window_to_game(event.pos)
        for rect,label,action in self.flight_buttons():
            if rect.collidepoint(point):
                if event.button==1:action()
                self.suppress_fire=True
                return True
        from first_flight import SKIP_RECT
        if self.first_flight_active() and SKIP_RECT.collidepoint(point):
            if event.button==1:self.request_skip_first_flight()
            self.suppress_fire=True
            return True
        for i in range(len(self.player.weapons)):
            if pygame.Rect(16+i*198,666,190,38).collidepoint(point):
                if event.button==1:self.player.selected_weapon=i
                self.suppress_fire=True
                return True
        for slot,rect in self.ability_chips():
            if rect.collidepoint(point):
                if event.button==1:self.use_ability(slot)
                self.suppress_fire=True
                return True
        contact=self.selected_contact()
        resource=contact and contact.kind=='poi' and contact.obj.resource_id
        if (resource or self.extraction_target) and TOOL_RECT.collidepoint(point):
            poi=self.extraction_context()
            if event.button==1 and poi and EXTRACT_ACTION.collidepoint(point):
                data=self.extraction_readout(poi)
                if data['active'] or data['can_start']: self.toggle_extraction(poi)
            self.suppress_fire=True
            return True
        if contact and COMPACT_TARGET.collidepoint(point):
            self.suppress_fire=True
            return True
        return False

    def draw_compact_hud(self):
        ui_style.fade(self.screen,(0,0,960,150))
        draw.rect(self.screen,PANEL,(16,14,238,97),border_radius=8)
        draw.rect(self.screen,EDGE,(16,14,238,97),1,border_radius=8)
        draw.rect(self.screen,CYAN,(28,14,70,2))
        for i,(label,value,maximum,color) in enumerate((('Hull',self.player.hull,self.player.stats['hull_max'],RED),('Shield',self.player.shield,self.player.stats['shield_max'],CYAN),('Energy',self.player.energy,self.player.stats['energy_max'],(95,140,255)))):
            y=19+i*29
            self.text(f'{label} {max(0,int(value))}/{int(maximum)}',26,y+min(0,21-self.small.get_linesize()),212,WHITE,self.small)
            self.draw_meter((26,y+22,212,5),value/max(1,maximum),color)
        system=self.systems[self.current_system]
        status,color=self.hazard_status()
        self.text(f'{system.name} / Difficulty {system.difficulty} / {status}',274,20,760,color,self.small)
        self.text(f'{self.player.credits} credits | Cargo {int(self.player.cargo_used)}/{int(self.player.stats["cargo_max"])} | Speed {int(self.player.vel.length())} m/s',274,48,760,DIM,self.small)
        self.draw_minimap()
        self.draw_wingmen_hud()
        self.draw_ability_chips()
        for i,wid in enumerate(self.player.weapons):
            rect=pygame.Rect(16+i*198,666,190,38)
            draw.rect(self.screen,CARD if i==self.player.selected_weapon else PANEL,rect,border_radius=6)
            draw.rect(self.screen,CYAN if i==self.player.selected_weapon else EDGE,rect,1,border_radius=6)
            cooldown=self.player.weapon_cooldowns.get(wid,0)/max(.01,self.player.weapon_cooldown(wid)) if wid in self.catalog['weapons'] else 0
            ready=1-max(0,min(1,cooldown))
            draw.rect(self.screen,(95,140,255) if ready<1 else (CYAN if i==self.player.selected_weapon else (52,96,112)),(rect.x+6,rect.bottom-5,int((rect.w-12)*ready),2))
            name={'pulse_laser':'Pulse laser','kinetic_cannon':'Cannon','missile_rack':'Missiles','plasma_launcher':'Plasma','railgun':'Railgun','void_lance':'Void lance'}.get(wid,wid)
            cd=self.player.weapon_cooldowns.get(wid,0)
            self.text(f'{i+1} {name}'+(' ON' if self.fire_latched and i==self.player.selected_weapon else f' {cd:.1f}s' if cd>.05 else ''),rect.x+8,rect.y+8,174,WHITE,self.small)

    def draw_meter(self,rect,fraction,color):
        x,y,w,h=rect
        fraction=max(0,min(1,fraction))
        draw.rect(self.screen,(10,16,26),(x-1,y-1,w+2,h+2),border_radius=3)
        draw.rect(self.screen,CARD,(x,y,w,h),border_radius=3)
        if fraction>0:
            fill=max(h,int(w*fraction))
            draw.rect(self.screen,color,(x,y,fill,h),border_radius=3)
            draw.rect(self.screen,tuple(min(255,c+70) for c in color),(x+2,y,max(0,fill-4),1))
            add_glow(self.screen,(x+fill,y+h/2),9,color,.55)

    def draw_help_launcher(self):
        for rect,label,action in self.flight_buttons():
            draw.rect(self.screen,CARD,rect,border_radius=6)
            self.text(label,rect.x+7,rect.y+8,rect.w-14,CYAN,self.small)

    def draw_maneuvers(self):
        self.maneuver_buttons=[]
        if self.maneuver:
            self.text(self.maneuver_status()+' | Move to cancel',274,108,650,CYAN,self.small)
        if not self.selected_contact():return
        for i,(label,mode) in enumerate((('Approach','approach'),('Orbit','orbit'),('Range','keep_range'))):
            rect=pygame.Rect((948,1078,1170)[i],323,(124,86,96)[i],34)
            draw.rect(self.screen,CARD,rect,border_radius=6)
            self.text(label,rect.x+6,rect.y+5,rect.w-12,WHITE,self.small)
            self.maneuver_buttons.append((rect,lambda m=mode:self.start_maneuver(m)))

    def draw_target_panel(self,rect=None,in_map=False):
        if in_map:
            return self.draw_map_target_panel(rect)
        contact=self.selected_contact()
        if not contact:return
        rect=COMPACT_TARGET
        draw.rect(self.screen,PANEL,rect,border_radius=8)
        self.text(contact.name,rect.x+12,rect.y+10,294,WHITE,self.small)
        kind='Elite enemy' if getattr(contact.obj,'elite','') else contact.kind.title()
        self.text(f'{kind} / {int(contact.pos.distance_to(self.player.pos))} m',rect.x+12,rect.y+39,294,contact.color,self.small)
        if contact.kind=='enemy':
            obj=contact.obj
            self.text(f'Hull {max(0,int(obj.hull))} | Shield {max(0,int(obj.shield))}',rect.x+12,rect.y+69,294,DIM,self.small)
            self.text('In weapon range' if self.target_solution() else 'Outside firing solution',rect.x+12,rect.y+99,294,YELLOW,self.small)
        else:
            self.text(contact.detail,rect.x+12,rect.y+67,294,DIM,self.small,3)

    def draw_navigation(self):
        travel=pygame.key.name(self.settings['bindings']['Sector map']).upper()
        origin=self.player.pos-self.camera
        safe=pygame.Rect(28,145,890,394)
        urgent=self.inspection_line() or self.boarding_line() or self.signal_prompt()
        if self.waypoint and self.waypoint['system_id']==self.systems[self.current_system].system_id:
            delta=pygame.Vector2(self.waypoint['x'],self.waypoint['y'])-self.player.pos
            marker,offscreen=edge_indicator(origin+delta,origin,safe)
            draw.circle(self.screen,CYAN,marker,11,2)
            if offscreen and delta.length_squared()>1:
                d=delta.normalize();side=d.rotate(90)
                draw.polygon(self.screen,CYAN,[marker+d*20,marker-d*4+side*6,marker-d*4-side*6])
            closing=self.player.vel.dot(delta.normalize()) if delta.length_squared()>1 else 0
            eta=f' / {math.ceil(delta.length()/closing)}s' if closing>5 else ''
            raid=self.raid_active()
            self.text(urgent or self.outpost_line() if urgent or raid else f'{self.waypoint["label"]} / {int(delta.length())} m'+eta,274,78,650,YELLOW if urgent else RED if raid else CYAN,self.small)
        elif urgent:
            self.text(urgent,274,78,650,YELLOW,self.small)
        elif self.raid_active():
            self.text(self.outpost_line(),274,78,650,RED,self.small)
        elif not self.simulation:
            poi,station=self.nearest_interactable()
            interact=pygame.key.name(self.settings['bindings']['Interact']).upper()
            if self.ship_in_reach(chosen=True):
                self.text(f'[{interact}] Hail the {self.ship_in_reach().name}',274,78,650,GREEN,self.small)
            elif station or self.near_beacon():
                self.text(f'[{interact}] '+('Dock' if station else 'Jump beacon')+f' | [{travel}] Travel to another system',274,78,650,GREEN,self.small)
            elif self.near_outpost():
                self.text(f'[{interact}] Open your outpost',274,78,650,GREEN,self.small)
            elif self.ship_to_disable():
                self.text(self.disable_line(self.ship_to_disable()),274,78,650,GREEN,self.small)
            elif poi:
                self.text(f'[{interact}] Interact: '+(poi.name if poi.discovered else 'unidentified signal'),274,78,650,GREEN,self.small)
            elif self.traffic_line():
                self.text(self.traffic_line(),274,78,650,ORANGE,self.small)
            elif self.ship_in_reach():
                self.text(f'[{interact}] Hail the {self.ship_in_reach().name}',274,78,650,GREEN,self.small)
            elif self.signal_line():
                self.text(self.signal_line(),274,78,650,CYAN,self.small)
            elif self.freighter_line():
                self.text(self.freighter_line(),274,78,650,YELLOW,self.small)
            elif self.outpost_line():
                self.text(self.outpost_line(),274,78,650,YELLOW,self.small)
            elif self.offensive_line():
                self.text(self.offensive_line(),274,78,650,ORANGE,self.small)
            elif self.passenger_line():
                self.text(self.passenger_line(),274,78,650,CYAN,self.small)
            else:
                self.text(f'[{travel}] Travel: select system; approach station/beacon to jump',274,78,650,DIM,self.small)
        self.draw_distress_marker()
        if min(self.player.pos.x,self.player.pos.y,5600-self.player.pos.x,5600-self.player.pos.y)<80:
            self.text(f'System boundary. [{travel}] Travel to another system.',274,138,650,YELLOW,self.small)
        else:
            self.draw_route_status()
        contact=self.selected_contact()
        if contact:
            marker,offscreen=edge_indicator(contact.pos-self.camera,origin,safe)
            self.draw_brackets(marker,16 if offscreen else min(60,contact.radius),contact.color)
            if offscreen:self.text(f'{int(contact.pos.distance_to(self.player.pos))} m',marker.x-25,marker.y+20,130,contact.color,self.small)
            solution=self.target_solution()
            if solution and safe.collidepoint(solution[0]-self.camera):
                aim=solution[0]-self.camera
                draw.circle(self.screen,GREEN,aim,8,1)
                draw.line(self.screen,GREEN,aim+(-12,0),aim+(12,0),1)
        self.draw_target_panel()
        stage=self.expedition['stage']
        if self.draw_first_flight():
            pass
        elif self.finale['active'] or self.finale['followed'] and not self.challenge_here():
            self.draw_objective('The Last Watch / '+FINALE_TITLES[self.finale['stage']],self.finale_progress())
        elif self.challenge_here():
            self.draw_objective('Challenge / '+WARLORDS[self.rematches['challenge']['kind']]['short'],self.challenge_progress())
        elif self.faction_stories['followed']:
            faction=self.faction_stories['followed']
            self.draw_objective(STORIES[faction]['title'],self.story_progress(faction))
        elif self.ashfall['followed']:
            self.draw_objective('The Last Lantern / '+ASHFALL_TITLES[self.ashfall['stage']],self.ashfall_progress())
        elif 0<stage<8:
            from expedition import TITLES
            self.draw_objective('Silent Forge / '+TITLES[stage],self.expedition_progress())
        elif 0<self.operation['stage']<7:
            from long_echo import TITLES as ECHO_TITLES
            self.draw_objective('Long Echo / '+ECHO_TITLES[self.operation['stage']],self.operation_progress())
        else:
            tracked=next((m for m in self.missions if m.mission_id==self.tracked_mission and m.active and not m.claimed),None)
            if not tracked:tracked=next((m for m in self.missions if m.active and not m.claimed),None)
            if tracked:
                system=next(s.name for s in self.systems if s.system_id==tracked.system_id)
                self.draw_objective(tracked.title,f'{system} / {self.contract_status(tracked)}')

    def draw_objective(self,title,status):
        draw.rect(self.screen,PANEL,(16,564,500,78),border_radius=8)
        self.text(title,28,574,476,CYAN,self.small)
        self.text(status,28,603,476,DIM,self.small)

    def draw_industry(self):
        poi=self.extraction_context()
        if poi is None:return
        data=self.extraction_readout(poi)
        active=data['active'];tool=data['tool']
        color=GREEN if poi.resolved else CYAN if active or data['can_start'] else YELLOW
        draw.rect(self.screen,PANEL,TOOL_RECT,border_radius=8)
        key=pygame.key.name(self.settings['bindings']['Mine / salvage']).upper()
        label='Mining' if poi.resource_kind=='mining' else 'Salvage'
        self.text(label+' / '+data['state'],960,400,294,color,self.small)
        cycle=(f"Cycle {data['progress']:.0%} / {data['seconds']:.1f}s" if tool and not poi.resolved else 'Cycle complete' if poi.resolved else 'No extraction tool fitted')
        self.text(cycle,960,428,294,DIM,self.small)
        draw.rect(self.screen,CARD,(960,455,294,7),border_radius=3)
        draw.rect(self.screen,color,(960,455,round(294*(1 if poi.resolved else data['progress'])),7),border_radius=3)
        from mining_feedback import yield_label
        count=sum(data['next_yield'].values())
        next_label=yield_label(data['next_yield']) if len(data['next_yield'])==1 else f'{count} mixed materials'
        self.text('Next: '+(next_label if count else 'No yield available'),960,472,294,WHITE,self.small)
        self.text(f"{data['remaining']} left / {data['free']} cargo free",960,500,294,DIM,self.small)
        reach=f"{data['distance']:.0f}/{tool['reach']} m" if tool else f"{data['distance']:.0f} m"
        self.text(reach+f" | Hold {data['cargo_fraction']:.0%}",960,528,294,YELLOW if data['cargo_fraction']>=.9 else DIM,self.small)
        draw.rect(self.screen,CARD,(960,550,294,4))
        draw.rect(self.screen,YELLOW if data['cargo_fraction']>=.9 else GREEN,(960,550,round(294*min(1,data['cargo_fraction'])),4))
        self.text(data['detail'],960,563,294,color if not active else GREEN,self.small,2)
        draw.rect(self.screen,CARD,EXTRACT_ACTION,border_radius=4)
        enabled=active or data['can_start']
        if enabled:draw.rect(self.screen,CYAN,EXTRACT_ACTION,1,border_radius=4)
        action='Stop' if active else 'Complete' if poi.resolved else 'Resume' if poi.resource_progress else 'Start'
        self.text(f'[{key}] {action}',970,616,274,WHITE if enabled else DIM,self.small)

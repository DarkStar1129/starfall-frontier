"""Navigation math, sensor contacts, target tracking, and tactical map rendering."""
from dataclasses import dataclass
import math
import pygame
from rendering import draw

from interface import BG, PANEL, CARD, EDGE, WHITE, DIM, CYAN, GREEN, YELLOW, RED

WORLD_SIZE = pygame.Vector2(5600, 5600)
MAP_RECT = pygame.Rect(76, 177, 805, 450)
MINIMAP_RECT = pygame.Rect(1084, 16, 178, 126)
TARGET_RECT = pygame.Rect(930, 181, 336, 282)
NAV_ACTIONS = {'Nearest hostile', 'Cycle hostile', 'Clear target', 'Aim assist',
               'Return beacon', 'Clear waypoint', 'Waypoint to target'}


def intercept_aim(origin, shooter_velocity, target_position, target_velocity,
                  speed, lifetime, muzzle_offset=44.0):
    """Constant-velocity intercept including the game's 25% inherited ship velocity.

    Returns (aim point, travel time), or None if the shot cannot intercept within
    its lifetime. The target can still evade by changing velocity after firing.
    """
    if speed <= 0 or lifetime < 0:
        return None
    relative = pygame.Vector2(target_position) - origin
    velocity = pygame.Vector2(target_velocity) - pygame.Vector2(shooter_velocity) * 0.25
    a = velocity.length_squared() - speed * speed
    b = 2 * (relative.dot(velocity) - speed * muzzle_offset)
    c = relative.length_squared() - muzzle_offset * muzzle_offset
    if c <= 0:
        return pygame.Vector2(target_position), 0.0
    if abs(a) < 1e-8:
        roots = [-c / b] if abs(b) > 1e-8 else []
    else:
        discriminant = b*b - 4*a*c
        roots = [] if discriminant < 0 else [(-b-math.sqrt(discriminant))/(2*a), (-b+math.sqrt(discriminant))/(2*a)]
    usable = [t for t in roots if 0 <= t <= lifetime]
    if not usable:
        return None
    time = min(usable)
    return pygame.Vector2(origin) + relative + velocity*time, time


def edge_indicator(point, origin, rect):
    """Intersect a bearing ray with the HUD-safe rectangle; do not skew its angle."""
    point, origin = pygame.Vector2(point), pygame.Vector2(origin)
    if rect.collidepoint(point):
        return point, False
    delta = point-origin
    origin.x=max(rect.left,min(rect.right-1,origin.x))
    origin.y=max(rect.top,min(rect.bottom-1,origin.y))
    ratios = []
    for d, start, low, high in ((delta.x,origin.x,rect.left,rect.right-1), (delta.y,origin.y,rect.top,rect.bottom-1)):
        if d > 0:
            ratios.append((high-start)/d)
        elif d < 0:
            ratios.append((low-start)/d)
    positive = [r for r in ratios if r >= 0]
    return origin+delta*(min(positive) if positive else 0), True


class MapView:
    def __init__(self, rect=MAP_RECT):
        self.rect=pygame.Rect(rect)
        self.zoom=1.0
        self.center=WORLD_SIZE/2

    @property
    def scale(self):
        return min(self.rect.w/WORLD_SIZE.x,self.rect.h/WORLD_SIZE.y)*self.zoom

    def project(self, world):
        return pygame.Vector2(self.rect.center)+(pygame.Vector2(world)-self.center)*self.scale

    def unproject(self, point):
        return self.center+(pygame.Vector2(point)-self.rect.center)/self.scale

    def clamp_center(self):
        half=pygame.Vector2(self.rect.w,self.rect.h)/(2*self.scale)
        for axis in (0,1):
            self.center[axis]=WORLD_SIZE[axis]/2 if half[axis]>=WORLD_SIZE[axis]/2 else max(half[axis],min(WORLD_SIZE[axis]-half[axis],self.center[axis]))

    def zoom_at(self, factor, point):
        anchor=self.unproject(point)
        self.zoom=max(1.0,min(8.0,self.zoom*factor))
        self.center+=anchor-self.unproject(point)
        self.clamp_center()

    def pan(self, pixels):
        self.center-=pygame.Vector2(pixels)/self.scale
        self.clamp_center()

    def center_on(self, point):
        self.center=pygame.Vector2(point)
        self.clamp_center()

    def reset(self):
        self.zoom=1.0
        self.center=WORLD_SIZE/2


@dataclass
class Contact:
    kind: str
    obj: object
    pos: pygame.Vector2
    name: str
    detail: str
    color: tuple
    radius: float = 25


class NavigationMixin:
    def setup_navigation(self):
        self.target=None
        self.map_view=MapView()
        self.map_drag=False
        self.map_last_mouse=None
        self.map_buttons=[]
        self.navigation_filter='All'
        self.waypoint_arrived=False

    def sensor_range(self):
        return self.player.stats['scan_range']*2

    def home_contact(self):
        if self.systems[self.current_system].has_station:
            return Contact('station',None,self.station_pos,'Frontier station','Dock for repairs, fitting, missions, and saving.',CYAN,70)
        return Contact('beacon',None,WORLD_SIZE/2,'Jump beacon','Return here to open sector travel and leave this system.',CYAN,45)

    def near_beacon(self):
        return not self.systems[self.current_system].has_station and self.player.pos.distance_to(WORLD_SIZE/2)<=240

    def contacts(self):
        from industry import resource_summary
        from varied_sites import site_status
        contacts=[self.home_contact()]
        contacts += [Contact('poi',p,p.pos,p.name,resource_summary(p) if p.resource_id else site_status(p) if p.survey_site else (('Archived' if p.resolved else 'Surveyed' if p.surveyed else 'Scan to decode') if p.discovery_id else ('Cleared' if p.resolved else f'Threat {p.threat}'))+' | '+p.reward_hint,GREEN if p.resolved else YELLOW,38) for p in self.pois if p.discovered]
        contacts += [Contact('enemy',e,e.pos,e.name,'Hostile / '+e.behavior.replace('_',' '),RED,e.radius+10) for e in self.enemies if e.alive and e.pos.distance_to(self.player.pos)<=self.sensor_range()]
        contacts += [Contact('loot',item,item.pos,item.kind.replace('_',' ').title(),f'{item.amount} units | {item.rarity}',GREEN,18) for item in self.loot if not item.picked and item.pos.distance_to(self.player.pos)<=self.sensor_range()]
        return contacts

    def selected_contact(self):
        if self.target is None:
            return None
        kind,obj=self.target
        return next((c for c in self.contacts() if c.kind==kind and c.obj is obj),None)

    def select_contact(self, contact):
        chosen=(contact.kind,contact.obj) if contact else None
        if self.maneuver and self.maneuver["mode"] != "stop" and chosen != self.maneuver_target:
            self.cancel_maneuver("Flight command cancelled: target changed.", brake=True)
        self.target=(contact.kind,contact.obj) if contact else None
        if contact:
            self.notify(f'Selected: {contact.name}',2,CYAN)

    def target_record(self):
        contact=self.selected_contact()
        if not contact:
            return None
        if contact.kind in ('station','beacon'):
            return {'kind':contact.kind,'index':0}
        entries={'enemy':[e for e in self.enemies if e.alive], 'poi':self.pois,
                 'loot':[item for item in self.loot if not item.picked]}[contact.kind]
        index=next(i for i,obj in enumerate(entries) if obj is contact.obj)
        return {'kind':contact.kind,'index':index}

    @staticmethod
    def validate_target_record(record, entities, has_station):
        if record is None:
            return None
        if not isinstance(record,dict) or type(record.get('index')) is not int:
            raise ValueError('Invalid selected target.')
        kind,index=record.get('kind'),record['index']
        if kind in ('station','beacon'):
            if index!=0 or (kind=='station')!=has_station:
                raise ValueError('Selected travel anchor is invalid.')
        elif kind in ('enemy','poi','loot'):
            array=entities[{'enemy':'enemies','poi':'pois','loot':'loot'}[kind]]
            if not 0<=index<len(array):
                raise ValueError('Selected target no longer exists in this save.')
        else:
            raise ValueError('Unknown target category.')
        return {'kind':kind,'index':index}

    def restore_target(self, record):
        self.target=None
        if record is not None:
            kind=record['kind']
            obj=None if kind in ('station','beacon') else getattr(self,{'enemy':'enemies','poi':'pois','loot':'loot'}[kind])[record['index']]
            self.target=(kind,obj)

    def cycle_target(self, nearest=False):
        choices=sorted((c for c in self.contacts() if c.kind=='enemy'),key=lambda c:c.pos.distance_to(self.player.pos))
        if not choices:
            self.target=None
            self.notify('No hostile contacts within sensor range.',3,DIM)
            return
        selected=self.selected_contact()
        index=next((i for i,c in enumerate(choices) if selected and c.obj is selected.obj),-1)
        self.select_contact(choices[0 if nearest else (index+1)%len(choices)])

    def target_solution(self):
        contact=self.selected_contact()
        if not contact or contact.kind!='enemy':
            return None
        weapon=self.catalog['weapons'][self.player.current_weapon()]
        speed=self.player.projectile_speed(self.player.current_weapon())
        return intercept_aim(self.player.pos,self.player.vel,contact.pos,contact.obj.vel,speed,weapon['range']/speed)

    def apply_aim_assist(self):
        if self.settings['aim_assist']:
            solution=self.target_solution()
            if solution:
                direction=solution[0]-self.player.pos
                if direction.length_squared()>1:
                    self.player.angle=math.degrees(math.atan2(direction.y,direction.x))

    def update_navigation(self):
        if self.target is not None and self.selected_contact() is None:
            kind,obj=self.target
            message='Target destroyed.' if kind=='enemy' and not obj.alive else 'Target lost or outside sensor range.'
            self.cancel_maneuver(brake=True)
            self.target=None
            self.notify(message,2,DIM)
        if self.waypoint and self.waypoint['system_id']==self.systems[self.current_system].system_id:
            distance=self.player.pos.distance_to((self.waypoint['x'],self.waypoint['y']))
            radius=self.waypoint.get('arrival_radius',75)
            if distance<=radius and not self.waypoint_arrived:
                self.waypoint_arrived=True
                self.notify(f"Arrived: {self.waypoint['label']}",3,GREEN)
            elif distance>radius+50:
                self.waypoint_arrived=False

    def set_waypoint(self,label,pos,close_map=True):
        pos=pygame.Vector2(pos)
        pos.x=max(0,min(WORLD_SIZE.x,pos.x));pos.y=max(0,min(WORLD_SIZE.y,pos.y))
        matched=next((c for c in self.contacts() if c.pos.distance_to(pos)<2 and c.kind!='enemy'),None)
        radius=160 if matched and matched.kind in ('station','beacon') else matched.obj.radius+65 if matched and matched.kind=='poi' else 75
        self.waypoint={'system_id':self.systems[self.current_system].system_id,'label':label,'x':pos.x,'y':pos.y,'arrival_radius':radius}
        self.waypoint_arrived=False
        if close_map:
            self.show_map=False
            self.open_menu('flight')
        self.suppress_fire=True
        self.notify(f'Waypoint set: {label}',3,CYAN)

    def waypoint_to_target(self):
        contact=self.selected_contact()
        if contact:
            label=contact.name+(' (last position)' if contact.kind=='enemy' else '')
            self.set_waypoint(label,contact.pos,close_map=not self.show_map)
        else:
            self.notify('Select an object first, using right-click or target cycling.',3,DIM)

    def route_home(self):
        home=self.home_contact()
        self.set_waypoint(home.name,home.pos,close_map=not self.show_map)

    def clear_waypoint(self):
        self.waypoint=None
        self.waypoint_arrived=False

    def navigation_action(self,action):
        if action=='Nearest hostile':self.cycle_target(nearest=True)
        elif action=='Cycle hostile':self.cycle_target()
        elif action=='Clear target':
            self.cancel_maneuver(brake=True);self.target=None
        elif action=='Return beacon':self.route_home()
        elif action=='Clear waypoint':self.clear_waypoint()
        elif action=='Waypoint to target':self.waypoint_to_target()
        elif action=='Aim assist':
            self.settings['aim_assist']=not self.settings['aim_assist']
            self.persist_preferences()
            self.notify('Aim assist '+('ON: guns follow the selected hostile lead marker.' if self.settings['aim_assist'] else 'OFF: manual mouse aiming.'),4,CYAN)

    def visible_map_contacts(self):
        return [c for c in self.contacts() if not (c.kind=='enemy' and not self.settings['map_hostiles'])
                and not (c.kind=='loot' and not self.settings['map_loot'])
                and not (c.kind=='poi' and c.obj.resolved and not self.settings['map_cleared'])]

    def map_contact_at(self,point,projector):
        found=[(projector(c.pos).distance_to(point),c) for c in self.visible_map_contacts()]
        found=[(distance,c) for distance,c in found if distance<=14]
        return min(found,key=lambda item:item[0])[1] if found else None

    def select_world_contact(self,point):
        # The targeting panel and minimap are UI surfaces, not objects behind them.
        from flight_hud import COMPACT_TARGET
        if (self.selected_contact() and COMPACT_TARGET.collidepoint(point)) or point.y<145 or point.y>650:
            return
        found=[(c.pos.distance_to(point+self.camera),c) for c in self.contacts()]
        found=[(distance,c) for distance,c in found if distance<=c.radius]
        self.select_contact(min(found,key=lambda item:item[0])[1] if found else None)

    def route_navigation_event(self,event):
        if event.type==pygame.MOUSEBUTTONUP and event.button==2:
            self.map_drag=False
        if self.state!='flight':
            return False
        if self.show_map:
            if event.type==pygame.MOUSEWHEEL:
                pointer=self.mouse_position()
                self.map_view.zoom_at(1.25**event.y,pointer if MAP_RECT.collidepoint(pointer) else MAP_RECT.center)
                return True
            if event.type==pygame.MOUSEBUTTONDOWN:
                point=self.window_to_game(event.pos)
                for rect,action in self.map_buttons:
                    if event.button==1 and rect.collidepoint(point):
                        action();self.suppress_fire=True;return True
                if MAP_RECT.collidepoint(point):
                    if event.button==2:
                        self.map_drag=True;self.map_last_mouse=point
                    elif event.button in (1,3):
                        contact=self.map_contact_at(point,self.map_view.project)
                        if event.button==3:
                            self.select_contact(contact)
                        else:
                            world=self.map_view.unproject(point)
                            if 0<=world.x<=WORLD_SIZE.x and 0<=world.y<=WORLD_SIZE.y:
                                label=(contact.name+(' (last position)' if contact.kind=='enemy' else '')) if contact else 'Map waypoint'
                                self.set_waypoint(label,contact.pos if contact else world,close_map=False)
                    self.suppress_fire=True
                return True
            if event.type==pygame.MOUSEMOTION and self.map_drag:
                point=self.window_to_game(event.pos)
                self.map_view.pan(point-self.map_last_mouse);self.map_last_mouse=point
                return True
            if event.type==pygame.KEYDOWN:
                if event.key in (pygame.K_EQUALS,pygame.K_PLUS,pygame.K_KP_PLUS,pygame.K_MINUS,pygame.K_KP_MINUS):
                    self.map_view.zoom_at(1.25 if event.key in (pygame.K_EQUALS,pygame.K_PLUS,pygame.K_KP_PLUS) else .8,MAP_RECT.center)
                    return True
                if event.key==pygame.K_HOME:
                    self.map_view.center_on(self.player.pos);return True
                if event.key==pygame.K_END:
                    self.map_view.reset();return True
                if pygame.K_1<=event.key<=pygame.K_4:
                    self.toggle_map_layer(['map_labels','map_cleared','map_hostiles','map_loot'][event.key-pygame.K_1]);return True
        elif event.type==pygame.MOUSEBUTTONDOWN:
            point=self.window_to_game(event.pos)
            if MINIMAP_RECT.collidepoint(point) and event.button in (1,3):
                contact=self.map_contact_at(point,self.minimap_project)
                if event.button==3:self.select_contact(contact)
                else:
                    world=pygame.Vector2((point.x-MINIMAP_RECT.x)/MINIMAP_RECT.w*WORLD_SIZE.x,(point.y-MINIMAP_RECT.y)/MINIMAP_RECT.h*WORLD_SIZE.y)
                    self.set_waypoint(contact.name if contact else 'Map waypoint',contact.pos if contact else world)
                self.suppress_fire=True;return True
            if event.button==3:
                self.select_world_contact(point);return True
        if event.type==pygame.KEYDOWN:
            action=next((name for name,key in self.settings['bindings'].items() if key==event.key),None)
            if action in NAV_ACTIONS:
                self.navigation_action(action);return True
            if action=='Sector map' or action=='Interact' and self.near_beacon():
                self.open_travel();return True
        return False

    def toggle_map_layer(self,key):
        self.settings[key]=not self.settings[key]
        self.persist_preferences()

    def minimap_project(self,world):
        return pygame.Vector2(MINIMAP_RECT.x+world.x/WORLD_SIZE.x*MINIMAP_RECT.w,MINIMAP_RECT.y+world.y/WORLD_SIZE.y*MINIMAP_RECT.h)

    def draw_minimap(self):
        rect=MINIMAP_RECT
        draw.rect(self.screen,BG,rect)
        draw.rect(self.screen,EDGE,rect,1)
        player=self.minimap_project(self.player.pos)
        if self.waypoint and self.waypoint['system_id']==self.systems[self.current_system].system_id:
            wp=self.minimap_project(pygame.Vector2(self.waypoint['x'],self.waypoint['y']))
            draw.line(self.screen,(38,115,115),player,wp,1)
            draw.circle(self.screen,CYAN,wp,5,1)
        selected=self.selected_contact()
        for c in self.visible_map_contacts():
            point=self.minimap_project(c.pos)
            draw.circle(self.screen,c.color,point,4 if c.kind in ('station','beacon') else 2)
            if selected and c.kind==selected.kind and c.obj is selected.obj:
                draw.circle(self.screen,WHITE,point,6,1)
        draw.circle(self.screen,WHITE,player,3)

    def draw_map_overlay(self):
        self.map_buttons=[]
        self.page_panel('Tactical system map','Wheel / +/-: zoom | Middle drag: pan | Home: center ship | End: fit | Left click: waypoint | Right click: target')
        for i,(key,label) in enumerate((('map_labels','Labels'),('map_cleared','Cleared'),('map_hostiles','Hostiles'),('map_loot','Loot'))):
            rect=pygame.Rect(76+i*202,128,191,36)
            draw.rect(self.screen,CARD,rect,border_radius=6)
            self.text(f"{i+1}. {label}: {'On' if self.settings[key] else 'Off'}",rect.x+10,rect.y+7,rect.w-20,CYAN if self.settings[key] else DIM,self.small)
            self.map_buttons.append((rect,lambda name=key:self.toggle_map_layer(name)))
        close=pygame.Rect(902,128,294,36)
        draw.rect(self.screen,CARD,close,border_radius=6)
        self.text('Close map / Esc',close.x+10,close.y+7,close.w-20,WHITE,self.small)
        self.map_buttons.append((close,self.back))
        old_clip=self.screen.get_clip();self.screen.set_clip(MAP_RECT)
        self.screen.fill(BG,MAP_RECT)
        p1=self.map_view.project((0,0));p2=self.map_view.project(WORLD_SIZE)
        draw.rect(self.screen,(12,25,40),pygame.Rect(p1,p2-p1))
        for axis in range(0,5601,560):
            draw.line(self.screen,(28,42,58),self.map_view.project((axis,0)),self.map_view.project((axis,5600)))
            draw.line(self.screen,(28,42,58),self.map_view.project((0,axis)),self.map_view.project((5600,axis)))
        player=self.map_view.project(self.player.pos)
        draw.circle(self.screen,(35,72,80),player,max(1,round(self.sensor_range()*self.map_view.scale)),1)
        if self.waypoint and self.waypoint['system_id']==self.systems[self.current_system].system_id:
            wp=self.map_view.project((self.waypoint['x'],self.waypoint['y']))
            draw.line(self.screen,CYAN,player,wp,2)
            draw.circle(self.screen,CYAN,wp,12,2)
        selected=self.selected_contact()
        visible=[]
        for c in self.visible_map_contacts():
            point=self.map_view.project(c.pos)
            if not MAP_RECT.collidepoint(point):continue
            visible.append((c,point))
            size=7 if c.kind in ('station','beacon') else 5
            if c.kind=='enemy':
                draw.polygon(self.screen,RED,[point+(0,-7),point+(6,5),point+(-6,5)])
            elif c.kind in ('station','beacon'):
                draw.rect(self.screen,c.color,pygame.Rect(point.x-size,point.y-size,size*2,size*2),2)
            else:
                draw.circle(self.screen,c.color,point,size)
            if selected and c.kind==selected.kind and c.obj is selected.obj:
                draw.circle(self.screen,WHITE,point,11,2)
        draw.circle(self.screen,WHITE,player,6)
        if self.settings['map_labels']:
            self.draw_map_labels(visible,selected,player)
        self.screen.set_clip(old_clip)
        draw.rect(self.screen,EDGE,MAP_RECT,1)
        self.draw_target_panel(pygame.Rect(902,177,294,450),in_map=True)
        self.text(f'Zoom {self.map_view.zoom:.2f}x | Sensor range {int(self.sensor_range())} m | Hostiles / loot show within sensor range.',76,631,1120,DIM,self.small)
        if not self.notifications:
            self.text('Squares: station/beacon | Triangles: hostiles | Circles: sites/loot | White: your ship',76,657,1120,DIM,self.small)

    def draw_map_labels(self,visible,selected,player):
        # Selected and hovered contacts get first choice of the available space.
        pointer=self.mouse_position()
        hovered=min(visible,key=lambda item:item[1].distance_to(pointer),default=None)
        hovered=hovered[0] if hovered and hovered[1].distance_to(pointer)<=14 else None
        def priority(item):
            c,point=item
            chosen=selected and c.kind==selected.kind and c.obj is selected.obj
            return (0 if c is hovered else 1 if chosen else 2 if c.kind in ('station','beacon') else 3,point.distance_to(player))
        occupied=[pygame.Rect(point.x-9,point.y-9,18,18) for _,point in visible]
        occupied.append(pygame.Rect(player.x-9,player.y-9,18,18))
        bounds=MAP_RECT.inflate(-6,-6)
        for c,point in sorted(visible,key=priority):
            width=min(240,self.small.size(c.name)[0]);height=self.small.get_linesize()+2
            positions=((point.x+14,point.y-height/2),(point.x-width-14,point.y-height/2),
                       (point.x+14,point.y+12),(point.x-width-14,point.y+12),
                       (point.x+14,point.y-height-12),(point.x-width-14,point.y-height-12))
            for x,y in positions:
                rect=pygame.Rect(x,y,width,height)
                if bounds.contains(rect) and not any(rect.colliderect(other) for other in occupied):
                    draw.rect(self.screen,(12,25,40),rect)
                    self.text(c.name,rect.x,rect.y,width,c.color,self.small)
                    occupied.append(rect.inflate(6,4))
                    break

    def draw_brackets(self,position,radius,color):
        rect=pygame.Rect(position.x-radius,position.y-radius,radius*2,radius*2)
        for x,y,sx,sy in ((rect.left,rect.top,1,1),(rect.right,rect.top,-1,1),(rect.left,rect.bottom,1,-1),(rect.right,rect.bottom,-1,-1)):
            draw.line(self.screen,color,(x,y),(x+sx*12,y),2)
            draw.line(self.screen,color,(x,y),(x,y+sy*12),2)

    def draw_target_panel(self,rect=TARGET_RECT,in_map=False):
        draw.rect(self.screen,PANEL,rect,border_radius=8)
        contact=self.selected_contact()
        x,y,width=rect.x+14,rect.y+12,rect.w-28
        self.text('SELECTED TARGET',x,y,width,CYAN,self.small);y+=31
        if not contact:
            self.text('No target selected',x,y,width,WHITE,self.font,2);y+=58
            nearest=pygame.key.name(self.settings['bindings']['Nearest hostile']).upper()
            cycle=pygame.key.name(self.settings['bindings']['Cycle hostile']).upper()
            self.text(f'Right-click an object. {nearest}: nearest hostile. {cycle}: next hostile.',x,y,width,DIM,self.small,4)
            return
        y+=self.text(contact.name,x,y,width,WHITE,self.font,2)+7
        distance=contact.pos.distance_to(self.player.pos)
        self.text(f'{contact.kind.title()} | {int(distance)} m',x,y,width,contact.color,self.small);y+=29
        if contact.kind=='enemy':
            obj=contact.obj
            for label,value,max_value,color in (('Hull',obj.hull,obj.hull_max,RED),('Shield',obj.shield,obj.shield_max,CYAN)):
                draw.rect(self.screen,EDGE,(x,y+23,width,5))
                draw.rect(self.screen,color,(x,y+23,max(0,min(width,round(width*value/max(1,max_value)))),5))
                self.text(f'{label}: {max(0,int(value))}/{int(max_value)}',x,y,width,color,self.small);y+=36
            weapon=self.catalog['weapons'][self.player.current_weapon()]
            solution=self.target_solution()
            self.text(f"Weapon range: {weapon['range']} m",x,y,width,DIM,self.small);y+=28
            ready=('READY' if self.player.can_fire() else
                   'COOLDOWN' if self.player.weapon_cooldowns[self.player.current_weapon()]>0 else
                   'LOW ENERGY' if self.player.energy<self.player.weapon_energy_cost(self.player.current_weapon()) else 'DISABLED')
            self.text(('Lead OK | '+ready) if solution else 'No lead in weapon range',x,y,width,
                      GREEN if solution and self.player.can_fire() else YELLOW,self.small)
        else:
            self.text(contact.detail,x,y,width,DIM,self.small,3)
        if in_map:
            status='ON' if self.settings['aim_assist'] else 'OFF'
            self.text(f'Aim assist: {status}',x,rect.bottom-119,width,CYAN,self.small)
            button=pygame.Rect(x,rect.bottom-86,width,36)
            draw.rect(self.screen,CARD,button,border_radius=6)
            self.text('Waypoint to target',button.x+9,button.y+7,button.w-18,WHITE,self.small)
            self.map_buttons.append((button,self.waypoint_to_target))
            command=pygame.Rect(x,rect.bottom-44,width,34)
            draw.rect(self.screen,CARD,command,border_radius=6)
            self.text('Flight commands',command.x+9,command.y+5,command.w-18,WHITE,self.small)
            self.map_buttons.append((command,self.open_flight_commands))

    def draw_navigation(self):
        origin=self.player.pos-self.camera
        safe=pygame.Rect(34,170,860,475)
        if self.waypoint and self.waypoint['system_id']==self.systems[self.current_system].system_id:
            pos=pygame.Vector2(self.waypoint['x'],self.waypoint['y']);delta=pos-self.player.pos
            marker,offscreen=edge_indicator(pos-self.camera,origin,safe)
            draw.circle(self.screen,CYAN,marker,13,2)
            if offscreen and delta.length_squared()>1:
                direction=delta.normalize();side=direction.rotate(90)
                draw.polygon(self.screen,CYAN,[marker+direction*20,marker-direction*4+side*6,marker-direction*4-side*6])
            closing=self.player.vel.dot(delta.normalize()) if delta.length_squared()>1 else 0
            eta=f'ETA {math.ceil(delta.length()/closing)}s' if closing>5 else 'Moving away' if closing < -5 else 'No closing speed'
            arrival='ARRIVED' if delta.length()<=self.waypoint.get('arrival_radius',75) else eta
            self.text(f"{self.waypoint['label']} | {int(delta.length())} m | {arrival}",360,24,680,CYAN,self.small)
        poi,station=self.nearest_interactable()
        key=pygame.key.name(self.settings['bindings']['Interact']).upper()
        if station or poi or self.near_beacon():
            label='Dock at station' if station else 'Use jump beacon' if self.near_beacon() else f'Read {poi.name}' if poi.discovery_id and poi.resolved else f'Investigate {poi.name}' if poi.discovery_id or poi.survey_site else 'Silent Forge briefing' if poi.story_id else f'Extract {poi.name}' if poi.resource_id and not poi.resolved else f'Explore {poi.name}' if not poi.resolved else 'Site cleared'
            self.text(f'[{key}] {label}',360,54,660,GREEN,self.small)
        assist_key=pygame.key.name(self.settings['bindings']['Aim assist']).upper()
        self.text(f"[{assist_key}] Aim assist: {'ON' if self.settings['aim_assist'] else 'OFF'}",938,478,326,CYAN if self.settings['aim_assist'] else DIM,self.small)
        contact=self.selected_contact()
        if contact:
            point=contact.pos-self.camera
            marker,offscreen=edge_indicator(point,origin,safe)
            self.draw_brackets(marker,16 if offscreen else min(60,contact.radius),contact.color)
            if offscreen:
                delta=contact.pos-self.player.pos
                if delta.length_squared()>1:
                    direction=delta.normalize();side=direction.rotate(90)
                    draw.polygon(self.screen,contact.color,[marker+direction*26,marker+direction*12+side*6,marker+direction*12-side*6])
                self.text(f'{int(contact.pos.distance_to(self.player.pos))} m',marker.x-30,marker.y+24,120,contact.color,self.small)
            solution=self.target_solution()
            if solution:
                aim=solution[0]-self.camera
                if pygame.Rect(0,165,925,480).collidepoint(aim):
                    draw.circle(self.screen,GREEN,aim,8,1)
                    draw.line(self.screen,GREEN,aim+(-12,0),aim+(12,0),1)
                    draw.line(self.screen,GREEN,aim+(0,-12),aim+(0,12),1)
        self.draw_target_panel()
        tracked=next((m for m in self.missions if m.mission_id==self.tracked_mission and m.active and not m.claimed),None)
        if not tracked:tracked=next((m for m in self.missions if m.active and not m.claimed),None)
        story_shown = self.draw_expedition_tracker()
        if tracked and not story_shown:
            draw.rect(self.screen,PANEL,(18,348,450,113),border_radius=8)
            self.text('TRACKED MISSION',32,359,420,CYAN,self.small)
            self.text(tracked.title,32,386,420,WHITE,self.small)
            system=next(s.name for s in self.systems if s.system_id==tracked.system_id)
            self.text(f'{system} | {tracked.status()}',32,414,420,DIM,self.small,2)

    def draw_jump_beacon(self):
        if not self.systems[self.current_system].has_station:
            pos=WORLD_SIZE/2-self.camera
            self.screen.blit(self.assets.beacon,self.assets.beacon.get_rect(center=pos))
            draw.circle(self.screen,CYAN,pos,100,1)
            key=pygame.key.name(self.settings['bindings']['Interact']).upper()
            self.text(f'Jump beacon [{key}]',pos.x-110,pos.y+65,240,CYAN,self.small)

    def navigation_rows(self):
        contacts=self.contacts()
        filters={'Sites':('station','beacon','poi'),'Hostiles':('enemy',),'Loot':('loot',)}
        if self.navigation_filter=='Resources':
            contacts=[c for c in contacts if c.kind=='poi' and c.obj.resource_id]
        elif self.navigation_filter=='Discoveries':
            contacts=[c for c in contacts if c.kind=='poi' and (c.obj.discovery_id or c.obj.survey_site)]
        elif self.navigation_filter in filters:
            contacts=[c for c in contacts if c.kind in filters[self.navigation_filter]]
        return sorted(contacts,key=lambda c:c.pos.distance_to(self.player.pos))

    def navigation_items(self):
        return [(c.name,c.pos,c.detail) for c in self.navigation_rows()]

    def choose_navigation_contact(self,c):
        self.select_contact(c)
        if c.kind=='enemy':
            self.show_map=False;self.open_menu('flight')
        else:
            self.set_waypoint(c.name,c.pos)
            if not self.docked:self.start_maneuver('approach')

    def menu_navigation(self):
        self.page_panel('Contacts and navigation','Choose a site to approach automatically; move to cancel. Hostiles select a target.')
        for i,label in enumerate(('All','Discoveries','Resources','Sites','Hostiles','Loot')):
            def choose(value=label):
                self.navigation_filter=value;self.navigation_page=0;self.ui_state=None
            self.button((76+i*188,124,180,40),label,choose,accent=self.navigation_filter==label)
        rows=self.navigation_rows()
        self.navigation_page=min(self.navigation_page,max(0,(len(rows)-1)//5))
        for i,c in enumerate(rows[self.navigation_page*5:self.navigation_page*5+5]):
            rect=pygame.Rect(76,181+i*78,1122,70)
            self.button(rect,'',lambda item=c:self.choose_navigation_contact(item),c.detail)
            self.text(f'{c.name} / {int(c.pos.distance_to(self.player.pos))} m',rect.x+14,rect.y+5,1090,c.color)
            self.text(c.detail,rect.x+14,rect.y+38,1090,DIM,self.small)
        if not rows:self.text('No contacts in this category. Explore or scan to find more.',90,205,1090,DIM)
        self.page_footer(self.navigation_page,len(rows),5)
        self.button((270,604,230,44),'Clear waypoint',self.clear_waypoint)

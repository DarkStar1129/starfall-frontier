"""Combat balance and one-shot destruction/recovery flow."""
import math
import pygame
from rendering import draw
from interface import PANEL, WHITE, DIM, CYAN, RED

DESTRUCTION_SECONDS = 2.5
RECOVERY_SECONDS = 5.0
# Half the incoming damage of v3.15/v3.16 at every difficulty.
HOSTILE_DAMAGE = (.25, .30, .35, .40, .425)
NORMAL_FIRE_DELAY = 2.4
BOSS_FIRE_DELAY = 2.0


def enemy_fire_delay(base, boss=False):
    return base * (BOSS_FIRE_DELAY if boss else NORMAL_FIRE_DELAY)


class CombatMixin:
    def hostile_damage_scale(self):
        difficulty = self.systems[self.current_system].difficulty
        return HOSTILE_DAMAGE[max(0,min(len(HOSTILE_DAMAGE)-1,difficulty-1))]

    def take_hostile_damage(self, amount):
        return self.player.take_damage(amount*self.hostile_damage_scale())

    def begin_destruction(self):
        if getattr(self,'defeat_active',False):return
        self.defeat_active=True
        self.player.hull=0
        self.player.shield=0
        self.player.vel=pygame.Vector2()
        self.player.dead_timer=min(DESTRUCTION_SECONDS,max(0,self.player.dead_timer)) or DESTRUCTION_SECONDS
        self.player.recovery_timer=0
        self.cancel_maneuver()
        self.stop_extraction()
        self.target=None
        self.waypoint=None
        self.show_map=False
        self.docked=False
        self.suppress_fire=True
        self.audio.reset()
        if hasattr(self,'fx'):
            self.fx.explosion(self.player.pos,48,(255,170,90))
        self.play_sound('explosion')

    def update_destruction(self, dt):
        self.begin_destruction()
        self.player.dead_timer=max(0,self.player.dead_timer-dt)
        if self.player.dead_timer>0:return
        lost=self.player.respawn(protected_scrap=self.reserved_material('scrap'))
        self.defeat_active=False
        # Clear incoming ordnance so recovery never starts inside a mine/projectile.
        self.projectiles=[]
        self.mines=[m for m in self.mines if m.pos.distance_to(self.player.pos)>600]
        self.scan_ring=0
        self.suppress_fire=True
        self.audio.reset()
        self.notify(f'Ship recovered at departure point. Lost {lost} surplus scrap. Recovery shield: 5 seconds.',7,CYAN)
        self.autosave('ship recovered')

    def route_destruction_event(self,event):
        if self.state!='flight' or self.player.hull>0:return False
        # Pause, save/load, display recovery and quit remain available. No flight actions.
        if event.type in (pygame.QUIT,pygame.WINDOWFOCUSLOST,pygame.WINDOWFOCUSGAINED,pygame.VIDEORESIZE,pygame.WINDOWSIZECHANGED):return False
        if event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_F5,pygame.K_F9,pygame.K_F11,self.settings['bindings']['Pause']):return False
        return True

    def draw_combat_status(self):
        if self.state!='flight' or self.show_map:return
        if self.player.hull<=0:
            shade=pygame.Surface((1280,720),pygame.SRCALPHA);shade.fill((3,8,16,175))
            self.screen.blit(shade,(0,0))
            draw.rect(self.screen,PANEL,(260,224,760,240),border_radius=14)
            self.text('SHIP DESTROYED',294,250,692,RED,self.big)
            self.text(f'Emergency recovery in {max(0,self.player.dead_timer):.1f}s',294,298,692,WHITE)
            self.text('Tow cost: up to 10 surplus scrap. Mission cargo, fitted equipment, and station storage are protected.',294,341,692,DIM,self.small,3)
            self.text('Esc pauses recovery. Save / load remains available.',294,421,692,DIM,self.small)
        elif self.player.recovery_timer>0:
            self.text(f'Recovery shield: {self.player.recovery_timer:.1f}s',274,138,650,CYAN,self.small)

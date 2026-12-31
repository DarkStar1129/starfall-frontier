"""Combat balance and one-shot destruction/recovery flow."""
import uuid
import pygame
from rendering import draw
from interface import PANEL, WHITE, DIM, CYAN, RED, YELLOW
from arena import wave_damage, wave_lead
from passengers import HUNTER_LEAD, HUNTER_TAG
from warlord_data import rematch_lead

DESTRUCTION_SECONDS = 2.5
WRECK_MARKER = ':lost:'   # resource identities of the player's own wrecks
MAX_WRECK_STOCK = 1000    # resource-site stock limit (see industry.validate_resource_fields)
MIN_WRECK_UNITS = 2       # smaller leftovers are not worth a trip back


def is_player_wreck(poi):
    return WRECK_MARKER in getattr(poi, 'resource_id', '')

RECOVERY_SECONDS = 5.0
# Half the incoming damage of v3.15/v3.16 at every difficulty.
HOSTILE_DAMAGE = (.25, .30, .35, .40, .425)
# Credits charged to recover a lost ship: base + step per system difficulty, times the
# campaign difficulty's recovery_fee multiplier. Never more than the credits on hand.
RECOVERY_FEE_BASE = 60
RECOVERY_FEE_STEP = 20
NORMAL_FIRE_DELAY = 2.4
BOSS_FIRE_DELAY = 2.0


def enemy_fire_delay(base, boss=False):
    return base * (BOSS_FIRE_DELAY if boss else NORMAL_FIRE_DELAY)


class CombatMixin:
    def hostile_damage_scale(self):
        if self.arena:
            return wave_damage(self.arena['wave'],self.arena['clock'])*self.difficulty()['damage']
        difficulty = self.systems[self.current_system].difficulty
        return HOSTILE_DAMAGE[max(0,min(len(HOSTILE_DAMAGE)-1,difficulty-1))]*self.difficulty()['damage']*self.ng_hostile_damage()

    def hostile_lead(self, enemy=None):
        """How far ahead of a moving ship hostiles aim: 0 where it is, 1 where it will be."""
        lead = self.difficulty()['lead']
        if enemy is not None and enemy.rank:
            lead += rematch_lead(enemy.rank)
        elif enemy is not None and enemy.name.startswith(HUNTER_TAG):
            lead += HUNTER_LEAD
        elif self.arena:
            lead += wave_lead(self.arena['wave'])
        return min(1.0,lead)

    def recovery_fee(self):
        """Credits a recovery here would cost (before the cap at the credits on hand)."""
        base = RECOVERY_FEE_BASE + RECOVERY_FEE_STEP * self.systems[self.current_system].difficulty
        return round(base * self.difficulty()['recovery_fee'])

    def take_hostile_damage(self, amount):
        return self.player.take_damage(amount*self.hostile_damage_scale())

    def begin_destruction(self):
        if getattr(self,'defeat_active',False) or self.second_chance():return
        self.defeat_active=True
        self.record_stat('ships_lost')
        self.log_ship_lost()
        self.end_fight(lost=True)
        self.clear_abilities()
        self.special_player_lost()
        self.traffic_player_lost()
        self.smuggling_player_lost()
        self.boarding_player_lost()
        self.passengers_player_lost()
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
        if self.ironman():
            self.end_ironman_campaign()
            return
        death=self.player.pos.copy()
        self.leave_warlord()
        self.leave_finale()
        lost=self.player.respawn(protected_scrap=self.reserved_material('scrap'))
        self.player.hull=self.repair_limit()
        fee=min(self.recovery_fee(),max(0,self.player.credits))
        self.player.credits-=fee
        dropped=self.leave_cargo_wreck(death)
        self.defeat_active=False
        # Clear incoming ordnance so recovery never starts inside a mine/projectile.
        self.projectiles=[]
        self.mines=[m for m in self.mines if m.pos.distance_to(self.player.pos)>600]
        self.scan_ring=0
        self.suppress_fire=True
        self.audio.reset()
        self.notify(f'Ship recovered at departure point. Recovery fee {fee} credits; towing cost {lost} surplus scrap. Recovery shield: 5 seconds.',9,CYAN)
        if dropped:
            cargo=', '.join(f'{n} {k.replace("_"," ")}' for k,n in dropped.items())
            tools='Recover it with a salvage tool'+(' and a mining laser for the ore pod.' if 'ore' in dropped else '.')
            self.notify(f'Your wreck holds {cargo}. Waypoint set. {tools}',9,CYAN)
        self.autosave('ship recovered')

    def leave_cargo_wreck(self, pos):
        """Move a share of the unreserved trade cargo (half on Standard) into wrecks at the death site.

        Silent Forge reserves, credits, research data and fragments stay aboard.
        Ore goes into a mineable pod and everything else into one salvage wreck,
        because a resource site holds either ore or salvage, never both.
        """
        from industry import SELL_PRICES
        dropped={}
        for key in SELL_PRICES:
            count=min(MAX_WRECK_STOCK,int(self.sellable_material(key)*self.difficulty()['wreck_share']))
            if count>=MIN_WRECK_UNITS:
                self.player.inventory[key]-=count
                dropped[key]=count
        if not dropped:
            return {}
        self.player.recalculate_stats()
        sid=self.systems[self.current_system].system_id
        sites=[]
        if 'ore' in dropped:
            sites.append(self.create_resource('mining',pos+pygame.Vector2(-100,45),'Your wreck: ore pod',{'ore':dropped['ore']},f'{sid}{WRECK_MARKER}{uuid.uuid4().hex}'))
        salvage={k:n for k,n in dropped.items() if k!='ore'}
        if salvage:
            sites.append(self.create_resource('salvage',pos+pygame.Vector2(100,-45),'Your wreck',salvage,f'{sid}{WRECK_MARKER}{uuid.uuid4().hex}'))
        for site in sites:
            site.discovered=True
            site.reward_hint='your lost cargo'
        self.set_waypoint('Your wreck',sites[-1].pos,close_map=False)
        # Destroyed next to the departure point: no instant "Arrived" message.
        self.waypoint_arrived=self.player.pos.distance_to(sites[-1].pos)<=self.waypoint['arrival_radius']
        return dropped

    def route_destruction_event(self,event):
        if self.state!='flight' or self.player.hull>0:return False
        # Pause, save/load, display recovery and quit remain available. No flight actions.
        if event.type in (pygame.QUIT,pygame.WINDOWFOCUSLOST,pygame.WINDOWFOCUSGAINED,pygame.VIDEORESIZE,pygame.WINDOWSIZECHANGED):return False
        if event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_F5,pygame.K_F9,pygame.K_F11,self.settings['bindings']['Pause']):return False
        return True

    def draw_combat_status(self):
        if self.state!='flight' or self.show_map:return
        if self.simulation:
            self.draw_simulation_status()
            return
        if self.player.hull<=0:
            self.screen.shade((3,8,16),175)
            draw.rect(self.screen,PANEL,(260,224,760,240),border_radius=14)
            self.text('SHIP DESTROYED',294,250,692,RED,self.big)
            self.text(f'Emergency recovery in {max(0,self.player.dead_timer):.1f}s',294,298,692,WHITE)
            self.text(self.destroyed_by_text(),660,264,340,YELLOW,self.small)
            share={.25:'A quarter of',.5:'Half',.75:'Three quarters of'}.get(self.difficulty()['wreck_share'],'Part of')
            self.text(f'Recovery fee: {min(self.recovery_fee(),max(0,self.player.credits))} credits and up to 10 surplus scrap. {share} your other unreserved cargo stays in a wreck here. Mission cargo, equipment, and station storage are protected.',294,341,692,DIM,self.small,3)
            self.text('Esc pauses recovery. Save / load remains available.',294,421,692,DIM,self.small)
        elif self.player.recovery_timer>0:
            self.text(f'Recovery shield: {self.player.recovery_timer:.1f}s',274,138,650,CYAN,self.small)

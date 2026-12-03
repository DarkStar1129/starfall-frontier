"""Lethal damage, recovery, old saves, and encounter pressure regressions."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
import copy
import json
import tempfile
import unittest
from collections import defaultdict
from unittest.mock import patch
from pathlib import Path
import pygame
import main
from combat import DESTRUCTION_SECONDS, RECOVERY_SECONDS

class CombatTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.g=main.Game(data_dir=self.tmp.name,start_menu=False,audio_enabled=False)
        self.g.settings['autosave']=False
        self.g.enemies=[];self.g.mines=[];self.g.projectiles=[];self.g.loot=[]
        self.p=self.g.player

    def tick(self,seconds):
        with patch('pygame.key.get_pressed',return_value=defaultdict(bool)),patch('pygame.mouse.get_pressed',return_value=(False,False,False)):
            for _ in range(round(seconds*60)):self.g.update(1/60)

    def lethal(self):
        self.p.take_damage(9999);self.g.begin_destruction()

    def shot(self,damage=500):
        return main.Projectile(self.p.pos.copy(),pygame.Vector2(),damage,'enemy',(255,0,0),10,4,'pulse_laser')

    def test_shield_spillover_and_hull_clamp(self):
        self.p.shield=10;self.p.hull=20
        self.assertEqual(self.p.take_damage(25),25)
        self.assertEqual((self.p.shield,self.p.hull),(0,5))
        self.assertEqual(self.p.take_damage(1000),5)
        self.assertEqual((self.p.hull,self.p.dead_timer),(0,DESTRUCTION_SECONDS))

    def test_repeated_hits_cannot_reset_timer(self):
        self.lethal();self.tick(1)
        timer=self.p.dead_timer
        for _ in range(100):self.p.take_damage(900)
        self.assertEqual(self.p.dead_timer,timer)
        self.assertEqual(self.p.hull,0)
        self.tick(1.6)
        self.assertEqual(self.p.hull,self.p.stats['hull_max'])
        self.assertEqual(self.p.inventory['scrap'],2)

    def test_destroyed_player_cannot_move_fire_or_regenerate(self):
        self.lethal();pos=self.p.pos.copy();energy=self.p.energy
        self.p.update(.5,defaultdict(bool,{pygame.K_w:True,pygame.K_LSHIFT:True}),pos+(100,0),False)
        self.assertEqual(self.p.pos,pos);self.assertEqual(self.p.vel,pygame.Vector2())
        self.assertEqual(self.p.hull,0);self.assertEqual(self.p.shield,0)
        self.assertEqual(self.p.energy,energy);self.assertFalse(self.p.can_fire());self.assertIsNone(self.p.fire())

    def test_actual_projectile_kill_stops_loot_and_extraction(self):
        self.p.shield=0;self.p.hull=1
        self.g.extraction_target=next(p for p in self.g.pois if p.resource_id)
        self.g.loot=[main.Loot('credits',50,self.p.pos.copy())]
        self.g.projectiles=[self.shot(),self.shot()]
        credits=self.p.credits;self.tick(1/60)
        self.assertTrue(self.g.defeat_active);self.assertEqual(self.p.hull,0)
        self.assertIsNone(self.g.extraction_target);self.assertEqual(self.p.credits,credits)
        self.tick(2.6);self.assertEqual(self.p.inventory['scrap'],2)
        self.assertFalse(self.g.defeat_active)

    def test_recovery_protection_expires_and_prevents_repeat_loss(self):
        self.lethal();self.tick(2.5+1/60)
        self.assertGreater(self.p.recovery_timer,4.9)
        self.assertEqual(self.p.take_damage(9999),0)
        self.tick(5.1);self.p.take_damage(9999)
        self.assertEqual(self.p.hull,0);self.tick(2.6)
        self.assertEqual(self.p.inventory['scrap'],0)

    def test_recovery_clears_ordnance_and_returns_to_departure_point(self):
        self.p.pos=pygame.Vector2(4500,4400);self.lethal()
        self.g.projectiles=[self.shot()]
        self.g.mines=[main.Mine(pygame.Vector2(2800,2980)),main.Mine(pygame.Vector2(500,500))]
        self.tick(2.6)
        self.assertTrue(self.g.departure_ready());self.assertFalse(self.g.projectiles)
        self.assertEqual(len(self.g.mines),1)
        self.assertEqual(self.g.mines[0].pos,pygame.Vector2(500,500))

    def test_mission_scrap_and_station_stock_protected(self):
        self.g.expedition['stage']=3
        before=copy.deepcopy(self.g.hangars)
        self.assertEqual(self.g.reserved_material('scrap'),8)
        self.lethal();self.tick(2.6)
        self.assertEqual(self.p.inventory['scrap'],8)
        self.assertEqual(self.g.hangars,before)
        self.assertEqual(self.p.cargo_used,8)

    def test_defeat_blocks_flight_commands_but_allows_pause(self):
        self.lethal()
        for key in (pygame.K_e,pygame.K_g,pygame.K_q,pygame.K_j,pygame.K_b):
            e=pygame.event.Event(pygame.KEYDOWN,key=key)
            self.assertTrue(self.g.route_destruction_event(e))
        self.assertFalse(self.g.route_destruction_event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE)))
        self.g.open_pause();timer=self.p.dead_timer;self.tick(1)
        self.assertEqual(self.p.dead_timer,timer)
        self.g.back();self.tick(2.6);self.assertGreater(self.p.hull,0)

    def test_balance_applies_to_existing_projectiles_and_mines(self):
        for difficulty,scale in enumerate((.25,.30,.35,.40,.425),1):
            self.g.systems[0].difficulty=difficulty
            self.p.shield=0;self.p.hull=125
            self.assertAlmostEqual(self.g.take_hostile_damage(20),20*scale)
        self.g.systems[0].difficulty=1;self.p.hull=125;self.p.shield=0
        self.g.projectiles=[self.shot(20)]
        self.tick(1/60)
        self.assertAlmostEqual(self.p.hull,120+self.p.stats['shield_regen']/60)
        self.p.hull=125;self.p.shield=0
        mine=main.Mine(self.p.pos.copy(),damage=20);mine.armed=0
        self.g.mines=[mine];self.tick(1/60)
        self.assertAlmostEqual(self.p.hull,120+self.p.stats['shield_regen']/60)

    def test_distant_enemies_do_not_chase_or_summon(self):
        e=main.Enemy('drone_controller',self.p.pos+pygame.Vector2(1800,0),1)
        e.special_cd=0;pos=e.pos.copy()
        for _ in range(600):
            shot,summons,mines=e.update(1/60,self.p,.5)
            self.assertIsNone(shot);self.assertFalse(summons);self.assertFalse(mines)
        self.assertEqual(e.pos,pos)
        e.pos=self.p.pos+pygame.Vector2(450,0)
        shot,summons,mines=e.update(1/60,self.p,.5)
        self.assertTrue(summons)

    def test_normal_and_boss_firing_intervals_are_slower(self):
        for kind,mult in (('raider_scout',2.4),('grim_voss',2)):
            e=main.Enemy(kind,self.p.pos+pygame.Vector2(200,0),1);e.cooldown=0
            shot,_,_=e.update(0,self.p,.5)
            self.assertIsNotNone(shot)
            self.assertAlmostEqual(e.cooldown,main.WEAPONS[e.weapon_id]['cooldown']*e.cooldown_mult*mult)

    def test_normal_and_boss_beam_cooldowns_are_slower(self):
        for kind,mult in (('cult_beamship',2.4),('hollow_prophet',2)):
            e=main.Enemy(kind,self.p.pos+pygame.Vector2(200,0),1)
            e.charge_time=.01
            shot,_,_=e.update(.02,self.p,.7)
            self.assertIsNotNone(shot)
            self.assertAlmostEqual(e.cooldown,(main.WEAPONS[e.weapon_id]['cooldown']*e.cooldown_mult+1)*mult)

    def test_ramming_respects_damage_scale(self):
        e=main.Enemy('cutter_drone',self.p.pos.copy(),1)
        self.p.shield=0;before=self.p.hull
        e.update(.1,self.p,.5)
        self.assertEqual(before-self.p.hull,1)

    def test_old_negative_hull_save_recovers(self):
        data=self.g.snapshot();data['player']['hull']=-900;data['player']['dead_timer']=2.5
        data['player'].pop('recovery_timer',None)
        path=Path(self.tmp.name)/'negative.json';path.write_text(json.dumps(data))
        self.assertTrue(self.g.load_game(path));self.p=self.g.player
        self.assertEqual(self.p.hull,0)
        self.tick(2.6);self.assertGreater(self.p.hull,0)
        self.assertEqual(self.p.inventory['scrap'],2)

    def test_save_reload_countdown_and_recovery_shield(self):
        self.lethal();self.tick(1);timer=self.p.dead_timer
        self.assertTrue(self.g.save_game());self.assertTrue(self.g.load_game());self.p=self.g.player
        self.assertAlmostEqual(self.p.dead_timer,timer)
        self.tick(1.6);shield=self.p.recovery_timer
        self.g.save_game();self.g.load_game();self.p=self.g.player
        self.assertAlmostEqual(self.p.recovery_timer,shield)
        self.assertEqual(self.p.take_damage(500),0)

    def test_recovery_timer_validation(self):
        for bad in (-1,6,True,'5'):
            data=self.g.snapshot();data['player']['recovery_timer']=bad
            with self.assertRaises(ValueError):self.g.prepare_load(data)

    def test_defeat_screen_large_text(self):
        self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        self.lethal();self.g.draw()
        pygame.image.save(self.g.screen,'/tmp/starfall-defeat.png')

if __name__=='__main__':unittest.main()

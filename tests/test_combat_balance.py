"""Encounter-level pressure checks for the gentler combat tuning."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
import math
import random
import tempfile
import unittest
from collections import defaultdict
from unittest.mock import patch
import main

class CombatBalanceTests(unittest.TestCase):
    def encounter(self, previous=False):
        with tempfile.TemporaryDirectory() as d:
            g=main.Game(data_dir=d,start_menu=False,audio_enabled=False)
            g.settings['autosave']=False;g.pois=[];g.loot=[];g.mines=[];g.projectiles=[]
            g.systems[0].hazard='Clear'
            random.seed(123)
            g.enemies=[main.Enemy('raider_gunship',g.player.pos+main.Vec2(300,0).rotate(i*90),1) for i in range(4)]
            for e in g.enemies:e.cooldown=.8
            if previous:g.hostile_damage_scale=lambda:.5
            delay=(lambda base,boss=False:base*(1 if boss else 1.2)) if previous else main.enemy_fire_delay
            with patch('ships.enemy_fire_delay',side_effect=delay),patch('pygame.key.get_pressed',return_value=defaultdict(bool)),patch('pygame.mouse.get_pressed',return_value=(False,False,False)):
                for frame in range(900):
                    g.update(1/60)
                    if g.player.hull<=0:return frame/60,0
            return 15,g.player.hull

    def test_starter_survives_four_gunships_longer_than_previous_balance(self):
        old_time,_=self.encounter(previous=True)
        new_time,hull=self.encounter()
        self.assertLess(old_time,10)
        self.assertEqual(new_time,15)
        self.assertGreater(hull,60)

    def test_projectile_count_halved_for_standard_scout(self):
        p=main.Player();e=main.Enemy('raider_scout',p.pos+main.Vec2(200,0),1)
        e.cooldown=0;shots=0
        for _ in range(600):
            shot,_,_=e.update(1/60,p,.25)
            shots+=shot is not None
        # Previously about 37 shots in ten seconds; now about 19.
        self.assertGreaterEqual(shots,16)
        self.assertLessEqual(shots,20)

    def test_boss_both_phases_get_longer_recovery_between_shots(self):
        p=main.Player()
        for fraction,minimum in ((1,3),(.4,1.8)):
            e=main.Enemy('forge_warden',p.pos+main.Vec2(300,0),1)
            e.hull=e.hull_max*fraction;e.charge_time=.01
            shot,_,_=e.update(.02,p,.3)
            self.assertIsNotNone(shot)
            self.assertAlmostEqual(e.cooldown,minimum)

    def test_new_enemies_offer_reaction_time_and_summons_are_spaced(self):
        p=main.Player()
        e=main.Enemy('drone_controller',p.pos+main.Vec2(300,0),1)
        self.assertGreaterEqual(e.cooldown,.8)
        e.special_cd=0
        _,summons,_=e.update(1/60,p,.25)
        self.assertTrue(summons)
        self.assertGreaterEqual(e.special_cd,10)
        e=main.Enemy('cult_minelayer',p.pos+main.Vec2(300,0),1);e.special_cd=0
        _,_,mines=e.update(1/60,p,.25)
        self.assertTrue(mines);self.assertEqual(e.special_cd,8)

if __name__=='__main__':unittest.main()

"""Flight-controller behavior through the real update loop and saved campaigns."""
import contextlib
import copy
import io
import json
import os
import random
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from preferences import DEFAULT_BINDINGS, rebind, load_settings, save_settings


class ManeuverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []
        self.g.systems[0].hazard = 'Clear'
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def tick(self, seconds, fps=60):
        for _ in range(round(seconds*fps)): self.g.update(1/fps)

    def station(self, offset=(1000, 0)):
        self.g.player.pos = self.g.station_pos + main.Vec2(offset)
        self.g.player.vel = main.Vec2()
        self.g.select_contact(self.g.home_contact())

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0))
        self.g.handle_events()

    def click(self, point):
        r=self.g.viewport()
        window=(round(r.x+point[0]/1280*r.w),round(r.y+point[1]/720*r.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=window))
        self.g.handle_events()

    def menu_click(self, label):
        self.g.draw(); b=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(b['enabled']);self.click(b['rect'].center)

    def enemy(self):
        e=main.Enemy('raider_scout',self.g.player.pos+main.Vec2(450,0));self.g.enemies=[e]
        self.g.select_contact(next(c for c in self.g.contacts() if c.obj is e));return e

    def test_approach_brakes_within_station_interaction_range_without_docking(self):
        self.station();self.key(main.pygame.K_b);self.tick(12)
        self.assertTrue(115 <= self.g.player.pos.distance_to(self.g.station_pos) <= 130)
        self.assertLess(self.g.player.vel.length(),1)
        self.assertIsNone(self.g.maneuver);self.assertFalse(self.g.docked)
        self.assertEqual(self.g.state,'flight')
        self.key(main.pygame.K_e);self.assertTrue(self.g.docked)

    def test_orbit_converges_at_multiple_frame_rates_and_both_directions(self):
        final=[]
        for fps, clockwise in ((20,True),(60,True),(120,False)):
            self.station();self.g.settings['orbit_clockwise']=clockwise
            self.assertTrue(self.g.start_maneuver('orbit'));self.tick(12,fps)
            prior=self.g.player.pos-self.g.station_pos
            self.tick(.5,fps);after=self.g.player.pos-self.g.station_pos
            self.assertEqual(prior.cross(after)>0,clockwise)
            self.assertLess(abs(after.length()-300),5)
            self.assertLessEqual(self.g.player.vel.length(),self.g.player.stats['speed'])
            final.append(after.length())
        self.assertLess(max(final)-min(final),3)

    def test_keep_range_approaches_and_retreats_to_the_requested_distance(self):
        for distance in (0,40,1000):
            self.station((distance,0));self.g.start_maneuver('keep_range');self.tick(12)
            self.assertAlmostEqual(self.g.player.pos.distance_to(self.g.station_pos),450,delta=1)
            self.assertLess(self.g.player.vel.length(),1)
            self.assertEqual(self.g.maneuver['mode'],'keep_range')

    def test_tight_orbit_from_coincident_position_is_finite_and_stable(self):
        self.station((0,0));self.g.settings['orbit_distance']=100
        self.g.start_maneuver('orbit');self.tick(12,20)
        self.assertAlmostEqual(self.g.player.pos.distance_to(self.g.station_pos),100,delta=8)
        self.assertTrue(self.g.validate_save(self.g.snapshot()))

    def test_moving_target_follow_uses_target_velocity_and_speed_limit(self):
        self.g.player.pos=main.Vec2(2400,2200);e=self.enemy();e.vel=main.Vec2(40,20)
        self.g.clear_traffic();self.g.traffic['arrivals']=600     # A patrol would destroy the target.
        def move(dt, player, damage_scale=1.0, lead=0.0, notice=1.0):
            e.pos+=e.vel*dt
            return None,[],[]
        with patch.object(e,'update',side_effect=move):
            self.g.start_maneuver('keep_range');self.tick(12)
            self.assertAlmostEqual(self.g.player.pos.distance_to(e.pos),450,delta=5)
            self.assertLess((self.g.player.vel-e.vel).length(),3)
            self.g.start_maneuver('orbit');self.tick(12)
            self.assertAlmostEqual(self.g.player.pos.distance_to(e.pos),300,delta=8)
            self.assertLessEqual(self.g.player.vel.length(),self.g.player.stats['speed'])

    def test_manual_rebound_movement_arrows_and_boost_cancel_immediately(self):
        self.station();rebind(self.g.settings,'Move right',main.pygame.K_SEMICOLON)
        for key in (main.pygame.K_SEMICOLON,main.pygame.K_LEFT,main.pygame.K_LSHIFT,main.pygame.K_RSHIFT):
            self.g.start_maneuver('orbit');self.key(key);self.assertIsNone(self.g.maneuver)
        self.g.start_maneuver('keep_range')
        pressed=defaultdict(bool,{main.pygame.K_SEMICOLON:True})
        before=self.g.player.pos.copy()
        with patch.object(main.pygame.key,'get_pressed',return_value=pressed):self.g.update(1/60)
        self.assertIsNone(self.g.maneuver);self.assertGreater(self.g.player.pos.x,before.x)

    def test_stop_brakes_with_acceleration_limit_and_saves_mid_braking(self):
        self.station();self.g.player.vel=main.Vec2(230,0);start=self.g.player.pos.copy()
        self.key(main.pygame.K_x);self.g.update(1/60)
        self.assertAlmostEqual(self.g.player.vel.x,230-570/60)
        self.assertTrue(self.g.save_game());self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.maneuver['mode'],'stop');self.tick(1)
        self.assertEqual(self.g.player.vel,main.Vec2());self.assertIsNone(self.g.maneuver)
        self.assertLess(self.g.player.pos.distance_to(start),60)

    def test_target_switch_clear_destroy_and_sensor_loss_cancel_without_retargeting(self):
        self.station();self.g.start_maneuver('orbit');self.g.select_contact(None)
        self.tick(1);self.assertIsNone(self.g.maneuver)
        for lost in ('destroy','range','clear'):
            e=self.enemy();self.g.start_maneuver('orbit')
            if lost=='destroy':e.alive=False
            elif lost=='range':e.pos.x+=3000
            else:self.key(main.pygame.K_u)
            self.tick(1)
            self.assertIsNone(self.g.maneuver)
            self.assertIsNone(self.g.target)
        self.station();self.g.start_maneuver('orbit')
        e=self.enemy();self.tick(.1)
        self.assertIs(self.g.selected_contact().obj,e)
        self.assertTrue(self.g.maneuver is None or self.g.maneuver['mode']=='stop')

    def test_pause_and_map_suspend_motion_and_resume_command(self):
        self.station();self.g.start_maneuver('orbit');self.tick(.2)
        for state,map_open in (('pause',False),('flight',True),('flight_commands',False)):
            self.g.state=state;self.g.show_map=map_open
            before=(self.g.player.pos.copy(),self.g.player.vel.copy(),copy.deepcopy(self.g.maneuver))
            self.tick(1)
            self.assertEqual((self.g.player.pos,self.g.player.vel,self.g.maneuver),before)
        self.g.open_menu('flight');self.g.show_map=False;before=self.g.player.pos.copy();self.tick(.2)
        self.assertNotEqual(self.g.player.pos,before)

    def test_successful_dock_jump_death_and_newgame_clear_commands(self):
        self.station((125,0));self.g.start_maneuver('orbit');self.key(main.pygame.K_e)
        self.assertTrue(self.g.docked);self.assertIsNone(self.g.maneuver)
        self.assertFalse(self.g.start_maneuver('orbit'));self.g.back()
        self.g.player.credits=1000;self.g.start_maneuver('orbit');self.g.jump_to_system(1)
        self.assertIsNone(self.g.maneuver)
        self.g.select_contact(self.g.home_contact());self.g.start_maneuver('orbit')
        self.g.player.hull=0;self.g.player.dead_timer=2;self.g.update(1/60)
        self.assertIsNone(self.g.maneuver)
        self.g.new_game();self.assertIsNone(self.g.maneuver)

    def test_resource_approach_enables_real_mining_without_automatic_extraction(self):
        p=next(p for p in self.g.pois if p.resource_kind=='mining' and ':forge:' not in p.resource_id)
        p.discovered=True;self.g.target=('poi',p);self.g.player.pos=p.pos+main.Vec2(800,0)
        self.g.player.extra_utilities[0]='mining_laser';self.g.player.owned_modules.add('mining_laser');self.g.player.recalculate_stats()
        self.g.start_maneuver('approach');self.tick(10)
        self.assertIsNone(self.g.extraction_target)
        self.assertLess(self.g.player.pos.distance_to(p.pos),p.radius+75)
        self.assertTrue(self.g.toggle_extraction());self.tick(4.1)
        self.assertGreater(self.g.player.inventory['ore'],0)
        self.g.start_maneuver('orbit');self.assertIsNone(self.g.extraction_target)

    def test_start_extraction_cancels_a_stationary_range_command(self):
        p=next(p for p in self.g.pois if p.resource_kind=='mining' and ':forge:' not in p.resource_id)
        p.discovered=True;self.g.player.pos=p.pos+main.Vec2(150,0);self.g.target=('poi',p)
        self.g.player.extra_utilities[0]='mining_laser';self.g.player.owned_modules.add('mining_laser');self.g.player.recalculate_stats()
        self.g.settings['keep_distance']=150;self.g.start_maneuver('keep_range');self.tick(.1)
        self.assertTrue(self.g.toggle_extraction());self.tick(.1)
        self.assertIsNone(self.g.maneuver);self.assertIs(self.g.extraction_target,p)

    def test_boundary_stops_an_unreachable_range_without_teleporting(self):
        self.g.player.pos=main.Vec2(40,2800)
        p=self.g.pois[0];p.pos=main.Vec2(150,2800);p.discovered=True;self.g.target=('poi',p)
        self.g.start_maneuver('keep_range');self.tick(.3)
        self.assertIsNone(self.g.maneuver)
        self.assertEqual(self.g.player.pos,main.Vec2(40,2800))
        self.assertTrue(any('boundary' in n.text for n in self.g.notifications))

    def test_mouse_command_panel_starts_motion_without_firing_and_menu_updates_range(self):
        self.station();self.g.draw();self.click(self.g.maneuver_buttons[0][0].center)
        self.assertEqual(self.g.maneuver['mode'],'approach')
        with patch.object(main.pygame.mouse,'get_pressed',return_value=(True,False,False)):self.g.update(1/60)
        self.assertEqual(self.g.projectiles,[])
        self.key(main.pygame.K_z);self.assertEqual(self.g.state,'flight_commands')
        self.menu_click('+');self.assertEqual(self.g.settings['orbit_distance'],350)
        self.menu_click('Clockwise');self.assertFalse(self.g.settings['orbit_clockwise'])
        self.menu_click('Start Orbit');self.assertEqual(self.g.maneuver['distance'],350)
        self.assertFalse(self.g.maneuver['clockwise'])
        settings,_=load_settings(self.path/'settings.json');self.assertEqual(settings['orbit_distance'],350)
        self.assertFalse(settings['orbit_clockwise'])

    def test_commands_reject_absent_hidden_or_unavailable_targets(self):
        self.assertFalse(self.g.start_maneuver('orbit'))
        p=self.g.pois[0];p.discovered=False;self.g.target=('poi',p)
        self.assertFalse(self.g.start_maneuver('approach'))
        self.g.target=('enemy',main.Enemy('raider_scout',self.g.player.pos))
        self.assertFalse(self.g.start_maneuver('keep_range'))
        self.assertEqual(self.g.projectiles,[])

    def test_approach_loot_uses_existing_pickup_and_stationless_beacon_uses_manual_interact(self):
        loot=main.Loot('credits',5,self.g.player.pos+main.Vec2(400,0))
        loot.vel=main.Vec2()
        self.g.loot=[loot];self.g.target=('loot',loot);credits=self.g.player.credits
        self.g.start_maneuver('approach');self.tick(8)
        self.assertEqual(self.g.player.credits,credits+5);self.assertNotIn(loot,self.g.loot)
        self.g.player.credits=1000;self.g.systems[2].discovered=True;self.g.jump_to_system(2)
        self.g.enemies=[];self.g.systems[2].hazard='Clear';self.g.player.pos=main.Vec2(3600,2800)
        self.g.select_contact(self.g.home_contact());self.g.start_maneuver('approach');self.tick(10)
        self.assertTrue(self.g.near_beacon());self.assertEqual(self.g.state,'flight')
        self.key(main.pygame.K_e);self.assertEqual(self.g.state,'sector')

    def test_orbit_save_load_continues_identical_trajectory_and_old_save_imports_manual(self):
        self.station();self.g.start_maneuver('orbit');self.tick(3)
        self.assertTrue(self.g.save_game());data=read(self.g.save_path())
        self.assertEqual(data['version'],main.SAVE_VERSION)
        self.tick(1);expected=(self.g.player.pos.copy(),self.g.player.vel.copy())
        self.assertTrue(self.g.load_game());self.tick(1)
        self.assertLess(self.g.player.pos.distance_to(expected[0]),1e-6)
        self.assertLess(self.g.player.vel.distance_to(expected[1]),1e-6)
        data['version']=9;data['game_version']='3.8';data.pop('maneuver')
        staged=self.g.validate_save(data);self.assertIsNone(staged['maneuver'])
        self.assertEqual(staged['hangars'],data['hangars'])
        self.assertEqual(staged['player'].inventory,data['player']['inventory'])

    def test_bad_command_state_rejected_transactionally_and_invalid_current_target_not_saved(self):
        self.station();self.g.start_maneuver('orbit');base=self.g.snapshot();cases=[]
        for value in ({}, {'mode':'warp','distance':300,'clockwise':True}, {'mode':'orbit','distance':True,'clockwise':True},
                {'mode':'orbit','distance':1300,'clockwise':True}, {'mode':'orbit','distance':300,'clockwise':'yes'}):
            bad=copy.deepcopy(base);bad['maneuver']=value;cases.append(bad)
        bad=copy.deepcopy(base);bad.pop('maneuver');cases.append(bad)
        bad=copy.deepcopy(base);bad['target_ref']=None;cases.append(bad)
        bad=copy.deepcopy(base);bad['docked']=True;bad['player']['pos']=[2800,2800];cases.append(bad)
        before=copy.deepcopy(base);before.pop('saved_at');rng=random.getstate()
        for bad in cases:
            path=self.path/'bad.json';path.write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()):self.assertFalse(self.g.load_game(path))
            after=self.g.snapshot();after.pop('saved_at');self.assertEqual(after,before);self.assertEqual(random.getstate(),rng)
        self.g.target=None;self.assertIsNone(self.g.snapshot()['maneuver'])

    def test_new_bindings_preserve_older_custom_keys_and_distance_validation(self):
        old=copy.deepcopy(self.g.settings)
        for action in ('Approach','Orbit','Keep at range','Stop ship','Flight commands'):old['bindings'].pop(action)
        old['bindings']['Interact']=main.pygame.K_b;old['bindings']['Scan']=main.pygame.K_n
        old.update(orbit_distance=True,keep_distance=99999,orbit_clockwise='bad')
        save_settings(self.path/'settings.json',old);settings,warning=load_settings(self.path/'settings.json')
        self.assertFalse(warning);self.assertEqual(settings['bindings']['Interact'],main.pygame.K_b)
        self.assertEqual(settings['bindings']['Scan'],main.pygame.K_n)
        self.assertEqual(len(set(settings['bindings'].values())),len(DEFAULT_BINDINGS))
        self.assertEqual(settings['orbit_distance'],300);self.assertEqual(settings['keep_distance'],450)
        self.assertTrue(settings['orbit_clockwise'])
        rebind(self.g.settings,'Orbit',main.pygame.K_SEMICOLON);self.station()
        self.key(main.pygame.K_n);self.assertIsNone(self.g.maneuver)
        self.key(main.pygame.K_SEMICOLON);self.assertEqual(self.g.maneuver['mode'],'orbit')


def read(path):
    return json.loads(path.read_text())


if __name__=='__main__':unittest.main()

"""Regressions for flight clutter, movement, and reachable sector travel."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
import tempfile
from pathlib import Path
import unittest
from collections import defaultdict
from unittest.mock import patch
import pygame
import main
from flight_hud import COMPACT_TARGET
from preferences import rebind, save_settings, load_settings

class FlightFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.g=main.Game((960,540),data_dir=self.temp.name,start_menu=False,audio_enabled=False)
        self.g.settings['autosave']=False
        self.g.enemies=[];self.g.mines=[];self.g.loot=[];self.g.projectiles=[]

    def key(self,key):
        pygame.event.clear();pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=key,mod=0))
        self.g.handle_events()

    def click(self,rect):
        viewport=self.g.viewport()
        x,y=rect.center
        point=(round(viewport.x+x*viewport.w/1280),round(viewport.y+y*viewport.h/720))
        pygame.event.clear();pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,pos=point,button=1))
        self.g.handle_events()

    def test_start_can_dock_and_open_travel(self):
        self.assertTrue(self.g.departure_ready())
        self.key(pygame.K_e);self.assertEqual(self.g.state,'station')
        self.g.back();self.key(pygame.K_g)
        self.assertEqual(self.g.state,'sector')
        self.assertNotEqual(self.g.sector_selection,0)

    def test_complete_departure_and_return_with_starting_credits(self):
        self.key(pygame.K_g);destination=self.g.sector_selection
        initial=self.g.player.credits;cost=self.g.travel_details(destination)[0]
        self.g.draw();button=next(b for b in self.g.ui_buttons if b['label'].startswith('Travel /'))
        self.click(button['rect']);self.assertEqual(self.g.state,'confirm')
        self.g.confirm_action()
        self.assertEqual(self.g.current_system,destination)
        self.assertEqual(self.g.player.credits,initial-cost)
        self.assertTrue(self.g.departure_ready())
        self.g.request_jump(0);self.g.confirm_action()
        self.assertEqual(self.g.current_system,0)
        self.assertGreaterEqual(self.g.player.credits,0)

    def test_map_available_far_from_station_and_approach_flies_home(self):
        self.g.player.pos=pygame.Vector2(3400,3000)
        self.key(pygame.K_g);self.assertEqual(self.g.state,'sector')
        old=self.g.current_system
        self.g.request_jump(1);self.assertEqual(self.g.state,'confirm')
        self.g.confirm_action();self.assertEqual(self.g.maneuver['mode'],'approach')
        with patch('pygame.key.get_pressed',return_value=defaultdict(bool)),patch('pygame.mouse.get_pressed',return_value=(False,False,False)):
            for _ in range(600):self.g.update(1/60)
        self.assertTrue(self.g.departure_ready())
        self.assertEqual(self.g.current_system,old)  # approach never jumps without confirmation
        self.key(pygame.K_g);self.g.request_jump(1);self.g.confirm_action()
        self.assertEqual(self.g.current_system,1)

    def test_travel_hint_and_command_follow_saved_rebinding(self):
        self.g.player.pos=pygame.Vector2(3400,3000)
        self.g.waypoint=None
        for key in (pygame.K_g, pygame.K_F8):
            with self.subTest(key=key):
                rebind(self.g.settings,'Sector map',key)
                path=Path(self.temp.name)/'rebound-settings.json'
                save_settings(path,self.g.settings)
                self.g.settings,error=load_settings(path)
                self.assertEqual(error,'')
                self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
                label=pygame.key.name(key).upper()
                with patch.object(self.g,'nearest_interactable',return_value=(None,False)),patch.object(self.g,'text') as text:
                    self.g.draw_navigation()
                hint=next(call.args[0] for call in text.call_args_list if call.args[1:3]==(274,78))
                self.assertIn(f'[{label}] Travel:',hint)
                self.assertIn('station/beacon',hint)
                self.assertLessEqual(self.g.small.size(hint)[0],650)
                self.assertEqual(self.g.flight_buttons()[0][1],f'Travel [{label}]')
                if key != pygame.K_g:
                    self.key(pygame.K_g);self.assertEqual(self.g.state,'flight')
                self.key(key);self.assertEqual(self.g.state,'sector')
                self.key(pygame.K_ESCAPE);self.assertEqual(self.g.state,'flight')

        self.g.player.pos=pygame.Vector2(20,3000)
        with patch.object(self.g,'text') as text:
            self.g.draw_navigation()
        self.assertTrue(any('System boundary. [F8]' in str(call.args[0]) for call in text.call_args_list))
        self.g.player.pos=self.g.home_contact().pos.copy()
        with patch.object(self.g,'text') as text:
            self.g.draw_navigation()
        self.assertTrue(any('[F8] Travel to another system' in str(call.args[0]) for call in text.call_args_list))

    def test_stationless_round_trip_and_start_distance(self):
        self.g.player.credits=10000
        i=next(i for i,s in enumerate(self.g.systems) if not s.has_station)
        self.g.systems[i].discovered=True;self.g.jump_to_system(i)
        self.assertTrue(self.g.near_beacon())
        self.key(pygame.K_e);self.assertEqual(self.g.state,'sector')
        self.g.request_jump(0);self.g.confirm_action()
        self.assertEqual(self.g.current_system,0)

    def test_unknown_close_route_named_and_unaffordable_travel_blocked(self):
        self.g.open_travel();self.g.draw()
        row=next(b for b in self.g.ui_buttons if b['label'].startswith('2.'))
        self.assertIn(self.g.systems[1].name,row['label'])
        self.g.player.credits=0;self.g.request_jump(1)
        self.assertEqual(self.g.state,'sector')
        self.assertIsNone(self.g.pending_confirmation)
        self.assertIn('more credits',self.g.notifications[0].text)

    def test_toolbar_click_does_not_fire(self):
        self.g.draw();rect,label,action=self.g.flight_buttons()[0]
        self.click(rect);self.assertEqual(self.g.state,'sector')
        self.assertTrue(self.g.suppress_fire)
        self.assertEqual(self.g.projectiles,[])

    def test_unselected_panels_are_absent_and_world_clicks_not_blocked(self):
        self.g.target=None;self.g.draw()
        self.assertEqual(self.g.maneuver_buttons,[])
        with patch('pygame.draw.rect') as draw:
            self.g.draw_target_panel();self.g.draw_maneuvers()
        draw.assert_not_called()
        e=pygame.event.Event(pygame.MOUSEBUTTONDOWN,pos=(80,180),button=1)
        self.assertFalse(self.g.route_maneuver_event(e))

    def test_selected_target_controls_are_contextual(self):
        self.g.select_contact(self.g.home_contact());self.g.draw()
        self.assertEqual(len(self.g.maneuver_buttons),3)
        self.click(self.g.maneuver_buttons[0][0]);self.assertEqual(self.g.maneuver['mode'],'approach')
        self.key(pygame.K_w);self.assertIsNone(self.g.maneuver)

    def test_manual_flight_reaches_hull_speed_and_leaves_starting_view(self):
        start=self.g.player.pos.copy()
        keys=defaultdict(bool,{pygame.K_d:True})
        with patch('pygame.key.get_pressed',return_value=keys),patch('pygame.mouse.get_pressed',return_value=(False,False,False)):
            for _ in range(180):self.g.update(1/60)
        self.assertAlmostEqual(self.g.player.vel.length(),self.g.player.stats['speed'],places=4)
        self.assertGreater(self.g.player.pos.x-start.x,600)
        self.assertGreater(self.g.camera.x,0)

    def test_coasting_is_frame_rate_independent(self):
        positions=[]
        for fps in (30,60,120):
            p=main.Player();p.vel=pygame.Vector2(200,0)
            for _ in range(fps):p.update(1/fps,defaultdict(bool),p.pos,False)
            positions.append(p.vel.x)
        self.assertAlmostEqual(min(positions),max(positions),places=6)

    def test_sector_key_selects_without_spending_and_escape_returns(self):
        self.key(pygame.K_g);self.key(pygame.K_2)
        self.assertEqual(self.g.sector_selection,1)
        self.assertEqual(self.g.player.credits,160)
        self.key(pygame.K_ESCAPE);self.assertEqual(self.g.state,'flight')

    def test_contacts_approach_site_without_manual_steering(self):
        c=next(c for c in self.g.contacts() if c.kind=='poi')
        self.g.choose_navigation_contact(c)
        self.assertEqual(self.g.state,'flight')
        self.assertEqual(self.g.maneuver['mode'],'approach')
        self.assertEqual(self.g.waypoint['label'],c.name)
        self.assertIs(self.g.selected_contact().obj,c.obj)

    def test_weapon_card_click_switches_without_firing(self):
        self.click(pygame.Rect(214,666,190,38))
        self.assertEqual(self.g.player.selected_weapon,1)
        self.assertTrue(self.g.suppress_fire)
        self.assertEqual(self.g.projectiles,[])

    def test_save_after_travel_restores_destination(self):
        self.g.request_jump(1);self.g.confirm_action()
        self.g.save_game();self.g.new_game();self.g.load_game()
        self.assertEqual(self.g.current_system,1)
        self.assertTrue(self.g.departure_ready())

if __name__=='__main__':unittest.main()

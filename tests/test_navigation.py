"""Targeting, intercept math, map coordinates, beacon exits, and saved references."""
import contextlib
import io
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import main
from navigation import MAP_RECT, MINIMAP_RECT, MapView, edge_indicator, intercept_aim
from preferences import DEFAULT_BINDINGS, load_settings


class NavigationMathTests(unittest.TestCase):
    def test_intercept_meets_moving_target_with_ship_velocity(self):
        origin=main.Vec2(100,100)
        velocity=main.Vec2(100,-25)
        target=main.Vec2(700,280)
        target_velocity=main.Vec2(-30,120)
        aim,time=intercept_aim(origin,velocity,target,target_velocity,780,2)
        direction=(aim-origin).normalize()
        actual=origin+direction*44+(direction*780+velocity*.25)*time
        self.assertLess(actual.distance_to(target+target_velocity*time),1e-6)
        self.assertGreater(time,0)
        self.assertLess(time,2)

    def test_no_intercept_outside_lifetime_or_faster_receding_target(self):
        origin=main.Vec2()
        self.assertIsNone(intercept_aim(origin,origin,main.Vec2(2000,0),origin,100,2))
        self.assertIsNone(intercept_aim(origin,origin,main.Vec2(500,0),main.Vec2(200,0),100,10))
        self.assertIsNone(intercept_aim(origin,origin,main.Vec2(500,0),main.Vec2(0,200),100,10))
        self.assertIsNone(intercept_aim(origin,origin,main.Vec2(1,0),origin,0,1))

    def test_intercept_equal_speed_linear_case(self):
        aim,time=intercept_aim(main.Vec2(),main.Vec2(),main.Vec2(500,0),main.Vec2(-100,0),100,10)
        self.assertAlmostEqual(time,(500-44)/200)
        self.assertAlmostEqual(aim.x,500-100*time)
        self.assertIsNone(intercept_aim(main.Vec2(),main.Vec2(),main.Vec2(500,0),main.Vec2(100,0),100,10))

    def test_map_projection_zoom_anchor_and_pan_roundtrip(self):
        view=MapView()
        for pos in ((0,0),(2800,2800),(5555,20)):
            self.assertLess(view.unproject(view.project(pos)).distance_to(pos),1e-8)
        pointer=main.Vec2(MAP_RECT.center)+(25,-40)
        before=view.unproject(pointer)
        view.zoom_at(4,pointer)
        self.assertLess(view.unproject(pointer).distance_to(before),1e-8)
        view.pan((25,-20))
        for pos in ((1000,1200),(2800,2800),(5000,1000)):
            self.assertLess(view.unproject(view.project(pos)).distance_to(pos),1e-8)
        view.zoom_at(100,pointer)
        self.assertEqual(view.zoom,8)
        view.reset()
        self.assertEqual(view.zoom,1)

    def test_edge_indicator_keeps_bearing_and_stays_on_screen(self):
        rect=main.pygame.Rect(34,170,860,475)
        origin=main.Vec2(640,360);point=main.Vec2(1800,1300)
        marker,offscreen=edge_indicator(point,origin,rect)
        self.assertTrue(offscreen)
        self.assertTrue(rect.collidepoint(marker))
        self.assertAlmostEqual((point-origin).cross(marker-origin),0,places=6)
        marker,_=edge_indicator((1900,360),(1240,360),rect)
        self.assertTrue(rect.collidepoint(marker))


class NavigationGameTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.game=main.Game((960,540),data_dir=self.path,start_menu=False)
        self.game.settings['autosave']=False
        self.game.enemies=[]
        self.game.loot=[]
        main.pygame.event.clear()
        self.addCleanup(main.pygame.quit)

    def key(self,key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=key,mod=0))
        self.game.handle_events()

    def click(self,canvas,button=1):
        rect=self.game.viewport()
        point=(round(rect.x+canvas[0]/1280*rect.w),round(rect.y+canvas[1]/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=button,pos=point))
        self.game.handle_events()

    def hostile(self,delta=(150,0)):
        enemy=main.Enemy('raider_scout',self.game.player.pos+main.Vec2(delta))
        self.game.enemies.append(enemy)
        return enemy

    def test_target_nearest_cycle_clear_and_sensor_limit(self):
        near=self.hostile();far=self.hostile((700,100));self.hostile((3000,0))
        self.key(main.pygame.K_t)
        self.assertIs(self.game.selected_contact().obj,near)
        self.key(main.pygame.K_y)
        self.assertIs(self.game.selected_contact().obj,far)
        self.key(main.pygame.K_y)
        self.assertIs(self.game.selected_contact().obj,near)
        self.key(main.pygame.K_u)
        self.assertIsNone(self.game.target)
        near.alive=False;far.pos.x+=3000
        self.key(main.pygame.K_t)
        self.assertIsNone(self.game.target)

    def test_right_click_scaled_world_selects_without_firing(self):
        enemy=self.hostile()
        self.game.draw()
        self.click(enemy.pos-self.game.camera,3)
        self.assertIs(self.game.selected_contact().obj,enemy)
        self.assertEqual(self.game.projectiles,[])
        self.assertEqual(self.game.player.energy,self.game.player.stats['energy_max'])

    def test_destroyed_or_lost_target_is_cleared(self):
        enemy=self.hostile();self.game.cycle_target(True)
        enemy.alive=False
        self.game.update_navigation()
        self.assertIsNone(self.game.target)
        self.assertIn('destroyed',self.game.notifications[0].text)
        enemy.alive=True;self.game.cycle_target(True)
        enemy.pos=self.game.player.pos+main.Vec2(self.game.sensor_range()+10,0)
        self.game.update_navigation()
        self.assertIsNone(self.game.target)

    def test_aim_assist_is_optional_does_not_fire_or_move_ship(self):
        enemy=self.hostile((380,80));enemy.vel=main.Vec2(0,90)
        self.game.cycle_target(True)
        self.assertFalse(self.game.settings['aim_assist'])
        self.game.player.angle=-45
        self.game.apply_aim_assist()
        self.assertEqual(self.game.player.angle,-45)
        position=self.game.player.pos.copy();velocity=self.game.player.vel.copy()
        self.key(main.pygame.K_l)
        self.game.apply_aim_assist()
        aim,_=self.game.target_solution()
        direction=aim-self.game.player.pos
        self.assertAlmostEqual(self.game.player.angle,math.degrees(math.atan2(direction.y,direction.x)))
        self.assertEqual(self.game.player.pos,position)
        self.assertEqual(self.game.player.vel,velocity)
        self.assertEqual(self.game.projectiles,[])
        settings,_=load_settings(self.path/'settings.json')
        self.assertTrue(settings['aim_assist'])

    def test_saved_target_reference_filters_dead_entities(self):
        dead=self.hostile((100,0));dead.alive=False
        chosen=self.hostile((200,0));chosen.hull=17.0
        self.game.cycle_target(True)
        self.assertTrue(self.game.save_game('slot_1'))
        data=json.loads(self.game.save_path('slot_1').read_text())
        self.assertEqual(data['target_ref'],{'kind':'enemy','index':0})
        self.game.target=None;self.game.enemies=[]
        self.assertTrue(self.game.load_game(self.game.save_path('slot_1')))
        self.assertEqual(self.game.selected_contact().obj.hull,17)
        self.assertIs(self.game.selected_contact().obj,self.game.enemies[0])

    def test_poi_loot_and_station_selection_roundtrip(self):
        self.game.pois[0].discovered=True
        item=main.Loot('ore',4,self.game.player.pos+main.Vec2(150,0))
        self.game.loot=[item]
        for kind in ('poi','loot','station'):
            contact=next(c for c in self.game.contacts() if c.kind==kind)
            self.game.select_contact(contact)
            self.game.save_game()
            self.game.target=None
            self.assertTrue(self.game.load_game())
            self.assertEqual(self.game.selected_contact().kind,kind)

    def test_v32_save_without_target_metadata_still_loads(self):
        self.hostile();self.game.cycle_target(True)
        self.game.save_game()
        data=json.loads(self.game.save_path().read_text());data.pop('target_ref')
        data['game_version']='3.2'
        self.game.save_path().write_text(json.dumps(data))
        self.assertTrue(self.game.load_game())
        self.assertIsNone(self.game.target)
        self.assertEqual(len(self.game.enemies),1)

    def test_bad_target_metadata_rejected_transactionally(self):
        self.hostile();self.game.cycle_target(True)
        self.game.save_game()
        data=json.loads(self.game.save_path().read_text())
        data['target_ref']={'kind':'enemy','index':99}
        self.game.save_path().write_text(json.dumps(data))
        player=self.game.player;target=self.game.target
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertFalse(self.game.load_game())
        self.assertIs(self.game.player,player)
        self.assertEqual(self.game.target,target)

    def test_old_custom_bindings_migrate_without_conflicting_new_keys(self):
        old={name:DEFAULT_BINDINGS[name] for name in list(DEFAULT_BINDINGS)[:14]}
        old['Scan']=main.pygame.K_t
        path=self.path/'old_settings.json'
        path.write_text(json.dumps({'bindings':old,'text_scale':1.3}))
        settings,_=load_settings(path)
        self.assertEqual(settings['bindings']['Scan'],main.pygame.K_t)
        self.assertNotEqual(settings['bindings']['Nearest hostile'],main.pygame.K_t)
        self.assertEqual(len(set(settings['bindings'].values())),len(DEFAULT_BINDINGS))
        self.assertEqual(settings['text_scale'],1.3)

    def test_map_select_target_zoom_pan_layers_and_fixed_waypoint(self):
        enemy=self.hostile((600,0))
        self.game.show_map=True;self.game.draw()
        self.click(self.game.map_view.project(enemy.pos),3)
        self.assertIs(self.game.selected_contact().obj,enemy)
        self.key(main.pygame.K_EQUALS)
        self.assertGreater(self.game.map_view.zoom,1)
        self.key(main.pygame.K_3)
        self.assertFalse(self.game.settings['map_hostiles'])
        self.assertFalse(any(c.kind=='enemy' for c in self.game.visible_map_contacts()))
        self.key(main.pygame.K_3)
        self.key(main.pygame.K_END)
        self.click(self.game.map_view.project(self.game.station_pos),1)
        self.assertTrue(self.game.show_map)
        self.assertEqual(self.game.waypoint['label'],'Frontier station')
        self.assertEqual(len(self.game.projectiles),0)
        self.key(main.pygame.K_m)
        self.assertFalse(self.game.show_map)

    def test_stationless_beacon_provides_return_route_and_departure(self):
        self.game.player.credits=10000
        destination=next(i for i,s in enumerate(self.game.systems) if not s.has_station)
        self.game.systems[destination].discovered=True
        self.game.jump_to_system(destination)
        self.key(main.pygame.K_r)
        self.assertEqual(self.game.waypoint['label'],'Jump beacon')
        self.game.player.pos=main.Vec2(self.game.waypoint['x'],self.game.waypoint['y'])
        self.key(main.pygame.K_e)
        self.assertEqual(self.game.state,'sector')
        self.game.request_jump(0)
        self.assertEqual(self.game.state,'confirm')
        self.game.confirm_action()
        self.assertEqual(self.game.current_system,0)
        self.assertIsNone(self.game.target)
        self.assertIsNone(self.game.waypoint)

    def test_waypoint_arrival_once_and_clear_shortcut(self):
        self.game.set_waypoint('Test',self.game.player.pos+main.Vec2(100,0))
        self.game.update_navigation()
        self.assertFalse(self.game.waypoint_arrived)
        self.game.player.pos.x+=30
        self.game.update_navigation()
        self.assertTrue(self.game.waypoint_arrived)
        count=sum('Arrived:' in n.text for n in self.game.notifications)
        self.game.update_navigation()
        self.assertEqual(sum('Arrived:' in n.text for n in self.game.notifications),count)
        self.key(main.pygame.K_c)
        self.assertIsNone(self.game.waypoint)

    def test_hidden_sites_are_not_exposed_and_minimap_click_is_not_fire(self):
        for p in self.game.pois:p.discovered=False
        self.assertFalse(any(c.kind=='poi' for c in self.game.contacts()))
        self.game.draw()
        self.click(self.game.minimap_project(self.game.station_pos),1)
        self.assertEqual(self.game.waypoint['label'],'Frontier station')
        self.assertTrue(self.game.suppress_fire)
        self.assertEqual(self.game.projectiles,[])

    def test_max_text_rendering_target_map_filters_and_controls_pages(self):
        self.game.settings['text_scale']=1.3;self.game.refresh_fonts()
        enemy=self.hostile((350,100));enemy.vel=main.Vec2(0,70)
        self.game.cycle_target(True)
        self.game.draw()
        self.game.show_map=True;self.game.draw()
        self.game.map_view.zoom_at(8,MAP_RECT.center);self.game.draw()
        self.game.show_map=False;self.game.show_help=True;self.game.draw()
        for state in ('navigation','controls'):
            self.game.open_menu(state)
            for _ in range(4):
                self.game.draw();self.game.change_page(1)
        self.assertEqual(self.game.controls_page,(len(DEFAULT_BINDINGS)-1)//7)


if __name__=='__main__':unittest.main()

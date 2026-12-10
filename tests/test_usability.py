"""Integration tests for real save files and menu actions using SDL's dummy backend."""
import copy
import contextlib
import io
import json
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import savegame
from persistence import object_data, read_json
from preferences import DEFAULT_BINDINGS, FlightKeys, load_settings, rebind


class UsabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.game = main.Game((960, 540), data_dir=self.directory, start_menu=False)
        self.game.settings['autosave'] = False
        self.addCleanup(main.pygame.quit)
        main.pygame.event.clear()

    def key(self, key, mod=0):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=mod))
        self.game.handle_events()

    def click(self, label):
        self.game.draw()
        item = next(b for b in self.game.ui_buttons if b['label'] == label)
        rect = self.game.viewport()
        x, y = item['rect'].center
        pos = (round(rect.x+x/1280*rect.w), round(rect.y+y/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.game.handle_events()

    def test_start_menu_keyboard_new_game_and_escape_pause(self):
        self.game.session_active = False
        self.game.open_menu('main_menu')
        self.game.draw()
        self.assertFalse(next(b for b in self.game.ui_buttons if b['label']=='Continue latest save')['enabled'])
        self.key(main.pygame.K_TAB)
        self.key(main.pygame.K_RETURN)
        self.assertEqual(self.game.state, 'new_campaign')
        self.key(main.pygame.K_TAB)
        self.key(main.pygame.K_RETURN)
        self.assertEqual(self.game.state, 'flight')
        self.assertTrue(self.game.session_active)
        self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.game.state,'pause')
        before = self.game.player.pos.copy()
        self.game.update(1.0)
        self.assertEqual(self.game.player.pos,before)
        self.click('Resume')
        self.assertEqual(self.game.state,'flight')

    def test_click_docking_manual_slot_and_overwrite_cancel(self):
        self.game.player.pos = self.game.station_pos.copy()
        self.key(main.pygame.K_e)
        self.assertTrue(self.game.docked)
        self.click('Save game  [S]')
        self.click('Save here')
        path = self.game.save_path('slot_1')
        original = path.read_bytes()
        self.game.player.credits = 8765
        self.click('Save here')
        self.assertEqual(self.game.state,'confirm')
        self.click('Cancel')
        self.assertEqual(path.read_bytes(),original)
        self.click('Save here')
        self.click('Confirm')
        self.assertEqual(read_json(path)['player']['credits'],8765)
        self.assertEqual(Path(str(path)+'.bak').read_bytes(),original)

    def test_complete_encounter_roundtrip_and_rng(self):
        enemy = main.Enemy('hollow_prophet',main.Vec2(1234,2345),4)
        enemy.hull -= 123
        enemy.shield = 8.0
        enemy.charge_time = 0.43
        enemy.special_cd = 1.7
        enemy.vel = main.Vec2(17,-9)
        self.game.enemies = [enemy]
        self.game.loot = [main.Loot('ore',8,main.Vec2(1000,1500),'rare',main.Vec2(7,9))]
        self.game.mines = [main.Mine(main.Vec2(1020,1700),armed=0.25,life=3.2,damage=36)]
        self.game.projectiles = [enemy.make_projectile(main.Vec2(1,0)), self.game.player.fire()]
        self.game.player.weapon_cooldowns['pulse_laser'] = 0.123
        self.game.player.scan_cooldown = 2.4
        self.game.pois[0].resolved = True
        self.game.play_seconds = 123.45
        self.game.waypoint = {'system_id':'sys_0','label':'Home','x':2800,'y':2800}
        expected = {key:[object_data(e) for e in getattr(self.game,key)] for key in ('enemies','loot','mines','projectiles')}
        self.assertTrue(self.game.save_game('slot_2'))
        expected_random = random.random()
        self.game.enemies.clear(); self.game.loot.clear(); self.game.mines.clear(); self.game.projectiles.clear()
        self.assertTrue(self.game.load_game(self.game.save_path('slot_2')))
        for key, records in expected.items():
            self.assertEqual([object_data(e) for e in getattr(self.game,key)], records, key)
        self.assertEqual(random.random(),expected_random)
        self.assertAlmostEqual(self.game.player.scan_cooldown,2.4)
        self.assertAlmostEqual(self.game.player.weapon_cooldowns['pulse_laser'],0.123)
        self.assertTrue(self.game.pois[0].resolved)
        self.assertEqual(self.game.waypoint['label'],'Home')
        self.game.draw()
        self.game.update(1/60)

    def test_depart_return_preserves_cleared_enemies_and_loot(self):
        self.game.enemies = []
        self.game.loot = [main.Loot('weapon_parts',3,main.Vec2(900,1400))]
        self.game.player.credits = 10000
        self.game.systems[1].discovered = True
        self.game.jump_to_system(1)
        self.game.jump_to_system(0)
        self.assertEqual(len(self.game.enemies),0)
        self.assertEqual(len(self.game.loot),1)
        self.assertEqual(self.game.loot[0].amount,3)
        self.assertTrue(self.game.save_game())
        self.game.jump_to_system(1)
        self.assertTrue(self.game.load_game())
        self.assertEqual(len(self.game.loot),1)
        self.assertEqual(len(self.game.enemies),0)

    def test_invalid_load_is_transactional_including_unused_system(self):
        self.game.save_game()
        data = read_json(self.game.save_path())
        original_player = self.game.player
        original_systems = self.game.systems
        original_rng = random.getstate()
        cases = []
        invalid = copy.deepcopy(data); invalid['player']['ship_id']='missing'; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['systems'][0]['discovered']='yes'; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['system_states']['sys_1']={'pois':'bad'}; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['player']['pos']=[float('nan'),1]; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['rng_state']=[1]; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['missions'][0]['reward']={'credits':'oops'}; cases.append(invalid)
        invalid = copy.deepcopy(data); invalid['version']=999; cases.append(invalid)
        for candidate in cases:
            self.game.save_path().write_text(json.dumps(candidate))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertFalse(self.game.load_game())
            self.assertIs(self.game.player,original_player)
            self.assertIs(self.game.systems,original_systems)
            self.assertEqual(random.getstate(),original_rng)
        self.game.draw()

    def test_backup_recovery_and_preservation_after_semantic_corruption(self):
        self.game.player.credits=100
        self.game.save_game('slot_1')
        self.game.player.credits=200
        self.game.save_game('slot_1')
        path=self.game.save_path('slot_1')
        data=read_json(path);data['player']['ship_id']='unknown'
        path.write_text(json.dumps(data))
        self.assertTrue(self.game.load_game(path))
        self.assertEqual(self.game.player.credits,100)
        self.assertIn('Backup recovered',self.game.notifications[0].text)
        self.game.player.credits=300
        self.game.save_game('slot_1')
        self.assertEqual(read_json(Path(str(path)+'.bak'))['player']['credits'],100)
        self.assertEqual(read_json(path)['player']['credits'],300)

    def test_autosaves_rotate_and_manual_slots_are_untouched(self):
        self.game.save_game('slot_3')
        manual=self.game.save_path('slot_3').read_bytes()
        self.game.settings['autosave']=True
        for value in range(5):
            self.game.player.credits=1000+value
            self.assertTrue(self.game.autosave('test'))
        paths=[self.game.save_path('autosave_'+str(i)) for i in (1,2,3)]
        self.assertTrue(all(p.exists() for p in paths))
        self.assertEqual(sorted(read_json(p)['player']['credits'] for p in paths),[1002,1003,1004])
        self.assertEqual(self.game.save_path('slot_3').read_bytes(),manual)

    def test_autosave_docking_travel_and_timer(self):
        self.game.settings['autosave']=True
        self.game.player.pos=self.game.station_pos.copy()
        self.key(main.pygame.K_e)
        autos=[p for p in self.directory.glob('autosave_*.json')]
        self.assertEqual(len(autos),1)
        self.assertTrue(read_json(autos[0])['docked'])
        self.game.player.credits=10000
        self.game.systems[1].discovered=True
        self.game.jump_to_system(1)
        self.assertEqual(len(list(self.directory.glob('autosave_*.json'))),2)
        self.game.autosave_elapsed=self.game.settings['autosave_minutes']*60
        self.game.update(1/60)
        self.assertEqual(len(list(self.directory.glob('autosave_*.json'))),3)

    def test_legacy_import_preserves_original_and_new_slots(self):
        data=self.game.snapshot()
        data['version']=2
        for key in ('rng_state','session_id','docked','waypoint','tracked_mission','play_seconds'):
            data.pop(key,None)
        data['system_states']={key:{'pois':[p for p in state['pois']], 'player_entry':state['player_entry']} for key,state in data['system_states'].items()}
        for key in ('angle','weapon_cooldowns','scan_cooldown','dash_cooldown','dead_timer','time_since_hit'):
            data['player'].pop(key,None)
        legacy=self.directory/'save_data_v2.json'
        legacy.write_text(json.dumps(data))
        before=legacy.read_bytes()
        self.game.refresh_saves()
        self.assertTrue(any(row['key']=='legacy' for row in self.game.save_rows))
        self.assertTrue(self.game.load_game(legacy))
        self.assertTrue(self.game.save_game('slot_1'))
        self.assertEqual(legacy.read_bytes(),before)
        self.assertEqual(read_json(self.game.save_path('slot_1'))['version'],main.SAVE_VERSION)

    def test_continue_skips_invalid_newest_save(self):
        self.game.player.credits=456
        self.game.save_game('slot_1')
        invalid=self.game.save_path('slot_2')
        invalid.write_text('{bad')
        os.utime(invalid,(2000000000,2000000000))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertTrue(self.game.continue_game())
        self.assertEqual(self.game.player.credits,456)

    def test_quit_cancel_and_failed_save_do_not_exit(self):
        self.game.request_quit()
        self.assertEqual(self.game.state,'confirm')
        self.key(main.pygame.K_ESCAPE)
        self.assertFalse(self.game.quit_requested)
        self.game.request_quit()
        with patch.object(savegame,'write_slot',side_effect=PermissionError('denied')),contextlib.redirect_stderr(io.StringIO()):
            self.game.save_and_quit()
        self.assertFalse(self.game.quit_requested)
        self.assertEqual(self.game.state,'confirm')
        self.game.confirm_action()
        self.assertTrue(self.game.quit_requested)

    def test_key_rebinding_persists_and_old_key_stops_firing_action(self):
        self.game.open_settings()
        self.click('Flight controls / key bindings')
        self.game.controls_page=1
        self.click('Interact:  E')
        self.key(main.pygame.K_SEMICOLON)
        self.assertIsNone(self.game.rebinding)
        stored,_=load_settings(self.directory/'settings.json')
        self.assertEqual(stored['bindings']['Interact'],main.pygame.K_SEMICOLON)
        self.game.open_menu('flight')
        self.game.player.pos=self.game.station_pos.copy()
        self.key(main.pygame.K_e)
        self.assertEqual(self.game.state,'flight')
        self.key(main.pygame.K_SEMICOLON)
        self.assertEqual(self.game.state,'station')
        rebind(self.game.settings,'Scan',main.pygame.K_SEMICOLON)
        self.assertEqual(self.game.settings['bindings']['Interact'],main.pygame.K_q)
        with self.assertRaises(ValueError):
            rebind(self.game.settings,'Scan',main.pygame.K_ESCAPE)

    def test_rebound_movement_and_fire_keys(self):
        rebind(self.game.settings,'Move up',main.pygame.K_i)
        rebind(self.game.settings,'Fire',main.pygame.K_f)
        class Pressed:
            def __getitem__(self,key):return key in (main.pygame.K_i,main.pygame.K_f)
        keys=FlightKeys(Pressed(),self.game.settings['bindings'])
        self.assertTrue(keys[main.pygame.K_w])
        self.assertTrue(keys[main.pygame.K_SPACE])
        self.assertFalse(keys[main.pygame.K_s])

    def test_settings_validation_and_larger_text_all_pages(self):
        (self.directory/'settings.json').write_text('{"text_scale":999,"bindings":{"Scan":"bad"},"window_size":[-10,0]}')
        settings,_=load_settings(self.directory/'settings.json')
        self.assertEqual(settings['text_scale'],1.0)
        self.assertEqual(settings['bindings'],DEFAULT_BINDINGS)
        self.game.settings['text_scale']=1.3
        self.game.refresh_fonts()
        self.game.player.unlocked_research=set(main.RESEARCH_NODES)
        for state in ('main_menu','station','research','equipment','weapon_select','missions','shipyard','sector','pause','settings','controls','saves','navigation'):
            self.game.open_menu(state)
            for _ in range(5):
                self.game.draw()
                for button in self.game.ui_buttons:
                    self.assertTrue(main.pygame.Rect(0,0,1280,720).contains(button['rect']),state)
                self.game.change_page(1)
        self.game.open_settings()
        self.game.setting('text_scale',[1.0,1.15,1.3])
        stored,_=load_settings(self.directory/'settings.json')
        self.assertEqual(stored['text_scale'],1.0)

    def test_all_modules_reachable_with_pagination(self):
        self.game.player.unlocked_research=set(main.RESEARCH_NODES)
        self.game.player.credits=100000
        self.game.docked=True
        self.game.player.pos=self.game.station_pos.copy()
        self.game.open_menu('equipment')
        reachable=set()
        for category in ('engine','shield','utility','rig'):
            self.game.choose_fitting_slot(category,0)
            items=self.game.fitting_choices()
            for index,(key,_) in enumerate(items):
                self.game.fitting_page=index//4
                self.key(main.pygame.K_1+index%4)
                self.assertEqual(self.game.fitting_choice,key)
                reachable.add(key)
        self.assertGreater(len(reachable),20)
        self.game.choose_fitting_slot('utility',0)
        items=self.game.fitting_choices()
        index=next(i for i,(key,_) in enumerate(items) if key=='repair_nanobots')
        self.game.fitting_page=index//4
        self.key(main.pygame.K_1+index%4)
        self.assertEqual(self.game.player.modules['utility'],'basic_scanner')
        self.assertTrue(self.game.apply_fitting())
        self.assertEqual(self.game.player.modules['utility'],'repair_nanobots')

    def test_map_waypoint_scaled_click_and_persistence(self):
        self.game.show_map=True
        self.game.draw()
        point=self.game.map_view.project(self.game.station_pos)
        rect=self.game.viewport()
        pos=(round(rect.x+point.x/1280*rect.w),round(rect.y+point.y/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        self.game.handle_events()
        self.assertTrue(self.game.show_map)
        self.key(main.pygame.K_m)
        self.assertFalse(self.game.show_map)
        self.assertEqual(self.game.waypoint['label'],'Frontier station')
        self.assertTrue(self.game.suppress_fire)
        self.game.save_game()
        self.game.waypoint=None
        self.game.load_game()
        self.assertEqual(self.game.waypoint['label'],'Frontier station')

    def test_focus_loss_pauses_and_new_game_keeps_manual_save(self):
        self.game.save_game('slot_1')
        original=self.game.save_path('slot_1').read_bytes()
        main.pygame.event.post(main.pygame.event.Event(main.pygame.WINDOWFOCUSLOST))
        self.game.handle_events()
        self.assertEqual(self.game.state,'pause')
        self.game.request_new_game()
        self.assertEqual(self.game.state,'confirm')
        self.game.confirm_action()
        self.assertEqual(self.game.state,'new_campaign')
        self.game.start_new_campaign()
        self.assertEqual(self.game.state,'flight')
        self.assertEqual(self.game.save_path('slot_1').read_bytes(),original)

    def test_continue_requires_confirmation_for_active_session(self):
        self.game.player.credits=123
        self.game.save_game('slot_1')
        self.game.player.credits=456
        self.game.open_menu('main_menu')
        self.click('Continue latest save')
        self.assertEqual(self.game.state,'confirm')
        self.click('Cancel')
        self.assertEqual(self.game.player.credits,456)
        self.click('Continue latest save')
        self.click('Confirm')
        self.assertEqual(self.game.player.credits,123)

    def test_close_window_during_confirmation_can_cancel_safely(self):
        self.game.open_menu('pause')
        self.game.request_new_game()
        self.assertEqual(self.game.state,'confirm')
        self.game.request_quit()
        self.assertTrue(self.game.pending_confirmation['exit'])
        self.game.cancel_confirmation()
        self.assertEqual(self.game.state,'pause')
        self.assertIsNone(self.game.pending_confirmation)
        self.assertFalse(self.game.quit_requested)
        self.game.draw()

    def test_fullscreen_toggle_and_resized_window_settings(self):
        size=self.game.window.get_size()
        self.game.toggle_fullscreen()
        self.assertTrue(self.game.settings['fullscreen'])
        self.assertEqual(self.game.state, 'video_confirm')
        self.game.keep_video()
        stored,_=load_settings(self.directory/'settings.json')
        self.assertTrue(stored['fullscreen'])
        self.game.toggle_fullscreen()
        self.assertFalse(self.game.settings['fullscreen'])
        self.game.keep_video()
        self.assertEqual(self.game.window.get_size(),size)
        self.game.window=main.pygame.display.set_mode((1100,650),main.pygame.RESIZABLE)
        self.game.route_interface_event(main.pygame.event.Event(main.pygame.WINDOWSIZECHANGED,x=1100,y=650))
        self.game.tick_interface(1)
        stored,_=load_settings(self.directory/'settings.json')
        self.assertEqual(stored['window_size'],[1100,650])


if __name__=='__main__':
    unittest.main()

"""Display selection, recovery, saved settings, and scaled mouse input."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import main
from interface import HELP_LAUNCH_RECT
from persistence import object_data
from preferences import load_settings
from video import PRESETS, display_values, valid_size


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.g=main.Game((960,540),data_dir=self.path,start_menu=False)
        self.g.settings['autosave']=False
        self.g.enemies=[];self.g.projectiles=[];self.g.mines=[];self.g.loot=[]
        self.g.persist_preferences();main.pygame.event.clear();self.addCleanup(main.pygame.quit)

    def key(self,key,repeat=False):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=key,mod=0,repeat=repeat))
        self.g.handle_events()

    def point(self,position):
        rect=self.g.viewport();x,y=position
        pos=(round(rect.x+x/1280*rect.w),round(rect.y+y/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        self.g.handle_events()

    def click(self,label):
        self.g.draw();b=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(b['enabled']);self.point(b['rect'].center)

    def preview(self,size=(1280,720)):
        self.g.open_video();self.g.choose_resolution(size)
        return self.g.begin_video_preview()

    def test_legacy_settings_and_invalid_fullscreen_sizes(self):
        p=self.path/'legacy.json';p.write_text(json.dumps({'fullscreen':True,'window_size':[1100,700]}))
        settings,_=load_settings(p)
        self.assertTrue(settings['fullscreen']);self.assertEqual(settings['fullscreen_size'],[0,0])
        for value in ([0,720],[1280,0],[-1,720],[True,720],[99999,720],None,'1920x1080',[1920], [1920,1080,24]):
            p.write_text(json.dumps({'fullscreen_size':value,'text_scale':1.3}))
            settings,_=load_settings(p)
            self.assertEqual(settings['fullscreen_size'],[0,0]);self.assertEqual(settings['text_scale'],1.3)
        p.write_text(json.dumps({'fullscreen_size':[2560,1440]}))
        self.assertEqual(load_settings(p)[0]['fullscreen_size'],[2560,1440])
        self.assertFalse(valid_size([True,540]));self.assertTrue(valid_size([0,0],native=True))

    def test_presets_include_hd_qhd_4k_and_ultrawide_with_window_filtering(self):
        self.g.open_video()
        with patch.object(self.g,'desktop_size',return_value=(3840,2160)):
            choices=self.g.video_choices()
            for size in ((1280,720),(1920,1080),(2560,1440),(3440,1440),(3840,2160)):
                self.assertIn(size,choices)
        with patch.object(self.g,'desktop_size',return_value=(1366,768)):
            self.assertNotIn((1920,1080),self.g.video_choices())
            self.assertIn((960,540),self.g.video_choices())

    def test_fullscreen_modes_native_detection_any_mode_and_empty(self):
        self.g.open_video();self.g.choose_video_mode(True)
        with patch.object(main.pygame.display,'list_modes',return_value=[(2560,1440),(1920,1080),(1920,1080)]):
            self.assertEqual(self.g.video_choices(),[(0,0),(1920,1080),(2560,1440)])
        for modes in ([],None):
            with patch.object(main.pygame.display,'list_modes',return_value=modes):self.assertEqual(self.g.video_choices(),[(0,0)])
        with patch.object(main.pygame.display,'list_modes',return_value=-1):
            self.assertTrue(set(PRESETS)<=set(self.g.video_choices()))
        with patch.object(main.pygame.display,'list_modes',side_effect=main.pygame.error('unavailable')):
            self.assertEqual(self.g.video_choices(),[(0,0)])

    def test_mouse_picker_pages_apply_keep_persist_and_restart(self):
        self.g.open_settings();self.click('Video / resolution settings')
        self.assertEqual(self.g.state,'video')
        with patch.object(self.g,'desktop_size',return_value=(3840,2160)):
            self.click('Next page');self.click('1920 x 1080')
            self.click('Apply display settings')
        self.assertEqual(self.g.window.get_size(),(1920,1080));self.assertEqual(self.g.state,'video_confirm')
        self.assertEqual(load_settings(self.path/'settings.json')[0]['window_size'],[960,540])
        self.click('Keep [Enter]')
        self.assertEqual(load_settings(self.path/'settings.json')[0]['window_size'],[1920,1080])
        self.assertEqual(self.g.state,'video');self.click('Back [Esc]');self.assertEqual(self.g.state,'settings')
        with patch.object(main.pygame.display,'get_desktop_sizes',return_value=[(2560,1440)]):
            other=main.Game(data_dir=self.path)
        self.assertEqual(other.window.get_size(),(1920,1080))

    def test_escape_revert_restores_size_and_does_not_persist_candidate(self):
        baseline=(self.path/'settings.json').read_bytes()
        self.assertTrue(self.preview());self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.g.window.get_size(),(960,540))
        self.assertEqual(self.g.settings['window_size'],[960,540])
        self.assertEqual((self.path/'settings.json').read_bytes(),baseline)
        self.assertEqual(self.g.state,'video');self.assertIsNone(self.g.video_pending)

    def test_real_time_timeout_reverts_even_while_dt_is_clamped_and_focus_lost(self):
        with patch('video.time.monotonic',return_value=100):self.assertTrue(self.preview())
        before=object_data(self.g.player);play=self.g.play_seconds
        with patch('video.time.monotonic',return_value=114):
            self.g.route_interface_event(main.pygame.event.Event(main.pygame.WINDOWFOCUSLOST))
            self.g.update(.05)
        self.assertIsNotNone(self.g.video_pending)
        self.assertEqual(object_data(self.g.player),before);self.assertEqual(self.g.play_seconds,play)
        with patch('video.time.monotonic',return_value=116):self.g.update(.05)
        self.assertIsNone(self.g.video_pending);self.assertEqual(self.g.window.get_size(),(960,540))

    def test_expired_preview_cannot_be_kept_and_repeated_enter_cannot_accept(self):
        with patch('video.time.monotonic',return_value=100):
            self.assertTrue(self.preview());self.key(main.pygame.K_RETURN,repeat=True)
            self.assertIsNotNone(self.g.video_pending)
        with patch('video.time.monotonic',return_value=116):self.g.keep_video()
        self.assertEqual(self.g.window.get_size(),(960,540));self.assertIsNone(self.g.video_pending)

    def test_f11_preview_revert_and_confirmed_toggle_back_remembers_window(self):
        self.key(main.pygame.K_F11);self.assertEqual(self.g.state,'video_confirm')
        self.assertTrue(self.g.settings['fullscreen']);self.key(main.pygame.K_F11)
        self.assertEqual(self.g.state,'flight');self.assertFalse(self.g.settings['fullscreen'])
        self.key(main.pygame.K_F11);self.key(main.pygame.K_RETURN)
        self.assertTrue(load_settings(self.path/'settings.json')[0]['fullscreen'])
        self.key(main.pygame.K_F11);self.key(main.pygame.K_RETURN)
        self.assertEqual(self.g.window.get_size(),(960,540));self.assertFalse(self.g.settings['fullscreen'])

    def test_unsupported_fullscreen_never_changes_window_or_settings(self):
        before=display_values(self.g.settings);size=self.g.window.get_size()
        self.g.open_video();self.g.choose_video_mode(True);self.g.choose_resolution((2560,1440))
        with patch.object(main.pygame.display,'list_modes',return_value=[(1920,1080)]):
            self.assertFalse(self.g.begin_video_preview())
        self.assertEqual(display_values(self.g.settings),before);self.assertEqual(self.g.window.get_size(),size)
        self.assertIn('not reported',self.g.video_status)

    def test_display_failure_restores_previous_surface_and_settings(self):
        actual=main.pygame.display.set_mode;calls=[]
        def reject(size,flags=0):
            calls.append((tuple(size),flags))
            if tuple(size)==(1280,720):raise main.pygame.error('mode rejected')
            return actual(size,flags)
        with patch.object(main.pygame.display,'set_mode',side_effect=reject):self.assertFalse(self.preview())
        self.assertEqual(self.g.window.get_size(),(960,540));self.assertIsNone(self.g.video_pending)
        self.assertEqual(self.g.settings['window_size'],[960,540]);self.g.draw()
        self.assertEqual(len(calls),2)

    def test_revert_failure_falls_back_to_safe_window(self):
        self.g.window=main.pygame.display.set_mode((1100,650),main.pygame.RESIZABLE)
        self.g.settings['window_size']=[1100,650]
        self.assertTrue(self.preview())
        actual=main.pygame.display.set_mode
        def reject(size,flags=0):
            if tuple(size)==(1100,650):raise main.pygame.error('display removed')
            return actual(size,flags)
        with patch.object(main.pygame.display,'set_mode',side_effect=reject):self.g.revert_video()
        self.assertFalse(self.g.settings['fullscreen']);self.assertEqual(self.g.window.get_size(),(960,540))
        self.assertIn('safe window',self.g.video_status);self.g.draw()

    def test_safe_start_and_unavailable_saved_mode_keep_other_preferences_and_saves(self):
        settings=copy.deepcopy(self.g.settings);settings.update(fullscreen=True,fullscreen_size=[3840,2160],text_scale=1.3)
        p=self.path/'settings.json';p.write_text(json.dumps(settings));baseline=p.read_bytes()
        self.g.save_game();save=self.g.save_path().read_bytes()
        other=main.Game(data_dir=self.path,safe_video=True)
        self.assertEqual(other.window.get_size(),(960,540));self.assertFalse(other.settings['fullscreen'])
        self.assertEqual(other.settings['text_scale'],1.3);self.assertEqual(p.read_bytes(),baseline)
        self.assertEqual(other.save_path().read_bytes(),save)
        with patch.object(main.pygame.display,'list_modes',return_value=[(1024,768)]):other=main.Game(data_dir=self.path)
        self.assertFalse(other.settings['fullscreen']);self.assertTrue(any('unavailable' in n.text for n in other.notifications))
        settings['fullscreen_size']=[0,0];p.write_text(json.dumps(settings))
        actual=main.pygame.display.set_mode
        def fail_fullscreen(size,flags=0):
            if flags & main.pygame.FULLSCREEN:raise main.pygame.error('fullscreen failed')
            return actual(size,flags)
        with patch.object(main.pygame.display,'set_mode',side_effect=fail_fullscreen):other=main.Game(data_dir=self.path)
        self.assertFalse(other.settings['fullscreen']);self.assertEqual(other.window.get_size(),(960,540))
        self.assertTrue(any('mode failed' in n.text for n in other.notifications))

    def test_resize_during_preview_and_other_actions_cannot_save_candidate(self):
        self.assertTrue(self.preview())
        for key in (main.pygame.K_F5,main.pygame.K_F9,main.pygame.K_h,main.pygame.K_SPACE):self.key(key)
        self.g.route_interface_event(main.pygame.event.Event(main.pygame.WINDOWSIZECHANGED,x=1280,y=720))
        self.assertEqual(self.g.preference_delay,0)
        self.assertFalse(self.g.save_path().exists());self.assertEqual(self.g.state,'video_confirm')
        self.g.persist_preferences()
        self.assertEqual(load_settings(self.path/'settings.json')[0]['window_size'],[960,540])
        self.g.revert_video()

    def test_scaled_clicks_aim_and_black_bars_at_multiple_resolutions(self):
        for size in ((800,450),(1280,720),(1920,1080),(2560,1440),(3840,2160),(3440,1440),(1280,1024)):
            self.assertTrue(self.preview(size));self.click('Keep [Enter]')
            self.g.open_menu('flight');self.g.show_map=False;self.g.draw()
            rect=self.g.viewport()
            center=self.g.window_to_game(rect.center)
            self.assertAlmostEqual(center.x,640,delta=1);self.assertAlmostEqual(center.y,360,delta=1)
            self.point(HELP_LAUNCH_RECT.center);self.assertEqual(self.g.state,'flight_help')
            self.click('Close [Esc]');self.assertEqual(self.g.state,'flight')
            if rect.x or rect.y:
                event=main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=(1,1))
                self.g.route_interface_event(event);self.assertEqual(self.g.state,'flight')
            self.g.settings['text_scale']=1.3;self.g.refresh_fonts();self.g.open_video();self.g.draw()
            self.assertTrue(all(main.pygame.Rect(0,0,1280,720).contains(b['rect']) for b in self.g.ui_buttons))

    def test_quit_from_preview_reverts_before_exit_prompt(self):
        self.assertTrue(self.preview())
        self.g.route_interface_event(main.pygame.event.Event(main.pygame.QUIT))
        self.assertIsNone(self.g.video_pending);self.assertEqual(self.g.window.get_size(),(960,540))
        self.assertEqual(self.g.state,'confirm');self.assertTrue(self.g.pending_confirmation['exit'])
        self.g.cancel_confirmation();self.assertEqual(self.g.state,'video')

    def test_first_window_is_larger_on_a_large_screen(self):
        for desktop,first in (((1366,768),[1152,648]),((1920,1080),[1152,648]),((2560,1440),[1600,900]),((3440,1440),[1600,900]),((3840,2160),[2560,1440]),((2560,300),[1152,648])):
            with patch.object(self.g,'desktop_size',return_value=desktop):self.assertEqual(self.g.first_window_size(),first)
        with patch.object(main.pygame.display,'get_desktop_sizes',return_value=[(3840,2160)]),tempfile.TemporaryDirectory() as fresh:
            self.assertEqual(main.Game(data_dir=fresh,start_menu=False,audio_enabled=False).settings['window_size'],[2560,1440])
            self.assertEqual(main.Game(data_dir=self.path,start_menu=False,audio_enabled=False).settings['window_size'],[960,540],'saved settings stay')

    def test_window_size_cli_bounds_and_startup_clamping(self):
        self.assertEqual(main.parse_window_size('2560x1440'),(2560,1440))
        for value in ('0x0','300x200','99999x1080','1920','abc'):
            with self.assertRaises(main.argparse.ArgumentTypeError):main.parse_window_size(value)
        with patch.object(self.g,'desktop_size',return_value=(1920,1080)):
            self.assertEqual(self.g.fit_window((1600,900)),(1600,900))
            size=self.g.fit_window((3840,2160));self.assertLessEqual(size[0],1840);self.assertLessEqual(size[1],980)


if __name__=='__main__':unittest.main()

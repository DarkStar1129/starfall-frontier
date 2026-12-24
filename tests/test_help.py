"""Regressions for stale release labels and obstructive startup controls."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from interface import HELP_LAUNCH_RECT, HELP_PAGE_SIZE
from persistence import object_data
from platform_support import EDITION
from preferences import DEFAULT_BINDINGS, rebind
from version import APP_TITLE, VERSION


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        # Reproduce an upgraded profile that previously reopened the huge overlay.
        (self.path/'settings.json').write_text(json.dumps({'show_help':True,'text_scale':1.3}))
        self.g = main.Game((960,540),data_dir=self.path,start_menu=True)
        self.g.settings['autosave'] = False
        main.pygame.event.clear();self.addCleanup(main.pygame.quit)

    def key(self,key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=key,mod=0))
        self.g.handle_events()

    def point(self,point):
        rect=self.g.viewport()
        pos=(round(rect.x+point[0]/1280*rect.w),round(rect.y+point[1]/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        self.g.handle_events()

    def click(self,label):
        self.g.draw();button=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(button['enabled']);self.point(button['rect'].center)

    def start(self):
        self.click('New game')
        self.assertEqual(self.g.state,'new_campaign')
        self.click('Start: Standard')
        self.g.enemies=[];self.g.loot=[];self.g.mines=[];self.g.projectiles=[]
        self.g.systems[0].hazard='Clear'

    def test_new_game_ignores_old_overlay_setting_and_manual_flight_works(self):
        self.start()
        self.assertEqual(self.g.state,'flight')
        with patch.object(self.g,'menu_flight_help') as help_panel:
            self.g.draw();help_panel.assert_not_called()
        start=self.g.player.pos.copy()
        pressed=defaultdict(bool);pressed[main.pygame.K_w]=True
        with patch.object(main.pygame.key,'get_pressed',return_value=pressed):self.g.update(.1)
        self.assertLess(self.g.player.pos.y,start.y)
        self.key(main.pygame.K_m);self.assertTrue(self.g.show_map)
        self.key(main.pygame.K_ESCAPE);self.assertFalse(self.g.show_map)
        self.assertEqual(self.g.state,'flight')

    def test_window_menu_save_and_cli_show_the_same_release(self):
        self.assertEqual(main.pygame.display.get_caption()[0],APP_TITLE)
        with patch.object(self.g,'text',wraps=self.g.text) as draw_text:
            self.g.draw()
            labels=[str(c.args[0]) for c in draw_text.call_args_list]
        self.assertIn(f'v{VERSION}  /  {EDITION}',labels)
        self.assertNotIn(f'v3.7  /  {EDITION}',labels)
        self.start();self.assertEqual(self.g.snapshot()['game_version'],VERSION)
        result=subprocess.run([sys.executable,str(Path(main.__file__)),'--version'],capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(),APP_TITLE)

    def test_help_key_escape_and_rebound_help_always_dismiss(self):
        self.start();self.key(main.pygame.K_h);self.assertEqual(self.g.state,'flight_help')
        self.key(main.pygame.K_h);self.assertEqual(self.g.state,'flight')
        self.key(main.pygame.K_h);self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.g.state,'flight') # Escape closes help, not opens Pause.
        rebind(self.g.settings,'Help',main.pygame.K_F1)
        self.key(main.pygame.K_F1);self.assertEqual(self.g.state,'flight_help')
        self.key(main.pygame.K_h);self.assertEqual(self.g.state,'flight_help')
        self.key(main.pygame.K_F1);self.assertEqual(self.g.state,'flight')
        self.key(main.pygame.K_ESCAPE);self.assertEqual(self.g.state,'pause')

    def test_mouse_help_and_close_work_at_scaled_window_without_firing(self):
        self.start();self.g.draw();self.point(HELP_LAUNCH_RECT.center)
        self.assertEqual(self.g.state,'flight_help')
        self.click('Close [Esc]');self.assertEqual(self.g.state,'flight')
        with patch.object(main.pygame.mouse,'get_pressed',return_value=(True,False,False)):
            self.g.update(1/60)
        self.assertEqual(self.g.projectiles,[])
        self.assertTrue(self.g.suppress_fire)
        with patch.object(main.pygame.mouse,'get_pressed',return_value=(False,False,False)):
            self.g.update(1/60)
        self.assertFalse(self.g.suppress_fire)

    def test_reading_help_freezes_physics_combat_and_maneuvers_until_closed(self):
        self.start();self.g.select_contact(self.g.home_contact());self.g.start_maneuver('orbit')
        self.g.update(.1)
        self.g.player.weapon_cooldowns['pulse_laser']=.7
        enemy=main.Enemy('raider_scout',self.g.player.pos+main.Vec2(450,0));self.g.enemies=[enemy]
        self.key(main.pygame.K_h)
        before=(object_data(self.g.player),object_data(enemy),self.g.play_seconds)
        self.key(main.pygame.K_q);self.key(main.pygame.K_b);self.key(main.pygame.K_SPACE)
        self.g.update(2)
        self.assertEqual((object_data(self.g.player),object_data(enemy),self.g.play_seconds),before)
        self.assertEqual(self.g.maneuver['mode'],'orbit')
        self.assertEqual(self.g.projectiles,[])
        self.key(main.pygame.K_ESCAPE);self.g.update(.1)
        self.assertLess(self.g.player.weapon_cooldowns['pulse_laser'],.7)

    def test_help_pages_show_every_actual_binding_and_close_button(self):
        self.start();rebind(self.g.settings,'Orbit',main.pygame.K_F2)
        self.key(main.pygame.K_h)
        seen=[]
        for page in range((len(DEFAULT_BINDINGS)+HELP_PAGE_SIZE-1)//HELP_PAGE_SIZE):
            with patch.object(self.g,'text',wraps=self.g.text) as text:
                self.g.draw()
            seen.extend(str(c.args[0]) for c in text.call_args_list)
            self.assertTrue(any(b['label']=='Close [Esc]' and b['enabled'] for b in self.g.ui_buttons))
            if page==0:self.click('Next page')
        for action,key in self.g.settings['bindings'].items():
            self.assertIn(f'{main.pygame.key.name(key).upper()}: {action}',seen)
        self.assertEqual(self.g.help_page,1)
        self.click('Previous');self.assertEqual(self.g.help_page,0)
        self.click('Close [Esc]');self.assertEqual(self.g.state,'flight')

    def test_pause_settings_and_map_help_returns_to_original_context(self):
        self.start();self.g.open_pause();self.click('Flight help')
        self.key(main.pygame.K_ESCAPE);self.assertEqual(self.g.state,'pause')
        self.click('Settings');self.click('Open flight help')
        self.click('Close [Esc]');self.assertEqual(self.g.state,'settings')
        self.g.open_menu('flight');self.g.show_map=True;self.key(main.pygame.K_h)
        self.assertEqual(self.g.state,'flight_help')
        self.click('Close [Esc]');self.assertTrue(self.g.show_map)
        self.key(main.pygame.K_ESCAPE);self.assertFalse(self.g.show_map)

    def test_loading_and_new_session_never_reopen_help_and_saves_use_current_schema(self):
        self.start();self.key(main.pygame.K_h)
        self.assertTrue(self.g.save_game())
        raw=json.loads(self.g.save_path().read_text());self.assertEqual(raw['version'],main.SAVE_VERSION)
        self.assertTrue(self.g.load_game());self.assertEqual(self.g.state,'flight')
        self.key(main.pygame.K_h);self.g.new_game();self.assertEqual(self.g.state,'flight')
        self.g.persist_preferences()
        self.assertNotIn('show_help',json.loads((self.path/'settings.json').read_text()))


if __name__ == '__main__':unittest.main()

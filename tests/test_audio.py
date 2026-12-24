"""Audio assets, routing, settings and graceful device failure."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['SDL_AUDIODRIVER']='dummy'
import copy
import json
import random
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest.mock import patch
import pygame
import main
from audio_system import AudioEngine, EFFECTS, ENGINE
import music
from preferences import DEFAULT_SETTINGS, load_settings

class AudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.g=main.Game((960,540),data_dir=self.tmp.name,start_menu=False,audio_enabled=True)
        self.g.settings['autosave']=False
        self.g.enemies=[]
        self.a=self.g.audio
        self.addCleanup(self.a.close)

    def test_assets(self):
        self.assertEqual(len(self.a.sounds),27)
        for path in self.a.asset_dir.glob('*.wav'):
            with wave.open(str(path)) as f:
                self.assertEqual((f.getnchannels(),f.getsampwidth(),f.getframerate()),(2,2,22050))
                samples=array('h',f.readframes(f.getnframes()))
                self.assertLess(max(abs(s) for s in samples),32767)
                self.assertGreater(max(samples),100)

    def test_device_failure(self):
        pygame.mixer.quit()
        with patch('pygame.mixer.init',side_effect=pygame.error('unavailable')):
            a=AudioEngine(copy.deepcopy(DEFAULT_SETTINGS))
            self.assertFalse(a.available)
            a.update(self.g,.1)
            self.assertFalse(a.play('scan'))

    def test_disabled_no_device(self):
        with patch('pygame.mixer.init') as init:
            a=AudioEngine({},False);a.retry()
            init.assert_not_called()

    def test_missing_assets(self):
        a=AudioEngine(copy.deepcopy(DEFAULT_SETTINGS),asset_dir=self.tmp.name)
        self.assertFalse(a.available)
        self.assertIn('missing',a.status)

    def test_mute_and_focus(self):
        self.assertTrue(self.a.play('scan'))
        self.g.settings['audio_muted']=True
        self.a.update(self.g,.1)
        self.assertFalse(any(c.get_busy() for c in self.a.channels[EFFECTS:]))
        self.g.settings['audio_muted']=False
        self.a.focused=False
        self.assertFalse(self.a.play('reward'))
        self.g.settings['mute_unfocused']=False
        self.assertTrue(self.a.play('reward'))

    def test_bus_volumes(self):
        self.g.settings['music_volume']=0
        self.a.update(self.g,2)
        self.assertFalse(any(c.get_busy() for c in self.a.channels[:music.CHANNELS]))
        self.assertTrue(self.a.play('scan'))

    def test_rate_and_distance(self):
        self.assertTrue(self.a.play('laser'))
        self.assertFalse(self.a.play('laser'))
        self.assertFalse(self.a.play('explosion',pygame.Vector2(2000,0),pygame.Vector2()))

    def test_scenes(self):
        from types import SimpleNamespace
        e=SimpleNamespace(alive=True,pos=self.g.player.pos+pygame.Vector2(2000,0),boss=True,hull=100,hull_max=100)
        self.g.enemies=[e];self.a.update(self.g,2)
        self.assertEqual(self.a.scene,'explore')
        e.pos=self.g.player.pos.copy();self.a.update(self.g,.1)
        self.assertEqual(self.a.scene,'boss')
        e.boss=False;self.a.update(self.g,2)
        self.assertEqual(self.a.scene,'combat')
        self.g.docked=True;self.a.update(self.g,2)
        self.assertEqual(self.a.scene,'station')

    def test_engine_pauses(self):
        self.g.player.vel=pygame.Vector2(100,0)
        self.a.update(self.g,.1)
        self.assertTrue(self.a.channels[ENGINE].get_busy())
        self.g.open_menu('audio');self.a.update(self.g,.1)
        self.assertFalse(self.a.channels[ENGINE].get_busy())

    def test_scan_cooldown(self):
        with patch.object(self.g,'play_sound') as sound:
            self.g.scan();self.g.scan()
            self.assertEqual([c.args for c in sound.call_args_list],[('scan',)])

    def test_preferences(self):
        self.g.audio_setting('music_volume',-10)
        settings,_=load_settings(Path(self.tmp.name)/'settings.json')
        self.assertEqual(settings['music_volume'],25)
        (Path(self.tmp.name)/'settings.json').write_text(json.dumps({'master_volume':True,'effects_volume':101}))
        settings,_=load_settings(Path(self.tmp.name)/'settings.json')
        self.assertEqual(settings['master_volume'],70)
        self.assertEqual(settings['effects_volume'],75)

    def test_menu_large_text(self):
        self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        self.g.open_menu('audio');self.g.draw()
        pygame.image.save(self.g.screen,'/tmp/starfall-audio-menu.png')
        self.g.back();self.assertEqual(self.g.state,'settings')

    def test_no_rng_changes(self):
        state=random.getstate()
        self.a.update(self.g,.1);self.a.play('scan')
        self.assertEqual(state,random.getstate())

if __name__=='__main__':unittest.main()

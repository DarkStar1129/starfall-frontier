"""Extraction UI predicts real recovery, preserves progress, and never mutates RNG."""
import copy
import os
import random
import tempfile
import unittest
from unittest.mock import patch
os.environ['SDL_VIDEODRIVER']='dummy'
import main
from flight_hud import TOOL_RECT, EXTRACT_ACTION, COMPACT_TARGET
from rendering import Canvas


class MiningFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.g=main.Game((1280,720),data_dir=self.temp.name,start_menu=False,audio_enabled=False)
        self.g.settings['autosave']=False
        self.g.enemies=[];self.g.projectiles=[];self.g.mines=[];self.g.loot=[]
        self.addCleanup(main.pygame.quit)

    def ready(self,kind='mining'):
        g=self.g;key='mining_laser' if kind=='mining' else 'salvage_cutter'
        g.player.extra_utilities=[key,''];g.player.owned_modules.add(key);g.player.recalculate_stats()
        poi=next(p for p in g.pois if p.resource_kind==kind and not p.resolved)
        poi.discovered=True;g.player.pos=poi.pos+main.Vec2(170,0);g.player.vel=main.Vec2();g.player.time_since_hit=99
        g.state='flight';g.show_map=False;g.docked=False;g.target=('poi',poi)
        return poi

    def test_next_yield_matches_actual_at_cargo_and_deposit_boundaries(self):
        g=self.g
        for kind,stock,free in [('mining',{'ore':8},2),('mining',{'ore':1},10),('salvage',{'scrap':1,'engine_parts':5},10)]:
            with self.subTest(kind=kind,stock=stock,free=free):
                g.stop_extraction();g.reset_extraction_feedback();p=self.ready(kind)
                p.resource_initial=dict(stock);p.resource_stock=dict(stock);p.resource_progress=0;p.resolved=False
                for key in g.player.inventory:g.player.inventory[key]=0
                g.player.inventory['ore']=g.player.stats['cargo_max']-free;g.player.recalculate_stats()
                before=dict(g.player.inventory);predicted=g.extraction_readout(p)['next_yield']
                self.assertTrue(g.toggle_extraction());g.update_industry(4)
                delta={k:g.player.inventory[k]-before[k] for k in before if g.player.inventory[k]!=before[k]}
                self.assertEqual(predicted,delta);self.assertEqual(g.extraction_feedback['last'],delta)
                self.assertEqual(g.extraction_feedback['total'],sum(delta.values()))
                self.assertFalse(any(n.text.startswith('Recovered ') for n in g.notifications))

    def test_countdown_uses_specialist_rate_and_interruption_reason_persists(self):
        g=self.g;p=self.ready();g.player.ship_id='prospector';g.player.owned_ships.add('prospector');g.player.recalculate_stats()
        self.assertTrue(g.toggle_extraction());seconds=g.resource_tool('mining')[1]['seconds']
        g.update_industry(seconds*.25)
        self.assertAlmostEqual(g.extraction_readout(p)['seconds'],seconds*.75)
        g.update_industry(.1,firing=True)
        self.assertEqual(g.extraction_readout(p)['state'],'STOPPED')
        self.assertIn('Firing weapons',g.extraction_readout(p)['detail'])
        self.assertAlmostEqual(p.resource_progress,.25)
        self.assertTrue(g.toggle_extraction());self.assertEqual(g.extraction_feedback['reason'],'')
        g.update_industry(seconds*.75);self.assertEqual(g.extraction_feedback['last'],{'ore':4})

    def test_near_full_warning_once_and_full_hold_explanation(self):
        g=self.g;p=self.ready();g.player.inventory['ore']=148;g.player.recalculate_stats()
        self.assertTrue(g.toggle_extraction())
        with patch.object(g,'notify') as notify:
            g.update_industry(12)
            warnings=[a for a in notify.call_args_list if '90%' in a.args[0]]
            self.assertEqual(len(warnings),1)
        g.update_industry(8)
        self.assertIsNone(g.extraction_target)
        data=g.extraction_readout(p);self.assertEqual(data['free'],0);self.assertEqual(data['next_yield'],{})
        self.assertIn('Cargo full',data['detail']);self.assertFalse(data['can_start'])

    def test_visuals_animate_at_native_densities_without_mutating_world_or_rng(self):
        g=self.g;p=self.ready();g.toggle_extraction();g.camera=g.player.pos-main.Vec2(640,360)
        before=g.snapshot();rng=random.getstate()
        for size in ((1280,720),(2560,1440)):
            g.screen=Canvas(size);g.refresh_fonts();g.screen.fill((0,0,0));g.industry_time=0
            g.draw_extraction_effects();first=main.pygame.image.tobytes(g.screen,'RGB')
            g.screen.fill((0,0,0));g.industry_time=.17;g.draw_extraction_effects()
            self.assertNotEqual(first,main.pygame.image.tobytes(g.screen,'RGB'))
            g.show_map=True;g.screen.fill((0,0,0));g.draw_extraction_effects()
            self.assertEqual(main.pygame.mask.from_threshold(g.screen,(0,0,0),(1,1,1,255)).count(),size[0]*size[1])
            g.show_map=False
        self.assertEqual(random.getstate(),rng);self.assertEqual(g.snapshot()['player'],before['player'])
        self.assertEqual(g.snapshot()['system_states'],before['system_states'])
        self.assertFalse(TOOL_RECT.colliderect(COMPACT_TARGET))
        self.assertLess(TOOL_RECT.bottom,666)

    def test_real_mouse_start_stop_rebound_key_and_panel_click_do_not_fire(self):
        g=self.g;p=self.ready();g.settings['text_scale']=1.3;g.refresh_fonts();g.draw()
        viewport=g.viewport();x,y=EXTRACT_ACTION.center
        pos=(round(viewport.x+x/1280*viewport.w),round(viewport.y+y/720*viewport.h))
        for active in (True,False):
            main.pygame.event.clear();main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
            g.handle_events();self.assertEqual(g.extraction_target is p,active);self.assertTrue(g.suppress_fire)
            self.assertFalse(g.projectiles)
        g.settings['bindings']['Mine / salvage']=main.pygame.K_SEMICOLON
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=main.pygame.K_SEMICOLON,mod=0))
        g.handle_events();self.assertIs(g.extraction_target,p)

    def test_pause_and_reload_preserve_work_but_reset_transient_feedback(self):
        g=self.g;p=self.ready();g.toggle_extraction();g.update_industry(5)
        g.tick_extraction_feedback(.2);timer=g.extraction_feedback['pulse'];clock=g.industry_time
        g.open_pause();g.update(5)
        self.assertEqual(g.extraction_feedback['pulse'],timer);self.assertEqual(g.industry_time,clock)
        self.assertTrue(g.save_game());self.assertTrue(g.load_game())
        p=g.selected_contact().obj;self.assertAlmostEqual(p.resource_progress,.25)
        self.assertEqual(g.extraction_feedback['last'],{});self.assertIsNone(g.extraction_target)
        self.assertAlmostEqual(g.extraction_readout(p)['seconds'],3)
        self.assertTrue(g.extraction_readout(p)['can_start'])


if __name__=='__main__':unittest.main()

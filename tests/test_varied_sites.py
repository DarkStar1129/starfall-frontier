"""Real site choices, extraction, old-save migration, and transactional validation."""
import copy
import json
import os
from pathlib import Path
import random
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER']='dummy'
import main
from persistence import object_data
from varied_sites import SITES, add_varied_sites, site_keys


class VariedSiteTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.g=main.Game((1280,720),data_dir=self.temp.name,start_menu=False,audio_enabled=False)
        self.g.settings['autosave']=False
        self.g.enemies=[]
        self.addCleanup(main.pygame.quit)

    def site(self,key):
        g=self.g
        index=next(i for i,s in enumerate(g.systems) if key in site_keys(s,g.systems))
        if g.current_system!=index:
            g.store_current_system_state();g.current_system=index
            g.generate_system_contents(g.systems[index])
        return next(p for p in g.pois if p.survey_site.get('key')==key)

    def approach(self,key):
        p=self.site(key);g=self.g
        g.state='flight';g.docked=False;g.player.pos=p.pos.copy();g.player.vel=main.Vec2()
        g.player.scan_cooldown=0;g.scan();g.activate_poi(p)
        self.assertEqual(g.state,'survey_site')
        return p

    def equip(self,kind):
        key='mining_laser' if kind=='mining' else 'salvage_cutter'
        self.g.player.extra_utilities=[key,''];self.g.player.owned_modules.add(key)
        self.g.player.recalculate_stats()

    def test_generation_is_deterministic_spaced_rng_neutral_and_covers_six_types(self):
        seen=set()
        for system in self.g.systems:
            before=random.getstate();sites=[];add_varied_sites(system,sites,self.g.systems,main.POI)
            self.assertEqual(before,random.getstate())
            again=[];add_varied_sites(system,again,self.g.systems,main.POI)
            self.assertEqual([object_data(p) for p in sites],[object_data(p) for p in again])
            add_varied_sites(system,sites,self.g.systems,main.POI);self.assertEqual(len(sites),2)
            self.assertTrue(sites[0].discovered);self.assertFalse(sites[1].discovered)
            self.assertGreater(sites[0].pos.distance_to(sites[1].pos),310)
            seen.update(p.survey_site['key'] for p in sites)
        self.assertEqual(seen,set(SITES))

    def test_every_approach_has_correct_one_shot_rewards_and_valid_save(self):
        for index in (0,1):
            # Fresh system history lets this independent branch choose the other approach.
            self.g.system_states={};self.g.generate_system_contents(self.g.systems[self.g.current_system])
            for key,site in SITES.items():
                with self.subTest(key=key,choice=index):
                    g=self.g;p=self.approach(key);choice=site['choices'][index]
                    if 'tool' in choice:self.equip(choice['tool'])
                    g.player.energy=g.player.stats['energy_max'];g.player.shield=g.player.stats['shield_max']
                    before=(g.player.credits,g.player.inventory['research_data'],g.player.energy,g.player.shield,g.player.hull)
                    self.assertTrue(g.complete_survey(index))
                    self.assertEqual(g.player.credits,before[0]+choice['credits'])
                    self.assertEqual(g.player.inventory['research_data'],before[1]+choice['data'])
                    self.assertEqual(g.player.energy,before[2]-choice.get('energy',0))
                    self.assertEqual(g.player.shield,before[3]-choice.get('shield',0))
                    self.assertEqual(g.player.hull,before[4])
                    if choice.get('reveal'):self.assertTrue(all(p.discovered for p in g.pois))
                    self.assertFalse(g.complete_survey(index));self.assertFalse(g.complete_survey(1-index))
                    self.assertEqual(g.player.credits,before[0]+choice['credits'])
                    g.validate_save(g.snapshot())

    def test_scan_range_distance_velocity_tool_and_charge_gate_choices(self):
        g=self.g;p=self.site('comet');g.activate_poi(p)
        self.assertFalse(g.complete_survey(1))
        g.state='flight';g.player.pos=p.pos+main.Vec2(g.player.stats['scan_range']+1,0);g.player.scan_cooldown=0;g.scan()
        self.assertFalse(p.survey_site['scanned'])
        p=self.approach('comet');g.player.pos+=main.Vec2(500,0)
        self.assertFalse(g.complete_survey(1));g.player.pos=p.pos.copy()
        g.player.vel=main.Vec2(71,0);self.assertFalse(g.complete_survey(1));g.player.vel=main.Vec2()
        self.assertFalse(g.complete_survey(0));self.assertFalse(p.resolved)
        self.assertTrue(g.complete_survey(1))
        p=self.approach('observatory');g.player.shield=29
        self.assertFalse(g.complete_survey(0));self.assertTrue(g.complete_survey(1))
        p=self.approach('lifeboat');g.player.energy=34
        self.assertFalse(g.complete_survey(0));g.player.energy=35
        self.assertTrue(g.complete_survey(0));self.assertEqual(g.player.energy,0)

    def test_full_hold_preserves_deposit_partial_mining_and_save_reload(self):
        g=self.g;p=self.approach('comet');self.equip('mining')
        g.player.inventory['ore']=g.player.stats['cargo_max']-12;g.player.recalculate_stats()
        self.assertTrue(g.complete_survey(0))
        identity=p.survey_site['id']+':yield';node=next(q for q in g.pois if q.resource_id==identity)
        g.state='flight';g.player.pos=node.pos.copy();g.target=('poi',node)
        self.assertFalse(g.toggle_extraction());self.assertEqual(node.resource_stock['ore'],160)
        g.player.inventory['ore']=0;g.player.recalculate_stats();g.player.time_since_hit=99
        self.assertTrue(g.toggle_extraction());g.update_industry(5)
        self.assertEqual(node.resource_stock['ore'],156);self.assertAlmostEqual(node.resource_progress,.25)
        self.assertTrue(g.save_game());self.assertTrue(g.load_game())
        restored=next(q for q in g.pois if q.resource_id==identity)
        self.assertEqual(restored.resource_stock['ore'],156);self.assertAlmostEqual(restored.resource_progress,.25)
        p=next(q for q in g.pois if q.survey_site.get('key')=='comet')
        g.player.pos=p.pos.copy();g.activate_poi(p);self.assertFalse(g.complete_survey(0))
        # Leaving and regenerating the cached system cannot restock it.
        g.store_current_system_state();g.generate_system_contents(g.systems[g.current_system])
        self.assertEqual(next(q for q in g.pois if q.resource_id==identity).resource_stock['ore'],156)

    def test_v12_migration_preserves_existing_entities_and_adds_only_two_sites(self):
        g=self.g
        g.pois=[p for p in g.pois if not p.survey_site]
        g.pois[0].resolved=True;original=[object_data(p) for p in g.pois]
        data=g.snapshot();data['version']=12;data['game_version']='3.21'
        for state in data['system_states'].values():
            for p in state['pois']:p.pop('survey_site')
        rng=copy.deepcopy(data['rng_state']);g.save_path().write_text(json.dumps(data))
        self.assertTrue(g.load_game());self.assertEqual(len(g.pois),len(original)+2)
        self.assertEqual([object_data(p) for p in g.pois[:len(original)]],original)
        self.assertEqual(main.encode(random.getstate()),rng)
        self.assertTrue(g.save_game());self.assertEqual(json.loads(g.save_path().read_text())['version'],main.SAVE_VERSION)

    def test_corrupt_sites_and_unearned_or_missing_deposits_rejected_without_mutation(self):
        g=self.g;p=self.approach('comet');self.equip('mining');self.assertTrue(g.complete_survey(0))
        base=g.snapshot();sid=g.systems[g.current_system].system_id
        i=next(i for i,p in enumerate(base['system_states'][sid]['pois']) if p['survey_site'].get('key')=='comet')
        cases=[]
        for field,value in (('key','invalid'),('id','wrong'),('choice','3'),('scanned',False),('time',float('nan'))):
            bad=copy.deepcopy(base);bad['system_states'][sid]['pois'][i]['survey_site'][field]=value;cases.append(bad)
        bad=copy.deepcopy(base);bad['system_states'][sid]['pois'][i].pop('survey_site');cases.append(bad)
        bad=copy.deepcopy(base);bad['system_states'][sid]['pois'].append(copy.deepcopy(bad['system_states'][sid]['pois'][i]));cases.append(bad)
        bad=copy.deepcopy(base);bad['system_states'][sid]['pois']=[p for p in bad['system_states'][sid]['pois'] if ':survey:' not in p['resource_id']];cases.append(bad)
        bad=copy.deepcopy(base);bad['system_states'][sid]['pois'][i]['survey_site']['choice']='1';cases.append(bad)
        for bad in cases:
            with self.assertRaises(ValueError):g.validate_save(bad)
        self.assertEqual(g.snapshot()['player'],base['player'])
        self.assertEqual(p.survey_site['choice'],'0')

    def test_real_mouse_choice_escape_journal_and_navigation(self):
        g=self.g;p=self.approach('comet');g.settings['text_scale']=1.3;g.refresh_fonts();g.draw()
        button=next(b for b in g.ui_buttons if b['label']=='Preserve the ice record')
        viewport=g.viewport();x,y=button['rect'].center
        point=(round(viewport.x+x/1280*viewport.w),round(viewport.y+y/720*viewport.h))
        main.pygame.event.clear()
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=point))
        g.handle_events();self.assertTrue(p.resolved)
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=main.pygame.K_ESCAPE,mod=0))
        g.handle_events();self.assertEqual(g.state,'flight')
        g.open_journal();g.journal_tab='Sites';g.draw();g.open_survey(p,True);g.draw();g.back()
        self.assertEqual(g.state,'journal')
        g.navigation_filter='Discoveries';self.assertIn(p,[c.obj for c in g.navigation_rows()])


if __name__=='__main__':unittest.main()

"""Discovery progression, no duplicate rewards, fabrication, and save migration."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import random
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import main
from discovery_content import KINDS, TYPES, MATERIALS, RECORDS, PROJECTS
from exploration import add_discovery_sites
from persistence import object_data, read_json
from preferences import load_settings, rebind


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.g=main.Game((960,540),data_dir=self.path,start_menu=False)
        self.g.settings['autosave']=False
        self.g.enemies=[]
        main.pygame.event.clear()
        self.addCleanup(main.pygame.quit)

    def site(self,kind):
        return next(p for p in self.g.pois if p.discovery_id and RECORDS[p.discovery_key]['kind']==kind)

    def key(self,key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=key,mod=0))
        self.g.handle_events()

    def click(self,label):
        self.g.draw()
        button=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(button['enabled'])
        viewport=self.g.viewport();x,y=button['rect'].center
        point=(round(viewport.x+x/1280*viewport.w),round(viewport.y+y/720*viewport.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=point))
        self.g.handle_events()

    def recover(self,kind):
        p=self.site(kind)
        self.g.state='flight';self.g.docked=False
        self.g.player.pos=p.pos.copy();self.g.player.scan_cooldown=0
        self.g.scan();self.g.activate_poi(p)
        self.assertEqual(self.g.state,'discovery')
        self.assertTrue(self.g.recover_discovery())
        return p

    def test_sites_are_deterministic_spaced_and_do_not_change_random_state(self):
        for system in self.g.systems:
            before=random.getstate()
            sites=[];add_discovery_sites(system,sites,main.POI)
            self.assertEqual(random.getstate(),before)
            again=[];add_discovery_sites(system,again,main.POI)
            self.assertEqual([object_data(p) for p in sites],[object_data(p) for p in again])
            add_discovery_sites(system,sites,main.POI)
            self.assertEqual(len(sites),4)
            self.assertEqual({p.type for p in sites},set(TYPES.values()))
            self.assertTrue(sites[0].discovered)
            self.assertFalse(any(p.surveyed or p.resolved for p in sites))
            for i,p in enumerate(sites):
                self.assertTrue(400<=p.pos.x<=5200 and 400<=p.pos.y<=5200)
                self.assertTrue(all(p.pos.distance_to(q.pos)>300 for q in sites[i+1:]))
        self.site('station').discovered=False
        self.g.navigation_filter='Discoveries'
        contacts=self.g.navigation_rows()
        self.assertTrue(contacts)
        self.assertTrue(all(c.kind=='poi' and (c.obj.discovery_id or c.obj.survey_site) and c.obj.discovered for c in contacts))
        self.assertNotIn(self.site('station'),[c.obj for c in contacts])

    def test_scan_range_cooldown_and_survey_before_interaction(self):
        p=self.site('log')
        self.g.activate_poi(p)
        self.assertEqual(self.g.state,'flight')
        self.assertFalse(p.resolved)
        self.g.player.pos=p.pos+main.Vec2(self.g.player.stats['scan_range']+1,0)
        self.g.scan();self.assertFalse(p.surveyed)
        self.g.player.pos=p.pos.copy();self.g.scan();self.assertFalse(p.surveyed)
        self.g.player.scan_cooldown=0;self.g.scan()
        self.assertTrue(p.surveyed)
        self.g.activate_poi(p)
        self.assertEqual(self.g.state,'discovery')
        self.assertFalse(p.resolved)
        position=self.g.player.pos.copy();self.g.update(10)
        self.assertEqual(self.g.player.pos,position)
        self.assertEqual(self.g.exploration['journal'],[])

    def test_recover_rewards_once_with_full_cargo_and_reveal_next_clue(self):
        p=self.site('log');station=self.site('station')
        station.discovered=False
        self.g.player.cargo_used=self.g.player.stats['cargo_max']
        credits=self.g.player.credits;research=self.g.player.inventory['research_data']
        self.recover('log')
        self.assertEqual(self.g.player.credits,credits+100)
        self.assertEqual(self.g.player.inventory['research_data'],research+2)
        self.assertEqual(self.g.exploration['materials']['data_core'],1)
        self.assertEqual(self.g.player.cargo_used,self.g.player.stats['cargo_max'])
        self.assertTrue(station.discovered)
        self.assertFalse(station.surveyed)
        balances=(self.g.player.credits,copy.deepcopy(self.g.exploration))
        self.assertFalse(self.g.recover_discovery())
        self.assertEqual((self.g.player.credits,self.g.exploration),balances)
        self.assertTrue(p.resolved)

    def test_mouse_recovery_journal_reading_and_clue_waypoint(self):
        p=self.site('log');self.g.player.pos=p.pos.copy()
        self.key(main.pygame.K_q);self.key(main.pygame.K_e)
        self.click('Recover record and sample')
        self.click('Track the next clue')
        self.assertEqual(self.g.state,'flight')
        self.assertEqual(self.g.waypoint['label'],self.site('station').name)
        self.assertTrue(self.g.suppress_fire)
        self.key(main.pygame.K_k)
        self.assertEqual(self.g.state,'journal')
        self.g.read_discovery(self.g.exploration['journal'][0])
        self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.g.state,'journal')
        self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.g.state,'flight')

    def test_cannot_recover_remotely(self):
        p=self.site('log');p.surveyed=True;p.discovered=True
        self.g.discovery_selection=p.discovery_id
        self.g.player.pos=p.pos+main.Vec2(1000,0)
        self.assertFalse(self.g.recover_discovery())
        self.assertEqual(len(self.g.exploration['journal']),0)

    def test_fabrication_gates_and_real_equipment_effect(self):
        self.g.docked=True;self.g.player.pos=self.g.station_pos.copy();self.g.state='journal'
        self.assertFalse(self.g.fabricate('survey_array'))
        self.recover('log')
        self.assertFalse(self.g.fabricate('survey_array'))
        self.g.docked=True;self.g.player.pos=self.g.station_pos.copy();self.g.state='journal'
        self.g.player.credits=119
        self.assertFalse(self.g.fabricate('survey_array'))
        self.g.player.credits=120
        self.assertTrue(self.g.fabricate('survey_array'))
        self.assertEqual(self.g.player.credits,0)
        self.assertEqual(self.g.exploration['materials']['data_core'],0)
        self.assertEqual(self.g.player.modules['utility'],'basic_scanner')
        self.assertFalse(self.g.fabricate('survey_array'))
        items=self.g.available_module_items()
        index=next(i for i,(_,key,_) in enumerate(items) if key=='survey_array')
        self.g.try_buy_or_equip_module(index)
        self.assertAlmostEqual(self.g.player.stats['scan_range'],1024)
        self.assertNotIn('lattice_shield',[key for _,key,_ in items])
        self.assertTrue(self.g.save_game('slot_1'))
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertAlmostEqual(self.g.player.stats['scan_range'],1024)

    def test_all_equipment_is_earnable_from_four_systems_without_random_drops(self):
        # Use actual travel charges and discovery payouts from a fresh balance.
        for index in (0,1,2,3):
            if index:
                self.g.systems[index].discovered=True
                self.g.jump_to_system(index)
                self.assertEqual(self.g.current_system,index)
            for kind in KINDS:self.recover(kind)
        self.g.player.pos=self.g.station_pos.copy();self.g.docked=True;self.g.state='journal'
        for key in PROJECTS:
            self.assertTrue(self.g.fabricate(key),key)
        self.assertEqual(set(self.g.exploration['fabricated']),set(PROJECTS))
        for key in PROJECTS:
            items=self.g.available_module_items()
            self.g.try_buy_or_equip_module(next(i for i,(_,mid,_) in enumerate(items) if mid==key))
        self.assertAlmostEqual(self.g.player.stats['speed'],305)
        self.assertEqual(self.g.player.stats['shield_max'],130)
        self.assertEqual(self.g.player.stats['shield_regen'],18)
        self.assertEqual(self.g.player.stats['energy_regen'],29)
        self.assertEqual(self.g.player.stats['scan_range'],800)
        self.assertTrue(self.g.player.has_module_trait('dash'))
        self.assertTrue(self.g.player.has_module_trait('magnet'))
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())

    def test_recovered_sites_journal_materials_and_targets_survive_travel_and_load(self):
        p=self.recover('log')
        self.g.select_contact(next(c for c in self.g.contacts() if c.obj is p))
        self.g.save_game('slot_1')
        saved=copy.deepcopy(self.g.exploration)
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertEqual(self.g.exploration,saved)
        self.assertEqual(self.g.selected_contact().obj.discovery_id,p.discovery_id)
        self.g.player.credits=1000;self.g.systems[1].discovered=True
        self.g.jump_to_system(1);self.g.jump_to_system(0)
        self.assertTrue(self.site('log').resolved)
        self.assertTrue(self.site('log').surveyed)
        self.g.discovery_selection=self.site('log').discovery_id
        self.g.player.pos=self.site('log').pos.copy()
        self.assertFalse(self.g.recover_discovery())

    def test_upgrade_v33_preserves_entities_target_rng_and_cleared_sites(self):
        enemy=main.Enemy('raider_scout',self.g.player.pos+main.Vec2(150,0));enemy.hull=17
        self.g.enemies=[enemy];self.g.cycle_target(True)
        original=[p for p in self.g.pois if not p.discovery_id]
        original[0].resolved=True
        self.g.pois=original
        data=self.g.snapshot();data['version']=4;data['game_version']='3.3';data.pop('exploration')
        for state in data['system_states'].values():
            for p in state['pois']:
                for field in ('discovery_id','discovery_key','surveyed'):p.pop(field,None)
        rng=copy.deepcopy(data['rng_state'])
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(len(self.g.pois),len(original)+4)
        self.assertTrue(self.g.pois[0].resolved)
        self.assertEqual(self.g.selected_contact().obj.hull,17)
        self.assertEqual(main.encode(random.getstate()),rng)
        self.assertEqual(self.g.exploration['journal'],[])
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'],main.SAVE_VERSION)

    def test_bad_exploration_metadata_is_rejected_transactionally(self):
        self.recover('log');base=self.g.snapshot()
        cases=[]
        bad=copy.deepcopy(base);bad.pop('exploration');cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['journal']*=2;cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['materials']['data_core']=99;cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['materials']['data_core']=True;cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['journal'][0]['key']='no_such_record';cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['journal'][0]['system_id']='sys_11';cases.append(bad)
        bad=copy.deepcopy(base);bad['exploration']['fabricated']=['echo_drive'];cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['owned_modules'].append('survey_array');cases.append(bad)
        bad=copy.deepcopy(base);bad['system_states']['sys_0']['pois'].pop();cases.append(bad)
        player=self.g.player;exploration=self.g.exploration;state=random.getstate()
        for bad in cases:
            self.g.save_path().write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()):self.assertFalse(self.g.load_game())
            self.assertIs(self.g.player,player)
            self.assertIs(self.g.exploration,exploration)
            self.assertEqual(random.getstate(),state)

    def test_discovery_and_fabrication_autosave_and_backup_recovery(self):
        self.g.settings['autosave']=True
        self.recover('log')
        first=next(self.path.glob('autosave_*.json'))
        self.assertEqual(len(read_json(first)['exploration']['journal']),1)
        self.g.state='journal';self.g.docked=True;self.g.player.pos=self.g.station_pos.copy()
        self.assertTrue(self.g.fabricate('survey_array'))
        self.assertEqual(len(list(self.path.glob('autosave_*.json'))),2)
        self.g.save_game();self.g.save_game()
        self.g.save_path().write_text('{broken')
        self.assertTrue(self.g.load_game())
        self.assertIn('survey_array',self.g.exploration['fabricated'])

    def test_new_game_resets_exploration_without_removing_manual_slot(self):
        self.recover('log');self.g.save_game('slot_2')
        self.g.new_game()
        self.assertEqual(self.g.exploration['journal'],[])
        self.assertFalse(any(p.resolved for p in self.g.pois if p.discovery_id))
        self.assertTrue(self.g.save_path('slot_2').exists())
        self.assertTrue(self.g.load_game(self.g.save_path('slot_2')))
        self.assertEqual(len(self.g.exploration['journal']),1)

    def test_journal_binding_migrates_and_rebinds(self):
        old={k:v for k,v in self.g.settings['bindings'].items() if k!='Discovery journal'}
        old['Scan']=main.pygame.K_k
        path=self.path/'migration.json';path.write_text(json.dumps({'bindings':old}))
        settings,_=load_settings(path)
        self.assertEqual(settings['bindings']['Scan'],main.pygame.K_k)
        self.assertNotEqual(settings['bindings']['Discovery journal'],main.pygame.K_k)
        self.g.settings=settings
        self.key(settings['bindings']['Discovery journal'])
        self.assertEqual(self.g.state,'journal')

    def test_journal_pagination_station_back_and_all_records_fit_largest_font(self):
        self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        for kind in KINDS:self.recover(kind)
        self.g.state='station';self.g.docked=True;self.g.player.pos=self.g.station_pos.copy()
        self.g.open_journal()
        for tab in ('Records','Blueprints','Samples'):
            self.g.journal_tab=tab;self.g.draw()
        self.g.back();self.assertEqual(self.g.state,'station')
        for record in RECORDS.values():
            for field,limit in (('brief',3),('body',7),('clue',3)):
                words=record[field].split();lines=0
                while words:
                    line=words.pop(0)
                    while words and self.g.small.size(line+' '+words[0])[0]<=1090:
                        line+=' '+words.pop(0)
                    lines+=1
                self.assertLessEqual(lines,limit,(record['title'],field,lines))
        self.g.player.credits=2000;self.g.systems[1].discovered=True;self.g.jump_to_system(1)
        for kind in KINDS:self.recover(kind)
        self.g.open_journal();self.g.journal_tab='Records'
        self.g.change_page(1);self.assertEqual(self.g.journal_page,1)
        self.g.draw()


if __name__=='__main__':unittest.main()

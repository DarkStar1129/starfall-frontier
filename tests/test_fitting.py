"""Ship fitting transactions, actual combat effects, presets, and legacy migration."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER']='dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import main
from discovery_content import PROJECTS
from fitting import (HULL_FITTING, MODULE_COSTS, WEAPON_COSTS, capture_loadout,
                     fitting_budget, fitting_errors)
from persistence import read_json


class FittingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.g=main.Game((960,540),data_dir=self.path,start_menu=False)
        self.g.settings['autosave']=False
        self.g.player.credits=10000
        self.dock()
        main.pygame.event.clear();self.addCleanup(main.pygame.quit)

    def dock(self):
        self.g.player.pos=self.g.station_pos.copy();self.g.docked=True
        self.g.open_menu('equipment')

    def own_standard(self):
        self.g.player.owned_modules.update(key for group in main.MODULES.values() for key in group if key not in PROJECTS and not group[key].get("requires_expedition"))
        self.g.player.owned_weapons.update(main.WEAPONS)
        self.g.player.unlocked_research.update(main.RESEARCH_NODES)

    def fit(self,key,category,index=0):
        return self.g.apply_fitting(key,category,index)

    def click(self,label):
        self.g.draw();button=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(button['enabled'],label)
        viewport=self.g.viewport();x,y=button['rect'].center
        pos=(round(viewport.x+x/1280*viewport.w),round(viewport.y+y/720*viewport.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
        self.g.handle_events()

    def test_preview_changes_nothing_until_mouse_apply_and_no_free_repair(self):
        self.g.player.hull=37;self.g.player.energy=15
        self.g.choose_fitting_slot('rig',0)
        index=next(i for i,(key,_) in enumerate(self.g.fitting_choices()) if key=='armor_rig')
        self.g.fitting_page=index//4;self.g.select_fitting_choice(index)
        before=(capture_loadout(self.g.player),self.g.player.credits)
        candidate,errors,cost=self.g.preview_fitting()
        self.assertFalse(errors);self.assertEqual(cost,450)
        self.assertEqual(candidate.stats['hull_max'],215)
        self.assertEqual(candidate.stats['speed'],212.5)
        self.assertEqual((capture_loadout(self.g.player),self.g.player.credits),before)
        self.click('Buy and fit / 450 cr')
        self.assertEqual(self.g.player.rigs[0],'armor_rig')
        self.assertEqual(self.g.player.hull,37)
        self.assertEqual(self.g.player.energy,15)
        self.assertEqual(self.g.player.credits,9550)
        self.assertFalse(self.fit('armor_rig','rig'))
        self.assertEqual(self.g.player.credits,9550)

    def test_second_utility_combines_traits_and_duplicates_are_rejected(self):
        self.own_standard()
        self.assertTrue(self.fit('long_range_scanner','utility',0))
        self.assertTrue(self.fit('salvage_drone','utility',1))
        self.assertEqual(self.g.player.stats['scan_range'],864)
        self.assertTrue(self.g.player.has_module_trait('magnet'))
        before=capture_loadout(self.g.player)
        self.assertFalse(self.fit('long_range_scanner','utility',1))
        self.assertEqual(capture_loadout(self.g.player),before)
        self.assertFalse(self.fit('repair_nanobots','utility',2))

    def test_exploration_array_can_work_with_salvage_in_second_slot(self):
        log=next(p for p in self.g.pois if p.type=='Ship Log')
        self.g.player.pos=log.pos.copy();self.g.docked=False;self.g.state='flight'
        self.g.scan();self.g.activate_poi(log);self.assertTrue(self.g.recover_discovery())
        self.dock();self.g.open_journal();self.assertTrue(self.g.fabricate('survey_array'))
        self.g.player.unlocked_research.add('salvage_drone')
        self.assertTrue(self.fit('survey_array','utility',0))
        self.assertTrue(self.fit('salvage_drone','utility',1))
        self.assertEqual(self.g.player.stats['scan_range'],1024)
        self.assertTrue(self.g.player.has_module_trait('magnet'))
        self.g.save_game();self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.extra_utilities[0],'salvage_drone')
        self.assertEqual(self.g.exploration['fabricated'],['survey_array'])

    def test_strongest_scanner_wins_and_damage_bonuses_add(self):
        p=self.g.player
        p.modules['utility']='survey_array';p.extra_utilities[0]='prospector_array'
        p.rigs[0]='weapon_rig';p.recalculate_stats()
        self.assertEqual(p.stats['scan_range'],1024)
        self.assertTrue(p.has_module_trait('magnet'))
        p.modules['utility']='targeting_computer';p.recalculate_stats()
        self.assertAlmostEqual(p.stats['damage_mult'],1.3)
        self.assertAlmostEqual(p.stats['weapon_energy_mult'],1.4)

    def test_over_power_and_cpu_leave_fitting_credits_and_inventory_unchanged(self):
        self.own_standard();p=self.g.player
        p.modules={'engine':'micro_warp','shield':'phase_shield','utility':'capacitor_support'}
        p.extra_utilities=['shield_support',''];p.recalculate_stats()
        before=(capture_loadout(p),p.credits,copy.deepcopy(p.inventory))
        self.assertFalse(self.fit('weapon_rig','rig'))
        self.assertIn('POWER',self.g.notifications[0].text)
        self.assertEqual((capture_loadout(p),p.credits,p.inventory),before)
        p.modules['utility']='long_range_scanner';p.extra_utilities=['',''];p.weapons=['void_lance']*3;p.recalculate_stats()
        before=capture_loadout(p)
        self.assertFalse(self.fit('repair_nanobots','utility',1))
        self.assertIn('CPU',self.g.notifications[0].text)
        self.assertEqual(capture_loadout(p),before)

    def test_weapon_hardpoints_all_use_resources_and_weapon_swap_is_gated(self):
        self.own_standard()
        self.assertTrue(self.fit('weapon_rig','rig'))
        self.assertTrue(self.fit('phase_shield','shield'))
        self.assertTrue(self.fit('micro_warp','engine'))
        # Current draw 108. A heavier unselected hardpoint would exceed 110.
        self.g.player.selected_weapon=0
        before=capture_loadout(self.g.player)
        self.assertFalse(self.fit('void_lance','weapon',1))
        self.assertEqual(capture_loadout(self.g.player),before)
        used,_=fitting_budget(self.g.player,main.MODULES,main.WEAPONS)['power']
        self.assertEqual(used,108)

    def test_weapon_rig_changes_actual_shot_damage_energy_and_readiness(self):
        self.assertTrue(self.fit('weapon_rig','rig'))
        p=self.g.player;p.energy=2.7
        self.assertFalse(p.can_fire());self.assertIsNone(p.fire())
        p.energy=2.8
        self.assertTrue(p.can_fire())
        shot=p.fire()
        self.assertAlmostEqual(shot.damage,10.8)
        self.assertAlmostEqual(p.energy,0)
        self.assertAlmostEqual(p.weapon_cooldowns['pulse_laser'],.18)

    def test_support_units_and_capacitor_rig_apply_drawbacks(self):
        self.assertTrue(self.fit('capacitor_support','utility',1))
        self.assertEqual(self.g.player.stats['energy_max'],130)
        self.assertEqual(self.g.player.stats['energy_regen'],32)
        self.assertEqual(self.g.player.stats['shield_regen'],9)
        self.assertTrue(self.fit('shield_support','utility',1))
        self.assertEqual(self.g.player.stats['shield_regen'],19)
        self.assertEqual(self.g.player.stats['energy_regen'],21)
        self.assertTrue(self.fit('capacitor_rig','rig'))
        self.assertEqual(self.g.player.stats['energy_max'],180)
        self.assertEqual(self.g.player.stats['speed'],230)

    def test_reactor_and_processor_change_capacity_with_costs(self):
        self.assertTrue(self.fit('reactor_rig','rig'))
        self.assertEqual(fitting_budget(self.g.player,main.MODULES,main.WEAPONS)['power'][1],145)
        self.assertEqual(self.g.player.stats['energy_regen'],22)
        self.assertTrue(self.fit('processor_rig','rig'))
        self.assertEqual(fitting_budget(self.g.player,main.MODULES,main.WEAPONS)['cpu'][1],150)
        self.assertEqual(self.g.player.stats['speed'],237.5)
        self.assertEqual(self.g.player.stats['energy_regen'],26)

    def test_cargo_capacity_cannot_discard_materials_and_spending_frees_space(self):
        self.assertEqual(self.g.player.cargo_used,12)
        self.assertTrue(self.fit('cargo_rig','rig'))
        self.g.player.inventory['ore']=200;self.g.player.recalculate_stats()
        self.assertEqual(self.g.player.cargo_used,212)
        inventory=copy.deepcopy(self.g.player.inventory)
        self.assertFalse(self.fit('','rig'))
        self.assertEqual(self.g.player.inventory,inventory)
        self.g.pay_cost({'ore':190})
        self.assertEqual(self.g.player.cargo_used,22)
        self.assertTrue(self.fit('','rig'))
        self.assertIn('cargo_rig',self.g.player.owned_modules)
        self.assertEqual(self.g.player.stats['cargo_max'],180)
        self.assertEqual(self.g.player.stats['speed'],250)

    def test_horizon_slots_and_hull_downgrade_guard(self):
        self.own_standard()
        self.g.try_buy_ship(list(main.SHIP_HULLS).index('horizon'))
        self.assertEqual(self.g.player.ship_id,'horizon')
        self.assertTrue(self.fit('long_range_scanner','utility',0))
        self.assertTrue(self.fit('salvage_drone','utility',1))
        self.assertTrue(self.fit('repair_nanobots','utility',2))
        self.assertTrue(self.fit('cargo_rig','rig',0))
        self.assertTrue(self.fit('armor_rig','rig',1))
        credits=self.g.player.credits
        self.g.try_buy_ship(list(main.SHIP_HULLS).index('viper'))
        self.assertEqual(self.g.player.ship_id,'horizon')
        self.assertEqual(self.g.player.credits,credits)
        self.assertNotIn('viper',self.g.player.owned_ships)
        self.assertTrue(self.fit('','utility',2));self.assertTrue(self.fit('','rig',1))
        self.g.try_buy_ship(list(main.SHIP_HULLS).index('viper'))
        self.assertEqual(self.g.player.ship_id,'viper')

    def test_fitting_requires_docking_and_sufficient_credits(self):
        before=capture_loadout(self.g.player)
        self.g.docked=False
        self.assertFalse(self.fit('armor_rig','rig'))
        self.dock();self.g.player.credits=449
        self.assertFalse(self.fit('armor_rig','rig'))
        self.assertEqual(capture_loadout(self.g.player),before)
        self.assertEqual(self.g.player.credits,449)
        self.assertFalse(self.fit('survey_array','utility'))

    def test_presets_roundtrip_cancel_overwrite_and_preserve_health(self):
        self.assertTrue(self.fit('armor_rig','rig'))
        self.g.player.hull=40
        self.g.open_loadouts();self.assertTrue(self.g.store_loadout(0))
        saved=copy.deepcopy(self.g.loadout_presets)
        self.assertTrue(self.fit('cargo_rig','rig'))
        self.assertTrue(self.g.store_loadout(0));self.assertEqual(self.g.state,'confirm')
        self.g.cancel_confirmation()
        self.assertEqual(self.g.loadout_presets,saved)
        credits=self.g.player.credits
        self.assertTrue(self.g.apply_loadout(0))
        self.assertEqual(self.g.player.rigs[0],'armor_rig')
        self.assertEqual(self.g.player.hull,40)
        self.assertEqual(self.g.player.credits,credits)
        self.g.save_game('slot_1');self.g.loadout_presets={}
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertEqual(self.g.loadout_presets,saved)
        self.g.new_game();self.assertEqual(self.g.loadout_presets,{})

    def test_preset_too_small_for_cargo_is_rejected(self):
        self.g.store_loadout(0)
        self.assertTrue(self.fit('cargo_rig','rig'))
        self.g.player.inventory['ore']=200;self.g.player.recalculate_stats()
        self.assertFalse(self.g.apply_loadout(0))
        self.assertEqual(self.g.player.rigs[0],'cargo_rig')
        self.assertEqual(self.g.player.inventory['ore'],200)

    def test_schema5_migration_preserves_advanced_loadout_and_empty_new_slots(self):
        self.own_standard();p=self.g.player
        p.modules={'engine':'micro_warp','shield':'phase_shield','utility':'repair_nanobots'}
        p.weapons=['void_lance']*3;p.recalculate_stats()
        data=self.g.snapshot();data['version']=5;data['game_version']='3.4';data.pop('loadout_presets')
        for field in ('extra_utilities','rigs'):data['player'].pop(field)
        # Remove new-only ownership to match an actual old save.
        data['player']['owned_modules']=[key for key in data['player']['owned_modules'] if key in MODULE_COSTS]
        path=self.g.save_path();path.write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.modules,p.modules)
        self.assertEqual(self.g.player.weapons,p.weapons)
        self.assertEqual(self.g.player.extra_utilities,['',''])
        self.assertEqual(self.g.player.rigs,['',''])
        self.assertEqual(self.g.loadout_presets,{})
        self.assertFalse(fitting_errors(self.g.player,main.MODULES,main.WEAPONS))
        self.g.save_game();self.assertEqual(read_json(path)['version'],main.SAVE_VERSION)

    def test_every_legacy_combination_fits_new_base_budgets(self):
        # Independent maximum per old category proves even three heavy weapons
        # plus the most demanding legacy core modules fit each hull.
        for component,offset in (('power',0),('cpu',1)):
            worst=3*max(cost[offset] for cost in WEAPON_COSTS.values())
            worst+=sum(max(MODULE_COSTS[key][offset] for key in main.MODULES[cat] if key in MODULE_COSTS) for cat in ('engine','shield','utility'))
            for hull in HULL_FITTING.values():self.assertLessEqual(worst,hull[component])

    def test_bad_slots_budgets_ownership_and_presets_fail_before_mutation(self):
        self.own_standard();self.g.store_loadout(0);base=self.g.snapshot()
        cases=[]
        bad=copy.deepcopy(base);bad['player']['rigs']=['armor_rig'];cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['extra_utilities']=[99,''];cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['extra_utilities']=['','repair_nanobots'];cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['modules']['utility']='salvage_drone';bad['player']['extra_utilities'][0]='salvage_drone';cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['owned_modules'].remove('ion_thruster');cases.append(bad)
        bad=copy.deepcopy(base);bad['loadout_presets']['rustwing'][0]['weapons']=['missing']*3;cases.append(bad)
        bad=copy.deepcopy(base);bad['loadout_presets']['viper']=bad['loadout_presets']['rustwing'];cases.append(bad)
        bad=copy.deepcopy(base);bad.pop('loadout_presets');cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['modules']={'engine':'micro_warp','shield':'phase_shield','utility':'capacitor_support'};bad['player']['extra_utilities']=['shield_support',''];bad['player']['rigs']=['weapon_rig',''];cases.append(bad)
        player=self.g.player;presets=self.g.loadout_presets
        for bad in cases:
            self.g.save_path().write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()):self.assertFalse(self.g.load_game())
            self.assertIs(self.g.player,player);self.assertIs(self.g.loadout_presets,presets)

    def test_apply_and_presets_create_autosaves(self):
        self.g.settings['autosave']=True
        self.assertTrue(self.fit('armor_rig','rig'))
        self.assertEqual(len(list(self.path.glob('autosave_*.json'))),1)
        self.g.store_loadout(0)
        self.assertEqual(len(list(self.path.glob('autosave_*.json'))),2)
        self.assertTrue(self.fit('','rig'))
        self.assertTrue(self.g.apply_loadout(0))
        self.assertEqual(len(list(self.path.glob('autosave_*.json'))),3)
        latest=max(self.path.glob('autosave_*.json'),key=lambda p:p.stat().st_mtime)
        self.assertTrue(self.g.load_game(latest))
        self.assertEqual(self.g.player.rigs[0],'armor_rig')

    def test_maximum_text_all_fitting_slots_and_presets_render(self):
        self.own_standard();self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        for category in ('engine','shield','utility','rig'):
            self.g.choose_fitting_slot(category,0)
            for index in range(len(self.g.fitting_choices())):
                self.g.fitting_page=index//4;self.g.select_fitting_choice(index);self.g.draw()
        self.g.open_menu('weapon_select')
        for index in range(len(self.g.fitting_choices())):
            self.g.select_fitting_choice(index);self.g.draw()
        self.g.open_loadouts();self.g.draw()
        self.g.store_loadout(0);self.g.draw()
        self.g.back();self.assertEqual(self.g.state,'weapon_select')


if __name__=='__main__':unittest.main()

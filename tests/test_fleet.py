"""Specialist economics, real mechanics, hull changes, UI, and campaign saves."""
import contextlib
import copy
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
from fleet_data import BUILDS, HULL_ROLES
from fitting import HULL_FITTING, capture_loadout, fitting_errors
from discovery_content import KINDS, RECORDS, PROJECTS
from persistence import object_data, read_json


class FleetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960,540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []
        self.g.systems[0].hazard = 'Clear'
        self.dock()
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def dock(self):
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy()
        self.g.player.vel = main.Vec2(); self.g.open_menu('shipyard')

    def build_index(self, hull):
        return next(i for i,b in enumerate(BUILDS) if b['hull']==hull)

    def build(self, hull):
        return self.g.apply_fleet('builds', self.build_index(hull))

    def fund(self):
        self.g.player.credits = 30000
        self.g.player.unlocked_research.update(main.RESEARCH_NODES)

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0))
        self.g.handle_events()

    def click(self, label):
        self.g.draw(); button=next(b for b in self.g.ui_buttons if b['label']==label)
        self.assertTrue(button['enabled'])
        rect=self.g.viewport();x,y=button['rect'].center
        pos=(round(rect.x+x/1280*rect.w),round(rect.y+y/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.g.handle_events()

    def approach_resource(self, kind):
        poi=next(p for p in self.g.pois if p.resource_kind==kind and ':resource:' in p.resource_id)
        poi.discovered=True;self.g.state='flight';self.g.docked=False
        self.g.player.pos=poi.pos+main.Vec2(100,0);self.g.player.vel=main.Vec2()
        self.g.player.time_since_hit=99;self.g.target=('poi',poi)
        self.assertTrue(self.g.toggle_extraction())
        return poi

    def test_all_hulls_have_roles_budgets_renderable_art_and_valid_standard_fits(self):
        self.assertEqual(len(main.SHIP_HULLS),13)
        self.assertEqual(set(main.SHIP_HULLS),set(HULL_ROLES))
        self.assertEqual(set(main.SHIP_HULLS),set(HULL_FITTING))
        self.fund()
        for sid in main.SHIP_HULLS:
            self.assertTrue(self.g.assets.ships[sid].get_bounding_rect().width)
            p,errors,_=self.g.preview_fleet('shipyard',list(main.SHIP_HULLS).index(sid))
            self.assertFalse(errors,(sid,errors))
            self.assertFalse(fitting_errors(p,main.MODULES,main.WEAPONS))
            if sid != self.g.player.ship_id:
                self.assertTrue(self.g.try_buy_ship(list(main.SHIP_HULLS).index(sid)))
            self.assertEqual(self.g.validate_save(self.g.snapshot())['player'].ship_id,sid)

    def test_starter_build_is_affordable_mouse_preview_and_apply_is_atomic(self):
        before=object_data(self.g.player)
        self.g.open_builds();self.g.draw()
        self.assertEqual(object_data(self.g.player),before)
        self.click('Assemble build / 120 cr')
        self.assertEqual(self.g.player.credits,40)
        self.assertEqual(self.g.player.extra_utilities,['mining_laser',''])
        self.assertTrue(self.g.suppress_fire)
        self.assertFalse(self.build('rustwing'))
        self.assertEqual(self.g.player.credits,40)

    def test_each_recipe_fits_once_unlocks_are_available(self):
        self.fund()
        # Inspect discovery recipes here; a separate test earns and saves them.
        self.g.player.owned_modules.update(PROJECTS)
        self.assertEqual({b['hull'] for b in BUILDS},set(main.SHIP_HULLS))
        for i,build in enumerate(BUILDS):
            candidate,errors,invoice=self.g.preview_fleet('builds',i)
            self.assertFalse(errors,(build['name'],errors))
            self.assertFalse(fitting_errors(candidate,main.MODULES,main.WEAPONS))
            self.assertEqual(len({name for name,_,_ in invoice}),len(invoice))
        _,_,invoice=self.g.preview_fleet('builds',self.build_index('prospector'))
        self.assertEqual(sum(cost for _,cost,_ in invoice),3540)

    def test_purchase_only_missing_gear_and_reuse_owned_hulls_for_free(self):
        self.fund();self.assertTrue(self.build('prospector'))
        self.assertEqual(self.g.player.credits,26460)
        first=set(self.g.player.owned_modules)
        self.assertTrue(self.build('rustwing'))
        self.assertEqual(self.g.player.credits,26340)
        self.assertTrue(self.build('prospector'))
        self.assertEqual(self.g.player.credits,26340)
        self.assertTrue(first<=self.g.player.owned_modules)
        self.assertEqual(self.g.player.owned_ships,{'rustwing','prospector'})

    def test_hulls_and_builds_never_heal_or_reset_cooldowns_or_custom_presets(self):
        self.fund();p=self.g.player
        p.hull=40;p.shield=20;p.energy=25;p.scan_cooldown=2;p.weapon_cooldowns['missile_rack']=.7
        self.g.store_loadout(0);stored=copy.deepcopy(self.g.loadout_presets)
        self.assertTrue(self.build('bastion'))
        p=self.g.player
        self.assertEqual((p.hull,p.shield,p.energy,p.scan_cooldown),(40,20,25,2))
        self.assertEqual(p.weapon_cooldowns['missile_rack'],.7)
        self.assertEqual(self.g.loadout_presets,stored)
        self.assertTrue(self.g.try_buy_ship(3)) # Bulwark can accept both siege rigs.
        self.assertEqual(self.g.player.hull,40)
        self.assertFalse(self.g.try_buy_ship(3))
        self.assertEqual(self.g.player.hull,40)

    def test_locked_research_discoveries_and_stale_affordability_preserve_everything(self):
        self.g.player.credits=20000
        for sid in ('viper','horizon','bastion'):
            before=object_data(self.g.player)
            self.assertFalse(self.build(sid))
            self.assertEqual(object_data(self.g.player),before)
        self.fund()
        _,errors,_=self.g.preview_fleet('builds',self.build_index('prospector'));self.assertFalse(errors)
        self.g.player.credits=0
        before=object_data(self.g.player)
        self.assertFalse(self.build('prospector'))
        self.assertEqual(object_data(self.g.player),before)

    def test_station_access_invalid_indices_and_cargo_reject_transactionally(self):
        self.fund()
        for docked,offset in ((False,0),(True,500)):
            self.g.docked=docked;self.g.player.pos=self.g.station_pos+main.Vec2(offset,0)
            before=object_data(self.g.player);self.assertFalse(self.build('prospector'))
            self.assertEqual(object_data(self.g.player),before)
        self.dock()
        for kind,index in (('builds',-1),('builds',100),('shipyard',True),('bad',0)):
            self.assertFalse(self.g.apply_fleet(kind,index))
        self.g.player.inventory['ore']=2000;self.g.player.recalculate_stats()
        before=object_data(self.g.player)
        self.assertFalse(self.build('prospector'))
        self.assertEqual(object_data(self.g.player),before)

    def test_full_build_can_replace_incompatible_slots_without_losing_owned_gear(self):
        self.fund();self.assertTrue(self.build('prospector'))
        old=set(self.g.player.owned_modules)
        self.assertFalse(self.g.try_buy_ship(1)) # Viper lacks utility 3 and rig 2.
        self.assertTrue(self.build('viper'))
        self.assertEqual(self.g.player.extra_utilities[1],'')
        self.assertEqual(self.g.player.rigs[1],'')
        self.assertTrue(old<=self.g.player.owned_modules)

    def test_real_mining_cycles_speed_up_without_creating_extra_stock(self):
        self.fund();self.assertTrue(self.build('prospector'))
        self.g.player.recalculate_stats(reset=True)
        poi=self.approach_resource('mining');stock=poi.resource_stock['ore']
        _,tool=self.g.resource_tool('mining')
        self.assertAlmostEqual(tool['seconds'],1.6);self.assertEqual(tool['energy'],15)
        for _ in range(96):self.g.update(1/60)
        self.assertEqual(self.g.player.inventory['ore'],6)
        self.assertEqual(poi.resource_stock['ore'],stock-6)
        self.assertEqual(main.MODULES['utility']['strip_miner']['mining']['seconds'],3)
        self.assertEqual(self.g.player.stats['mining_rate_mult'],1.875)

    def test_salvage_bonus_and_energy_cost_match_continuous_work(self):
        self.fund();self.assertTrue(self.build('magpie'))
        self.g.player.recalculate_stats(reset=True)
        poi=self.approach_resource('salvage');stock=sum(poi.resource_stock.values())
        energy=self.g.player.energy
        _,tool=self.g.resource_tool('salvage')
        self.assertAlmostEqual(tool['seconds'],1.6);self.assertAlmostEqual(tool['energy'],7.2)
        self.g.update_industry(1.6)
        self.assertEqual(sum(poi.resource_stock.values()),stock-4)
        self.assertAlmostEqual(self.g.player.energy,energy-7.2)
        self.assertEqual(self.g.player.stats['mining_rate_mult'],1)

    def test_specialist_extraction_still_respects_full_cargo_and_energy_boundaries(self):
        self.fund();self.assertTrue(self.build('prospector'))
        self.g.player.inventory['ore']=int(self.g.player.stats['cargo_max'])-self.g.player.inventory['scrap']-1
        self.g.player.recalculate_stats()
        poi=self.approach_resource('mining');before=poi.resource_stock['ore']
        self.g.update_industry(1.6)
        self.assertEqual(poi.resource_stock['ore'],before-1)
        self.assertIsNone(self.g.extraction_target)
        self.g.player.inventory['ore']=0;self.g.player.recalculate_stats();self.g.player.energy=7.5
        self.assertTrue(self.g.toggle_extraction(poi));self.g.update_industry(10)
        self.assertAlmostEqual(poi.resource_progress,.5)
        self.assertEqual(poi.resource_stock['ore'],before-1)
        self.assertEqual(self.g.player.energy,0)

    def test_scan_role_and_telemetry_change_real_pulse_and_strongest_array_wins(self):
        self.fund();self.assertTrue(self.build('kestrel'))
        self.assertAlmostEqual(self.g.player.stats['scan_range'],1209.6)
        self.g.player.scan_cooldown=0;self.g.scan()
        self.assertAlmostEqual(self.g.player.scan_cooldown,2.25)
        self.assertAlmostEqual(self.g.scan_ring,1209.6)
        self.assertEqual(self.g.player.weapon_damage('pulse_laser'),9*.85*1.35) # research + hull

    def test_weapon_roles_rigs_and_target_prediction_use_actual_projectiles(self):
        self.fund();self.assertTrue(self.build('shrike'))
        p=self.g.player;p.vel=main.Vec2();p.angle=0;p.energy=100
        shot=p.fire()
        self.assertAlmostEqual(shot.damage,35*1.1*1.25*1.15*1.25)
        self.assertAlmostEqual(shot.vel.length(),470*1.2*1.2)
        self.assertAlmostEqual(p.energy,93.75)
        self.assertAlmostEqual(shot.life*shot.vel.length(),900)
        enemy=main.Enemy('raider_scout',p.pos+main.Vec2(500,0));enemy.vel=main.Vec2(0,40)
        self.g.enemies=[enemy];self.g.target=('enemy',enemy)
        aim,time=self.g.target_solution()
        self.assertLess(aim.distance_to(enemy.pos+enemy.vel*time),1e-6)
        self.assertAlmostEqual(aim.distance_to(p.pos),44+p.projectile_speed('missile_rack')*time)
        self.assertTrue(self.build('bastion'))
        p=self.g.player;p.energy=100;shot=p.fire()
        self.assertAlmostEqual(shot.damage,main.WEAPONS['railgun']['damage']*1.1*1.25*1.15)
        self.assertAlmostEqual(p.weapon_damage('missile_rack'),35*1.1*1.25)

    def test_new_hulls_presets_stock_and_commands_save_load_and_recover_backup(self):
        self.fund();self.assertTrue(self.build('prospector'));self.g.store_loadout(1)
        expected=capture_loadout(self.g.player)
        self.assertTrue(self.g.save_game('slot_1'))
        self.assertEqual(read_json(self.g.save_path('slot_1'))['version'],main.SAVE_VERSION)
        self.assertTrue(self.g.save_game('slot_1'))
        self.g.save_path('slot_1').write_text('{broken')
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertEqual(capture_loadout(self.g.player),expected)
        self.assertEqual(self.g.loadout_presets['prospector'][1],expected)
        self.g.docked=False;self.g.open_menu('flight');self.g.select_contact(self.g.home_contact())
        self.assertTrue(self.g.start_maneuver('orbit'))
        for _ in range(120):self.g.update(1/60)
        self.assertTrue(self.g.save_game())
        velocity=self.g.player.vel.copy()
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.ship_id,'prospector');self.assertEqual(self.g.player.vel,velocity)
        self.assertEqual(self.g.maneuver['mode'],'orbit')
        self.g.new_game();self.assertEqual(self.g.player.owned_ships,{'rustwing'})
        self.assertEqual(self.g.loadout_presets,{})

    def test_format_ten_migration_retains_existing_loadouts_stock_and_flight_command(self):
        self.g.store_loadout(0)
        sid=self.g.systems[0].system_id;self.g.hangars[sid]['ore']=20
        self.g.docked=False;self.g.open_menu('flight');self.g.select_contact(self.g.home_contact())
        self.g.start_maneuver('keep_range');base=self.g.snapshot()
        base['version']=10;base['game_version']='3.9'
        self.g.save_path().write_text(json.dumps(base))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.loadout_presets,base['loadout_presets'])
        self.assertEqual(self.g.hangars[sid]['ore'],20)
        self.assertEqual(self.g.maneuver['mode'],'keep_range')
        self.assertEqual(self.g.player.owned_ships,{'rustwing'})

    def test_invalid_hull_ownership_and_rig_records_fail_without_mutation(self):
        self.fund();self.assertTrue(self.build('shrike'));base=self.g.snapshot()
        cases=[]
        for ship in ('missing_hull','bastion'):
            bad=copy.deepcopy(base);bad['player']['ship_id']=ship;cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['rigs']=['missing_rig',''];cases.append(bad)
        expected=object_data(self.g.player);rng=random.getstate()
        for bad in cases:
            self.g.save_path().write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()):self.assertFalse(self.g.load_game())
            self.assertEqual(object_data(self.g.player),expected)
            self.assertEqual(random.getstate(),rng)

    def test_keyboard_pagination_reaches_all_hulls_and_builds_and_escape_returns(self):
        self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        for state in ('shipyard','builds'):
            self.g.open_menu(state)
            for page in range(3):
                self.assertEqual(self.g.catalog_page,page)
                for row in range(min(4,13-page*4)):
                    self.key(main.pygame.K_1+row)
                    self.assertEqual(self.g.fleet_index(),page*4+row)
                    self.g.draw()
                self.key(main.pygame.K_n)
        self.g.open_menu('shipyard');self.g.select_fleet_entry(6);self.g.open_builds()
        self.assertEqual(self.g.fleet_index(),6);self.assertEqual(self.g.catalog_page,1)
        self.key(main.pygame.K_ESCAPE);self.assertEqual(self.g.state,'shipyard')
        self.g.open_menu('loadouts');self.g.open_builds();self.g.back()
        self.assertEqual(self.g.state,'loadouts')

    def test_completed_build_autosaves_once_but_failed_preview_does_not(self):
        with patch.object(self.g,'autosave') as save:
            self.g.preview_fleet('builds',0);save.assert_not_called()
            self.assertFalse(self.build('horizon'));save.assert_not_called()
            self.assertTrue(self.build('rustwing'))
            save.assert_called_once_with('specialist build assembled')

    def test_deep_survey_recipe_requires_and_uses_real_discovery_fabrication(self):
        self.g.player.credits=10000
        for index in range(4):
            if index:
                self.g.systems[index].discovered=True;self.g.jump_to_system(index)
            for kind in KINDS:
                poi=next(p for p in self.g.pois if p.discovery_id and RECORDS[p.discovery_key]['kind']==kind)
                self.g.docked=False;self.g.state='flight';self.g.player.pos=poi.pos.copy()
                self.g.player.scan_cooldown=0;self.g.scan();self.g.activate_poi(poi)
                self.assertTrue(self.g.recover_discovery())
        self.dock();self.g.open_menu('journal')
        for key in ('survey_array','lattice_shield','echo_drive'):
            self.assertTrue(self.g.fabricate(key))
        self.assertTrue(self.build('horizon'))
        self.assertAlmostEqual(self.g.player.stats['scan_range'],1228.8)
        self.assertAlmostEqual(self.g.player.stats['scan_cooldown_mult'],.6375)
        self.assertTrue(self.g.save_game());self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.modules['engine'],'echo_drive')


if __name__ == '__main__': unittest.main()

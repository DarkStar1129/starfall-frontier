"""Resource extraction, cargo transactions, combat wrecks, and schema migration."""
import contextlib
import copy
import io
import json
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from industry import RESOURCE_FIELDS, add_resource_sites, resource_summary
from persistence import object_data, read_json
from preferences import load_settings, rebind, save_settings


class IndustryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []
        main.pygame.event.clear()
        self.addCleanup(main.pygame.quit)

    def node(self, kind='mining'):
        return next(p for p in self.g.pois if p.resource_kind == kind and not p.resolved)

    def dock(self):
        self.g.stop_extraction()
        self.g.player.pos = self.g.station_pos.copy()
        self.g.player.vel = main.Vec2()
        self.g.docked = True
        self.g.open_menu('station')

    def equip(self, key='mining_laser', index=1):
        self.dock()
        self.assertTrue(self.g.apply_fitting(key, 'utility', index))

    def approach(self, poi=None):
        poi = poi or self.node()
        self.g.state = 'flight'; self.g.docked = False; self.g.show_map = False
        self.g.player.pos = poi.pos + main.Vec2(100, 0)
        self.g.player.vel = main.Vec2()
        self.g.player.time_since_hit = 99
        self.g.target = ('poi', poi)
        return poi

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0))
        self.g.handle_events()

    def click(self, label):
        self.g.draw()
        button = next(b for b in self.g.ui_buttons if b['label'] == label)
        self.assertTrue(button['enabled'])
        rect = self.g.viewport(); x, y = button['rect'].center
        pos = (round(rect.x + x / 1280 * rect.w), round(rect.y + y / 720 * rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.g.handle_events()

    def test_stable_three_deposits_per_system_without_rng_or_existing_poi_changes(self):
        for system in self.g.systems:
            before = random.getstate(); pois = []
            add_resource_sites(system, pois, main.POI)
            self.assertEqual(random.getstate(), before)
            self.assertEqual(len(pois), 3)
            records = [object_data(p) for p in pois]
            add_resource_sites(system, pois, main.POI)
            self.assertEqual([object_data(p) for p in pois], records)
            other = []; add_resource_sites(system, other, main.POI)
            self.assertEqual(records, [object_data(p) for p in other])

    def test_basic_miner_is_affordable_and_real_update_completes_cycle(self):
        self.equip(); self.assertEqual(self.g.player.credits, 40)
        poi = self.approach(); initial = poi.resource_stock['ore']
        self.key(main.pygame.K_f)
        for _ in range(240): self.g.update(1 / 60)
        self.assertEqual(self.g.player.inventory['ore'], 4)
        self.assertEqual(poi.resource_stock['ore'], initial - 4)
        self.assertEqual(self.g.player.cargo_used, 16)
        self.assertLess(self.g.player.energy, self.g.player.stats['energy_max'])

    def test_partial_progress_and_continuous_energy_match_cycle(self):
        self.equip(); poi = self.approach()
        self.assertTrue(self.g.toggle_extraction())
        before = self.g.player.energy
        self.g.update_industry(1)
        self.assertAlmostEqual(poi.resource_progress, .25)
        self.assertEqual(self.g.player.inventory['ore'], 0)
        self.assertAlmostEqual(self.g.player.energy, before - 1.5)
        self.g.update_industry(3)
        self.assertEqual(self.g.player.inventory['ore'], 4)
        self.assertAlmostEqual(self.g.player.energy, before - 6)

    def test_frame_partition_does_not_change_yield_or_energy(self):
        self.equip(); poi = self.approach()
        self.g.toggle_extraction(); self.g.update_industry(9)
        expected = (copy.deepcopy(poi.resource_stock), poi.resource_progress, self.g.player.energy)
        poi.resource_stock = dict(poi.resource_initial); poi.resource_progress = 0
        self.g.player.inventory['ore'] = 0; self.g.player.recalculate_stats()
        self.g.player.energy = self.g.player.stats['energy_max']
        for _ in range(90): self.g.update_industry(.1)
        self.assertEqual(poi.resource_stock, expected[0])
        self.assertAlmostEqual(poi.resource_progress, expected[1])
        self.assertAlmostEqual(self.g.player.energy, expected[2])

    def test_old_full_starter_save_can_finish_large_deposit_without_station_trip(self):
        self.g.player.inventory['ore'] = 33
        self.g.player.recalculate_stats()
        self.assertTrue(self.g.save_game())
        data = read_json(self.g.save_path())
        data['game_version'] = '3.19'
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.cargo_used, 45)
        self.assertEqual(self.g.player.stats['cargo_max'], 180)
        self.equip(); poi = self.approach()
        poi.resource_stock = {'ore': 100}
        poi.resource_initial = {'ore': 100}
        self.g.systems[self.g.current_system].hazard = 'Clear'
        self.assertTrue(self.g.toggle_extraction())
        for _ in range(2400):
            self.g.update(.05)
            if poi.resolved:
                break
        self.assertTrue(poi.resolved)
        self.assertEqual(self.g.player.inventory['ore'], 133)
        self.assertEqual(self.g.player.cargo_used, 145)
        self.assertFalse(self.g.docked)
        self.assertTrue(self.g.save_game())
        self.g.prepare_load(read_json(self.g.save_path()))  # Validate primary, not backup recovery.
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.cargo_used, 145)
        self.assertEqual(self.g.player.stats['cargo_max'], 180)

    def test_partial_yield_at_cargo_limit_and_nothing_is_discarded(self):
        self.equip(); poi = self.approach()
        capacity = int(self.g.player.stats['cargo_max'])
        self.g.player.inventory['ore'] = capacity - 13; self.g.player.recalculate_stats()
        initial = poi.resource_stock['ore']; self.g.toggle_extraction()
        self.g.update_industry(20)
        self.assertEqual(self.g.player.cargo_used, capacity)
        self.assertEqual(self.g.player.inventory['ore'], capacity - 12)
        self.assertEqual(poi.resource_stock['ore'], initial - 1)
        self.assertIsNone(self.g.extraction_target)
        energy = self.g.player.energy
        self.assertFalse(self.g.toggle_extraction())
        self.assertEqual(self.g.player.energy, energy)

    def test_energy_exhaustion_preserves_unfinished_work_without_free_yield(self):
        self.equip(); poi = self.approach()
        self.g.player.energy = 1.5; self.g.toggle_extraction()
        self.g.update_industry(100)
        self.assertAlmostEqual(poi.resource_progress, .25)
        self.assertEqual(self.g.player.inventory['ore'], 0)
        self.assertEqual(self.g.player.energy, 0)
        self.assertIsNone(self.g.extraction_target)

    def test_tool_range_speed_damage_firing_docking_and_death_gates(self):
        poi = self.approach()
        self.assertFalse(self.g.toggle_extraction())
        self.equip(); self.approach(poi)
        for field, value in [('vel', main.Vec2(71, 0)), ('time_since_hit', 0), ('hull', 0)]:
            previous = getattr(self.g.player, field); setattr(self.g.player, field, value)
            self.assertFalse(self.g.toggle_extraction())
            setattr(self.g.player, field, previous)
        self.g.player.pos = poi.pos + main.Vec2(241, 0)
        self.assertFalse(self.g.toggle_extraction())
        self.approach(poi); self.g.docked = True
        self.assertFalse(self.g.toggle_extraction()); self.g.docked = False
        for mode in ('range', 'damage', 'fire'):
            self.approach(poi); self.assertTrue(self.g.toggle_extraction())
            if mode == 'range': self.g.player.pos += main.Vec2(200, 0)
            if mode == 'damage': self.g.player.take_damage(1)
            self.g.update_industry(1, firing=mode == 'fire')
            self.assertIsNone(self.g.extraction_target)
            self.assertEqual(poi.resource_progress, 0)

    def test_pause_map_and_manual_stop_retain_partial_progress(self):
        self.equip(); poi = self.approach(); self.g.toggle_extraction()
        self.g.update_industry(1); energy = self.g.player.energy
        self.g.open_pause(); self.g.update(10)
        self.assertEqual(poi.resource_progress, .25)
        self.assertEqual(self.g.player.energy, energy)
        self.g.back(); self.g.show_map = True; self.g.update(10)
        self.assertEqual(poi.resource_progress, .25)
        self.g.show_map = False; self.key(main.pygame.K_f)
        self.assertIsNone(self.g.extraction_target)
        self.assertEqual(poi.resource_progress, .25)

    def test_saving_partial_work_requires_manual_restart_and_retains_target(self):
        self.equip(); poi = self.approach(); self.g.toggle_extraction()
        self.g.update_industry(5); identity = poi.resource_id
        state = (dict(poi.resource_stock), poi.resource_progress, self.g.player.inventory['ore'], self.g.player.energy)
        self.assertTrue(self.g.save_game())
        self.g.update_industry(8)
        self.assertTrue(self.g.load_game())
        loaded = self.g.selected_contact().obj
        self.assertEqual(loaded.resource_id, identity)
        self.assertEqual((loaded.resource_stock, loaded.resource_progress, self.g.player.inventory['ore'], self.g.player.energy), state)
        self.assertIsNone(self.g.extraction_target)
        self.assertTrue(self.g.toggle_extraction()); self.g.update_industry(3)
        self.assertEqual(self.g.player.inventory['ore'], 8)

    def test_depleted_deposit_stays_depleted_after_travel_and_load(self):
        self.equip(); poi = self.approach()
        poi.resource_stock = {'ore': 2}; identity = poi.resource_id
        self.g.toggle_extraction(); self.g.update_industry(4)
        self.assertTrue(poi.resolved); self.assertEqual(poi.resource_progress, 0)
        self.assertFalse(self.g.toggle_extraction())
        self.g.player.credits = 1000
        self.g.jump_to_system(1); self.g.jump_to_system(0)
        poi = next(p for p in self.g.pois if p.resource_id == identity)
        self.assertTrue(poi.resolved)
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        self.assertTrue(next(p for p in self.g.pois if p.resource_id == identity).resolved)

    def test_salvage_retrieves_components_after_scrap_and_finishes_once(self):
        self.equip('salvage_cutter'); poi = self.approach(self.node('salvage'))
        poi.resource_stock = {'scrap': 2, 'engine_parts': 2}
        poi.resource_initial = dict(poi.resource_stock)
        self.assertTrue(self.g.toggle_extraction()); self.g.update_industry(4)
        self.assertEqual(self.g.player.inventory['scrap'], 14)
        self.assertEqual(self.g.player.inventory['engine_parts'], 1)
        self.g.update_industry(4)
        self.assertEqual(self.g.player.inventory['engine_parts'], 2)
        self.assertTrue(poi.resolved); self.assertFalse(self.g.toggle_extraction())

    def test_best_tool_wins_and_existing_salvage_arrays_are_supported(self):
        self.g.player.credits = 5000
        self.equip('mining_laser', 0); self.equip('strip_miner', 1)
        self.assertEqual(self.g.resource_tool('mining')[0], 'Strip Miner')
        self.approach(); self.g.toggle_extraction(); self.g.update_industry(3)
        self.assertEqual(self.g.player.inventory['ore'], 6)
        self.g.player.owned_modules.add('salvage_drone')
        self.equip('salvage_drone', 0)
        self.assertEqual(self.g.resource_tool('salvage')[1]['units'], 4)
        self.g.player.modules['utility'] = 'prospector_array'; self.g.player.recalculate_stats()
        self.assertEqual(self.g.resource_tool('salvage')[1]['reach'], 350)
        self.assertTrue(self.g.player.has_module_trait('magnet'))

    def test_enemy_death_creates_one_persistent_wreck_and_keeps_normal_loot(self):
        enemy = main.Enemy('cult_interceptor', main.Vec2(4200, 4200))
        enemy.alive = False; enemy.hull = 0; self.g.enemies = [enemy]
        before = len(self.g.pois)
        self.g.update(1 / 60)
        self.assertEqual(len(self.g.pois), before + 1)
        wreck = self.g.pois[-1]
        self.assertEqual(wreck.resource_kind, 'salvage')
        self.assertIn('shield_parts', wreck.resource_stock)
        self.assertTrue(self.g.loot)
        self.g.update(1 / 60)
        self.assertEqual(len(self.g.pois), before + 1)
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        self.assertEqual(sum(p.resource_id == wreck.resource_id for p in self.g.pois), 1)

    def test_old_encounters_generate_workable_resources_only_once(self):
        for kind, expected in [('Asteroid Field', 'mining'), ('Abandoned Wreck', 'salvage'), ('Derelict Station', 'salvage')]:
            site = main.POI(kind, main.Vec2(4000, 4000), 1, 'Raiders')
            self.g.pois.append(site); before = len(self.g.pois)
            self.g.activate_poi(site)
            self.assertEqual(self.g.pois[-1].resource_kind, expected)
            self.assertEqual(len(self.g.pois), before + 1)
            self.g.activate_poi(site)
            self.assertEqual(len(self.g.pois), before + 1)

    def test_hidden_resource_scan_is_guaranteed_and_resources_filter_has_only_nodes(self):
        poi = next(p for p in self.g.pois if p.resource_id and p.hidden)
        poi.discovered = False; self.g.player.pos = poi.pos.copy()
        self.g.scan(); self.assertTrue(poi.discovered)
        self.g.navigation_filter = 'Resources'
        self.assertTrue(all(c.kind == 'poi' and c.obj.resource_id for c in self.g.navigation_rows()))
        self.assertIn('ore', resource_summary(poi))

    def test_f_key_rebind_and_old_custom_f_binding_migrate_without_collision(self):
        old = copy.deepcopy(self.g.settings)
        old['bindings'].pop('Mine / salvage'); old['bindings']['Scan'] = main.pygame.K_f
        save_settings(self.path / 'settings.json', old)
        settings, warning = load_settings(self.path / 'settings.json')
        self.assertEqual(settings['bindings']['Scan'], main.pygame.K_f)
        self.assertNotEqual(settings['bindings']['Mine / salvage'], main.pygame.K_f)
        self.assertFalse(warning)
        self.equip(); self.approach()
        rebind(self.g.settings, 'Mine / salvage', main.pygame.K_SEMICOLON)
        self.key(main.pygame.K_f); self.assertIsNone(self.g.extraction_target)
        self.key(main.pygame.K_SEMICOLON); self.assertIsNotNone(self.g.extraction_target)

    def test_station_sale_buttons_confirmation_cancel_and_cargo_accounting(self):
        self.dock(); self.key(main.pygame.K_6)
        self.assertEqual(self.g.state, 'cargo')
        self.click('Sell 10')
        self.assertEqual(self.g.player.inventory['scrap'], 2)
        self.assertEqual(self.g.player.credits, 210)
        self.assertEqual(self.g.player.cargo_used, 2)
        self.click('Sell all / 10 cr'); self.assertEqual(self.g.state, 'confirm')
        self.g.cancel_confirmation(); self.assertEqual(self.g.player.inventory['scrap'], 2)
        self.click('Sell all / 10 cr'); self.g.confirm_action()
        self.assertEqual(self.g.player.inventory['scrap'], 0)
        self.assertEqual(self.g.player.credits, 220)
        self.assertEqual(self.g.player.cargo_used, 0)

    def test_sales_require_stock_station_and_valid_materials_and_quantity(self):
        before = (copy.deepcopy(self.g.player.inventory), self.g.player.credits)
        for key, amount in [('scrap', 2), ('research_data', 1), ('scrap', -1), ('scrap', True)]:
            self.assertFalse(self.g.sell_cargo(key, amount))
        self.dock()
        for key, amount in [('scrap', 13), ('research_data', 1), ('scrap', -1), ('scrap', True)]:
            self.assertFalse(self.g.sell_cargo(key, amount))
        self.assertEqual((self.g.player.inventory, self.g.player.credits), before)
        self.g.player.pos += main.Vec2(500, 0)
        self.assertFalse(self.g.sell_cargo('scrap', 1))

    def test_starting_balance_can_fund_both_tools_through_mining_and_sales(self):
        self.equip(); poi = self.approach(); self.g.toggle_extraction()
        self.g.update_industry(32)
        self.assertEqual(self.g.player.inventory['ore'], 32)
        self.dock(); self.assertTrue(self.g.sell_cargo('ore', 32))
        self.equip('salvage_cutter', 0)
        self.assertEqual(self.g.player.credits, 196)
        self.assertIsNotNone(self.g.resource_tool('mining'))
        self.assertIsNotNone(self.g.resource_tool('salvage'))
        self.approach(self.node('salvage')); self.g.toggle_extraction(); self.g.update_industry(4)
        self.assertEqual(self.g.player.inventory['scrap'], 15)

    def test_v35_migration_adds_sites_without_changing_encounters_fits_rng(self):
        self.g.enemies = [main.Enemy('raider_scout', main.Vec2(4000, 4000))]
        self.g.enemies[0].hull = 11
        data = self.g.snapshot(); data['version'] = 6; data['game_version'] = '3.5'
        for state in data['system_states'].values():
            state['pois'] = [p for p in state['pois'] if not p['resource_id']]
            for record in state['pois']:
                for field in RESOURCE_FIELDS: record.pop(field)
        path = self.path / 'previous.json'; path.write_text(json.dumps(data))
        self.assertTrue(self.g.load_game(path))
        self.assertEqual(sum(bool(p.resource_id) for p in self.g.pois), 5)
        self.assertEqual(self.g.enemies[0].hull, 11)
        self.assertEqual(self.g.snapshot()['rng_state'], data['rng_state'])
        self.assertEqual(self.g.snapshot()['player'], data['player'])
        self.assertTrue(self.g.save_game()); self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_malformed_resource_records_rejected_without_changing_live_session(self):
        base = self.g.snapshot(); sid = self.g.systems[0].system_id
        index = next(i for i, p in enumerate(base['system_states'][sid]['pois']) if p['resource_id'])
        changes = [('resource_stock', {'ore': -1}), ('resource_stock', {'ore': 999}), ('resource_stock', {'credits': 1}),
                   ('resource_initial', {}), ('resource_progress', 1), ('resource_progress', True),
                   ('resource_kind', 'unknown'), ('resolved', True), ('resource_id', 'wrong:resource:0')]
        cases = []
        for field, value in changes:
            bad = copy.deepcopy(base); bad['system_states'][sid]['pois'][index][field] = value; cases.append(bad)
        bad = copy.deepcopy(base); bad['system_states'][sid]['pois'].append(copy.deepcopy(bad['system_states'][sid]['pois'][index])); cases.append(bad)
        bad = copy.deepcopy(base); del bad['system_states'][sid]['pois'][index]['resource_stock']; cases.append(bad)
        bad = copy.deepcopy(base); bad['system_states'][sid]['pois'].pop(index); cases.append(bad)
        before = copy.deepcopy(self.g.snapshot()); before.pop('saved_at'); rng = random.getstate()
        for bad in cases:
            path = self.path / 'bad.json'; path.write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()): self.assertFalse(self.g.load_game(path))
            after = self.g.snapshot(); after.pop('saved_at')
            self.assertEqual(after, before)
            self.assertEqual(random.getstate(), rng)

    def test_depletion_and_sales_autosave_and_new_game_resets_work(self):
        self.equip(); poi = self.approach(); poi.resource_stock = {'ore': 1}
        self.g.settings['autosave'] = True; self.g.toggle_extraction(); self.g.update_industry(4)
        self.assertTrue(any('resource site depleted' in read_json(p)['reason'] for p in self.path.glob('autosave_*.json')))
        self.dock(); self.g.sell_cargo('ore', 1)
        self.assertTrue(any('cargo sold' in read_json(p)['reason'] for p in self.path.glob('autosave_*.json')))
        self.g.new_game()
        self.assertIsNone(self.g.extraction_target)
        self.assertTrue(all(not p.resolved for p in self.g.pois if p.resource_id))

    def test_largest_text_resource_panels_cargo_help_and_filters_render(self):
        self.equip(); self.approach(); self.g.toggle_extraction(); self.g.update_industry(1)
        self.g.settings['text_scale'] = 1.3; self.g.refresh_fonts(); self.g.draw()
        self.g.show_help = True; self.g.draw()
        self.g.open_menu('navigation'); self.g.navigation_filter = 'Resources'; self.g.draw()
        self.assertTrue(any(b['label'] == 'Resources' for b in self.g.ui_buttons))
        self.dock(); self.g.open_menu('cargo'); self.g.draw()
        self.assertEqual(sum(b['label'].startswith('Sell all') for b in self.g.ui_buttons), 5)

    def test_docking_and_travel_stop_active_work_without_erasing_progress(self):
        self.equip(); poi = self.approach(); self.g.toggle_extraction(); self.g.update_industry(1)
        self.g.player.pos = self.g.station_pos.copy(); self.key(main.pygame.K_e)
        self.assertTrue(self.g.docked); self.assertIsNone(self.g.extraction_target)
        self.assertEqual(poi.resource_progress, .25)
        self.approach(poi); self.g.toggle_extraction(); self.g.player.credits = 1000
        self.g.jump_to_system(1)
        self.assertIsNone(self.g.extraction_target)
        self.g.jump_to_system(0)
        restored = next(p for p in self.g.pois if p.resource_id == poi.resource_id)
        self.assertEqual(restored.resource_progress, .25)

    def test_mission_material_reward_updates_cargo_counter(self):
        self.dock()
        mission = self.g.missions[0]
        mission.active = True; mission.completed = True; mission.progress = mission.required
        mission.reward = {'scrap': 5, 'research_data': 2}
        self.g.accept_or_claim_mission(0)
        self.assertEqual(self.g.player.inventory['scrap'], 17)
        self.assertEqual(self.g.player.cargo_used, 17)

    def test_overloaded_legacy_hold_can_still_collect_zero_cargo_loot(self):
        self.g.player.inventory['ore'] = 100 + int(self.g.player.stats['cargo_max']); self.g.player.recalculate_stats()
        credits = self.g.player.credits
        self.g.loot = [main.Loot('credits', 10, self.g.player.pos.copy()), main.Loot('research_data', 2, self.g.player.pos.copy())]
        self.g.update(1 / 60)
        self.assertFalse(self.g.loot)
        self.assertEqual(self.g.player.credits, credits + 10)
        self.assertEqual(self.g.player.inventory['research_data'], 2)
        self.assertEqual(self.g.player.cargo_used, 112 + self.g.player.stats['cargo_max'])


if __name__ == '__main__':
    unittest.main()

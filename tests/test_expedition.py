"""Silent Forge progression, actual combat completion, gates, and persistent rewards."""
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
from expedition import KIT, add_expedition_sites
from persistence import object_data, read_json
from preferences import rebind, load_settings, save_settings


class ExpeditionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def dock(self):
        self.g.stop_extraction(); self.g.player.pos = self.g.station_pos.copy()
        self.g.player.vel = main.Vec2(); self.g.docked = True; self.g.open_menu('station')

    def approach(self, poi):
        self.g.stop_extraction(); self.g.docked = False; self.g.state = 'flight'
        self.g.player.pos = poi.pos + main.Vec2(100, 0); self.g.player.vel = main.Vec2()
        self.g.player.time_since_hit = 99; self.g.target = ('poi', poi)
        poi.discovered = True

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0)); self.g.handle_events()

    def click(self, label):
        self.g.draw(); button = next(b for b in self.g.ui_buttons if b['label'] == label)
        self.assertTrue(button['enabled']); rect = self.g.viewport(); x, y = button['rect'].center
        point = (round(rect.x + x / 1280 * rect.w), round(rect.y + y / 720 * rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=point)); self.g.handle_events()

    def recover_log(self):
        poi = self.g.discovery_site(self.g.expedition['home'] + ':log')
        self.approach(poi); self.g.scan(); self.g.activate_poi(poi)
        self.assertTrue(self.g.recover_discovery())

    def accept(self):
        self.dock(); self.assertTrue(self.g.advance_expedition())

    def reach_mining(self):
        self.accept(); self.recover_log(); self.dock()
        self.assertTrue(self.g.apply_fitting('mining_laser', 'utility', 1))
        self.approach(self.g.expedition_site('ore')); self.assertTrue(self.g.toggle_extraction())

    def reach_salvage(self):
        self.reach_mining(); self.g.update_industry(20); self.dock()
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 3)
        self.assertTrue(self.g.apply_fitting('salvage_cutter', 'utility', 0))
        self.approach(self.g.expedition_site('wreck')); self.assertTrue(self.g.toggle_extraction())

    def reach_fitting(self):
        self.reach_salvage(); self.g.update_industry(16); self.dock()
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 4)

    def reach_relay(self):
        self.reach_fitting()
        self.assertTrue(self.g.apply_fitting('forge_shield', 'shield', 0))
        self.assertTrue(self.g.apply_fitting('forge_coupler', 'rig', 0))
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 5)
        self.g.jump_to_system(1)
        self.assertEqual(self.g.current_system, 1)
        # Isolate the authored encounter from unrelated procedural enemies.
        self.g.enemies = []; self.g.projectiles = []; self.g.mines = []; self.g.loot = []
        relay = self.g.expedition_site('relay'); self.approach(relay)
        self.g.player.scan_cooldown = 0; self.g.scan()

    def start_boss(self):
        self.reach_relay(); self.g.activate_poi(self.g.expedition_site('relay'))
        self.assertTrue(self.g.advance_expedition())
        self.assertEqual(self.g.expedition['stage'], 6)
        return next(e for e in self.g.enemies if e.kind == 'forge_warden')

    def test_complete_chain_with_actual_extraction_projectiles_and_mid_battle_reload(self):
        boss = self.start_boss(); self.g.settings['aim_assist'] = True
        self.g.player.pos = boss.pos + main.Vec2(0, 330)
        saved_phase = False; shots = 0
        for frame in range(60 * 40):
            if self.g.expedition['stage'] == 7: break
            self.g.apply_aim_assist()
            shot = self.g.player.fire() if self.g.player.can_fire() else None
            if shot: self.g.projectiles.append(shot); shots += 1
            self.g.update(1 / 60)
            self.assertGreater(self.g.player.hull, 0, 'Scripted stationary firing should survive this introductory encounter.')
            boss = next((e for e in self.g.enemies if e.kind == 'forge_warden'), boss)
            if boss.hull <= boss.hull_max / 2 and boss.special_cd == 0 and not saved_phase and self.g.expedition['stage'] == 6:
                expected = (boss.hull, boss.shield, boss.charge_time)
                self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
                boss = next(e for e in self.g.enemies if e.kind == 'forge_warden')
                self.assertEqual((boss.hull, boss.shield, boss.charge_time), expected)
                self.assertEqual(sum(e.kind == 'mining_drone' for e in self.g.enemies), 2)
                saved_phase = True
        self.assertTrue(saved_phase); self.assertGreater(shots, 20)
        self.assertEqual(self.g.expedition['stage'], 7)
        self.assertTrue(self.g.expedition_site('relay').resolved)
        self.g.jump_to_system(0); self.dock(); before = self.g.player.credits
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 8)
        self.assertEqual(self.g.player.credits, before + 900)
        self.assertIn('railgun', self.g.player.owned_weapons)
        self.assertTrue(KIT <= self.g.player.owned_modules)
        self.assertEqual(self.g.reputation['standings'], {'union':15, 'helix':19, 'belt':15})
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        credits = self.g.player.credits; self.assertFalse(self.g.advance_expedition())
        self.assertEqual(self.g.player.credits, credits)
        self.assertEqual(self.g.reputation['standings'], {'union':15, 'helix':19, 'belt':15})
        # Migrating a completed v3.10.1 campaign earns exactly the same standings.
        old = self.g.snapshot(); old['version'] = 11; old.pop('reputation')
        self.assertEqual(self.g.prepare_load(old)['reputation']['standings'], self.g.reputation['standings'])

    def test_contract_offer_mouse_accept_tools_are_owned_not_automatically_fitted(self):
        self.dock(); self.key(main.pygame.K_3)
        self.click('Story contract: Operation Silent Forge'); self.click('Accept contract')
        self.assertEqual(self.g.expedition['stage'], 1)
        self.assertEqual(self.g.player.credits, 260)
        self.assertTrue({'mining_laser', 'salvage_cutter'} <= self.g.player.owned_modules)
        self.assertEqual(self.g.player.extra_utilities, ['', ''])
        self.assertEqual(self.g.player.modules['utility'], 'basic_scanner')
        self.assertFalse(self.g.advance_expedition()); self.assertEqual(self.g.player.credits, 260)

    def test_existing_archived_log_satisfies_first_step_without_second_discovery_reward(self):
        self.recover_log(); before = (self.g.player.credits, copy.deepcopy(self.g.exploration))
        self.accept()
        self.assertEqual(self.g.expedition['stage'], 2)
        self.assertEqual(self.g.player.credits, before[0] + 100)
        self.assertEqual(self.g.exploration, before[1])

    def test_no_remote_accept_no_early_mission_extraction_no_unearned_upgrades(self):
        self.assertFalse(self.g.advance_expedition())
        self.assertFalse(self.g.apply_fitting('forge_shield', 'shield', 0))
        self.dock(); self.g.apply_fitting('mining_laser', 'utility', 1)
        self.approach(self.g.expedition_site('ore'))
        self.assertFalse(self.g.toggle_extraction())
        self.accept(); self.approach(self.g.expedition_site('ore'))
        self.assertFalse(self.g.toggle_extraction())

    def test_mining_proof_requires_named_deposit_and_actual_material_handin(self):
        self.reach_mining(); self.g.stop_extraction()
        other = next(p for p in self.g.pois if p.resource_kind == 'mining' and ':forge:' not in p.resource_id)
        self.approach(other); self.g.toggle_extraction(); self.g.update_industry(20)
        self.dock(); self.assertFalse(self.g.advance_expedition())
        # Fill spare space to keep this mission-proof boundary meaningful with larger holds.
        self.g.player.inventory['scrap'] += int(self.g.player.stats['cargo_max']) - self.g.player.cargo_used - 13
        self.g.player.recalculate_stats()
        self.approach(self.g.expedition_site('ore')); self.g.toggle_extraction(); self.g.update_industry(20)
        # Cargo fills after 13 additional ore; depositing the earlier ore alone cannot bypass proof.
        self.dock(); self.assertFalse(self.g.advance_expedition())
        self.assertTrue(self.g.sell_cargo('ore', 20, allow_reserved=True))
        self.approach(self.g.expedition_site('ore')); self.g.toggle_extraction(); self.g.update_industry(8)
        self.dock(); before = self.g.player.inventory['ore']
        self.assertTrue(self.g.advance_expedition())
        self.assertEqual(self.g.player.inventory['ore'], before - 20)

    def test_sold_mission_cargo_can_be_replaced_and_failed_handin_is_atomic(self):
        self.reach_mining(); self.g.update_industry(20); self.dock()
        self.g.sell_cargo('ore', 20, allow_reserved=True); before = (self.g.player.credits, self.g.expedition.copy())
        self.assertFalse(self.g.advance_expedition())
        self.assertEqual((self.g.player.credits, self.g.expedition), before)
        self.approach(self.g.expedition_site('ore')); self.g.toggle_extraction(); self.g.update_industry(20)
        self.dock(); self.assertTrue(self.g.advance_expedition())

    def test_salvage_delivery_awards_kit_once_and_consumes_exact_materials(self):
        self.reach_salvage(); self.g.update_industry(16)
        self.assertFalse(self.g.advance_expedition())
        self.dock(); before = copy.deepcopy(self.g.player.inventory)
        self.assertTrue(self.g.advance_expedition())
        self.assertEqual(self.g.player.inventory['scrap'], before['scrap'] - 8)
        self.assertEqual(self.g.player.inventory['engine_parts'], before['engine_parts'] - 4)
        self.assertEqual(self.g.player.inventory['research_data'], before['research_data'] + 4)
        self.assertEqual(self.g.player.cargo_used, 12)
        self.assertFalse(self.g.advance_expedition())

    def test_both_fittings_required_and_one_time_service_and_funding(self):
        self.reach_fitting(); self.g.player.hull = 30
        self.assertFalse(self.g.advance_expedition())
        self.g.apply_fitting('forge_shield', 'shield', 0); self.assertFalse(self.g.advance_expedition())
        self.g.apply_fitting('forge_coupler', 'rig', 0); credits = self.g.player.credits
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.player.credits, credits + 200)
        self.assertEqual(self.g.player.hull, self.g.player.stats['hull_max'])
        self.assertEqual(self.g.player.stats['shield_max'], 120)
        self.assertAlmostEqual(self.g.player.weapon_damage('pulse_laser'), 10.35)
        self.assertFalse(self.g.advance_expedition()); self.assertEqual(self.g.player.credits, credits + 200)

    def test_relay_requires_scan_proximity_fitted_kit_and_explicit_deployment(self):
        self.reach_relay(); self.assertFalse(any(e.kind == 'forge_warden' for e in self.g.enemies))
        relay = self.g.expedition_site('relay'); self.g.expedition['relay_scanned'] = False
        self.assertFalse(self.g.advance_expedition())
        self.g.player.scan_cooldown = 0; self.g.scan()
        self.g.player.pos += main.Vec2(500, 0); self.assertFalse(self.g.advance_expedition())
        self.approach(relay); self.g.player.modules['shield'] = 'civilian_shield'; self.g.player.recalculate_stats()
        self.assertFalse(self.g.advance_expedition())
        self.g.player.modules['shield'] = 'forge_shield'; self.g.player.recalculate_stats()
        self.assertTrue(self.g.advance_expedition()); self.assertFalse(self.g.advance_expedition())
        self.assertEqual(sum(e.kind == 'forge_warden' for e in self.g.enemies), 1)

    def test_boss_phase_telegraph_and_single_escort_wave_survive_return_and_load(self):
        boss = self.start_boss(); boss.cooldown = 0; boss.shield = 0
        shot, escorts, _ = boss.update(0, self.g.player)
        self.assertIsNone(shot); self.assertEqual(boss.charge_time, 1.1)
        shot, _, _ = boss.update(1.1, self.g.player); self.assertIsNotNone(shot)
        boss.hull = boss.hull_max / 2; boss.cooldown = 0
        shot, escorts, _ = boss.update(0, self.g.player)
        self.assertEqual(boss.charge_time, .7); self.assertEqual(len(escorts), 2)
        self.g.enemies.extend(escorts)
        expected = (boss.hull, boss.shield, boss.pos.copy(), boss.charge_time)
        self.g.jump_to_system(0); self.g.jump_to_system(1)
        boss = next(e for e in self.g.enemies if e.kind == 'forge_warden')
        self.assertEqual((boss.hull, boss.shield, boss.pos, boss.charge_time), expected)
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        boss = next(e for e in self.g.enemies if e.kind == 'forge_warden')
        self.assertEqual(boss.update(0, self.g.player)[1], [])
        self.assertEqual(self.g.expedition['stage'], 6)

    def test_mission_waypoints_choose_home_cargo_sites_and_remote_route(self):
        self.accept(); self.g.track_expedition()
        self.assertEqual(self.g.selected_contact().obj.discovery_id, self.g.expedition['home'] + ':log')
        self.recover_log(); self.g.track_expedition()
        self.assertEqual(self.g.selected_contact().obj.resource_id, self.g.expedition['home'] + ':forge:ore')
        self.g.player.credits = 1000; self.g.jump_to_system(1); self.g.open_expedition(); self.g.track_expedition()
        self.assertEqual(self.g.waypoint['label'], 'Frontier station')
        self.assertIn(self.g.systems[0].name, self.g.notifications[0].text)

    def test_tracking_from_docked_journal_launches_and_saves_away_from_station(self):
        self.accept(); self.g.open_expedition(); self.click('Track objective')
        self.assertEqual(self.g.state, 'flight'); self.assertFalse(self.g.docked)
        self.g.player.pos = self.g.selected_contact().pos.copy()
        self.assertGreater(self.g.player.pos.distance_to(self.g.station_pos), 250)
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        self.assertFalse(self.g.docked)
        self.g.scan(); self.g.activate_poi(self.g.selected_contact().obj)
        self.assertTrue(self.g.recover_discovery()); self.assertEqual(self.g.expedition['stage'], 2)

    def test_expanded_sites_stable_and_do_not_consume_rng(self):
        for system in self.g.systems:
            pois = []; before = random.getstate()
            add_expedition_sites(system, pois, self.g.systems, main.POI)
            self.assertEqual(random.getstate(), before)
            records = [object_data(p) for p in pois]
            add_expedition_sites(system, pois, self.g.systems, main.POI)
            self.assertEqual([object_data(p) for p in pois], records)

    def test_v36_save_migration_retains_progress_and_adds_unaccepted_story(self):
        self.g.player.credits = 1000; self.g.jump_to_system(1); self.g.jump_to_system(0)
        data = self.g.snapshot(); data['version'] = 7; data['game_version'] = '3.6'; data.pop('expedition')
        for state in data['system_states'].values():
            state['pois'] = [p for p in state['pois'] if not p['story_id'] and ':forge:' not in p['resource_id']]
            for record in state['pois']: record.pop('story_id')
        path = self.path / 'old.json'; path.write_text(json.dumps(data))
        self.assertTrue(self.g.load_game(path)); self.assertEqual(self.g.expedition['stage'], 0)
        self.assertIsNotNone(self.g.expedition_site('ore')); self.assertIsInstance(self.g.expedition_site('relay'), dict)
        self.assertEqual(self.g.snapshot()['player'], data['player'])
        self.assertEqual(self.g.snapshot()['rng_state'], data['rng_state'])

    def test_malformed_progress_rewards_and_missing_boss_rejected_transactionally(self):
        self.start_boss(); base = self.g.snapshot(); before = copy.deepcopy(base); before.pop('saved_at')
        cases = []
        for field, value in [('stage', True), ('stage', 9), ('stage', 8), ('home', 'missing'), ('relay_scanned', False)]:
            bad = copy.deepcopy(base); bad['expedition'][field] = value; cases.append(bad)
        sid = self.g.expedition['destination']
        bad = copy.deepcopy(base); bad['system_states'][sid]['enemies'] = []; cases.append(bad)
        bad = copy.deepcopy(base); bad['system_states'][sid]['enemies'] *= 2; cases.append(bad)
        bad = copy.deepcopy(base); bad['player']['owned_modules'].remove('forge_shield'); bad['player']['modules']['shield'] = 'civilian_shield'; cases.append(bad)
        bad = copy.deepcopy(base); bad['system_states'][self.g.expedition['home']]['pois'] = [p for p in bad['system_states'][self.g.expedition['home']]['pois'] if not p['resource_id'].endswith(':forge:ore')]; cases.append(bad)
        rng = random.getstate()
        for bad in cases:
            path = self.path / 'bad.json'; path.write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()): self.assertFalse(self.g.load_game(path))
            after = self.g.snapshot(); after.pop('saved_at'); self.assertEqual(after, before)
            self.assertEqual(random.getstate(), rng)

    def test_autosaves_progress_and_new_game_clears_contract(self):
        self.g.settings['autosave'] = True; self.accept()
        self.assertTrue(any('Silent Forge' in read_json(p)['reason'] for p in self.path.glob('autosave_*.json')))
        self.g.new_game(); self.assertEqual(self.g.expedition['stage'], 0)
        self.assertFalse(KIT & self.g.player.owned_modules)

    def test_o_key_rebind_and_legacy_collision_keep_unique_controls(self):
        rebind(self.g.settings, 'Expedition', main.pygame.K_SEMICOLON)
        self.key(main.pygame.K_o); self.assertEqual(self.g.state, 'flight')
        self.key(main.pygame.K_SEMICOLON); self.assertEqual(self.g.state, 'expedition')
        self.g.back(); self.assertEqual(self.g.state, 'flight')
        old = copy.deepcopy(self.g.settings); old['bindings'].pop('Expedition'); old['bindings']['Scan'] = main.pygame.K_o
        save_settings(self.path / 'settings.json', old); settings, warning = load_settings(self.path / 'settings.json')
        self.assertFalse(warning); self.assertEqual(settings['bindings']['Scan'], main.pygame.K_o)
        self.assertNotEqual(settings['bindings']['Expedition'], main.pygame.K_o)


if __name__ == '__main__': unittest.main()

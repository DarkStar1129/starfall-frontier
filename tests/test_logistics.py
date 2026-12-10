"""Conservation, station locality, computed reserves, hand-ins, and save safety."""
import contextlib
import copy
import io
import json
import random
import unittest

import main
from logistics import MATERIALS, MAX_STOCK
from persistence import read_json
import test_expedition as story_tests


class LogisticsTests(unittest.TestCase):
    setUp = story_tests.ExpeditionTests.setUp
    dock = story_tests.ExpeditionTests.dock
    approach = story_tests.ExpeditionTests.approach
    key = story_tests.ExpeditionTests.key
    click = story_tests.ExpeditionTests.click
    recover_log = story_tests.ExpeditionTests.recover_log
    accept = story_tests.ExpeditionTests.accept
    reach_mining = story_tests.ExpeditionTests.reach_mining

    def stock(self, index=0):
        return self.g.hangars[self.g.systems[index].system_id]

    def test_keyboard_hangar_and_mouse_transfers_conserve_stock_and_free_cargo(self):
        self.dock(); self.key(main.pygame.K_7)
        self.assertEqual(self.g.state, 'hangar')
        self.click('Store 10')
        self.assertEqual((self.g.player.inventory['scrap'], self.stock()['scrap']), (2, 10))
        self.assertEqual(self.g.player.cargo_used, 2)
        self.click('1'); self.click('Take 1')
        self.assertEqual((self.g.player.inventory['scrap'], self.stock()['scrap']), (3, 9))
        self.click('All'); self.click('Store all materials')
        self.assertEqual(self.g.player.cargo_used, 0)
        self.assertEqual(self.stock()['scrap'], 12)
        self.click('Take 12'); self.assertEqual(self.g.player.cargo_used, 12)
        self.key(main.pygame.K_ESCAPE); self.assertEqual(self.g.state, 'station')

    def test_invalid_quantities_and_remote_station_access_are_atomic(self):
        before = (copy.deepcopy(self.g.player.inventory), copy.deepcopy(self.g.hangars))
        self.assertFalse(self.g.open_hangar())
        self.assertFalse(self.g.transfer_material('scrap', 1, 'deposit'))
        self.dock()
        for key, amount, direction in [('scrap', True, 'deposit'), ('scrap', 0, 'deposit'),
                ('scrap', -1, 'deposit'), ('scrap', 1.5, 'deposit'), ('scrap', 13, 'deposit'),
                ('unknown', 1, 'deposit'), ('scrap', 1, 'bad'), ('scrap', 1, 'withdraw')]:
            self.assertFalse(self.g.transfer_material(key, amount, direction))
        self.g.player.pos += main.Vec2(500, 0)
        self.assertFalse(self.g.transfer_material('scrap', 1, 'deposit'))
        self.assertFalse(self.g.deposit_all_materials())
        self.assertEqual((self.g.player.inventory, self.g.hangars), before)

    def test_take_all_limits_to_free_hold_space_without_discarding_stock(self):
        self.dock(); capacity = int(self.g.player.stats['cargo_max'])
        free = capacity - int(self.g.player.cargo_used)
        self.stock()['ore'] = free + 27
        self.assertFalse(self.g.transfer_material('ore', free + 1, 'withdraw'))
        self.assertEqual(self.stock()['ore'], free + 27)
        self.g.transfer_quantity = 'all'
        self.assertEqual(self.g.transfer_amount('ore', 'withdraw'), free)
        self.assertTrue(self.g.transfer_material('ore', free, 'withdraw'))
        self.assertEqual((self.stock()['ore'], self.g.player.cargo_used), (27, capacity))
        self.assertFalse(self.g.transfer_material('ore', 1, 'withdraw'))

    def test_zero_weight_resources_transfer_even_when_legacy_cargo_overloaded(self):
        self.dock(); ore = int(self.g.player.stats['cargo_max']) + 15
        self.g.player.inventory['ore'] = ore; self.g.player.recalculate_stats()
        self.stock()['research_data'] = 4; self.stock()['alien_fragments'] = 2
        self.assertTrue(self.g.transfer_material('research_data', 4, 'withdraw'))
        self.assertTrue(self.g.transfer_material('alien_fragments', 2, 'withdraw'))
        self.assertEqual(self.g.player.cargo_used, ore + 12)
        self.assertFalse(self.g.transfer_material('ore', 1, 'withdraw'))
        self.assertTrue(self.g.deposit_all_materials()); self.assertEqual(self.g.player.cargo_used, 0)
        self.assertEqual(self.stock()['ore'], ore)

    def test_hangars_are_station_local_persist_on_travel_and_remote_views_cannot_transfer(self):
        self.dock(); self.g.deposit_all_materials(); self.g.player.credits = 1000
        self.g.jump_to_system(1); self.dock()
        self.assertEqual(self.g.material_balance('scrap'), 0)
        self.assertFalse(self.g.transfer_material('scrap', 1, 'withdraw'))
        self.g.open_hangar(); self.g.hangar_view = self.g.systems[0].system_id; self.g.draw()
        transfers = [b for b in self.g.ui_buttons if b['label'].startswith(('Store ', 'Take '))]
        self.assertTrue(transfers); self.assertTrue(all(not b['enabled'] for b in transfers))
        self.g.jump_to_system(0); self.dock()
        self.assertTrue(self.g.transfer_material('scrap', 12, 'withdraw'))
        self.assertEqual(self.g.player.inventory['scrap'], 12)
        self.g.jump_to_system(2); self.assertFalse(self.g.systems[2].has_station)
        self.g.docked = True; self.assertIsNone(self.g.local_hangar())
        self.assertFalse(self.g.open_hangar())

    def test_reservations_allocate_exact_requirement_home_then_ship_then_remote(self):
        self.accept(); self.recover_log(); self.dock()
        self.stock()['ore'] = 8; self.g.player.inventory['ore'] = 5; self.stock(1)['ore'] = 30
        r = self.g.mission_reservations()
        self.assertEqual(r[self.g.expedition['home']]['ore'], 8)
        self.assertEqual(r['ship']['ore'], 5)
        self.assertEqual(r[self.g.systems[1].system_id]['ore'], 7)
        self.assertEqual(sum(v.get('ore', 0) for v in r.values()), 20)
        self.g.transfer_material('ore', 5, 'deposit')
        self.assertEqual(self.g.reserved_material('ore'), 0)
        self.assertEqual(self.g.reserved_material('ore', 'hangar'), 13)
        self.g.transfer_material('ore', 4, 'withdraw')
        self.assertEqual(self.g.reserved_material('ore'), 4)
        self.assertEqual(sum(v.get('ore', 0) for v in self.g.mission_reservations().values()), 20)

    def test_ordinary_sale_keeps_exact_reserve_and_sells_surplus(self):
        self.reach_mining(); self.g.update_industry(24); self.dock()
        self.assertEqual(self.g.player.inventory['ore'], 24)
        before = self.g.player.credits
        self.assertFalse(self.g.sell_cargo('ore', 5))
        self.assertEqual(self.g.player.credits, before)
        self.g.request_sell_all('ore'); self.g.confirm_action()
        self.assertEqual(self.g.player.inventory['ore'], 20)
        self.assertEqual(self.g.player.credits, before + 32)
        self.assertFalse(self.g.sell_cargo('ore', 1))

    def test_override_requires_confirmation_cancel_is_safe_and_protection_remains_on(self):
        self.reach_mining(); self.g.update_industry(20); self.dock(); self.g.open_menu('cargo')
        self.click('Sell reserved...'); self.assertEqual(self.g.state, 'confirm')
        self.assertIn('replacements', self.g.pending_confirmation['body'])
        self.g.cancel_confirmation(); self.assertEqual(self.g.player.inventory['ore'], 20)
        self.click('Sell reserved...'); self.g.confirm_action()
        self.assertEqual(self.g.player.inventory['ore'], 0)
        self.g.player.inventory['ore'] = 20; self.g.player.recalculate_stats()
        self.assertFalse(self.g.sell_cargo('ore', 1))
        self.assertTrue(self.g.advance_expedition())

    def test_hangar_sales_use_selected_source_and_stale_station_confirmations_fail(self):
        self.dock(); self.g.deposit_all_materials(); self.g.open_menu('cargo')
        self.click('Sell from hangar'); self.click('Sell 10')
        self.assertEqual((self.stock()['scrap'], self.g.player.inventory['scrap']), (2, 0))
        self.g.request_sell_all('scrap', 'hangar'); action = self.g.pending_confirmation['action']
        self.g.cancel_confirmation(); self.g.player.credits = 1000; self.g.jump_to_system(1); self.dock()
        self.stock(1)['scrap'] = 2; before = copy.deepcopy(self.g.hangars)
        self.assertFalse(action()); self.assertEqual(self.g.hangars, before)

    def test_research_spends_ship_then_local_storage_and_autosaves_completed_state(self):
        self.dock(); self.g.settings['autosave'] = True
        self.stock()['research_data'] = 8; self.stock()['weapon_parts'] = 2
        self.g.player.inventory['weapon_parts'] = 1; self.g.player.recalculate_stats()
        self.assertTrue(self.g.can_afford(main.RESEARCH_NODES['improved_laser']['cost'])[0])
        self.g.try_research(0)
        self.assertIn('improved_laser', self.g.player.unlocked_research)
        self.assertEqual(self.stock()['research_data'], 0); self.assertEqual(self.stock()['weapon_parts'], 0)
        self.assertEqual(self.g.player.inventory['weapon_parts'], 0)
        autos = [read_json(p) for p in self.path.glob('autosave_*.json')]
        self.assertTrue(any('research completed' in a['reason'] and 'improved_laser' in a['player']['unlocked_research'] for a in autos))

    def test_protection_blocks_research_and_failed_multiresource_spending_is_atomic(self):
        self.reach_mining(); self.g.update_industry(20); self.dock(); self.g.deposit_all_materials()
        self.assertFalse(self.g.can_afford({'ore': 1})[0])
        self.assertIn('reserve', self.g.can_afford({'ore': 1})[1])
        before = (copy.deepcopy(self.g.player.inventory), copy.deepcopy(self.g.hangars), self.g.player.credits)
        self.assertFalse(self.g.pay_cost({'credits': 1, 'scrap': 1, 'ore': 1}))
        self.assertEqual((self.g.player.inventory, self.g.hangars, self.g.player.credits), before)
        self.stock()['ore'] += 5; self.assertTrue(self.g.pay_cost({'ore': 5}))
        self.assertEqual(self.stock()['ore'], 20)

    def test_mission_handins_consume_mixed_ship_home_stock_and_release_old_reserves(self):
        self.reach_mining(); self.g.update_industry(20); self.dock()
        self.g.transfer_material('ore', 14, 'deposit')
        self.assertTrue(self.g.save_game()); self.assertTrue(self.g.load_game())
        self.g.track_expedition(); self.assertEqual(self.g.waypoint['label'], 'Silent Forge home station')
        self.dock(); self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 3)
        self.assertEqual(self.stock()['ore'] + self.g.player.inventory['ore'], 0)
        self.assertEqual(self.g.reserved_material('ore'), 0)
        self.assertEqual(self.g.reserved_material('scrap'), 8)
        self.g.apply_fitting('salvage_cutter', 'utility', 0)
        self.approach(self.g.expedition_site('wreck')); self.g.toggle_extraction(); self.g.update_industry(16)
        self.dock(); self.g.deposit_all_materials()
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 4)
        self.assertEqual(self.stock()['scrap'], 12); self.assertEqual(self.stock()['engine_parts'], 0)
        self.assertFalse(any(any(v.values()) for v in self.g.mission_reservations().values()))
        self.assertFalse(self.g.advance_expedition())

    def test_stored_stock_cannot_bypass_named_mining_proof_or_remote_handin(self):
        self.accept(); self.recover_log(); self.dock(); self.stock()['ore'] = 20
        self.assertFalse(self.g.advance_expedition()); self.assertEqual(self.stock()['ore'], 20)
        self.g.player.credits = 1000; self.g.jump_to_system(1); self.dock()
        self.assertFalse(self.g.advance_expedition())
        self.assertEqual(self.g.material_balance('ore', True), 0)
        self.assertEqual(self.g.mission_material_total('ore'), 20)

    def test_ship_loss_does_not_remove_station_stock(self):
        self.dock(); self.g.deposit_all_materials(); before = copy.deepcopy(self.g.hangars)
        self.g.player.inventory['scrap'] = 5; self.g.player.recalculate_stats()
        self.assertEqual(self.g.player.respawn(), 5)
        self.assertEqual(self.g.hangars, before)

    def test_save_backup_migration_newgame_and_enabled_transfer_autosave(self):
        self.dock(); self.g.settings['autosave'] = True; self.g.deposit_all_materials()
        self.assertTrue(any('materials stored' in read_json(p)['reason'] for p in self.path.glob('autosave_*.json')))
        self.g.save_game(); expected = copy.deepcopy(self.g.hangars)
        self.g.transfer_material('scrap', 2, 'withdraw'); self.g.save_game()
        bad = self.g.snapshot(); bad['hangars'][self.g.expedition['home']]['scrap'] = -2
        self.g.save_path().write_text(json.dumps(bad)); self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.hangars, expected)
        old = self.g.snapshot(); old['version'] = 8; old['game_version'] = '3.7'; old.pop('hangars')
        migrated = self.g.validate_save(old)
        self.assertEqual(migrated['player'].inventory, old['player']['inventory'])
        self.assertEqual(migrated['expedition'], old['expedition'])
        self.assertTrue(all(not any(s.values()) for s in migrated['hangars'].values()))
        self.g.new_game(); self.assertTrue(all(not any(s.values()) for s in self.g.hangars.values()))
        self.assertTrue(self.g.save_path().exists())

    def test_malformed_hangars_rejected_without_changing_live_state_or_rng(self):
        self.dock(); self.g.deposit_all_materials(); base = self.g.snapshot()
        cases = []; home = self.g.expedition['home']
        for value in (None, [], {}, {home: {}}, {'unknown': dict.fromkeys(MATERIALS, 0)}):
            bad = copy.deepcopy(base); bad['hangars'] = value; cases.append(bad)
        bad = copy.deepcopy(base); bad.pop('hangars'); cases.append(bad)
        for value in (-1, True, 1.5, MAX_STOCK+1, '3'):
            bad = copy.deepcopy(base); bad['hangars'][home]['ore'] = value; cases.append(bad)
        bad = copy.deepcopy(base); bad['hangars'][home]['mystery'] = 1; cases.append(bad)
        before = copy.deepcopy(base); before.pop('saved_at'); rng = random.getstate()
        for data in cases:
            path = self.path/'invalid.json'; path.write_text(json.dumps(data))
            with contextlib.redirect_stderr(io.StringIO()): self.assertFalse(self.g.load_game(path))
            actual = self.g.snapshot(); actual.pop('saved_at'); self.assertEqual(actual, before)
            self.assertEqual(random.getstate(), rng)

    def test_storage_bounds_and_fractional_legacy_inventory_do_not_corrupt_integer_stock(self):
        self.dock(); self.stock()['scrap'] = MAX_STOCK-2
        self.assertFalse(self.g.transfer_material('scrap', 3, 'deposit'))
        self.assertTrue(self.g.transfer_material('scrap', 2, 'deposit'))
        self.g.player.inventory['ore'] = .5; self.stock()['ore'] = 2
        self.assertTrue(self.g.pay_cost({'ore': 1})); self.assertEqual(self.g.player.inventory['ore'], .5)
        self.assertEqual(self.stock()['ore'], 1); self.assertIs(type(self.stock()['ore']), int)
        self.assertTrue(self.g.save_game())

    def test_largest_text_station_hangar_cargo_confirmation_and_journal_render(self):
        self.reach_mining(); self.g.update_industry(20); self.dock(); self.g.deposit_all_materials()
        self.g.settings['text_scale'] = 1.3; self.g.refresh_fonts()
        for state in ('station', 'hangar', 'cargo', 'research', 'expedition'):
            self.g.open_menu(state); self.g.draw()
            for button in self.g.ui_buttons:
                self.assertTrue(main.pygame.Rect(0, 0, 1280, 720).contains(button['rect']))
        self.g.open_menu('cargo'); self.g.request_sell_all('ore', 'hangar', reserved=True); self.g.draw()
        self.assertEqual(self.g.state, 'confirm')


if __name__ == '__main__': unittest.main()

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from objects import Projectile  # noqa: E402
from outpost import (ARMOUR, BUILD_COST, CAPACITY, FIRST_RAID, HULL, HULL_STEP, LOSS_SHARE, MODULES, RAID_DELAY, RAID_NOTICE,  # noqa: E402
                     RAID_TAG, hull_max, module_cost, stock_used, validate_outpost)
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2
BEACON, OTHER = 2, 4      # Ebon Reach and Axiom Gate have no station.
DT = 1 / 30


class OutpostTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False
        for s in g.systems: s.discovered = True
        g.player.credits = 50000; self.jump(BEACON)

    def jump(self, index):
        self.g.docked = False; self.g.jump_to_system(index); self.assertEqual(self.g.current_system, index)

    def build(self, system=BEACON):
        g = self.g
        if g.current_system != system: self.jump(system)
        g.player.inventory.update({'ore': 80, 'scrap': 60}); g.player.recalculate_stats()
        self.assertTrue(g.build_outpost()); g.player.pos = Vec2(g.outpost['pos']); g.enemies = []; return g.outpost

    def fly(self, seconds):
        for _ in range(round(seconds / DT)):
            self.g.player.hull = self.g.player.stats['hull_max']; self.g.update(DT)

    def test_building_needs_a_free_system_and_the_cost(self):
        g = self.g; self.assertIn('Still needed', g.build_problem()); self.assertFalse(g.build_outpost())
        self.jump(0); g.player.inventory.update({'ore': 80, 'scrap': 60}); self.assertIn('without a station', g.build_problem()); self.assertFalse(g.build_outpost())
        self.jump(BEACON); before = g.player.credits; record = self.build()
        self.assertEqual(before - g.player.credits, BUILD_COST['credits']); self.assertEqual((g.player.inventory['ore'], g.player.inventory['scrap']), (0, 0))
        self.assertIn('already', g.build_problem()); self.assertEqual(record['hull'], HULL)
        self.assertGreater(Vec2(record['pos']).distance_to((2800, 2800)), 400)
        self.assertTrue(all(p.pos.distance_to(record['pos']) >= 200 for p in g.pois))

    def test_interact_opens_it_and_back_returns_to_flight(self):
        g = self.g; self.build(); g.player.pos += Vec2(100, 0)
        g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_e)); self.assertEqual(g.state, 'outpost'); self.assertFalse(g.docked)
        g.back(); self.assertEqual(g.state, 'flight'); g.open_travel(); g.open_outpost(); g.back(); self.assertEqual(g.state, 'sector')

    def test_storage_respects_room_and_distance(self):
        g = self.g; record = self.build(); g.player.stats['cargo_max'] = 5000
        g.player.inventory.update({'ore': 250, 'research_data': 900})
        self.assertEqual(g.move_outpost_stock('ore', 'deposit'), CAPACITY[0]); self.assertEqual(g.move_outpost_stock('scrap', 'deposit'), 0)
        self.assertEqual(g.move_outpost_stock('research_data', 'deposit'), 900); self.assertEqual(stock_used(record), 200)
        self.assertEqual(g.move_outpost_stock('ore', 'withdraw', 30), 30); self.assertEqual((record['stock']['ore'], g.player.inventory['ore']), (170, 80))
        g.player.pos += Vec2(900, 0); self.assertEqual(g.move_outpost_stock('ore', 'withdraw'), 0); self.assertFalse(g.upgrade_outpost('storage'))

    def test_modules_use_stock_first_and_stop_at_the_top_level(self):
        g = self.g; record = self.build(); record['stock']['scrap'] = 20; g.player.inventory['scrap'] = 15; before = g.player.credits
        self.assertTrue(g.upgrade_outpost('storage')); self.assertEqual((record['stock']['scrap'], g.player.inventory['scrap']), (0, 5))
        self.assertEqual(before - g.player.credits, module_cost('storage', 1)['credits']); self.assertFalse(g.upgrade_outpost('storage')); self.assertEqual(record['modules']['storage'], 1)
        for module in MODULES:
            while record['modules'][module] < 3:
                for k, n in module_cost(module, record['modules'][module] + 1).items():
                    if k == 'credits': g.player.credits = 9999
                    else: g.player.inventory[k] = n
                self.assertTrue(g.upgrade_outpost(module))
            self.assertFalse(g.upgrade_outpost(module))
        self.assertEqual(record['hull'], HULL + 3 * HULL_STEP)

    def test_repairs_cost_scrap(self):
        g = self.g; record = self.build(); g.player.hull -= 40; record['hull'] -= 100; record['stock']['scrap'] = 15
        self.assertTrue(g.repair_ship_at_outpost()); self.assertEqual((g.player.hull, record['stock']['scrap']), (g.player.stats['hull_max'], 5))
        self.assertTrue(g.repair_outpost()); self.assertEqual((record['hull'], record['stock']['scrap']), (HULL - 50, 0)); self.assertFalse(g.repair_outpost())

    def test_refinery_works_on_every_jump_unless_offline(self):
        g = self.g; record = self.build(); record['modules']['refinery'] = 2; record['stock']['ore'] = 35; g.cycle_product(); self.assertEqual(record['product'], 'shield_parts')
        self.jump(0); self.assertEqual((record['stock']['ore'], record['stock']['shield_parts']), (15, 12)); self.jump(1); self.assertEqual((record['stock']['ore'], record['stock']['shield_parts']), (5, 18))
        record['stock']['ore'] = 50; record['hull'] = 0; record['next_raid'] = 0; self.jump(0); self.assertEqual((record['stock']['ore'], record['raid']), (50, None))
        self.jump(BEACON); g.player.pos = Vec2(record['pos']); record['stock']['scrap'] = 5; self.assertTrue(g.repair_outpost()); self.assertGreater(record['next_raid'], g.sector_activity['jumps'] + 5)

    def start_raid(self):
        g = self.g; record = g.outpost; record['raid'] = {'until': 99, 'active': False}; g.raid_delay = .05; self.fly(.2); self.assertTrue(g.raid_active()); return record

    def test_raid_is_announced_then_fought(self):
        g = self.g; record = self.build(); record['next_raid'] = g.sector_activity['jumps'] + 1; self.jump(0)
        self.assertEqual(record['raid'], {'until': g.sector_activity['jumps'] + RAID_NOTICE, 'active': False}); self.assertIn('3 jumps left', g.outpost_line())
        self.jump(BEACON); g.enemies = []; self.fly(RAID_DELAY - 1); self.assertFalse(g.raid_active()); self.fly(1.5); self.assertTrue(g.raid_active()); self.assertGreaterEqual(len(g.raiders()), 2)
        g.draw(); credits = g.player.credits
        for e in g.raiders(): e.alive = False
        self.fly(.1); self.assertIsNone(record['raid']); self.assertGreater(g.player.credits, credits); self.assertGreater(record['next_raid'], g.sector_activity['jumps'] + 5)

    def test_raiders_shoot_the_outpost_and_can_knock_it_offline(self):
        g = self.g; self.build(); g.player.pos = Vec2(150, 150); record = self.start_raid(); raider = g.raiders()[0]
        self.assertEqual(g.enemy_target(raider).pos, Vec2(record['pos'])); g.player.pos = raider.pos + Vec2(50, 0); self.assertIs(g.enemy_target(raider), g.player)
        g.player.pos = Vec2(300, 300); record['stock']['ore'] = 100
        g.projectiles = [Projectile(Vec2(record['pos']), Vec2(1, 0), 30, 'enemy', (9, 9, 9), 5, 4, 'pulse_laser')]; g.update_outpost(DT); self.assertEqual(record['hull'], HULL - 30 * ARMOUR)
        record['hull'] = 1; g.projectiles = [Projectile(Vec2(record['pos']), Vec2(1, 0), 30, 'enemy', (9, 9, 9), 5, 4, 'pulse_laser')]; g.update_outpost(DT)
        self.assertEqual((record['hull'], record['raid'], record['stock']['ore']), (0, None, 100 - int(100 * LOSS_SHARE))); g.draw()

    def test_missed_and_abandoned_raids_are_settled(self):
        g = self.g; record = self.build(); record['stock']['ore'] = 100; self.start_raid(); self.jump(0)
        self.assertIsNone(record['raid']); self.assertEqual((record['hull'], record['stock']['ore']), (HULL / 2, 80))
        self.assertFalse(any(e['name'].startswith(RAID_TAG) for e in g.system_states[g.systems[BEACON].system_id]['enemies']))
        record['raid'] = {'until': g.sector_activity['jumps'], 'active': False}; record['modules']['turrets'] = 3
        with mock.patch('outpost.HOLD_CHANCE', (1, 1, 1, 1)): self.jump(1)
        self.assertIsNone(record['raid']); self.assertEqual((record['hull'], record['stock']['ore']), (HULL / 2 - HULL * .2, 80)); self.assertTrue(any('held off' in i['text'] for i in g.news['items']))

    def test_turrets_fire_only_when_built_and_online(self):
        g = self.g; record = self.build(); e = Enemy('raider_gunship', Vec2(record['pos']) + Vec2(300, 0), 1); g.enemies = [e]; g.player.pos = Vec2(300, 300)
        g.update_outpost(1); self.assertEqual(g.wing_shots, []); record['modules']['turrets'] = 1; record['hull'] = 0; g.update_outpost(1); self.assertEqual(g.wing_shots, [])
        record['hull'] = 500; before = e.hull + e.shield; self.fly(3); self.assertLess(e.hull + e.shield, before)

    def test_it_shelters_from_radiation_and_belts_keep_clear(self):
        g = self.g; self.build(9); self.assertEqual(g.hazard(), 'Radiation'); self.assertTrue(g.sheltered()); self.assertFalse(g.sheltered(Vec2(300, 300)))
        g.outpost = None; record = self.build(6); g.rocks(); self.assertTrue(g.rock_field and all(r.base.distance_to(record['pos']) > 300 for r in g.rock_field))

    def test_dismantling_needs_empty_storage(self):
        g = self.g; record = self.build(); record['stock']['ore'] = 1; self.assertFalse(g.dismantle_outpost()); record['stock']['ore'] = 0; credits = g.player.credits
        self.assertTrue(g.dismantle_outpost()); self.assertIsNone(g.outpost); self.assertEqual(g.player.credits - credits, 2000)

    def test_saves_keep_it_mid_raid_and_older_saves_have_none(self):
        g = self.g; self.build(); g.select_contact(next(c for c in g.contacts() if c.kind == 'outpost')); g.start_maneuver('approach'); record = self.start_raid(); record['stock']['ore'] = 7
        expected = json.loads(json.dumps(record)); self.assertTrue(g.save_game()); g.outpost = None; self.assertTrue(g.load_game()); self.assertEqual(g.outpost, expected)
        self.assertTrue(g.raid_active() and g.raiders()); self.assertEqual(g.target[0], 'outpost'); self.fly(1)
        data = json.loads(g.save_path().read_text()); del data['outpost']; data.update(version=32, target_ref=None, maneuver=None); g.save_path().write_text(json.dumps(data))
        self.assertTrue(g.load_game()); self.assertIsNone(g.outpost); g.new_game(); self.assertIsNone(g.outpost)

    def test_invalid_records_are_rejected(self):
        g = self.g; good = self.build(); self.assertEqual(validate_outpost(good, g.systems), good)
        for change in ({'system': 'sys_0'}, {'hull': 9999}, {'pos': [1]}, {'product': 'ore'}, {'raid': {'until': 1}}, {'stock': {**good['stock'], 'ore': 201}}, {'modules': {**good['modules'], 'turrets': 4}}, {'extra': 1}):
            with self.assertRaises(ValueError): validate_outpost({**good, **change}, g.systems)
        self.assertEqual(good['next_raid'] - g.sector_activity['jumps'], FIRST_RAID); self.assertEqual(hull_max(good), HULL)

    def test_every_screen_draws(self):
        g = self.g; g.open_travel(); g.draw(); g.open_outpost(); g.draw(); self.build(); g.open_outpost(); g.draw(); self.jump(0); g.open_outpost(); g.draw()
        self.assertFalse(any(b['enabled'] and b['label'] in ('Store', 'Take', 'Upgrade') for b in g.ui_buttons))


if __name__ == '__main__':
    unittest.main()

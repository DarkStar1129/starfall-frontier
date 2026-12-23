"""Boss trophies: signature gear from bosses, warlord sites in overrun systems, saves."""
import copy
import json
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from boss_gear import TROPHIES, empty_trophies, trophy_keys
from fitting import fitting_errors
from persistence import read_json

Vec2 = main.Vec2


class BossGearTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        for system in self.g.systems:
            system.discovered = True
        self.g.enemies = []
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def defeat(self, kind):
        self.g.state = 'flight'; self.g.docked = False
        self.g.spawn_enemy(kind, self.g.player.pos + Vec2(900, 0), 3)
        self.g.enemies[-1].alive = False
        self.g.update(0.016)

    def dock(self):
        self.g.docked = True; self.g.state = 'station'
        self.g.player.pos = self.g.station_pos.copy()

    def test_every_boss_has_two_trophies_that_fit_a_starter_ship(self):
        self.assertEqual(set(TROPHIES), {'grim_voss', 'excavator_prime', 'hollow_prophet', 'warden_axiom', 'stoker'})
        for boss, (category, mk1, mk2) in TROPHIES.items():
            for key in (mk1, mk2):
                item = main.MODULES[category][key]
                self.assertEqual(item['price'], 0)
                self.assertEqual(item['requires_trophy'], boss)
                self.assertTrue(item['desc'])
        # Mk II is strictly stronger than Mk I on every bonus it has.
        for category, mk1, mk2 in TROPHIES.values():
            a, b = main.MODULES[category][mk1], main.MODULES[category][mk2]
            for key, value in a.items():
                if key == 'energy_cost_bonus':          # A cost: lower is stronger.
                    self.assertLess(b[key], value, (mk2, key))
                elif key.endswith(('_mult', '_bonus', '_regen')) and key != 'speed_penalty':
                    self.assertGreater(b[key], value, (mk2, key))

    def test_first_and_second_defeats_grant_mk1_then_mk2(self):
        category, mk1, mk2 = TROPHIES['hollow_prophet']
        self.assertNotIn(mk1, [k for _, k, _ in self.g.available_module_items()])
        self.defeat('hollow_prophet')
        self.assertEqual(self.g.trophies['hollow_prophet'], 1)
        self.assertIn(mk1, self.g.player.owned_modules)
        self.assertNotIn(mk2, self.g.player.owned_modules)
        self.assertTrue(any('Trophy earned: Hollow Veil' in n.text for n in self.g.notifications))
        self.assertIn('phase_shield', self.g.player.unlocked_research, 'the old unlock still happens')
        self.defeat('hollow_prophet')
        self.assertIn(mk2, self.g.player.owned_modules)
        credits = self.g.player.credits
        self.defeat('hollow_prophet')
        self.assertEqual(self.g.trophies['hollow_prophet'], 3)
        self.assertGreaterEqual(self.g.player.credits, credits + 400)
        listed = [k for _, k, _ in self.g.available_module_items()]
        self.assertIn(mk1, listed); self.assertIn(mk2, listed)

    def test_trophies_fit_for_free_and_improve_stats(self):
        for kind in TROPHIES:
            self.defeat(kind)
        self.dock()
        base = dict(self.g.player.stats)
        credits = self.g.player.credits
        self.g.apply_fitting('hollow_veil', 'shield', 0)
        self.assertEqual(self.g.player.modules['shield'], 'hollow_veil')
        self.assertEqual(self.g.player.credits, credits)
        self.assertEqual(self.g.player.stats['shield_max'], base['shield_max'] + 110)
        self.g.apply_fitting('excavator_core', 'engine', 0)
        self.assertGreater(self.g.player.stats['speed'], base['speed'])
        self.g.apply_fitting('reaver_fire_control', 'utility', 0)
        self.assertGreater(self.g.player.stats['kinetic_damage_mult'], base['kinetic_damage_mult'])
        self.assertFalse(fitting_errors(self.g.player, main.MODULES, main.WEAPONS))
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.player.modules['shield'], 'hollow_veil')

    def test_overrun_systems_can_raise_a_warlord(self):
        wild = 2  # no station
        system = self.g.systems[wild]
        self.g.docked = False
        self.g.jump_to_system(wild)
        record = self.g.sector_activity['systems'][system.system_id]
        found = None
        for seed in range(200):
            self.g.pois = [p for p in self.g.pois if not p.boss_kind or p.resolved]
            record['events'] = []
            poi = self.g.spawn_sector_event(system, record, 3, random.Random(seed))
            if poi is not None and poi.boss_kind:
                found = poi
                break
        self.assertIsNotNone(found, 'overrun systems sometimes raise a warlord')
        self.assertEqual(found.boss_kind, self.g.boss_for_system(system))
        self.assertEqual(found.type, 'Boss Site')
        self.assertTrue(found.discovered)
        plan = self.g.encounter_plan(found)
        self.assertEqual(plan['hostiles'][0], found.boss_kind)
        # With a boss already waiting, no second warlord appears.
        for seed in range(100):
            record['events'] = [found.name]
            poi = self.g.spawn_sector_event(system, record, 3, random.Random(seed))
            if poi is not None:
                self.assertIsNone(poi.boss_kind)
                self.g.pois.remove(poi)
        # Calmer systems never raise one.
        for seed in range(100):
            found.resolved = True; record['events'] = []
            poi = self.g.spawn_sector_event(system, record, 2, random.Random(seed))
            if poi is not None:
                self.assertIsNone(poi.boss_kind)
                self.g.pois.remove(poi)

    def test_raider_warlord_is_grim_voss(self):
        raiders = next(s for s in self.g.systems if s.faction == 'Raiders')
        self.assertEqual(self.g.boss_for_system(raiders), 'grim_voss')

    def test_save_round_trip_and_old_saves(self):
        self.defeat('warden_axiom'); self.defeat('warden_axiom'); self.defeat('grim_voss')
        trophies = copy.deepcopy(self.g.trophies)
        self.assertTrue(self.g.save_game())
        self.g.trophies = empty_trophies()
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.trophies, trophies)
        data = read_json(self.g.save_path()); data['version'] = 18; data.pop('trophies')
        data['player']['owned_modules'] = [m for m in data['player']['owned_modules'] if m not in trophy_keys()]
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.trophies, empty_trophies())
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_corrupt_trophies_are_rejected(self):
        self.defeat('grim_voss')
        cases = [
            lambda d: d.pop('trophies'),
            lambda d: d['trophies'].update(grim_voss=-1),
            lambda d: d['trophies'].update(grim_voss='1'),
            lambda d: d['trophies'].pop('warden_axiom'),
            lambda d: d['trophies'].update(forge_warden=1),
            lambda d: d['trophies'].update(grim_voss=0),
            lambda d: d['trophies'].update(hollow_prophet=1),
            lambda d: d['player']['owned_modules'].append('axiom_lattice_mk2'),
        ]
        for corrupt in cases:
            data = json.loads(json.dumps(self.g.snapshot()))
            corrupt(data)
            with self.assertRaises(ValueError):
                self.g.validate_save(data)


if __name__ == '__main__':
    unittest.main()

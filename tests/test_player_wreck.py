"""Recoverable wreck: half of the unreserved trade cargo waits where the ship was destroyed."""
import json
import os
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from combat import DESTRUCTION_SECONDS, is_player_wreck
from industry import SELL_PRICES

Vec2 = main.Vec2


class PlayerWreckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.projectiles = []; self.g.mines = []
        self.addCleanup(main.pygame.quit)

    def cargo(self, **amounts):
        for key in SELL_PRICES:
            self.g.player.inventory[key] = 0
        self.g.player.inventory.update(amounts)
        self.g.player.recalculate_stats()

    def die_at(self, pos):
        self.g.player.pos = Vec2(pos)
        self.g.player.hull = 0
        self.g.update(0.1)
        self.g.update(DESTRUCTION_SECONDS + 0.1)
        self.assertGreater(self.g.player.hull, 0)

    def wrecks(self):
        return [p for p in self.g.pois if is_player_wreck(p)]

    def test_half_of_unreserved_cargo_is_left_in_separate_ore_and_salvage_wrecks(self):
        self.cargo(ore=41, scrap=30, weapon_parts=7, engine_parts=1)
        self.die_at((1200, 1300))
        # Towing takes 10 scrap first; half of the remainder (and of each other good) stays behind.
        inv = self.g.player.inventory
        self.assertEqual((inv['ore'], inv['scrap'], inv['weapon_parts'], inv['engine_parts']), (21, 10, 4, 1))
        pod, wreck = self.wrecks()
        self.assertEqual((pod.resource_kind, pod.resource_stock), ('mining', {'ore': 20}))
        self.assertEqual((wreck.resource_kind, wreck.resource_stock), ('salvage', {'scrap': 10, 'weapon_parts': 3}))
        for site in (pod, wreck):
            self.assertTrue(site.discovered)
            self.assertLess(site.pos.distance_to(Vec2(1200, 1300)), 150)
        self.assertEqual(self.g.waypoint['label'], 'Your wreck')
        self.assertIn('Your wreck holds 20 ore, 10 scrap, 3 weapon parts', ' '.join(n.text for n in self.g.notifications))
        self.assertEqual(self.g.player.cargo_used, 21 + 10 + 4 + 1)

    def test_mission_reserves_and_zero_cargo_items_stay_aboard(self):
        self.cargo(ore=40)
        self.g.player.inventory['research_data'] = 9
        self.g.mission_reservations = lambda: {'ship': {'ore': 40}, **{sid: {} for sid in self.g.hangars}}
        self.die_at((1500, 1500))
        self.assertEqual(self.g.player.inventory['ore'], 40)
        self.assertEqual(self.g.player.inventory['research_data'], 9)
        self.assertEqual(self.wrecks(), [])

    def test_empty_hold_or_tiny_leftovers_leave_no_wreck(self):
        self.cargo(scrap=13, ore=3)
        self.die_at((1500, 1500))
        self.assertEqual(self.wrecks(), [])
        self.assertIsNone(self.g.waypoint)

    def test_wreck_can_be_salvaged_back(self):
        self.cargo(scrap=40)
        self.die_at((1500, 1500))
        wreck = self.wrecks()[0]
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy(); self.g.open_menu('station')
        self.g.player.owned_modules.add('salvage_cutter')
        self.assertTrue(self.g.apply_fitting('salvage_cutter', 'utility', 1))
        self.g.docked = False; self.g.state = 'flight'
        before = self.g.player.inventory['scrap']
        self.g.player.pos = wreck.pos + Vec2(80, 0); self.g.player.vel = Vec2()
        self.g.player.time_since_hit = 99; self.g.target = ('poi', wreck)
        self.g.toggle_extraction(wreck)
        self.g.update_industry(60)
        self.assertGreater(self.g.player.inventory['scrap'], before)

    def test_wreck_survives_save_load_and_travel(self):
        self.cargo(ore=30, shield_parts=4)
        self.die_at((1700, 1600))
        ids = sorted(p.resource_id for p in self.wrecks())
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())
        self.assertEqual(sorted(p.resource_id for p in self.wrecks()), ids)
        self.g.player.credits = 10000
        home = self.g.current_system
        self.g.jump_to_system(1); self.g.jump_to_system(home)
        self.assertEqual(sorted(p.resource_id for p in self.wrecks()), ids)
        self.g.draw()

    def test_large_holds_are_capped_to_the_resource_limit(self):
        self.cargo(ore=5000)
        self.die_at((1500, 1500))
        self.assertEqual(self.wrecks()[0].resource_stock, {'ore': 1000})
        self.g.validate_save(json.loads(json.dumps(self.g.snapshot())))


if __name__ == '__main__':
    unittest.main()

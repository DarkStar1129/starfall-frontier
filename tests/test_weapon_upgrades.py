import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from game_data import WEAPONS  # noqa: E402
from ships import Enemy, Player  # noqa: E402
from weapon_upgrades import MARK_COSTS, SPECIALTIES, SPECIALTY_COST, validate_upgrades, weapon_title, with_upgrade  # noqa: E402

Vec2 = main.Vec2
LASER = 'pulse_laser'


class WeaponUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.session_active = True
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy()
        self.g.open_menu('station')

    def press(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0)); self.g.handle_events()

    def stock(self):
        self.g.player.credits = 200000
        self.g.player.inventory.update(weapon_parts=100, research_data=100, alien_fragments=50)

    def buttons(self):
        self.g.draw_interface()
        return {b['label']: b for b in self.g.ui_buttons}

    def test_marks_cost_materials_and_raise_damage(self):
        g = self.g; self.stock(); base = g.player.weapon_damage(LASER)
        for mark in range(2, 6):
            before, cost = dict(g.player.inventory), g.upgrade_cost(LASER)
            credits = g.player.credits
            self.assertTrue(g.upgrade_weapon(LASER))
            self.assertEqual(g.player.credits, credits - cost['credits'])
            self.assertEqual(g.player.inventory['weapon_parts'], before['weapon_parts'] - MARK_COSTS[mark]['weapon_parts'])
            self.assertAlmostEqual(g.player.weapon_damage(LASER), base * (1 + .05 * (mark - 1)))
        self.assertIsNone(g.upgrade_cost(LASER)); self.assertFalse(g.upgrade_weapon(LASER))
        self.assertEqual(weapon_title(g.player, LASER), 'Light Pulse Laser Mk V')
        self.assertEqual(g.player.weapon_damage('kinetic_cannon'), Player().weapon_damage('kinetic_cannon'))

    def test_refusals_spend_nothing(self):
        g = self.g; g.player.credits = 10**6
        before = copy.deepcopy(g.snapshot()['player'])
        self.assertFalse(g.upgrade_weapon(LASER))                       # No parts.
        self.stock(); before = copy.deepcopy(g.snapshot()['player'])
        self.assertFalse(g.upgrade_weapon('void_lance'))                # Not owned.
        self.assertFalse(g.fit_specialty(LASER, 'rapid'))               # Not Mk V.
        g.docked = False
        self.assertFalse(g.upgrade_weapon(LASER))                       # Not docked.
        self.assertEqual(g.snapshot()['player'], before)

    def test_rarer_weapons_cost_more_and_standing_discounts(self):
        g = self.g; g.player.owned_weapons |= set(WEAPONS)
        prices = [g.upgrade_cost(w)['credits'] for w in WEAPONS]
        self.assertEqual(prices, sorted(prices)); self.assertLess(prices[0], prices[-1])
        g.reputation['standings'][g.station_faction()] = 100
        self.assertLess(g.upgrade_cost(LASER)['credits'], prices[0])

    def test_specialties_change_the_numbers_they_name(self):
        p = self.g.player; plain = with_upgrade(p, LASER, 5)
        rapid, reach, cold, pierce = (with_upgrade(p, LASER, 5, k) for k in ('rapid', 'reach', 'cold', 'piercing'))
        self.assertAlmostEqual(rapid.weapon_cooldown(LASER), plain.weapon_cooldown(LASER) * .8)
        self.assertAlmostEqual(reach.weapon_range(LASER), plain.weapon_range(LASER) * 1.25)
        self.assertAlmostEqual(reach.projectile_speed(LASER), plain.projectile_speed(LASER) * 1.15)
        self.assertAlmostEqual(cold.weapon_energy_cost(LASER), plain.weapon_energy_cost(LASER) * .6)
        self.assertAlmostEqual(pierce.weapon_damage(LASER), plain.weapon_damage(LASER) * 1.08)
        self.assertEqual(p.weapon_upgrades, {})                         # Previews leave the ship alone.
        p.weapon_upgrades[LASER] = {'mark': 5, 'specialty': 'reach'}; p.selected_weapon = 0
        shot = p.fire()
        self.assertAlmostEqual(shot.life * p.projectile_speed(LASER), WEAPONS[LASER]['range'] * 1.25)

    def test_overpenetrator_hits_the_next_ship_once_each(self):
        for special, hits in (('', [1, 0]), ('piercing', [1, 1])):
            g = self.g; g.docked = False; g.state = 'flight'; g.projectiles.clear()
            g.player.weapon_upgrades = {LASER: {'mark': 5, 'specialty': special}}
            g.player.weapon_cooldowns[LASER] = 0; g.player.angle = 0; g.player.vel = Vec2(); g.player.energy = 100
            g.enemies = [Enemy('raider_scout', g.player.pos + Vec2(d, 0), 1) for d in (150, 260)]
            counts = {id(e): 0 for e in g.enemies}
            for e in g.enemies:
                e.take_damage = lambda amount, heading=None, e=e: counts.__setitem__(id(e), counts[id(e)] + 1)
            g.projectiles.append(g.player.fire())
            for _ in range(90): g.update_projectiles(1 / 60)
            self.assertEqual(list(counts.values()), hits, special)

    def test_replacing_a_specialty_asks_and_charges_again(self):
        g = self.g; self.stock(); g.player.weapon_upgrades[LASER] = {'mark': 5, 'specialty': ''}
        g.open_weapon_upgrades(); g.request_specialty(LASER, 'rapid')
        self.assertEqual(g.player.weapon_upgrades[LASER]['specialty'], 'rapid')
        fragments = g.player.inventory['alien_fragments']
        g.request_specialty(LASER, 'cold')
        self.assertEqual((g.state, g.player.weapon_upgrades[LASER]['specialty']), ('confirm', 'rapid'))
        g.confirm_action()
        self.assertEqual((g.state, g.player.weapon_upgrades[LASER]['specialty']), ('weapon_upgrades', 'cold'))
        self.assertEqual(g.player.inventory['alien_fragments'], fragments - SPECIALTY_COST['alien_fragments'])

    def test_screen_keys_and_buttons(self):
        g = self.g; self.stock()
        self.assertIn('Weapon upgrades [U]', self.buttons())
        self.press(main.pygame.K_u); self.assertEqual(g.state, 'weapon_upgrades')
        g.upgrade_choice = LASER
        self.buttons()['Upgrade to Mk II']['action']()
        self.assertEqual(g.player.weapon_upgrades[LASER]['mark'], 2)
        self.assertFalse(self.buttons()['Fit']['enabled'])
        self.press(main.pygame.K_ESCAPE); self.assertEqual(g.state, 'station')
        g.open_menu('weapon_select'); self.press(main.pygame.K_u); self.press(main.pygame.K_ESCAPE)
        self.assertEqual(g.state, 'weapon_select')
        g.player.owned_weapons |= set(WEAPONS)
        for wid in WEAPONS:
            for key in ('', *SPECIALTIES):
                g.player.weapon_upgrades[wid] = {'mark': 5, 'specialty': key}
                g.open_menu('weapon_upgrades'); g.upgrade_choice = wid; g.draw()

    def test_upgrades_survive_fitting_hulls_and_saves(self):
        g = self.g; self.stock(); g.upgrade_weapon(LASER)
        self.assertTrue(g.apply_fitting('kinetic_cannon', 'weapon', 0))
        self.assertEqual(g.player.weapon_upgrades, {LASER: {'mark': 2, 'specialty': ''}})
        g.projectiles.append(g.player.fire()); g.projectiles[-1].passes = 1
        g.projectiles[-1].passed = [Enemy('raider_scout', Vec2(), 1)]     # Mid-flight shots save too.
        self.assertTrue(g.save_game()); g.upgrade_weapon(LASER)
        g.load_game(g.save_path())
        self.assertEqual(g.player.weapon_upgrades[LASER]['mark'], 2)
        self.assertEqual(g.projectiles[-1].passes, 1)
        g.new_game(); self.assertEqual(g.player.weapon_upgrades, {})

    def test_older_saves_start_at_mark_one_and_bad_records_are_refused(self):
        g = self.g; data = copy.deepcopy(g.snapshot())
        data['version'] = 30; del data['player']['weapon_upgrades']
        self.assertEqual(g.prepare_load(data)['player'].weapon_upgrades, {})
        data['version'] = main.SAVE_VERSION
        with self.assertRaises(ValueError): g.prepare_load(data)
        for bad in ([], {'void_lance': {'mark': 2, 'specialty': ''}}, {LASER: 3}, {LASER: {'mark': 1, 'specialty': ''}},
                    {LASER: {'mark': 6, 'specialty': ''}}, {LASER: {'mark': True, 'specialty': ''}}, {LASER: {'mark': 4, 'specialty': 'rapid'}},
                    {LASER: {'mark': 5, 'specialty': 'laser'}}, {LASER: {'mark': 5, 'specialty': []}}, {LASER: {'mark': 5}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError): validate_upgrades(bad, {LASER})


if __name__ == '__main__':
    unittest.main()

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from industry import SELL_PRICES  # noqa: E402
from objects import Projectile  # noqa: E402
from traffic import (AMBUSH_LEFT, FINE, HULL_STEP, KILL_STANDING, MAX_SHIPS, PATROL_FINE, PATROL_STANDING, RESCUE_STANDING,  # noqa: E402
                     ROB_STANDING, ROLES, WANTED_JUMPS, empty_traffic, validate_traffic)
from traffic_data import HUNT_TAG, KINDS, civilian  # noqa: E402

Vec2 = main.Vec2
BEACON, OTHER = 2, 1      # Ebon Reach has no station; Delta Crown has one.
DT = 1 / 30


class TrafficTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False
        for s in g.systems: s.discovered = True
        g.player.credits = 5000; g.enemies = []

    def fly(self, seconds):
        for _ in range(round(seconds / DT)):
            self.g.player.hull = self.g.player.stats['hull_max']; self.g.update(DT)

    def jump(self, index):
        self.g.docked = False; self.g.jump_to_system(index); self.assertEqual(self.g.current_system, index)

    def ship(self, role='trader', offset=(120, 0), amount=8):
        """The only ship here, beside you, with nothing else about to happen."""
        g = self.g; g.clear_traffic(); g.traffic.update(clock=600, arrivals=600)
        ship = g.add_traffic_ship(role)
        ship.pos = g.player.pos + Vec2(offset); ship.amount = 0 if role == 'patrol' else amount
        return ship

    def ambush(self, role='trader'):
        """A trader under attack out in the open, with you beside it."""
        g = self.g; g.player.pos = Vec2(1200, 1200); g.enemies = []
        ship = self.ship(role); ship.route = [[4800, 4800, 0.0]]; ship.pos = Vec2(1700, 1200)
        self.assertTrue(g.start_ambush()); self.assertIs(g.prey(), ship)
        return ship

    def press(self, key):
        self.g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=key))

    def save_and_load(self):
        g = self.g; self.assertTrue(g.save_game('slot_1'), [n.text for n in g.notifications]); self.assertTrue(g.load_game(g.save_path('slot_1')))

    # Who flies ------------------------------------------------------------
    def test_systems_have_traffic_that_fits_them(self):
        g = self.g; roles = [s.role for s in g.traffic_ships]
        self.assertEqual((roles.count('trader'), roles.count('patrol')), (3, 1)); self.assertLessEqual(len(roles), MAX_SHIPS)
        self.assertEqual({s.faction for s in g.traffic_ships if s.role == 'patrol'}, {g.local_faction()})
        self.assertEqual(len({s.name for s in g.traffic_ships}), len(roles))
        self.jump(BEACON); self.assertLess(len(g.traffic_ships), len(roles) + 1); self.assertTrue(g.traffic_ships)
        for s in g.traffic_ships: self.assertTrue(0 <= s.pos.x <= 5600 and 0 <= s.pos.y <= 5600)

    def test_unrest_keeps_ships_away(self):
        g = self.g; real = g.system_unrest
        g.system_unrest = lambda i: (3, 'Overrun', (255, 0, 0)); self.assertEqual((g.traffic_plan()['trader'], g.traffic_plan()['miner']), (0, 0))
        g.system_unrest = real; self.assertEqual(g.traffic_plan()['trader'], 3)

    def test_a_trader_calls_at_the_station_and_leaves(self):
        g = self.g; ship = self.ship(); hub = Vec2(ship.route[0][:2]); ship.pos = hub + Vec2(150, 0); g.player.pos = Vec2(600, 600)
        self.assertIn('calling at', ship.bound); self.fly(4); self.assertGreater(ship.wait, 0); self.assertLess(ship.pos.distance_to(hub), 60); self.assertNotIn('calling', ship.bound)
        self.fly(12); self.assertGreater(ship.vel.length(), 60); ship.pos = Vec2(ship.route[0][:2]) - Vec2(ship.vel).normalize() * 40; self.fly(3); self.assertNotIn(ship, g.traffic_ships)

    def test_a_miner_drills_at_a_real_deposit_and_carries_ore_home(self):
        g = self.g; ship = self.ship('miner', amount=0); self.assertTrue(any(p.pos == Vec2(ship.site) for p in g.mining_spots()))
        ship.pos = Vec2(ship.route[0][:2]); g.player.pos = Vec2(300, 300); self.fly(1); self.assertTrue(ship.digging()); self.assertIn('Drilling', g.traffic_detail(ship))
        self.fly(31); self.assertFalse(ship.digging()); self.assertGreater(ship.amount, 0); self.assertEqual(len(ship.route), 1)

    def test_new_ships_replace_those_that_left(self):
        g = self.g; g.clear_traffic(); g.traffic.update(clock=600, arrivals=1); g.player.pos = Vec2(300, 300); self.fly(45); self.assertGreaterEqual(len(g.traffic_ships), 2)

    def test_it_leaves_the_shared_random_numbers_alone(self):
        import random
        g = self.g; g.player.pos = Vec2(300, 300); before = random.getstate()
        for _ in range(300): g.update_traffic(DT)
        g.start_traffic(); self.assertEqual(random.getstate(), before)

    # Ambushes -------------------------------------------------------------
    def test_hunters_attack_the_trader_and_saving_it_pays(self):
        g = self.g; ship = self.ambush(); hunters = g.hunters(); self.assertGreaterEqual(len(hunters), 2); self.assertGreaterEqual(g.distance_left(ship), AMBUSH_LEFT)
        self.assertTrue(all(g.enemy_target(e) is ship for e in hunters)); self.fly(6); self.assertLess(ship.hull + ship.shield, ship.hull_max + ship.shield_max)
        self.assertIn('UNDER ATTACK', g.traffic_detail(ship)); self.assertIn('under attack', g.traffic_line())
        for e in hunters: g.note_engaged(e); e.alive = False
        credits, standing = g.player.credits, g.reputation['standings'][ship.faction]; self.fly(.1)
        self.assertIsNone(g.traffic['ambush']); self.assertEqual(g.player.credits - credits, 60 + 40 * g.systems[0].difficulty)
        self.assertEqual(g.reputation['standings'][ship.faction] - standing, RESCUE_STANDING); self.assertEqual(g.statistics['rescues'], 1)

    def test_no_pay_when_you_did_not_help(self):
        g = self.g; self.ambush(); credits = g.player.credits
        for e in g.hunters(): g.patrol_kills.add(e); e.alive = False
        kills, score, loot = g.statistics['kills'], g.player.score, len(g.loot); self.fly(.1)
        self.assertEqual((g.player.credits, g.statistics['rescues'], g.statistics['kills'], g.player.score, len(g.loot)), (credits, 0, kills, score, loot))

    def test_a_lost_ship_leaves_cargo(self):
        g = self.g; ship = self.ambush(); ship.hull = 0; g.loot = []; self.fly(.05)
        self.assertNotIn(ship, g.traffic_ships); self.assertIsNone(g.traffic['ambush']); self.assertEqual(sum(i.amount for i in g.loot if i.kind == ship.good), 4)
        self.assertEqual(g.statistics['rescues'], 0); self.assertTrue(g.hunters()); g.player.pos = Vec2(5000, 5000); self.fly(.1); self.assertFalse(g.hunters())

    def test_ambushes_wait_for_a_quiet_moment(self):
        g = self.g; self.ambush(); g.traffic['ambush'] = None; self.assertFalse(g.start_ambush(), 'hunters are still here'); g.enemies = []; self.assertFalse(g.busy_skies())
        g.first_flight_active = lambda: True; self.assertFalse(g.start_ambush()); g.first_flight_active = lambda: False; self.assertTrue(g.start_ambush())

    def test_hunters_do_not_wait_for_you(self):
        g = self.g; self.ambush(); self.jump(OTHER); self.jump(0); self.assertFalse(g.hunters()); self.assertIsNone(g.traffic['ambush'])

    def test_patrols_fight_what_threatens_you(self):
        g = self.g; g.player.pos = Vec2(1200, 1200); patrol = self.ship('patrol', (150, 0)); g.spawn_enemy('raider_scout', Vec2(1500, 1200), 1, elite=False); enemy = g.enemies[-1]
        self.assertIs(g.patrol_target(patrol), enemy); before = enemy.hull + enemy.shield; self.fly(3); self.assertLess(enemy.hull + enemy.shield, before)
        enemy.hull = 1; enemy.shield = 0; kills = g.statistics['kills']; self.fly(3); self.assertFalse(enemy.alive); self.assertEqual(g.statistics['kills'], kills)

    # Hailing --------------------------------------------------------------
    def test_hail_and_buy(self):
        g = self.g; g.player.pos = Vec2(1200, 1200); ship = self.ship(amount=6); g.pois = []; self.press(main.pygame.K_e)
        self.assertEqual(g.state, 'hail'); self.assertIs(g.hail_ship, ship); g.draw(); credits, held = g.player.credits, g.player.inventory.get(ship.good, 0)
        self.assertTrue(g.buy_from_ship()); self.assertEqual(credits - g.player.credits, 6 * SELL_PRICES[ship.good]); self.assertEqual(g.player.inventory[ship.good] - held, 6)
        self.assertFalse(g.buy_from_ship()); g.back(); self.assertEqual(g.state, 'flight'); ship.pos += Vec2(900, 0); self.press(main.pygame.K_e); self.assertEqual(g.state, 'flight')

    def test_buying_respects_credits_and_hold(self):
        g = self.g; ship = self.ship(amount=10); g.player.credits = SELL_PRICES[ship.good] * 2 + 1; self.assertEqual(g.ship_offer(ship), 2)
        g.player.credits = 5000; g.player.cargo_used = g.player.stats['cargo_max'] - 3; self.assertEqual(g.ship_offer(ship), 3)
        g.reputation['standings'][ship.faction] = -60; self.assertIn('distrusts', g.hail_problem(ship)); g.hail_ship = ship; self.assertFalse(g.buy_from_ship())

    def test_a_patrol_marks_one_hidden_site(self):
        g = self.g; ship = self.ship('patrol'); hidden = [p for p in g.pois if not p.discovered and not p.boss_kind and not p.story_id]; self.assertTrue(hidden)
        g.open_hail(ship); g.draw(); self.assertTrue(g.ask_patrol()); self.assertEqual(sum(p.discovered for p in hidden), 1); g.open_hail(ship); self.assertFalse(g.ask_patrol())

    def test_a_selected_ship_comes_before_the_station(self):
        g = self.g; ship = self.ship(); self.press(main.pygame.K_e); self.assertEqual(g.state, 'station'); g.undock()
        g.select_contact(next(c for c in g.contacts() if c.kind == 'traffic')); self.press(main.pygame.K_e); self.assertEqual(g.state, 'hail'); self.assertIs(g.hail_ship, ship)

    # Piracy ---------------------------------------------------------------
    def rob(self, gives_in):
        g = self.g; g.player.pos = Vec2(1200, 1200); g.enemies = []; ship = self.ship(amount=9); g.loot = []
        g.traffic_rng.random = lambda: 0.0 if gives_in else .99
        g.open_hail(ship); g.request_robbery(); self.assertEqual(g.state, 'confirm'); g.draw(); g.confirm_action(); self.assertEqual(g.state, 'flight')
        return ship

    def test_your_shots_never_hit_traffic(self):
        g = self.g; ship = self.ship(); hull = ship.hull + ship.shield
        g.projectiles = [Projectile(ship.pos + Vec2(-20, 0), Vec2(100, 0), 50, 'player', main.WHITE, 1, 4, 'pulse_laser')]; self.fly(.3); self.assertGreaterEqual(ship.hull + ship.shield, hull)

    def test_a_ship_that_gives_in_drops_everything(self):
        g = self.g; ship = self.rob(True); self.assertEqual(sum(i.amount for i in g.loot), 9); self.assertEqual(ship.amount, 0); self.assertIn(ship, g.traffic_ships)
        self.assertEqual(g.reputation['standings'][ship.faction], ROB_STANDING); self.assertEqual(g.fine_owed(ship.faction), FINE); self.assertEqual(g.statistics['robberies'], 1)
        self.assertEqual(g.traffic_plan()['trader'], 0); self.assertFalse(g.rob_ship(ship))

    def test_a_runner_gives_up_at_half_hull(self):
        g = self.g; ship = self.rob(False); enemy = g.enemies[-1]; self.assertEqual((enemy.name, enemy.kind), (ship.name, ship.kind)); self.assertNotIn(ship, g.traffic_ships)
        self.assertEqual(g.target, ('enemy', enemy)); gap = enemy.pos.distance_to(g.player.pos); self.fly(2); self.assertGreater(enemy.pos.distance_to(g.player.pos), gap)
        self.save_and_load(); enemy = g.enemies[-1]; self.assertIn(enemy.name, g.traffic['runners']); g.loot = []; enemy.hull = enemy.hull_max * .4; self.fly(.05)
        self.assertEqual(sum(i.amount for i in g.loot), 9); self.assertFalse(g.enemies); self.assertEqual(g.traffic['runners'], {}); self.assertTrue(any(s.name == ship.name for s in g.traffic_ships))
        self.save_and_load()

    def test_a_runner_can_get_away_or_be_destroyed(self):
        g = self.g; self.rob(False); g.enemies[-1].pos = g.player.pos + Vec2(1090, 0); self.fly(.05); self.assertFalse(g.enemies); self.assertEqual(g.traffic['runners'], {})
        ship = self.rob(False); before = g.reputation['standings'][ship.faction]; kills, score = g.statistics['kills'], g.player.score
        g.enemies[-1].hull = -5; g.enemies[-1].alive = False; self.fly(.05)
        self.assertEqual(g.reputation['standings'][ship.faction] - before, KILL_STANDING); self.assertEqual((g.statistics['kills'], g.player.score), (kills, score)); self.assertEqual(sum(i.amount for i in g.loot), 4)

    def test_patrols_attack_the_wanted_until_the_fine_is_paid(self):
        g = self.g; ship = self.ship('patrol', (300, 0)); faction = ship.faction; self.fly(.1); self.assertFalse(g.enemies)
        g.make_wanted(faction, FINE); self.fly(.1); enemy = g.enemies[-1]; self.assertEqual(enemy.kind, f'patrol_{faction}'); self.assertIs(g.enemy_target(enemy), g.player); self.save_and_load()
        self.assertIn('Dock', g.fine_problem(faction)); g.docked = True; g.player.pos = g.station_pos.copy(); g.state = 'station'; g.open_reputation(); g.reputation_selection = faction; g.draw()
        self.assertTrue(any(b['label'].startswith('Pay fine') and b['enabled'] for b in g.ui_buttons)); credits = g.player.credits
        self.assertTrue(g.pay_fine(faction)); self.assertEqual(credits - g.player.credits, FINE); self.assertFalse(g.enemies); self.assertFalse(g.pay_fine(faction)); g.undock(); self.fly(.5); self.assertFalse(g.enemies)

    def test_destroying_a_patrol_costs_more(self):
        g = self.g; ship = self.ship('patrol', (300, 0)); g.make_wanted(ship.faction, FINE); self.fly(.1); g.loot = []; g.enemies[-1].alive = False; self.fly(.05)
        self.assertEqual(g.reputation['standings'][ship.faction], PATROL_STANDING); self.assertEqual(g.fine_owed(ship.faction), FINE + PATROL_FINE); self.assertFalse(g.loot)

    def test_factions_forget_after_some_jumps_or_your_loss(self):
        g = self.g; g.make_wanted('belt', FINE)
        for i in range(WANTED_JUMPS): self.assertIn('belt', g.traffic['wanted']); g.player.credits = 5000; self.jump(OTHER if g.current_system == 0 else 0)
        self.assertNotIn('belt', g.traffic['wanted']); g.make_wanted('union', FINE); g.begin_destruction(); self.assertEqual(g.traffic['wanted'], {})

    # Navigation and saves ---------------------------------------------------
    def test_contacts_map_and_approach(self):
        g = self.g; g.player.pos = Vec2(1200, 1200); ship = self.ship(offset=(500, 0)); contact = next(c for c in g.contacts() if c.kind == 'traffic'); g.navigation_filter = 'Traffic'
        self.assertEqual([c.obj for c in g.navigation_rows()], [ship]); g.choose_navigation_contact(contact); self.assertEqual(g.maneuver['mode'], 'approach'); self.save_and_load()
        self.assertEqual(g.target[0], 'traffic'); self.assertIs(g.target[1], g.traffic_ships[0]); self.assertEqual(g.maneuver['mode'], 'approach')
        g.show_map = True; g.draw(); self.press(main.pygame.K_5); self.assertFalse(any(c.kind == 'traffic' for c in g.visible_map_contacts()))

    def test_everything_survives_a_save(self):
        g = self.g; self.ambush(); g.make_wanted('helix', FINE); g.note_engaged(g.hunters()[0]); before = json.loads(json.dumps(g.traffic_record())); self.save_and_load()
        self.assertEqual(json.loads(json.dumps(g.traffic_record())), before); self.assertTrue(g.traffic['ambush']['helped']); self.fly(1)

    def test_older_saves_get_traffic(self):
        g = self.g; g.save_game('slot_1'); path = g.save_path('slot_1'); data = json.loads(path.read_text()); data['version'] = 36; del data['traffic']
        for key in ('rescues', 'robberies'): del data['statistics'][key]
        path.write_text(json.dumps(data)); self.assertTrue(g.load_game(path)); self.assertTrue(g.traffic_ships); self.assertEqual(g.statistics['rescues'], 0); self.assertEqual(g.traffic['wanted'], {})

    def test_bad_records_are_refused(self):
        g = self.g; good = json.loads(json.dumps(g.traffic_record())); validate_traffic(good, 0); self.assertEqual(validate_traffic({**empty_traffic(), 'ships': []}, 0)[1], [])
        def ship(**changes):
            bad = copy.deepcopy(good); bad['ships'][0].update(changes); return bad
        cases = [None, {}, {**good, 'extra': 1}, {**good, 'ambush': {'prey': 999, 'helped': False}}, {**good, 'wanted': {'pirates': {'until': 1, 'fine': 5}}}, {**good, 'number': 0},
                 {**good, 'wanted': {'union': {'until': WANTED_JUMPS + 1, 'fine': 5}}}, {**good, 'wanted': {'union': {'until': 1, 'fine': 0}}}, {**good, 'runners': {'x': ['gold', 1]}}, {**good, 'clock': -1},
                 {**good, 'ships': good['ships'] * 2}, ship(kind='grim_voss'), ship(good='gold'), ship(amount=-1), ship(hull=0.5, hull_max=0.1), ship(route=[[1, 2]]), ship(route='x'), ship(site=[1]), ship(pos=[9999, 0])]
        for i, bad in enumerate(cases):
            with self.subTest(i), self.assertRaises((ValueError, TypeError, KeyError)): validate_traffic(bad, 0)

    def test_kinds(self):
        self.assertEqual(len(KINDS), 9); self.assertEqual(civilian('trader_belt'), 'trader'); self.assertEqual(civilian('raider_scout'), '')
        for kind in KINDS: self.assertIn(kind, main.ENEMY_STATS); self.assertEqual(main.ENEMY_STATS[kind]['score'], 0)
        self.jump(OTHER); g = self.g; self.assertAlmostEqual(g.traffic_ships[0].hull_max, ROLES[g.traffic_ships[0].role]['hull'] * (1 + HULL_STEP * (g.systems[OTHER].difficulty - 1)))
        self.assertFalse(any(e.name.startswith(HUNT_TAG) for e in g.enemies))


if __name__ == '__main__':
    unittest.main()

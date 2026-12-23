import copy
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from objects import Loot, Projectile  # noqa: E402
from game_data import WHITE  # noqa: E402
from wingmen import (MAX_WINGMEN, RANKS, ROLES, ROSTER_JUMPS, SUPPORT_RANGE, empty_wingmen, hire_fee, new_pilot,  # noqa: E402
                     pilot_stats, rank_name, recovery_fee, validate_wingmen, wage)

Vec2 = main.Vec2


class WingmenTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        self.g.session_id = 'wingmen-test'
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def dock(self):
        g = self.g
        g.docked = True; g.player.pos = g.station_pos.copy(); g.player.vel = Vec2()
        g.open_menu('station')

    def fly(self, pos=(1500, 1500)):
        g = self.g
        g.state = 'flight'; g.docked = False
        g.player.pos = Vec2(pos); g.player.vel = Vec2()
        g.enemies, g.projectiles, g.loot, g.mines = [], [], [], []

    def hire(self, *roles):
        for i, role in enumerate(roles):
            self.g.wingmen['pilots'].append(new_pilot(f'Test Pilot{i}', role, 0))
        return self.g.wingmen['pilots']

    def step(self, seconds):
        for _ in range(int(seconds * 60)):
            self.g.update(1 / 60)

    def test_station_rosters(self):
        g = self.g
        self.assertEqual(g.wingman_roster(), [])     # Away from a station.
        self.dock()
        roster = g.wingman_roster()
        self.assertEqual(len(roster), 3)
        self.assertEqual(roster[0]['role'], 'gunner')             # Vesper-9 is Union: its own pilots come first.
        self.assertEqual(roster, g.wingman_roster())             # Stable between visits...
        self.assertTrue(all(rank_name(p['kills']) == 'Rookie' for p in roster))   # ...and rookies at difficulty 1.
        before = random.getstate()
        g.territory[g.systems[0].system_id]['owner'] = 'helix'
        self.assertEqual(g.wingman_roster()[0]['role'], 'support')
        g.territory[g.systems[0].system_id]['owner'] = 'belt'
        self.assertEqual(g.wingman_roster()[0]['role'], 'salvager')
        g.contract_board['jumps'] += ROSTER_JUMPS
        self.assertNotEqual([p['name'] for p in g.wingman_roster()], [p['name'] for p in roster])
        self.assertEqual(random.getstate(), before)
        # Hired pilots leave the list; harder stations offer veterans and aces.
        g.wingmen['pilots'].append(g.wingman_roster()[1])
        self.assertNotIn(g.wingmen['pilots'][0]['name'], [p['name'] for p in g.wingman_roster()])
        g.systems[0].difficulty = 6
        ranks = set()
        for jumps in range(0, 40 * ROSTER_JUMPS, ROSTER_JUMPS):
            g.contract_board['jumps'] = jumps
            ranks |= {rank_name(p['kills']) for p in g.wingman_roster()}
        self.assertEqual(ranks, {'Veteran', 'Ace'})

    def test_hiring_dismissing_and_station_terms(self):
        g = self.g
        self.dock()
        g.draw()
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_9, mod=0)); g.handle_events()
        self.assertEqual(g.state, 'wingmen')
        g.draw()
        roster = g.wingman_roster()
        g.reputation['standings']['union'] = 85          # Allied: 15% off the signing fee.
        price = g.wingman_hire_price(roster[0])
        self.assertEqual(price, round(hire_fee(roster[0]) * .85 + .4999))
        g.request_hire_wingman(0)
        self.assertEqual(g.state, 'confirm')
        g.confirm_action()
        self.assertEqual(g.state, 'wingmen')
        self.assertEqual(g.player.credits, 100000 - price)
        self.assertEqual(g.wingmen['pilots'], [roster[0]])
        g.hire_wingman(g.wingman_roster()[0])
        self.assertEqual(len(g.wingmen['pilots']), MAX_WINGMEN)
        self.assertIn('Dismiss one first', g.wingman_hire_problem(g.wingman_roster()[0]))
        self.assertFalse(g.hire_wingman(g.wingman_roster()[0]))
        g.draw()
        g.request_dismiss_wingman(0); g.confirm_action()
        self.assertEqual(len(g.wingmen['pilots']), 1)
        g.reputation['standings']['union'] = -50
        self.assertIn('distrusts', g.wingman_hire_problem(g.wingman_roster()[0]))
        g.reputation['standings']['union'] = 0
        g.player.credits = 10
        self.assertIn('Need', g.wingman_hire_problem(g.wingman_roster()[0]))
        g.toggle_wingman_stance()
        self.assertEqual(g.wingmen['stance'], 'defend')
        g.back()
        self.assertEqual(g.state, 'station')
        # Not offered away from a station.
        self.fly(); g.open_wingmen()
        self.assertEqual(g.state, 'flight')

    def test_wages_are_paid_per_minute_of_flight_and_unpaid_pilots_leave(self):
        g = self.g
        self.dock()
        gunner, support = self.hire('gunner', 'support')
        # Docked time and jumps are free: only time in flight is paid.
        g.update(90)
        target = next(i for i, s in enumerate(g.systems) if i and s.has_station)
        g.systems[target].discovered = True
        fare = g.jump_fare(target)
        g.jump_to_system(target)
        self.assertEqual(g.player.credits, 100000 - fare)
        g.player.recovery_timer = 999
        g.enemies = []
        g.clear_traffic(); g.traffic['clock'] = 600     # Saving a ship would pay you.
        self.step(59)
        self.assertEqual(g.wingmen['wages_paid'], 0)
        self.step(2)
        self.assertEqual(g.player.credits, 100000 - fare - wage(gunner) - wage(support))
        self.assertEqual(g.wingmen['wages_paid'], wage(gunner) + wage(support))
        g.player.credits = wage(gunner)
        self.step(60)
        self.assertEqual(g.wingmen['pilots'], [gunner])
        self.assertNotIn(support['name'], g.wing_ships)
        self.assertTrue(any('could not pay' in n.text for n in g.notifications))
        self.assertEqual(g.player.credits, 0)

    def test_orders(self):
        g = self.g
        self.fly()
        self.assertFalse(g.give_wing_order('hold'))          # Nobody to order yet.
        self.assertIn('No wingmen', g.notifications[0].text)
        gunner, support = self.hire('gunner', 'support')
        g.player.recovery_timer = 999
        self.step(0.5)
        for i in range(2):
            g.spawn_enemy('raider_scout', g.player.pos + Vec2(400, -120 + 240 * i), 1)
        for enemy in g.enemies:
            enemy.speed = 0
        near, far = g.enemies
        # Attack needs a selected hostile; the key skips it otherwise.
        self.assertFalse(g.give_wing_order('attack'))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_4, mod=0)); g.handle_events()
        self.assertEqual(g.wing_order, 'hold')
        g.cycle_wing_order(); self.assertEqual(g.wing_order, 'form_up')
        g.cycle_wing_order(); self.assertEqual(g.wing_order, 'escort')
        g.cycle_target(nearest=True)
        target = g.selected_hostile()
        self.assertIsNotNone(target)
        g.cycle_wing_order(); self.assertEqual(g.wing_order, 'attack')
        self.assertTrue(all(g.wingman_pick_target(s) is target for _, s in g.active_wingmen()))
        self.assertIn(target.name, g.wing_order_label())
        other = far if target is near else near
        for _ in range(1200):
            if not target.alive:
                break
            g.update(1 / 60)
        self.assertFalse(target.alive)
        g.update(1 / 60)
        self.assertTrue(other.alive)                          # Only the ordered target was attacked...
        self.assertEqual(other.hull, other.hull_max)
        self.assertEqual(g.wing_order, 'escort')              # ...then the wing went back to escort.
        # Form up: formation, no shots.
        g.give_wing_order('form_up')
        g.wing_shots = []
        self.step(3)
        self.assertEqual(g.wing_shots, [])
        self.assertTrue(all(s.pos.distance_to(g.formation_point(slot)) < 60 for slot, s in g.active_wingmen()))
        # Hold position: stay put while you fly away, and fight what comes in range.
        g.give_wing_order('hold')
        spots = {s.name: Vec2(s.pos) for _, s in g.active_wingmen()}
        g.enemies = []
        g.player.pos += Vec2(1600, 0)
        self.step(2)
        self.assertTrue(all(s.pos.distance_to(spots[s.name]) < 30 for _, s in g.active_wingmen()))
        ship = g.active_wingmen()[0][1]
        g.spawn_enemy('raider_scout', ship.pos + Vec2(200, 0), 1)
        g.enemies[0].speed = 0
        self.assertIs(g.wingman_pick_target(ship), g.enemies[0])
        # The Flight commands screen gives orders and returns to flight; jumping resets them.
        g.open_flight_commands(); g.draw()
        labels = [b['label'] for b in g.ui_buttons]
        self.assertIn('Form up', labels)
        g.order_from_menu('form_up')
        self.assertEqual((g.state, g.wing_order), ('flight', 'form_up'))
        g.reset_wingmen_flight()
        self.assertEqual(g.wing_order, 'escort')
        g.draw()

    def test_wingmen_fight_draw_fire_and_rank_up(self):
        g = self.g
        self.fly()
        gunner, salvager = self.hire('gunner', 'salvager')
        self.step(0.2)
        ships = dict((s.name, s) for _, s in g.active_wingmen())
        self.assertEqual(len(ships), 2)
        # Hostiles go for whichever ship is nearest.
        g.spawn_enemy('raider_scout', ships[gunner['name']].pos + Vec2(60, 0), 1)
        self.assertIs(g.enemy_target(g.enemies[0]), ships[gunner['name']])
        g.enemies[0].pos = g.player.pos + Vec2(10, 0)
        self.assertIs(g.enemy_target(g.enemies[0]), g.player)
        g.enemies = []
        g.missions.append(g.mission_factory('test_kill', 'Test', 'Kill.', 'kill', 'raider_scout', 3, {'credits': 10},
                                            g.systems[0].system_id, active=True))
        for i in range(3):
            g.spawn_enemy('raider_scout', g.player.pos + Vec2(450, -150 + 150 * i), 1)
        g.player.recovery_timer = 999                   # Keep the player out of it: this is the wing's fight.
        self.step(40)
        self.assertEqual(g.enemies, [])
        self.assertEqual(gunner['kills'] + salvager['kills'], 3)
        self.assertEqual(g.missions[-1].progress, 3)    # Their kills count as yours.
        # Hostile fire hits wingmen; at zero hull they are disabled and leave the fight.
        ship = g.active_wingmen()[1][1]
        g.projectiles.append(Projectile(Vec2(ship.pos), Vec2(), 10, 'enemy', WHITE, 1.0, 4, 'pulse_laser'))
        g.update_wingmen(0)
        self.assertLess(salvager['shield'], pilot_stats(salvager)['shield_max'])
        self.assertEqual(g.projectiles, [])
        g.projectiles.append(Projectile(Vec2(ship.pos), Vec2(), 9999, 'enemy', WHITE, 1.0, 4, 'pulse_laser'))
        g.update_wingmen(0)
        self.assertTrue(salvager['down'])
        self.assertEqual([s.name for _, s in g.active_wingmen()], [gunner['name']])
        # Twelve kills make a veteran: more hull at once and a higher wage.
        gunner['kills'] = RANKS[1][0] - 1
        old_wage, old_hull = wage(gunner), gunner['hull']
        g.spawn_enemy('raider_scout', g.player.pos + Vec2(300, 0), 1)
        g.enemies[0].hull = 1; g.enemies[0].shield = 0
        for _ in range(600):
            if not g.enemies:
                break
            g.update(1 / 60)
        self.assertEqual(rank_name(gunner['kills']), 'Veteran')
        self.assertGreater(wage(gunner), old_wage)
        self.assertGreater(gunner['hull'], old_hull)
        self.assertTrue(any('promoted to Veteran' in n.text for n in g.notifications))
        # Docking repairs the wing; a disabled pilot costs a recovery fee, or waits if you cannot pay.
        gunner['hull'] = 5.0
        g.player.credits = 10
        self.dock(); g.wingmen_docked()
        self.assertEqual(gunner['hull'], pilot_stats(gunner)['hull_max'])
        self.assertTrue(salvager['down'])
        g.player.credits = 1000
        g.wingmen_docked()
        self.assertFalse(salvager['down'])
        self.assertEqual(g.player.credits, 1000 - recovery_fee(salvager))
        self.assertEqual(salvager['hull'], pilot_stats(salvager)['hull_max'])

    def test_stance_support_and_salvage(self):
        g = self.g
        self.fly()
        support, salvager = self.hire('support', 'salvager')
        self.step(0.5)
        g.spawn_enemy('raider_scout', g.player.pos + Vec2(560, 0), 1)
        g.enemies[0].speed = 0
        g.wingmen['stance'] = 'defend'
        self.assertTrue(all(g.wingman_pick_target(s) is None for _, s in g.active_wingmen()))
        g.wingmen['stance'] = 'engage'
        self.assertTrue(all(g.wingman_pick_target(s) is g.enemies[0] for _, s in g.active_wingmen()))
        g.enemies = []
        # Support recharges your shields while close.
        g.player.shield = 0; g.player.time_since_hit = 0
        self.step(1)
        self.assertGreater(g.player.shield, 2)
        g.wing_ships[support['name']].pos = g.player.pos + Vec2(SUPPORT_RANGE + 400, 0)
        g.player.shield = 0
        g.update_wingmen(1)
        self.assertEqual(g.player.shield, 0)
        # The salvager tows loot near it over to you.
        ship = g.wing_ships[salvager['name']]
        g.loot = [Loot('scrap', 1, ship.pos + Vec2(100, 0))]
        start = g.loot[0].pos.distance_to(g.player.pos)
        g.update_wingmen(0.5)
        g.loot[0].update(0.5, g.player.pos, False)
        self.assertLess(g.loot[0].pos.distance_to(g.player.pos), start)
        g.draw()

    def test_saves(self):
        g = self.g
        self.dock()
        pilots = self.hire('gunner', 'salvager')
        pilots[1].update(down=True, hull=0.0, shield=0.0)
        pilots[0]['kills'] = 20
        g.wingmen['stance'] = 'defend'
        expected = copy.deepcopy(g.wingmen)
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(g.wingmen, empty_wingmen())
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(g.wingmen, expected)
        data = copy.deepcopy(g.snapshot())
        data['version'] = 24; del data['wingmen']
        self.assertEqual(g.prepare_load(data)['wingmen'], empty_wingmen())
        good = g.snapshot()['wingmen']
        bad = [None, {}, dict(good, stance='charge'), dict(good, wages_paid=-1),
               dict(good, pilots=good['pilots'] * 2)]
        for change in ({'role': 'pirate'}, {'name': ''}, {'kills': -1}, {'kills': 1.5}, {'hull': 9999.0},
                       {'hull': 10.0}, {'down': 'no'}, {'shield': float('nan')}, {'extra': 1}):
            pilot = dict(good['pilots'][1], **change)
            bad.append(dict(good, pilots=[good['pilots'][0], pilot]))
        bad.append(dict(good, pilots=[good['pilots'][0], dict(good['pilots'][0])]))   # Same name twice.
        for raw in bad:
            with self.assertRaises((ValueError, TypeError, KeyError)):
                validate_wingmen(copy.deepcopy(raw))
        data = copy.deepcopy(g.snapshot()); del data['wingmen']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)

    def test_roles_are_distinct(self):
        self.assertEqual({r['faction'] for r in ROLES.values()}, {'union', 'helix', 'belt'})
        damage = {k: pilot_stats(new_pilot('A B', k, 0))['damage'] / v['cooldown'] for k, v in ROLES.items()}
        self.assertEqual(max(damage, key=damage.get), 'gunner')
        ace = new_pilot('A B', 'gunner', 2)
        self.assertEqual(rank_name(ace['kills']), 'Ace')
        self.assertEqual(ace['hull'], pilot_stats(ace)['hull_max'])
        self.assertGreater(hire_fee(ace), hire_fee(new_pilot('A B', 'gunner', 0)))


if __name__ == '__main__':
    unittest.main()

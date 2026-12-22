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
from hazards import Rock  # noqa: E402
from objects import Loot  # noqa: E402
from wing_tactics import GUARD_LEAVE, rock_ahead  # noqa: E402
from wingmen import new_pilot, pilot_stats  # noqa: E402

Vec2 = main.Vec2


class WingTacticsTests(unittest.TestCase):
    def setUp(self):
        random.seed(5)
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.addCleanup(main.pygame.quit)
        g.settings['autosave'] = False
        g.state, g.docked = 'flight', False
        g.player.pos, g.player.vel = Vec2(1500, 1500), Vec2()
        g.player.credits, g.player.recovery_timer = 5000, 999
        g.enemies, g.projectiles, g.loot, g.mines = [], [], [], []

    def hire(self, *roles):
        g = self.g
        g.wingmen['pilots'] = [new_pilot(f'Pilot{i} Test', role, 0) for i, role in enumerate(roles)]
        g.reset_wingmen_flight()
        return [ship for _, ship in g.active_wingmen()]

    def enemy(self, kind, offset, still=True):
        g = self.g
        g.spawn_enemy(kind, g.player.pos + Vec2(offset), 1, elite=False)
        enemy = g.enemies[-1]
        if still:
            enemy.speed = 0
        return enemy

    def step(self, seconds):
        for _ in range(round(seconds * 60)):
            self.g.update(1 / 60)

    def ward(self, pos):
        self.g.wing_ward = lambda under_attack=False: ('the test site', Vec2(pos))

    def test_targets(self):
        g = self.g
        ship, other = self.hire('gunner', 'support')
        near, far = self.enemy('raider_scout', (300, 0)), self.enemy('raider_scout', (420, 0))
        pick = lambda: g.wingman_pick_target(ship)
        self.assertIs(pick(), near)
        ship.target = far                               # They finish the target they are on...
        self.assertIs(pick(), far)
        ship.target = None
        far.hull = far.hull_max * .1                    # ...and finish off the badly damaged.
        self.assertIs(pick(), far)
        far.hull = far.hull_max
        other.target = far
        far.pos = near.pos + Vec2(60, 0)                # Two ships on one target.
        self.assertIs(pick(), far)
        tender = self.enemy('drone_tender', (640, 0))   # The repair ship first.
        self.assertIs(pick(), tender)
        g.enemies = [tender]
        tender.pos = g.player.pos + Vec2(800, 0)        # They go a little past the stance's reach for it, not far.
        self.assertIs(pick(), tender)
        tender.pos = g.player.pos + Vec2(900, 0)
        self.assertIsNone(pick())

    def test_badly_hurt_wingmen_fall_back_until_their_shields_are_up(self):
        g = self.g
        ship, = self.hire('gunner')
        enemy = self.enemy('raider_gunship', (420, 0))
        enemy.cooldown = 999
        self.step(1)
        self.assertEqual(g.wing_state_text(ship.name), '')
        ship.pilot.update(hull=30.0, shield=0.0); ship.time_since_hit = 0
        enemy.hull = enemy.hull_max = 9999
        for _ in range(240):
            enemy.cooldown = 999
            g.update(1 / 60)
        self.assertEqual(g.wing_state_text(ship.name), 'retreating')
        self.assertLess(ship.pos.x, g.player.pos.x - 80)       # You are between it and the hostile.
        g.draw()
        ship.pilot['shield'] = pilot_stats(ship.pilot)['shield_max'] * .9
        g.update(1 / 60)
        self.assertEqual(g.wing_state_text(ship.name), '')
        # Hold position means hold.
        ship.pilot.update(hull=30.0, shield=0.0)
        g.give_wing_order('hold'); g.update(1 / 60)
        self.assertFalse(ship.falling_back)

    def test_guard_order(self):
        g = self.g
        ship, other = self.hire('gunner', 'support')
        self.assertFalse(g.give_wing_order('guard'))
        self.assertIn('Nothing to guard', g.notifications[0].text)
        site = g.player.pos + Vec2(800, 0)
        self.ward(site)
        self.assertTrue(g.give_wing_order('guard'))
        self.step(6)
        self.assertTrue(all(s.pos.distance_to(site) < 200 for s in (ship, other)))
        self.assertEqual(g.wing_state_text(ship.name), 'guarding')
        attacker = self.enemy('raider_scout', (1300, 0))
        self.assertIs(g.wingman_pick_target(ship), attacker)
        g.enemies = []
        g.player.pos = site - Vec2(GUARD_LEAVE + 20, 0)        # They come with you when you leave.
        g.update(1 / 60)
        self.assertEqual(g.wing_order, 'escort')
        self.assertFalse(g.give_wing_order('guard'))
        self.assertIn('Too far', g.order_problem('guard'))

    def test_escorts_cover_something_under_attack_nearby(self):
        g = self.g
        ship, _ = self.hire('gunner', 'gunner')
        attacker = self.enemy('raider_scout', (1300, 0))
        self.assertIsNone(g.wingman_pick_target(ship))
        self.ward(g.player.pos + Vec2(850, 0))
        self.assertIs(g.wingman_pick_target(ship), attacker)
        self.step(12)
        self.assertFalse(attacker.alive)
        attacker = self.enemy('raider_scout', (1300, 0))
        self.ward(g.player.pos + Vec2(1000, 0))
        self.assertIsNone(g.wingman_pick_target(ship))

    def test_real_things_to_guard(self):
        g = self.g
        self.assertIsNone(g.wing_ward())
        terms = {'state': 'moving', 'pos': [1600, 1500]}
        g.active_freighter = lambda: (None, terms)
        self.assertEqual(g.wing_ward(), ('the freighter', Vec2(1600, 1500)))
        terms['state'] = 'waiting'
        self.assertIsNone(g.wing_ward())
        del g.active_freighter
        g.outpost_here = lambda: {'pos': [1700, 1500], 'raid': None}
        self.assertEqual(g.wing_ward()[0], 'your outpost')
        self.assertIsNone(g.wing_ward(under_attack=True))
        g.outpost_here = lambda: {'pos': [1700, 1500], 'raid': {'active': True}}
        self.assertEqual(g.wing_ward(under_attack=True)[1], Vec2(1700, 1500))

    def test_rocks(self):
        g = self.g
        ship, = self.hire('gunner')
        ship.pos = g.player.pos.copy()
        rock = Rock(ship.pos + Vec2(200, 0), 60, 0, 0, ship.pos + Vec2(200, 0))
        g.rocks = lambda: [rock]
        enemy = self.enemy('raider_scout', (400, 0))
        self.assertIs(rock_ahead(ship.pos, enemy.pos, [rock], 4), rock)
        self.assertIsNone(rock_ahead(ship.pos, ship.pos + Vec2(0, 400), [rock], 4))
        self.assertIsNone(rock_ahead(ship.pos, ship.pos + Vec2(100, 0), [rock], 4))
        self.assertIsNone(g.wing_aim(ship, enemy, pilot_stats(ship.pilot), 0))      # No shot through the rock...
        beside = g.steer_clear(ship, enemy.pos)                                      # ...so they go round it.
        self.assertGreater(beside.distance_to(rock.pos), rock.radius + 34)
        self.assertIsNone(rock_ahead(ship.pos, beside, [rock], 0))
        for _ in range(900):
            g.update_wingmen(1 / 60)
            self.assertGreater(ship.pos.distance_to(rock.pos), rock.radius)
            if not enemy.alive:
                break
        self.assertFalse(enemy.alive)

    def test_they_get_behind_a_sentinel_aegis(self):
        g = self.g
        ship, = self.hire('gunner')
        aegis = self.enemy('sentinel_aegis', (300, 0))
        aegis.angle = 180
        for _ in range(420):
            g.update_wingmen(1 / 60)
        self.assertGreater(ship.pos.x, aegis.pos.x)

    def test_support_recharges_the_other_wingman_after_you(self):
        g = self.g
        support, gunner = self.hire('support', 'gunner')
        gunner.pilot['shield'], gunner.time_since_hit = 0.0, -99
        g.player.shield = 0
        g.update_wingmen(1)
        self.assertEqual(gunner.pilot['shield'], 0)
        g.player.shield = g.player.stats['shield_max']
        g.update_wingmen(1)
        self.assertEqual(gunner.pilot['shield'], 4)

    def test_salvagers_fetch_loot_between_fights(self):
        g = self.g
        ship, = self.hire('salvager')
        g.loot = [Loot('scrap', 1, g.player.pos + Vec2(650, 0))]
        g.update_wingmen(1 / 60)
        self.assertEqual(g.wing_state_text(ship.name), 'fetching')
        self.step(16)
        self.assertEqual(g.loot, [])                    # Towed to you and picked up.
        g.loot = [Loot('scrap', 1, g.player.pos + Vec2(650, 0))]
        self.enemy('raider_scout', (640, 0))
        g.update_wingmen(1 / 60)
        self.assertEqual(g.wing_state_text(ship.name), '')


if __name__ == '__main__':
    unittest.main()

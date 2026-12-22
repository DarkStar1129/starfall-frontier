import json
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
from game_data import ASSET_DIR, ENEMY_STATS  # noqa: E402
from hostile_roles import (AEGIS, AEGIS_PASS, CLOAK_TIME, ROLE_LOOT_BONUS, ROLE_STATS, ROLE_TIPS, SAME_LIMIT, SIPHON_FLOOR, SIPHON_RANGE,  # noqa: E402
                           SIPHONER, STALKER, STRIKE_TIME, TENDER, specialist_for, vary_site)
from objects import Projectile  # noqa: E402
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class HostileRoleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.docked = False; g.state = 'flight'
        g.enemies = []; g.player.pos = Vec2(1200, 1200)

    def add(self, kind, offset):
        self.g.enemies.append(Enemy(kind, self.g.player.pos + Vec2(offset), 1)); return self.g.enemies[-1]

    def run_for(self, seconds):
        for _ in range(round(seconds / DT)):
            self.g.player.hull = self.g.player.hull_max if hasattr(self.g.player, 'hull_max') else self.g.player.stats['hull_max']
            self.g.update_roles(DT); self.g.update_hostiles(DT)

    def test_every_specialist_has_art_a_tip_and_a_family(self):
        self.assertEqual(set(ROLE_STATS), set(ROLE_TIPS))
        for kind, data in ROLE_STATS.items():
            self.assertIn(kind, ENEMY_STATS); self.assertTrue((Path(ASSET_DIR) / 'enemies' / data['sprite']).is_file())
            self.assertEqual(specialist_for(kind), kind)
        self.assertIsNone(specialist_for('grim_voss'))

    def test_stalker_cloaks_holds_fire_then_strikes(self):
        g = self.g; e = self.add(STALKER, (500, 0)); e.special_cd = CLOAK_TIME; e.cooldown = 0
        self.run_for(CLOAK_TIME - .5); self.assertTrue(e.cloaked); self.assertEqual(g.projectiles, [])
        self.assertFalse(any(c.obj is e for c in g.contacts()))
        self.run_for(3); self.assertFalse(e.cloaked); self.assertTrue(g.projectiles); self.assertTrue(any(c.obj is e for c in g.contacts()))
        self.run_for(STRIKE_TIME); self.assertTrue(e.cloaked)

    def test_scans_and_hits_break_the_cloak(self):
        g = self.g; near, far = self.add(STALKER, (400, 0)), self.add(STALKER, (400, 0))
        far.pos.x += 5000; near.special_cd = far.special_cd = 5; g.player.scan_cooldown = 0; g.scan()
        self.assertFalse(near.cloaked); self.assertTrue(far.cloaked)
        far.take_damage(1); self.assertFalse(far.cloaked)

    def test_distant_stalker_is_in_plain_sight(self):
        e = self.add(STALKER, (1300, 0)); e.special_cd = 5; self.run_for(.1); self.assertFalse(e.cloaked)

    def test_cloaked_target_is_selected_again_when_it_shows(self):
        g = self.g; e = self.add(STALKER, (400, 0)); e.special_cd = 0; g.target = ('enemy', e); self.assertIsNotNone(g.selected_contact())
        e.special_cd = 1; g.update_roles(DT); g.update_navigation(); self.assertIsNone(g.target); self.assertIsNone(g.target_record())
        e.special_cd = 0; g.update_roles(DT); self.assertIs(g.target[1], e)

    def test_ships_held_at_the_edge_stop_moving_outwards(self):
        g = self.g; g.player.pos = Vec2(5450, 3000); e = self.add('raider_gunship', (0, 0)); e.pos = Vec2(5558, 3000); e.vel = Vec2(300, 40)
        self.run_for(DT); self.assertEqual((e.pos.x, e.vel.x), (5560, 0)); self.assertNotEqual(e.vel.y, 0)

    def test_stalker_hides_behind_a_rock(self):
        g = self.g; g.current_system = 1; g.generate_system_contents(g.systems[1]); g.enemies = []; g.rocks()
        rock = g.rock_field[0]; g.player.pos = rock.base + Vec2(-350, 0); g.rocks()
        e = self.add(STALKER, (0, 0)); e.pos = rock.pos + Vec2(120, 60)
        point = g.cover_point(e); self.assertLess(point.distance_to(e.pos), 500)
        self.assertTrue(any(r.pos.distance_to(point) < r.radius + 51 and r.pos.distance_to(g.player.pos) < point.distance_to(g.player.pos) for r in g.rocks()))

    def test_tender_repairs_others_but_not_bosses_or_tenders(self):
        g = self.g; tender = self.add(TENDER, (700, 0)); hurt, other, boss = self.add('mining_drone', (600, 0)), self.add(TENDER, (650, 50)), self.add('excavator_prime', (650, -50))
        for e in (hurt, other, boss): e.hull *= .5
        before = [e.hull for e in (hurt, other, boss)]; g.update_tender(tender, 1.0)
        self.assertAlmostEqual(hurt.hull, before[0] + hurt.hull_max * .05); self.assertEqual([other.hull, boss.hull], before[1:])
        hurt.hull = hurt.hull_max; self.assertIsNone(g.repair_target(tender))

    def test_siphoner_drains_energy_only_up_close(self):
        g = self.g; e = self.add(SIPHONER, (SIPHON_RANGE - 20, 0)); e.shield = 0; full = g.player.energy
        g.update_roles(.5); self.assertAlmostEqual(g.player.energy, full - 10); self.assertAlmostEqual(e.shield, 5)
        e.pos.x += 100; g.update_roles(.5); self.assertAlmostEqual(g.player.energy, full - 10)
        e.pos.x -= 100; floor = g.player.stats['energy_max'] * SIPHON_FLOOR
        g.player.energy = floor + 1; g.update_roles(1); self.assertAlmostEqual(g.player.energy, floor)
        g.player.energy = 1; g.update_roles(1); self.assertEqual(g.player.energy, 1)

    def test_aegis_blocks_the_front_and_turns_slowly(self):
        g = self.g; e = self.add(AEGIS, (300, 0)); e.angle = 180; e.shield = 0
        def shoot(origin):
            hull = e.hull; way = (e.pos - (e.pos + Vec2(origin))).normalize()
            g.projectiles = [Projectile(Vec2(e.pos) - way * 5, way * 500, 20, 'player', (9, 9, 9), 2, 4, 'pulse_laser')]; g.hit_hostile(g.projectiles[0]); return hull - e.hull
        self.assertAlmostEqual(shoot((-100, 0)), 20 * AEGIS_PASS); self.assertAlmostEqual(shoot((100, 0)), 20); self.assertAlmostEqual(shoot((0, 100)), 20)
        g.player.pos = e.pos + Vec2(300, 0); e.cooldown = 0; g.projectiles = []
        self.run_for(1); self.assertGreater(abs(e.angle), 140); self.assertEqual(g.projectiles, [])
        self.run_for(6); self.assertTrue(g.projectiles)

    def test_patrols_swap_some_ships_only_beyond_the_starting_systems(self):
        g = self.g; pos = [Vec2(i * 37, i * 11) for i in range(300)]
        self.assertEqual({g.vary_patrol('raider_scout', p) for p in pos}, {'raider_scout'})
        g.current_system = 9; state = random.getstate(); got = [g.vary_patrol('raider_scout', p) for p in pos]
        self.assertEqual(random.getstate(), state); self.assertTrue(30 < got.count(STALKER) < 90); self.assertEqual(got, [g.vary_patrol('raider_scout', p) for p in pos])
        g.enemies = [Enemy(STALKER, Vec2(), 1) for _ in range(SAME_LIMIT)]; self.assertEqual({g.vary_patrol('raider_scout', p) for p in pos}, {'raider_scout'})

    def test_sites_swap_one_ship_and_never_a_boss(self):
        plans = [vary_site(['grim_voss', 'raider_scout', 'raider_scout'], 3, i) for i in range(60)]
        self.assertTrue(all(len(p) == 3 and p[0] == 'grim_voss' and p.count(STALKER) <= 1 for p in plans)); self.assertTrue(any(STALKER in p for p in plans))
        self.assertTrue(all(vary_site(['raider_scout'] * 3, 1, i) == ['raider_scout'] * 3 for i in range(60)))
        self.assertFalse(any(m.target in ROLE_STATS for m in self.g.missions))

    def test_specialists_drop_more_loot(self):
        g = self.g; seen = []; g.spawn_loot_bundle = lambda pos, table, threat, bonus=0: seen.append(bonus)
        for kind in (AEGIS, 'sentinel_probe'):
            g.enemies = []; self.add(kind, (300, 0)).alive = False; g.resolve_destroyed_hostiles()
        self.assertEqual(seen, [ROLE_LOOT_BONUS, 0])

    def test_specialists_draw_and_survive_saving(self):
        g = self.g
        for i, kind in enumerate(ROLE_STATS): self.add(kind, (200 + 40 * i, 100 * i - 150))
        g.enemies[0].special_cd = 3; self.add('mining_drone', (300, 50)).hull = 20
        g.update_roles(DT); g.draw(); state = [(e.kind, e.cloaked) for e in g.enemies]
        self.assertTrue(g.save_game()); g.enemies = []; self.assertTrue(g.load_game())
        self.assertEqual([(e.kind, e.cloaked) for e in g.enemies], state); g.update(DT); g.draw()

    def test_saves_from_format_31_still_load(self):
        g = self.g; self.add('raider_scout', (300, 0)); self.assertTrue(g.save_game())
        data = json.loads(g.save_path().read_text()); data['version'] = 31; g.save_path().write_text(json.dumps(data)); g.enemies = []
        self.assertTrue(g.load_game()); self.assertEqual([e.kind for e in g.enemies], ['raider_scout'])


if __name__ == '__main__':
    unittest.main()

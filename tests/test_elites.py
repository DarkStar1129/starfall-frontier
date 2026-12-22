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
from achievements import ACHIEVEMENTS  # noqa: E402
from elites import (BLAST_DAMAGE, BLAST_RADIUS, ELITE_LOOT_BONUS, ELITE_SCORE, ELITE_TOUGHNESS, ELITE_TRAITS,  # noqa: E402
                    REGEN_DELAY, apply_trait, elite_bounty, elite_chance)
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2


class FixedRng:
    def __init__(self, roll, trait):
        self.roll, self.trait = roll, trait

    def random(self):
        return self.roll

    def choice(self, options):
        return self.trait if self.trait in options else options[0]


class EliteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        g = self.g
        g.enemies = []
        self.wild = next(i for i, s in enumerate(g.systems) if s.difficulty >= 3)

    def elite(self, trait, pos=None):
        g = self.g
        g.current_system = self.wild
        enemy = Enemy('raider_gunship', pos or g.player.pos + Vec2(600, 0), 2)
        g.roll_elite(enemy, FixedRng(0.0, trait))
        g.enemies.append(enemy)
        return enemy

    def test_who_becomes_elite(self):
        g = self.g
        self.assertEqual((elite_chance(1), elite_chance(2), elite_chance(4)), (0.0, 0.05, 0.1))
        g.current_system = 0                       # Starting systems: never.
        plain = Enemy('raider_gunship', Vec2(), 2)
        g.roll_elite(plain, FixedRng(0.0, 'armored'))
        self.assertEqual(plain.elite, '')
        g.current_system = self.wild
        g.roll_elite(plain, FixedRng(0.99, 'armored'))
        self.assertEqual(plain.elite, '')
        enemy = self.elite('swift')
        base = Enemy('raider_gunship', Vec2(), 2)
        self.assertEqual((enemy.elite, enemy.name), ('swift', 'Swift Raider Gunship'))
        self.assertAlmostEqual(enemy.hull_max, base.hull_max * ELITE_TOUGHNESS)
        self.assertEqual(enemy.score, int(base.score * ELITE_SCORE))
        self.assertAlmostEqual(enemy.speed, base.speed * 1.4)
        self.assertIn('Elite hostile on scanners: Swift Raider Gunship', g.notifications[0].text)
        # One at a time, and never a boss.
        second = Enemy('raider_scout', Vec2(), 2)
        g.roll_elite(second, FixedRng(0.0, 'armored')); self.assertEqual(second.elite, '')
        g.enemies = []
        boss = Enemy('raider_warlord' if 'raider_warlord' in main.ENEMY_STATS else
                     next(k for k, v in main.ENEMY_STATS.items() if v.get('boss')), Vec2(), 3)
        g.roll_elite(boss, FixedRng(0.0, 'armored')); self.assertEqual(boss.elite, '')
        # Offensive waves are never elite.
        g.spawn_enemy('raider_scout', Vec2(500, 500), 3, elite=False)
        self.assertEqual(g.enemies[-1].elite, '')
        # Each trait.
        for trait in ELITE_TRAITS:
            made = apply_trait(Enemy('raider_gunship', Vec2(), 2), trait)
            self.assertTrue(made.name.startswith(ELITE_TRAITS[trait][0] + ' '))
        armored = apply_trait(Enemy('raider_gunship', Vec2(), 2), 'armored')
        self.assertAlmostEqual(armored.hull_max, base.hull_max * ELITE_TOUGHNESS * 2)
        deadeye = apply_trait(Enemy('raider_gunship', Vec2(), 2), 'deadeye')
        self.assertAlmostEqual(deadeye.damage_mult, base.damage_mult * 1.4)
        self.assertAlmostEqual(deadeye.fire_range, base.fire_range * 1.2)

    def test_spawning_in_play(self):
        g = self.g
        g.current_system = self.wild
        made = 0
        for _ in range(400):
            g.enemies = []
            g.spawn_enemy('raider_scout', Vec2(800, 800), 3)
            made += bool(g.enemies[0].elite)
        self.assertTrue(10 < made < 120, made)       # About 7.5% at difficulty 3.

    def test_regenerating_and_volatile(self):
        g = self.g
        enemy = self.elite('regenerating', g.player.pos + Vec2(3000, 0))
        enemy.hull = enemy.hull_max / 2
        enemy.take_damage(0)
        for _ in range(int(REGEN_DELAY * 60) - 30):
            g.update_elites(1 / 60)
            enemy.hit_flash = max(0, enemy.hit_flash - 1 / 60)
        self.assertEqual(enemy.hull, enemy.hull_max / 2)          # Not yet.
        for _ in range(120):
            g.update_elites(1 / 60)
        self.assertGreater(enemy.hull, enemy.hull_max / 2)
        healed = enemy.hull
        enemy.shield = 0
        enemy.take_damage(1)
        g.update_elites(1 / 60)
        self.assertEqual(enemy.hull, healed - 1 + 0)
        g.enemies = []
        g.update_elites(1 / 60)
        self.assertEqual(g.elite_calm, {})
        # A volatile elite explodes on death.
        g.player.shield = 0; g.player.hull = 100
        bomb = self.elite('volatile', g.player.pos + Vec2(BLAST_RADIUS - 20, 0))
        bomb.take_damage(10**6)
        g.update(1 / 60)
        self.assertLess(g.player.hull, 100)
        self.assertGreaterEqual(g.player.hull, 100 - BLAST_DAMAGE - 5)
        hull = g.player.hull
        far = self.elite('volatile', g.player.pos + Vec2(BLAST_RADIUS + 200, 0))
        far.take_damage(10**6)
        g.update(1 / 60)
        self.assertAlmostEqual(g.player.hull, hull, delta=2)

    def test_destroying_an_elite_pays_a_bounty(self):
        g = self.g
        g.session_active = True
        enemy = self.elite('armored', g.player.pos + Vec2(900, 0))
        credits, research = g.player.credits, g.player.inventory.get('research_data', 0)
        g.loot = []
        enemy.take_damage(10**6)
        g.update(1 / 60)
        bounty = elite_bounty(g.systems[self.wild].difficulty)
        self.assertEqual(g.player.credits, credits + bounty['credits'])
        self.assertEqual(g.player.inventory['research_data'], research + bounty['research_data'])
        self.assertEqual((g.statistics['elites'], g.statistics['kills']), (1, 1))
        self.assertGreaterEqual(len(g.loot), 2 + ELITE_LOOT_BONUS)
        self.assertTrue(any('Elite Armored Raider Gunship destroyed: bounty' in n.text for n in g.notifications))
        self.assertEqual(g.achievement_progress('elite_hunter'), (1, 10))
        self.assertIn('elite_hunter', ACHIEVEMENTS)
        # Ordinary kills pay nothing extra.
        plain = Enemy('raider_scout', g.player.pos + Vec2(900, 0), 2)
        g.enemies.append(plain)
        credits = g.player.credits
        plain.take_damage(10**6)
        g.update(1 / 60)
        self.assertEqual(g.player.credits, credits)
        self.assertEqual(g.statistics['elites'], 1)

    def test_marks_on_screen(self):
        g = self.g
        enemy = self.elite('deadeye', g.player.pos + Vec2(200, 0))
        g.state = 'flight'
        g.draw()
        contacts = [c for c in g.contacts() if c.kind == 'enemy']
        self.assertTrue(contacts[0].detail.startswith('Elite / '))
        self.assertEqual(enemy.name, 'Deadeye Raider Gunship')
        g.stats_tab = 'campaign'; g.session_active = True
        g.open_menu('statistics'); g.draw_interface()

    def test_saves(self):
        g = self.g
        g.enemies = []
        enemy = apply_trait(Enemy('raider_gunship', g.player.pos + Vec2(600, 0), 2), 'armored')
        g.enemies.append(enemy)
        g.statistics['elites'] = 3
        hull = enemy.hull_max
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(g.statistics['elites'], 0)
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        loaded = [e for e in g.enemies if e.elite]
        self.assertEqual(len(loaded), 1)
        self.assertEqual((loaded[0].elite, loaded[0].name, loaded[0].hull_max), ('armored', 'Armored Raider Gunship', hull))
        self.assertEqual(g.statistics['elites'], 3)
        # Format 27: no elite fields, no elite statistic.
        data = copy.deepcopy(g.snapshot())
        data['version'] = 27
        del data['statistics']['elites']
        for state in data['system_states'].values():
            for record in state['enemies']:
                del record['elite']
        prepared = g.prepare_load(data)
        self.assertEqual(prepared['statistics']['elites'], 0)
        self.assertTrue(all(e.elite == '' for e in prepared['entities']['enemies']))
        # Format 28 requires them, and checks them.
        data = copy.deepcopy(g.snapshot())
        sid = g.systems[g.current_system].system_id
        record = next(r for r in data['system_states'][sid]['enemies'] if r['elite'])
        for change in ({'elite': 'golden'}, {'elite': 3}):
            bad = copy.deepcopy(data)
            next(r for r in bad['system_states'][sid]['enemies'] if r['elite']).update(change)
            with self.assertRaises((ValueError, TypeError, KeyError)):
                g.prepare_load(bad)
        bad = copy.deepcopy(data)
        del next(r for r in bad['system_states'][sid]['enemies'] if r['elite'])['elite']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(bad)
        bad = copy.deepcopy(data); del bad['statistics']['elites']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(bad)
        self.assertTrue(record['elite'])


if __name__ == '__main__':
    unittest.main()

import copy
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
from combat_log import (FIGHTS_PER_PAGE, MAX_FIGHTS, MAX_WINGMEN_KEPT, blank, empty_combat_stats, short,  # noqa: E402
                        validate_combat_stats, PILOT_KEYS)
from flight_loop import PIERCE_KEEP  # noqa: E402
from game_data import ENEMY_STATS, SHIP_HULLS, WEAPONS, WHITE  # noqa: E402
from objects import Mine, Projectile  # noqa: E402
from wingmen import new_pilot  # noqa: E402

Vec2 = main.Vec2


class CombatLogTests(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.addCleanup(main.pygame.quit)
        g.settings['autosave'] = False
        g.state, g.docked = 'flight', False
        g.player.pos, g.player.vel = Vec2(1500, 1500), Vec2()
        g.enemies, g.projectiles, g.loot, g.mines = [], [], [], []

    @property
    def stats(self):
        return self.g.combat_stats

    def enemy(self, kind='raider_scout', offset=(300, 0)):
        g = self.g
        g.spawn_enemy(kind, g.player.pos + Vec2(offset), 1, elite=False)
        g.enemies[-1].speed = 0
        g.enemies[-1].cooldown = 999
        return g.enemies[-1]

    def shoot(self, enemy, damage, weapon='pulse_laser', **extra):
        """One shot of yours, already touching the hostile."""
        shot = Projectile(Vec2(enemy.pos), Vec2(1, 0), damage, 'player', WHITE, 1, 4, weapon, **extra)
        self.g.log_shot(shot)
        self.g.projectiles.append(shot)
        self.g.update_projectiles(0)
        return shot

    def step(self, seconds):
        for _ in range(round(seconds * 60)):
            self.g.update(1 / 60)

    def test_weapons_count_what_the_target_lost(self):
        g = self.g; enemy = self.enemy()
        enemy.hull, enemy.shield = 40, 10
        self.shoot(enemy, 20)
        self.shoot(enemy, 500, 'kinetic_cannon')
        g.log_shot(Projectile(Vec2(), Vec2(), 1, 'player', WHITE, 1, 4, 'pulse_laser'))      # A miss.
        self.assertEqual(self.stats['weapons'], {'pulse_laser': {'shots': 2, 'hits': 1, 'damage': 20, 'kills': 0},
                                                 'kinetic_cannon': {'shots': 1, 'hits': 1, 'damage': 30, 'kills': 1}})
        hull = self.stats['hulls'][g.player.ship_id]
        self.assertEqual((hull['damage'], hull['kills']), (50, 1))

    def test_piercing_shots_hit_once(self):
        first, second = self.enemy(), self.enemy()
        for e in (first, second): e.hull = 500
        self.g.enemies = [first, second]; third = self.enemy(); third.hull = 500; self.g.enemies.append(third)
        for e in (first, second, third): e.shield = 0
        shot = self.shoot(first, 10, 'railgun', pierce=1)
        for _ in range(3): self.g.update_projectiles(0)          # Still inside the ships: no further damage.
        self.assertEqual([e.hull for e in (first, second, third)], [490, 500 - 10 * PIERCE_KEEP, 500]); self.assertLessEqual(shot.life, 0)
        self.assertEqual(self.stats['weapons']['railgun'], {'shots': 1, 'hits': 1, 'damage': 16, 'kills': 0})

    def test_a_rail_or_void_shot_does_the_damage_that_equipment_shows(self):
        g = self.g
        for weapon in ('railgun', 'void_lance'):
            g.enemies, g.projectiles = [], []; enemy = self.enemy('raider_gunship'); enemy.hull = 900; enemy.shield = 0; g.player.angle = 0
            g.player.current_weapon = lambda weapon=weapon: weapon; g.player.weapon_cooldowns[weapon] = 0; g.player.energy = 99
            shot = g.player.fire(); self.assertEqual((shot.weapon_id, shot.pierce), (weapon, 1)); g.projectiles = [shot]; shown = g.player.weapon_damage(weapon)
            for _ in range(40): g.update_projectiles(1 / 60)
            self.assertAlmostEqual(900 - enemy.hull, shown, delta=.01)

    def test_hostiles_with_a_railgun_or_void_lance_hit_as_hard_as_before(self):
        for weapon, damage in (('railgun', 58), ('void_lance', 88)):
            enemy = self.enemy(); enemy.weapon_id = weapon; enemy.damage_mult = 1.0; self.assertEqual(enemy.make_projectile(Vec2(1, 0)).damage, damage); self.assertGreater(WEAPONS[weapon]['damage'], damage)

    def test_firing_counts_shots(self):
        g = self.g
        g.fire_active = lambda manual: True
        self.step(1)
        self.assertGreater(self.stats['weapons'][g.player.current_weapon()]['shots'], 1)
        self.assertIsNone(g.fight)                       # Shooting at nothing is not a fight.

    def test_every_source_of_damage_is_named(self):
        g = self.g; g.player.hull = g.player.stats['hull_max'] = 9999
        sources = lambda: {k: round(r['damage'], 3) for k, r in self.stats['sources'].items()}
        g.player.shield = 0
        enemy = self.enemy('raider_gunship', (200, 0)); enemy.cooldown = 0
        while not g.projectiles:
            g.update_hostiles(1 / 60)
        self.assertEqual(g.projectiles[0].source, 'raider_gunship')
        g.projectiles[0].pos = Vec2(g.player.pos); g.update_projectiles(0)
        self.assertEqual(set(sources()), {'raider_gunship'})
        g.enemies = [self.enemy('cutter_drone', (20, 0))]
        g.update_hostiles(.1)
        g.mines = [Mine(Vec2(g.player.pos), armed=0)]; g.update_mines(0)
        g.crash(900)
        g.projectiles = [Projectile(Vec2(g.player.pos), Vec2(), 5, 'enemy', WHITE, 1, 4, 'pulse_laser')]; g.update_projectiles(0)
        g.log_hurt('radiation', 4); g.log_hurt('blast', 6)
        self.assertEqual(set(sources()), {'raider_gunship', 'cutter_drone', 'mines', 'collision', 'other', 'radiation', 'blast'})
        self.assertTrue(all(sources().values()))
        self.assertAlmostEqual(sum(sources().values()) - 10, 9999 - g.player.hull, 1)
        self.assertAlmostEqual(self.stats['hulls'][g.player.ship_id]['taken'] - 10, 9999 - g.player.hull, 1)

    def test_a_won_fight(self):
        g = self.g; enemy = self.enemy()
        enemy.hull, enemy.shield, enemy.shield_max = 30, 0, 0
        self.step(1)
        self.assertIsNone(g.fight)
        self.shoot(enemy, 10); self.step(2)
        g.log_hurt('raider_scout', 5); g.log_hurt('mines', 9)
        self.shoot(enemy, 99); self.step(4)
        self.assertIsNone(g.fight)
        fight, = self.stats['fights']
        self.assertEqual((fight['outcome'], fight['dealt'], fight['taken'], fight['worst'], fight['kills']),
                         ('won', 30, 14, 'mines', {'raider_scout': 1}))
        self.assertAlmostEqual(fight['seconds'], 2, 1)
        self.assertEqual(fight['system'], g.systems[0].system_id)

    def test_breaking_off_and_jumping_away(self):
        g = self.g; enemy = self.enemy(); enemy.hull = 999
        self.shoot(enemy, 10); self.step(5)
        self.assertIsNotNone(g.fight)                    # A hostile near you keeps the fight open longer.
        self.step(4)
        self.assertEqual(self.stats['fights'][-1]['outcome'], 'left')
        self.shoot(enemy, 10); g.player.credits = 5000
        g.systems[1].discovered = True; g.jump_to_system(1)
        self.assertEqual(len(self.stats['fights']), 2)
        self.assertEqual(self.stats['fights'][-1]['system'], g.systems[0].system_id)

    def test_losing_the_ship(self):
        g = self.g; self.enemy('raider_gunship')
        g.projectiles = [Projectile(Vec2(g.player.pos), Vec2(), 9999, 'enemy', WHITE, 1, 4, 'pulse_laser', source='raider_gunship')]
        self.step(.1)
        self.assertEqual(self.stats['fights'][-1]['outcome'], 'lost')
        self.assertEqual((self.stats['sources']['raider_gunship']['losses'], self.stats['hulls'][g.player.ship_id]['lost']), (1, 1))
        self.assertEqual(g.destroyed_by_text(), 'Finished by: Raider Gunship')
        g.draw()

    def test_wingmen_and_turrets(self):
        g = self.g; enemy = self.enemy(); enemy.hull, enemy.shield = 50, 0
        g.wingmen['pilots'] = [new_pilot('Ada Quill', 'gunner', 0)]
        shot = lambda pilot, damage: [Projectile(Vec2(enemy.pos), Vec2(), damage, 'wingman', WHITE, 1, 3, 'pulse_laser'), pilot]
        g.wing_shots = [shot({}, 20), shot(g.wingmen['pilots'][0], 40)]
        g.update_wing_shots(0)
        self.assertEqual(self.stats['turrets'], {'damage': 20, 'kills': 0})
        self.assertEqual(self.stats['wingmen']['Ada Quill'], {'damage': 30, 'taken': 0, 'kills': 1, 'downs': 0})
        self.assertEqual((g.fight['wing'], g.fight['dealt']), (50, 0))
        ship = g.active_wingmen()[0][1]
        g.projectiles = [Projectile(Vec2(ship.pos), Vec2(), 9999, 'enemy', WHITE, 1, 4, 'pulse_laser')]
        g.update_wingmen(0)
        self.assertEqual((self.stats['wingmen']['Ada Quill']['taken'], self.stats['wingmen']['Ada Quill']['downs']), (190, 1))
        # Old wingmen make room for new ones, but never those you have now.
        self.stats['wingmen'].update({f'Pilot {i}': {**blank(PILOT_KEYS), 'damage': 100 + i} for i in range(MAX_WINGMEN_KEPT - 1)})
        g.log_wing_hurt(type('Ship', (), {'name': 'New Pilot', 'hull': 5})(), 3)
        self.assertEqual(len(self.stats['wingmen']), MAX_WINGMEN_KEPT)
        self.assertIn('Ada Quill', self.stats['wingmen']); self.assertNotIn('Pilot 0', self.stats['wingmen'])

    def fill(self):
        """Every table full, with large figures."""
        g = self.g; big = 98765432
        s = empty_combat_stats()
        s['weapons'] = {k: {'shots': big, 'hits': big // 2, 'damage': big, 'kills': 9999} for k in WEAPONS}
        s['hulls'] = {k: {'seconds': 99999., 'damage': big, 'taken': big, 'kills': 9999, 'lost': 99} for k in SHIP_HULLS}
        s['sources'] = {k: {'damage': 99999. + i, 'losses': i} for i, k in enumerate(ENEMY_STATS)}
        s['wingmen'] = {f'Brannock Lindqvist{i}': {'damage': 99999., 'taken': 4e5, 'kills': 999, 'downs': 3} for i in range(6)}
        s['turrets'] = {'damage': 500., 'kills': 4}
        s['fights'] = [{'at': i * 60., 'seconds': 75., 'dealt': 1234., 'wing': 300., 'taken': 88., 'system': g.systems[i % 12].system_id,
                        'outcome': ('won', 'left', 'lost')[i % 3], 'worst': 'raider_gunship' if i % 2 else '',
                        'kills': dict(list(dict.fromkeys(ENEMY_STATS, 2).items())[:i % 9])} for i in range(MAX_FIGHTS)]
        g.combat_stats = s; g.play_seconds = 9000
        return s

    def test_screens(self):
        g = self.g
        for filled in (False, True):
            if filled: self.fill()
            for tab in ('combat', 'fights'):
                g.open_menu('flight'); g.open_statistics(tab); g.draw()
        self.assertEqual(g.fight_page, 0)
        g.change_page(1); g.draw(); self.assertEqual(g.fight_page, 1)
        for _ in range(9): g.change_page(1)
        self.assertEqual(g.fight_page, MAX_FIGHTS // FIGHTS_PER_PAGE - 1)
        self.assertEqual([len(t[2]) for t in g.combat_tables()], [6, 6, 5, 5])
        self.assertEqual((short(99999), short(123456), short(98765432)), ('99.9k', '123k', '98M'))

    def test_saves(self):
        g = self.g; self.enemy(); expected = copy.deepcopy(self.fill())
        self.shoot(g.enemies[0], 1)
        expected = copy.deepcopy(g.combat_stats)
        g.projectiles = [Projectile(Vec2(9, 9), Vec2(), 5, 'enemy', WHITE, 1, 4, 'pulse_laser', source='raider_scout')]
        self.assertTrue(g.save_game())
        g.new_game(); self.assertEqual(g.combat_stats, empty_combat_stats())
        self.assertTrue(g.load_game()); self.assertEqual(g.combat_stats, expected); self.assertIsNone(g.fight)
        self.assertEqual(g.projectiles[0].source, 'raider_scout')
        data = json.loads(g.save_path().read_text()); del data['combat_stats']
        with self.assertRaises(ValueError): g.prepare_load(data)
        data['version'] = 34
        for state in data['system_states'].values():
            for shot in state['projectiles']: del shot['source'], shot['landed']
        self.assertEqual(g.prepare_load(data)['combat_stats'], empty_combat_stats())

    def test_the_list_of_fights_is_limited(self):
        g = self.g; self.fill()
        enemy = self.enemy(); self.shoot(enemy, 1); g.end_fight()
        self.assertEqual(len(self.stats['fights']), MAX_FIGHTS)
        self.assertEqual(self.stats['fights'][-1]['dealt'], 1)
        self.assertIsNone(g.end_fight())

    def test_invalid_records_are_rejected(self):
        good = self.fill(); systems = self.g.systems
        validate_combat_stats(copy.deepcopy(good), systems)
        def bad(change):
            raw = copy.deepcopy(good); change(raw)
            with self.assertRaises((ValueError, TypeError)): validate_combat_stats(raw, systems)
        bad(lambda r: r.pop('weapons')); bad(lambda r: r['weapons'].update(slingshot=r['weapons']['railgun']))
        bad(lambda r: r['weapons']['railgun'].update(hits=10**10)); bad(lambda r: r['hulls']['viper'].update(damage=-1))
        bad(lambda r: r['hulls']['viper'].update(kills=1.5)); bad(lambda r: r['sources']['raider_scout'].update(damage=float('nan')))
        bad(lambda r: r['wingmen'].update({f'x{i}': r['turrets'] for i in range(40)})); bad(lambda r: r['fights'].append(r['fights'][0]))
        bad(lambda r: r['fights'][0].update(system='nowhere')); bad(lambda r: r['fights'][0].update(outcome='draw'))
        bad(lambda r: r['fights'][0].update(worst='ghosts')); bad(lambda r: r['fights'][1].update(kills={'raider_scout': 0}))


if __name__ == '__main__':
    unittest.main()

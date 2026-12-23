import copy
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
from hazards import (HAZARD_TEXT, NEBULA_NOTICE, NOTICE_RANGE, PULSE_ENERGY, PULSE_EVERY,  # noqa: E402
                     PULSE_SILENCE, PULSE_WARNING, SHELTER,
                     SYSTEM_HAZARDS, WAVE_CALM, WAVE_LENGTH, WAVE_WARNING)
from objects import Loot, Projectile  # noqa: E402
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2
BELT, NEBULA, RADIATION, SIGNAL = 1, 3, 5, 7


class HazardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False

    def go(self, index, pos=(1200, 1200)):
        g = self.g; g.current_system = index; g.player.pos = Vec2(pos); g.generate_system_contents(g.systems[index])
        g.enemies = []; g.docked = False; g.state = 'flight'; g.player.pos = Vec2(pos); g.player.vel = Vec2()
        return g

    def run_for(self, seconds, dt=1 / 30):
        for _ in range(round(seconds / dt)): self.g.update_hazard(dt)

    def test_every_hazard_exists_and_home_is_clear(self):
        found = [s.hazard for s in self.g.systems]
        self.assertEqual(set(found), set(HAZARD_TEXT) - {'Gravity Wells'});     # Those are in the Ashfall.
        self.assertEqual(found, list(SYSTEM_HAZARDS.values()))
        self.assertEqual(found[0], 'Clear')

    def test_rocks_are_the_same_every_visit_and_keep_clear_of_places(self):
        g = self.go(BELT); g.rocks(); first = [(tuple(r.base), r.radius) for r in g.rock_field]
        self.assertGreater(len(first), 30)
        for rock in g.rock_field:
            self.assertGreater(rock.base.distance_to(g.station_pos), 420)
            for poi in g.pois: self.assertGreater(rock.base.distance_to(poi.pos), rock.radius + 150)
        g = self.go(BELT); g.rocks(); self.assertEqual([(tuple(r.base), r.radius) for r in g.rock_field], first)
        self.assertEqual(self.go(NEBULA).rocks(), [])

    def rock(self):
        g = self.go(BELT); g.rocks(); rock = g.rock_field[0]; g.player.pos = Vec2(rock.base) + Vec2(300, 0); g.rocks()
        return g, rock

    def test_rocks_stop_shots_from_both_sides(self):
        g, rock = self.rock()
        for owner in ('player', 'enemy'):
            g.projectiles.append(Projectile(Vec2(rock.pos), Vec2(10, 0), 5, owner, (255, 255, 255), 5, 4, 'pulse_laser'))
        away = Projectile(g.player.pos + Vec2(0, 5), Vec2(1, 0), 5, 'player', (255, 255, 255), 5, 4, 'pulse_laser')
        g.projectiles.append(away); g.wing_shots.append([Projectile(Vec2(rock.pos), Vec2(), 5, 'wingman', (9, 9, 9), 5, 3, 'pulse_laser'), {}])
        g.update_rocks(1 / 60)
        self.assertEqual(g.projectiles, [away]); self.assertEqual(g.wing_shots, [])

    def test_ships_go_round_rocks_and_fast_hits_hurt_once(self):
        g, rock = self.rock(); full = g.player.shield + g.player.hull
        def hit(speed):
            g.player.pos = rock.pos + Vec2(rock.radius + 20, 0); g.player.vel = Vec2(-speed, 0); g.update_rocks(1 / 60)
            self.assertGreaterEqual(g.player.pos.distance_to(rock.pos), rock.radius + 27.9); self.assertGreaterEqual(g.player.vel.x, -1e-6)
            return full - g.player.shield - g.player.hull
        self.assertEqual(hit(100), 0)
        once = hit(300); self.assertAlmostEqual(once, 16); self.assertAlmostEqual(hit(300), once)
        enemy = Enemy('raider_scout', Vec2(rock.pos), 1); g.enemies = [enemy]; g.update_rocks(1 / 60)
        self.assertGreaterEqual(enemy.pos.distance_to(rock.pos), rock.radius + 27.9); self.assertTrue(enemy.alive)

    def test_loot_never_ends_up_inside_a_rock(self):
        g, rock = self.rock(); g.loot = [Loot('scrap', 3, Vec2(rock.pos) + Vec2(5, 0))]; g.update_rocks(1 / 60)
        self.assertEqual(len(g.loot), 1); self.assertGreaterEqual(g.loot[0].pos.distance_to(rock.pos), rock.radius + 9.9)

    def test_nebula_shortens_scans_and_hides_you_until_noticed(self):
        g = self.go(NEBULA); self.assertAlmostEqual(g.scan_reach(), g.player.stats['scan_range'] * .75)
        enemy = Enemy('raider_scout', g.player.pos + Vec2(800, 0), 1); g.enemies = [enemy]
        g.update_hostiles(1 / 30); self.assertEqual(enemy.vel, Vec2()); self.assertIn('not noticed', g.hazard_status()[0])
        enemy.take_damage(1); g.update_hostiles(1 / 30); self.assertGreater(enemy.vel.length(), 0)
        other = Enemy('raider_scout', g.player.pos + Vec2(NOTICE_RANGE * NEBULA_NOTICE - 5, 0), 1)
        self.assertEqual(g.notice_factor(other, g.player), 1)
        other.pos.x += 300; self.assertEqual(g.notice_factor(other, g.player), 1)        # It keeps chasing...
        other.pos.x += 600; self.assertEqual(g.notice_factor(other, g.player), NEBULA_NOTICE)    # ...until you get away.
        self.assertEqual(g.notice_factor(Enemy('grim_voss', g.player.pos + Vec2(1000, 0), 1), g.player), 1)
        far = Enemy('raider_scout', g.player.pos + Vec2(900, 0), 1)
        with mock.patch.object(g, 'offensive', return_value={'wave_active': True, 'station': g.systems[NEBULA].system_id}):
            self.assertEqual(g.notice_factor(far, g.player), 1)                          # Battle waves come for you.
        self.assertEqual(self.go(0).notice_factor(Enemy('raider_scout', Vec2(3000, 3000), 1), g.player), 1)

    def test_radiation_waves_warn_drain_shields_then_hull(self):
        g = self.go(RADIATION); p = g.player; p.shield = 9; hull = p.hull
        enemy = Enemy('raider_scout', p.pos + Vec2(500, 0), 1); g.enemies = [enemy]; enemy.shield = 10
        self.run_for(WAVE_CALM - .5); self.assertEqual((p.shield, p.hull), (9, hull)); self.assertEqual(g.hazard_status()[0], 'Radiation')
        self.run_for(1); self.assertIn('Radiation wave in', g.hazard_status()[0]); self.assertEqual(p.shield, 9)
        self.run_for(WAVE_WARNING + .5); self.assertIn('RADIATION WAVE', g.hazard_status()[0]); self.assertLess(p.shield, 9)
        self.run_for(WAVE_LENGTH - 1); self.assertEqual((p.shield, enemy.shield), (0, 0))
        self.assertLess(p.hull, hull); self.assertGreater(p.hull, hull - 33)
        self.run_for(1); after = p.hull; self.run_for(10); self.assertEqual(p.hull, after)

    def test_stations_and_recovery_shelter_from_radiation(self):
        g = self.go(RADIATION); p = g.player; g.hazard_time = WAVE_CALM + WAVE_WARNING + 1; p.shield = 0; hull = p.hull
        p.pos = g.station_pos + Vec2(SHELTER - 10, 0); self.run_for(3); self.assertEqual(p.hull, hull); self.assertIn('sheltered', g.hazard_status()[0])
        p.pos = Vec2(1200, 1200); p.recovery_timer = 5; self.run_for(2); self.assertEqual(p.hull, hull)

    def test_signal_pulse_drains_energy_and_silences_guns(self):
        g = self.go(SIGNAL); p = g.player; full = p.energy
        near, far = (Enemy('cult_beamship', p.pos + Vec2(d, 0), 1) for d in (400, 2500)); g.enemies = [near, far]
        near.charge_time = .5; near.cooldown = far.cooldown = 0
        self.run_for(PULSE_EVERY - PULSE_WARNING + 1); self.assertIn('Signal pulse in', g.hazard_status()[0]); self.assertEqual(p.energy, full)
        self.run_for(PULSE_WARNING); self.assertAlmostEqual(p.energy, p.stats['energy_max'] * PULSE_ENERGY)
        self.assertEqual((near.cooldown, near.charge_time, far.cooldown), (PULSE_SILENCE, 0, 0))

    def test_arriving_or_loading_starts_calm(self):
        g = self.g; g.hazard_time = 39; g.player.credits = 9999
        for s in g.systems: s.discovered = True
        g.player.pos = g.station_pos.copy(); g.docked = True; g.jump_to_system(BELT)
        self.assertEqual((g.current_system, g.hazard_time), (BELT, 0)); self.assertTrue(any(n.text.startswith('Asteroid Belt:') for n in g.notifications))
        g.hazard_time = 39; self.assertTrue(g.save_game()); g.load_game(g.save_path()); self.assertEqual(g.hazard_time, 0)

    def test_older_saves_get_the_new_hazards(self):
        data = copy.deepcopy(self.g.snapshot())
        for s in data['systems']: s['hazard'] = 'Nebula'
        self.assertEqual([s.hazard for s in self.g.prepare_load(data)['systems']], list(SYSTEM_HAZARDS.values()))

    def test_every_hazard_draws(self):
        for index in range(12):
            g = self.go(index)
            for at in (1, 36, 40.3, 42):
                g.hazard_time = at; g.draw(); g.show_map = True; g.draw(); g.show_map = False
            g.open_menu('sector'); g.sector_selection = index; g.notifications = []; g.draw()


if __name__ == '__main__':
    unittest.main()

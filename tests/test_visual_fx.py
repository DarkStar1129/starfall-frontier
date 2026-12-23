"""Cosmetic effects layer: bounded, private randomness, never saved, cheap caches."""
import os
import random
import tempfile
import unittest

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import visual_fx
from visual_fx import MAX_PARTICLES, ParticleField, add_glow

pygame = main.pygame


class VisualEffectsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False)
        self.g.settings['autosave'] = False
        self.addCleanup(pygame.quit)

    def test_particles_are_bounded_and_expire(self):
        field = ParticleField()
        for _ in range(200):
            field.explosion((100, 100), 60, (255, 140, 60))
        self.assertLessEqual(len(field.items), MAX_PARTICLES)
        for _ in range(200):
            field.update(1 / 30)
        self.assertEqual(field.items, [])

    def test_effects_never_touch_the_shared_random_stream(self):
        state = random.getstate()
        self.g.fx.explosion(self.g.player.pos, 40, (255, 120, 50))
        self.g.fx.impact(self.g.player.pos, (255, 255, 255))
        self.g.fx.exhaust(self.g.player.pos, 0, 30, (100, 180, 255))
        self.g.fx.update(.1)
        self.g.draw()
        self.assertEqual(random.getstate(), state)

    def test_enemy_death_explodes_and_effects_are_not_saved(self):
        self.g.spawn_enemy('raider_scout', self.g.player.pos + main.Vec2(300, 0), 1)
        enemy = self.g.enemies[-1]
        enemy.alive = False
        self.g.update(1 / 60)
        self.assertGreater(len(self.g.fx.items), 20)
        snapshot = self.g.snapshot()
        self.assertNotIn('fx', snapshot)
        self.g.validate_save(snapshot)

    def test_travel_and_loading_clear_effects(self):
        self.g.fx.explosion(self.g.player.pos, 40, (255, 120, 50))
        self.g.player.credits = 10000
        old = list(self.g.fx.items)
        self.g.jump_to_system(1)
        self.assertFalse(set(old) & set(self.g.fx.items))      # Only the arrival flash is left.
        self.assertEqual([p.color for p in self.g.fx.items if p.kind == 'art'], ['warp_burst'])
        self.assertTrue(self.g.save_game())
        self.g.fx.explosion(self.g.player.pos, 40, (255, 120, 50))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.fx.items, [])

    def test_glow_cache_stays_small_during_long_fades(self):
        visual_fx.SPRITES.items.clear(); visual_fx.SPRITES.bytes = 0
        surface = pygame.Surface((400, 400))
        for frame in range(600):
            add_glow(surface, (200, 200), 40, (255, 140, 60), 1 - frame / 600)
        self.assertLessEqual(len(visual_fx.SPRITES.items), 20)
        self.assertLessEqual(visual_fx.SPRITES.bytes, visual_fx.GLOW_CACHE_BYTES)

    def test_every_quality_renders_combat_with_effects(self):
        self.g.spawn_enemy('cult_beamship', self.g.player.pos + main.Vec2(200, 0), 1)
        self.g.fx.explosion(self.g.player.pos + main.Vec2(100, 0), 40, (255, 120, 50))
        for quality in ('native', 'balanced', 'performance'):
            self.g.settings['graphics_quality'] = quality
            self.g.update(1 / 60)
            self.g.draw()

    def test_destroyed_ship_is_hidden_behind_its_explosion(self):
        self.g.player.hull = 0
        self.g.begin_destruction()
        self.assertGreater(len(self.g.fx.items), 20)
        self.g.draw()


if __name__ == '__main__':
    unittest.main()

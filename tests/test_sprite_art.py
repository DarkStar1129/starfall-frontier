"""Every ship and object has whole, sharp art of its own, and the painted effects behave."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import main
import visual_fx
from rendering import Artwork

ASSETS = Path(main.ASSET_DIR)


class SpriteArtTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = main.Game((1280, 720), data_dir=temp.name, start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.pois = []
        self.addCleanup(visual_fx.set_reduced_flashes, False)

    def sprites(self):
        names = {data['sprite'] for data in main.ENEMY_STATS.values()}
        yield from ((ASSETS / 'enemies' / name) for name in sorted(names))
        yield from ((ASSETS / 'ships' / data['sprite']) for data in main.SHIP_HULLS.values())

    def test_ship_sprites_are_whole_sharp_and_different(self):
        seen = {}
        for path in self.sprites():
            with self.subTest(path.name):
                image = main.pygame.image.load(path).convert_alpha()
                self.assertGreaterEqual(min(image.get_size()), 300)
                self.assertNotIn(digest := hashlib.sha256(path.read_bytes()).digest(), seen); seen[digest] = path.name
                mask = main.pygame.mask.from_surface(image, 127)
                rect = main.pygame.Rect(mask.get_bounding_rects()[0]).unionall(mask.get_bounding_rects())
                self.assertTrue(image.get_rect().inflate(-2, -2).contains(rect), 'cut off at the edge')
                # One body, centred: the old slices had strips of the neighbouring ship beside them.
                body = mask.connected_component()
                self.assertGreater(body.count() / mask.count(), .75 if path.stem == 'warden_axiom' else .95)
                self.assertLess(abs(rect.centerx - image.get_width() / 2), image.get_width() * .04)
                # Ships are symmetrical, so a hole eaten into one side shows up here.
                flipped = main.pygame.mask.from_surface(main.pygame.transform.flip(image, True, False), 127)
                self.assertGreater(mask.overlap_area(flipped, (0, 0)) / mask.count(), .9)

    def test_everything_loads_as_real_art(self):
        a = self.g.assets
        loose = [a.station, a.outpost, a.derelict, a.wreck, a.ruin, a.beacon, a.mine, a.gem, *a.nebulae, *a.containers, *a.projectiles.values()]
        for image in [*a.ships.values(), *a.enemies.values(), *loose]:
            self.assertIsInstance(image, Artwork)
        self.assertEqual((len(a.nebulae), len(a.containers)), (4, 3))

    def test_hostile_lasers_look_different_from_yours(self):
        a, used = self.g.assets, []
        for owner in ('player', 'wingman', 'enemy'):
            surface = main.pygame.Surface((200, 100))
            main.Projectile(main.Vec2(100, 50), main.Vec2(500, 0), 1, owner, main.WEAPONS['pulse_laser']['color'], 1, 4, 'pulse_laser').draw(surface, main.Vec2(), a)
            used.append(main.pygame.transform.average_color(surface)[:3])
        self.assertEqual(used[0], used[1])
        self.assertGreater(used[0][2], used[0][0]); self.assertGreater(used[2][0], used[2][2])

    def test_shields_flare_where_they_are_hit(self):
        g = self.g; g.fx.clear()
        g.projectiles = [main.Projectile(g.player.pos + main.Vec2(20, 0), main.Vec2(-1, 0), 5, 'enemy', (255, 0, 0), 1, 4, 'pulse_laser')]
        g.update_projectiles(1 / 60)
        flare, = [p for p in g.fx.items if p.color == 'shield_hit']
        self.assertAlmostEqual(flare.angle, 0, delta=5)
        g.draw()
        g.fx.clear(); g.player.shield = 0
        g.projectiles = [main.Projectile(g.player.pos.copy(), main.Vec2(-1, 0), 5, 'enemy', (255, 0, 0), 1, 4, 'pulse_laser')]
        g.update_projectiles(1 / 60)
        self.assertEqual([p for p in g.fx.items if p.kind == 'art'], [])

    def test_reduced_flashes_leaves_the_painted_light_out(self):
        self.g.settings['reduce_flashes'] = True; visual_fx.set_reduced_flashes(True)
        fx = self.g.fx; fx.clear()
        fx.explosion((0, 0), 40, (255, 140, 60)); fx.shield_hit((0, 0), (9, 0), 40); fx.arrival((0, 0))
        self.assertEqual([p for p in fx.items if p.kind == 'art'], [])

    def test_bloom_brightens_only_near_lights(self):
        def picture(quality='native', width=1280):
            surface = main.pygame.Surface((width, width * 9 // 16)); surface.fill((40, 40, 40))
            main.pygame.draw.circle(surface, (255, 255, 255), (400, 300), 60)
            visual_fx.bloom(surface, quality)
            return surface
        lit = picture()
        self.assertGreater(lit.get_at((336, 300))[0], 45)
        self.assertEqual(lit.get_at((336, 300))[0] > 45, lit.get_at((464, 300))[0] > 45)
        self.assertEqual(lit.get_at((900, 600))[:3], (40, 40, 40))
        self.assertEqual(picture('performance').get_at((336, 300))[:3], (40, 40, 40))
        self.assertEqual(picture(width=3840).get_at((336, 300))[:3], (40, 40, 40))

    def test_loot_crystals_turn_and_take_their_color(self):
        a = self.g.assets
        self.assertIs(a.crystal((255, 0, 0), 3), a.crystal((255, 0, 0), 13))
        self.assertGreater(a.crystal((255, 0, 0), 0).get_width(), a.crystal((255, 0, 0), 7).get_width())
        red = main.pygame.transform.average_color(a.crystal((255, 0, 0), 0).original, consider_alpha=True)
        self.assertGreater(red[0], red[2] * 2)


if __name__ == '__main__':
    unittest.main()

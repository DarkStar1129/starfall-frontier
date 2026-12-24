"""The shared look of panels, the still picture behind screens, and notices that do not crowd each other out."""
import gc
import os
import random
import tempfile
import unittest
from unittest import mock

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import rendering
import ui_style
import visual_fx
from boarding import Hulk
from flight_loop import HOLD_FULL
from objects import Loot
from rendering import Canvas, draw
from ships import Enemy
from utils import resized, rotate_sprite

pygame = main.pygame


class StyleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False
        self.addCleanup(pygame.quit)

    # Cards and icons ----------------------------------------------------
    def test_cards_are_shaded_and_keep_the_corners_clear(self):
        for density in (1, 1.5, 2):
            canvas = Canvas((round(1280 * density), round(720 * density)))
            canvas.fill((1, 2, 3))
            draw.rect(canvas, (24, 38, 57), (100, 100, 200, 60), border_radius=8)
            at = lambda x, y: tuple(pygame.Surface.get_at(canvas, canvas.point((x, y))))[:3]
            self.assertEqual(at(100, 100), (1, 2, 3))
            self.assertGreater(sum(at(200, 102)), sum(at(200, 157)))
            self.assertEqual(at(200, 162), (1, 2, 3))
            draw.rect(canvas, (56, 79, 104), (100, 100, 200, 60), 1, border_radius=8)
            self.assertEqual(at(200, 100), (56, 79, 104))
            self.assertEqual(at(100, 130), (56, 79, 104))

    def test_small_and_square_shapes_stay_plain(self):
        canvas = Canvas((1280, 720))
        draw.rect(canvas, (90, 80, 70), (10, 10, 100, 6), border_radius=2)
        draw.rect(canvas, (90, 80, 70), (10, 40, 100, 60))
        self.assertEqual(tuple(canvas.get_at((60, 12)))[:3], (90, 80, 70))
        self.assertEqual(tuple(canvas.get_at((60, 41))), tuple(canvas.get_at((60, 98))))

    def test_the_cache_stays_within_its_limit(self):
        cache = ui_style.Cache(limit=40_000)
        for n in range(30):
            cache.get(n, lambda: pygame.Surface((50, 50), pygame.SRCALPHA))
        self.assertLessEqual(cache.bytes, 40_000)
        self.assertEqual(cache.bytes, sum(i.get_pitch() * i.get_height() for i in cache.items.values()))
        self.assertIs(cache.get(29, None), cache.get(29, None))

    def test_every_icon_draws_something_in_its_color(self):
        for name in ui_style.ICONS:
            image = ui_style.build_icon(name, 24, (10, 200, 100))
            shown = [image.get_at((x, y)) for x in range(24) for y in range(24) if image.get_at((x, y)).a > 200]
            self.assertGreater(len(shown), 8, name)
            self.assertTrue(all(abs(c.g - 200) < 12 for c in shown), name)

    def test_station_and_title_buttons_have_icons_when_there_is_room(self):
        g, seen = self.g, []
        original = ui_style.icon
        ui_style.icon = lambda surface, name, *rest: seen.append(name)
        self.addCleanup(setattr, ui_style, 'icon', original)
        g.docked = True
        for scale in (1.0, 1.3):
            g.settings['text_scale'] = scale
            g.refresh_fonts()
            for state, count in (('station', 23), ('main_menu', 7)):
                seen.clear()
                g.open_menu(state); g.draw()
                self.assertEqual(len(seen), count, (state, scale))

    # Turned sprites ------------------------------------------------------
    def test_turned_sprites_are_shared_by_whole_degrees(self):
        ship = self.g.assets.ships['horizon']
        self.assertIs(rendering.rotate_artwork(ship, 30.2), rendering.rotate_artwork(ship, 29.9))
        self.assertIs(rendering.rotate_artwork(ship, -90), rendering.rotate_artwork(ship, 270))
        self.assertIsNot(rendering.rotate_artwork(ship, 30), rendering.rotate_artwork(ship, 31))

    def test_turned_sprites_are_bounded_and_go_with_their_sprite(self):
        ship = resized(self.g.assets.ships['horizon'], (40, 40))
        for angle in range(360):
            rendering.rotate_artwork(ship, angle)
        self.assertEqual(len(rendering.TURNED[ship]), rendering.TURNS_KEPT)
        gc.collect()
        kept = len(rendering.TURNED)
        del ship
        gc.collect()
        self.assertEqual(len(rendering.TURNED), kept - 1)

    def test_drawing_a_cloaked_hostile_leaves_the_shared_sprite_solid(self):
        g = self.g
        enemy = Enemy('raider_scout', g.player.pos + main.Vec2(100, 0))
        sprite = rotate_sprite(g.assets.enemies[enemy.kind], enemy.angle)
        with mock.patch.object(Enemy, 'cloaked', True):
            enemy.draw(g.screen, g.camera, g.assets, g.small)
        self.assertIn(sprite.get_alpha(), (None, 255))

    def test_faded_sprites_draw_at_high_resolution(self):
        g = main.Game((1920, 1080), data_dir=self.temp.name, start_menu=False, audio_enabled=False)
        g.window = pygame.Surface((1920, 1080))
        enemy = Enemy('raider_scout', g.player.pos + main.Vec2(200, 0))
        g.enemies = [enemy]
        g.draw()
        self.assertGreater(g.screen.density, 1)
        with mock.patch.object(Enemy, 'cloaked', True), mock.patch.object(type(g), 'hidden', return_value=True):
            g.draw()
        g.hulks.append(Hulk(enemy.kind, enemy.name, enemy.pos, enemy.elite)); g.draw()

        canvas, ship = Canvas((1920, 1080)), rotate_sprite(g.assets.ships['horizon'], 0)
        centre = canvas.point((100, 100))
        def light(sprite):
            canvas.fill((0, 0, 0)); canvas.blit(sprite, sprite.get_rect(center=(100, 100)))
            return sum(tuple(pygame.Surface.get_at(canvas, centre))[:3])
        ghost = ship.copy(); ghost.set_alpha(60)
        solid = light(ship)
        self.assertLess(light(ghost), solid / 2)
        self.assertEqual(light(ship), solid)

    # Behind the screens ----------------------------------------------------
    def test_the_world_is_drawn_once_while_a_screen_is_open(self):
        g, calls = self.g, []
        original = g.draw_space
        g.draw_space = lambda: (calls.append(1), original())
        g.draw(); g.draw()
        self.assertEqual(len(calls), 2)
        g.open_menu('settings')
        for _ in range(3):
            g.draw()
        self.assertEqual(len(calls), 3)
        g.player.pos += (50, 0); g.draw()
        self.assertEqual(len(calls), 4)
        g.jump_to_system(1); g.open_menu('settings'); g.draw()
        self.assertEqual(len(calls), 5)

    def test_the_flight_display_does_not_show_behind_screens(self):
        g, calls = self.g, []
        g.draw_hud = lambda: calls.append(1)
        for state in ('station', 'settings', 'pause'):
            g.open_menu(state); g.draw()
        g.open_menu('flight'); g.show_map = True; g.draw(); g.show_map = False
        self.assertEqual(calls, [])
        g.draw()
        self.assertEqual(calls, [1])

    def test_high_contrast_replaces_the_kept_panel(self):
        g = self.g
        g.open_menu('settings'); g.draw()
        normal = tuple(g.screen.get_at((640, 660)))
        g.settings['high_contrast'] = True; g.apply_accessibility(); g.draw()
        strong = tuple(g.screen.get_at((640, 660)))
        g.settings['high_contrast'] = False; g.apply_accessibility(); g.draw()
        self.assertLess(sum(strong[:3]), sum(normal[:3]))
        self.assertEqual(tuple(g.screen.get_at((640, 660))), normal)

    # Planets -----------------------------------------------------------------
    def test_every_kind_of_planet_is_lit_on_one_side_and_repeatable(self):
        for kind in visual_fx.PLANET_KINDS:
            shots = []
            for _ in range(2):
                sky = pygame.Surface((300, 300)); sky.fill((0, 0, 0))
                visual_fx.draw_planet(sky, random.Random(5), (150, 150), 80, (.7, -.7), (1, 1, 1), kind)
                shots.append(pygame.image.tobytes(sky, 'RGB'))
            self.assertEqual(*shots)
            light = lambda x, y: sum(sum(sky.get_at((x + dx, y + dy))[:3]) for dx in range(-8, 9, 4) for dy in range(-8, 9, 4))
            self.assertGreater(light(185, 115), 2 * light(105, 195), kind)

    # Notices ------------------------------------------------------------------
    def test_a_notice_said_again_is_not_repeated(self):
        g = self.g
        g.notifications = []
        g.notify('One'); g.notify('Two'); g.notify('Two', 9)
        self.assertEqual([n.text for n in g.notifications], ['Two', 'One'])
        self.assertGreater(g.notifications[0].time, 8)

    def test_a_full_hold_beside_loot_does_not_push_out_other_notices(self):
        g = self.g
        g.notifications = []
        g.notify('Something important', 60)
        g.player.cargo_used = g.player.stats['cargo_max']
        g.loot = [Loot('scrap', 5, main.Vec2(g.player.pos))]
        for _ in range(60):
            g.collect_loot_item(g.loot[0])
            g.notify('Chatter')
        texts = [n.text for n in g.notifications]
        self.assertIn('Something important', texts)
        self.assertEqual(texts.count(HOLD_FULL), 1)


if __name__ == '__main__':
    unittest.main()

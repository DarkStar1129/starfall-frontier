"""Native pixels, logical input, quality fallback, and bounded render caches."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
import main
import rendering
from preferences import load_settings
from persistence import object_data

pygame = main.pygame


class RenderingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.g.settings['autosave'] = False
        self.addCleanup(pygame.quit)

    def output(self, size, quality='native'):
        self.g.window = pygame.display.set_mode(size)
        self.g.settings['graphics_quality'] = quality
        self.g.prepare_renderer()

    def click(self, label):
        self.g.draw()
        button = next(b for b in self.g.ui_buttons if b['label'] == label)
        rect = self.g.viewport()
        x, y = button['rect'].center
        pos = (round(rect.x+x*rect.w/1280), round(rect.y+y*rect.h/720))
        self.g.route_interface_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos))

    def test_native_render_targets_and_letterboxed_input(self):
        for output, expected in [((1920,1080),(1920,1080)), ((2560,1440),(2560,1440)),
                                 ((3840,2160),(3840,2160)), ((3440,1440),(2560,1440)),
                                 ((1280,1024),(1280,720)), ((800,450),(1280,720))]:
            self.output(output)
            self.g.draw()
            self.assertEqual(self.g.screen.get_size(), expected)
            center = self.g.window_to_game(self.g.viewport().center)
            self.assertEqual(center, (640,360))
        self.assertEqual(rendering.render_size((7680,4320)), (3840,2160))

    def test_source_art_is_not_discarded_and_native_pixels_retain_detail(self):
        source = pygame.Surface((152,152), pygame.SRCALPHA)
        source.fill('black')
        for x in range(0,152,2): pygame.draw.line(source, 'white', (x,0), (x,151))
        sprite = rendering.Artwork(source, (76,76))
        canvas = rendering.Canvas((2560,1440)); canvas.fill('black')
        canvas.blit(sprite, (20,20))
        # One-source-pixel stripes survive. Upscaling the old 76px sprite loses them.
        self.assertEqual(canvas.get_at((40,40))[:3], (255,255,255))
        self.assertEqual(canvas.get_at((41,40))[:3], (0,0,0))
        self.assertGreaterEqual(self.g.assets.ships['rustwing'].original.get_width(), 300)
        self.assertGreaterEqual(self.g.assets.station.original.get_width(), 340)

    def test_native_font_rasterization_preserves_layout_metrics(self):
        before = self.g.font.size('Frontier station')
        lines = self.g.font.get_linesize()
        self.output((3840,2160))
        self.assertEqual(self.g.font.size('Frontier station'), before)
        self.assertEqual(self.g.font.get_linesize(), lines)
        label = self.g.font.render('Frontier station', True, 'white')
        self.assertIsInstance(label, rendering.Artwork)
        self.assertGreater(label.original.get_height(), label.get_height()*2)
        self.assertIs(label, self.g.font.render('Frontier station', True, 'white'))

    def test_native_rotations_keep_nose_and_muzzle_alignment(self):
        source = pygame.Surface((152,152), pygame.SRCALPHA)
        pygame.draw.circle(source, 'red', (76,12), 10)
        marker = rendering.Artwork(source, (76,76))
        canvas = rendering.Canvas((2560,1440))
        for heading in (-90,-45,0,45,90,135,180,225):
            canvas.fill('black')
            sprite = main.rotate_sprite(marker, heading)
            canvas.blit(sprite, sprite.get_rect(center=(160,160)))
            points = [pygame.Vector2(x,y) for y in range(230,410) for x in range(230,410)
                      if canvas.get_at((x,y)).r > 240 and canvas.get_at((x,y)).g == 0]
            self.assertTrue(points)
            direction = sum(points, pygame.Vector2())/len(points)-pygame.Vector2(320,320)
            expected = pygame.Vector2(1,0).rotate(heading)
            self.assertGreater(direction.normalize().dot(expected), .999)

    def test_clipping_and_primitives_follow_same_scale_as_sprites(self):
        canvas = rendering.Canvas((2560,1440)); canvas.fill('black')
        old = canvas.get_clip(); canvas.set_clip((10,10,20,20))
        rendering.draw.rect(canvas, 'red', (0,0,100,100))
        self.assertEqual(canvas.get_at((20,20))[:3], (255,0,0))
        self.assertEqual(canvas.get_at((19,20))[:3], (0,0,0))
        self.assertEqual(canvas.get_at((60,20))[:3], (0,0,0))
        canvas.set_clip(old)
        rendering.draw.line(canvas, 'white', (40,40), (50,40), 1)
        self.assertEqual(canvas.get_at((80,80))[:3], (255,255,255))

    def test_quality_click_at_4k_changes_rendering_and_persists_without_gameplay_change(self):
        self.output((3840,2160)); self.g.open_video()
        before = object_data(self.g.player)
        self.click('Graphics: Native / up to 4K')
        self.assertEqual(self.g.screen.get_size(), (2560,1440))
        self.click('Graphics: Balanced / up to 1440p')
        self.assertEqual(self.g.screen.get_size(), (1280,720))
        self.assertEqual(load_settings(self.path/'settings.json')[0]['graphics_quality'], 'performance')
        self.click('Graphics: Performance / 720p')
        self.assertEqual(self.g.screen.get_size(), (3840,2160))
        self.assertEqual(object_data(self.g.player), before)
        self.g.save_game()
        self.assertTrue(self.g.load_game())
        self.assertEqual(object_data(self.g.player), before)

    def test_legacy_invalid_settings_and_safe_video(self):
        for value in (None, 'ultra', [], 3, False):
            (self.path/'settings.json').write_text(json.dumps({'graphics_quality':value}))
            self.assertEqual(load_settings(self.path/'settings.json')[0]['graphics_quality'], 'native')
        (self.path/'settings.json').write_text(json.dumps({'graphics_quality':'native'}))
        other = main.Game(data_dir=self.path, safe_video=True)
        self.assertEqual(other.settings['graphics_quality'], 'performance')
        self.assertEqual(other.screen.get_size(), (1280,720))
        self.assertEqual(load_settings(self.path/'settings.json')[0]['graphics_quality'], 'native')

    def test_rotation_cache_evicts_to_memory_budget(self):
        canvas = rendering.Canvas((2560,1440))
        with patch.object(rendering, 'CACHE_BYTES', 200000):
            for angle in range(0,360,5):
                sprite = main.rotate_sprite(self.g.assets.ships['rustwing'], angle)
                canvas.blit(sprite, sprite.get_rect(center=(100,100)))
                self.assertLessEqual(canvas.cache_bytes, 200000)
        self.assertLessEqual(len(canvas.cache), 3)


if __name__ == '__main__': unittest.main()

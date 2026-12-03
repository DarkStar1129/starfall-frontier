"""Regression checks for clipped asteroid sprites and hard-edged hazard discs."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
import main

pygame = main.pygame


class EnvironmentArtTests(unittest.TestCase):
    def test_asteroid_silhouettes_are_complete_and_not_cut_from_neighbors(self):
        for name in ('asteroid.png', 'ore_asteroid.png'):
            image = pygame.image.load(str(Path(main.ASSET_DIR)/'environment'/name))
            mask = pygame.mask.from_surface(image, 127)
            components = sorted(mask.connected_components(), key=lambda m:m.count(), reverse=True)
            self.assertTrue(components)
            # A single rock dominates; no disconnected neighboring strip.
            self.assertGreater(components[0].count()/max(1,mask.count()), .995, name)
            bounds = components[0].get_bounding_rects()[0]
            width, height = image.get_size()
            self.assertGreater(bounds.left, width*.04, name)
            self.assertGreater(bounds.top, height*.04, name)
            self.assertLess(bounds.right, width*.96, name)
            self.assertLess(bounds.bottom, height*.96, name)
            # Flood the transparent exterior; the rock must have no interior holes.
            mask.invert()
            outside = mask.connected_component((0,0))
            self.assertLess(mask.count()-outside.count(), width*height*.0001, name)

    def test_nebula_background_is_subtle_and_does_not_cover_stars(self):
        pygame.display.init();pygame.display.set_mode((1280,720));self.addCleanup(pygame.quit)
        stars = main.Starfield();stars.stars=[(600,350,2,1)]
        image = pygame.Surface((1280,720))
        stars.draw(image,pygame.Vector2(), 'Nebula')
        self.assertGreater(image.get_at((600,350)).r,200)
        # Background stays dark and never replaces space with a flat disc.
        colors = [image.get_at((x,150)) for x in range(740,1000)]
        self.assertLess(max(c.b for c in colors),35)
        self.assertLessEqual(max(abs(a.b-b.b) for a,b in zip(colors,colors[1:])),1)
        stars.draw(image,pygame.Vector2(),'Clear')
        self.assertEqual(image.get_at((980,150))[:3],main.BLACK)

    def test_flight_has_no_old_nebula_disc_at_any_graphics_quality(self):
        with tempfile.TemporaryDirectory() as directory:
            g=main.Game(data_dir=directory,start_menu=False)
            self.addCleanup(pygame.quit)
            g.window=pygame.display.set_mode((3840,2160))
            g.pois=[];g.enemies=[];g.starfield.stars=[];g.notifications=[]
            g.systems[0].hazard='Nebula';g.systems[0].has_station=False
            for quality in ('native','balanced','performance'):
                g.settings['graphics_quality']=quality;g.draw()
                # Cross the old disc's left edge away from HUD and objects.
                density=g.screen.density
                colors=[g.screen.get_at((round(x*density),round(150*density))) for x in range(750,780)]
                self.assertLessEqual(max(abs(a.b-b.b) for a,b in zip(colors,colors[1:])),1)


if __name__ == '__main__': unittest.main()

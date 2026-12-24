"""Every player hull resolves to its own real sprite and usable HD portrait."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
import main
from rendering import Artwork


class HullArtTests(unittest.TestCase):
    def test_all_hulls_have_different_real_art_files(self):
        sprites = [hull['sprite'] for hull in main.SHIP_HULLS.values()]
        self.assertEqual(len(sprites), 13)
        self.assertEqual(len(set(sprites)), 13)
        hashes = set()
        for name in sprites:
            path = Path(main.ASSET_DIR)/'ships'/name
            hashes.add(hashlib.sha256(path.read_bytes()).digest())
            image = main.pygame.image.load(str(path))
            mask = main.pygame.mask.from_surface(image, 127)
            self.assertGreater(mask.count(), 100)
            self.assertFalse(mask.get_at((0, 0)))
        self.assertEqual(len(hashes), 13)

    def test_specialist_art_loads_at_source_resolution_with_unclipped_portraits(self):
        with tempfile.TemporaryDirectory() as directory:
            g = main.Game(data_dir=directory)
            self.addCleanup(main.pygame.quit)
            for sid in ('mule','kestrel','prospector','magpie','bastion','shrike','umbra','hive','paragon'):
                sprite = g.assets.ships[sid]
                self.assertIsInstance(sprite, Artwork)  # No silently substituted placeholder.
                self.assertGreaterEqual(min(sprite.original.get_size()), 512)
                mask = main.pygame.mask.from_surface(sprite.original, 127)
                boxes = mask.get_bounding_rects()
                bounds = boxes[0].unionall(boxes)
                width, height = sprite.original.get_size()
                self.assertGreater(bounds.left, 0)
                self.assertGreater(bounds.top, 0)
                self.assertLess(bounds.right, width)
                self.assertLess(bounds.bottom, height)
                portrait = g.assets.livery.sprite(sid, (64, 64))
                self.assertEqual(portrait.get_size(), (64,64))
                self.assertIs(portrait.original, sprite.original)
            self.assertEqual(g.player.stats['cargo_max'], 180)


if __name__ == '__main__': unittest.main()

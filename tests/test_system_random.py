"""System layouts repeat in every campaign; what happens there does not."""
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402


class SystemRandomTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False

    def loot(self):
        self.g.loot.clear()
        for _ in range(5): self.g.spawn_loot_bundle(self.g.player.pos, 'raider', 1)
        return [(l.kind, l.amount) for l in self.g.loot]

    def layout(self):
        return [(p.type, tuple(p.pos)) for p in self.g.pois], [(e.kind, tuple(e.pos), e.elite) for e in self.g.enemies]

    def test_loot_differs_between_visits(self):
        g = self.g; random.seed(5); drops = []
        for _ in range(2):
            g.generate_system_contents(g.systems[0]); drops.append(self.loot())
        self.assertNotEqual(*drops)

    def test_layout_and_missions_ignore_the_random_numbers_but_loot_does_not(self):
        g = self.g; layouts, missions, drops = [], [], []
        for seed in (1, 2):
            random.seed(seed); g.new_game()
            layouts.append(self.layout()); missions.append([(m.mission_id, m.target) for m in g.missions]); drops.append(self.loot())
        self.assertEqual(*layouts); self.assertEqual(*missions); self.assertNotEqual(*drops)

    def test_entering_a_system_leaves_the_random_numbers_alone_even_on_failure(self):
        g = self.g; before = random.getstate()
        g.system_states.pop(g.systems[1].system_id, None)
        g.generate_system_contents(g.systems[1])        # First visit.
        self.assertEqual(random.getstate(), before)
        with mock.patch.object(g, 'build_system_contents', side_effect=ValueError), self.assertRaises(ValueError):
            g.generate_system_contents(g.systems[1])
        self.assertEqual(random.getstate(), before)


if __name__ == '__main__':
    unittest.main()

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
from paint import CHOICES, COLORS, ENGINES, FACTORY, MARK_COLORS, PATTERNS, TRAILS, emit_trail  # noqa: E402

Vec2 = main.Vec2


def average(surface): return main.pygame.transform.average_color(surface, consider_alpha=True)[:3]


class PaintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.player.owned_ships |= {'viper', 'shrike'}; g.draw()

    def press(self, label, last=False):
        found = [b for b in self.g.ui_buttons if b['label'] == label and b['enabled']]; self.assertTrue(found, label); found[-1 if last else 0]['action'](); self.g.draw()

    def test_an_unpainted_ship_is_its_own_art(self):
        g = self.g; self.assertEqual(g.paint, {}); livery = g.assets.livery
        for sid, art in g.assets.ships.items(): self.assertIs(livery.sprite(sid), art)
        self.assertEqual(livery.layers, {}); self.assertEqual((livery.engine('viper'), livery.trail('viper')), (main.__dict__.get('PLAYER_ENGINE', ENGINES['blue'][1]), 'standard'))

    def test_every_color_shows_on_every_hull(self):
        g = self.g; livery = g.assets.livery
        for sid, art in g.assets.ships.items():
            seen = {average(art)}
            for color in MARK_COLORS:
                g.paint.clear(); self.assertTrue(g.set_paint(sid, hull=color)); image = livery.sprite(sid); self.assertEqual(image.get_size(), art.get_size())
                look = average(image); self.assertTrue(all(sum(abs(a - b) for a, b in zip(look, other)) > 6 for other in seen), (sid, color, look)); seen.add(look)
                want = COLORS[color][1]
                if max(want) - min(want) > 80: self.assertGreater(look[want.index(max(want))], look[want.index(min(want))] + 12, (sid, color, look))

    def test_the_outline_never_changes(self):
        g = self.g
        for sid in ('rustwing', 'magpie'):
            for pattern in PATTERNS:
                g.set_paint(sid, hull='red', pattern=pattern, mark='green', engine='pink'); image = g.assets.livery.sprite(sid, (200, 200)); plain = main.pygame.transform.smoothscale(g.assets.ships[sid].original, (200, 200))
                a, b = main.pygame.mask.from_surface(image, 127), main.pygame.mask.from_surface(plain, 127); self.assertLess(abs(a.count() - b.count()), b.count() * .02)

    def test_markings_engines_and_factory_hulls(self):
        g = self.g; livery = g.assets.livery; looks = set()
        for pattern in PATTERNS: g.set_paint('viper', pattern=pattern, mark='red'); looks.add(main.pygame.image.tobytes(livery.sprite('viper'), 'RGBA'))
        self.assertEqual(len(looks), len(PATTERNS)); g.set_paint('viper', **FACTORY); self.assertEqual(g.paint, {}); looks = set()
        for engine in ENGINES: g.set_paint('viper', engine=engine); looks.add(main.pygame.image.tobytes(livery.sprite('viper'), 'RGBA')); self.assertEqual(livery.engine('viper'), ENGINES[engine][1])
        self.assertEqual(len(looks), len(ENGINES)); g.set_paint('viper', **FACTORY); g.set_paint('viper', trail='long'); self.assertIs(livery.sprite('viper'), g.assets.ships['viper'])

    def test_windows_stay_glass(self):
        g = self.g; g.set_paint('rustwing', hull='red'); image = g.assets.livery.sprite('rustwing', (300, 300)); r, _, b, _ = image.get_at((150, 105)); self.assertGreater(b, r)

    def test_trails(self):
        g = self.g; state = random.getstate(); seen = {}
        for style in TRAILS:
            g.fx.clear()
            for _ in range(30): emit_trail(g.fx, style, Vec2(500, 500), 0, (1, 2, 3))
            self.assertTrue(g.fx.items); self.assertTrue(all(p.x < 500 and p.color == (1, 2, 3) for p in g.fx.items)); seen[style] = max(p.life for p in g.fx.items)
        self.assertGreater(seen['long'], seen['standard']); self.assertEqual(random.getstate(), state)
        g.set_paint('rustwing', engine='green', trail='twin'); g.fx.clear(); g.player.vel = Vec2(300, 0); g.emit_engine_trail(.2); self.assertTrue(g.fx.items); self.assertEqual({p.color for p in g.fx.items}, {ENGINES['green'][1]})

    def test_the_paint_shop(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.open_menu('shipyard'); g.draw(); g.select_fleet_entry(list(main.SHIP_HULLS).index('viper')); g.draw(); self.press('Paint shop')
        self.assertEqual((g.state, g.paint_ship), ('paint', 'viper')); self.press('Teal'); self.press('Arrows'); self.press('Gold', last=True); self.press('Sparks'); self.assertEqual((g.paint['viper']['hull'], g.paint['viper']['pattern'], g.paint['viper']['trail']), ('teal', 'arrows', 'sparks'))
        self.press('Next ship'); self.assertNotEqual(g.paint_ship, 'viper'); self.press('Previous ship'); self.assertEqual(g.paint_ship, 'viper'); self.press('Use on every ship I own'); self.assertEqual(set(g.paint), g.player.owned_ships); self.assertEqual(len({json.dumps(r) for r in g.paint.values()}), 1)
        g.set_paint('viper', hull='red'); self.assertEqual(g.paint['shrike']['hull'], 'teal'); self.press('Factory finish'); self.assertNotIn('viper', g.paint); g.back(); self.assertEqual(g.state, 'shipyard'); g.draw(); g.open_menu('builds'); g.draw(); self.press('Paint shop'); g.back(); self.assertEqual(g.state, 'builds')
        self.assertFalse(g.set_paint('viper', hull='plaid')); self.assertFalse(g.set_paint('nothing', hull='red')); self.assertFalse(g.set_paint('viper', roof='red'))

    def test_an_unowned_hull_opens_your_own(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.open_menu('shipyard'); g.select_fleet_entry(list(main.SHIP_HULLS).index('bastion')); g.draw(); self.press('Paint shop'); self.assertEqual(g.paint_ship, 'rustwing')

    def test_saves_new_games_and_new_game_plus(self):
        g = self.g; g.set_paint('viper', hull='violet', engine='gold'); want = copy.deepcopy(g.paint); self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); g.new_game(); self.assertEqual(g.paint, {}); self.assertTrue(g.load_game(path)); self.assertEqual(g.paint, want); g.draw(); self.assertEqual(g.assets.livery.engine('viper'), ENGINES['gold'][1])
        good = json.loads(path.read_text()); old = copy.deepcopy(good); old['version'] = 40; del old['paint']; self.assertEqual(g.prepare_load(old)['paint'], {})
        for bad in (None, [], {'boat': dict(FACTORY, hull='red')}, {'viper': FACTORY}, {'viper': {'hull': 'red'}}, {'viper': dict(FACTORY, hull='plaid')}, {'viper': dict(FACTORY, trail=1)}, {'viper': dict(FACTORY, mark='factory')}):
            record = copy.deepcopy(good); record['paint'] = bad
            with self.assertRaises(ValueError): g.prepare_load(record)
        del good['paint']
        with self.assertRaises(ValueError): g.prepare_load(good)
        g.trophies['warden_axiom'] = 1; g.player.owned_modules.add('axiom_lattice'); self.assertTrue(g.start_new_game_plus('viper')); self.assertEqual(g.paint, want)

    def test_choices_are_complete(self):
        self.assertEqual(set(CHOICES), set(FACTORY)); self.assertTrue(all(FACTORY[key] in options for key, options in CHOICES.items()))


if __name__ == '__main__':
    unittest.main()

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from game_data import ENEMY_STATS  # noqa: E402
from logistics import MATERIALS  # noqa: E402
from mystery_signals import FIRST, HUNT_GAP, REACH, RELIC_DATA, SCAN_ENERGY, SQUAD_TAG, empty_mystery  # noqa: E402
from reputation import FACTIONS  # noqa: E402
from signal_data import ECHOES, EVENTS, MARKS  # noqa: E402

pg, Vec2 = main.pygame, main.Vec2
DT = 1 / 30


class MysteryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pg.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.player.credits = 50000; g.first_flight_active = lambda: False; self.clear()
        for s in g.systems: s.discovered = True

    def clear(self): g = self.g; g.enemies = []; g.traffic_ships = []; g.projectiles = []

    def signal(self, event, honest=True):
        g = self.g; g.docked = False; g.state = 'flight'; g.mystery['signal'] = {'event': event, 'pos': [1200.0, 900.0], 'honest': honest, 'scanned': False}
        if event not in g.mystery['seen']: g.mystery['seen'].append(event)
        g.player.pos = Vec2(1200, 900 + REACH / 2); g.open_signal()

    def hop(self, times=1):
        for _ in range(times): self.g.jump_to_system(2 if self.g.current_system != 2 else 1); self.clear()

    def test_every_effect_is_known(self):
        outcomes = [c[k] for e in EVENTS.values() for c in e['choices'] for k in ('good', 'bad') if k in c] + list(ECHOES.values())
        for text, effects in outcomes:
            self.assertTrue(text)
            for kind, *rest in effects:
                if kind == 'item': self.assertIn(rest[0], MATERIALS)
                elif kind == 'stand': self.assertIn(rest[0], FACTIONS)
                elif kind in ('mark', 'unmark'): self.assertIn(rest[0], MARKS)
                elif kind == 'echo': self.assertIn(rest[1], ECHOES)
                elif kind == 'ambush': self.assertTrue(all(k in ENEMY_STATS for k in rest[0]))
                else: self.assertIn(kind, ('credits', 'hurt'))
        self.assertTrue(all(e['scan'][1] for e in EVENTS.values() if e['honest'] < 1))

    def test_signals_are_rare_and_never_repeat(self):
        g = self.g; found = []
        for jump in range(1, 90):
            g.mystery['marks'].clear(); self.hop(); seen = len(g.mystery['seen'])
            if seen > len(found): found.append(jump)
        self.assertEqual(found[0], FIRST); self.assertEqual(sorted(g.mystery['seen']), sorted(EVENTS)); self.assertTrue(all(6 <= b - a <= 9 for a, b in zip(found, found[1:])), found)

    def test_every_choice_plays_through(self):
        g = self.g
        for event, data in EVENTS.items():
            for honest in (True, False):
                for i in range(len(data['choices'])):
                    g.mystery = empty_mystery(); self.clear(); g.player.hull = g.player.stats['hull_max']; self.signal(event, honest); g.draw(); self.assertTrue(g.scan_signal() or g.player.energy < SCAN_ENERGY); g.player.energy = 100; g.draw()
                    self.assertTrue(g.choose_signal(i)); g.draw(); self.assertIsNone(g.mystery['signal']); self.assertGreater(g.player.hull, 0); g.back(); self.assertEqual(g.state, 'flight'); self.hop(7); self.assertFalse(g.mystery['echoes'])
                    self.assertTrue(g.save_game('slot_1')); self.assertTrue(g.load_game(self.path / 'slot_1.json'))

    def test_bait_brings_attackers(self):
        g = self.g; self.signal('stranded', False); g.choose_signal(0); self.assertEqual(len(g.squad()), 3); g.back(); g.enemies = []; g.update_mystery(DT); self.assertEqual(g.mystery['squad'], '')
        self.signal('stranded', False); g.choose_signal(0); g.jump_to_system(2); self.assertFalse(any(e.name.startswith(SQUAD_TAG) for e in g.enemies)); self.assertEqual(g.mystery['squad'], '')

    def test_a_rescue_pays_off_later(self):
        g = self.g; self.signal('stranded'); g.choose_signal(0); self.assertFalse(g.mark('engineer')); before = g.player.credits; fares = 0
        for _ in range(4):
            old = g.player.credits; self.hop(); fares += old - g.player.credits
        self.assertEqual(g.player.credits + fares, before); self.assertTrue(g.mark('engineer')); g.docked = False
        g.player.hull = 10.0; g.update_mystery(2); self.assertGreater(g.player.hull, 10); healed = g.player.hull; g.spawn_enemy('raider_scout', g.player.pos + Vec2(300, 0), 1); g.update_mystery(2); self.assertEqual(g.player.hull, healed)
        g.enemies = []; g.player.hull = g.player.stats['hull_max'] * .7; g.update_mystery(2); self.assertEqual(g.player.hull, g.player.stats['hull_max'] * .7)

    def test_ignoring_a_signal_counts_as_moving_on(self):
        g = self.g; self.signal('stranded'); g.back(); g.jump_to_system(2); self.assertIsNone(g.mystery['signal']); self.assertEqual([e[1] for e in g.mystery['echoes']], ['crew_lost'])

    def test_a_grudge_is_settled_after_two_fights(self):
        g = self.g; self.signal('raider'); g.choose_signal(1); g.back(); g.busy_skies = lambda: False; self.assertEqual(g.mark('grudge'), 2)
        for left in (1, 0):
            self.hop(HUNT_GAP); g.update_mystery(20); self.assertTrue(g.squad()); g.enemies = []; g.update_mystery(DT); self.assertEqual(g.mark('grudge'), left)
        self.hop(HUNT_GAP + 1); g.update_mystery(20); self.assertFalse(g.squad())

    def test_running_from_a_grudge_does_not_settle_it(self):
        g = self.g; self.signal('raider'); g.choose_signal(1); g.back(); g.busy_skies = lambda: False; self.hop(HUNT_GAP); g.update_mystery(20); g.jump_to_system(2 if g.current_system != 2 else 1); g.update_mystery(DT); self.assertEqual(g.mark('grudge'), 2)

    def test_the_relic_gives_and_takes(self):
        g = self.g; self.signal('relic'); g.choose_signal(0); g.back(); g.busy_skies = lambda: False; data = g.player.inventory.get('research_data', 0); self.hop(4)
        self.assertEqual(g.player.inventory['research_data'], data + 4 * RELIC_DATA); g.update_mystery(20); self.assertTrue(any('Cult' in e.name for e in g.squad())); self.hop(3); self.assertFalse(g.mark('relic'))

    def test_the_mind_marks_sites(self):
        g = self.g; g.mystery['marks']['navigator'] = 1; self.hop(); known = sum(p.discovered for p in g.pois); g.tick_mystery(); self.assertGreaterEqual(sum(p.discovered for p in g.pois), known); self.assertTrue(any('mind' in n.text for n in g.notifications))

    def test_theft_takes_no_more_than_you_have(self):
        g = self.g; g.player.credits = 100; g.mystery['echoes'] = [[0, 'mind_theft']]; g.tick_mystery(); self.assertEqual(g.player.credits, 0)

    def test_the_recording_saves_the_ship_once(self):
        g = self.g; self.signal('recording'); g.choose_signal(0); g.back(); g.player.take_damage(99999); self.assertEqual(g.player.hull, 0); g.begin_destruction(); self.assertGreater(g.player.hull, 0); self.assertFalse(g.mark('foresight')); self.assertEqual(g.player.dead_timer, 0); self.assertTrue(g.player.can_fire())
        self.assertEqual(g.statistics['ships_lost'], 0); g.player.hull = 0; g.begin_destruction(); self.assertEqual(g.statistics['ships_lost'], 1)

    def test_healers_carry_better_paid_passengers(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); before = [p['fare'] for p in g.passenger_offers()]; g.mystery['marks']['healer'] = 1; self.assertTrue(all(b > a for a, b in zip(before, [p['fare'] for p in g.passenger_offers()])))

    def test_costs_are_charged_and_checked(self):
        g = self.g; self.signal('liner'); g.player.credits = 399; self.assertFalse(g.choose_signal(0)); self.assertIsNotNone(g.mystery['signal']); g.player.credits = 450; self.assertTrue(g.choose_signal(0)); self.assertEqual(g.player.credits, 50); self.assertTrue(g.mark('healer'))

    def test_interact_opens_the_signal(self):
        g = self.g; self.signal('mind'); g.back(); self.assertEqual(g.state, 'flight'); self.assertIn('Unknown signal', g.signal_line()); self.assertEqual(g.signal_prompt(), '[E] Look at the signal'); g.draw(); g.handle_flight_key(pg.K_e); self.assertEqual(g.state, 'mystery'); g.back(); self.assertIsNotNone(g.mystery['signal'])

    def test_station_screen_lists_what_stays(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.state = 'station'; g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=pg.K_x, unicode='x', mod=0)); self.assertEqual(g.state, 'mystery'); g.draw()
        g.mystery['marks'] = {name: 1 for name in MARKS}; g.mystery['echoes'] = [[99, 'proof']]; g.draw(); g.back(); self.assertEqual(g.state, 'station')

    def test_saves(self):
        g = self.g; self.signal('cache'); g.back(); g.mystery['marks']['grudge'] = 2; g.mystery['echoes'] = [[9, 'proof']]; self.assertTrue(g.save_game('slot_1')); kept = json.loads(json.dumps(g.mystery)); self.assertTrue(g.load_game(self.path / 'slot_1.json')); self.assertEqual(g.mystery, kept)
        data = json.loads((self.path / 'slot_1.json').read_text())
        for change in ({'signal': {}}, {'seen': []}, {'seen': ['x']}, {'marks': {'x': 1}}, {'marks': {'grudge': 0}}, {'echoes': [[1, 'x']]}, {'next': -1}, {'squad': 'x'}, {'hunt': 1.5}):
            bad = json.loads(json.dumps(data)); bad['mystery'].update(change); (self.path / 'b.json').write_text(json.dumps(bad)); self.assertFalse(g.load_game(self.path / 'b.json'), change)
        old = json.loads(json.dumps(data)); old['version'] = 47; del old['mystery']; (self.path / 'c.json').write_text(json.dumps(old)); self.assertTrue(g.load_game(self.path / 'c.json')); self.assertEqual((g.mystery['seen'], g.mystery['signal']), ([], None))


if __name__ == '__main__':
    unittest.main()

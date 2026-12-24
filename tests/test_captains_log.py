import copy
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
from captains_log import KINDS, LIMIT, MILESTONES, PAGE_SIZE  # noqa: E402
from long_echo import CHOICES  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class CaptainsLogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.first_flight_active = lambda: False; self.quiet(); g.player.credits = 50000

    def quiet(self): g = self.g; g.enemies = []; g.clear_traffic(); g.traffic.update(clock=600, arrivals=600)
    def dock(self): g = self.g; g.player.pos = Vec2(g.station_pos); g.docked = True; g.state = 'station'
    def texts(self, kind=None): return [e['text'] for e in self.g.log if kind in (None, e['kind'])]
    def last(self, kind=None): return self.texts(kind)[-1]

    def beat(self, kind):
        g = self.g; g.spawn_enemy(kind, g.player.pos + Vec2(600, 0), 1); e = g.enemies[-1]; e.hull = 0; e.alive = False; g.update(DT)

    def test_a_campaign_starts_its_log(self):
        g = self.g; self.assertEqual(self.texts(), ['Campaign started in Vesper-9, flying the Rustwing Scout.']); self.assertEqual(g.log[0]['at'], 0)
        g.write_log('ship', 'x'); g.new_game(); self.assertEqual(len(g.log), 1)

    def test_first_visits_only(self):
        g = self.g; g.docked = False; g.state = 'flight'; g.jump_to_system(1); self.assertEqual(self.last('travel'), 'First visit to Kharon Belt: difficulty 2, Asteroid Belt.'); self.assertEqual(g.log[-1]['system'], 'sys_1'); n = len(self.texts('travel'))
        self.quiet(); g.jump_to_system(0); self.quiet(); g.jump_to_system(1); self.assertEqual(len(self.texts('travel')), n)

    def test_warlords_and_their_trophies(self):
        self.beat('grim_voss'); self.assertIn('Defeated Grim Voss, Clan Reaver. Trophy: Reaver Fire Control.', self.texts('battle')); self.beat('grim_voss'); self.assertIn('Mk II', self.last('battle')); self.beat('grim_voss'); self.assertEqual(self.last('battle'), 'Defeated Grim Voss, Clan Reaver.')
        self.beat('raider_scout'); self.assertEqual(len(self.texts('battle')), 3); self.assertIn('First hostile destroyed.', self.texts('milestone'))

    def test_a_lost_ship_and_who_did_it(self):
        g = self.g; g.log_hurt('raider_gunship', 5); g.finished_by = 'raider_gunship'; g.begin_destruction(); self.assertEqual(self.last('battle'), 'Lost the Rustwing Scout. Brought down by: Raider Gunship.'); g.begin_destruction(); self.assertEqual(len(self.texts('battle')), 1)

    def test_ship_and_crew(self):
        g = self.g; self.dock(); g.player.inventory.update(research_data=50, weapon_parts=50, scrap=50); g.try_research(0); self.assertTrue(self.last('ship').startswith('Research finished: '))
        self.assertTrue(g.apply_fleet('shipyard', 1)); self.assertEqual(self.last('ship'), 'Bought the Viper Interceptor.'); n = len(self.texts('ship')); g.apply_fleet('shipyard', 0); g.apply_fleet('shipyard', 1); self.assertEqual(len(self.texts('ship')), n)
        pilot = g.wingman_roster()[0]; self.assertTrue(g.hire_wingman(pilot)); self.assertIn(pilot['name'] + ' joined your wing', self.last('ship')); g.dismiss_wingman(pilot); self.assertIn('left your wing after', self.last('ship'))

    def test_milestones_once_each(self):
        g = self.g; g.log.clear(); g.record_stat('jumps', 9, check=False); self.assertEqual(self.texts(), []); g.record_stat('jumps', 1, check=False); g.record_stat('jumps', 1, check=False); self.assertEqual(self.texts('milestone'), ['10 jumps made.'])
        g.record_stat('credits_earned', 60_000, check=False); self.assertEqual(self.last(), '50,000 credits earned.'); g.record_stat('distance', 10**6, check=False); self.assertEqual(len(g.log), 2)
        self.assertTrue(set(MILESTONES) <= set(g.statistics)); self.assertTrue(all(first or counts[0] > 1 for counts, first, _ in MILESTONES.values()))

    def test_levels_and_achievements(self):
        g = self.g; g.gain_xp(5000); self.assertTrue(self.last('milestone').startswith('Pilot level ')); g.record_stat('kills', 100); self.assertTrue(any(t.startswith('Achievement: ') for t in self.texts('milestone')))

    def test_stories(self):
        g = self.g; self.dock(); g.advance_expedition(); self.assertEqual(self.last('story'), 'New story: Operation Silent Forge.')
        g.set_operation_stage(1); self.assertEqual(self.last('story'), 'New story: Operation Long Echo.'); g.set_operation_stage(3); self.assertEqual(self.last('story'), 'Operation Long Echo: finished "Build a receiver".')
        g.operation['stage'] = 6; g.operation_problem = lambda: ''; g.choose_operation_ending('sell'); self.assertEqual(self.last('story'), 'Operation Long Echo: Sell the core. ' + CHOICES['sell'][1])
        g.begin_story_step('union', 1); self.assertTrue(self.last('story').startswith('New story: ')); g.begin_story_step('union', 2); self.assertIn(': finished "', self.last('story'))
        g.trophies['grim_voss'] = 1; g.advance_ashfall(); self.assertEqual(self.last('story'), 'New story: The Last Lantern.'); g.finish_ashfall_step(); self.assertEqual(self.last('story'), 'The Last Lantern: finished "Find the dead beacon".')

    def test_the_log_is_never_too_long(self):
        g = self.g; first = g.log[0]
        for i in range(LIMIT + 20): g.write_log('battle', f'{i}')
        self.assertEqual(len(g.log), LIMIT); self.assertIs(g.log[0], first); self.assertEqual(self.last(), str(LIMIT + 19)); self.assertTrue(g.save_game('slot_1')); g.write_log('ship', 'y' * 900); self.assertTrue(g.save_game('slot_1'))

    def test_the_screen(self):
        g = self.g; g.open_log(); g.draw(); g.back(); g.state = 'pause'; g.draw(); next(b for b in g.ui_buttons if b['label'] == "Captain's log")['action'](); self.assertEqual(g.state, 'captains_log')
        for i in range(PAGE_SIZE + 3): g.play_seconds += 60; g.write_log('battle', f'fight {i}')
        self.assertEqual(g.log_entries()[0]['text'], f'fight {PAGE_SIZE + 2}'); g.draw(); g.change_page(1); g.change_page(1); g.draw(); self.assertEqual(g.log_page, 1); g.turn_log(); self.assertEqual((g.log_page, g.log_entries()[0]), (0, g.log[0]))
        for kind in KINDS: g.choose_log(kind); g.draw(); self.assertTrue(all(e['kind'] == kind for e in g.log_entries()))
        g.back(); self.assertEqual(g.state, 'pause'); g.open_journal(); g.draw(); next(b for b in g.ui_buttons if b['label'] == "Captain's log")['action'](); g.back(); self.assertEqual(g.state, 'journal')

    def test_an_ironman_log_can_be_read_after_the_end(self):
        g = self.g; g.new_game({**g.campaign, 'ironman': True}); g.begin_destruction(); g.end_ironman_campaign(); g.draw(); next(b for b in g.ui_buttons if 'log' in b['label'])['action'](); g.draw(); self.assertIn('Lost the Rustwing Scout.', g.log[-1]['text']); n = len(g.log); g.write_log('ship', 'x'); self.assertEqual(len(g.log), n); g.back(); self.assertEqual(g.state, 'campaign_over')

    def test_new_game_plus_starts_again(self):
        g = self.g; g.trophies['warden_axiom'] = 1; g.player.owned_modules.add('axiom_lattice'); g.player.owned_ships.add('viper'); g.write_log('ship', 'x'); g.start_new_game_plus('viper'); self.assertEqual(g.log[0]['text'], 'NG+1 started in Vesper-9, flying the Viper Interceptor.'); self.assertNotIn('x', self.texts()); self.assertTrue(g.save_game('slot_1'))

    def test_saves_older_saves_and_bad_records(self):
        g = self.g; g.play_seconds = 4000.0; g.write_log('battle', 'A fight.'); want = copy.deepcopy(g.log); self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); g.new_game(); self.assertTrue(g.load_game(path)); self.assertEqual(g.log, want)
        good = json.loads(path.read_text()); old = copy.deepcopy(good); old['version'] = 41; del old['log']; log = g.prepare_load(old)['log']; self.assertEqual([e['text'] for e in log], ['This log begins 1 h 06 into the campaign, with 1 system visited.'])
        def edit(**kw): return lambda d: d['log'][-1].update(kw)
        for change in (lambda d: d.pop('log'), lambda d: d.update(log={}), edit(at=5000), edit(at=-1), edit(at='1'), edit(kind='gossip'), edit(system='sys_99'), edit(text=''), edit(text='z' * 301), edit(extra=1), lambda d: d['log'].reverse(), lambda d: d.update(log=d['log'][:1] * (LIMIT + 1))):
            bad = copy.deepcopy(good); change(bad)
            with self.assertRaises(ValueError): g.prepare_load(bad)


if __name__ == '__main__':
    unittest.main()

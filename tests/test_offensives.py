import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
from offensives import (ATTACK_HOLD, COOLDOWN_JUMPS, DEFENCE_HOLD, OFFENSIVE_JUMPS, REWARD_STANDING, WAVES,  # noqa: E402
                        empty_offensives, validate_offensives)
from territory import CONTESTED_HOLD, TAKEOVER_HOLD  # noqa: E402

Vec2 = main.Vec2


class OffensiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.session_id = 'offensive-test'
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.home = self.g.systems[0]
        self.g.reputation['standings'].update(union=0, helix=0, belt=0)

    def start(self, attacker='helix'):
        g = self.g
        g.territory[self.home.system_id] = {'owner': 'union', 'hold': CONTESTED_HOLD + 1}
        g.shift_territory(self.home.system_id, attacker)
        return g.offensive()

    def dock(self):
        g = self.g
        g.docked = True; g.player.pos = g.station_pos.copy(); g.player.vel = Vec2()
        g.open_menu('station')

    def undock(self):
        g = self.g
        g.back(); g.back() if g.state != 'flight' else None
        g.state, g.docked = 'flight', False
        g.player.pos = g.station_pos + Vec2(0, 300)
        g.enemies = [e for e in g.enemies if e.name.endswith('-hired') or '-hired ' in e.name]

    def clear_waves(self):
        g = self.g
        for _ in range(WAVES):
            for _ in range(400):
                if g.offensive() is None or g.offensive()['wave_active']:
                    break
                g.update(1 / 60)
            if g.offensive() is None:
                return
            self.assertTrue(g.wave_hostiles())
            for enemy in g.wave_hostiles():
                enemy.alive = False
            g.enemies = [e for e in g.enemies if e.alive]
            g.update(1 / 60)

    def test_contested_stations_start_one_offensive_at_a_time(self):
        g = self.g
        record = self.start('helix')
        self.assertEqual((record['station'], record['attacker'], record['defender'], record['jumps_left']),
                         (self.home.system_id, 'helix', 'union', OFFENSIVE_JUMPS))
        self.assertIn('launches an offensive on Vesper-9', g.notifications[0].text)
        self.assertIn('Battle for Vesper-9: 6 jumps left, choose a side', g.offensive_line())
        other = next(s for s in g.systems if s.has_station and s is not self.home)
        g.territory[other.system_id]['hold'] = CONTESTED_HOLD + 1
        g.shift_territory(other.system_id, 'helix' if g.territory[other.system_id]['owner'] != 'helix' else 'belt')
        self.assertEqual(g.offensive()['station'], self.home.system_id)       # Still the first one.
        # Unrest: the rival you stand best with attacks.
        g.offensives = empty_offensives()
        g.reputation['standings'].update(helix=5, belt=30)
        g.territory[self.home.system_id] = {'owner': 'union', 'hold': CONTESTED_HOLD + 1}
        record = g.activity_record(self.home.system_id)
        record['pressure'] = 6     # Contested unrest: hold 4 -> 3.
        g.sector_activity['jumps'] = 4
        record['left'] = 4
        g.erode_territory()
        self.assertEqual(g.offensive()['attacker'], 'belt')
        # A station that has just had an offensive gets a rest.
        g.offensives = {'active': None, 'cooldowns': {self.home.system_id: g.contract_board['jumps'] + COOLDOWN_JUMPS}}
        self.assertIsNone(self.start('helix'))

    def test_defending_wins_the_battle(self):
        g = self.g
        self.start('helix')
        self.dock()
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_0, mod=0)); g.handle_events()
        self.assertEqual(g.state, 'offensive')
        g.draw()
        labels = [b['label'] for b in g.ui_buttons]
        self.assertIn('Fight for Union', labels)
        self.assertIn('Fight for Helix', labels)
        self.assertTrue(g.choose_offensive_side('defend'))
        self.assertFalse(g.choose_offensive_side('attack'))     # The choice holds.
        g.draw()
        credits, data = g.player.credits, g.player.inventory['research_data']
        reward = g.offensive_reward()
        g.back(); self.assertEqual(g.state, 'station')
        self.undock()
        g.player.recovery_timer = 999
        g.update(1 / 60)
        self.assertTrue(g.offensive()['wave_active'])
        self.assertTrue(all(e.name.startswith('Helix-hired ') for e in g.wave_hostiles()))
        self.clear_waves()
        self.assertIsNone(g.offensive())
        self.assertEqual(g.territory[self.home.system_id], {'owner': 'union', 'hold': CONTESTED_HOLD + DEFENCE_HOLD})
        self.assertEqual(g.player.credits - credits, reward['credits'])
        self.assertEqual(g.player.inventory['research_data'] - data, reward['research_data'])
        self.assertEqual(g.reputation['standings']['union'], REWARD_STANDING)
        self.assertEqual(g.reputation['standings']['helix'], 0)     # Helping one side never costs with the other.
        self.assertGreater(g.offensives['cooldowns'][self.home.system_id], g.contract_board['jumps'])
        self.assertEqual(g.offensive_line(), '')

    def test_attacking_takes_the_station(self):
        g = self.g
        self.start('belt')
        self.dock()
        g.open_offensive()
        g.choose_offensive_side('attack')
        self.undock()
        g.player.recovery_timer = 999
        g.update(1 / 60)
        self.assertTrue(all(e.name.startswith('Union-hired ') for e in g.wave_hostiles()))
        self.clear_waves()
        self.assertEqual(g.territory[self.home.system_id], {'owner': 'belt', 'hold': ATTACK_HOLD})
        self.assertEqual(g.reputation['standings']['belt'], REWARD_STANDING)

    def test_the_deadline_and_handovers_decide_unsettled_battles(self):
        g = self.g
        self.start('helix')
        self.dock(); g.choose_offensive_side('defend')
        self.undock(); g.player.recovery_timer = 999
        g.update(1 / 60)
        self.assertTrue(g.wave_hostiles())
        # Leaving the system: the wave waits there, and the clock runs on every jump.
        target = next(i for i, s in enumerate(g.systems) if i and s.has_station)
        g.systems[target].discovered = True
        g.player.credits = 100000
        g.jump_to_system(target)
        self.assertEqual(g.offensive()['jumps_left'], OFFENSIVE_JUMPS - 1)
        for _ in range(OFFENSIVE_JUMPS - 2):
            g.tick_offensive()
        self.assertEqual(g.offensive()['jumps_left'], 1)
        self.assertTrue(any('-hired ' in e['name'] for e in g.system_states[self.home.system_id]['enemies']))
        g.tick_offensive()                       # Still contested at the deadline: the attacker takes it.
        self.assertIsNone(g.offensive())
        self.assertEqual(g.territory[self.home.system_id], {'owner': 'helix', 'hold': TAKEOVER_HOLD})
        self.assertFalse(any('-hired ' in e['name'] for e in g.system_states[self.home.system_id]['enemies']))
        # A firm hold at the deadline keeps the station.
        g.offensives = empty_offensives()
        self.start('belt')
        g.territory[self.home.system_id]['hold'] = 6
        for _ in range(OFFENSIVE_JUMPS):
            g.tick_offensive()
        self.assertEqual(g.territory[self.home.system_id]['owner'], 'union')
        # Contracts can hand the station over mid-offensive, which ends it.
        g.offensives = empty_offensives()
        self.start('belt')
        g.territory[self.home.system_id]['hold'] = 1
        g.shift_territory(self.home.system_id, 'belt')
        self.assertIsNone(g.offensive())
        self.assertEqual(g.territory[self.home.system_id]['owner'], 'belt')

    def test_saves(self):
        g = self.g
        self.start('helix')
        self.dock(); g.choose_offensive_side('attack')
        g.offensive()['waves_done'] = 1
        expected = copy.deepcopy(g.offensives)
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(g.offensives, empty_offensives())
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(g.offensives, expected)
        data = copy.deepcopy(g.snapshot())
        data['version'] = 25; del data['offensives']
        self.assertEqual(g.prepare_load(data)['offensives'], empty_offensives())
        good = g.snapshot()['offensives']
        bad = [None, {}, dict(good, cooldowns={'nowhere': 3}), dict(good, cooldowns={self.home.system_id: -1})]
        for change in ({'station': g.systems[2].system_id}, {'attacker': 'raiders'}, {'attacker': 'union', 'defender': 'union'},
                       {'jumps_left': 0}, {'jumps_left': OFFENSIVE_JUMPS + 1}, {'side': 'watch'}, {'waves_done': WAVES},
                       {'wave_active': 1}, {'side': None, 'waves_done': 1}, {'extra': 1}):
            bad.append(dict(good, active=dict(good['active'], **change)))
        for raw in bad:
            with self.assertRaises((ValueError, TypeError, KeyError)):
                validate_offensives(copy.deepcopy(raw), g.systems)
        data = copy.deepcopy(g.snapshot()); del data['offensives']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)


if __name__ == '__main__':
    unittest.main()

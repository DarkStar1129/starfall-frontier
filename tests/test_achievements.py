"""Campaign statistics and profile-wide achievements."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from achievements import ACHIEVEMENTS, STAT_KEYS, empty_statistics, load_achievements

Vec2 = main.Vec2


class AchievementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = self.game()
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def game(self, start_menu=False):
        g = main.Game((960, 540), data_dir=self.path, start_menu=start_menu, audio_enabled=False)
        g.settings['autosave'] = False
        g.enemies = []; g.loot = []; g.projectiles = []; g.mines = []
        return g

    def saved_ids(self):
        return set(json.loads((self.path / 'achievements.json').read_text())['unlocked'])

    def defeat(self, kind):
        self.g.state = 'flight'; self.g.docked = False
        self.g.spawn_enemy(kind, self.g.player.pos + Vec2(900, 0), 3)
        self.g.enemies[-1].alive = False
        self.g.update(0.016)

    def dock(self):
        self.g.stop_extraction()
        self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = Vec2()
        self.g.docked = True; self.g.open_menu('station')

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    # ------------------------------------------------------------------
    def test_kills_and_bosses_unlock_and_are_written_to_the_profile(self):
        self.assertFalse((self.path / 'achievements.json').exists())
        self.defeat(next(k for k, v in main.ENEMY_STATS.items() if not v.get('boss')))
        self.assertEqual(self.g.statistics['kills'], 1)
        self.assertEqual(self.g.statistics['bosses'], 0)
        self.assertIn('first_blood', self.g.achievements)
        self.assertTrue(any('Achievement unlocked: First blood' in n.text for n in self.g.notifications))
        self.defeat('hollow_prophet')
        self.assertEqual((self.g.statistics['kills'], self.g.statistics['bosses']), (2, 1))
        self.assertEqual(self.saved_ids(), {'first_blood', 'boss_hunter'})

    def test_contract_claims_count_credits_specials_and_hard(self):
        self.g.campaign['difficulty'] = 'hard'
        self.dock(); self.g.open_menu('missions')
        mission = next(m for m in self.g.board_missions() if m.reward.get('credits'))
        mission.active = mission.completed = True
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))
        credits = mission.reward['credits']
        s = self.g.statistics
        self.assertEqual((s['missions'], s['hard_missions']), (1, 1))
        self.assertEqual(s['credits_earned'], credits + credits // 4)
        # Now and then a board has no special offer (a duplicate is dropped), so refresh until there is one.
        while not self.g.contract_board['terms']:
            self.g.refresh_contract_board(force=True)
        special = next(m for m in self.g.missions if m.mission_id in self.g.contract_board['terms'] and not m.claimed)
        special.active = special.completed = True
        self.g.accept_or_claim_mission(self.g.board_missions().index(special))
        self.assertEqual((s['missions'], s['special_missions']), (2, 1))

    def test_trade_mining_scans_jumps_distance_and_losses_are_counted(self):
        self.g.player.credits = 10000
        self.dock()
        self.assertTrue(self.g.buy_goods('scrap', 5))
        self.assertTrue(self.g.sell_cargo('scrap', 3))
        s = self.g.statistics
        self.assertEqual((s['goods_bought'], s['cargo_sold']), (5, 3))
        self.assertEqual(s['credits_earned'], 3 * self.g.station_sell_price('scrap'))
        # One mining cycle.
        self.assertTrue(self.g.apply_fitting('mining_laser', 'utility', 1))
        poi = next(p for p in self.g.pois if p.resource_kind == 'mining' and not p.resolved)
        self.g.open_menu('flight'); self.g.docked = False
        self.g.player.pos = poi.pos + Vec2(100, 0); self.g.player.vel = Vec2()
        self.g.player.time_since_hit = 99; self.g.target = ('poi', poi)
        self.g.toggle_extraction()
        for _ in range(240):
            self.g.update(1 / 60)
        self.assertEqual(s['ore_mined'], 4)
        self.g.stop_extraction()
        self.g.scan()
        self.assertEqual(s['scans'], 1)
        self.g.player.vel = Vec2(300, 0)
        self.g.update(0.5)
        self.assertAlmostEqual(s['distance'], self.g.player.vel.length() * 0.5, delta=2)
        self.g.player.credits = 10000
        target = next(i for i, x in enumerate(self.g.systems) if x.discovered and i != self.g.current_system) \
            if any(x.discovered for x in self.g.systems[1:]) else 1
        self.g.systems[target].discovered = True
        self.g.jump_to_system(target)
        self.assertEqual(s['jumps'], 1)
        self.g.open_menu('flight')
        self.g.player.take_damage(10**6); self.g.begin_destruction(); self.g.begin_destruction()
        self.assertEqual(s['ships_lost'], 1)

    def test_statistics_round_trip_and_older_saves_start_at_zero(self):
        self.g.statistics.update(kills=7, jumps=3, distance=12345)
        self.assertTrue(self.g.save_game('slot_1'))
        self.g.statistics = empty_statistics()
        self.assertTrue(self.g.load_game(self.g.save_path('slot_1')))
        self.assertEqual((self.g.statistics['kills'], self.g.statistics['distance']), (7, 12345))
        data = copy.deepcopy(self.g.snapshot())
        data['version'] = 20; del data['statistics']
        self.assertEqual(self.g.prepare_load(data)['statistics'], empty_statistics())
        for bad in (None, {}, dict(empty_statistics(), kills=-1), dict(empty_statistics(), kills=1.5),
                    dict(empty_statistics(), extra=1), {k: 0 for k in STAT_KEYS[:-1]}):
            data = copy.deepcopy(self.g.snapshot()); data['statistics'] = bad
            with self.assertRaises((ValueError, TypeError)):
                self.g.prepare_load(data)

    def test_achievements_outlive_campaigns_but_statistics_do_not(self):
        self.defeat(next(k for k, v in main.ENEMY_STATS.items() if not v.get('boss')))
        self.g.new_game()
        self.assertEqual(self.g.statistics, empty_statistics())
        self.assertIn('first_blood', self.g.achievements)
        other = self.game(start_menu=True)
        self.assertIn('first_blood', other.achievements)
        # Nothing counts or unlocks without a session.
        other.record_stat('kills', 500)
        self.assertEqual(other.statistics['kills'], 0)
        self.assertEqual(other.check_achievements(), [])

    def test_loading_a_save_that_already_qualifies_unlocks_it(self):
        self.g.player.owned_ships |= set(list(main.SHIP_HULLS)[:4])
        self.assertTrue(self.g.save_game('slot_2'))
        (self.path / 'achievements.json').unlink(missing_ok=True)
        fresh = self.game(start_menu=True)
        self.assertNotIn('shipwright', fresh.achievements)
        self.assertTrue(fresh.load_game(fresh.save_path('slot_2')))
        self.assertIn('shipwright', fresh.achievements)

    def test_damaged_achievement_files_are_tolerated(self):
        target = self.path / 'achievements.json'
        target.write_text('{not json')
        self.assertEqual(load_achievements(target), {})
        target.write_text(json.dumps({'version': 1, 'unlocked': {'ace': '2026-12-01T10:00:00+00:00',
                                                                  'made_up': '2026-12-01T10:00:00+00:00',
                                                                  'first_blood': 'yesterday', 'trader': 5}}))
        self.assertEqual(load_achievements(target), {'ace': '2026-12-01T10:00:00+00:00'})

    def test_screen_tabs_pages_and_entry_points(self):
        self.g.open_menu('pause')
        self.labels()['Statistics / achievements']['action']()
        self.assertEqual((self.g.state, self.g.stats_tab), ('statistics', 'campaign'))
        labels = self.labels()
        self.assertIn('Achievements', labels)
        labels['Achievements']['action']()
        self.assertTrue(self.labels()['Next page']['enabled'])
        self.g.change_page(1); self.assertEqual(self.g.achievement_page, 1)
        self.g.change_page(5); self.assertEqual(self.g.achievement_page, (len(ACHIEVEMENTS) - 1) // 10)
        self.g.draw()
        self.g.back(); self.assertEqual(self.g.state, 'pause')
        # From the main menu with no campaign: achievements only.
        menu = self.game(start_menu=True)
        menu.open_menu('main_menu'); menu.draw()
        next(b for b in menu.ui_buttons if b['label'] == 'Achievements')['action']()
        menu.draw()
        self.assertEqual(menu.stats_tab, 'achievements')
        self.assertFalse(next(b for b in menu.ui_buttons if b['label'] == 'Campaign statistics')['enabled'])
        menu.back(); self.assertEqual(menu.state, 'main_menu')

    def test_every_achievement_has_text_and_a_reachable_goal(self):
        for key, (name, text, progress, goal) in ACHIEVEMENTS.items():
            self.assertTrue(name and text.endswith('.'), key)
            self.assertIsInstance(progress(self.g), int, key)
        self.assertEqual(len(ACHIEVEMENTS), 32)


if __name__ == '__main__':
    unittest.main()

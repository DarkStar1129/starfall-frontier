"""Campaign difficulty and ironman mode: effects, the new-game menu, save rules and the end of a run."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from campaign_mode import (DIFFICULTIES, IRONMAN_SLOT, campaign_label, default_campaign,
                           validate_campaign)


class CampaignModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=True)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0))
        self.g.handle_events()

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    def click(self, label):
        button = self.labels()[label]
        self.assertTrue(button['enabled'], label)
        rect = self.g.viewport(); cx, cy = button['rect'].center
        pos = (round(rect.x + cx / 1280 * rect.w), round(rect.y + cy / 720 * rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.g.handle_events()

    def start(self, difficulty='Standard', ironman=False):
        self.click('New game')
        self.assertEqual(self.g.state, 'new_campaign')
        self.click(difficulty)
        if ironman:
            self.click('Ironman: Off')
        label = difficulty + (' / Ironman' if ironman else '')
        self.click('Start: ' + label)
        self.assertEqual(self.g.state, 'flight')
        self.assertTrue(self.g.session_active)

    def ironman_path(self):
        return self.g.save_path(IRONMAN_SLOT)

    def destroy(self):
        self.g.player.take_damage(10**6)
        self.g.begin_destruction()
        self.g.update_destruction(60)

    # ------------------------------------------------------------------
    def test_new_game_menu_starts_the_chosen_campaign(self):
        self.start('Hard')
        self.assertEqual(self.g.campaign, {'difficulty': 'hard', 'ironman': False, 'cycle': 0})
        self.assertFalse(self.ironman_path().exists())
        # Back from the menu returns to the main menu without starting anything.
        self.g.open_menu('main_menu'); self.click('New game'); self.click('Confirm')
        self.assertEqual(self.g.state, 'new_campaign')
        self.click('Back'); self.assertEqual(self.g.state, 'main_menu')
        self.assertEqual(self.g.campaign['difficulty'], 'hard')

    def test_difficulty_scales_damage_wrecks_and_mission_pay(self):
        self.start('Standard')
        base = self.g.hostile_damage_scale()
        self.assertEqual(self.g.mission_bonus_credits(200), 0)
        for key in ('relaxed', 'hard'):
            self.g.campaign['difficulty'] = key
            self.assertAlmostEqual(self.g.hostile_damage_scale(), base * DIFFICULTIES[key]['damage'])
        self.assertEqual(self.g.mission_bonus_credits(201), 50)
        dropped = {}
        for key in ('relaxed', 'standard', 'hard'):
            self.g.campaign['difficulty'] = key
            self.g.player.inventory['scrap'] = 40; self.g.player.inventory['ore'] = 0
            dropped[key] = self.g.leave_cargo_wreck(self.g.player.pos.copy()).get('scrap', 0)
        self.assertLess(dropped['relaxed'], dropped['standard'])
        self.assertLess(dropped['standard'], dropped['hard'])

    def test_hard_bonus_is_paid_when_a_mission_is_claimed(self):
        self.start('Hard')
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy(); self.g.open_menu('missions')
        mission = next(m for m in self.g.board_missions() if m.reward.get('credits'))
        mission.active = True; mission.completed = True
        before = self.g.player.credits
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))
        credits = mission.reward['credits']
        self.assertEqual(self.g.player.credits - before, credits + credits // 4)

    def test_pause_menu_cycles_difficulty_except_in_ironman(self):
        self.start('Relaxed')
        self.key(main.pygame.K_ESCAPE); self.assertEqual(self.g.state, 'pause')
        self.click('Difficulty: Relaxed')
        self.assertEqual(self.g.campaign['difficulty'], 'standard')
        self.assertIn('Difficulty: Standard', self.labels())
        self.g.cycle_difficulty(); self.g.cycle_difficulty()
        self.assertEqual(self.g.campaign['difficulty'], 'relaxed')
        self.g.campaign['ironman'] = True
        self.g.cycle_difficulty()
        self.assertEqual(self.g.campaign['difficulty'], 'relaxed')
        buttons = self.labels()
        self.assertFalse(buttons['Difficulty: Relaxed']['enabled'])
        self.assertFalse(buttons['Save game']['enabled'])
        self.assertFalse(buttons['Load game']['enabled'])

    def test_ironman_saves_only_to_its_own_slot(self):
        self.start('Standard', ironman=True)
        self.assertTrue(self.ironman_path().exists(), 'campaign start is saved')
        self.assertEqual(json.loads(self.ironman_path().read_text())['campaign'],
                         {'difficulty': 'standard', 'ironman': True, 'cycle': 0})
        self.key(main.pygame.K_F5)
        self.assertFalse(self.g.save_path('quicksave').exists())
        self.assertFalse(self.g.save_game('slot_1'))
        self.assertFalse(self.g.save_path('slot_1').exists())
        self.g.open_saves('load'); self.assertEqual(self.g.state, 'flight')
        # Autosaves go to the ironman slot even with the autosave setting off.
        self.g.player.credits = 4321
        self.assertTrue(self.g.autosave('checkpoint'))
        self.assertEqual(json.loads(self.ironman_path().read_text())['player']['credits'], 4321)
        self.assertFalse(any(self.g.save_path(f'autosave_{i}').exists() for i in (1, 2, 3)))
        # F9 cannot rewind the run.
        self.g.player.credits = 1
        self.key(main.pygame.K_F9)
        self.assertEqual(self.g.player.credits, 1)

    def test_normal_campaigns_cannot_write_the_ironman_slot(self):
        self.start('Standard')
        self.assertFalse(self.g.save_game(IRONMAN_SLOT))
        self.assertFalse(self.ironman_path().exists())

    def test_leaving_an_ironman_run_saves_and_it_resumes_from_the_main_menu(self):
        self.start('Hard', ironman=True)
        self.g.player.credits = 777
        self.key(main.pygame.K_ESCAPE)
        self.click('Main menu (saves)')
        self.assertEqual(self.g.state, 'main_menu')
        self.assertFalse(self.g.session_active)
        self.click('Continue latest save')
        self.assertEqual(self.g.player.credits, 777)
        self.assertEqual(self.g.campaign, {'difficulty': 'hard', 'ironman': True, 'cycle': 0})
        self.assertTrue(self.g.session_active)
        self.g.player.credits = 888
        self.g.request_quit()
        self.assertTrue(self.g.quit_requested)
        self.assertEqual(json.loads(self.ironman_path().read_text())['player']['credits'], 888)

    def test_losing_the_ship_ends_an_ironman_run_and_deletes_its_save(self):
        self.start('Standard')
        self.g.save_game('slot_1')
        self.g.open_menu('main_menu'); self.click('New game'); self.click('Confirm')
        self.click('Ironman: Off'); self.click('Start: Standard / Ironman')
        self.g.autosave('checkpoint')
        self.assertTrue(Path(str(self.ironman_path()) + '.bak').exists())
        self.destroy()
        self.assertEqual(self.g.state, 'campaign_over')
        self.assertFalse(self.g.session_active)
        self.assertFalse(self.ironman_path().exists())
        self.assertFalse(Path(str(self.ironman_path()) + '.bak').exists())
        self.assertTrue(self.g.save_path('slot_1').exists())
        self.assertIn('Standard / Ironman', self.g.campaign_summary['label'])
        self.click('Main menu'); self.assertEqual(self.g.state, 'main_menu')

    def test_quitting_mid_explosion_still_ends_the_run(self):
        self.start('Standard', ironman=True)
        self.g.player.take_damage(10**6)
        self.g.begin_destruction()
        self.g.request_quit()
        self.assertTrue(self.g.quit_requested)
        self.assertFalse(self.ironman_path().exists())

    def test_a_normal_run_still_recovers_the_ship(self):
        self.start('Hard')
        self.destroy()
        self.assertEqual(self.g.state, 'flight')
        self.assertTrue(self.g.session_active)
        self.assertGreater(self.g.player.hull, 0)

    def test_campaign_round_trips_and_old_saves_load_as_standard(self):
        self.start('Relaxed')
        self.assertTrue(self.g.save_game('slot_2'))
        self.g.campaign = default_campaign()
        self.assertTrue(self.g.load_game(self.g.save_path('slot_2')))
        self.assertEqual(self.g.campaign['difficulty'], 'relaxed')
        data = copy.deepcopy(self.g.snapshot())
        data['version'] = 19; del data['campaign']
        self.assertEqual(self.g.prepare_load(data)['campaign'], default_campaign())
        for bad in (None, {'difficulty': 'brutal', 'ironman': False}, {'difficulty': 'hard', 'ironman': 1},
                    {'difficulty': 'hard'}, {'difficulty': 'hard', 'ironman': False, 'extra': 1}):
            data = copy.deepcopy(self.g.snapshot()); data['campaign'] = bad
            with self.assertRaises((ValueError, TypeError, KeyError)):
                self.g.prepare_load(data)

    def test_labels_and_save_rows_name_the_campaign(self):
        self.assertEqual(campaign_label({'difficulty': 'hard', 'ironman': True}), 'Hard / Ironman')
        self.assertEqual(validate_campaign(default_campaign()), default_campaign())
        self.start('Hard', ironman=True)
        self.g.refresh_saves()
        row = next(r for r in self.g.save_rows if r['key'] == IRONMAN_SLOT)
        self.assertIn('Hard / Ironman', self.g.save_description(row))


if __name__ == '__main__':
    unittest.main()

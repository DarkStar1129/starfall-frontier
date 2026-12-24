"""New Game+: unlocked by the Warden of Axiom, keeps trophies and one hull, scales the next cycle."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from boss_gear import earned_modules
from campaign_mode import IRONMAN_SLOT, campaign_label, default_campaign
from fitting import fitting_errors
from new_game_plus import DAMAGE_STEP, HULL_STEP, HULLS_PER_PAGE, PAY_STEP
from ships import Enemy

Vec2 = main.Vec2


class NewGamePlusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.new_game()

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    def press(self, label):
        button = self.labels()[label]
        self.assertTrue(button['enabled'], label)
        button['action']()

    def beat_warden(self):
        self.g.unlock_blueprint_from_boss('warden_axiom')

    def begin(self, hull=None):
        g = self.g
        g.open_pause()
        self.press('New Game+')
        self.assertEqual(g.state, 'new_game_plus')
        if hull:
            self.press(g.catalog['ships'][hull]['name'])
        cycle = g.ng_cycle() + 1
        self.press(f'Begin NG+{cycle}')
        self.assertEqual(g.state, 'confirm')
        g.confirm_action()
        self.assertEqual(g.ng_cycle(), cycle)

    # ------------------------------------------------------------------
    def test_locked_until_the_warden_falls(self):
        g = self.g
        g.open_pause()
        self.assertNotIn('New Game+', self.labels())
        g.open_new_game_plus()
        self.assertEqual(g.state, 'pause')
        self.assertIn('Warden of Axiom', g.notifications[0].text)
        g.unlock_blueprint_from_boss('grim_voss')
        self.assertFalse(g.new_game_plus_unlocked())
        self.beat_warden()
        self.assertTrue(any('New Game+ unlocked' in n.text for n in g.notifications))
        self.assertIn('New Game+', self.labels())
        # A second Warden kill does not repeat the announcement.
        g.notifications = []
        self.beat_warden()
        self.assertFalse(any('New Game+ unlocked' in n.text for n in g.notifications))

    def test_keeps_trophies_and_one_hull_and_resets_the_rest(self):
        g = self.g
        g.campaign['difficulty'] = 'hard'
        g.unlock_blueprint_from_boss('grim_voss')
        self.beat_warden()
        g.player.owned_ships |= {'viper', 'bulwark'}
        g.player.credits = 55555
        g.player.unlocked_research.add('salvage_drone')
        g.player.inventory['ore'] = 40
        g.record_stat('kills', 30, check=False)
        trophies = dict(g.trophies)
        self.begin('bulwark')
        p = g.player
        self.assertEqual(g.trophies, trophies)
        self.assertEqual(p.ship_id, 'bulwark')
        self.assertEqual(p.owned_ships, {'rustwing', 'bulwark'})
        self.assertEqual(p.owned_modules & earned_modules(trophies), earned_modules(trophies))
        self.assertIn('axiom_lattice', p.owned_modules)
        self.assertEqual(p.credits, 160)
        self.assertEqual(p.unlocked_research, set())
        self.assertNotIn('void_lance', p.owned_weapons)
        self.assertEqual(p.inventory['ore'], 0)
        self.assertEqual(g.statistics['kills'], 0)
        self.assertEqual(p.hull, p.stats['hull_max'])
        self.assertEqual(fitting_errors(p, g.catalog['modules'], g.catalog['weapons']), [])
        self.assertEqual(g.campaign, {'difficulty': 'hard', 'ironman': False, 'cycle': 1})
        self.assertEqual(campaign_label(g.campaign), 'Hard / NG+1')
        self.assertEqual((g.state, g.current_system, g.first_flight['state']), ('flight', 0, 'off'))
        self.assertIn('new_horizons', g.achievements)
        # The trophies fit for free in the new campaign, and it saves and loads.
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual((g.ng_cycle(), g.player.ship_id, g.trophies), (1, 'bulwark', trophies))
        g.refresh_saves()
        self.assertIn('Hard / NG+1', g.save_description(g.save_row('slot_1')))

    def test_hostiles_toughen_and_pay_rises_each_cycle(self):
        g = self.g
        first_run = sorted(e.hull_max for e in g.enemies)
        plain = Enemy('raider_gunship', Vec2(), 2)
        base_damage = g.hostile_damage_scale()
        base_bonus = g.mission_bonus_credits(1000)
        self.beat_warden()
        self.begin()
        g.spawn_enemy('raider_gunship', Vec2(900, 900), 2)
        tough = g.enemies[-1]
        self.assertAlmostEqual(tough.hull_max, plain.hull_max * (1 + HULL_STEP))
        self.assertAlmostEqual(tough.shield, plain.shield_max * (1 + HULL_STEP))
        self.assertGreater(tough.score, plain.score)
        self.assertAlmostEqual(g.hostile_damage_scale(), base_damage * (1 + DAMAGE_STEP))
        self.assertEqual(g.mission_bonus_credits(1000) - base_bonus, int(1000 * PAY_STEP))
        # The system generated at the start of the cycle is already tougher.
        natives = sorted(e.hull_max for e in g.enemies if e is not tough)
        self.assertTrue(first_run)
        self.assertEqual(len(natives), len(first_run))
        for now, before in zip(natives, first_run):
            self.assertAlmostEqual(now, before * (1 + HULL_STEP))
        # Saved hostiles keep their values: loading does not scale them twice.
        self.assertTrue(g.save_game('slot_2', 'Manual slot 2'))
        hulls = sorted(e.hull_max for e in g.enemies)
        self.assertTrue(g.load_game(g.save_path('slot_2')))
        self.assertEqual(sorted(e.hull_max for e in g.enemies), hulls)
        # Boss summons are toughened when they join the fight.
        summoned = g.scale_hostile(Enemy('mining_drone', Vec2(), 1))
        self.assertAlmostEqual(summoned.hull_max, Enemy('mining_drone', Vec2(), 1).hull_max * (1 + HULL_STEP))
        # A second cycle stacks.
        self.beat_warden()
        self.begin()
        g.spawn_enemy('raider_gunship', Vec2(900, 900), 2)
        self.assertAlmostEqual(g.enemies[-1].hull_max, plain.hull_max * (1 + 2 * HULL_STEP))
        self.assertEqual(g.trophies['warden_axiom'], 2)
        self.assertIn('axiom_lattice_mk2', g.player.owned_modules)

    def test_screen_lists_owned_hulls_in_pages_and_back_returns_to_pause(self):
        g = self.g
        self.beat_warden()
        g.player.owned_ships = set(g.catalog['ships'])
        g.player.ship_id = 'horizon'
        g.open_new_game_plus()
        names = {h['name'] for h in g.catalog['ships'].values()}

        def hull_buttons():
            return [label for label in self.labels() if label in names or label.startswith('Keep: ')]
        # Thirteen hulls, six a page: the current one opens on its own page.
        self.assertEqual(g.ng_page, 1)
        self.assertIn('Keep: Horizon Explorer', hull_buttons())
        self.assertEqual(len(hull_buttons()), HULLS_PER_PAGE)
        self.press('Next')
        self.assertEqual(len(hull_buttons()), 13 - 2 * HULLS_PER_PAGE)
        self.assertFalse(self.labels()['Next']['enabled'])
        self.press('Previous')
        self.press('Previous')
        self.assertEqual(len(hull_buttons()), HULLS_PER_PAGE)
        self.press('Viper Interceptor')
        self.assertEqual(g.ng_hull, 'viper')
        g.back()
        self.assertEqual(g.state, 'pause')
        # A hull the player does not own cannot be kept.
        g.player.owned_ships = {'rustwing'}
        self.assertFalse(g.start_new_game_plus('bastion'))
        self.assertEqual(g.ng_cycle(), 0)

    def test_ironman_campaigns_continue_as_ironman(self):
        g = self.g
        g.new_game({'difficulty': 'standard', 'ironman': True, 'cycle': 0})
        self.beat_warden()
        g.open_pause()
        self.press('New Game+')
        self.press('Begin NG+1')
        self.assertIn('ironman save becomes the new campaign', g.pending_confirmation['body'])
        g.confirm_action()
        saved = json.loads(g.save_path(IRONMAN_SLOT).read_text())
        self.assertEqual(saved['campaign'], {'difficulty': 'standard', 'ironman': True, 'cycle': 1})
        self.assertEqual(saved['trophies']['warden_axiom'], 1)

    def test_older_saves_load_as_a_first_run_and_bad_cycles_are_refused(self):
        g = self.g
        data = copy.deepcopy(g.snapshot())
        data['version'] = 22
        data['campaign'] = {'difficulty': 'hard', 'ironman': False}
        self.assertEqual(g.prepare_load(data)['campaign'], {'difficulty': 'hard', 'ironman': False, 'cycle': 0})
        data['version'] = 19; del data['campaign']
        self.assertEqual(g.prepare_load(data)['campaign'], default_campaign())
        for bad in ({'difficulty': 'hard', 'ironman': False}, dict(default_campaign(), cycle=-1),
                    dict(default_campaign(), cycle=100), dict(default_campaign(), cycle=1.0),
                    dict(default_campaign(), cycle='1'), dict(default_campaign(), cycle=True)):
            data = copy.deepcopy(g.snapshot()); data['campaign'] = bad
            with self.assertRaises((ValueError, TypeError, KeyError)):
                g.prepare_load(data)
        # A save from before New Game+ still shows its difficulty in the save list.
        self.assertTrue(g.save_game('slot_3', 'Manual slot 3'))
        raw = json.loads(g.save_path('slot_3').read_text())
        raw['version'] = 22; raw['campaign'] = {'difficulty': 'hard', 'ironman': False}
        g.save_path('slot_3').write_text(json.dumps(raw))
        g.refresh_saves()
        self.assertIn('(Hard)', g.save_description(g.save_row('slot_3')))
        self.assertTrue(g.load_game(g.save_path('slot_3')))

    def test_the_last_cycle_stops_offering_more(self):
        g = self.g
        g.campaign['cycle'] = 99
        self.beat_warden()
        self.assertFalse(g.new_game_plus_unlocked())
        g.campaign['cycle'] = 98
        self.assertTrue(g.start_new_game_plus('rustwing'))
        self.assertEqual(g.ng_cycle(), 99)
        g.open_menu('new_game_plus'); g.draw()   # Draws even when reached directly.


if __name__ == '__main__':
    unittest.main()

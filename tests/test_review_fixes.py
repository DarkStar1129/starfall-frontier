"""Regressions for the v3.26 review: completable contracts, validated saves, quiet
autosaves, hidden-site hints, rebinding-aware hints, headless launch, and travel rules."""
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import pygame
from contracts import contract_site_available
from preferences import rebind
from route_planner import plan_route, JUMP_REACH

GAME_DIR = Path(main.__file__).resolve().parent


class ReviewFixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=True, audio_enabled=False)
        self.g.settings['autosave'] = False
        self.g.new_game()

    def dock(self):
        self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = main.Vec2()
        self.g.docked = True; self.g.state = 'station'

    def accept(self, mission):
        self.dock()
        available = [m for m in self.g.missions if not m.claimed]
        self.g.accept_or_claim_mission(available.index(mission))
        self.assertTrue(mission.active)

    def system_index(self, mission):
        return next(i for i, s in enumerate(self.g.systems) if s.system_id == mission.system_id)

    def visit(self, index):
        """Enter a system the way a jump does, without travel costs or route rules."""
        self.g.store_current_system_state(); self.g.current_system = index
        self.g.docked = False; self.g.state = 'flight'; self.g.player.pos = main.Vec2(2800, 3010)
        self.g.generate_system_contents(self.g.systems[index])

    def frames(self, count):
        with patch('pygame.key.get_pressed', return_value=defaultdict(bool)), \
             patch('pygame.mouse.get_pressed', return_value=(False, False, False)):
            for _ in range(count):
                self.g.update(1 / 60)

    # --- Contracts -----------------------------------------------------------------
    def test_starting_station_site_contract_can_be_completed(self):
        mission = next(m for m in self.g.missions if m.mission_id == 'site_sys_0')
        self.assertFalse(contract_site_available(mission, self.g.pois))  # the original v3.26 defect
        self.accept(mission)
        site = next(p for p in self.g.pois if p.type == mission.target and not p.resolved)
        self.assertTrue(site.discovered)
        self.g.docked = False; self.g.state = 'flight'; self.g.player.pos = site.pos.copy()
        self.g.activate_poi(site)
        self.assertTrue(mission.completed)

    def test_every_accepted_contract_has_its_target_in_every_system(self):
        for mission in self.g.missions:
            self.accept(mission)
        for index, system in enumerate(self.g.systems):
            self.visit(index)
            for mission in (m for m in self.g.missions if m.system_id == system.system_id):
                with self.subTest(mission=mission.mission_id):
                    if mission.mission_type == 'site':
                        self.assertTrue(contract_site_available(mission, self.g.pois))
                    else:
                        alive = sum(e.alive and e.kind == mission.target for e in self.g.enemies)
                        self.assertGreaterEqual(alive, mission.required - mission.progress)
        self.assertTrue(self.g.save_game('slot_1'))
        self.assertTrue(self.g.load_game(self.path / 'slot_1.json'))

    def test_contract_supplied_into_a_stored_system_without_visiting_it(self):
        mission = next(m for m in self.g.missions if m.mission_type == 'site' and m.system_id != 'sys_0')
        index = self.system_index(mission)
        self.visit(index); self.visit(0)
        stored = self.g.system_states[mission.system_id]
        before = sum(p['type'] == mission.target and not p['resolved'] for p in stored['pois'])
        self.accept(mission)
        after = sum(p['type'] == mission.target and not p['resolved'] for p in self.g.system_states[mission.system_id]['pois'])
        self.assertEqual(after, max(before, 1))
        self.assertTrue(self.g.save_game('slot_1'))

    def test_kill_contract_refills_targets_killed_before_accepting(self):
        mission = next(m for m in self.g.missions if m.mission_id == 'kill_sys_0')
        for enemy in self.g.enemies:
            if enemy.kind == mission.target:
                enemy.alive = False  # cleared out while learning, before taking the contract
        self.g.enemies = [e for e in self.g.enemies if e.alive]
        self.accept(mission)
        patrol = [e for e in self.g.enemies if e.kind == mission.target]
        self.assertEqual(len(patrol), mission.required)
        for enemy in patrol:
            self.assertGreaterEqual(enemy.pos.distance_to(self.g.station_pos), 600)
            enemy.take_damage(1e9)
        self.g.state = 'flight'; self.g.docked = False; self.g.player.recovery_timer = 99
        self.frames(1)
        self.assertTrue(mission.completed)

    def test_loading_an_older_campaign_repairs_an_impossible_active_contract(self):
        mission = next(m for m in self.g.missions if m.mission_id == 'site_sys_0')
        mission.active = True  # accepted under v3.26, before targets were supplied
        data = json.loads(json.dumps(self.g.snapshot()))
        (self.path / 'slot_2.json').write_text(json.dumps(data))
        self.assertTrue(self.g.load_game(self.path / 'slot_2.json'))
        self.assertTrue(contract_site_available(next(m for m in self.g.missions if m.mission_id == 'site_sys_0'), self.g.pois))

    # --- Saves ---------------------------------------------------------------------
    def test_invalid_state_is_never_written_and_previous_save_is_kept(self):
        self.assertTrue(self.g.save_game('slot_1'))
        good = (self.path / 'slot_1.json').read_text()
        self.g.expedition['stage'] = 4  # contradicts owned equipment; the loader rejects it
        self.assertFalse(self.g.save_game('slot_1'))
        self.assertIn('Save blocked', self.g.notifications[0].text)
        self.assertEqual((self.path / 'slot_1.json').read_text(), good)

    def test_fractional_legacy_cargo_saves_and_loads(self):
        self.g.player.inventory['ore'] = 2.5; self.g.player.recalculate_stats()
        self.assertTrue(self.g.save_game('slot_1'))
        self.assertTrue(self.g.load_game(self.path / 'slot_1.json'))
        self.assertEqual(self.g.player.inventory['ore'], 2.5)

    def test_autosave_does_not_bury_the_ship_recovery_message(self):
        self.g.settings['autosave'] = True
        self.g.state = 'flight'; self.g.enemies = []; self.g.projectiles = []; self.g.mines = []
        self.g.player.take_damage(1e9)
        self.frames(4 * 60)
        self.assertGreater(self.g.player.hull, 0)
        self.assertIn('Ship recovered', self.g.notifications[0].text)
        self.assertTrue(any(p.name.startswith('autosave_') for p in self.path.iterdir()))

    # --- Hints ---------------------------------------------------------------------
    def test_interact_hint_does_not_reveal_unscanned_deposits(self):
        deposit = next(p for p in self.g.pois if p.resource_id and not p.discovered)
        self.g.state = 'flight'; self.g.enemies = []; self.g.player.pos = deposit.pos + main.Vec2(60, 0)
        poi, _ = self.g.nearest_interactable()
        self.assertIsNot(poi, deposit)
        drawn = []
        original = self.g.text
        with patch.object(self.g, 'text', side_effect=lambda v, *a, **k: (drawn.append(str(v)), original(v, *a, **k))[1]):
            self.g.draw()
        self.assertFalse(any(deposit.name in line for line in drawn))

    def test_welcome_and_extraction_hints_follow_rebinding(self):
        rebind(self.g.settings, 'Move up', pygame.K_i)  # swaps with Keep at range
        rebind(self.g.settings, 'Navigation', pygame.K_F6)
        rebind(self.g.settings, 'Sector map', pygame.K_F7)
        self.g.new_game()
        welcome = self.g.notifications[0].text
        self.assertIn('IASD', welcome); self.assertIn('[F7]', welcome); self.assertNotIn('WASD', welcome)
        self.g.state = 'flight'; self.g.target = None; self.g.player.pos = main.Vec2(300, 300)
        self.g.toggle_extraction()
        self.assertIn('[F6]', self.g.notifications[0].text)


class TravelRuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False, audio_enabled=False)

    def test_route_planner_and_travel_agree_on_reach_and_price(self):
        for origin, target in itertools.permutations(range(len(self.g.systems)), 2):
            self.g.current_system = origin
            cost, reachable, _ = self.g.travel_details(target)
            legs, problem = plan_route(self.g.systems, origin, {'stops': [self.g.systems[target].system_id], 'mode': 'cheapest'})
            if reachable:
                with self.subTest(origin=origin, target=target):
                    self.assertEqual(problem, '')
                    if len(legs) == 1:  # a direct hop is priced exactly as Travel prices it
                        self.assertEqual(legs[0]['cost'], cost)
            elif legs:
                a, b = self.g.systems[origin], self.g.systems[legs[0]['target']]
                self.assertTrue(b.discovered or ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** .5 <= JUMP_REACH)


class StructureTests(unittest.TestCase):
    def test_no_mixin_method_is_silently_shadowed(self):
        owners = defaultdict(list)
        for cls in main.Game.__mro__[1:]:
            for name, value in vars(cls).items():
                if callable(value) and not name.startswith('__'):
                    owners[name].append(cls.__name__)
        shadowed = {name: classes for name, classes in owners.items() if len(classes) > 1}
        self.assertEqual(shadowed, {}, 'Two mixins define the same method; only the first ever runs.')


@unittest.skipIf(sys.platform == 'win32', 'Windows always has a desktop.')
class HeadlessLaunchTests(unittest.TestCase):
    def test_launch_without_a_desktop_exits_with_a_message(self):
        env = {k: v for k, v in os.environ.items()
               if k not in ('DISPLAY', 'WAYLAND_DISPLAY', 'SDL_VIDEODRIVER', 'XDG_RUNTIME_DIR')}
        with tempfile.TemporaryDirectory() as data:
            env['STARFALL_SAVE_DIR'] = data
            result = subprocess.run([sys.executable, str(GAME_DIR / 'main.py'), '--no-audio'], env=env,
                                    capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('No desktop display found', result.stderr)


if __name__ == '__main__':
    unittest.main()

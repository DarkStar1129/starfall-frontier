"""Operation Long Echo: gating, scans, the array hold, the Hush, the decision, and saves."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from expedition import KIT, REWARDS
from long_echo import (
    ACCEPT_CREDITS, ARRAY_SYSTEM, CHOICES, ECHO_SYSTEMS, FINAL_STAGE, HOLD_GROUPS, HOLD_RADIUS, HOLD_SECONDS,
    HUSH_SYSTEM, NODE_COUNT, RECEIVER_COST, empty_operation)
from ships import GUARDED_DAMAGE

Vec2 = main.Vec2


class LongEchoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False, audio_enabled=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.clear()

    def clear(self):
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []

    def finish_forge(self):
        """Put the campaign in the state a completed Silent Forge leaves behind."""
        g = self.g
        self.travel('sys_1')
        g.expedition.update(stage=8, relay_scanned=True)
        relay = g.expedition_site('relay'); relay.discovered = relay.resolved = True
        self.travel('sys_0')
        g.player.owned_weapons.add('railgun')
        g.player.owned_modules |= KIT | {'mining_laser', 'salvage_cutter'}
        log = g.discovery_site('sys_0:log')
        g.player.pos = log.pos + Vec2(60, 0); g.player.scan_cooldown = 0; g.docked = False; g.state = 'flight'
        g.scan(); g.activate_poi(log)
        self.assertTrue(g.recover_discovery())
        for key in ('ore', 'wreck'):
            site = g.expedition_site(key)
            site.resolved = True
            site.resource_stock = {k: 0 for k in site.resource_stock}
        self.assertEqual(len(REWARDS), 9)

    def travel(self, sid):
        g = self.g
        index = next(i for i, s in enumerate(g.systems) if s.system_id == sid)
        if index != g.current_system:
            g.docked = False; g.state = 'flight'
            g.jump_to_system(index)
        self.assertEqual(g.current_system, index)
        self.clear()

    def dock(self):
        self.travel('sys_0')
        self.g.player.pos = self.g.station_pos.copy(); self.g.docked = True; self.g.open_menu('station')

    def approach(self, key):
        site = self.g.operation_site(key)
        self.g.docked = False; self.g.state = 'flight'
        self.g.player.pos = site.pos + Vec2(80, 0); self.g.player.vel = Vec2(); self.g.player.scan_cooldown = 0
        return site

    def reach(self, stage):
        """Play the story forward to a stage through its own actions."""
        g = self.g
        self.finish_forge(); self.dock()
        if stage == 0: return
        self.assertTrue(g.advance_operation())
        if stage == 1: return
        for sid in ECHO_SYSTEMS:
            self.travel(sid); self.approach('buoy'); g.scan()
        self.assertEqual(g.operation['stage'], 2)
        if stage == 2: return
        for key, count in RECEIVER_COST.items():
            g.player.inventory[key] = count
        self.dock(); self.assertTrue(g.advance_operation(), g.operation_problem())
        if stage == 3: return
        self.travel(ARRAY_SYSTEM); self.approach('array'); g.scan()
        self.assertTrue(g.advance_operation(), g.operation_problem())
        self.hold(HOLD_SECONDS + 1)
        self.assertEqual(g.operation['stage'], 4)
        if stage == 4: return
        self.travel(HUSH_SYSTEM); self.approach('hush'); g.scan()
        self.assertTrue(g.advance_operation(), g.operation_problem())
        if stage == 5: return
        self.defeat_hush()

    def hold(self, seconds):
        for _ in range(int(seconds * 10)):
            self.g.update_operation(.1)

    def defeat_hush(self):
        for enemy in list(self.g.hush_nodes()):
            enemy.take_damage(10 ** 6)
        self.g.update_operation(.1)
        boss = self.g.hush()
        while boss.alive:
            boss.take_damage(10 ** 6)
        self.g.player.pos = boss.pos + Vec2(900, 0)
        self.g.update(1 / 60)

    def reload(self):
        self.g.prepare_load(copy.deepcopy(self.g.snapshot()))      # Shows the reason if it is refused.
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())

    # ---------------------------------------------------------------- gating
    def test_locked_until_silent_forge_is_complete(self):
        self.g.player.pos = self.g.station_pos.copy(); self.g.docked = True; self.g.open_menu('station')
        self.assertFalse(self.g.advance_operation())
        self.assertEqual(self.g.operation, empty_operation())
        self.g.open_story(); self.assertEqual(self.g.state, 'expedition')

    def test_story_opens_the_current_operation_and_screens_link_both_ways(self):
        self.reach(0)
        self.g.open_story(); self.assertEqual(self.g.state, 'operation')
        self.g.draw(); self.g.open_expedition(); self.g.draw()
        next(b for b in self.g.ui_buttons if b['label'] == 'Next: Operation Long Echo')['action']()
        self.assertEqual(self.g.state, 'operation')
        self.g.back(); self.assertEqual(self.g.state, 'station')

    def test_acceptance_pays_once_and_adds_no_site_before_it(self):
        self.reach(0)
        self.assertFalse(any(':echo:' in p.get('story_id', '') for s in self.g.system_states.values() for p in s['pois']))
        before = self.g.player.credits
        self.assertTrue(self.g.advance_operation())
        self.assertEqual(self.g.player.credits, before + ACCEPT_CREDITS)
        self.assertFalse(self.g.advance_operation())
        self.assertEqual(self.g.player.credits, before + ACCEPT_CREDITS)
        self.reload()

    # ---------------------------------------------------------------- steps
    def test_buoys_need_a_scan_in_range_and_count_once(self):
        self.reach(1); self.travel('sys_2')
        site = self.approach('buoy')
        self.g.player.pos = site.pos + Vec2(self.g.player.stats['scan_range'] + 50, 0)
        self.g.scan(); self.assertEqual(self.g.operation['echoes'], [])
        self.approach('buoy'); self.g.scan()
        self.g.player.scan_cooldown = 0; self.g.scan()
        self.assertEqual(self.g.operation['echoes'], ['sys_2'])
        self.reload(); self.assertEqual(self.g.operation['echoes'], ['sys_2'])

    def test_receiver_parts_are_reserved_and_spent(self):
        self.reach(2); self.dock()
        self.assertFalse(self.g.advance_operation())
        for key, count in RECEIVER_COST.items():
            self.g.player.inventory[key] = count + 1
            self.assertEqual(self.g.sellable_material(key), 1)
        self.assertTrue(self.g.advance_operation())
        for key in RECEIVER_COST:
            self.assertEqual(self.g.player.inventory[key], 1)
            self.assertEqual(self.g.reserved_material(key), 0)

    def test_array_pauses_out_of_range_and_sends_each_group_once(self):
        self.reach(3); self.travel(ARRAY_SYSTEM); site = self.approach('array')
        self.assertFalse(self.g.advance_operation()); self.g.scan(); self.assertTrue(self.g.advance_operation())
        self.assertEqual(len(self.g.enemies), len(HOLD_GROUPS[0]))
        self.assertFalse(self.g.advance_operation(), 'Powering it twice must not send another group.')
        self.hold(10); self.assertAlmostEqual(self.g.operation['hold'], 10, 3)
        self.g.player.pos = site.pos + Vec2(HOLD_RADIUS + 5, 0)
        self.hold(10); self.assertAlmostEqual(self.g.operation['hold'], 10, 3)
        self.reload(); self.assertAlmostEqual(self.g.operation['hold'], 10, 3)
        self.g.player.pos = self.g.operation_site('array').pos.copy()
        self.hold(45)
        self.assertEqual(self.g.operation['groups'], len(HOLD_GROUPS))
        self.assertEqual(len(self.g.enemies), sum(map(len, HOLD_GROUPS)))
        self.assertEqual(self.g.operation['stage'], 3)
        self.hold(10); self.assertEqual(self.g.operation['stage'], 4); self.reload()

    # ---------------------------------------------------------------- the Hush
    def test_nodes_guard_the_hush_and_it_rebuilds_two_once(self):
        self.reach(5); boss = self.g.hush()
        self.assertEqual(len(self.g.hush_nodes()), NODE_COUNT)
        self.assertTrue(boss.guarded)
        before = boss.shield; boss.take_damage(50)
        self.assertAlmostEqual(before - boss.shield, 50 * GUARDED_DAMAGE)
        self.reload(); boss = self.g.hush(); self.g.update_operation(.1); self.assertTrue(boss.guarded)
        for node in self.g.hush_nodes(): node.take_damage(10 ** 6)
        self.g.update_operation(.1); self.assertFalse(boss.guarded)
        boss.shield = 0; boss.hull = boss.hull_max * .4
        self.g.update_operation(.1); self.assertEqual(len(self.g.hush_nodes()), 2); self.assertTrue(boss.guarded)
        self.g.enemies = [e for e in self.g.enemies if e.alive]
        self.reload()
        for node in self.g.hush_nodes(): node.take_damage(10 ** 6)
        self.g.update_operation(.1); self.assertEqual(self.g.hush_nodes(), [])

    def test_retreat_keeps_the_fight(self):
        self.reach(5); self.g.hush().hull = 200.0
        enemies = list(self.g.enemies)
        self.g.docked = False; self.g.state = 'flight'; self.g.jump_to_system(0)
        self.assertEqual(self.g.current_system, 0)
        self.assertIn('Return to', self.g.operation_progress()); self.reload()
        self.g.jump_to_system(11)
        self.assertEqual(len(self.g.hush_nodes()), NODE_COUNT)
        self.assertAlmostEqual(self.g.hush().hull, enemies[-1].hull)

    # ---------------------------------------------------------------- the decision
    def test_each_ending_pays_once_and_survives_a_reload(self):
        self.reach(6)
        self.assertEqual(self.g.operation['stage'], 6)
        self.assertEqual(self.g.hush_nodes(), [])
        self.assertFalse(self.g.choose_operation_ending('open'), 'The decision is made at home.')
        self.dock(); self.reload()
        for choice, (_, _, credits, standing, module) in CHOICES.items():
            with self.subTest(choice):
                self.assertTrue(self.g.load_game())
                money, ranks, xp = self.g.player.credits, dict(self.g.reputation['standings']), self.g.pilot['xp']
                self.g.request_operation_choice(choice); self.g.pending_confirmation = None
                self.assertEqual(self.g.operation['stage'], 6, 'Asking first changes nothing.')
                self.assertTrue(self.g.choose_operation_ending(choice))
                self.assertFalse(self.g.choose_operation_ending(choice))
                self.assertEqual(self.g.player.credits, money + credits)
                self.assertGreater(self.g.pilot['xp'], xp)
                for faction, rank in ranks.items():
                    self.assertEqual(self.g.reputation['standings'][faction], min(100, rank + standing))
                self.assertEqual({'echo_lens', 'quiet_core'} & self.g.player.owned_modules, {module} - {None})
                self.g.prepare_load(self.g.snapshot())
                self.g.draw(); self.g.open_operation(); self.g.draw()
                self.assertEqual(self.g.operation['stage'], FINAL_STAGE)
                self.assertIn('long_echo', self.g.achievements)

    # ---------------------------------------------------------------- saves and screens
    def test_format_29_save_starts_with_the_story_not_begun(self):
        self.reach(0); old = self.g.snapshot(); old['version'] = 29; old.pop('operation')
        self.assertEqual(self.g.prepare_load(old)['operation'], empty_operation())
        old['version'] = 30
        with self.assertRaises((ValueError, KeyError)): self.g.prepare_load(old)

    def test_malformed_progress_is_rejected(self):
        self.reach(5); good = self.g.snapshot(); self.g.prepare_load(copy.deepcopy(good))
        bad = [('stage', 9), ('stage', 4), ('stage', True), ('echoes', []), ('echoes', ['sys_1'] * 3), ('echoes', [[]]*3),
               ('hold', 10.0), ('hold', float('nan')), ('groups', 7), ('choice', 'keep'), ('choice', [])]
        for key, value in bad:
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(good); data['operation'][key] = value
                with self.assertRaises((ValueError, KeyError)): self.g.prepare_load(data)
        data = copy.deepcopy(good)
        state = data['system_states'][HUSH_SYSTEM]
        state['enemies'] = [e for e in state['enemies'] if e['kind'] != 'hush_platform']
        with self.assertRaises(ValueError): self.g.prepare_load(data)
        data = copy.deepcopy(good); data['player']['owned_modules'] = list(self.g.player.owned_modules | {'quiet_core'})
        with self.assertRaises((ValueError, TypeError)): self.g.prepare_load(data)

    def test_every_stage_draws_tracks_and_saves(self):
        for stage in range(7):
            with self.subTest(stage=stage):
                self.g.new_game(); self.clear(); self.assertEqual(self.g.operation, empty_operation())
                self.reach(stage); self.assertEqual(self.g.operation['stage'], stage)
                self.g.draw(); self.g.open_operation(); self.g.draw()
                self.g.track_operation(); self.assertEqual(self.g.state, 'flight'); self.g.draw()
                self.assertTrue(self.g.waypoint); self.reload()

    def test_story_gear_is_not_sold_or_fitted_unearned(self):
        self.assertFalse({'echo_lens', 'quiet_core'} & {m for _, m, _ in self.g.available_module_items()})
        self.reach(0)
        self.assertFalse(self.g.apply_fitting('quiet_core', 'rig', 0))

    def test_whole_fight_is_winnable_with_real_shots(self):
        self.reach(5); g = self.g; g.settings['aim_assist'] = True
        g.player.hull = g.player.stats['hull_max']; g.player.shield = g.player.stats['shield_max']
        for _ in range(60 * 240):
            if g.operation['stage'] == 6: break
            foe = (g.hush_nodes() or [g.hush()])[0]
            g.target = ('enemy', foe); g.player.pos = foe.pos + Vec2(0, 260)
            g.player.hull = g.player.stats['hull_max']      # Tests the kill, not survival.
            g.apply_aim_assist()
            shot = g.player.fire() if g.player.can_fire() else None
            if shot: g.projectiles.append(shot)
            g.update(1 / 60)
        self.assertEqual(g.operation['stage'], 6)


if __name__ == '__main__':
    unittest.main()

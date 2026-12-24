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

import arena  # noqa: E402
import main  # noqa: E402
from abilities import ABILITIES  # noqa: E402
from arena import UPGRADES, load_runs, plan_wave, valid_run, wave_damage, wave_slots, wave_threat  # noqa: E402
from game_data import ENEMY_STATS  # noqa: E402

Vec2, pygame, DT = main.Vec2, main.pygame, 1 / 30
RUN = {'points': 900, 'waves': 3, 'kills': 9, 'seconds': 61.5, 'ship': 'viper', 'borrowed': True, 'difficulty': 'standard', 'upgrades': {'damage': 2}, 'when': '2026-12-01T10:00:00+00:00'}


class WaveTests(unittest.TestCase):
    def plans(self, wave, fought=(), n=60): return [plan_wave(wave, fought, random.Random(i)) for i in range(n)]

    def test_waves_grow_without_end(self):
        def cost(wave): return sum(ENEMY_STATS[k]['score'] * (3 if t else 1) for p in self.plans(wave) for k, t, _ in p['ships'])
        costs = [cost(w) for w in (1, 4, 8, 12, 16)]; self.assertEqual(costs, sorted(costs)); self.assertGreater(costs[-1], costs[0] * 5)
        for a, b in zip(range(1, 60), range(2, 61)): self.assertGreater(wave_threat(b), wave_threat(a)); self.assertGreater(wave_damage(b), wave_damage(a)); self.assertGreaterEqual(wave_slots(b), wave_slots(a))
        self.assertLessEqual(wave_slots(500), 8)

    def test_a_wave_is_never_empty_nor_too_large(self):
        for wave in (*range(1, 31), 100, 1000):
            for p in self.plans(wave, ('grim_voss', 'ashen_raker'), 25):
                self.assertTrue(1 <= len(p['ships']) <= arena.MAX_HOSTILES_IN_WAVE); self.assertTrue(p['names'])
                for kind, most in arena.MOST.items(): self.assertLessEqual(sum(s[0] == kind for s in p['ships']), most + p['ships'][0][2])
                self.assertEqual([s[2] for s in p['ships']], [wave % 5 == 0] + [False] * (len(p['ships']) - 1)); self.assertEqual(bool(p['leader']), wave % 5 == 0)

    def test_the_first_wave_suits_a_beginner(self):
        for p in self.plans(1): self.assertLessEqual(len(p['ships']), 4); self.assertTrue(all(not t and ENEMY_STATS[k]['score'] <= 100 for k, t, _ in p['ships']))

    def test_warlords_and_ashen_ships_come_only_to_those_who_know_them(self):
        def kinds(wave, fought=()): return {k for p in self.plans(wave, fought, 120) for k, _, _ in p['ships']}
        for wave in (5, 10, 15, 25): self.assertFalse(kinds(wave) & {*arena.WARLORDS, 'ashen_raker', 'ashen_anchor'})
        self.assertNotIn('grim_voss', kinds(5, ['grim_voss'])); self.assertIn('grim_voss', kinds(10, ['grim_voss'])); self.assertNotIn('warden_axiom', kinds(10, ['grim_voss'])); self.assertIn('ashen_raker', kinds(12, ['ashen_raker']))
        for name, (_, members) in arena.FAMILIES.items():
            for kind in members: self.assertIn(kind, ENEMY_STATS, name)
        self.assertTrue(all(ENEMY_STATS[k].get('boss') for k in arena.WARLORDS))

    def test_a_long_wave_grows_dangerous(self):
        self.assertEqual(wave_damage(6, arena.LONG_WAVE), wave_damage(6)); self.assertAlmostEqual(wave_damage(6, arena.LONG_WAVE + 60), 2 * wave_damage(6))


class ArenaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pygame.quit)
        self.path = Path(temp.name); self.g = self.game()

    def game(self):
        g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.player.pos = Vec2(g.station_pos); g.docked = True; g.state = 'station'; return g

    def record(self):
        data = json.loads(json.dumps(self.g.snapshot('x'))); data.pop('saved_at'); return data

    def begin(self, seed=1, **setup):
        g = self.g; g.open_simulator(); g.sim_setup.update(setup); g.arena_rng.seed(seed); self.assertTrue(g.start_arena()); return g.arena

    def clear(self):
        """Destroy the whole wave, as fast as it arrives, up to the choice of an upgrade."""
        g = self.g
        for _ in range(3000):
            if g.state == 'arena': return
            for e in g.enemies: e.hull = 0; e.alive = False
            g.player.hull = g.player.stats['hull_max'] if g.player.hull > 0 else 0; g.update(DT)
        self.fail('the wave did not end')

    def lose(self):
        g = self.g; g.player.take_damage(1e7)
        for _ in range(120):
            if not g.simulation: return
            g.update(DT)
        self.fail('the run did not end')

    def take(self, key): self.g.arena['offer'] = [key]; self.assertTrue(self.g.take_upgrade(0))

    def press(self, key): self.g.dispatch_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=''))

    # ---- a run ----------------------------------------------------------
    def test_a_run_leaves_the_campaign_exactly_as_it_was(self):
        g = self.g; g.player.hull -= 30; g.hire_wingman(g.wingman_roster()[0]); g.fought = ['grim_voss', 'raider_gunship']; g.check_achievements(); before, rng, stats = self.record(), random.getstate(), dict(g.player.stats)
        run = self.begin(); self.assertFalse(g.session_active); self.assertEqual(g.player.hull, g.player.stats['hull_max'])
        for key in ('damage', 'hull', 'shield', 'speed'): self.clear(); self.assertFalse(g.save_game('slot_1')); self.take(key)
        g.player.credits += 50; self.assertEqual(run['cleared'], 4); self.lose()
        self.assertEqual((g.state, g.sim_tab, g.arena, g.docked, g.session_active), ('simulator', 'arena', None, True, True)); self.assertEqual(g.player.effects, {}); self.assertEqual(g.player.stats, stats); self.assertEqual(random.getstate(), rng); self.assertEqual(self.record(), before); self.assertEqual(g.sim_runs, [])
        self.assertEqual(g.arena_runs[0]['waves'], 4); self.assertEqual(g.arena_runs[0]['upgrades'], {'damage': 1, 'hull': 1, 'shield': 1, 'speed': 1}); self.assertTrue(valid_run(g.arena_runs[0])); self.assertTrue(g.save_game('slot_1'))

    def test_waves_pay_points_and_a_fast_one_more(self):
        run = self.begin(); expected = sum(e.score for e in run['ships']); self.assertEqual(run['queue'], []); self.clear(); self.assertEqual(run['points'], expected + 150); self.assertEqual(run['kills'], len(run['ships']))
        self.take('range'); self.assertEqual(run['wave'], 2); run['clock'] = 70; before = run['points']; self.clear(); self.assertEqual(run['points'], before + sum(e.score for e in run['ships']) + 200)

    def test_summoned_ships_pay_nothing_and_have_a_limit(self):
        g, run = self.g, self.begin(); g.spawn_enemy('raider_scout', g.player.pos + Vec2(900, 0), 1); self.assertEqual(len(g.enemies), len(run['ships']) + 1); extra = g.enemies[-1]; extra.hull = 0; extra.alive = False; g.update(DT); self.assertEqual((run['points'], run['kills']), (0, 0)); self.assertEqual(g.arena_room(), wave_slots(1) + 3)

    def test_a_large_wave_arrives_bit_by_bit(self):
        g = self.g; run = self.begin(); g.enemies = []; run['wave'] = 11; run['plan'] = {'names': 'raiders', 'leader': '', 'ships': [('raider_scout', '', False)] * 14}; g.next_wave()
        self.assertEqual((len(g.enemies), len(run['queue'])), (8, 6)); self.assertTrue(all(600 < e.pos.distance_to(g.player.pos) < 1100 for e in g.enemies)); g.update(DT); self.assertEqual(len(g.enemies), 8)
        g.enemies[0].hull = 0; g.enemies[0].alive = False; g.update(DT); g.update(DT); self.assertEqual((len(g.enemies), len(run['queue'])), (8, 5)); self.assertIsNone(run['calm'])

    def test_hostiles_arrive_inside_the_system_wherever_you_are(self):
        g = self.g; run = self.begin()
        for corner in ((40, 40), (5560, 40), (40, 5560), (5560, 5560)):
            g.player.pos = Vec2(corner); g.enemies = []; run['queue'] = [('raider_scout', '', False)] * 12
            for i in range(12): g.arrive(i * 30)
            for e in g.enemies: self.assertTrue(80 <= e.pos.x <= 5520 and 80 <= e.pos.y <= 5520); self.assertGreater(e.pos.distance_to(g.player.pos), 600)

    def test_leaders_and_warlords_take_the_field(self):
        g = self.g; g.fought = ['grim_voss']; run = self.begin(); g.enemies = []; run['wave'] = 9; run['plan'] = plan_wave(10, g.fought, random.Random(1)); g.next_wave()
        leader = g.enemies[0]; self.assertTrue(leader.boss); self.assertIn('Grim Voss', run['plan']['leader']); self.clear(); g.draw(); self.assertNotIn('railgun', g.player.owned_weapons)

    def test_between_waves_the_ship_recovers_and_the_sky_is_empty(self):
        g = self.g; run = self.begin(); g.player.hull = 50; g.player.shield = g.player.energy = 0; g.update(DT)
        for e in g.enemies: e.hull = 0; e.alive = False
        g.update(DT); g.update(DT); self.assertEqual(g.projectiles + g.mines, []); self.assertIsNotNone(run['calm']); g.draw()
        for _ in range(60): g.update(DT)
        self.assertEqual(g.state, 'arena'); self.assertAlmostEqual(g.player.hull, 50 + .15 * g.player.stats['hull_max'], delta=.01); hull = g.player.hull; g.take_upgrade(run['offer'].index(next(k for k in run['offer'] if k not in ('hull', 'repair'))))
        self.assertAlmostEqual(g.player.hull, hull); self.assertEqual((g.player.shield, g.player.energy), (g.player.stats['shield_max'], g.player.stats['energy_max'])); self.assertEqual(g.state, 'flight')

    def test_a_long_wave_hurts_more(self):
        g = self.g; run = self.begin(); early = g.hostile_damage_scale(); run['clock'] = arena.LONG_WAVE - .01; g.update(DT); self.assertTrue(any('takes long' in str(vars(n) if hasattr(n, '__dict__') else n) for n in g.notifications)); run['clock'] = 240; self.assertGreater(g.hostile_damage_scale(), early * 2.5)

    # ---- upgrades -------------------------------------------------------
    def test_every_upgrade_can_be_taken_as_often_as_it_says(self):
        g = self.g
        for key, up in UPGRADES.items():
            run = self.begin(); before = dict(g.player.stats), g.player.effects.get('reload', 1), g.player.ability_wait_factor()
            for n in range(1, max(1, up.most) + 1):
                self.clear(); g.arena['offer'] = [key]; g.draw(); g.take_upgrade(0); self.assertEqual(run['upgrades'].get(key, 0), n if up.most else 0)
            self.assertEqual(bool(up.effects), (dict(g.player.stats), g.player.effects.get('reload', 1), g.player.ability_wait_factor()) != before or key in ('range', 'armor'), key); run['upgrades'].pop('spare', 0); self.lose(); self.assertTrue(up.icon and up.text and (up.total(1) if up.most else True))

    def test_the_multipliers_reach_the_ship(self):
        g = self.g; run = self.begin(); base = dict(g.player.stats); run['upgrades'] = {'hull': 2, 'shield': 1, 'regen': 2, 'speed': 1, 'damage': 1, 'power': 1, 'range': 1, 'armor': 1, 'rate': 1, 'wait': 2}; g.link_effects(); s = g.player.stats
        for stat, factor in (('hull_max', 1.5), ('shield_max', 1.3), ('shield_regen', 2), ('speed', 1.1), ('damage_mult', 1.2), ('energy_max', 1.25), ('energy_regen', 1.25)): self.assertAlmostEqual(s[stat], base[stat] * factor, places=4, msg=stat)
        e = g.player.effects; self.assertAlmostEqual(e['range'], 1.15); self.assertAlmostEqual(e['taken'], .9); self.assertAlmostEqual(e['reload'], 1 / 1.15); self.assertAlmostEqual(g.player.ability_wait_factor(), .64)

    def test_abilities_and_upgrades_work_together(self):
        g = self.g; run = self.begin(); run['upgrades'] = {'damage': 2, 'armor': 1}; g.link_effects(); effects = dict(g.player.effects); g.clear_abilities(); self.assertEqual(g.player.effects, effects)
        key = next(k for k, a in ABILITIES.items() if 'damage' in a['effects']); g.ability_on[key] = 5; g.link_effects(); self.assertAlmostEqual(g.player.effects['damage'], 1.4 * ABILITIES[key]['effects']['damage']); g.clear_abilities(); self.assertEqual(g.player.effects, effects)

    def test_what_is_offered(self):
        g = self.g; run = self.begin(); run['upgrades'] = {k: u.most for k, u in UPGRADES.items() if u.most and k not in ('speed', 'range')}
        self.clear(); self.assertEqual(sorted(run['offer']), ['range', 'speed']); g.draw(); g.player.hull = 10; g.offer_upgrades(); self.assertEqual(sorted(run['offer']), ['range', 'repair', 'speed'])
        run['upgrades'] = {k: u.most for k, u in UPGRADES.items() if u.most}; g.player.hull = g.player.stats['hull_max']; g.offer_upgrades(); self.assertEqual(run['offer'], []); g.draw(); wave = run['wave']; self.assertFalse(g.take_upgrade(1)); self.press(pygame.K_1); self.assertEqual(run['wave'], wave + 1)

    def test_repairs_and_extra_plating(self):
        g = self.g; run = self.begin(); self.clear(); g.player.hull = 20; self.take('repair'); self.assertEqual(g.player.hull, g.repair_limit()); self.assertEqual(run['upgrades'], {})
        self.clear(); g.player.hull = 20; more = g.player.stats['hull_max'] * .25; self.take('hull'); self.assertAlmostEqual(g.player.hull, 20 + more, places=4)

    def test_nanites_siphon_and_chain_reaction(self):
        g = self.g; run = self.begin(); g.enemies = g.enemies[:1]; first = g.enemies[0]; g.spawn_enemy('raider_gunship', first.pos + Vec2(100, 0), 1); g.spawn_enemy('raider_gunship', first.pos + Vec2(400, 0), 1); near, far = g.enemies[1:]
        run['upgrades'] = {'nanites': 2, 'siphon': 1, 'blast': 1}; p = g.player; p.hull, p.shield = 30, 0; total = near.hull + near.shield; g.arena_kill(first)
        self.assertAlmostEqual(p.hull, 30 + .08 * p.stats['hull_max']); self.assertAlmostEqual(p.shield, .1 * p.stats['shield_max']); self.assertAlmostEqual(total - near.hull - near.shield, first.hull_max * .2, places=3); self.assertEqual(far.hull, far.hull_max)

    def test_the_emergency_core_saves_the_ship_once(self):
        g = self.g; run = self.begin(); run['upgrades'] = {'spare': 1}; g.player.take_damage(1e7); g.update(DT); self.assertEqual(g.simulation['outcome'], ''); self.assertGreater(g.player.hull, 0); self.assertEqual(g.player.dead_timer, 0); self.assertEqual(run['upgrades'], {}); g.update(DT); g.draw()
        g.player.recovery_timer = 0; self.lose(); self.assertIsNone(g.arena)

    # ---- the table ------------------------------------------------------
    def test_best_runs_are_kept_for_every_campaign(self):
        g = self.g; self.begin(ship=0); self.clear(); self.take('damage'); self.lose(); self.assertEqual(g.arena_last['place'], 1); self.assertTrue(g.arena_runs[0]['borrowed']); g.draw()
        again = self.game(); self.assertEqual(again.arena_runs, g.arena_runs); again.new_game(again.campaign); self.assertEqual(again.arena_runs, g.arena_runs); again.player.pos = Vec2(again.station_pos); again.docked = True; self.assertIn('Arena: 1 wave', [c.status for c in again.station_cards()])

    def test_a_run_without_a_cleared_wave_is_not_kept(self):
        g = self.g; self.begin(); self.lose(); self.assertEqual(g.arena_runs, []); self.assertFalse((self.path / 'arena.json').exists()); self.assertIn('no wave cleared', g.last_run_words()); g.draw()

    def test_stopping_or_quitting_keeps_the_points(self):
        g = self.g; self.begin(); self.clear(); g.open_pause(); self.assertIn('End the run (your points count)', [a[0] for a in g.sim_pause_actions()]); g.draw(); g.end_simulation(); self.assertEqual((g.arena, g.state, len(g.arena_runs)), (None, 'simulator', 1))
        self.begin(2); self.clear(); g.request_quit(); self.assertIsNone(g.arena); self.assertEqual(len(load_runs(self.path / 'arena.json')), 2)

    def test_damaged_tables_lose_only_the_bad_entries(self):
        path = self.path / 'arena.json'; bad = [{}, None, 5, {**RUN, 'points': -1}, {**RUN, 'waves': 0}, {**RUN, 'points': True}, {**RUN, 'seconds': float('nan')}, {**RUN, 'ship': 'x'}, {**RUN, 'difficulty': []}, {**RUN, 'upgrades': {'damage': 99}}, {**RUN, 'upgrades': {'x': 1}}, {**RUN, 'when': 'soon'}, {**RUN, 'extra': 1}, {k: v for k, v in RUN.items() if k != 'kills'}]
        path.write_text(json.dumps({'version': 1, 'runs': [*bad, RUN, {**RUN, 'points': 1000}]})); self.assertEqual([r['points'] for r in load_runs(path)], [1000, 900])
        for text in ('', '[]', '{"runs": 3}', 'x', '{"runs": {}}', '[1'): path.write_text(text); self.assertEqual(load_runs(path), [])
        self.assertEqual(load_runs(self.path / 'none.json'), []); self.assertEqual(len(arena.sort_runs([RUN] * 80)), arena.MAX_RUNS)

    def test_a_table_that_cannot_be_written_does_not_stop_the_game(self):
        g = self.g; self.begin(); self.clear(); (self.path / 'arena.json').mkdir(); g.end_simulation(); self.assertEqual(len(g.arena_runs), 1); g.draw()

    # ---- keys and screens -----------------------------------------------
    def test_keys(self):
        g = self.g; run = self.begin(); self.assertFalse(g.take_upgrade(0)); self.clear(); g.draw(); offer = list(run['offer']); self.press(pygame.K_ESCAPE); self.assertEqual(g.state, 'pause'); self.press(pygame.K_ESCAPE); self.assertEqual(g.state, 'arena'); self.press(pygame.K_9); self.assertEqual(g.state, 'arena')
        self.press(pygame.K_2); self.assertEqual((g.state, run['wave']), ('flight', 2)); self.assertEqual(run['upgrades'], {offer[1]: 1} if offer[1] != 'repair' else {})

    def test_the_words_fit_in_large_text(self):
        g = self.g; g.settings['text_scale'] = 1.3; g.refresh_fonts() if hasattr(g, 'refresh_fonts') else None
        for up in UPGRADES.values(): self.assertLessEqual(g.text(up.text, 0, 0, 328, font=g.small, lines=9), 3 * (g.small.get_linesize() + 2), up.name)
        for key, up in UPGRADES.items(): self.assertLessEqual(g.font.size(up.name)[0], 256, key); self.assertTrue(not up.most or g.small.size(f'{up.name}: {up.total(up.most)}')[0] <= 366, key)
        for n in (1, 3): self.assertLessEqual(max(g.small.size(f'Now {u.total(n)}, then {u.total(n + 1)}.')[0] for u in UPGRADES.values() if u.most > n), 328)

    def test_practice_fights_still_end_when_won(self):
        g = self.g; self.begin(); self.lose(); g.choose_sim_tab('setup'); self.assertTrue(g.start_simulation()); self.assertIsNone(g.arena); g.enemies = []
        for _ in range(120): g.simulation and g.update(DT)
        self.assertEqual((g.sim_tab, g.sim_runs[0]['outcome']), ('results', 'won'))


if __name__ == '__main__':
    unittest.main()

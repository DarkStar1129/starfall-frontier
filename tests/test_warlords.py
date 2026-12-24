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
import warlord_moves  # noqa: E402
from ability_data import ABILITIES  # noqa: E402
from boss_gear import TROPHIES, earned_modules  # noqa: E402
from fitting import calculate_stats, fitting_errors  # noqa: E402
from warlord_data import AIM_STEP, CATEGORY, MK3, MOVES, PAY, RANKS, REPEAT_PAY, REST, WARLORDS  # noqa: E402
from warlords import ESCORT_TAG, GATHER, empty_rematches, rank_of, rematch_pay, turning_point  # noqa: E402

pg, Vec2 = main.pygame, main.Vec2
DT = 1 / 30


class WarlordTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pg.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.enemies = []; g.traffic_ships = []; g.warlord_rng.seed(5)

    def beat(self, *kinds):
        g = self.g
        for kind in kinds: g.trophies[kind] = max(1, g.trophies[kind])
        g.player.owned_modules |= earned_modules(g.trophies)

    def dock(self): g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.player.vel = Vec2(); g.state = 'station'

    def engage(self, kind='grim_voss', wins=0, distance=400):
        """Accept a challenge, stand near the spot and let the warlord attack."""
        g = self.g; self.beat(kind); g.rematches['wins'][kind] = wins
        if wins >= 3: g.player.owned_modules.add(MK3[kind][0])
        g.rematches['challenge'] = {'kind': kind, 'system': g.systems[g.current_system].system_id, 'spot': None}; g.docked = False; g.state = 'flight'
        g.mark_challenge(); g.player.pos = Vec2(g.rematches['challenge']['spot']) + Vec2(-distance, 0); g.player.vel = Vec2(); g.update_warlord(DT)
        boss = g.rematch_boss(); boss.speed = 0; boss.cooldown = 999; return boss

    def step(self, seconds, hold=True):
        spot = Vec2(self.g.player.pos)
        for _ in range(round(seconds / DT)):
            self.g.update_warlord(DT); self.g.update_mines(DT); self.g.update_projectiles(DT)
            if hold: self.g.player.pos, self.g.player.vel = Vec2(spot), Vec2()

    def health(self): return self.g.player.hull + self.g.player.shield

    # Data and gear ------------------------------------------------------
    def test_every_warlord_has_moves_words_escorts_and_a_stronger_third_trophy(self):
        self.assertEqual(set(WARLORDS), set(TROPHIES)); self.assertEqual(set(MOVES), set(warlord_moves.TIMES)); self.assertEqual(set(MOVES), set(warlord_moves.DAMAGE))
        for kind, data in WARLORDS.items():
            self.assertTrue(set(data['first']) | set(data['second']) <= set(MOVES)); self.assertTrue(set(data['second']) - set(data['first'])); self.assertTrue(set(data['escort']) <= set(main.ENEMY_STATS))
            category, _, mk2 = TROPHIES[kind]; self.assertEqual(category, CATEGORY[kind]); two, three = main.MODULES[category][mk2], main.MODULES[category][MK3[kind][0]]
            for key, value in two.items():
                if key == 'energy_cost_bonus': self.assertLess(three[key], value)
                elif key.endswith(('_mult', '_bonus', '_regen')): self.assertGreater(three[key], value, (kind, key))
            self.assertEqual(three['price'], 0); self.assertEqual(three['requires_trophy'], kind)

    def test_mk3_gear_fits_and_shortens_ability_waits(self):
        p = self.g.player; self.assertEqual(p.ability_wait_factor(), 1); p.owned_modules |= {k for k, _ in MK3.values()}; p.modules['shield'] = 'hollow_veil_mk3'; self.assertFalse(fitting_errors(p, main.MODULES, main.WEAPONS))
        self.assertAlmostEqual(p.ability_wait_factor(), .9); p.modules['engine'] = 'excavator_core_mk3'; self.assertAlmostEqual(p.ability_wait_factor(), .81); self.assertGreater(calculate_stats(p, main.SHIP_HULLS, main.MODULES)['shield_max'], 200)
        p.recalculate_stats(reset=True); p.hull = 20; self.assertTrue(self.g.use_ability()); self.assertAlmostEqual(self.g.ability_wait[0], ABILITIES['patch']['wait'] * .81)

    # Challenges ---------------------------------------------------------
    def test_a_warlord_must_be_beaten_and_rested_before_it_calls(self):
        g = self.g; self.assertIn('Beat this warlord once', g.challenge_problem('grim_voss')); self.assertFalse(g.accept_challenge('grim_voss')); g.award_boss_trophy('grim_voss'); self.assertIn('Ready after 2 more jumps', g.challenge_problem('grim_voss'))
        g.sector_activity['jumps'] += 2; self.assertEqual(g.challenge_problem('grim_voss'), ''); self.assertTrue(g.accept_challenge('grim_voss')); challenge = g.rematches['challenge']; self.assertNotEqual(challenge['system'], g.systems[g.current_system].system_id)
        system = next(s for s in g.systems if s.system_id == challenge['system']); self.assertTrue(system.discovered); self.assertEqual(g.boss_for_system(system), 'grim_voss'); self.beat('stoker', 'warden_axiom'); self.assertIn('One challenge at a time', g.challenge_problem('warden_axiom'))
        g.withdraw_challenge(); self.assertEqual(g.challenge_problem('grim_voss'), ''); g.accept_challenge('grim_voss'); self.assertEqual(g.rematches['challenge']['system'], system.system_id, 'withdrawing does not shop for another system')

    def test_every_warlord_waits_in_a_system_of_its_own(self):
        g = self.g; g.open_ashfall_region(); g.ashfall['stage'] = 6; self.beat(*WARLORDS)
        for kind in WARLORDS:
            for wins in range(4): g.rematches['wins'][kind] = wins; self.assertEqual(g.boss_for_system(g.challenge_system(kind)), kind)

    def test_arriving_marks_the_spot_and_coming_close_starts_the_fight(self):
        g = self.g; self.beat('excavator_prime'); g.accept_challenge('excavator_prime'); index = next(i for i, s in enumerate(g.systems) if s.system_id == g.rematches['challenge']['system']); g.player.credits = 9999; g.systems[index].discovered = True; g.jump_to_system(index); self.assertEqual(g.current_system, index)
        g.enemies, g.traffic_ships = [], []; g.update(DT); spot = Vec2(g.rematches['challenge']['spot']); self.assertIn('Excavator Prime waits here', g.waypoint['label']); self.assertGreater(spot.distance_to((2800, 2800)), 1000); self.assertIsNone(g.rematch_boss()); g.draw()
        g.player.pos = spot + Vec2(700, 0); g.update(DT); boss = g.rematch_boss(); self.assertEqual((boss.kind, boss.rank, boss.phase), ('excavator_prime', 1, 1)); self.assertIs(g.target[1], boss); self.assertIn('Phase 1 of 2', g.challenge_progress()); g.draw()

    def test_jumping_docking_or_losing_ends_the_fight_and_keeps_the_challenge(self):
        g = self.g
        for leave in ('dock', 'lose', 'jump'):
            self.engage(); self.assertTrue(g.rematch_boss()); g.turn_warlord(g.rematch_boss()); other = main.Enemy('raider_scout', Vec2(300, 300), 1); g.enemies.append(other)
            if leave == 'dock': g.player.pos = Vec2(g.station_pos); g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=pg.K_e, mod=0, unicode='')); self.assertTrue(g.docked)
            elif leave == 'lose': g.player.hull = 0; g.begin_destruction(); g.player.dead_timer = 0; g.update(DT); self.assertGreater(g.player.hull, 0)
            else: g.player.credits = 999; g.systems[1].discovered = True; g.jump_to_system(1); g.enemies.append(other)
            self.assertIsNone(g.rematch_boss()); self.assertFalse(g.escort_alive()); self.assertIn(other, g.enemies); self.assertEqual(g.rematches['challenge']['kind'], 'grim_voss'); self.assertEqual(g.warlord_moves, [])
            g.enemies = []

    # The fight ----------------------------------------------------------
    def test_higher_ranks_are_stronger_and_turn_earlier(self):
        a, b = self.g.make_rematch('grim_voss', Vec2(), 1), self.g.make_rematch('grim_voss', Vec2(), 5); self.assertGreater(b.hull_max, a.hull_max * 1.8); self.assertGreater(b.damage_mult, a.damage_mult); self.assertGreater(turning_point(3), turning_point(2)); self.assertEqual([rank_of(n) for n in (0, 3, 4, 90)], [1, 4, RANKS, RANKS])

    def test_warlords_aim_better_with_rank_and_the_warden_has_less_armour(self):
        g = self.g; usual = g.hostile_lead(main.Enemy('grim_voss', Vec2(), 5)); leads = [g.hostile_lead(g.make_rematch('grim_voss', Vec2(), rank)) for rank in range(1, RANKS + 1)]
        self.assertAlmostEqual(leads[0], usual + AIM_STEP); self.assertAlmostEqual(leads[4], usual + 5 * AIM_STEP); g.campaign['difficulty'] = 'hard'; self.assertEqual(g.hostile_lead(g.make_rematch('grim_voss', Vec2(), 5)), 1)
        warden, plain = g.make_rematch('warden_axiom', Vec2(), 3), g.make_rematch('grim_voss', Vec2(), 3); stats = main.ENEMY_STATS; share = lambda e: e.hull_max / stats[e.kind]['hull']
        self.assertAlmostEqual(share(warden) / share(plain), WARLORDS['warden_axiom']['bulk']); self.assertEqual((warden.hull, warden.shield), (warden.hull_max, warden.shield_max))

    def test_the_second_phase_brings_a_shield_an_escort_and_new_moves(self):
        g = self.g; boss = self.engage(); boss.shield = 0; boss.hull = boss.hull_max * .49; g.update_warlord(DT); self.assertEqual(boss.phase, 2); self.assertGreater(boss.shield, boss.shield_max * .5); self.assertEqual(sum(e.name.startswith(ESCORT_TAG) for e in g.enemies), 2)
        self.assertTrue(boss.guarded); before = boss.shield; boss.take_damage(10); self.assertAlmostEqual(boss.shield, before - 2); self.step(GATHER + .1); self.assertFalse(boss.guarded); seen = set()
        for _ in range(500):
            g.player.hull = g.player.stats['hull_max']; self.step(DT); seen |= {m.kind for m in g.warlord_moves}
        self.assertEqual(seen, {'charge', 'broadside'}); self.assertEqual(sum(e.name.startswith(ESCORT_TAG) for e in g.enemies), 2, 'the phase turns once')

    def test_the_prophet_is_shielded_while_its_choir_lives(self):
        g = self.g; boss = self.engage('hollow_prophet'); g.turn_warlord(boss); self.step(GATHER + .2); self.assertTrue(boss.guarded); self.assertIn('choir', g.challenge_progress()); g.draw(); g.enemies = [boss]; g.update_warlord(DT); self.assertFalse(boss.guarded)

    def test_every_move_warns_first_then_hurts_a_ship_that_stays(self):
        g = self.g; boss = self.engage('stoker')
        for kind in MOVES:
            hurt = 0
            for turn in range(6):
                g.warlord_moves, g.projectiles, g.mines = [], [], []; g.next_move = 99; g.player.recovery_timer = 0; g.player.hull, g.player.shield = g.player.stats['hull_max'], g.player.stats['shield_max']; boss.pos = g.player.pos + Vec2(400, 0); whole = self.health(); g.start_move(boss, kind); g.draw()
                self.step(.9); self.assertEqual(self.health(), whole, kind); g.draw()
                if kind == 'mines': g.player.pos = Vec2(g.mines[0].pos)
                self.step(4.2); g.draw(); hurt += self.health() < whole; self.assertEqual(g.warlord_moves, [], kind)
            self.assertGreater(hurt, 0, kind); self.assertIn('stoker', g.combat_stats['sources'])

    def test_moves_can_be_avoided(self):
        g = self.g; boss = self.engage('stoker')
        def play(kind, escape):
            g.warlord_moves, g.projectiles = [], []; g.next_move = 99; g.player.hull, g.player.shield = g.player.stats['hull_max'], g.player.stats['shield_max']; g.player.vel = Vec2(); g.player.pos = boss.pos + Vec2(-400, 0); whole = self.health(); g.start_move(boss, kind); move = g.warlord_moves[0]; g.player.pos = escape(move); self.step(4.5); return whole - self.health()
        self.assertEqual(play('broadside', lambda m: boss.pos + Vec2(400, 0).rotate(m.aim + 60)), 0); self.assertEqual(play('ring', lambda m: boss.pos + Vec2(400, 0).rotate(m.aim)), 0); start = Vec2(boss.pos)
        self.assertEqual(play('charge', lambda m: boss.pos + Vec2(300, 0).rotate(m.aim + 50)), 0); self.assertGreater(boss.pos.distance_to(start), 500); self.assertEqual(play('lance', lambda m: boss.pos + Vec2(900, 0).rotate(m.aim)), 0); self.assertEqual(play('firestorm', lambda m: boss.pos + Vec2(500, 0).rotate(m.aim + 60)), 0)

    def test_a_cloak_and_a_flash_pulse_stop_moves(self):
        g = self.g; boss = self.engage(); g.next_move = 0; g.player.owned_ships |= {'umbra', 'horizon'}; g.player.ship_id = 'umbra'; g.player.recalculate_stats(reset=True); g.ready_abilities(); g.use_ability(); g.update_warlord(DT); self.assertEqual(g.warlord_moves, []); g.end_ability('cloak'); g.update_warlord(DT); self.assertEqual(len(g.warlord_moves), 1)
        g.player.ship_id = 'horizon'; g.player.recalculate_stats(reset=True); g.ready_abilities(); g.use_ability(); self.assertEqual(g.warlord_moves, []); self.assertTrue(boss.alive)

    def test_moves_leave_the_shared_random_stream_alone(self):
        g = self.g; boss = self.engage('stoker')
        for kind in MOVES:
            state = random.getstate(); g.start_move(boss, kind)
            for _ in range(20): g.player.recovery_timer = 9; g.update_moves(boss, DT)
            self.assertEqual(random.getstate(), state, kind); g.warlord_moves = []

    # Winning ------------------------------------------------------------
    def test_wins_pay_more_each_time_and_earn_gear(self):
        g = self.g; xp = g.pilot['xp']
        for wins in range(RANKS + 1):
            boss = self.engage(wins=wins); self.assertEqual(boss.rank, min(RANKS, wins + 1)); credits = g.player.credits; bosses = g.statistics['bosses']; g.turn_warlord(boss); boss.hull = 0; boss.alive = False; g.resolve_destroyed_hostiles()
            self.assertEqual(g.player.credits - credits, PAY[wins] if wins < RANKS else REPEAT_PAY); self.assertEqual(rematch_pay(wins), g.player.credits - credits); self.assertEqual(g.rematches['wins']['grim_voss'], wins + 1); self.assertIsNone(g.rematches['challenge']); self.assertEqual(g.warlord_rest('grim_voss'), REST); self.assertEqual(g.statistics['bosses'], bosses + 1)
            self.assertEqual('reaver_fire_control_mk2' in g.player.owned_modules, True); self.assertEqual(MK3['grim_voss'][0] in g.player.owned_modules, wins >= 2); self.assertFalse(any(e.name.startswith(ESCORT_TAG) for e in g.enemies)); g.enemies = []; g.loot = []
        self.assertGreater(g.pilot['xp'], xp); self.assertIn('rematch 5', g.log[-1]['text'] + g.log[-2]['text']); self.assertTrue({'rematch', 'nemesis'} <= set(g.achievements)); self.assertTrue(any('beaten again' in n['text'] for n in g.news['items'])); self.assertTrue(g.save_game('slot_1'))

    def test_new_game_plus_keeps_wins_and_gear(self):
        g = self.g; self.beat('warden_axiom', 'grim_voss'); g.rematches['wins']['grim_voss'] = 3; g.player.owned_modules.add(MK3['grim_voss'][0]); g.rest_warlord('grim_voss'); self.assertTrue(g.start_new_game_plus('rustwing')); self.assertEqual(g.rematches['wins']['grim_voss'], 3); self.assertEqual(g.warlord_rest('grim_voss'), 0); self.assertIn(MK3['grim_voss'][0], g.player.owned_modules); g.validate_save(json.loads(json.dumps(g.snapshot()))); g.new_game(); self.assertEqual(g.rematches, empty_rematches())

    # Around it ----------------------------------------------------------
    def test_a_fight_can_be_saved_and_loaded(self):
        g = self.g; boss = self.engage('hollow_prophet', wins=2); g.turn_warlord(boss); boss.hull *= .4; self.assertTrue(g.save_game('slot_1')); g.enemies = []; self.assertTrue(g.load_game(self.path / 'slot_1.json')); boss = g.rematch_boss(); self.assertEqual((boss.rank, boss.phase), (3, 2)); g.update(DT); self.assertTrue(boss.guarded); self.assertEqual(sum(e.name.startswith(ESCORT_TAG) for e in g.enemies), 2)
        data = json.loads((self.path / 'slot_1.json').read_text()); here = data['systems'][data['current_system']]['system_id']
        def bad(change):
            copy = json.loads(json.dumps(data)); change(copy)
            with self.assertRaises(ValueError): g.prepare_load(copy)
        ranked = next(i for i, e in enumerate(data['system_states'][here]['enemies']) if e['rank'])
        for change in (lambda d: d.pop('rematches'), lambda d: d['rematches'].update(challenge=None), lambda d: d['rematches']['wins'].update(hollow_prophet=9), lambda d: d['rematches']['wins'].update(stoker=1), lambda d: d['rematches']['ready'].update(stoker=99999),
                       lambda d: d['rematches']['challenge'].update(system='nowhere'), lambda d: d['rematches']['challenge'].update(spot=[1]), lambda d: d['player']['owned_modules'].append(MK3['stoker'][0]), lambda d: d['system_states'][here]['enemies'][ranked].update(phase=3), lambda d: d['system_states'][here]['enemies'][ranked].update(rank=0)): bad(change)

    def test_format_44_saves_load_without_rematches(self):
        g = self.g; g.enemies = [main.Enemy('grim_voss', Vec2(500, 500), 3)]; data = json.loads(json.dumps(g.snapshot())); data['version'] = 44; del data['rematches']
        for state in data['system_states'].values():
            for e in state['enemies']: del e['rank'], e['phase']
        loaded = g.prepare_load(data); self.assertEqual(loaded['rematches'], empty_rematches()); self.assertEqual(loaded['entities']['enemies'][0].rank, 0)

    def test_the_simulator_offers_rematches_and_changes_nothing(self):
        g = self.g; self.beat('grim_voss'); g.fought = ['grim_voss']; g.rematches['wins']['grim_voss'] = 1; g.rematches['challenge'] = {'kind': 'grim_voss', 'system': g.systems[g.current_system].system_id, 'spot': None}; self.dock(); g.open_simulator(); g.sim_setup.update(kind='grim_voss'); self.assertEqual(g.sim_options('elite'), ['', 1, 2])
        self.assertEqual(g.sim_choice('elite'), ''); g.sim_setup['elite'] = 2; self.assertEqual(g.sim_options('threat'), [4]); g.draw(); before = json.dumps(g.snapshot(), sort_keys=True); before = {k: v for k, v in json.loads(before).items() if k != 'saved_at'}; self.assertTrue(g.start_simulation()); boss = g.rematch_boss(); self.assertEqual(boss.rank, 2); boss.hull = boss.hull_max * .3; g.state = 'flight'
        for _ in range(60): g.update(DT)
        self.assertEqual(boss.phase, 2); g.draw(); g.end_simulation(); after = {k: v for k, v in json.loads(json.dumps(g.snapshot(), sort_keys=True)).items() if k != 'saved_at'}; self.assertEqual(after, before)

    def test_the_screen_at_both_text_sizes(self):
        g = self.g; self.dock(); g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=pg.K_v, mod=0, unicode='')); self.assertEqual(g.state, 'warlords'); self.assertNotIn('stoker', g.warlord_list()); self.beat('stoker', 'grim_voss'); self.assertIn('stoker', g.warlord_list())
        for scale in (1, 1.3):
            g.settings['text_scale'] = scale; g.refresh_fonts()
            for kind in g.warlord_list(): g.choose_warlord(kind); g.draw(); accept = next(b for b in g.ui_buttons if b['label'] == 'Accept the challenge'); self.assertEqual(accept['enabled'], kind in ('stoker', 'grim_voss'))
        g.choose_warlord('grim_voss'); g.draw(); next(b for b in g.ui_buttons if b['label'] == 'Accept the challenge')['action'](); g.draw(); show = next(b for b in g.ui_buttons if b['label'] == 'Show on the chart'); show['action'](); self.assertEqual(g.state, 'sector'); self.assertEqual(g.systems[g.sector_selection].system_id, g.rematches['challenge']['system']); g.draw(); self.assertTrue(any('Challenge / ' in b['label'] for b in g.ui_buttons))

    def test_docking_tells_of_a_rematch_once(self):
        g = self.g; self.beat('grim_voss'); g.notifications = []; g.tell_of_rematch(); g.tell_of_rematch(); self.assertEqual(sum('wants a rematch' in n.text for n in g.notifications), 1)


if __name__ == '__main__':
    unittest.main()

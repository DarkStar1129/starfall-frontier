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
from epilogue import PAGES, write_epilogue  # noqa: E402
from finale import (BELT_REPAIR, BOUND, LULL, MARKER, OUTPOST_REPAIR, SITE_ID, WITNESS_THREAT, battle_hostile, empty_finale, older_finale)  # noqa: E402
from finale_data import (ALLIES, BATTLE, CHOICES, COST, DECISION, EYE_MODULE, FINISHED, GATE_SYSTEM, LEARNED, LOCK, SEAT, WAVES,  # noqa: E402
                         WITNESS)
from outpost import MODULES as OUTPOST_MODULES, new_outpost  # noqa: E402
from warlord_data import WARLORDS  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class FinaleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        self.begin()

    def begin(self):
        g = self.g; g.settings['autosave'] = False; g.first_flight_active = lambda: False; self.quiet(); g.player.credits = 50000
        g.trophies['warden_axiom'] = 1; g.player.owned_modules.add('axiom_lattice'); g.finale['warden'] = True

    def quiet(self):
        g = self.g; g.enemies = []; g.clear_traffic(); g.traffic.update(clock=600, arrivals=600)

    def index(self, sid): return next(i for i, s in enumerate(self.g.systems) if s.system_id == sid)

    def go(self, sid):
        g = self.g; g.docked = False; g.state = 'flight'; index = self.index(sid)
        if index != g.current_system: g.systems[index].discovered = True; g.jump_to_system(index); self.assertEqual(g.current_system, index)
        self.quiet()

    def dock(self): self.go('sys_0'); self.g.player.pos = Vec2(self.g.station_pos); self.g.docked = True; self.g.state = 'station'

    def fly(self, seconds):
        for _ in range(round(seconds / DT)): self.g.player.hull = max(self.g.player.hull, 1000); self.g.update(DT)

    def at_gate(self):
        self.go(GATE_SYSTEM); g = self.g; site = g.finale_site(); site.discovered = True; g.player.pos = Vec2(site.pos) + Vec2(60, 0); return site

    def beat(self):
        for e in self.g.enemies:
            if battle_hostile(e): e.hull = 0; e.alive = False
        self.fly(DT)

    def everyone(self):
        """The campaign in which every ally would come."""
        g = self.g; g.reputation['standings'].update(union=60, helix=60, belt=60); g.operation.update(stage=7, choice='open'); g.ashfall.update(stage=6, choice='light')
        g.outpost = new_outpost('sys_2', Vec2(2000, 2000), 0); g.outpost['modules'].update(dict.fromkeys(list(OUTPOST_MODULES)[:3], 1)); g.trophies['grim_voss'] = 1; g.rematches['wins']['grim_voss'] = 3

    def story_to(self, stage):
        g = self.g
        if g.finale['stage'] == 0 < stage: self.dock(); self.assertTrue(g.advance_finale(), g.finale_problem())
        if g.finale['stage'] == SEAT < stage: self.at_gate(); g.player.scan_cooldown = 0; g.scan()
        if g.finale['stage'] == LOCK < stage: self.dock(); g.player.inventory.update(COST); self.assertTrue(g.advance_finale())
        if g.finale['stage'] == BATTLE < stage: self.start(); self.win()
        self.assertEqual(g.finale['stage'], stage); return g

    def start(self): self.at_gate(); self.assertTrue(self.g.advance_finale(), self.g.finale_problem())

    def win(self):
        for _ in range(len(WAVES) + 1): self.fly(LULL + .2); self.assertTrue(any(battle_hostile(e) for e in self.g.enemies)); self.beat()

    def save_and_load(self):
        g = self.g; self.assertTrue(g.save_game('slot_1'), [n.text for n in g.notifications]); self.assertTrue(g.load_game(g.save_path('slot_1')), [n.text for n in g.notifications])
        g.first_flight_active = lambda: False; g.settings['autosave'] = False

    # The story -------------------------------------------------------------
    def test_the_warden_must_fall_in_this_campaign(self):
        g = self.g; g.finale = empty_finale(); self.dock(); self.assertIn('Warden', g.finale_problem()); self.assertFalse(g.advance_finale()); g.tell_of_finale(); self.assertFalse(g.finale_told)
        self.assertNotEqual(g.story_label(), 'The Last Watch'); g.open_expedition(); g.draw(); self.assertFalse(any(b['label'] == 'The Last Watch' for b in g.ui_buttons))
        g.docked = False; g.state = 'flight'; g.spawn_enemy('warden_axiom', g.player.pos + Vec2(300, 0), 1); g.enemies[-1].alive = False; self.fly(DT); self.assertTrue(g.finale['warden'])
        self.dock(); g.tell_of_finale(); self.assertTrue(g.finale_told); self.assertEqual(g.story_label(), 'The Last Watch'); self.assertEqual(g.story_status(), ('Ready to begin', True)); g.open_story(); self.assertEqual(g.state, 'finale'); g.draw()

    def test_the_whole_story_saved_at_every_step(self):
        for choice in CHOICES:
            g = self.g; g.new_game(); self.begin()
            for stage in range(1, DECISION + 1):
                self.story_to(stage); self.save_and_load(); self.assertEqual(g.finale['stage'], stage); g.open_finale(); g.draw(); g.back()
            self.assertFalse(g.choose_finale_ending(choice)); self.dock(); credits, rep = g.player.credits, g.reputation['standings']['helix']; g.open_finale(); g.draw()
            self.assertTrue(g.choose_finale_ending(choice)); self.assertEqual(g.player.credits, credits + CHOICES[choice][2]); self.assertEqual(g.reputation['standings']['helix'], rep + CHOICES[choice][3])
            self.assertEqual(EYE_MODULE in g.player.owned_modules, choice == 'watch'); self.assertEqual(g.state, 'epilogue'); self.assertFalse(g.choose_finale_ending(choice)); self.assertIn('last_watch', g.achievements); self.assertNotIn('everyone', g.achievements)
            self.save_and_load(); self.at_gate(); self.assertEqual((g.finale_site().name, g.finale_site().resolved), (CHOICES[choice][5], True)); g.update(DT); g.draw(); self.save_and_load()

    def test_other_stories_in_progress_keep_their_place(self):
        g = self.g; g.expedition['stage'] = 0; self.assertEqual(g.current_story(), 'finale'); g.expedition['stage'] = 1; self.assertEqual(g.current_story(), 'expedition')
        self.dock(); g.expedition['stage'] = 0; g.advance_finale(); self.assertTrue(g.finale['followed']); g.follow_ashfall(); self.assertEqual((g.finale['followed'], g.current_story()), (False, 'ashfall')); g.follow_finale(); self.assertFalse(g.ashfall['followed'])
        for opened in (g.open_expedition, g.open_ashfall): opened(); g.draw(); next(b for b in g.ui_buttons if b['label'] == 'The Last Watch')['action'](); self.assertEqual(g.state, 'finale')

    def test_tracking_leads_there(self):
        g = self.story_to(SEAT); g.track_finale(); self.assertEqual(g.state, 'flight'); g.draw(); self.go(GATE_SYSTEM); g.track_finale(); self.assertEqual(g.waypoint['label'], "The Warden's seat"); self.assertFalse(g.finale_site().discovered)
        self.assertIn('Scan', g.finale_problem()); g.draw(); self.story_to(LOCK); g.track_finale(); self.assertIsNotNone(g.waypoint)
        g.finale_site().discovered = True; g.activate_poi(g.finale_site()) if g.player.pos.distance_to(g.finale_site().pos) < 100 else None; self.assertIn('Dock', g.finale_problem())

    # Who comes --------------------------------------------------------------
    def test_nobody_comes_without_a_reason(self):
        self.assertEqual(self.g.willing_allies(), []); self.g.open_menu('finale_allies'); self.g.draw()
        for key in ALLIES: self.assertTrue(self.g.ally_state(key)[1], key)

    def test_everyone_comes_when_earned(self):
        g = self.g; self.everyone(); self.assertEqual(g.willing_allies(), list(ALLIES)); g.open_menu('finale_allies'); g.draw(); g.back(); self.assertEqual(g.state, 'finale')
        g.operation['choice'] = 'sell'; g.ashfall['choice'] = 'sell'; g.outpost = None; g.rematches['wins']['grim_voss'] = 2; self.assertEqual(g.willing_allies(), ['union', 'helix', 'belt'])
        g.traffic['wanted']['union'] = {'until': 5, 'fine': 100}; self.assertIn('robbery', g.ally_state('union')[1]); g.reputation['standings']['helix'] = 49; self.assertEqual(g.willing_allies(), ['belt'])
        g.faction_stories['stories']['belt']['choice'] = 'betray'; self.assertIn('forgotten', g.ally_state('belt')[1]); self.assertEqual(g.willing_allies(), []); g.reputation['standings']['belt'] = 80; self.assertEqual(g.willing_allies(), ['belt'])

    def test_a_beaten_warden_is_no_rival(self):
        g = self.g; g.rematches['wins']['warden_axiom'] = 5; self.assertEqual(g.rival(), ''); g.rematches['wins']['stoker'] = 4; g.rematches['wins']['grim_voss'] = 3; self.assertEqual(g.rival(), 'stoker')

    def test_gate_hostiles_know_you_are_there_and_show_plain_names(self):
        g = self.story_to(3); self.start(); self.fly(LULL + .2); probe = next(e for e in g.enemies if e.kind == 'sentinel_probe'); self.assertFalse(g.unnoticed()); self.assertNotIn('not noticed', g.hazard_status()[0])
        self.assertTrue(g.disable_line(probe).endswith('Disable the Sentinel Probe')); g.pois = [g.finale_site()]; g.spawn_salvage_wreck(probe); self.assertEqual(g.pois[-1].name, 'Sentinel Probe wreck')

    def test_patrols_come_stay_and_go(self):
        g = self.story_to(BATTLE); g.reputation['standings'].update(union=60, helix=60, belt=60); g.faction_stories['stories']['union']['choice'] = 'back'; self.start(); g.faction_stories['stories']['union']['choice'] = ''; ships = [s for s in g.traffic_ships if s.bound == BOUND]
        self.assertEqual(sorted(s.faction for s in ships), ['belt', 'helix', 'union', 'union', 'union']); site = g.finale_site()
        g.finale['lull'] = LULL; self.fly(5); g.enemies = []; self.save_and_load(); self.assertEqual(len([s for s in g.traffic_ships if s.bound == BOUND]), 5)
        for _ in range(4): g.finale['lull'] = LULL; self.fly(5)
        self.assertTrue(all(s.pos.distance_to(g.finale_site().pos) < 900 for s in g.traffic_ships if s.bound == BOUND)); self.assertGreaterEqual(len(g.traffic_ships), 5)
        g.leave_finale(); self.assertFalse(any(s.bound == BOUND for s in g.traffic_ships)); self.assertIsNotNone(site)

    # The battle -------------------------------------------------------------
    def test_waves_then_the_witness(self):
        g = self.story_to(BATTLE); self.start(); self.assertEqual((g.finale['wave'], g.finale['active']), (1, True)); self.assertTrue(g.busy_skies()); self.assertFalse(g.advance_finale())
        for wave, kinds in enumerate(WAVES, 1):
            self.assertIn(f'Wave {wave} of 3 in', g.finale_progress()); g.draw(); self.fly(LULL + .2); self.assertEqual(sorted(e.kind for e in g.enemies), sorted(kinds)); self.assertIn(f'{len(kinds)} left', g.finale_progress()); g.draw(); self.save_and_load(); self.assertTrue(g.finale['active']); self.beat()
        self.fly(LULL + .2); boss = g.witness(); self.assertIsNotNone(boss); self.assertIn('Witness', g.finale_progress()); self.save_and_load(); boss = g.witness(); g.draw()
        boss.hull = boss.hull_max * .4; self.fly(DT); self.assertEqual((boss.phase, boss.guarded), (2, True)); self.assertEqual(len(g.enemies), 3); g.draw(); self.save_and_load(); boss = g.witness(); self.assertEqual(boss.phase, 2)
        boss.alive = False; self.fly(DT); self.assertEqual((g.finale['stage'], g.finale['active'], g.enemies), (DECISION, False, [])); self.assertEqual(g.statistics['bosses'], 1); self.save_and_load()

    def test_what_the_allies_do(self):
        g = self.story_to(BATTLE); self.everyone(); self.start(); self.fly(LULL + .2); g.player.hull = 10; g.player.shield = 0
        for e in g.enemies: e.alive = False
        g.enemies = []; g.finale['lull'] = 1; g.update_finale(DT); self.assertGreater(g.player.hull, 10); g.player.hull = 10; g.finale['lull'] = 0; g.update_finale(DT); self.assertEqual(g.player.shield, g.player.stats['shield_max']); self.assertAlmostEqual(g.player.hull, 10 + (BELT_REPAIR + OUTPOST_REPAIR * DT) * g.player.stats['hull_max'])
        self.fly(LULL + .2); self.assertEqual(len([e for e in g.enemies if battle_hostile(e)]), 3); self.beat(); self.fly(LULL + .2); self.beat(); self.fly(LULL + .2); boss = g.witness(); plain = main.Enemy(WITNESS, Vec2(), WITNESS_THREAT); self.assertAlmostEqual(boss.shield_max, plain.shield_max / 2); self.assertGreater(boss.cooldown_mult, plain.cooldown_mult)
        self.beat(); self.assertIn('everyone', g.achievements)

    def test_leaving_keeps_the_wave_reached(self):
        g = self.story_to(BATTLE); self.start(); self.fly(LULL + .2); self.beat(); self.fly(LULL + .2); self.go('sys_0'); self.assertEqual((g.finale['active'], g.finale['wave']), (False, 2)); self.save_and_load()
        self.start(); self.assertEqual(g.finale['wave'], 2); self.fly(LULL + .2); self.assertEqual(len(g.enemies), len(WAVES[1])); g.player.hull = 0
        for _ in range(int(6 / DT)): g.update(DT)
        self.assertGreater(g.player.hull, 0); self.assertEqual((g.finale['active'], g.finale['wave']), (False, 2)); self.assertFalse(any(battle_hostile(e) for e in g.enemies)); self.save_and_load(); g.open_finale(); g.draw()

    def test_the_witness_fights_with_what_you_have_beaten(self):
        g = self.g; self.assertEqual((g.witness_moves(1), g.witness_moves(2)), (['lance'], ['cross'])); self.assertEqual(set(LEARNED), set(WARLORDS)); g.trophies.update(dict.fromkeys(WARLORDS, 1))
        self.assertEqual(len(g.witness_moves(1)), 5); self.assertEqual(len(g.witness_moves(2)), 5)
        self.story_to(BATTLE); g.finale['wave'] = 4; self.start(); self.fly(LULL + .2); boss = g.witness(); seen = set()
        for _ in range(int(80 / DT)):
            if g.witness() is None: break
            g.player.pos = boss.pos + Vec2(400, 0); boss.hull = boss.hull_max * (.9 if len(seen) < 5 else .4); g.player.hull = 1000; g.update(DT); g.draw() if len(g.warlord_moves) and g.warlord_moves[0].kind not in seen else None; seen |= {m.kind for m in g.warlord_moves}
        self.assertEqual(seen, {'broadside', 'mines', 'rain', 'lance', 'ring', 'charge', 'cross', 'firestorm'}); self.assertIn(WITNESS, g.combat_stats['sources'])

    def test_the_tern_slows_it(self):
        g = self.story_to(BATTLE); g.finale['wave'] = 4; self.start(); self.fly(LULL + .2); boss = g.witness(); g.player.pos = boss.pos + Vec2(300, 0)
        g.next_move = 0; g.run_witness(boss, DT); fast = g.next_move; g.warlord_moves = []; g.finale['allies'] = ['tern']; g.next_move = 0; g.run_witness(boss, DT); self.assertGreater(g.next_move, fast)

    def test_a_rematch_and_the_battle_keep_apart(self):
        g = self.story_to(BATTLE); self.at_gate(); g.rematches['challenge'] = {'kind': 'warden_axiom', 'system': GATE_SYSTEM, 'spot': list(g.player.pos)}; self.fly(DT); self.assertIsNotNone(g.rematch_boss()); self.assertIn('rematch', g.finale_problem())
        g.leave_warlord(); g.finale_site().discovered = True; self.assertTrue(g.advance_finale()); self.fly(1); self.assertIsNone(g.rematch_boss())

    # The epilogue -----------------------------------------------------------
    def test_every_ending_can_be_written_and_fits(self):
        g = self.g; self.story_to(DECISION); self.everyone(); g.finale['allies'] = list(ALLIES); g.passengers['served'] = 3; g.statistics.update(rescues=2, smuggled=5, ships_lost=3); g.play_seconds = 9000; self.dock(); g.trophies.update(dict.fromkeys(WARLORDS, 1))
        for scale in (100, 130):
            g.settings['text_scale'] = scale / 100 if isinstance(g.settings['text_scale'], float) else scale; g.refresh_fonts()
            for faction in ('back', 'betray', ''):
                for choice, tern, lantern in zip(CHOICES, ('open', 'keep', 'sell'), ('light', 'sell', '')):
                    g.finale['choice'] = choice; g.operation['choice'] = tern; g.ashfall['choice'] = lantern
                    for r in g.faction_stories['stories'].values(): r['choice'] = faction
                    pages = write_epilogue(g); self.assertEqual([p['page'] for p in pages], list(PAGES)); g.finale['story'] = pages; g.open_epilogue()
                    for page in pages:
                        g.draw(); width = 756; tall = sum(g.lines_needed(line, g.small, width) * (g.small.get_linesize() + 2) + 8 for line in page['lines']); self.assertLess(tall, 460, page['page']); g.turn_epilogue(1)
                    labels = [b['label'] for b in g.ui_buttons]; self.assertTrue({'Keep flying', 'New Game+', 'Main menu'} <= set(labels))

    def test_reading_again_and_moving_on(self):
        g = self.story_to(DECISION); self.dock(); g.choose_finale_ending('seal'); story = copy.deepcopy(g.finale['story']); self.assertEqual(g.back(), None); self.assertEqual(g.state, 'finale'); g.draw(); g.statistics['kills'] = 999
        self.assertTrue(g.advance_finale()); self.assertEqual((g.state, g.finale['story']), ('epilogue', story)); g.turn_epilogue(99); g.draw(); next(b for b in g.ui_buttons if b['label'] == 'Keep flying')['action'](); self.assertEqual(g.state, 'station')
        self.assertTrue(g.start_new_game_plus('rustwing')); self.assertEqual(g.finale, empty_finale()); self.save_and_load()

    # Saves ------------------------------------------------------------------
    def test_older_saves(self):
        g = self.g; self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); data = json.loads(path.read_text()); data['version'] = 48; del data['finale']; path.write_text(json.dumps(data)); self.assertTrue(g.load_game(path)); self.assertEqual(g.finale, {**empty_finale(), 'warden': True})
        self.assertEqual((older_finale({'warden_axiom': 0}), older_finale(None)), (empty_finale(), empty_finale()))

    def test_broken_saves_are_refused(self):
        g = self.story_to(BATTLE); self.start(); self.fly(LULL + .2); self.assertTrue(g.save_game('slot_1')); good = json.loads(g.save_path('slot_1').read_text()); g.validate_save(copy.deepcopy(good)); gate = lambda d: d['system_states'][GATE_SYSTEM]
        for harm in (lambda d: d.pop('finale'), lambda d: d['finale'].update(stage=9), lambda d: d['finale'].update(warden=False), lambda d: d['finale'].update(wave=0), lambda d: d['finale'].update(wave=5), lambda d: d['finale'].update(lull=99),
                     lambda d: d['finale'].update(active=False), lambda d: d['finale'].update(allies=['nobody']), lambda d: d['finale'].update(allies=['union', 'union']), lambda d: d['finale'].update(choice='seal'), lambda d: d['finale'].update(story=[{}]),
                     lambda d: gate(d)['pois'].__delitem__(next(i for i, p in enumerate(gate(d)['pois']) if MARKER in p['story_id'])), lambda d: next(p for p in gate(d)['pois'] if p['story_id'] == SITE_ID).update(resolved=True),
                     lambda d: d['finale'].update(stage=FINISHED, choice='watch', wave=0, active=False), lambda d: gate(d)['enemies'][0].update(phase=2)):
            bad = copy.deepcopy(good); harm(bad)
            with self.assertRaises((ValueError, KeyError)): g.validate_save(bad)

    def test_the_simulator_leaves_it_alone(self):
        g = self.story_to(LOCK); self.dock(); before = copy.deepcopy(g.finale); g.fought = ['grim_voss', WITNESS]; self.assertNotIn(WITNESS, g.sim_opponents()); g.open_simulator(); self.assertTrue(g.start_simulation()); self.fly(1); g.draw(); g.end_simulation(); self.assertEqual(g.finale, before)


if __name__ == '__main__':
    unittest.main()

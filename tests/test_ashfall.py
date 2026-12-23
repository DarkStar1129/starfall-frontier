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
from ashfall import CHOICES, CREW_TAG, DECISION, FINISHED, FURNACE, IDS, STAR_MODULE, TAP_SYSTEMS, TAPS, empty_ashfall  # noqa: E402
from ashfall_data import ANCHOR, HOSTILES, RAKER, STOKER  # noqa: E402
from boss_gear import FRONTIER_WARLORDS  # noqa: E402
from gravity import (CRUSH_STEP, SITE_GAP, TETHER_RANGE, THROWN_BURST, THROWN_PULL, THROWN_WARNING, WELL_CORE,  # noqa: E402
                     WELL_COUNT, WELL_GAP, WELL_REACH, Thrown)
from route_planner import JUMP_REACH, REVEAL_RADIUS  # noqa: E402
from ships import Enemy  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class AshfallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.first_flight_active = lambda: False; self.quiet(); g.player.credits = 50000

    def quiet(self):
        g = self.g; g.enemies = []; g.clear_traffic(); g.traffic.update(clock=600, arrivals=600)

    def index(self, sid): return next(i for i, s in enumerate(self.g.systems) if s.system_id == sid)

    def go(self, sid):
        g = self.g; g.docked = False; g.state = 'flight'; index = self.index(sid)
        if index != g.current_system:
            g.systems[index].discovered = True; g.jump_to_system(index); self.assertEqual(g.current_system, index)
        self.quiet()

    def dock(self, sid): self.go(sid); self.g.player.pos = Vec2(self.g.station_pos); self.g.docked = True; self.g.state = 'station'

    def fly(self, seconds):
        for _ in range(round(seconds / DT)): self.g.update(DT)

    def at_site(self, sid):
        self.go(sid); site = self.g.ashfall_site(); self.g.player.pos = Vec2(site.pos) + Vec2(60, 0); return site

    def beat(self, kinds=None):
        for e in self.g.enemies:
            if kinds is None or e.kind in kinds: e.hull = 0; e.alive = False
        self.fly(DT)

    def trophy(self): self.g.trophies['grim_voss'] = 1; self.g.player.owned_modules.add('reaver_fire_control')

    def story_to(self, stage):
        """Play the story through its own actions up to a stage."""
        g = self.g; self.trophy()
        if g.ashfall['stage'] == 0 < stage: self.dock('sys_0'); self.assertTrue(g.advance_ashfall())
        if g.ashfall['stage'] == 1 < stage: self.at_site('sys_11'); g.player.scan_cooldown = 0; g.scan()
        if g.ashfall['stage'] == 2 < stage:
            self.dock('sys_12'); g.player.inventory.update(engine_parts=8, scrap=30); self.assertTrue(g.advance_ashfall())
        if g.ashfall['stage'] == TAPS < stage:
            for sid in TAP_SYSTEMS: self.at_site(sid).discovered = True; self.assertTrue(g.advance_ashfall()); self.beat()
        if g.ashfall['stage'] == FURNACE < stage: self.at_site('sys_16').discovered = True; self.assertTrue(g.advance_ashfall()); self.beat()
        self.assertEqual(g.ashfall['stage'], stage); return g

    def save_and_load(self):
        g = self.g; self.assertTrue(g.save_game('slot_1'), [n.text for n in g.notifications]); self.assertTrue(g.load_game(g.save_path('slot_1')), [n.text for n in g.notifications])
        g.first_flight_active = lambda: False

    # The region ------------------------------------------------------------
    def test_the_old_frontier_is_unchanged_until_the_way_is_found(self):
        g = self.g; self.assertEqual(len(g.systems), 12); self.assertFalse(g.ashfall_open()); g.open_travel(); g.draw()
        next(b for b in g.ui_buttons if b['label'] == 'Uncharted')['action'](); self.assertEqual(g.state, 'ashfall'); g.draw(); g.back(); self.assertEqual(g.state, 'sector')

    def test_opening_adds_five_systems_with_everything_they_need(self):
        g = self.story_to(2); self.assertEqual([s.system_id for s in g.systems[12:]], list(IDS)); self.assertTrue(g.systems[12].discovered); self.assertFalse(g.systems[13].discovered)
        stations = {s.system_id for s in g.systems if s.has_station}; self.assertEqual((set(g.territory), set(g.hangars)), (stations, stations)); self.assertEqual({'sys_12', 'sys_14'}, stations & set(IDS))
        for new in g.systems[12:]:
            for old in g.systems[:12]:
                self.assertGreater(main.math.hypot(new.x - old.x, new.y - old.y), max(JUMP_REACH, REVEAL_RADIUS))
            self.assertTrue(any(main.math.hypot(new.x - s.x, new.y - s.y) <= JUMP_REACH for s in g.systems[12:] if s is not new))
        for sid in IDS: self.go(sid); self.assertFalse(any(p.boss_kind == STOKER for p in g.pois)); self.save_and_load()

    def test_every_system_has_a_way_out_for_a_ship_without_credits(self):
        g = self.story_to(3)
        for s in g.systems: s.discovered = True
        for sid in IDS:
            self.go(sid); g.player.credits = 0; self.assertEqual(g.emergency_tow_target() is None, g.systems[g.current_system].has_station); g.player.credits = 50000

    def test_the_travel_screen_and_planner_turn_the_page(self):
        g = self.story_to(3); g.docked = False; g.open_travel(); g.show_region(0); g.draw(); names = [b['label'] for b in g.ui_buttons]; self.assertTrue(any(n.startswith('12. Silent Halo') for n in names))
        next(b for b in g.ui_buttons if b['label'] == 'Ashfall')['action'](); g.draw(); names = [b['label'] for b in g.ui_buttons]
        self.assertTrue(any(n.startswith('1. Lantern Rest') for n in names)); self.assertFalse(any('Silent Halo' in n for n in names))
        g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_3, unicode='3')); self.assertEqual(g.sector_selection, 14)
        g.dispatch_event(main.pygame.event.Event(main.pygame.KEYDOWN, key=main.pygame.K_9, unicode='9')); self.assertEqual(g.sector_selection, 14)
        g.open_route_planner(); g.draw(); g.show_region(0, 'route_selection'); g.draw(); self.assertLess(g.route_selection, 12)
        g.travel_route['stops'] = ['sys_16', 'sys_0']; legs, problem = g.route_plan(); self.assertFalse(problem); self.assertEqual(legs[-1]['target'], 0); g.draw()

    # The story -------------------------------------------------------------
    def test_a_warlord_must_fall_first(self):
        g = self.g; self.dock('sys_0'); self.assertFalse(g.advance_ashfall()); g.tell_of_ashfall(); self.assertFalse(g.ashfall_told)
        self.trophy(); g.tell_of_ashfall(); self.assertTrue(g.ashfall_told); self.assertTrue(g.advance_ashfall()); self.assertEqual(g.ashfall['stage'], 1); self.assertTrue(g.systems[11].discovered)

    def test_the_whole_story_saved_at_every_step(self):
        for choice in CHOICES:
            g = self.g; g.new_game(); g.first_flight_active = lambda: False; self.quiet(); g.player.credits = 50000
            for stage in range(1, DECISION + 1):
                self.story_to(stage); self.save_and_load(); self.assertEqual(g.ashfall['stage'], stage); g.open_ashfall(); g.draw(); g.back()
            self.assertEqual(g.trophies[STOKER], 1); self.assertIn('gravity_anchor', g.player.owned_modules)
            self.assertFalse(g.choose_ashfall_ending(choice)); self.dock('sys_12'); credits, rep = g.player.credits, g.reputation['standings']['helix']
            self.assertTrue(g.choose_ashfall_ending(choice)); self.assertEqual(g.player.credits, credits + CHOICES[choice][2]); self.assertEqual(g.reputation['standings']['helix'] > rep, choice == 'light')
            self.assertEqual(STAR_MODULE in g.player.owned_modules, choice == 'light'); self.assertFalse(g.choose_ashfall_ending(choice)); self.save_and_load()
            self.assertEqual((g.ashfall['stage'], g.ashfall['choice']), (FINISHED, choice)); g.open_ashfall(); g.draw(); self.assertIn('lamplighter', g.achievements)

    def test_a_tap_closes_when_its_crew_is_gone(self):
        g = self.story_to(TAPS); site = self.at_site('sys_13'); self.assertIn('Scan', g.ashfall_problem()); g.player.scan_cooldown = 0; g.scan(); self.assertTrue(site.discovered); self.assertFalse(site.resolved)
        g.activate_poi(site); self.assertEqual(g.state, 'ashfall'); g.advance_ashfall(); crew = [e for e in g.enemies if e.name.startswith(CREW_TAG)]; self.assertEqual(len(crew), 2)
        self.save_and_load(); self.assertTrue(g.ashfall['active']); crew = [e for e in g.enemies if e.name.startswith(CREW_TAG)]; crew[0].alive = False; self.fly(DT); self.assertEqual(g.ashfall['taps'], [])
        self.beat(); self.assertEqual((g.ashfall['taps'], g.ashfall['active']), (['sys_13'], False)); self.save_and_load()

    def test_leaving_a_fight_puts_it_back(self):
        g = self.story_to(TAPS); self.at_site('sys_13').discovered = True; g.advance_ashfall(); self.go('sys_12'); self.assertFalse(g.ashfall['active']); self.save_and_load()
        g.docked = False; g.state = 'flight'; g.jump_to_system(self.index('sys_13')); self.assertFalse(any(e.name.startswith(CREW_TAG) for e in g.enemies)); self.assertEqual(g.ashfall['taps'], [])
        self.story_to(FURNACE); self.at_site('sys_16').discovered = True; g.advance_ashfall(); self.assertTrue(any(e.kind == STOKER for e in g.enemies)); self.save_and_load(); self.assertTrue(g.ashfall['active'])
        self.go('sys_12'); self.go('sys_16'); self.assertFalse(g.ashfall['active']); self.at_site('sys_16'); self.assertTrue(g.advance_ashfall()); self.beat(); self.assertEqual(g.ashfall['stage'], DECISION)

    def test_following_one_story_at_a_time(self):
        g = self.story_to(1); self.assertTrue(g.ashfall['followed']); self.assertIn('Last Lantern', g.story_label()); g.track_ashfall(); g.draw()
        g.follow_story(''); self.assertFalse(g.ashfall['followed']); g.open_story(); self.assertEqual(g.state, 'expedition'); g.draw()

    def test_who_rules_the_ashen(self):
        g = self.story_to(3); system = g.systems[12]; self.assertEqual(g.boss_for_system(system), 'grim_voss'); g.ashfall['stage'] = DECISION; self.assertEqual(g.boss_for_system(system), STOKER)
        self.assertTrue({g.enemy_for_system(system) for _ in range(60)} <= {RAKER, ANCHOR, 'raider_gunship'})

    def test_goals_of_the_old_frontier_do_not_need_the_ashfall(self):
        g = self.g; self.assertEqual(len(FRONTIER_WARLORDS), 4); g.trophies.update(dict.fromkeys(FRONTIER_WARLORDS, 1)); self.assertEqual(g.warlords_beaten(), 4); g.trophies['stoker'] = 1; self.assertEqual(g.warlords_beaten(), 4)

    # Gravity ---------------------------------------------------------------
    def well(self):
        g = self.story_to(TAPS); self.go('sys_13'); g.pois = [p for p in g.pois if p.story_id]; g.player.pos = Vec2(g.all_wells()[0]) + Vec2(200, 0); return g, Vec2(g.well_field[0])

    def test_wells_are_the_same_every_visit_and_keep_clear(self):
        g = self.story_to(TAPS)
        for sid in ('sys_13', 'sys_15', 'sys_16'):
            self.go(sid); wells = [tuple(w) for w in g.all_wells()]; self.assertTrue(5 <= len(wells) <= WELL_COUNT, (sid, len(wells)))
            for i, w in enumerate(wells):
                self.assertTrue(all(p.pos.distance_to(w) > SITE_GAP for p in g.pois)); self.assertTrue(all(Vec2(w).distance_to(o) > WELL_GAP for o in wells[:i]))
            self.go('sys_12'); self.assertEqual(g.all_wells(), []); self.go(sid); self.assertEqual([tuple(w) for w in g.all_wells()], wells)

    def test_a_well_pulls_but_never_beats_your_engines(self):
        g, well = self.well(); self.fly(1); near = g.player.pos.distance_to(well); self.assertLess(near, 160); self.assertIn('Gravity well', g.hazard_status()[0])
        g.player.pos = well + Vec2(WELL_CORE + 2, 0); g.maneuver_velocity = lambda dt, keys: Vec2(g.player.stats['speed'], 0); self.fly(3); self.assertGreater(g.player.pos.distance_to(well), WELL_REACH)
        g.maneuver_velocity = lambda dt, keys: None; g.player.vel = Vec2(); g.player.owned_modules.add('gravity_anchor'); g.player.modules['utility'] = 'gravity_anchor'; g.player.pos = well + Vec2(200, 0); self.fly(1); self.assertAlmostEqual(g.player.pos.distance_to(well), 200, delta=1)

    def test_the_middle_crushes_everyone(self):
        g, well = self.well(); g.player.pos = Vec2(well); before = g.player.hull + g.player.shield; g.spawn_enemy(RAKER, well + Vec2(5, 0), 1, elite=False); enemy = g.enemies[-1]; health = enemy.hull + enemy.shield
        g.loot.append(main.Loot('scrap', 1, Vec2(well), 'common', Vec2()))
        for _ in range(round(CRUSH_STEP * 2 / DT) + 2): g.update_gravity(DT)
        self.assertLess(g.player.hull + g.player.shield, before - 10); self.assertLess(enemy.hull + enemy.shield, health - 20); self.assertGreater(g.loot[0].pos.distance_to(well), WELL_CORE); self.assertIn('crushed', g.hazard_status()[0])

    def test_shots_bend_and_are_swallowed(self):
        g, well = self.well(); shot = main.Projectile(well + Vec2(-200, 120), Vec2(700, 0), 5, 'player', (255, 255, 255), 5, 4, 'pulse_laser'); lost = main.Projectile(Vec2(well), Vec2(1, 0), 5, 'enemy', (255, 255, 255), 5, 4, 'pulse_laser')
        g.projectiles = [shot, lost]; g.update_gravity(DT); self.assertEqual(g.projectiles, [shot]); self.assertLess(shot.vel.y, 0); self.assertAlmostEqual(shot.vel.length(), 700, places=3)

    def test_an_anchor_drags_you(self):
        g = self.g; g.player.pos = Vec2(1500, 1500); g.spawn_enemy(ANCHOR, Vec2(1500 + TETHER_RANGE - 20, 1500), 1, elite=False); anchor = g.enemies[-1]; g.update_gravity(.5); self.assertGreater(g.player.pos.x, 1530); self.assertIn('Tethered', g.hazard_status()[0]); g.draw()
        anchor.pos.x += 200; x = g.player.pos.x; g.update_gravity(.5); self.assertEqual(g.player.pos.x, x)

    def test_the_stoker_throws_wells(self):
        g = self.g; g.player.pos = Vec2(1500, 1500); g.enemies = [Enemy(STOKER, Vec2(1900, 1500), 1)]; g.throw_timer = .01; g.update_gravity(DT); self.assertEqual(len(g.thrown_wells), 1); g.draw()
        for distance, hurt in ((40, True), (THROWN_BURST + 60, False)):
            g.throw_timer = 99; g.player.pos = Vec2(1500, 1500); g.thrown_wells = [Thrown(Vec2(1500 - distance, 1500), THROWN_WARNING + THROWN_PULL - .01)]; g.player.shield = g.player.stats['shield_max']; g.update_gravity(DT); g.draw()
            self.assertEqual(g.player.shield < g.player.stats['shield_max'] - 5, hurt); self.assertEqual(g.thrown_wells, [])

    def test_the_new_hostiles(self):
        g = self.g
        for kind in HOSTILES:
            enemy = Enemy(kind, Vec2(1900, 1500), 2); self.assertIn(kind, g.assets.enemies); g.enemies = [enemy]; g.player.pos = Vec2(1500, 1500); self.fly(1); g.draw()
        boss = g.enemies[0]; boss.special_cd = 0; self.fly(DT); self.assertTrue(any(e.kind == RAKER for e in g.enemies))

    # Saves -----------------------------------------------------------------
    def test_older_saves_and_bad_records(self):
        g = self.g; self.assertTrue(g.save_game('slot_1')); path = g.save_path('slot_1'); data = json.loads(path.read_text()); old = copy.deepcopy(data); old['version'] = 39; del old['ashfall']; del old['trophies']['stoker']
        path.write_text(json.dumps(old)); self.assertTrue(g.load_game(path)); self.assertEqual((g.ashfall, g.trophies['stoker'], len(g.systems)), (empty_ashfall(), 0, 12))
        self.story_to(FURNACE); self.assertTrue(g.save_game('slot_1')); good = json.loads(path.read_text()); g.prepare_load(copy.deepcopy(good))
        def change(**kw): return lambda d: d['ashfall'].update(kw)
        for edit in (change(stage=1), change(stage=9), change(stage=TAPS), change(taps=['sys_13']), change(taps=['sys_1'] * 3), change(active=1), change(choice='light'), change(stage=FINISHED), lambda d: d.pop('ashfall'),
                     lambda d: d['systems'].pop(), lambda d: d['systems'][13].update(difficulty=1), lambda d: d['trophies'].pop('stoker'), lambda d: d['player']['owned_modules']['items'].append(STAR_MODULE) if isinstance(d['player']['owned_modules'], dict) and 'items' in d['player']['owned_modules'] else d.pop('ashfall'),
                     lambda d: next(p for p in d['system_states']['sys_13']['pois'] if ':ashfall:' in p['story_id']).update(resolved=False)):
            bad = copy.deepcopy(good); edit(bad)
            with self.assertRaises((ValueError, KeyError)): g.prepare_load(bad)


if __name__ == '__main__':
    unittest.main()

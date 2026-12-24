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
from abilities import (  # noqa: E402
    BLINK_RANGE, BLINK_SHIELD, CHARGE_DAMAGE, CHARGE_FUSE, DECOY_HULL, DRONES, FLASH_SILENCE, JAM_SPREAD, SALVO_SHOTS, Decoy, empty_waits)
from ability_data import ABILITIES, HULL_ABILITIES, SLOTS, ability_lines  # noqa: E402
from fleet_data import BUILDS, HULL_ROLES  # noqa: E402
from pad_layout import DEFAULT_PAD_BUTTONS, PAD_ACTIONS  # noqa: E402
from preferences import DEFAULT_BINDINGS  # noqa: E402
from ships import Enemy  # noqa: E402

pg, Vec2 = main.pygame, main.Vec2
DT = 1 / 30


class AbilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.addCleanup(pg.quit)
        self.path = Path(temp.name)
        self.g = g = main.Game((960, 540), data_dir=self.path, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False; g.enemies = []; g.traffic_ships = []; g.player.pos = Vec2(1500, 1500)

    def fly(self, hull):
        g = self.g; p = g.player; p.owned_ships.add(hull); p.ship_id = hull; p.recalculate_stats(reset=True); g.ready_abilities(); g.state = 'flight'; g.docked = False
        return p

    def hostile(self, kind='raider_gunship', offset=(300, 0), threat=3):
        e = Enemy(kind, self.g.player.pos + Vec2(offset), threat); self.g.enemies.append(e); return e

    def step(self, seconds):
        for _ in range(round(seconds / DT)): self.g.update(DT)

    def still(self, enemy): enemy.speed = 0; enemy.cooldown = 99; return enemy

    def key(self, key): self.g.dispatch_event(pg.event.Event(pg.KEYDOWN, key=key, mod=0, unicode=''))

    # Data ---------------------------------------------------------------
    def test_every_hull_has_a_working_ability_a_build_and_text(self):
        g = self.g; self.assertEqual(set(HULL_ABILITIES), set(main.SHIP_HULLS)); self.assertEqual({k for keys in HULL_ABILITIES.values() for k in keys}, set(ABILITIES)); self.assertEqual({b['hull'] for b in BUILDS}, set(HULL_ROLES))
        for hull, keys in HULL_ABILITIES.items():
            self.assertLessEqual(len(keys), SLOTS); self.assertEqual(len(ability_lines(hull)), len(keys))
            for slot, key in enumerate(keys):
                p = self.fly(hull); g.enemies = []; self.still(self.hostile()); p.angle = 0; p.hull = p.stats['hull_max'] * .3
                self.assertLess(ABILITIES[key]['energy'], p.stats['energy_max'] / 2); self.assertGreater(ABILITIES[key]['wait'], ABILITIES[key]['time'])
                energy = p.energy; self.assertTrue(g.use_ability(slot), key); self.assertAlmostEqual(p.energy, energy - ABILITIES[key]['energy']); self.assertEqual(g.ability_wait[slot], ABILITIES[key]['wait'])
                self.assertEqual(g.ability_running(key), bool(ABILITIES[key]['time']))
                self.step(.2); g.draw(); self.step(ABILITIES[key]['time'] + .5); self.assertFalse(g.ability_running(key)); self.assertEqual(p.effects, {}); g.draw()

    def test_keys_controller_and_flight_buttons_use_abilities(self):
        g = self.g; self.fly('umbra'); self.assertEqual((DEFAULT_BINDINGS['Ship ability'], DEFAULT_BINDINGS['Second ability']), (pg.K_5, pg.K_6)); self.assertEqual(DEFAULT_PAD_BUTTONS['rs'], 'Ship ability'); self.assertIn('Second ability', PAD_ACTIONS)
        self.key(pg.K_5); self.assertTrue(g.hidden()); self.key(pg.K_6); self.assertTrue(g.ability_running('jammer')); g.ready_abilities(); g.player.energy = 150
        rect = g.ability_chips()[1][1]; g.window_to_game = lambda p: Vec2(p); g.route_flight_hud(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center, button=1)); self.assertTrue(g.ability_running('jammer'))
        self.fly('rustwing'); self.assertEqual(len(g.ability_chips()), 1); self.key(pg.K_6); self.assertIn('no second ability', g.notifications[-1].text)

    def test_waiting_energy_and_ending_early(self):
        g = self.g; p = self.fly('bulwark'); self.assertTrue(g.use_ability()); self.step(1); self.assertTrue(g.use_ability()); self.assertFalse(g.ability_running('brace')); self.assertGreater(g.ability_wait[0], 20)
        energy = p.energy; self.assertFalse(g.use_ability()); self.assertEqual(p.energy, energy); self.assertIn('ready in', g.notifications[-1].text)
        self.step(ABILITIES['brace']['wait']); p.energy = 5; self.assertFalse(g.use_ability()); self.assertIn('energy', g.notifications[-1].text)
        p.energy = 99; p.hull = 0; self.assertFalse(g.use_ability())

    # Each ability -------------------------------------------------------
    def test_patch_up_stops_at_seventy_percent_and_at_the_repair_limit(self):
        g = self.g; p = self.fly('rustwing'); top = p.stats['hull_max']; self.assertFalse(g.use_ability()); p.hull = top * .7; self.assertFalse(g.use_ability()); self.assertTrue(any('below 70%' in n.text for n in g.notifications))
        p.hull = top * .1; self.assertTrue(g.use_ability()); self.step(4.2); self.assertAlmostEqual(p.hull, top * .5, delta=top * .02)
        g.ready_abilities(); g.use_ability(); self.step(4.2); self.assertAlmostEqual(p.hull, top * .7, delta=.01)
        p.hull = top * .1; g.repair_limit = lambda: top * .15; g.ready_abilities(); g.use_ability(); self.step(4.2); self.assertAlmostEqual(p.hull, top * .15, delta=.01)

    def test_overdrive_brace_and_siege_change_the_ship_and_wear_off(self):
        g = self.g; p = self.fly('viper'); speed, wait, cost = p.stats['speed'], p.weapon_cooldown('pulse_laser'), p.weapon_energy_cost('pulse_laser')
        g.use_ability(); self.assertAlmostEqual(p.stats['speed'], speed * 1.35); self.assertAlmostEqual(p.weapon_cooldown('pulse_laser'), wait * .6); self.assertAlmostEqual(p.weapon_energy_cost('pulse_laser'), cost / 2); self.step(6.2); self.assertAlmostEqual(p.stats['speed'], speed)
        p = self.fly('bulwark'); self.assertAlmostEqual(p.take_damage(10), 10); g.use_ability(); self.assertAlmostEqual(p.take_damage(10), 3.5)
        p = self.fly('bastion'); damage, reach = p.weapon_damage('kinetic_cannon'), p.weapon_range('kinetic_cannon'); p.vel = Vec2(100, 0); g.use_ability(); self.step(.1); self.assertLess(p.vel.length(), 15); self.assertAlmostEqual(p.weapon_damage('kinetic_cannon'), damage * 1.5); self.assertAlmostEqual(p.weapon_range('kinetic_cannon'), reach * 1.35)

    def test_hostiles_shoot_the_decoy_until_it_breaks_but_bosses_do_not(self):
        g = self.g; self.fly('mule'); e = self.hostile(); boss = self.hostile('grim_voss', (0, 500)); self.assertIs(g.enemy_target(e), g.player); g.use_ability(); self.assertIsInstance(g.enemy_target(e), Decoy); self.assertIs(g.enemy_target(boss), g.player)
        g.enemies = [e]; g.player.pos += Vec2(-300, 0); e.cooldown = 0; shield = g.player.shield + g.player.hull
        self.step(4); self.assertLess(g.decoy.hull, DECOY_HULL); self.assertGreaterEqual(g.player.shield + g.player.hull, shield)
        g.decoy.hull = 0; self.step(.1); self.assertIsNone(g.decoy); self.assertFalse(g.ability_running('decoy')); self.assertIs(g.enemy_target(e), g.player)

    def test_flash_pulse_silences_and_uncloaks(self):
        g = self.g; self.fly('horizon'); near, far, boss = self.hostile(), self.hostile(offset=(900, 0)), self.hostile('grim_voss', (0, 400)); stalker = self.hostile('raider_stalker', (0, -300)); stalker.special_cd = 3; self.assertTrue(stalker.cloaked)
        for e in g.enemies: e.cooldown = 0; e.charge_time = .5
        g.use_ability(); self.assertEqual((near.cooldown, far.cooldown, boss.cooldown, near.charge_time), (FLASH_SILENCE, 0, FLASH_SILENCE / 2, 0)); self.assertFalse(stalker.cloaked)

    def test_blink_jumps_the_way_you_fly_and_stays_clear_of_rocks_and_edges(self):
        g = self.g; p = self.fly('kestrel'); start = Vec2(p.pos); p.vel = Vec2(0, 200); p.angle = 0; g.use_ability(); self.assertAlmostEqual((p.pos - start).y, BLINK_RANGE); g.ready_abilities()
        p.vel = Vec2(); start = Vec2(p.pos); g.use_ability(); self.assertAlmostEqual((p.pos - start).x, BLINK_RANGE); g.ready_abilities()
        class Rock: pos = p.pos + Vec2(BLINK_RANGE, 0); radius = 60
        g.rocks = lambda: [Rock]; start = Vec2(p.pos); g.use_ability(); self.assertGreater(p.pos.distance_to(Rock.pos), 94); self.assertGreater(p.pos.x, start.x + 200); g.ready_abilities()
        p.pos = Vec2(100, 100); p.angle = 180; g.use_ability(); self.assertGreaterEqual(p.pos.x, 38)

    def test_blink_restores_some_shield_but_never_more_than_full(self):
        g = self.g; p = self.fly('kestrel'); top = p.stats['shield_max']; p.shield = 0; g.use_ability(); self.assertAlmostEqual(p.shield, top * BLINK_SHIELD); g.ready_abilities(); p.shield = top - 1; p.energy = 99; g.use_ability(); self.assertEqual(p.shield, top)

    def test_blast_charge_hits_what_is_near_and_is_logged(self):
        g = self.g; self.fly('prospector').angle = 0; near, far = self.still(self.hostile(offset=(700, 150), threat=9)), self.still(self.hostile(offset=(1100, 0))); whole = near.hull + near.shield
        g.use_ability(); self.step(CHARGE_FUSE - .2); self.assertEqual(near.hull + near.shield, whole); self.step(.4); self.assertAlmostEqual(whole - near.hull - near.shield, CHARGE_DAMAGE, delta=3); self.assertEqual(far.hull, far.hull_max)
        self.assertAlmostEqual(g.combat_stats['hulls']['prospector']['damage'], CHARGE_DAMAGE, delta=3); self.assertEqual(g.blast_charges, [])

    def test_a_blast_charge_goes_off_early_near_a_hostile(self):
        g = self.g; self.fly('prospector').angle = 0; near = self.still(self.hostile(offset=(250, 0), threat=9)); whole = near.hull + near.shield; g.use_ability(); self.step(.7); self.assertEqual(g.blast_charges, []); self.assertLess(near.hull + near.shield, whole)

    def test_a_kill_by_an_ability_counts_like_any_other(self):
        g = self.g; self.fly('prospector').angle = 0; e = self.still(self.hostile(offset=(100, 0))); e.hull, e.shield = 5, 0; score, kills = g.player.score, g.statistics['kills']; g.use_ability(); self.step(2); self.assertNotIn(e, g.enemies); self.assertGreater(g.player.score, score); self.assertEqual(g.statistics['kills'], kills + 1)

    def test_tractor_beam_pulls_loot_and_holds_a_hostile(self):
        g = self.g; self.fly('magpie'); boss = self.hostile('grim_voss', (200, 0)); e = self.hostile('raider_scout', (400, 0)); spot = Vec2(e.pos); g.loot = [main.Loot('scrap', 2, g.player.pos + Vec2(-800, 0))]; scrap = g.player.inventory['scrap']
        g.enemies = [boss, e]; g.use_ability(); self.assertIs(g.held[0], e); g.enemies = [e]; e.cooldown = 0; g.projectiles = []; self.step(1); self.assertFalse(g.projectiles, 'a held hostile cannot fire'); self.assertLess(e.pos.distance_to(spot), 1); self.step(1); self.assertEqual(g.player.inventory['scrap'], scrap + 2); self.step(4); self.assertIsNone(g.held); self.assertGreater(e.pos.distance_to(spot), 5)

    def test_salvo_spreads_over_hostiles_in_front(self):
        g = self.g; p = self.fly('shrike'); p.angle = 0; self.assertFalse(g.use_ability()); behind = self.still(self.hostile(offset=(-300, 0))); self.assertFalse(g.use_ability()); a, b = self.still(self.hostile(offset=(400, -150), threat=8)), self.still(self.hostile(offset=(400, 150), threat=8))
        self.assertTrue(g.use_ability()); self.assertEqual(len(g.projectiles), SALVO_SHOTS); self.assertEqual(g.combat_stats['weapons']['missile_rack']['shots'], SALVO_SHOTS); self.assertEqual(p.weapon_cooldowns['missile_rack'], 0); self.step(1.5)
        self.assertLess(a.hull + a.shield, a.hull_max + a.shield_max); self.assertLess(b.hull + b.shield, b.hull_max + b.shield_max); self.assertEqual(behind.hull, behind.hull_max)

    def test_cloak_hides_from_everyone_until_you_fire(self):
        g = self.g; p = self.fly('umbra'); e, boss = self.hostile(offset=(250, 0)), self.hostile('grim_voss', (0, 400)); self.step(.5); self.assertEqual(g.notice_factor(e, p), 1); g.projectiles = []
        self.key(pg.K_5); self.assertEqual((g.notice_factor(e, p), g.notice_factor(boss, p)), (0, 0)); self.step(3); self.assertEqual(g.projectiles, []); self.assertEqual(e.vel, Vec2())
        damage = p.weapon_damage(p.current_weapon()); p.weapon_cooldowns = dict.fromkeys(p.weapon_cooldowns, 0.0); p.energy = 90; g.suppress_fire = False; g.fire_active = lambda pressed: True; g.update(DT); self.assertFalse(g.hidden()); shot = next(s for s in g.projectiles if s.owner == 'player'); self.assertAlmostEqual(shot.damage, damage * 2)
        shot = p.fire(); self.assertTrue(shot is None or shot.damage < damage * 1.1); self.assertEqual(g.notice_factor(boss, p), 1); self.assertGreater(g.ability_wait[0], 10)

    def test_hostiles_near_a_cloaked_ship_turn_to_its_wingmen(self):
        g = self.g; self.fly('umbra'); g.docked = True; g.player.credits = 9999; g.player.pos = Vec2(g.station_pos); g.hire_wingman(g.wingman_roster()[0]); g.docked = False; g.player.pos = Vec2(1500, 1500); g.reset_wingmen_flight()
        ship = g.active_wingmen()[0][1]; ship.pos = g.player.pos + Vec2(-300, 0); e = self.hostile(offset=(200, 0)); self.assertIs(g.enemy_target(e), g.player); g.use_ability(); self.assertIs(g.enemy_target(e), ship); self.assertEqual(g.notice_factor(e, ship), 1)

    def test_the_umbra_is_noticed_later(self):
        g = self.g; g.systems[g.current_system].hazard = 'Clear'; far, near = self.hostile(offset=(900, 0)), self.hostile(offset=(600, 0)); p = self.fly('rustwing'); self.assertEqual(g.notice_factor(far, p), 1); self.assertFalse(g.unnoticed())
        p = self.fly('umbra'); self.assertAlmostEqual(g.notice_factor(far, p), .6); self.assertEqual(g.notice_factor(near, p), 1); self.assertTrue(g.unnoticed()); self.assertEqual(g.hazard_status()[0], 'Hostiles have not noticed you'); far.hull -= 1; self.assertEqual(g.notice_factor(far, p), 1); self.assertFalse(g.unnoticed())
        g.systems[g.current_system].hazard = 'Nebula'; g.reset_hazards(); other = self.hostile(offset=(900, 0)); self.assertAlmostEqual(g.notice_factor(other, p), .33); self.assertEqual(g.notice_factor(self.hostile('grim_voss', (900, 0)), p), 1)
        g.systems[g.current_system].hazard = 'Clear'

    def test_the_jammer_turns_shots_away(self):
        g = self.g; self.fly('umbra'); e = self.hostile(offset=(500, 0)); far = self.hostile(offset=(1050, 0)); self.assertFalse(g.jammed(e)); g.use_ability(1); self.assertTrue(g.jammed(e)); self.assertFalse(g.jammed(far))
        turns = []
        for _ in range(40): shot = e.make_projectile(Vec2(-1, 0)); before = Vec2(shot.vel); g.jam(e, shot); turns.append(before.angle_to(shot.vel)); self.assertAlmostEqual(shot.vel.length(), before.length(), delta=.01)
        turns = [abs((t + 180) % 360 - 180) for t in turns]; self.assertTrue(all(JAM_SPREAD[0] - .01 <= t <= JAM_SPREAD[1] + .01 for t in turns)); shot = far.make_projectile(Vec2(-1, 0)); before = Vec2(shot.vel); g.jam(far, shot); self.assertEqual(shot.vel, before)

    def test_jamming_makes_hostiles_miss_far_more(self):
        def hurt(jam):
            random.seed(4); g = self.g; p = self.fly('umbra'); g.enemies, g.projectiles = [], []; lost = 0
            for x, y in ((420, 0), (-420, 0), (0, 420)): e = self.hostile(offset=(x, y)); e.speed = 0
            for _ in range(8 * 30):
                if jam: g.ability_on['jammer'] = 1.0
                p.shield, p.hull = p.stats['shield_max'], p.stats['hull_max']; before = p.shield + p.hull; g.update(DT); lost += before - p.shield - p.hull
            return lost
        plain, jammed = hurt(False), hurt(True); self.assertGreater(plain, 20); self.assertLess(jammed, plain * .5)

    def test_drones_fight_are_shot_down_and_leave(self):
        g = self.g; self.fly('hive'); e = self.still(self.hostile(threat=9)); whole = e.hull + e.shield; g.use_ability(); self.assertEqual(len(g.drones), DRONES); self.step(5); self.assertLess(e.hull + e.shield, whole); row = g.combat_stats['hulls']['hive']; self.assertGreater(row['damage'], 0); self.assertEqual(g.combat_stats['turrets']['damage'], 0)
        g.drones[0].hull = -1; self.step(.1); self.assertEqual(len(g.drones), DRONES - 1)
        for d in g.drones: d.hull = 0
        self.step(.1); self.assertEqual((g.drones, g.ability_running('drones')), ([], False)); g.ready_abilities(); g.player.energy = 99; g.use_ability(); self.step(21); self.assertEqual(g.drones, [])

    def test_rally_restores_shields_and_strengthens_the_wing(self):
        g = self.g; p = self.fly('paragon'); g.docked = True; p.credits = 9999; p.pos = Vec2(g.station_pos); g.hire_wingman(g.wingman_roster()[0]); g.docked = False; pilot = g.wingmen['pilots'][0]; pilot['shield'] = 0; p.shield = 0
        self.assertAlmostEqual(g.wing_power(), 1.15); g.use_ability(); self.assertAlmostEqual(p.shield, p.stats['shield_max'] * .35, delta=.1); self.assertGreater(pilot['shield'], 10); self.assertAlmostEqual(g.wing_power(), 1.15 * 1.6); self.fly('viper'); self.assertEqual(g.wing_power(), 1)

    # Around them --------------------------------------------------------
    def test_docking_jumping_and_losing_the_ship_clear_what_is_running(self):
        g = self.g; self.fly('umbra'); g.use_ability(); g.player.pos = Vec2(g.station_pos); g.player.vel = Vec2(); self.key(pg.K_e); self.assertTrue(g.docked); self.assertEqual((g.ability_on, g.ability_wait, g.player.effects), ({}, [0, 0], {}))
        self.fly('hive'); g.use_ability(); g.reset_hazards(); self.assertEqual((g.drones, g.ability_on), ([], {})); self.assertGreater(g.ability_wait[0], 0)
        self.fly('mule'); g.use_ability(); g.player.hull = 0; g.begin_destruction(); self.assertIsNone(g.decoy); g.draw()

    def test_waiting_times_are_saved_and_effects_are_not(self):
        g = self.g; self.fly('umbra'); g.use_ability(); self.step(1); self.assertTrue(g.save_game('slot_1')); data = json.loads((self.path / 'slot_1.json').read_text()); self.assertEqual(data['version'], main.SAVE_VERSION); self.assertNotIn('effects', data['player'])
        self.assertTrue(g.load_game(self.path / 'slot_1.json')); self.assertAlmostEqual(g.ability_wait[0], 25, delta=.1); self.assertFalse(g.hidden()); self.assertEqual(g.player.effects, {}); self.assertEqual(g.player.ship_id, 'umbra')
        old = dict(data, version=43); del old['ability_wait']; self.assertEqual(g.prepare_load(old)['ability_wait'], empty_waits())
        for bad in (None, [0], [0, -1], [0, 'x'], [0, 999], [True, 0]):
            with self.assertRaises(ValueError): g.prepare_load(dict(json.loads((self.path / 'slot_1.json').read_text()), ability_wait=bad))

    def test_abilities_leave_the_shared_random_stream_alone(self):
        g = self.g; e = self.still(self.hostile())
        for hull, keys in HULL_ABILITIES.items():
            self.fly(hull); g.player.pos = Vec2(1500, 1500); g.player.hull = 20; g.player.angle = 0; state = random.getstate()
            for slot in range(len(keys)): g.player.energy = 90; self.assertTrue(g.use_ability(slot)); g.update_abilities(DT); g.jam(e, main.Projectile(Vec2(e.pos), Vec2(1, 0), 1, 'enemy', (1, 1, 1), 1, 3, 'pulse_laser'))
            self.assertEqual(random.getstate(), state, hull)

    def test_a_cloak_stops_inspections_and_siphons(self):
        g = self.g; self.fly('umbra'); s = self.hostile('cult_siphoner', (200, 0)); self.assertTrue(g.siphoning(s)); self.assertGreater(g.scan_distance(), 0); g.use_ability(); self.assertFalse(g.siphoning(s)); self.assertEqual(g.scan_distance(), 0)

    def test_the_simulator_tries_abilities_and_starts_them_ready(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.state = 'station'; g.ability_wait = [9.0, 0.0]; g.open_simulator(); g.sim_setup.update(ship=next(i for i, b in enumerate(BUILDS) if b['hull'] == 'umbra')); self.assertTrue(g.start_simulation()); self.assertEqual(g.ability_wait, [0, 0]); self.key(pg.K_5); self.assertTrue(g.hidden()); g.update(DT); g.draw()
        g.end_simulation(); self.assertFalse(g.hidden()); self.assertEqual((g.player.ship_id, g.player.effects), ('rustwing', {})); self.assertEqual(g.ability_wait, [9.0, 0.0])

    def test_shipyard_shows_and_announces_abilities(self):
        g = self.g; g.docked = True; g.player.pos = Vec2(g.station_pos); g.player.credits = 9999; g.open_menu('shipyard'); g.select_fleet_entry(list(main.SHIP_HULLS).index('umbra')); g.fleet_tab = 'ability'; g.draw(); g.notifications = []; self.assertTrue(g.apply_fleet()); self.assertIn('Special: Cloak [5], Jammer [6].', g.notifications[0].text)


if __name__ == '__main__':
    unittest.main()

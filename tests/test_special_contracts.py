"""Special board contracts: convoy escorts, rush deliveries and timed strikes."""
import copy
import json
import os
import random
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from persistence import read_json
from special_contracts import ESCORT_LEASH, ESCORT_WAVES, Freighter, escort_ratio

Vec2 = main.Vec2


class SpecialContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        for system in self.g.systems:
            system.discovered = True
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.enemies = []
        self.dock()

    def dock(self, index=None):
        if index is not None and index != self.g.current_system:
            self.g.docked = False
            self.g.jump_to_system(index)
        self.g.docked = True; self.g.state = 'station'
        self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = Vec2()
        self.g.open_menu('missions')

    def undock(self, pos=None):
        self.g.docked = False; self.g.state = 'flight'
        if pos is not None:
            self.g.player.pos = Vec2(pos)

    def post(self, kind, seed=3):
        """Post one special contract of the given kind on this station's board and accept it."""
        station = self.g.systems[self.g.current_system]
        board = self.g.contract_board
        mid = f'offer_{board["serial"]}'; board['serial'] += 1
        maker = {'escort': self.g.make_escort_offer, 'rush': self.g.make_rush_offer, 'strike': self.g.make_strike_offer}[kind]
        mission = maker(random.Random(seed), station, mid)
        self.assertIsNotNone(mission)
        self.g.missions.append(mission)
        entry = board['stations'][station.system_id]
        for old in entry['offers']:
            self.g.retire_offer(next(m for m in self.g.missions if m.mission_id == old))
        entry['offers'] = [mid]
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))
        self.assertTrue(mission.active)
        return mission, board['terms'][mid]

    def gone(self, mission):
        self.assertNotIn(mission, self.g.missions)
        self.assertNotIn(mission.mission_id, self.g.contract_board['terms'])

    def standing(self, faction='union'):
        return self.g.reputation['standings'][faction]

    # ------------------------------------------------------------------
    def test_boards_post_every_kind_with_its_terms(self):
        before = random.getstate()
        kinds = set()
        self.g.session_id = 'fixed-board-seed'   # boards are seeded by session; keep this test deterministic
        for _ in range(12):
            self.g.refresh_contract_board(force=True)
            offers = self.g.contract_board['stations'][self.g.systems[0].system_id]['offers']
            self.assertIn(len(offers), (4, 5))   # 5 when the station's faction offer is not a duplicate
            for offer in offers:
                terms = self.g.contract_board['terms'].get(offer)
                if terms:
                    kinds.add(terms['kind'])
        self.assertEqual(kinds, {'escort', 'rush', 'strike'})
        self.assertEqual(random.getstate(), before, 'boards never touch the shared random stream')
        live = {m.mission_id for m in self.g.missions}
        self.assertTrue(set(self.g.contract_board['terms']) <= live, 'stale offers drop their terms')
        self.g.draw()

    def test_escort_runs_to_the_lane_and_pays(self):
        mission, terms = self.post('escort')
        self.assertEqual(self.g.waypoint['label'], 'Escort freighter')
        self.assertIn('waiting', self.g.contract_status(mission))
        self.g.update_special_contracts(0.1)
        self.assertEqual(terms['state'], 'waiting', 'docked ships do not start the run')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        self.assertEqual(terms['state'], 'moving')
        self.g.draw()
        for _ in range(4000):
            self.g.player.pos = Vec2(terms['pos']) + Vec2(80, 0)
            self.g.enemies = []
            self.g.update_special_contracts(0.1)
            if terms['state'] == 'arrived':
                break
        self.assertTrue(mission.completed)
        self.assertEqual(terms['waves'], len(ESCORT_WAVES))
        self.dock()
        credits, union = self.g.player.credits, self.standing()
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))
        self.assertTrue(mission.claimed)
        self.assertEqual(self.g.player.credits, credits + mission.reward['credits'])
        self.assertGreater(self.standing(), union)

    def test_escort_ambushes_target_the_freighter(self):
        mission, terms = self.post('escort')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        while escort_ratio(terms) < ESCORT_WAVES[0]:
            self.g.player.pos = Vec2(terms['pos']) + Vec2(80, 0)
            self.g.update_special_contracts(0.1)
        self.assertEqual(terms['waves'], 1)
        self.assertGreaterEqual(len(self.g.enemies), 2)
        self.assertTrue(any('Ambush' in n.text for n in self.g.notifications))
        raider = self.g.enemies[0]
        self.g.player.pos = Vec2(terms['pos']) + Vec2(-ESCORT_LEASH + 50, 0)
        raider.pos = Vec2(terms['pos']) + Vec2(200, 0)
        self.assertIsInstance(self.g.enemy_target(raider), Freighter)
        raider.pos = self.g.player.pos + Vec2(50, 0)
        self.assertIs(self.g.enemy_target(raider), self.g.player)

    def test_freighter_holds_when_you_stray(self):
        mission, terms = self.post('escort')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        self.g.player.pos = Vec2(terms['pos']) + Vec2(ESCORT_LEASH + 100, 0)
        where = list(terms['pos'])
        self.g.update_special_contracts(1.0)
        self.assertEqual(terms['pos'], where)
        self.assertTrue(any('holding position' in n.text for n in self.g.notifications))

    def test_losing_the_freighter_fails_the_contract(self):
        mission, terms = self.post('escort')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        union = self.standing()
        shot = main.Projectile(Vec2(terms['pos']), Vec2(), terms['hull'] + 1, 'enemy', (255, 0, 0), 1.0, 4, 'pulse_laser')
        self.g.projectiles.append(shot)
        self.g.update_special_contracts(0.1)
        self.gone(mission)
        self.assertEqual(self.standing(), union - 5)
        self.assertTrue(any('freighter was destroyed' in n.text for n in self.g.notifications))

    def test_leaving_or_dying_mid_escort_fails_but_waiting_does_not(self):
        mission, terms = self.post('escort')
        self.dock(2); self.dock(0)
        self.assertIn(mission, self.g.missions, 'a waiting freighter keeps')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        self.g.docked = False; self.g.player.pos = self.g.station_pos.copy()
        self.g.jump_to_system(2)
        self.gone(mission)
        self.dock(0)
        second, terms = self.post('escort', seed=5)
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        self.g.update_special_contracts(0.1)
        self.g.begin_destruction()
        self.gone(second)

    def test_rush_delivery_deadline(self):
        mission, terms = self.post('rush')
        self.assertEqual(terms['deadline'], self.g.contract_board['jumps'] + terms['allowance'])
        self.assertIn(f'{terms["allowance"]} jumps left', self.g.contract_status(mission))
        self.g.player.inventory[mission.target] = mission.required + 5; self.g.player.recalculate_stats()
        target = next(i for i, s in enumerate(self.g.systems) if s.system_id == mission.system_id)
        self.dock(target)
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))
        self.assertTrue(mission.claimed, 'on-time delivery hands in and pays at once')

    def test_late_rush_delivery_fails(self):
        mission, terms = self.post('rush')
        helix = self.standing('belt')
        others = [i for i, s in enumerate(self.g.systems) if s.system_id != mission.system_id and i != 0][:2]
        for step in range(terms['allowance'] + 1):
            self.dock(others[step % 2])
        self.gone(mission)
        self.assertEqual(self.standing('belt'), helix - 5)
        self.assertTrue(any('delivery window closed' in n.text for n in self.g.notifications))

    def test_strike_clock_runs_only_in_the_target_system(self):
        mission, terms = self.post('strike')
        self.undock()
        self.g.update_special_contracts(30)
        if mission.system_id != self.g.systems[self.g.current_system].system_id:
            self.assertFalse(terms['started'])
            self.assertEqual(terms['left'], terms['limit'])
            self.dock(next(i for i, s in enumerate(self.g.systems) if s.system_id == mission.system_id))
            self.undock()
        living = [e for e in self.g.enemies if e.kind == mission.target]
        self.assertGreaterEqual(len(living), mission.required, 'the targets are supplied')
        self.g.update_special_contracts(10)
        self.assertTrue(terms['started'])
        self.assertEqual(terms['left'], terms['limit'] - 10)
        self.assertIn('destroyed', self.g.contract_status(mission))
        for enemy in living[:mission.required]:
            enemy.alive = False
        self.g.update(0.016)
        self.assertTrue(mission.completed)
        self.g.update_special_contracts(terms['limit'])
        self.assertIn(mission, self.g.missions, 'a finished strike cannot time out')

    def test_strike_times_out(self):
        mission, terms = self.post('strike')
        target = next(i for i, s in enumerate(self.g.systems) if s.system_id == mission.system_id)
        self.dock(target); self.undock()
        self.g.update_special_contracts(terms['limit'] - 1)
        self.assertIn(mission, self.g.missions)
        self.g.update_special_contracts(2)
        self.gone(mission)
        self.assertTrue(any('Time ran out' in n.text for n in self.g.notifications))

    def test_terms_save_and_old_saves_load(self):
        escort, terms = self.post('escort')
        self.undock(Vec2(terms['pos']) + Vec2(100, 0))
        for _ in range(30):
            self.g.player.pos = Vec2(terms['pos']) + Vec2(80, 0)
            self.g.update_special_contracts(0.1)
        saved = copy.deepcopy(self.g.contract_board['terms'])
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.contract_board['terms'], saved)
        self.assertEqual(self.g.active_freighter()[1]['state'], 'moving')
        data = read_json(self.g.save_path()); data['version'] = 17
        data['contract_board'].pop('terms')
        data['missions'] = [m for m in data['missions'] if m['mission_id'] not in saved]
        data['contract_board']['stations'] = {k: {**v, 'offers': [o for o in v['offers'] if o not in saved]}
                                              for k, v in data['contract_board']['stations'].items()}
        data['tracked_mission'] = None
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.contract_board['terms'], {})
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_corrupt_terms_are_rejected(self):
        escort, _ = self.post('escort')
        rush, _ = self.post('rush')
        strike, _ = self.post('strike')
        e, r, s = escort.mission_id, rush.mission_id, strike.mission_id
        cases = [
            lambda t: t.pop(e),
            lambda t: t[e].update(state='flying'),
            lambda t: t[e].update(hull=-1),
            lambda t: t[e].update(pos=[1, 2, 3]),
            lambda t: t[e].update(waves=9),
            lambda t: t[e].update(state='arrived'),
            lambda t: t[r].update(deadline=None),
            lambda t: t[r].update(allowance=0),
            lambda t: t[s].update(left=t[s]['limit'] + 1),
            lambda t: t[s].update(kind='rush'),
            lambda t: t.update(offer_999999={'kind': 'rush', 'allowance': 2, 'deadline': None}),
        ]
        for corrupt in cases:
            data = copy.deepcopy(self.g.snapshot())
            corrupt(data['contract_board']['terms'])
            with self.assertRaises(ValueError):
                self.g.validate_save(json.loads(json.dumps(data)))


if __name__ == '__main__':
    unittest.main()

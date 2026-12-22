"""Station contract boards: offers from real content, refresh, haulage, saves."""
import copy
import json
import os
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from contract_board import (MAX_OPEN_OFFERS, OFFERS_PER_STATION, REFRESH_JUMPS, empty_board, is_offer,
                            plain_site)
from persistence import read_json


class ContractBoardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.player.credits = 100000
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def dock(self, index=None):
        if index is not None and index != self.g.current_system:
            self.g.docked = False
            self.g.jump_to_system(index)
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy(); self.g.player.vel = main.Vec2()
        self.g.open_menu('missions')

    def offers(self):
        sid = self.g.systems[self.g.current_system].system_id
        return [m for m in self.g.missions if m.mission_id in self.g.contract_board['stations'][sid]['offers']]

    def offer(self, kind):
        return next(m for m in self.offers() if m.mission_type == kind)

    def accept(self, mission):
        self.g.accept_or_claim_mission(self.g.board_missions().index(mission))

    def station_index(self, system_id):
        return next(i for i, s in enumerate(self.g.systems) if s.system_id == system_id)

    def round_trip(self):
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())

    def test_docking_posts_one_offer_of_each_kind_first_on_the_board(self):
        # Offers are drawn from the session id. In about 1 campaign in 30 the special offer repeats another and is
        # dropped, as intended, so this uses a campaign where all are posted.
        self.g.session_id = 'board-test'
        before = random.getstate()
        self.dock()
        self.assertEqual(random.getstate(), before)
        offers = self.offers()
        self.assertEqual([m.mission_type for m in offers][:3], ['kill', 'site', 'delivery'])
        self.assertIn(self.g.contract_board['terms'][offers[3].mission_id]['kind'], ('escort', 'rush', 'strike'))
        self.assertEqual(self.g.board_missions()[:OFFERS_PER_STATION], offers)
        self.assertFalse(any(m.active for m in offers))
        rows = self.g.catalog_items()
        self.assertTrue(rows[0][0].startswith('Contract: '))
        self.assertTrue(any(title.startswith('Standing: ') for title, *_ in rows))
        # Re-opening the board without travelling keeps the same offers.
        self.g.open_menu('missions')
        self.assertEqual(self.offers(), offers)

    def test_offers_describe_what_visited_systems_really_contain(self):
        self.dock()
        here = self.g.systems[self.g.current_system]
        self.g.enemies = [e for e in self.g.enemies if e.kind != 'cult_beamship']
        for _ in range(3):
            self.g.spawn_enemy('cult_beamship', main.Vec2(900, 900), 1)
        # Offers may pick any nearby system; pin this one to inspect it.
        self.g.nearby_systems = lambda station: [here]
        bounty = self.g.make_bounty_offer(random.Random(5), here, 'offer_901')
        live = Counter(e.kind for e in self.g.enemies if e.alive)
        self.assertEqual(bounty.target, max(sorted(live), key=lambda k: live[k]))
        self.assertIn('Station sensors count', bounty.text)
        site = self.g.make_site_offer(random.Random(5), here, 'offer_902')
        self.assertTrue(any(plain_site(p) and p.type == site.target for p in self.g.pois))
        self.assertIn('Survey logs place', site.text)

    def test_offers_refresh_after_jumps_but_accepted_contracts_stay(self):
        self.dock()
        kept = self.offer('kill'); self.accept(kept)
        self.g.tracked_mission = self.offer('site').mission_id
        old = {m.mission_id for m in self.offers()}
        home = self.g.current_system
        here = self.g.systems[home]
        other = min((i for i in range(len(self.g.systems)) if i != home),
                    key=lambda i: (self.g.systems[i].x - here.x) ** 2 + (self.g.systems[i].y - here.y) ** 2)
        for step in range(REFRESH_JUMPS):
            self.g.docked = False
            self.g.jump_to_system(other if step % 2 == 0 else home)
        if self.g.current_system != home:
            self.g.jump_to_system(home)
        self.dock()
        new = {m.mission_id for m in self.offers()}
        self.assertFalse(new & old)
        self.assertIn(kept, self.g.missions)
        self.assertTrue(kept.active)
        self.assertEqual(self.g.board_missions()[0], kept)
        self.assertTrue(all(mid not in {m.mission_id for m in self.g.missions} for mid in old - {kept.mission_id}))
        self.assertIsNone(self.g.tracked_mission)
        self.round_trip()

    def test_delivery_is_handed_in_at_its_destination_from_ship_and_hangar(self):
        self.dock()
        haul = self.offer('delivery'); self.accept(haul)
        self.assertTrue(haul.active)
        self.g.player.inventory[haul.target] = haul.required; self.g.player.recalculate_stats()
        self.accept(haul)  # wrong station
        self.assertFalse(haul.completed)
        self.dock(self.station_index(haul.system_id))
        self.assertEqual(self.g.board_missions()[0], haul)
        self.g.player.inventory[haul.target] = haul.required - 3; self.g.player.recalculate_stats()
        self.g.hangars[haul.system_id][haul.target] = 2
        self.accept(haul)  # one short
        self.assertFalse(haul.completed)
        self.assertEqual(self.g.player.inventory[haul.target], haul.required - 3)
        self.g.hangars[haul.system_id][haul.target] = 5
        credits = self.g.player.credits
        self.accept(haul)
        self.assertTrue(haul.claimed)
        self.assertEqual(self.g.player.credits - credits, haul.reward['credits'])
        self.assertEqual(self.g.player.inventory[haul.target], 0)
        self.assertEqual(self.g.hangars[haul.system_id][haul.target], 2)
        self.assertEqual(self.g.reputation['standings']['belt'], 10)
        self.round_trip()
        # Claimed contracts are pruned at the next refresh of any station.
        self.g.refresh_contract_board(force=True)
        self.assertFalse(any(m.mission_id == haul.mission_id for m in self.g.missions))

    def test_delivery_respects_silent_forge_reserves(self):
        self.dock()
        haul = self.offer('delivery'); self.accept(haul)
        self.dock(self.station_index(haul.system_id))
        self.g.player.inventory[haul.target] = haul.required; self.g.player.recalculate_stats()
        self.g.mission_reservations = lambda: {'ship': {haul.target: 1}, **{sid: {} for sid in self.g.hangars}}
        self.accept(haul)
        self.assertFalse(haul.completed)
        self.assertEqual(self.g.player.inventory[haul.target], haul.required)

    def test_open_contract_limit(self):
        accepted = 0
        for index in [i for i, s in enumerate(self.g.systems) if s.has_station]:
            self.dock(index)
            for mission in list(self.offers()):
                if accepted < MAX_OPEN_OFFERS:
                    self.accept(mission); accepted += 1
                    self.assertTrue(mission.active)
                else:
                    self.accept(mission)
                    self.assertFalse(mission.active)
                    return
        self.fail('Not enough offers to reach the limit.')

    def test_abandoned_contract_is_withdrawn_and_save_stays_valid(self):
        self.dock()
        bounty = self.offer('kill'); self.accept(bounty)
        self.g.tracked_mission = bounty.mission_id
        self.assertTrue(self.g.abandon_faction_mission(bounty.mission_id))
        self.assertNotIn(bounty, self.g.missions)
        self.assertIsNone(self.g.tracked_mission)
        self.assertEqual(self.g.reputation['standings']['union'], -5)
        self.round_trip()

    def test_uncharted_bounty_is_supplied_and_completes(self):
        self.dock()
        bounty = self.offer('kill'); self.accept(bounty)
        target = self.station_index(bounty.system_id)
        self.g.docked = False
        if target != self.g.current_system:
            self.g.systems[target].discovered = True
            self.g.jump_to_system(target)
        hostiles = [e for e in self.g.enemies if e.alive and e.kind == bounty.target]
        self.assertGreaterEqual(len(hostiles), bounty.required)
        for enemy in hostiles[:bounty.required]:
            self.g.progress_missions('kill', enemy.kind, 1, bounty.system_id)
        self.assertTrue(bounty.completed)
        self.round_trip()

    def test_board_saves_and_old_saves_migrate(self):
        self.dock()
        self.accept(self.offer('site'))
        board = copy.deepcopy(self.g.contract_board)
        ids = [m.mission_id for m in self.g.missions]
        self.round_trip()
        self.assertEqual(self.g.contract_board, board)
        self.assertEqual([m.mission_id for m in self.g.missions], ids)
        data = self.g.snapshot(); data['version'] = 14; data.pop('contract_board')
        data['missions'] = [m for m in data['missions'] if not m['mission_id'].startswith('offer_')]
        data['tracked_mission'] = None
        self.g.save_path().write_text(json.dumps(data))
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.contract_board, empty_board())
        self.assertTrue(self.g.save_game())
        self.assertEqual(read_json(self.g.save_path())['version'], main.SAVE_VERSION)

    def test_corrupt_boards_are_rejected(self):
        self.dock()
        haul = self.offer('delivery'); self.accept(haul)
        base = json.loads(json.dumps(self.g.snapshot()))
        sid = self.g.systems[self.g.current_system].system_id
        no_station = next(s.system_id for s in self.g.systems if not s.has_station)

        def mission(data, mid):
            return next(m for m in data['missions'] if m['mission_id'] == mid)

        def unknown_station(d): d['contract_board']['stations'][no_station] = {'refreshed': 0, 'offers': []}
        def accepted_listed(d): d['contract_board']['stations'][sid]['offers'].append(haul.mission_id)
        def unlisted(d): d['contract_board']['stations'][sid]['offers'].pop()
        def out_of_sequence(d): d['contract_board']['serial'] = 0
        def future_refresh(d): d['contract_board']['stations'][sid]['refreshed'] = 99
        def bad_delivery(d): mission(d, haul.mission_id)['system_id'] = no_station
        def bad_good(d): mission(d, haul.mission_id)['target'] = 'alien_fragments'
        def bad_type(d): mission(d, haul.mission_id)['mission_type'] = 'escort'
        def bad_kill(d): d['missions'][-1]['mission_type'] = 'kill'; d['missions'][-1]['target'] = 'space_whale'
        def bad_reward(d): mission(d, haul.mission_id)['reward'] = {'gold': 5}
        def missing(d): d.pop('contract_board')
        for corrupt in (unknown_station, accepted_listed, unlisted, out_of_sequence, future_refresh, bad_delivery,
                        bad_good, bad_type, bad_kill, bad_reward, missing):
            with self.subTest(corrupt.__name__):
                data = copy.deepcopy(base); corrupt(data)
                with self.assertRaises(ValueError):
                    self.g.validate_save(data)
        self.g.validate_save(base)

    def test_clicking_a_contract_row_accepts_and_tracks_it(self):
        self.dock()
        first = self.g.board_missions()[0]
        self.assertTrue(is_offer(first))
        self.g.catalog_items()[0][2]()
        self.assertTrue(first.active)
        self.assertEqual(self.g.tracked_mission, first.mission_id)
        self.g.state = 'flight'; self.g.docked = False
        self.g.draw()


if __name__ == '__main__':
    unittest.main()

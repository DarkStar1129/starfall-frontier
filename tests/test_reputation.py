"""Faction progression, prices, protected deliveries, reward ledgers and migration."""
import contextlib
import copy
import io
import json
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from discovery_content import RECORDS
from fitting import fitting_errors
from persistence import object_data, read_json
from reputation import FACTIONS, REWARD_MODULES, tier, mission_faction, discovery_faction
from version import SAVE_VERSION


class ReputationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.path, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.loot = []; self.g.projectiles = []; self.g.mines = []
        self.dock()
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)

    def dock(self, faction='union'):
        index = next(i for i,s in enumerate(self.g.systems) if self.g.station_faction(s.system_id) == faction)
        if index != self.g.current_system:
            self.g.store_current_system_state(); self.g.current_system = index
            self.g.generate_system_contents(self.g.systems[index])
        self.g.docked = True; self.g.player.pos = self.g.station_pos.copy()
        self.g.player.vel = main.Vec2(); self.g.open_menu('station')

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0))
        self.g.handle_events()

    def click(self, label):
        self.g.draw(); button = next(b for b in self.g.ui_buttons if b['label'] == label)
        self.assertTrue(button['enabled'])
        rect = self.g.viewport(); x,y = button['rect'].center
        pos = (round(rect.x+x/1280*rect.w), round(rect.y+y/720*rect.h))
        main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.g.handle_events()

    def claim_mission(self, mission):
        index = [m for m in self.g.missions if not m.claimed].index(mission)
        self.g.accept_or_claim_mission(index)
        self.g.progress_missions(mission.mission_type, mission.target, mission.required, mission.system_id)
        self.g.accept_or_claim_mission(index)

    def recover(self, kind):
        self.g.docked = False; self.g.state = 'flight'
        poi = next(p for p in self.g.pois if p.discovery_id and RECORDS[p.discovery_key]['kind'] == kind)
        poi.discovered = poi.surveyed = True
        self.g.player.pos = poi.pos.copy(); self.g.open_discovery(poi)
        self.assertTrue(self.g.recover_discovery())
        return poi

    def test_stations_have_stable_civilian_owners_distinct_from_hostiles(self):
        before = {s.system_id:self.g.station_faction(s.system_id) for s in self.g.systems}
        self.assertEqual(set(v for v in before.values() if v), set(FACTIONS))
        self.assertEqual(list(before.values()).count('union'), 2)
        self.g.save_game(); self.g.load_game()
        self.assertEqual(before, {s.system_id:self.g.station_faction(s.system_id) for s in self.g.systems})
        self.assertEqual(self.g.systems[0].faction, 'Raiders')
        self.assertEqual(set(self.g.reputation['standings'].values()), {0})

    def test_mission_sponsor_award_requires_station_claim_and_is_not_repeatable(self):
        for faction in FACTIONS:
            mission = next(m for m in self.g.missions if mission_faction(m) == faction)
            index = [m for m in self.g.missions if not m.claimed].index(mission)
            self.g.accept_or_claim_mission(index)
            self.assertEqual(self.g.reputation['standings'][faction], 0)
            self.g.progress_missions(mission.mission_type, mission.target, mission.required, mission.system_id)
            self.assertEqual(self.g.reputation['standings'][faction], 0)
            self.g.docked = False; self.g.accept_or_claim_mission(index)
            self.assertFalse(mission.claimed)
            self.g.docked = True; self.g.accept_or_claim_mission(index)
            self.assertTrue(mission.claimed)
            self.assertEqual(self.g.reputation['standings'][faction], 10)
        before = copy.deepcopy(self.g.reputation)
        self.g.save_game(); self.assertTrue(self.g.load_game())
        # Claiming at the old index now accepts a different mission, with no reputation.
        self.g.accept_or_claim_mission(0)
        self.assertEqual(self.g.reputation, before)

    def test_discovery_awards_once_per_site_and_correct_faction(self):
        for kind in ('log', 'station', 'signal', 'deposit'):
            poi = self.recover(kind)
            value = copy.deepcopy(self.g.reputation)
            self.assertFalse(self.g.recover_discovery())
            self.assertEqual(value, self.g.reputation)
            self.assertIn(discovery_faction(poi.discovery_key), FACTIONS)
        self.assertEqual(self.g.reputation['standings'], {'union':0,'helix':12,'belt':4})
        self.g.save_game(); self.g.load_game()
        poi = next(p for p in self.g.pois if p.discovery_id and RECORDS[p.discovery_key]['kind'] == 'log')
        self.g.discovery_selection = poi.discovery_id; self.g.player.pos = poi.pos.copy()
        self.assertFalse(self.g.recover_discovery())
        self.assertEqual(self.g.reputation['standings']['helix'], 12)

    def test_supply_delivery_uses_ship_then_only_local_hangar(self):
        self.dock('belt')
        self.g.player.inventory['ore'] = 12
        self.g.local_hangar()['ore'] = 38
        remote = next(sid for sid in self.g.hangars if sid != self.g.systems[self.g.current_system].system_id)
        self.g.hangars[remote]['ore'] = 55
        self.assertTrue(self.g.deliver_faction_supplies('belt'))
        self.assertEqual(self.g.player.inventory['ore'], 0)
        self.assertEqual(self.g.local_hangar()['ore'], 10)
        self.assertEqual(self.g.hangars[remote]['ore'], 55)
        self.assertEqual(self.g.reputation['standings']['belt'], 5)
        before = (copy.deepcopy(self.g.hangars), object_data(self.g.player), copy.deepcopy(self.g.reputation))
        self.assertFalse(self.g.deliver_faction_supplies('belt'))
        self.assertEqual(before, (self.g.hangars, object_data(self.g.player), self.g.reputation))
        self.assertFalse(self.g.deliver_faction_supplies('union'))
        self.g.docked = False; self.assertFalse(self.g.deliver_faction_supplies('belt'))

    def test_supply_delivery_protects_silent_forge_reserves(self):
        self.recover('log'); self.dock()
        self.assertTrue(self.g.advance_expedition()); self.assertEqual(self.g.expedition['stage'], 2)
        self.g.player.inventory['ore'] = 59
        self.dock('belt')
        self.assertEqual(self.g.reserved_material('ore'), 20)
        self.assertFalse(self.g.deliver_faction_supplies('belt'))
        self.g.player.inventory['ore'] = 60
        self.assertTrue(self.g.deliver_faction_supplies('belt'))
        self.assertEqual(self.g.player.inventory['ore'], 20)
        self.assertEqual(self.g.reserved_material('ore'), 20)

    def test_supply_confirmation_cancel_and_cap_never_spend_at_max(self):
        self.dock('helix'); self.g.player.inventory['research_data'] = 18
        self.g.reputation['standings']['helix'] = 98
        self.g.open_reputation(); self.click('Deliver supplies (+5)')
        self.assertEqual(self.g.state, 'confirm')
        self.assertIn('+2 Helix Research', self.g.pending_confirmation['body'])
        self.key(main.pygame.K_ESCAPE)
        self.assertEqual(self.g.player.inventory['research_data'],18)
        self.g.request_faction_delivery(); self.g.confirm_action()
        self.assertEqual(self.g.reputation['standings']['helix'],100)
        self.assertEqual(self.g.player.inventory['research_data'],12)
        self.assertFalse(self.g.deliver_faction_supplies('helix'))
        self.assertEqual(self.g.player.inventory['research_data'],12)
        self.g.draw(); self.assertFalse(next(b for b in self.g.ui_buttons if b['label']=='Deliver supplies (+5)')['enabled'])

    def test_all_tier_boundaries_and_transaction_prices(self):
        for score, rank, pct in ((-100,'Disfavored',-10),(-20,'Disfavored',-10),(-19,'Wary',-5),(-1,'Wary',-5),
                                 (0,'Neutral',0),(19,'Neutral',0),(20,'Trusted',5),(49,'Trusted',5),
                                 (50,'Respected',10),(79,'Respected',10),(80,'Allied',15),(100,'Allied',15)):
            self.g.reputation['standings']['union'] = score
            self.assertEqual(tier(score)[1:], (rank,pct))
            self.assertEqual(self.g.station_price(100),100-pct)
        self.g.player.credits = 10000; self.g.player.hull -= 100
        before = self.g.player.credits
        self.g.repair_at_station()
        self.assertEqual(before-self.g.player.credits,56) # ceil(65*.85)
        candidate, errors, invoice = self.g.preview_fleet('shipyard',1)
        self.assertFalse(errors); self.assertEqual(invoice[0][1],765)
        before = self.g.player.credits
        self.assertTrue(self.g.apply_fleet('shipyard',1))
        self.assertEqual(before-self.g.player.credits,765)
        self.assertEqual(self.g.preview_fleet('shipyard',1)[2][0][1],0)
        self.assertEqual(self.g.fitting_price('capacitor_support','utility'),323)
        before = self.g.player.credits
        self.assertTrue(self.g.apply_fitting('capacitor_support','utility',1))
        self.assertEqual(before-self.g.player.credits,323)
        self.assertEqual(self.g.fitting_price('capacitor_support','utility'),0)
        self.dock('helix'); self.assertEqual(self.g.station_price(100),100)
        self.g.docked = False; self.assertEqual(self.g.station_price(100),100)

    def test_reward_threshold_local_station_once_and_permanent_after_loss(self):
        module = FACTIONS['union']['module']
        self.assertFalse(self.g.apply_fitting(module,'utility',1))
        self.g.reputation_selection = 'union'; self.g.reputation['standings']['union'] = 49
        self.assertFalse(self.g.claim_faction_reward())
        self.g.change_reputation('union',1,'Contract')
        self.dock('helix'); self.g.reputation_selection = 'union'
        self.assertFalse(self.g.claim_faction_reward())
        self.dock(); self.assertTrue(self.g.claim_faction_reward())
        self.assertFalse(self.g.claim_faction_reward())
        self.assertTrue(self.g.apply_fitting(module,'utility',1))
        self.assertGreater(self.g.player.stats['shield_max'], main.SHIP_HULLS['rustwing']['shield'])
        self.g.change_reputation('union',-100,'Standing loss')
        self.assertIn(module,self.g.player.owned_modules)
        self.g.save_game(); self.assertTrue(self.g.load_game())
        self.assertIn(module,self.g.player.owned_modules)
        self.assertEqual(self.g.reputation['claimed'],['union'])
        self.assertFalse(fitting_errors(self.g.player,main.MODULES,main.WEAPONS))

    def test_all_three_rank_modules_fit_and_affect_real_ship_stats(self):
        for faction in FACTIONS:
            self.dock(faction); self.g.reputation_selection = faction
            self.g.reputation['standings'][faction] = 50
            self.assertTrue(self.g.claim_faction_reward())
            module = FACTIONS[faction]['module']
            self.assertTrue(self.g.apply_fitting(module,'utility',1))
            self.assertFalse(fitting_errors(self.g.player,main.MODULES,main.WEAPONS))
            if faction == 'helix':
                self.assertEqual(self.g.player.stats['scan_range'], 640*1.55)
                self.assertEqual(self.g.player.stats['scan_cooldown_mult'], .8)
            if faction == 'belt':
                self.assertEqual(self.g.player.stats['mining_rate_mult'],1.2)
                self.assertEqual(self.g.player.stats['salvage_rate_mult'],1.2)
                self.assertEqual(self.g.player.stats['cargo_max'], main.SHIP_HULLS['rustwing']['cargo']+60)
        self.g.validate_save(self.g.snapshot())

    def test_abandon_is_confirmed_resets_progress_and_allows_reaccept(self):
        mission = self.g.missions[0]; self.g.accept_or_claim_mission(0)
        self.g.progress_missions(mission.mission_type,mission.target,1,mission.system_id)
        self.g.tracked_mission = mission.mission_id; self.g.open_menu('missions')
        self.click('Abandon tracked (-5 rep)'); self.key(main.pygame.K_ESCAPE)
        self.assertTrue(mission.active); self.assertEqual(mission.progress,1)
        self.click('Abandon tracked (-5 rep)'); self.g.confirm_action()
        self.assertFalse(mission.active); self.assertEqual(mission.progress,0)
        self.assertEqual(self.g.reputation['standings']['union'],-5)
        self.assertEqual(self.g.station_price(100),105)
        self.assertFalse(self.g.abandon_faction_mission(mission.mission_id))
        self.claim_mission(mission)
        self.assertEqual(self.g.reputation['standings']['union'],5)
        self.assertFalse(self.g.abandon_faction_mission(mission.mission_id))

    def test_new_game_resets_reputation_and_history_is_bounded(self):
        for _ in range(30): self.g.change_reputation('union',-5,'Abandoned mission')
        self.assertEqual(self.g.reputation['standings']['union'],-100)
        self.assertEqual(len(self.g.reputation['history']),12)
        self.g.new_game()
        self.assertEqual(set(self.g.reputation['standings'].values()),{0})
        self.assertFalse(self.g.reputation['history']); self.assertFalse(self.g.reputation['claimed'])
        self.assertEqual(self.g.state,'flight')

    def test_legacy_upgrade_credits_claims_and_discoveries_without_reissuing_rewards(self):
        self.claim_mission(self.g.missions[0]); self.recover('log'); self.recover('deposit')
        data = self.g.snapshot(); data['version']=11; data['game_version']='3.10.1'; data.pop('reputation')
        credits = self.g.player.credits; inventory = dict(self.g.player.inventory)
        path = self.path/'old.json'; path.write_text(json.dumps(data))
        self.assertTrue(self.g.load_game(path))
        self.assertEqual(self.g.reputation['standings'],{'union':10,'helix':4,'belt':4})
        self.assertEqual(self.g.player.credits,credits); self.assertEqual(self.g.player.inventory,inventory)
        self.assertFalse(self.g.reputation['claimed'])
        self.g.save_game(); self.assertEqual(read_json(self.g.save_path())['version'],SAVE_VERSION)
        self.assertTrue(self.g.load_game()); self.assertEqual(self.g.reputation['standings'],{'union':10,'helix':4,'belt':4})

    def test_malformed_reputation_fails_transactionally_and_backup_recovers(self):
        self.g.save_game(); base = read_json(self.g.save_path())
        cases=[]
        bad=copy.deepcopy(base);bad.pop('reputation');cases.append(bad)
        for value in (True,101,-101,'20',2.5):
            bad=copy.deepcopy(base);bad['reputation']['standings']['union']=value;cases.append(bad)
        bad=copy.deepcopy(base);bad['reputation']['standings']['pirates']=5;cases.append(bad)
        bad=copy.deepcopy(base);bad['reputation']['claimed']=['union'];cases.append(bad)
        bad=copy.deepcopy(base);bad['reputation']['claimed']=['union','union'];cases.append(bad)
        bad=copy.deepcopy(base);bad['player']['owned_modules'].append('union_guard');cases.append(bad)
        bad=copy.deepcopy(base);bad['reputation']['history']=[dict(faction='union',delta='5',reason='bad')];cases.append(bad)
        before=object_data(self.g.player);rep=copy.deepcopy(self.g.reputation);rng=random.getstate()
        for bad in cases:
            path=self.path/'bad.json';path.write_text(json.dumps(bad))
            with contextlib.redirect_stderr(io.StringIO()):self.assertFalse(self.g.load_game(path))
            self.assertEqual(object_data(self.g.player),before);self.assertEqual(self.g.reputation,rep)
            self.assertEqual(random.getstate(),rng)
        self.g.save_game();self.g.save_path().write_text(json.dumps(cases[0]))
        self.assertTrue(self.g.load_game());self.assertEqual(self.g.reputation,rep)

    def test_screen_mouse_keyboard_pause_and_return_at_large_text(self):
        self.g.settings['text_scale']=1.3;self.g.refresh_fonts()
        self.key(main.pygame.K_8);self.assertEqual(self.g.state,'reputation')
        self.click('Helix Research');self.assertEqual(self.g.reputation_selection,'helix')
        self.click('Back [Esc]');self.assertEqual(self.g.state,'station')
        self.g.back();self.key(main.pygame.K_ESCAPE);self.click('Faction reputation')
        before=(object_data(self.g.player),self.g.play_seconds)
        self.g.update(1);self.assertEqual(before,(object_data(self.g.player),self.g.play_seconds))
        for faction in FACTIONS.values():
            self.click(faction['name']);self.g.draw()
            for button in self.g.ui_buttons:
                self.assertTrue(main.pygame.Rect(0,0,1280,720).contains(button['rect']))
        self.key(main.pygame.K_ESCAPE);self.assertEqual(self.g.state,'pause')
        self.key(main.pygame.K_ESCAPE);self.assertEqual(self.g.state,'flight')


if __name__ == '__main__': unittest.main()

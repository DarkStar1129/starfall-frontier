"""Scan intel: a scanner pulse reveals the fixed encounter plan of nearby sites."""
import copy
import json
import os
import tempfile
import unittest
from collections import Counter

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from scan_intel import is_encounter_site, plan_encounter

Vec2 = main.Vec2


class ScanIntelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False)
        self.g.settings['autosave'] = False
        self.g.enemies = []; self.g.projectiles = []; self.g.mines = []
        self.addCleanup(main.pygame.quit)
        self.g.player.pos = Vec2(800, 800)

    def site(self, kind, offset=(200, 0), threat=3, name=None):
        poi = main.POI(kind, self.g.player.pos + Vec2(offset), threat, 'Raiders', name=name or f'{kind} test')
        poi.discovered = True
        self.g.pois.append(poi)
        return poi

    def pulse(self):
        self.g.player.scan_cooldown = 0
        self.g.scan()

    def test_scan_reveals_intel_in_range_only(self):
        near = self.site('Pirate Ambush Zone')
        far = self.site('Drone Mining Complex', offset=(self.g.player.stats['scan_range'] + 300, 0))
        self.assertIn('Scan for intel', self.g.encounter_status(near))
        self.pulse()
        self.assertTrue(near.intel)
        self.assertFalse(far.intel)
        status = self.g.encounter_status(near)
        self.assertIn('Threat 3 | Intel: 7 hostiles (5 Raider Scout, 1 Raider Gunship, 1 Raider Missile Boat) | weapon parts', status)
        self.assertTrue(any('Intel:' in n.text for n in self.g.notifications))
        self.assertEqual(self.g.encounter_status(near, brief=True), 'Threat 3 | Intel: 7 hostiles')
        detail = next(c.detail for c in self.g.contacts() if c.obj is near)
        self.assertEqual(detail, status)

    def test_intel_is_never_wrong_about_the_encounter(self):
        outcomes = Counter()
        for i in range(60):
            self.g.enemies = []; self.g.loot = []
            kind = ('Distress Signal', 'Smuggler Cache', 'Abandoned Wreck', 'Asteroid Field')[i % 4]
            poi = self.site(kind, offset=(150 + i, 40), threat=1 + i % 5, name=f'Site {i}')
            plan = self.g.encounter_plan(poi)
            self.assertEqual(plan, self.g.encounter_plan(poi), 'plans are fixed per site')
            credits = self.g.player.credits
            self.g.activate_poi(poi)
            self.assertTrue(poi.resolved)
            self.assertEqual(Counter(e.kind for e in self.g.enemies), Counter(plan['hostiles']))
            if plan['event']:
                outcomes[plan['event']] += 1
            self.assertEqual(self.g.player.credits > credits, plan['event'] == 'rescue')
        self.assertTrue({'lure', 'rescue', 'trap', 'unguarded'} <= set(outcomes))

    def test_boss_plan_leads_with_the_boss(self):
        poi = self.site('Pirate Ambush Zone', threat=4)
        poi.boss_kind = 'grim_voss'
        plan = self.g.encounter_plan(poi)
        self.assertEqual(plan['hostiles'][0], 'grim_voss')
        self.assertEqual(len(plan['hostiles']), 5)

    def test_only_encounter_sites_take_intel(self):
        self.pulse()
        for poi in self.g.pois:
            if poi.intel:
                self.assertTrue(is_encounter_site(poi))
                self.assertTrue(poi.discovered)
        self.assertTrue(any(not is_encounter_site(p) for p in self.g.pois))

    def test_cleared_sites_show_cleared(self):
        poi = self.site('Abandoned Wreck')
        self.pulse(); self.g.activate_poi(poi)
        self.assertTrue(self.g.encounter_status(poi).startswith('Cleared'))

    def test_contract_target_is_flagged(self):
        poi = self.site('Ancient Ruin')
        mission = next(m for m in self.g.missions if m.mission_type == 'site')
        mission.target = 'Ancient Ruin'; mission.active = True
        mission.system_id = self.g.systems[self.g.current_system].system_id
        self.assertIn('contract target', self.g.encounter_status(poi))

    def test_intel_survives_save_and_load_and_old_saves_load_without_it(self):
        poi = self.site('Smuggler Cache', name='Saved Cache')
        self.pulse()
        expected = self.g.encounter_plan(poi)
        self.assertTrue(self.g.save_game())
        self.assertTrue(self.g.load_game())
        loaded = next(p for p in self.g.pois if p.name == 'Saved Cache')
        self.assertTrue(loaded.intel)
        self.assertEqual(self.g.encounter_plan(loaded), expected)
        data = json.loads(json.dumps(self.g.snapshot()))
        sid = self.g.systems[self.g.current_system].system_id
        old = copy.deepcopy(data)
        for record in old['system_states'][sid]['pois']:
            record.pop('intel')
        self.g.validate_save(old)

    def test_bad_intel_records_are_rejected(self):
        poi = self.site('Smuggler Cache', name='Bad Cache')
        self.pulse()
        data = json.loads(json.dumps(self.g.snapshot()))
        sid = self.g.systems[self.g.current_system].system_id
        records = data['system_states'][sid]['pois']
        index = next(i for i, r in enumerate(records) if r['name'] == 'Bad Cache')
        for change in ({'intel': 'yes'}, {'intel': True, 'discovered': False}):
            bad = copy.deepcopy(data)
            bad['system_states'][sid]['pois'][index].update(change)
            with self.assertRaises(ValueError):
                self.g.validate_save(bad)
        resource = next(i for i, r in enumerate(records) if r['resource_id'])
        bad = copy.deepcopy(data)
        bad['system_states'][sid]['pois'][resource]['intel'] = True
        with self.assertRaises(ValueError):
            self.g.validate_save(bad)

    def test_plan_does_not_touch_the_shared_random_stream(self):
        poi = self.site('Distress Signal')
        system = self.g.systems[self.g.current_system]
        main.random.seed(5); before = main.random.random()
        main.random.seed(5); plan_encounter(poi, system, self.g.enemy_for_system)
        self.assertEqual(main.random.random(), before)


if __name__ == '__main__':
    unittest.main()

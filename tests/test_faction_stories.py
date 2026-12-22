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
from faction_stories import (BACK_CREDITS, BETRAY_CREDITS, DECISION, FINISHED, GUARD_ARMOUR, GUARD_GROUPS, GUARD_HULL,  # noqa: E402
                             GUARD_SECONDS, MODULES, STORIES, empty_stories, new_record, step, validate_stories)
from objects import Projectile  # noqa: E402

Vec2 = main.Vec2
DT = 1 / 30


class FactionStoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(main.pygame.quit)
        self.g = g = main.Game((960, 540), data_dir=Path(temp.name), start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False
        for s in g.systems:
            s.discovered = True
        g.player.credits = 50000

    def record(self, faction):
        return self.g.faction_stories['stories'][faction]

    def go(self, system_id):
        g = self.g
        index = next(i for i, s in enumerate(g.systems) if s.system_id == system_id)
        if index != g.current_system:
            g.docked = False
            g.jump_to_system(index)
        self.assertEqual(g.current_system, index)

    def dock(self, faction):
        g = self.g
        self.go(next(s for s, e in g.territory.items() if e['owner'] == faction))
        g.player.pos = Vec2(g.station_pos)
        g.docked, g.state = True, 'station'

    def standing(self, faction, value):
        self.g.reputation['standings'][faction] = value

    def accept(self, faction, standing=60):
        self.standing(faction, standing)
        self.dock(faction)
        self.assertTrue(self.g.advance_story(faction))

    def arrive(self, faction):
        """Fly to the current step's site and scan it."""
        g = self.g
        self.go(step(faction, self.record(faction)['stage'])['system'])
        site = g.story_site(faction)
        g.player.pos = site.pos + Vec2(60, 0)
        g.enemies = []
        g.player.scan_cooldown = 0
        g.scan()
        return site

    def finish_step(self, faction):
        g, record = self.g, self.record(faction)
        stage, data = record['stage'], step(faction, record['stage'])
        if data['kind'] == 'deliver':
            self.dock(faction)
            g.player.inventory.update(data['cost'])
            self.assertTrue(g.advance_story(faction))
        else:
            site = self.arrive(faction)
            if data['kind'] != 'scan':
                self.assertTrue(g.advance_story(faction), g.story_problem(faction))
            if data['kind'] == 'guard':
                record['hold'] = GUARD_SECONDS - .01
                g.update_stories(DT)
            elif data['kind'] == 'fight':
                next(e for e in g.enemies if e.name == STORIES[faction]['leader']).alive = False
                g.resolve_destroyed_hostiles()
            self.assertTrue(site.resolved)
        self.assertEqual(record['stage'], stage + 1)

    def reach(self, faction, kind):
        """Accept and play up to the first step of this kind."""
        self.accept(faction)
        while step(faction, self.record(faction)['stage'])['kind'] != kind:
            self.finish_step(faction)
        return self.record(faction)

    def reload(self):
        self.assertTrue(self.g.save_game())
        before = copy.deepcopy(self.g.faction_stories)
        self.g.faction_stories = empty_stories()
        self.assertTrue(self.g.load_game())
        self.assertEqual(self.g.faction_stories, before)

    def test_each_story_plays_through_and_saves_at_every_step(self):
        g = self.g
        for faction, story in STORIES.items():
            self.accept(faction)
            for _ in range(4):
                self.reload()
                self.finish_step(faction)
            self.assertEqual(self.record(faction)['stage'], DECISION)
            self.dock(faction)
            self.reload()
            self.standing(faction, 60)
            credits, holds = g.player.credits, {s: e['hold'] for s, e in g.territory.items() if e['owner'] == faction}
            self.assertTrue(g.finish_story(faction, 'back'))
            self.assertEqual((g.player.credits - credits, g.reputation['standings'][faction]), (BACK_CREDITS, 75))
            self.assertIn(story['module'], g.player.owned_modules)
            self.assertTrue(all(g.territory[s]['hold'] == min(10, h + 2) for s, h in holds.items()))
            self.assertFalse(g.finish_story(faction, 'betray'))
            self.reload()
        self.assertIn('three_banners', g.achievements)
        self.assertEqual({r['stage'] for r in g.faction_stories['stories'].values()}, {FINISHED})

    def test_selling_out_pays_more_and_costs_standing(self):
        g = self.g
        self.reach('union', 'fight')
        self.finish_step('union')
        self.dock('union')
        self.standing('union', 60)
        self.standing('belt', 0)
        credits = g.player.credits
        self.assertTrue(g.finish_story('union', 'betray'))
        self.assertEqual((g.player.credits - credits, g.reputation['standings']['union'], g.reputation['standings']['belt']), (BETRAY_CREDITS, 40, 15))
        self.assertFalse(g.player.owned_modules & set(MODULES))
        self.reload()

    def test_standing_and_place_gate_the_story(self):
        g = self.g
        self.standing('union', 19)
        self.dock('union')
        self.assertIn('Trusted', g.story_problem('union'))
        self.assertFalse(g.advance_story('union'))
        self.standing('union', 20)
        self.dock('helix')
        self.assertIn('Dock at a station run by the Union', g.story_problem('union'))
        self.accept('union', 20)
        self.finish_step('union')
        self.finish_step('union')
        self.standing('union', 49)
        self.assertIn('Respected', g.story_problem('union'))
        self.arrive('union')
        self.assertFalse(g.advance_story('union'))
        self.standing('union', 50)
        self.assertTrue(g.advance_story('union'))

    def test_a_faction_without_stations_can_be_met_anywhere(self):
        for entry in self.g.territory.values():
            entry['owner'] = 'belt'
        self.standing('union', 30)
        self.dock('belt')
        self.assertEqual(self.g.story_problem('union'), '')

    def test_delivery_needs_unreserved_materials(self):
        g = self.g
        self.accept('belt')
        self.assertIn('30 ore', g.story_problem('belt'))
        self.assertFalse(g.advance_story('belt'))
        g.player.inventory.update(ore=31, weapon_parts=6)
        self.assertTrue(g.advance_story('belt'))
        self.assertEqual((g.player.inventory['ore'], g.player.inventory['weapon_parts']), (1, 0))

    def test_guard_brings_three_groups_and_ends_on_time(self):
        g, record = self.g, self.reach('helix', 'guard')
        site = self.arrive('helix')
        g.advance_story('helix')
        self.assertEqual((record['groups'], len(g.enemies)), (1, len(GUARD_GROUPS['helix'][0])))
        attacker = g.enemies[0]
        g.player.pos = Vec2(200, 200)
        self.assertEqual(g.enemy_target(attacker).pos, site.pos)
        g.player.pos = attacker.pos + Vec2(30, 0)
        self.assertIs(g.enemy_target(attacker), g.player)
        g.projectiles = [Projectile(Vec2(site.pos), Vec2(1, 0), 50, 'enemy', (9, 9, 9), 5, 4, 'pulse_laser')]
        g.update_stories(DT)
        self.assertAlmostEqual(record['hull'], GUARD_HULL - 50 * GUARD_ARMOUR)
        self.reload()
        record = self.record('helix')
        for _ in range(round(GUARD_SECONDS / DT) + 2):
            if record['stage'] == 2:
                g.update_stories(DT)
                self.assertLessEqual(record['groups'], 3)
        self.assertEqual(record['stage'], 3)
        g.draw()

    def test_losing_or_leaving_a_guarded_site_starts_it_again(self):
        g, record = self.g, self.reach('union', 'guard')
        for lose in (True, False):
            self.arrive('union')
            self.assertTrue(g.advance_story('union'))
            if lose:
                record['hull'] = 0
                g.update_stories(DT)
            else:
                self.go('sys_0')
                self.assertFalse(any(e['name'].startswith('Reaver ') for e in g.system_states['sys_4']['enemies']))
            self.assertEqual(record, {**new_record(), 'stage': 3})
            self.assertFalse(any(e.name.startswith('Reaver ') for e in g.enemies))
            self.reload()
            record = self.record('union')

    def test_the_leader_survives_saving_and_leaving(self):
        g = self.g
        self.reach('belt', 'fight')
        self.arrive('belt')
        g.advance_story('belt')
        leader = next(e for e in g.enemies if e.name == 'Old Number Four')
        self.assertGreater(leader.hull_max, 400)
        g.draw()
        self.reload()
        self.go('sys_0')
        self.go('sys_8')
        self.assertTrue(any(e.name == 'Old Number Four' for e in g.enemies))
        g.enemies = []
        g.update_stories(DT)
        self.assertEqual(self.record('belt')['groups'], 0)

    def test_sites_are_hidden_until_their_step_and_open_the_story(self):
        g = self.g
        self.go('sys_3')
        self.assertFalse(any(':story:' in p.story_id for p in g.pois))
        self.accept('union')
        self.go('sys_3')
        site = g.story_site('union')
        self.assertFalse(site.discovered)
        self.assertTrue(all(p is site or p.pos.distance_to(site.pos) > 250 for p in g.pois))
        g.player.pos = Vec2(site.pos)
        g.activate_poi(site)
        self.assertEqual((g.state, g.story_faction), ('faction_story', 'union'))
        g.back()
        self.assertEqual(g.state, 'flight')

    def test_tracking_follows_the_story_until_something_else_is_tracked(self):
        g = self.g
        self.accept('union')
        self.assertEqual(g.faction_stories['followed'], 'union')
        g.track_story('union')
        self.assertFalse(g.docked)
        self.go('sys_3')
        g.track_story('union')
        self.assertEqual(g.waypoint['label'], 'Convoy Twelve')
        g.draw()
        g.track_expedition()
        self.assertEqual(g.faction_stories['followed'], '')

    def test_older_saves_and_new_games_start_without_stories(self):
        g = self.g
        self.assertTrue(g.save_game())
        data = json.loads(g.save_path().read_text())
        del data['faction_stories']
        data['version'] = 33
        g.save_path().write_text(json.dumps(data))
        self.assertTrue(g.load_game())
        self.assertEqual(g.faction_stories, empty_stories())
        self.accept('belt')
        g.new_game()
        self.assertEqual(g.faction_stories, empty_stories())

    def test_invalid_records_are_rejected(self):
        g = self.g
        good = empty_stories()
        self.assertEqual(validate_stories(good, {}, g.player), good)
        for change in ({'stage': 7}, {'stage': 6}, {'stage': 6, 'choice': 'back'}, {'choice': 'back'}, {'groups': 1}, {'stage': 3, 'groups': 4},
                       {'stage': 3, 'hold': 5.0}, {'stage': 3, 'groups': 1, 'hull': 0}, {'extra': 1}):
            bad = copy.deepcopy(good)
            bad['stories']['union'].update(change)
            with self.assertRaises(ValueError, msg=change):
                validate_stories(bad, {}, g.player)
        for bad in (None, {'followed': 'union', 'stories': good['stories']}, {'followed': '', 'stories': {}}):
            with self.assertRaises(ValueError):
                validate_stories(bad, {}, g.player)
        g.player.owned_modules.add('union_bulwark')
        with self.assertRaises(ValueError):
            validate_stories(good, {}, g.player)

    def test_every_page_draws_at_every_stage(self):
        g = self.g
        self.standing('union', 25)
        self.dock('union')
        g.tell_of_stories()
        self.assertTrue(any('Story' in n.text for n in g.notifications))
        g.open_reputation()
        g.draw()
        for faction in STORIES:
            for stage in range(7):
                self.record(faction).update(new_record(), stage=stage, choice='back' if stage == FINISHED else '')
                g.open_faction_story(faction)
                g.draw()


if __name__ == '__main__':
    unittest.main()

"""The station menu: groups, status lines, marks, and moving between the cards."""
import os
import tempfile
import unittest
from unittest import mock

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
import station_menu

pygame = main.pygame
Vec2 = main.Vec2


class StationMenuTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = g = main.Game((960, 540), data_dir=self.temp.name, start_menu=False, audio_enabled=False)
        g.settings['autosave'] = False
        g.docked = True; g.player.pos = Vec2(g.station_pos); g.state = 'station'
        g.mouse_position = lambda: Vec2(-50, -50)
        self.addCleanup(pygame.quit)

    def card(self, name):
        return next(c for c in self.g.station_cards() if c.name == name)

    def press(self, key):
        self.g.dispatch_event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode='', mod=0))

    def focused(self):
        return self.g.ui_buttons[self.g.ui_focus]['label']

    def test_every_station_key_has_a_button_that_does_the_same(self):
        g = self.g; g.draw()
        labels = {b['label'].rsplit('[', 1)[1].rstrip(']').lower(): b for b in g.ui_buttons}
        keys = {pygame.key.name(k) for k in g.station_keys()}
        self.assertEqual(keys - set(labels), {'0'})         # The battle is only there while the station is fought over.
        self.assertEqual(set(labels) - keys, {'esc'})
        for key in sorted(keys - {'0'}):
            with self.subTest(key=key):
                reached = []
                for act in (labels[key]['action'], g.station_keys()[pygame.key.key_code(key)]):
                    g.state = 'station'; act(); reached.append(g.state)
                self.assertEqual(*reached)
        with mock.patch.object(type(g), 'at_offensive_station', return_value=True), \
                mock.patch.object(type(g), 'offensive', return_value={'side': None}):
            card = self.card('Battle')
            self.assertTrue(card.marked); self.assertEqual((card.key, card.group), ('0', 3))

    def test_a_new_campaign_marks_only_the_story(self):
        self.g.player.hull = self.g.player.stats['hull_max']
        self.assertEqual([c.name for c in self.g.station_cards() if c.marked], ['Silent Forge'])

    def test_marks(self):
        g, p = self.g, self.g.player
        p.hull = p.stats['hull_max'] * .5; self.assertTrue(self.card('Repair ship').marked)
        p.hull = p.stats['hull_max'] * .9; self.assertFalse(self.card('Repair ship').marked)
        self.assertRegex(self.card('Repair ship').status, r'^For \d+ credits$')
        g.pilot['xp'] = 260; self.assertEqual((self.card('Pilot').status, self.card('Pilot').marked), ('1 point to spend', True))
        mission = g.missions[0]; mission.active = True; self.assertFalse(self.card('Mission board').marked)
        mission.completed = True; self.assertEqual(self.card('Mission board').status, '1 reward to claim')
        mission.claimed = True; self.assertFalse(self.card('Mission board').marked)
        g.change_reputation(g.station_faction(), 60, 'test')
        self.assertEqual((self.card('Faction reputation').status, self.card('Faction reputation').marked), ('Module to claim', True))
        g.reputation['claimed'].append(g.station_faction()); self.assertEqual(self.card('Faction reputation').status, 'A story is waiting')
        self.assertFalse(self.card('Cargo exchange').marked)
        p.inventory['ore'] = int(p.stats['cargo_max']); p.recalculate_stats(); self.assertTrue(self.card('Cargo exchange').marked)

    def test_freighters_passengers_and_wingmen(self):
        g = self.g
        fleet = {'union': {'state': 'docked', 'raid': None}, 'helix': None, 'belt': None}
        with mock.patch.dict(g.freighters, {'fleet': {k: v for k, v in fleet.items() if v}}):
            entry = g.freighters['fleet']['union']
            self.assertEqual(g.fleet_status(), ('1 captain waiting', True))
            entry['state'] = 'sailing'; self.assertEqual(g.fleet_status(), ('1 under way', False))
            entry['state'] = 'damaged'; self.assertEqual(g.fleet_status(), ('Needs repairs', True))
            entry.update(state='sailing', raid={'active': False}); self.assertEqual(g.fleet_status(), ('Under attack', True))
        g.passengers['aboard'] = [{'broken': '', 'boarded': g.sector_activity['jumps']}]
        self.assertFalse(g.berth_status()[1])
        g.sector_activity['jumps'] += 7; self.assertEqual(g.berth_status(), ('Due in 1 jump', True))
        g.passengers['aboard'] = []
        g.wingmen['pilots'] = [{'down': True}, {'down': False}]; self.assertEqual(g.crew_status(), ('1 needs repairs', True))
        g.wingmen['pilots'] = []

    def test_a_delivery_is_marked_only_where_it_is_wanted_and_complete(self):
        g = self.g
        mission = g.missions[0]
        mission.mission_type, mission.target, mission.required, mission.active = 'delivery', 'ore', 5, True
        mission.system_id = g.systems[g.current_system].system_id
        g.player.inventory['ore'] = 4; self.assertFalse(g.mission_status()[1])
        g.player.inventory['ore'] = 5; self.assertEqual(g.mission_status(), ('Delivery ready', True))
        mission.system_id = g.systems[1].system_id; self.assertFalse(g.mission_status()[1])

    def test_words_fit_their_card_at_the_largest_text(self):
        g = self.g; g.settings['text_scale'] = 1.3; g.refresh_fonts()
        width = station_menu.CARD_SIZE[0] - 54
        for text in ('For 999 credits', 'Nothing to repair', 'All slots in use', '13 of 13 hulls owned', 'Not in this challenge', 'None affordable',
                     'Hold 999 of 999 / full', '9,999 units stored', '2 captains waiting', 'Captain available', '40 new reports', '24 points to spend',
                     'Wanted by the Union', 'Module to claim', 'A story is waiting', 'Side chosen', 'Step 5 of 6 / ready', 'Ready to begin',
                     '4 want a rematch', '8 still with you', 'Nothing with you', *(f'Fight in {s.name}' for s in g.systems)):
            self.assertLessEqual(g.small.size(text)[0], width, text)
        for card in g.station_cards():
            self.assertLessEqual(g.font.size(card.name)[0], width, card.name)
            self.assertLessEqual(g.small.size(card.status)[0], width, card.status)
        self.assertLessEqual(g.font.size('The Last Lantern')[0], width)

    def test_the_screen_counts_what_is_marked(self):
        g = self.g; words = []
        original = g.text
        g.text = lambda value, *args, **kw: (words.append(str(value)), original(value, *args, **kw))[1]
        g.player.hull = 20; g.draw()
        self.assertIn('2 things need attention', words)

    def test_the_cards_can_be_read_away_from_a_station(self):
        g = self.g; g.docked = False
        for i, system in enumerate(g.systems):
            g.current_system = i
            self.assertEqual(len(g.station_cards()), 18 + g.at_offensive_station(), system.name)

    def test_arrows_move_between_the_groups(self):
        g = self.g; g.draw(); g.ui_focus = 0
        self.assertEqual(self.focused(), 'Repair ship [R]')
        self.press(pygame.K_RIGHT); self.assertEqual(self.focused(), 'Cargo exchange [6]')
        self.press(pygame.K_PAGEDOWN); self.assertEqual(self.focused(), 'Pilot [P]')           # The controller's pad.
        self.press(pygame.K_LEFT); self.press(pygame.K_LEFT); self.press(pygame.K_LEFT)
        self.assertEqual(self.focused(), 'Repair ship [R]')
        self.press(pygame.K_DOWN); self.assertEqual(self.focused(), 'Equipment bay [2]')
        self.press(pygame.K_RETURN); self.assertEqual(g.state, 'equipment')


if __name__ == '__main__':
    unittest.main()

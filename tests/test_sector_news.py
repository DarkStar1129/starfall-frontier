import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402
import sector_news  # noqa: E402
from sector_news import (MAX_ITEMS, MAX_SHORTAGES, PAGE_SIZE, SHORTAGE_FACTOR, SHORTAGE_JUMPS,  # noqa: E402
                         empty_news, validate_news)
from territory import CONTESTED_HOLD  # noqa: E402

Vec2 = main.Vec2


class SectorNewsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.g.session_id = 'news-test'
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.home = self.g.systems[0]
        self.stations = [s for s in self.g.systems if s.has_station]
        self.g.reputation['standings'].update(union=0, helix=0, belt=0)

    def dock(self):
        g = self.g
        g.docked = True; g.player.pos = g.station_pos.copy(); g.player.vel = Vec2()
        g.open_menu('station')

    def press(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0)); self.g.handle_events()

    def shortage(self, jump=1):
        """Post a shortage after a jump, with the chance forced to happen."""
        g = self.g
        g.sector_activity['jumps'] = jump
        with mock.patch.object(sector_news, 'SHORTAGE_CHANCE', 1.01):
            return g.tick_news()

    def test_events_across_the_sector_reach_the_feed(self):
        g = self.g
        self.assertEqual((g.news, g.unread_news()), (empty_news(), 0))
        g.territory[self.home.system_id] = {'owner': 'union', 'hold': CONTESTED_HOLD + 1}
        g.shift_territory(self.home.system_id, 'helix')
        self.assertEqual(g.news['items'][-1]['kind'], 'battle')
        self.assertIn('Helix', g.news['items'][-1]['text']); self.assertIn('Vesper-9', g.news['items'][-1]['text'])
        self.dock(); g.choose_offensive_side('defend')
        g.settle_offensive(True)
        self.assertEqual(g.news['items'][-1], {'jump': 0, 'kind': 'battle',
                                               'text': 'Offensive on Vesper-9 repelled: Frontier Union holds it, with your help.'})
        # A station handed over by contracts elsewhere.
        other = next(s for s in self.stations if s is not self.home)
        owner = g.territory[other.system_id]['owner']
        rival = next(f for f in ('union', 'helix', 'belt') if f != owner)
        g.territory[other.system_id]['hold'] = 1
        g.shift_territory(other.system_id, rival)
        self.assertEqual(g.territory[other.system_id]['owner'], rival)
        self.assertEqual(g.news['items'][-1]['kind'], 'territory')
        self.assertIn(other.name, g.news['items'][-1]['text'])
        # Rising unrest while you are elsewhere.
        far = next(s for s in g.systems[1:] if not s.has_station)
        g.sector_activity['jumps'] = 10
        g.activity_record(far.system_id).update(left=8, pressure=5)     # Restless, about to turn Contested.
        g.note_sector_departure()
        unrest = [i for i in g.news['items'] if i['kind'] == 'unrest']
        self.assertTrue(any(far.name in i['text'] for i in unrest))
        # Reading the feed at the station.
        unread = g.unread_news()
        self.assertEqual(unread, len(g.news['items']))
        self.dock(); g.draw_interface()
        self.assertTrue(any(b['label'] == f'Sector news [N]  /  {unread} new' for b in g.ui_buttons))
        self.press(main.pygame.K_n)
        self.assertEqual((g.state, g.unread_news(), g.news_unread), ('news', 0, unread))
        g.draw_interface()
        g.back(); self.assertEqual(g.state, 'station')
        g.draw_interface()
        self.assertTrue(any(b['label'] == 'Sector news [N]' for b in g.ui_buttons))
        # Away from a station the feed is closed.
        g.state, g.docked = 'flight', False; g.player.pos = g.station_pos + Vec2(2000, 0)
        g.open_news(); self.assertEqual(g.state, 'flight')

    def test_the_feed_keeps_recent_reports_and_pages_them(self):
        g = self.g
        for i in range(MAX_ITEMS + 5):
            g.sector_activity['jumps'] = i
            g.post_news('unrest', f'Report {i}')
        self.assertEqual(len(g.news['items']), MAX_ITEMS)
        self.assertEqual((g.news['items'][0]['text'], g.news['posted']), ('Report 5', MAX_ITEMS + 5))
        self.assertEqual(g.unread_news(), MAX_ITEMS)
        self.dock(); g.open_news()
        g.draw_interface()
        self.press(main.pygame.K_n); self.assertEqual(g.news_page, 1)
        for _ in range(20):
            self.press(main.pygame.K_n)
        self.assertEqual(g.news_page, (MAX_ITEMS - 1) // PAGE_SIZE)
        self.press(main.pygame.K_b); self.assertEqual(g.news_page, (MAX_ITEMS - 1) // PAGE_SIZE - 1)
        g.draw_interface()
        g.post_news('market', 'One more')
        self.assertEqual(g.unread_news(), 1)

    def test_shortages_raise_prices_for_a_while(self):
        g = self.g
        for s in g.systems:
            s.discovered = True
        entry = self.shortage(1)
        station = next(s for s in g.systems if s.system_id == entry['station'])
        self.assertIsNot(station, self.home)                     # Never where you are.
        self.assertEqual(entry['until'], 1 + SHORTAGE_JUMPS)
        good = entry['good']
        g.news['shortages'] = []
        usual = g.station_sell_price(good, station.system_id)
        g.news['shortages'] = [entry]
        self.assertEqual(g.station_sell_price(good, station.system_id), round(usual * SHORTAGE_FACTOR))
        self.assertIsNone(g.station_buy_price(good, station.system_id))   # It has none to sell.
        self.assertEqual(g.news['items'][-1]['kind'], 'market')
        self.assertIn(f'pays {round(usual * SHORTAGE_FACTOR)} cr', g.news['items'][-1]['text'])
        self.assertIn('Sector news: Shortage at', g.notifications[0].text)
        # At most two at once, one per station.
        second = self.shortage(2)
        self.assertNotEqual(second['station'], entry['station'])
        self.assertIsNone(self.shortage(3))
        self.assertEqual(len(g.news['shortages']), MAX_SHORTAGES)
        # The news screen adds the station to the route.
        self.dock(); g.open_news(); g.draw_interface()
        route = [b for b in g.ui_buttons if b['label'] == 'Add to route']
        self.assertEqual(len(route), 2)
        route[0]['action']()
        self.assertEqual(g.travel_route['stops'], [entry['station']])
        # The shortage ends after SHORTAGE_JUMPS jumps.
        g.sector_activity['jumps'] = entry['until']
        with mock.patch.object(sector_news, 'SHORTAGE_CHANCE', 0):
            g.tick_news()
        self.assertEqual([e['station'] for e in g.news['shortages']], [second['station']])
        self.assertEqual(g.station_sell_price(good, station.system_id), usual)

    def test_jumps_bring_shortages(self):
        g = self.g
        target = min(range(1, len(g.systems)), key=lambda i: (g.systems[i].x - self.home.x) ** 2 + (g.systems[i].y - self.home.y) ** 2)
        g.systems[target].discovered = True
        g.player.credits = 100000
        for _ in range(40):
            g.jump_to_system(target if g.current_system == 0 else 0)
        self.assertEqual(g.sector_activity['jumps'], 40)
        self.assertTrue(any(i['kind'] == 'market' for i in g.news['items']))
        self.assertTrue(all(e['until'] > 40 for e in g.news['shortages']))

    def test_saves(self):
        g = self.g
        for s in g.systems:
            s.discovered = True
        self.shortage(2)
        g.post_news('battle', 'A battle')
        g.news['seen'] = 1
        expected = copy.deepcopy(g.news)
        self.assertTrue(g.save_game('slot_1', 'Manual slot 1'))
        g.new_game()
        self.assertEqual(g.news, empty_news())
        self.assertTrue(g.load_game(g.save_path('slot_1')))
        self.assertEqual(g.news, expected)
        data = copy.deepcopy(g.snapshot())
        data['version'] = 26; del data['news']
        self.assertEqual(g.prepare_load(data)['news'], empty_news())
        good = g.snapshot()['news']
        jumps = g.sector_activity['jumps']
        item, entry = good['items'][0], good['shortages'][0]
        bad = [None, {}, dict(good, extra=1), dict(good, posted=-1), dict(good, seen=good['posted'] + 1),
               dict(good, posted=1), dict(good, items=[dict(item, jump=jumps + 1)]), dict(good, items=[dict(item, kind='gossip')]),
               dict(good, items=[dict(item, text='')]), dict(good, items=[dict(item, text='x' * 301)]),
               dict(good, items=[dict(item, jump=1), dict(item, jump=0)]), dict(good, items=[dict(item, extra=1)]),
               dict(good, shortages=[dict(entry, station='nowhere')]), dict(good, shortages=[dict(entry, good='gold')]),
               dict(good, shortages=[dict(entry, until=jumps)]), dict(good, shortages=[dict(entry, until=jumps + SHORTAGE_JUMPS + 1)]),
               dict(good, shortages=[entry, entry]), dict(good, shortages=[entry] * 3)]
        for raw in bad:
            with self.assertRaises((ValueError, TypeError, KeyError)):
                validate_news(copy.deepcopy(raw), g.systems, jumps)
        data = copy.deepcopy(g.snapshot()); del data['news']
        with self.assertRaises((ValueError, TypeError, KeyError)):
            g.prepare_load(data)


if __name__ == '__main__':
    unittest.main()

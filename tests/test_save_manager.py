"""Save management: rename manual slots, copy saves into manual slots, delete saves and backups."""
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from save_manager import NAME_LIMIT, NAMES_FILE, clean_name, read_names


class SaveManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.g = main.Game((960, 540), data_dir=self.dir, start_menu=False)
        self.g.settings['autosave'] = False
        main.pygame.event.clear(); self.addCleanup(main.pygame.quit)
        self.g.new_game()

    def labels(self):
        self.g.draw()
        return {b['label']: b for b in self.g.ui_buttons}

    def press(self, label, index=0):
        self.g.draw()
        matches = [b for b in self.g.ui_buttons if b['label'] == label]
        self.assertTrue(matches[index]['enabled'], label)
        matches[index]['action']()

    def manage(self):
        self.g.open_saves('load')
        self.press('Manage')
        self.assertEqual(self.g.save_mode, 'manage')

    def row(self, key):
        return self.g.save_row(key)

    def key(self, key, **extra):
        event = main.pygame.event.Event(main.pygame.KEYDOWN, key=key, mod=0, unicode='', **extra)
        self.assertTrue(self.g.route_interface_event(event))

    def type_text(self, text):
        event = main.pygame.event.Event(main.pygame.TEXTINPUT, text=text)
        self.assertTrue(self.g.route_interface_event(event))

    # ------------------------------------------------------------------
    def test_manage_rows_offer_only_what_each_slot_allows(self):
        g = self.g
        g.save_game('slot_1', 'Manual slot 1')
        self.manage()
        g.draw()
        rows = [b for b in g.ui_buttons if b['label'] in ('Rename', 'Copy', 'Delete')]
        self.assertEqual(len(rows), 12)  # Four rows a page, three buttons each.
        by_row = [rows[i:i+3] for i in range(0, 12, 3)]
        self.assertEqual([b['enabled'] for b in by_row[0]], [True, True, True])   # Saved manual slot.
        self.assertEqual([b['enabled'] for b in by_row[1]], [True, False, False])  # Empty manual slot.
        self.assertEqual([b['enabled'] for b in by_row[3]], [False, False, False])  # Empty Quicksave.
        g.save_game('quicksave', 'Quicksave')
        self.assertEqual((g.can_rename(self.row('quicksave')), g.can_copy(self.row('quicksave')), g.can_delete(self.row('quicksave'))),
                         (False, True, True))
        # Ironman saves can be deleted but never copied in or out.
        (self.dir / 'ironman.json').write_text((self.dir / 'slot_1.json').read_text())
        g.refresh_saves()
        self.assertFalse(g.can_copy(self.row('ironman')))
        self.assertTrue(g.can_delete(self.row('ironman')))
        # Manage is blocked during an ironman run, like saving and loading.
        g.campaign['ironman'] = True
        g.state = 'flight'
        g.open_saves('load')
        self.assertEqual(g.state, 'flight')

    def test_rename_by_typing_and_the_name_survives_saving_over_the_slot(self):
        g = self.g
        g.save_game('slot_2', 'Manual slot 2')
        self.manage()
        self.press('Rename', 1)
        self.assertEqual((g.state, g.rename_slot), ('save_rename', 'slot_2'))
        # Letters that are menu shortcuts elsewhere (n, b) are typed, not acted on.
        self.type_text('Before the Warden'); self.key(main.pygame.K_n); self.type_text('nb')
        self.key(main.pygame.K_BACKSPACE)
        self.assertEqual(g.rename_text, 'Before the Wardenn')
        self.key(main.pygame.K_BACKSPACE)
        self.key(main.pygame.K_RETURN)
        self.assertEqual(g.state, 'saves')
        self.assertEqual(self.row('slot_2')['title'], 'Before the Warden')
        self.assertEqual(self.row('slot_2')['default_title'], 'Manual slot 2')
        self.assertEqual(json.loads((self.dir / NAMES_FILE).read_text()), {'slot_2': 'Before the Warden'})
        # Saving over the slot keeps the name, and the replace prompt uses it.
        g.state = 'flight'
        g.request_save('slot_2')
        self.assertIn('Before the Warden will be replaced', g.pending_confirmation['body'])
        g.confirm_action()
        self.assertEqual(self.row('slot_2')['title'], 'Before the Warden')
        # A new Game instance reads the name from disk.
        other = main.Game((960, 540), data_dir=self.dir, start_menu=False)
        other.refresh_saves()
        self.assertEqual(other.save_row('slot_2')['title'], 'Before the Warden')

    def test_rename_cancel_limit_and_reset(self):
        g = self.g
        self.manage()
        g.open_rename('slot_1')
        self.type_text('x' * 50)
        self.assertEqual(len(g.rename_text), NAME_LIMIT)
        self.key(main.pygame.K_ESCAPE)
        self.assertEqual(g.state, 'saves')
        self.assertEqual(self.row('slot_1')['title'], 'Manual slot 1')
        g.open_rename('slot_1'); self.type_text('Mining run'); self.press('Save name')
        self.assertEqual(self.row('slot_1')['title'], 'Mining run')
        g.open_rename('slot_1')
        self.assertEqual(g.rename_text, 'Mining run')
        self.press('Use built-in name')
        self.assertEqual(self.row('slot_1')['title'], 'Manual slot 1')
        self.assertEqual(read_names(self.dir), {})
        # Only manual slots take names.
        g.open_rename('quicksave')
        self.assertEqual(g.state, 'saves')
        self.assertFalse(g.set_slot_name('autosave_1', 'Nope'))

    def test_names_are_cleaned_and_bad_name_files_are_ignored(self):
        self.assertEqual(clean_name('  Two\tspaces\n here  '), 'Two spaces here')
        self.assertEqual(clean_name(42), '')
        self.assertEqual(len(clean_name('y' * 80)), NAME_LIMIT)
        path = self.dir / NAMES_FILE
        for raw in ('not json', '[1, 2]', '{"slot_1": 5, "quicksave": "Q", "slot_3": "  Kept  "}'):
            path.write_text(raw)
            self.assertEqual(read_names(self.dir), {'slot_3': 'Kept'} if 'Kept' in raw else {})
        self.g.refresh_saves()
        self.assertEqual(self.row('quicksave')['title'], 'Quicksave')

    def test_copy_into_an_empty_slot_and_over_a_used_one(self):
        g = self.g
        g.player.credits = 4321
        g.save_game('quicksave', 'Quicksave')
        g.set_slot_name('slot_1', 'Old run')
        g.player.credits = 99
        g.save_game('slot_1', 'Manual slot 1')
        self.manage()
        g.open_copy('quicksave')
        self.assertEqual(g.state, 'save_copy')
        g.draw()
        labels = [b['label'] for b in g.ui_buttons if b['label'] in ('Copy here', 'Replace')]
        self.assertEqual(labels, ['Replace', 'Copy here', 'Copy here'])
        self.press('Copy here')  # Manual slot 2.
        self.assertEqual(g.state, 'saves')
        copied = json.loads((self.dir / 'slot_2.json').read_text())
        self.assertEqual(copied['player']['credits'], 4321)
        # Replacing asks first and keeps the old copy as a backup.
        g.open_copy('quicksave')
        self.press('Replace')
        self.assertEqual(g.state, 'confirm')
        self.assertIn('Old run will be replaced', g.pending_confirmation['body'])
        g.confirm_action()
        self.assertEqual(json.loads((self.dir / 'slot_1.json').read_text())['player']['credits'], 4321)
        self.assertEqual(json.loads((self.dir / 'slot_1.json.bak').read_text())['player']['credits'], 99)
        # A named source passes its name on.
        g.open_copy('slot_1')
        self.press('Copy here')  # Manual slot 3; slot 2 now reads Replace.
        self.assertEqual(self.row('slot_3')['title'], 'Old run (copy)')
        # The copy loads.
        self.assertTrue(g.load_game(self.dir / 'slot_3.json'))
        self.assertEqual(g.player.credits, 4321)

    def test_copy_refuses_saves_that_fail_their_load_check(self):
        g = self.g
        g.save_game('quicksave', 'Quicksave')
        data = json.loads((self.dir / 'quicksave.json').read_text())
        del data['player']
        (self.dir / 'quicksave.json').write_text(json.dumps(data))
        g.refresh_saves()
        g.save_mode = 'manage'
        g.copy_source = 'quicksave'
        self.assertFalse(g.copy_save('quicksave', 'slot_1'))
        self.assertFalse((self.dir / 'slot_1.json').exists())
        # Unreadable files are not offered at all; nor are non-manual targets.
        (self.dir / 'quicksave.json').write_text('{broken')
        g.refresh_saves()
        self.assertFalse(g.can_copy(self.row('quicksave')))
        g.save_game('slot_1', 'Manual slot 1')
        self.assertFalse(g.copy_save('slot_1', 'autosave_1'))
        self.assertFalse(g.copy_save('slot_1', 'slot_1'))

    def test_delete_asks_and_removes_save_backup_and_name(self):
        g = self.g
        g.save_game('slot_3', 'Manual slot 3')
        g.save_game('slot_3', 'Manual slot 3')
        g.set_slot_name('slot_3', 'Scrap me')
        self.assertTrue((self.dir / 'slot_3.json.bak').exists())
        self.manage()
        self.press('Delete', 2)
        self.assertEqual(g.state, 'confirm')
        self.assertIn('Scrap me and its backup will be deleted', g.pending_confirmation['body'])
        g.cancel_confirmation()
        self.assertTrue((self.dir / 'slot_3.json').exists())
        self.press('Delete', 2)
        g.confirm_action()
        self.assertEqual(g.state, 'saves')
        self.assertFalse((self.dir / 'slot_3.json').exists())
        self.assertFalse((self.dir / 'slot_3.json.bak').exists())
        self.assertEqual(self.row('slot_3')['title'], 'Manual slot 3')
        self.assertFalse(g.can_delete(self.row('slot_3')))
        # A backup left behind by a damaged primary can be deleted too.
        (self.dir / 'autosave_2.json.bak').write_text('{}')
        g.refresh_saves()
        self.assertTrue(g.can_delete(self.row('autosave_2')))
        self.assertTrue(g.delete_save('autosave_2'))
        self.assertFalse((self.dir / 'autosave_2.json.bak').exists())
        # The ironman warning names what deleting it means.
        (self.dir / 'ironman.json').write_text((self.dir / 'slot_1.json').read_text() if (self.dir / 'slot_1.json').exists() else '{}')
        g.refresh_saves()
        g.request_delete('ironman')
        self.assertIn('ends that campaign', g.pending_confirmation['body'])

    def test_manage_pages_and_screens_draw(self):
        g = self.g
        g.save_game('slot_1', 'Manual slot 1')
        self.manage()
        g.change_page(1); g.draw()
        self.assertEqual(g.save_page, 1)
        g.change_page(1); g.draw()
        self.assertEqual(g.save_page, 1)  # Eight slots: two pages.
        g.open_rename('slot_1'); g.draw()
        self.assertIn('Save name', self.labels())
        g.back()
        self.assertEqual(g.state, 'saves')
        g.open_copy('slot_1'); g.draw()
        self.assertIn('Back', self.labels())
        g.back()
        self.assertEqual(g.state, 'saves')


if __name__ == '__main__':
    unittest.main()

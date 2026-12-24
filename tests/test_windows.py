"""The Windows version: how it starts, what it says when something fails, and what the download contains."""
import contextlib
import importlib.util
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
GAME_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GAME_DIR))
import main  # noqa: E402
import platform_support  # noqa: E402
import windows_start  # noqa: E402
from rendering import FONT_DIR, Font  # noqa: E402

spec = importlib.util.spec_from_file_location('build_windows', GAME_DIR / 'tools' / 'build_windows.py')
build_windows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_windows)


class StartTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup); self.folder = Path(temp.name) / 'new' / 'saves'
        chosen = patch.dict(os.environ, STARFALL_SAVE_DIR=str(self.folder)); chosen.start(); self.addCleanup(chosen.stop); self.told = []

    def start(self, game):
        streams = sys.stdout, sys.stderr
        code = windows_start.start(game, lambda text, icon: self.told.append((text, icon)))
        self.assertEqual((sys.stdout, sys.stderr), streams)
        return code

    def log(self): return (self.folder / windows_start.LOG_FILE).read_text(encoding='utf-8')

    def test_what_the_game_prints_goes_to_a_fresh_log(self):
        self.assertEqual(self.start(lambda: print('Hello', '\u2713')), 0); self.assertEqual((self.log(), self.told), ('Hello \u2713\n', []))
        self.assertEqual(self.start(lambda: print('again', file=sys.stderr)), 0); self.assertEqual(self.log(), 'again\n')
        self.assertEqual((self.folder / windows_start.PREVIOUS_LOG).read_text(encoding='utf-8'), 'Hello \u2713\n')

    def test_an_error_is_shown_and_logged_in_full(self):
        def broken(): raise KeyError('engine')
        self.assertEqual(self.start(broken), 1); (text, icon), = self.told
        self.assertEqual(icon, windows_start.ERROR); self.assertIn("KeyError: 'engine'", text); self.assertIn('saves are safe', text); self.assertIn(windows_start.LOG_FILE, text)
        self.assertIn('Traceback', self.log()); self.assertIn('in broken', self.log())

    def test_a_start_that_fails_says_why(self):
        def failing(): print('Pygame error: no screen', file=sys.stderr); return 1
        self.assertEqual(self.start(failing), 1); self.assertIn('could not start', self.told[0][0]); self.assertIn('no screen', self.told[0][0])

    def test_help_and_wrong_arguments_are_shown(self):
        with patch.object(sys, 'argv', ['game', '--version']): self.assertEqual(self.start(windows_start.play), 0)
        self.assertEqual(self.told.pop(), (main.APP_TITLE, windows_start.INFORMATION))
        with patch.object(sys, 'argv', ['game', '--window-size', 'big']): self.assertEqual(self.start(windows_start.play), 2)
        self.assertIn('WIDTHxHEIGHT', self.told[0][0]); self.assertEqual(self.told[0][1], windows_start.ERROR)

    def test_a_folder_that_cannot_be_written_does_not_stop_the_game(self):
        self.folder.parent.mkdir(parents=True); self.folder.write_text('a file is in the way')
        self.assertEqual(self.start(lambda: print('fine')), 0); self.assertEqual(self.told, [])

    def test_saves_are_in_the_local_application_data(self):
        with patch.object(platform_support.sys, 'platform', 'win32'), patch.dict(os.environ, {'LOCALAPPDATA': str(self.folder)}):
            del os.environ['STARFALL_SAVE_DIR']; self.assertEqual(platform_support.save_directory(), self.folder / 'starfall-frontier')


class DownloadTests(unittest.TestCase):
    def test_every_module_the_game_uses_is_in_the_download(self):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(sys, 'argv', ['main.py', '--smoke-test']): self.assertEqual(main.main(), 0)
        names = {p.as_posix() for p in build_windows.game_files()}; used = set()
        for module in list(sys.modules.values()):
            path = getattr(module, '__file__', None)
            if path and Path(path).resolve().parent == GAME_DIR: used.add(Path(path).name)
        self.assertGreater(len(used), 80); self.assertEqual(used - names, set()); self.assertIn('windows_start.py', names); self.assertFalse(names & build_windows.NOT_THE_GAME)
        for wanted in ('assets/ui/icon.png', 'assets/fonts/DejaVuSans.ttf', 'assets/fonts/DejaVuSans-Bold.ttf', 'assets/fonts/LICENSE.txt'): self.assertIn(wanted, names)
        self.assertFalse([n for n in names if 'source_sheets' in n or '__pycache__' in n or n.startswith(('tests/', 'tools/', 'docs/'))])

    def test_art_that_is_left_out_is_not_used_by_the_game(self):
        for path in GAME_DIR.glob('*.py'):
            if path.name not in build_windows.NOT_THE_GAME:
                for folder in build_windows.ASSETS_LEFT_OUT: self.assertNotIn(folder, path.read_text(encoding='utf-8'), path.name)

    def test_the_download_has_the_same_pygame_as_linux(self):
        version = re.search(r'pygame-ce==([\d.]+)', (GAME_DIR / 'requirements.txt').read_text()).group(1)
        self.assertIn(f'pygame_ce-{version}-cp313-', build_windows.PYGAME[0]); self.assertIn('/python/3.13.', build_windows.PYTHON[0])

    def test_the_read_me_fills_in(self):
        text = (GAME_DIR / 'tools/windows/readme.txt').read_text(encoding='utf-8').format(version=main.APP_TITLE); self.assertIn(main.APP_TITLE, text)
        self.assertEqual(build_windows.windows_text('a\nb\r\n'), b'a\r\nb\r\n'); self.assertTrue(list((GAME_DIR / 'docs').glob(f'*v{main.APP_TITLE.split("v")[-1]}_Players_Guide.pdf')))


class FontTests(unittest.TestCase):
    def test_text_uses_the_font_that_comes_with_the_game(self):
        main.pygame.font.init()
        with patch.object(main.pygame.font, 'SysFont', side_effect=AssertionError('looked for a system font')):
            plain, bold = Font(18), Font(18, bold=True); self.assertLess(plain.size('Starfall')[0], bold.size('Starfall')[0])
        self.assertEqual(plain.size('Starfall Frontier'), main.pygame.font.Font(FONT_DIR / 'DejaVuSans.ttf', 18).size('Starfall Frontier'))


if __name__ == '__main__':
    unittest.main()

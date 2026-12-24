#!/usr/bin/env python3
"""Builds the Windows download: a zip that runs without installing anything.

    python tools/build_windows.py            writes dist/Starfall_Frontier_v<version>_Windows.zip
    python tools/build_windows.py --test     and then runs the result under Wine, without a display

Runs on Linux with Python 3.13 (the version that goes into the download, so its compiled files fit) and the MinGW
compiler: apt install gcc-mingw-w64-x86-64, and wine64 for --test. It takes the official Python for Windows from
nuget.org and pygame-ce from pypi.org, both checked against the sums below, and keeps them in build/.

    Starfall Frontier/
        Starfall Frontier.exe       tools/windows/launcher.c with the icon
        Safe window.bat             the same with --safe-video
        Read me.txt, Players Guide.pdf
        game/                       the game and its art, sound and music
        runtime/                    Python and pygame-ce
        licenses/
"""
import argparse
import hashlib
import importlib.util
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from version import VERSION  # noqa: E402

PYTHON = ('https://api.nuget.org/v3-flatcontainer/python/3.13.17/python.3.13.17.nupkg',
          'dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5')
PYGAME = ('https://files.pythonhosted.org/packages/c0/1b/da9186e5b88714c16fdb23bc4ba0bca4a75c21e3a5cf9607765773f68d22/pygame_ce-2.5.8-cp313-cp313-win_amd64.whl',
          'f495b0eb7a5c54c59da58e964bc7f68073c3f43cf307729fd48309104a04c190')
MAGIC = 3571                                 # Of files compiled for Python 3.13.
NAME = 'Starfall Frontier'
WINDOWS = ROOT / 'tools' / 'windows'
# Tools for making the art and sound, which the game itself never uses.
NOT_THE_GAME = {'generate_assets.py', 'generate_audio.py', 'slice_generated_assets.py'}
ASSETS_LEFT_OUT = {'source_sheets', '_v2_placeholder_backup'}
# Parts of Python for making programs, windows of another kind, databases and the internet. The game uses none.
LIB_LEFT_OUT = {'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'venv', 'pydoc_data', 'sqlite3', 'site-packages', '__pycache__',
                'turtle.py', 'pydoc.py', 'ssl.py'}
DLLS_LEFT_OUT = {'_ssl.pyd', '_hashlib.pyd', '_sqlite3.pyd', 'libssl-3.dll', 'libcrypto-3.dll', 'sqlite3.dll', 'python.cat'}
PYGAME_LEFT_OUT = {'docs', 'examples', 'tests', '__pyinstaller', '__briefcase'}
PATHS = 'python313.zip\n.\nlib\n..\\game\n'  # Where this Python looks for modules, and nowhere else.


def fetch(url, digest, folder):
    path = folder / url.rsplit('/', 1)[1]
    if not path.exists():
        print(f'Downloading {path.name}')
        with urllib.request.urlopen(url, timeout=120) as reply:
            path.write_bytes(reply.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        path.unlink()
        sys.exit(f'{path.name} is not the file it should be; it was deleted. Try again.')
    return path


def compiled(source, name, folder):
    """The compiled form of a Python file. It never looks at the source again, so dates in the zip do not matter."""
    target = folder / 'module.pyc'
    py_compile.compile(str(source), str(target), dfile=name, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    return target.read_bytes()


def game_files():
    """Everything of the game that belongs in the download, as paths from its folder."""
    modules = [p for p in ROOT.glob('*.py') if p.name not in NOT_THE_GAME]
    assets = [p for p in (ROOT / 'assets').rglob('*') if p.is_file() and p.relative_to(ROOT / 'assets').parts[0] not in ASSETS_LEFT_OUT]
    data = [p for p in (ROOT / 'data').rglob('*') if p.is_file()]
    return sorted(p.relative_to(ROOT) for p in modules + assets + data if '__pycache__' not in p.parts)


def build_launcher(folder):
    numbers = ','.join((VERSION.split('.') + ['0', '0', '0'])[:4])
    define = [f'-DNUMBERS={numbers}', f'-DTEXT_VERSION=\\"{VERSION}\\"']
    subprocess.run(['x86_64-w64-mingw32-windres', *define, '-I', str(WINDOWS), str(WINDOWS / 'launcher.rc'), str(folder / 'launcher.o')], check=True)
    program = folder / f'{NAME}.exe'
    subprocess.run(['x86_64-w64-mingw32-gcc', '-Os', '-s', '-static', '-mwindows', '-Wl,--no-insert-timestamp', '-Wall', '-Werror', str(WINDOWS / 'launcher.c'), str(folder / 'launcher.o'),
                    '-o', str(program), '-lshell32'], check=True)
    return program


def windows_text(text):
    return text.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8')


def build(cache, target):
    python, pygame = fetch(*PYTHON, cache), fetch(*PYGAME, cache)
    with tempfile.TemporaryDirectory() as temporary, zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        work = Path(temporary)

        def add(name, content):
            info = zipfile.ZipInfo(f'{NAME}/{name}', (2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_STORED if name.endswith(('.png', '.ogg', '.zip', '.pdf')) else zipfile.ZIP_DEFLATED
            out.writestr(info, content)

        def unpack(package, name):
            path = work / 'source.py'
            path.write_bytes(package.read(name))
            return path

        add(f'{NAME}.exe', build_launcher(work).read_bytes())
        add('Safe window.bat', windows_text(f'@echo off\nrem For screens the game has trouble with: starts it in a small window.\nstart "" "%~dp0{NAME}.exe" --safe-video\n'))
        add('Read me.txt', windows_text((WINDOWS / 'readme.txt').read_text(encoding='utf-8').format(version=VERSION)))
        add('Players Guide.pdf', next((ROOT / 'docs').glob(f'*v{VERSION}_Players_Guide.pdf')).read_bytes())

        for path in game_files():
            name = path.as_posix()
            add(f'game/{name}', (ROOT / path).read_bytes())
            if path.suffix == '.py':
                add(f'game/__pycache__/{path.stem}.cpython-313.pyc', compiled(ROOT / path, name, work))

        with zipfile.ZipFile(python) as package:
            library = work / 'python313.zip'
            with zipfile.ZipFile(library, 'w', zipfile.ZIP_DEFLATED) as lib:
                for name in sorted(package.namelist()):
                    parts = Path(name).parts
                    if parts[0] != 'tools':
                        continue
                    if len(parts) == 2 and parts[1].endswith('.dll') or len(parts) == 3 and parts[1] == 'DLLs' and parts[2] not in DLLS_LEFT_OUT:
                        add(f'runtime/{parts[-1]}', package.read(name))
                    elif parts[1] == 'Lib' and name.endswith('.py') and not LIB_LEFT_OUT & set(parts):
                        inside = '/'.join(parts[2:])
                        lib.writestr(zipfile.ZipInfo(inside + 'c', (2020, 1, 1, 0, 0, 0)), compiled(unpack(package, name), inside, work),
                                     compress_type=zipfile.ZIP_DEFLATED)
            add('runtime/python313.zip', library.read_bytes())
            add('licenses/Python.txt', package.read('tools/LICENSE.txt'))
        add('runtime/python313._pth', windows_text(PATHS))

        with zipfile.ZipFile(pygame) as package:
            for name in sorted(package.namelist()):
                parts = Path(name).parts
                if parts[0] == 'pygame' and not PYGAME_LEFT_OUT & set(parts) and not name.endswith(('.pyi', '/py.typed')):
                    add(f'runtime/lib/{name}', package.read(name))
                    if name.endswith('.py'):
                        add(f'runtime/lib/{"/".join(parts[:-1])}/__pycache__/{parts[-1][:-3]}.cpython-313.pyc', compiled(unpack(package, name), name, work))
        add('licenses/Read this first.txt', windows_text((WINDOWS / 'licenses.txt').read_text(encoding='utf-8')))
        add('licenses/LGPL-2.1.txt', windows_text((WINDOWS / 'LGPL-2.1.txt').read_text(encoding='utf-8')))
        add('licenses/DejaVu fonts.txt', (ROOT / 'assets/fonts/LICENSE.txt').read_bytes())


def test(target):
    """Unpack the zip in a folder with spaces and other letters, as people have, and run the game's smoke test with it."""
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / 'Spiele & Übung'
        with zipfile.ZipFile(target) as package:
            package.extractall(folder)
        saves = Path(temporary) / 'saves'
        wine = shutil.which('wine64') or '/usr/lib/wine/wine64'
        settings = {'PATH': os.environ['PATH'], 'HOME': temporary, 'WINEPREFIX': os.environ.get('WINEPREFIX', f'{temporary}/wine'), 'WINEDEBUG': '-all', 'LC_ALL': 'C.UTF-8',
                    'STARFALL_SAVE_DIR': f'Z:{saves}', 'SDL_VIDEODRIVER': 'dummy', 'SDL_AUDIODRIVER': 'dummy'}
        done = subprocess.run([wine, str(folder / NAME / f'{NAME}.exe'), '--smoke-test'], env=settings, timeout=300, stdin=subprocess.PIPE)
        log = saves / 'game.log'
        said = log.read_text(encoding='utf-8') if log.exists() else 'The game wrote no log.'
        print(said)
        return done.returncode == 0 and 'PASS' in said


def main():
    parser = argparse.ArgumentParser(description='Builds the Windows download.')
    parser.add_argument('--test', action='store_true', help='run the finished download under Wine')
    options = parser.parse_args()
    if int.from_bytes(importlib.util.MAGIC_NUMBER[:2], 'little') != MAGIC:
        sys.exit('Run this with Python 3.13: the compiled files must fit the Python in the download.')
    if not shutil.which('x86_64-w64-mingw32-gcc'):
        sys.exit('The MinGW compiler is missing: apt install gcc-mingw-w64-x86-64')
    cache, folder = ROOT / 'build', ROOT / 'dist'
    cache.mkdir(exist_ok=True)
    folder.mkdir(exist_ok=True)
    target = folder / f'Starfall_Frontier_v{VERSION}_Windows.zip'
    build(cache, target)
    print(f'Wrote {target} ({target.stat().st_size / 1e6:.1f} MB)\nSHA-256 {hashlib.sha256(target.read_bytes()).hexdigest()}')
    if options.test and not test(target):
        sys.exit('The game did not run.')


if __name__ == '__main__':
    main()

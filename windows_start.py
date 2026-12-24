"""How the Windows version starts the game.

``Starfall Frontier.exe`` (tools/windows/launcher.c) runs this file instead of main.py. A Windows program without a
console has nowhere to print to, so what the game prints goes to ``game.log`` in the save folder, and an error is
shown in a message box. tools/build_windows.py puts the whole download together.
"""
import faulthandler
import io
import os
import sys
import traceback

from platform_support import save_directory

LOG_FILE = 'game.log'
PREVIOUS_LOG = 'game.previous.log'       # After a crash most people start again before they look for the log.
ERROR, INFORMATION = 0x10, 0x40          # Icons of a Windows message box.


def show_message(text, icon):
    """A plain Windows message box. It works without Pygame."""
    import ctypes
    from version import APP_TITLE
    ctypes.windll.user32.MessageBoxW(None, text, APP_TITLE, icon)


def open_log(folder):
    """A fresh log for this start, or one that is thrown away where nothing can be written."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / LOG_FILE).exists():
            os.replace(folder / LOG_FILE, folder / PREVIOUS_LOG)
        return open(folder / LOG_FILE, 'w', encoding='utf-8', errors='replace', buffering=1)
    except OSError:
        return open(os.devnull, 'w', encoding='utf-8')


def play():
    import main
    return main.main()


def start(game=play, tell=show_message):
    """Run the game and return the exit code. ``tell`` shows a message."""
    with open_log(save_directory()) as log:
        return run(game, tell, log)


def run(game, tell, log):
    said = io.StringIO()                 # The last words of a start that ends at once, for the message.
    before = sys.stdout, sys.stderr

    class Both:
        def write(self, text):
            if said.tell() < 20000:
                said.write(text)
            return log.write(text)

        def flush(self):
            log.flush()

    sys.stdout = sys.stderr = Both()
    try:
        faulthandler.enable(log)
    except (OSError, ValueError, io.UnsupportedOperation):
        pass
    where = f'\n\nMore about it is in\n{getattr(log, "name", "")}'
    try:
        code, problem = game() or 0, ''
    except SystemExit as exc:            # --help, --version and arguments that make no sense.
        code = exc.code if isinstance(exc.code, int) else int(exc.code is not None)
        if code == 0:
            if said.getvalue().strip():
                tell(said.getvalue().strip(), INFORMATION)
            return 0
        problem = ''
    except BaseException as exc:
        traceback.print_exc()
        code, problem = 1, f'The game stopped because of an error. Your saves are safe.\n\n{type(exc).__name__}: {exc}'
    finally:
        faulthandler.disable()
        sys.stdout, sys.stderr = before
    if code:
        last = '\n'.join(said.getvalue().strip().splitlines()[-4:])
        tell((problem or f'The game could not start.\n\n{last}') + where, ERROR)
    return code


if __name__ == '__main__':
    sys.exit(start())

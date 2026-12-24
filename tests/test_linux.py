"""Run with .venv/bin/python -m unittest discover -s tests -v."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import main
import savegame
import platform_support as storage


class StorageTests(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "Linux folders")
    def test_linux_xdg_and_override(self):
        with patch.object(storage.sys, "platform", "linux"), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(storage.save_directory(), Path.home() / ".local/share/starfall-frontier")
            os.environ["XDG_DATA_HOME"] = "/tmp/starfall-data"
            self.assertEqual(storage.save_directory(), Path("/tmp/starfall-data/starfall-frontier"))
            os.environ["XDG_DATA_HOME"] = "relative-is-invalid"
            self.assertEqual(storage.save_directory(), Path.home() / ".local/share/starfall-frontier")
            os.environ["STARFALL_SAVE_DIR"] = "/tmp/custom-starfall"
            self.assertEqual(storage.save_directory(), Path("/tmp/custom-starfall"))

    def test_atomic_failure_keeps_old_save(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested/save.json"
            storage.write_save(path, {"old": True})
            with patch.object(storage.os, "replace", side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    storage.write_save(path, {"new": True})
            self.assertEqual(path.read_text(), '{\n  "old": true\n}')
            self.assertEqual(list(path.parent.glob(".save-*")), [])

    def test_legacy_fallback_without_modifying_original(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            old = Path(directory) / "legacy.json"
            new = Path(directory) / "new/save.json"
            data = {"systems": [{}], "player": {}, "current_system": 0, "version": 2}
            storage.write_save(old, data)
            original = old.read_bytes()
            with patch.object(storage, "LEGACY_SAVE_FILE", old):
                self.assertEqual(storage.read_save(new), data)
                storage.write_save(new, data)
            self.assertEqual(old.read_bytes(), original)

    def test_custom_save_dir_does_not_import_legacy(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"STARFALL_SAVE_DIR": directory}):
            old = Path(directory) / "legacy.json"
            old.write_text('{"systems": [{}], "player": {}}')
            with patch.object(storage, "LEGACY_SAVE_FILE", old), self.assertRaises(FileNotFoundError):
                storage.read_save(Path(directory) / "missing.json")

    def test_import_does_not_initialize_display_or_audio(self):
        result = subprocess.run([sys.executable, "-c", "import main; assert not main.pygame.display.get_init(); assert not main.pygame.mixer.get_init()"],
                                cwd=storage.BASE_DIR, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class GameTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "saves/quicksave.json"
        self.env = patch.dict(os.environ, {"STARFALL_SAVE_DIR": str(self.path.parent)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.game = main.Game((960, 540), data_dir=self.path.parent, start_menu=False)
        self.game.settings["autosave"] = False
        self.addCleanup(main.pygame.quit)

    def key(self, key):
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN, key=key))
        self.assertTrue(self.game.handle_events())

    def test_frames_menus_combat_and_assets(self):
        self.assertIsNone(main.pygame.mixer.get_init())
        for path in (storage.BASE_DIR / "assets").rglob("*.png"):
            self.assertGreater(main.pygame.image.load(str(path)).get_width(), 0)
        self.game.show_help = False
        self.key(main.pygame.K_q)
        self.assertGreater(self.game.scan_ring, 0)
        self.game.spawn_enemy("raider_scout", self.game.player.pos + main.Vec2(200, 0), 1)
        projectile = self.game.player.fire()
        self.assertIsNotNone(projectile)
        self.game.projectiles.append(projectile)
        for _ in range(120):
            self.game.update(1/60)
            self.game.draw()
        self.game.player.pos = self.game.station_pos.copy()
        self.key(main.pygame.K_e)
        self.assertEqual(self.game.state, "station")
        for key, state in [(main.pygame.K_1, "research"), (main.pygame.K_2, "equipment"),
                           (main.pygame.K_3, "missions"), (main.pygame.K_4, "shipyard"), (main.pygame.K_5, "sector")]:
            self.key(key)
            self.assertEqual(self.game.state, state)
            self.game.draw()
            self.key(main.pygame.K_ESCAPE)
        for state in ("weapon_select", "pause"):
            self.game.state = state
            self.game.draw()

    def test_quicksave_quickload_roundtrip(self):
        self.game.player.credits = 1234
        self.game.player.pos = main.Vec2(2500, 2100)
        self.game.pois[0].discovered = True
        self.key(main.pygame.K_F5)
        self.assertTrue(self.path.is_file())
        self.game.player.credits = 1
        self.game.player.pos = main.Vec2(123, 456)
        self.game.pois[0].discovered = False
        self.key(main.pygame.K_F9)
        self.assertEqual(self.game.state, "confirm")
        self.game.confirm_action()
        self.assertEqual(self.game.player.credits, 1234)
        self.assertEqual(self.game.player.pos, main.Vec2(2500, 2100))
        self.assertTrue(self.game.pois[0].discovered)
        self.game.draw()

    def test_return_from_stationless_system_and_load(self):
        self.game.player.credits = 100000
        stationless = next(i for i, s in enumerate(self.game.systems) if not s.has_station)
        self.game.systems[stationless].discovered = True
        self.game.jump_to_system(stationless)
        self.assertEqual(self.game.current_system, stationless)
        self.game.save_game()
        self.game.jump_to_system(0)
        self.assertEqual(self.game.station_pos, main.Vec2(main.WORLD_W/2, main.WORLD_H/2))
        self.game.player.pos = self.game.station_pos.copy()
        self.key(main.pygame.K_e)
        self.assertEqual(self.game.state, "station")
        self.game.load_game()
        self.assertEqual(self.game.current_system, stationless)
        self.assertEqual(self.game.state, "flight")
        self.assertEqual(self.game.station_pos, main.Vec2(-99999, -99999))

    def test_resize_keeps_mouse_aim_in_game_coordinates(self):
        for size in [(960, 540), (1100, 800), (1600, 720)]:
            self.game.window = main.pygame.display.set_mode(size, main.pygame.RESIZABLE)
            rect = self.game.viewport()
            with patch.object(main.pygame.mouse, "get_pos", return_value=rect.center):
                self.assertLess(self.game.mouse_position().distance_to(main.Vec2(640, 360)), 2)
            with patch.object(main.pygame.mouse, "get_pos", return_value=rect.topleft):
                self.assertEqual(self.game.mouse_position(), main.Vec2(0, 0))
            self.game.draw()

    def test_invalid_json_does_not_change_game(self):
        self.path.parent.mkdir()
        self.path.write_text('{"interrupted":')
        original_player = self.game.player
        with contextlib.redirect_stderr(io.StringIO()):
            self.game.load_game()
        self.assertIs(self.game.player, original_player)
        self.assertIn("Could not load", self.game.notifications[0].text)

    def test_save_error_is_reported_without_crashing(self):
        with patch.object(savegame, "write_slot", side_effect=PermissionError("read only")), contextlib.redirect_stderr(io.StringIO()):
            self.game.save_game()
        self.assertIn("Save failed", self.game.notifications[0].text)
        self.game.draw()

    def test_missing_save_and_quit(self):
        self.game.load_game()
        self.assertIn("Could not load", self.game.notifications[0].text)
        main.pygame.event.post(main.pygame.event.Event(main.pygame.QUIT))
        self.assertTrue(self.game.handle_events())
        self.assertEqual(self.game.state, "confirm")
        self.game.confirm_action()
        self.assertTrue(self.game.quit_requested)


if __name__ == "__main__":
    unittest.main()

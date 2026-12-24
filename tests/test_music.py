"""Which music plays, how its layers follow the game, and how pieces are read and faded."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
import random
import shutil
import tempfile
import unittest
from array import array
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pygame
import main
import music
from ashfall import region_of
from audio_system import AudioEngine


def hostile(game, distance=300, **values):
    values = {'alive': True, 'boss': False, 'elite': '', 'cloaked': False, 'hull': 100, 'hull_max': 100, **values}
    return SimpleNamespace(pos=game.player.pos + pygame.Vector2(distance, 0), **values)


class MusicTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)      # Windows keeps a broken file open for a while.
        self.addCleanup(self.tmp.cleanup)
        self.g = main.Game((960, 540), data_dir=self.tmp.name, start_menu=False, audio_enabled=True)
        self.g.settings['autosave'] = False
        self.g.enemies = []
        self.a = self.g.audio
        self.m = self.a.music
        self.addCleanup(self.a.close)

    def play(self, seconds=0.0):
        """One frame to ask for the music, then the time given."""
        self.a.update(self.g, .01)
        self.m.library.wait()
        for _ in range(max(1, round(seconds / .05))):
            self.a.update(self.g, .05)

    def volumes(self):
        return [round(v, 2) for v in self.m.player.volumes]

    # ------------------------------------------------------------------
    def test_files(self):
        library = self.m.library
        self.assertEqual(library.missing(), [])
        named = {name for _, layers in music.PIECES.values() for name in layers}
        self.assertEqual(named, {path.name for path in library.folder.iterdir() if path.is_dir()})
        for piece, (_, names) in music.PIECES.items():
            self.assertIn(len(names), range(1, music.MAX_LAYERS + 1))
            library.request(piece)
            library.wait()
            sounds = library.request(piece)
            self.assertTrue(all(sounds), f'{piece}: the layers must be of one length')
            self.assertGreater(sounds[0].get_length(), 30, piece)
            layers = [array('h', sound.get_raw()) for sound in sounds]
            total = [sum(values) for values in zip(*(layer[::7] for layer in layers))]
            self.assertLess(max(map(abs, total)), 32000, piece)
            self.assertGreater(max(total), 3000, piece)
            library.drop()

    def test_parts_join_without_a_step(self):
        """Two parts hold the same music where they meet, and so do the end and the start of the loop."""
        shared = music.OVERLAP * 2
        for name in ('title', 'union_bed', 'ashfall_tune', 'station_helix'):
            parts = [array('h', pygame.mixer.Sound(str(path)).get_raw()) for path in sorted((self.m.library.folder / name).glob('*.ogg'))]
            self.assertLess(max(len(part) for part in parts), 44100 * 2 * 4, 'a long file would be heard as a gap while it is read')
            for old, new in zip(parts, parts[1:] + parts[:1]):
                pairs = list(zip(old[-shared:], new))
                self.assertLess(sum(abs(a - b) for a, b in pairs), .5 * sum(abs(a) + abs(b) for a, b in pairs) + 40 * shared, name)
            self.m.library.wanted.add(name)
            self.assertEqual(len(self.m.library.unpack(name).get_raw()) // 2, sum(map(len, parts)) - shared * len(parts))

    def test_blend(self):
        old, new = array('h', [1000] * music.OVERLAP * 2), array('h', [-1000] * music.OVERLAP * 3)
        mixed = music.blend(old, new)
        self.assertEqual((len(mixed), mixed[0], mixed[music.OVERLAP]), (len(old), 1000, 0))
        self.assertLess(mixed[-1], -980)

    def test_places(self):
        self.g.open_ashfall_region()
        systems = self.g.systems
        seen = set()
        for index, system in enumerate(systems):
            self.g.current_system = index
            piece = music.space_piece(self.g)
            if region_of(system):
                self.assertEqual(piece, 'ashfall')
            else:
                self.assertEqual(piece, self.g.area_faction(system.system_id))
            seen.add(piece)
            self.assertIn(music.station_piece(self.g), music.PIECES)
        self.assertEqual(seen, {'union', 'helix', 'belt', 'ashfall'})

    def test_station_music_follows_its_owner(self):
        home = self.g.systems[self.g.current_system].system_id
        self.g.docked = True
        for faction in ('union', 'helix', 'belt'):
            self.g.territory[home]['owner'] = faction
            self.play()
            self.assertEqual(self.m.piece, f'station_{faction}')
        with patch.object(self.g, 'station_faction', return_value=None):
            self.assertEqual(music.station_piece(self.g), 'station_union')

    def test_title(self):
        self.g.session_active = False
        self.g.state = 'main_menu'
        self.play()
        self.assertEqual(self.m.player.piece, 'title')
        self.g.state = 'settings'
        self.play()
        self.assertEqual(self.m.player.piece, 'title')

    # ------------------------------------------------------------------
    def test_fight_builds_and_calms_down(self):
        self.g.enemies = [hostile(self.g)]
        self.play(2)
        self.assertEqual((self.m.player.piece, self.volumes()), ('combat', [1, 0, 0]))
        self.g.enemies = [hostile(self.g) for _ in range(3)]
        self.play(2)
        self.assertEqual(self.volumes(), [1, 1, 0])
        self.g.enemies.append(hostile(self.g, elite='Vanguard'))
        self.play(2)
        self.assertEqual(self.volumes(), [1, 1, 1])
        self.g.enemies = [hostile(self.g)]
        self.play(4)
        self.assertEqual(self.volumes(), [1, 1, 1])        # Not at once.
        self.play(4)
        self.assertEqual(self.volumes(), [1, 1, 0])
        self.play(7)
        self.assertEqual(self.volumes(), [1, 0, 0])
        self.g.enemies = []
        self.play(8)
        self.assertEqual(self.a.scene, 'explore')

    def test_damaged_ship_raises_the_stakes(self):
        self.g.enemies = [hostile(self.g)]
        self.play(2)
        self.assertEqual(self.m.intensity, 1)
        self.g.player.hull = self.g.player.stats['hull_max'] * .4
        self.play()
        self.assertEqual(self.m.intensity, 2)

    def test_boss_second_layer(self):
        boss = hostile(self.g, boss=True)
        self.g.enemies = [boss]
        self.play(2)
        self.assertEqual((self.m.player.piece, self.volumes()), ('boss', [1, 0]))
        boss.hull = 40
        self.play(2)
        self.assertEqual(self.volumes(), [1, 1])

    def test_music_keeps_the_secret_of_a_cloaked_ship(self):
        self.g.enemies = [hostile(self.g, cloaked=True)]
        self.play(1)
        self.assertEqual(self.a.scene, 'explore')

    # ------------------------------------------------------------------
    def test_crossfade(self):
        self.play(3)
        first = self.m.player
        place = first.piece
        self.g.enemies = [hostile(self.g)]
        self.play(1)
        second = self.m.player
        self.assertIsNot(first, second)
        self.assertEqual((first.piece, second.piece), (place, 'combat'))
        self.assertTrue(0 < first.share < 1 and 0 < second.share < 1)
        began = first.began
        self.a.combat_until = 0
        self.g.enemies = []
        self.play(3)
        self.assertIs(self.m.player, first)                # Turned around, not started again.
        self.assertEqual((first.began, second.piece), (began, ''))
        self.assertFalse(any(c.get_busy() for c in second.channels))

    def test_pause_holds_the_music_softly(self):
        self.g.enemies = [hostile(self.g)]
        self.play(3)
        loud = self.m.player.channels[0].get_volume()
        self.g.open_menu('pause')
        self.play(12)
        self.assertEqual(self.a.scene, 'combat')
        self.assertTrue(0 < self.m.player.channels[0].get_volume() < loud)

    def test_tune_rests_every_second_time(self):
        for piece in ('union', 'helix', 'belt', 'ashfall'):
            self.assertEqual([self.m.levels(piece, r) for r in (0, 1.2, 2.5)], [[1, True], [1, False], [1, True]])
        self.assertEqual(self.m.levels('title', 1.5), [1])

    # ------------------------------------------------------------------
    def test_missing_files(self):
        folder = Path(self.tmp.name) / 'assets' / 'music'
        folder.mkdir(parents=True)
        shutil.copytree(self.a.asset_dir, folder.parent / 'audio')
        for name in ('combat_1', 'combat_2', 'combat_3'):
            shutil.copytree(self.m.library.folder / name, folder / name)
        (folder / 'combat_2' / '05.ogg').write_bytes(b'not music')
        (folder / 'combat_3' / '05.ogg').unlink()          # Too short now, so it would run out of step.
        other = AudioEngine(self.g.settings, asset_dir=folder.parent / 'audio')
        self.addCleanup(other.close)
        self.assertIn('missing', other.status)
        self.assertTrue(other.available)
        self.g.enemies = [hostile(self.g) for _ in range(6)]
        for _ in range(3):
            other.update(self.g, 1)
            other.music.library.wait()
        self.assertEqual(other.music.player.piece, 'combat')
        self.assertTrue(other.music.player.channels[0].get_busy())
        self.assertFalse(other.music.player.channels[1].get_busy() or other.music.player.channels[2].get_busy())
        self.g.enemies = []
        other.combat_until = 0
        for _ in range(3):
            other.update(self.g, 1)
            other.music.library.wait()
        self.assertEqual(other.scene, 'explore')           # No file at all: silence, not the wrong music.
        self.assertFalse(any(c.get_busy() for c in self.a.channels[:music.CHANNELS]))

    def test_memory_limit(self):
        library = self.m.library
        for piece in music.PIECES:
            library.request(piece)
            library.wait()
            self.assertIsNotNone(library.request(piece))
            library.tidy([piece])
        used = sum(len(sound.get_raw()) for sound in library.sounds.values())
        self.assertLess(used, music.MEMORY * 1.1)
        self.assertTrue({'combat_1', 'combat_2', 'combat_3', 'boss_1', 'boss_2'} <= set(library.sounds))
        self.assertNotIn('title', library.sounds)

    def test_switched_off_music_is_not_unpacked(self):
        self.g.settings['music_volume'] = 0
        self.play(1)
        self.assertEqual(self.m.library.sounds, {})
        self.assertFalse(any(c.get_busy() for c in self.a.channels[:music.CHANNELS]))
        self.g.settings['music_volume'] = 35
        self.play(1)
        self.assertTrue(self.m.player.piece)

    def test_losing_focus_only_silences(self):
        self.play(3)
        began = self.m.player.began
        self.a.focused = False
        self.play()
        self.assertEqual(self.m.player.channels[0].get_volume(), 0)
        self.a.focused = True
        self.play()
        self.assertEqual(self.m.player.began, began)
        self.assertGreater(self.m.player.channels[0].get_volume(), 0)

    # ------------------------------------------------------------------
    def test_music_player(self):
        self.g.open_menu('audio')
        heard = []
        for _ in range(len(music.PIECES) + 1):
            self.g.step_music_player(1)
            heard.append(self.a.listening)
        self.assertEqual(heard, [*music.PIECES, 'title'])
        self.g.step_music_player(-1)
        self.assertEqual(self.a.listening, 'boss')
        self.play(2)
        self.assertEqual((self.m.player.piece, self.volumes()), ('boss', [1, 1]))      # All of it.
        self.g.draw()
        self.g.step_music_player(0)
        self.assertEqual(self.a.listening, '')
        self.g.step_music_player(-1)
        self.assertEqual(self.a.listening, 'boss')
        self.g.back()
        self.play()
        self.assertEqual(self.a.listening, '')
        self.assertNotEqual(self.m.piece, 'boss')

    def test_random_numbers_untouched(self):
        state = random.getstate()
        self.g.enemies = [hostile(self.g)]
        self.play(2)
        self.assertEqual(state, random.getstate())


if __name__ == '__main__':
    unittest.main()

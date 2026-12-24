"""The music: which piece plays, how its layers follow the game, and the players that fade from one piece to the next.

A piece is one to three layers of the same length. They start together, so a layer can come and go in time with
the others: a tune over its accompaniment, or more of the band as a fight gets harder. tools/make_music.py composes
and renders them.

Each layer is a folder of three-second files in assets/music. SDL_mixer stops the sound, and any drawing that waits
for it, for as long as it unpacks a file: a whole minute of music would be heard as a gap. So a thread reads one
short part at a time and joins them.
"""
from array import array
from dataclasses import dataclass, field
from pathlib import Path
import math
import queue
import threading
from time import monotonic, sleep

import pygame

PIECES = {      # Key: (name in the music player, layers)
    'title': ('Starfall Frontier', ('title',)),
    'union': ('Union space', ('union_bed', 'union_tune')),
    'helix': ('Helix space', ('helix_bed', 'helix_tune')),
    'belt': ('Belt space', ('belt_bed', 'belt_tune')),
    'ashfall': ('The Ashfall', ('ashfall_bed', 'ashfall_tune')),
    'station_union': ('Union station', ('station_union',)),
    'station_helix': ('Helix station', ('station_helix',)),
    'station_belt': ('Belt station', ('station_belt',)),
    'combat': ('Combat', ('combat_1', 'combat_2', 'combat_3')),
    'boss': ('Warlord', ('boss_1', 'boss_2')),
}
MAX_LAYERS = 3
FORMAT = (44100, -16, 2)
OVERLAP = 256                   # Frames that each part shares with the next, and the last with the first.
CHANNELS = 2 * MAX_LAYERS       # Two players: one fades out while the other fades in.
CROSSFADE = 1.8                 # Seconds from one piece to the next.
LAYER_FADE = 1.2                # Seconds for part of the band to join a fight or leave it.
TUNE_FADE = .5                  # A tune comes and goes where the loop starts again, between two phrases.
MEMORY = 72 * 1024 * 1024       # Unpacked music to keep. Whatever plays, and the combat music, always stays.
CALM_AFTER = 6.0                # Seconds before the combat music steps down.
NEAR = 900


def blend(old, new):
    """Fade from the last frames of one part to the same frames at the start of the next."""
    return array('h', ((a * (OVERLAP - i // 2) + b * (i // 2)) // OVERLAP for i, (a, b) in enumerate(zip(old, new))))


class Library:
    """Unpacks layers in the background and forgets those not used for longest."""
    def __init__(self, folder):
        self.folder = Path(folder)
        self.sounds, self.wanted, self.failed = {}, set(), set()
        self.jobs, self.lock, self.thread = queue.Queue(), threading.Lock(), None

    def missing(self):
        return [name for _, files in PIECES.values() for name in files if not any((self.folder / name).glob('*.ogg'))]

    def request(self, piece):
        """The sounds of a piece, or None while they are being read. A layer that cannot be read stays None."""
        files = PIECES[piece][1]
        with self.lock:
            if all(name in self.sounds or name in self.failed for name in files):
                for name in self.sounds.keys() & files:
                    self.sounds[name] = self.sounds.pop(name)          # Used last.
                sounds = [self.sounds.get(name) for name in files]
                longest = max((sound.get_length() for sound in sounds if sound), default=0)
                return [sound if sound and sound.get_length() == longest else None for sound in sounds]      # In step, or not at all.
            for name in files:
                if name not in self.sounds and name not in self.wanted and name not in self.failed:
                    self.wanted.add(name)
                    self.jobs.put(name)
        if self.thread is None:
            self.thread = threading.Thread(target=self.work, name='music', daemon=True)
            self.thread.start()
        return None

    def work(self):
        while True:
            name = self.jobs.get()
            try:
                sound = self.unpack(name)
            except Exception:                  # Damaged files, no memory: go on without it. wait() needs this thread alive.
                sound = None
            with self.lock:
                if sound is not None and name in self.wanted:
                    self.sounds[name] = sound
                elif name in self.wanted:
                    self.failed.add(name)
                self.wanted.discard(name)
            self.jobs.task_done()

    def unpack(self, name):
        """Read the parts of a layer and join them, also the last to the first. None if it is no longer wanted."""
        whole, shared = array('h'), OVERLAP * 2
        for path in sorted((self.folder / name).glob('*.ogg')):
            if name not in self.wanted:
                return None
            part = array('h', pygame.mixer.Sound(str(path)).get_raw())
            if whole:
                whole[-shared:] = blend(whole[-shared:], part)
                del part[:shared]
            whole.extend(part)
            sleep(.008)                 # Let the sound and the game have their turn.
        if len(whole) <= 2 * shared:
            return None
        whole[:shared] = blend(whole[-shared:], whole)
        return pygame.mixer.Sound(buffer=memoryview(whole)[:-shared])

    def tidy(self, playing):
        """Forget the layers used least recently until the rest fits."""
        keep = {name for piece in (*playing, 'combat') if piece for name in PIECES[piece][1]}
        with self.lock:
            size = {name: sound.get_length() * FORMAT[0] * 4 for name, sound in self.sounds.items()}
            for name in list(self.sounds):
                if sum(size.values()) <= MEMORY:
                    break
                if name not in keep:
                    del self.sounds[name], size[name]

    def wait(self):
        """Until nothing is being read. The mixer must not close before that."""
        self.jobs.join()

    def drop(self):
        with self.lock:
            self.wanted.clear()          # What is still queued will be skipped.
        self.wait()
        self.sounds.clear()
        self.failed.clear()


@dataclass
class Player:
    """One piece on up to three channels."""
    channels: list
    piece: str = ''
    began: float = 0.0
    length: float = 1.0
    volumes: list = field(default_factory=list)      # Of the layers.
    share: float = 0.0                               # Of this player in the crossfade.

    def start(self, piece, sounds, levels):
        self.stop()
        self.piece, self.length = piece, max([1.0, *(sound.get_length() for sound in sounds if sound)])
        self.volumes = [float(level) for level in levels]
        for _ in range(3):              # If something held us up between two layers, they may be out of step: once more.
            self.began = monotonic()
            for channel, sound in zip(self.channels, sounds):
                if sound:
                    channel.set_volume(0)
                    channel.play(sound, loops=-1)
            if monotonic() - self.began < .001:
                break

    @property
    def rounds(self):
        """How many times the piece has been played, by the clock on the wall: the game's own can run slower."""
        return (monotonic() - self.began + TUNE_FADE / 2) / self.length

    def stop(self):
        for channel in self.channels:
            channel.stop()
        self.piece, self.volumes, self.share = '', [], 0.0

    def update(self, dt, levels, level):
        step = dt / (LAYER_FADE if self.piece in ('combat', 'boss') else TUNE_FADE)
        for i, target in enumerate(levels):
            self.volumes[i] += max(-step, min(step, target - self.volumes[i]))
        for channel, volume in zip(self.channels, self.volumes):
            channel.set_volume(level * volume * math.sin(self.share * math.pi / 2))


class Music:
    def __init__(self, folder):
        self.library = Library(folder)
        self.players = []
        self.current = 0
        self.piece = None               # What should play.
        self.intensity, self.calm = 1, 0.0
        self.weak_boss = False

    def attach(self, channels):
        self.players = [Player(channels[:MAX_LAYERS]), Player(channels[MAX_LAYERS:])]
        self.piece = None

    @property
    def player(self):
        return self.players[self.current]

    def silence(self):
        for player in self.players:
            player.stop()
        self.piece = None
        self.intensity, self.calm, self.weak_boss = 1, 0.0, False

    # ------------------------------------------------------------------
    # What the layers do
    # ------------------------------------------------------------------
    def feel(self, dt, hostiles, player):
        """How hard the fight is, from 1 to 3. It rises at once and falls slowly."""
        danger = sum(2 if getattr(e, 'elite', None) else 1 for e in hostiles)
        if hostiles and player.hull < player.stats['hull_max'] * .5:
            danger += 2
        level = 1 if danger <= 2 else 2 if danger <= 4 else 3
        if level >= self.intensity:
            self.intensity, self.calm = level, 0.0
        else:
            self.calm += dt
            if self.calm >= CALM_AFTER:
                self.intensity, self.calm = self.intensity - 1, 0.0
        self.weak_boss = any(e.boss and e.hull < e.hull_max * .5 for e in hostiles)

    def levels(self, piece, rounds=0.0):
        """How loud each layer should be, 0 or 1."""
        if piece == 'combat':
            return [1, self.intensity >= 2, self.intensity >= 3]
        if piece == 'boss':
            return [1, self.weak_boss]
        # In space the tune rests every second time around, so that a long flight does not wear it out.
        return [1, int(rounds) % 2 == 0][:len(PIECES[piece][1])]

    # ------------------------------------------------------------------
    def update(self, dt, piece, level, everything=False):
        """Fade towards a piece. ``everything`` plays all its layers."""
        self.piece = piece
        if self.player.piece != piece:
            other = self.players[1 - self.current]
            if other.piece == piece:                 # It is still fading out: turn around.
                self.current = 1 - self.current
            elif (sounds := self.library.request(piece)) is not None:
                other.start(piece, sounds, [1] * len(sounds) if everything else self.levels(piece))
                self.current = 1 - self.current
                self.library.tidy([player.piece for player in self.players])
        for i, player in enumerate(self.players):
            if not player.piece:
                continue
            step = dt / CROSSFADE
            player.share = min(1.0, player.share + step) if i == self.current else max(0.0, player.share - step)
            if i != self.current and not player.share:
                player.stop()
                continue
            player.update(dt, [1] * len(player.volumes) if everything else self.levels(player.piece, player.rounds), level)


def space_piece(game):
    """The piece for flight in the current system: by region, then by the faction that runs the area."""
    from ashfall import region_of
    system = game.systems[game.current_system]
    if region_of(system):
        return 'ashfall'
    faction = game.area_faction(system.system_id)
    return faction if faction in PIECES else 'union'


def station_piece(game):
    piece = f'station_{game.station_faction()}'
    return piece if piece in PIECES else 'station_union'


def close_hostiles(game):
    """Those that make a fight. The music does not give away a hostile that is cloaked."""
    return [e for e in game.enemies if e.alive and not getattr(e, 'cloaked', False) and e.pos.distance_to(game.player.pos) < NEAR]

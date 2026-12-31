"""Optional offline audio; never part of saved gameplay state. music.py picks and fades the music."""
from pathlib import Path
import pygame
import music
from interface import WHITE, DIM

VOLUMES = {'master_volume': 70, 'music_volume': 35, 'ambience_volume': 45, 'effects_volume': 75}
EFFECT_FILES = 27
# Channels: the music first, then the loops, then free ones for effects.
AMBIENCE, ENGINE, EXTRACTION = (music.CHANNELS + i for i in range(3))
EFFECTS = EXTRACTION + 1
ALL_CHANNELS = 24
WEAPON_SOUNDS = dict(zip(('pulse_laser','kinetic_cannon','missile_rack','plasma_launcher','railgun','void_lance'), ('laser','cannon','missile','plasma','railgun','void')))

class AudioEngine:
    def __init__(self, settings, enabled=True, asset_dir=None):
        self.settings = settings
        self.enabled = enabled
        self.asset_dir = Path(asset_dir) if asset_dir else Path(__file__).parent/'assets'/'audio'
        self.available = False
        self.focused = True
        self.status = 'Audio disabled for this session.'
        self.sounds = {}
        self.channels = []
        self.clock = 0
        self.last = {}
        self.scene = None
        self.combat_until = 0
        self.music = music.Music(self.asset_dir.parent / 'music')
        self.listening = ''          # A piece chosen in the music player.
        self.loops = {}
        self.retry()

    def retry(self):
        if not self.enabled:
            return
        try:
            self.music.library.drop()
            if pygame.mixer.get_init() != music.FORMAT:
                pygame.mixer.quit()
                pygame.mixer.init(*music.FORMAT, buffer=1024, allowedchanges=0)      # SDL converts it for the device.
            pygame.mixer.set_num_channels(ALL_CHANNELS)
            pygame.mixer.set_reserved(EFFECTS)
            self.channels = [pygame.mixer.Channel(i) for i in range(ALL_CHANNELS)]
            self.music.attach(self.channels[:music.CHANNELS])
            self.sounds = {}
            for path in self.asset_dir.glob('*.wav'):
                try:
                    self.sounds[path.stem] = pygame.mixer.Sound(str(path))
                except (pygame.error, OSError):
                    pass
            self.available = bool(self.sounds)
            complete = len(self.sounds) == EFFECT_FILES and not self.music.library.missing()
            self.status = 'Audio ready.' if complete else 'Some audio assets are missing; available sounds will play.'
            self.reset()
        except (pygame.error, OSError):
            self.available = False
            self.status = 'Audio unavailable. Check desktop output, then Retry audio.'

    def gain(self, bus):
        if self.settings.get('audio_muted') or (not self.focused and self.settings.get('mute_unfocused', True)):
            return 0
        return self.settings.get('master_volume',70)/100 * self.settings.get(bus+'_volume',VOLUMES.get(bus+'_volume',75))/100

    def reset(self):
        if pygame.mixer.get_init():
            for channel in self.channels:
                channel.stop()
            self.music.silence()
        self.scene = None
        self.loops.clear()
        self.last.clear()
        self.combat_until = 0

    def play(self, name, position=None, listener=None):
        if not self.available or name not in self.sounds or not self.gain('effects'):
            return False
        interval = 3 if name == 'alarm' else .08
        if self.clock-self.last.get(name,-100) < interval:
            return False
        pan, attenuation = 0, 1
        if position is not None and listener is not None:
            delta = position-listener
            attenuation = max(0, 1-delta.length()/1200)
            pan = max(-1, min(1, delta.x/700))
        if not attenuation:
            return False
        channel = next((c for c in self.channels[EFFECTS:] if not c.get_busy()), None)
        if channel is None:
            return False
        volume = .45*self.gain('effects')*attenuation
        channel.set_volume(volume*(1-max(0,pan)), volume*(1+min(0,pan)))
        channel.play(self.sounds[name])
        self.last[name] = self.clock
        return True

    def loop(self, slot, name, volume):
        channel = self.channels[slot]
        if not name or not volume or name not in self.sounds:
            channel.stop()
            self.loops.pop(slot,None)
            return
        if self.loops.get(slot) != name or not channel.get_busy():
            channel.play(self.sounds[name], loops=-1)
            self.loops[slot] = name
        channel.set_volume(volume)

    def update(self, game, dt):
        self.clock += dt
        if not self.available:
            return
        try:
            flight = game.state == 'flight' and not game.show_map and game.player.hull > 0
            self.play_music(game, dt, flight)
            hazard = game.systems[game.current_system].hazard.lower()
            ambient = 'station' if game.docked else 'nebula' if 'nebula' in hazard else 'signal' if 'ancient' in hazard or 'gravity' in hazard else 'space'
            self.loop(AMBIENCE, 'ambient_'+ambient, self.gain('ambience')*.4)
            speed = min(1,game.player.vel.length()/250) if flight else 0
            self.loop(ENGINE, 'engine', self.gain('ambience')*.4*speed)
            target = game.extraction_target if flight else None
            name = ('salvage' if target.resource_kind == 'salvage' else 'mining') if target else None
            self.loop(EXTRACTION, name, self.gain('effects')*.35)
            if not self.gain('effects'):
                for c in self.channels[EFFECTS:]:
                    c.stop()
            if flight and game.player.hull < game.player.stats['hull_max']*.25:
                self.play('alarm')
        except pygame.error:
            self.available = False
            self.status = 'Audio disconnected. Check desktop output, then Retry audio.'

    def play_music(self, game, dt, flight):
        """The scene decides the piece. A pause or a map holds the scene and plays it more softly."""
        if game.state != 'audio':
            self.listening = ''
        if flight:
            hostiles = music.close_hostiles(game)
            if hostiles:
                self.combat_until = self.clock + 5
            self.music.feel(dt, hostiles, game.player)
        if game.state in ('main_menu', 'epilogue'):
            self.scene = 'title'
        elif game.docked:
            self.scene = 'station'
        elif flight:
            self.scene = 'boss' if any(e.boss for e in hostiles) else 'combat' if self.clock < self.combat_until else 'explore'
        elif self.scene not in ('boss', 'combat', 'explore'):
            self.scene = 'explore' if game.session_active else 'title'
        else:
            self.combat_until += dt
        piece = self.listening or {'station': music.station_piece, 'explore': music.space_piece}.get(self.scene, lambda _: self.scene)(game)
        full = flight or game.docked or self.listening or self.scene == 'title'
        level = self.gain('music')*.6*(1 if full else .6)
        if not level and self.focused:
            self.music.silence()          # Switched off: nothing to unpack.
            return
        self.music.update(dt, piece, level, bool(self.listening))
        if flight:
            self.music.library.request('combat')          # Ready before the first shot.

    def close(self):
        self.reset()
        self.music.library.drop()

class AudioMixin:
    def play_sound(self, name, position=None):
        self.caption_sound(name, position)
        audio = getattr(self, 'audio', None)
        if audio:
            try:
                audio.play(name, position, self.player.pos)
            except pygame.error:
                audio.available = False
                audio.status = 'Audio disconnected. Retry audio from Settings.'

    def audio_setting(self, key, delta=None):
        self.settings[key] = not self.settings[key] if delta is None else max(0,min(100,self.settings[key]+delta))
        if delta is None:
            self.audio.reset()
        self.persist_preferences()

    def menu_audio(self):
        self.page_panel('Sound / atmosphere', self.audio.status)
        for i,(key,default) in enumerate(VOLUMES.items()):
            y = 150+i*65
            self.text(key.replace('_volume','').title(), 240,y+10,300,WHITE)
            self.text(str(self.settings[key])+'%',580,y+10,120,WHITE)
            self.button((730,y,90,46),'-',lambda k=key:self.audio_setting(k,-10))
            self.button((835,y,90,46),'+',lambda k=key:self.audio_setting(k,10))
        self.button((225,425,400,48),'Mute: '+('On' if self.settings['audio_muted'] else 'Off'),lambda:self.audio_setting('audio_muted'))
        self.button((645,425,410,48),'Mute when unfocused: '+('On' if self.settings['mute_unfocused'] else 'Off'),lambda:self.audio_setting('mute_unfocused'))
        self.button((225,490,400,48),'Test sound',lambda:self.play_sound('reward'))
        self.button((645,490,410,48),'Retry audio',self.audio.retry)
        self.text('Uses your desktop audio output. All sound cues also have visual feedback.',225,549,830,DIM,self.small,2)
        self.button((76,604,210,44),'Back',lambda:self.open_menu('settings'))
        chosen = self.audio.listening
        self.button((645,604,60,44),'<',lambda:self.step_music_player(-1))
        self.button((715,604,410,44),'Listen: '+music.PIECES[chosen][0] if chosen else 'Listen to the music',lambda:self.step_music_player(0 if chosen else 1),accent=bool(chosen))
        self.button((1135,604,60,44),'>',lambda:self.step_music_player(1))

    def step_music_player(self, step):
        """Play the next or previous piece while this screen is open; 0 returns to the music of the moment."""
        order = list(music.PIECES)
        now = order.index(self.audio.listening) if self.audio.listening else -1 if step > 0 else 0
        self.audio.listening = order[(now + step) % len(order)] if step else ''

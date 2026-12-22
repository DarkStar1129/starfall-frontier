"""Accessibility: the settings page, high contrast, reduced flashing, sound captions and toggle fire.

Everything here is a preference (settings.json), never campaign data:

* text_scale, color_palette   text size and the palettes in palette.py;
* high_contrast               near-black panels, brighter secondary text and outlines, a dimmer sky;
* reduce_flashes              explosions without the bright flash, steady lights and engines;
* captions                    combat sounds named on screen with the direction they came from;
* notice_time                 how long messages stay, as a multiple;
* toggle_fire                 press Fire once to start and again to stop;
* game_speed                  flight in slow motion.
"""
from __future__ import annotations

import pygame

from audio_system import WEAPON_SOUNDS
from interface import CYAN, DIM, PANEL, RED, WHITE
from palette import PALETTE_HELP, PALETTE_NAMES, PALETTE_ORDER
from rendering import draw

TEXT_SCALES = (1.0, 1.15, 1.3)
NOTICE_TIMES = (1.0, 1.5, 2.0)
GAME_SPEEDS = (1.0, 0.85, 0.7, 0.5)
# Neutral colors by module. They are mutable pygame.Color objects, recolored in place like the palettes.
NEUTRALS = {
    False: {'interface': {'BG': (8, 14, 24), 'PANEL': (16, 26, 41), 'CARD': (24, 38, 57), 'EDGE': (56, 79, 104),
                          'DIM': (163, 182, 201), 'DISABLED': (112, 134, 158)},
            'game_data': {'PANEL': (13, 20, 34), 'DIM': (145, 160, 184)}},
    True: {'interface': {'BG': (0, 0, 0), 'PANEL': (0, 0, 0), 'CARD': (12, 18, 28), 'EDGE': (150, 175, 200),
                         'DIM': (225, 233, 242), 'DISABLED': (150, 165, 180)},
           'game_data': {'PANEL': (0, 0, 0), 'DIM': (225, 233, 242)}},
}
SKY_DIM = 110    # of 255: how much of the backdrop is kept in high contrast

CAPTION_SECONDS = 2.0
CAPTION_LINES = 3
CAPTION_RANGE = 1100
CAPTION_RECT = pygame.Rect(546, 564, 388, 78)
WEAPON_CAPTION = 'Weapons fire'
CAPTIONS = {'boss_charge': 'Boss charging a shot', 'explosion': 'Explosion', 'hull_hit': 'Hull hit',
            'shield_hit': 'Shield hit', 'alarm': 'Hull alarm', 'hazard': 'Hazard warning'}
URGENT = {'Boss charging a shot', 'Hull hit', 'Hull alarm', 'Hazard warning'}


def apply_contrast(high):
    """Recolor panels, outlines and secondary text in place."""
    import game_data
    import interface
    modules = {'interface': interface, 'game_data': game_data}
    for module, colors in NEUTRALS[bool(high)].items():
        for name, rgb in colors.items():
            getattr(modules[module], name).update(*rgb)


def direction_word(delta):
    """'left', 'upper right' ... for a screen offset; '' when it is on top of the ship."""
    if delta.length() < 60:
        return ''
    angle = delta.angle_to(pygame.Vector2(1, 0)) % 360
    return ('right', 'upper right', 'above', 'upper left', 'left', 'lower left', 'below', 'lower right')[
        round(angle / 45) % 8]


class AccessibilityMixin:
    def setup_accessibility(self):
        self.captions = []              # [text, direction, seconds left], newest first
        self.fire_latched = False
        self.fire_was_pressed = False
        self.apply_accessibility()

    def apply_accessibility(self):
        """Make the drawing code follow the settings. Safe to call at any time."""
        import visual_fx
        apply_contrast(self.settings['high_contrast'])
        visual_fx.set_reduced_flashes(self.settings['reduce_flashes'])

    # ------------------------------------------------------------------
    # Fire and speed
    # ------------------------------------------------------------------
    def fire_active(self, pressed):
        """Whether the ship should fire, given the raw input. Menus and clicks on the HUD stop firing."""
        suppressed = self.suppress_fire
        if not pressed:
            self.suppress_fire = False
        if not self.settings['toggle_fire']:
            self.fire_latched = False
            return pressed and not suppressed
        if suppressed:
            self.fire_latched = False
        elif pressed and not self.fire_was_pressed:
            self.fire_latched = not self.fire_latched
        self.fire_was_pressed = pressed
        return self.fire_latched

    def paced(self, dt):
        """Real seconds to game seconds: slow motion applies to flight, not to menus."""
        return dt * self.settings['game_speed'] if self.state == 'flight' and not self.show_map else dt

    # ------------------------------------------------------------------
    # Captions
    # ------------------------------------------------------------------
    def caption_sound(self, name, position=None):
        if not self.settings['captions'] or self.state != 'flight':
            return
        delta = pygame.Vector2(position) - self.player.pos if position is not None else pygame.Vector2()
        if delta.length() > CAPTION_RANGE:
            return
        direction = direction_word(delta)
        text = CAPTIONS.get(name)
        if text is None:
            # Your own shots start at the ship, so they have no direction and need no caption.
            if not direction or name not in set(WEAPON_SOUNDS.values()) | {'laser'}:
                return
            text = WEAPON_CAPTION
        self.captions = [c for c in self.captions if (c[0], c[1]) != (text, direction)]
        self.captions.insert(0, [text, direction, CAPTION_SECONDS * self.settings['notice_time']])
        # Keep warnings on screen when a busy fight makes more noise than fits.
        self.captions.sort(key=lambda c: c[0] not in URGENT)
        del self.captions[CAPTION_LINES:]

    def tick_captions(self, dt):
        if self.state == 'flight' and 0 < self.player.hull < self.player.stats['hull_max'] * .25:
            self.caption_sound('alarm')
        for caption in self.captions:
            caption[2] -= dt
        self.captions = [c for c in self.captions if c[2] > 0] if self.settings['captions'] else []

    def draw_captions(self):
        if not self.captions:
            return
        step = self.small.get_linesize()
        rect = pygame.Rect(CAPTION_RECT.x, CAPTION_RECT.bottom - len(self.captions) * step - 6,
                           CAPTION_RECT.w, len(self.captions) * step + 6)
        draw.rect(self.screen, PANEL, rect, border_radius=6)
        for i, (text, direction, _) in enumerate(self.captions):
            self.text(f'[{text}{", " + direction if direction else ""}]', rect.x + 10, rect.y + 3 + i * step,
                      rect.w - 20, RED if text in URGENT else WHITE, self.small)

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def accessibility_rows(self):
        """(label, action, description) for each setting."""
        s = self.settings

        def switch(key):
            return 'On' if s[key] else 'Off'
        return [
            (f'Text size: {round(s["text_scale"] * 100)}%', lambda: self.setting('text_scale', list(TEXT_SCALES)),
             'Menus, notices and the flight display.'),
            ('Colors: ' + PALETTE_NAMES[s['color_palette']], lambda: self.setting('color_palette', list(PALETTE_ORDER)),
             PALETTE_HELP[s['color_palette']]),
            ('High contrast: ' + switch('high_contrast'), lambda: self.setting('high_contrast', [False, True]),
             'Black panels, brighter text and outlines, and a dimmer sky.'),
            ('Reduce flashing: ' + switch('reduce_flashes'), lambda: self.setting('reduce_flashes', [False, True]),
             'Softer explosions and hits; steady engines and lights. Boss charge warnings stay.'),
            ('Sound captions: ' + switch('captions'), lambda: self.setting('captions', [False, True]),
             'Names combat sounds in flight and where they come from.'),
            (f'Messages stay: {s["notice_time"]:g}x', lambda: self.setting('notice_time', list(NOTICE_TIMES)),
             'How long notices and captions stay on screen.'),
            ('Fire: ' + ('Press to start / stop' if s['toggle_fire'] else 'Hold'),
             lambda: self.setting('toggle_fire', [False, True]),
             'Hold Fire, or press it once to keep firing. Opening a menu always stops it.'),
            (f'Flight speed: {round(s["game_speed"] * 100)}%', lambda: self.setting('game_speed', list(GAME_SPEEDS)),
             'Slows everything in flight, for more time to react. Rewards are unchanged.'),
        ]

    def menu_accessibility(self):
        self.page_panel('Accessibility', 'Changes apply at once and are remembered for every campaign.')
        for i, (label, action, description) in enumerate(self.accessibility_rows()):
            y = 128 + i * 58
            self.button((76, y, 440, 48), label, action)
            colors = label.startswith('Colors')
            self.text(description, 534, y + 2, 500 if colors else 660, DIM, self.small, 2)
            if colors:
                self.draw_palette_swatches(1046, y)
        self.button((76, 604, 210, 44), 'Back', self.back)
        self.text('Key bindings and controller options are in Settings.', 310, 616, 870, CYAN, self.small)

"""Resolution selection, transactional display previews, and startup recovery."""
import math
import time

import pygame
from preferences import DEFAULT_SETTINGS
from rendering import draw, QUALITY_LABELS
from interface import CARD, WHITE, DIM, CYAN, YELLOW

PRESETS = ((800,450), (960,540), (1024,768), (1152,648), (1280,720),
           (1280,800), (1280,1024), (1366,768), (1600,900), (1920,1080),
           (1920,1200), (2560,1080), (2560,1440), (2560,1600),
           (3440,1440), (3840,2160))
VIDEO_KEYS = ('fullscreen', 'window_size', 'fullscreen_size')
PREVIEW_SECONDS = 15
LARGE_SCREEN = 2400


def valid_size(value, native=False):
    return (isinstance(value, (list, tuple)) and len(value) == 2
            and all(type(n) is int for n in value)
            and ((native and tuple(value) == (0,0))
                 or (320 <= value[0] <= 7680 and 180 <= value[1] <= 4320)))


def size_label(size):
    return 'Desktop / native' if tuple(size) == (0,0) else f'{size[0]} x {size[1]}'


def display_values(settings):
    return {key: list(settings[key]) if key != 'fullscreen' else settings[key] for key in VIDEO_KEYS}


class VideoMixin:
    def desktop_size(self):
        sizes = pygame.display.get_desktop_sizes()
        return tuple(sizes[0]) if sizes else (1280,720)

    def first_window_size(self):
        """The window of a first start: larger on a 1440p or 4K screen, where the usual one would look tiny."""
        width, height = self.desktop_size()
        if width < LARGE_SCREEN:
            return list(DEFAULT_SETTINGS['window_size'])
        fitting = [s for s in PRESETS if s[0] * 9 == s[1] * 16 and s[0] <= width * .7 and s[1] <= height * .7]
        return list(max(fitting, default=DEFAULT_SETTINGS['window_size']))

    def fit_window(self, size):
        desktop = self.desktop_size()
        if size[0] <= desktop[0] and size[1] <= desktop[1]:
            return tuple(size)
        scale = min(max(320, desktop[0]-80)/size[0], max(180, desktop[1]-100)/size[1], 1)
        return (max(320, int(size[0]*scale)), max(180, int(size[1]*scale)))

    def fullscreen_modes(self):
        try:
            modes = pygame.display.list_modes(0, pygame.FULLSCREEN, 0)
        except pygame.error:
            modes = []
        if modes == -1:
            modes = list(PRESETS) + [self.desktop_size()]
        return sorted({tuple(size) for size in (modes or []) if valid_size(size)}, key=lambda size:(size[0]*size[1], size))

    def create_display(self, values):
        size = values['fullscreen_size'] if values['fullscreen'] else values['window_size']
        return pygame.display.set_mode(size, pygame.FULLSCREEN if values['fullscreen'] else pygame.RESIZABLE)

    def initialize_video(self, window_size=None, safe_video=False):
        if safe_video:
            self.settings["graphics_quality"] = "performance"
        self.video_pending = None
        self.video_page = 0
        self.video_draft = display_values(self.settings)
        self.video_status = ''
        self.video_return = 'settings'
        values = display_values(self.settings)
        if safe_video or window_size:
            values['fullscreen'] = False
            values['window_size'] = list((960,540) if safe_video else window_size)
        values['window_size'] = list(self.fit_window(values['window_size']))
        warning = ''
        if values['fullscreen'] and tuple(values['fullscreen_size']) != (0,0) and tuple(values['fullscreen_size']) not in self.fullscreen_modes():
            values['fullscreen'] = False
            warning = 'Saved fullscreen resolution is unavailable. Using a window; open Settings > Video.'
        try:
            self.window = self.create_display(values)
        except pygame.error:
            values['fullscreen'] = False
            values['window_size'] = list(self.fit_window((960,540)))
            self.window = self.create_display(values)
            warning = 'Saved display mode failed. Using a safe window; open Settings > Video.'
        if not values['fullscreen']:
            values['window_size'] = list(self.window.get_size())
        self.settings.update(values)
        # Nothing is written during startup: overrides and recovery are reversible.
        return warning

    def open_video(self):
        self.video_return = self.state
        self.video_draft = display_values(self.settings)
        self.video_page = 0
        self.video_status = ''
        self.open_menu('video')

    def video_choices(self):
        if self.video_draft['fullscreen']:
            return [(0,0)] + self.fullscreen_modes()
        desktop = self.desktop_size()
        sizes = [s for s in PRESETS if s[0] <= desktop[0] and s[1] <= desktop[1]]
        sizes += [tuple(self.settings['window_size']), self.fit_window((960,540))]
        return sorted({s for s in sizes if valid_size(s)}, key=lambda s:(s[0]*s[1],s))

    def choose_video_mode(self, fullscreen):
        self.video_draft['fullscreen'] = fullscreen
        self.video_page = 0
        self.video_status = ''
        self.ui_state = None

    def choose_resolution(self, size):
        key = 'fullscreen_size' if self.video_draft['fullscreen'] else 'window_size'
        self.video_draft[key] = list(size)
        self.video_status = ''
        self.ui_state = None

    def change_video_page(self, amount):
        self.video_page = max(0, min(self.video_page+amount, (len(self.video_choices())-1)//6))
        self.ui_state = None

    def begin_video_preview(self, values=None):
        if self.video_pending:
            return False
        values = display_values(values or self.video_draft)
        if type(values['fullscreen']) is not bool or not valid_size(values['window_size']) or not valid_size(values['fullscreen_size'], native=True):
            self.video_status = 'Invalid resolution.'
            return False
        if values['fullscreen'] and tuple(values['fullscreen_size']) != (0,0) and tuple(values['fullscreen_size']) not in self.fullscreen_modes():
            self.video_status = 'Fullscreen mode is not reported by this display. Choose Desktop / native.'
            return False
        previous = display_values(self.settings)
        if not previous['fullscreen']:
            previous['window_size'] = list(self.window.get_size())
        if values == previous:
            self.video_status = 'This display setting is already active.'
            return False
        self.preference_delay = 0
        self.video_pending = dict(previous=previous, return_state=self.state,
                                  deadline=0, requested=values)
        try:
            self.window = self.create_display(values)
        except pygame.error as exc:
            self.revert_video(f'Display change failed: {exc}')
            return False
        if not values['fullscreen']:
            values['window_size'] = list(self.window.get_size())
        self.settings.update(values)
        self.video_pending['deadline'] = time.monotonic() + PREVIEW_SECONDS
        self.open_menu('video_confirm')
        return True

    def keep_video(self):
        if not self.video_pending:
            return
        if time.monotonic() >= self.video_pending['deadline']:
            self.revert_video('Display preview timed out. Previous settings restored.')
            return
        previous_state = self.video_pending['return_state']
        if not self.settings['fullscreen']:
            self.settings['window_size'] = list(self.window.get_size())
        self.video_pending = None
        self.video_draft = display_values(self.settings)
        saved = self.persist_preferences()
        self.video_status = 'Display settings saved.' if saved else 'Display active for this session; settings could not be saved.'
        self.open_menu(previous_state)

    def revert_video(self, message='Previous display settings restored.'):
        if not self.video_pending:
            return
        pending = self.video_pending
        previous = pending['previous']
        try:
            self.window = self.create_display(previous)
        except pygame.error:
            previous['fullscreen'] = False
            previous['window_size'] = list(self.fit_window((960,540)))
            self.window = self.create_display(previous)
            message = 'Previous mode is unavailable. Recovered to a safe window.'
        if not previous['fullscreen']:
            previous['window_size'] = list(self.window.get_size())
        self.settings.update(previous)
        self.video_pending = None
        self.video_draft = display_values(self.settings)
        self.preference_delay = 0
        self.video_status = message
        self.open_menu(pending['return_state'])
        self.notify(message, 5, YELLOW)

    def tick_video(self):
        if self.video_pending and time.monotonic() >= self.video_pending['deadline']:
            self.revert_video('Display preview timed out. Previous settings restored.')

    def route_video_preview_event(self, event):
        if not self.video_pending:
            return False
        self.tick_video()
        if not self.video_pending:
            return True
        if event.type == pygame.QUIT:
            self.revert_video()
            self.request_quit()
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_F11):
                self.revert_video()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and not getattr(event, 'repeat', False):
                self.keep_video()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.draw_interface()
            pos = self.window_to_game(event.pos)
            for button in self.ui_buttons:
                if button['enabled'] and button['rect'].collidepoint(pos):
                    button['action']()
                    break
        # No flight keys, resize persistence, quickload or other menus behind the preview.
        return True

    def toggle_fullscreen(self):
        if self.video_pending:
            self.revert_video()
            return
        values = display_values(self.settings)
        if not values['fullscreen']:
            values['window_size'] = list(self.window.get_size())
        values['fullscreen'] = not values['fullscreen']
        if values['fullscreen'] and tuple(values['fullscreen_size']) not in [(0,0)] + self.fullscreen_modes():
            values['fullscreen_size'] = [0,0]
        self.begin_video_preview(values)

    def cycle_graphics_quality(self):
        modes = tuple(QUALITY_LABELS)
        current = self.settings['graphics_quality']
        self.settings['graphics_quality'] = modes[(modes.index(current)+1) % len(modes)]
        self.prepare_renderer()
        self.persist_preferences()
        self.ui_state = None

    def menu_video(self):
        actual = size_label(self.window.get_size())
        self.page_panel('Video settings', f'Current: {actual} | Desktop: {size_label(self.desktop_size())} | Choose a mode and resolution, then Apply.')
        for i, (label, fullscreen) in enumerate((('Windowed',False), ('Fullscreen',True))):
            self.button((76+i*572, 137, 550, 48), label, lambda f=fullscreen:self.choose_video_mode(f), accent=self.video_draft['fullscreen']==fullscreen)
        key = 'fullscreen_size' if self.video_draft['fullscreen'] else 'window_size'
        self.text('Selected: ' + size_label(self.video_draft[key]), 76, 204, 1120, CYAN)
        choices = self.video_choices()
        self.video_page = max(0, min(self.video_page, (len(choices)-1)//6))
        for i, size in enumerate(choices[self.video_page*6:self.video_page*6+6]):
            self.button((76+(i%2)*572, 249+(i//2)*70, 550, 56), size_label(size),
                        lambda s=size:self.choose_resolution(s), accent=list(size)==self.video_draft[key])
        count = max(1, math.ceil(len(choices)/6))
        self.button((76, 468, 200, 42), 'Previous', lambda:self.change_video_page(-1), enabled=self.video_page>0)
        self.text(f'Page {self.video_page+1} / {count}', 302, 477, 390, DIM, self.small)
        self.button((998, 468, 200, 42), 'Next page', lambda:self.change_video_page(1), enabled=self.video_page<count-1)
        self.button((530, 197, 668, 40), 'Graphics: ' + QUALITY_LABELS[self.settings['graphics_quality']],
                    self.cycle_graphics_quality, help_text='Click to cycle quality. Native uses display resolution up to 4K; lower modes reduce rendering cost.')
        self.text(self.video_status or f'Rendering: {self.screen.get_width()} x {self.screen.get_height()}. Same view and controls at every resolution. Display changes revert after 15 seconds.', 76, 531, 1120, DIM, self.small, 2)
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        self.button((304, 604, 430, 44), 'Safe window: 960 x 540', lambda:self.begin_video_preview(dict(fullscreen=False, window_size=list(self.fit_window((960,540))), fullscreen_size=[0,0])))
        self.button((752, 604, 446, 44), 'Apply display settings', self.begin_video_preview, accent=True)

    def menu_video_confirm(self):
        if not self.video_pending:
            self.open_menu('video')
            return
        remaining = max(0, math.ceil(self.video_pending['deadline']-time.monotonic()))
        self.page_panel('Keep these display settings?', f'Automatically reverting in {remaining} seconds. Enter keeps; Esc or F11 reverts.')
        draw.rect(self.screen, CARD, (150,175,980,340), border_radius=12)
        self.text('Fullscreen' if self.settings['fullscreen'] else 'Windowed', 184, 200, 910, CYAN, self.big)
        self.text('Active output: ' + size_label(self.window.get_size()), 184, 270, 910, WHITE, self.big)
        self.text('Check that you can see this entire panel and reach both buttons. Your game is paused while you check.', 184, 350, 910, DIM, self.font, 3)
        self.button((150, 553, 474, 65), 'Revert [Esc]', self.revert_video)
        self.button((656, 553, 474, 65), 'Keep [Enter]', self.keep_video, accent=True)

"""New Game+: after the Warden of Axiom falls, start the sector again, harder, keeping your
boss trophies (and their equipment) and one hull of your choice.

Each New Game+ adds one to the campaign's ``cycle`` (saved in ``campaign``). Every cycle makes
hostiles tougher and harder-hitting and raises mission pay; everything else starts fresh:
credits, research, cargo, reputation, contracts, discoveries and statistics. Difficulty and
ironman carry over. Achievements are profile-wide and are never reset.
"""
from __future__ import annotations

import pygame

from boss_gear import earned_modules
from warlord_data import rematch_modules
from campaign_mode import MAX_CYCLE
from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from rendering import draw

UNLOCK_BOSS = 'warden_axiom'
# Per cycle: hostile hull and shields, hostile damage, hostile score, and mission credits.
HULL_STEP, DAMAGE_STEP, SCORE_STEP, PAY_STEP = 0.40, 0.20, 0.50, 0.25
HULLS_PER_PAGE = 6


def cycle_label(cycle):
    return f'NG+{cycle}' if cycle > 0 else ''


class NewGamePlusMixin:
    # ------------------------------------------------------------------
    # Effects of the current cycle
    # ------------------------------------------------------------------
    def ng_cycle(self):
        return self.campaign.get('cycle', 0)

    def ng_hostile_damage(self):
        return 1 + DAMAGE_STEP * self.ng_cycle()

    def ng_pay_bonus(self):
        return PAY_STEP * self.ng_cycle()

    def scale_hostile(self, enemy):
        """Toughen a newly made hostile for this cycle. Saved hostiles keep their values, so
        this runs once, when a hostile first appears."""
        cycle = self.ng_cycle()
        if cycle <= 0:
            return enemy
        toughness = 1 + HULL_STEP * cycle
        enemy.hull_max *= toughness
        enemy.hull = enemy.hull_max
        enemy.shield_max *= toughness
        enemy.shield = enemy.shield_max
        enemy.score = int(enemy.score * (1 + SCORE_STEP * cycle))
        return enemy

    # ------------------------------------------------------------------
    # Unlocking and starting
    # ------------------------------------------------------------------
    def new_game_plus_unlocked(self):
        return self.session_active and self.trophies.get(UNLOCK_BOSS, 0) >= 1 and self.ng_cycle() < MAX_CYCLE

    def announce_new_game_plus(self):
        if self.trophies.get(UNLOCK_BOSS, 0) == 1:
            self.notify('New Game+ unlocked: Pause > New Game+ restarts the sector, harder, with your trophies '
                        'and one hull.', 8, CYAN)

    def open_new_game_plus(self):
        if not self.new_game_plus_unlocked():
            self.notify('New Game+ unlocks when you defeat the Warden of Axiom.', 4, DIM)
            return
        hulls = self.ng_hull_choices()
        self.ng_hull = self.player.ship_id if self.player.ship_id in hulls else hulls[0]
        self.ng_page = hulls.index(self.ng_hull) // HULLS_PER_PAGE
        self.open_menu('new_game_plus')

    def ng_hull_choices(self):
        ships = self.catalog['ships']
        owned = [sid for sid in ships if sid in self.player.owned_ships]
        return sorted(owned, key=lambda sid: (ships[sid]['price'], sid))

    def request_new_game_plus(self):
        cycle = self.ng_cycle() + 1
        hull = self.catalog['ships'][self.ng_hull]['name']
        body = (f'Start {cycle_label(cycle)} in the {hull}. This campaign ends here; '
                + ('its ironman save becomes the new campaign.' if self.ironman()
                   else 'its save slots are kept, but unsaved progress is lost.'))
        self.ask('Begin New Game+?', body, lambda: self.start_new_game_plus(self.ng_hull))

    def start_new_game_plus(self, hull_id):
        """Replace the session with the next cycle. Returns False if it cannot start."""
        if not self.new_game_plus_unlocked() or hull_id not in self.player.owned_ships or hull_id not in self.catalog['ships']:
            return False
        trophies, wins = dict(self.trophies), dict(self.rematches['wins'])
        pilot = {'xp': self.pilot['xp'], 'skills': dict(self.pilot['skills'])}     # The pilot's experience carries over.
        paint = self.paint
        campaign = dict(self.campaign, cycle=min(MAX_CYCLE, self.ng_cycle() + 1))
        self.new_game(campaign, first_flight=False)
        self.trophies = trophies
        self.rematches['wins'] = wins
        self.pilot = pilot
        self.paint = paint
        self.link_pilot()
        player = self.player
        player.ship_id = hull_id
        player.owned_ships.add(hull_id)
        player.owned_modules |= earned_modules(trophies) | rematch_modules(wins)
        player.recalculate_stats(reset=True)
        self.begin_log(f'{cycle_label(self.ng_cycle())} started')
        self.autosave('New Game+ start')
        self.check_achievements()
        self.notify(f'{cycle_label(self.ng_cycle())}: hostiles are tougher and missions pay more. '
                    'Your trophies are in the equipment bay.', 7, YELLOW)
        return True

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def choose_ng_hull(self, hull_id):
        self.ng_hull = hull_id

    def change_ng_page(self, step):
        pages = max(1, (len(self.ng_hull_choices()) + HULLS_PER_PAGE - 1) // HULLS_PER_PAGE)
        self.ng_page = max(0, min(pages - 1, self.ng_page + step))

    def menu_new_game_plus(self):
        cycle = self.ng_cycle() + 1
        self.page_panel(f'New Game+ ({cycle_label(cycle)})', 'Restart the sector, harder. Choose the hull to keep. Esc returns.')
        hostile = round(HULL_STEP * cycle * 100)
        damage = round(DAMAGE_STEP * cycle * 100)
        pay = round(PAY_STEP * cycle * 100)
        trophies = sum(1 for n in self.trophies.values() if n)
        lines = [(f'Hostiles: +{hostile}% hull and shields, +{damage}% damage. Missions: +{pay}% credits.', WHITE),
                 (f'You keep: the hull below, {trophies} boss trophies and their equipment, '
                  f'{self.difficulty()["name"]} difficulty' + (' and ironman.' if self.ironman() else '.'), GREEN),
                 ('Everything else starts fresh: credits, research, cargo, reputation, contracts and discoveries. '
                  'Achievements stay.', DIM)]
        for i, (line, color) in enumerate(lines):
            self.text(line, 76, 120 + i * 30, 1120, color, self.small)
        hulls = self.ng_hull_choices()
        if self.ng_hull not in hulls:
            self.ng_hull = self.player.ship_id if self.player.ship_id in hulls else hulls[0]
        shown = hulls[self.ng_page * HULLS_PER_PAGE:(self.ng_page + 1) * HULLS_PER_PAGE]
        for i, sid in enumerate(shown):
            hull = self.catalog['ships'][sid]
            column, row = i % 2, i // 2
            rect = pygame.Rect(76 + column * 566, 222 + row * 118, 554, 106)
            chosen = sid == self.ng_hull
            draw.rect(self.screen, CARD, rect, border_radius=8)
            self.button((rect.x + 12, rect.y + 10, 530, 44), ('Keep: ' if chosen else '') + hull['name'],
                        lambda s=sid: self.choose_ng_hull(s), accent=chosen)
            self.text(f"Hull {hull['hull']} | Shield {hull['shield']} | Speed {hull['speed']} | Cargo {hull['cargo']}",
                      rect.x + 14, rect.y + 64, 526, CYAN if chosen else DIM, self.small)
        self.button((76, 604, 170, 44), 'Back', self.back)
        pages = (len(hulls) + HULLS_PER_PAGE - 1) // HULLS_PER_PAGE
        if pages > 1:
            self.button((266, 604, 150, 44), 'Previous', lambda: self.change_ng_page(-1), enabled=self.ng_page > 0)
            self.button((428, 604, 150, 44), 'Next', lambda: self.change_ng_page(1), enabled=self.ng_page < pages - 1)
        self.button((760, 604, 438, 44), f'Begin {cycle_label(cycle)}', self.request_new_game_plus, accent=True)
        if not self.notifications:
            self.text('Save first if you want to return to this campaign.', 600, 660, 600, YELLOW, self.small)

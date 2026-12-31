"""The station menu: every service on one screen, in four groups, with a line on each card that tells how things stand.

A card marked for attention has something you can act on now or could lose: a reward to claim, points to
spend, a freighter under attack. ``station_cards`` decides that and holds all the wording; the rest draws it.
"""
from dataclasses import dataclass
from typing import Callable

import pygame

import ui_style
from interface import CYAN, DIM, EDGE, WHITE, YELLOW
from rendering import draw

GROUPS = ('Your ship', 'Trade', 'People', 'Operations')
CARD_SIZE, COLUMN_STEP, ROW_STEP = (270, 74), 284, 82
LEFT, TOP = 76, 152
LOW_HULL = .6                   # Below this share of what repairs can restore, a repair is marked.
FULL_HOLD = .9
LATE = 2                        # Jumps left before a passenger is marked.


@dataclass
class Card:
    group: int
    icon: str
    name: str
    key: str
    action: Callable
    status: str
    marked: bool = False
    help_text: str = ''


def count(n, one, many=''):
    return f'{n} {one if n == 1 else many or one + "s"}'


class StationMenuMixin:
    def station_cards(self):
        """The cards from left to right and top to bottom."""
        cards = [
            Card(0, 'repair', 'Repair ship', 'R', self.repair_at_station, *self.repair_status(), help_text='Restore hull and shields at this station.'),
            Card(0, 'equipment', 'Equipment bay', '2', lambda: self.open_menu('equipment'), self.slot_status(),
                 help_text='Fit engines, shields, utilities, rigs, and weapons.'),
            Card(0, 'upgrade', 'Weapon upgrades', 'U', self.open_weapon_upgrades, self.workshop_status(),
                 help_text='Raise a weapon to Mk V and give it a specialty.'),
            Card(0, 'ship', 'Shipyard', '4', lambda: self.open_menu('shipyard'),
                 f'{len(self.player.owned_ships)} of {len(self.catalog["ships"])} hulls owned', help_text='Compare and buy ship hulls, or paint your ship.'),
            Card(0, 'research', 'Research lab', '1', lambda: self.open_menu('research'), self.research_status(),
                 help_text='Spend materials to unlock equipment and improvements.'),
            Card(1, 'cargo', 'Cargo exchange', '6', lambda: self.open_menu('cargo'), *self.hold_status(),
                 help_text='Buy and sell goods, or visit the black market. Mission materials are reserved.'),
            Card(1, 'hangar', 'Station hangar', '7', self.open_hangar, self.hangar_status(),
                 help_text='Store materials locally, retrieve cargo, and inspect other station stocks.'),
            Card(1, 'freighter', 'Freighters', 'F', self.open_freighters, *self.fleet_status(), help_text='Hire captains to trade in your spare hulls.'),
            Card(1, 'news', 'Sector news', 'N', self.open_news, self.news_status(),
                 help_text='Battles, takeovers, unrest and market shortages across the frontier.'),
            Card(2, 'pilot', 'Pilot', 'P', self.open_pilot, *self.pilot_status(), help_text='Spend skill points and check your pilot level.'),
            Card(2, 'wing', 'Wingmen', '9', self.open_wingmen, *self.crew_status(), help_text='Hire pilots to fly beside you.'),
            Card(2, 'people', 'Passengers', 'Y', self.open_passengers, *self.berth_status(), help_text='Carry people who each want something different.'),
            Card(2, 'standing', 'Faction reputation', '8', self.open_reputation, *self.standing_status(),
                 help_text='Your standing, faction equipment and faction stories.'),
            Card(2, 'simulator', 'Combat simulator', 'T', self.open_simulator, self.arena_best(),
                 help_text='Practise against hostiles you have fought, or see how long you last in the survival arena.'),
            Card(3, 'missions', 'Mission board', '3', lambda: self.open_menu('missions'), *self.mission_status(),
                 help_text='Accept missions, track an objective, and claim rewards.'),
            Card(3, 'story', self.story_label(), 'O', self.open_story, *self.story_status(), help_text='Your story operation.'),
            Card(3, 'warlord', 'Warlords', 'V', self.open_warlords, self.rematch_status(), help_text='Rematches with the warlords you have beaten.'),
            Card(3, 'signal', 'Signals', 'X', self.open_signal, self.marks_status(), help_text='What mystery signals have left you with.')]
        if self.at_offensive_station():
            cards.insert(14, Card(3, 'battle', 'Battle', '0', self.open_offensive, 'Side chosen' if self.offensive()['side'] else 'Pick a side',
                                  not self.offensive()['side'], 'Pick a side in the battle for this station.'))
        return cards

    # ------------------------------------------------------------------
    # One line for each card; where it can be marked, the line and whether it is.
    # ------------------------------------------------------------------
    def repair_status(self):
        cost = self.station_repair_cost()
        return f'For {cost} credits' if cost else 'Nothing to repair', self.player.hull < self.repair_limit() * LOW_HULL

    def slot_status(self):
        from fitting import HULL_FITTING
        fit, player = HULL_FITTING[self.player.ship_id], self.player
        used = sum(bool(k) for k in [player.modules.get('utility'), *player.extra_utilities, *player.rigs])
        free = fit['utilities'] + fit['rigs'] - used
        return count(free, 'free slot') if free > 0 else 'All slots in use'

    def workshop_status(self):
        if self.rule_problem('factory'):
            return 'Not in this challenge'
        costs = [cost for wid in self.upgradable_weapons() if (cost := self.upgrade_cost(wid))]
        if not costs:
            return 'All at Mk V'
        ready = sum(self.can_afford(cost)[0] for cost in costs)
        return f'{ready} affordable' if ready else 'None affordable'

    def research_status(self):
        nodes, done = self.catalog['research'], self.player.unlocked_research
        ready = sum(key not in done and self.can_afford(node['cost'])[0] for key, node in nodes.items())
        return f'{ready} affordable' if ready else f'{len(done)} of {len(nodes)} finished'

    def hold_status(self):
        used, size = self.player.cargo_used, self.player.stats['cargo_max']
        full = used >= size * FULL_HOLD
        return f'Hold {used:.0f} of {size:.0f}' + (' / full' if full else ''), full

    def hangar_status(self):
        stored = sum((self.local_hangar() or {}).values())
        return count(round(stored), 'unit') + ' stored' if stored else 'Nothing stored'

    def fleet_status(self):
        fleet = [entry for entry in self.freighters['fleet'].values() if entry]
        if self.freighter_in_trouble():
            return 'Under attack', True
        states = [entry['state'] for entry in fleet]
        if 'damaged' in states:
            return 'Needs repairs', True
        if 'docked' in states:
            return count(states.count('docked'), 'captain') + ' waiting', True
        if fleet:
            return f'{len(fleet)} under way', False
        here = self.station_faction()
        ready = here and not self.hire_captain_problem(here)
        return ('Captain available' if ready else 'No captains'), False

    def news_status(self):
        unread = self.unread_news()
        return count(unread, 'new report') if unread else 'Nothing new'

    def pilot_status(self):
        points = self.skill_points()
        return (count(points, 'point') + ' to spend' if points > 0 else f'Level {self.pilot_level()}'), points > 0

    def arena_best(self):
        return f'Arena: {count(self.arena_runs[0]["waves"], "wave")}' if self.arena_runs else count(len(self.sim_opponents()), 'opponent')

    def crew_status(self):
        pilots = self.wingmen['pilots']
        down = sum(pilot['down'] for pilot in pilots)
        if down:
            return count(down, 'needs', 'need') + ' repairs', True
        return count(len(pilots), 'wingman', 'wingmen') if pilots else 'Flying alone', False

    def berth_status(self):
        from passengers import MAX_JUMPS
        aboard = self.passengers['aboard']
        left = min((MAX_JUMPS - self.jumps_aboard(p) for p in aboard if not p['broken']), default=MAX_JUMPS)
        if left <= LATE:
            return f'Due in {count(left, "jump")}' if left > 0 else 'One is due now', True
        if aboard:
            return f'{len(aboard)} of {self.berths()} berths taken', False
        waiting = len(self.passenger_offers())
        return (f'{waiting} waiting' if waiting else 'Nobody waiting'), False

    def standing_status(self):
        from faction_stories import FINISHED
        from reputation import FACTIONS, tier
        if any(not self.faction_reward_problem(faction) for faction in FACTIONS):
            return 'Module to claim', True
        ready = [f for f in FACTIONS if self.faction_stories['stories'][f]['stage'] != FINISHED and not self.story_problem(f)]
        if ready:
            return 'A story is waiting', True
        wanted = next((f for f in FACTIONS if self.traffic['wanted'].get(f)), None)
        if wanted:
            return f'Wanted by the {FACTIONS[wanted]["short"]}', True
        here = self.station_faction()
        return (f'{tier(self.reputation["standings"][here])[1]} here' if here else 'No faction here'), False

    def mission_status(self):
        here = self.systems[self.current_system].system_id
        active = [m for m in self.missions if m.active and not m.claimed]
        done = sum(m.completed for m in active)
        if done:
            return count(done, 'reward') + ' to claim', True
        if any(m.mission_type == 'delivery' and m.system_id == here and self.affordable_resources({m.target: m.required})[0] for m in active):
            return 'Delivery ready', True
        return (f'{len(active)} in progress' if active else 'New contracts'), False

    def story_status(self):
        """Marked when the next step can be taken here."""
        import ashfall
        import expedition
        import finale
        import long_echo
        story = self.current_story()
        if story == 'finale':
            stage, last, problem = self.finale['stage'], finale.FINISHED, self.finale_problem()
        elif story == 'ashfall':
            stage, last, problem = self.ashfall['stage'], len(ashfall.TITLES) - 1, self.ashfall_problem()
        elif story == 'operation':
            stage, last, problem = self.operation['stage'], len(long_echo.TITLES) - 1, self.operation_problem()
        else:
            stage, last, problem = self.expedition['stage'], len(expedition.TITLES) - 1, self.expedition_problem()
        if stage >= last:
            return 'Finished', False
        if stage == 0:
            return ('Ready to begin' if not problem else 'Not begun'), not problem
        return f'Step {stage} of {last - 1}' + (' / ready' if not problem else ''), not problem

    def rematch_status(self):
        challenge = self.rematches['challenge']
        if challenge:
            return f'Fight in {self.system_name(challenge["system"])}'
        ready = sum(not self.challenge_problem(kind) for kind in self.warlord_list())
        if ready:
            return count(ready, 'wants', 'want') + ' a rematch'
        return 'Rebuilding' if any(self.trophies[kind] for kind in self.warlord_list()) else 'None beaten yet'

    def marks_status(self):
        marks = len(self.mystery['marks'])
        return f'{marks} still with you' if marks else 'Nothing with you'

    # ------------------------------------------------------------------
    # Screen
    # ------------------------------------------------------------------
    def menu_station(self):
        self.page_panel('Frontier station', f'Credits {self.player.credits} | Hull {self.player.hull / max(1, self.player.stats["hull_max"]):.0%} | {self.station_terms()}')
        cards = self.station_cards()
        marked = sum(card.marked for card in cards)
        if marked:
            words = count(marked, 'thing needs', 'things need') + ' attention'
            x = 1198 - self.font.size(words)[0]
            draw.circle(self.screen, YELLOW, (x - 16, 66), 5)
            self.text(words, x, 66 - self.font.get_linesize() // 2, 1200 - x, YELLOW)
        rows = [0] * len(GROUPS)
        for column, name in enumerate(GROUPS):
            self.text(name, LEFT + 2 + column * COLUMN_STEP, 124, CARD_SIZE[0], CYAN, self.small)
        for card in cards:
            self.station_card(card, pygame.Rect(LEFT + card.group * COLUMN_STEP, TOP + rows[card.group] * ROW_STEP, *CARD_SIZE))
            rows[card.group] += 1
        for x, width, label, action, icon, help_text in (
                (76, 224, 'Undock [Esc]', self.back, 'undock', ''),
                (310, 256, 'Sector travel [5]', lambda: self.open_menu('sector'), 'travel', 'Choose a destination and review the fuel cost.'),
                (576, 210, 'Journal [K]', self.open_journal, 'journal', 'Discoveries, exploration sites and equipment fabrication.'),
                (796, 196, 'Save [S]', lambda: self.open_saves('save'), 'save', 'Choose a manual save slot.'),
                (1002, 196, 'Load [L]', lambda: self.open_saves('load'), 'load', 'Open a save or recover its backup.')):
            self.button((x, 576, width, 52), label, action, help_text, accent=icon == 'undock', icon=icon)

    def station_card(self, card, rect):
        lit = rect.collidepoint(self.mouse_position()) or self.ui_focus == len(self.ui_buttons)
        self.button(rect, '', card.action, card.help_text, accent=card.marked)
        self.ui_buttons[-1]['label'] = f'{card.name} [{card.key}]'
        ui_style.icon(self.screen, card.icon, (rect.x + 14, rect.y + 13), 22, WHITE if lit else CYAN)
        self.text(card.name, rect.x + 46, rect.y + 24 - self.font.get_linesize() // 2, rect.w - 54)
        middle = rect.y + 52 - self.small.get_linesize() // 2
        draw.rect(self.screen, EDGE, (rect.x + 14, middle, 22, self.small.get_linesize()), 1, border_radius=4)
        self.text(card.key, rect.x + 25 - self.small.size(card.key)[0] // 2, middle, 40, DIM, self.small)
        self.text(card.status, rect.x + 46, middle, rect.w - 54, YELLOW if card.marked else DIM, self.small)

    def move_focus_sideways(self, step):
        """To the nearest button on the left or right."""
        if not 0 <= self.ui_focus < len(self.ui_buttons):
            return self.move_focus(step)
        now = self.ui_buttons[self.ui_focus]['rect']
        beside = [(abs(b['rect'].centery - now.centery) * 3 + abs(b['rect'].centerx - now.centerx), i) for i, b in enumerate(self.ui_buttons)
                  if b['enabled'] and (b['rect'].centerx - now.centerx) * step > 60]
        if beside:
            self.ui_focus = min(beside)[1]

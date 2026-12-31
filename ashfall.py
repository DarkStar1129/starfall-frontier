"""The Ashfall: a second region of five systems beyond Silent Halo, and The Last Lantern, the story that opens it.

    0 offer    any station, once you have a warlord's trophy
    1 scan     the dead beacon in Silent Halo. It holds the way in: the region joins the chart
    2 deliver  parts to Lantern Rest, to light its beacon again
    3 taps     three star taps, one a system: scan for each, close it and destroy the crew that comes
    4 furnace  the Stoker, the region's warlord, in The Grate
    5 decide   at Lantern Rest, what becomes of the furnace
    6 finished

Until step 2 the five systems are not in ``self.systems`` at all, so nothing else in the game can point at them, and a
campaign that never starts the story is the same as before. ``open_ashfall_region`` adds them, with their stations'
territory and hangars. ``self.ashfall`` is saved as ``{'stage', 'taps', 'active', 'choice', 'followed'}``; ``active`` is
set while a tap's crew or the Stoker is being fought here. Leaving the system ends that fight, to be started again.
"""
from __future__ import annotations

import copy
import random

import pygame

from ashfall_data import ANCHOR, FURNACE_SYSTEM, HOME, IDS, MODULES, OWNERS, RAKER, STAR_MODULE, STOKER, SYSTEMS, TAP_SYSTEMS
from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from persistence import object_data
from rendering import draw
from territory import START_HOLD

Vec2 = pygame.Vector2

SITE_TYPE = 'Ashfall Site'
MARKER = ':ashfall:'
BEACON_SYSTEM = 'sys_11'
FOUND, TAPS, FURNACE, DECISION, FINISHED = 2, 3, 4, 5, 6
CREW_TAG = 'Tapper '
COST = {'engine_parts': 8, 'scrap': 30}
CREDITS = {0: 300, 1: 400, 2: 700}      # Paid on finishing each stage; taps pay TAP_CREDITS each.
TAP_CREDITS = 500
STEP_XP, FINISH_XP = 60, 300
CREWS = ((RAKER, RAKER), (ANCHOR, RAKER, RAKER), (ANCHOR, RAKER, RAKER, 'raider_gunship'))
ESCORT = (RAKER, RAKER)
SITES = {'beacon': ('Dead beacon', 'beacon'), 'tap': ('Star tap', 'station'), 'furnace': ('The furnace', 'ruin')}

# choice: (button, what happens, credits, standing with every faction, module)
CHOICES = {
    'light': ('Light the star', 'The furnace burns out in one bright night, and the Ashfall has a sun again.', 1500, 15, STAR_MODULE),
    'sell': ('Sell the furnace', 'It leaves in forty crates. Lantern Rest goes back to counting candles.', 5000, 0, None),
}

TITLES = ('A light goes out', 'Find the dead beacon', 'Light the lantern', 'Close the taps', 'Put out the furnace', 'What to do with a star',
          'The last lantern')
TEXTS = (
    'Five stars burned out in a single year, and the charts were folded away. Some people stayed. Their beacon at Lantern Rest could be '
    'seen from Silent Halo until three weeks ago. Nobody official is going to look. You have beaten a warlord, so people are asking you.',
    'An old relay in Silent Halo used to pass on the light from Lantern Rest. Find it and scan it. If its log survives, it holds the only '
    'safe course into the Ashfall.',
    'Lantern Rest is alive, cold and very surprised to see you. The beacon was stripped by raiders who call themselves the Ashen. Bring 8 '
    'engine parts and 30 scrap to the station and it can be lit again.',
    'With the lantern lit, crews start talking. The Ashen have sunk three taps into the dead stars, and every tap opens new gravity wells. '
    'Scan for each tap, approach it and close it. Its crew will object.',
    'All the taps fed one furnace, in The Grate. It belongs to a warlord called the Stoker, who throws gravity wells the way others throw '
    'punches. Scan for the furnace, approach it, and engage when you are ready. You can retreat and try again.',
    'The Stoker is gone and the furnace is still burning, with most of a star inside. Lantern Rest wants it let go, to give the Ashfall '
    'one more sun. A buyer on the old frontier would rather have it in crates. Return to Lantern Rest and decide.',
)
STEP_LABELS = TITLES[1:FINISHED]
DONE = {
    1: 'Relay log: "Lantern Rest to anyone. We are still here. Mind the wells."',
    2: 'The lantern is lit. For the first time in weeks, somebody answers it.',
    3: 'The last tap is closed. Something in The Grate has noticed.',
    4: 'The Stoker is beaten. The furnace is yours, for as long as it lasts.',
}


def empty_ashfall():
    return {'stage': 0, 'taps': [], 'active': False, 'choice': '', 'followed': False}


def ashfall_systems():
    from world import SectorSystem
    return [SectorSystem(sid, name, difficulty, faction, hazard, station, x, y, False, seed)
            for sid, name, difficulty, faction, hazard, station, x, y, seed in SYSTEMS]


def region_of(system):
    return 1 if system.system_id in IDS else 0


def site_key(system_id, stage):
    """Which of the story's sites a system holds at this stage, or None."""
    if system_id == BEACON_SYSTEM and stage >= 1:
        return 'beacon'
    if system_id in TAP_SYSTEMS and stage >= TAPS:
        return 'tap'
    if system_id == FURNACE_SYSTEM and stage >= FURNACE:
        return 'furnace'
    return None


def site_done(system_id, key, record):
    return {'beacon': record['stage'] > 1, 'tap': system_id in record['taps'], 'furnace': record['stage'] > FURNACE}[key]


def ashfall_art(identity):
    return SITES[identity.split(MARKER)[1]][1]


def missing_site(system, taken, present, stage, factory):
    key = site_key(system.system_id, stage)
    identity = f'{system.system_id}{MARKER}{key}'
    if key is None or identity in present:
        return []
    rng = random.Random(f'{system.seed}{MARKER}{key}')
    for _ in range(200):
        point = Vec2(rng.randint(900, 4700), rng.randint(900, 4700))
        if point.distance_to((2800, 2800)) > 900 and all(point.distance_to(p) > 300 for p in taken):
            break
    poi = factory(SITE_TYPE, point, 1, system.faction, hidden=True, name=SITES[key][0])
    poi.story_id = identity
    poi.reward_hint = 'The Last Lantern'
    return [poi]


def validate_region(systems, stage):
    """The five systems belong to a save exactly when its story has found them."""
    present = [s for s in systems if s.system_id in IDS]
    if not present and stage < FOUND:
        return
    fields = [(s.system_id, s.name, s.difficulty, s.faction, s.hazard, s.has_station, s.x, s.y, s.seed) for s in present]
    if stage < FOUND or fields != list(SYSTEMS) or systems[-len(IDS):] != present:
        raise ValueError('The Ashfall and its story disagree.')


def validate_ashfall(raw, decoded, systems, player):
    if not isinstance(raw, dict) or set(raw) != set(empty_ashfall()):
        raise ValueError('Missing or invalid Ashfall story.')
    stage, taps, active, choice, followed = (raw[k] for k in ('stage', 'taps', 'active', 'choice', 'followed'))
    if type(stage) is not int or not 0 <= stage <= FINISHED or type(active) is not bool or type(followed) is not bool:
        raise ValueError('Invalid Ashfall progress.')
    if not isinstance(taps, list) or any(t not in TAP_SYSTEMS for t in taps) or len(set(taps)) != len(taps) \
            or (stage < TAPS and taps) or (stage == TAPS and len(taps) == len(TAP_SYSTEMS)) or (stage > TAPS and len(taps) != len(TAP_SYSTEMS)):
        raise ValueError('Invalid star taps.')
    if type(choice) is not str or (stage == FINISHED) != (choice in CHOICES) or (stage < FINISHED and choice) \
            or (active and stage not in (TAPS, FURNACE)) or (followed and not 1 <= stage < FINISHED):
        raise ValueError('Invalid Ashfall state.')
    if player.owned_modules & set(MODULES) != ({CHOICES[choice][4]} - {None} if choice else set()):
        raise ValueError('Ashfall equipment does not match the decision.')
    validate_region(systems, stage)
    for sid, state in decoded.items():
        found = [p for p in state['pois'] if MARKER in p.story_id]
        key = site_key(sid, stage)
        if [p.story_id for p in found] != ([f'{sid}{MARKER}{key}'] if key else []) \
                or any(p.type != SITE_TYPE or p.resolved != site_done(sid, key, raw) for p in found):
            raise ValueError('Ashfall sites and progress disagree.')
    return copy.deepcopy(raw)


class AshfallMixin:
    def reset_ashfall_ui(self):
        self.ashfall_told = False
        self.ashfall_return = 'flight'

    # ------------------------------------------------------------------
    # The region
    # ------------------------------------------------------------------
    def ashfall_open(self):
        return self.ashfall['stage'] >= FOUND

    def open_ashfall_region(self):
        """Put the five systems on the chart. The first can be reached from anywhere once it is discovered."""
        from logistics import empty_hangars
        made = ashfall_systems()
        made[0].discovered = True
        self.systems.extend(made)
        self.territory.update({sid: {'owner': owner, 'hold': START_HOLD} for sid, owner in OWNERS.items()})
        self.hangars.update(empty_hangars(made))

    def chart_region(self, attribute='sector_selection'):
        """0 for the old frontier, 1 for the Ashfall: which part of the chart a screen shows, from the system selected there."""
        index = getattr(self, attribute, self.current_system)
        return region_of(self.systems[index if index < len(self.systems) else self.current_system])

    def region_indices(self, region):
        return [i for i, s in enumerate(self.systems) if region_of(s) == region]

    def chart_number(self, index):
        """A system's number on its part of the chart, which is also its key."""
        return self.region_indices(region_of(self.systems[index])).index(index) + 1

    def region_tabs(self, rect, attribute='sector_selection'):
        """Two buttons that turn the chart to a region. Before the Ashfall is found, the second opens its story."""
        x, y, width, height = rect
        shown, half = self.chart_region(attribute), (width - 8) // 2
        self.button((x, y, half, height), 'Frontier', lambda: self.show_region(0, attribute), accent=shown == 0)
        self.button((x + half + 8, y, half, height), 'Ashfall' if self.ashfall_open() else 'Uncharted',
                    lambda: self.show_region(1, attribute) if self.ashfall_open() else self.open_ashfall(), accent=shown == 1)

    def show_region(self, region, attribute='sector_selection'):
        """Select a system in the other part of the chart, which turns the page to it."""
        choices = self.region_indices(region)
        setattr(self, attribute, self.current_system if self.current_system in choices else choices[0])

    # ------------------------------------------------------------------
    # Sites
    # ------------------------------------------------------------------
    def add_ashfall_sites(self, system, pois):
        from world import POI
        pois += missing_site(system, [p.pos for p in pois], {p.story_id for p in pois}, self.ashfall['stage'], POI)

    def sync_ashfall_sites(self):
        from world import POI
        for index, system in enumerate(self.systems):
            state = self.system_states.get(system.system_id)
            if index == self.current_system:
                self.add_ashfall_sites(system, self.pois)
                self.well_field = None      # Wells keep clear of sites.
            elif state:
                saved = state['pois']
                saved.extend(object_data(p) for p in missing_site(
                    system, [Vec2(r['pos']) for r in saved], {r.get('story_id', '') for r in saved}, self.ashfall['stage'], POI))

    def ashfall_site(self):
        """The site of the current step, if it is in this system and still to do."""
        sid = self.systems[self.current_system].system_id
        return next((p for p in self.pois if MARKER in p.story_id and p.story_id.startswith(sid + ':') and not p.resolved), None)

    def ashfall_goal(self):
        """The system the current step is in."""
        stage = self.ashfall['stage']
        if stage == TAPS:
            here = self.systems[self.current_system].system_id
            left = [s for s in TAP_SYSTEMS if s not in self.ashfall['taps']]
            return here if here in left else left[0]
        return {1: BEACON_SYSTEM, FURNACE: FURNACE_SYSTEM}.get(stage, HOME)

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------
    def ashfall_problem(self):
        """What stands between you and the action button; '' when it is ready."""
        stage, here = self.ashfall['stage'], self.systems[self.current_system].system_id
        if stage == FINISHED:
            return 'This story is finished.'
        if stage == 0:
            if not any(self.trophies.values()):
                return 'Beat any warlord first: the way is too dangerous for anyone else.'
            return '' if self.at_fitting_station() else 'Dock at any station to accept.'
        if stage in (2, DECISION):
            if here != HOME or not self.at_fitting_station():
                return f'Dock at {self.system_name(HOME)}.'
            missing = {k: n - self.material_balance(k) for k, n in COST.items() if self.material_balance(k) < n} if stage == 2 else {}
            return f'Still needed: {self.cost_line(missing)}.' if missing else ''
        site = self.ashfall_site()
        if site is None:
            return f'Travel to {self.system_name(self.ashfall_goal())}.'
        if self.ashfall['active']:
            return 'Destroy the crew of the tap.' if stage == TAPS else 'Destroy the Stoker.'
        if stage == 1 or not site.discovered:
            return f'Scan to find the {"dead beacon" if stage == 1 else "star tap" if stage == TAPS else "furnace"}.'
        if self.docked or self.player.pos.distance_to(site.pos) >= site.radius + 75:
            return f'Approach the {"tap" if stage == TAPS else "furnace"}.'
        return ''

    def advance_ashfall(self):
        """The action button: accept, deliver, close a tap or engage the Stoker."""
        stage, problem = self.ashfall['stage'], self.ashfall_problem()
        if problem or stage == DECISION:
            self.notify(problem or 'Choose what becomes of the furnace.', 4, YELLOW)
            return False
        if stage == 0:
            self.follow_ashfall()
            self.chart_systems((BEACON_SYSTEM,))
            self.finish_ashfall_step()
        elif stage == 2:
            if not self.pay_cost(COST):
                return False
            self.chart_systems(TAP_SYSTEMS)
            self.finish_ashfall_step()
        else:
            self.follow_ashfall()
            (self.close_tap if stage == TAPS else self.engage_stoker)(self.ashfall_site())
            self.stop_extraction()
            self.open_menu('flight')
            self.autosave('The Last Lantern fight')
        return True

    def finish_ashfall_step(self):
        """Pay for the current stage and begin the next."""
        record = self.ashfall
        stage = record['stage']
        self.log_story('The Last Lantern', TITLES[stage], stage)
        self.pay_ashfall(CREDITS.get(stage, 0), DONE.get(stage))
        record.update(stage=stage + 1, active=False)
        if record['stage'] == FOUND:
            self.open_ashfall_region()
            self.post_news('territory', 'A relay in Silent Halo has given up the course to Lantern Rest. The Ashfall is on the charts again.')
        elif record['stage'] == FURNACE:
            self.chart_systems((FURNACE_SYSTEM,))
        self.sync_ashfall_sites()
        self.autosave('The Last Lantern')
        self.notify('The Last Lantern: ' + TITLES[record['stage']] + '.', 5, GREEN)

    def pay_ashfall(self, credits, message=None):
        self.player.credits += credits
        self.record_stat('credits_earned', credits, check=False)
        self.gain_xp(STEP_XP)
        self.play_sound('reward')
        if message:
            self.notify(message, 9, CYAN)

    def scan_ashfall_sites(self):
        """Part of every scanner pulse."""
        site = self.ashfall_site()
        if site is None or site.pos.distance_to(self.player.pos) > self.scan_reach():
            return
        site.discovered = True
        if self.ashfall['stage'] == 1:
            site.resolved = True
            self.finish_ashfall_step()

    def tell_of_ashfall(self):
        """On docking: say once a session that somebody is asking for you."""
        if not self.ashfall_told and self.ashfall['stage'] == 0 and any(self.trophies.values()):
            self.ashfall_told = True
            self.notify('Someone at the bar is asking for whoever beat the warlord: Travel [5] > The Last Lantern.', 8, CYAN)

    # ------------------------------------------------------------------
    # Fights
    # ------------------------------------------------------------------
    def spawn_ashen(self, kinds, centre, spread, threat, tag=''):
        from game_data import ENEMY_STATS
        turn = random.Random(f'{self.session_id}:{self.ashfall["stage"]}:{len(self.ashfall["taps"])}').uniform(0, 360)
        for i, kind in enumerate(kinds):
            self.spawn_enemy(kind, centre + Vec2(spread, 0).rotate(turn + 360 * i / len(kinds)), threat, elite=False)
            self.enemies[-1].name = tag + ENEMY_STATS[kind]['name']

    def close_tap(self, site):
        self.ashfall['active'] = True
        self.spawn_ashen(CREWS[len(self.ashfall['taps'])], site.pos, 560, 2, CREW_TAG)
        self.play_sound('alarm')
        self.notify('The tap is closing. Its crew is on the way: destroy them before they open it again.', 5, YELLOW)

    def engage_stoker(self, site):
        self.ashfall['active'] = True
        away = site.pos - self.player.pos
        centre = site.pos + (away.normalize() if away.length_squared() > 1 else Vec2(1, 0)) * 420
        self.spawn_ashen(ESCORT, centre, 170, 2)
        self.spawn_enemy(STOKER, centre, 3)
        self.target = ('enemy', self.enemies[-1])
        self.play_sound('boss_charge')
        self.notify('The Stoker turns away from the furnace and towards you.', 5, YELLOW)

    def update_ashfall(self, dt):
        """Every flight frame, once destroyed hostiles are gone: is the tap's crew beaten, or the Stoker missing?"""
        record = self.ashfall
        if not record['active']:
            return
        if record['stage'] == FURNACE:
            record['active'] = any(e.kind == STOKER for e in self.enemies)
            return
        site = self.ashfall_site()
        if site is None:
            record['active'] = False
        elif not any(e.name.startswith(CREW_TAG) for e in self.enemies):
            site.resolved = True
            record['taps'].append(self.systems[self.current_system].system_id)
            record['active'] = False
            if len(record['taps']) == len(TAP_SYSTEMS):
                self.player.credits += TAP_CREDITS
                self.record_stat('credits_earned', TAP_CREDITS, check=False)
                self.finish_ashfall_step()
            else:
                self.pay_ashfall(TAP_CREDITS, f'Tap closed. {len(TAP_SYSTEMS) - len(record["taps"])} to go.')
                self.autosave('star tap closed')

    def ashfall_enemy_defeated(self, enemy):
        if enemy.kind == STOKER and self.ashfall['stage'] == FURNACE and self.ashfall['active']:
            self.ashfall_site().resolved = True
            self.finish_ashfall_step()

    def leave_ashfall_fight(self):
        """Called as you jump away, before the system is stored: whoever you were fighting goes back to work."""
        if self.ashfall['active']:
            self.ashfall['active'] = False
            self.enemies = [e for e in self.enemies if e.kind != STOKER and not e.name.startswith(CREW_TAG)]

    # ------------------------------------------------------------------
    # The decision
    # ------------------------------------------------------------------
    def ashfall_reward(self, choice):
        _, _, credits, standing, module = CHOICES[choice]
        parts = [f'{credits:,} cr']
        if standing:
            parts.append(f'+{standing} standing with every faction')
        if module:
            parts.append(MODULES[module][1]['name'])
        return ', '.join(parts)

    def request_ashfall_choice(self, choice):
        if self.ashfall['stage'] == DECISION and not self.ashfall_problem():
            self.ask(CHOICES[choice][0] + '?', f'You receive: {self.ashfall_reward(choice)}. This cannot be changed later.',
                     lambda: self.choose_ashfall_ending(choice))

    def choose_ashfall_ending(self, choice):
        if self.ashfall['stage'] != DECISION or choice not in CHOICES or self.ashfall_problem():
            return False
        title, effect, credits, standing, module = CHOICES[choice]
        self.player.credits += credits
        self.record_stat('credits_earned', credits, check=False)
        if module:
            self.player.owned_modules.add(module)
        for faction in self.reputation['standings'] if standing else ():
            self.change_reputation(faction, standing, f'The Last Lantern: {title}')
        self.ashfall.update(stage=FINISHED, choice=choice, followed=False)
        self.gain_xp(FINISH_XP)
        self.play_sound('reward')
        self.post_news('territory', effect)
        self.write_log('story', f'The Last Lantern: {title}. {effect}')
        self.notify(effect, 8, GREEN)
        self.autosave('The Last Lantern finished')
        self.check_achievements()
        return True

    # ------------------------------------------------------------------
    # Following and the screen
    # ------------------------------------------------------------------
    def follow_ashfall(self):
        """Show this story as the objective in flight."""
        self.follow_story('')
        self.ashfall['followed'] = True

    def ashfall_progress(self):
        stage = self.ashfall['stage']
        if stage == FINISHED:
            return f'You chose: {CHOICES[self.ashfall["choice"]][0]}.'
        if stage == 2:
            return 'Deliver ' + ', '.join(f'{self.material_balance(k)}/{n} {k.replace("_", " ")}' for k, n in COST.items()) + f' to {self.system_name(HOME)}'
        if stage == TAPS and not self.ashfall['active']:
            left = [self.system_name(s) for s in TAP_SYSTEMS if s not in self.ashfall['taps']]
            return f'Taps {len(self.ashfall["taps"])}/{len(TAP_SYSTEMS)} | Left: ' + ', '.join(left)
        return self.ashfall_problem() or ('Choose what becomes of the furnace' if stage == DECISION else 'Ready: open the story to continue')

    def track_ashfall(self):
        """Fly the objective: set a waypoint here, or say which system to jump to."""
        self.follow_ashfall()
        self.docked = False
        site, goal = self.ashfall_site(), self.ashfall_goal()
        if site is not None:
            site.discovered = True
            self.target = ('poi', site)
            self.set_waypoint(site.name, site.pos)
        else:
            self.route_home()
            if self.systems[self.current_system].system_id != goal:
                self.notify(f'Return to the local station or beacon, then jump to {self.system_name(goal)}.', 5, CYAN)
        self.open_menu('flight')

    def draw_ashfall_card(self):
        """On the Travel screen, under the region's five systems."""
        draw.rect(self.screen, CARD, (542, 336, 658, 224), border_radius=8)
        stage = self.ashfall['stage']
        self.text('The Last Lantern: ' + TITLES[stage], 560, 350, 620, CYAN)
        self.text(self.ashfall_progress(), 560, 384, 620, GREEN if stage == FINISHED else WHITE, self.small, 2)
        self.text('The Ashfall is out of jump range of the old frontier. Systems you have found can be reached from anywhere.',
                  560, 440, 620, DIM, self.small, 2)
        self.button((560, 502, 300, 40), 'Open the story', self.open_ashfall)

    def open_ashfall(self):
        if self.state != 'ashfall':
            self.ashfall_return = self.state
        self.show_map = False
        self.open_menu('ashfall')

    def menu_ashfall(self):
        stage = self.ashfall['stage']
        self.page_panel('The Last Lantern', 'A story of the Ashfall, five systems beyond Silent Halo. Esc returns.')
        if self.finale['warden']:
            self.button((912, 45, 286, 40), 'The Last Watch', self.open_finale)
        draw.rect(self.screen, CARD, (76, 132, 710, 456), border_radius=10)
        self.text(TITLES[stage], 94, 146, 672, CYAN)
        self.text(TEXTS[stage] if stage < FINISHED else CHOICES[self.ashfall['choice']][1], 94, 182, 672, WHITE, self.font, 6)
        problem = self.ashfall_problem()
        if stage:
            progress = self.ashfall_progress()
            self.text(progress if progress != problem else '', 94, 380, 672, GREEN, self.small, 2)
        for number, title in enumerate(STEP_LABELS, 1):
            color = GREEN if stage > number else CYAN if stage == number else DIM
            prefix = 'DONE' if stage > number else 'NOW' if stage == number else str(number)
            self.text(f'{prefix} / {title}', 810, 150 + (number - 1) * 57, 376, color, self.small, 2)
        if stage == DECISION:
            for i, choice in enumerate(CHOICES):
                y = 436 + i * 58
                self.button((94, y, 246, 46), CHOICES[choice][0], lambda c=choice: self.request_ashfall_choice(c), enabled=not problem)
                self.text(self.ashfall_reward(choice), 352, y - 1, 424, DIM, self.small, 2)
            self.text(problem, 94, 556, 672, YELLOW, self.small)
        elif stage < FINISHED:
            pay = {**CREDITS, TAPS: TAP_CREDITS}.get(stage)
            self.text(f'Reward: {pay} cr' + (' for each tap' if stage == TAPS else '') if pay else 'Reward: a warlord\'s loot and trophy', 94, 446, 672, CYAN, self.small)
            self.text(problem or 'Ready.', 94, 490, 672, YELLOW if problem else GREEN, self.small, 2)
        labels = {0: 'Accept', 1: 'Scan to continue', 2: 'Deliver', TAPS: 'Close the tap', FURNACE: 'Engage the Stoker', DECISION: 'Choose above', FINISHED: 'Story finished'}
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        self.button((297, 604, 320, 44), 'Track objective', self.track_ashfall, enabled=1 <= stage < FINISHED)
        self.button((634, 604, 564, 44), labels[stage], self.advance_ashfall, enabled=not problem and stage < DECISION, accent=True)

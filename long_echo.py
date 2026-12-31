"""Operation Long Echo: the second story operation, open once Silent Forge is complete.

The archive recovered in Silent Forge shows the survey crew left on the evacuation ship Tern,
which never arrived. The player scans three relay buoys, has the station build a receiver,
holds the Echo Array while it listens, silences the jamming platform that hid the crew, and
decides what becomes of its core.

Two mechanics are its own:

* the array (stage 3): it only listens while the ship is within HOLD_RADIUS. Leaving pauses it.
  Groups of hostiles arrive at the start and after one and two thirds of HOLD_SECONDS;
* the Hush (stage 5): while any of its nodes is alive it takes only GUARDED_DAMAGE of all
  damage. It rebuilds two nodes once, at half hull.

``self.operation`` is saved as ``{'stage', 'echoes', 'hold', 'groups', 'choice'}``. Its sites are
created when the story reaches them (``sync_operation_sites``), so campaigns that have not
started it, including older saves, contain none.
"""
from __future__ import annotations

import random

import pygame

from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from persistence import object_data
from rendering import draw

STORY_NAMES = {'finale': 'The Last Watch', 'ashfall': 'The Last Lantern', 'operation': 'Long Echo', 'expedition': 'Silent Forge'}
FINAL_STAGE = 7
ECHO_SYSTEMS = ('sys_1', 'sys_2', 'sys_3')
ARRAY_SYSTEM = 'sys_7'
HUSH_SYSTEM = 'sys_11'
RECEIVER_COST = {'shield_parts': 6, 'engine_parts': 4}
HOLD_SECONDS = 60.0
HOLD_RADIUS = 450
HOLD_GROUPS = (('sentinel_probe', 'cult_interceptor'),
               ('cult_interceptor', 'cult_interceptor', 'sentinel_probe'),
               ('sentinel_probe', 'cult_beamship', 'cult_interceptor'))
NODE_COUNT = 3
SITE_TYPES = {'buoy': 'Echo Buoy', 'array': 'Echo Array', 'hush': 'Jamming Site'}
ACCEPT_CREDITS = 300
RECEIVER_CREDITS = 400
COMPLETION_XP = 300

# choice: (button, what happens, credits, standing with every faction, module)
CHOICES = {
    'open': ('Open the channel', 'Turn the core into a public relay.', 1000, 15, 'echo_lens'),
    'keep': ('Keep the core', 'Rebuild it into a shipboard rig.', 1000, 0, 'quiet_core'),
    'sell': ('Sell the core', 'The highest bidder takes it, no questions asked.', 4000, 0, None),
}
CHOICE_MODULES = {c[4] for c in CHOICES.values() if c[4]}

TITLES = ('A voice in the archive', 'Follow the echo', 'Build a receiver', 'Hold the array',
          'Find the silence', 'Break the Hush', 'What the crew left', 'Operation complete')
BRIEFINGS = (
    'The Silent Forge archive ends with a manifest: the survey crew boarded the evacuation ship Tern. No port ever '
    'logged her. The Archive has found a faint repeating signal on her old frequency, and it wants you to follow it.',
    'Tern dropped relay buoys as she ran. Find and scan all three, in any order. Each holds a piece of the same '
    'recording, and each says that something was following the ship and eating her signal.',
    'Together the recordings give a carrier wave, but no ship radio can hear it. Bring 6 shield parts and 4 engine '
    'parts to the home station, and the technicians will build a receiver.',
    'An abandoned listening array can pick up the carrier. Scan it, approach and power it up, then stay close while it '
    'listens. It pauses when you fly out of range. Whatever silenced Tern will hear it too.',
    'The array caught a voice: Tern is intact and her crew alive, hidden behind a jamming platform they named the '
    'Hush. Scan the source of the silence, approach it, and engage when you are ready.',
    'Three nodes feed the Hush, and it shrugs off most damage while any of them stands. Destroy the nodes first. It '
    'will rebuild two of them once, when badly hurt. You can retreat and return; it will still be here.',
    'The Hush is dead, and Tern is on the air for the first time in years. Her crew are on their way home. They leave '
    'you the platform\'s core, and the decision about what it becomes. Return to the home station.',
    'Tern docked to a full gallery. The survey crew have their names back, and the frontier has one less silence in '
    'it. What you did with the core is on record.',
)
ECHO_LINES = {
    'sys_1': 'Buoy 1: "...Tern to anyone. All nine of us aboard. The forge is sealed behind us..."',
    'sys_2': 'Buoy 2: "...our own beacon goes quiet a minute after we drop it. Something is following..."',
    'sys_3': 'Buoy 3: "...we are going where it is already silent. Listen for us there..."',
}


def install_operation_data(modules, enemies):
    modules['utility']['echo_lens'] = dict(name='Echo Lens', price=0, power=16, cpu=22, scan_mult=1.65,
        scan_cooldown_mult=.7, requires_expedition=True,
        desc='+65% scan range, 30% shorter scan cooldown. Earned in Long Echo.')
    modules['rig']['quiet_core'] = dict(name='Quiet Core', price=0, power=20, cpu=18, shield_regen=7,
        energy_regen=7, requires_expedition=True,
        desc='+7 shield/s, +7 energy/s. Earned in Long Echo.')
    enemies['hush_platform'] = dict(name='The Hush', hull=460, shield=180, speed=55, weapon='plasma_launcher',
        range=680, cooldown_mult=1.0, damage_mult=1.0, sprite='hollow_prophet.png', loot='sentinel',
        behavior='boss_cult', score=1100, boss=True)
    enemies['hush_node'] = dict(name='Hush Node', hull=85, shield=40, speed=0, weapon='pulse_laser', range=520,
        cooldown_mult=1.7, damage_mult=.7, sprite='sentinel_probe.png', loot='drone', behavior='guard', score=60)


def empty_operation():
    return {'stage': 0, 'echoes': [], 'hold': 0.0, 'groups': 0, 'choice': ''}


def operation_sites(system_id, stage):
    """The site keys this system holds at a stage of the story."""
    keys = []
    if system_id in ECHO_SYSTEMS and stage >= 1:
        keys.append('buoy')
    if system_id == ARRAY_SYSTEM and stage >= 3:
        keys.append('array')
    if system_id == HUSH_SYSTEM and stage >= 4:
        keys.append('hush')
    return keys


def site_identity(system_id, key):
    return f'{system_id}:echo:{key}'


def missing_sites(system, taken, present, stage, factory):
    """New sites for a system: `taken` are occupied positions, `present` the story ids already there."""
    names = {'buoy': 'Tern relay buoy', 'array': 'Abandoned listening array', 'hush': 'Source of the silence'}
    hints = {'buoy': 'Long Echo | scan to recover the recording', 'array': 'Long Echo | scan, then power it up',
             'hush': 'Long Echo | scan, then engage when ready'}
    made = []
    for key in operation_sites(system.system_id, stage):
        identity = site_identity(system.system_id, key)
        if identity in present:
            continue
        rng = random.Random(f'{system.system_id}:{system.seed}:long-echo:{key}')
        for _ in range(200):
            point = pygame.Vector2(rng.randint(900, 4700), rng.randint(900, 4700))
            if point.distance_to((2800, 2800)) > 900 and all(point.distance_to(p) > 250 for p in taken):
                break
        poi = factory(SITE_TYPES[key], point, 1, system.faction, hidden=True, name=names[key])
        poi.story_id = identity
        poi.reward_hint = hints[key]
        made.append(poi)
    return made


def validate_operation(raw, decoded, player, expedition):
    if not isinstance(raw, dict) or set(raw) != set(empty_operation()):
        raise ValueError('Missing or invalid story operation.')
    stage, echoes, hold, groups, choice = (raw[k] for k in ('stage', 'echoes', 'hold', 'groups', 'choice'))
    if type(stage) is not int or not 0 <= stage <= FINAL_STAGE:
        raise ValueError('Invalid story operation stage.')
    if stage and expedition['stage'] != 8:
        raise ValueError('Long Echo started before Silent Forge was complete.')
    if not isinstance(echoes, list) or any(e not in ECHO_SYSTEMS for e in echoes) or len(set(echoes)) != len(echoes):
        raise ValueError('Invalid story recordings.')
    if (stage == 0 and echoes) or (stage == 1 and len(echoes) >= len(ECHO_SYSTEMS)) or \
            (stage > 1 and len(echoes) != len(ECHO_SYSTEMS)):
        raise ValueError('Story recordings and stage disagree.')
    if type(hold) not in (int, float) or type(groups) is not int or not 0 <= groups <= len(HOLD_GROUPS):
        raise ValueError('Invalid array progress.')
    if (stage < 3 and (hold or groups)) or (stage == 3 and not 0 <= hold < HOLD_SECONDS) or \
            (stage > 3 and (hold != HOLD_SECONDS or groups != len(HOLD_GROUPS))) or (hold and not groups):
        raise ValueError('Array progress and stage disagree.')
    if type(choice) is not str or (stage == FINAL_STAGE) != (choice in CHOICES) or (stage < FINAL_STAGE and choice != ''):
        raise ValueError('Invalid story decision.')
    earned = {CHOICES[choice][4]} - {None} if choice else set()
    if player.owned_modules & CHOICE_MODULES != earned:
        raise ValueError('Story equipment does not match the decision.')
    bosses = []
    for sid, state in decoded.items():
        found = {}
        for poi in state['pois']:
            if ':echo:' in poi.story_id:
                if poi.story_id in found:
                    raise ValueError('Duplicate story site.')
                found[poi.story_id] = poi
        expected = {site_identity(sid, key): key for key in operation_sites(sid, stage)}
        if set(found) != set(expected):
            raise ValueError('Missing or misplaced story site.')
        for identity, key in expected.items():
            done = {'buoy': sid in echoes, 'array': stage >= 4, 'hush': stage >= 6}[key]
            if found[identity].type != SITE_TYPES[key] or found[identity].resolved != done:
                raise ValueError('Story site and progress disagree.')
        for enemy in state['enemies']:
            if enemy.kind in ('hush_platform', 'hush_node') and (stage != 5 or sid != HUSH_SYSTEM):
                raise ValueError('Unexpected story hostile.')
            if enemy.kind == 'hush_platform':
                bosses.append(enemy)
    if stage == 5 and (len(bosses) != 1 or not bosses[0].alive or bosses[0].hull <= 0):
        raise ValueError('The Hush is missing or duplicated.')
    return {'stage': stage, 'echoes': list(echoes), 'hold': float(hold), 'groups': groups, 'choice': choice}


class LongEchoMixin:
    def reset_operation_ui(self):
        self.operation_return = 'flight'

    # ------------------------------------------------------------------
    # Sites
    # ------------------------------------------------------------------
    def add_operation_sites(self, system, pois):
        """Add the story sites a system should hold now to its live list of sites."""
        from world import POI
        pois += missing_sites(system, [p.pos for p in pois], {p.story_id for p in pois}, self.operation['stage'], POI)

    def sync_operation_sites(self):
        """After the story moves on: create new sites here and in every system already visited."""
        from world import POI
        for index, system in enumerate(self.systems):
            if index == self.current_system:
                self.add_operation_sites(system, self.pois)
                continue
            state = self.system_states.get(system.system_id)
            if state:
                records = state['pois']
                made = missing_sites(system, [pygame.Vector2(r['pos']) for r in records],
                                     {r.get('story_id', '') for r in records}, self.operation['stage'], POI)
                records.extend(object_data(p) for p in made)

    def operation_site(self, key):
        """The live site in the current system, or None."""
        identity = site_identity(self.systems[self.current_system].system_id, key)
        return next((p for p in self.pois if p.story_id == identity), None)

    def operation_system(self):
        """System id the current objective is in."""
        stage = self.operation['stage']
        if stage == 1:
            here = self.systems[self.current_system].system_id
            left = [s for s in ECHO_SYSTEMS if s not in self.operation['echoes']]
            return here if here in left else left[0]
        return {3: ARRAY_SYSTEM, 4: HUSH_SYSTEM, 5: HUSH_SYSTEM}.get(stage, self.expedition['home'])

    def chart_systems(self, ids):
        for system in self.systems:
            if system.system_id in ids:
                system.discovered = True

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------
    def operation_available(self):
        return self.expedition['stage'] >= 8

    def operation_cost(self):
        return dict(RECEIVER_COST) if self.operation['stage'] == 2 else {}

    def story_cost(self):
        """Materials reserved for the next hand-in of whichever story is running."""
        return self.expedition_cost() or self.operation_cost()

    def near_operation_site(self, key):
        site = self.operation_site(key)
        return site is not None and not self.docked and self.player.pos.distance_to(site.pos) < site.radius + 75

    def operation_problem(self):
        """What stands between the player and the action button; '' when it is ready."""
        stage = self.operation['stage']
        if not self.operation_available():
            return 'Complete Operation Silent Forge first.'
        if stage in (0, 2, 6) and not self.home_station():
            return 'Dock at the home station for this step.'
        if stage == 1:
            return 'Scan all three relay buoys.'
        if stage == 2:
            missing = [f'{n - self.material_balance(k, True)} {k.replace("_", " ")}' for k, n in RECEIVER_COST.items()
                       if self.material_balance(k, True) < n]
            return 'Need ship / local hangar: ' + ', '.join(missing) + '.' if missing else ''
        if stage in (3, 4):
            key = 'array' if stage == 3 else 'hush'
            site = self.operation_site(key)
            if site is None:
                return f'Travel to {self.system_name(self.operation_system())}.'
            if not site.discovered:
                return 'Scan to find the ' + ('array.' if stage == 3 else 'source of the silence.')
            if self.operation['groups'] and stage == 3:
                return f'The array is listening. Stay within {HOLD_RADIUS} m.'
            if not self.near_operation_site(key):
                return 'Approach the ' + ('array to power it up.' if stage == 3 else 'site to engage the Hush.')
        if stage == 5:
            return 'Destroy the nodes, then the Hush.'
        if stage == FINAL_STAGE:
            return 'Operation complete. Your decision has been carried out.'
        return ''

    def advance_operation(self):
        """The action button for every stage except the scans (stage 1), the fight (5) and the decision (6)."""
        stage = self.operation['stage']
        problem = self.operation_problem()
        if problem or stage in (1, 5, 6, FINAL_STAGE):
            self.notify(problem or 'Choose what becomes of the core.', 4, YELLOW)
            return False
        if stage == 0:
            self.player.credits += ACCEPT_CREDITS
            self.chart_systems(ECHO_SYSTEMS)
            self.set_operation_stage(1)
        elif stage == 2:
            if not self.pay_cost(RECEIVER_COST, for_mission=True):
                return False
            self.player.credits += RECEIVER_CREDITS
            self.chart_systems((ARRAY_SYSTEM,))
            self.set_operation_stage(3)
        elif stage == 3:
            self.spawn_hold_group()
            self.open_menu('flight')
            self.autosave('Long Echo array powered')
        elif stage == 4:
            self.engage_hush()
        return True

    def set_operation_stage(self, stage):
        self.log_story('Operation Long Echo', TITLES[stage - 1], stage - 1)
        self.operation['stage'] = stage
        self.sync_operation_sites()
        self.player.recalculate_stats()
        self.autosave('Long Echo milestone')
        self.notify('Long Echo: ' + TITLES[stage] + '.', 5, GREEN)

    def scan_operation_sites(self):
        """Part of every scanner pulse: reveal story sites and read the buoys."""
        stage = self.operation['stage']
        if not 1 <= stage <= 4:
            return
        for key in ('buoy', 'array', 'hush'):
            site = self.operation_site(key)
            if site is None or site.resolved or site.pos.distance_to(self.player.pos) > self.scan_reach():
                continue
            site.discovered = True
            if key == 'buoy' and stage == 1:
                sid = self.systems[self.current_system].system_id
                site.resolved = True
                self.operation['echoes'].append(sid)
                self.notify(ECHO_LINES[sid], 9, CYAN)
                if len(self.operation['echoes']) == len(ECHO_SYSTEMS):
                    self.set_operation_stage(2)
                else:
                    self.autosave('Long Echo recording')

    # ------------------------------------------------------------------
    # The array
    # ------------------------------------------------------------------
    def spawn_hold_group(self):
        site = self.operation_site('array')
        group = HOLD_GROUPS[self.operation['groups']]
        rng = random.Random(f'{self.session_id}:long-echo:{self.operation["groups"]}')
        heading = pygame.Vector2(1, 0).rotate(rng.uniform(0, 360))
        for i, kind in enumerate(group):
            self.spawn_enemy(kind, site.pos + heading.rotate(i * 28 - 28) * 720, 2, elite=False)
        self.operation['groups'] += 1
        self.notify(f'Contacts converging on the array: group {self.operation["groups"]} of {len(HOLD_GROUPS)}.', 4, YELLOW)

    def holding_array(self):
        site = self.operation_site('array')
        return (self.operation['stage'] == 3 and self.operation['groups'] > 0 and site is not None and not self.docked
                and self.player.hull > 0 and self.player.pos.distance_to(site.pos) <= HOLD_RADIUS)

    def update_operation(self, dt):
        """Every flight frame: the array listens, and the Hush draws on its nodes."""
        if self.operation['stage'] == 5:
            self.update_hush()
        if not self.holding_array():
            return
        op = self.operation
        op['hold'] = min(HOLD_SECONDS, op['hold'] + dt)
        if op['groups'] < len(HOLD_GROUPS) and op['hold'] >= HOLD_SECONDS * op['groups'] / len(HOLD_GROUPS):
            self.spawn_hold_group()
        if op['hold'] >= HOLD_SECONDS:
            self.operation_site('array').resolved = True
            self.chart_systems((HUSH_SYSTEM,))
            self.set_operation_stage(4)
            self.notify('Array: "...this is Tern. We are here. We have always been here..."', 9, CYAN)

    # ------------------------------------------------------------------
    # The Hush
    # ------------------------------------------------------------------
    def spawn_nodes(self, center, count):
        for i in range(count):
            self.spawn_enemy('hush_node', center + pygame.Vector2(0, -270).rotate(360 * i / count), 1, elite=False)

    def engage_hush(self):
        site = self.operation_site('hush')
        self.spawn_nodes(site.pos, NODE_COUNT)
        self.spawn_enemy('hush_platform', site.pos, 2)
        self.operation['stage'] = 5
        self.target = ('enemy', self.enemies[-1])
        self.stop_extraction()
        self.update_hush()
        self.open_menu('flight')
        self.autosave('Long Echo: Hush engaged')
        self.notify('The Hush wakes. Destroy its nodes to break its guard.', 5, YELLOW)

    def hush(self):
        return next((e for e in self.enemies if e.kind == 'hush_platform' and e.alive), None)

    def hush_nodes(self):
        return [e for e in self.enemies if e.kind == 'hush_node' and e.alive]

    def update_hush(self):
        boss = self.hush()
        if boss is None:
            return
        if boss.hull <= boss.hull_max / 2 and boss.special_cd > 0:
            boss.special_cd = 0.0        # Saved with the ship, so it rebuilds only once.
            self.spawn_nodes(boss.pos, 2)
            self.notify('The Hush rebuilds two nodes.', 4, YELLOW)
        boss.guarded = bool(self.hush_nodes())

    def operation_enemy_defeated(self, enemy):
        if enemy.kind != 'hush_platform' or self.operation['stage'] != 5:
            return
        for node in self.hush_nodes():
            node.hull, node.alive = 0, False
        self.enemies = [e for e in self.enemies if e.kind != 'hush_node']
        self.operation_site('hush').resolved = True
        self.set_operation_stage(6)
        self.notify('The Hush falls silent. Tern: "We can hear you. We can hear everyone."', 9, CYAN)

    def draw_operation_effects(self):
        """The array's range while it listens, and the beams that guard the Hush."""
        if self.operation['stage'] == 3 and self.operation['groups']:
            site = self.operation_site('array')
            if site:
                color = CYAN if self.holding_array() else YELLOW
                draw.circle(self.screen, color, site.pos - self.camera, HOLD_RADIUS, 2)
        boss = self.hush() if self.operation['stage'] == 5 else None
        if boss and boss.guarded:
            for node in self.hush_nodes():
                draw.line(self.screen, CYAN, node.pos - self.camera, boss.pos - self.camera, 2)
            draw.circle(self.screen, CYAN, boss.pos - self.camera, boss.radius + 16, 3)

    # ------------------------------------------------------------------
    # The decision
    # ------------------------------------------------------------------
    def request_operation_choice(self, choice):
        if self.operation['stage'] != 6 or self.operation_problem():
            return
        title, effect = CHOICES[choice][:2]
        self.ask(title + '?', f'{effect} You receive: {self.choice_reward(choice)}. This cannot be changed later.',
                 lambda: self.choose_operation_ending(choice))

    def choose_operation_ending(self, choice):
        if self.operation['stage'] != 6 or choice not in CHOICES or self.operation_problem():
            return False
        title, effect, credits, standing, module = CHOICES[choice]
        self.player.credits += credits
        self.record_stat('credits_earned', credits, check=False)
        if module:
            self.player.owned_modules.add(module)
        if standing:
            for faction in self.reputation['standings']:
                self.change_reputation(faction, standing, 'Long Echo: opened the channel')
        self.operation['choice'] = choice
        self.gain_xp(COMPLETION_XP)
        self.play_sound('reward')
        self.set_operation_stage(FINAL_STAGE)
        self.write_log('story', f'Operation Long Echo: {title}. {effect}')
        self.check_achievements()
        return True

    def choice_reward(self, choice):
        from game_data import MODULES
        _, _, credits, standing, module = CHOICES[choice]
        parts = [f'{credits:,} cr']
        if standing:
            parts.append(f'+{standing} standing with every faction')
        if module:
            item = next(m[module] for m in MODULES.values() if module in m)
            parts.append(item['name'])
        return ', '.join(parts)

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def story_label(self):
        return STORY_NAMES[self.current_story()]

    def current_story(self):
        """The one you follow. The ending comes forward once nothing else is in progress."""
        if self.finale['followed'] or self.ashfall['followed']:
            return 'finale' if self.finale['followed'] else 'ashfall'
        story = 'operation' if self.operation_available() else 'expedition'
        stage, last = (self.operation['stage'], FINAL_STAGE) if story == 'operation' else (self.expedition['stage'], 8)
        return 'finale' if self.finale['warden'] and stage in (0, last) else story

    def open_story(self):
        """Open whichever story operation is current."""
        {'finale': self.open_finale, 'ashfall': self.open_ashfall, 'operation': self.open_operation, 'expedition': self.open_expedition}[self.current_story()]()

    def open_operation(self):
        if self.state != 'expedition':
            self.operation_return = self.state
        elif self.expedition_return != 'operation':
            self.operation_return = self.expedition_return
        self.show_map = False
        self.open_menu('operation')

    def operation_progress(self):
        op, stage = self.operation, self.operation['stage']
        if stage == 1:
            left = [self.system_name(s) for s in ECHO_SYSTEMS if s not in op['echoes']]
            return f'Recordings {len(op["echoes"])}/{len(ECHO_SYSTEMS)} | Remaining: ' + ', '.join(left)
        if stage == 2:
            return 'Deliver ' + ', '.join(f'{self.mission_material_total(k):g}/{n} {k.replace("_", " ")}'
                                          for k, n in RECEIVER_COST.items())
        if stage == 3:
            if not op['groups']:
                return f'{self.system_name(ARRAY_SYSTEM)}: find the array and power it up'
            return f'Listening {int(op["hold"])}/{int(HOLD_SECONDS)} s' + \
                ('' if self.holding_array() else f' | PAUSED: return within {HOLD_RADIUS} m')
        if stage == 4:
            return f'{self.system_name(HUSH_SYSTEM)}: find the source of the silence'
        if stage == 5:
            if self.hush() is None:
                return f'Return to {self.system_name(HUSH_SYSTEM)}; the Hush is still active'
            nodes = len(self.hush_nodes())
            return f'Guarded: {nodes} node{"s" if nodes != 1 else ""} left' if nodes else 'Exposed: attack the Hush'
        if stage == FINAL_STAGE:
            return f'Decision: {CHOICES[op["choice"]][0]}. Received {self.choice_reward(op["choice"])}.'
        return {0: 'Accept at the home station', 6: 'Return to the home station and decide'}[stage]

    def track_operation(self):
        """Fly the objective: set a waypoint here, or point at the system to jump to."""
        self.follow_story('')
        self.docked = False
        stage, sid = self.operation['stage'], self.operation_system()
        if self.systems[self.current_system].system_id != sid:
            self.route_home()
            self.notify(f'Return to the local station/beacon, then jump to {self.system_name(sid)}.', 5, CYAN)
            return
        if stage == 5 and self.hush():
            enemy = (self.hush_nodes() or [self.hush()])[0]
            self.target = ('enemy', enemy)
            self.set_waypoint(enemy.name, enemy.pos)
            return
        site = self.operation_site({1: 'buoy', 3: 'array', 4: 'hush'}.get(stage, ''))
        if site:
            site.discovered = True
            self.target = ('poi', site)
            self.set_waypoint(site.name, site.pos)
        else:
            self.set_waypoint('Long Echo home station', self.station_pos)

    def menu_operation(self):
        stage = self.operation['stage']
        self.page_panel('Operation: Long Echo', f'Home: {self.system_name(self.expedition["home"])} | '
                                                'Progress and rewards are saved with your campaign.')
        self.button((912, 45, 286, 40), 'Silent Forge record', self.open_expedition)
        self.button((640, 45, 260, 40), 'The Last Lantern', self.open_ashfall)
        draw.rect(self.screen, CARD, (76, 132, 710, 456), border_radius=10)
        self.text(TITLES[stage], 94, 146, 672, CYAN)
        self.text(BRIEFINGS[stage], 94, 184, 672, WHITE, self.font, 6)
        self.text(self.operation_progress(), 94, 372, 672, GREEN, self.small, 2)
        problem = self.operation_problem()
        for index, title in enumerate(TITLES[1:FINAL_STAGE], 1):
            color = GREEN if stage > index else CYAN if stage == index else DIM
            prefix = 'DONE' if stage > index else 'NOW' if stage == index else str(index)
            self.text(f'{prefix} / {title}', 810, 150 + (index - 1) * 57, 376, color, self.small, 2)
        if stage == 6:
            for i, (choice, (title, *_)) in enumerate(CHOICES.items()):
                y = 426 + i * 53
                self.button((94, y, 246, 46), title, lambda c=choice: self.request_operation_choice(c), enabled=not problem)
                self.text(self.choice_reward(choice), 352, y - 1, 424, DIM, self.small, 2)
        else:
            reward = {0: f'{ACCEPT_CREDITS} cr on acceptance', 2: f'{RECEIVER_CREDITS} cr on delivery',
                      5: 'Normal boss loot, then a decision about its core'}.get(stage, '')
            self.text(reward, 94, 446, 672, CYAN, self.small)
            self.text(problem or 'Ready to complete this step.', 94, 490, 672, YELLOW, self.small, 2)
        labels = {0: 'Accept operation', 2: 'Deliver parts / build receiver', 3: 'Power up the array', 4: 'Engage the Hush'}
        waiting = {6: 'Choose above' if not problem else 'Return to the home station', FINAL_STAGE: 'Operation complete'}
        self.button((76, 604, 205, 44), 'Back', self.back)
        self.button((297, 604, 320, 44), 'Track objective', self.track_operation,
                    enabled=self.operation_available() and stage < FINAL_STAGE)
        self.button((634, 604, 564, 44), labels.get(stage, waiting.get(stage, 'Objective in progress')),
                    self.advance_operation, enabled=stage in labels and not problem, accent=True)

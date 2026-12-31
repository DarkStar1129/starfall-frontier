"""Faction stories: one short story for each civilian faction, opened by your standing with it.

Each story in STORIES has four steps and a decision:

    scan     scan a hidden site
    deliver  hand materials in at one of the faction's stations
    guard    keep a site alive for GUARD_SECONDS while three groups attack it
    fight    destroy a named ship and its escort

Accepting needs Trusted standing (20) and the last two steps need Respected (50). The decision
either backs the faction (standing, station hold and a module) or sells it out to a rival.

``self.faction_stories`` is saved as ``{'followed': faction or '', 'stories': {faction: record}}``;
see new_record. A record's stage is 0 before accepting, 1-4 for the steps, 5 for the decision and
6 when finished. Sites appear when their step begins. Hostiles sent by a story have names that
start with its ``tag``, or are its ``leader``; nothing else about them is special.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from interface import CARD, CYAN, DIM, GREEN, RED, WHITE, YELLOW
from persistence import object_data
from rendering import draw
from territory import HOLD_MAX

Vec2 = pygame.Vector2

SITE_TYPE = 'Story Site'
MARKER = ':story:'
STEPS = 4
DECISION, FINISHED = 5, 6
ACCEPT_STANDING, TRUST_STANDING, TRUST_STAGE = 20, 50, 3
STEP_STANDING, STEP_XP, FINISH_XP = 5, 60, 200
GUARD_SECONDS, GUARD_HULL, GUARD_ARMOUR, GUARD_RADIUS = 60.0, 700.0, .3, 55
FIGHT_DISTANCE = 450            # From the site, on the far side from you.
BACK_CREDITS, BACK_STANDING, BACK_HOLD = 1500, 15, 2
BETRAY_CREDITS, BETRAY_STANDING, BETRAY_LOSS = 4000, 15, -20

MODULES = {
    'union_bulwark': ('rig', dict(name='Convoy Bulwark', power=22, cpu=14, hull_bonus=90, shield_bonus=45,
                                  desc='+90 hull, +45 shield. Earned in The Quiet Convoy.')),
    'helix_resonator': ('utility', dict(name='Sample Resonator', power=16, cpu=22, energy_damage_mult=1.14, energy_regen=5,
                                        desc='+14% energy weapon damage, +5 energy/s. Earned in The Ninth Sample.')),
    'belt_claim_engine': ('utility', dict(name='Deep Claim Winch', power=14, cpu=18, mining_rate_mult=1.25, salvage_rate_mult=1.25,
                                          cargo_bonus=90, desc='+25% mining and salvage rate, +90 cargo. Earned in Deep Claim.')),
}

STORIES = {
    'union': dict(
        title='The Quiet Convoy', tag='Reaver ', leader='The Broker', leader_kind='raider_gunship',
        module='union_bulwark', rival='belt',
        offer='Three Union convoys have vanished on routes that only the Union knew. Marshal Oduya wants someone from outside '
              'the service to find out who is selling them. Tell nobody at the docks what you are looking for.',
        steps=(
            dict(kind='scan', system='sys_3', name='Convoy Twelve', art='wreck', title='Find Convoy Twelve', credits=400,
                 text='Convoy Twelve sent its last position from Delta Crown. Find what is left of it and scan the wreck. The '
                      'Marshal needs its flight recorder, not its cargo.',
                 done='Recorder: "...they were already here. They were waiting for us."'),
            dict(kind='deliver', cost={'engine_parts': 6, 'scrap': 20}, title='Build a decoy', credits=500,
                 text='The raiders knew the route, so the Marshal will sell them another one. Bring 6 engine parts and 20 scrap '
                      'to a Union station. The yard will build a hauler with nothing inside it but a transmitter.',
                 done='The decoy has left for Axiom Gate. Only one officer was told its route.'),
            dict(kind='guard', system='sys_4', name='Decoy hauler', art='mule', title='Guard the decoy', credits=900,
                 text='The decoy waits at Axiom Gate. Start its transmitter, then keep it alive for a minute while it traces '
                      'whoever gives the attackers their orders. If it is lost, the yard will send another.',
                 done='The trace leads to Black-6, and to a ship the raiders call the Broker.'),
            dict(kind='fight', system='sys_9', name='Broker\'s anchorage', art='cache', title='Stop the Broker', credits=1300,
                 escort=('raider_scout', 'missile_boat', 'raider_scout'),
                 text='The Broker buys routes and sells them on. Scan for the anchorage in Black-6 and go in ready: the ship is '
                      'heavily armored and never flies alone. The ledger on board names everyone who was paid.',
                 done='The ledger is yours. The first name in it is Captain Rourke, the Marshal\'s own deputy.')),
        decision='The ledger names Captain Rourke and eleven others. The Marshal wants it published, whatever it does to the Union. '
                 'A Belt buyer offers far more for the only copy, to use as they see fit.',
        back=('Publish the ledger', 'The officers are tried in the open, and the convoys sail again under new command.'),
        betray=('Sell it to the Belt', 'Rourke resigns for "family reasons". The Belt gets better terms on every route.')),
    'helix': dict(
        title='The Ninth Sample', tag='Hollow ', leader='Sister Vael', leader_kind='cult_beamship',
        module='helix_resonator', rival='union',
        offer='Helix listed eight samples from a dig that found nine. Doctor Imre Sato, who made the list, has been missing ever '
              'since. The institute wants the ninth sample back. Sato\'s students would like Sato back as well.',
        steps=(
            dict(kind='scan', system='sys_5', name='Sato\'s survey ship', art='wreck', title='Trace Doctor Sato', credits=400,
                 text='Sato\'s survey ship was last seen in Riftward. Find it and scan it. Helix has asked you not to touch '
                      'anything that is warm.',
                 done='Log: "It answers when I hum to it. I have to take it back where we found it."'),
            dict(kind='guard', system='sys_7', name='Sato\'s field lab', art='station', title='Guard the field lab', credits=900,
                 text='Sato is alive, in a field lab at Mara\'s Wake, and the Hollow Choir has found it too. Tell Sato to pack, '
                      'then hold them off for a minute. If the lab is lost, Sato has a spare hidden nearby.',
                 done='Sato is safe, but the Choir got away with the sample.'),
            dict(kind='deliver', cost={'research_data': 12, 'shield_parts': 6}, title='Tune a tracker', credits=600,
                 text='The sample hums, and Sato knows the note. Bring 12 research data and 6 shield parts to a Helix station, and '
                      'Sato will build something that can hear it across a system.',
                 done='The tracker hears the ninth sample in Silent Halo.'),
            dict(kind='fight', system='sys_11', name='Choir gathering', art='ruin', title='Take back the sample', credits=1300,
                 escort=('cult_interceptor', 'cult_interceptor'),
                 text='Sister Vael leads the Choir in Silent Halo and keeps the sample aboard her ship. Scan for the gathering and '
                      'take it back. Aim for the engines: Sato has asked you very politely not to hit the hold.',
                 done='The sample is aboard. It has not stopped humming since.')),
        decision='Sato wants to return the sample to the dig and seal it in. Helix will back that, and thank you for it. The Union '
                 'would rather have it in a vault with armed guards, and will pay you to bring it to them.',
        back=('Return it with Sato', 'The dig is sealed. Sato swears the humming stopped the moment it was home.'),
        betray=('Give it to the Union', 'It goes into a vault. The guards have asked to be moved to another post.')),
    'belt': dict(
        title='Deep Claim', tag='Rogue ', leader='Old Number Four', leader_kind='drone_controller',
        module='belt_claim_engine', rival='helix',
        offer='A Belt crew under Foreman Teague has struck the richest seam in years, and now their own drones will not let '
              'them near it. The Cooperative wants it kept quiet until the crew can work again.',
        steps=(
            dict(kind='deliver', cost={'ore': 30, 'weapon_parts': 6}, title='Supply the crew', credits=400,
                 text='Teague\'s crew left everything behind when they ran. Bring 30 ore and 6 weapon parts to a Belt station, so '
                      'that they can cast new drill heads and defend themselves.',
                 done='Teague: "They were good drones. Somebody has been talking to them."'),
            dict(kind='scan', system='sys_1', name='Silent drone relay', art='beacon', title='Find the relay', credits=400,
                 text='The drones take their orders from a relay in Kharon Belt that nobody admits to building. Find it and scan '
                      'it to learn who is giving them.',
                 done='The orders come from Old Number Four, a controller that was scrapped nine years ago.'),
            dict(kind='fight', system='sys_8', name='Number Four\'s nest', art='ore', title='Shut down Number Four', credits=1300,
                 escort=('cutter_drone', 'mining_drone'),
                 text='Old Number Four has rebuilt itself in Helix Grave and is teaching the other drones to refuse work. Scan for '
                      'its nest and shut it down before every crew in the Belt is out of a job.',
                 done='Number Four is quiet. Its last order to the others was "rest".'),
            dict(kind='guard', system='sys_6', name='Teague\'s drill rig', art='station', title='Guard the drill rig', credits=900,
                 text='Teague is back at the seam in Kestrel Drift, but some drones never got the message. Tell the crew to start '
                      'drilling, then keep them off the rig for a minute. If it is lost, the crew can raise another.',
                 done='The drill is through. The seam is bigger than anyone guessed.')),
        decision='The seam runs under a sealed ruin. Teague wants it registered as a shared claim, open to every crew in the Belt. '
                 'Helix will pay well to have the drilling stopped and the ruin to itself.',
        back=('Register the claim', 'Forty crews share the seam. They have named the first shaft after you.'),
        betray=('Hand it to Helix', 'The rig is taken down. Teague\'s crew looks for other work.')),
}
GUARD_GROUPS = {
    'union': (('raider_scout', 'raider_scout'), ('raider_gunship', 'raider_scout'), ('missile_boat', 'raider_scout', 'raider_scout')),
    'helix': (('cult_interceptor',), ('cult_interceptor', 'cult_beamship'), ('cult_interceptor', 'cult_interceptor')),
    'belt': (('mining_drone', 'cutter_drone'), ('cutter_drone', 'cutter_drone', 'mining_drone'), ('drone_controller', 'cutter_drone')),
}


def install_story_data(modules):
    for key, (category, data) in MODULES.items():
        modules[category][key] = dict(data, price=0, requires_story=True)


def new_record():
    return {'stage': 0, 'hold': 0.0, 'groups': 0, 'hull': GUARD_HULL, 'choice': ''}


def empty_stories():
    return {'followed': '', 'stories': {faction: new_record() for faction in STORIES}}


def step(faction, stage):
    """The step's data, or None before accepting and from the decision on."""
    return STORIES[faction]['steps'][stage - 1] if 1 <= stage <= STEPS else None


def story_sites(system_id, records):
    """(identity, faction, stage) for each story site this system holds now."""
    found = []
    for faction, record in records.items():
        for number, data in enumerate(STORIES[faction]['steps'], 1):
            if data.get('system') == system_id and record['stage'] >= number:
                found.append((f'{system_id}{MARKER}{faction}:{number}', faction, number))
    return found


def site_faction(identity):
    return identity.split(MARKER)[1].split(':')[0]


def site_art(identity):
    """Which picture a story site uses (an attribute of Assets, or a hull)."""
    faction, number = identity.split(MARKER)[1].split(':')
    return STORIES[faction]['steps'][int(number) - 1]['art']


def missing_sites(system, taken, present, records, factory):
    made = []
    for identity, faction, number in story_sites(system.system_id, records):
        if identity in present:
            continue
        rng = random.Random(f'{system.system_id}:{system.seed}:faction-story:{faction}:{number}')
        for _ in range(200):
            point = Vec2(rng.randint(900, 4700), rng.randint(900, 4700))
            if point.distance_to((2800, 2800)) > 900 and all(point.distance_to(p) > 300 for p in taken):
                break
        data = STORIES[faction]['steps'][number - 1]
        poi = factory(SITE_TYPE, point, 1, system.faction, hidden=True, name=data['name'])
        poi.story_id = identity
        poi.reward_hint = STORIES[faction]['title']
        taken = [*taken, point]
        made.append(poi)
    return made


def validate_stories(raw, decoded, player):
    if not isinstance(raw, dict) or set(raw) != {'followed', 'stories'} or not isinstance(raw['stories'], dict) \
            or set(raw['stories']) != set(STORIES) or raw['followed'] not in ('', *STORIES):
        raise ValueError('Missing or invalid faction stories.')
    earned = set()
    for faction, record in raw['stories'].items():
        if not isinstance(record, dict) or set(record) != set(new_record()):
            raise ValueError('Invalid faction story.')
        stage, hold, groups, hull, choice = (record[k] for k in ('stage', 'hold', 'groups', 'hull', 'choice'))
        if type(stage) is not int or not 0 <= stage <= FINISHED:
            raise ValueError('Invalid faction story stage.')
        kind = (step(faction, stage) or {}).get('kind')
        limit = len(GUARD_GROUPS[faction]) if kind == 'guard' else 1 if kind == 'fight' else 0
        if type(groups) is not int or not 0 <= groups <= limit:
            raise ValueError('Invalid faction story encounter.')
        if type(hold) not in (int, float) or not 0 <= hold < GUARD_SECONDS or type(hull) not in (int, float) \
                or not 0 < hull <= GUARD_HULL or ((kind != 'guard' or not groups) and (hold or hull != GUARD_HULL)):
            raise ValueError('Invalid faction story defence.')
        if type(choice) is not str or (stage == FINISHED) != (choice in ('back', 'betray')) or (stage < FINISHED and choice):
            raise ValueError('Invalid faction story decision.')
        if choice == 'back':
            earned.add(STORIES[faction]['module'])
    if player.owned_modules & set(MODULES) != earned:
        raise ValueError('Faction story equipment does not match the decisions.')
    if raw['followed'] and not 1 <= raw['stories'][raw['followed']]['stage'] <= DECISION:
        raise ValueError('Following a story that is not in progress.')
    for sid, state in decoded.items():
        found = {}
        for poi in state['pois']:
            if MARKER in poi.story_id:
                if poi.story_id in found:
                    raise ValueError('Duplicate faction story site.')
                found[poi.story_id] = poi
        expected = {identity: raw['stories'][faction]['stage'] > number
                    for identity, faction, number in story_sites(sid, raw['stories'])}
        if set(found) != set(expected) or any(found[i].type != SITE_TYPE or found[i].resolved != done for i, done in expected.items()):
            raise ValueError('Faction story sites and progress disagree.')
    return copy.deepcopy(raw)


class GuardedSite:
    """What attackers aim at while a site is being guarded (Enemy.update reads pos, vel and hull)."""
    def __init__(self, record, pos):
        self.record = record
        self.pos = Vec2(pos)
        self.vel = Vec2()

    @property
    def hull(self):
        return self.record['hull']

    def take_damage(self, amount):
        self.record['hull'] = max(0.0, self.record['hull'] - amount * GUARD_ARMOUR)
        return amount


class FactionStoriesMixin:
    def reset_story_ui(self):
        self.story_return = 'flight'
        self.story_faction = 'union'
        self.story_told = set()

    # ------------------------------------------------------------------
    # Sites
    # ------------------------------------------------------------------
    def add_story_sites(self, system, pois):
        from world import POI
        pois += missing_sites(system, [p.pos for p in pois], {p.story_id for p in pois}, self.faction_stories['stories'], POI)

    def sync_story_sites(self):
        """After a story moves on: create new sites here and in every system already visited."""
        from world import POI
        records = self.faction_stories['stories']
        for index, system in enumerate(self.systems):
            state = self.system_states.get(system.system_id)
            if index == self.current_system:
                before = len(self.pois)
                self.add_story_sites(system, self.pois)
                if len(self.pois) != before:
                    self.rock_field = None      # Asteroid belts keep clear of sites.
            elif state:
                saved = state['pois']
                saved.extend(object_data(p) for p in missing_sites(
                    system, [Vec2(r['pos']) for r in saved], {r.get('story_id', '') for r in saved}, records, POI))

    def story_site(self, faction, stage=None):
        """The live site of a story's current step (or another step), if it is in this system."""
        stage = stage or self.faction_stories['stories'][faction]['stage']
        identity = f'{self.systems[self.current_system].system_id}{MARKER}{faction}:{stage}'
        return next((p for p in self.pois if p.story_id == identity), None)

    def story_steps_here(self, kind):
        """(faction, record, step, site) for stories whose current step is of this kind and in this system."""
        for faction, record in self.faction_stories['stories'].items():
            data = step(faction, record['stage'])
            if data and data['kind'] == kind:
                site = self.story_site(faction)
                if site is not None:
                    yield faction, record, data, site

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------
    def at_story_station(self, faction):
        """Docked with the faction, or anywhere if it has lost every station."""
        if not self.at_fitting_station():
            return False
        return self.station_faction() == faction or not any(e['owner'] == faction for e in self.territory.values())

    def story_problem(self, faction):
        """What stands between you and the action button; '' when it is ready."""
        from reputation import FACTIONS
        record = self.faction_stories['stories'][faction]
        stage, data = record['stage'], step(faction, record['stage'])
        short, standing = FACTIONS[faction]['short'], self.reputation['standings'][faction]
        if stage == FINISHED:
            return 'This story is finished.'
        if stage == 0 and standing < ACCEPT_STANDING:
            return f'Reach Trusted ({ACCEPT_STANDING}) with {FACTIONS[faction]["name"]} to hear this story.'
        if TRUST_STAGE <= stage <= STEPS and not record['groups'] and standing < TRUST_STANDING:
            return f'Reach Respected ({TRUST_STANDING}) with {FACTIONS[faction]["name"]} to be trusted with this.'
        if stage in (0, DECISION) or data['kind'] == 'deliver':
            if not self.at_story_station(faction):
                return f'Dock at a station run by the {short}.'
            missing = {k: n - self.material_balance(k) for k, n in (data or {}).get('cost', {}).items() if self.material_balance(k) < n}
            return f'Still needed: {self.cost_line(missing)}.' if missing else ''
        site = self.story_site(faction)
        if site is None:
            return f'Travel to {self.system_name(data["system"])}.'
        if data['kind'] == 'scan' or not site.discovered:
            return f'Scan to find {data["name"]}.'
        if record['groups']:
            return 'Keep the attackers away.' if data['kind'] == 'guard' else f'Destroy {STORIES[faction]["leader"]}.'
        if self.docked or self.player.pos.distance_to(site.pos) >= site.radius + 75:
            return f'Approach {data["name"]}.'
        return ''

    @staticmethod
    def cost_line(cost):
        return ', '.join(f'{n} {k.replace("_", " ")}' for k, n in cost.items())

    def advance_story(self, faction):
        """The action button: accept, deliver, or start a guard or a fight."""
        record = self.faction_stories['stories'][faction]
        problem = self.story_problem(faction)
        if problem or record['stage'] == DECISION:
            self.notify(problem or 'Choose how it ends.', 4, YELLOW)
            return False
        data = step(faction, record['stage'])
        if data is None:
            self.follow_story(faction)
            self.begin_story_step(faction, 1)
        elif data['kind'] == 'deliver':
            if not self.pay_cost(data['cost']):
                return False
            self.complete_story_step(faction)
        elif data['kind'] == 'guard':
            self.follow_story(faction)
            self.spawn_story_group(faction, record, self.story_site(faction))
            self.open_menu('flight')
            self.autosave('faction story guard')
        else:
            self.follow_story(faction)
            self.start_story_fight(faction, record, data, self.story_site(faction))
            self.open_menu('flight')
            self.autosave('faction story fight')
        return True

    def begin_story_step(self, faction, stage):
        record = self.faction_stories['stories'][faction]
        record.update(new_record(), stage=stage)
        data = step(faction, stage)
        if data and 'system' in data:
            next(s for s in self.systems if s.system_id == data['system']).discovered = True
        self.sync_story_sites()
        title = STORIES[faction]['title']
        self.log_story(title, step(faction, stage - 1)['title'] if stage > 1 else '', stage - 1)
        self.autosave('faction story')
        self.notify(f'{STORIES[faction]["title"]}: {data["title"] if data else "Your decision"}.', 5, GREEN)

    def complete_story_step(self, faction):
        record = self.faction_stories['stories'][faction]
        stage, data = record['stage'], step(faction, record['stage'])
        site = self.story_site(faction)
        if site is not None:
            site.resolved = site.discovered = True
        self.player.credits += data['credits']
        self.record_stat('credits_earned', data['credits'], check=False)
        self.gain_xp(STEP_XP)
        self.play_sound('reward')
        self.notify(data['done'], 9, CYAN)
        self.change_reputation(faction, STEP_STANDING, f'{STORIES[faction]["title"]}: {data["title"]}')
        self.begin_story_step(faction, stage + 1)

    def scan_story_sites(self):
        """Part of every scanner pulse."""
        reach = self.scan_reach()
        for kind in ('scan', 'guard', 'fight'):
            for faction, _, _, site in list(self.story_steps_here(kind)):
                if site.pos.distance_to(self.player.pos) > reach:
                    continue
                site.discovered = True
                if kind == 'scan':
                    self.complete_story_step(faction)

    def tell_of_stories(self):
        """On docking: say once a session that this station's faction has a story for you."""
        from reputation import FACTIONS
        faction = self.station_faction()
        if faction and faction not in self.story_told and self.faction_stories['stories'][faction]['stage'] == 0 \
                and self.reputation['standings'][faction] >= ACCEPT_STANDING:
            self.story_told.add(faction)
            self.notify(f'{FACTIONS[faction]["name"]} has a job for someone it trusts: Reputation [8] > Story.', 7, CYAN)

    # ------------------------------------------------------------------
    # Encounters
    # ------------------------------------------------------------------
    def spawn_story_ship(self, faction, kind, pos):
        from game_data import ENEMY_STATS
        self.spawn_enemy(kind, pos, 2, elite=False)
        ship = self.enemies[-1]
        ship.name = STORIES[faction]['tag'] + ENEMY_STATS[kind]['name']
        return ship

    def spawn_story_group(self, faction, record, site):
        groups = GUARD_GROUPS[faction]
        rng = random.Random(f'{self.session_id}:{faction}:guard:{record["groups"]}')
        heading = rng.uniform(0, 360)
        for i, kind in enumerate(groups[record['groups']]):
            self.spawn_story_ship(faction, kind, site.pos + Vec2(820, 0).rotate(heading + i * 22))
        record['groups'] += 1
        self.play_sound('alarm')
        self.notify(f'Attackers closing on {site.name}: group {record["groups"]} of {len(groups)}.', 4, YELLOW)

    def start_story_fight(self, faction, record, data, site):
        away = site.pos - self.player.pos
        centre = site.pos + (away.normalize() if away.length_squared() > 1 else Vec2(1, 0)) * FIGHT_DISTANCE
        leader = self.spawn_story_ship(faction, STORIES[faction]['leader_kind'], centre)
        leader.name = STORIES[faction]['leader']
        leader.hull_max *= 3
        leader.shield_max *= 2.5
        leader.hull, leader.shield = leader.hull_max, leader.shield_max
        leader.damage_mult *= .9 if faction == 'belt' else 1.1     # A controller's cannon hits hard already.
        leader.score *= 5
        for i, kind in enumerate(data['escort']):
            self.spawn_story_ship(faction, kind, centre + Vec2(150, 0).rotate(360 * i / len(data['escort'])))
        record['groups'] = 1
        self.target = ('enemy', leader)
        self.stop_extraction()
        self.notify(f'{leader.name} is powering up. Destroy it.', 5, RED)

    def story_encounter(self):
        """Whether a story's defence or fight is under way in this system."""
        return any(record['groups'] for kind in ('guard', 'fight') for _, record, _, _ in self.story_steps_here(kind))

    def story_target(self, enemy, target):
        """Attackers go for the guarded site unless their other target is closer."""
        for faction, record, _, site in self.story_steps_here('guard'):
            if record['groups'] and enemy.name.startswith(STORIES[faction]['tag']) \
                    and enemy.pos.distance_to(site.pos) < enemy.pos.distance_to(target.pos):
                return GuardedSite(record, site.pos)
        return target

    def update_stories(self, dt):
        """Every flight frame, before shots look for ships to hit."""
        for faction, record, data, site in list(self.story_steps_here('guard')):
            if record['groups']:
                self.update_story_guard(faction, record, site, dt)
        for faction, record, data, site in self.story_steps_here('fight'):
            # The leader is always here while the fight is on; if a save lost it, it can be met again.
            if record['groups'] and not any(e.name == STORIES[faction]['leader'] for e in self.enemies):
                record['groups'] = 0

    def update_story_guard(self, faction, record, site, dt):
        for shot in self.projectiles:
            if shot.owner == 'enemy' and shot.life > 0 and shot.pos.distance_to(site.pos) < GUARD_RADIUS + shot.radius:
                record['hull'] = max(0.0, record['hull'] - shot.damage * GUARD_ARMOUR)
                shot.life = 0
                self.fx.impact(shot.pos, shot.color)
        if record['hull'] <= 0:
            self.fx.explosion(site.pos, 60, (255, 160, 80))
            self.play_sound('explosion', site.pos)
            self.fail_story_guard(faction, record, f'{site.name} was lost. Approach the site to try again.')
            return
        record['hold'] += dt
        groups = GUARD_GROUPS[faction]
        if record['hold'] >= GUARD_SECONDS:
            self.complete_story_step(faction)
        elif record['groups'] < len(groups) and record['hold'] >= GUARD_SECONDS * record['groups'] / len(groups):
            self.spawn_story_group(faction, record, site)

    def fail_story_guard(self, faction, record, message):
        record.update(new_record(), stage=record['stage'])
        tag = STORIES[faction]['tag']
        self.enemies = [e for e in self.enemies if not e.name.startswith(tag)]
        state = self.system_states.get(step(faction, record['stage'])['system'])
        if state and isinstance(state.get('enemies'), list):
            state['enemies'] = [e for e in state['enemies'] if not str(e.get('name', '')).startswith(tag)]
        self.notify(message, 6, RED)

    def tick_stories(self):
        """Called on every jump, once the new system is chosen: leaving a guarded site loses it."""
        here = self.systems[self.current_system].system_id
        for faction, record in self.faction_stories['stories'].items():
            data = step(faction, record['stage'])
            if data and data['kind'] == 'guard' and record['groups'] and data['system'] != here:
                self.fail_story_guard(faction, record, f'You left {data["name"]} undefended. Return to try again.')

    def story_enemy_defeated(self, enemy):
        for faction, record, _, _ in list(self.story_steps_here('fight')):
            if record['groups'] and enemy.name == STORIES[faction]['leader']:
                self.complete_story_step(faction)

    def draw_story_effects(self):
        """The hull bar and ring of a guarded site, and the ring and name of a story's leader."""
        for _, record, _, site in self.story_steps_here('guard'):
            if record['groups']:
                at = site.pos - self.camera
                draw.circle(self.screen, CYAN, at, GUARD_RADIUS + 24, 2)
                draw.rect(self.screen, (52, 24, 30), (at.x - 50, at.y - 96, 100, 6), border_radius=2)
                draw.rect(self.screen, GREEN, (at.x - 50, at.y - 96, 100 * record['hull'] / GUARD_HULL, 6), border_radius=2)
        for faction, record, _, _ in self.story_steps_here('fight'):
            for ship in self.enemies:
                if record['groups'] and ship.alive and ship.name == STORIES[faction]['leader']:
                    at = ship.pos - self.camera
                    draw.circle(self.screen, YELLOW, at, ship.radius + 14, 2)
                    self.text(ship.name, at.x - 70, at.y + ship.radius + 18, 220, YELLOW, self.small)

    # ------------------------------------------------------------------
    # The decision
    # ------------------------------------------------------------------
    def story_reward(self, faction, choice):
        from reputation import FACTIONS
        story, short = STORIES[faction], FACTIONS[faction]['short']
        if choice == 'back':
            return (f'{BACK_CREDITS:,} cr, {MODULES[story["module"]][1]["name"]}, +{BACK_STANDING} {short} standing, '
                    f'+{BACK_HOLD} hold at {short} stations')
        return f'{BETRAY_CREDITS:,} cr, +{BETRAY_STANDING} {FACTIONS[story["rival"]]["short"]} standing, {BETRAY_LOSS} {short} standing'

    def request_story_choice(self, faction, choice):
        if self.faction_stories['stories'][faction]['stage'] != DECISION or self.story_problem(faction):
            return
        self.ask(STORIES[faction][choice][0] + '?', f'You receive: {self.story_reward(faction, choice)}. This cannot be changed later.',
                 lambda: self.finish_story(faction, choice))

    def finish_story(self, faction, choice):
        record = self.faction_stories['stories'][faction]
        if record['stage'] != DECISION or choice not in ('back', 'betray') or self.story_problem(faction):
            return False
        story = STORIES[faction]
        credits = BACK_CREDITS if choice == 'back' else BETRAY_CREDITS
        self.player.credits += credits
        self.record_stat('credits_earned', credits, check=False)
        reason = f'{story["title"]}: {story[choice][0]}'
        if choice == 'back':
            self.player.owned_modules.add(story['module'])
            self.change_reputation(faction, BACK_STANDING, reason)
            for entry in self.territory.values():
                if entry['owner'] == faction:
                    entry['hold'] = min(HOLD_MAX, entry['hold'] + BACK_HOLD)
        else:
            self.change_reputation(faction, BETRAY_LOSS, reason)
            self.change_reputation(story['rival'], BETRAY_STANDING, reason)
        record.update(stage=FINISHED, choice=choice)
        if self.faction_stories['followed'] == faction:
            self.faction_stories['followed'] = ''
        self.gain_xp(FINISH_XP)
        self.play_sound('reward')
        self.post_news('territory', story[choice][1])
        self.write_log('story', f'{story["title"]}: {story[choice][0]}. {story[choice][1]}')
        self.notify(story[choice][1], 8, GREEN)
        self.autosave('faction story finished')
        self.check_achievements()
        return True

    # ------------------------------------------------------------------
    # Following and the screen
    # ------------------------------------------------------------------
    def follow_story(self, faction):
        """Show this story as the objective in flight ('' for none)."""
        self.faction_stories['followed'] = faction
        self.ashfall['followed'] = self.finale['followed'] = False

    def open_faction_story(self, faction):
        self.story_faction = faction
        if self.state != 'faction_story':
            self.story_return = self.state
        self.show_map = False
        self.open_menu('faction_story')

    def story_progress(self, faction):
        record = self.faction_stories['stories'][faction]
        data = step(faction, record['stage'])
        if record['stage'] == FINISHED:
            return f'You chose: {STORIES[faction][record["choice"]][0]}.'
        if data and data['kind'] == 'deliver':
            return 'Deliver ' + ', '.join(f'{self.material_balance(k)}/{n} {k.replace("_", " ")}' for k, n in data['cost'].items())
        if data and record['groups'] and data['kind'] == 'guard':
            return f'{data["name"]}: hull {math.ceil(100 * record["hull"] / GUARD_HULL)}% | {math.ceil(GUARD_SECONDS - record["hold"])} s left'
        return self.story_problem(faction) or ('Choose how it ends' if record['stage'] == DECISION else 'Ready: open the story to continue')

    def track_story(self, faction):
        """Fly the objective: set a waypoint here, or point at the system to jump to."""
        from reputation import FACTIONS
        record = self.faction_stories['stories'][faction]
        data = step(faction, record['stage'])
        self.follow_story(faction)
        self.docked = False
        site = self.story_site(faction)
        if site is not None:
            site.discovered = True
            self.target = ('poi', site)
            self.set_waypoint(site.name, site.pos)
            self.open_menu('flight')
            return
        if data and 'system' in data:
            goal = f'jump to {self.system_name(data["system"])}'
        else:
            goal = f'jump to a station run by the {FACTIONS[faction]["short"]}'
            if self.station_faction() == faction:
                self.route_home()
                self.open_menu('flight')
                return
        self.route_home()
        self.open_menu('flight')
        self.notify(f'Return to the local station or beacon, then {goal}.', 5, CYAN)

    def menu_faction_story(self):
        from reputation import FACTIONS
        faction = self.story_faction
        story, record = STORIES[faction], self.faction_stories['stories'][faction]
        stage, data = record['stage'], step(faction, record['stage'])
        self.page_panel(f'{FACTIONS[faction]["name"]}: {story["title"]}',
                        f'Standing {self.reputation["standings"][faction]:+d} | Trusted ({ACCEPT_STANDING}) to begin, '
                        f'Respected ({TRUST_STANDING}) for the last two steps')
        for i, key in enumerate(STORIES):
            self.button((76 + i * 378, 122, 364, 40), STORIES[key]['title'], lambda k=key: self.open_faction_story(k), accent=key == faction)
        draw.rect(self.screen, CARD, (76, 174, 710, 414), border_radius=10)
        title = data['title'] if data else {0: 'An offer', DECISION: 'Your decision', FINISHED: 'The end of it'}[stage]
        text = data['text'] if data else {0: story['offer'], DECISION: story['decision']}.get(stage) or story[record['choice']][1]
        self.text(title, 94, 184, 672, CYAN)
        self.text(text, 94, 218, 672, WHITE, self.font, 5)
        problem = self.story_problem(faction)
        for number, row in enumerate(story['steps'], 1):
            color = GREEN if stage > number else CYAN if stage == number else DIM
            prefix = 'DONE' if stage > number else 'NOW' if stage == number else str(number)
            self.text(f'{prefix} / {row["title"]}', 810, 184 + (number - 1) * 62, 376, color, self.small, 2)
        self.text(('DONE' if stage == FINISHED else 'NOW' if stage == DECISION else '5') + ' / Decide', 810, 432, 376,
                  GREEN if stage == FINISHED else CYAN if stage == DECISION else DIM, self.small)
        if stage == DECISION:
            for i, choice in enumerate(('back', 'betray')):
                y = 414 + i * 66
                self.button((94, y, 262, 46), story[choice][0], lambda c=choice: self.request_story_choice(faction, c), enabled=not problem)
                self.text(self.story_reward(faction, choice), 370, y - 2, 406, DIM, self.small, 2)
            self.text(problem, 94, 552, 672, YELLOW, self.small)
        else:
            if data:
                progress = self.story_progress(faction)
                self.text(progress if progress != problem else '', 94, 398, 672, GREEN, self.small, 2)
                self.text(f'Reward: {data["credits"]} cr, +{STEP_STANDING} standing', 94, 452, 672, CYAN, self.small)
            if stage < FINISHED:
                self.text(problem or 'Ready.', 94, 506, 672, YELLOW if problem else GREEN, self.small, 2)
        labels = {None: 'Accept' if stage == 0 else '', 'deliver': 'Deliver', 'guard': 'Begin the defence', 'fight': 'Engage'}
        label = labels.get(data['kind'] if data else None) or {DECISION: 'Choose above', FINISHED: 'Story finished'}.get(stage, 'Scan to continue')
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        self.button((297, 604, 320, 44), 'Track objective', lambda: self.track_story(faction), enabled=1 <= stage <= DECISION)
        self.button((634, 604, 564, 44), label, lambda: self.advance_story(faction),
                    enabled=not problem and stage < DECISION, accent=True)

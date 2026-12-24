"""Operation Silent Forge: an authored exploration-to-industry-to-boss contract."""
import copy
import random

import pygame
from rendering import draw
from industry import initialize_resource
from interface import PANEL, CARD, WHITE, DIM, CYAN, GREEN, YELLOW

STORY_FIELDS = ('story_id',)
# Site types that belong to a story, and the marker in their identity (see also long_echo.SITE_TYPES and faction_stories).
STORY_TYPES = {'Forge Relay': ':forge:', 'Echo Buoy': ':echo:', 'Echo Array': ':echo:', 'Jamming Site': ':echo:',
               'Story Site': ':story:', 'Ashfall Site': ':ashfall:'}
KIT = {'forge_shield', 'forge_coupler'}
TITLES = ('Contract available', 'The lost survey', 'Feed the forge', 'The broken relay',
          'Fit the breach kit', 'Trace the silent forge', 'Break the guardian', 'Bring the archive home', 'Expedition complete')
BRIEFINGS = (
    'The Frontier Archive has traced a missing survey crew to a sealed fabrication complex. Recover their route, rebuild its access relay, and bring the archive home. Mining and salvage tools are supplied; fit them yourself in utility slots.',
    'The last survey ship logged a maintenance route before going silent. Recover this system\'s ship log. An already archived copy is sufficient: the station needs its coordinates, not another copy of the reward.',
    'The log points to a ferrite deposit marked SF-01. Mine at least 20 ore from that deposit, then deliver 20 ore from your ship or home hangar. The technicians will machine a replacement relay frame. Keep the ore for this hand-in.',
    'An industrial hulk carries the relay\'s broken drive assembly. Fully strip SF-02, recovering eight scrap and four engine parts. Deliver those materials from your ship or home hangar to assemble your breach kit.',
    'The recovered crew designed two safeguards against the forge\'s security system. Fit the Forge Relay Shield in your shield slot and the Breach Coupler in a rig slot. The station will service the ship and fund the next leg once both are installed.',
    'Travel to the next system and scan the Silent Forge relay. Approach it with both upgrades fitted, then deploy the recovered breach code. This wakes the Forge Warden: finish preparations before committing.',
    'The Warden charges a visible purple pulse before firing. Strafe during the charge. Below half hull it fires faster and deploys two mining drones once. Retreat, repair, and return if needed; the encounter persists.',
    'The Warden is down. Its shutdown released the survey crew\'s navigation archive into your mission storage. Return to the home station to submit it. The archive takes no cargo space and survives a ship loss.',
    'The recovered archive confirms that the survey crew evacuated before the security lockdown. Their research is safe, and the forge route is open. Keep the breach kit and your new Railgun prototype for future expeditions.',
)
REWARDS = ('100 cr + Mining Laser + Salvage Cutter', 'Unlocks the SF-01 mining objective',
           '120 cr; consumes 20 ore', 'Forge shield + Breach Coupler + 4 research data',
           '200 cr + full ship service + destination route', 'Deploying starts the boss fight',
           '600 score + wreck and normal loot on victory', '900 cr + 12 research data + Railgun',
           'All rewards claimed once; equipment retained')


def empty_expedition(systems):
    return dict(version=1, stage=0, home=systems[0].system_id,
                destination=systems[min(1, len(systems)-1)].system_id, relay_scanned=False)


def install_expedition_data(modules, enemies):
    modules['shield']['forge_shield'] = dict(name='Forge Relay Shield', price=0, power=18, cpu=12,
        shield_bonus=55, shield_regen=5, requires_expedition=True,
        desc='+55 shield capacity, +5 shield/s. Earned through Silent Forge.')
    modules['rig']['forge_coupler'] = dict(name='Breach Coupler', price=0, power=22, cpu=18,
        damage_mult=1.15, energy_cost_bonus=.15, requires_expedition=True,
        desc='+15% weapon damage; +15% shot energy. Silent Forge reward.')
    enemies['forge_warden'] = dict(name='Forge Warden', hull=340, shield=90, speed=65,
        weapon='plasma_launcher', range=630, cooldown_mult=1.2, damage_mult=.95,
        sprite='excavator_prime.png', loot='drone', behavior='forge_warden', score=600, boss=True)


def add_expedition_sites(system, pois, systems, factory):
    config = empty_expedition(systems)
    plans = []
    if system.system_id == config['home']:
        plans += [('ore', 'SF-01 ferrite deposit', 'Mineable Asteroid', (1400, 2200), {'ore': 80}),
                  ('wreck', 'SF-02 relay hulk', 'Salvage Wreck', (4200, 3600), {'scrap': 8, 'engine_parts': 4})]
    if system.system_id == config['destination']:
        plans += [('relay', 'Silent Forge relay', 'Forge Relay', (4600, 1300), None)]
    rng = random.Random(f'{system.system_id}:{system.seed}:silent-forge')
    for key, name, kind, point, stock in plans:
        identity = f'{system.system_id}:forge:{key}'
        if any(p.resource_id == identity or p.story_id == identity for p in pois):
            continue
        point = pygame.Vector2(point)
        for _ in range(150):
            if all(point.distance_to(p.pos) > 250 for p in pois): break
            point = pygame.Vector2(rng.randint(650, 4900), rng.randint(650, 4900))
        poi = factory(kind, point, 1, system.faction, hidden=True, name=name)
        if stock:
            initialize_resource(poi, identity, 'mining' if key == 'ore' else 'salvage', stock)
            poi.reward_hint = 'Operation Silent Forge contract site'
        else:
            poi.story_id = identity
            poi.reward_hint = 'Silent Forge | scan, then deploy breach code'
        pois.append(poi)


def validate_story_fields(poi, record, required=False):
    if required and 'story_id' not in record: raise ValueError('Missing story-site metadata.')
    value = record.get('story_id', '')
    if not isinstance(value, str) or len(value) > 150: raise ValueError('Invalid story-site identity.')
    poi.story_id = value
    marker = STORY_TYPES.get(poi.type)
    if bool(value) != bool(marker) or (value and marker not in value) or (value and (poi.resource_id or poi.discovery_id or poi.boss_kind)):
        raise ValueError('Invalid story relay.')


def validate_expedition(raw, decoded, systems, player, exploration):
    expected = empty_expedition(systems)
    if not isinstance(raw, dict) or set(raw) != set(expected) or type(raw['version']) is not int or raw['version'] != 1:
        raise ValueError('Invalid expedition record.')
    stage = raw['stage']
    if type(stage) is not int or not 0 <= stage <= 8 or type(raw['relay_scanned']) is not bool:
        raise ValueError('Invalid expedition progression.')
    if any(raw[k] != expected[k] for k in ('home', 'destination')):
        raise ValueError('Invalid expedition route.')
    sites = {}; bosses = []
    for sid, state in decoded.items():
        for poi in state['pois']:
            if any(marker in poi.story_id for marker in (':echo:', ':story:', ':ashfall:')):
                continue                    # Checked by long_echo, faction_stories and ashfall.
            identity = poi.story_id or (poi.resource_id if ':forge:' in poi.resource_id else '')
            if identity:
                if identity in sites or not identity.startswith(sid + ':forge:'): raise ValueError('Duplicate or misplaced expedition site.')
                sites[identity] = poi
        bosses += [(sid, e) for e in state['enemies'] if e.kind == 'forge_warden']
        needed = []
        if sid == raw['home']: needed += [sid + ':forge:ore', sid + ':forge:wreck']
        if sid == raw['destination']: needed += [sid + ':forge:relay']
        if any(key not in sites for key in needed): raise ValueError('Missing expedition site.')
    allowed = {raw['home'] + ':forge:ore', raw['home'] + ':forge:wreck', raw['destination'] + ':forge:relay'}
    if not set(sites) <= allowed: raise ValueError('Unknown expedition site.')
    ore = sites.get(raw['home'] + ':forge:ore'); wreck = sites.get(raw['home'] + ':forge:wreck')
    relay = sites.get(raw['destination'] + ':forge:relay')
    if ore and (ore.resource_kind != 'mining' or ore.resource_initial != {'ore': 80}): raise ValueError('Invalid mission ore deposit.')
    if wreck and (wreck.resource_kind != 'salvage' or wreck.resource_initial != {'scrap': 8, 'engine_parts': 4}): raise ValueError('Invalid mission salvage hulk.')
    if stage and (not ore or not wreck): raise ValueError('Accepted expedition has no home sites.')
    if stage >= 2 and not any(e['site_id'] == raw['home'] + ':log' for e in exploration['journal']): raise ValueError('Missing survey log.')
    if (stage < 2 and ore and ore.resource_stock['ore'] != 80) or (stage >= 3 and ore.resource_stock['ore'] > 60): raise ValueError('Mission ore objective is inconsistent.')
    if (stage < 3 and wreck and wreck.resource_stock != wreck.resource_initial) or (stage >= 4 and not wreck.resolved): raise ValueError('Mission salvage objective is inconsistent.')
    if (player.owned_modules & KIT) != (KIT if stage >= 4 else set()): raise ValueError('Unearned or missing breach equipment.')
    if raw['relay_scanned'] and (stage < 5 or not relay or not relay.discovered): raise ValueError('Invalid relay survey.')
    if stage >= 6 and not raw['relay_scanned']: raise ValueError('Encounter started without scanning the relay.')
    if relay and relay.resolved != (stage >= 7): raise ValueError('Relay and boss outcome disagree.')
    if stage == 6:
        if len(bosses) != 1 or bosses[0][0] != raw['destination'] or not bosses[0][1].alive or bosses[0][1].hull <= 0:
            raise ValueError('Active expedition boss is missing or duplicated.')
    elif bosses: raise ValueError('Unexpected expedition boss.')
    if stage == 8 and 'railgun' not in player.owned_weapons: raise ValueError('Missing final expedition reward.')
    return copy.deepcopy(raw)


class ExpeditionMixin:
    def reset_expedition_ui(self):
        self.expedition_return = 'flight'

    def open_expedition(self):
        self.expedition_return = self.state
        self.show_map = False
        self.open_menu('expedition')

    def home_station(self):
        return self.systems[self.current_system].system_id == self.expedition['home'] and self.at_fitting_station()

    def expedition_site(self, key):
        sid = self.expedition['destination' if key == 'relay' else 'home']
        identity = sid + ':forge:' + key
        if sid == self.systems[self.current_system].system_id:
            return next((p for p in self.pois if (p.story_id or p.resource_id) == identity), None)
        return next((p for p in self.system_states.get(sid, {}).get('pois', []) if (p.get('story_id') or p.get('resource_id')) == identity), None)

    def expedition_stock(self, key):
        poi = self.expedition_site(key)
        return poi['resource_stock'] if isinstance(poi, dict) else poi.resource_stock if poi else {}

    def breach_kit_fitted(self):
        return self.player.modules['shield'] == 'forge_shield' and 'forge_coupler' in self.player.rigs

    def expedition_resource_problem(self, poi):
        key = poi.resource_id.rsplit(':forge:', 1)[-1]
        if ':forge:' in poi.resource_id and self.expedition['stage'] < (2 if key == 'ore' else 3):
            return 'Follow Operation Silent Forge first. Open its journal from the mission board.'
        return ''

    def check_expedition_log(self):
        if self.expedition['stage'] == 1 and self.discovery_entry(self.expedition['home'] + ':log'):
            self.log_story('Operation Silent Forge', TITLES[1], 1)
            self.expedition['stage'] = 2
            self.notify('Silent Forge: survey route decoded. Mine SF-01, then deliver 20 ore.', 5, GREEN)
            return True
        return False

    def expedition_cost(self):
        return {2: {'ore': 20}, 3: {'scrap': 8, 'engine_parts': 4}}.get(self.expedition['stage'], {})

    def expedition_problem(self):
        stage = self.expedition['stage']
        if stage in (0, 2, 3, 4, 7) and not self.home_station(): return 'Dock at the home station for this step.'
        if stage == 1: return 'Recover the home system ship log first.'
        if stage == 2 and 80 - self.expedition_stock('ore').get('ore', 80) < 20: return 'Mine 20 ore from SF-01 first.'
        if stage == 3 and any(self.expedition_stock('wreck').values()): return 'Fully strip the SF-02 relay hulk first.'
        missing = [f'{n - self.material_balance(k, True)} {k.replace("_", " ")}' for k, n in self.expedition_cost().items() if self.material_balance(k, True) < n]
        if missing: return 'Need ship / local hangar: ' + ', '.join(missing) + '. Check other hangars or gather replacements.'
        if stage in (4, 5) and not self.breach_kit_fitted(): return 'Fit the Forge Relay Shield and Breach Coupler rig.'
        if stage == 5:
            relay = self.expedition_site('relay')
            if self.systems[self.current_system].system_id != self.expedition['destination'] or relay is None or isinstance(relay, dict): return 'Travel to the destination system.'
            if not self.expedition['relay_scanned']: return 'Scan the Silent Forge relay before deploying the code.'
            if self.docked or self.player.pos.distance_to(relay.pos) >= relay.radius + 75: return 'Approach the relay to deploy the breach code.'
            if self.player.hull <= 0: return 'Repair the ship before deploying the code.'
        if stage == 6: return 'Defeat the Forge Warden; strafe during its purple charge.'
        if stage == 8: return 'Contract complete. Rewards have already been claimed.'
        return ''

    def advance_expedition(self):
        problem = self.expedition_problem()
        if problem:
            self.notify(problem, 5, YELLOW); return False
        stage = self.expedition['stage']
        if stage == 0:
            self.log_story('Operation Silent Forge', '', 0)
            self.player.owned_modules.update(('mining_laser', 'salvage_cutter'))
            self.player.credits += 100
            self.expedition['stage'] = 1
            self.check_expedition_log()
        elif stage == 2:
            if not self.pay_cost({'ore': 20}, for_mission=True): return False
            self.player.credits += 120
            self.expedition['stage'] = 3
        elif stage == 3:
            if not self.pay_cost({'scrap': 8, 'engine_parts': 4}, for_mission=True): return False
            self.player.owned_modules.update(KIT)
            self.player.inventory['research_data'] += 4
            self.expedition['stage'] = 4
        elif stage == 4:
            self.player.credits += 200
            hull = self.player.hull
            self.player.recalculate_stats(reset=True)
            self.player.hull = max(hull, self.repair_limit())
            next(s for s in self.systems if s.system_id == self.expedition['destination']).discovered = True
            self.expedition['stage'] = 5
        elif stage == 5:
            relay = self.expedition_site('relay')
            self.spawn_enemy('forge_warden', relay.pos + pygame.Vector2(0, -230), 1)
            self.expedition['stage'] = 6
            self.target = ('enemy', self.enemies[-1])
            self.stop_extraction(); self.player.vel = pygame.Vector2()
            self.open_menu('flight')
        elif stage == 7:
            self.player.credits += 900
            self.player.inventory['research_data'] += 12
            self.player.owned_weapons.add('railgun')
            self.expedition['stage'] = 8
            for faction in self.reputation['standings']:
                self.change_reputation(faction, 15, 'Operation Silent Forge completed')
        self.player.recalculate_stats()
        if stage:
            self.log_story('Operation Silent Forge', TITLES[stage], stage)
        self.autosave('Silent Forge milestone')
        self.notify('Silent Forge: ' + TITLES[self.expedition['stage']] + '.', 5, GREEN)
        if self.expedition['stage'] == 8:
            self.notify('The archive names a missing ship. New story: Operation Long Echo.', 7, CYAN)
        return True

    def scan_expedition_relay(self):
        if self.expedition['stage'] != 5: return
        relay = self.expedition_site('relay')
        if relay is not None and not isinstance(relay, dict) and self.player.pos.distance_to(relay.pos) <= self.scan_reach():
            first = not self.expedition['relay_scanned']
            relay.discovered = True; self.expedition['relay_scanned'] = True
            if first:
                self.autosave('Silent Forge relay surveyed')
                self.notify('Silent Forge relay decoded. Approach and interact when ready for the Warden.', 5, CYAN)

    def expedition_enemy_defeated(self, enemy):
        if enemy.kind == 'forge_warden' and self.expedition['stage'] == 6:
            self.expedition['stage'] = 7
            relay = self.expedition_site('relay'); relay.resolved = True
            self.log_story('Operation Silent Forge', TITLES[6], 6)
            self.autosave('Forge Warden defeated')
            self.notify('Warden defeated. Archive secured. Return to the home station for your reward.', 6, GREEN)

    def expedition_progress(self):
        stage = self.expedition['stage']
        if stage == 2:
            mined = min(20, 80 - self.expedition_stock('ore').get('ore', 80))
            return f'Mined at SF-01: {mined}/20 | Ore ship + home: {self.mission_material_total("ore"):g}/20'
        if stage == 3:
            recovered = 12 - sum(self.expedition_stock('wreck').values())
            return f'Hulk recovered: {recovered}/12 | Deliver 8 scrap + 4 engine parts'
        if stage == 4: return 'Breach kit fitted' if self.breach_kit_fitted() else 'Fit shield + rig, then return here for service'
        if stage == 5: return 'Relay scanned; ready to approach' if self.expedition['relay_scanned'] else 'Travel, scan the relay, then approach it'
        if stage == 6:
            boss = next((e for e in self.enemies if e.kind == 'forge_warden' and e.alive), None)
            if boss is None: return 'Return to the forge; the guardian is still active'
            return 'Phase 2: faster pulses and drone escorts' if boss and boss.hull <= boss.hull_max / 2 else 'Phase 1: strafe the charged plasma pulses'
        return {0: 'Accept at the home station', 1: 'Scan and recover the home system ship log', 7: 'Archive secured in mission storage', 8: '900 credits, 12 research data, Railgun awarded'}[stage]

    def track_expedition(self):
        # Tracking launches the flight view, including when opened from a station.
        self.follow_story('')
        self.docked = False
        stage = self.expedition['stage']
        sid = self.expedition['destination' if stage in (5, 6) else 'home']
        if self.systems[self.current_system].system_id != sid:
            destination = next(s for s in self.systems if s.system_id == sid)
            self.route_home()
            self.notify('Return to the local station/beacon, then jump to ' + destination.name + '.', 5, CYAN)
            return
        target = None
        if stage == 1: target = self.discovery_site(sid + ':log')
        elif stage in (2, 3):
            key = 'ore' if stage == 2 else 'wreck'
            stock = self.expedition_stock(key)
            proof = (80 - stock.get('ore', 80) >= 20) if stage == 2 else not any(stock.values())
            cargo = all(self.mission_material_total(k) >= n for k, n in self.expedition_cost().items())
            if not (proof and cargo):
                target = self.expedition_site(key)
                if target and target.resolved:
                    missing = {k for k, n in self.expedition_cost().items() if self.mission_material_total(k) < n}
                    target = next((p for p in self.pois if p.resource_id and p.discovered and any(p.resource_stock.get(k, 0) for k in missing)), None)
        elif stage == 5: target = self.expedition_site('relay')
        elif stage == 6: target = next((e for e in self.enemies if e.kind == 'forge_warden' and e.alive), None)
        if target:
            if hasattr(target, 'discovered'): target.discovered = True
            self.target = ('enemy' if stage == 6 else 'poi', target)
            self.set_waypoint(target.name, target.pos)
        else:
            self.set_waypoint('Silent Forge home station', self.station_pos)

    def menu_expedition(self):
        stage = self.expedition['stage']
        home = next(s.name for s in self.systems if s.system_id == self.expedition['home'])
        dest = next(s.name for s in self.systems if s.system_id == self.expedition['destination'])
        self.page_panel('Operation: Silent Forge', f'Home: {home} | Destination: {dest} | Progress and rewards are saved with your campaign.')
        self.button((912, 45, 286, 40), 'The Last Lantern', self.open_ashfall)
        draw.rect(self.screen, CARD, (76, 139, 710, 441), border_radius=10)
        self.text(TITLES[stage], 94, 153, 672, CYAN, self.font, 2)
        self.text(BRIEFINGS[stage], 94, 220, 672, WHITE, self.font, 7)
        self.text(self.expedition_progress(), 94, 428, 672, GREEN, self.small, 2)
        reward = REWARDS[stage]
        if stage in (7, 8): reward = '900 cr, 12 data, Railgun; +15 reputation with each faction' if stage == 7 else 'Rewards claimed, including +15 with each faction'
        self.text(reward, 94, 482, 672, CYAN, self.small)
        self.text(self.expedition_problem() or 'Ready to complete this step.', 94, 516, 672, YELLOW, self.small, 2)
        for index, title in enumerate(TITLES[1:8], 1):
            color = GREEN if stage > index else CYAN if stage == index else DIM
            prefix = 'DONE' if stage > index else 'NOW' if stage == index else str(index)
            self.text(prefix + ' / ' + title, 810, 153 + (index-1)*57, 376, color, self.small, 2)
        labels = {0: 'Accept contract', 2: 'Deliver 20 ore', 3: 'Deliver salvage / build kit', 4: 'Service ship / continue', 5: 'Deploy code / fight Warden', 7: 'Submit archive / claim reward'}
        self.button((76, 604, 205, 44), 'Back', self.back)
        self.button((297, 604, 320, 44), 'Track objective', self.track_expedition, enabled=stage < 8)
        if stage == 8:
            self.button((634, 604, 564, 44), 'Next: Operation Long Echo', self.open_operation, accent=True)
            return
        self.button((634, 604, 564, 44), labels.get(stage, 'Objective in progress'), self.advance_expedition, enabled=stage in labels and not self.expedition_problem(), accent=True)

    def draw_expedition_tracker(self):
        stage = self.expedition['stage']
        if not 0 < stage < 8: return False
        draw.rect(self.screen, PANEL, (18, 348, 450, 113), border_radius=8)
        key = pygame.key.name(self.settings['bindings']['Expedition']).upper()
        self.text(f'SILENT FORGE [{key}] / {stage}/7', 32, 358, 420, CYAN, self.small)
        self.text(TITLES[stage], 32, 385, 420, WHITE, self.small)
        self.text(self.expedition_progress(), 32, 413, 420, DIM, self.small, 2)
        return True

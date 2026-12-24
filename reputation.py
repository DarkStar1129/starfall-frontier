"""Civilian faction standings, station terms, and permanent rank rewards."""
import copy
import math

from rendering import draw
from discovery_content import RECORDS
from interface import CARD, EDGE, WHITE, DIM, CYAN, GREEN, RED, YELLOW

FACTIONS = {
    'union': dict(name='Frontier Union', short='Union',
                  description='Protect settlements and keep frontier routes open.',
                  earn='Claim combat contracts (+10). Finish Silent Forge (+15).',
                  supplies={'scrap': 12, 'shield_parts': 2}, module='union_guard'),
    'helix': dict(name='Helix Research', short='Helix',
                  description='Preserve lost knowledge and investigate unusual signals.',
                  earn='Archive logs, stations or signals (+4). Claim research contracts (+10).',
                  supplies={'research_data': 6}, module='helix_analyzer'),
    'belt': dict(name='Belt Cooperative', short='Belt',
                 description='Support independent miners, salvagers and shipwrights.',
                 earn='Recover rare deposits (+4). Claim industrial contracts (+10).',
                 supplies={'ore': 40}, module='belt_reclaimer'),
}
FACTION_ORDER = tuple(FACTIONS)
TIERS = ((-100, 'Disfavored', -10), (-19, 'Wary', -5), (0, 'Neutral', 0),
         (20, 'Trusted', 5), (50, 'Respected', 10), (80, 'Allied', 15))
REWARD_MODULES = {
    'union_guard': dict(name='Union Guard Matrix', power=14, cpu=18,
                        shield_bonus=35, shield_regen=3, energy_regen=-2,
                        desc='+35 shields, +3 shield/s; -2 energy/s.'),
    'helix_analyzer': dict(name='Helix Survey Analyzer', power=9, cpu=24,
                          scan_mult=1.55, scan_cooldown_mult=.8,
                          desc='+55% scan range, 20% shorter scan cooldown.'),
    'belt_reclaimer': dict(name='Belt Reclaimer Controller', power=12, cpu=20,
                          mining_rate_mult=1.20, salvage_rate_mult=1.20, cargo_bonus=60,
                          desc='+20% mining/salvage rate, +60 cargo; tools still required.'),
}


def install_reputation_data(modules):
    for faction, data in FACTIONS.items():
        modules['utility'][data['module']] = dict(REWARD_MODULES[data['module']], price=0,
                                                requires_reputation=faction)


def empty_reputation():
    return {'standings': dict.fromkeys(FACTIONS, 0), 'claimed': [], 'history': []}


def tier(score):
    return next(row for row in reversed(TIERS) if score >= row[0])


def mission_faction(mission):
    if mission.mission_type in ('kill', 'escort') or mission.target == 'Pirate Ambush Zone':
        return 'union'
    if mission.mission_type == 'delivery' or mission.target in ('Drone Mining Complex', 'Abandoned Wreck', 'Asteroid Field'):
        return 'belt'
    return 'helix'


def discovery_faction(key):
    return 'belt' if RECORDS[key]['kind'] == 'deposit' else 'helix'


def migrate_reputation(missions, exploration, expedition):
    """Credit only durable, already-claimed achievements; never issue gear here."""
    result = empty_reputation()
    for mission in missions:
        if mission.claimed:
            result['standings'][mission_faction(mission)] += 10
    for entry in exploration['journal']:
        result['standings'][discovery_faction(entry['key'])] += 4
    if expedition['stage'] == 8:
        for faction in FACTIONS:
            result['standings'][faction] += 15
    result['standings'] = {key: min(100, value) for key, value in result['standings'].items()}
    return result


def validate_reputation(raw, player):
    if not isinstance(raw, dict) or set(raw) != {'standings', 'claimed', 'history'}:
        raise ValueError('Missing or invalid faction reputation.')
    scores = raw['standings']
    if not isinstance(scores, dict) or set(scores) != set(FACTIONS):
        raise ValueError('Unknown or missing faction standings.')
    if any(type(value) is not int or not -100 <= value <= 100 for value in scores.values()):
        raise ValueError('Invalid faction standing.')
    claimed = raw['claimed']
    if (not isinstance(claimed, list) or any(type(key) is not str or key not in FACTIONS for key in claimed)
            or len(claimed) != len(set(claimed))):
        raise ValueError('Invalid faction reward ledger.')
    for faction, data in FACTIONS.items():
        if (faction in claimed) != (data['module'] in player.owned_modules):
            raise ValueError('Faction reward ownership does not match its ledger.')
    history = raw['history']
    if not isinstance(history, list) or len(history) > 12:
        raise ValueError('Invalid reputation history.')
    for row in history:
        if (not isinstance(row, dict) or set(row) != {'faction', 'delta', 'reason'}
                or type(row['faction']) is not str or row['faction'] not in FACTIONS
                or type(row['delta']) is not int or not -200 <= row['delta'] <= 200
                or not isinstance(row['reason'], str) or not 1 <= len(row['reason']) <= 160):
            raise ValueError('Invalid reputation event.')
    return copy.deepcopy(raw)


class ReputationMixin:
    def reset_reputation_ui(self):
        self.reputation_selection = 'union'
        self.reputation_return = 'flight'

    def station_terms(self):
        faction = self.station_faction()
        if faction is None:
            return 'No station services'
        _, rank, discount = tier(self.reputation['standings'][faction])
        terms = f'{discount}% discount' if discount > 0 else f'{-discount}% surcharge' if discount < 0 else 'standard prices'
        hold = self.station_hold()
        return f'{FACTIONS[faction]["name"]} {hold}/10' + (' (contested, +10% sale prices)' if self.station_contested() else '') + f' | {rank} | {terms}'

    def station_price(self, base):
        # Prices in remote/flight previews stay at the standard price.
        faction = self.station_faction() if self.at_fitting_station() else None
        discount = tier(self.reputation['standings'][faction])[2] if faction else 0
        return max(0, math.ceil(base * (100 - discount) / 100))

    def station_repair_cost(self):
        return self.station_price(max(0, int((self.repair_limit() - self.player.hull) * .65)))

    def change_reputation(self, faction, amount, reason):
        from faction_stories import ACCEPT_STANDING
        old = self.reputation['standings'][faction]
        new = max(-100, min(100, old + amount))
        self.reputation['standings'][faction] = new
        if new == old:
            return
        self.reputation['history'].insert(0, dict(faction=faction, delta=new-old, reason=reason[:160]))
        del self.reputation['history'][12:]
        rank = tier(new)[1]
        self.notify(f'{FACTIONS[faction]["name"]} {new-old:+d} | {rank} ({new})', 4, GREEN if new > old else YELLOW)
        if old < ACCEPT_STANDING <= new and self.faction_stories['stories'][faction]['stage'] == 0:
            self.notify('A faction story is open: dock at its station, then Reputation [8] > Story.', 6, CYAN)
        if old < 50 <= new and faction not in self.reputation['claimed']:
            self.notify('Faction equipment available. Claim it at a matching station.', 5, CYAN)
        if old < 50 <= new and not self.freighter(faction):
            self.notify(f'{FACTIONS[faction]["name"]} will lend you a freighter captain: Freighters [F] at its stations.', 6, CYAN)

    def open_reputation(self):
        self.reputation_return = self.state
        self.reputation_selection = self.station_faction() or 'union'
        self.open_menu('reputation')

    def reputation_supply_problem(self, faction):
        if faction not in FACTIONS:
            return 'Unknown faction.'
        if not self.at_fitting_station() or self.station_faction() != faction:
            return 'Dock at a station run by this faction.'
        if self.reputation['standings'][faction] >= 100:
            return 'Standing is already at the maximum of 100.'
        ok, missing = self.can_afford(FACTIONS[faction]['supplies'])
        return '' if ok else 'Need ' + missing + '.'

    def deliver_faction_supplies(self, faction):
        problem = self.reputation_supply_problem(faction)
        if problem:
            self.notify(problem, 4, YELLOW)
            return False
        if not self.pay_cost(FACTIONS[faction]['supplies']):
            return False
        self.change_reputation(faction, 5, 'Station supply delivery')
        self.autosave('faction supplies delivered')
        return True

    def request_faction_delivery(self):
        faction = self.reputation_selection
        problem = self.reputation_supply_problem(faction)
        if problem:
            self.notify(problem, 4, YELLOW)
            return
        cost = ', '.join(f'{amount} {key.replace("_", " ")}' for key, amount in FACTIONS[faction]['supplies'].items())
        gain = min(5, 100 - self.reputation['standings'][faction])
        self.ask('Deliver faction supplies?', f'Spend {cost} from your ship and local hangar for +{gain} {FACTIONS[faction]["name"]} reputation. Mission reserves remain protected.',
                 lambda: self.deliver_faction_supplies(faction))

    def faction_reward_problem(self, faction):
        if faction not in FACTIONS:
            return 'Unknown faction.'
        if faction in self.reputation['claimed']:
            return 'Reward claimed; fit it in the equipment bay.'
        if self.reputation['standings'][faction] < 50:
            return 'Reach Respected (50) to claim this module.'
        if not self.at_fitting_station() or self.station_faction() != faction:
            return 'Dock at a matching station to claim.'
        return ''

    def claim_faction_reward(self):
        faction = self.reputation_selection
        problem = self.faction_reward_problem(faction)
        if problem:
            self.notify(problem, 4, YELLOW)
            return False
        self.player.owned_modules.add(FACTIONS[faction]['module'])
        self.reputation['claimed'].append(faction)
        self.write_log('ship', f'{FACTIONS[faction]["name"]} gave you its faction module.')
        self.autosave('faction equipment claimed')
        self.notify('Faction module claimed. Fit it in a utility slot at the equipment bay.', 5, GREEN)
        return True

    def request_abandon_mission(self):
        mission = next((m for m in self.missions if m.mission_id == self.tracked_mission), None)
        if not mission or not mission.active or mission.completed or mission.claimed or not self.at_fitting_station():
            self.notify('Track an unfinished active mission to abandon it at a station.', 4, YELLOW)
            return
        faction = mission_faction(mission)
        self.ask('Abandon tracked mission?', f'{mission.title}: lose 5 {FACTIONS[faction]["name"]} reputation and reset this mission\'s progress. Standing missions can be accepted again; board contracts are withdrawn.',
                 lambda: self.abandon_faction_mission(mission.mission_id))

    def abandon_faction_mission(self, mission_id):
        mission = next((m for m in self.missions if m.mission_id == mission_id), None)
        if not mission or not mission.active or mission.completed or mission.claimed or not self.at_fitting_station():
            return False
        mission.active = False
        mission.progress = 0
        if self.tracked_mission == mission_id:
            self.tracked_mission = None
        self.retire_offer(mission)
        self.change_reputation(mission_faction(mission), -5, 'Abandoned: ' + mission.title)
        self.autosave('mission abandoned')
        return True

    def menu_reputation(self):
        from faction_stories import STORIES
        self.page_panel('Faction reputation', 'Station factions are separate from hostile forces. All stations remain open at every standing.')
        for i, (key, faction) in enumerate(FACTIONS.items()):
            self.button((76 + i*378, 130, 364, 44), faction['name'],
                        lambda k=key: setattr(self, 'reputation_selection', k), accent=self.reputation_selection == key)
        key = self.reputation_selection
        faction = FACTIONS[key]
        score = self.reputation['standings'][key]
        _, rank, discount = tier(score)
        draw.rect(self.screen, CARD, (76, 188, 682, 397), border_radius=10)
        self.text(f'{rank} | Standing {score:+d} / 100', 92, 199, 650, CYAN, self.big)
        draw.rect(self.screen, EDGE, (92, 240, 650, 9), border_radius=4)
        draw.rect(self.screen, GREEN if score >= 0 else YELLOW, (92, 240, round(650*(score+100)/200), 9), border_radius=4)
        terms = f'{discount}% discount' if discount > 0 else f'{-discount}% surcharge' if discount < 0 else 'Standard prices'
        self.text(terms + ' on repairs, hulls and purchased equipment at this faction\'s stations.', 92, 260, 650, WHITE, self.small, 2)
        next_tier = next((row for row in TIERS if row[0] > score), None)
        self.text(f'Next: {next_tier[1]} at {next_tier[0]} ({next_tier[0]-score} to go)' if next_tier else 'Top rank reached; standing caps at 100.', 92, 314, 650, CYAN, self.small)
        wanted = self.traffic['wanted'].get(key)
        if wanted:
            left = wanted['until'] - self.sector_activity['jumps']
            self.text(f'WANTED: patrols attack you for {left} more jump{"s" if left != 1 else ""}, or until you pay the fine at any station or lose your ship.',
                      92, 346, 650, RED, self.small, 2)
            self.button((480, 45, 350, 40), f'Pay fine: {wanted["fine"]} credits', lambda: self.pay_fine(key), self.fine_problem(key), enabled=not self.fine_problem(key))
        else:
            self.text(faction['earn'], 92, 346, 650, DIM, self.small, 2)
        cost = ', '.join(f'{amount} {material.replace("_", " ")}' for material, amount in faction['supplies'].items())
        self.text('Supply delivery: ' + cost + ' for +5. Mission reserves excluded.', 92, 402, 650, DIM, self.small, 2)
        module = REWARD_MODULES[faction['module']]
        self.text('Respected: a freighter captain, and ' + module['name'], 92, 458, 650, GREEN, self.small)
        self.text(module['desc'], 92, 488, 650, DIM, self.small, 2)
        self.text(self.faction_reward_problem(key) or 'Ready to claim: free, permanent equipment.', 92, 548, 650, CYAN, self.small)
        self.text('Recent standing changes', 784, 198, 410, WHITE)
        history = self.reputation['history'][:3]
        if not history:
            self.text('Complete missions, recover discoveries or deliver surplus supplies to earn standing.', 784, 240, 410, DIM, self.small, 3)
        for i, entry in enumerate(history):
            y = 236 + i*80
            self.text(f'{FACTIONS[entry["faction"]]["short"]} {entry["delta"]:+d}', 784, y, 410, GREEN if entry['delta'] > 0 else YELLOW, self.small)
            self.text(entry['reason'], 784, y+25, 410, DIM, self.small, 2)
        stations = ', '.join(f'{s.name} {self.station_hold(s.system_id)}/10' for s in self.systems
                             if self.station_faction(s.system_id) == key)
        self.text('Stations held: ' + (stations or 'none'), 784, 480, 410, CYAN, self.small, 2)
        problem = self.reputation_supply_problem(key)
        # Keep requirements inside the panel, clear of the notification footer.
        self.text(problem or 'Supply delivery available. Review cost before confirming.', 784, 536, 410, YELLOW if problem else GREEN, self.small, 2)
        self.button((846, 45, 352, 40), 'Story: ' + STORIES[key]['title'], lambda: self.open_faction_story(key))
        self.button((76, 604, 210, 44), 'Back [Esc]', self.back)
        self.button((304, 604, 442, 44), 'Deliver supplies (+5)', self.request_faction_delivery,
                    problem or 'Repeatable supply contract; review the cost before delivery.', enabled=not problem)
        self.button((764, 604, 434, 44), 'Claim faction module', self.claim_faction_reward,
                    self.faction_reward_problem(key), enabled=not self.faction_reward_problem(key))

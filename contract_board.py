"""Station contract boards built from what the sector actually contains.

Each station posts a small set of offers that refresh after a few jumps:

* bounties name a hostile kind that is really flying in a nearby system
  (read from its stored state; unvisited systems use their faction roster);
* site contracts name an unresolved site that really exists there when the
  system has been visited, otherwise a site type that system can generate;
* haulage contracts ask for materials to be delivered to another station;
* one special contract: a convoy escort, a rush delivery or a timed strike
  (see special_contracts.py, whose extra terms live in ``terms``).

Offers are ordinary ``Mission`` records with ``offer_<n>`` identifiers, so the
mission list, tracking, reputation and abandon flows keep working unchanged.
The board itself only records which unaccepted offers each station shows.
Generation uses a private RNG; the game's shared random stream is untouched.
"""
import copy
import math
import random
from collections import Counter

from game_data import contract_pay
from industry import SELL_PRICES
from interface import YELLOW
from logistics import MATERIALS
from market import stock_limit
from route_planner import JUMP_REACH, jump_cost
from special_contracts import validate_terms

OFFER_PREFIX = 'offer_'
OFFERS_PER_STATION = 5
REFRESH_JUMPS = 3
MAX_OPEN_OFFERS = 4
OFFER_RANGE = JUMP_REACH * 2
DELIVERY_GOODS = tuple(SELL_PRICES)
MISSION_TYPES = ('kill', 'site', 'delivery', 'escort')
REWARD_KEYS = ('credits',) + MATERIALS
# Plain encounter sites that activate_poi resolves and progress_missions counts.
CONTRACT_SITE_TYPES = ('Abandoned Wreck', 'Asteroid Field', 'Distress Signal', 'Smuggler Cache',
                       'Pirate Ambush Zone', 'Derelict Station', 'Drone Mining Complex', 'Nebula Anomaly',
                       'Cult Signal Shrine', 'Ancient Ruin', 'Ancient Defense Grid')
MAX_COUNTER = 10**9


def empty_board():
    return {'serial': 0, 'jumps': 0, 'stations': {}, 'terms': {}}


def is_offer(mission):
    return mission.mission_id.startswith(OFFER_PREFIX)


def offer_number(mission_id):
    tail = mission_id[len(OFFER_PREFIX):]
    return int(tail) if mission_id.startswith(OFFER_PREFIX) and tail.isdigit() and tail == str(int(tail)) else None


def article(noun):
    return 'an' if noun[:1].lower() in 'aeiou' else 'a'


def plain_site(poi):
    return (poi.type in CONTRACT_SITE_TYPES and not poi.resolved and not poi.boss_kind and not poi.resource_id
            and not poi.discovery_id and not poi.story_id and not poi.survey_site)


def validate_mission_records(missions, systems, enemy_kinds):
    """Shape checks shared by legacy missions and generated offers."""
    stations = {s.system_id for s in systems if s.has_station}
    for mission in missions:
        if not isinstance(mission.mission_id, str) or not isinstance(mission.target, str) or not mission.target:
            raise ValueError('Invalid mission data.')
        if mission.mission_type not in MISSION_TYPES:
            raise ValueError('Unknown mission type.')
        if mission.mission_type == 'kill' and mission.target not in enemy_kinds:
            raise ValueError('Unknown mission target.')
        if mission.mission_type == 'delivery' and (not is_offer(mission) or mission.target not in DELIVERY_GOODS
                                                   or mission.system_id not in stations):
            raise ValueError('Invalid delivery contract.')
        if mission.mission_type == 'escort' and (not is_offer(mission) or mission.target != 'convoy'
                                                 or mission.system_id not in stations or mission.required != 1):
            raise ValueError('Invalid escort contract.')
        if not isinstance(mission.reward, dict) or any(key not in REWARD_KEYS for key in mission.reward):
            raise ValueError('Invalid mission reward.')
        if is_offer(mission) and offer_number(mission.mission_id) is None:
            raise ValueError('Invalid contract identifier.')


def validate_board(raw, missions, systems):
    if not isinstance(raw, dict) or set(raw) != {'serial', 'jumps', 'stations', 'terms'}:
        raise ValueError('Missing or invalid contract board.')
    serial, jumps, stations = raw['serial'], raw['jumps'], raw['stations']
    if any(type(n) is not int or not 0 <= n <= MAX_COUNTER for n in (serial, jumps)):
        raise ValueError('Invalid contract board counters.')
    station_ids = {s.system_id for s in systems if s.has_station}
    if not isinstance(stations, dict) or not set(stations) <= station_ids:
        raise ValueError('Unknown contract board station.')
    by_id = {m.mission_id: m for m in missions}
    listed = set()
    for entry in stations.values():
        if not isinstance(entry, dict) or set(entry) != {'refreshed', 'offers'}:
            raise ValueError('Invalid contract board entry.')
        if type(entry['refreshed']) is not int or not 0 <= entry['refreshed'] <= jumps:
            raise ValueError('Invalid contract board refresh.')
        offers = entry['offers']
        if not isinstance(offers, list) or len(offers) > OFFERS_PER_STATION:
            raise ValueError('Invalid contract offers.')
        for mid in offers:
            mission = by_id.get(mid) if isinstance(mid, str) else None
            if mission is None or not is_offer(mission) or mission.active or mid in listed:
                raise ValueError('Invalid contract offer.')
            listed.add(mid)
    for mission in missions:
        if not is_offer(mission):
            continue
        if offer_number(mission.mission_id) >= serial:
            raise ValueError('Contract identifier out of sequence.')
        if not mission.active and mission.mission_id not in listed:
            raise ValueError('Unlisted contract offer.')
    validate_terms(raw['terms'], missions, jumps)
    return copy.deepcopy(raw)


class ContractBoardMixin:
    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def board_missions(self):
        """Exactly what the mission board lists, in order; accept/claim indexes into this."""
        current = self.systems[self.current_system]
        offers = self.contract_board['stations'].get(current.system_id, {}).get('offers', [])
        by_id = {m.mission_id: m for m in self.missions}
        accepted = [m for m in self.missions if is_offer(m) and m.active and not m.claimed]
        posted = [by_id[mid] for mid in offers if mid in by_id]
        legacy = [m for m in self.missions if not is_offer(m) and not m.claimed
                  and (m.system_id == current.system_id or current.has_station)]
        return accepted + posted + legacy

    def system_name(self, system_id):
        return next(s.name for s in self.systems if s.system_id == system_id)

    def contract_status(self, mission):
        special = self.special_status(mission)
        if special:
            return special
        if mission.mission_type != 'delivery' or not mission.active or mission.completed:
            return mission.status()
        aboard = math.floor(self.player.inventory.get(mission.target, 0))
        return f'{min(aboard, mission.required)}/{mission.required} {mission.target.replace("_", " ")} aboard'

    def open_offer_count(self):
        return sum(1 for m in self.missions if is_offer(m) and m.active and not m.completed)

    def system_content(self, system):
        """(pois, enemies) for a visited system, or None if it was never generated."""
        if system.system_id == self.systems[self.current_system].system_id:
            return self.pois, self.enemies
        state = self.system_states.get(system.system_id)
        if not state or 'pois' not in state:
            return None
        decoded = self.decode_system(state)
        return decoded['pois'], decoded['enemies']

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def note_contract_jump(self):
        self.contract_board['jumps'] = min(MAX_COUNTER, self.contract_board['jumps'] + 1)
        self.special_jump_checks()

    def refresh_contract_board(self, force=False):
        """Repost this station's offers when it has none yet or enough jumps have passed."""
        if not self.at_fitting_station():
            return False
        station = self.systems[self.current_system]
        board = self.contract_board
        entry = board['stations'].get(station.system_id)
        if entry and not force and board['jumps'] - entry['refreshed'] < REFRESH_JUMPS:
            return False
        stale = set(entry['offers']) if entry else set()
        stale |= {m.mission_id for m in self.missions if is_offer(m) and m.claimed}
        self.missions = [m for m in self.missions if m.mission_id not in stale]
        for mid in stale:
            board['terms'].pop(mid, None)
        if self.tracked_mission in stale:
            self.tracked_mission = None
        offers = []
        # The faction running the station posts one more offer of its own kind (territory.py).
        makers = (self.make_bounty_offer, self.make_site_offer, self.make_delivery_offer, self.make_special_offer,
                  self.territory_offer_maker(station))
        self.posting_offers = offers
        for maker in makers:
            rng = random.Random(f'{self.session_id}:{station.system_id}:{board["serial"]}')
            mission_id = f'{OFFER_PREFIX}{board["serial"]}'
            mission = maker(rng, station, mission_id)
            board['serial'] += 1
            if mission is not None and any((m.mission_type, m.target, m.system_id) ==
                                           (mission.mission_type, mission.target, mission.system_id)
                                           for m in self.missions if m.mission_id in offers):
                mission = None
                board['terms'].pop(mission_id, None)  # A dropped special offer leaves no terms behind.
            if mission is not None:
                self.missions.append(mission)
                offers.append(mission.mission_id)
        self.posting_offers = []
        board['stations'][station.system_id] = {'refreshed': board['jumps'], 'offers': offers}
        return True

    def nearby_systems(self, station):
        return [s for s in self.systems
                if math.hypot(s.x - station.x, s.y - station.y) <= OFFER_RANGE and s.difficulty <= station.difficulty + 2]

    def duplicate_contract(self, mission_type, target, system_id):
        # Offers being posted in this refresh count too, so a station never lists the same job twice.
        return any(m.mission_type == mission_type and m.target == target and m.system_id == system_id
                   and (m.active or m.mission_id in self.posting_offers) and not m.claimed for m in self.missions)

    def travel_bonus(self, station, system):
        return 0 if system.system_id == station.system_id else 2 * jump_cost(station, system)

    def make_bounty_offer(self, rng, station, mission_id):
        choices = self.nearby_systems(station)
        rng.shuffle(choices)
        for system in choices:
            content = self.system_content(system)
            seen = Counter(e.kind for e in content[1] if e.alive) if content else Counter()
            target = (max(sorted(seen), key=lambda kind: seen[kind]) if seen
                      else self.enemy_for_system(system, rng))
            if self.duplicate_contract('kill', target, system.system_id):
                continue
            name = self.enemy_name(target)
            required = 2 + system.difficulty // 2 + rng.randint(0, 1)
            intel = (f'Station sensors count {seen[target]} {name}s active in {system.name}.' if seen
                     else f'{system.name} is uncharted; expect {name} patrols.')
            reward = {'credits': contract_pay(55 * required + 50 * system.difficulty) + self.travel_bonus(station, system),
                      'research_data': 1 + system.difficulty // 2}
            return self.mission_factory(mission_id, f'Bounty: {name}s', f'{intel} Destroy {required} of them.',
                                        'kill', target, required, reward, system.system_id)
        return None

    def make_site_offer(self, rng, station, mission_id):
        choices = self.nearby_systems(station)
        rng.shuffle(choices)
        for system in choices:
            content = self.system_content(system)
            known = sorted({p.type for p in content[0] if plain_site(p)}) if content else []
            pool = known or [t for t in self.poi_pool_for_system(system) if t in CONTRACT_SITE_TYPES]
            pool = [t for t in pool if not self.duplicate_contract('site', t, system.system_id)]
            if not pool:
                continue
            target = rng.choice(pool)
            intel = (f'Survey logs place an unresolved {target} in {system.name}.' if known
                     else f'{article(target).title()} {target} was reported in uncharted {system.name}.')
            reward = {'credits': contract_pay(150 + 100 * system.difficulty) + self.travel_bonus(station, system),
                      'scrap': 4 + 2 * system.difficulty}
            return self.mission_factory(mission_id, f'Survey: {target}', f'{intel} Find and resolve it.',
                                        'site', target, 1, reward, system.system_id)
        return None

    def wanted_goods(self, destination):
        """Goods a delivery may ask for: ones the destination station is short of and does not sell,
        so a contract cannot be filled by buying the cargo where it is handed in."""
        short = [k for k in DELIVERY_GOODS if not stock_limit(k, self.station_sell_price(k, destination.system_id))]
        return short or list(DELIVERY_GOODS)

    def make_delivery_offer(self, rng, station, mission_id):
        others = [s for s in self.systems if s.has_station and s.system_id != station.system_id]
        if not others:
            return None
        near = [s for s in others if math.hypot(s.x - station.x, s.y - station.y) <= OFFER_RANGE]
        destination = rng.choice(near or sorted(others, key=lambda s: math.hypot(s.x - station.x, s.y - station.y))[:1])
        good = rng.choice(self.wanted_goods(destination))
        bulk = good in ('ore', 'scrap')
        required = (rng.randint(6, 12) + 2 * destination.difficulty) if bulk else (rng.randint(3, 5) + destination.difficulty)
        label = good.replace('_', ' ')
        price = self.station_sell_price(good, destination.system_id)
        reward = {'credits': round(required * price * 1.6) + 2 * jump_cost(station, destination)}
        return self.mission_factory(mission_id, f'Haul {label} to {destination.name}',
                                    f'{destination.name} station needs {required} {label}. Bring it from your hold '
                                    f'or that station\'s hangar and hand it in there.',
                                    'delivery', good, required, reward, destination.system_id)

    # ------------------------------------------------------------------
    # Hand-in
    # ------------------------------------------------------------------
    def deliver_contract(self, mission):
        """Hand in a delivery at its destination. Returns True when the goods were taken."""
        current = self.systems[self.current_system]
        if current.system_id != mission.system_id:
            self.notify(f'Deliver this cargo at {self.system_name(mission.system_id)} station.', 3.5, YELLOW)
            return False
        cost = {mission.target: mission.required}
        ok, missing = self.affordable_resources(cost)
        if not ok:
            self.notify(f'Delivery short: need {missing} (ship hold plus this hangar).', 4, YELLOW)
            return False
        self.spend_resources(cost)
        mission.progress = mission.required
        mission.completed = True
        return True

    def retire_offer(self, mission):
        """An abandoned offer leaves the board instead of returning to it."""
        self.contract_board['terms'].pop(mission.mission_id, None)
        if is_offer(mission) and mission in self.missions:
            self.missions.remove(mission)
            if self.tracked_mission == mission.mission_id:
                self.tracked_mission = None

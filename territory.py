"""Faction territory: which civilian faction runs each station, and how firmly.

Every station is run by one of the three civilian factions (reputation.FACTIONS) with a hold
of 1-10. Each station also covers the systems nearest to it (its territory), so work done
anywhere in the sector counts for one station.

What moves control:
- Claiming a contract: the contract's faction (reputation.mission_faction) gains hold at the
  station whose territory the contract was in, or weakens the faction that runs it. When a
  hold reaches 0 the contract's faction takes the station over. Respected standing (50+) with
  that faction doubles the shift.
- Unrest: every few jumps, a station whose territory holds a Contested or Overrun system
  (living_sector.py) loses hold. If it falls to 0, the rival faction you stand best with
  moves in and cracks down: unrest across that territory drops to Calm, so a
  station does not change hands again until the area is neglected for a long while.

What control changes:
- Market prices and stock follow the running faction's demand (market.FACTION_DEMAND), and a
  contested station (hold 3 or less) pays 10% more for everything.
- Station terms: the reputation discount or surcharge is the one you have with the running
  faction.
- The contract board posts a fifth offer of the running faction's kind: bounties for the
  Union, surveys for Helix, deliveries for the Belt.
"""
from __future__ import annotations

import copy
import math

from reputation import FACTION_ORDER, FACTIONS

HOLD_MAX = 10
START_HOLD = 6
TAKEOVER_HOLD = 4
CONTESTED_HOLD = 3
CONTESTED_PRICE = 1.10
SECURED_PRESSURE = 0     # unrest left in a territory after a faction moves in (Calm)
RESPECTED = 50          # standing at which your contracts shift twice as much
EROSION_JUMPS = 4       # unrest wears down a station's hold once every this many jumps
# The extra contract a station posts for the faction that runs it.
FACTION_OFFER = {'union': 'bounty', 'helix': 'site', 'belt': 'delivery'}


def station_systems(systems):
    return [s for s in systems if s.has_station]


def initial_territory(systems):
    """The founding layout: stations take turns between the three factions."""
    return {s.system_id: {'owner': FACTION_ORDER[i % len(FACTION_ORDER)], 'hold': START_HOLD}
            for i, s in enumerate(station_systems(systems))}


def validate_territory(raw, systems):
    stations = {s.system_id for s in station_systems(systems)}
    if not isinstance(raw, dict) or set(raw) != stations:
        raise ValueError('Missing or invalid faction territory.')
    for entry in raw.values():
        if not isinstance(entry, dict) or set(entry) != {'owner', 'hold'}:
            raise ValueError('Invalid faction territory entry.')
        if entry['owner'] not in FACTIONS or type(entry['hold']) is not int or not 1 <= entry['hold'] <= HOLD_MAX:
            raise ValueError('Invalid faction territory control.')
    return copy.deepcopy(raw)


def nearest_station(systems, system):
    """The station whose territory a system lies in: the nearest on the sector map."""
    stations = station_systems(systems)
    return min(stations, key=lambda s: (math.hypot(s.x - system.x, s.y - system.y), systems.index(s)))


def hold_label(hold):
    return 'contested' if hold <= CONTESTED_HOLD else 'firm' if hold >= 8 else 'steady'


class TerritoryMixin:
    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def station_faction(self, system_id=None):
        """The faction running a station now, or None where there is no station."""
        system_id = system_id or self.systems[self.current_system].system_id
        entry = self.territory.get(system_id)
        return entry['owner'] if entry else None

    def station_hold(self, system_id=None):
        system_id = system_id or self.systems[self.current_system].system_id
        entry = self.territory.get(system_id)
        return entry['hold'] if entry else 0

    def station_contested(self, system_id=None):
        hold = self.station_hold(system_id)
        return 0 < hold <= CONTESTED_HOLD

    def territory_station(self, system_id):
        """The station system whose territory includes this system."""
        system = next(s for s in self.systems if s.system_id == system_id)
        return nearest_station(self.systems, system)

    def territory_systems(self, station_id):
        return [s for s in self.systems if self.territory_station(s.system_id).system_id == station_id]

    def territory_line(self, system_id):
        """'Frontier Union, hold 6/10 (steady)' for a station system."""
        entry = self.territory.get(system_id)
        if not entry:
            return ''
        return f"{FACTIONS[entry['owner']]['name']}, hold {entry['hold']}/{HOLD_MAX} ({hold_label(entry['hold'])})"

    # ------------------------------------------------------------------
    # Changes
    # ------------------------------------------------------------------
    def shift_territory(self, system_id, faction):
        """A contract for `faction` was claimed in `system_id`. Returns the station affected."""
        from game_data import CYAN, ORANGE, YELLOW
        station = self.territory_station(system_id)
        entry = self.territory[station.system_id]
        amount = 2 if self.reputation['standings'][faction] >= RESPECTED else 1
        if entry['owner'] == faction:
            entry['hold'] = min(HOLD_MAX, entry['hold'] + amount)
            return station
        entry['hold'] -= amount
        if entry['hold'] <= 0:
            self.hand_over_station(station, faction, f'{FACTIONS[faction]["name"]} has taken over {station.name}.', CYAN)
        else:
            self.notify(f'{FACTIONS[entry["owner"]]["short"]} hold on {station.name} weakens: '
                        f'{entry["hold"]}/{HOLD_MAX}' + (' (contested).' if entry['hold'] <= CONTESTED_HOLD else '.'),
                        3.5, ORANGE if entry['hold'] <= CONTESTED_HOLD else YELLOW)
            if entry['hold'] <= CONTESTED_HOLD:
                self.start_offensive(station, faction)    # offensives.py
        return station

    def hand_over_station(self, station, faction, message, color):
        self.territory[station.system_id] = {'owner': faction, 'hold': TAKEOVER_HOLD}
        self.notify(message + ' Its prices, terms and contracts change.', 5, color)
        self.post_news('territory', message)
        self.offensive_station_changed(station)

    def rival_faction(self, owner):
        """Who moves in when a faction loses a station to unrest: the rival you stand best with."""
        rivals = [f for f in FACTION_ORDER if f != owner]
        return max(rivals, key=lambda f: (self.reputation['standings'][f], -FACTION_ORDER.index(f)))

    def erode_territory(self):
        """Called once per jump: unrest wears down stations with troubled territory."""
        from game_data import ORANGE, RED
        if self.sector_activity['jumps'] % EROSION_JUMPS:
            return []
        changed = []
        for station in station_systems(self.systems):
            worst = max(self.system_unrest(self.systems.index(s))[0] for s in self.territory_systems(station.system_id))
            if worst < 2:
                continue
            entry = self.territory[station.system_id]
            entry['hold'] -= worst - 1
            changed.append(station)
            if entry['hold'] <= 0:
                rival = self.rival_faction(entry['owner'])
                self.hand_over_station(station, rival, f'Unrest broke {FACTIONS[entry["owner"]]["short"]} control of '
                                       f'{station.name}: {FACTIONS[rival]["name"]} moved in.', RED)
                self.secure_territory(station)
            elif entry['hold'] <= CONTESTED_HOLD:
                self.notify(f'Unrest is wearing down {station.name}: {self.territory_line(station.system_id)}.', 4, ORANGE)
                self.start_offensive(station, self.rival_faction(entry['owner']))
        return changed

    def secure_territory(self, station):
        """A faction that takes a station over from unrest calms its whole territory."""
        jumps = self.sector_activity['jumps']
        for system in self.territory_systems(station.system_id):
            record = self.sector_activity['systems'].get(system.system_id)
            if record is not None:
                record['pressure'] = min(self.system_pressure(self.systems.index(system)), SECURED_PRESSURE)
                record['left'] = jumps

    # ------------------------------------------------------------------
    # Effects
    # ------------------------------------------------------------------
    def territory_price(self, price, system_id):
        return max(1, round(price * CONTESTED_PRICE)) if self.station_contested(system_id) else price

    def territory_offer_maker(self, station):
        kind = FACTION_OFFER[self.station_faction(station.system_id)]
        return {'bounty': self.make_bounty_offer, 'site': self.make_site_offer, 'delivery': self.make_delivery_offer}[kind]

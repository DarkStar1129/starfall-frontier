"""How wingmen decide what to do in flight (wingmen.py flies the ships and holds the crew).

* Targets: each hostile in reach gets a score in metres, its distance less a bonus for what makes it
  worth shooting (see target_score). The lowest score wins, so a repair ship behind its escort is
  chosen over a drone in front of it.
* Flying: they circle the target, turning back now and then, get behind a Sentinel Aegis, steer
  around asteroids and do not shoot at rock.
* Falling back: with hull under FALL_BACK_HULL and shields nearly gone, a wingman shelters on the far
  side of you, still firing at what is in range, until the shields are up again.
* Guarding: the wing protects an escorted freighter, a site under attack or your outpost.
* Between fights: support pilots recharge the other wingman, salvagers fetch loot.

Nothing here is saved. A wingman's ``state`` says what they are doing, for the flight panel.
"""
from __future__ import annotations

import random

import pygame

from hostile_roles import AEGIS, SIPHONER, TENDER
from navigation import intercept_aim

Vec2 = pygame.Vector2

SHOT_SPEED = 780
COMBAT_RADIUS = 330              # Wingmen manoeuvre within this distance of you, or of what they guard.
GUARD_REACH = 700
GUARD_LEAVE = 1000               # A Guard order ends when you are further than this from what they guard.
GUARD_NEAR = 900                 # On Escort, they also cover something under attack this near to you.
CHASE = 150                      # How far past the stance's reach they follow a repair ship or the target they are on.
FALL_BACK_HULL, FALL_BACK_SHIELD, RETURN_SHIELD = .35, .25, .85
FETCH_RANGE = 700
MEND_RANGE, MEND_RATE = 450, 4
TURN_SECONDS = (2.5, 5.0)
SCATTER = (3.0, 2.0, 1.0)        # Degrees, by rank.
STATE_TEXT = {'fall_back': 'retreating', 'guard': 'guarding', 'fetch': 'fetching'}


def rock_ahead(start, end, rocks, margin):
    """The nearest rock that a straight line from start to end would touch, or None."""
    line = end - start
    length = line.length()
    if length < 1:
        return None
    heading = line / length
    hits = []
    for rock in rocks:
        offset = rock.pos - start
        along = offset.dot(heading)
        if 0 < along < length and abs(offset.cross(heading)) < rock.radius + margin:
            hits.append((along, rock))
    return min(hits, key=lambda h: h[0])[1] if hits else None


class WingTacticsMixin:
    # ------------------------------------------------------------------
    # What there is to guard
    # ------------------------------------------------------------------
    def guard_problem(self):
        """Why the wing cannot take, or keep, a Guard order. They do not win your defences while you are elsewhere."""
        ward = self.wing_ward()
        if ward is None:
            return 'Nothing to guard here: a moving freighter, a site under attack or your outpost.'
        if ward[1].distance_to(self.player.pos) > GUARD_LEAVE:
            return f'Too far from {ward[0]}: the wing guards it while you are within {GUARD_LEAVE} m.'
        return ''

    def wing_ward(self, under_attack=False):
        """(name, position) of what the wing can guard in this system, or None."""
        _, terms = self.active_freighter()
        if terms is not None and terms['state'] == 'moving':
            return 'the freighter', Vec2(terms['pos'])
        for _, record, data, site in self.story_steps_here('guard'):
            if record['groups']:
                return data['name'], site.pos
        post = self.outpost_here()
        if post and (self.raid_active() or not under_attack):
            return 'your outpost', Vec2(post['pos'])
        return None

    def escort_ward(self):
        """Where something is under attack near you, which wingmen on Escort also cover, or None."""
        ward = self.wing_ward(under_attack=True) if self.wing_order == 'escort' else None
        return ward[1] if ward and ward[1].distance_to(self.player.pos) <= GUARD_NEAR else None

    # ------------------------------------------------------------------
    # Targets
    # ------------------------------------------------------------------
    def target_score(self, ship, enemy):
        """Metres: lower is better."""
        score = enemy.pos.distance_to(ship.pos) - 200 * (1 - enemy.hull / max(1, enemy.hull_max))
        if enemy is ship.target:
            score -= 150                 # Finish what you started.
        if enemy.kind == TENDER:
            score -= 450
        elif enemy.kind == SIPHONER and self.siphoning(enemy):
            score -= 250
        elif enemy.kind == AEGIS:
            score += 150
        if any(other is not ship and other.target is enemy for other in self.wing_ships.values()):
            score -= 100                 # Two ships on one target finish it sooner.
        return score

    def pick_wing_target(self, ship, reach, centre):
        """The best hostile within reach of the centre, or of something under attack near you."""
        ward = self.escort_ward()
        spots = [(centre, reach)]
        if ward:
            spots.append((ward, GUARD_REACH))
        chase = CHASE if self.wing_order != 'hold' else 0
        hostiles = [e for e in self.enemies if e.alive and not e.cloaked
                    and any(e.pos.distance_to(spot) <= limit + (chase if e is ship.target or e.kind == TENDER else 0)
                            for spot, limit in spots)]
        return min(hostiles, key=lambda e: self.target_score(ship, e), default=None)

    # ------------------------------------------------------------------
    # Falling back
    # ------------------------------------------------------------------
    def wing_falls_back(self, ship, stats):
        """Whether this wingman is out of the fight for now. It ends when the shields are back up."""
        pilot = ship.pilot
        if self.wing_order in ('hold', 'form_up') or not self.nearest_threat(ship.pos):
            ship.falling_back = False
        elif pilot['hull'] < stats['hull_max'] * FALL_BACK_HULL and pilot['shield'] < stats['shield_max'] * FALL_BACK_SHIELD:
            ship.falling_back = True
        elif pilot['shield'] >= stats['shield_max'] * RETURN_SHIELD:
            ship.falling_back = False
        return ship.falling_back

    def nearest_threat(self, pos):
        hostiles = [e for e in self.enemies if e.alive and not e.cloaked and e.pos.distance_to(pos) <= 1000]
        return min(hostiles, key=lambda e: e.pos.distance_to(pos), default=None)

    # ------------------------------------------------------------------
    # Where to fly
    # ------------------------------------------------------------------
    def wing_goal(self, ship, slot, stats, target, dt):
        """Where this wingman wants to be; also sets what they are doing (ship.state)."""
        ship.state = ''
        order = self.wing_order
        if order == 'hold':
            return self.wing_holds.setdefault(ship.name, Vec2(ship.pos))
        if self.wing_falls_back(ship, stats):
            ship.state = 'fall_back'
            away = self.player.pos - self.nearest_threat(ship.pos).pos
            away = away.normalize() if away.length_squared() > 1 else Vec2(-1, 0)
            return self.player.pos + (away * 170).rotate((-22, 22)[slot % 2])
        ward = self.wing_ward() if order == 'guard' else None
        if target is not None:
            goal = self.attack_point(ship, stats, target, dt)
            if order == 'attack':
                return goal
            centre = ward[1] if ward else self.player.pos
            if order == 'escort' and target.pos.distance_to(centre) > stats['range'] + COMBAT_RADIUS:
                centre = self.escort_ward() or centre     # It is after something you are protecting.
            if goal.distance_to(centre) > COMBAT_RADIUS:
                goal = centre + (goal - centre).normalize() * COMBAT_RADIUS
            return goal
        if ward:
            ship.state = 'guard'
            return ward[1] + Vec2(150, 0).rotate(180 * slot + self.play_seconds * 14)
        if order == 'escort' and ship.pilot['role'] == 'salvager':
            loot = self.loot_to_fetch(ship)
            if loot is not None:
                ship.state = 'fetch'
                return loot.pos
        return self.formation_point(slot)

    def attack_point(self, ship, stats, target, dt):
        """Circle the target at half weapon range, or get behind it if its front is shielded."""
        reach = stats['range'] * .5
        ship.turn_left -= dt
        if ship.turn_left <= 0:
            ship.turn_left = random.uniform(*TURN_SECONDS)
            ship.turn = -ship.turn
        away = ship.pos - target.pos
        away = away.normalize() if away.length_squared() else Vec2(1, 0)
        if target.kind == AEGIS:
            behind = Vec2(-1, 0).rotate(target.angle)
            swing = away.angle_to(behind)
            swing = (swing + 180) % 360 - 180
            return target.pos + away.rotate(max(-50, min(50, swing))) * reach
        return target.pos + away.rotate(24 * ship.turn) * reach

    def loot_to_fetch(self, ship):
        if self.nearest_threat(self.player.pos):
            return None
        items = [item for item in self.loot if not item.picked and item.pos.distance_to(self.player.pos) <= FETCH_RANGE]
        return min(items, key=lambda item: item.pos.distance_to(ship.pos), default=None)

    def steer_clear(self, ship, goal):
        """The goal, or a point beside the rock that is in the way."""
        rock = rock_ahead(ship.pos, goal, self.rocks(), 34)
        if rock is None:
            return goal
        heading = (goal - ship.pos).normalize()
        side = heading.rotate(90 if (rock.pos - ship.pos).cross(heading) > 0 else -90)
        return rock.pos + side * (rock.radius + 70)

    # ------------------------------------------------------------------
    # Shooting and helping
    # ------------------------------------------------------------------
    def wing_aim(self, ship, target, stats, rank):
        """The direction to fire in, or None when there is no shot."""
        life = stats['range'] / SHOT_SPEED
        solution = intercept_aim(ship.pos, Vec2(), target.pos, target.vel, SHOT_SPEED, life, 30)
        point = Vec2(solution[0]) if solution else Vec2(target.pos)
        if rock_ahead(ship.pos, point, self.rocks(), 4):
            return None
        aim = point - ship.pos
        aim = aim.normalize() if aim.length_squared() else Vec2(1, 0)
        return aim.rotate(random.uniform(-SCATTER[rank], SCATTER[rank]))

    def mend_wing(self, ship, power, dt):
        """A support pilot recharges the other wingman's shields when yours are full."""
        from wingmen import pilot_stats
        if self.player.shield < self.player.stats['shield_max']:
            return
        for _, other in self.active_wingmen():
            if other is not ship and other.pos.distance_to(ship.pos) <= MEND_RANGE:
                other.pilot['shield'] = min(pilot_stats(other.pilot)['shield_max'], other.pilot['shield'] + MEND_RATE * power * dt)

    def wing_state_text(self, name):
        ship = self.wing_ships.get(name)
        return STATE_TEXT.get(ship.state, '') if ship else ''

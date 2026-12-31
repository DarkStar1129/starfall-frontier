"""The Last Watch: the end of the campaign, after the Warden of Axiom.

The Warden was holding a gate in Axiom Gate shut. You find its seat, build a lock and hold the gate against three waves of
Sentinels and the Witness, which fights with the attacks of every warlord you have beaten. Who stands with you depends on
your standing with the factions, the stories you finished and how, your outpost and your rematches: ``ally_state``. You
can win alone, but it is hard. Then you decide what becomes of the gate, and an epilogue (epilogue.py) tells what became
of everyone.

Saved in ``self.finale`` (see ``empty_finale``). Jumping away or losing your ship breaks the battle off; it starts again at
the wave you had reached. The Witness's attacks are those of warlord_moves.py and are not saved, like a rematch's.
"""
from __future__ import annotations

import copy
import math
import random

import pygame

from epilogue import validate_pages
from finale_data import (ACTIONS, ALLIES, BATTLE, CHOICES, COST, CREDITS, DECISION, DONE, ESCORT, FINISHED, GATE_SYSTEM, GATE_TAG, LEARNED, LOCK,
                         MODULES, PATROLS, RIVALS, SEAT, TEXTS, TITLES, TURN_ALONE, TURN_TOGETHER, WAVE_LINES, WAVES, WITNESS)
from interface import CARD, CYAN, DIM, GREEN, WHITE, YELLOW
from persistence import object_data
from rendering import draw
from visual_fx import add_glow

Vec2 = pygame.Vector2

SITE_TYPE = 'Finale Site'
MARKER = ':finale:'
SITE_ID = f'{GATE_SYSTEM}{MARKER}gate'
BOUND = 'holding the gate'        # Where the patrols that came with you are "going".
GATE_COLOR = (255, 214, 140)

LULL = 7.0                        # Seconds before each wave.
WAVE_THREAT, WITNESS_THREAT = 6, 3
ARRIVAL = 620                     # How far from the gate a wave arrives.
HOLD_RADIUS = 1200
RESPECTED, ALLIED = 50, 80        # The standing a faction asks for; the second if you once betrayed it.
OUTPOST_LEVELS, RIVAL_WINS = 3, 3
BELT_REPAIR = .25                 # Of your full hull, after every wave.
OUTPOST_REPAIR = .01              # Of your full hull, every second.
EVERY = (4.8, 3.4)                # Seconds between the special attacks of the Witness, in its two phases.
JAMMED = 1.4                      # How much longer it waits between attacks with the Tern against it.
STEP_XP, FINISH_XP = 100, 500


def empty_finale():
    """warden: beaten in this campaign. wave: the wave the battle has reached, 4 for the Witness, 0 outside its stage.
    allies: who came to the current or last battle. story: the pages of the epilogue."""
    return {'stage': 0, 'warden': False, 'wave': 0, 'lull': 0.0, 'active': False, 'allies': [], 'choice': '', 'followed': False, 'story': []}


def older_finale(trophies):
    """For saves from before the ending: the trophy shows that the Warden has been beaten."""
    return {**empty_finale(), 'warden': isinstance(trophies, dict) and bool(trophies.get('warden_axiom'))}


def site_name(record):
    if record['stage'] == FINISHED:
        return CHOICES[record['choice']][5]
    return "The Warden's seat" if record['stage'] <= LOCK else 'The gate'


def missing_site(system, taken, present, record, factory):
    if system.system_id != GATE_SYSTEM or record['stage'] < SEAT or SITE_ID in present:
        return []
    rng = random.Random(f'{system.seed}{MARKER}')
    for _ in range(300):
        point = Vec2(rng.randint(1200, 4400), rng.randint(1200, 4400))
        if point.distance_to((2800, 2800)) > 1100 and all(point.distance_to(p) > 420 for p in taken):
            break
    poi = factory(SITE_TYPE, point, 5, system.faction, hidden=True, name=site_name(record))
    poi.story_id = SITE_ID
    poi.reward_hint = 'The Last Watch'
    return [poi]


def battle_hostile(enemy):
    return enemy.kind == WITNESS or enemy.name.startswith(GATE_TAG)


def validate_finale(raw, decoded, systems, current, player):
    if not isinstance(raw, dict) or set(raw) != set(empty_finale()):
        raise ValueError('Missing or invalid ending.')
    stage, wave, lull, active, allies, choice = (raw[k] for k in ('stage', 'wave', 'lull', 'active', 'allies', 'choice'))
    if type(stage) is not int or not 0 <= stage <= FINISHED or any(type(raw[k]) is not bool for k in ('warden', 'active', 'followed')) \
            or stage and not raw['warden']:
        raise ValueError('Invalid progress of the ending.')
    last = len(WAVES) + 1
    if type(wave) is not int or not (1 <= wave <= last if stage == BATTLE else wave == 0) \
            or type(lull) not in (int, float) or not 0 <= lull <= LULL or lull and not active \
            or active and (stage != BATTLE or systems[current].system_id != GATE_SYSTEM):
        raise ValueError('Invalid battle for the gate.')
    if not isinstance(allies, list) or any(a not in ALLIES for a in allies) or len(set(allies)) != len(allies) or allies and stage < BATTLE:
        raise ValueError('Invalid allies.')
    if type(choice) is not str or (stage == FINISHED) != (choice in CHOICES) or stage < FINISHED and choice \
            or raw['followed'] and not 1 <= stage < FINISHED:
        raise ValueError('Invalid decision about the gate.')
    validate_pages(raw['story'], stage == FINISHED)
    if player.owned_modules & set(MODULES) != ({CHOICES[choice][4]} - {None} if choice else set()):
        raise ValueError('Equipment does not match the decision about the gate.')
    for sid, state in decoded.items():
        found = [p for p in state['pois'] if MARKER in p.story_id]
        due = sid == GATE_SYSTEM and stage >= SEAT
        if [p.story_id for p in found] != [SITE_ID] * due or any(p.type != SITE_TYPE or p.resolved != (stage == FINISHED) for p in found):
            raise ValueError('The gate and the story disagree.')
        if any(battle_hostile(e) for e in state['enemies']) and not (active and sid == GATE_SYSTEM):
            raise ValueError('Hostiles of a battle that is not being fought.')
        if any(e.kind == WITNESS for e in state['enemies']) and wave != last:
            raise ValueError('The Witness is early.')
    return copy.deepcopy(raw)


class FinaleMixin:
    def reset_finale_ui(self):
        self.finale_told = False
        self.finale_return = 'flight'
        self.epilogue_return = 'finale'
        self.epilogue_page = 0

    # ------------------------------------------------------------------
    # The site
    # ------------------------------------------------------------------
    def add_finale_sites(self, system, pois):
        from world import POI
        pois += missing_site(system, [p.pos for p in pois], {p.story_id for p in pois}, self.finale, POI)

    def sync_finale_sites(self):
        """After the story has moved on: the site appears, or changes its name."""
        from world import POI
        record = self.finale
        name, done = site_name(record), record['stage'] == FINISHED
        for index, system in enumerate(self.systems):
            state = self.system_states.get(system.system_id)
            if index == self.current_system:
                self.add_finale_sites(system, self.pois)
                self.well_field = None      # Wells keep clear of sites.
            elif state:
                saved = state['pois']
                saved.extend(object_data(p) for p in missing_site(
                    system, [Vec2(r['pos']) for r in saved], {r.get('story_id', '') for r in saved}, record, POI))
                for row in saved:
                    if row.get('story_id') == SITE_ID:
                        row.update(name=name, resolved=done)
        site = self.finale_site()
        if site:
            site.name, site.resolved = name, done

    def finale_site(self):
        return next((p for p in self.pois if p.story_id == SITE_ID), None)

    def scan_finale_sites(self):
        """Part of every scanner pulse."""
        site = self.finale_site()
        if site is None or site.pos.distance_to(self.player.pos) > self.scan_reach():
            return
        site.discovered = True
        if self.finale['stage'] == SEAT:
            self.finish_finale_step()

    # ------------------------------------------------------------------
    # Who comes
    # ------------------------------------------------------------------
    def rival(self):
        """The warlord that respects you most, once you have beaten it often enough. The Warden is gone for good."""
        wins = {kind: self.rematches['wins'][kind] for kind in RIVALS}
        best = max(wins, key=wins.get)
        return best if wins[best] >= RIVAL_WINS else ''

    def ally_state(self, key):
        """(whether they would come now, what is missing)."""
        if key in PATROLS:
            story = self.faction_stories['stories'][key]['choice']
            standing, need = self.reputation['standings'][key], ALLIED if story == 'betray' else RESPECTED
            if key in self.traffic['wanted']:
                return False, 'They want you for robbery. Pay the fine first.'
            text = f'Standing {standing:+d}, needs +{need}' + (': they have not forgotten.' if story == 'betray' else '.')
            return standing >= need, text
        if key == 'tern':
            if self.operation['stage'] < 7:
                return False, 'Finish Long Echo to bring them home.'
            return self.operation['choice'] != 'sell', 'You sold what they would have needed.'
        if key == 'lantern':
            if not self.ashfall['choice']:
                return False, 'Finish The Last Lantern.'
            return self.ashfall['choice'] == 'light', 'You sold their star. They have no light to spare.'
        if key == 'outpost':
            levels = sum(self.outpost['modules'].values()) if self.outpost else 0
            return levels >= OUTPOST_LEVELS, f'{levels} of {OUTPOST_LEVELS} module levels.' if self.outpost else 'Build an outpost and three module levels.'
        most = max(self.rematches['wins'][kind] for kind in RIVALS)
        return bool(self.rival()), f'Beat one warlord in {RIVAL_WINS} rematches. So far: {most}.'

    def willing_allies(self):
        return [key for key in ALLIES if self.ally_state(key)[0]]

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------
    def finale_problem(self):
        """What stands between you and the action button; '' when it is ready."""
        stage = self.finale['stage']
        if stage == FINISHED:
            return ''
        if not self.finale['warden']:
            return 'Beat the Warden of Axiom first.'
        if stage in (0, LOCK, DECISION):
            if not self.at_fitting_station():
                return 'Dock at any station' + (' to accept.' if stage == 0 else ' and decide.' if stage == DECISION else '.')
            missing = {k: n - self.material_balance(k) for k, n in COST.items() if self.material_balance(k) < n} if stage == LOCK else {}
            return f'Still needed: {self.cost_line(missing)}.' if missing else ''
        site = self.finale_site()
        if site is None:
            return f'Travel to {self.system_name(GATE_SYSTEM)}.'
        if self.finale['active']:
            return 'Hold the gate.'
        if stage == SEAT or not site.discovered:
            return "Scan to find the Warden's seat." if stage == SEAT else 'Scan to find the gate.'
        if self.rematch_boss():
            return 'Finish the rematch first.'
        if self.docked or self.player.pos.distance_to(site.pos) >= site.radius + 75:
            return 'Approach the gate.'
        return ''

    def advance_finale(self):
        """The action button: accept, deliver, fight or read."""
        stage, problem = self.finale['stage'], self.finale_problem()
        if problem or stage == DECISION:
            self.notify(problem or 'Choose what becomes of the gate.', 4, YELLOW)
            return False
        if stage == FINISHED:
            self.open_epilogue()
        elif stage == BATTLE:
            self.begin_gate_battle()
        else:
            if stage == LOCK and not self.pay_cost(COST):
                return False
            self.follow_finale()
            self.chart_systems((GATE_SYSTEM,))
            self.finish_finale_step()
        return True

    def finish_finale_step(self):
        """Pay for the current stage and begin the next."""
        record = self.finale
        stage = record['stage']
        self.log_story('The Last Watch', TITLES[stage], stage)
        self.player.credits += CREDITS[stage]
        self.record_stat('credits_earned', CREDITS[stage], check=False)
        self.gain_xp(STEP_XP)
        self.play_sound('reward')
        record.update(stage=stage + 1, active=False, wave=int(stage + 1 == BATTLE), lull=0.0)
        self.sync_finale_sites()
        self.notify(DONE[stage], 9, CYAN)
        self.notify(f'The Last Watch: {TITLES[stage + 1]}.', 5, GREEN)
        self.autosave('The Last Watch')

    def finale_hears_of(self, enemy):
        """A hostile was destroyed outside the simulator."""
        if enemy.kind == 'warden_axiom':
            self.finale['warden'] = True
        elif enemy.kind == WITNESS and self.finale['active']:
            self.win_gate_battle()

    def tell_of_finale(self):
        """On docking: say once a session what the Sentinels are doing."""
        if not self.finale_told and self.finale['warden'] and self.finale['stage'] == 0:
            self.finale_told = True
            self.notify('Every Sentinel in the sector has turned to face Axiom Gate: open The Last Watch [O].', 8, CYAN)

    # ------------------------------------------------------------------
    # The battle
    # ------------------------------------------------------------------
    def begin_gate_battle(self):
        record, site = self.finale, self.finale_site()
        record.update(active=True, lull=LULL, allies=self.willing_allies())
        self.follow_finale()
        self.stop_extraction()
        self.reset_warlords()
        self.call_patrols(site)
        came = record['allies']
        names = [ALLIES[key][0] for key in came]
        self.play_sound('alarm')
        self.open_menu('flight')
        self.notify('The lock is on. Hold the gate.' + ('' if came else ' Nobody else came.'), 6, YELLOW)
        if came:
            self.notify('With you: ' + ', '.join(names) + '.', 8, GREEN)
        self.autosave('the battle for the gate')

    def call_patrols(self, site):
        from traffic import MAX_SHIPS, TrafficShip
        from traffic_data import ROLES
        kinds = [key for key in PATROLS if key in self.finale['allies']
                 for _ in range(PATROLS[key] + (self.faction_stories['stories'][key]['choice'] == 'back'))]
        scale = 1.3 * (1 + .3 * (self.systems[self.current_system].difficulty - 1))
        for i, faction in enumerate(kinds[:MAX_SHIPS - len(self.traffic_ships)]):
            self.traffic['number'] += 1
            spot = self.in_world(site.pos + Vec2(260, 0).rotate(360 * i / len(kinds)))
            ship = TrafficShip(self.traffic['number'], f'patrol_{faction}', self.traffic_name(), spot, ROLES['patrol']['hull'] * scale, ROLES['patrol']['shield'] * scale)
            ship.bound = BOUND
            self.traffic_ships.append(ship)
            self.fx.arrival(spot)
        self.keep_patrols(site)

    def keep_patrols(self, site):
        """They circle the gate for as long as the battle lasts, and then go home by their last stop."""
        ships = [s for s in self.traffic_ships if s.bound == BOUND]
        for i, ship in enumerate(ships):
            if len(ship.route) < 2:
                angle = Vec2(ship.pos - site.pos).angle_to(Vec2(1, 0))
                stops = [self.in_world(site.pos + Vec2(300 + 40 * (i % 3), 0).rotate(-angle + 70 * step)) for step in (1, 2)]
                ship.route += [[p.x, p.y, 0.0] for p in stops]

    def update_finale(self, dt):
        """Every flight frame, once destroyed hostiles are gone."""
        record = self.finale
        site = self.finale_site() if record['active'] else None
        if site is None:
            return
        self.keep_patrols(site)
        if 'outpost' in record['allies']:
            hull = self.player.hull + self.player.stats['hull_max'] * OUTPOST_REPAIR * dt
            self.player.hull = max(self.player.hull, min(self.repair_limit(), hull))
        if record['lull'] > 0:
            record['lull'] = max(0.0, record['lull'] - dt)
            if not record['lull']:
                self.send_wave(site)
        elif not any(battle_hostile(e) for e in self.enemies):
            if record['wave'] > len(WAVES):         # The Witness is gone without having been beaten.
                record['active'] = False
                return
            self.finish_wave()

    def wave_kinds(self, wave):
        kinds = WAVES[wave - 1]
        return kinds[:math.ceil(len(kinds) / 2)] if wave == 2 and 'rival' in self.finale['allies'] else kinds

    def send_wave(self, site):
        from game_data import ENEMY_STATS
        wave = self.finale['wave']
        turn = random.Random(f'{self.session_id}:gate:{wave}').uniform(0, 360)
        self.play_sound('alarm')
        self.notify(WAVE_LINES[wave - 1], 6, YELLOW)
        if wave > len(WAVES):
            self.spawn_enemy(WITNESS, self.in_world(site.pos + Vec2(ARRIVAL, 0).rotate(turn)), WITNESS_THREAT, elite=False)
            boss = self.enemies[-1]
            if 'lantern' in self.finale['allies']:
                boss.shield_max /= 2
                boss.shield = boss.shield_max
                self.notify('Lantern Rest: "Look up." For a moment there is a second sun, and the Witness turns away from it.', 7, GREEN)
            if 'tern' in self.finale['allies']:
                boss.cooldown_mult *= JAMMED
                self.notify('The Tern: "It hears everything, does it? Then we will sing."', 7, GREEN)
            self.reset_warlords()
            self.target = ('enemy', boss)
            self.fx.arrival(boss.pos)
            return
        kinds = self.wave_kinds(wave)
        if len(kinds) < len(WAVES[wave - 1]):
            self.notify(RIVALS.get(self.rival(), 'Somebody is fighting the rest of them.'), 8, GREEN)
        for i, kind in enumerate(kinds):
            self.spawn_enemy(kind, self.in_world(site.pos + Vec2(ARRIVAL, 0).rotate(turn + (i - (len(kinds) - 1) / 2) * 32)), WAVE_THREAT, elite=False)
            self.enemies[-1].name = GATE_TAG + ENEMY_STATS[kind]['name']
            self.fx.arrival(self.enemies[-1].pos)

    def finish_wave(self):
        record, player = self.finale, self.player
        record['wave'] += 1
        record['lull'] = LULL
        words = f'Wave {record["wave"] - 1} of {len(WAVES)} is beaten.'
        if 'helix' in record['allies']:
            player.shield = player.stats['shield_max']
            words += ' Helix recharges your shields.'
        if 'belt' in record['allies']:
            player.hull = max(player.hull, min(self.repair_limit(), player.hull + player.stats['hull_max'] * BELT_REPAIR))
            words += ' The Belt patches your hull.'
        self.play_sound('reward')
        self.notify(words, 6, GREEN)
        self.autosave('wave beaten')

    def witness(self):
        return next((e for e in self.enemies if e.kind == WITNESS and e.alive), None)

    def witness_moves(self, phase):
        """What it has learned from you: at least the Warden's own attacks."""
        moves = [LEARNED[kind][phase - 1] for kind in LEARNED if self.trophies[kind] or kind == 'warden_axiom']
        return list(dict.fromkeys(moves))

    def run_witness(self, boss, dt):
        """In place of update_warlord while the battle lasts."""
        from warlords import AWAKE
        if boss.phase == 1 and boss.hull <= boss.hull_max / 2:
            self.turn_witness(boss)
        self.gather = max(0.0, self.gather - dt)
        boss.guarded = self.gather > 0
        self.update_moves(boss, dt)
        if self.gather > 0 or self.warlord_moves or self.hidden() or self.player.hull <= 0 or boss.pos.distance_to(self.player.pos) > AWAKE:
            return
        self.next_move -= dt
        if self.next_move <= 0:
            self.next_move = EVERY[boss.phase - 1] * (JAMMED if 'tern' in self.finale['allies'] else 1)
            moves = self.witness_moves(boss.phase)
            self.last_move = moves[(moves.index(self.last_move) + 1) % len(moves)] if self.last_move in moves else moves[0]
            self.start_move(boss, self.last_move)

    def turn_witness(self, boss):
        from warlord_moves import WARN
        from warlords import GATHER, REFILL
        boss.phase = 2
        boss.shield = max(boss.shield, boss.shield_max * REFILL)
        self.gather, self.next_move, self.last_move, self.warlord_moves = GATHER, .8, '', []
        for i, kind in enumerate(ESCORT):
            self.spawn_enemy(kind, self.in_world(boss.pos + Vec2(0, 210 * (1 - 2 * i)).rotate(boss.angle)), WAVE_THREAT, elite=False)
            self.enemies[-1].name = GATE_TAG + self.enemies[-1].name
        self.play_sound('alarm')
        self.fx.explosion(boss.pos, 60, WARN)
        self.notify(TURN_TOGETHER if len(self.finale['allies']) + len(self.wingmen['pilots']) >= 3 else TURN_ALONE, 6, YELLOW)

    def stand_down(self):
        """The hostiles of the battle leave."""
        for enemy in self.enemies:
            if battle_hostile(enemy) and enemy.alive:
                self.fx.arrival(enemy.pos)
        self.enemies = [e for e in self.enemies if not battle_hostile(e)]
        if self.target is not None and self.target[0] == 'enemy' and self.target[1] not in self.enemies:
            self.target = None
        for ship in self.traffic_ships:
            if ship.bound == BOUND:
                ship.bound = 'the way home'
        self.finale.update(active=False, lull=0.0)
        self.reset_warlords()

    def win_gate_battle(self):
        self.stand_down()
        self.post_news('battle', 'The gate in Axiom Gate has been held. All over the sector, Sentinels have put out their lights.')
        self.finish_finale_step()
        self.check_achievements()

    def leave_finale(self):
        """You jumped away or lost your ship: the battle waits for another try, at the wave it had reached."""
        if self.finale['active']:
            self.stand_down()
            self.notify('The Sentinels close around the gate. ' + (f'You held it until wave {self.finale["wave"]}: start again from there.'
                        if 1 < self.finale['wave'] <= len(WAVES) else 'Only the Witness is left: start again with it.'
                        if self.finale['wave'] > len(WAVES) else 'Come back when you are ready.'), 8, YELLOW)

    # ------------------------------------------------------------------
    # The decision
    # ------------------------------------------------------------------
    def finale_reward(self, choice):
        _, _, credits, standing, module, _ = CHOICES[choice]
        parts = [f'{credits:,} cr']
        if standing:
            parts.append(f'+{standing} standing with every faction')
        if module:
            parts.append(MODULES[module][1]['name'])
        return ', '.join(parts)

    def request_finale_choice(self, choice):
        if self.finale['stage'] == DECISION and not self.finale_problem():
            self.ask(CHOICES[choice][0] + '?', f'You receive: {self.finale_reward(choice)}. This cannot be changed later. You can keep flying afterwards.',
                     lambda: self.choose_finale_ending(choice))

    def choose_finale_ending(self, choice):
        from epilogue import write_epilogue
        if self.finale['stage'] != DECISION or choice not in CHOICES or self.finale_problem():
            return False
        title, effect, credits, standing, module, _ = CHOICES[choice]
        self.player.credits += credits
        self.record_stat('credits_earned', credits, check=False)
        if module:
            self.player.owned_modules.add(module)
        for faction in self.reputation['standings'] if standing else ():
            self.change_reputation(faction, standing, f'The Last Watch: {title}')
        self.finale.update(stage=FINISHED, choice=choice, followed=False)
        self.finale['story'] = write_epilogue(self)
        self.sync_finale_sites()
        self.gain_xp(FINISH_XP)
        self.post_news('territory', effect)
        self.write_log('story', f'The Last Watch: {title}. {effect}')
        self.autosave('The Last Watch finished')
        self.check_achievements()
        self.open_epilogue()
        return True

    # ------------------------------------------------------------------
    # Following and drawing
    # ------------------------------------------------------------------
    def follow_finale(self):
        """Show this story as the objective in flight."""
        self.follow_story('')
        self.finale['followed'] = True

    def finale_progress(self):
        record, stage = self.finale, self.finale['stage']
        if stage == FINISHED:
            return f'You chose: {CHOICES[record["choice"]][0]}.'
        if stage == LOCK:
            return 'Deliver ' + ', '.join(f'{self.material_balance(k)}/{n} {k.replace("_", " ")}' for k, n in COST.items()) + ' to any station'
        if stage == BATTLE and record['active']:
            wave, boss = record['wave'], self.witness()
            if boss:
                return f'The Witness: hull {max(1, round(100 * boss.hull / boss.hull_max))}%'
            name = 'The Witness' if wave > len(WAVES) else f'Wave {wave} of {len(WAVES)}'
            if record['lull'] > 0:
                return f'{name} in {math.ceil(record["lull"])} s'
            left = sum(battle_hostile(e) for e in self.enemies)
            site = self.finale_site()
            return f'{name}: {left} left' + (' | Return to the gate' if self.player.pos.distance_to(site.pos) > HOLD_RADIUS else '')
        return self.finale_problem() or ('Choose what becomes of the gate' if stage == DECISION else 'Ready: open the story to continue')

    def draw_finale(self):
        """The gate: broken rings that turn around the site, closer together the further it is open."""
        site = self.finale_site()
        if site is None or not site.discovered:
            return
        record, at = self.finale, site.pos - self.camera
        if not pygame.Rect(-260, -260, 1800, 1240).collidepoint(at):
            return
        stage, still = record['stage'], self.settings['reduce_flashes']
        shut = record['choice'] == 'seal'
        clock = 0 if shut else self.fx.time * (22 if record['active'] else 7)
        glow = {'seal': .1, 'open': .8, 'watch': .35}.get(record['choice'], .55 if record['active'] else .3)
        add_glow(self.screen, at, 150, GATE_COLOR, glow * (1 if still else .85 + .15 * math.sin(self.fx.time * 1.7)))
        for radius, turn, pieces in ((104, 1, 3), (124, -1, 4), (146, .6, 5)):
            sweep = 360 / pieces * (1 if shut else .62)
            for piece in range(pieces):
                start = clock * turn + 360 * piece / pieces
                points = [at + Vec2(radius, 0).rotate(start + sweep * i / 12) for i in range(13)]
                for a, b in zip(points, points[1:]):
                    draw.line(self.screen, GATE_COLOR if stage > SEAT else DIM, a, b, 3 if radius == 124 else 2)
        if record['active']:
            draw.circle(self.screen, GATE_COLOR, at, 190, 1)

    def draw_witness(self, boss):
        self.draw_moves(boss)
        if boss.guarded:
            draw.circle(self.screen, CYAN, boss.pos - self.camera, boss.radius + 16, 3)

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------
    def track_finale(self):
        """Fly the objective: set a waypoint here, or say which system to jump to."""
        self.follow_finale()
        self.docked = False
        stage, site = self.finale['stage'], self.finale_site()
        if stage in (SEAT, BATTLE) and site is not None:
            if stage == BATTLE:
                site.discovered = True
            self.target = ('poi', site)
            self.set_waypoint(site.name, site.pos)
        else:
            self.route_home()
            if stage in (SEAT, BATTLE):
                self.notify(f'Return to the local station or beacon, then jump to {self.system_name(GATE_SYSTEM)}.', 5, CYAN)
            elif not self.systems[self.current_system].has_station:
                self.notify('Jump to any system with a station.', 5, CYAN)
        self.open_menu('flight')

    def open_finale(self):
        if self.state not in ('finale', 'finale_allies', 'epilogue'):
            self.finale_return = self.state
        self.show_map = False
        self.open_menu('finale')

    def menu_finale(self):
        record = self.finale
        stage = record['stage']
        self.page_panel('The Last Watch', 'The end of the campaign. You can keep flying afterwards. Esc returns.')
        if stage < DECISION:
            self.button((820, 45, 378, 40), f'Who will come: {len(self.willing_allies())} of {len(ALLIES)}', lambda: self.open_menu('finale_allies'))
        draw.rect(self.screen, CARD, (76, 132, 710, 456), border_radius=10)
        self.text(TITLES[stage], 94, 146, 672, CYAN)
        self.text(TEXTS[stage] if stage < FINISHED else CHOICES[record['choice']][1], 94, 182, 672, WHITE, self.font, 6)
        problem = self.finale_problem()
        for number, title in enumerate(TITLES[1:FINISHED], 1):
            color = GREEN if stage > number else CYAN if stage == number else DIM
            prefix = 'DONE' if stage > number else 'NOW' if stage == number else str(number)
            self.text(f'{prefix} / {title}', 810, 150 + (number - 1) * 57, 376, color, self.small, 2)
        if stage == DECISION:
            for i, choice in enumerate(CHOICES):
                y = 376 + i * 56
                self.button((94, y, 246, 46), CHOICES[choice][0], lambda c=choice: self.request_finale_choice(c), enabled=not problem)
                self.text(self.finale_reward(choice), 352, y - 1, 424, DIM, self.small, 2)
            self.text(problem, 94, 552, 672, YELLOW, self.small)
        else:
            progress = self.finale_progress() if stage else ''
            self.text(progress if progress != problem else '', 94, 386, 672, GREEN, self.small, 2)
            if stage < FINISHED:
                self.text(f'Reward: {CREDITS[stage]:,} cr' + (", a warlord's loot and the decision about the gate" if stage == BATTLE else ''), 94, 446, 672, CYAN, self.small)
                self.text(problem or 'Ready.', 94, 490, 672, YELLOW if problem else GREEN, self.small, 2)
        if stage == BATTLE and record['wave'] > 1:
            self.text('You start again at ' + (f'wave {record["wave"]}.' if record['wave'] <= len(WAVES) else 'the Witness.'), 94, 538, 672, DIM, self.small)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)
        self.button((297, 604, 320, 44), 'Track objective', self.track_finale, enabled=1 <= stage < FINISHED)
        self.button((634, 604, 564, 44), ACTIONS[stage], self.advance_finale, enabled=not problem and stage != DECISION, accent=True)

    def menu_finale_allies(self):
        came = self.willing_allies()
        self.page_panel('Who will stand with you', f'{len(came)} of {len(ALLIES)} would come now. They join when you fit the lock; you can go without them.')
        for i, (key, (name, effect)) in enumerate(ALLIES.items()):
            column, row = i % 2, i // 2
            x, y = 76 + column * 568, 128 + row * 116
            willing, need = self.ally_state(key)
            draw.rect(self.screen, CARD, (x, y, 554, 108), border_radius=10)
            draw.circle(self.screen, GREEN if willing else DIM, (x + 22, y + 24), 8, 0 if willing else 2)
            self.text(name, x + 42, y + 10, 330, WHITE if willing else DIM)
            state = 'Will come' if willing else 'Not yet'
            self.text(state, x + 540 - self.small.size(state)[0], y + 13, 160, GREEN if willing else DIM, self.small)
            self.text(effect, x + 42, y + 42, 500, CYAN if willing else DIM, self.small)
            self.text('' if willing else need, x + 42, y + 74, 500, YELLOW, self.small)
        x, y = 76 + 568, 128 + 3 * 116
        draw.rect(self.screen, CARD, (x, y, 554, 108), border_radius=10)
        pilots = [p['name'] for p in self.wingmen['pilots'] if not p['down']]
        self.text('Your wingmen', x + 42, y + 10, 330, WHITE if pilots else DIM)
        self.text('They fly beside you, as always.' if pilots else 'You have none fit to fly.', x + 42, y + 42, 500, CYAN if pilots else DIM, self.small)
        self.text(', '.join(pilots), x + 42, y + 74, 500, DIM, self.small)
        self.button((76, 604, 205, 44), 'Back [Esc]', self.back)

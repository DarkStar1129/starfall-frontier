"""Render guide screenshots and collect catalog data from the running game.

Runs the real game headlessly (SDL dummy driver) against a throwaway save
directory. Returns ({name: png_path}, data) for build_guide.py.
"""
import random

import pygame

import main
from ability_data import ABILITIES, HULL_ABILITIES
from fleet_data import HULL_ROLES
from industry import SELL_PRICES
from market import demand_label
from reputation import FACTIONS
from special_contracts import escort_ratio

SIZE = (1280, 720)


def new_game(save_dir, text_scale=1.0):
    g = main.Game(SIZE, data_dir=str(save_dir), start_menu=False, audio_enabled=False)
    g.settings['autosave'] = False
    g.settings['text_scale'] = text_scale
    g.refresh_fonts()
    g.window = pygame.display.set_mode(SIZE)
    return g


def settle(g, frames=30):
    for _ in range(frames):
        g.update(1 / 60)
    g.notifications = []


def save(g, folder, name, shots, crop=None):
    """Draw a frame and save it; crop=(x, y, w, h) keeps only that part of the 1280x720 screen."""
    g.draw()
    path = folder / f'{name}.png'
    image = g.window.subsurface(pygame.Rect(crop)).copy() if crop else g.window
    pygame.image.save(image, str(path))
    shots[name] = path


def dock(g):
    g.stop_extraction(); g.cancel_maneuver()
    g.player.pos = g.station_pos.copy(); g.player.vel = main.Vec2()
    g.docked = True; g.state = 'station'


def capture(folder, save_dir):
    random.seed(2026)
    save_dir.mkdir(parents=True, exist_ok=True)
    shots = {}

    # Flight HUD near the home station at 130% text (cover and HUD chapter).
    g = new_game(save_dir, 1.3)
    g.player.pos = g.station_pos + main.Vec2(-260, 330); g.player.angle = -60
    g.player.vel = main.Vec2(40, -70)
    settle(g, 40)
    save(g, folder, 'cover', shots)

    # The new campaign screen (Difficulty and ironman chapter).
    g.open_new_campaign(); g.new_campaign_choice.update(difficulty='hard', ironman=True)
    save(g, folder, 'new_campaign', shots, crop=(48, 28, 1184, 632))

    # Controller settings with a connected pad (Controller chapter).
    g.pad_devices[1] = 'Xbox Wireless Controller'
    g.open_menu('gamepad'); save(g, folder, 'gamepad', shots, crop=(48, 28, 1184, 632))
    g.pad_devices = {}

    # Tactical map in the red-green safe palette (Color palettes chapter).
    from palette import apply_palette
    apply_palette('red_green')
    for poi in g.pois:
        poi.discovered = True
    g.pois[0].resolved = True
    g.enemies = []
    g.spawn_enemy(next(iter(main.ENEMY_STATS)), g.player.pos + main.Vec2(320, -140), 1)
    g.open_menu('flight'); g.show_map = True; save(g, folder, 'palette_map', shots, crop=(60, 120, 1160, 520)); g.show_map = False
    apply_palette('standard'); g.enemies = []

    # Achievements tab with a campaign in progress (Statistics and achievements chapter).
    g.statistics.update(kills=48, bosses=1, missions=12, special_missions=3, jumps=17)
    for system in g.systems[:6]:
        system.discovered = True
    g.check_achievements(); g.notifications = []
    g.open_statistics('achievements'); save(g, folder, 'achievements', shots, crop=(48, 28, 1184, 632))
    from achievements import empty_statistics
    g.statistics = empty_statistics()
    example_combat_stats(g)
    g.open_statistics('combat'); save(g, folder, 'combat_stats', shots, crop=(48, 28, 1184, 550))
    g.open_statistics('fights'); save(g, folder, 'combat_fights', shots, crop=(48, 28, 1184, 510))
    # A challenge run under way (Challenge runs chapter).
    from challenges import empty_challenge, new_challenge
    g.challenge = new_challenge(['lone', 'faithful', 'clock']); g.trophies['grim_voss'] = 1; g.play_seconds = 4980.0
    g.statistics.update(kills=138, ships_lost=2)
    g.open_menu('pause'); g.open_challenge(); save(g, folder, 'challenge', shots, crop=(48, 28, 1184, 632))
    g.challenge = empty_challenge(); g.trophies['grim_voss'] = 0; g.statistics = empty_statistics()
    g.setup_combat_log(); g.wingmen['pilots'] = []; g.play_seconds = 0.0
    g.open_menu('flight')

    # The station menu with a few things to see to.
    g = new_game(save_dir)
    dock(g); g.player.hull = 60; g.pilot['xp'] = 900; g.player.inventory.update(ore=40, scrap=32)
    g.player.credits = 5200; g.missions[0].active = g.missions[0].completed = True; g.player.recalculate_stats()
    g.draw(); save(g, folder, 'station', shots, crop=(48, 28, 1184, 658))

    # Sector travel and the equipment bay.
    g = new_game(save_dir)
    dock(g); g.open_menu('sector'); save(g, folder, 'travel', shots)
    dock(g); g.open_menu('equipment'); save(g, folder, 'equipment', shots)
    kept = g.player.credits, dict(g.player.inventory)
    g.player.credits = 9400; g.player.inventory.update(weapon_parts=21, research_data=26, alien_fragments=5)
    g.player.weapon_upgrades = {'pulse_laser': {'mark': 3, 'specialty': ''}}
    g.open_weapon_upgrades(); g.upgrade_choice = 'pulse_laser'; save(g, folder, 'upgrades', shots, crop=(48, 28, 1184, 632))
    g.player.weapon_upgrades = {}; g.player.credits = kept[0]; g.player.inventory.clear(); g.player.inventory.update(kept[1])

    # An asteroid belt (Hazards chapter), at the most crowded rock.
    b = new_game(save_dir)
    b.current_system = 1; b.generate_system_contents(b.systems[1]); b.enemies = []; b.rocks()
    rock = max(b.rock_field, key=lambda r: sum(o.base.distance_to(r.base) < 420 for o in b.rock_field))
    b.player.pos = main.Vec2(rock.base) + main.Vec2(-190, 60); b.player.angle = -20
    b.spawn_enemy('raider_gunship', rock.base + main.Vec2(230, -60), 1, elite=False)
    save(b, folder, 'hazard', shots)

    # Guarding the decoy hauler (Faction stories chapter).
    b = new_game(save_dir)
    b.current_system = 4; b.generate_system_contents(b.systems[4]); b.enemies = []; b.docked = False
    b.reputation['standings']['union'] = 60; b.begin_story_step('union', 3)
    site = b.story_site('union'); site.discovered = True
    b.player.pos = site.pos + main.Vec2(120, 60); b.player.angle = -150
    b.advance_story('union')
    for i, e in enumerate(b.enemies):
        e.pos = site.pos + main.Vec2(270, 0).rotate(165 + i * 40); e.angle = 0
    b.faction_stories['stories']['union'].update(hull=560.0, hold=17.0)
    settle(b, 12)
    save(b, folder, 'story', shots)

    # An ambushed trader (Living traffic chapter).
    b = new_game(save_dir)
    b.enemies = []; b.pois = []; b.player.pos = main.Vec2(1300, 1300); b.player.angle = -20
    b.clear_traffic(); b.traffic.update(arrivals=600.0)
    for role, offset in (('trader', (190, 70)), ('patrol', (-120, -150))):
        ship = b.add_traffic_ship(role); ship.pos = b.player.pos + main.Vec2(offset); ship.route = [[5000.0, 5000.0, 0.0]]; ship.angle = 40
    b.traffic_ships[0].pos += main.Vec2(400, 0); b.start_ambush(); b.traffic_ships[0].pos -= main.Vec2(400, 0)
    for i, e in enumerate(b.enemies):
        e.pos = b.traffic_ships[0].pos + main.Vec2(270, -120 + i * 170); e.angle = 180; e.cooldown = .1
    settle(b, 24)
    save(b, folder, 'traffic', shots)

    # A patrol scanning you (Smuggling chapter).
    b = new_game(save_dir)
    b.enemies = []; b.pois = []; b.player.pos = main.Vec2(1300, 1300); b.player.angle = -20
    b.clear_traffic(); b.traffic.update(arrivals=600.0, clock=600.0); b.player.inventory['combat_stims'] = 9
    ship = b.add_traffic_ship('patrol'); ship.pos = b.player.pos + main.Vec2(300, -110); ship.angle = 160
    settle(b, 100)
    save(b, folder, 'smuggling', shots)

    # A mystery signal: a stranded crew, scanned.
    m = new_game(save_dir)
    m.enemies, m.traffic_ships = [], []
    m.mystery['seen'] = ['stranded']; m.mystery['signal'] = {'event': 'stranded', 'pos': [1600.0, 1100.0], 'honest': True, 'scanned': True}
    m.player.pos = main.Vec2(1500, 1160); m.open_signal(); m.notifications = []
    save(m, folder, 'signal', shots)

    # Passengers: two aboard, three waiting.
    t = new_game(save_dir)
    t.session_id = 'passengers'; t.player.credits = 4200
    t.player.owned_ships.add('prospector'); t.player.ship_id = 'prospector'; t.player.recalculate_stats(reset=True)
    for system in t.systems[:8]:
        system.discovered = True
    t.docked = True; t.player.pos = main.Vec2(t.station_pos); t.state = 'station'; t.open_passengers()
    for offer in t.passenger_offers()[:2]:
        t.board_passenger(offer['id'])
    t.sector_activity['jumps'] += 6; t.notifications = []
    save(t, folder, 'passengers', shots)

    # Freighters: a Union captain about to sail.
    f = new_game(save_dir)
    f.player.credits = 6400; f.player.owned_ships |= {'mule', 'prospector'}; f.reputation['standings']['union'] = 62
    for system in f.systems[:8]:
        system.discovered = True
    f.docked = True; f.player.pos = main.Vec2(f.station_pos); f.state = 'station'
    f.hire_captain('union'); f.open_freighters(); f.notifications = []
    save(f, folder, 'freighters', shots)

    # A warlord's rematch: Grim Voss about to ram.
    r = new_game(save_dir)
    r.player.owned_ships.add('bulwark'); r.player.ship_id = 'bulwark'; r.player.recalculate_stats(reset=True)
    r.trophies['grim_voss'] = 1; r.traffic_ships = []; r.enemies = []; r.settings['aim_assist'] = False
    r.player.pos = main.Vec2(2050, 1850); r.player.vel = main.Vec2(); r.player.angle = -110
    r.rematches['challenge'] = {'kind': 'grim_voss', 'system': r.systems[r.current_system].system_id, 'spot': [1960.0, 1610.0]}
    r.begin_rematch(); warlord = r.rematch_boss(); r.turn_warlord(warlord); warlord.speed = 0; warlord.cooldown = 9; r.gather = 0; r.next_move = 9
    r.target = None; r.start_move(warlord, 'charge')
    for _ in range(18):
        r.update(1 / 30)
    r.notifications = r.notifications[-1:]
    save(r, folder, 'warlord', shots)

    # Ship abilities: the Umbra's jammer.
    b = new_game(save_dir)
    b.player.owned_ships.add('umbra'); b.player.ship_id = 'umbra'; b.player.recalculate_stats(reset=True)
    b.player.pos = main.Vec2(1900, 1700); b.player.vel = main.Vec2(); b.player.angle = 0; b.traffic_ships = []; b.enemies = []
    for i, kind in enumerate(('raider_gunship', 'raider_scout', 'raider_gunship')):
        b.enemies.append(main.Enemy(kind, b.player.pos + main.Vec2(330 - 30 * i, 150 * i - 120), 3))
    b.use_ability(1)
    for _ in range(50):
        b.update(1 / 30); b.player.angle = 0
    b.notifications = []
    save(b, folder, 'abilities', shots)

    # The combat simulator.
    b = new_game(save_dir)
    b.player.pos = b.station_pos.copy(); b.docked = True; b.state = 'station'
    b.fought = ['cult_beamship', 'cutter_drone', 'grim_voss', 'mining_drone', 'missile_boat', 'raider_gunship', 'raider_scout', 'sentinel_probe']
    b.statistics['elites'] = 1
    b.open_simulator()
    b.sim_setup.update(kind='raider_gunship', count=3, threat=4, elite='swift', ship=1, weapons=['', 'kinetic_cannon', ''])
    b.notifications = []
    save(b, folder, 'simulator', shots)
    b.sim_setup.update(ship=-1, weapons=['', '', ''])
    b.arena_rng.seed(12); b.start_arena()
    b.arena.update(wave=7, points=8420, clock=48, upgrades={'damage': 2, 'hull': 1, 'nanites': 1, 'shield': 1, 'rate': 1})
    b.link_effects(); b.player.hull = b.player.stats['hull_max'] * .6; b.arena['bonus'] = 1050
    b.offer_upgrades(); b.arena['offer'] = ['damage', 'blast', 'spare']
    b.notifications = []
    save(b, folder, 'arena', shots)
    b.end_simulation()

    # The captain's log.
    b = new_game(save_dir)
    b.log = []
    for minutes, system, kind, text in (
            (0, 0, 'travel', 'Campaign started in Vesper-9, flying the Rustwing Scout.'),
            (9, 1, 'travel', 'First visit to Kharon Belt: difficulty 2, Asteroid Belt.'),
            (31, 1, 'ship', 'Bought the Viper Interceptor.'),
            (58, 4, 'battle', 'Lost the Viper Interceptor. Brought down by: Raider Gunship.'),
            (74, 0, 'story', 'New story: Operation Silent Forge.'),
            (96, 3, 'milestone', '100 hostiles destroyed.'),
            (127, 5, 'battle', 'Defeated Grim Voss, Clan Reaver. Trophy: Reaver Fire Control.')):
        b.log.append({'at': minutes * 60.0, 'system': f'sys_{system}', 'kind': kind, 'text': text})
    b.play_seconds = 7700.0; b.notifications = []; b.open_log()
    save(b, folder, 'log', shots)

    # The Paint shop.
    b = new_game(save_dir)
    b.player.owned_ships.add('viper'); b.docked = True; b.player.pos = main.Vec2(b.station_pos)
    b.set_paint('viper', hull='black', pattern='arrows', mark='orange', engine='orange', trail='sparks')
    b.notifications = []; b.open_paint('viper')
    save(b, folder, 'paint', shots)

    # An Anchor's tether beside a gravity well (The Ashfall chapter).
    b = new_game(save_dir)
    b.ashfall['stage'] = 2; b.open_ashfall_region(); b.current_system = 13; b.generate_system_contents(b.systems[13])
    b.enemies = []; b.pois = []; b.reset_hazards(); b.first_flight_active = lambda: False
    b.clear_traffic(); b.traffic.update(arrivals=600.0, clock=600.0)
    b.player.pos = main.Vec2(b.all_wells()[0]) + main.Vec2(-250, 40); b.player.angle = 15
    b.spawn_enemy('ashen_anchor', b.player.pos + main.Vec2(-30, -200), 2, elite=False)
    b.spawn_enemy('ashen_raker', b.player.pos + main.Vec2(290, 130), 2, elite=False)
    b.update_gravity(.05); b.notifications = []
    save(b, folder, 'ashfall', shots)

    # The Witness marks a line of fire at the gate (The Last Watch chapter).
    b = new_game(save_dir)
    b.trophies['warden_axiom'] = 1; b.player.owned_modules.add('axiom_lattice'); b.first_flight_active = lambda: False
    b.player.ship_id = 'bulwark'; b.player.owned_ships.add('bulwark'); b.player.recalculate_stats(reset=True)
    b.reputation['standings'].update(union=60, helix=60, belt=60)
    b.finale.update(warden=True, stage=3, wave=4); b.current_system = 4; b.generate_system_contents(b.systems[4])
    b.clear_traffic(); b.reset_hazards(); b.enemies = []; b.docked = False; gate = b.finale_site(); gate.discovered = True
    b.pois = [gate]; b.player.pos = main.Vec2(gate.pos) + main.Vec2(-60, 110); b.player.angle = -20
    b.advance_finale(); b.finale['lull'] = .01; b.update_finale(.05)
    boss = b.witness(); boss.pos = b.player.pos + main.Vec2(310, -120); boss.speed = 0; boss.cooldown = 9
    for ship, spot in zip(b.traffic_ships, ((-230, -150), (-250, 60), (120, 170), (-90, -210))):
        ship.pos = b.player.pos + main.Vec2(spot)
    for probe, spot in zip([e for e in b.enemies if e is not boss], ((420, 60), (200, -240))):
        probe.pos = b.player.pos + main.Vec2(spot)
    b.next_move = 9; b.start_move(boss, 'charge'); b.target = None; b.fx.clear(); b.notifications = []; b.loot = []
    save(b, folder, 'finale', shots)

    # Work aboard a disabled gunship (Boarding chapter).
    b = new_game(save_dir)
    b.enemies = []; b.pois = []; b.player.pos = main.Vec2(1300, 1300); b.player.angle = -20
    b.clear_traffic(); b.traffic.update(arrivals=600.0, clock=600.0)
    b.spawn_enemy('raider_gunship', b.player.pos + main.Vec2(125, -55), 1, elite=False)
    b.enemies[0].hull *= .3; b.enemies[0].shield = 0.0; b.first_flight_active = lambda: False
    b.disable_ship(b.enemies[0]); b.start_job(b.hulks[0], 'cargo'); b.notifications = []
    settle(b, 130)
    save(b, folder, 'boarding', shots)

    # An outpost under attack (Your outpost chapter).
    b = new_game(save_dir)
    b.current_system = 2; b.generate_system_contents(b.systems[2]); b.enemies = []; b.pois = []
    b.player.credits = 9000; b.player.inventory.update(ore=80, scrap=60); b.player.recalculate_stats(); b.build_outpost()
    post = main.Vec2(b.outpost['pos']); b.outpost['modules']['turrets'] = 3; b.outpost['hull'] = 610.0
    b.player.pos = post + main.Vec2(150, 90); b.player.angle = -35
    b.outpost['raid'] = {'until': 9, 'active': False}; b.raid_delay = 0; b.update_outpost(.01)
    for i, e in enumerate(b.raiders()):
        e.pos = post + main.Vec2(330, 0).rotate(-60 + i * 50); e.angle = 180
    settle(b, 12)
    b.notifications = []
    save(b, folder, 'outpost', shots)

    # A Repair Tender at work (Specialist hostiles chapter).
    b = new_game(save_dir)
    b.current_system = 3; b.generate_system_contents(b.systems[3]); b.enemies = []; b.pois = []
    b.player.pos = main.Vec2(1300, 1300)
    for kind, offset in (('drone_tender', (330, -40)), ('mining_drone', (150, -120)), ('cutter_drone', (170, 90))):
        b.spawn_enemy(kind, b.player.pos + main.Vec2(offset), 1, elite=False)
    b.enemies[1].hull *= .4; b.enemies[0].angle = b.enemies[1].angle = b.enemies[2].angle = 180
    save(b, folder, 'specialists', shots)

    # Unrest on the sector map: one system left alone until Contested, another Overrun.
    u = new_game(save_dir)
    u.player.credits = 100000
    for system in u.systems:
        system.discovered = True
    for index in (2, 4, 1, 3, 1, 3, 1, 3, 1, 3, 1, 4, 1, 3, 1, 0):
        u.docked = False; u.jump_to_system(index)
    dock(u); u.open_menu('sector'); u.sector_selection = 2
    save(u, folder, 'unrest', shots, crop=(70, 128, 1140, 436))

    # Contract board and cargo exchange at the home station.
    g.player.inventory.update(ore=46, scrap=30, weapon_parts=6, engine_parts=4)
    g.player.recalculate_stats()
    dock(g); g.open_menu('cargo'); g.select_cargo_tab('buy'); save(g, folder, 'cargo', shots, crop=(60, 120, 1160, 430))
    g.select_cargo_tab('ship')

    # Scan intel on a distress signal.
    g = new_game(save_dir)
    g.enemies = []
    g.player.pos = main.Vec2(1400, 1400); g.player.angle = 0
    site = main.POI('Distress Signal', g.player.pos + main.Vec2(270, -60), 3, 'Raiders', name='Ashen Signal K-7')
    site.discovered = True; g.pois.append(site)
    settle(g, 5)
    g.player.scan_cooldown = 0; g.scan()
    g.select_contact(next(c for c in g.contacts() if c.obj is site))
    for _ in range(4):
        g.update(1 / 60)
    g.notifications = [n for n in g.notifications if n.text.startswith('Intel')]
    save(g, folder, 'intel', shots, crop=(266, 150, 1014, 330))
    intel_example = g.encounter_status(site)
    g.show_map = True; save(g, folder, 'intel_map', shots); g.show_map = False

    # An escort under way with the first ambush.
    g = new_game(save_dir)
    g.enemies = []
    dock(g); g.open_menu('missions')
    board, station = g.contract_board, g.systems[0]
    entry = board['stations'][station.system_id]
    for old in entry['offers'][3:]:
        g.retire_offer(next(m for m in g.missions if m.mission_id == old))
    mid = f'offer_{board["serial"]}'; board['serial'] += 1
    escort = g.make_escort_offer(random.Random(3), station, mid)
    g.missions.append(escort); entry['offers'] = entry['offers'][:3] + [mid]
    save(g, folder, 'contracts', shots)
    g.accept_or_claim_mission(g.board_missions().index(escort)); g.tracked_mission = mid
    terms = board['terms'][mid]
    g.docked = False; g.state = 'flight'
    g.player.pos = main.Vec2(terms['pos']) + main.Vec2(100, 0)
    g.update_special_contracts(0.1)
    while escort_ratio(terms) < 0.31:
        g.player.pos = main.Vec2(terms['pos']) + main.Vec2(-160, 140)
        g.update_special_contracts(0.1)
    for _ in range(80):
        g.player.pos = main.Vec2(terms['pos']) + main.Vec2(-160, 140)
        g.update(1 / 60)
    g.notifications = []
    save(g, folder, 'escort', shots)

    # A recoverable wreck after ship loss.
    g = new_game(save_dir)
    g.enemies = []
    g.player.inventory.update(ore=60, scrap=24, weapon_parts=6)
    g.player.recalculate_stats()
    g.player.pos = g.station_pos + main.Vec2(900, -500)
    g.player.hull = 0
    g.update(0.1); g.update(main.DESTRUCTION_SECONDS + 0.1)
    wreck = next(p for p in g.pois if ':lost:' in p.resource_id and p.resource_kind == 'salvage')
    g.player.pos = wreck.pos + main.Vec2(-150, 230); g.player.vel = main.Vec2(); g.player.angle = -25
    g.select_contact(next(c for c in g.contacts() if c.obj is wreck))
    settle(g, 20)
    save(g, folder, 'wreck', shots)

    # Combat effects for the graphics chapter.
    g = new_game(save_dir)
    g.player.pos = g.station_pos + main.Vec2(700, 300); g.player.angle = -20
    g.enemies = []
    for kind, offset in (('raider_scout', (260, -120)), ('raider_gunship', (-240, -200)), ('missile_boat', (140, 230))):
        g.spawn_enemy(kind, g.player.pos + main.Vec2(*offset), 2)
    target = g.enemies[0]
    for i in range(70):
        g.player.angle = (target.pos - g.player.pos).as_polar()[1]
        if i % 5 == 0:
            shot = g.player.fire()
            if shot:
                g.projectiles.append(shot); g.fx.muzzle(shot.pos, g.player.angle, shot.color)
        if i == 58:
            g.enemies[1].take_damage(10 ** 6)
        g.update(1 / 60)
    g.notifications = []
    save(g, folder, 'combat', shots)
    return shots, collect_data(g, intel_example)


def example_combat_stats(g):
    """A campaign's worth of figures for the Combat log chapter."""
    from wingmen import new_pilot
    g.wingmen['pilots'] = [new_pilot('Mara Okoye', 'gunner', 1), new_pilot('Teo Sato', 'support', 0)]
    g.play_seconds = 14400.0
    weapon = lambda *v: dict(zip(('shots', 'hits', 'damage', 'kills'), v))
    hull = lambda *v: dict(zip(('seconds', 'damage', 'taken', 'kills', 'lost'), v))
    pilot = lambda *v: dict(zip(('damage', 'taken', 'kills', 'downs'), v))
    fight = lambda at, sec, dealt, wing, taken, system, outcome, worst, **kills: dict(
        at=14400.0 - at, seconds=sec, dealt=dealt, wing=wing, taken=taken, system=g.systems[system].system_id,
        outcome=outcome, worst=worst, kills=kills)
    g.combat_stats = {
        'weapons': {'pulse_laser': weapon(2140, 1476, 15890., 71), 'kinetic_cannon': weapon(822, 501, 11240., 48),
                    'missile_rack': weapon(96, 71, 4310., 19)},
        'hulls': {'rustwing': hull(5400., 9120., 3180., 44, 3), 'viper': hull(9000., 22320., 5460., 94, 2)},
        'sources': {'raider_gunship': {'damage': 2870., 'losses': 2}, 'missile_boat': {'damage': 2115., 'losses': 2},
                    'raider_scout': {'damage': 1640., 'losses': 0}, 'mines': {'damage': 940., 'losses': 1},
                    'radiation': {'damage': 220., 'losses': 0}},
        'wingmen': {'Mara Okoye': pilot(4980., 1105., 23, 1), 'Teo Sato': pilot(2210., 640., 9, 0)},
        'turrets': {'damage': 860., 'kills': 4},
        'fights': [fight(5200, 21., 196., 0., 34., 0, 'won', 'raider_scout', raider_scout=3),
                   fight(3900, 48., 210., 0., 190., 3, 'lost', 'missile_boat', raider_scout=1),
                   fight(2700, 37., 402., 120., 61., 3, 'won', 'missile_boat', missile_boat=2, raider_gunship=1),
                   fight(1500, 29., 88., 45., 97., 5, 'left', 'sentinel_probe'),
                   fight(640, 44., 385., 210., 52., 1, 'won', 'raider_gunship', raider_gunship=2, raider_scout=2)]}


def collect_data(g, intel_example):
    cat = g.catalog
    hulls = {}
    for key, ship in cat['ships'].items():
        fit = main.HULL_FITTING[key]
        hulls[key] = dict(abilities=[ABILITIES[a] for a in HULL_ABILITIES[key]], name=ship['name'], price=ship['price'], hull=ship['hull'], shield=ship['shield'],
                          energy=ship['energy'], speed=ship['speed'], cargo=ship['cargo'], sprite=ship['sprite'],
                          role=HULL_ROLES[key]['role'], role_text=HULL_ROLES[key]['text'],
                          power=fit['power'], cpu=fit['cpu'], utilities=fit['utilities'], rigs=fit['rigs'])
    material = lambda key: key.replace('_', ' ')
    research = [dict(name=r['name'], cost=', '.join(f'{n} {material(k)}' for k, n in r['cost'].items()), desc=r['desc'])
                for r in cat['research'].values()]
    stations = []
    for system in g.systems:
        if not system.has_station:
            continue
        faction = g.station_faction(system.system_id)
        prices = {k: g.station_sell_price(k, system.system_id) for k in SELL_PRICES}
        buy = {k: g.station_buy_price(k, system.system_id) for k in SELL_PRICES}
        stations.append(dict(name=system.name, faction=FACTIONS[faction]['name'],
                             difficulty=system.difficulty, prices=prices, buy=buy,
                             labels={k: demand_label(p, SELL_PRICES[k]) for k, p in prices.items()}))
    return dict(hulls=hulls, weapons=list(cat['weapons'].values()), research=research, modules=cat['modules'],
                stations=stations, sell_prices=dict(SELL_PRICES), intel_example=intel_example,
                enemy_names={k: v['name'] for k, v in main.ENEMY_STATS.items()})

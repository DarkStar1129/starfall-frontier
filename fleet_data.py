"""Authored hull roles and station build recipes; no campaign state lives here."""

NEW_HULLS = {
    'kestrel': dict(name='Kestrel Pathfinder', price=1350, hull=90, shield=90, energy=150,
                    speed=305, cargo=160, weapon_slots=3, sprite='kestrel.png',
                    description='Fast survey frigate; fragile hull and a small hold.'),
    'prospector': dict(name='Prospector Mining Barge', price=1450, hull=185, shield=65, energy=150,
                      speed=165, cargo=540, weapon_slots=3, sprite='prospector.png',
                      description='High mining throughput and cargo; slow and lightly shielded.'),
    'magpie': dict(name='Magpie Recovery Tug', price=1800, hull=200, shield=85, energy=140,
                  speed=195, cargo=460, weapon_slots=3, sprite='magpie.png',
                  description='Dedicated wreck recovery platform; trades firepower for salvage.'),
    'bastion': dict(name='Bastion Siege Cruiser', price=2800, hull=320, shield=140, energy=175,
                   speed=145, cargo=220, weapon_slots=3, sprite='bastion.png',
                   description='Durable kinetic weapon platform with poor pursuit speed.'),
    'shrike': dict(name='Shrike Missile Corvette', price=2350, hull=120, shield=105, energy=155,
                  speed=285, cargo=160, weapon_slots=3, sprite='shrike.png',
                  description='Fast missile platform; limited armor and cargo space.'),
    'umbra': dict(name='Umbra Stealth Cutter', price=2900, hull=105, shield=95, energy=170,
                  speed=295, cargo=130, weapon_slots=3, sprite='umbra.png',
                  description='Hard to notice, can cloak and can jam hostile guns. Light armor and a small hold.'),
    'hive': dict(name='Hive Drone Carrier', price=3300, hull=240, shield=150, energy=180,
                 speed=175, cargo=260, weapon_slots=3, sprite='hive.png',
                 description='Launches fighter drones. Tough and slow; its own guns hit less hard.'),
    'paragon': dict(name='Paragon Command Ship', price=3100, hull=190, shield=165, energy=170,
                    speed=225, cargo=240, weapon_slots=3, sprite='paragon.png',
                    description='Leads a wing: its wingmen hit harder, and Rally restores everyone\'s shields.'),
}
NEW_HULL_FITTING = {
    'kestrel': dict(power=110, cpu=145, utilities=3, rigs=1),
    'prospector': dict(power=130, cpu=125, utilities=3, rigs=2),
    'magpie': dict(power=120, cpu=155, utilities=3, rigs=2),
    'bastion': dict(power=180, cpu=130, utilities=2, rigs=2),
    'shrike': dict(power=135, cpu=135, utilities=2, rigs=2),
    'umbra': dict(power=130, cpu=145, utilities=2, rigs=1),
    'hive': dict(power=155, cpu=150, utilities=3, rigs=2),
    'paragon': dict(power=145, cpu=155, utilities=3, rigs=2),
}
HULL_ROLES = {
    'rustwing': dict(role='Generalist', text='Flexible starter. No role modifier.'),
    'viper': dict(role='Skirmisher', text='+10% energy-weapon damage. Small hold, light armor.', energy_damage_mult=1.10),
    'mule': dict(role='Salvager', text='+20% salvage rate. Large hold, low speed.', salvage_rate_mult=1.20),
    'bulwark': dict(role='Brawler', text='+10% kinetic damage. Strong armor, low speed.', kinetic_damage_mult=1.10),
    'horizon': dict(role='Explorer', text='+20% scan range; -15% scan cooldown.', scan_mult=1.20, scan_cooldown_mult=.85),
    'kestrel': dict(role='Pathfinder', text='+40% scan range; -25% scan cooldown; -15% weapon damage.',
                    scan_mult=1.40, scan_cooldown_mult=.75, damage_mult=.85),
    'prospector': dict(role='Miner', text='+50% mining rate; -20% weapon damage.', mining_rate_mult=1.50, damage_mult=.80),
    'magpie': dict(role='Recovery', text='+50% salvage rate; -15% weapon damage.', salvage_rate_mult=1.50, damage_mult=.85),
    'bastion': dict(role='Siege', text='+25% kinetic damage. Heavy defenses; very slow.', kinetic_damage_mult=1.25),
    'shrike': dict(role='Missile attack', text='+25% missile damage; +20% missile speed.', missile_damage_mult=1.25, missile_speed_mult=1.20),
    'umbra': dict(role='Stealth', text='Hostiles notice it at 60% of the usual range. Light armor, small hold.'),
    'hive': dict(role='Carrier', text='Carries three fighter drones. -15% weapon damage; slow.', damage_mult=.85),
    'paragon': dict(role='Command', text='+15% wingman damage. -10% weapon damage.', damage_mult=.90),
}
SPECIALIST_RIGS = {
    'mining_focus': dict(name='Mining Focus Rig', price=460, power=22, cpu=22,
                         mining_rate_mult=1.25, mining_energy_mult=1.25,
                         desc='+25% mining rate; +25% mining energy per cycle. Only affects fitted mining tools.'),
    'salvage_processor': dict(name='Salvage Processor Rig', price=490, power=18, cpu=26,
                              salvage_rate_mult=1.25, salvage_energy_mult=1.20,
                              desc='+25% salvage rate; +20% salvage energy per cycle. Only affects fitted salvage tools.'),
    'survey_telemetry': dict(name='Survey Telemetry Rig', price=420, power=8, cpu=24,
                            scan_mult=1.15, scan_cooldown_mult=.75, energy_cost_bonus=.10,
                            desc='Scan range x1.15 (strongest array wins); -25% scan cooldown; +10% weapon energy cost.'),
    'ballistic_rig': dict(name='Missile Fire-Control Rig', price=540, power=30, cpu=22,
                          missile_damage_mult=1.15, energy_cost_bonus=.25,
                          desc='+15% missile damage; +25% energy cost for all weapons.'),
    'kinetic_stabilizer': dict(name='Kinetic Stabilizer Rig', price=540, power=32, cpu=18,
                              kinetic_damage_mult=1.15, speed_penalty=.06,
                              desc='+15% kinetic weapon damage; -6% base speed.'),
}


def recipe(name, hull, purpose, engine='ion_thruster', shield='civilian_shield',
           utilities=('basic_scanner',), rigs=(), weapons=('pulse_laser', 'kinetic_cannon', 'missile_rack')):
    utilities = list(utilities) + [''] * (3-len(utilities))
    return dict(name=name, hull=hull, purpose=purpose, fit=dict(
        modules=dict(engine=engine, shield=shield, utility=utilities[0]),
        extra_utilities=utilities[1:], rigs=list(rigs)+['']*(2-len(rigs)), weapons=list(weapons)))


BUILDS = [
    recipe('Frontier Starter', 'rustwing', 'Affordable first mining fit. Keep the scanner and all three starter weapons.',
           utilities=('basic_scanner', 'mining_laser')),
    recipe('Laser Skirmisher', 'viper', 'Mobile energy-weapon fighter with a larger capacitor. Use orbit and manual thrust.',
           engine='efficient_thruster', shield='capacitor_shield', utilities=('targeting_computer', 'capacitor_support'), rigs=('capacitor_rig',)),
    recipe('Wreck Runner', 'mule', 'Accessible salvage fit with extra cargo. Slow down and start extraction near a wreck.',
           utilities=('basic_scanner', 'salvage_cutter'), rigs=('cargo_rig', 'salvage_processor')),
    recipe('Armor Brawler', 'bulwark', 'Close combat with reinforced armor and kinetic damage. Heavy fitting reduces speed.',
           shield='capacitor_shield', utilities=('targeting_computer', 'shield_support'),
           rigs=('armor_rig', 'kinetic_stabilizer'), weapons=('kinetic_cannon', 'pulse_laser', 'missile_rack')),
    recipe('Deep Survey', 'horizon', 'Long expeditions using earned discovery equipment, a salvage tool, and extra cargo.',
           engine='echo_drive', shield='lattice_shield', utilities=('survey_array', 'salvage_cutter'), rigs=('survey_telemetry', 'cargo_rig')),
    recipe('Signal Runner', 'kestrel', 'Fast scanning and light salvage. Fragile armor makes range control important.',
           engine='efficient_thruster', utilities=('long_range_scanner', 'capacitor_support', 'salvage_cutter'), rigs=('survey_telemetry',)),
    recipe('Belt Harvester', 'prospector', 'Strip mining with a large hold and rapid cycles. Higher throughput consumes more energy.',
           shield='capacitor_shield', utilities=('strip_miner', 'capacitor_support', 'basic_scanner'), rigs=('mining_focus', 'cargo_rig')),
    recipe('Wreck Reclaimer', 'magpie', 'Fast salvage cycles, loot attraction, and a large hold. Tools still need manual activation.',
           engine='efficient_thruster', shield='capacitor_shield', utilities=('salvage_drone', 'capacitor_support', 'long_range_scanner'), rigs=('salvage_processor', 'cargo_rig')),
    recipe('Rail Siege', 'bastion', 'Heavy railgun platform with capacitor support. Slow pursuit; use keep-at-range.',
           shield='capacitor_shield', utilities=('targeting_computer', 'capacitor_support'), rigs=('kinetic_stabilizer', 'capacitor_rig'),
           weapons=('railgun', 'kinetic_cannon', 'missile_rack')),
    recipe('Missile Kiter', 'shrike', 'Missile damage and speed bonuses with capacitor support. Hold distance from heavy guns.',
           engine='efficient_thruster', shield='capacitor_shield', utilities=('targeting_computer', 'capacitor_support'), rigs=('ballistic_rig', 'capacitor_rig'),
           weapons=('missile_rack', 'pulse_laser', 'kinetic_cannon')),
    recipe('Silent Hunter', 'umbra', 'Opens with a railgun shot from the cloak, then jams what is left. Do not trade shots.',
           engine='efficient_thruster', shield='capacitor_shield', utilities=('targeting_computer', 'capacitor_support'), rigs=('capacitor_rig',),
           weapons=('railgun', 'pulse_laser', 'missile_rack')),
    recipe('Drone Mother', 'hive', 'Lets the drones fight while strong shields hold. Stay close: drones only attack near you.',
           shield='capacitor_shield', utilities=('capacitor_support', 'shield_support', 'targeting_computer'), rigs=('armor_rig', 'capacitor_rig')),
    recipe('Wing Leader', 'paragon', 'Best with two wingmen. Rally when shields run low; the wing hits hardest while it lasts.',
           engine='efficient_thruster', shield='capacitor_shield', utilities=('targeting_computer', 'shield_support', 'capacitor_support'), rigs=('capacitor_rig',)),
]


def install_fleet_data(ships, modules):
    ships.update(NEW_HULLS)
    modules['rig'].update(SPECIALIST_RIGS)

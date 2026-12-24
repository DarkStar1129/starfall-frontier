"""What each warlord brings to a rematch: its moves, escort, words and the Mk III trophy (warlords.py runs the fight)."""

RANKS = 5
REST = 4                    # Jumps before a beaten warlord calls you out again.
FIRST_REST = 2              # The same after the ordinary fight that began it.
MK3_WINS = 3
PAY = (1500, 2200, 3000, 4000, 5500)     # Credits for each rank; beating the last one again pays REPEAT_PAY.
REPEAT_PAY = 2500
XP = 60                     # Times the rank, on top of the experience for any boss.
AIM_STEP = .05              # How much further ahead of a moving ship a warlord aims with each rank (1 is a perfect lead).
SHORTER_WAIT = .9           # What a Mk III trophy does to the waiting time of ship abilities.

# name: (what the screen calls it, what it does)
MOVES = {
    'broadside': ('Broadside', 'A fan of seven shells along the marked cone. Leave the cone or slip between them.'),
    'charge': ('Ramming charge', 'Rams along the marked line. Step aside.'),
    'mines': ('Mine ring', 'Five mines close around you. Fly out between two of them.'),
    'ring': ('Shrapnel ring', 'Shots in every direction but one. The gap in the warning ring is the safe side.'),
    'rain': ('Void rain', 'Bursts fall where you are heading. Keep turning.'),
    'lance': ('Sweeping lance', 'A long beam swings across you. Fly the way it turns, or get out of its reach.'),
    'cross': ('Turning cross', 'Four beams turn around it. Fly with them, or get out of reach.'),
    'firestorm': ('Firestorm', 'Fire runs out towards you in a widening wedge. Leave it sideways.'),
}

# first: moves from the start. second: moves once it is badly damaged. escort: who comes then. Against the ordinary
# warlord, guns multiplies the damage of its plain shots, bulk its hull and shield, and haste the time between moves.
WARLORDS = {
    'grim_voss': dict(short='Grim Voss', first=('broadside',), second=('charge', 'broadside'), escort=('raider_gunship', 'raider_scout'),
                      call='You broke my ship. I have built a better one. Come and look at it.',
                      turn='Enough. All hands, brace to ram!',
                      end='Voss is adrift again, and already swearing at his engineers.'),
    'excavator_prime': dict(short='Excavator Prime', first=('mines',), second=('ring', 'mines'), escort=('cutter_drone', 'cutter_drone'),
                            call='UNIT RESTORED. OBSTRUCTION ON RECORD: YOU. SCHEDULING REMOVAL.',
                            turn='HULL INTEGRITY LOW. VENTING STOCK.',
                            end='Excavator Prime shuts down. Somewhere a printer starts on the next one.'),
    'hollow_prophet': dict(short='The Hollow Prophet', guns=.7, haste=.8, first=('rain',), second=('rain', 'ring'), escort=('cult_beamship', 'cult_beamship'),
                           guarded=True,
                           call='The silence gave me back. It asked after you.',
                           turn='Sing, my choir. Hold me up.',
                           end='The Prophet falls quiet. The choir takes longer.'),
    'warden_axiom': dict(short='The Warden', guns=.9, bulk=.85, first=('lance',), second=('cross', 'lance'), escort=('sentinel_probe', 'sentinel_probe'),
                         call='PRIOR RESULT: ERROR. REPEATING THE TRIAL.',
                         turn='RESERVES RELEASED.',
                         end='The Warden folds itself away, one plate at a time.'),
    'stoker': dict(short='The Stoker', first=('ring',), second=('firestorm', 'ring'), escort=('ashen_raker', 'ashen_raker'),
                   call='You let my fire out. I have lit another.',
                   turn='More fuel!',
                   end='The Stoker goes dark. For now.'),
}
ESCORT_NOTE = 'Its choir shields it: destroy both beamships first.'

# kind: (key, module). The slots are those of the first two trophies.
MK3 = {
    'grim_voss': ('reaver_fire_control_mk3', dict(name='Reaver Fire Control Mk III', power=15, cpu=25, kinetic_damage_mult=1.36, missile_damage_mult=1.32,
                  desc='Grim Voss rematch trophy. +36% kinetic and +32% missile damage; ship abilities ready 10% sooner.')),
    'excavator_prime': ('excavator_core_mk3', dict(name='Excavator Drive Core Mk III', power=21, cpu=13, speed_mult=1.26, energy_regen=11,
                        mining_rate_mult=1.38, salvage_rate_mult=1.38,
                        desc='Excavator Prime rematch trophy. +26% speed, +11 energy/s, +38% mining and salvage; ship abilities ready 10% sooner.')),
    'hollow_prophet': ('hollow_veil_mk3', dict(name='Hollow Veil Mk III', power=23, cpu=17, shield_bonus=175, shield_regen=17, energy_damage_mult=1.19,
                       desc='Hollow Prophet rematch trophy. +175 shield, +17 shield/s, +19% energy damage; ship abilities ready 10% sooner.')),
    'warden_axiom': ('axiom_lattice_mk3', dict(name='Axiom Lattice Mk III', power=33, cpu=23, hull_bonus=190, damage_mult=1.20, speed_penalty=.04,
                     desc='Warden rematch trophy. +190 hull, +20% weapon damage, -4% base speed; ship abilities ready 10% sooner.')),
    'stoker': ('gravity_anchor_mk3', dict(name='Stoker\'s Ballast Mk III', power=17, cpu=19, well_proof=True, energy_cost_bonus=-.22, energy_regen=8,
               desc='Stoker rematch trophy. As Mk II, with -22% shot energy and +8 energy/s; ship abilities ready 10% sooner.')),
}
CATEGORY = {'grim_voss': 'utility', 'excavator_prime': 'engine', 'hollow_prophet': 'shield', 'warden_axiom': 'rig', 'stoker': 'utility'}


def rematch_lead(rank):
    """How much better a warlord aims ahead of a moving ship at this rank."""
    return AIM_STEP * rank


def install_rematch_gear(modules):
    for kind, (key, data) in MK3.items():
        modules[CATEGORY[kind]][key] = dict(data, price=0, requires_trophy=kind, ability_wait_mult=SHORTER_WAIT)


def rematch_modules(wins):
    """The Mk III trophies these wins have earned."""
    return {MK3[kind][0] for kind, count in wins.items() if count >= MK3_WINS}

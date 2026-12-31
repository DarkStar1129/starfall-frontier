"""The Last Watch, the campaign's ending: its words, its hostile and its equipment. finale.py runs it."""

GATE_SYSTEM = 'sys_4'                      # Axiom Gate.
WITNESS = 'witness'
GATE_TAG = 'Gate: '                        # In the names of the battle's hostiles.
HOSTILES = {
    WITNESS: dict(name='The Witness', hull=1900, shield=1100, speed=70, weapon='void_lance', range=880, cooldown_mult=.85,
                  damage_mult=.6, sprite='witness.png', loot='boss_sentinel', behavior='boss_sentinel', score=2500, boss=True),
}
EYE_MODULE = 'witness_eye'
MODULES = {
    EYE_MODULE: ('utility', dict(name="Witness's Eye", power=16, cpu=22, scan_mult=1.4, damage_mult=1.1, energy_regen=6,
                                 desc='+40% scan range, +10% weapon damage, +6 energy/s. Earned in The Last Watch.')),
}

ACCEPTED, SEAT, LOCK, BATTLE, DECISION, FINISHED = 0, 1, 2, 3, 4, 5
COST = {'shield_parts': 12, 'engine_parts': 10, 'alien_fragments': 4}
CREDITS = {0: 500, 1: 600, 2: 900, 3: 2500}      # Paid on finishing each stage.

TITLES = ('Where the Sentinels look', "Find the Warden's seat", 'Build the lock', 'Hold the gate', 'Who keeps the watch', 'The last watch')
TEXTS = (
    'Since the Warden of Axiom fell, every Sentinel in the sector has turned to face the same way: towards Axiom Gate. They do not '
    'answer, and they do not move. Nobody knows what it means. You are the one who beat the Warden, so the stations are asking you.',
    'The Warden had a post before it came for us. The oldest charts put it in Axiom Gate, and that is how both got their name. Go '
    'there, scan for the place and read what is left in it.',
    'The Warden was never keeping us out. It held a gate shut from this side, alone, for longer than there have been stations, and '
    'we took it for an enemy. Without it the gate is opening. The engineers have a drawing of a lock, and a list. Any station will do.',
    'Take the lock to the gate and fit it. The Sentinels will come for whoever stands there: three waves, and then the one they obey. '
    'The crews call it the Witness, because it has watched every fight you ever had. See who will stand with you before you go.',
    'The gate is yours, and so is the question that the Warden could never ask anybody. Lock it for good, open it and meet whoever '
    'built it, or take the empty seat and keep the watch yourself. Dock at any station and say it aloud.',
)
DONE = {
    0: 'The whole station comes to the windows to see you off.',
    1: 'Scratched into the seat, ten thousand times over: "STILL CLOSED."',
    2: 'The lock is aboard. It is the ugliest thing that anyone here has ever been proud of.',
    3: 'The Witness looks at you, then at the gate, and stops. Behind it the Sentinels put out their lights.',
}
ACTIONS = ('Accept', 'Scan to continue', 'Deliver', 'Fit the lock and hold the gate', 'Choose above', 'Read the epilogue')

# choice: (button, what happens, credits, standing with every faction, module, the site's name from then on)
CHOICES = {
    'seal': ('Lock it for good', 'The lock turns once, and it will never turn back.', 4000, 20, None, 'The locked gate'),
    'open': ('Open the gate', 'The gate stands open. After three days a light comes through, blinks twice and waits.', 10000, 0, None, 'The open gate'),
    'watch': ('Keep the watch', 'You take the empty seat. The gate knows you now.', 2000, 10, EYE_MODULE, 'Your seat at the gate'),
}

# Who can stand with you: (name, what they do in the battle).
ALLIES = {
    'union': ('The Union', 'Two patrol ships at your side.'),
    'helix': ('Helix', 'A patrol ship, and full shields after every wave.'),
    'belt': ('The Belt', 'A patrol ship, and hull repairs after every wave.'),
    'tern': ('The crew of the Tern', 'The Witness attacks less often.'),
    'lantern': ('Lantern Rest', 'The Witness has half its shield.'),
    'outpost': ('Your outpost', 'Repair drones: your hull slowly mends.'),
    'rival': ('An old enemy', 'A warlord keeps half of the second wave busy.'),
}
PATROLS = {'union': 2, 'helix': 1, 'belt': 1}      # One more from a faction whose story you finished on its side.

# The Sentinels of each wave. The Witness comes after the last one.
WAVES = (
    ('sentinel_guardian', 'sentinel_probe', 'sentinel_probe', 'sentinel_probe'),
    ('sentinel_guardian', 'sentinel_aegis', 'sentinel_probe', 'sentinel_guardian', 'sentinel_probe', 'sentinel_probe'),
    ('sentinel_guardian', 'sentinel_aegis', 'sentinel_guardian', 'sentinel_aegis', 'sentinel_guardian'),
)
ESCORT = ('sentinel_probe', 'sentinel_probe')
WAVE_LINES = (
    'The lock bites. Every Sentinel in the system wakes at once.',
    'The gate groans behind you. More of them, and better ones.',
    'The last of the line. Something large is moving behind them.',
    'The Witness: "YOU WERE OBSERVED. YOU WERE LEARNED."',
)
TURN_ALONE = 'The Witness: "YOU CAME ALONE. SO DID THE WARDEN."'
TURN_TOGETHER = 'The Witness: "THEY CAME WITH YOU. THIS WAS NOT PREDICTED."'
RIVALS = {
    'grim_voss': 'Grim Voss: "Nobody finishes you but me. I will take the left side."',
    'excavator_prime': 'Excavator Prime: "NEW OBSTRUCTIONS ON RECORD: SENTINELS. SCHEDULING REMOVAL."',
    'hollow_prophet': 'The Hollow Prophet: "The silence has asked me for a favor. It has never asked before."',
    'stoker': 'The Stoker: "You owe me a fire. I will start with these."',
}
# The attacks it has learned from each warlord you have beaten: from the start, and once it is badly damaged.
LEARNED = {
    'grim_voss': ('broadside', 'charge'), 'excavator_prime': ('mines', 'ring'), 'hollow_prophet': ('rain', 'rain'),
    'warden_axiom': ('lance', 'cross'), 'stoker': ('ring', 'firestorm'),
}


def install_finale_data(modules, enemies):
    enemies.update(HOSTILES)
    for key, (category, data) in MODULES.items():
        modules[category][key] = dict(data, price=0, requires_story=True)

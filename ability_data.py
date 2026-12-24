"""What every hull's special move is and does. Kept free of game imports; abilities.py makes them work.

``short`` is the name on the flight display, ``time`` how long an ability lasts, ``wait`` the seconds from using it until it is ready again. ``effects`` are
multipliers on the ship while it lasts: speed, damage, range, reload (seconds between shots), cost (weapon energy) and
taken (damage that gets through). ``stops`` marks the ones that the same key ends early.
"""

ABILITIES = {
    'patch': dict(name='Patch up', short='Patch', energy=15, time=4.0, wait=36, effects={},
                  text='Mends 40% of the full hull in 4 seconds, up to 70%.'),
    'overdrive': dict(name='Overdrive', short='Overdrive', energy=15, time=6.0, wait=32, effects=dict(speed=1.35, reload=.6, cost=.5),
                      text='6 seconds: 35% faster, fires much faster, shots cost half the energy.'),
    'decoy': dict(name='Decoy', short='Decoy', energy=20, time=9.0, wait=30, effects={},
                  text='Drops a decoy that hostiles attack instead of you, for 9 seconds or until it breaks. Bosses ignore it.'),
    'brace': dict(name='Brace', short='Brace', energy=15, time=5.0, wait=30, effects=dict(speed=.55, taken=.35), stops=True,
                  text='5 seconds: only a third of all damage gets through, at half speed.'),
    'flash': dict(name='Flash pulse', short='Flash', energy=30, time=0.0, wait=34, effects={},
                  text='Silences hostile guns within 800 m for 5 seconds (bosses half as long) and breaks cloaks.'),
    'blink': dict(name='Blink', short='Blink', energy=25, time=0.0, wait=13, effects={},
                  text='Jumps 420 m the way you fly, or aim when you are still, and restores 15% of your shield.'),
    'charge': dict(name='Blast charge', short='Charge', energy=20, time=0.0, wait=18, effects={},
                   text='Throws a mining charge the way you aim. Near a hostile, or after 1.5 seconds, it blasts all within 210 m.'),
    'tractor': dict(name='Tractor beam', short='Tractor', energy=20, time=5.0, wait=26, effects={},
                    text='5 seconds: pulls in loot within 1200 m. The nearest hostile within 650 m can neither move nor fire, unless a boss.'),
    'siege': dict(name='Siege mode', short='Siege', energy=20, time=8.0, wait=30, effects=dict(speed=.06, damage=1.5, range=1.35, taken=.7), stops=True,
                  text='8 seconds: +50% damage, +35% range and 30% less damage taken, but you cannot move.'),
    'salvo': dict(name='Missile salvo', short='Salvo', energy=20, time=0.0, wait=24, effects={},
                  text='Fires six missiles at once, spread over the hostiles in front of you within 900 m.'),
    'cloak': dict(name='Cloak', short='Cloak', energy=30, time=9.0, wait=26, effects=dict(speed=1.1), stops=True,
                  text='9 seconds unseen: hostiles lose you, bosses too. Firing ends it, and that first shot does double damage.'),
    'jammer': dict(name='Jammer', short='Jammer', energy=25, time=9.0, wait=30, effects={},
                   text='9 seconds: hostiles within 900 m aim wide, so most of their shots miss.'),
    'drones': dict(name='Launch drones', short='Drones', energy=30, time=20.0, wait=38, effects={},
                   text='Three fighter drones attack hostiles near you for 20 seconds, or until they are shot down.'),
    'rally': dict(name='Rally', short='Rally', energy=30, time=8.0, wait=42, effects=dict(damage=1.2),
                  text='Restores 35% of all shields, yours and your wing\'s. 8 seconds: +20% damage for you, +60% for wingmen.'),
}
HULL_ABILITIES = {
    'rustwing': ('patch',), 'viper': ('overdrive',), 'mule': ('decoy',), 'bulwark': ('brace',), 'horizon': ('flash',),
    'kestrel': ('blink',), 'prospector': ('charge',), 'magpie': ('tractor',), 'bastion': ('siege',), 'shrike': ('salvo',),
    'umbra': ('cloak', 'jammer'), 'hive': ('drones',), 'paragon': ('rally',),
}
SLOTS = 2                        # Ability keys. Only the Umbra uses the second.
SIGNATURE = {'umbra': .6}        # Share of the usual range at which hostiles notice this hull.
WING_DAMAGE = {'paragon': 1.15}  # What a hull adds to its wingmen's damage.


def ability_lines(hull):
    """One line for each of a hull's abilities, for shops and the guide."""
    return [f"{ABILITIES[key]['name']}: {ABILITIES[key]['text']}" for key in HULL_ABILITIES[hull]]

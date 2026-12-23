"""The Ashfall's systems, hostiles and equipment: hazards.py and game_data.py need them before the rest can load."""

# (id, name, difficulty, faction, hazard, station, chart x, chart y, seed). The first system is out of jump range of the old
# chart, so the region can only be entered once its story opens the way.
SYSTEMS = (
    ('sys_12', 'Lantern Rest', 3, 'Ashen', 'Clear', True, 1240, 300, 61207),
    ('sys_13', 'Cinder Drift', 4, 'Ashen', 'Gravity Wells', False, 1460, 130, 27419),
    ('sys_14', 'Kilnmouth', 4, 'Ashen', 'Radiation', True, 1500, 380, 83360),
    ('sys_15', 'Pale Anchor', 5, 'Sentinels', 'Gravity Wells', False, 1730, 230, 45926),
    ('sys_16', 'The Grate', 5, 'Ashen', 'Gravity Wells', False, 1960, 360, 19873),
)
IDS = tuple(row[0] for row in SYSTEMS)
HOME, FURNACE_SYSTEM = 'sys_12', 'sys_16'
TAP_SYSTEMS = ('sys_13', 'sys_14', 'sys_15')
OWNERS = {'sys_12': 'belt', 'sys_14': 'union'}       # Who runs the two stations at first.

RAKER, ANCHOR, STOKER = 'ashen_raker', 'ashen_anchor', 'stoker'
HOSTILES = {
    RAKER: dict(name='Ashen Raker', hull=78, shield=45, speed=180, weapon='kinetic_cannon', range=430, cooldown_mult=.95,
                damage_mult=.8, sprite='ashen_raker.png', loot='raider', behavior='flanker', score=150),
    ANCHOR: dict(name='Ashen Anchor', hull=135, shield=70, speed=105, weapon='pulse_laser', range=480, cooldown_mult=1.3,
                 damage_mult=.8, sprite='ashen_anchor.png', loot='raider', behavior='kiter', score=210),
    STOKER: dict(name='The Stoker', hull=640, shield=380, speed=70, weapon='plasma_launcher', range=700, cooldown_mult=.85,
                 damage_mult=1.2, sprite='stoker.png', loot='boss_ashen', behavior='boss_stoker', score=1600, boss=True),
}
LOOT = [('credits', 30), ('engine_parts', 30), ('research_data', 24), ('alien_fragments', 16)]

STAR_MODULE = 'captured_star'
MODULES = {
    STAR_MODULE: ('rig', dict(name='Captured Star', power=22, cpu=20, energy_bonus=60, energy_regen=10, energy_damage_mult=1.08,
                              desc='+60 energy, +10 energy/s, +8% energy weapon damage. Earned in The Last Lantern.')),
}


def install_ashfall_data(modules, enemies, loot):
    enemies.update(HOSTILES)
    loot['boss_ashen'] = LOOT
    for key, (category, data) in MODULES.items():
        modules[category][key] = dict(data, price=0, requires_story=True)

"""Authored exploration records and equipment available only through discoveries."""

MATERIALS = {
    'data_core': 'Archive cores',
    'living_alloy': 'Living alloy',
    'phase_crystal': 'Phase crystals',
}
KINDS = ('log', 'station', 'signal', 'deposit')
TYPES = {'log': 'Ship Log', 'station': 'Abandoned Research Station',
         'signal': 'Unusual Signal', 'deposit': 'Rare Material Deposit'}
KIND_LABELS = {'log': 'Ship logs', 'station': 'Research stations',
               'signal': 'Unusual signals', 'deposit': 'Material deposits'}

# Each local expedition has four connected records. Different systems draw from
# four authored expedition histories; location and completion are per system.
STORIES = [
    {
        'log': ('The Cartographer\'s Last Watch',
                'A survey cutter drifts with its running lights still blinking. The recorder repeats a navigation warning with the coordinates removed.',
                'Captain Irena Vale, final watch: The stars are correct. Our instruments are not. Every bearing bends toward the same empty patch of sky. I have ordered the crew into the escape tender and left our raw telemetry here. If anyone follows, trust the optical record before the navigation solution.',
                'A surviving maintenance packet names an isolated calibration laboratory. Its location has been added to your contacts.'),
        'station': ('Parallax Laboratory',
                    'The abandoned station has no atmosphere, but its optical bench is still powered. A protective shutter opens when your scanner matches the cutter\'s pulse.',
                    'The laboratory was measuring a crystalline field that stores the direction of passing radiation. Its engineers mistook a memory of old starlight for a current position. The last technician disconnected the field from the navigation network before evacuating. Their shield test plates still flex and repair tiny fractures.',
                    'The experiment log includes the field transmitter\'s position. Investigate its signal to learn what the station was measuring.'),
        'signal': ('The Second Sunrise',
                   'A faint pulse arrives twice, separated by eleven seconds. Both copies contain the same stellar flare, down to the smallest fluctuation.',
                   'There is no second star. A cloud of phase crystals is holding a short-lived echo of the first pulse. Your instruments isolate the delay and recover a stable sample. The effect is small, repeatable, and useful: a drive controller could compare a live signal against its echo to reject interference.',
                   'The strongest echo points toward a condensed crystal seam. The coordinates are now available for a sample run.'),
        'deposit': ('Prism Wake',
                    'Crystalline ribbons arc through a slow-moving debris cloud. The scanner identifies a pocket that can be sampled without breaking the surrounding structure.',
                    'Your sampler returns a phase crystal wrapped in a thin metallic skin. The skin records stress instead of cracking under it. You leave a navigation marker on the remaining deposit, preserving it for a future survey team. Vale\'s corrupted bearings finally make sense: the cutter had been navigating by yesterday\'s sky.',
                    'The expedition record is complete. Its samples and telemetry are ready for station fabrication.'),
    },
    {
        'log': ('A Garden Without a Sun',
                'A greenhouse transport lies dark. Its flight recorder survived because the crew wired it to the emergency irrigation battery.',
                'Botanist Sera Morrow: The vines are dormant, not dead. Please do not burn the hold to sterilize it. We built them to bind damaged metal until a repair crew arrived. The station stopped answering before we could deliver the control cultures. Our pilot went ahead in the shuttle; we are waiting for a reply.',
                'The cargo manifest gives the destination of the missing repair station. A local contact has been revealed.'),
        'station': ('The Quiet Conservatory',
                    'Metal tendrils cover the station\'s hull. Every fracture is sealed, but the airlocks are fused shut. A service port still accepts diagnostic commands.',
                    'The repair cultures worked too well. Deprived of maintenance instructions, they treated every moving joint as damage. The crew escaped through a service tunnel and left a shutdown protocol in the external diagnostic unit. You apply the protocol before removing a living-alloy sample; the lattice relaxes around your probe.',
                    'The station\'s last instruction beacon is still transmitting. Its location has been recovered from the service log.'),
        'signal': ('The Gardener\'s Lullaby',
                   'The signal resembles a heartbeat, slowing whenever your engine power rises. Its timing matches the station\'s dormant repair cultures.',
                   'The beacon is transmitting a maintenance rhythm, not a distress call. Your scanner plays back the missing checksum and the rhythm settles. A crystal timing element in the relay keeps the cultures synchronized without a continuous power supply. The transport crew\'s final message reports that their shuttle reached safety.',
                   'A calibration packet marks an unused culture bed in the nearby debris. You can collect a controlled sample there.'),
        'deposit': ('Dormant Culture Bed',
                    'A cargo frame holds sealed alloy cultures. Unlike the growth on the station, these samples respond cleanly to the recovered maintenance rhythm.',
                    'A strand closes around the sampler, then releases when commanded. This is engineered material with a dependable shutdown response. It can reinforce a shield frame or a salvage mechanism without repeating the station\'s failure. You copy the control protocol into every sample container before stowing it.',
                    'The expedition record is complete. The alloy is safe to use with its recovered control protocol.'),
    },
    {
        'log': ('The Courier Who Turned Back',
                'The courier\'s engine is intact. Its owner deliberately powered down beside an old relay and left the recorder broadcasting on an emergency band.',
                'Courier Tamsin Roe: The contract says deliver the core, no questions. The core contains evacuation routes. Every time the relay reboots, it erases another route as obsolete. I am turning back to the archive station. If I fail, recover the original data before the relay decides nobody needs a way home.',
                'The recorder identifies the archive station that issued the courier\'s cargo. Its position is now a known contact.'),
        'station': ('The Unfinished Archive',
                    'The station\'s data vault is intact. Empty docking clamps and packed supply crates show that its crew left in an orderly evacuation.',
                    'The relay used a cost-saving cleanup rule: discard any route without recent traffic. Silence after an evacuation looked exactly like an obsolete route. The archivists had preserved an offline copy, but their courier never returned. Your scanner retrieves the final index and checks it against the recovered core.',
                    'The archive lists a relay still running the faulty cleanup rule. Its transmission can be traced locally.'),
        'signal': ('A Route That Refused to Die',
                   'Fragments of an old route advertisement persist beneath the relay\'s regular traffic. The signal rebuilds itself after each reset.',
                   'Someone hid a recovery index in the timing of the relay\'s health checks. You reconstruct it and send the archived checksum back to the transmitter. The relay stops pruning the evacuation routes. Its physical cache contains a phase-stable timing crystal and a service record: Roe reached the archive, copied the index, and departed with the last evacuees.',
                   'A service packet gives the position of the relay\'s offline backup canister. Recovering it will preserve the full record.'),
        'deposit': ('Offline Memory Canister',
                    'The backup canister is cold and mechanically sealed. Its archive cores have never been connected to the relay\'s cleanup routine.',
                    'The cores contain practical things: docking clearances, medical shipments, names, and departure times. There is no hidden weapon in the archive. Its value is that the routes can be trusted again. You copy the route checksums to the public beacon and keep one service core for your own survey instruments.',
                    'The expedition record is complete. The restored archive provides a reliable foundation for new exploration equipment.'),
    },
    {
        'log': ('The Miner\'s Promise',
                'An ore hauler carries no cargo. Its recorder was fastened to the outside of the hull, where a passing ship could retrieve it without boarding.',
                'Foreman Dax Kellan: We found something in the seam that the cutters cannot classify. Management wants another shift. I promised my crew that unknown means stop, not work faster. Samples went to the assay station. Until they answer, the seam stays closed. If this recorder is all you find, keep that promise.',
                'The sample manifest points to an abandoned assay station. Its coordinates have been recovered.'),
        'station': ('The Last Assay',
                    'Automatic assay arms have arranged hundreds of samples by resonance. A single completed test waits in the station\'s outbound queue.',
                    'The seam reacts to rhythmic cutting. Repeated impacts build a coherent field inside the ore until it fractures all at once. The assay crew found a safe method: vary the sampler timing and stop between passes. Their transmission antenna failed before they could warn the miners. You recover the approved procedure and an intact alloy specimen.',
                    'The damaged antenna left a repeating carrier nearby. Following it should locate the original test beacon.'),
        'signal': ('The Hammer Between Beats',
                   'A low pulse rises whenever your scanner repeats at a steady interval. Changing the interval makes the pulse fade.',
                   'You reproduce the assay result at a safe distance. The field is responding to repetition, not power. A phase crystal from the test beacon holds a clean record of the resonance. The hauler\'s crew had already withdrawn before the seam fractured; their final departure receipt is stored in the beacon.',
                   'The beacon marks a separated fragment that is stable under irregular sampling. Its position is now available.'),
        'deposit': ('The Untouched Seam',
                    'A detached fragment turns slowly in the dark. With the recovered procedure, your sampler can take one controlled cut without exciting the field.',
                    'The sample comes free without a flare. You leave the remaining seam undisturbed and attach Kellan\'s warning to its survey marker. The material is valuable because its behavior is now understood. The foreman\'s decision saved a crew; your measurements make sure the next crew will not have to guess.',
                    'The expedition record is complete. The resonance measurements and controlled sample are ready for fabrication.'),
    },
]

RECORDS = {}
for variant, story in enumerate(STORIES):
    for kind, (title, brief, body, clue) in story.items():
        material = {'log': 'data_core', 'station': 'living_alloy', 'signal': 'phase_crystal',
                    'deposit': ('phase_crystal', 'living_alloy', 'data_core', 'living_alloy')[variant]}[kind]
        RECORDS[f'{kind}_{variant}'] = dict(kind=kind, title=title, brief=brief, body=body,
                                           clue=clue, material=material)

PROJECTS = {
    'survey_array': dict(name='Cartographer Survey Array', category='utility', kind='log', count=1,
                         credits=120, materials={'data_core': 1},
                         scan_mult=1.6, desc='+60% scan range; wider contact detection.'),
    'lattice_shield': dict(name='Living-Lattice Shield', category='shield', kind='station', count=2,
                          credits=350, materials={'living_alloy': 2, 'phase_crystal': 1},
                          shield_bonus=65, shield_regen=6, desc='+65 shield capacity, +6 shield recharge per second.'),
    'echo_drive': dict(name='Echo-Stabilized Drive', category='engine', kind='signal', count=3,
                      credits=480, materials={'phase_crystal': 3, 'data_core': 1},
                      speed_mult=1.22, dash=True, energy_regen=3,
                      desc='+22% speed, boost capability, +3 energy recharge per second.'),
    'prospector_array': dict(name='Prospector Recovery Array', category='utility', kind='deposit', count=2,
                            credits=300, materials={'living_alloy': 2, 'data_core': 1},
                            magnet=True, scan_mult=1.25, desc='Pulls in loot, adds +25% scan range, and salvages 5 units / 2.5s at 350 m.'),
}


def install_modules(modules):
    for key, project in PROJECTS.items():
        modules[project['category']][key] = {**project, 'price': 0, 'requires_discovery': key}

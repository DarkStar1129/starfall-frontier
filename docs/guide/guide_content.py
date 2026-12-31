"""Text of the player's guide. Catalog tables are filled from game data.

Blocks: ('p', html) paragraph; ('steps', [(lead, text), ...]) numbered steps;
('table', header, rows, column_weights); ('note', html) callout; ('image',
shot, caption); ('code', text); ('small', html); ('hulls',) hull gallery.
"""
from version import VERSION, SAVE_VERSION
from gamepad import layout_rows
from warlord_data import MOVES
from achievements import ACHIEVEMENTS
from elites import ELITE_TRAITS
from fleet_data import BUILDS
from pilot_skills import BATTLE_XP, DISCOVERY_XP, SKILLS
from weapon_upgrades import MARK_COSTS, MARKS, SPECIALTIES, SPECIALTY_COST

STARTER_MODULES = {'ion_thruster', 'civilian_shield', 'basic_scanner'}


def chapter(kicker, title, *blocks):
    return {'kicker': kicker, 'title': title, 'blocks': list(blocks)}


def purchasable(modules, category):
    return [(k, m) for k, m in modules[category].items() if m.get('price', 0) > 0 or k in STARTER_MODULES]


def acquisition(m):
    price = f"{m['price']} cr" if m['price'] else '0 cr'
    return price + ('; research first' if m.get('requires') else '')


def content(d):
    v = VERSION
    hulls, mods = d['hulls'], d['modules']

    weapon_rows = [(w['name'], w['damage'], f"{w['cooldown']} s", w['energy'], f"{w['range']} m",
                    f"{w['power']} / {w['cpu']}") for w in d['weapons']]
    hull_rows = [(h['name'], h['price'], f"{h['hull']} / {h['shield']} / {h['energy']}", h['speed'], h['cargo'])
                 for h in hulls.values()]
    role_rows = [(h['name'], h['role_text'], f"{h['power']} / {h['cpu']}", f"{h['utilities']} / {h['rigs']}")
                 for h in hulls.values()]
    research_rows = [(r['name'], r['cost'], r['desc']) for r in d['research']]
    half = (len(research_rows) + 1) // 2
    module_rows = lambda cat: [(m['name'], acquisition(m), f"{m['power']} / {m['cpu']}", m['desc'])
                               for _, m in purchasable(mods, cat)]
    rig_rows = [(m['name'], f"{m['price']} cr", f"{m['power']} / {m['cpu']}", m['desc'])
                for _, m in purchasable(mods, 'rig')]
    base = d['sell_prices']
    price_rows = []
    for s in d['stations']:
        cells = []
        for key in ('ore', 'scrap', 'weapon_parts', 'engine_parts', 'shield_parts'):
            label = s['labels'][key]
            mark = ' <b>+</b>' if label == 'high demand' else ' <font color="#8a4b2a">-</font>' if label == 'low demand' else ''
            buy = s['buy'][key]
            cells.append(f"{s['prices'][key]}{mark}" + (f" / {buy}" if buy is not None else ''))
        price_rows.append((f"<b>{s['name']}</b><br/>{s['faction']}, D{s['difficulty']}", *cells))

    cover = {
        'caption': f'Actual v{v} flight screen near the Vesper-9 home station, at 130% text size.',
        'headline': 'Explore with confidence.',
        'intro': 'From your first docking maneuver to deep-space expeditions: controls, navigation, scan intel, '
                 'discoveries, mining, salvage, trade, contracts, ship builds, combat, factions, settings, and '
                 'dependable saves.',
        'how_to': '<b>How to use this guide</b><br/>Start with Quick start. Keep the control pages nearby while '
                  'playing. Use the contents or PDF bookmarks for reference. Silent Forge has a clearly marked, '
                  'separate spoiler walkthrough.',
    }

    chapters = [
        chapter('Quick start', 'Your first successful flight',
            ('p', 'Start with a short trip in Vesper-9. Learn how to return, recover one discovery, and save before '
                  'buying a larger hull. You begin in a Rustwing Scout with 160 credits, three weapons, and 12 scrap '
                  'in a 180-unit hold.'),
            ('steps', [
                ('Launch the game.', '<b>Windows 10 or 11:</b> right-click the ZIP, choose Extract All and double-click <b>Starfall '
                 'Frontier</b> in the new folder. Nothing needs to be installed. If Windows warns about an unknown program, choose '
                 'More info, then Run anyway. <b>Linux:</b> extract the ZIP into a new folder. Python 3.10 or newer, pip and venv are '
                 f'required, and setup needs internet. Run the two commands below beside main.py. The title screen should say v{v}.')]),
            ('code', 'bash setup_linux.sh\nbash run_linux.sh'),
            ('p', '<b>2. Make the screen comfortable.</b> Open Settings &gt; Accessibility, choose 115% or 130% text if useful, and select '
                  'a comfortable resolution. Keep the tested display mode within 15 seconds. Start New game; help '
                  'begins closed.'),
            ('p', '<b>3. Save a baseline.</b> Press Esc and use Save game to write a manual slot. Reserve separate '
                  'slots for your main campaign and experiments. New games do not erase manual slots.'),
            ('note', '<b>Guided first flight:</b> leave First flight on when you start a New game and the objective '
                     'card walks you through the steps below one goal at a time: fly 450 m out, stop, scan, reach and '
                     'recover the ship log, dock, and take a contract. Any route to a goal counts. Finishing pays a '
                     '100-credit bonus; Skip on the card or Pause &gt; Skip first flight ends it.'),
            ('p', '<b>4. Learn movement near home.</b> Use WASD or arrows to move and the mouse to aim. Press X to '
                  'brake. Press E while near the station to dock; Esc undocks. H opens paused help and Esc closes it.'),
            ('p', '<b>5. Recover your first log.</b> Open J, choose Discoveries, and select the ship log. Approach '
                  'begins. Press Q when in range, then E near the site. Choose Recover record and sample; reading '
                  'alone is not enough.'),
            ('p', '<b>6. Return and plan the next trip.</b> Use J to select the station and approach it, or use R for '
                  'a home waypoint and fly manually. Dock with E. Repair if needed, save, and review your journal '
                  'with K.'),
            ('note', '<b>Good first objective:</b> accept Silent Forge at the Vesper-9 station before buying '
                     'extraction tools. It supplies a Mining Laser, Salvage Cutter, and 100 credits. You still need to '
                     'fit the tools. The full walkthrough is clearly marked later in this guide.')),

        chapter('HUD and game rhythm', 'Read the flight screen',
            ('image', 'cover', f'Actual v{v} flight screen at 130% text size. The Travel hint uses your current key binding.'),
            ('table', ['Area', 'What it tells you'], [
                ('Top left', 'Hull is your survival buffer; shields absorb damage first; energy powers weapons and equipment.'),
                ('Upper center', 'System, difficulty, hazard, credits, cargo, speed, and contextual travel or interaction guidance.'),
                ('Upper right', 'Minimap: local orientation, contacts, and your position. Click for a waypoint; right-click to select.'),
                ('Selected contact', 'Target details, scan intel for encounter sites, and Approach / Orbit / Range controls. Extraction adds its own panel.'),
                ('Below the top line', 'Notices: the newest two. They disappear by themselves.'),
                ('Bottom bar', 'Three weapon slots with cooldown strips, plus Travel, Nav, Map, Orders, and Help. Buttons show mapped shortcuts.'),
            ], [1, 3.6]),
            ('p', 'The basic loop: choose an objective, travel to it, scan before you engage, fight or extract, recover '
                  'useful resources, sell where prices are best, return for servicing and upgrades, then save. '
                  'Different activities fund the same persistent campaign.'),
            ('p', 'Menus, help, the system map, and loss of window focus pause flight. In ordinary flight, enemies and '
                  'hazards remain active while you mine or salvage.')),

        chapter('Default key reference', 'Flight controls',
            ('p', 'These are defaults. H and Settings &gt; Flight controls show your actual bindings. Station and menu '
                  'shortcuts use their own fixed mappings.'),
            ('table', ['Input', 'Action'], [
                ('W / A / S / D or arrows', 'Move / strafe; manual input overrides a maneuver.'),
                ('Mouse', 'Aim the ship.'),
                ('Left mouse or Space', 'Fire the selected weapon.'),
                ('1 / 2 / 3; Tab', 'Choose weapon slot; cycle weapons.'),
                ('Shift', 'Boost with a compatible fitted engine.'),
                ('X', 'Cancel orders and brake to a stop.'),
                ('Right mouse', 'Select a contact.'),
                ('T / Y / U', 'Nearest hostile / cycle detected hostiles / clear target.'),
                ('L', 'Toggle aim assist; off by default.'),
                ('B / N / I', 'Approach / orbit / keep at range.'),
                ('Z / 4', 'Flight commands and preferred distances / next wingman order.'),
                ('5 / 6', 'Ship ability / second ability (Umbra only).'),
                ('Q / E', 'Scanner pulse (reveals sites and scan intel) / interact or dock.'),
                ('F', 'Start or stop mining / salvage.'),
                ('M / J', 'Paused system map / contacts and navigation.'),
                ('G', 'Open Travel / sector map from anywhere.'),
                ('R / V / C', 'Waypoint home / waypoint to target / clear waypoint.'),
                ('K / O', 'Exploration journal / story journal (Silent Forge, then Long Echo).'),
                ('H', 'Open or close paused flight help.'),
                ('P or Esc', 'Pause flight; Esc backs out of menus.'),
                ('F5 / F9', 'Quicksave / load Quicksave.'),
                ('F11', 'Preview fullscreen toggle; revert during preview.'),
            ], [1.4, 3]),
            ('small', 'Boost, approach, aiming, and extraction are separate actions. Selecting a target does not fire a '
                      'weapon, and Approach does not automatically dock or mine.')),

        chapter('Controller', 'Play with a gamepad',
            ('p', 'Plug in an Xbox, PlayStation, Switch Pro or other SDL-supported controller at any time; the game '
                  'announces it. Buttons use Xbox names here; other controllers use the buttons in the same positions. '
                  'Every menu works with the controller, and the mouse and keyboard keep working alongside it.'),
            ('table', ['Control', 'In flight', 'In menus'], [row for row in layout_rows()], [1.1, 1.9, 1.3]),
            ('p', 'The left stick gives analog thrust: push it part-way to fly gently. The right stick aims, and a small '
                  'ring marks the aim point. Until you use the right stick, the ship faces where it flies. Moving the '
                  'mouse hands aiming back to the pointer. Aim assist (L) works with either.'),
            ('p', 'In menus the first press shows a highlight before it moves or selects anything; confirmation dialogs '
                  'start on Cancel. Hold the stick to keep moving.'),
            ('p', '<b>System map:</b> with the map open, the left stick moves a cursor over the map, its layer buttons and '
                  'its target panel. A sets a waypoint there (or presses the button under it), X selects the object '
                  'under it as your target, the right stick pans, LB and RB zoom at the cursor, Y centers on your ship, '
                  'and B or D-pad up closes the map. A green ring shows which object the cursor would pick.'),
            ('p', '<b>Remap buttons:</b> Settings &gt; Controller / gamepad &gt; Remap buttons lists 25 flight actions. '
                  'Select one, then press a button to put it there; taking a used button swaps the two actions, and '
                  'Reset buttons restores the layout above. The sticks, triggers and Start (Pause) are fixed, and Start '
                  'cancels a pending assignment.'),
            ('image', 'gamepad', 'Settings &gt; Controller / gamepad with a controller connected.'),
            ('note', 'Flight buttons send the key bound to their action, so rebinding a key in Flight controls moves it '
                     'on the keyboard only; the button keeps its action until you remap it. Settings &gt; Controller / gamepad turns '
                     'controller input off and sets the stick dead zone (15, 25 or 35%). Unplugging the controller '
                     'during flight pauses the game.')),

        chapter('Station services', 'Docking and menu controls',
            ('p', 'Approach the station within 240 m and press E. Station menus pause flight. Systems without stations '
                  'provide a central jump beacon for travel, but no station services.'),
            ('image', 'station', 'Services in four groups. Highlighted cards need attention.', 285),
            ('p', 'The line under each name tells how things stand. A card is highlighted when there is something to claim, '
                  'spend or save: a finished contract, skill points, a freighter under attack, a passenger who is due, a badly '
                  'damaged hull. The top right corner counts them.'),
            ('table', ['Station key', 'Service'], [
                ('R', 'Repair hull and shields; review the displayed cost.'),
                ('1', 'Research lab: spend materials on permanent upgrades or unlocks.'),
                ('2', 'Equipment bay: engines, shields, utilities, rigs, and weapons.'),
                ('3', 'Mission board: station contracts, standing missions, and the current story operation.'),
                ('4', 'Shipyard: buy or board hulls; open Specialist builds.'),
                ('5', 'Sector travel.'),
                ('6 / 7', "Cargo exchange (this station's prices) / local station hangar."),
                ('8 / 9', 'Faction reputation and supply deliveries / hire wingmen.'),
                ('0', 'Battle: pick a side when this station is under attack.'),
                ('N', 'Sector news: battles, takeovers, unrest and market shortages.'),
                ('P', 'Pilot skills: spend skill points; retrain for credits.'),
                ('U', 'Weapon upgrades: raise a weapon to Mk V and give it a specialty.'),
                ('T / X', 'Combat simulator / what mystery signals have left you with.'),
                ('F / Y', 'Hire freighter captains / take passengers aboard.'),
                ('V', 'Warlords: accept a rematch.'),
                ('S / L', 'Save browser / load browser.'),
                ('K / O', 'Journal and fabrication / story operation.'),
                ('Esc', 'Undock or go back.'),
            ], [1, 3.6]),
            ('p', 'Menus can be used with the mouse, Tab / Shift+Tab, Up / Down, and Enter. Left / Right change group in the '
                  'station menu. Esc cancels or returns. '
                  'Paginated lists also support page buttons, mouse wheel, and N/B; many catalog lists accept Page '
                  'Down / Page Up.'),
            ('p', 'In research, missions, and shipyard lists, 1-4 act on the visible cards. Equipment and build cards '
                  'are previews: commit with Apply fitting, Buy / board hull, or Assemble build. In equipment, W opens '
                  'weapon fitting; E returns from weapon fitting.'),
            ('p', 'Repair is not a hull purchase. Changing a hull or applying a build preserves current hull, shield, '
                  'and energy amounts, clamped to the new limits. It does not refill the ship. Ordinary station repair '
                  'restores hull and shields; Silent Forge service explicitly restores energy too.')),

        chapter('Move with purpose', 'Navigation and flight commands',
            ('p', 'J opens known contacts sorted by distance. Use its filters to find discoveries, resources, ordinary '
                  'sites, hostiles, or loot. Selecting a site or loot contact sets a waypoint and starts Approach. '
                  'Choosing a hostile tracks it. Scanned encounter sites list their intel in this view.'),
            ('table', ['Command', 'Use and limits'], [
                ('Approach - B', 'Closes distance and brakes near the contact. Press E or F yourself when ready.'),
                ('Orbit - N', 'Circles the selected target. Default: 300 m, clockwise.'),
                ('Keep at range - I', 'Approaches or backs away to maintain separation. Default: 450 m.'),
                ('Stop - X', 'Cancels the command and brakes with normal acceleration.'),
                ('Orders - Z', 'Adjust orbit and range from 100 to 1,200 m in 50 m steps; choose orbit direction.'),
            ], [1.3, 3.6]),
            ('p', 'Distances are measured between object centers. A fast target can outrun your ship; changing '
                  'direction can temporarily upset the requested range. Commands do not avoid obstacles or hazards. '
                  'Watch your surroundings, especially near mines.'),
            ('p', 'Movement or boost immediately gives control back to you. Changing, clearing, losing, or destroying '
                  'the target cancels the maneuver. Extraction also cancels it. Docking, travel, ship loss, and New '
                  'game clear orders.'),
            ('p', "Waypoints mark positions. R marks the station or beacon; V marks the selected target's current "
                  'location; C clears the marker. Waypoints show direction, distance, and an ETA when your closing '
                  'speed is positive. A waypoint to a moving ship does not follow it.'),
            ('note', '<b>Return-home example:</b> open J, select the station, let Approach brake, then press E. R alone '
                     'only places a marker; it does not steer. Active commands pause with menus and can resume after '
                     'loading a saved flight. Press X if you want to take over.')),

        chapter('Find contacts', 'The system map and scanner',
            ('table', ['System map - M', 'Input'], [
                ('Zoom', 'Mouse wheel or + / -; 1x to 8x.'), ('Pan', 'Middle-button drag.'),
                ('Center / whole system', 'Home / End.'), ('Set waypoint', 'Left-click; map stays open.'),
                ('Select contact', 'Right-click; the target panel shows its full details and intel.'),
                ('Toggle layers', '1 labels; 2 cleared sites; 3 hostiles; 4 loot; 5 traffic.'), ('Close', 'M, Esc, or Close.'),
            ], [1.4, 3]),
            ('p', 'Squares identify the station or beacon, triangles show hostiles, diamonds civilian traffic, and circles sites or loot. '
                  'The white dot is your ship. A faint large circle shows sensor range. Zoom or hover to resolve '
                  'crowded labels. The layer choices are remembered.'),
            ('p', '<b>Q sends a scanner pulse.</b> The starter pulse reaches 640 m and has a four-second cooldown. Your '
                  'strongest fitted scanner determines its equipment range bonus; the hull role multiplies that '
                  'result. Dedicated discoveries, survey sites, and resource nodes are reliably revealed or surveyed '
                  'inside pulse range, and every known encounter site in range gives up its <b>scan intel</b> '
                  '(see Read a site with scan intel).'),
            ('p', 'Original hidden encounter sites can require more searching. Hidden Site Detection research removes '
                  "their random discovery restriction. Merely seeing a story site's location is different from "
                  'scanning its contents: approach and pulse again before investigating.'),
            ('p', 'Hostiles and loose loot are detected within twice your pulse range: 1,280 m on a basic Rustwing. '
                  'Known sites and home contacts remain navigable at any distance. A hostile that leaves sensor range '
                  'is no longer a valid selected target.'),
            ('note', '<b>Local map versus Travel:</b> M explores the current system. G selects another system. Flying '
                     'to the edge of the local map never changes systems.')),

        chapter('Leaving the starting area', 'Travel between systems',
            ('image', 'travel', 'Actual sector travel screen. Destination, price, departure status, and route planning share one menu.'),
            ('steps', [
                ('Open G / Travel.', 'Choose a destination. The menu opens anywhere, but departure requires docking or '
                 'being within 240 m of a station or beacon.'),
                ('Approach if necessary.', 'Use Approach departure point if you are away from home. Let the ship '
                 'arrive, then reopen G. This action does not jump automatically.'),
                ('Review and confirm.', 'Click Travel, read the destination and credit cost, then Confirm. Leave a '
                 'budget for the return trip and repairs.')]),
            ('p', 'Known systems can be reached directly. An undiscovered destination must be within 310 chart-distance '
                  'units; arrival reveals nearby systems within 330. Accepting a mission can reveal its destination. '
                  'Number keys 1-9, 0, -, = select the systems shown.'),
            ('p', 'Jump fees depend on chart distance and destination difficulty, so a return trip can cost a '
                  'different amount. Travel clears the local target, waypoint, and flight command. Visited systems '
                  'retain their encounters, resource stocks, scan intel, and any wreck you left. They do not stay '
                  'quiet for long: see A living sector.'),
            ('note', '<b>Fuel safety:</b> the confirmation warns when a jump would leave you too few credits to reach '
                     'any station from the destination. If you are stuck without a station and cannot afford a jump '
                     'to one, Travel lists the cheapest station as <b>free tow</b>: the emergency tow costs nothing.')),

        chapter('Route planner', 'Plan a multi-system expedition',
            ('steps', [
                ('Open G &gt; Route planner.', 'Select a destination and Add stop. Queue up to six different stops in '
                 'the order you want to visit them.'),
                ('Choose a route preference.', 'Compare the per-leg costs and threats before leaving. Intermediate '
                 'hops appear as Via; requested destinations appear as Stop.')]),
            ('table', ['Preference', 'What it prioritizes'], [
                ('Fewest jumps', 'Fewest legs, then credit cost, then threat.'),
                ('Cheapest', 'Lowest credits, then number of jumps, then threat.'),
                ('Safer', 'Lower accumulated destination threat, then credits, then jumps. Radiation receives an extra penalty.'),
            ], [1, 3]),
            ('p', '<b>3. Include your return.</b> Add your current system after at least one other stop to make a '
                  'return itinerary. Remove last undoes the latest stop; Clear route cancels the itinerary.'),
            ('p', '<b>4. Execute one leg at a time.</b> Use Next jump near departure, then confirm. Approach departure '
                  'helps you get ready but never performs the jump. Open Travel again for the following leg.'),
            ('p', 'Every station stop also shows what your unreserved cargo would sell for there and how that compares '
                  'with selling here once the fuel for the trip is paid (see Station prices). The planner can insert '
                  'intermediate hops to an uncharted system; planning alone does not discover systems.'),
            ('p', 'Review total cost, available credits, budget shortfall, per-leg difficulty, hazard, and '
                  'station/beacon status. You only need enough credits for the next jump; the planner does not '
                  'reserve money. Reached stops disappear after arrival; detours trigger recalculation. Your '
                  'itinerary and preference are saved.'),
            ('note', '<b>Suggested first route:</b> Vesper-9 to Kharon Belt and back to Vesper-9. Inspect the '
                     'displayed costs, finish a local income activity if needed, and repair before leaving. Safer is a '
                     'route comparison, not a promise of a safe encounter.')),

        chapter('A living sector', 'Patrols, unrest, and new sites',
            ('image', 'unrest', 'Sector travel after a long trip. Systems left alone show their unrest in the list and '
                                'with a colored ring on the chart.'),
            ('p', 'Systems you have visited keep moving while you are elsewhere. Time is counted in jumps. A quick '
                  'out-and-back trip leaves a system as it was; after a longer absence its patrols regroup, and '
                  'after longer still a new site can appear.'),
            ('table', ['Unrest', 'What it means on your return'], [
                ('Calm', 'Patrols regroup up to their usual strength: 2 + the system difficulty.'),
                ('Restless', 'One more patrol ship than usual.'),
                ('Contested', 'Two more ships, which fly one threat level higher. Staging points start to appear.'),
                ('Overrun', 'Three more ships at the higher threat, and staging points are more likely.'),
            ], [1, 3.4]),
            ('p', 'Unrest is counted in points, from 0 to 9, three points to a level. A system gains a point for '
                  'each jump you are away after the first two; a system with a station gains one every second jump. '
                  'Each hostile you destroy there removes a point, and each encounter site you clear removes two. The '
                  'sector map shows the level of every system you have visited, and a notification warns you when a '
                  'system becomes Contested or Overrun.'),
            ('table', ['New site', 'What to expect'], [
                ('Abandoned Wreck, Smuggler Cache', 'Fresh salvage or a cache. Scan it first: a cache can still be rigged.'),
                ('Distress Signal', 'A new call. It may be a real rescue or a lure; scan intel tells you which.'),
                ('Staging point', 'A faction site (ambush beacon, mining complex, shrine or defense grid) one threat '
                 'level above the system. Clearing it is the fastest way to calm a system.'),
                ('Warlord (Overrun only)', "The faction's boss takes over a new boss site: a repeat fight for its "
                 'Mk II trophy (see Contracts and major bosses).'),
            ], [1.4, 3.2]),
            ('note', 'A system holds at most two new sites at a time, marked on your map as they appear. Regrouped '
                     'patrols count toward kill contracts. Reloading a save does not change what happens on arrival.')),

        chapter('Exploration progression', 'Discoveries and the journal',
            ('p', 'Each system contains a four-part discovery chain: ship log, abandoned research '
                  'station, unusual signal, and rare material deposit. Four authored stories recur across the sector, '
                  'with separate locations, rewards, and completion records.'),
            ('steps', [
                ('Find the log.', 'Use J &gt; Discoveries or K &gt; Track discovery to locate an unfinished known contact.'),
                ('Scan, approach, investigate.', 'Pulse Q within scan range, approach, and press E. The investigation '
                 'page pauses flight.'),
                ('Claim the recovery.', 'Choose Recover record and sample. This archives the entry and pays its reward. '
                 'Track the next clue reveals your next destination.')]),
            ('p', 'Every first recovery gives one rare sample, two research data, 100 score, and 80 + 20 x system '
                  'difficulty credits. Re-reading, reloading, and revisiting do not pay again. You can discover and '
                  'recover sites out of chain order.'),
            ('table', ['Rare sample', 'Guaranteed source / purpose'], [
                ('Archive core', 'Ship log. Used in survey, drive, and recovery electronics.'),
                ('Living alloy', 'Research station. Used in shield and recovery projects.'),
                ('Phase crystal', 'Unusual signal. Used in shield and drive projects.'),
                ('Rare deposit sample', 'Varies with its story; inspect the recovered record.'),
            ], [1.2, 3]),
            ('p', 'K opens records, blueprint progress, samples, and optional site records. Samples live outside the '
                  'normal hold: full cargo cannot discard them. Research data also uses no ordinary cargo space.'),
            ('note', 'Dedicated discovery investigations do not spawn a combat encounter themselves. Flight around '
                     'them can still contain normal enemies and system hazards. A location revealed by a clue or relay '
                     'still needs an on-site scan.')),

        chapter('Blueprint rewards', 'Fabricate exploration equipment',
            ('p', 'Recover enough sites to permanently unlock a blueprint. Dock, open K &gt; Blueprints, and fabricate it '
                  'with credits and rare samples. Then fit it manually in the Equipment bay. Ownership, fabrication, '
                  'and installation are separate steps.'),
            ('table', ['Equipment / requirement', 'Fabrication cost', 'Effect'], [
                ('<b>Cartographer Survey Array</b><br/>1 ship log', '120 cr<br/>1 archive core', 'Utility: +60% scan range.'),
                ('<b>Living-Lattice Shield</b><br/>2 research stations', '350 cr<br/>2 living alloy<br/>1 phase crystal', 'Shield: +65 capacity and +6 shield/s.'),
                ('<b>Echo-Stabilized Drive</b><br/>3 unusual signals', '480 cr<br/>3 phase crystals<br/>1 archive core', 'Engine: +22% speed, boost, +3 energy/s.'),
                ('<b>Prospector Recovery Array</b><br/>2 rare deposits', '300 cr<br/>2 living alloy<br/>1 archive core', 'Utility: loot attraction, +25% scan range; salvage 5 units / 2.5 s at 350 m.'),
            ], [1.6, 1.2, 2]),
            ('p', 'Fabrication pays once and adds permanent owned equipment. These items are earned through discovery, '
                  'not the ordinary research menu. The fitting preview still enforces slot, power, CPU, and cargo limits.'),
            ('p', '<b>Suggested exploration progression:</b> recover a log, fabricate the Survey Array when you can '
                  'afford it, then visit more systems for the shield and drive requirements. Keep enough credits to '
                  'travel home. You can fit a scanner with a salvage tool to recover materials while exploring.'),
            ('note', 'Scanner modules do not add all their range percentages together. The strongest fitted scanner '
                     'multiplier wins, then the hull role applies. Example: Kestrel with a Survey Array has 640 x 1.6 x '
                     '1.4 = 1,433.6 m pulse range before any other applicable changes.')),

        chapter('Six types, two approaches each', 'Optional survey sites',
            ('p', 'Two optional survey sites appear in every system. One starts known; the other can be found by '
                  'scanning. The first three systems cover all six types. Approach, scan with Q, slow below 70 m/s, '
                  'then investigate with E.'),
            ('table', ['Site', 'Industrial / active choice', 'Alternative'], [
                ('Fractured Comet', 'Fitted miner: expose 160 ore.', 'Preserve the ice record for research.'),
                ('Silent Convoy Graveyard', 'Fitted salvager: expose 48 scrap, 12 engine parts, 8 shield parts.', 'Reconstruct the route for Union standing and research.'),
                ('Ion Storm Observatory', 'Spend 30 shield charge for its complete archive.', 'Take safe passive readings for a smaller reward.'),
                ('Drifting Lifeboat Beacon', 'Spend 35 energy to restart the rescue tender.', 'Dispatch a Union rescue team.'),
                ('Ancient Survey Relay', 'Spend 25 energy to reveal local site positions.', 'Preserve raw telemetry for more research.'),
                ('Sealed Fabrication Vault', 'Salvager + 15 energy: expose 24 scrap, 16 weapon parts, 12 shield parts.', 'Copy the fabrication records.'),
            ], [1.3, 2, 1.7]),
            ('p', 'Both choices grant credits, research data, reputation, and 100 score. Read the displayed reward and '
                  'requirement before committing. A site pays only once; selecting one approach permanently closes its '
                  'alternative. You may back out without choosing.'),
            ('p', 'Bulk materials become finite contacts in space. Extract them with F and the correct tool; they are '
                  'not instantly loaded into your hold. Remaining stock persists through saving and travel. The '
                  'completed site can point you toward that stock.'),
            ('note', 'These choices do not damage hull or spawn enemies. Shield and energy costs are checked before '
                     'payment. Rescue pods and research data use no normal cargo. Relay mapping reveals locations, not '
                     'decoded contents. K &gt; Sites records completed choices.')),

        chapter('Know what you are activating', 'Encounters, enemies, and hazards',
            ('p', 'Original encounter sites are different from the quiet discovery chains and optional surveys. '
                  'Pressing E to activate one starts its encounter at once. Scan it first (next chapter), review the '
                  'threat, repair, and choose an escape direction.'),
            ('table', ['Site type', 'What to expect'], [
                ('Smuggler Cache', 'Loot; half of caches are rigged and raiders warp in.'),
                ('Distress Signal', 'Either a rescue reward (no fight) or a pirate lure (58%).'),
                ('Asteroid Field / Drone Mining Complex', 'Mining drones; complexes include a controller and cutters.'),
                ('Cult Signal Shrine / Nebula Anomaly', 'Cult ships; higher-threat sites can include a mine layer.'),
                ('Ancient Ruin / Ancient Defense Grid', 'Sentinel probes; higher threats can add a guardian.'),
                ('Pirate Ambush Zone', 'Raiders, with heavier support at higher threat.'),
                ('Abandoned Wreck / Derelict Station', 'An encounter with loot; can also create a finite salvage contact.'),
                ('Boss Site', 'A boss with escorts. Prepare for a longer fight.'),
            ], [1.8, 2.6]),
            ('p', 'An Asteroid Field can produce a mineable deposit alongside its encounter. This is different from a '
                  'standalone Ferrite asteroid, which does not spawn enemies simply because you mine it. Encounter '
                  'activation can mark a site cleared even while its spawned ships remain alive.'),
            ('p', '<b>Enemy habits:</b> scouts flank; gunships kite; missile boats favor distance; cutters ram; '
                  'controllers summon reinforcements; cult beamships telegraph charged attacks; mine layers leave '
                  'hazards; Sentinels can reposition abruptly.'),
            ('p', '<b>System labels:</b> difficulty affects threat and hostile damage. The hazard is explained in the '
                  'next chapter.'),
            ('note', 'Do not activate several nearby encounters at once. Fight or disengage before opening another. '
                     'Higher difficulty and tougher hulls still matter despite the reduced hostile damage in recent builds.')),

        chapter('Let the system fight for you', 'Hazards',
            ('p', 'Every system has a hazard, shown beside its name in flight and in Sector travel. The flight display '
                  'counts down to anything about to happen.'),
            ('image', 'hazard', 'An asteroid belt. Rocks stop shots from both sides, so keep one between you and a gunship.', 330),
            ('table', ['Hazard', 'Systems', 'What it does'], [
                ('Asteroid Belt', 'Kharon Belt, Kestrel Drift', 'Rocks stop every shot. Hitting one faster than 140 m/s hurts.'),
                ('Gravity Wells', 'The Ashfall', 'Dead stars pull ships in and bend shots. See The Ashfall.'),
                ('Nebula', 'Delta Crown, Axiom Gate, Helix Grave', 'Scans and sensors reach 25% less. Hostiles notice you at 605 m instead of 1,100 m, or when you hit them.'),
                ('Radiation', 'Riftward, Black-6', 'A 6-second wave every 46 seconds drains shields, then 4 hull a second. Hostile shields drain too.'),
                ('Ancient Signal', "Mara's Wake, Ardent Spur", 'A pulse every 40 seconds leaves you at most 35% energy and silences hostile guns nearby for 4 seconds.'),
                ('Clear', 'Vesper-9, Ebon Reach, Silent Halo', 'Nothing.'),
            ], [1.1, 1.6, 3]),
            ('p', '<b>Radiation:</b> stay within 340 m of a station, inside the green ring, or start the wave with full '
                  'shields. <b>Signals:</b> spend your energy before the pulse, then press the attack while their guns are '
                  'silent. The kinetic cannon needs almost no energy.'),
            ('note', 'Bosses, battle waves and escort ambushes always notice you in a nebula. Flight commands do not steer '
                     'round rocks.')),

        chapter('You are not alone', 'Living traffic',
            ('p', 'Civilian ships of the three station factions fly their own routes in every system. Fly within 230 m of one '
                  'and press Interact to hail it. If a station or site is also in reach, select the ship first. The more '
                  'unrest in a system, the fewer ships cross it.'),
            ('table', ['Ship', 'What it does', 'What it offers'], [
                ('Trader', 'Crosses the system, calling at the station or beacon.', 'Its cargo at the base price.'),
                ('Miner', 'Works a real deposit, then carries the ore home.', 'Its ore. Follow it to find the deposit.'),
                ('Patrol', 'Circles the station and fights hostiles near it or you.', 'Marks a site you have not found.'),
            ], [.8, 2.6, 2.2]),
            ('image', 'traffic', 'An ambush: the ship that needs help has an orange name.', 300),
            ('p', '<b>Ambushes:</b> every few minutes hostiles attack a trader or miner. Follow the orange arrow and hit the '
                  'attackers. If the ship survives, its faction pays 100-260 credits by system difficulty and +3 standing.'),
            ('p', '<b>Piracy:</b> your shots never hit civilian ships by accident. To rob one, hail it and demand its cargo. It '
                  'gives in or runs; a runner gives up at half its hull. Each robbery costs 10 standing and makes you '
                  'wanted: patrols of that faction attack you for 10 jumps, until you pay the fine under Reputation at any '
                  'station, or until you lose your ship.'),
            ('note', 'The fine is 250 credits a robbery, and 150 more for each patrol you destroy. Stations stay open to you.')),

        chapter('Goods they do not want to see', 'Smuggling',
            ('p', 'Each station faction makes something that the other two ban. Buy it at its maker\'s stations and sell it at '
                  'any other, under Cargo exchange &gt; Black market. Smuggler Caches hold some too.'),
            ('table', ['Good', 'Made and sold by', 'Price', 'Sells elsewhere for'], [
                ('Combat stims', 'Helix Research', 34, '78 to 97'),
                ('Military codes', 'Frontier Union', 42, '97 to 120'),
                ('Raw isotopes', 'Belt Cooperative', 26, '60 to 74'),
            ], [1.2, 1.4, .7, 1.3]),
            ('image', 'smuggling', 'An inspection: the bar under your ship shows how far the scan is.', 290),
            ('p', '<b>Inspections:</b> patrols stop ships that carry goods banned in their area, most often on arrival. A scan '
                  'takes 6 seconds within 420 m. Outrun the patrol for 18 seconds, or get 950 m away, and you lose only 2 '
                  'standing. A Smuggler\'s Hold (utility, 900 credits) hides 10 units from the scan.'),
            ('table', ['If the scan finds goods', 'What happens'], [
                ('Hand them over', 'You lose them, pay half their value and lose 4 standing.'),
                ('Offer a bribe', 'Works half the time, more often with good standing. If not, you pay the bribe and the fine.'),
                ('Break away', 'You keep everything, lose 8 standing and are wanted. The patrol attacks.'),
            ], [1.2, 3.4]),
            ('note', 'You cannot dock during an inspection. If you lose your ship, the contraband is gone.')),

        chapter('Beyond the chart', 'The Ashfall',
            ('p', 'Five more systems lie beyond Silent Halo. Beat any warlord, dock at a station and open Travel &gt; '
                  'Uncharted to start <b>The Last Lantern</b>, the story that finds the way in. Track objective shows each '
                  'step in flight. If a fight goes badly, leave and start it again.'),
            ('p', '<b>Gravity wells</b> pull in ships, loot and hostiles within 360 m. Your engines are always stronger. '
                  'Shots bend near a well, and the dark middle does 16 damage a second. Orange rings mark them on the map.'),
            ('image', 'ashfall', 'An Ashen Anchor drags you towards it beside a gravity well.', 290),
            ('table', ['The Ashen', 'What to do'], [
                ('Raker', 'A fast flanker. Keep turning.'),
                ('Anchor', 'Its tether drags you in. Get 390 m away or destroy it first.'),
                ('The Stoker', 'Throws wells: a ring, a pull, then a burst. Be 130 m from the middle by then.'),
            ], [1, 3.6]),
            ('p', '<b>The ending:</b> light the star for 1,500 credits, +15 standing with every faction and the Captured '
                  'Star rig, or sell the furnace for 5,000 credits.'),
            ('note', 'Sector travel and the route planner show one region at a time. Use the Frontier and Ashfall buttons; '
                     'the number keys follow.')),

        chapter('Take it alive', 'Boarding',
            ('p', 'Shoot a hostile\'s shields down and its hull to 45% or less, get within 340 m and press Interact to disable '
                  'it. This takes 25 energy. It counts as destroyed for contracts, score and bounties, but drops nothing yet. '
                  'Bosses and faction ships cannot be disabled.'),
            ('p', 'It explodes 32 seconds later. Fly within 170 m, press Interact and choose a job. Do as many as time allows.'),
            ('table', ['Job', 'Time', 'What you get'], [
                ('Empty the hold', '7 s', 'Its loot, more than it would have dropped. Raiders sometimes carry contraband.'),
                ('Copy the computer', '6 s', 'Research data, and the place of a site or system you have not found.'),
                ('Capture the crew', '9 s', '2-4 captives from raiders and cultists. Your ship holds 6.'),
            ], [1.3, .6, 3.2]),
            ('image', 'boarding', 'Working aboard a disabled gunship. Stay inside the ring.', 290),
            ('p', '<b>Captives:</b> any station you dock at pays 40-100 credits for each, by the difficulty of the system where '
                  'you caught them. They escape if you lose your ship. The Boarding Bay (utility, 1,100 credits) makes jobs '
                  '60% faster and holds 6 more.'),
            ('note', 'Finish the other hostiles first: they keep shooting while you work. Be 230 m away when it explodes. It '
                     'leaves its usual wreck.')),

        chapter('A base of your own', 'Your outpost',
            ('p', 'Build one outpost in a system without a station. Bring 4,000 credits, 80 ore and 60 scrap, then open '
                  'Travel &gt; Outpost &gt; Build outpost here. Fly up to it and press Interact to store materials, repair '
                  'with scrap and save. It also shelters you from radiation.'),
            ('image', 'outpost', 'An outpost with three turrets under attack. The bar above it is its hull.', 330),
            ('table', ['Module', 'Each level (three at most)', 'Level 1 cost'], [
                ('Storage', 'Holds 400, 800, then 1,600 units; 200 without it.', '800 credits, 30 scrap'),
                ('Refinery', 'Every jump, 10 stored ore become 6 parts of your choice.', '1,500 credits, 40 ore, 8 engine parts'),
                ('Turrets', 'One more turret, firing within 900 m.', '1,200 credits, 30 scrap, 8 weapon parts'),
                ('Plating', '+400 hull; 800 without it.', '1,000 credits, 40 ore, 8 shield parts'),
            ], [1, 2.6, 2.2]),
            ('p', 'Level 2 costs twice as much and level 3 three times as much. Raiders head for the outpost about every 9-13 '
                  'jumps, and you have 3 jumps to get there. If you do not, turrets hold them off 35%, 60% or 80% of the time '
                  'by level. A lost raid costs half its hull and a fifth of its stock.'),
            ('note', 'At zero hull it goes offline until you repair it with scrap. It is never destroyed and keeps its modules.')),

        chapter('Know what you are fighting', 'Specialist hostiles',
            ('p', 'Each hostile family has a specialist. They fly with ordinary ships beyond the starting systems, and drop '
                  'two extra pieces of loot. The first time you meet one, a message tells you how to deal with it.'),
            ('image', 'specialists', 'A Repair Tender mends a damaged drone. The beam\'s dots move towards the ship that gains.', 330),
            ('table', ['Ship', 'What it does', 'What to do'], [
                ('Raider Stalker', 'Cloaks for 5.5 seconds between attacks, off your maps and impossible to target.', 'Scan, or hit it, to break the cloak.'),
                ('Repair Tender', 'Repairs the most damaged ship within 420 m, but not bosses.', 'Destroy it first.'),
                ('Cult Siphoner', 'Within 380 m, drains your energy down to 35% and feeds its shields.', 'Break away, or use the kinetic cannon.'),
                ('Sentinel Aegis', 'A front shield stops 60% of every shot. It turns slowly.', 'Get round behind it.'),
            ], [1.2, 2.6, 2]),
            ('note', 'A cloaked stalker is a faint shimmer. In an asteroid belt it hides behind rocks. If you had it selected, it '
                     'is selected again when it appears.')),

        chapter('Dangerous company', 'Elite hostiles',
            ('p', 'Outside the starting systems (difficulty 2 and up), a hostile can arrive as an elite: about 5% of '
                  'them at difficulty 2, rising by 2.5% per difficulty step. Only one elite is alive in a system at a '
                  'time; bosses, summoned ships and offensive waves are never elite.'),
            ('p', 'An elite has half as much hull and shield again as its kind, a trait in its name, and three times the '
                  'score. It is announced when it appears, flies with a gold ring and its name over it, and shows as '
                  'Elite on the contacts list and target panel.'),
            ('table', ['Trait', 'Effect'], [(name, text) for name, text in ELITE_TRAITS.values()], [1.2, 3.4]),
            ('p', 'Destroying one pays a bounty of 120 + 80 per difficulty credits and 2 or more research data, and '
                  'drops two extra pieces of loot. It counts as an ordinary kill for missions and as an elite in your '
                  'campaign statistics.'),
            ('note', 'Keep your distance when a Volatile elite is nearly destroyed, and keep firing on a Regenerating '
                     'one: it only repairs after a few seconds without a hit.')),

        chapter('Scan before you engage', 'Read a site with scan intel',
            ('image', 'intel', 'A scanned distress signal: the notification, the target panel and the label under the '
                               'site all show the intel. This one is a pirate lure.'),
            ('p', 'Every encounter site (wrecks, caches, signals, ambush beacons, drone complexes, shrines, anomalies, '
                  'ruins, defense grids and strongholds) holds a fixed encounter. Pulse <b>Q</b> with the site in range '
                  'and the scanner reads it. The target panel, the map target panel and Nav (J) then show a line like:'),
            ('code', d['intel_example']),
            ('table', ['Site', 'What scan intel tells you'], [
                ('Distress Signal', '<i>pirate lure</i> with the raiders waiting, or <i>genuine distress call, survivors '
                 'aboard</i>: credits and research, no fight.'),
                ('Smuggler Cache', '<i>rigged: raiders warp in</i> with their number, or <i>unguarded</i>.'),
                ('Every other site', 'The hostiles that will appear; at a stronghold the boss is listed first, then its escorts.'),
                ('Contract sites', 'Tagged <i>contract target</i> when an active mission names that site type here.'),
                ('Not yet scanned', '<i>Scan for intel</i>. In flight the label under a site shows a short form: '
                 '<i>Threat 3 | Intel: pirate lure, 7 hostiles</i>.'),
            ], [1.2, 3.4]),
            ('p', 'Intel is never wrong. The encounter is fixed per site whether or not you scan it, and reloading a '
                  'save does not reroll a lure or a trap. The odds across the sector are unchanged. Use it to decide: '
                  'skip a lure in a fragile explorer, bring the gunship back for a drone complex, or go straight in for '
                  'a genuine rescue.'),
            ('note', 'Scan intel is saved with each site and stays when you travel. Discovery sites, survey sites, '
                     'resource sites and the Silent Forge relay keep their own scanning rules and show their own status.')),

        chapter('Resource extraction', 'Mining and salvage operations',
            ('steps', [
                ('Fit a tool at a station.', 'A Mining Laser mines ore. A Salvage Cutter, Salvage Drone, or Prospector '
                 'Recovery Array processes wrecks. Both activities use utility slots.'),
                ('Select a resource.', 'Use J &gt; Resources or right-click an asteroid/wreck. Approach and slow below '
                 '70 m/s. Q reveals known-in-range resource nodes reliably.'),
                ('Start with F.', 'If nothing suitable is selected, F attempts a nearby known unfinished resource within '
                 "350 m. The tool's own shorter range still applies. E can also toggle a nearby resource.")]),
            ('table', ['Tool', 'Base cycle', 'Energy', 'Range'], [
                ('Mining Laser', '4 ore / 4 s', 6, '240 m'), ('Strip Miner', '6 ore / 3 s', 12, '280 m'),
                ('Salvage Cutter', '3 units / 4 s', 5, '220 m'), ('Salvage Drone', '4 units / 3 s', 6, '300 m'),
                ('Prospector Recovery Array', '5 units / 2.5 s', 6, '350 m'),
            ], [2, 1.5, 0.8, 0.8]),
            ('p', 'Cyan beams indicate mining; amber beams indicate salvage. The panel shows state, time remaining, '
                  'next yield, stock left, range, free space, last recovery, and run total. Near 90% cargo a warning '
                  'appears; a full hold stops extraction.'),
            ('p', 'Firing, damage, excessive speed, range loss, low energy, docking, or travel can stop extraction. '
                  'Menus and the map pause it. Partial progress remains on the site, but you must restart after '
                  'loading. The panel explains a blocked operation.'),
            ('note', 'Only the best fitted tool for the activity runs. Hull and rig bonuses shorten cycles; they do not '
                     'multiply deposit stock. Energy is consumed continuously during tool operation while normal '
                     'recharge continues. A partial final yield leaves anything that does not fit in space.')),

        chapter('Make longer trips', 'Cargo, station prices, and hangars',
            ('p', 'Materials stack by type. Ore, scrap, and equipment parts each use one cargo unit. Research data, '
                  'alien fragments, blueprints, and discovery samples do not consume ordinary hold space.'),
            ('p', "Each station pays its own price. The sponsoring faction sets what is in demand, and remote "
                  '(higher-difficulty) stations pay a little more. Prices are fixed per station, so you can plan '
                  'trade runs. Each cell shows what the station pays, then what it charges when it sells that good '
                  '(it does not sell goods it is short of). <b>+</b> marks high demand, '
                  '<font color="#8a4b2a">-</font> low demand:'),
            ('table', ['Station', 'Ore', 'Scrap', 'Weapon parts', 'Engine parts', 'Shield parts'], price_rows,
             [1.9, .7, .7, 1, 1, 1]),
            ('small', f"Base prices: ore {base['ore']}, scrap {base['scrap']}, weapon parts {base['weapon_parts']}, "
                      f"engine parts {base['engine_parts']}, shield parts {base['shield_parts']} credits. Stations you "
                      'have not charted still appear here; their prices apply once you dock.'),
            ('image', 'cargo', 'Buy goods at Vesper-9: price, stock, and the best price a station you have charted pays.', 250),
            ('p', '<b>Buy goods</b> (Cargo exchange tab): Buy 10 or Buy max (confirmed). Purchases go into your hold. '
                  'A station charges about 20% more than it pays, so buying and selling at one station always loses; '
                  'the profit is in hauling to a station that needs the goods, or in a haulage contract. Each station '
                  'stocks up to 60 ore, 50 scrap and 12 of each part (half again for goods it has spare), and an '
                  'emptied shelf refills over four jumps. Reputation discounts apply.'),
            ('p', '<b>Cargo exchange [6]</b>: Sell 10 or Sell all (confirmed; mission reserves protected). '
                  '<b>Hangar [7]</b>: Store / Take 1, 10, or All; storage is free and local to each station. '
                  '<b>Trade run:</b> the route planner shows what your cargo would fetch at each station stop after '
                  'fuel; haulage contracts pay by the destination price. More hold: a cargo hull, Expanded Cargo Hold '
                  '(+100), Advanced Cargo Frames (+180), or an Expanded Cargo Rig (+180, slower).')),

        chapter('Keep objective materials safe', 'Mission cargo protection',
            ('p', 'Protection follows the active Silent Forge material objective. It prevents ordinary sales, research, '
                  'supply deliveries, haulage hand-ins, the recovery scrap penalty and your wreck from consuming '
                  'reserved quantities. It does not replace the required mining or salvage proof.'),
            ('table', ['Active objective', 'Reserved amount'], [
                ('Feed the forge', 'Up to 20 ore.'), ('The broken relay', 'Up to 8 scrap and 4 engine parts.'),
            ], [2, 3]),
            ('p', 'The game reserves home-station hangar stock first, then ship cargo, then stock at other stations. It '
                  'never reserves more than the current objective requires. Future objective materials are not '
                  'protected early; keep any extras you expect to need.'),
            ('p', 'Transferring, gathering, selling, and advancing the objective recalculate the reserve immediately. A '
                  "successful hand-in releases that objective's protection. Materials stored remotely may be protected "
                  'but still need to be brought home for delivery.'),
            ('p', '<b>Handing in:</b> dock at the Vesper-9 home station and open O. The hand-in combines ship stock '
                  'with home-hangar stock, including its reserved quantities. Mining at SF-01 and fully stripping '
                  'SF-02 remain required even if you already own equivalent materials.'),
            ('p', '<b>Intentional override:</b> Cargo exchange &gt; Sell reserved lets you explicitly sell protected '
                  'stock after reviewing the quantity and price. Cancelling makes no change. This does not switch '
                  'protection off for future stock.'),
            ('note', 'If you sold mission materials, the extraction proof remains recorded. Gather replacement ore, '
                     'scrap, or engine parts from other sources, bring them home, and submit the hand-in. The journal '
                     'shows what is missing. The recovered final archive occupies mission storage and survives ship loss.')),

        chapter('Equipment and saved loadouts', 'Fit your ship deliberately',
            ('image', 'equipment', 'Actual Equipment bay. Select a slot, preview an item, inspect the result, then commit.'),
            ('p', 'Every hull has one engine, one shield, and three weapon hardpoints. Utility and rig counts vary by '
                  'hull. All installed weapons use power and CPU even though only the selected weapon fires. Duplicate '
                  'utilities or rigs are blocked.'),
            ('p', '<b>Buy and fit</b> pays for an unowned item and installs it. <b>Apply fitting</b> installs owned '
                  'gear without repurchasing it. Replaced gear remains owned. Empty slot removes a utility or rig. The '
                  'preview shows budget usage, changed stats, and blockers.'),
            ('p', 'A fit is blocked if it exceeds power/CPU, uses unavailable slots, lacks an unlock, or reduces '
                  'capacity below your cargo load. Offload cargo, remove extra slots, or choose support rigs before '
                  'changing hulls. Reactor and processor rigs solve different limits.'),
            ('p', '<b>Saved loadouts</b> stores three custom arrangements per owned hull: Combat, Exploration, and '
                  'Salvage. Store your current fit, then apply it free while docked. Overwrites ask for confirmation. '
                  'Presets recheck ownership, budget, and cargo.'),
            ('note', 'These custom presets are separate from Specialist builds. Save a customized fitting before '
                     'assembling a recipe; a build does not automatically preserve the arrangement it replaces. Neither '
                     'refitting nor changing hulls repairs the ship.')),

        chapter('Base hull statistics', f'Compare all {len(hulls)} hulls',
            ('p', 'These are bare-hull values before equipment, research, or faction price adjustments. Speed is in '
                  'm/s; cargo is in material units. The shipyard compares your current fitted ship with the proposed ship.'),
            ('table', ['Hull', 'Credits', 'Hull / shield / energy', 'Speed', 'Cargo'], hull_rows, [2, 0.8, 1.6, 0.7, 0.7]),
            ('p', 'Select a hull to preview it, then use Buy / board hull to commit. Owned hulls can be boarded free. '
                  'Your currently fitted equipment transfers only when the resulting fit is legal. Remove unavailable '
                  'utility or rig slots and offload excess cargo first.'),
            ('table', ['Role choice', 'Practical recommendation'], [
                ('Starting out', 'Rustwing is flexible and can complete Silent Forge.'),
                ('Exploration', 'Horizon offers a balanced expedition platform; Kestrel emphasizes scan range and speed.'),
                ('Industry', 'Prospector specializes in mining; Magpie specializes in salvage; Mule is a cheaper large-hold option.'),
                ('Combat', 'Viper favors energy skirmishing; Bulwark and Bastion favor kinetic guns; Shrike favors missiles.'),
                ('Stealth and support', 'Umbra hides, jams and strikes first; Hive sends drones; Paragon strengthens a wing.'),
            ], [1, 3.5]),
            ('small', 'A more expensive hull is not automatically better for every job. Industrial specialists trade '
                      'weapon damage for throughput, while heavily armored ships give up pursuit speed.')),

        chapter('Specialization reference', 'Hull roles and fitting budgets',
            ('table', ['Hull', 'Role bonus / tradeoff', 'Power / CPU', 'Utility / rig'], role_rows, [1.7, 2.6, 0.9, 0.8]),
            ('p', 'Utilities and rigs are additional to the engine, shield, and three weapon slots. An Auxiliary Reactor '
                  'adds power; a Co-Processor adds CPU. Their own fitting costs and penalties still apply.'),
            ('p', 'Energy weapons are pulse laser, plasma, and void; kinetic weapons are cannon and railgun. Missile '
                  'bonuses apply to the Missile Rack. Missile speed affects the lead predictor, but missiles remain unguided.'),
            ('note', 'Mining and salvage rate bonuses reduce time per cycle. A Prospector (+50%) with Mining Focus '
                     '(+25%) has a 1.5 x 1.25 = 1.875 rate multiplier. A 3-second Strip Miner cycle becomes 1.6 '
                     'seconds, before interruptions.')),

        chapter('Hull artwork', 'Recognize your ship at a glance',
            ('p', 'Each player hull has unique artwork. Use shape as well as color: the mining barge has broad '
                  'industrial booms, the recovery tug has grapple arms, scouts are slim, and heavy combat hulls are '
                  'wider and armored.'),
            ('hulls',),
            ('small', 'Artwork is shown from the source sprites. Flight orientation follows your aim; shots leave the '
                      'nose. In flight your engines also show a glowing plume and a short exhaust trail.')),

        chapter('The story so far', "Captain's log",
            ('p', 'The game keeps a diary of your campaign. Open it from Pause, or with the button at the top of the '
                  'exploration journal. Every entry has the time into the campaign and the system you were in.'),
            ('image', 'log', "A captain's log, newest entry first.", 290),
            ('table', ['Kind', 'What is written down'], [
                ('Travel', 'Your first visit to each system.'),
                ('Battles', 'Bosses defeated, ships lost and to what, offensives you joined and raids on your outpost.'),
                ('Stories', 'Every step and ending of the stories you follow.'),
                ('Ship', 'New hulls, research, wingmen, your outpost and special equipment.'),
                ('Milestones', 'Achievements, pilot levels, challenge results and round numbers of kills, contracts and more.'),
            ], [1, 3.6]),
            ('p', 'It holds 500 entries; the first always stays. New Game+ starts a new log. A campaign from an older '
                  'version starts its log when you first load it.')),

        chapter('Make it yours', 'Paint shop',
            ('p', 'Dock and open Shipyard &gt; Paint shop. Paint is free and changes nothing but looks. Every ship you own '
                  'keeps its own finish, and your paint comes along into New Game+.'),
            ('image', 'paint', 'A Viper Interceptor in black with orange arrows.', 290),
            ('table', ['Part', 'Choices'], [
                ('Hull', 'The factory finish or 11 colors.'),
                ('Marking', 'Stripes, wings, nose, bands or arrows, in any of the 11 colors.'),
                ('Engine', '9 colors for the flame, its glow and the trail.'),
                ('Trail', 'Normal, long, twin or sparks.'),
            ], [1, 3.6]),
            ('p', '<b>Use on every ship I own</b> copies a finish to the rest of your fleet. <b>Factory finish</b> brings '
                  'back the original. Wingmen and other ships are not repainted.')),

        chapter('Complete fits to preview', 'Specialist builds',
            ('p', 'Open Shipyard &gt; Specialist builds, or reach it from Saved loadouts. Role and stats compares the '
                  'result; Equipment and cost lists every included item, ownership, missing unlocks, and the total invoice.'),
            ('table', ['Build', 'Hull', 'Purpose'], [(b['name'], hulls[b['hull']]['name'], b['purpose']) for b in BUILDS], [1.2, 1.5, 2.8]),
            ('p', 'Assemble build buys missing purchasable gear and changes the complete fit in one transaction. Any '
                  'blocker cancels the whole operation. Owned gear is reused; it is not repurchased. The invoice '
                  'reflects local reputation prices.'),
            ('note', 'On a fresh campaign Frontier Starter costs 120 credits. Deep Survey requires its earned discovery '
                     'equipment; Rail Siege requires the Railgun. Builds do not grant research, fabricate discovery '
                     'gear, repair, or start extraction. Refit Silent Forge mission equipment if a recipe replaced it.')),

        chapter('Equipment catalog', 'Engines and shield equipment',
            ('p', 'Listed prices are base purchase prices. Research unlocks do not automatically buy modules. Owned '
                  'equipment is free to refit. Boost requires a compatible engine; the starting Ion Thruster does not provide it.'),
            ('table', ['Engine', 'Acquisition', 'Power / CPU', 'Effect'], module_rows('engine'), [1.6, 1.4, 0.8, 2]),
            ('p', 'Researching Efficient Thrusters also adds a permanent 5% base-speed bonus. The fitted Efficient '
                  'Thruster adds its own 12% engine bonus. Engine speed changes combine with hull speed and rig penalties.'),
            ('table', ['Shield', 'Acquisition', 'Power / CPU', 'Effect'], module_rows('shield'), [1.6, 1.4, 0.8, 2]),
            ('p', '<b>Special rewards:</b> Echo-Stabilized Drive and Living-Lattice Shield come from discovery '
                  'fabrication. Forge Relay Shield comes from Silent Forge. Their requirements and costs are covered in '
                  'those chapters.'),
            ('note', 'A shield capacity upgrade increases the maximum; it does not refill the new space just because '
                     'you fit it. Compare capacity and recharge together, then service the ship before a difficult fight.')),

        chapter('Equipment catalog', 'Utility equipment',
            ('table', ['Utility', 'Acquisition', 'Power / CPU', 'Effect'], module_rows('utility'), [1.6, 1.3, 0.8, 2.2]),
            ('p', '<b>Discovery utilities:</b> Cartographer Survey Array and Prospector Recovery Array. <b>Faction '
                  'utilities:</b> Union Guard Matrix, Helix Survey Analyzer, and Belt Reclaimer Controller. Earn, '
                  'claim/fabricate, then fit them; they are not ordinary research purchases.'),
            ('note', 'Capacitor Support trades shield recharge for energy recovery. Shield Support makes the opposite '
                     'trade. Faster extraction and energy-hungry weapons benefit from sustained recharge, not just a '
                     'larger energy maximum. A salvage tool is also how you recover your own wreck after ship loss.')),

        chapter('Equipment catalog', 'Rigs and their tradeoffs',
            ('table', ['Rig', 'Credits', 'Power / CPU', 'Effect'], rig_rows, [1.6, 0.7, 0.8, 2.6]),
            ('p', f'Rig prices are base prices; these {len(rig_rows)} are ordinary purchasable rigs. The Breach Coupler '
                  'is a separate Silent Forge reward. Identical rigs cannot be doubled.'),
            ('small', 'Speed penalties add before reducing engine/research-adjusted speed. General equipment damage '
                      'bonuses add; hull and weapon-family modifiers then multiply. Recharge cannot fall below zero. '
                      'Use the preview for the final ship rather than adding catalog percentages by eye.')),

        chapter('Permanent progression', 'Research reference 1',
            ('p', 'Dock and open Research [1]. Spend the displayed materials once for a permanent campaign unlock. The '
                  'lab uses unreserved ship stock first, then local hangar stock. Remote storage and Silent Forge '
                  'reserves are excluded.'),
            ('table', ['Research', 'Material cost', 'Result'], research_rows[:half], [1.6, 1.7, 1.7]),
            ('note', 'Weapon research for Plasma, Railgun, and Void Lance adds the weapon to owned inventory. Fit it in a '
                     'weapon slot afterward. Engine, shield, and utility research generally unlocks a separate credit purchase.')),

        chapter('Permanent progression', 'Research reference 2',
            ('table', ['Research', 'Material cost', 'Result'], research_rows[half:], [1.6, 1.7, 1.7]),
            ('note', 'Missile Guidance improves missile damage and speed; it does not make missiles home onto targets. '
                     'Expanded Cargo and Advanced Cargo apply across hulls. Choose upgrades for your current activity '
                     'instead of spending mission materials or travel money indiscriminately.')),

        chapter('Combat basics', 'Weapons and aiming',
            ('table', ['Weapon', 'Damage', 'Delay', 'Energy', 'Range', 'Power / CPU'], weapon_rows, [1.7, .7, .7, .7, .8, .9]),
            ('p', 'These are unmodified player-weapon values. Research, hull roles, and fittings change actual shots. '
                  'The starter owns Pulse Laser, Kinetic Cannon, and Missile Rack. Advanced weapons come from research '
                  'or boss/story rewards.'),
            ('p', '<b>Aim manually:</b> point the mouse ahead of a moving hostile. T selects the nearest detected '
                  'enemy; Y cycles by distance; U clears it. The target panel displays health, range, and firing readiness.'),
            ('p', '<b>Use the green lead marker:</b> it accounts for projectile speed and inherited ship velocity, but '
                  'assumes the target keeps its current velocity. Acceleration and turns can still make you miss. No '
                  'marker appears when a valid intercept cannot be reached before the shot expires.'),
            ('p', '<b>Aim assist - L:</b> when a valid hostile lead exists, the ship aims at it. You still move and '
                  'fire. Otherwise aiming returns to the mouse. It is off by default and remembered separately from '
                  'campaign saves.'),
            ('note', 'Missiles are unguided projectiles. Do not confuse a selected contact with a valid firing solution. '
                     'Approach, Orbit, and Keep at range handle movement; they do not shoot, boost, or guarantee that '
                     'enemy fire will miss.')),

        chapter('Tactics and recovery', 'Survive combat and ship loss',
            ('p', '<b>Before a fight:</b> scan the site, repair, check energy recovery, select a weapon, and keep a '
                  'return route in mind. Save before activating a boss. Avoid opening several encounters at once, '
                  'particularly in a slow industrial hull.'),
            ('p', '<b>During a fight:</b> change direction often: on Standard hostiles aim half way ahead of a ship '
                  'flying straight, and on Hard fully ahead (on Relaxed they fire where you are). Watch charged attacks, and focus dangerous '
                  'reinforcements or summoners. Normal hostiles disengage outside 1,100 m; bosses use 1,400 m. '
                  'Reinforcement calls have delays and a live-encounter cap.'),
            ('table', ['State', 'What happens'], [
                ('Hull reaches zero', 'Hull stays at zero. Flight, weapons, and extraction stop; a 2.5-second emergency-recovery countdown begins.'),
                ('Emergency recovery', 'The ship returns to the current system station/beacon entry point, restored. A recovery fee of 60 + 20 x system difficulty credits (half on Relaxed, +50% on Hard) and up to 10 surplus scrap pay for it; never more than you have.'),
                ('Your wreck', 'Half of your remaining unreserved trade cargo (ore, scrap, ship parts) stays where you were destroyed, marked by a waypoint: a quarter on Relaxed, three quarters on Hard.'),
                ('What is retained', 'The rest of that cargo, mission reserves, research data, fragments, samples, credits after the fee, equipment, unlocks, and station stock.'),
                ('Recovery shield', 'Five seconds of protection; incoming projectiles and nearby mines are cleared. Use the time to dock or move.'),
                ('Saving and pausing', 'Esc pauses the countdown. Recovery state and wrecks are saved and loaded.'),
            ], [1.2, 3.6]),
            ('image', 'wreck', 'Your wreck and ore pod glow cyan near where the ship was lost. Selecting one shows what '
                               'it holds and whether a fitted tool can recover it.', 360),
            ('note', 'Fly back with a <b>salvage tool</b> for the wreck and a <b>mining tool</b> for the ore pod, then '
                     'extract with F as usual. Materials with fewer than 2 units to leave behind stay aboard; each '
                     'material is capped at 1,000 units. Wrecks stay in that system until you strip them.')),

        chapter('Make your guns your own', 'Weapon upgrades',
            ('p', 'Open <b>Weapon upgrades [U]</b> at a station to raise a weapon you own from Mk I to Mk V. Each mark '
                  'adds 5% of its base damage. A Mk V weapon can then take one specialty.'),
            ('image', 'upgrades', 'Pick a weapon on the left. Squares show its mark; the green numbers show what the next '
                                  'mark brings.', 330),
            ('table', ['Mark', 'Price for a common weapon'], [
                (MARKS[mark], ', '.join(f"{n:,} {k.replace('_', ' ')}" for k, n in cost.items())) for mark, cost in MARK_COSTS.items()
            ] + [('Specialty', ', '.join(f"{n:,} {k.replace('_', ' ')}" for k, n in SPECIALTY_COST.items()))], [1, 3.6]),
            ('table', ['Specialty', 'Effect'], [(name, effect) for name, effect, _, _ in SPECIALTIES.values()], [1.5, 3]),
            ('p', 'Rarer weapons cost up to 80% more credits, and good standing with the station lowers the price. '
                  'Replacing a specialty costs the full price again. Upgrades work on every hull, but New Game+ starts '
                  'with new weapons.')),

        chapter('Grow as a pilot', 'Pilot skills',
            ('p', 'You earn experience (XP) as you play. Each pilot level needs 250 XP more than the last, and every '
                  'level after the first gives a skill point, up to level 25. Open Pilot [P] at a station, or Pause '
                  '&gt; Pilot skills anywhere, to spend points; Pilot [P] is highlighted while you have points to spend.'),
            ('table', ['Activity', 'XP'], [
                ('Destroy a hostile / elite / boss', '12 / +40 / +150'),
                ('Save a ship from an ambush', '25'),
                ('Claim a contract (escort, rush or strike)', '50 (+30)'),
                ('Win a battle for a station', str(BATTLE_XP)),
                ('Record a discovery', str(DISCOVERY_XP)),
                ('Jump to another system', '4'),
                ('Mine or salvage / sell cargo', '1 for every 2 units / 2 for every 5 units'),
            ], [3, 1.6]),
            ('table', ['Skill', 'Each rank (3 ranks)'], [(name, effect) for name, effect, _ in SKILLS.values()], [1.5, 3]),
            ('p', 'Skills belong to the pilot: they apply to every hull you fly, show in fitting previews and carry '
                  'into New Game+. At a station, Retrain refunds every rank for 150 credits a rank.'),
            ('note', 'In the economy simulation, an hour of contract work reaches about level 7, bounty hunting level '
                     '5, trading level 4 and mining level 3. Training every skill to rank 3 takes 24 points.')),

        chapter('Goals beyond the first flight', 'Contracts and major bosses',
            ('image', 'contracts', 'The mission board: station contracts above the standing missions.', 380),
            ('p', 'Open <b>Mission board [3]</b>. Each station posts five <b>contracts</b> above its standing missions, '
                  'built from what the sector really holds: a <b>bounty</b> on hostiles flying in a nearby system, a '
                  '<b>survey</b> of a site that exists there (or one an uncharted system can contain), a '
                  '<b>haulage</b> run of ore, scrap or parts to another station that is short of them (never goods '
                  'it sells), one <b>special contract</b> (next chapter), and one more of the kind its faction favors.'),
            ('p', 'Rewards include the round-trip fuel. Offers refresh after three jumps; accepted contracts stay at the '
                  'top of every board until claimed. You can hold four open contracts at once. Haulage is handed in at '
                  'the destination from your hold plus its hangar and never takes Silent Forge reserves; bounties and '
                  'surveys can be claimed at any station. Abandoning costs 5 sponsor standing.'),
            ('table', ['Boss', 'Progression reward', 'Trophy (Mk I first defeat, Mk II second)'], [
                ('Grim Voss, Clan Reaver', 'Owned Railgun prototype.', 'Reaver Fire Control (utility): +20/30% kinetic, +15/25% missile damage.'),
                ('Excavator Prime', 'Salvage Drone research unlock.', 'Excavator Drive Core (engine): +15/22% speed, +6/9 energy/s, +20/30% mining and salvage.'),
                ('The Hollow Prophet', 'Phase Shield research unlock.', 'Hollow Veil (shield): +110/150 shield, +10/14 shield/s, +10/15% energy damage.'),
                ('Warden of Axiom', 'Void Lance research and owned weapon. Opens The Last Watch.', 'Axiom Lattice (rig): +110/160 hull, +10/16% damage, -4% speed.'),
                ('The Stoker', 'The Last Lantern story progress.', 'Stoker\'s Ballast (utility): immune to gravity wells and tethers, -12/18% shot energy.'),
                ('Forge Warden', 'Silent Forge story progress.', 'None; return home for the final contract reward.'),
                ('The Hush', 'Long Echo story progress.', 'None; the ending you choose at home decides the reward.'),
                ('The Witness', 'The Last Watch: the decision about the gate.', 'None; the decision brings the reward.'),
            ], [1.3, 1.5, 2.6]),
            ('p', 'Trophies are free to fit and marked <b>Boss trophy</b> in the equipment bay. Later defeats pay a '
                  '400-credit bounty. Bosses return as <b>warlords</b>: an Overrun system can be taken over by its '
                  "faction's boss (see A living sector)."),
            ('small', 'Harder systems can contain hidden boss sites. Scan them: intel lists the boss and its escorts. '
                      'Campaign goals: finish Silent Forge, recover discovery chains, earn the exploration modules, try '
                      'specialist builds, reach faction ranks, and defeat major bosses, in any order. The story '
                      'walkthrough begins on the next page.')),

        chapter('Higher stakes', 'Escorts, rush deliveries, and strikes',
            ('image', 'escort', 'An escort under way: the freighter, the first ambush, and the tracked objective with '
                                'its progress and hull.', 300),
            ('table', ['Contract', 'What it asks', 'How it fails'], [
                ('Escort', 'A freighter waits beside the station. Undock and fly within 350 m to set off, then stay '
                 'within 900 m while it flies about 2,600 m to the outer lane. Two ambushes strike on the way; '
                 'hostiles go after the freighter when it is closer to them than you are.',
                 'The freighter is destroyed, or you jump away or lose your ship while it is under way.'),
                ('Rush delivery', 'Haulage with a deadline: hand in the goods at the destination within the stated '
                 'number of jumps after accepting. Pays about 2.2 times the destination price.',
                 'One jump past the deadline.'),
                ('Strike', 'Destroy a number of a named hostile in a nearby system within 2:30 plus 25 seconds per '
                 'ship. The clock starts on arrival and only runs while you are in that system.',
                 'The clock runs out.'),
            ], [1, 2.6, 1.6]),
            ('p', 'Special contracts pay more than ordinary ones. The board and the tracked-objective panel show the '
                  'jumps or time left, and the freighter\'s progress and hull. A failed contract is withdrawn and costs '
                  '5 standing with its sponsor, the same as abandoning it.'),
            ('note', '<b>Escort tips:</b> a freighter that has not set off waits for you, so dock, repair and refit '
                     'first. Fly slightly ahead of it to meet each ambush before the hostiles reach it. Buying goods '
                     'for a rush delivery at a station that has them spare is often quicker than mining them.')),

        chapter('Walkthrough - gameplay spoilers', 'Silent Forge: the industrial stages',
            ('p', 'This walkthrough reveals objectives and encounter mechanics. It avoids retelling the recovered story. '
                  'Begin at the Vesper-9 home station: Mission board &gt; Story contract: Operation Silent Forge, or O.'),
            ('steps', [
                ('Accept and fit the supplied tools.', 'Receive 100 credits, a Mining Laser, and a Salvage Cutter. In '
                 "Equipment bay put the miner and salvager in the Rustwing's two utility slots. You can replace the "
                 'Basic Scanner; baseline scanning still works.'),
                ('The lost survey.', 'Open O and Track objective. Find the home-system ship log, pulse Q, approach, '
                 'interact with E, and choose Recover. A log you already archived counts without paying its discovery '
                 'reward again.'),
                ('Feed the forge.', 'Track SF-01 ferrite deposit. Mine at least 20 ore from that named site, not a '
                 'random asteroid. Return home and deliver 20 ore through O. This consumes the ore and pays 120 credits.'),
                ('The broken relay.', 'Track SF-02 relay hulk and fully strip it. Return with 8 scrap and 4 engine '
                 'parts, combining ship and home-hangar stock if needed. Submit through O.'),
                ('Fit the breach kit.', 'Receive Forge Relay Shield, Breach Coupler, and 4 research data. Fit the shield '
                 'in its shield slot and the coupler in a rig slot. Open O at home and choose Service ship / continue.')]),
            ('p', 'Service restores hull, shields, and energy, pays 200 credits, and reveals the destination route. The '
                  'starter Rustwing can carry both extraction tools and the breach kit alongside the three starter weapons.'),
            ('table', ['Breach item', 'Effect', 'Power / CPU'], [
                ('Forge Relay Shield', '+55 shield capacity; +5 shield/s.', '18 / 12'),
                ('Breach Coupler', '+15% weapon damage; +15% shot energy.', '22 / 18'),
            ], [1.5, 2.5, 1]),
            ('note', 'The current material objective is protected, but future requirements are not reserved early. O '
                     'shows missing materials and proof. All acceptance, hand-ins, service, and final payment must occur '
                     'at the home station.')),

        chapter('Walkthrough - gameplay spoilers', 'Silent Forge: relay and Warden',
            ('steps', [
                ('Travel to Kharon Belt.', 'Use G near departure and confirm the route. Keep the Forge Relay Shield and '
                 'Breach Coupler fitted. Open O to track the Silent Forge relay.'),
                ('Scan and prepare.', 'Pulse Q near the relay and approach it. Scanning alone does not start the '
                 'encounter. Read the journal and make final repairs before choosing Deploy code / fight Warden.'),
                ('Fight the Warden.', 'Watch the purple charge and strafe during the telegraph. Below half hull it '
                 'attacks faster and deploys two mining drones once. Control distance, monitor energy, and keep '
                 'pressure on its regenerating shield when safe.'),
                ('Retreat if needed.', 'You may leave to repair and return. The encounter persists; leaving the system '
                 'freezes it. Saves retain boss damage, attack timers, and whether the one-time escort wave has spawned.'),
                ('Return the archive.', 'Victory awards 600 score, wreck and ordinary loot, and secures the archive in '
                 'mission storage. Travel back to Vesper-9, dock, open O, and submit it.')]),
            ('table', ['Final reward', 'What to do with it'], [
                ('900 credits', 'Fund travel, repairs, or a specialist hull/fit.'),
                ('12 research data', 'Spend in the lab, with other required materials.'),
                ('Owned Railgun', 'Fit it in a weapon slot at a station.'),
                ('+15 with all civilian factions', 'Check faction ranks and any newly available module claims.'),
                ('Retained breach kit', 'Keep or reuse the shield and coupler in future fittings.'),
            ], [1.6, 3]),
            ('note', 'The archive occupies no cargo space and survives ship loss. Final payment is awarded once. If a '
                     'specialist build removed your mission fittings before the relay stage, reinstall them from owned '
                     'gear rather than buying replacements.')),

        chapter('Walkthrough - gameplay spoilers', 'Operation Long Echo',
            ('p', 'Long Echo opens when Silent Forge is complete. O and the mission board then open it instead; the '
                  'Silent Forge record stays one button away. Accept it at the Vesper-9 home station for 300 credits.'),
            ('steps', [
                ('Follow the echo.', 'Scan a relay buoy in Kharon Belt, Ebon Reach and Delta Crown, in any order. Track '
                 'objective in the O journal marks the buoy once you are in its system.'),
                ('Build a receiver.', 'Bring 6 shield parts and 4 engine parts home. They are kept back from sales and '
                 'research while this step is active. Delivery pays 400 credits.'),
                ('Hold the array.', "In Mara's Wake, scan the array, approach it and choose Power up the array. Stay "
                 'inside the marked circle (450 m) for 60 seconds. Groups of hostiles arrive at the start and '
                 'after 20 and 40 seconds of listening. Leaving the circle pauses the count without losing it.'),
                ('Break the Hush.', 'In Silent Halo, scan the source, approach and engage. While any node stands, the '
                 'Hush takes a fifth of all damage: follow the beams and destroy the nodes first. At half hull it '
                 'rebuilds two nodes, once. You can retreat to repair; the fight stays as you left it.'),
                ('Decide.', 'Return to Vesper-9, open O and choose an ending. It cannot be changed later.')]),
            ('table', ['Ending', 'Reward'], [
                ('Open the channel', '1,000 credits, +15 standing with every faction, and the Echo Lens (utility): +65% '
                 'scan range, 30% shorter scan cooldown.'),
                ('Keep the core', '1,000 credits and the Quiet Core (rig): +7 shield and +7 energy a second.'),
                ('Sell the core', '4,000 credits.'),
            ], [1.2, 3.6]),
            ('note', 'Every ending also gives 300 pilot XP and the Long echo achievement. Expect a fight about as hard as '
                     'Grim Voss or the Hollow Prophet: repair, and consider bringing wingmen.')),

        chapter('Walkthrough - gameplay spoilers', 'The Last Watch',
            ('p', 'The end of the campaign. It opens when you have beaten the Warden of Axiom: press O, or use the button on the '
                  'Travel screen. You can keep flying afterwards.'),
            ('image', 'finale', 'The Witness marks a line of fire across the gate. Step out of it.', 265),
            ('steps', [
                ('Accept', 'at any station, then scan the Warden\'s seat in Axiom Gate.'),
                ('Build the lock.', 'Bring 12 shield parts, 10 engine parts and 4 alien fragments to any station.'),
                ('Hold the gate.', 'Three waves of Sentinels, then the Witness. It uses attacks learned from the warlords you '
                 'have beaten. If you leave or lose your ship, you start again at the wave you had reached.'),
                ('Decide', 'at any station what becomes of the gate. It cannot be changed later.')]),
            ('table', ['Who can help', 'What they need', 'What they do'], [
                ('Union, Helix, Belt', 'Standing +50, or +80 if you betrayed them. Not while they want you for robbery.',
                 'Union: two patrol ships. Helix: one, and full shields after every wave. Belt: one, and hull repairs. One '
                 'more if you finished their story on their side.'),
                ('The Tern', 'Long Echo finished, core not sold.', 'The Witness attacks less often.'),
                ('Lantern Rest', 'The Last Lantern finished, star given back.', 'The Witness has half its shield.'),
                ('Your outpost', 'Three module levels.', 'Your hull slowly mends.'),
                ('An old enemy', 'Three rematches won against one warlord.', 'Keeps half of the second wave busy.'),
            ], [1.1, 2.2, 2.6]),
            ('table', ['Decision', 'Reward'], [
                ('Lock it for good', '4,000 credits, +20 standing with every faction.'),
                ('Open the gate', '10,000 credits.'),
                ('Keep the watch', '2,000 credits, +10 standing, and the Witness\'s Eye (utility): +40% scan range, +10% weapon '
                 'damage, +6 energy a second.'),
            ], [1.2, 3.6]),
            ('note', 'You can go alone, but it is the hardest fight in the campaign. Two wingmen or two or three allies make '
                     'a big difference. An epilogue then tells what became of the people you met.')),

        chapter('Walkthrough - gameplay spoilers', 'Faction stories',
            ('p', 'Open station Faction reputation [8] &gt; Story. Accept each story at a station its faction runs, at Trusted '
                  'standing (20). The last two steps need Respected (50). Every step also gives 5 standing.'),
            ('image', 'story', 'Guarding the decoy hauler: its hull and the time left show in the objective panel.', 250),
            ('table', ['Story', 'Steps'], [
                ('The Quiet Convoy (Union)', 'Scan the wreck in Delta Crown. Deliver 6 engine parts and 20 scrap. Guard the decoy at '
                 'Axiom Gate. Destroy the Broker in Black-6.'),
                ('The Ninth Sample (Helix)', "Scan the survey ship in Riftward. Guard the field lab at Mara's Wake. Deliver 12 "
                 'research data and 6 shield parts. Destroy Sister Vael in Silent Halo.'),
                ('Deep Claim (Belt)', 'Deliver 30 ore and 6 weapon parts. Scan the relay in Kharon Belt. Destroy Old Number Four in '
                 'Helix Grave. Guard the drill rig in Kestrel Drift.'),
            ], [1.3, 3.6]),
            ('p', 'A defence lasts a minute, with attackers at the start and after 20 and 40 seconds. If the site is lost or you '
                  'leave the system, approach it to start again. A named ship keeps its damage if you retreat.'),
            ('table', ['Decision', 'Reward'], [
                ('Back the faction', '1,500 credits, +15 standing, +2 hold at its stations, and a module: Convoy Bulwark (+90 hull, '
                 '+45 shield), Sample Resonator (+14% energy damage, +5 energy/s) or Deep Claim Winch (+25% mining and salvage '
                 'rate, +90 cargo).'),
                ('Sell it out', '4,000 credits and +15 standing with a rival faction; 20 standing lost with this one.'),
            ], [1.3, 3.6])),

        chapter('Civilian reputation', 'Faction standing and rewards',
            ('p', 'Open station Faction reputation [8] or Pause &gt; Faction reputation. The three civilian groups run '
                  'station services. Hostile Raiders, Drones, Cult, and Sentinels are separate from these standings.'),
            ('table', ['Faction', 'Earn standing / founding stations'], [
                ('Frontier Union', 'Kill and Pirate Ambush Zone contracts: +10 on claim. Founding stations: Vesper-9, Riftward.'),
                ('Helix Research', 'Logs, research stations, signals: +4; other research/site contracts: +10. Founding stations: Kharon Belt, Helix Grave.'),
                ('Belt Cooperative', 'Rare deposits: +4; haulage, Drone Mining Complex, Abandoned Wreck or Asteroid Field contracts: +10. Founding stations: Delta Crown, Ardent Spur.'),
            ], [1.2, 3.6]),
            ('table', ['Standing', 'Rank', 'Station price effect'], [
                ('-100 to -20', 'Disfavored', '10% surcharge'), ('-19 to -1', 'Wary', '5% surcharge'),
                ('0 to 19', 'Neutral', 'Standard prices'), ('20 to 49', 'Trusted', '5% discount'),
                ('50 to 79', 'Respected', '10% discount; claim faction utility'), ('80 to 100', 'Allied', '15% discount'),
            ], [1.2, 1.2, 2.6]),
            ('p', "Discounts affect purchased hulls, purchased equipment, and repairs at that faction's stations, rounded "
                  'up to whole credits. Travel, cargo sales (apart from contested stations), research, fabrication, and mission credit rewards keep '
                  'their normal prices. All stations remain open at every rank.'),
            ('note', 'Helping one civilian faction does not lower another. Optional survey choices also grant the '
                     'standing shown on their cards. Abandoning an unfinished contract costs 5 with its sponsor. '
                     'Completing Silent Forge pays +15 to all three.')),

        chapter('Who runs each station', 'Faction territory',
            ('p', 'Each station is held by one civilian faction, and every system belongs to the territory of its '
                  'nearest station. Control is measured as a hold from 1 to 10; a faction founds each station at 6 '
                  'and a newly taken station starts at 4. The Travel sector list and system details show the owner '
                  'and hold, for example <b>Union 6/10</b>, in orange while contested.'),
            ('table', ['Event', 'Effect on the hold'], [
                ('Claim a contract for the owner', '+1 (+2 at Respected); up to 10.'),
                ('Claim a contract for a rival', '-1 (-2 at Respected). At 0 that rival takes the station over.'),
                ('Unrest in its territory', 'Every 4 jumps, by its worst system: -1 at Contested, -2 at Overrun. At 0 the '
                                            'rival you stand best with moves in and calms the whole territory.'),
            ], [1.8, 3.2]),
            ('table', ['Hold', 'Label', 'Effect'], [
                ('1 to 3', 'Contested', 'Stations buy cargo for 10% more.'),
                ('4 to 7', 'Steady', 'Normal prices.'), ('8 to 10', 'Firm', 'Normal prices.'),
            ], [1, 1.2, 2.8]),
            ('p', "The contract's sponsor decides which faction gains: the system where you did the work picks the "
                  "station. The owner sets the station's reputation discount and posts one extra contract of its own "
                  'kind: Union bounties, Helix surveys, Belt deliveries. Station terms and Faction reputation list '
                  'the stations each faction holds.'),
            ('note', 'Taking a station from a faction does not change your standing with it, and faction modules you '
                     'already claimed stay yours. Saves from v3.40 and earlier start with the founding layout.')),

        chapter('Battles for stations', 'Faction offensives',
            ('p', 'When a station becomes contested (hold 3 or less), the faction that pushed it there launches an '
                  'offensive: the faction whose contract weakened it, or, when unrest wore it down, the rival you '
                  'stand best with. One offensive runs at a time, for 6 jumps. The flight panel tracks it.'),
            ('p', 'Dock at the station and open Battle [0] to pick a side; the choice holds until the battle ends. '
                  'Then fly in its system: raiders hired by the other side attack near the station in 3 waves, each '
                  'larger than the last. Leaving the system pauses the battle; the wave waits for you.'),
            ('table', ['Outcome', 'Station', 'You'], [
                ('You win defending', 'The owner keeps it; hold +4.', '300 + 150 per difficulty credits, research '
                                                                       'data, +12 standing with your side.'),
                ('You win attacking', 'The attacker takes it over (hold 5).', 'The same reward.'),
                ('Nobody settles it', 'At the deadline it falls if its hold is still 3 or less, and holds '
                                      'otherwise.', 'Nothing.'),
            ], [1.3, 2, 2.2]),
            ('note', 'Your standing with the losing side does not drop. Contracts in the territory still move the '
                     'hold during an offensive, and a station that changes hands ends it. A new owner calms its '
                     'territory, and a station gets 12 jumps of peace after an offensive.')),

        chapter('Frontier reports', 'Sector news',
            ('p', 'Dock at any station and open Sector news [N] to read what has happened across the frontier, '
                  'newest first, with how many jumps ago each report came in. The station menu counts the reports '
                  'you have not read, and the news screen marks them as New. The feed keeps the last 40 reports.'),
            ('table', ['Report', 'Posted when'], [
                ('Battle', 'An offensive begins, and when it is won, lost or runs out of time.'),
                ('Territory', 'A station changes hands through contracts or unrest.'),
                ('Unrest', 'A system you are away from turns Contested or Overrun.'),
                ('Market', 'A charted station runs short of a trade good.'),
            ], [1, 3.6]),
            ('p', 'Market shortages: after each jump there is a 30% chance that a charted station elsewhere runs short '
                  'of one trade good. For 8 jumps it pays 40% more for that good, and has none to sell. Up to two '
                  'shortages run at once, one per station. The news screen shows each with its price, the jumps left '
                  'and the fuel to get there; Add to route puts the station on your travel route.'),
            ('note', 'The cargo exchange marks a good in shortage, and its best-price hints and the route planner\'s '
                     'cargo values include shortages. Saves from v3.44 and earlier start with an empty feed.')),

        chapter('Pilots for hire', 'Hired wingmen',
            ('p', 'Dock and open Wingmen [9]. Each station lists three pilots; the list changes every 10 jumps. The '
                  "faction running the station puts its own kind of pilot first. Up to two wingmen fly in formation "
                  'behind you, attack hostiles near you and draw some of their fire. Their kills count as yours for '
                  'missions, score and loot.'),
            ('table', ['Role (faction)', 'Hull / shields', 'Strength', 'Fee / wage a minute'], [
                ('Gunner (Union)', '130 / 60', 'Twice the firepower of the others.', '400 / 4'),
                ('Support (Helix)', '150 / 110', 'Recharges your shields by 3 a second within 450 m.', '450 / 5'),
                ('Salvager (Belt)', '180 / 70', 'Tows loot within 450 m of it over to you.', '350 / 3'),
            ], [1.4, 1.1, 2.6, 1]),
            ('table', ['Rank', 'Kills', 'Hull, shields, damage', 'Fee', 'Wage'], [
                ('Rookie', '0', 'Base', 'Base', 'Base'), ('Veteran', '12', '+25%', 'x1.8', 'x1.5'),
                ('Ace', '35', '+50%', 'x3', 'x2.2'),
            ], [1, 0.8, 1.8, 0.8, 0.8]),
            ('p', "The signing fee follows the station's reputation terms, and pilots will not sign while that "
                  'faction rates you Disfavored. Difficulty 1-2 stations offer rookies, 3-4 some veterans, 5 and up '
                  'veterans and aces. Wages are paid for each minute in flight (docked time, menus and jumps are free); a '
                  'pilot you cannot pay leaves. Shields recharge after 3 seconds out of fire; docking repairs hull.'),
            ('table', ['Order (key 4 cycles; Z lists them)', 'What the wing does'], [
                ('Escort (default)', 'Fight hostiles near you: within 700 m (stance Engage) or 380 m (Defend, set at a station).'),
                ('Attack target', 'All attack your selected hostile, then return to Escort.'),
                ('Guard', 'Stay with the freighter, story site or outpost within 1,000 m of you and protect it.'),
                ('Hold position', 'Stay where they are and fight whatever comes within weapon range.'),
                ('Form up', 'Keep formation and hold fire, to slip away from a fight.'),
            ], [1.6, 3.4]),
            ('p', 'In a fight they go for repair ships first, finish off damaged hostiles and work together. On '
                  'Escort they also defend a freighter, story site or raided outpost within 900 m of you. Below 35% '
                  'hull with their shields nearly gone, they shelter behind you until the shields are back, so a '
                  'hostile chasing one may turn on you. Hold position and Form up switch this off.'),
            ('p', 'Between fights a support pilot recharges the other wingman once your own shields are full, and a '
                  'salvager fetches loot within 700 m of you. The flight panel shows when a wingman is retreating, '
                  'guarding or fetching.'),
            ('note', 'A wingman whose hull fails is disabled and leaves the fight. Dock at any station to pay for '
                     'repairs (30% of their current fee); if you cannot pay, they wait until you can. Orders return '
                     'to Escort when you jump, dock or load. Dismissing a pilot is permanent.')),

        chapter('Reputation reference', 'Supply deliveries and faction gear',
            ('table', ['Recipient', 'Supply cost', 'Standing'], [
                ('Frontier Union', '12 scrap + 2 shield parts', '+5'), ('Helix Research', '6 research data', '+5'),
                ('Belt Cooperative', '40 ore', '+5'),
            ], [1.5, 2.5, 0.8]),
            ('p', "Dock at the recipient's station, select the faction, then Deliver supplies. The confirmation shows "
                  'the exact payment and gain. It uses unreserved ship materials first, then local storage. Remote '
                  'stock and mission reserves cannot be spent.'),
            ('p', 'Insufficient materials cause no partial payment. Near +100, the standing gain is capped but the full '
                  'cost still applies. At +100, delivery is disabled.'),
            ('table', ['Module / faction', 'Effect', 'Power / CPU'], [
                ('<b>Union Guard Matrix</b><br/>Frontier Union', '+35 shields, +3 shield/s; -2 energy/s.', '14 / 18'),
                ('<b>Helix Survey Analyzer</b><br/>Helix Research', '1.55x scanner range; 20% shorter scan cooldown.', '9 / 24'),
                ('<b>Belt Reclaimer Controller</b><br/>Belt Cooperative', '+20% mining/salvage rate; +60 cargo. Extraction tools still required.', '12 / 20'),
            ], [1.8, 2.6, 0.8]),
            ('p', 'At Respected (50 standing), dock at a matching station and claim its utility module for free. It '
                  'enters owned equipment; install it in Equipment bay. Each module can be claimed once and stays owned '
                  'if your standing later drops.'),
            ('note', 'The Reclaimer is a support controller, not a mining or salvage tool. The Analyzer follows the '
                     'strongest-scanner rule. The Guard Matrix trades some energy recharge for defense.')),

        chapter('Preferences that fit your play', 'Settings and accessibility',
            ('table', ['Setting', 'Choices / behavior'], [
                ('Accessibility', 'Text size, colors, contrast, flashing, captions and more: see the next chapter.'),
                ('Autosaves', 'On/off; timed interval 2, 5, or 10 minutes of active flight. Default: on, 5 minutes.'),
                ('Controls', 'Select an action, press a key. Conflicts swap bindings; Esc cancels.'),
                ('Flight help', 'Optional paused control pages. Close with Esc, the mapped Help key, or the mouse button.'),
                ('Aim assist', 'L in flight; off by default; remembered in preferences.'),
                ('Map layers', 'Labels, cleared sites, hostiles, loot, traffic; remembered.'),
                ('Maneuver preferences', 'Z: orbit/range distance and orbit direction; remembered.'),
            ], [1.3, 3.5]),
            ('p', 'Esc, F5, F9, F11, weapon keys 1-3, and arrow keys remain reserved. Arrow keys always provide movement '
                  'aliases. Flight bindings do not change fixed station and menu shortcuts. The Travel / sector map '
                  'action controls G by default.'),
            ('p', 'Most settings save immediately. Video modes save only after Keep. Preferences are separate from '
                  'campaign slots, so loading an older campaign does not require redoing your display and controls.'),
            ('note', '<b>Comfortable starting setup:</b> use a 1280x720 or larger window, try 115% or 130% text, and '
                     'keep frequently used actions on easy keys. There is no font-family selector or separate mouse '
                     'sensitivity slider; aiming uses desktop pointer speed.')),

        chapter('See, hear and control', 'Accessibility options',
            ('p', 'Open Settings &gt; Accessibility, from the main menu or while paused. Every option applies at once '
                  'and is remembered for all campaigns.'),
            ('table', ['Option', 'Choices / behavior'], [
                ('Text size', '100%, 115%, or 130%. Choose a size that is comfortable at your actual resolution.'),
                ('Colors', 'Standard, Red-green safe (protanopia, deuteranopia) or Blue-yellow safe (tritanopia). '
                           'Chips beside the button preview good, warning, danger and info.'),
                ('High contrast', 'Black panels, brighter secondary text and outlines, and a dimmer sky.'),
                ('Reduce flashing', 'Explosions, hits and shots lose their bright flash; engines and station lights stay '
                                    'steady. The glow of a boss charging a shot remains, because it is a warning.'),
                ('Sound captions', 'Names combat sounds in flight and their direction, such as [Explosion, upper left]. '
                                   'Warnings are red and listed first.'),
                ('Messages stay', 'Notices and captions last 1, 1.5 or 2 times as long.'),
                ('Fire', 'Hold, or press once to start firing and again to stop. The selected weapon shows ON. '
                         'Opening a menu or clicking the flight display stops it.'),
                ('Flight speed', '100%, 85%, 70% or 50%. Slows everything in flight; menus and rewards are unchanged.'),
            ], [1.2, 3.6]),
            ('note', 'Aim assist (L in flight) and the approach, orbit and range orders also reduce how much precise '
                     'steering a fight needs. All flight keys and controller buttons can be changed in Settings.')),

        chapter('Color palettes', 'Colors you can tell apart',
            ('p', 'Settings &gt; Accessibility &gt; Colors switches between three palettes. Each changes the colors that carry meaning: '
                  'good news and cleared sites, warnings and unresolved sites, danger and hostiles, information, '
                  'resource and rarity colors, and the hull bar.'),
            ('table', ['Palette', 'For', 'Good', 'Warning', 'Danger'], [
                ('Standard', 'Typical color vision', 'Green', 'Yellow', 'Red'),
                ('Red-green safe', 'Protanopia, deuteranopia', 'Blue', 'Pale yellow', 'Vermillion'),
                ('Blue-yellow safe', 'Tritanopia', 'Yellow-green', 'Sand', 'Pink-red'),
            ], [1.3, 1.8, 1.1, 1.1, 1.1]),
            ('image', 'palette_map', 'The tactical map in the Red-green safe palette: hostiles are triangles, stations '
                                     'squares and sites circles, whatever their color.'),
            ('p', 'Shapes and words carry the same meaning as color: on the tactical map and the minimap hostiles are '
                  'triangles, stations and beacons squares, sites and loot circles; bars are labeled; notices say what '
                  'happened. The palettes were checked by simulating each color vision type.'),
            ('note', 'The palette is a preference, not part of a campaign: it applies to every save.')),

        chapter('Display setup and recovery', 'Video resolution and graphics',
            ('image', 'combat', f'v{v} graphics: painted system sky, engine plumes, glowing shots and an explosion with '
                                'flash, shockwave and debris.', 380),
            ('p', '<b>1.</b> Open Settings &gt; Video / resolution settings. Choose Windowed or Fullscreen, then a '
                  'resolution. <b>2.</b> Confirm Keep / Enter within 15 seconds. Revert / Esc or F11 restores the '
                  'previous mode; an unanswered preview reverts automatically.'),
            ('table', ['Graphics mode', 'Render limit'], [
                ('Native / up to 4K', 'Matches the 16:9 viewport up to 3840x2160. Bloom, the glow around bright lights, is on up to 2560x1440.'),
                ('Balanced', 'Matches the viewport up to 2560x1440.'),
                ('Performance', 'Renders at 1280x720, then scales to the display. Halves particle effects and turns bloom off.'),
            ], [1.3, 3.5]),
            ('p', 'Every system has its own painted sky (gas clouds tinted by its hazard, dense starfields, often an '
                  'ice, ocean, rock or gas planet) drawn at your rendering resolution. Behind menus the view stands still and out of focus. Engines, shots, loot, mines and anomalies glow; '
                  'hits spark and ships explode with debris and smoke. All of this is cosmetic and never saved. '
                  'Ultrawide or other aspect ratios use black bars rather than stretching the game.'),
            ('p', 'If a saved mode is unusable, close the game and launch with a 960x540 safe window and Performance '
                  'graphics, then choose a working mode and Keep it. You can also pick a launch window size:'),
            ('code', 'bash run_linux.sh --safe-video\nbash run_linux.sh --window-size 1600x900'),
            ('small', 'Windows: start Safe window in the game\'s folder.')),

        chapter('Audio preferences', 'Sound and atmosphere',
            ('p', 'The game includes ten pieces of original music and 27 stereo sounds: space and hazard ambience, engines, '
                  'mining and salvage, weapons, impacts, scanner pulses, travel, pickups and rewards. All of it works offline.'),
            ('table', ['Where', 'Music'], [
                ('Title screen', 'The main theme.'),
                ('In flight', 'A theme each for Union, Helix and Belt space and for the Ashfall.'),
                ('At a station', 'A piece for each faction, by who holds the station now.'),
                ('In a fight', 'More of the band joins as the fight gets harder: with 3 or more hostiles near you, and again with 5. '
                               'Elites count twice, and a hull below half counts as two more. It calms down step by step.'),
                ('Against a warlord', 'A piece that grows when the warlord is below half its hull.'),
            ], [1.2, 3.6]),
            ('p', 'Cloaked hostiles do not change the music, so listening will not give them away. <b>Listen to the music</b> in '
                  'Settings &gt; Sound / atmosphere plays every piece; the arrows step through them.'),
            ('table', ['Control', 'Default / use'], [
                ('Master volume', '70%; overall output.'), ('Music', '35%; at 0 the music is not loaded.'),
                ('Ambience', '45%; environmental atmosphere.'), ('Effects', '75%; action and feedback sounds.'),
                ('Mute', 'Off by default; silence all audio without changing balances.'),
                ('Mute when unfocused', 'On by default.'),
                ('Test playback / Retry audio', 'Check output or retry device initialization after fixing the desktop device.'),
            ], [1.5, 3.3]),
            ('p', 'Distant effects fade and pan relative to the ship. Menus pause flight '
                  'sounds and soften the music. Extraction also has visual feedback, so mining and salvage '
                  'remain usable silently.'),
            ('p', 'Settings &gt; Sound / atmosphere contains these controls. Audio uses your default desktop output. For '
                  'optical/TOSLINK, select the optical device in the system\'s sound settings first.'),
            ('p', 'If audio initialization fails, gameplay continues silently. Fix the output, then Retry audio. To skip '
                  'audio initialization deliberately:'),
            ('code', 'bash run_linux.sh --no-audio')),

        chapter('Difficulty and ironman', 'Choose how hard the frontier pushes back',
            ('p', 'New game opens a campaign screen. Pick a difficulty, optionally turn Ironman on, leave First flight '
                  'on for guided goals (see Quick start), and select Start. '
                  'Back returns to the main menu without starting anything.'),
            ('image', 'new_campaign', 'The new campaign screen with Hard and Ironman selected.'),
            ('table', ['Difficulty', 'Hostile damage', 'Hostile aim', 'Recovery fee', 'Cargo left in your wreck', 'Mission credits'], [
                ('Relaxed', '60%', 'Where you are', 'Half', 'A quarter', 'As posted'),
                ('Standard', '100%', 'Half-way lead', 'Standard', 'Half', 'As posted'),
                ('Hard', '140%', 'Full lead', '+50%', 'Three quarters', '+25% bonus when claimed'),
            ], [1, 1, 1.1, 1, 1.3, 1.5]),
            ('p', 'Outside ironman, Pause &gt; Difficulty switches between the three at any time and takes effect at '
                  'once. The difficulty is saved with the campaign and shown in the save browser when it is not '
                  'Standard. Saves from before v3.32 load as Standard.'),
            ('p', '<b>Ironman</b> keeps one save, the Ironman campaign slot, which the game writes at every autosave '
                  'checkpoint even when autosaves are switched off, and whenever you quit or use Pause &gt; Main menu. '
                  'Manual saves, Quicksave, F9 and the load browser are off while it runs, and its difficulty is locked. '
                  'Continue latest save or Load game resumes it from the main menu.'),
            ('note', 'Losing your ship in ironman ends the campaign: there is no tow home. A summary shows where you '
                     'fell, your score, credits, trophies and journal records, and the ironman save and its backup are '
                     'deleted. Quitting while the ship is exploding does not save you. Other save slots are untouched.'),
            ('p', '<b>New Game+</b> unlocks when you defeat the Warden of Axiom: Pause &gt; New Game+ restarts the '
                  'sector as the next cycle (NG+1, NG+2 ...). You keep your boss trophies and their equipment, one hull '
                  'you choose from those you own, your difficulty and ironman; everything else starts fresh, and '
                  'achievements stay. Outside ironman your old save slots are kept, so save first to return.'),
            ('table', ['Each cycle', 'Effect'], [
                ('Hostile hull and shields', '+40%'), ('Hostile damage', '+20%'), ('Hostile score', '+50%'),
                ('Mission credits', '+25% bonus when claimed, on top of Hard'),
            ], [2, 3])),

        chapter('Challenge runs', 'Optional rules, one goal',
            ('p', 'New game &gt; <b>Challenge rules</b> adds rules to a new campaign. Turn on any of them, at any '
                  'difficulty, with or without ironman.'),
            ('image', 'challenge', 'Pause > Challenge run: the rules, and how the run is going.'),
            ('table', ['Rule', 'Effect'], [
                ('Lone pilot', 'You cannot hire wingmen.'),
                ('Old faithful', 'You fly the Rustwing Scout and cannot change hull.'),
                ('Patchwork', 'All repairs stop at 60% hull, nanobots included. A recovered ship also returns at 60%.'),
                ('Factory guns', 'You cannot upgrade weapons or fit specialties.'),
                ('Against the clock', 'You have 3 hours of flight time. Menus and time docked do not count.'),
            ], [1, 3]),
            ('p', '<b>Goal:</b> earn a trophy from each of the four warlords. A results page follows, the rules are '
                  'lifted, and the campaign goes on. Finished runs are kept across all campaigns: most rules first, '
                  'then the fastest.'),
            ('note', 'Giving up, or running out of time, lifts the rules and the run is not recorded. Difficulty is '
                     'locked while a run is on, and New Game+ starts without a challenge.')),

        chapter('Your special move', 'Ship abilities',
            ('p', 'Every ship has a special move on its own key: 5, or a click of the right stick. The Umbra has a second one on '
                  '6. The buttons above the flight controls show whether it is ready.'),
            ('table', ['Ship', 'Ability', 'What it does', 'Energy / wait'],
             [(h['name'].split()[0], a['name'], a['text'], f"{a['energy']} / {a['wait']} s") for h in hulls.values() for a in h['abilities']],
             [0.9, 1.05, 3.9, 0.95]),
            ('p', 'Press the key again to end Brace, Siege mode or Cloak early. The wait starts when you use the ability. '
                  'Docking makes it ready.')),

        chapter('Hard to find', 'The stealth ship',
            ('p', 'Hostiles notice the Umbra at 60% of the usual range, less still in a nebula. Bosses, and attackers that '
                  'already expect you, notice you as usual.'),
            ('image', 'abilities', 'The jammer at work. Hostiles with a zigzag above them aim wide.', 290),
            ('steps', [
                ('Get close.', 'Cloak before they see you, or while they are shooting: they lose you, bosses too.'),
                ('Strike.', 'Your first shot ends the cloak and does double damage, so choose your strongest gun.'),
                ('Jam.', 'For 9 seconds most shots from hostiles within 900 m miss.'),
                ('Leave.', 'When the cloak is ready again, use it to get away.')]),
            ('small', 'A patrol cannot scan a cloaked ship. Mines, hazards and shots already on their way still hurt you.')),

        chapter('Rare finds', 'Mystery signals',
            ('p', 'Every six to nine jumps an unknown signal turns up in the system you arrive in, marked with violet rings. Fly to it and '
                  'press <b>Interact</b>. There are eight, and each happens once in a campaign.'),
            ('image', 'signal', 'Are they what they seem? A scan gives a clue, not a verdict.', 300),
            ('p', 'A scan costs 40 energy. Then choose. Some results come at once, others several jumps later: thanks, a reward, bad news or a theft.'),
            ('p', 'Some consequences stay with you. A crew member, a voice or a good name can help you for the rest of the campaign, while a '
                  'grudge brings raiders until you have beaten them off. <b>Signals [X]</b> at a station lists what is with you now.'),
            ('small', 'You can close the screen and decide later. Jumping away without an answer counts as moving on, which can have '
                      'consequences too.')),

        chapter('People to carry', 'Passengers',
            ('p', 'People at stations pay for a flight, and each wants something of their own. Open <b>Passengers [Y]</b> at a station '
                  'and take them aboard. They pay when you dock where they are going.'),
            ('image', 'passengers', 'Your berths on the left, the people waiting on the right.', 290),
            ('table', ['Wish', 'What they want'], [['Smooth ride', 'Lose no more than 15% of your hull in total.'], ['In a hurry', 'Arrive within 3 minutes of flight.'],
                                                   ['In hiding', 'Do not enter one faction\'s territory.'], ['Sightseeing', 'Fly around a certain system for 45 seconds.'],
                                                   ['A show', 'See you destroy 3 hostiles.'], ['Hunted', 'Beat the bounty hunters who follow them: two to five, more in dangerous systems.']], [1.4, 4.3]),
            ('p', 'Ships have two to four berths by the size of their hold, so you can combine passengers whose wishes fit together. A wish '
                  'that came true brings the full fare and +2 standing. Otherwise they pay 40%.'),
            ('small', 'Everybody wants to arrive within 8 jumps. The travel chart marks destinations (Passenger), places to see (Sights) and '
                      'territory to stay out of (Avoid). If you lose your ship, your passengers are rescued but do not pay.')),

        chapter('Captains for hire', 'Your own freighters',
            ('p', 'Hulls you own but are not flying can trade for you. Open <b>Freighters [F]</b> at a station, hire a captain, '
                  'choose a ship and a route, and set sail.'),
            ('image', 'freighters', 'What a trip brings, how long it takes and how risky it is.', 300),
            ('table', ['Faction', 'Its captain'], [['Frontier Union', 'Half the risk of raids.'], ['Helix Research', 'Earns 15% more.'],
                                                   ['Belt Cooperative', 'Fits 25% more cargo in any hull.']], [1.4, 4.3]),
            ('p', 'You earn captains: each faction lends you one once it respects you (standing 50). Hiring costs 1,000 credits. The captain '
                  'keeps 40% of the profit, or 25% once you are allied (80). Below 50 the captain stays in dock.'),
            ('p', 'Raiders attack some trips. Reach the system marked SOS on the travel chart within three jumps and drive them off, or '
                  'leave the fight to the captain. A lost fight costs the cargo and a repair bill, never the hull.'),
            ('small', 'Voyages advance while you fly, for up to five minutes in each system. You cannot fly a hull while a captain has '
                      'it; recall it at any station.')),

        chapter('They come back', 'Warlord rematches',
            ('p', 'A warlord you have beaten wants a rematch. Open <b>Warlords [V]</b> at any station and accept the challenge. '
                  'Go to the system it names and fly to the marked spot. The warlord attacks when you come close.'),
            ('image', 'warlord', 'Grim Voss is about to ram along the marked line. Step aside.', 250),
            ('table', ['Move', 'What to do'], [row for row in MOVES.values()], [1.1, 4.6]),
            ('p', 'Badly damaged, a warlord turns: its shield returns, two escorts arrive and it uses a harder move. The Hollow '
                  'Prophet is shielded until both of its beamships are gone.'),
            ('p', 'There are five ranks, each harder and better paid (1,500 to 5,500 credits). Warlords aim further ahead of you with each rank, so change direction often. The third win against a warlord '
                  'earns its Mk III trophy, which also makes ship abilities ready 10% sooner. After a win the warlord rebuilds for four jumps.'),
            ('small', 'Jumping, docking or losing your ship ends the fight, but the challenge stays open. The combat simulator lets '
                      'you practise every rank you have reached.')),

        chapter('Practice fights', 'Combat simulator',
            ('p', 'Every station has a simulator: Combat simulator [T] in the station menu. Practise against hostiles you have '
                  'fought. Nothing counts there: your ship, wingmen, cargo, credits and statistics are the same afterwards, even '
                  'in an ironman campaign.'),
            ('image', 'simulator', 'Choose opponents on the left, conditions and your ship on the right.', 290),
            ('table', ['Choice', 'What you can pick'], [
                ('Hostiles', 'Any you have fought, bosses included. A Raider Scout is always available.'),
                ('Number, threat', 'One to six at threat 1 to 10; bosses come alone. Threat matches system difficulty.'),
                ('Elite', 'The first one can be an elite, once you have destroyed an elite.'),
                ('Hazard', 'None, or a hazard of a system you have discovered.'),
                ('Ship, weapons', 'Your own, or borrow any hull with its specialist fit. Try any weapon the ship has power and CPU for.'),
            ], [1, 3.6]),
            ('p', 'Pause to restart or end the fight. Results compares your last five fights: time, damage and hits per weapon.')),

        chapter('How long can you last?', 'Survival arena',
            ('p', 'Combat simulator [T] &gt; <b>Survival arena</b>: waves of hostiles that get harder without end. Fly your own '
                  'ship or a borrowed one, alone. As in practice fights, nothing changes in your campaign.'),
            ('image', 'arena', 'After each wave choose one of three upgrades: click, or press 1 to 3.', 290),
            ('table', ['', 'What to expect'], [
                ('Hostiles', 'Raiders and drones first, cultists from wave 3, sentinels from wave 4, two groups together from wave 8.'),
                ('Leaders', 'Every fifth wave: a strong elite, or from wave 10 a warlord you have already fought.'),
                ('Upgrades', '15 kinds that last for the run. Most can be taken several times.'),
                ('Recovery', 'After a wave your shield and energy are full and 15% of your hull is repaired.'),
                ('Points', 'Each hostile pays its usual score. Clearing a wave pays 100 times its number, half as much again within 60 seconds.'),
            ], [1, 3.6]),
            ('p', 'The next wave is announced while you choose. Ships that others summon pay nothing. After two minutes in one '
                  'wave hostiles hit harder every second. The table keeps your best runs across all campaigns; a run '
                  'counts once you have cleared a wave.')),

        chapter('Combat log', 'What works, and what hurts',
            ('p', 'Pause &gt; Statistics / achievements &gt; <b>Weapons and ships</b> adds up the whole campaign: how '
                  'often each weapon hits, its damage and kills, how each hull and wingman does, and what hurts you most.'),
            ('image', 'combat_stats', 'Weapons and ships: the same four tables in every campaign.'),
            ('p', '<b>Combat log</b> lists your last 24 fights: where, how long, damage dealt and taken, what hurt you '
                  'most and what was destroyed.'),
            ('image', 'combat_fights', 'Combat log: the newest fight first.'),
            ('p', 'Damage is what the target really lost: a heavy shot into a nearly dead ship counts only what was left. '
                  'A fight ends when it goes quiet, when you dock or jump, or when your ship is destroyed. The '
                  'recovery screen then says what finished it.'),
            ('note', 'The figures belong to the campaign and are saved with it. Older saves start with an empty log, and '
                     'New Game+ starts a fresh one.')),

        chapter('Statistics and achievements', 'Keep score',
            ('p', 'Pause &gt; Statistics / achievements shows four tabs. Main menu &gt; Achievements opens the last one '
                  'without a campaign loaded.'),
            ('p', '<b>Campaign statistics</b> count this campaign: time played, score, hostiles, elites and bosses destroyed, ships '
                  'lost, contracts claimed, credits earned, cargo sold and goods bought, ore and salvage, scans, jumps, '
                  'distance flown, systems discovered, journal records, trophies and hulls. They are saved with the '
                  'campaign and start at zero for saves from older versions.'),
            ('image', 'achievements', 'The achievements tab: earned goals show a star and their date; the rest show '
                                      'progress in the current campaign.'),
            ('table', ['Achievement', 'Goal'], [(name, text) for name, text, _, _ in ACHIEVEMENTS.values()], [1.3, 3.5]),
            ('note', 'Achievements belong to your profile, not a campaign: they live in achievements.json beside '
                     'settings.json and stay when you start a new game. Every difficulty counts, and loading a save '
                     'that already meets a goal unlocks it.')),

        chapter('Save system', 'Save, load, and protect progress',
            ('table', ['Save type', 'Purpose'], [
                ('Manual slots 1-3', 'Positions in the save browser for deliberate checkpoints; Manage can rename them.'),
                ('Quicksave', 'F5 writes; F9 loads. Existing saves/session replacement can require confirmation.'),
                ('Autosaves 1-3', 'Rotating checkpoints, separate from manual slots and Quicksave.'),
                ('Previous-valid backup', 'A .bak beside each replaced slot; one earlier valid revision.'),
                ('Continue latest save', 'Loads the most recently modified usable save, with backup recovery where possible.'),
                ('Ironman campaign', 'The single, automatic save of an ironman run (see Difficulty and ironman).'),
            ], [1.4, 3.4]),
            ('p', '<b>Manage tab:</b> Save / Load &gt; Manage lists every slot with Rename, Copy and Delete. Rename '
                  'gives a manual slot a typed name of up to 32 characters (Enter saves, Esc cancels) that stays when '
                  'you save over it. Copy puts any readable save, except an ironman save, into a manual slot, so an '
                  'autosave or Quicksave is not rotated away; replacing a used slot asks first and keeps its old save '
                  'as the backup. Delete removes a save and its backup after you confirm.'),
            ('p', 'Autosaves occur at important events such as docking, travel, discoveries, fitting, research, resource '
                  'depletion, sales, hangar transfers, reputation transactions, contract claims, ship recovery, and '
                  'Silent Forge milestones. A timed checkpoint runs every five minutes of active flight by default.'),
            ('p', 'Saves retain visited-system encounters, scan intel, resources and partial extraction, your wrecks, '
                  'mission progress and contract boards, fittings, owned hulls, loadouts, station stock, discoveries, '
                  'reputation, route stops, targets, and active flight commands. '
                  'Systems you left do not run in the background; what has changed there is worked out when you return.'),
            ('p', '<b>After loading:</b> restart mining/salvage yourself with F. A valid saved flight command can resume '
                  'when flight resumes; press X to stop it. Scanner rings, particles and floating text are not saved.'),
            ('note', 'Quit during a session offers Save to Quicksave and quit, Quit without saving, or Cancel. '
                     'Save-and-quit replaces Quicksave explicitly, retaining its prior valid backup. If saving fails, the '
                     'game stays open. Manual saving still works with autosaves disabled.')),

        chapter('Local data reference', 'Save files, upgrades, and profiles',
            ('p', 'By default, campaign files and settings live outside the extracted game folder:'),
            ('code', 'Linux:    ~/.local/share/starfall-frontier/\nWindows:  %LOCALAPPDATA%\\starfall-frontier\\'),
            ('table', ['File', 'Contains'], [
                ('slot_1.json ... slot_3.json', 'Manual campaigns.'),
                ('quicksave.json', 'Quicksave and save-and-quit checkpoint.'),
                ('autosave_1.json ... autosave_3.json', 'Rotating checkpoints.'),
                ('ironman.json', 'The one save of an ironman campaign, deleted if its ship is lost.'),
                ('*.json.bak', 'Previous valid copy of the corresponding slot.'),
                ('save_names.json', 'Names given to manual slots in Save / Load &gt; Manage.'),
                ('settings.json', 'Video, audio, controls, accessibility and other preferences.'),
                ('achievements.json', 'Achievements earned in any campaign, with their dates.'),
                ('challenges.json, arena.json', 'Finished challenge runs; the best runs in the survival arena.'),
                ('game.log, game.previous.log', 'Windows: what the game reported since its last start, and during the one before. Send them when you report a problem.'),
            ], [2, 2.8]),
            ('p', 'Close the game before copying this entire directory for backup. When upgrading, extract into a fresh '
                  'folder and, on Linux, run setup there; do not copy an old .venv. Saves/settings are detected automatically, and '
                  'the files can be copied between Linux and Windows. '
                  f'The current release writes format {SAVE_VERSION} and imports formats 2-{SAVE_VERSION}. Builds '
                  f'from before format {SAVE_VERSION} cannot read it.'),
            ('p', 'For an original legacy campaign, use Load game &gt; Legacy v2/v3 save, then save to a manual slot. '
                  'The original save_data_v2.json is left unchanged. For a separate campaign profile, launch with:'),
            ('code', 'env STARFALL_SAVE_DIR="$HOME/Games/StarfallSaves" \\\nbash run_linux.sh'),
            ('note', 'If a slot is damaged, the loader tries its .bak and reports recovery. Save the recovered session '
                     'into a manual slot. If both copies fail validation, the current session is retained. A .bak is not '
                     'a full history of every save.')),

        chapter('Get back into the game', 'Troubleshooting and common blockers',
            ('table', ['Problem', 'Check or fix'], [
                ('Cannot leave the system', 'G opens Travel; approach station/beacon within 240 m, then reopen G and confirm. The local edge is not an exit.'),
                ('Help covers the screen', f'Esc, mapped Help, or Close dismisses it. Check that the launch menu shows v{v}.'),
                ('F will not extract', 'Correct fitted tool? Selected resource? Within tool range? Below 70 m/s? Cargo/energy available? No recent hit? Read the panel.'),
                ('Cannot recover my wreck', 'The wreck needs a salvage tool and the ore pod a mining tool. It stays in the system where you were destroyed.'),
                ('Site shows "Scan for intel"', 'Pulse Q with the site inside scan range; a scanner upgrade or explorer hull reaches farther.'),
                ('Discovery will not recover', 'Scan Q in range first, then approach and E. Choose Recover; reading alone does not pay.'),
                ('Cannot fit or board a hull', 'Check power, CPU, available slots, ownership/unlocks, and cargo capacity. Store surplus or remove extra slots.'),
                ('Mission hand-in blocked', 'Correct station (haulage: the destination)? Extraction proof complete? Materials in ship or that hangar?'),
                ('Cannot save', 'Check free space and write permission in the save folder; inspect the in-game and terminal error.'),
                ('No window / bad display', 'Windows: start Safe window. Linux: launch from a graphical desktop, and try --safe-video.'),
                ('Windows: files are missing', 'Extract the whole ZIP; do not start the game inside it. A virus scanner may also have removed a file.'),
                ('Linux: missing Pygame / broken .venv', 'Run bash setup_linux.sh, then bash run_linux.sh. After a Python upgrade, rename .venv and rerun setup.'),
                ('No sound', 'Check desktop output, Master, Mute and focus; use Retry audio or --no-audio.'),
            ], [1.6, 3.4]),
            ('small', 'The title screen shows which version you are launching. Settings can '
                      'be reset by renaming settings.json while closed; leave campaign slot files intact.')),

        chapter('Quick reference and sources', 'A practical progression plan',
            ('table', ['Phase', 'Suggested next goals'], [
                ('First session', 'Learn E / J / Q / G / X. Recover a ship log. Save a manual slot. Accept Silent Forge for tools.'),
                ('Establish income', 'Fit miner and salvager. Work finite local resources. Store parts; sell surplus where the price is best. Keep a travel reserve.'),
                ('Build capability', 'Choose cargo, shield, energy, or scanner improvements for your activity. Preview a specialist hull before buying.'),
                ('Explore farther', 'Scan sites before engaging, take station contracts, fabricate discovery gear, and compare a return route.'),
                ('Complete challenges', 'Finish Silent Forge and Long Echo, claim faction gear, and prepare for higher-threat bosses.'),
                ('End the campaign', 'Beat the Warden of Axiom, gather allies and hold the gate in The Last Watch. Then start New Game+ or keep flying.'),
            ], [1.3, 3.5]),
            ('p', '<b>Before undocking:</b> correct hull and fitted tools; usable power/CPU; enough free cargo; mission '
                  'materials protected; ship serviced; destination and return funds checked; recent save.'),
            ('p', '<b>After returning:</b> repair; claim completed contracts; store or sell surplus; research/fabricate; '
                  'fit earned equipment; update loadouts; save.'),
            ('p', '<b>Guide scope and verification</b>'),
            ('small', f"Prepared {d['date']} for Starfall Frontier v{v} on Linux and Windows, save format {SAVE_VERSION}. "
                      'This guide describes the included build, not planned features. Exact screens and available '
                      'actions take priority if you use a later release.'),
            ('small', 'Built by docs/guide/build_guide.py: screenshots were rendered from this build with headless SDL, '
                      'and the weapon, hull, equipment, research and station-price tables were read from the game data. '
                      'Other text was checked against README.md and the source. This guide does not claim physical '
                      'testing on your desktop, display, or audio hardware. Suggested tactics are recommendations, not '
                      'additional game rules.')),
    ]
    return {'cover': cover, 'chapters': chapters}

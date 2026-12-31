# Starfall Frontier v3.77 — The Last Watch

A native Python/Pygame space-exploration game for Linux and Windows.

## Start on Windows

For a 64-bit Windows 10 or 11. Nothing needs to be installed, Python included.

1. Download `Starfall_Frontier_v3.77_Windows.zip` from the [releases page](https://github.com/DarkStar1129/starfall-frontier/releases).
2. Right-click it and choose **Extract All**. The game does not run from inside the zip.
3. Open the new folder and double-click **Starfall Frontier**.

Windows may show "Windows protected your PC" the first time, because the game is not signed
by a registered company: choose **More info**, then **Run anyway**. Some newer computers have
Smart App Control turned on, which blocks every unsigned program without that choice.
More is under [Windows version](#windows-version).

## Start on Linux

Run `bash setup_linux.sh` once, then `bash run_linux.sh` to play. See the [v3.77 player’s guide](docs/Starfall_Frontier_v3.77_Players_Guide.pdf) for controls, missions, ship fitting, and settings.

## The Last Watch

The campaign has an ending. Beat the **Warden of Axiom** and every Sentinel in the sector
turns to face Axiom Gate. Open **The Last Watch** with O or from the Travel screen.

1. **Accept** at any station (500 credits).
2. **Find the Warden's seat** in Axiom Gate and scan it (600 credits).
3. **Build the lock**: 12 shield parts, 10 engine parts and 4 alien fragments, delivered to any
   station (900 credits). They are kept back from sales until then.
4. **Hold the gate** against three waves of Sentinels and the Witness (2,500 credits). The
   Witness uses attacks it has learned from the warlords you have beaten, so stay out of the marked areas.
5. **Decide** at any station what becomes of the gate. It cannot be changed later.

**Who will come** on the story's screen shows who would fight beside you and what is missing.
You can go without any of them, but alone it is the hardest fight in the campaign.

| Ally | What they need | What they do |
|---|---|---|
| The Union | Standing +50 (+80 if you betrayed them in their story) | Two patrol ships |
| Helix | The same | A patrol ship, and full shields after every wave |
| The Belt | The same | A patrol ship, and hull repairs after every wave |
| The crew of the Tern | Long Echo finished, and the core not sold | The Witness attacks less often |
| Lantern Rest | The Last Lantern finished, and the star given back | The Witness has half its shield |
| Your outpost | Three module levels | Repair drones: your hull slowly mends |
| An old enemy | Three rematches won against one warlord (not the Warden) | Keeps half of the second wave busy |

A faction that wants you for robbery does not come. One whose story you finished on its side
sends one patrol ship more. Your wingmen fly with you as always.

If you leave or lose your ship, the battle starts again at the wave you had reached.

| Decision | Reward |
|---|---|
| Lock it for good | 4,000 credits, +20 standing with every faction |
| Open the gate | 10,000 credits |
| Keep the watch | 2,000 credits, +10 standing, and the **Witness's Eye**: +40% scan range, +10% weapon damage, +6 energy a second |

An **epilogue** of six pages then tells what became of the frontier, from what you did in this
campaign. Keep flying afterwards, or start New Game+. The epilogue stays on the story's screen.

- Two new achievements: **The last watch** and **Everyone came**.
- Campaigns that have already beaten the Warden can start at once.

## Windows version

- The download has everything in one folder: the game, its own Python, the player's guide and
  a read-me. Delete the folder to remove it.
- **Saves and settings** are in `%LOCALAPPDATA%\starfall-frontier` and stay when you replace the
  game with a newer version. They are the same files as on Linux, so campaigns can move
  between the two: copy the files from one save folder to the other.
- **Safe window** in the game's folder starts in a small window, for screens the game has trouble with.
- If the game cannot start or stops, a message says why. `game.log` in the save folder has the
  details, and `game.previous.log` those of the start before; please send them with a report.
- The options below work in a command window too, for example
  `"Starfall Frontier.exe" --window-size 1600x900`.

New on both systems:

- The game brings its own font (DejaVu Sans), so text looks the same and fits everywhere.
- The window has an icon.
- On a 1440p or 4K screen the very first window is larger. A window size you have saved stays.

`tools/build_windows.py` builds the download on Linux; the top of the file says what it needs.

## Difficulty tuning

A test pilot flew every warlord fight, bounty hunt and ship ability with many ships, and
what stood out was changed.

- **The Warden of Axiom** no longer wins by shots you cannot dodge. They do a third less
  damage in the first fight and 40% less in rematches, where it also has 15% less hull and shield.
- **The Hollow Prophet** fires more than twice as often and hits harder. In rematches its
  moves come sooner and void rain hurts a little more.
- **All warlords aim better with every rank** of a rematch. Flying in circles is no longer
  safe at rank 3 and above: change direction and watch the marked moves.
- **Bounty hunters** after a passenger come in numbers that fit the system: two in the
  safest, five in the most dangerous, with an elite leader from difficulty 2. The passenger pays more.
- **Five ship abilities** are stronger: Patch up, Blast charge, Tractor beam, Blink and Flash
  pulse. See [Ship abilities](#ship-abilities-and-three-new-ships).
- **Railgun and Void Lance shots** used to hit the same ship twice, so they did twice the damage
  shown. Now each shot hits a ship once, does the damage the equipment screen shows, and flies on
  to one more ship behind it with 60% of its force. The damage shown went up from 58 to 90 and from 88 to
  140. Against a single ship that is about a fifth less than before.

## Survival arena

See how long you last. Open **Combat simulator [T]** at any station and choose **Survival
arena**. Like the rest of the simulator it costs nothing and changes nothing in your campaign.

- **Waves without end.** Each is harder than the last. Raiders and drones come first, cultists
  from wave 3, sentinels from wave 4, and two groups together from wave 8.
- **Every fifth wave has a leader**: a strong elite, or from wave 10 a warlord you have already
  fought.
- **After each wave choose one of three upgrades**, with a click, a controller or keys **1** to
  **3**. They last for the run. There are 15: more damage, faster fire, more hull or shield,
  repairs for each hostile destroyed, explosions that hurt others, a core that saves
  your ship once, and so on. The screen also tells what the next wave brings.
- **Between waves** your shield and energy are full again and 15% of your hull is repaired.
- Fly your own ship or borrow any hull, with any weapons it can carry. You fly alone. Your
  pilot skills and your campaign's difficulty count.
- After two minutes in one wave, hostiles hit harder every second.

| Points | |
|---|---|
| Each hostile of a wave | its usual score, three times that for an elite; ships that others summon pay nothing |
| Clearing a wave | 100 times its number |
| Within 60 seconds | half as much again for the wave |

**Best runs.** The table shows your seven best runs with points, waves, time, ship and
difficulty. It is shared by all your campaigns and kept in `arena.json` in the save folder. A
run counts once you have cleared a wave, also when you end it yourself.

## More music

- Union, Helix and Belt space and the Ashfall each have their own theme, and so do the
  stations of each faction. The music follows whoever holds a station now.
- The combat music builds in three stages as a fight gets harder, and calms down again. A
  warlord has a piece that grows when the warlord is badly damaged.
- A new main theme plays on the title screen.
- **Settings → Sound / atmosphere → Listen to the music** plays every piece.

[Sound and atmosphere](#sound-and-atmosphere) tells what the music listens to.

## The station menu

Every station service is on one screen, in four groups: **Your ship**, **Trade**, **People**
and **Operations**. All keys are the same as before; each card shows its key.

- The line under a name tells how things stand: the price of a repair, free slots, how full
  the hold is, passengers waiting, and so on.
- **Highlighted cards need attention.** The top right corner counts them. A card is
  highlighted when:
  - your hull is below 60% or your hold is 90% full;
  - a contract reward can be claimed, a delivery is complete here, or a story step is ready;
  - you have skill points to spend, or a faction module or faction story is waiting;
  - a freighter is under attack, damaged or waiting in dock;
  - a wingman needs repairs, or a passenger is due within two jumps;
  - patrols want you, or a battle for this station waits for you to pick a side.
- **Left** and **Right** move between the groups, on the keyboard and on a controller's
  directional pad. **Up** and **Down** move within them.

## Speed and polish

v3.71 adds no new features. It is a review of the whole game: faults fixed, drawing made
faster and the look refined.

- **Fixed crash:** above 1280x720 the game stopped when a cloaked ship, or a decoy, came into view.
- **Faster:** menus and the sector map take about half the time to draw that they did. Flight
  is only a little quicker. The figures are in `VALIDATION.md`.
- **Planets** are round worlds with clouds, craters, bands and sometimes rings.
- **Screens** have softly shaded cards with smooth corners, icons on the station and title
  buttons, and the view outside, out of focus, behind them.
- **Sites:** no two wrecks or asteroid fields lie at the same angle any more.
- **Two notices** can show at once in flight, so you no longer miss one that is quickly
  followed by another.
- **Fixed:** after a mystery signal's recording saved your ship, its weapons and flight
  commands did not work for 2.5 seconds. You now also get a short recovery shield.

## Mystery signals

Every six to nine jumps an unknown signal turns up in the system you arrive in, marked with
violet rings. Fly to it and press Interact. Each of the eight finds asks you to choose, and
each happens only once in a campaign.

- **Not everything is what it seems.** A stranded crew may be bait. A scan costs 40 energy
  and gives you a clue, but no verdict.
- **Choices come back.** Some results arrive several jumps later: thanks, a reward, bad news
  or a theft.
- **Some stay.** You can gain an engineer who repairs your hull, a voice that marks hidden
  sites, a better name with passengers or a recording that saves your ship once. You can also
  gain a raider grudge or a relic that cultists want back. **Signals [X]** at a station lists
  what is with you now.
- You can close the screen and decide later. Jumping away without an answer counts as moving
  on, which can have consequences too.
- New Game+ starts with new signals and without the old consequences.

## Passengers

People at stations pay for a flight, and each wants something of their own. Open
**Passengers [Y]** at a station and take them aboard. They pay when you dock where they are
going.

| Wish | What they want |
|---|---|
| Smooth ride | Lose no more than 15% of your hull in total |
| In a hurry | Arrive within 3 minutes of flight |
| In hiding | Do not enter one faction's territory |
| Sightseeing | Fly around a certain system for 45 seconds |
| A show | See you destroy 3 hostiles |
| Hunted | Beat the bounty hunters who follow them |

- Ships have two to four berths by the size of the hull's hold (220 and 400 units), so you
  can combine passengers. Their wishes may not fit together.
- Everybody also wants to arrive within 8 jumps.
- A satisfied passenger pays the full fare and gives +2 standing with the faction where they
  boarded. Break the wish, or arrive before it came true, and they pay 40%.
- The travel chart marks destinations (**Passenger**), places to see (**Sights**) and
  territory to stay out of (**Avoid**).
- Bounty hunters come after your first jump. If you jump away they find you again. Two come in
  the safest systems and five in the most dangerous; from difficulty 2 an elite leads them.
- If you lose your ship, your passengers are rescued but do not pay.
- Three people wait at each station; new ones arrive every 6 jumps. You need to know at least
  two stations.

## Your own freighters

Hulls you own but are not flying can earn credits. Open **Freighters [F]** at a station to
hire a captain, choose a ship and a route, and set sail.

- **Captains are earned.** Each faction lends you one captain once it respects you
  (standing 50). Hire at one of its stations for 1,000 credits. If your standing falls below
  50, the captain finishes the trip and stays in dock until you win it back.

| Faction | Captain | Strength |
|---|---|---|
| Frontier Union | Convoy captain | Half the risk of raids |
| Helix Research | Broker | Earns 15% more |
| Belt Cooperative | Hauler | Fits 25% more cargo |

- A route starts at a station the captain's faction holds and goes to any other station you
  know. Pay depends on the hull's hold and speed, the distance and the real price differences
  between the two stations. The screen shows it before you set sail.
- The captain keeps 40% of the profit, or 25% once you are allied (standing 80).
- Voyages advance while you fly, for up to five minutes in each system. Docked or idle time
  does not count.
- Raiders attack some trips, more often where there is unrest. You have three jumps to reach
  the system, marked **SOS** on the travel chart. Your ship is crippled there and cannot run.
  Drive the raiders off and the trip goes on, with +3 standing. If you stay away, the captain fights alone; tough hulls do better.
- A lost fight costs the cargo and a repair bill. You never lose the hull.
- You cannot fly a hull while a captain has it. Recall it at any station.
- Freighters stay behind when you start New Game+.

## Warlord rematches

A warlord you have beaten comes back and calls you out. Open **Warlords [V]** at any
station, choose one and accept the challenge. It names a system; go there and fly to the
marked spot. The warlord attacks when you come close.

- Each one has a new move from the start and a **second phase** when badly damaged: it
  regains its shield, calls two escorts and uses a harder move. Every move is marked
  before it hurts you:

| Move | What to do |
|---|---|
| Broadside | A fan of seven shells along the marked cone. Leave the cone or slip between them. |
| Ramming charge | Rams along the marked line. Step aside. |
| Mine ring | Five mines close around you. Fly out between two of them. |
| Shrapnel ring | Shots in every direction but one. The gap in the warning ring is the safe side. |
| Void rain | Bursts fall where you are heading. Keep turning. |
| Sweeping lance | A long beam swings across you. Fly the way it turns, or get out of its reach. |
| Turning cross | Four beams turn around it. Fly with them, or get out of reach. |
| Firestorm | Fire runs out towards you in a widening wedge. Leave it sideways. |

- The Hollow Prophet is shielded in its second phase until you destroy both beamships.
- There are five ranks. Each win makes the next rematch harder and pays more, from 1,500 to
  5,500 credits, then 2,500 for repeating the last one. A beaten warlord needs four jumps
  to rebuild.
- The third win against a warlord earns its **Mk III trophy**, which also makes ship
  abilities ready 10% sooner. A rematch counts for the Mk II trophy too.
- Jumping away, docking or losing your ship ends the fight. The challenge stays open, and
  withdrawing costs nothing.
- Warlords aim further ahead of you with each rank. Change direction often.
- The combat simulator offers every rank you have reached as practice.
- Wins and Mk III trophies carry over to New Game+.

Warlords met at boss sites and in overrun systems fight as before.

## Ship abilities and three new ships

Every ship has a special move on its own key: **5** (rebindable as *Ship ability*). The Umbra
has a second one on **6** (*Second ability*). The buttons above the flight controls show
whether it is ready, and can be clicked too.

| Ship | Ability | What it does | Energy | Ready again after |
|---|---|---|---:|---:|
| Rustwing | Patch up | Mends 40% of the full hull in 4 seconds, up to 70%. | 15 | 36 s |
| Viper | Overdrive | 6 seconds: 35% faster, fires much faster, shots cost half the energy. | 15 | 32 s |
| Mule | Decoy | Drops a decoy that hostiles attack instead of you, for 9 seconds or until it breaks. Bosses ignore it. | 20 | 30 s |
| Bulwark | Brace | 5 seconds: only a third of all damage gets through, at half speed. | 15 | 30 s |
| Horizon | Flash pulse | Silences hostile guns within 800 m for 5 seconds (bosses half as long) and breaks cloaks. | 30 | 34 s |
| Kestrel | Blink | Jumps 420 m the way you fly, or aim when you are still, and restores 15% of your shield. | 25 | 13 s |
| Prospector | Blast charge | Throws a mining charge the way you aim. Near a hostile, or after 1.5 seconds, it blasts all within 210 m. | 20 | 18 s |
| Magpie | Tractor beam | 5 seconds: pulls in loot within 1200 m. The nearest hostile within 650 m can neither move nor fire, unless a boss. | 20 | 26 s |
| Bastion | Siege mode | 8 seconds: +50% damage, +35% range and 30% less damage taken, but you cannot move. | 20 | 30 s |
| Shrike | Missile salvo | Fires six missiles at once, spread over the hostiles in front of you within 900 m. | 20 | 24 s |
| Umbra | Cloak | 9 seconds unseen: hostiles lose you, bosses too. Firing ends it, and that first shot does double damage. | 30 | 26 s |
| Umbra | Jammer | 9 seconds: hostiles within 900 m aim wide, so most of their shots miss. | 25 | 30 s |
| Hive | Launch drones | Three fighter drones attack hostiles near you for 20 seconds, or until they are shot down. | 30 | 38 s |
| Paragon | Rally | Restores 35% of all shields, yours and your wing's. 8 seconds: +20% damage for you, +60% for wingmen. | 30 | 42 s |

- Press the key again to end Brace, Siege mode or Cloak early.
- The waiting time starts when you use the ability. Docking makes every ability ready.
- The shipyard's **Ability** tab describes each ship's move before you buy it, and the
  combat simulator lets you try any of them for free.
- On a controller, clicking the right stick uses the ship ability. Return beacon moved to
  Back / View, and Help has no button. If you have changed your controller buttons before,
  they stay as they were: assign the new actions under Settings.

**New ships**, at every shipyard:

- **Umbra Stealth Cutter:** hostiles notice it at 60% of the usual range, less still in a
  nebula. Its cloak makes everyone lose sight of it, and its jammer spoils their aim. Patrols
  cannot scan a cloaked ship. Bosses, hunters, raiders and story attackers that already
  expect you are not fooled by the small signature, only by the cloak.
- **Hive Drone Carrier:** tough and slow, with three fighter drones that do much of its fighting.
- **Paragon Command Ship:** its wingmen hit 15% harder, and Rally helps the whole wing.

## Combat simulator

Every station has a combat simulator: **Combat simulator [T]** in the station menu. Pick a
hostile you have fought before and practise against it. Nothing there counts. Your ship,
wingmen, cargo, credits and statistics are the same afterwards, whether you win or lose,
and a loss does not end an ironman campaign.

- **Opponents:** any hostile or boss you have fought, one to six of them, at threat 1 to 10.
  One can be an elite, once you have destroyed an elite. A Raider Scout is always available.
- **Hazards:** those of the systems you have discovered, or none.
- **Ship and weapons:** fly your own ship, or borrow any hull with its specialist fit. Any
  weapon can be tried in any slot, owned or not, if the ship has the power and CPU for it.
- **Wingmen:** bring yours or fight alone. Pilots who are disabled stay out.
- **Results:** time, damage dealt and taken, and hits per weapon for your last five fights,
  so you can compare. They are gone when you close the game or load another campaign.

The simulator's third tab is the [survival arena](#survival-arena).

Pause to restart the fight or end it. Scanning, the maps, travel and saving are off until
then. If you quit during a fight, the game returns to your campaign first, so you can save.

## Captain's log

The game now keeps a diary of your campaign. Open it from **Pause > Captain's log** or the
button at the top of the exploration journal **[K]**. Each entry has the time into the
campaign and the system you were in.

| Kind | What is written down |
|---|---|
| Travel | The start of the campaign and your first visit to each system |
| Battles | Warlords and other bosses you defeat, ships you lose and to what, offensives you joined, raids on your outpost |
| Stories | Every step and ending of Silent Forge, Long Echo, the faction stories and The Last Lantern |
| Ship | New hulls, finished research, wingmen who join or leave, your outpost, Mk V weapons, fabricated and faction modules |
| Milestones | Achievements, pilot levels, challenge results, and round numbers of kills, contracts, jumps, credits and more |

Show one kind or all of them, newest or oldest first. The log holds 500 entries; after that
the oldest make room, but the first always stays. New Game+ starts a new log. When an ironman campaign
ends, you can still read its log from the "Campaign over" screen before you leave it.

A campaign from an older version starts its log when you first load it. What happened
before is not filled in.

## Ship paint

Dock and open **Shipyard [4] > Paint shop**. Paint is free, changes nothing but looks, and
can be changed as often as you like. Every ship you own keeps its own finish.

| Part | Choices |
|---|---|
| Hull | The factory finish or 11 colors |
| Marking | Stripes, wings, nose, bands or arrows, in any of the 11 colors. Works on a factory hull too |
| Engine | 9 colors for the flame, its glow and the trail |
| Trail | Normal, long, twin or sparks |

**Use on every ship I own** copies a finish to the rest of your fleet, and **Factory
finish** brings back the original. Windows and lights keep their own colors. Hired wingmen
and other ships are not repainted. Your paint is saved with the campaign and comes along
into New Game+.

## The Ashfall

A second region: five systems beyond Silent Halo, with their own hazard, raiders and
warlord. It is not on the chart until you follow the story that leads there.

**The Last Lantern.** Beat any warlord (a new game+ campaign that kept a trophy counts),
dock at any station and open **Travel [5] > Uncharted**. The story sends you to a dead
beacon in Silent Halo; its log holds the way in. From there you light a station's beacon,
close three star taps, fight the region's warlord and decide what becomes of its furnace.
**Track objective** shows each step in flight. You can leave a fight and start it again.

| Ending | You receive |
|---|---|
| Light the star | 1,500 credits, +15 standing with every faction and the **Captured Star** (rig: +60 energy, +10 energy/s, +8% energy weapon damage) |
| Sell the furnace | 5,000 credits |

| System | Difficulty | Hazard | Station |
|---|---|---|---|
| Lantern Rest | 3 | Clear | Yes |
| Cinder Drift | 4 | Gravity Wells | |
| Kilnmouth | 4 | Radiation | Yes |
| Pale Anchor | 5 | Gravity Wells | |
| The Grate | 5 | Gravity Wells | |

Both stations trade, offer contracts and change hands like any other. **Sector travel**
and the route planner show one region at a time: use the Frontier and Ashfall buttons
above the list. The number keys follow the region shown.

**Gravity wells.** A dead star pulls in ships, loot and hostiles within 360 m. Your
engines are always stronger, even at the edge of the dark middle, but shots bend as they
pass and the middle swallows them. Anything in the middle takes 16 damage a second. Wells
show as orange rings on the tactical map and keep clear of sites and stations.

**The Ashen.** *Rakers* are fast flankers. *Anchors* hold you on a tether within 390 m and
drag you towards them: get out of range or destroy them first. Their warlord, the
**Stoker**, throws gravity wells. Each shows a ring first, pulls, then bursts: be 130 m
from its middle by then. Its trophy, the **Stoker's Ballast**, makes you immune to wells
and tethers.

The old frontier is unchanged, and challenge runs still ask for its four warlords only.

## Boarding

You can knock out a hostile's engines instead of destroying it, then take what is aboard.

**Disabling.** Shoot a ship's shields down (to 10%) and its hull to 45% or less, get within
340 m and press **Interact**. It takes 25 energy and never misses. It works on ordinary
raiders, drones, cultists and sentinels, elites included, but not on bosses or faction
ships. A disabled ship counts as destroyed for contracts, score and bounties, but drops
nothing yet.

**Boarding.** The ship explodes 32 seconds later. Fly within 170 m, press Interact and
choose a job. The boarding screen stops the clock; the work itself does not:

| Job | Time | What you get |
|---|---|---|
| Empty the hold | 7 s | Its loot, more than it would have dropped. Raiders sometimes carry contraband |
| Copy the computer | 6 s | Research data and the place of a site you have not found, or a new system |
| Capture the crew | 9 s | 2 to 4 captives (raiders and cultists only), 6 at most aboard |

Do as many as time allows, in any order. Work stops while you are out of range and goes
on when you return. Other hostiles keep shooting, so finish them first. When the ship
explodes, be 230 m away; it then leaves its usual wreck.

Captives are handed over when you dock at any station: 40 to 100 credits each by system
difficulty, and some standing. They escape if you lose your ship. The **Boarding Bay**
(utility module, 1,100 credits) makes jobs 60% faster and holds 6 more captives.

## Smuggling

Each station faction makes something that the other two ban:

| Good | Made and sold by | Price | Sells elsewhere for |
|---|---|---|---|
| Combat stims | Helix Research | 34 | 78 to 97 |
| Military codes | Frontier Union | 42 | 97 to 120 |
| Raw isotopes | Belt Cooperative | 26 | 60 to 74 |

Buy it at its maker's stations and sell it anywhere else, under Cargo exchange [6] >
**Black market**. A station has 14 units of a good, or wants 14, and 2 come back with each
jump you make. Contraband uses cargo space, and Smuggler Caches hold 4 to 8 units.

**Inspections.** Patrols stop ships that carry goods their faction bans. One often meets
you as you arrive, less often where there is no station or more unrest, and any patrol you
pass within 650 m may stop you too. It follows you and scans you for 6 seconds, counted
while you are within 420 m. You can:

- **Outrun it.** Stay out of its reach for 18 seconds, or get 950 m away. It flies at
  225 m/s. Getting away, or jumping, costs 2 standing.
- **Hide the goods.** A **Smuggler's Hold** (utility module, 900 credits) hides 10 units,
  the most valuable first. If the scan finds nothing, you are free to go.
- **Hand them over** before the scan ends (press Interact). That costs nothing else.

If the scan finds contraband, choose:

| Answer | What happens |
|---|---|
| Hand it over | You lose what it found, pay half its value (100 credits at least) and lose 4 standing |
| Offer a bribe | About a third of its value. Works half the time, more often with good standing; if not, you lose the bribe and pay the fine as well |
| Break away | You keep everything, lose 8 standing and are wanted: the patrol attacks |

You cannot dock during an inspection. A nebula shortens the patrol's reach, and a patrol
that has to fight lets you go. Patrols of a faction that already wants you attack instead.
If you lose your ship, the contraband is gone.

## Living traffic

You are no longer the only honest pilot out here. Civilian ships of the three station
factions fly their own routes in every system, in their faction's colors: blue for the
Frontier Union, pale teal for Helix Research, orange for the Belt Cooperative.

| Ship | What it does | What it offers |
|---|---|---|
| Trader | Crosses the system, calling at the station or beacon | Sells its cargo at the base price |
| Miner | Works a real deposit, then carries the ore home | Sells its ore; follow it to find the deposit |
| Patrol | Circles the station and fights hostiles near it or you | Marks a site you have not found |

Fly within 230 m of a ship and press **Interact** to hail it. If a station or site is
also in reach, select the ship first (right-click). Contacts [J] has a Traffic tab, and
the maps show traffic as diamonds (layer 5). The more unrest in a system, the fewer
ships dare to cross it; an Overrun system has a patrol at most.

**Ambushes.** Every few minutes hostiles go after a trader or miner. A distress call
names it, and an orange arrow points to it. Hit the attackers, or have your wing do it, and
its faction pays 100 to 260 credits by system difficulty and +3 standing if the ship
survives. If it is lost, half its cargo drifts free. No ambush starts during the first
flight, escorts, outpost raids, station battles or a story's defense.

**Piracy.** Your shots pass civilian ships by, so you never hit one by accident. To rob
one, hail it and choose *Demand its cargo*. It gives in, or it runs; damage a runner to
half its hull and it drops the cargo. Every robbery costs 10 standing and makes you
**wanted** by that faction:

- Its patrols attack you on sight, and its crews will not deal with you.
- It lasts 10 jumps, or until you pay the fine (250 credits a robbery, 150 more for each
  patrol you destroy) under Reputation [8] at any station, or lose your ship.
- Destroying the ship costs 8 more standing, and a patrol 6. Neither counts as a kill.
- Word gets around: no new traders or miners arrive until you leave the system.

Stations stay open to you. A hostile that a patrol destroys without your help gives no
loot, score or experience, but still counts for contracts.

Statistics count ships saved and robbed, with two new achievements: *Guardian* and
*Pirate*. **Save format 37.** Older saves load and get traffic at once; v3.58 cannot open
saves made here.

## Sharper graphics

The ships, stations and sites were painted at a much higher resolution than the game
was showing. They are now cut from the original paintings again, whole and at full size.

- **Fixed ships:** the cult interceptor and beamship no longer carry pieces of the ship
  next to them. The cult minelayer, drone controller and sentinel probe have looks of
  their own instead of sharing another ship's.
- **Two to three times the detail** on most hostiles, all four warlords, and the Rustwing,
  Viper, Bulwark and Horizon. Holes and ragged edges in several of them are gone. The
  difference shows most at 1440p and 4K.
- **Weapons fire:** every shot has its whole picture instead of the top half. Hostile
  pulse lasers are red; yours and your wing's are blue.
- **Painted effects:** explosions, a shield that flares on the side that was hit, and a
  flash when you arrive from a jump.
- **Bloom:** bright lights such as engines, shots and explosions glow onto what is around
  them. It is on in the Native and Balanced graphics modes up to 2560x1440. At 4K it would
  slow the game down, so there it is off; choose Balanced to have it.
- **Sites:** derelict stations look derelict, supply caches come in three kinds, nebula
  anomalies in four colors, mines look like mines, and loot is a turning crystal.
- Rings and lines are smooth.

**Settings > Accessibility > Reduce flashes** turns off bloom and the painted explosion,
shield and arrival effects. Play, balance and saves (format 36) are unchanged.

## Challenge runs

**New game > Challenge rules** adds optional rules to a new campaign. Turn on any
of them, at any difficulty, with or without ironman:

| Rule | Effect |
|---|---|
| Lone pilot | You cannot hire wingmen |
| Old faithful | You fly the Rustwing Scout and cannot change hull |
| Patchwork | All repairs stop at 60% hull, nanobots included; a recovered ship also returns at 60% |
| Factory guns | You cannot upgrade weapons or fit specialties |
| Against the clock | You have 3 hours of flight time; menus and time docked do not count |

- **The goal** is the same every time: earn a trophy from each of the four
  warlords (Grim Voss, Excavator Prime, the Hollow Prophet and the Warden of Axiom).
- **Results:** four seconds after the last trophy, once the fight is over, a page
  shows your time, losses, accuracy, damage and score. The rules are lifted and the
  campaign goes on.
- **Finished runs** are kept across all campaigns (`challenges.json` beside
  `settings.json`): most rules first, then the fastest. Finishing again from an older
  save of the same campaign keeps only the better time.
- **Pause > Challenge run** shows how you are doing. You can give up there. Giving up
  or running out of time lifts the rules, and the run is not recorded.
- Difficulty is locked while a run is on. New Game+ starts without a challenge.
- Two new achievements: **Challenger** (finish a run) and **Purist** (finish one with
  three or more rules).

The rules are saved with the campaign (**save format 36**). Older saves load without
a challenge, and v3.56 cannot open saves made here.

## Combat log

**Pause > Statistics / achievements** has two new tabs.

**Weapons and ships** adds up the whole campaign:

| Table | Shows |
|---|---|
| Your weapons | Shots, share that hit, damage dealt and kills for each weapon |
| Your ships | Time flown, damage dealt and taken, kills and losses for each hull (the six flown longest) |
| What hurts you | The five hostiles or dangers that did the most damage, and how many ships they cost you |
| Your wing | Damage dealt and taken, kills and times downed for each wingman, plus your outpost's turrets |

**Combat log** lists your last 24 fights: where, how long ago, how long it lasted,
damage dealt and taken, what hurt you most, and what was destroyed. A fight ends
after 3 seconds without damage once no hostile is within 1,400 m, or 8 seconds if
one is. Docking, jumping or losing your ship also ends it.

- Damage is what the target really lost, so a heavy shot into a nearly dead ship
  counts only what was left.
- When your ship is destroyed, the recovery screen says what finished it.
- The figures are saved with the campaign (**save format 35**). Older saves load
  with an empty log, and v3.55 cannot open saves made here.
- A fight still going when you save is not listed, but its damage and kills are
  counted. New Game+ starts a fresh log.

## Smarter wingmen

Hired wingmen now think about what they are doing:

- **Targets:** they go for repair ships first, finish off damaged hostiles, stay
  on a target until it is destroyed and work on it together. They get behind a
  Sentinel Aegis, whose front stops most of the damage.
- **Flying:** they circle their target, steer around asteroids and hold fire when
  rock is in the way. They also aim better, more so with each rank.
- **Falling back:** below 35% hull with their shields nearly gone, they shelter
  behind you, still firing at what is in range, until their shields are back. A
  hostile chasing one may turn on you. Hold position and Form up switch this off.
- **Protecting:** on Escort they also defend a moving freighter, a story site under
  attack or your raided outpost, if you are within 900 m of it.
- **Between fights:** support pilots recharge the other wingman (4 shield a second
  for a rookie) once your own shields are full, and salvagers go and fetch loot
  within 700 m of you.

There is a new order, **Guard**: the wing stays with the freighter, site or outpost
and fights what comes within 700 m of it. It needs you within 1,000 m; fly further
and they come with you.

The flight panel shows when a wingman is retreating, guarding or fetching.
Hiring, wages, ranks and saves (format 34) are unchanged.

## Faction stories

Each civilian faction has a story of its own: four steps, then a decision that
cannot be undone. Open them from **Faction reputation [8] > Story**.

| Faction | Story | What it is about |
|---|---|---|
| Frontier Union | The Quiet Convoy | Somebody is selling the Union's convoy routes |
| Helix Research | The Ninth Sample | A missing scientist, and a sample that nobody listed |
| Belt Cooperative | Deep Claim | Mining drones that will not let their crew back in |

- You need Trusted standing (20) to accept a story at one of the faction's
  stations, and Respected (50) for its last two steps.
- Steps are scans, deliveries, a one-minute defence and a fight with a named ship.
  Each pays 400–1,300 credits and 5 standing.
- **Defence:** attackers come at the start and after 20 and 40 seconds. If the site
  is lost, or you leave the system, approach it again to restart.
- **Fight:** the ship keeps its damage if you retreat. It is still there when you
  return.
- **Decision:** back the faction for 1,500 credits, +15 standing, +2 hold at its
  stations and a module you cannot buy. Or sell it out for 4,000 credits and +15
  standing with a rival, at the cost of 20 standing.

| Module | Slot | Effect |
|---|---|---|
| Convoy Bulwark (Union) | Rig | +90 hull, +45 shield |
| Sample Resonator (Helix) | Utility | +14% energy weapon damage, +5 energy/s |
| Deep Claim Winch (Belt) | Utility | +25% mining and salvage rate, +90 cargo |

- You can have all three stories open at once. **Track objective** chooses which one
  shows in flight; tracking a mission or operation replaces it.
- Finishing all three earns the new **Three banners** achievement.

## Your outpost

Build one base of your own in a system without a station: Ebon Reach, Axiom
Gate, Kestrel Drift, Mara's Wake, Black-6 or Silent Halo.

- **Build:** fly to the system with 4,000 credits, 80 ore and 60 scrap aboard,
  then open Travel [G] > Outpost > Build outpost here. It appears a short flight
  from the jump beacon.
- **Use:** fly up to it and press Interact [E] to store materials, repair your
  ship with scrap (4 hull each), and save. It also shelters you from radiation.
- **Upgrade:** each module has three levels. Level 2 costs twice as much as level
  1, and level 3 three times as much.

| Module | Each level | Level 1 cost |
|---|---|---|
| Storage | Holds 400, 800, then 1,600 units (200 without it) | 800 credits, 30 scrap |
| Refinery | Turns 10 stored ore into 6 parts of your choice on every jump | 1,500 credits, 40 ore, 8 engine parts |
| Turrets | One more turret, firing at hostiles within 900 m | 1,200 credits, 30 scrap, 8 weapon parts |
| Plating | +400 hull (800 without it) | 1,000 credits, 40 ore, 8 shield parts |

- **Defend:** raiders head for it about every 9–13 jumps. You have 3 jumps to get
  there; they attack 6 seconds after you arrive. Beating them pays 120 credits
  plus 80 per difficulty step.
- If you miss a raid or leave during one, the turrets decide it: they hold 35%,
  60% or 80% of the time at levels 1, 2 and 3. A held raid costs 20% of the hull.
  A lost one costs 50% of the hull and a fifth of the stock.
- At zero hull the outpost is offline: no turrets, refinery or new raids until you
  repair it with scrap (10 hull each). It is never destroyed and keeps its modules.
- Dismantling an empty outpost returns 2,000 credits, so you can build elsewhere.
  New Game+ starts without one.

## Specialist hostiles

Each hostile family has a specialist that calls for a different answer. The
first time you meet one, a message tells you how to deal with it.

| Ship | What it does | What to do |
|---|---|---|
| Raider Stalker | Cloaks for 5.5 seconds between attacks and slips closer, behind rocks in an asteroid belt. While cloaked it is off your maps and cannot be targeted | Scan, or hit it, to break the cloak |
| Repair Tender | Stays back and repairs the most damaged ship within 420 m by 5% a second, but not bosses | Destroy it first |
| Cult Siphoner | Within 380 m it drains your energy down to 35% and feeds its own shields | Break away, use the kinetic cannon, or destroy it |
| Sentinel Aegis | Its front shield stops 60% of every shot. It turns slowly | Get round behind it |

- They replace some ordinary hostiles in systems of difficulty 2 and up, and one
  ship at some sites of threat 2 and up. There are as many hostiles as before,
  and Vesper-9 and Ebon Reach patrols have none.
- They drop two extra pieces of loot. Contracts never ask for them.
- A target that cloaks is selected again when it shows itself.
- Aim assist now hits ships that are pinned against the edge of a system.

## Hazards

A system's hazard now changes how you fly there. The flight display counts down
to anything about to happen, and **Sector travel** says what a hazard does before
you jump.

| Hazard | Where | What it does |
|---|---|---|
| Asteroid Belt | Kharon Belt, Kestrel Drift | Drifting rocks stop every shot, yours and theirs, so use them as cover. Hitting one faster than 140 m/s hurts |
| Nebula | Delta Crown, Axiom Gate, Helix Grave | Scans and sensors reach 25% less, but hostiles notice you at 605 m instead of 1,100 m. Firing on one wakes it |
| Radiation | Riftward, Black-6 | Every 46 seconds, after a 6-second warning, a 6-second wave drains shields, yours and theirs. Without shields you lose 4 hull a second. Stations shelter you within 340 m |
| Gravity Wells | The Ashfall | See The Ashfall |
| Ancient Signal | Mara's Wake, Ardent Spur | Every 40 seconds, after a 5-second warning, a pulse leaves you at most 35% energy and silences hostile guns nearby for 4 seconds |
| Clear | Vesper-9, Ebon Reach, Silent Halo | Nothing |

- Bosses always notice you in a nebula. So do battle waves and the ships that
  attack a freighter you escort.
- Rocks show as grey dots on the maps when near. Flight commands do not steer
  round them; ships slide off instead of sticking.
- Waves and pulses start again from calm when you arrive or load.
- Vesper-9, Kharon Belt, Riftward, Kestrel Drift and Helix Grave have a different
  hazard and sky than before: no system had an asteroid belt, and nebulae were in
  five of the twelve. Older saves get the new hazards when loaded. Sites, stations
  and hostiles are where they were, and the save format is unchanged (31).

## Weapon upgrades

Raise any weapon you own from Mk I to Mk V, then give it one specialty. Open
**Weapon upgrades [U]** at a station, or press **U** in the equipment bay.

Each mark adds 5% of the weapon's base damage (+20% at Mk V):

| Mark | Credits | Weapon parts | Research data |
|---|---|---|---|
| II | 800 | 4 | |
| III | 1,800 | 8 | |
| IV | 3,500 | 12 | 10 |
| V | 6,000 | 16 | 20 |

A Mk V weapon can take one specialty for 3,000 credits, 6 weapon parts and 3
alien fragments. Choosing another later costs the same again.

| Specialty | Effect |
|---|---|
| Rapid cycling | 20% shorter cooldown |
| Overpenetrator | +8% damage, and a shot flies on to hit one more ship behind the first |
| Long barrel | +25% range, +15% shot speed |
| Cold capacitors | +8% damage, 40% less energy a shot |

Credit prices are for common weapons. Rarer ones cost more: uncommon +15%, rare
+30%, epic +50%, legendary +80%. Good standing with the station's faction lowers
them. Upgrades stay with the weapon on every hull; New Game+ starts with new
weapons. Mission reserves are never spent.

The station's Journal / fabrication button is now **Journal [K]**; fabrication is
still inside it.

**Save format 31** (adds the upgrades): v3.49 and older cannot read it; format
2–30 saves start with every weapon at Mk I.

## Accessibility

**Settings > Accessibility** gathers these options on one page. Each applies at
once and is remembered for every campaign. All the new ones are off by default.

| Option | What it does |
|---|---|
| Text size | 100%, 115% or 130% (moved here) |
| Colors | Standard and two color-blind friendly palettes (moved here) |
| High contrast | Black panels, brighter secondary text and outlines, and a dimmer sky |
| Reduce flashing | Explosions, hits and shots lose their bright flash; engines and station lights stop flickering. A boss charging a shot still glows as a warning |
| Sound captions | Names combat sounds in flight and their direction: "[Explosion, upper left]". Covers bosses charging, explosions, weapons fire, hits and the hull alarm |
| Messages stay | Notices and captions stay 1, 1.5 or 2 times as long |
| Fire | Hold, or press once to start and again to stop. The weapon shows ON while firing; opening a menu stops it |
| Flight speed | 100%, 85%, 70% or 50%. Slows everything in flight; menus and rewards are unchanged |

Labels on buttons you cannot use yet are easier to read, and text that was cut
off at 130% in the cargo exchange and target panel now fits. Saves are unchanged
(format 30).

## Operation Long Echo

A second story operation opens when Silent Forge is complete. The survey crew's
evacuation ship, Tern, never reached a port; you go looking for her. Press **O**
or use **Story contract** on the mission board, both of which now open whichever
operation is current. *This section contains spoilers.*

| Step | Where | What to do |
|---|---|---|
| Accept | Home station (Vesper-9) | Pays 300 cr |
| 1. Follow the echo | Kharon Belt, Ebon Reach, Delta Crown | Scan a relay buoy in each, in any order |
| 2. Build a receiver | Home station | Deliver 6 shield parts and 4 engine parts (reserved for you, like Silent Forge materials); pays 400 cr |
| 3. Hold the array | Mara's Wake | Scan the array, power it up and stay within 450 m for 60 s while three groups attack. Leaving pauses it; progress is kept |
| 4. Find the silence | Silent Halo | Scan the source, approach and engage |
| 5. Break the Hush | Silent Halo | A new boss that takes only a fifth of all damage while any of its three nodes stands. It rebuilds two nodes once, at half hull. You can retreat and return |
| 6. What the crew left | Home station | Decide what becomes of the platform's core |

The decision is permanent for the campaign:

| Choice | You receive |
|---|---|
| Open the channel | 1,000 cr, +15 standing with every faction, **Echo Lens** (utility: +65% scan range, 30% shorter scan cooldown) |
| Keep the core | 1,000 cr, **Quiet Core** (rig: +7 shield/s, +7 energy/s) |
| Sell the core | 4,000 cr |

Each ending also gives 300 pilot XP and the new **Long echo** achievement. The
fight is about as hard as Grim Voss or the Hollow Prophet.

**Save format 30** (adds the operation): v3.47 and older cannot read it; format
2–29 saves start with it not begun.

## Pilot skills

Your pilot now earns experience (XP) and levels up. Each level needs 250 XP
more than the last (level 25 at most), and every level after the first gives a
skill point.

| Activity | XP |
|---|---|
| Destroy a hostile / elite / boss | 12 / +40 / +150 |
| Save a ship from an ambush | 25 |
| Claim a contract (escort, rush or strike) | 50 (+30) |
| Win a battle for a station | 120 |
| Record a discovery | 25 |
| Jump to another system | 4 |
| Mine or salvage / sell cargo | 0.5 / 0.4 a unit |

Spend points from **Pilot [P]** at a station (highlighted while points are
waiting) or **Pause > Pilot skills**. Eight skills have three ranks each:

| Skill | Each rank |
|---|---|
| Gunnery | +4% weapon damage |
| Shield tuning | +6% shield capacity and recharge |
| Hull engineering | +6% hull |
| Piloting | +4% top speed |
| Capacitor management | +6% energy capacity and recharge |
| Scanning | +10% scan range, 8% shorter scanner cooldown |
| Prospecting | +10% mining and salvage rate |
| Hauling | +8% cargo capacity |

Skills apply to every hull you fly, show in fitting previews and carry into
New Game+. Retraining at a station refunds every rank for 150 credits a rank.
In the economy simulation an hour of play reaches about level 7 doing
contracts, 5 hunting bounties, 4 trading and 3 mining; all 24 ranks need level
25.

**Save format 29** (adds the pilot record): v3.46 and older cannot read it;
format 2–28 saves start a level-1 pilot.

## Elite hostiles

Outside the starting systems, a hostile can now arrive as an **elite**: 5% of
new hostiles at difficulty 2, rising 2.5% per step (12.5% at difficulty 5), and
only one alive per system. Bosses, summoned ships and offensive waves are never
elite.

An elite has 1.5 times the hull and shields of its kind, three times the score
and one trait, shown in its name:

| Trait | Effect |
|---|---|
| Armored | Twice the hull, half as much shield again |
| Swift | 40% faster and fires a third more often |
| Deadeye | 40% more damage and 20% more range |
| Regenerating | Repairs 3% of its hull a second after 3 s without a hit |
| Volatile | Explodes when destroyed: 30 damage within 200 m |

Elites are announced when they appear and fly with a gold ring and their name
over them; the contacts list and target panel call them Elite. Destroying one
pays a bounty of 120 + 80 × difficulty credits and 2 + difficulty ÷ 2 research
data, and drops two extra pieces of loot. Campaign statistics count elites
destroyed, and the new **Elite hunter** achievement asks for ten. In the economy
simulation, a 30-minute bounty patrol now earns 20,790 cr/h (16,440 before).

**Save format 28** (adds elites and their statistic): v3.45 and older cannot
read it; format 2–27 saves have no elites until new hostiles appear.

## Sector news

Dock at any station and open **Sector news [N]** to read what has happened
across the frontier, newest first, with how many jumps ago each report came in:

| Report | Posted when |
|---|---|
| Battle | An offensive begins, and when it is won, lost or runs out of time |
| Territory | A station changes hands through contracts or unrest |
| Unrest | A system you are away from turns Contested or Overrun |
| Market | A charted station runs short of a trade good |

The station menu counts the reports you have not read, and new ones are marked on the news screen. The feed
keeps the last 40 reports.

**Market shortages.** After each jump there is a 30% chance that a charted
station elsewhere runs short of one trade good. For 8 jumps it pays 40% more
for it (and has none to sell). Up to two shortages run at once, one per
station. Each shows on the news screen with its price, the jumps left and the
fuel to get there, and **Add to route** puts the station on your travel route.
The cargo exchange marks a good in shortage, and best-price hints and route
cargo values include it. In the economy simulation, a trade run earns 6,556 cr/h
on average (5,154 without shortages), varying from run to run with the reports.

**Save format 27** (adds the news feed and shortages): v3.44 and older cannot
read it; format 2–26 saves start with an empty feed.

## Faction offensives

Contested stations are now fought over. When a station's hold falls to 3 or
less, the faction that pushed it there (the one whose contract weakened it, or
the rival you stand best with when unrest did) launches an **offensive**: one at
a time, lasting 6 jumps, announced and tracked on the flight panel.

Dock at the station and open **Battle [0]** to fight for the owner or the
attacker. In that system, raiders hired by the other side then attack near the
station in 3 growing waves (3 ships plus half the difficulty, one more each
wave); leaving pauses the battle.

| Outcome | Station | Reward |
|---|---|---|
| You win defending | Owner keeps it, hold +4 | 300 + 150 × difficulty credits, 2+ research data, +12 standing with your side |
| You win attacking | Attacker takes it (hold 5) | The same |
| Nobody settles it | Falls at the deadline if its hold is still 3 or less, otherwise holds | — |

Your standing with the losing side does not drop. Ordinary contracts in the
territory still move the hold during an offensive, and a station that changes
hands ends it. New owners calm their territory, and a station gets 12 jumps of
peace after an offensive, so stations do not flip back and forth.

**Save format 26** (adds offensives): v3.43 and older cannot read it; format
2–25 saves start with none under way.

## Wingman orders

Press **4** (rebindable as *Wingman orders*; give it a controller button under
Settings > Controller > Remap buttons) to cycle the wing's orders, or pick one
from the new Wingmen row of **Flight commands [Z]**:

| Order | What the wing does |
|---|---|
| Escort (default) | Fight hostiles near you, as set by the stance (Engage 700 m, Defend 380 m) |
| Attack target | Everyone attacks your selected hostile, then returns to Escort (skipped when no hostile is selected) |
| Guard (v3.55) | Stay with the freighter, story site or outpost within 1,000 m of you and protect it |
| Hold position | Stay where they are, even as you fly off, and fight whatever comes within weapon range |
| Form up | Keep formation and hold fire, flying a little faster, to slip away from a fight |

The current order shows under your wingmen on the flight panel. Orders return to
Escort when you jump, dock or load.

Wages are now paid per minute of flight instead of per jump (see the table
below), so routes with many short jumps no longer cost more: in the economy
simulation, a 90-minute bounty patrol with two gunners now earns about the same
as flying alone (17,128 against 17,161 cr/h), while contract runs earn more and
lose far fewer ships. Saves are unchanged (format 25).

## Hired wingmen

Dock and open **Wingmen [9]** to hire up to two pilots who fly beside you. Each
station lists three pilots (the list changes every 10 jumps), with the station
owner's own kind of pilot first:

| Role (faction) | Hull / shields | Strength | Fee / wage per minute of flight |
|---|---|---|---|
| Gunner (Union) | 130 / 60 | Twice the firepower of the others | 400 / 4 |
| Support (Helix) | 150 / 110 | Recharges your shields by 3/s within 450 m | 450 / 5 |
| Salvager (Belt) | 180 / 70 | Tows loot within 450 m of it over to you | 350 / 3 |

- **In flight** wingmen keep formation behind you, attack hostiles near you
  (stance **Engage**, 700 m, or **Defend**, 380 m) and draw some of their fire:
  hostiles go after whichever ship is closest. Their kills count as yours for
  missions, score and loot. Names and hull bars show beside each ship and under
  your status panel.
- **Ranks:** 12 kills make a Veteran, 35 an Ace: +25% / +50% hull, shields and
  damage, with wages ×1.5 / ×2.2. Difficulty 1–2 stations offer rookies, 3–4
  some veterans, 5+ veterans and aces (with higher fees).
- **Costs:** the signing fee follows the station's reputation terms, and pilots
  will not sign while its faction rates you Disfavored. Wages are paid for each
  minute in flight (docked time, menus and jumps are free); a pilot you cannot
  pay leaves.
- **Damage:** shields recharge out of fire and docking repairs hull for free. A
  wingman whose hull fails is disabled; dock anywhere to pay for repairs (30% of
  their fee). Dismissing a pilot is permanent.

**Save format 25** (adds your wing): v3.41 and older cannot read it; format 2–24
saves start with no wingmen.

## Faction territory

The three civilian factions now contest the sector's stations. Each station is
held by one faction, and every system belongs to the territory of its nearest
station. A faction's grip is a **hold** from 1 to 10: stations are founded at 6
(the same owners as before) and a station that changes hands starts at 4.

| What happens | Effect on the station's hold |
|---|---|
| You claim a contract for the owner | +1 (+2 at Respected), up to 10 |
| You claim a contract for a rival | −1 (−2 at Respected); at 0 that rival takes over |
| Unrest in its territory (every 4 jumps, worst system) | −1 at Contested, −2 at Overrun; at 0 the rival you stand best with moves in |

The contract's faction gains in the territory where the work was done. A
faction that takes over after unrest cracks down, calming its whole territory,
so a station does not change hands again until the area is neglected for a
long while.

Who holds a station matters:

- **Prices and terms:** the owner's reputation discount or surcharge applies to
  hulls, equipment and repairs there. A **contested** station (hold 3 or less)
  buys cargo for **10% more**.
- **Contracts:** each board posts five offers, the fifth of the owner's kind:
  Union bounties, Helix surveys or Belt deliveries.
- **Where to see it:** the station header (for example *Belt Cooperative 2/10
  (contested, +10% sale prices)*), the Travel sector list and system details
  (*Union 6/10*, orange while contested), and Faction reputation (*Stations
  held*). Takeovers and weakening holds are announced.

Your standing with a faction does not change when it loses a station, and
claimed faction modules stay yours.

**Save format 24** (adds station control): v3.40 and older cannot read it;
format 2–23 saves start with the founding layout.

## New Game+

Defeating the **Warden of Axiom** unlocks **Pause > New Game+**. The last page of the
[epilogue](#the-last-watch) offers it too. It restarts
the sector from Vesper-9 as the next cycle (NG+1, NG+2, …), keeping:

- your **boss trophy** counts and their equipment (fit free in the equipment bay;
  Mk II pieces carry on from where you left off),
- **one hull** of your choice from those you own, with a standard starter fit,
- your **difficulty** and **ironman** setting.

Everything else starts fresh: credits, research, weapons and modules, cargo,
reputation, contracts, Operation Silent Forge, discoveries and statistics.
Achievements are profile-wide and stay. The guided first flight is off.

Each cycle toughens the sector:

| Per cycle | Effect |
|---|---|
| Hostile hull and shields | +40% |
| Hostile damage | +20% |
| Hostile score | +50% |
| Mission credits | +25% bonus when claimed (stacks with Hard's +25%) |

The New Game+ screen shows the next cycle's numbers and lists your hulls (6 a
page). Starting asks for confirmation: outside ironman the old campaign's save
slots are kept, so save first to return to it; in ironman the ironman save
becomes the new campaign. The cycle shows wherever the campaign is named
(pause menu, save browser), for example **Hard / NG+1**. A new achievement,
**New horizons**, marks the first New Game+. Cycles stop at NG+99.

**Save format 23** (adds the cycle to the campaign settings): v3.39 and older
cannot read it; format 2–22 saves load as a first run (cycle 0).

## Controller remap and map cursor

**Settings > Controller / gamepad > Remap buttons** lists the 25 flight actions
a button can carry. Select one, then press a controller button: that button now
does it. A button carries one action, so taking a used button swaps the two
actions (or leaves the old one keyboard-only if the new action had no button);
a notice says which. **Reset buttons** restores the standard layout. The sticks,
triggers and **Start** (Pause) keep their roles, and Start cancels a pending
assignment. Menu buttons (A select, B back, D-pad and bumpers to move) are
unchanged. Assignments are saved in `settings.json`; a damaged or inconsistent
set falls back to the standard layout. The guided first flight names your
assigned buttons.

The **system map** no longer needs a mouse. With the map open and a controller
in use, the left stick moves a cursor over the map, its layer buttons and its
target panel:

| Button | On the system map |
|---|---|
| A | Set a waypoint (on an object, its position), or press the map button under the cursor |
| X | Select the object under the cursor as your target |
| Right stick | Pan |
| LB / RB | Zoom out / in at the cursor |
| Y | Center on your ship |
| B / Start / D-pad up | Close the map |

A ring shows which object the cursor would pick, and the map's help line and
target panel switch to controller wording. Moving the mouse hands the map back
to the pointer. Saves are unchanged (format 22).

## Save management

The Save / Load screen has a third tab, **Manage**, listing every slot with
three buttons:

- **Rename** gives a manual slot a name of up to 32 characters, typed on the
  keyboard (Enter saves, Esc cancels, **Use built-in name** clears it). The name
  shows in every save list with the slot's built-in title beside it, and stays
  when you save over the slot. Quicksave, autosaves and the ironman slot keep
  their built-in names.
- **Copy** copies a save into a manual slot: for example, keep an autosave or
  Quicksave from being rotated away. The copy must pass the same check as a
  load; replacing a used slot asks first and keeps its old save as the backup.
  A named save's copy is named "… (copy)".
- **Delete** removes a save and its backup after a confirmation. It also works
  on a slot that only has a backup left.

Ironman saves can be deleted but not copied, and the whole screen stays closed
during an ironman run. Names are kept in `save_names.json` beside the saves;
the save format is unchanged (22).

## Guided first flight

**New game** has a **First flight** toggle, on by default. With it on, the
objective card (bottom left) shows one goal at a time for the opening minutes:

| # | Goal | Done when |
|---|---|---|
| 1 | Take the controls | You fly 450 m from the Vesper-9 station |
| 2 | Come to a stop | The ship is nearly still (Stop ship brakes) |
| 3 | Pulse the scanner | You scan while this goal is shown |
| 4 | Find the ship log | You reach a ship log (J > Discoveries > Approach) |
| 5 | Recover the log | A record is in your exploration journal |
| 6 | Dock at the station | You are docked at any station |
| 7 | Take a contract | Any contract or Operation Silent Forge is accepted |

Goals are checked from what you have actually done, so any route to them
counts, and the card names your own key bindings (or controller buttons once
you use a controller). Each finished goal shows the next one as a notice.
Finishing pays a **100-credit flight-school bonus**. **Skip** on the card or
**Pause > Skip first flight** ends it without the bonus.

Progress is saved with the campaign. **Save format 22**: v3.36 and older cannot
read it; format 2–21 saves load normally with the first flight off.

## Economy and balance pass

v3.36 rebalances credits after a headless simulation of every way to earn them
(see `tools/economy_sim.py` under Checks). Before this release, hunting patrols
for loot paid several times more than contracts, and difficulty barely changed
income.

- **Contracts pay 50% more.** Bounty, survey, escort and strike contracts and
  the standing missions pay 1.5 times their old base credits (the round-trip
  fuel bonus is unchanged). Haulage still pays by the destination price.
- **Combat loot is trimmed.** A destroyed ship drops 2–4 loot items at any
  threat (it used to be 2–4 plus the system difficulty), credit drops are
  smaller and part/scrap/ore drops grow more slowly with threat. Research data
  and alien fragments are scaled up so their yield per kill is unchanged.
- **Hostiles lead their shots** on Standard (half way) and Hard (fully): they
  aim where a ship flying straight will be. On Relaxed they still fire where
  you are. Change direction to make them miss.
- **Recovering a lost ship costs credits:** 60 + 20 × system difficulty (half
  on Relaxed, +50% on Hard), never more than you have, on top of the existing
  surplus-scrap tow.
- **Haulage and rush deliveries only ask for goods the destination is short
  of**, so they can no longer be filled by buying the cargo where it is handed in.
- **Fuel safety.** The travel confirmation warns when a jump would leave you
  too few credits to reach any station from there, and a ship that cannot
  afford any jump to a station gets a **free emergency tow** to the cheapest
  one (shown as `free tow` in Travel).

Saves are unchanged (format 21). Contracts already on a board keep the reward
they were posted with.

## Statistics and achievements

**Pause > Statistics / achievements** (or **Achievements** on the main menu)
opens the statistics screen. Its *Weapons and ships* and *Combat log* tabs are
described under [Combat log](#combat-log); the other two are:

- **Campaign statistics**: time played, score, hostiles and bosses destroyed,
  ships lost, ships saved and robbed, contracts claimed (and how many were escorts, rushes or strikes),
  credits earned, cargo sold and goods bought, ore mined, salvage recovered,
  scanner pulses, jumps, distance flown, systems discovered, journal records,
  boss trophies and hulls owned. These are saved with the campaign; saves from
  before v3.35 start counting from zero.
- **Achievements**: 33 goals kept across every campaign in your profile
  (`achievements.json` beside `settings.json`), shown with a star and unlock
  date, or a progress bar while the current campaign works toward them. A
  notice announces each unlock. Loading an older campaign that already meets a
  goal unlocks it.

| Achievement | Goal |
|---|---|
| First blood / Ace | Destroy 1 / 100 hostile ships |
| Boss hunter / Trophy case | Defeat a boss / earn the trophies of four different warlords |
| Elite hunter | Destroy 10 elite hostiles |
| Good listener | Find 5 mystery signals in one campaign |
| Five stars | Bring 10 satisfied passengers to their stations |
| Shipping line | Have three freighters under way at once |
| Round two / Nemesis | Win a rematch against a warlord / win a rank 5 rematch |
| Guardian / Pirate | Save 10 ships from ambushes / demand the cargo of 5 ships |
| Smuggler / Boarding party | Sell 100 units of contraband / board 10 disabled ships |
| Contractor / Special operations / Hard bargain | Claim 10 contracts / 5 escorts, rushes or strikes / 10 contracts on Hard |
| Wanderer / Cartographer / Archivist | 25 jumps / every system discovered / 20 journal records |
| Prospector / Scrapper | Mine 300 ore / recover 300 salvage |
| Trader / Merchant | Earn 25,000 credits / buy 200 units of goods |
| Shipwright | Own four hulls at once |
| Silent Forge | Complete Operation Silent Forge |
| Long echo | Complete Operation Long Echo |
| Three banners | Finish the story of every faction |
| Lamplighter | Finish the story of the Ashfall |
| The last watch / Everyone came | Decide what becomes of the gate / hold it with all seven allies |
| New horizons | Begin a New Game+ after defeating the Warden of Axiom |
| Challenger / Purist | Finish a challenge run / with three or more rules |
| Iron will | Play an ironman campaign for an hour |

## Color-blind friendly palettes

**Settings > Accessibility > Colors** cycles three palettes, applied at once and remembered:

| Palette | For | Good | Warning | Danger |
|---|---|---|---|---|
| Standard | typical color vision | green | yellow | red |
| Red-green safe | protanopia, deuteranopia | blue | pale yellow | vermillion |
| Blue-yellow safe | tritanopia | yellow-green | sand | pink-red |

The palette recolors notices, map contacts, cleared and unresolved sites,
rarities, resources, and the hull bar. Chips beside the button preview good,
warning, danger and info. Meaning never depends on color alone: the minimap
now uses the tactical map's shapes (triangles for hostiles, squares for
stations and beacons, circles for sites and loot). The palettes are checked in
the test suite by simulating each color vision type. Saves are unchanged.

## Gamepad support

Plug in an Xbox, PlayStation, Switch Pro or other SDL-supported controller at
any time. Buttons below use Xbox names; other controllers use the buttons in the
same positions. Mouse and keyboard keep working alongside it.

| Control | In flight | In menus |
|---|---|---|
| Left stick | Move (analog thrust) | Move focus (hold to repeat) |
| Right stick | Aim (a ring marks the aim point) | — |
| Right / left trigger | Fire / boost | — |
| A / B / X / Y | Interact / mine or salvage / scan / cycle weapon | Select / back / — / — |
| LB / RB | Nearest hostile / cycle hostile | Previous / next page |
| D-pad up / right / down / left | System map / travel / navigation / flight commands | Previous item / next page / next item / previous page |
| Start / Back (View) | Pause / return beacon | Back / — |
| Left / right stick click | Stop ship / ship ability | — |

Until you use the right stick, the ship faces where it flies; moving the mouse
returns aiming to the pointer. In menus the first press shows a highlight before
anything moves or is selected, and confirmations start on **Cancel**. Flight
buttons send the key bound to their action. (Since v3.39 the buttons can be
remapped and the system map has a controller cursor; see above.)
**Settings > Controller / gamepad** shows connected controllers, turns controller input off, and sets the stick dead
zone (15/25/35%). Unplugging the controller in flight pauses the game. Save
files are unchanged (format 20).

## Difficulty and ironman

**New game** now opens a campaign screen: choose **Relaxed**, **Standard** or
**Hard**, optionally turn **Ironman** on, then **Start**.

| Difficulty | Hostile damage | Hostile aim | Recovery fee | Cargo left in your wreck | Mission credits |
|---|---|---|---|---|---|
| Relaxed | 60% | where you are | half | a quarter | as posted |
| Standard | 100% | half-way lead | standard | half | as posted |
| Hard | 140% | full lead | +50% | three quarters | +25% bonus on claim |

Outside ironman, **Pause > Difficulty** cycles the three at any time. The
choice is saved with the campaign; older saves load as Standard.

**Ironman** campaigns keep one save, the **Ironman campaign** slot
(`ironman.json`). The game writes it at every autosave checkpoint (even with
autosaves off), when you quit, and on **Pause > Main menu**. Manual saves,
Quicksave, F9 and the load browser are disabled and the difficulty is locked.
Losing your ship ends the campaign: a summary is shown and the ironman save and
its backup are deleted. Quitting mid-explosion still counts as a loss. Other
save slots are never touched. Resume an ironman run with **Continue latest
save** or **Load game**.

## Boss trophies

Each major boss now leaves signature equipment. The first time you defeat a
boss you earn its **Mk I** trophy; the second time, its **Mk II**. Trophies are
added to your owned equipment, cost nothing to fit, and show as **Boss trophy**
in the equipment bay. The boss's original unlock (Railgun, Salvage Drone, Phase
Shield, Void Lance) still happens. Later defeats pay a 400-credit bounty.

| Boss | Trophy (slot) | Mk I | Mk II |
|---|---|---|---|
| Grim Voss, Clan Reaver | Reaver Fire Control (utility) | +20% kinetic, +15% missile damage | +30% kinetic, +25% missile damage |
| Excavator Prime | Excavator Drive Core (engine) | +15% speed, +6 energy/s, +20% mining and salvage rate | +22% speed, +9 energy/s, +30% mining and salvage rate |
| The Hollow Prophet | Hollow Veil (shield) | +110 shield, +10 shield/s, +10% energy weapon damage | +150 shield, +14 shield/s, +15% energy weapon damage |
| Warden of Axiom | Axiom Lattice (rig) | +110 hull, +10% weapon damage, -4% speed | +160 hull, +16% weapon damage, -4% speed |
| The Stoker (the Ashfall) | Stoker's Ballast (utility) | Immune to gravity wells and tethers, -12% shot energy | Immune to both, -18% shot energy, +5 energy/s |

Bosses can now be fought again. When a system you left alone becomes
**Overrun** (see A living sector), its faction's warlord can take it over and
appear as a new boss site: Grim Voss in Raider systems, Excavator Prime in Drone
systems, the Hollow Prophet in Cult systems, and the Warden of Axiom in the
hardest Sentinel and Mixed systems. In Ashen systems it is Grim Voss until you have
beaten the Stoker, and the Stoker after that. Grim Voss had no boss site in the sector
before this release; warlord sites are now the way to meet him. Scan a warlord
site first: intel lists the boss and its escorts.

## Escorts, rush deliveries and strikes

Every station's mission board now posts a fourth contract: a convoy **escort**,
a **rush** delivery with a jump deadline, or a timed **strike** on a group of
hostiles. They pay more than ordinary contracts, and failing one costs 5
standing with its sponsor. See [Special contracts](#special-contracts).

## Buy goods at stations

Stations now sell the trade goods they have spare. Dock, open **Cargo exchange**
and choose **Buy goods**. Buy cheap where a good is in low demand, haul it to a
station that pays well for it, and sell. Stock is limited and refills as you
travel. See [Station prices and trade runs](#station-prices-and-trade-runs).

## A living sector

Systems you have visited keep moving while you are elsewhere. Time is counted in
jumps: a quick out-and-back trip leaves a system as it was, but after a longer
absence its patrols regroup and new sites can appear (fresh wrecks, smuggler
caches, distress calls, and faction staging points).

Each visited system has an **unrest** level, shown in **Travel / sector map**
next to its name and as a colored ring on the chart:

| Unrest | On your return |
|---|---|
| Calm | Patrols regroup to their usual strength (2 + system difficulty) |
| Restless | One extra patrol ship |
| Contested | Two extra ships, one threat level higher; staging points appear |
| Overrun | Three extra ships at the higher threat |

Unrest is 0–9 points, three per level. A system gains a point for each jump you
are away after the first two (every second jump for systems with a station).
Each hostile you destroy there removes a point; each encounter site you clear
removes two. A notification warns you when a system you left becomes Contested
or Overrun. What happens on arrival is fixed for that point in the campaign, so
reloading does not reroll it.

## How to travel

Press **G** in flight to open **Travel / sector map**, then select a destination.
If you are too far from a station or jump beacon, click **Approach departure
point**. When you arrive, press **G** again, click **Travel**, and confirm the
credit cost. The Travel toolbar button opens the same menu.

The confirmation warns when the jump would leave too few credits to reach any
station from the destination. If you are ever stuck in a system without a
station and cannot afford a jump to one, the cheapest station is listed as
**free tow**: an emergency tow there costs nothing.

The flight hint, boundary hint, and toolbar show your actual assigned key.
Change **Travel / sector map** in Controls to remap it; the new binding persists
between sessions.

## Multi-system route planner

Open **G → Route planner** (or use your rebound Travel key). Select a system
and click **Add stop**. Queue up to **six different stops in order**; adding your
current system after another destination creates a return trip. **Remove last**
undoes the last queued stop, and **Clear route** cancels the itinerary. Number
keys **1–9, 0, -, =** select systems, and Tab/Enter and mouse controls work too.

The planner automatically inserts intermediate jumps to uncharted destinations.
Cycle **Preference** to compare routes for each stop:

| Preference | Priorities |
|---|---|
| Fewest jumps | Minimize jumps, then credits, then threat |
| Cheapest | Minimize credits, then jumps, then threat |
| Safer | Minimize cumulative destination threat, then credits, then jumps |

Safer scores each destination by squared difficulty, with an additional radiation
penalty. It is a planning preference, not a guarantee of safe encounters. Known
destinations can still be reached directly under the existing travel rules.
The search tracks systems revealed along the way: undiscovered jumps require
310 m or less on the sector chart; arrival reveals neighboring systems within
330 m. No system is revealed just by planning. Uncharted names remain hidden.
Each ordered stop is planned in sequence, rather than optimizing stop order.

The itinerary shows **per-leg cost, difficulty, station/beacon, hazard, total
credits, and any budget shortfall**. Intermediate systems are marked **Via** and
your destinations **Stop**. Use Prev/Next to review longer itineraries. The sector
map highlights the planned path, and flight shows the next system and remaining
jump count/cost. Opening Travel selects the next planned jump automatically.

Click **Next jump** when near a station or jump beacon, then confirm departure.
**Approach departure** flies to the local departure point; it never jumps for you.
You only need enough credits for the next leg, so you can earn more between stops.
Planning/editing is free, and it never reserves or spends your credits.

Reached stops are removed only after arrival. Intermediate hops, detours, newly
revealed systems, and preference changes recalculate the remaining route.
Cancelled or unaffordable jumps leave the queue intact. A route with an
unreachable stop asks you to review the itinerary. Up to 25,000 search states
are considered per leg; exceptionally complex custom sectors may require a
nearer stop. The normal game has twelve systems, and five more
once you have found the Ashfall.

Routes are saved with the campaign.

## Better mining and salvage feedback

v3.23 replaces the small extraction readout with a contextual panel showing:

- **State:** ready, active, stopped, blocked, or complete.
- **Cycle progress and remaining cycle time**, using your fitted tool and hull bonuses.
- **Expected next yield**, limited by remaining stock and available cargo room.
- **Deposit units left, cargo space free, tool range, and hold percentage.**
- **Last recovered materials and run total**, or the reason extraction stopped.

Select an asteroid or wreck and use **F** (or your rebound key), or click the
panel's **Start / Stop / Resume** control. Panel clicks cannot fire weapons.
The panel appears only for a selected resource or active extraction; it fits
below targeting and maneuver controls, including at 130% text size.

Mining uses a cyan beam; salvage uses amber. Moving pulses and small sparks show
the contact point on the object's surface, and a brief **+yield** label appears
beside it after a completed cycle. These world effects render behind the HUD.
Existing extraction hums and cycle sounds remain available through audio settings.

Routine cycle gains no longer generate repeated center-screen notifications.
A warning appears at 90% hold capacity, with an amber cargo bar; full cargo and
depleted deposits have explicit stopping messages. The near-full warning resets
when you start another run after freeing enough space. Stopped cycles retain
partial progress. Pause/map screens freeze extraction and its animation.

Cycle time is remaining **uninterrupted tool time**, not an estimate for clearing
the whole deposit. Range, movement, damage, energy, or cargo limits can stop the
cycle. Nothing auto-resumes after a stop or reload. Transient effects and run
feedback reset on load; saved stock and fractional cycle progress are retained.
Mining rates, energy costs, cargo capacities, and save format **13** are unchanged.

## Varied exploration sites

v3.22 adds **six optional exploration site types**, with **two sites per system**
and two mutually exclusive approaches at each site. The first contact is known;
the second can be found with your scanner. These supplement the existing four
story discoveries and the Silent Forge mission chain.

Open **J → Discoveries** to set a waypoint. Approach the contact, press **Q** to
scan, then **E** to investigate (or use your rebound keys). Slow below 70 m/s.
Flight pauses while the page is open. Read both choices: costs, prerequisites,
and rewards are displayed before you choose. You can back out and return later.
**K → Sites** lists known local surveys and records your completed approaches.

| Site | First approach | Alternative |
|---|---|---|
| Fractured Comet | Mining tool: expose a finite 160-ore seam | Preserve ice layers for research |
| Silent Convoy Graveyard | Salvage tool: access 48 scrap, 12 engine parts, 8 shield parts | Reconstruct a route for Union reputation and research |
| Ion Storm Observatory | Spend 30 shield charge for the complete archive | Collect safe passive readings for a smaller reward |
| Drifting Lifeboat Beacon | Spend 35 energy to power the rescue tender | Dispatch a Union rescue team |
| Ancient Survey Relay | Spend 25 energy to reveal all local site contacts | Preserve raw telemetry for more research data |
| Sealed Fabrication Vault | Salvage tool + 15 energy: access 24 scrap, 16 weapon parts, 12 shield parts | Copy fabrication records |

Every approach gives credits, research data, reputation, and 100 score. Each site
pays once; selecting an approach closes its alternative. Mining and salvage
rewards become **finite, visible resource contacts**, extracted with the normal
F command and fitted tool. They remain in space when your hold is full, and
partial extraction survives saving and travel. The completion page can set a
waypoint to the remaining resources.

Rescues are resolved through the tender or dispatch, so pods occupy no cargo.
Research data also uses no cargo space. Storm/energy costs are exact, displayed,
and blocked if your charge is too low; these choices never damage hull or spawn
hostiles. Relay mapping reveals locations only: an on-site scan is still needed
to decode discoveries and surveys. Sites reuse the existing world art with small
colored markers. The first three systems cover all six types, repeated across
the sector. Completed records are available when revisiting their system.

Existing campaigns automatically gain the sites. Save format advances to **13**;
formats **2–13** can be imported. Keep a backup before upgrading if you may return
to v3.21 or earlier, which cannot read format-13 saves.

## Recognizable hulls

Every player hull now has its own artwork. Six new high-resolution transparent
sprites give specialists silhouettes that reflect their jobs:

- **Prospector:** broad yellow mining booms and a heavy industrial frame.
- **Magpie:** orange recovery arms around an open grapple bay.
- **Mule:** olive cargo pods around a compact transport spine.
- **Kestrel:** a slim ivory scout with teal sensors and a long pointed nose.
- **Bastion:** a broad armored red-and-steel combat hull.
- **Shrike:** a swept blue-and-white corvette with prominent missile pods.

Shipyard and Specialist builds lists include hull thumbnails. Selected previews
fit above their tabs, including at 130% text size. See **HULL_GUIDE.png** for the
complete lineup, with both enlarged artwork and normal flight-size sprites.

Existing saves automatically use the new art. Hull sizes, weapons, fitting,
combat balance, and the larger v3.20 cargo holds are unchanged. Source PNGs retain
full resolution and alpha transparency for all three graphics-quality modes.

## Longer trips with larger cargo holds

v3.20 gives **every hull four times its previous cargo capacity**. The starter
Rustwing now holds **180 units** (168 free with the starting 12 scrap), the Mule
holds **380**, and the Prospector holds **540** before upgrades. Existing saves
receive the larger capacities automatically when loaded; no new game is needed.

Cargo upgrades scale with the larger holds: Expanded Cargo Hold research adds
**100**, Advanced Cargo Frames adds another **180**, the Expanded Cargo Rig adds
**180**, and the Belt Reclaimer Controller adds **60**. Prices, research costs,
fitting requirements, and speed penalties stay the same.

Resources already stack by type; there is no separate per-stack item limit.
Each ordinary material unit still occupies one cargo unit. Increasing hold
capacity keeps inventory counts, mission cargo protection, mining, hangar
transfers, and material prices consistent. Cargo-specialist ships and upgrades
keep their relative advantages. Full holds still stop extraction without
throwing away resources left in the deposit.

## Asteroid and nebula repair

v3.19 replaces the incorrectly cropped asteroid sprites with complete,
high-resolution rocks. Normal asteroids no longer have transparent holes;
ore asteroids no longer show a cut-off rock plus a strip from a neighboring
sprite. Blue mineral deposits remain recognizable. Both replacements work
with Native, Balanced, and Performance graphics and existing saved systems.

The large purple disc was a placeholder hazard effect. Nebula systems now use
faint, diffuse background haze with the stars drawn in front. The unrelated
fixed Ancient Signal outline placeholder is also removed. Actual station,
scanner, selection, and interaction rings are retained. Gameplay hazards,
resource amounts, mining behavior, save format, and combat balance are unchanged.

The two sprites were repaired with built-in image generation using the original
atlas as reference. Their paths and full prompts are in **ASSET_NOTES.md**.

## Higher-resolution graphics

v3.18 renders the world, menus, text, and HUD at your selected display resolution
up to **3840×2160**. Open **Settings → Video / resolution settings**, select your
resolution, and leave **Graphics: Native / up to 4K** enabled for the sharpest view.
The Graphics button cycles modes and saves immediately:

| Graphics quality | Rendering resolution |
|---|---|
| Native (default) | Matches the 16:9 viewport, up to 3840×2160 |
| Balanced | Matches the viewport, capped at 2560×1440 |
| Performance | 1280×720, scaled to the display |

Text is rasterized at the rendering resolution. Ships, stations, projectiles,
and other artwork retain their original source pixels instead of being shrunk
first and then enlarged with the entire screen. Rotation uses filtered source
art at higher resolutions. The v3.18 renderer uses source artwork directly; v3.19 additionally replaces
the two asteroid textures. This is not a complete 4K asset pack. Source texture sizes
still limit fine detail. The field of view, object sizes, aiming, menus, save
format, and v3.17 combat balance remain the same.

### Space backdrops and effects

Every system has its own painted sky, generated from the system when you
arrive: colored gas clouds that match its hazard (purple nebulae, green
radiation, teal Ancient Signal, dusty belts), thousands of faint tinted stars,
often a distant lit planet, and a soft vignette. The sky drifts slightly as
you fly, while foreground stars move faster for depth. Clouds are kept dark so
ships, sites and text stay readable.

Planets are ice worlds, oceans with land and weather, cratered rocks or banded gas giants,
some with rings. Ships show engine plumes (yours leaves a short trail when moving). Projectiles,
loot crystals, mines, mining beams and anomaly sites glow. Hits throw sparks,
destroyed ships explode with a flash, shockwave, debris and smoke, and station
running lights blink. Weapon slots have a cooldown strip. Behind a menu or the
system map, the view outside stands still and out of focus. All of this is drawn at your rendering resolution and
is purely cosmetic: it is not saved and never changes gameplay. Performance
graphics halve the particle count.

Below 720p, the game downsamples the 720p layout. Different aspect ratios retain
black bars. Graphics caches have bounded memory use; choose Balanced or
Performance if those modes run better on your desktop. **--safe-video** starts
with Performance graphics for that session without overwriting saved settings.

## Weapon and ship alignment

v3.16 fixes a 180-degree ship-rendering error. The ship's nose now points toward
the aim direction and projectiles leave from the nose. This shared correction also aligns enemy ships. Existing saves work
without migration. The v3.17 combat changes below retain this alignment fix.

## Combat balance and ship destruction

v3.17 halves hostile damage again compared with v3.16 and doubles enemy firing
cooldowns, including bosses and both Forge Warden phases. Normal projectile
weapons deliver roughly one quarter of their previous sustained damage output.
The player weapon stats are unchanged. Newly spawned enemies wait 0.8–1.6 seconds
before their first normal shot. Repeated reinforcement calls now wait 10–15
seconds, and minelayers wait 8 seconds between mine drops.

Hostile weapon, mine, and collision damage scales with system difficulty:

| System difficulty | Damage compared with v3.14 |
|---|---|
| 1 | 25% |
| 2 | 30% |
| 3 | 35% |
| 4 | 40% |
| 5+ | 42.5% |

Enemies outside engagement range stop pursuing and summoning
(1,100 m for normal ships; 1,400 m for bosses). Reinforcements cannot increase
the live encounter beyond 24 enemies. Existing saved enemies and projectiles
use the damage rebalance immediately, without restarting the campaign.

At zero hull, your ship is destroyed: hull stays at zero, movement/weapons and
extraction stop, and a visible 2.5-second emergency-recovery countdown starts.
Further hits cannot restart this timer. Recovery restores the ship at the current
system's station/beacon entry point and costs a **recovery fee of 60 + 20 ×
system difficulty credits** (half on Relaxed, +50% on Hard) plus **up to 10
surplus scrap**. No debt is created: you never pay more credits or scrap than
you have.

**Your wreck.** Half (a quarter on Relaxed, three quarters on Hard) of the remaining unreserved trade cargo (ore, scrap and
ship parts) stays behind where you were destroyed, and a waypoint marks it.
Ore is left in an ore pod you recover with a mining tool; everything else is in
one salvage wreck you recover with a salvage tool. Both glow cyan, are listed
in Nav as "Your wreck", and stay in that system (also in saves) until you
strip them. Materials with fewer than 2 units to leave behind stay aboard. Silent Forge reserves, research data, alien fragments, credits
(apart from the recovery fee), equipment, unlocks and station stock are never dropped.

Recovery clears incoming projectiles and nearby mines, then provides a visible
**five-second recovery shield**. Use that time to move or dock. Esc pauses the
countdown; saving and loading remain available. Successful recovery autosaves
when autosaving is enabled. Old saves with negative hull load at zero hull and
enter recovery. Recovery timers persist in saved games.
`combat.py` contains the damage scaling and defeat/recovery flow.

## Getting beyond the starting area

- **G / Travel** opens sector travel anywhere. Nearby routes show their names,
  difficulty, and credit cost. Select a destination, then click Travel and confirm.
- You start within docking/departure range. **E** docks at the starting station.
  From a distant location, open Travel and click **Approach departure point**.
  When the ship arrives, reopen Travel to confirm the jump. Approach never jumps
  automatically, and movement keys cancel the approach.
- **J / Nav** lists contacts. Choosing a site selects it, marks a waypoint, and
  starts Approach. Right-click an object in flight to select it and reveal the
  Approach, Orbit, and Range buttons. **Z / Orders** opens full flight commands.
- **WASD / arrows** fly manually; held thrust reaches the hull's rated speed.
  **M / Map** shows the local system. Flying to its edge does not change systems:
  use Travel for inter-system journeys.

The flight screen now keeps essentials along the edges. Empty target/command
panels are hidden; mission and extraction panels appear only when relevant.
World-site labels and rings appear for the selected or nearby interactable site.
The bottom bar has clickable weapons and Travel, Nav, Map, Orders, and Help.
Text sizing, remapped keys, resolution controls, audio, and existing saves remain
supported. `flight_hud.py` owns the compact HUD, and `travel.py` owns travel UI
and departure checks. Existing travel data remains compatible.

## Sound and atmosphere

Ten pieces of original music, 27 stereo sound effects and background loops, all bundled.

| Where | Music |
|---|---|
| Title screen | The main theme. The other pieces borrow its tune. |
| Flight in the frontier | A theme each for Union, Helix and Belt space, by who runs the area |
| Flight in the Ashfall | Its own, darker theme |
| Stations | A calmer piece each for Union, Helix and Belt stations, by who holds the station now |
| A fight | One piece that builds: more of the band joins as the fight gets harder |
| A warlord | A second piece, which grows when the warlord is below half its hull |

**How a fight builds.** The music counts hostiles within 900 units, elites twice, and two more
when your own hull is below half. Up to 2 is the first stage, 3 or 4 adds drums and strings,
and 5 or more adds the rest. It rises at once and steps down after 6 seconds of less
danger. It does not count hostiles that are cloaked, so listening will not give them away.
In flight, the tune of a theme rests every second time around.

Open **Settings → Sound / atmosphere** for separate master, music, ambience,
and effects levels, mute, test playback, and retry audio. **Listen to the music** at the
bottom plays each piece with all its layers; `<` and `>` step through them. Defaults are
70%, 35%, 45%, and 75%. Losing focus mutes audio by default; this can be switched off.
Pausing stops flight sounds and softens the music. Distant effects fade and pan relative to
your ship. Preferences persist separately from campaign saves, and the game can be played silently.

Audio follows the default desktop output. For optical/TOSLINK, select that output
in your system's sound settings. If no audio device is available, play continues
silently. Use Retry audio after fixing the device, or launch `python main.py
--no-audio` to skip audio initialization entirely. Audio works offline and needs up to
100 MB of memory for music; at music volume 0 the music is not loaded.

`generate_audio.py` recreates the effects and background loops using only Python's standard
library. `tools/make_music.py` holds every note of the music and renders it; it needs numpy
(`requirements-art.txt`) and ffmpeg. The music is stored in files of three seconds because the
sound would stop briefly while a longer one is read.

## Install or upgrade on CachyOS / Arch / Manjaro

Install prerequisites if you have not already done so:

```sh
sudo pacman -Syu python python-pip unzip
```

Extract the game into a **new folder** (or clone the repository), then open a terminal
in that folder, beside `main.py`:

```sh
bash setup_linux.sh
bash run_linux.sh
```

These commands work from Bash or Fish. The installer creates `.venv/` locally;
it does not install packages into the distribution's Python. Initial setup needs
internet access. Normal gameplay works offline. No Wine, Proton, or AUR helper is
required. Do not copy an old `.venv` into the new folder.

**Upgrading from v3.2–v3.11?** Your saves and settings under
`~/.local/share/starfall-frontier/` are detected automatically. Use **Continue**
or **Load game** normally. Existing custom flight bindings are retained; if one
uses a new action's key, the new action receives an available key. Check
Settings → Controls or H for your actual bindings.
The update adds four discovery sites to each visited system without moving old
sites or resetting completed encounters. New systems receive the same additions
when first visited. Discovery rewards are available in your existing campaign;
you do not need to start over.
Existing equipment and saved loadouts stay fitted/stored. Saves predating v3.5
gain empty additional utility and rig slots.
Power and CPU limits accommodate existing loadouts. Cargo usage is recalculated
from the materials actually in your inventory; no materials are discarded.
Each visited system also gains two mining deposits and an industrial salvage
hulk. Existing encounters remain intact. Previously destroyed enemies are not
resurrected or given new wrecks; enemies defeated after upgrading leave wrecks.
Saves predating v3.7 gain Silent Forge as an unaccepted contract. Its
marked deposit, hulk, and relay are added without resetting other resources or
encounters. A previously recovered home-system ship log counts toward the first
objective, without awarding its discovery rewards again.
Existing Silent Forge progress is retained. Older saves gain empty station
hangars; nothing is automatically moved out of your ship. Mission reservations
are calculated from your current objective and stock as soon as you load.
Saves predating v3.9 start in manual flight; your selected target is retained.
Flight actions are rebindable and preserve existing custom keys.
Existing hulls, equipment, custom loadouts, mission cargo, hangars, and active
v3.9 flight commands carry forward. New hulls and builds appear in every station
shipyard without starting a new campaign. The original hull base stats and slot
counts remain; Viper, Mule, Bulwark, and Horizon gain the role bonuses listed below.

**Upgrading from the original v2/v3 or v3.1 Linux build?** Select **Load game**
and choose **Legacy v2/v3 save** (on a later page), then save to a manual slot.
If your original save is beside the older `main.py`, copy only
`save_data_v2.json` beside the new `main.py`, then use Load game. Original legacy
saves are never overwritten by this release. Back up that file before upgrading.

**v3.77 writes save format 49 and imports formats 2–49** (v3.70 to v3.76 wrote 48; v3.69 wrote 47; v3.68 wrote 46; v3.67 wrote 45; v3.66 wrote 44; v3.65 wrote 43; v3.64 wrote 42; v3.63 wrote 41; v3.62 wrote 40; v3.61 wrote 39; v3.60 wrote 38; v3.59 wrote 37; v3.57 and v3.58 wrote 36; v3.56 wrote 35; v3.54 and v3.55 wrote 34; v3.53 wrote 33; v3.52 wrote 32; v3.50 and v3.51 wrote 31; v3.48 and v3.49 wrote 30; v3.47 wrote 29; v3.46 wrote 28; v3.45 wrote 27; v3.44 wrote 26; v3.42 and v3.43 wrote 25; v3.41 wrote 24; v3.40 wrote 23; v3.37–v3.39 wrote 22; v3.35 and v3.36 wrote 21; v3.32–v3.34 wrote 20, v3.31 wrote 19, v3.30 wrote 18, v3.29 wrote 17, v3.28 wrote 16, v3.27 wrote 15; v3.25 and v3.26 wrote 14). Existing campaigns
receive two optional survey sites in each visited system without relocating
existing objects or repeating rewards. Older saves also gain faction standings
for claimed missions, archived discoveries, and completed Silent Forge. Builds
v3.23 and earlier cannot read format-14 saves; back up your save folder before
upgrading if you want to return to an older build. Builds v3.26 and earlier
cannot read format-15 saves, v3.27 cannot read format-16 saves, v3.28 cannot read format-17 saves, v3.29 cannot read format-18 saves, v3.30 cannot read format-19 saves, v3.31 cannot read format-20 saves, and v3.34 and older cannot read format-21 saves.

## Other Linux distributions

Install prerequisites, then run the same setup and launch scripts:

| Distribution | Prerequisite command |
|---|---|
| Ubuntu / Debian / Mint / Kali | `sudo apt update && sudo apt install python3 python3-venv python3-pip unzip` |
| Fedora | `sudo dnf install python3 python3-pip unzip` |

Python 3.10+ is required. The runtime dependency remains `pygame-ce==2.5.8`, which
provides `import pygame`. Pillow is optional, for art generation only. The setup
script uses binary wheels; see the troubleshooting section if your Python or CPU
architecture has no matching wheel. The checks for this release ran with Python 3.13 on
Linux x86-64; distribution and physical-display limitations are in VALIDATION.md.

## Start, pause, and exit

- **Continue latest save:** loads the most recently modified usable save, including
  backup recovery when possible. Unusable slots are skipped.
- **New game:** starts a fresh session. Existing manual saves stay intact. Starting
  a new game during a session requires confirmation; rotating autosaves may later
  replace older autosaves from the prior session.
- **Resume current session:** appears when returning to the main menu without
  ending the current session. The session stays in memory while in the menu.
- **Load game:** choose a specific manual slot, Quicksave, autosave, or legacy save.
- **Esc / P:** pause flight. Esc backs out of other menus. Esc from flight no longer
  quits immediately. Losing window focus also pauses flight.
- **Quit:** during a session, choose Save to Quicksave and quit, Quit without
  saving, or Cancel. If saving fails, the game stays open. The save-and-quit
  choice explicitly replaces Quicksave, retaining its previous valid backup.

Menus support **mouse clicks**, **Tab / Shift+Tab**, **Up / Down**, and **Enter**
(**Left / Right** too in the station menu).
Esc returns or cancels. The mouse wheel or N/B changes paginated lists. A click
used to close a menu does not also fire your weapon.

## Flight help and version check

New games and loaded games start with help **closed**. A saved `show_help` flag
from an older version is ignored automatically; you do not need to delete your
settings or change your key bindings.

- Click **Help [H]** at the bottom right of the flight screen, press **H**, or use
  **Pause → Flight help** / **Settings → Open flight help**.
- Help pauses movement, combat, extraction, and active flight commands.
- **Esc**, your currently bound Help key, or **Close [Esc]** dismisses it.
  Closing returns to the screen you opened it from. From flight, the first Esc
  closes help; a subsequent Esc opens Pause.
- The two pages show your actual key bindings. Use the page buttons or N/B.
  Rebinding Help preserves the always-available Escape and mouse exits.
- Closing help with a click does not fire a weapon. Release a held fire control
  before pressing it again to shoot.

The main menu, window title, launch output, and save metadata now use one release
value. Both menu and title should show **v3.77**. To check the extracted copy:

```sh
bash run_linux.sh --version
```

If you see an earlier version, you are launching an older folder. Extract the current
version into a fresh folder and run its `setup_linux.sh` and `run_linux.sh`.

## Faction reputation

Dock and select **Faction reputation [8]**, or open **Esc → Faction reputation**
while flying. The screen pauses play, shows each faction's standing, next rank,
station locations, recent changes, delivery requirements, and equipment reward.
**Back / Esc** returns to the previous screen. It never opens automatically.

The three civilian factions run every station. Hostile Raiders, Drones, Cult and
Sentinels have no standing. Stations can change hands during a campaign (see
[Faction territory](#faction-territory)); these are the owners at the start.

| Faction | Founding stations | Earn standing |
|---|---|---|
| Frontier Union | Vesper-9, Riftward | Claim kill contracts or Pirate Ambush Zone contracts: +10 |
| Helix Research | Kharon Belt, Helix Grave | Archive logs, abandoned research stations, or unusual signals: +4; claim other research/site contracts: +10 |
| Belt Cooperative | Delta Crown, Ardent Spur | Recover rare deposits: +4; claim haulage contracts or Drone Mining Complex, Abandoned Wreck or Asteroid Field contracts: +10 |

Mission cards identify the sponsor and reputation reward **before acceptance**.
All mission sponsors accept completed hand-ins at any station. Reputation arrives
when you claim the mission reward; accepting or merely tracking it grants nothing.
A discovery awards standing only on its first recovery. Completing Silent Forge
and claiming its final reward grants **+15 with every faction** once.

To abandon a mission, click its card to track it, then select **Abandon tracked
(-5 rep)**. Confirmation identifies the sponsor and penalty. Abandonment costs
5 standing and resets that unfinished contract's progress; it can be accepted
again. Completed or claimed contracts cannot be abandoned. Cancelling the
confirmation changes nothing. Helping one faction does not reduce another's standing.

### Station contract boards

Besides the standing missions, each station posts five **contracts** at the top
of its mission board, labelled `Contract:` (standing missions are labelled
`Standing:`). They come from what the sector really holds:

- **Bounty**: a hostile type that is flying in a nearby system. For systems you
  have visited, the card counts the ships the station has seen there; uncharted
  systems name that system's usual patrols.
- **Survey**: an unresolved site that exists in a nearby visited system, or a
  site type an uncharted system can contain.
- **Haulage**: ore, scrap or ship parts that another station is short of (it
  never asks for goods the destination sells). Hand it
  in at that station from your hold plus its hangar; Silent Forge reserves are
  never taken. Kill and survey contracts can still be claimed at any station.
- **Special**: one escort, rush delivery or strike (below).
- **The owner's own**: a fifth offer of the kind its faction favors: Union bounties, Helix
  surveys or Belt deliveries.

Rewards include the round-trip fuel. Offers stay posted until you have made
three jumps; the next visit after that replaces any you did not accept.
Accepted contracts stay at the top of every board until claimed. You can hold
four open contracts at once. Abandoning one costs 5 standing like any mission,
and the contract is withdrawn rather than returned to the board.

### Special contracts

| Contract | What it asks | How it fails |
|---|---|---|
| **Escort** | A freighter waits beside the station. Undock and fly within 350 m of it to set off, then stay within 900 m (it holds position otherwise) while it flies about 2,600 m to the outer lane. Two ambushes strike on the way, and hostiles go after the freighter when it is closer to them than you are. | The freighter is destroyed, you jump out of the system, or your ship is destroyed while it is underway. A freighter that has not set off waits for you. |
| **Rush delivery** | Haulage with a deadline: hand in the goods at the destination within the stated number of jumps after accepting. Pays about 2.2 times the destination's price. | One jump past the deadline. |
| **Strike** | Destroy a number of a named hostile in a nearby system within a time limit (2:30 plus 25 seconds per ship). The clock starts when you arrive in that system and only runs while you are there. | The clock runs out. |

The board and the tracked-objective panel show the time or jumps left and
the freighter's progress and hull. A failed contract is withdrawn and costs 5
standing with its sponsor, the same as abandoning it. Escorts and strikes are
sponsored by the Frontier Union; rush deliveries by the Belt Cooperative.

### Standing and prices

| Standing | Rank | Repair, hull and purchased equipment prices at that faction's stations |
|---|---|---|
| -100 to -20 | Disfavored | 10% surcharge |
| -19 to -1 | Wary | 5% surcharge |
| 0 to 19 | Neutral | Standard prices |
| 20 to 49 | Trusted | 5% discount |
| 50 to 79 | Respected | 10% discount and a faction module to claim |
| 80 to 100 | Allied | 15% discount |

Standing stays within -100 to +100. Station menus show the current terms, and
fitting/shipyard previews, specialist-build invoices, and repair buttons use the
actual price charged (rounded up to a whole credit). Owned gear and hulls remain
free to reuse. Standing does not change research and fabrication costs, what stations pay
for cargo, travel costs or mission rewards. All stations remain open at every standing.

**Repeatable supply deliveries** offer a way to improve or repair your standing.
Dock at a station owned by the recipient faction, choose it on the reputation
screen, and select **Deliver supplies (+5)**:

| Recipient | Cost per delivery | Standing |
|---|---|---|
| Frontier Union | 12 scrap + 2 shield parts | +5 |
| Helix Research | 6 research data | +5 |
| Belt Cooperative | 40 ore | +5 |

The confirmation shows the exact cost and gain. Materials come from the ship,
then the local hangar. Remote hangars and Silent Forge mission reserves cannot
be spent. Insufficient stock causes no partial payment. Near +100, the gain is
capped but the full cost still applies, as shown in confirmation. At +100,
delivery is disabled and consumes nothing. Mining and salvage support these
contracts by supplying their materials; each mining cycle is not a reputation event.

At **Respected (50)**, dock at a matching station and claim its free utility
module. It enters owned equipment; use the **Equipment bay** to fit it manually.
Fitting power/CPU, utility slots, and cargo checks still apply.

| Permanent reward | Faction | Effects | Power / CPU |
|---|---|---|---|
| Union Guard Matrix | Frontier Union | +35 shield capacity, +3 shield recharge/s; -2 energy recharge/s | 14 / 18 |
| Helix Survey Analyzer | Helix Research | 1.55× baseline scan range, 20% shorter scan cooldown | 9 / 24 |
| Belt Reclaimer Controller | Belt Cooperative | +20% mining and salvage rate, +60 cargo; extraction tools still required | 12 / 20 |

Scanner range uses your strongest fitted scanner and the hull's role bonus.
Faction modules are claimed once and remain owned even if standing later falls.
Each delivery, mission hand-in, abandonment, and equipment claim triggers an
autosave when enabled; discovery and Silent Forge autosaves also include their
standing changes. Saves retain standings, claims and the last 12 change records;
the screen shows the three most recent records. New Game resets faction progress.

## Saves and recovery

Default save directory:

```text
~/.local/share/starfall-frontier/
```

| File | Purpose |
|---|---|
| `slot_1.json` through `slot_3.json` | Three manual slots |
| `quicksave.json` | F5 / F9 and Save and quit |
| `autosave_1.json` through `autosave_3.json` | Three rotating checkpoints |
| `*.json.bak` | Previous valid version of a slot |
| `save_names.json` | Names given to manual slots in Save / Load > Manage |
| `achievements.json` | Achievements earned in any campaign |
| `challenges.json` | Finished challenge runs |
| `ironman.json` | The one save of an ironman campaign |
| `settings.json` | Display, text, controls, autosaves, aim assist, map layers, and preferred maneuver distances/direction |
| `save_data_v2.json` | Detected as a legacy save; left unchanged |

**F5** quicksaves; replacing an existing Quicksave asks for confirmation. **F9**
loads Quicksave, with confirmation before replacing an active session. The pause
menu and station Save / Load screen provide all the other slots; its Manage tab
renames manual slots and copies or deletes saves.

Autosaves occur when docking, after successful sector travel, after recovering a
discovery or fabricating exploration equipment, after changing fittings or hulls,
after storing or applying a loadout or assembling a specialist build, after depleting a resource site or selling
cargo, after hangar transfers or completed research, at Silent Forge milestones, when surveying its relay or defeating the
Warden, and every **five minutes of active flight** by default. Settings offers two-, five-, or ten-minute
intervals and an autosave on/off toggle. Timers do not advance in menus or while
the system map is open. Autosaves rotate separately from manual slots and
Quicksave. Manual saving still works when autosaves are disabled.

Slots show time, system, ship, play time, and checkpoint reason. Writes use a
temporary file and atomic replacement. The prior valid slot is backed up before
replacement. On loading, the complete candidate is validated before the active
session is changed. If the primary file is damaged, the game tries its `.bak`;
a recovery message tells you when that happened. After recovering, save to a
manual slot to keep it. If both copies are unusable, the current session remains
unchanged. A backup protects one prior revision, not every historical save.

New saves retain player progression and cooldowns, missions, visited systems,
POI status, living enemies and their health/timers, loose loot, mines, in-flight
projectiles, docking state, waypoints, selected target, tracked mission, and
random-generator state, and each station's posted contracts. Discovery survey/completion state, journal entries,
rare samples, fabricated equipment, all fitted slots, saved loadouts, resource
stocks, partial extraction progress, stripped wrecks, and each station hangar
also persist. Mission reservations are recomputed from the saved objective and
stock, including materials at other stations. Silent
Forge saves its objective, hand-ins, earned equipment, relay survey, boss health
and attack timers, and whether its one-time escort wave has already spawned. Loading
restores the work already done but requires you to restart extraction with F.
Active flight commands retain their mode, distance, direction, selected target,
and ship velocity. A valid command resumes when flight resumes after loading;
press X to stop or use movement controls to take over.
Defeated enemies stay gone
when returning to a visited system after a short trip. Systems you left do not run in the
background; what has changed there is worked out when you return (see
[A living sector](#a-living-sector)).
Cosmetic floating text and the scanner ring are not saved. Old v2/v3 saves cannot
recover enemies or loot that the old format never stored.

An absolute `XDG_DATA_HOME` relocates the data folder. For a separate save profile:

```sh
env STARFALL_SAVE_DIR="$HOME/Games/StarfallSaves" bash run_linux.sh
```

Each profile has its own slots and settings. A custom profile can read a legacy
`save_data_v2.json` placed **inside that profile directory**; it does not import
one from the game directory automatically.

## Video resolutions and recovery

1. Open **Settings → Video / resolution settings** from the main menu or Pause.
2. Choose **Windowed** or **Fullscreen**, then click a resolution.
3. Use **Previous / Next page**, mouse wheel, or N/B to browse the list.
4. Select **Apply display settings**. The game pauses and shows the actual output size.
5. Select **Keep [Enter]** within **15 seconds** to save it. **Revert [Esc]**, Esc,
   or F11 returns to the previous setting immediately. Otherwise it reverts automatically.

The countdown uses real elapsed time, including when the window loses focus.
An unconfirmed mode is never written to settings. Quickload, flight controls and
other menu actions are blocked during the preview. Keeping or reverting returns
to the screen you were using, without changing your campaign or opening flight help.

| Mode | Resolution choices |
|---|---|
| Windowed | Common presets that fit the detected desktop, plus your current/custom window size |
| Fullscreen | **Desktop / native**, plus modes reported by the display driver |

Common presets include **800×450, 960×540, 1152×648, 1280×720, 1366×768,
1600×900, 1920×1080, 2560×1440, and 3840×2160**. There are also 4:3, 5:4,
16:10 and ultrawide choices, including **2560×1080** and **3440×1440**.
Availability depends on the detected display. The menu uses the default display;
there is no monitor or refresh-rate selector in this release. Your compositor may
adjust the requested window size; the preview shows the actual output.

Windowed and fullscreen resolutions are remembered separately. **F11** switches
between them using the same preview. You can still resize or maximize a window
normally; its size is saved after resizing settles. Oversized saved windows are
reduced to fit when launching on a smaller desktop. Older fullscreen preferences
migrate to **Desktop / native**.

The world and menus retain a **1280×720 logical layout** while Native graphics
renders directly at the viewport resolution, up to 4K. Text and drawing gain
extra pixels; artwork is sampled from its original source. Higher resolutions
do not increase field of view. Different aspect ratios use black bars instead
of stretching or cropping. Mouse aiming and menu clicks follow the viewport;
the existing **100%, 115%, 130% text sizes** still apply.

If a preview fails, the previous mode is restored. If that mode is no longer
available, the game tries a safe window. Unavailable saved fullscreen modes also
fall back to windowed startup. To recover manually without deleting preferences
or touching saves, close the game and run:

```sh
bash run_linux.sh --safe-video
```

On Windows, start **Safe window** in the game's folder.

This starts in a **960×540 window**, reduced only if necessary for the desktop.
It preserves other preferences and does not write settings during startup.
Use Video settings to choose and keep a working mode. The menu also has a
**Safe window: 960 x 540** preset. A custom launch window remains available:

```sh
bash run_linux.sh --window-size 1600x900
```

Custom dimensions accept 320×180 through 7680×4320; very small windows make text
hard to read. Use at least 800×450, preferably 1280×720 or larger. If both command
options are present, `--safe-video` takes precedence. Saved full-screen behavior
is ignored for either startup override.

## Settings and readable menus

- Text sizes: **100%, 115%, 130%**. Menu text wraps or shortens to fit each card.
- Display: **Settings → Video / resolution settings**. **F11** previews a
  fullscreen/windowed toggle; Keep or Enter confirms it.
- The last window size is remembered. Resize or maximize the window normally.
- Flight controls are rebindable. Select an action, then press a new key. If
  another action uses that key, the two bindings swap. Esc cancels rebinding.
- Esc, F5, F9, F11, 1–3, and arrow keys remain reserved. Arrow keys always move.
- Station and list keyboard shortcuts are fixed independently of flight bindings.
- Help is optional and pauses play while open. Autosave behavior remains configurable.
- Colors: **Standard**, **Red-green safe** or **Blue-yellow safe** (see Color-blind friendly palettes).
- Mouse aiming follows the absolute pointer position and uses your desktop's
  pointer speed; the game does not add an artificial sensitivity multiplier.

Other settings save automatically; video changes save only after **Keep**.
The interface keeps a 1280×720 logical canvas and preserves its aspect ratio;
mouse coordinates follow the scaled view. For a specific initial window size:

```sh
bash run_linux.sh --window-size 960x540
```

Station lists use four entries per page. This exposes every unlocked module and
mission instead of stopping after the old first ten modules / nine missions.
Research, fitting, ship comparisons, and missions share the same click and
keyboard actions. Weapon fitting has explicit buttons for the destination slot.
Hover a button or card for contextual help along the bottom.

## Default controls

| Key | Action |
|---|---|
| W/A/S/D or arrows | Move / strafe |
| Mouse | Aim |
| Left mouse / Space | Fire selected weapon |
| Right mouse | Select an object in flight, on the map, or on the minimap |
| T / Y / U | Nearest hostile / cycle hostiles / clear target |
| L | Toggle aim assist; off by default |
| B / N / I | Approach / orbit / keep at range from selected contact |
| X | Brake to a stop |
| Z | Flight commands: distance, orbit direction, and command buttons |
| 1 / 2 / 3 | Select weapon slot |
| 4 | Next wingman order |
| 5 / 6 | Ship ability / second ability (Umbra only) |
| Tab | Cycle weapon |
| Q | Scanner pulse |
| E | Interact / dock |
| Shift | Boost with a compatible engine module |
| M | System map; pauses flight while open |
| J | Contact list, with discovery / resource / site / hostile / loot filters |
| F | Start / stop mining or salvaging |
| K | Exploration journal: records, blueprints, and rare samples |
| O | Story journal: Operation Silent Forge, then Operation Long Echo |
| R | Set a waypoint to the station or jump beacon |
| V / C | Waypoint to selected target / clear waypoint |
| G | Open sector travel anywhere; depart near a station or beacon |
| H | Open / close paused flight help; Esc and the Close button also dismiss it |
| P / Esc | Pause flight |
| F5 / F9 | Quicksave / load Quicksave |
| F11 | Preview fullscreen/windowed; during a preview, revert |

At the station: **R** repair, **1** research, **2** equipment, **3** missions,
**4** shipyard, **5** travel, **6** cargo exchange, **7** station hangar, **8** faction
reputation, **9** wingmen, **0** battle (while the station is fought over), **P** pilot
skills, **U** weapon upgrades, **N** sector news, **T** combat simulator, **F** freighters,
**Y** passengers, **V** warlords, **X** signals, **S** save browser, **L** load browser,
**K** journal and fabrication, **O** story operation, **Esc** undock.

On research, mission, and shipyard lists, **1–4** select a card. In equipment and
weapon fitting, **1–4** preview a card; choose **Apply fitting** to commit it.
In the shipyard and Specialist builds, **1–4** preview a hull/build; use the
**Buy / board hull** or **Assemble build** button to commit.
**N/B** or **Page Down/Page Up** changes page. In equipment, **W** opens weapon
fitting; in weapon fitting, **E** returns to equipment.

## Operation: Silent Forge — complete mission chain

Dock at the **Vesper-9** home station. Open **Mission board [3]** and select
**Story contract: Operation Silent Forge**, or press **O** at the station.
Accept the contract to receive **100 credits**, a **Mining Laser**, and a
**Salvage Cutter**. These tools become owned equipment; fit them in utility slots
through **Equipment bay [2]** before working the sites. The starter Rustwing can
fit both tools and the later breach kit alongside its starting weapons.

Open **O** during flight to read the current briefing, progress, requirements,
and rewards. **Track objective** returns to flight, undocking if necessary, and
sets a waypoint to the relevant site or station. For an objective in another
system, it routes you to the local station or jump beacon and names the required
destination; use sector travel to jump there. Flight O is rebindable in Settings.

| Step | Objective | Result |
|---|---|---|
| 1. The lost survey | Track, scan with Q, approach, and recover the Vesper-9 ship log with E and Recover. | Opens the mining objective. An already archived log counts. |
| 2. Feed the forge | Mine at least 20 ore from **SF-01 ferrite deposit** with F, then dock home and deliver 20 ore through O. | Consumes 20 ore; pays 120 credits. |
| 3. The broken relay | Fully salvage **SF-02 relay hulk**, then deliver its 8 scrap and 4 engine parts at home. | Consumes those materials; awards the Forge Relay Shield, Breach Coupler, and 4 research data. |
| 4. Fit the breach kit | Install the new shield and rig. Open O at home and choose **Service ship / continue**. | Restores hull, shield, and energy; pays 200 credits and reveals the destination route. |
| 5. Trace the silent forge | Travel to **Kharon Belt**, track and scan the Silent Forge relay, then approach with both upgrades fitted. | Choose **Deploy code / fight Warden** to start the encounter. Scanning alone does not start it. |
| 6. Break the guardian | Defeat the Forge Warden. | Awards 600 score, its wreck and normal loot; secures the archive in mission storage. |
| 7. Bring the archive home | Return to the Vesper-9 station, open O, and submit the archive. | Awards **900 credits, 12 research data, and an owned Railgun**. |

The **Forge Relay Shield** adds 55 shield capacity and 5 shield regeneration per
second, using 18 power and 12 CPU. The **Breach Coupler** rig adds 15% weapon
damage at a cost of 15% more shot energy, using 22 power and 18 CPU. Both are
exclusive mission rewards and remain yours after completion. Like the final
Railgun, they are not installed automatically; normal slot and fitting budgets
still apply. Owned equipment can be refitted without purchasing it again.

The Warden telegraphs plasma attacks with a purple charge. Strafe while it
charges. At half hull it charges faster and deploys **two mining drones once**.
You can retreat to repair and return; leaving the system freezes the encounter.
Saves retain its damage, timers, and deployed escorts. Shields regenerate while
the boss is active, so keep pressure on it when you can. The archive takes no
cargo space and remains secured after a ship loss.

The current mining or salvage hand-in automatically reserves its required
materials against ordinary sales and research. Hand-ins use your ship and the
home station hangar together, without needing to retrieve stored materials.
Mining/salvage proof is still required. If you explicitly sell reserved stock,
the proof remains recorded, but you must gather replacements before delivering.
The journal shows missing amounts. Extraction stops when the hold fills and
leaves remaining stock at the site; store materials at the station to make room.

Acceptance, hand-ins, ship service, and final payment each happen once and must
be completed at the home station. Progress is saved with the campaign and
milestones trigger enabled autosaves. **New game** resets the chain in the new
session while retaining existing manual save slots. Operation Long Echo follows it.

## Ship fitting and saved loadouts

Dock at a station and open **Equipment bay [2]**. Select a slot on the left,
then an equipment card in the middle. The right panel previews power/CPU usage,
hull, shields, energy, speed, cargo, scan range, shot damage/energy, and recharge.
Choose **Buy and fit** or **Apply fitting** to commit. Selecting a card alone
does not spend credits or change equipment. Replaced modules remain owned and
can be refitted free; choosing **Empty slot** removes a utility or rig.

Every hull has one engine, one shield, and three weapon hardpoints. All fitted
weapons consume power and CPU, although only the selected weapon fires.

| Hull | Power | CPU | Utility slots | Rig slots |
|---|---:|---:|---:|---:|
| Rustwing Scout | 110 | 115 | 2 | 1 |
| Viper Interceptor | 105 | 110 | 2 | 1 |
| Mule Salvager | 110 | 115 | 2 | 2 |
| Bulwark Gunship | 145 | 110 | 2 | 2 |
| Horizon Explorer | 115 | 155 | 3 | 2 |
| Kestrel Pathfinder | 110 | 145 | 3 | 1 |
| Prospector Mining Barge | 130 | 125 | 3 | 2 |
| Magpie Recovery Tug | 120 | 155 | 3 | 2 |
| Bastion Siege Cruiser | 180 | 130 | 2 | 2 |
| Shrike Missile Corvette | 135 | 135 | 2 | 2 |
| Umbra Stealth Cutter | 130 | 145 | 2 | 1 |
| Hive Drone Carrier | 155 | 150 | 3 | 2 |
| Paragon Command Ship | 145 | 155 | 3 | 2 |

Combine different utilities: for example, a survey array and salvage drone, or
a targeting computer and repair nanobots. Identical utility modules or rigs
cannot be fitted twice. Scanner range uses the strongest fitted scanner/rig
multiplier, then multiplies by the hull bonus. General damage bonuses from
equipment add together; hull and weapon-family bonuses multiply that result. Rig speed penalties add together and reduce speed
after engine and research multipliers. Recharge rates cannot fall below zero.

These support units and general rigs are sold without a research requirement:

| Item | Credits | Power / CPU | Effect and tradeoff |
|---|---:|---:|---|
| Capacitor Support Unit — utility | 380 | 18 / 18 | +20 energy, +6 energy/s; −3 shield recharge/s |
| Shield Support Unit — utility | 420 | 22 / 18 | +7 shield recharge/s; −5 energy recharge/s |
| Expanded Cargo Rig | 300 | 8 / 8 | +180 cargo; −10% speed |
| Reinforced Armor Rig | 450 | 20 / 8 | +90 hull; −15% speed |
| Capacitor Reservoir Rig | 500 | 25 / 12 | +70 energy, +8 energy/s; −8% speed |
| Weapon Overcharger Rig | 650 | 45 / 20 | +20% weapon damage; +40% shot energy cost |
| Auxiliary Reactor Rig | 550 | 0 / 25 | +35 power capacity; −4 energy recharge/s |
| Co-Processor Rig | 500 | 12 / 0 | +35 CPU capacity; −5% speed |

Over-budget fits are blocked with an explanation. A hull change also checks slot
counts and fitting budgets before spending credits. Remove equipment from extra
slots before switching to a hull with fewer slots. Changes that reduce cargo
capacity below your current load are blocked: store materials in the hangar, spend surplus on research, or
retain more cargo capacity first. Hull changes, build assembly, module fitting,
and applying presets preserve current hull, shields, and energy, clamping them
to any reduced maximum. They do not refill them; use station repair for servicing.
Hull/build transactions also reject an already-overloaded hold until it fits.

**Saved loadouts** provides **Combat**, **Exploration**, and **Salvage** slots for
each owned hull. These labels store your own fittings independently of the
authored recipes in **Specialist builds**.
Store your current fitting, then apply it free while docked. Overwriting a preset
asks for confirmation. Presets include every module and weapon slot, use owned
equipment, and recheck your current cargo before applying. Loadouts belong to
the campaign and are included in manual saves and autosaves.

Ordinary materials occupy cargo space, including the starting 12 scrap.
Spending materials now frees their space consistently. Research data, alien
fragments, blueprints, and discovery samples use separate storage. If an older
save contains more materials than its capacity, all are retained; store some in a hangar, spend surplus, or
increase capacity before collecting additional ordinary cargo.

## Specialized hulls and complete builds

Dock, open **Shipyard [4]**, and click a hull or press **1–4** to preview it.
Use **N/B**, Page Down/Page Up, the mouse wheel, or the page buttons to browse
all thirteen hulls. **Role and stats** compares your current fitted ship with the
proposal, including power/CPU and utility/rig limits. **Buy / board hull**
purchases an unowned hull or boards an owned hull with your current equipment.
No credits are spent by selecting a card.

| Hull | Credits | Hull / shield | Speed | Cargo | Role bonus / tradeoff |
|---|---:|---:|---:|---:|---|
| Rustwing Scout | 0 | 125 / 65 | 250 | 180 | Flexible starter. No role modifier. |
| Viper Interceptor | 900 | 105 / 70 | 325 | 128 | +10% energy-weapon damage. Small hold, light armor. |
| Mule Salvager | 1100 | 170 / 70 | 205 | 380 | +20% salvage rate. Large hold, low speed. |
| Bulwark Gunship | 1700 | 245 / 110 | 185 | 220 | +10% kinetic damage. Strong armor, low speed. |
| Horizon Explorer | 2100 | 150 / 125 | 270 | 280 | +20% scan range; -15% scan cooldown. |
| Kestrel Pathfinder | 1350 | 90 / 90 | 305 | 160 | +40% scan range; -25% scan cooldown; -15% weapon damage. |
| Prospector Mining Barge | 1450 | 185 / 65 | 165 | 540 | +50% mining rate; -20% weapon damage. |
| Magpie Recovery Tug | 1800 | 200 / 85 | 195 | 460 | +50% salvage rate; -15% weapon damage. |
| Bastion Siege Cruiser | 2800 | 320 / 140 | 145 | 220 | +25% kinetic damage. Heavy defenses; very slow. |
| Shrike Missile Corvette | 2350 | 120 / 105 | 285 | 160 | +25% missile damage; +20% missile speed. |
| Umbra Stealth Cutter | 2900 | 105 / 95 | 295 | 130 | Hostiles notice it at 60% of the usual range. Light armor, small hold. |
| Hive Drone Carrier | 3300 | 240 / 150 | 175 | 260 | Carries three fighter drones. -15% weapon damage; slow. |
| Paragon Command Ship | 3100 | 190 / 165 | 225 | 240 | +15% wingman damage. -10% weapon damage. |

Prices are for bare hull ownership; stats above are before fitted equipment or
research. All hulls retain three weapon hardpoints. All hulls have unique
ship artwork, with thumbnails in the shipyard and build browser.

From **Shipyard → Specialist builds** (also available from **Saved loadouts**),
select one of these authored recipes:

| Build | Hull | Intended use |
|---|---|---|
| Frontier Starter | Rustwing Scout | Affordable first mining fit. Keep the scanner and all three starter weapons. |
| Laser Skirmisher | Viper Interceptor | Mobile energy-weapon fighter with a larger capacitor. Use orbit and manual thrust. |
| Wreck Runner | Mule Salvager | Accessible salvage fit with extra cargo. Slow down and start extraction near a wreck. |
| Armor Brawler | Bulwark Gunship | Close combat with reinforced armor and kinetic damage. Heavy fitting reduces speed. |
| Deep Survey | Horizon Explorer | Long expeditions using earned discovery equipment, a salvage tool, and extra cargo. |
| Signal Runner | Kestrel Pathfinder | Fast scanning and light salvage. Fragile armor makes range control important. |
| Belt Harvester | Prospector Mining Barge | Strip mining with a large hold and rapid cycles. Higher throughput consumes more energy. |
| Wreck Reclaimer | Magpie Recovery Tug | Fast salvage cycles, loot attraction, and a large hold. Tools still need manual activation. |
| Rail Siege | Bastion Siege Cruiser | Heavy railgun platform with capacitor support. Slow pursuit; use keep-at-range. |
| Missile Kiter | Shrike Missile Corvette | Missile damage and speed bonuses with capacitor support. Hold distance from heavy guns. |
| Silent Hunter | Umbra Stealth Cutter | Opens with a railgun shot from the cloak, then jams what is left. Do not trade shots. |
| Drone Mother | Hive Drone Carrier | Lets the drones fight while strong shields hold. Stay close: drones only attack near you. |
| Wing Leader | Paragon Command Ship | Best with two wingmen. Rally when shields run low; the wing hits hardest while it lasts. |

Open **Equipment and cost** to see every included item, what you already own,
and which entries are locked. Hover a locked row for its requirement. The total
covers only missing hulls and purchasable equipment; required research and
separate discovery fabrication must be completed first. Owning equipment already
satisfies its unlock requirement. Deep Survey uses three earned discovery items;
Rail Siege requires an unlocked/owned Railgun. Builds grant no research or rewards.

**Assemble build** buys missing items and replaces the complete fitting in one
transaction. Insufficient credits, missing unlocks, excess power/CPU, unavailable
slots, remote access, or too much cargo block the entire transaction. No partial
purchase occurs. Previously owned hulls and equipment remain yours; shared items
are bought once and reused without charge. Your custom saved loadouts are kept.
Store a customized fitting in **Saved loadouts** before replacing it if you want
to restore that arrangement later. A build does not automatically save the fit
it replaces, repair your ship, or start mining/firing. Refit mission equipment
when an objective requires it; it stays owned after a build change.

The **Frontier Starter** recipe costs 120 credits on a fresh campaign and adds a
Mining Laser beside the Basic Scanner. It is affordable from the starting 160
credits. The **Belt Harvester** costs 3,540 credits with starter equipment and
Shield Capacitor research already unlocked; the total decreases for owned gear.
Its Strip Miner completes 6-unit cycles every **1.6 seconds**, using **15 energy
per cycle**, before cargo or depletion limits. Extra speed does not create more
ore in a deposit. The comparable Magpie fit salvages 4 units every 1.6 seconds
with its Salvage Drone, at 7.2 energy per cycle.

Five specialist rigs can also be fitted manually on any compatible hull:

| Rig | Credits | Power / CPU | Effect and tradeoff |
|---|---:|---:|---|
| Mining Focus Rig | 460 | 22 / 22 | +25% mining rate; +25% mining energy per cycle. Only affects fitted mining tools. |
| Salvage Processor Rig | 490 | 18 / 26 | +25% salvage rate; +20% salvage energy per cycle. Only affects fitted salvage tools. |
| Survey Telemetry Rig | 420 | 8 / 24 | Scan range x1.15 (strongest array wins); -25% scan cooldown; +10% weapon energy cost. |
| Missile Fire-Control Rig | 540 | 30 / 22 | +15% missile damage; +25% energy cost for all weapons. |
| Kinetic Stabilizer Rig | 540 | 32 / 18 | +15% kinetic weapon damage; -6% base speed. |

Mining/salvage hull and rig rate multipliers shorten cycle time; they leave units
per cycle, stock, range, and tool requirements intact. Energy modifiers apply to
energy **per cycle**, so faster cycles also increase energy usage per second.
Partial-cycle work, full holds, damage interruption, and energy exhaustion still
use the normal extraction rules. Only the strongest fitted extraction tool runs.

Weapon-family bonuses affect actual shots: energy means pulse/plasma/void,
kinetic means cannon/railgun, and missile means the Missile Rack. Missile speed
also feeds the targeting predictor; range is unchanged, and missiles are still
unguided. Scan cooldown multipliers shorten the four-second base pulse cooldown;
range remains governed by the strongest fitted array and the hull multiplier.

## Mining, salvaging, and cargo sales

For a first mining trip:

1. Dock and open **Equipment bay [2] → Utility 2**. Use **Next page / N** to
   find the **Mining Laser**, preview it, then **Buy and fit / 120 cr**. The
   starting 160 credits cover it without selling your starting scrap.
2. Undock, open **J → Resources**, and choose **Ferrite asteroid** to set a
   waypoint. Known wrecks appear in this list too; Q reliably reveals resource
   sites inside scanner range, including hidden dense asteroids.
3. Approach within **240 m**, release movement controls, and slow below **70 m/s**.
   Right-click the asteroid to select it, then press **F**. If no resource is
   selected, F attempts the nearest known unfinished resource within 350 m.
   **E** also starts/stops extraction at a nearby resource site.
4. Keep position while the beam and progress bar run. Each completed mining cycle
   transfers up to four ore directly into your hold. F stops extraction.
5. Return to a station and open **Cargo exchange [6]**. Sell ore for credits or
   store it in **Station hangar [7]**. **Sell 10** sells up to ten unreserved
   units; **Sell all / Surplus** asks for confirmation and excludes mission
   reserves. Select **Sell from ship** or **Sell from hangar** as the sale source.
   Prices, stock, and reserved quantities are visible before sale.

### Station prices and trade runs

Each station pays its own price for each trade material. The sponsoring faction
sets what is in demand, and remote (higher-difficulty) stations pay a little
more. Prices are fixed per station, so you can plan around them:

| Sponsor | Pays more for | Pays less for |
|---|---|---|
| Frontier Union | weapon parts, shield parts | engine parts |
| Helix Research | engine parts, scrap, ore | weapon parts |
| Belt Cooperative | engine parts, weapon parts | ore, shield parts |

Stations also **sell** the goods they are not short of. Open **Cargo exchange →
Buy goods**: each row shows the price, the stock on the shelf, and the best price
a station you have charted pays for it. **Buy 10** or **Buy max** (confirmed)
puts goods in your hold, limited by stock, credits and free cargo space.

- A station charges about 20% more than it pays (less your reputation
  discount, but always more than it pays), so profit comes from hauling goods
  to a station that needs them, or from buying the goods a haulage contract asks for.
- High-demand goods are not sold at that station.
- Each station stocks up to 60 ore, 50 scrap and 12 of each part type, half
  again for goods in low demand there. An emptied shelf refills over four jumps.

Vesper-9 keeps the base price for ore (8) and scrap (5). **Cargo exchange** shows
each price, whether it is high or low demand, and the best price at any station
you have charted. In the **route planner**, every station stop shows what your
unreserved ship cargo would sell for there and how that compares with selling
here once the fuel for the trip is paid. Haulage contracts pay according to the
destination's price.

Extraction runs in flight, so enemies can attack. Firing weapons, incoming damage,
moving too fast, leaving tool range, running out of energy, or filling the hold
stops the operation. Menus and the tactical map pause it. Docking and sector
travel stop it. Partial progress stays on that site, including in saved games;
select the site and restart when ready. Energy is consumed continuously at the
listed cycle rate, while normal ship recharge continues.

All extraction tools occupy **utility slots** and consume fitting power/CPU.
Only the best fitted tool for the current activity operates; tools do not stack
their yields. You can fit a miner and a salvager together to handle either job.

| Tool | Acquisition | Power / CPU | Yield / cycle | Energy / cycle | Range |
|---|---|---:|---|---:|---:|
| Mining Laser | 120 credits | 12 / 14 | 4 ore / 4 seconds | 6 | 240 m |
| Strip Miner | 620 credits | 28 / 26 | 6 ore / 3 seconds | 12 | 280 m |
| Salvage Cutter | 100 credits | 12 / 16 | 3 materials / 4 seconds | 5 | 220 m |
| Salvage Drone | Existing research unlock, then 620 credits | 8 / 18 | 4 materials / 3 seconds | 6 | 300 m |
| Prospector Recovery Array | Existing exploration fabrication | 9 / 25 | 5 materials / 2.5 seconds | 6 | 350 m |

The drone and Prospector array retain their loose-loot attraction; the Prospector
also retains its scan bonus. Salvaging recovers scrap first, then components.
At a nearly full hold, a cycle transfers only what fits and leaves the rest at
the site. Deposits and wrecks never refill merely because you save/load or travel.

Every system has two finite ore deposits and an abandoned industrial hulk.
Defeated enemies leave additional salvage wrecks alongside their normal loot.
Boss wrecks hold more material. Activating an original **Asteroid Field**,
**Abandoned Wreck**, or **Derelict Station** encounter adds a workable deposit or
hulk alongside that encounter; those encounters can still spawn enemies.
The new standalone deposits do not themselves spawn enemies when worked.

| Material | Base price per unit (see station prices above) |
|---|---:|
| Ore | 8 credits |
| Scrap | 5 credits |
| Weapon parts | 18 credits |
| Engine parts | 16 credits |
| Shield parts | 16 credits |

The exchange buys ordinary materials at each station's own price. Research data, alien fragments, discovery samples, and equipment are
not sold there. Selling from the ship frees cargo immediately; hangar sales
leave the ship unchanged. A successful sale creates an autosave when
enabled. The tested starter loop mines 32 ore, sells it for 256 credits, and buys
a Salvage Cutter while retaining the miner and starting scrap. Travel, combat,
and repairs can change your actual earnings.

## Station hangars and mission cargo protection

Dock and press **7**, or select **Station hangar**. Each station has its own free
material storage. Nothing is transported between stations automatically.

| Control | Action |
|---|---|
| **1 / 10 / All** buttons | Choose the quantity for each row's transfer buttons. |
| **Store** | Move that material from ship to the local hangar. |
| **Take** | Retrieve it into the ship; the button shows only the quantity that fits. |
| **Store all materials** | Deposit all seven supported material types in one action. |
| **View next station** | Inspect another known station's storage. Remote transfers are disabled. |
| **View local station** | Return to the hangar where you are docked. |
| **Cargo exchange** | Sell from the ship or the local hangar. |

The hangar accepts ore, scrap, weapon parts, engine parts, shield parts, research
data, and alien fragments. Research data and alien fragments retain their
zero-cargo weight, including when retrieved into a full hold. Dedicated discovery
samples remain in their existing journal container. Stored materials survive
travel, save/load, and ship loss. Starting a new game creates empty hangars for
that new campaign; existing manual saves remain intact.

Research automatically uses **unreserved ship materials first, then local
hangar materials**. Its resource summary shows the combined spendable balance.
Remote stock does not count. Silent Forge's material hand-ins use ship plus
**home-station** stock, including the reserved quantities, and still require
completion of the named mining/salvage objective. You must dock at home to submit.

Mission protection is always enabled for the current material objective:

- During **Feed the forge**, reserve up to **20 ore**.
- During **The broken relay**, reserve up to **8 scrap and 4 engine parts**.
- Reserve home-hangar stock first, then ship cargo, then stock at other stations.
  The total reservation never exceeds the requirement; surplus stays available.
- Transfers, new resources, sales, and objective changes immediately update the
  reservations. Finishing a hand-in releases that objective's reservation.
- Both ordinary sales and research exclude reserved units. No future objective's
  materials are reserved before that objective becomes active.

To deliberately sell protected materials, select **Sell reserved...** on the
exchange and confirm the named quantity and price. Cancelling changes nothing.
This override applies only to that sale; protection remains on for remaining or
replacement stock.
Protection prevents accidental spending; ship cargo still follows normal ship-loss
rules. Keep supplies in a hangar when you want them stored safely.

## Target selection and aiming

Right-click a visible object to select it. **T** selects the nearest hostile,
**Y** cycles detected hostiles by distance, and **U** clears the selection. The
selected target gets brackets, a distance readout, and an off-screen direction
marker. Hostiles also show hull, shields, weapon range, and firing readiness.

The green lead reticle predicts where to aim with your current weapon, accounting
for projectile speed and inherited ship velocity. It appears only when a shot can
reach the target before expiring. Predictions assume constant target velocity;
turns and acceleration can still cause a miss.

**L** toggles optional aim assist. It starts **off** and the preference persists.
When enabled and a valid hostile lead exists, the ship aims at that lead point.
You still choose when to fire and control movement. Boost follows your mouse
direction. If the target is lost or there is no reachable lead, aiming follows
the mouse again. Aim assist is not missile homing or autopilot.

Hostiles and loose loot appear only within sensor range (twice your scanner pulse
range: 1,280 m on the starter ship). A destroyed target or one that leaves sensor
range is cleared. Known sites and your station/jump beacon remain available at
any distance; undiscovered sites stay hidden until found through exploration or
scanning. Target selection survives saving/loading and clears on sector travel.

## Approach, orbit, and keep at range

Select a known contact with **right-click** or the **J contact list**, then press
**B**, **N**, or **I**. The flight panel also has clickable command buttons;
**Z** opens their options. The tactical map's selected-contact panel includes a
**Flight commands** button. Starting a command closes the menu/map into flight.

| Command | Behavior |
|---|---|
| Approach (B) | Fly toward the target, brake within interaction distance, then release control. |
| Orbit (N) | Circle the target, following its movement within your ship's speed limit. Defaults to 300 m clockwise. |
| Keep at range (I) | Approach or back away to maintain distance, matching target movement. Defaults to 450 m. |
| Stop (X) | Cancel the current command and brake with bounded acceleration until stopped. No target needed. |

In **Z**, adjust orbit and keep-at-range distances from **100 to 1,200 m** in
**50 m** steps, and choose clockwise or counterclockwise orbit. Changes also
update a matching active command. Preferences are remembered between sessions.
Distances are measured **between object centers**, and a moving target or turn
can temporarily change the actual separation.

Approach uses a suitable stopping distance for each type of contact: 120 m from
stations/beacons, closer to loot, and inside site interaction/extraction range.
Press **E** to dock or interact and **F** to start mining/salvage when ready.
Commands do not automatically dock, fire, boost, mine, or travel between systems.
Normal proximity loot collection still applies. Aim assist remains independent.

Any manual movement or boost input immediately returns control to you. Changing,
clearing, destroying, or losing the target cancels the maneuver and brakes;
commands never silently switch to a newly selected contact. Starting extraction
also cancels the maneuver. Pause, menus, and the map suspend movement; docking,
sector travel, ship loss, and New Game clear active commands.

Only known contacts can be used; a waypoint is still a navigation marker.
Maneuvers respect ship speed and acceleration, so faster targets can outrun you.
They do not plan routes around hazards or obstacles. A command that would steer
outside the system boundary stops and brakes. Watch the flight panel for status.

## Tactical map, waypoints, and missions

**M** opens a map that pauses flight. Close it with M, Esc, or the Close button.

| Map input | Action |
|---|---|
| Mouse wheel / + / − | Zoom from 1× to 8×; wheel zoom follows the pointer |
| Middle-button drag | Pan within the system |
| Home / End | Center on your ship / fit the whole system |
| Left-click | Set a waypoint; the map stays open |
| Right-click | Select a contact |
| 1 / 2 / 3 / 4 / 5 | Toggle labels / cleared sites / hostiles / loot / traffic |

The same layer switches are clickable and remembered. Squares mark your station
or jump beacon, triangles hostiles, diamonds civilian traffic, and circles sites or loot. A white dot marks
your ship; the large faint circle shows sensor range. Labels move or hide when
crowded; zoom in or hover a contact to give its label priority. Right-click to
read its full name and details in the target panel. The minimap also supports
left-click waypoints and right-click selection.

Press **J** for contacts sorted by distance, with All, Discoveries, Resources, Sites,
Hostiles, Traffic, and Loot tabs. Choose a site or loot item to select it, set a waypoint, and start Approach;
choose a hostile to track it, or a civilian ship to fly up to it. **V** marks your selected target's current position. A waypoint to a
moving contact is a fixed location, not a route that follows it.

Waypoints show distance, a direction indicator, and estimated arrival time when
you are moving toward them. ETA uses current closing speed and changes as you
turn or accelerate. Arrival produces a notification. **C** clears the waypoint.
Waypoints are saved and clear on sector travel. They do not steer your ship.

**R** marks your home station or jump beacon. Systems without a station now have
a jump beacon at their center. Within 240 m, **E** opens travel there; **G** opens
the travel screen anywhere. Departure requires a station/beacon within 240 m
or an already docked ship. Nearby stations and sites show the current interaction key.

Click an active mission in the station mission board to track it. New accepted
missions become tracked automatically. The flight HUD shows its title, destination
and progress; after a tracked mission is claimed, another active mission can be
shown. Sector travel asks you to confirm the destination and fuel charge.

## Scan intel before you engage

Wrecks, caches, distress signals, ambush beacons, drone complexes, shrines,
anomalies, ruins, defense grids and strongholds each hold a fixed encounter.
Pulse the scanner (**Q**) with such a site in range to read it. The target
panel, the map's target panel and Nav (**J**) then show, for example:

`Threat 3 | Intel: pirate lure | 7 hostiles (5 Raider Scout, 1 Raider Gunship, 1 Raider Missile Boat) | scrap and research`

- A **distress signal** is reported as a *pirate lure* or a *genuine distress
  call, survivors aboard* (credits and research, no fight).
- A **smuggler cache** is reported as *rigged: raiders warp in* or *unguarded*.
- Every other site lists the hostiles that will appear, boss first.
- Sites named by an active mission contract are tagged *contract target*.
- Unscanned sites read *Scan for intel*; the label under a site in flight shows
  the short form (*Threat 3 | Intel: pirate lure, 7 hostiles*).

Intel is never wrong: the encounter is fixed per site whether or not you scan
it, so reloading a save does not change it. Discovery sites, survey sites,
resource sites and the Silent Forge relay keep their own scanning rules. The
"intel gathered" mark is saved with each site; older saves load with no intel
gathered (save format unchanged, 15).

## Discoveries and exploration rewards

Each system has four dedicated discovery sites: a **ship log**, an
**abandoned research station**, an **unusual signal**, and a **rare material deposit**.
They contain 16 authored records across four expedition stories. Stories can recur
in different systems; locations, rewards, and completion are tracked separately
for each system. These sites do not spawn a combat encounter when investigated,
although normal system enemies and hazards still exist during flight.

To begin:

1. Open **J → Discoveries** and choose the known ship-log contact. You can also
   use **K → Track discovery** to mark the nearest known unfinished discovery.
2. Fly within scanner range and press **Q**. The pulse surveys the site; discovery
   surveys always succeed within range once the scanner cooldown is ready.
3. Approach within interaction range and press **E** to read the recovered telemetry.
4. Click **Recover record and sample** to archive the entry and receive its reward.
   Reading alone does not claim it. The next clue becomes a known local contact;
   **Track the next clue** sets a waypoint to it.
5. Follow the chain from log to station to signal to deposit. You can also find
   sites independently with your scanner and recover them in another order.

Each recovery awards **one rare sample**, **two research data**, **100 score**,
and **80 + 20 × system difficulty credits**. A site pays out once per campaign;
reloading or leaving and returning does not create another reward. Discovery and
fabrication actions create rotating autosaves when autosaves are enabled.

Open **K** to reread recovered records, see blueprint progress, and inspect samples.
The journal is also available from the station and pause menu. Flight pauses
while reading. Your configured scan and interaction keys appear in the journal.

| Rare sample | Guaranteed source | Use |
|---|---|---|
| Archive cores | Ship logs; some deposits | Survey, drive, and salvage electronics |
| Living alloy | Research stations; some deposits | Shield frames and recovery equipment |
| Phase crystals | Unusual signals; some deposits | Shield and drive stabilization |

Samples occupy a dedicated container outside normal cargo capacity. A full cargo
hold cannot discard them. Their counts are saved and shown under **K → Samples**.

## Equipment earned through exploration

Discovery totals permanently unlock the following blueprints. Then dock at a
station, open **K → Blueprints**, and fabricate using credits and rare samples.
The menu shows your progress, material balances, and any missing requirement.

| Equipment | Blueprint requirement | Fabrication cost | Benefit |
|---|---|---|---|
| Cartographer Survey Array — utility | 1 ship log | 120 credits, 1 archive core | +60% scan range and corresponding contact detection range |
| Living-Lattice Shield — shield | 2 research stations | 350 credits, 2 living alloy, 1 phase crystal | +65 shield capacity; +6 shield recharge per second |
| Echo-Stabilized Drive — engine | 3 unusual signals | 480 credits, 3 phase crystals, 1 archive core | +22% speed, boost capability, +3 energy recharge per second |
| Prospector Recovery Array — utility | 2 material deposits | 300 credits, 2 living alloy, 1 archive core | Loot attraction; +25% scan range; salvage 5 units / 2.5 seconds at 350 m |

Fabrication consumes the listed resources once and adds the module to your owned
equipment. **Fit it in the station Equipment bay**; fabrication does not replace
your current loadout. The utility arrays can share a ship with other utilities;
their scanner bonuses use the strongest fitted scanner. These modules cannot be purchased from the ordinary
research tree without earning their exploration blueprints.

The deterministic progression test obtains all four modules using discoveries
from the first four systems, normal travel charges, and the starting credit
balance. Actual flight may require repairs or other purchases, so your spending
can change when you can afford fabrication.

## Troubleshooting

- **Externally managed Python / missing Pygame:** use `bash setup_linux.sh`, then
  `bash run_linux.sh`. Do not use `sudo pip` or `--break-system-packages`.
- **Broken `.venv` after a Python upgrade or moving the game:** rename `.venv` to
  an unused backup name and rerun setup. Saves are outside that environment.
- **No matching wheel:** check `python3 --version` and `uname -m`. You can select
  an already-installed alternative for a fresh environment with
  `env STARFALL_PYTHON=python3.12 bash setup_linux.sh`.
- **No window:** run from your local graphical desktop, not a text-only TTY or
  SSH shell. Try one display backend at a time:

  ```sh
  env SDL_VIDEODRIVER=wayland bash run_linux.sh
  env SDL_VIDEODRIVER=x11 bash run_linux.sh
  ```

  X11 needs X11 or XWayland available. Do not force the dummy backend for normal
  play; it deliberately opens no visible window.
- **Can't save:** check free disk space and permissions on the save directory.
  The error appears in the game and terminal; a failed save-and-quit stays open.
- **Unexpected settings:** rename `settings.json` while the game is closed to
  return to defaults. This does not remove save slots.
- **No sound:** check the desktop output and in-game master/mute settings, then
  use Settings → Sound / atmosphere → Retry audio. `--no-audio` runs silently.

- **Windows, "The game's files are missing":** extract the whole zip file; do not start the game
  inside it. A virus scanner may also have removed a file.
- **Windows, the game does not start or stops:** read `game.log` in `%LOCALAPPDATA%\starfall-frontier`,
  or `game.previous.log` if you have started the game again since.

## Checks and project structure

Headless installation check, using a temporary data folder:

```sh
bash run_linux.sh --smoke-test
```

Regression tests:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

**All local checks in one command** (there is no hosted CI; run this before
committing). It compiles every source file, lints with pyflakes, runs the unit
tests and the smoke test, and prints a pass/fail summary. Everything runs
headless against a temporary save folder, so real saves and settings are never
touched. Install the lint tool once with `bash check.sh --setup`.

```sh
bash check.sh                  # everything (about 2-3 minutes with four processor cores)
bash check.sh -k palette       # unit tests limited to names matching "palette"
bash check.sh --install-hook   # run the checks before every git push
```

Linting is expected to be clean: any pyflakes warning fails the check.

**Economy simulation.** `tools/economy_sim.py` plays scripted runs headless
against the real game code (a simple autopilot flies, fights, mines, salvages,
trades and runs contracts) and reports credits per hour by activity and
difficulty. It also checks for trade loops that make money, deliveries that
can be filled at the destination, the finite ore and salvage in the sector, and
the average value of a kill. Each run uses its own temporary data folder.

```sh
.venv/bin/python tools/economy_sim.py --static-only      # prices and exploit checks (seconds)
.venv/bin/python tools/economy_sim.py --minutes 30 --seeds 3 --json report.json
```

The autopilot is quicker than most players (about 200 kills an hour), so read
the numbers as a comparison between activities rather than what a player earns.
The `bounty-wing` and `contracts-wing` runs fly the same routes with rookie
wingmen hired at the start (their fees and wages count against earnings).

| File | Purpose |
|---|---|
| `check.sh` | Local checks: compile, pyflakes, unit tests, smoke test |
| `first_flight.py` | Guided first flight: goals, checks, the goal card, skip and save data |
| `save_manager.py` | Save / Load > Manage: slot names, copying saves into manual slots, deleting saves |
| `new_game_plus.py` | New Game+: unlock, the carry-over screen, starting the next cycle and its hostile and pay scaling |
| `offensives.py` | Faction offensives: starting them at contested stations, picking a side, the waves, rewards, the deadline and the Battle screen |
| `faction_stories.py` | Faction stories: their text, steps, sites, defences, named ships, decisions, screen and save validation |
| `simulator.py` | The combat simulator: choices, the fight, putting the campaign back, results |
| `arena.py` | The survival arena: waves, upgrades, points, the table of best runs |
| `abilities.py` | Ship abilities: keys, waiting times, the cloak, jammer, decoy and drones, and their drawing |
| `ability_data.py` | What each hull's ability is called, does and costs |
| `mystery_signals.py` | Mystery signals: when they appear, choices, later and lasting consequences, screens and save validation |
| `signal_data.py` | What each signal says, its choices and what comes of them |
| `passengers.py` | Passengers: offers, wishes, fares, bounty hunters, the Passengers screen and save validation |
| `freighters.py` | Your own freighters: captains, routes, pay, raids, the Freighters screen and save validation |
| `warlords.py` | Warlord rematches: challenges, the two phases, rewards, the Warlords screen and save validation |
| `warlord_moves.py` | The moves warlords use in rematches: warnings, damage and drawing |
| `warlord_data.py` | What each warlord does and says, rematch pay and the Mk III trophies |
| `captains_log.py` | The captain's log: writing entries, milestones, its screen and save validation |
| `paint.py` | Ship paint: colors, markings and trails, painting the hull art, the Paint shop and save validation |
| `outpost.py` | Your outpost: building, storage, modules, refining, raids, turrets and its screen |
| `traffic.py` | Civilian traffic: routes, patrols, ambushes, hailing, trade, piracy and fines |
| `traffic_data.py` | The civilian ships' numbers, shared with the hostile tables |
| `smuggling.py` | Contraband: the black market, inspections, fines, bribes and their screens |
| `ashfall.py` | The Ashfall region and its story: opening it, sites, fights, the decision, screens and save validation |
| `ashfall_data.py` | The Ashfall's systems, hostiles and the Captured Star |
| `finale.py` | The Last Watch: its stages, allies, the battle for the gate, the Witness, the decision, screens and save validation |
| `finale_data.py` | The Last Watch's texts, waves, allies, rewards and the Witness |
| `epilogue.py` | The epilogue: writing its pages from the campaign, showing them, and save validation |
| `gravity.py` | Gravity wells, the Anchor's tether and the Stoker's thrown wells |
| `boarding.py` | Boarding: disabling ships, the jobs aboard, captives, the explosion and its screen |
| `boarding_data.py` | The Boarding Bay |
| `smuggling_data.py` | The contraband goods and the Smuggler's Hold |
| `hostile_roles.py` | Specialist hostiles: where they appear, cloaks, repairs, energy drain and beams |
| `ui_style.py` | The shared look of panels and buttons: shaded cards, smooth outlines, icons |
| `rendering.py` | The canvas: logical layout to real pixels, full-resolution sprites and text, shared turned sprites |
| `audio_system.py` | Ambience, loops and effects: loading, mixing, fading and panning; the sound settings |
| `music.py` | Which music plays, how its layers follow a fight, and reading and fading the pieces |
| `route_planner.py` | Multi-stop routes: search, preferences, the planner screen and save validation |
| `mining_feedback.py` | The extraction panel, beams and yield labels |
| `varied_sites.py` | Optional survey sites: the six types, their choices, rewards and records |
| `slice_generated_assets.py` | A note on where the sprites come from; it does nothing |
| `tools/extract_art.py` | Cuts the sprites out of `assets/source_sheets` at full resolution |
| `tools/make_hull_art.py` | Builds the Umbra's, Hive's, Paragon's and Witness's sprites from parts of existing ships |
| `tools/make_hostile_art.py` | Builds the specialists', civilian ships', minelayer's, drone controller's and probe's sprites from existing art |
| `hazards.py` | System hazards: asteroid rocks, nebula stealth, radiation waves, signal pulses, their warnings and drawing |
| `weapon_upgrades.py` | Weapon marks and specialties: costs, effects, validation and the Weapon upgrades screen |
| `pilot_skills.py` | Pilot skills: experience, levels, the eight skills and their stat bonuses, retraining and the Pilot screen |
| `elites.py` | Elite hostiles: the chance of one appearing, the traits, regeneration, volatile blasts and bounties |
| `sector_news.py` | Sector news: the station news feed, market shortages and their prices, and the news screen |
| `combat_log.py` | Combat log: weapon, ship, wingman and damage figures, recent fights and their two screens |
| `wingmen.py` | Hired wingmen: station rosters, hiring and wages, orders, flight, ranks, repairs and the Wingmen screen |
| `wing_tactics.py` | How wingmen decide: targets, falling back, guarding, steering around rocks, aiming, fetching loot |
| `territory.py` | Faction territory: station owners and holds, contract and unrest shifts, takeovers, contested prices and the owner's extra contract |
| `tools/make_music.py` | Composes and renders the music (not used by the game) |
| `tools/economy_sim.py` | Headless economy simulation and exploit checks (not used by the game) |
| `main.py` | `Game` class: startup, main loop, flight keys and drawing; command-line options |
| `flight_loop.py` | One frame of the game as named steps: timers, your ship, hostiles, mines, shots, losses, loot, autosave clock |
| `game_data.py` | Window/world size, colors, and the weapon, module, hull, enemy, research and loot tables |
| `utils.py` | Small math, drawing and formatting helpers |
| `objects.py` | Art loading, notifications, projectiles, mines, loot, starfield |
| `world.py` | Sector systems, missions, and sites (points of interest) |
| `ships.py` | Player ship and hostile ships (movement, weapons, AI) |
| `sector.py` | System generation, spawning, site encounters, scanner pulse |
| `boss_gear.py` | Boss trophy equipment, defeat counts and their save checks |
| `achievements.py` | Campaign statistics, profile achievements and the statistics screen |
| `accessibility.py` | Accessibility page, high contrast, reduced flashing, sound captions, press-to-fire and flight speed |
| `palette.py` | Standard and color-blind friendly palettes, applied in place to the shared colors |
| `gamepad.py` | Controller events translated to key presses, analog sticks and triggers, the system map cursor, the controller and Remap buttons pages |
| `pad_layout.py` | Controller button names, the default flight-button layout, and assigning and validating remapped buttons |
| `challenges.py` | Challenge runs: the rules, goal, results page and finished runs in the profile |
| `campaign_mode.py` | Difficulty levels, ironman rules, the new campaign and campaign over screens |
| `special_contracts.py` | Escort, rush delivery and strike contracts: offers, terms, timers, the freighter |
| `living_sector.py` | Unrest, regrouping patrols and new sites in systems left alone |
| `station.py` | Research, equipment, shipyard, repairs, mission board actions, sector jumps |
| `savegame.py` | Snapshots, validated save/load staging, autosaves, new game |
| `version.py` | Shared release identity for menu, window, launcher output, and saves |
| `video.py` | Resolution presets/detection, display previews, Keep/Revert, timeout and startup recovery |
| `interface.py` | Interface core: colors, text, buttons, panels, moving between screens and where Back leads, preferences, notices |
| `menu_input.py` | Mouse and keyboard input for menus, station shortcuts and the keys that work everywhere |
| `session_menus.py` | Main menu, pause, save list and confirmations; starting, saving, loading and quitting |
| `menus.py` | Settings, key bindings, flight help and catalog screens |
| `station_menu.py` | The station menu: groups, status lines and what needs attention |
| `fleet_data.py` | Hull roles, the hulls added since the first five, specialist rigs, and complete build recipes |
| `reputation.py` | Faction standings, station prices, rank equipment, deliveries, history, and migration |
| `fleet.py` | Shipyard/build previews, cost and unlock checks, atomic assembly |
| `fitting.py` | Hull fitting limits, rig/utility tradeoffs, stat previews, saved loadouts |
| `logistics.py` | Station hangars, transfers, mission reservations, shared research costs, save validation |
| `long_echo.py` | Operation Long Echo: stages, story sites, the array hold, the Hush and its nodes, the endings, screen, save validation |
| `expedition.py` | Silent Forge objectives, rewards, mission sites, boss definition, journal, save validation |
| `industry.py` | Mining, salvage wrecks, resource validation, extraction HUD, cargo exchange |
| `navigation.py` | Targeting, intercept prediction, maps, waypoints, jump beacons |
| `maneuvers.py` | Target-relative steering, flight commands, manual override, saved command validation |
| `exploration.py` | Discovery surveys/recovery, journal, fabrication, validated reward ledger |
| `discovery_content.py` | Authored stories, rare samples, and exploration equipment definitions |
| `persistence.py` | JSON encoding/validation, backups, slot inventory |
| `contracts.py` / `contract_board.py` | Keeping accepted contracts completable; per-station contract offers, haulage hand-in, board validation |
| `market.py` | Per-station material prices, best-price hints, route-planner trade notes |
| `scan_intel.py` | Fixed encounter plans per site, scan intel text, save validation of the intel flag |
| `visual_fx.py` | Per-system painted skies and planets, additive glow, bloom, painted effects, engine plumes and particles (cosmetic, never saved) |
| `preferences.py` | Validated settings, bindings, continuous flight input mapping |
| `platform_support.py` | User-data directories and atomic file replacement |
| `windows_start.py` | How the Windows version starts: the log and the error messages |
| `tools/build_windows.py` / `tools/windows/` | Builds the Windows download; its launcher, icon, read-me and licences |
| `setup_linux.sh` / `run_linux.sh` | Isolated dependency setup and launcher |
| `tests/` | Linux, saves, menus, targeting, maneuvers, discoveries, fitting, fleet builds, industry, and progression tests |
| `VALIDATION.md` | Executed checks and remaining hardware verification |
| `assets/` | Original v3 integrated art and source sheets |

Do not run `generate_assets.py` unless you intend to replace the integrated art
with placeholder shapes. Its optional dependency can be installed with
`.venv/bin/python -m pip install -r requirements-art.txt`.
`tools/extract_art.py`, which needs the same file, cuts the real sprites out of the
source sheets again; run `tools/make_hostile_art.py` after it.

The player guide PDF is generated from the game: `docs/guide/build_guide.py`
renders fresh screenshots headlessly (with a throwaway save folder) and reads
the weapon, hull, equipment, research and station-price tables from the game
data; the prose is in `docs/guide/guide_content.py`. Rebuild it with:

```sh
.venv/bin/python -m pip install -r requirements-docs.txt
.venv/bin/python docs/guide/build_guide.py
```

## Official dependency references

- [Pygame CE 2.5.8](https://pypi.org/project/pygame-ce/2.5.8/)
- [Pygame CE installation](https://github.com/pygame-community/pygame-ce)
- [Display backends and Wayland](https://pyga.me/docs/ref/display.html)
- [Arch python-pip](https://archlinux.org/packages/extra/any/python-pip/)

# v3.77 — The Last Watch

Save format 49. Imports formats 2–49; v3.76 and earlier cannot read format-49 saves.

- New: the campaign has an ending. Beat the Warden of Axiom, then open **The Last Watch** [O].
  Build a lock for Axiom Gate and hold the gate against three waves of Sentinels and the Witness.
- Up to seven allies come, by what you did: the three factions, the crew of the Tern, Lantern Rest,
  your outpost, and a warlord you have beaten in three rematches.
- The Witness uses attacks it has learned from the warlords you have beaten.
- Three decisions about the gate, each with its own reward. One brings the Witness's Eye (utility).
- An epilogue of six pages, written from your campaign. Keep flying afterwards or start New Game+.
- Two new achievements: The last watch, and Everyone came.
- Campaigns that have already beaten the Warden can start at once. New Game+ starts the story anew.
- Player's guide: a chapter on The Last Watch; now `docs/Starfall_Frontier_v3.77_Players_Guide.pdf`.

# v3.76 — Windows version

Save format 48, the same as v3.70 to v3.75.

- New: a download for 64-bit Windows 10 and 11 that runs without installing Python. Extract
  `Starfall_Frontier_v3.76_Windows.zip` from the [releases page](https://github.com/DarkStar1129/starfall-frontier/releases) and start
  **Starfall Frontier**.
- Windows may warn that the program is not signed: **More info**, then **Run anyway**.
- Saves can be copied between Linux and Windows.
- Errors on Windows are shown in a message, with the details in `game.log` in the save folder.
- On both systems: the game brings its own font, the window has an icon, and the very first window
  is larger on 1440p and 4K screens.
- Player's guide: now `docs/Starfall_Frontier_v3.76_Players_Guide.pdf`.

# v3.75 — difficulty tuning

Save format 48, the same as v3.70 to v3.74.

- Fixed: Railgun and Void Lance shots hit the same ship twice and did twice the damage shown.
  Each shot now hits a ship once and flies on to one more ship behind it with 60% of its force.
  Their damage was raised from 58 to 90 and from 88 to 140, so against a single ship they are
  about a fifth weaker than before. Hostiles that use them hit as hard as before.
- The Warden of Axiom's shots, which cannot be dodged, do a third less damage in the first fight and
  40% less in rematches, where it also has 15% less hull and shield.
- The Hollow Prophet fires more than twice as often and hits harder. In rematches its moves come
  sooner and void rain hurts a little more.
- Warlords aim further ahead of you with each rank of a rematch.
- Bounty hunters who chase a passenger now fit the system: two to five ships, led by an elite from
  difficulty 2. These passengers pay more.
- Stronger abilities: Patch up (40% of the hull, up to 70%, ready after 36 s), Blast charge (thrown
  the way you aim), Tractor beam (the held hostile cannot fire), Blink (restores 15% shield), Flash
  pulse (800 m, 5 s).
- Player's guide: now `docs/Starfall_Frontier_v3.75_Players_Guide.pdf`.

# v3.74 — survival arena

Save format 48, the same as v3.70 to v3.73.

- New: a survival arena in the combat simulator [T]. Waves of hostiles get harder without end,
  and every fifth has a leader.
- After each wave you choose one of three upgrades, 15 in all, that last for the run.
- Points for hostiles, waves and speed, and a table of your best runs in every campaign.
- Nothing in the arena changes your campaign.
- Player's guide: now `docs/Starfall_Frontier_v3.74_Players_Guide.pdf`.

# v3.73 — more music

Save format 48, the same as v3.70 to v3.72.

- Ten new pieces of music replace the four short loops: a main theme, flight themes for
  Union, Helix and Belt space and the Ashfall, a station piece for each faction, combat and
  warlords.
- Combat music has three stages. More of the band joins as a fight gets harder or your hull
  gets low, and leaves again when the danger falls. The warlord's piece has two stages.
- Settings > Sound / atmosphere can play every piece.
- Changing a volume no longer restarts the music.
- The download grows by about 7 MB, and music can use up to 100 MB of memory.
- Player's guide: now `docs/Starfall_Frontier_v3.73_Players_Guide.pdf`.

# v3.72 — a clearer station menu

Save format 48, the same as v3.70 and v3.71.

- The station menu shows every service in four groups: Your ship, Trade, People, Operations.
- A line on each card tells how things stand, from the price of a repair to passengers waiting.
- Cards that need attention are highlighted and counted: rewards to claim, skill points, a
  freighter under attack, a passenger who is due and more.
- Left and Right move between the groups, also on a controller. All other keys are unchanged.
- Player's guide: now `docs/Starfall_Frontier_v3.72_Players_Guide.pdf`.

# v3.71 — review, speed and polish

Save format 48, the same as v3.70. Saves move freely between the two.

- Fixed: in windows and screens larger than 1280x720 (Native or Balanced graphics), the game
  crashed when a cloaked hostile came into view, when the Umbra cloaked and when a decoy flew.
- Fixed: after a mystery signal's recording saved your ship, weapons and flight commands did
  not work for 2.5 seconds. You now also get a short recovery shield.
- Fixed: winning a warlord rematch no longer clears a waypoint you set yourself, and "hold
  full" no longer repeats over other notices.
- Menus and the sector map draw in about half the time. Flight is a little quicker.
- New planets, shaded cards with smooth corners, icons on the station and title buttons, a
  blurred view behind menus, and wrecks and asteroid fields that lie at different angles.
- Two notices can show at once in flight.
- `check.sh` runs up to four test modules at a time.
- README and player's guide checked against the game and corrected.
- Player's guide: now `docs/Starfall_Frontier_v3.71_Players_Guide.pdf`.

# v3.70 — mystery signals

Save format 48. Older saves load; v3.69 cannot open saves made here.

- Now and then an unknown signal turns up where you arrive. Fly to it, scan it for a clue
  and choose what to do. There are eight, each found once per campaign.
- Some results come jumps later, and some stay with you: Signals [X] at a station lists them.
- New achievement: Good listener.
- Player's guide: now `docs/Starfall_Frontier_v3.70_Players_Guide.pdf`, with a new chapter.

# v3.69 — passengers

Save format 47. Older saves load; v3.68 cannot open saves made here.

- Carry passengers: station > Passengers [Y]. Each has a wish: a smooth ride, a deadline,
  staying out of a faction's territory, seeing a place, watching a fight or escaping bounty
  hunters.
- Two to four berths by hull, so you can combine people whose wishes fit together.
- The full fare and +2 standing for a wish that came true, 40% of the fare otherwise.
- New achievement: Five stars.
- Player's guide: now `docs/Starfall_Frontier_v3.69_Players_Guide.pdf`, with a new chapter.

# v3.68 — your own freighters

Save format 46. Older saves load; v3.67 cannot open saves made here.

- Hire captains to run trade routes in hulls you own but are not flying: station >
  Freighters [F]. Each faction lends one captain once it respects you (standing 50), and takes a smaller
  share once you are allied (80).
- Pay follows the hull's hold and speed, the distance and real station prices.
- Raiders attack some trips. Answer the distress call within three jumps, or leave the fight
  to the captain. A lost fight costs the cargo and a repair bill, never the hull.
- New achievement: Shipping line.
- Player's guide: now `docs/Starfall_Frontier_v3.68_Players_Guide.pdf`, with a new chapter.

# v3.67 — warlord rematches

Save format 45. Older saves load; v3.66 cannot open saves made here.

- Beaten warlords want a rematch: station > Warlords [V]. Each has new moves, all marked
  before they hurt, and a second phase with a fresh shield and two escorts.
- Five ranks, each harder and better paid. The third win against a warlord earns a Mk III
  trophy that also makes ship abilities ready 10% sooner.
- Practise any rank you have reached in the combat simulator.
- Two achievements: Round two and Nemesis.
- The Horizon's Flash pulse breaks off a move that is still being aimed.
- Player's guide: now `docs/Starfall_Frontier_v3.67_Players_Guide.pdf`, with a new Warlord
  rematches chapter.

# v3.66 — ship abilities

Save format 44. Older saves load; v3.65 cannot open saves made here.

- Every ship has a special move on key 5, from the Rustwing's Patch up to the Shrike's
  Missile salvo.
- Three new ships: the Umbra Stealth Cutter (small signature, a cloak on 5 and a jammer on
  6), the Hive Drone Carrier and the Paragon Command Ship, each with a specialist build.
- The shipyard has an Ability tab. The simulator lets you try every ability for free.
- Controller: clicking the right stick is now Ship ability, Back / View is Return beacon and
  Help has no button. Layouts you have changed yourself stay as they are.
- Player's guide: now `docs/Starfall_Frontier_v3.66_Players_Guide.pdf`, with a new Ship
  abilities chapter.

# v3.65 — combat simulator

Save format 43. Older saves load; v3.64 cannot open saves made here.

- Combat simulator at every station [T]: practise against hostiles you have fought, with
  nothing to lose and nothing to gain.
- Choose number, threat, an elite, a hazard and your wingmen. Borrow any hull or weapon to
  try it before you pay for it.
- Results of your last five fights, side by side.
- The station menu has a new layout: Weapon upgrades moved up into the main list.
- Player's guide: now `docs/Starfall_Frontier_v3.65_Players_Guide.pdf`, with a new Combat
  simulator chapter.

# v3.64 — captain's log

Save format 42. Older saves load; v3.63 cannot open saves made here.

- A diary of your campaign that writes itself: first visits, warlords, lost ships, story
  steps, new hulls, wingmen, achievements and milestones. Pause > Captain's log, or the
  button on the exploration journal.
- Older campaigns start their log when first loaded.
- An ironman campaign's log can still be read when it ends.
- Player's guide: now `docs/Starfall_Frontier_v3.64_Players_Guide.pdf`, with a new
  Captain's log chapter.

# v3.63 — ship paint

Save format 41. Older saves load; v3.62 cannot open saves made here.

- Shipyard > Paint shop: a hull color, a marking, an engine color and a trail for every
  ship you own. It is free and changes nothing but looks.
- Your paint is kept in New Game+.
- Player's guide: now `docs/Starfall_Frontier_v3.63_Players_Guide.pdf`, with a new Paint
  shop chapter.

# v3.62 — the Ashfall

Save format 40. Older saves load; v3.61 cannot open saves made here.

- A second region: five new systems, two with stations. A new story, The Last Lantern,
  opens it once you have beaten any warlord: Travel [5] > Uncharted.
- New hazard: gravity wells pull ships in, bend shots and crush whatever reaches the middle.
- New hostiles: the Ashen Raker and the Ashen Anchor, which drags you in on a tether.
- A fifth warlord, the Stoker, who throws gravity wells. Its trophy makes you immune to them.
- The story ends with a choice, one side of which gives a new rig: the Captured Star.
- Sector travel and the route planner show one region at a time.
- New achievement: Lamplighter. Cartographer still asks for the first twelve systems only.
- Player's guide: now `docs/Starfall_Frontier_v3.62_Players_Guide.pdf`, with a new
  Ashfall chapter.

# v3.61 — boarding

Save format 39. Older saves load; v3.60 cannot open saves made here.

- Press Interact near a badly damaged hostile to disable it instead of destroying it.
- Board it before it explodes: empty its hold, copy its computer or capture its crew.
- Stations pay for captives.
- New module: the Boarding Bay, for faster work and more captives.
- New statistic and achievement: Boarding party.
- Smuggling: patrols now make a sound when they stop you and when they find something.
- Player's guide: now `docs/Starfall_Frontier_v3.61_Players_Guide.pdf`, with a new
  Boarding chapter.

# v3.60 — smuggling

Save format 38. Older saves load; v3.59 cannot open saves made here.

- Three new goods, each sold by the faction that makes it and banned by the other two.
  The black market at their stations pays more than twice the price.
- Patrols stop ships that carry contraband and scan them. Outrun them, hide goods in the
  new Smuggler's Hold, or hand them over.
- If a scan finds contraband, pay the fine, offer a bribe, or break away and be wanted.
- Smuggler Caches hold some contraband too.
- New statistic and achievement: Smuggler.
- Player's guide: now `docs/Starfall_Frontier_v3.60_Players_Guide.pdf`, with a new
  Smuggling chapter.

# v3.59 — living traffic

Save format 37. Older saves load and get traffic at once; v3.58 cannot open saves made
here.

- Traders, miners and patrols of the three station factions fly their own routes in
  every system. Hail one with Interact to buy its cargo or, from a patrol, learn of a
  site you have not found.
- Hostiles ambush traders and miners near you. Help and their faction pays you.
- You can demand a ship's cargo. It costs standing and makes you wanted: patrols attack
  you until you pay the fine, 10 jumps pass or you lose your ship.
- The maps show traffic as diamonds, with its own layer and Contacts tab.
- New statistics and achievements: Guardian and Pirate.
- Player's guide: now `docs/Starfall_Frontier_v3.59_Players_Guide.pdf`, with a new
  Living traffic chapter.

# v3.58 — sharper graphics

Saves are unchanged (format 36).

- Cult interceptor and beamship: the pieces of neighbouring ships are gone. The cult
  minelayer, drone controller and sentinel probe have their own looks.
- Ships, stations, sites and shots are cut again from the original paintings, whole and
  at two to three times the resolution.
- Hostile pulse lasers are red; yours stay blue.
- New painted explosions, directional shield hits, jump arrivals and bloom. Reduce
  flashes turns them off; bloom is also off in Performance mode and at 4K.
- Derelict stations, three kinds of supply cache, four nebula colors, real mines and
  turning loot crystals.
- Player's guide: now `docs/Starfall_Frontier_v3.58_Players_Guide.pdf`, with new
  screenshots.

# v3.57 — challenge runs

Save format 36. Older saves load without a challenge; v3.56 cannot open saves made
here.

- New game > Challenge rules: Lone pilot, Old faithful, Patchwork, Factory guns and
  Against the clock, in any combination.
- The goal is a trophy from each of the four warlords. A results page follows, the
  rules are lifted, and the campaign goes on.
- Finished runs are kept across campaigns, ranked by rules, then time.
- New achievements: Challenger and Purist.
- Player's guide: now `docs/Starfall_Frontier_v3.57_Players_Guide.pdf`, with a new
  Challenge runs chapter.

# v3.56 — combat log

Save format 35. Older saves load with an empty log; v3.55 cannot open saves made
here.

- Two new tabs in Pause > Statistics / achievements.
- Weapons and ships: accuracy, damage and kills for each weapon, how each hull and
  wingman does, and what hurts you most.
- Combat log: your last 24 fights, with damage dealt and taken and what was
  destroyed.
- The recovery screen says what finished your ship.
- Player's guide: now `docs/Starfall_Frontier_v3.56_Players_Guide.pdf`, with a new
  Combat log chapter.

# v3.55 — smarter wingmen

Saves are unchanged (format 34).

- Wingmen choose better targets: repair ships first, then whatever is close,
  damaged or already under fire from the other wingman.
- Badly hurt wingmen shelter behind you until their shields are back.
- They steer around asteroids, hold fire when rock is in the way, get behind a
  Sentinel Aegis and aim better.
- They help defend a freighter, story site or raided outpost near you.
- New order, Guard: stay with it and protect it while you are within 1,000 m.
- Support pilots also recharge the other wingman. Salvagers fetch loot.
- Player's guide: now `docs/Starfall_Frontier_v3.55_Players_Guide.pdf`, with an
  updated Pilots for hire chapter.

# v3.54 — faction stories

Save format 34. Older saves load with the stories unstarted; v3.53 cannot open
saves made here.

- Three new stories, one for each civilian faction: The Quiet Convoy, The Ninth
  Sample and Deep Claim. Open them from Faction reputation > Story.
- They start at Trusted standing (20) and need Respected (50) for the last steps.
- Each ends in a decision: back the faction for a new module and stronger
  stations, or sell it out to a rival for more credits.
- New achievement: Three banners.
- Player's guide: now `docs/Starfall_Frontier_v3.54_Players_Guide.pdf`, with a
  new Faction stories chapter.

# v3.53 — your outpost

Save format 33. Older saves load, without an outpost; v3.52 cannot open saves
made here.

- Build one outpost in a system without a station, for 4,000 credits, 80 ore and
  60 scrap: Travel > Outpost.
- Store materials there, repair with scrap and save.
- Add storage, a refinery that turns ore into parts, turrets and plating.
- Raiders attack it now and then, with a warning. Losing costs hull and some
  stock, never the outpost or its modules.
- Player's guide: now `docs/Starfall_Frontier_v3.53_Players_Guide.pdf`, with a
  new Your outpost chapter.

# v3.52 — specialist hostiles

Save format 32. Older saves load; v3.51 cannot open saves made here.

- Four new hostiles: the Raider Stalker cloaks, the Repair Tender repairs other
  ships, the Cult Siphoner drains your energy, and the Sentinel Aegis blocks
  shots from the front.
- They replace some ordinary hostiles beyond the starting systems and drop two
  extra pieces of loot. Contracts never ask for them.
- Scans break a stalker's cloak.
- Fixed: aim assist and wingmen missed ships pinned against the edge of a system.
- Player's guide: now `docs/Starfall_Frontier_v3.52_Players_Guide.pdf`, with a
  new Specialist hostiles chapter.

# v3.51 — hazards

Saves are unchanged (format 31).

- Asteroid belts have drifting rocks that stop every shot and hurt fast ships.
- Nebulae shorten your scans and sensors, but hostiles notice you later.
- Radiation comes in waves with a warning, draining shields and then hull.
  Stations shelter you. It replaces the old random damage.
- Ancient signals pulse with a warning, draining your energy and silencing
  hostile guns for a moment.
- The flight display counts down to waves and pulses; sound captions name the
  warning. Sector travel and arrival messages explain each hazard.
- Five systems have a different hazard, so that every kind exists and the home
  system is clear. Older saves get the change when loaded.
- Player's guide: now `docs/Starfall_Frontier_v3.51_Players_Guide.pdf`, with a
  new Hazards chapter.

# v3.50 — repeating loot fix

The version, save format and player's guide are unchanged.

- Loot, enemy behavior and other chance events no longer repeat each time you
  arrive in a system. System layouts and the standing missions stay the same.

# v3.50 — weapon upgrades

Save format 31 (adds weapon upgrades). v3.49 and older cannot read format-31
saves; format 2-30 saves start with every weapon at Mk I.

- Weapon upgrades [U] at a station: raise a weapon you own to Mk V for credits,
  weapon parts and research data. Each mark adds 5% of its base damage.
- At Mk V, one specialty: Rapid cycling, Overpenetrator, Long barrel or Cold
  capacitors. It can be replaced for the same price.
- Ship fitting shows each weapon's mark, and its previews now show the damage,
  range and cooldown you really get, including research and modules.
- The station's Journal / fabrication button is now Journal [K].
- Player's guide: now `docs/Starfall_Frontier_v3.50_Players_Guide.pdf`, with a
  new Weapon upgrades chapter.

# v3.49 — code cleanup (no gameplay change)

The version, saves and player's guide are unchanged.

- `interface.py` is split into the interface core, `menu_input.py`,
  `session_menus.py` and `menus.py`.
- The per-frame update moved from `main.py` to `flight_loop.py`, as named
  steps in the same order.
- Where Back leads from each screen is now a table, checked by new tests.

# v3.49 — accessibility

Saves are unchanged (format 30).

- New Settings > Accessibility page. Text size and Colors moved there.
- High contrast: black panels, brighter text and outlines, a dimmer sky.
- Reduce flashing: explosions, hits and shots without the bright flash;
  steady engines and lights. Boss charge warnings stay.
- Sound captions: combat sounds named on screen with their direction.
- Messages stay: notices and captions for 1, 1.5 or 2 times as long.
- Fire: hold, or press once to start and again to stop.
- Flight speed: 100%, 85%, 70% or 50%.
- Labels of unavailable buttons are easier to read. Text that was cut off at
  130% in the cargo exchange and target panel now fits.
- Player's guide: now `docs/Starfall_Frontier_v3.49_Players_Guide.pdf`, with
  a new Accessibility options chapter.

# v3.48 — Operation Long Echo

Save format 30 (adds the second story operation). v3.47 and older cannot read
format-30 saves; format 2-29 saves start with it not begun.

- New story operation, open once Silent Forge is complete: find what became of
  the survey crew's evacuation ship. O and the mission board's story contract
  open whichever operation is current.
- Six steps: scan three relay buoys, build a receiver, hold a listening array
  for 60 seconds under attack, find and break the Hush, and decide what
  becomes of its core.
- The Hush is a new boss that takes a fifth of all damage while any of its
  nodes stands, and rebuilds two nodes once.
- Three endings with different rewards: standing with every faction and the
  Echo Lens, the Quiet Core rig, or 4,000 credits.
- Receiver parts are protected from sale and research like Silent Forge
  materials. New achievement: Long echo.
- Player's guide: now `docs/Starfall_Frontier_v3.48_Players_Guide.pdf`, with
  a new Long Echo walkthrough.

# v3.47 — pilot skills

Save format 29 (adds the pilot record). v3.46 and older cannot read
format-29 saves; format 2-28 saves start a level-1 pilot.

- Experience from kills (more for elites and bosses), contracts, battles for
  stations, discoveries, jumps, mining, salvage and cargo sales. Each level
  needs 250 XP more than the last, up to level 25; each level after the first
  gives a skill point.
- Pilot [P] at stations and Pause > Pilot skills: eight skills with three
  ranks each (gunnery, shields, hull, piloting, capacitor, scanning,
  prospecting, hauling).
- Skills apply to every hull, appear in fitting previews and carry into New
  Game+. Retraining at a station costs 150 credits a rank.
- Player's guide: now `docs/Starfall_Frontier_v3.47_Players_Guide.pdf`, with
  a new Pilot skills chapter.

# v3.46 — elite hostiles

Save format 28 (adds elite hostiles and the elites-destroyed statistic).
v3.45 and older cannot read format-28 saves; format 2-27 saves load with no
elites.

- Outside the starting systems, a new hostile has a 5% (difficulty 2) to
  12.5% (difficulty 5) chance of being elite, one alive per system at most.
  Bosses, summoned ships and offensive waves never are.
- Elites have 1.5 times the hull and shields, triple score and one trait:
  Armored, Swift, Deadeye, Regenerating or Volatile.
- They are announced on arrival, marked with a gold ring and their name, and
  shown as Elite on the contacts list and target panel.
- Destroying one pays 120 + 80 per difficulty credits and research data, and
  drops two extra pieces of loot.
- Campaign statistics count elites destroyed; new achievement Elite hunter
  (destroy 10).
- Player's guide: now `docs/Starfall_Frontier_v3.46_Players_Guide.pdf`, with
  a new Elite hostiles chapter.

# v3.45 — sector news

Save format 27 (adds the news feed and market shortages). v3.44 and older
cannot read format-27 saves; format 2-26 saves start with an empty feed.

- Station > Sector news [N]: battles, changes of owner, rising unrest and
  market shortages across the frontier, newest first, with how long ago each
  happened. The feed keeps the last 40 reports, and the station menu counts
  the unread ones. Wingmen [9] moves into the station menu beside it.
- Market shortages: after each jump, a 30% chance that a charted station
  elsewhere runs short of a trade good and pays 40% more for it (with none to
  sell) for 8 jumps. Up to two at once, one per station. The news screen
  shows their price, jumps left and fuel cost, and adds the station to your
  travel route. Cargo exchange, best-price hints and route cargo values
  include them.
- Player's guide: now `docs/Starfall_Frontier_v3.45_Players_Guide.pdf`, with
  a new Sector news chapter.

# v3.44 — faction offensives

Save format 26 (adds faction offensives). v3.43 and older cannot read
format-26 saves; format 2-25 saves start with no offensive under way.

- A station that becomes contested (hold 3 or less) comes under attack: the
  faction that weakened it, or the rival you stand best with after unrest,
  launches a 6-jump offensive. One runs at a time; each station then gets 12
  jumps of peace.
- Station > Battle [0] (shown while its station is under attack): fight for
  the owner or the attacker. Three growing waves of raiders hired by the
  other side attack near the station; the battle pauses while you are away.
- Winning defends the station (hold +4) or hands it to the attacker (hold
  5), and pays 300 + 150 per difficulty credits, research data and +12
  standing with your side. Standing with the losing side does not drop.
- Unsettled offensives end at the deadline: the station falls if its hold is
  still contested, otherwise it holds. Contracts still move the hold
  meanwhile; a station that changes hands ends the offensive.
- A station taken by an offensive calms its territory, as after an unrest
  takeover.
- The flight panel shows the battle and its deadline when nothing nearer
  needs the line.
- Player's guide: now `docs/Starfall_Frontier_v3.44_Players_Guide.pdf`, with a
  new Faction offensives chapter.

# v3.43 — wingman orders

Saves are unchanged (format 25). settings.json gains the Wingman orders
binding (key 4).

- New flight action Wingman orders (key 4; assignable to a controller button)
  cycles the wing between Escort, Attack target (only with a hostile
  selected), Hold position and Form up. Flight commands [Z] gains a Wingmen
  row with all four.
- Attack target sends both wingmen after your selected hostile and returns to
  Escort when it is destroyed or more than 1,300 m from you. Hold position
  keeps them where they are while you fly on. Form up holds fire and keeps
  formation, a little faster.
- The flight panel shows the current order. Orders return to Escort on jumps,
  docking and loading.
- Wages are paid per minute of flight (Gunner 4, Support 5, Salvager 3;
  ranks raise them as before) instead of per jump. Docked time, menus and
  jumps cost nothing.
- The controller remap page fits a 23rd action.
- Player's guide: now `docs/Starfall_Frontier_v3.43_Players_Guide.pdf`.

# v3.42 — hired wingmen

Save format 25 (adds your wing). v3.41 and older cannot read format-25 saves;
format 2-24 saves start with no wingmen.

- Station > Wingmen [9]: hire up to two pilots from a roster of three (it
  changes every 10 jumps; the station owner's kind of pilot comes first).
  Gunners (Union) hit hardest, Support pilots (Helix) recharge your shields,
  Salvagers (Belt) tow loot to you.
- Wingmen fly in formation, attack hostiles near you (Engage 700 m or Defend
  380 m) and draw fire from hostiles closer to them than to you. Their kills
  count as yours.
- Kills promote rookies to Veteran (12) and Ace (35): tougher, harder-hitting
  and better paid. Harder stations offer veterans and aces.
- Signing fees follow station reputation terms; Disfavored pilots will not
  sign. Wages are paid on every jump; unpaid pilots leave.
- Docking repairs wingmen. Disabled wingmen need paid repairs at a station.
- Wingmen appear under the ship status panel and beside their ships.
- `tools/economy_sim.py` gains `bounty-wing` and `contracts-wing` runs.
- Player's guide: now `docs/Starfall_Frontier_v3.42_Players_Guide.pdf`, with a
  new Hired wingmen chapter.

# v3.41 — faction territory

Save format 24 (adds station control). v3.40 and older cannot read format-24
saves; format 2-23 saves start with the founding layout.

- Each station is held by a civilian faction with a hold of 1-10 (founded at
  6, the same owners as before); every system belongs to its nearest
  station's territory.
- Claiming a contract strengthens its faction's hold on that territory's
  station, or wears down a rival owner's (2 at Respected, otherwise 1). At 0
  the station changes hands (hold 4).
- Every 4 jumps, Contested or Overrun unrest in a territory wears its
  station's hold down by 1 or 2. When it breaks, the rival faction you stand
  best with moves in and calms the territory.
- Owners set the station's reputation terms. Contested stations (hold 3 or
  less) buy cargo for 10% more.
- Boards post 5 offers; the fifth is the owner's kind (Union bounty, Helix
  survey, Belt delivery). A board no longer posts the same contract twice.
- Holds appear in the station header, Travel sector list and system details
  (orange while contested) and Faction reputation (Stations held).
- Player's guide: now `docs/Starfall_Frontier_v3.41_Players_Guide.pdf`, with a
  new Faction territory chapter.

# v3.40 — New Game+

Save format 23 (adds the New Game+ cycle to the campaign settings). v3.39 and
older cannot read format-23 saves; format 2-22 saves load as a first run.

- Defeating the Warden of Axiom unlocks Pause > New Game+: restart the sector
  as the next cycle, keeping boss trophies (and their equipment), one owned
  hull of your choice, difficulty and ironman. Everything else starts fresh;
  achievements stay.
- Each cycle: hostiles +40% hull and shields, +20% damage, +50% score;
  missions pay a further +25% when claimed. Boss summons are toughened too.
- The cycle appears in campaign labels (for example Hard / NG+1).
- The mission bonus notice now reads "Campaign bonus" (Hard and New Game+).
- New achievement: New horizons (begin a New Game+). 18 in all.
- The pause menu fits a 13th button when both New Game+ and Skip first flight
  are offered.
- Player's guide: now `docs/Starfall_Frontier_v3.40_Players_Guide.pdf`; the
  Difficulty and ironman chapter describes New Game+.

# v3.39 — controller remap and map cursor

Saves are unchanged (format 22). settings.json gains `pad_buttons`.

- Settings > Controller / gamepad > Remap buttons: select any of 22 flight
  actions, then press a controller button to put it there. Taking a used
  button swaps; an action left without a button stays on the keyboard. Reset
  buttons restores the standard layout. Sticks, triggers and Start (Pause)
  stay fixed, and Start cancels a pending assignment.
- The system map works without a mouse: the left stick moves a cursor; A sets
  a waypoint or presses the map button under it, X selects a target, the right
  stick pans, LB / RB zoom at the cursor, Y centers on your ship, B closes.
  A ring marks the object the cursor would pick.
- The map's help line and the empty target panel use controller wording while
  a controller is in use.
- The guided first flight names remapped buttons.
- Player's guide: now `docs/Starfall_Frontier_v3.39_Players_Guide.pdf`; the
  Controller chapter describes both.

# v3.38 — save management

Saves are unchanged (format 22).

- Save / Load gains a Manage tab with Rename, Copy and Delete for each slot.
- Rename: manual slots take a typed name (up to 32 characters), kept when you
  save over the slot and shown in every save list. Stored in save_names.json.
- Copy: any readable save except the ironman save can be copied into a manual
  slot after passing the load check; replacing a used slot asks first and keeps
  its previous save as the backup.
- Delete: removes a save and its backup after confirmation, including a slot
  with only a backup left. Deleting the ironman save ends that campaign.
- The Replace this save? prompt uses the slot's name.
- Player's guide: now `docs/Starfall_Frontier_v3.38_Players_Guide.pdf`; Save
  system and Local data reference describe the Manage tab.

# v3.37 — guided first flight

Save format 22 (adds first-flight progress). v3.36 and older cannot read
format-22 saves; format 2-21 saves load normally with the first flight off.

- New game gains a First flight toggle, on by default. It shows one goal at a
  time in the objective card: fly 450 m out, stop, scan, reach the ship log,
  recover it, dock, and take a contract.
- Goals are checked from the game state, so any route counts; the text uses
  your key bindings, or controller buttons when a controller is in use.
- Finishing pays a 100-credit flight-school bonus. Skip on the card or Pause >
  Skip first flight ends it without the bonus.
- The pause menu's buttons are slightly closer together while the first flight
  runs, to fit the Skip button.
- Player's guide: now `docs/Starfall_Frontier_v3.37_Players_Guide.pdf`; Quick
  start and Difficulty and ironman describe the first flight.

# v3.36 — economy and balance pass

Save format unchanged (21). Contracts already posted keep their rewards.

- A new headless simulator, `tools/economy_sim.py`, measures credits per hour
  for contracts, patrol hunting, mining, salvage and trading on each difficulty
  and checks for exploits. Before this pass, hunting patrols for loot paid more
  than running contracts, and difficulty barely changed income.
- Bounty, survey, escort and strike contracts and the standing missions pay 1.5
  times their base credits (travel bonuses unchanged).
- Combat loot: 2-4 drops per kill at any threat (was 2-4 plus the system
  difficulty); smaller credit drops; part, scrap and ore drops grow more slowly
  with threat. Research data and alien fragments per kill are unchanged on
  average.
- Hostiles lead their shots: half way on Standard, fully on Hard; Relaxed is
  unchanged. Circling a hostile at full speed no longer dodges every shot.
- Recovering a lost ship costs 60 + 20 x system difficulty credits (half on
  Relaxed, +50% on Hard), never more than you have.
- Haulage and rush deliveries only ask for goods the destination does not sell,
  so they cannot be filled by buying the cargo at the hand-in station.
- Travel warns when a jump would leave too few credits to reach a station from
  the destination, and a ship that cannot afford any jump to a station gets a
  free emergency tow to the cheapest one.
- The destruction screen states the recovery fee and the wreck share for the
  current difficulty (it always said "half" before).
- Simulated results (bot pilot, 30-minute runs, credits per hour, Standard):
  contracts 54,900 -> 36,500; patrol hunting 55,300 -> 15,200; mining 23,800 ->
  20,400 (finite deposits); salvage 19,700 -> 12,800; trading about 5,000.
- Player's guide: now `docs/Starfall_Frontier_v3.36_Players_Guide.pdf`.

# v3.35 — statistics and achievements

Save format 21 (adds campaign statistics). v3.34 and older cannot read
format-21 saves; older format 2–20 saves load normally and start counting from
zero. Achievements are stored outside saves in `achievements.json`.

- Pause > Statistics / achievements and Main menu > Achievements open a new
  screen with two tabs.
- Campaign statistics: time, score, hostiles, bosses, ships lost, contracts
  (and escorts, rushes, strikes), credits earned, cargo sold, goods bought, ore
  mined, salvage recovered, scans, jumps, distance flown, systems discovered,
  journal records, trophies and hulls owned.
- 17 achievements kept across campaigns, with unlock dates, progress bars and
  an unlock notice. They can be earned on any difficulty, and loading a
  campaign that already meets a goal unlocks it.
- The pause menu gains a button and its buttons are slightly closer together;
  the main menu gains an Achievements button.
- Player's guide: now `docs/Starfall_Frontier_v3.35_Players_Guide.pdf`, with a
  Statistics and achievements chapter.

# v3.34 — color-blind friendly palettes

Save format unchanged (20). A new `color_palette` setting is added to
settings.json with the default `standard`; older settings files load normally.

- Settings > Colors: Standard, Red-green safe (protanopia, deuteranopia) and
  Blue-yellow safe (tritanopia). The change applies immediately to notices,
  map contacts, site states, rarities, resources and the hull bar, with preview
  chips beside the button.
- The minimap uses the tactical map's shapes (triangles for hostiles, squares
  for stations and beacons, circles for sites and loot), so contacts never rely
  on color alone.
- Tests simulate each color vision type and require every meaningful pair of
  colors to stay clearly distinct in the palette made for it.
- Player's guide: now `docs/Starfall_Frontier_v3.34_Players_Guide.pdf`, with a
  Color palettes chapter.

# v3.33 — gamepad support

Save format unchanged (20). Two new settings, `gamepad` and `stick_deadzone`,
are added to settings.json with defaults; older settings files load normally.

- Controllers (Xbox, PlayStation, Switch Pro and others SDL recognizes) work in
  flight and every menu, and can be plugged in or out while playing.
- Flight: left stick analog thrust, right stick aim with an aim ring, right
  trigger fires, left trigger boosts; A interact, B mine/salvage, X scan,
  Y cycle weapon, LB/RB nearest/cycle hostile, D-pad for map, travel,
  navigation and flight commands, Start pause, Back help, stick clicks stop
  ship and return beacon. Buttons send the key bound to their action.
- Menus: D-pad or left stick (with repeat) moves the focus, A selects, B and
  Start go back, LB/RB and D-pad left/right change page. The first press only
  shows the focus, and confirmations start on Cancel.
- Settings > Controller / gamepad: connected controllers, an on/off switch, the
  stick dead zone, and the full button layout.
- Unplugging a controller in flight pauses the game.
- Player's guide: now `docs/Starfall_Frontier_v3.33_Players_Guide.pdf`, with a
  Controller chapter.

# v3.32 — difficulty and ironman

Save format 20 (adds the campaign's difficulty and ironman flag). v3.31 and
older cannot read format-20 saves; older format 2–19 saves load normally as
Standard, non-ironman campaigns.

- New game opens a campaign screen with three difficulties: Relaxed (hostiles
  deal 60% damage, a lost ship leaves a quarter of its cargo), Standard
  (unchanged) and Hard (140% damage, three quarters of the cargo, +25% mission
  credits paid as a bonus on claim). Pause > Difficulty changes it later.
- Ironman mode: one automatic save slot written at every checkpoint, on quit
  and on Pause > Main menu; manual saves, Quicksave, F9 and loading are off and
  difficulty is locked. Losing the ship ends the campaign, shows a summary and
  deletes the ironman save and its backup, including when you quit while the
  ship is exploding.
- The save browser shows the campaign when it is not Standard.
- Keyboard: Tab, Enter on the new campaign screen starts a Standard campaign.
- Player's guide: now `docs/Starfall_Frontier_v3.32_Players_Guide.pdf`, with a
  Difficulty and ironman chapter.

# v3.31 — boss trophies

Save format 19 (adds boss defeat counts). v3.30 and older cannot read
format-19 saves; older format 2–18 saves load normally with no trophies earned,
since earlier saves did not record which bosses were defeated.

- Each major boss leaves signature equipment: Mk I on the first defeat, Mk II on
  the second. Reaver Fire Control (Grim Voss, utility), Excavator Drive Core
  (Excavator Prime, engine), Hollow Veil (Hollow Prophet, shield) and Axiom
  Lattice (Warden of Axiom, rig). Trophies are free to fit and marked
  "Boss trophy" in the equipment bay. Later defeats pay a 400-credit bounty.
- The existing boss unlocks (Railgun, Salvage Drone, Phase Shield, Void Lance)
  are unchanged.
- Repeatable boss fights: an Overrun system can be taken over by its faction's
  warlord, which appears as a new boss site. This also makes Grim Voss
  reachable: no Raider system in the sector was hard enough to host his boss
  site before.
- Player's guide: now `docs/Starfall_Frontier_v3.31_Players_Guide.pdf`, with the
  trophies in the bosses table and warlords in the living sector chapter.

# v3.30 — escorts, rush deliveries and strikes

Save format 18 (adds the terms of special contracts to the contract board).
v3.29 and older cannot read format-18 saves; older format 2–17 saves load
normally.

- Each station board posts a fourth contract, one of three new kinds:
  - **Escort**: a freighter waits beside the station. Fly close to set off, stay
    within 900 m, and keep it alive through two ambushes on its run to the
    outer lane. Hostiles attack it when it is closer to them than you are.
  - **Rush delivery**: haulage with a deadline in jumps, paying about 2.2 times
    the destination price.
  - **Strike**: destroy a number of named hostiles in a nearby system within a
    time limit that starts on arrival and only runs while you are there.
- A failed special contract is withdrawn and costs 5 sponsor standing, like
  abandoning one. The tracked-objective panel and the board show the jumps or
  time left and the freighter's progress and hull.
- Player's guide: now `docs/Starfall_Frontier_v3.30_Players_Guide.pdf` with a
  new chapter on special contracts.
- Tests: three save-corruption tests (living sector, station stock) now copy
  the snapshot before corrupting it, so each case is checked on its own.

# v3.29 — buy goods at stations

Save format 17 (adds station stock). v3.28 and older cannot read format-17
saves; older format 2–16 saves load normally with every station fully stocked.

- Cargo exchange has a new **Buy goods** tab. Stations sell the goods they are
  not short of: Buy 10, or Buy max with a confirmation. Purchases go into the
  ship's hold and are limited by stock, credits and free cargo space.
- Prices are about 20% above what the station pays for the same good, less the
  faction reputation discount, and never at or below its own buying price, so
  profit comes from hauling. Each row shows the best price a charted station
  pays and the margin per unit.
- Stock: up to 60 ore, 50 scrap and 12 of each part type per station (half
  again for low-demand goods). An emptied shelf refills over four jumps. Only
  stations you have bought from are saved.
- The cargo exchange tabs are now Sell from ship, Sell from hangar and Buy goods.
- Player's guide: now `docs/Starfall_Frontier_v3.29_Players_Guide.pdf`. The
  station price table shows each station's buying and selling prices, and the
  cargo chapter covers buying.

# v3.28 — a living sector

Save format 16 (adds the sector's activity record). v3.27 and older cannot read
format-16 saves; older format 2–15 saves load normally and start with every
system Calm.

## A living sector

- Visited systems keep moving while you are away. Time is counted in jumps.
  After a longer absence a system's patrols regroup, and after longer still a
  new site can appear: a fresh wreck, a smuggler cache, a distress call, or, in
  contested systems, a faction staging point one threat level above the system.
- Each visited system has an unrest level (Calm, Restless, Contested, Overrun)
  that rises while you are away (half as fast in station systems) and falls as
  you destroy hostiles and clear sites there. Higher unrest means more patrol
  ships, flying at a higher threat once Contested.
- Travel / sector map shows each system's unrest in the list and as a colored
  ring on the chart. Notifications warn when a system you left becomes
  Contested or Overrun, and report regrouped patrols and new sites on arrival.
- Arrivals are deterministic for a given campaign: reloading a save does not
  reroll them. At most two new sites wait in a system at once.

## Player's guide

- Now `docs/Starfall_Frontier_v3.28_Players_Guide.pdf` (44 pages) with a new
  chapter, "A living sector".

## Code organization

- `main.py` (2,371 lines) is split into focused modules: `game_data.py`,
  `utils.py`, `objects.py`, `world.py`, `ships.py`, `sector.py`, `station.py`
  and `savegame.py`. `main.py` keeps the `Game` class core (about 600 lines).
- No gameplay or save change. Code moved without edits; every moved method was
  checked against the previous build, and the full test suite passes.
  `main.<name>` still works for the names other code and tests use.

# v3.27 — scan intel, contracts, station prices and recoverable wrecks

Save format 15 (new with the contract boards below). v3.26 and older cannot read
format-15 saves; older format 2–14 saves load normally.

## Player's guide

- The guide is now `docs/Starfall_Frontier_v3.27_Players_Guide.pdf` (43 pages),
  with new chapters on scan intel, station prices and trade runs, contract
  boards, and recoverable wrecks, plus fresh screenshots of the HD graphics.
- It is generated by `docs/guide/build_guide.py`: screenshots are rendered from
  the game and the catalog tables (weapons, hulls, equipment, research, station
  prices) are read from game data, so the guide follows future changes.

## Scan intel

- A scanner pulse now reads each encounter site in range: the hostiles waiting
  there (boss first), whether a distress signal is a pirate lure or a real
  rescue, whether a smuggler cache is rigged, and whether a mission contract
  names it. Shown in the target panel, map target panel, Nav list and the label
  under the site.
- Encounters are fixed per site, so intel is always accurate and reloading
  cannot reroll a lure or trap. Overall odds are unchanged (58% lures, 50% traps).
- The map's target panel shows up to six lines of detail.
- No save format change (still 15). Each site saves an `intel` flag; older saves
  load with no intel gathered.

## Recoverable wreck

- When your ship is destroyed, half of your unreserved trade cargo (ore, scrap,
  ship parts) stays at the destruction site: an ore pod (mining tool) and a
  salvage wreck (salvage tool), marked "Your wreck" with a glowing beacon and a
  waypoint. Mission reserves, research data, fragments, credits, equipment and
  hangars are never dropped. The 10-scrap towing cost is unchanged.
- No save format change: wrecks are ordinary resource sites. The ore pod and
  the salvage wreck sit apart so their labels do not overlap.

## HD visual pass and station markets

- New per-system skies: colored gas clouds by hazard, dense tinted starfields,
  distant lit planets and a soft vignette, painted in code at your rendering
  resolution (up to 4K) and cached per system. Foreground stars drift for depth.
- Additive glow and particles: engine plumes and a player exhaust trail, glowing
  projectiles, impact sparks, muzzle flashes, explosions with flash, shockwave,
  debris and smoke, glowing loot crystals, mines, mining beams, anomaly sites
  and blinking station lights. Effects are cosmetic, never saved, and use their
  own random generator. Performance graphics halve particles.
- Cleaner HUD and menus: thicker meters with glow, weapon cooldown strips,
  bordered panels, slimmer enemy health bars and accent bars on active cards.
- Stations now pay different prices by sponsor faction and remoteness. Cargo
  exchange shows the local price, demand and the best charted price; the route
  planner shows cargo value and gain after fuel at each station stop. Haulage
  rewards follow the destination price. Vesper-9 keeps base ore/scrap prices.
- Frame time measured on this build's test machine: 1080p and 1440p are slightly
  faster than before (the backdrop replaces per-frame star drawing); 4K is
  about 10% slower.
- No save format change (still 15).

## Station contract boards (save format 15)

- Each station now posts three contracts above the standing missions: a bounty
  on hostiles that are really flying in a nearby system, a survey of a site that
  really exists there (or that an uncharted system can contain), and a haulage
  run delivering ore, scrap or parts to another station.
- Haulage is handed in at the destination from your hold plus that station's
  hangar, and never takes Silent Forge reserves. Rewards include round-trip fuel.
- Offers refresh after three jumps; accepted contracts stay at the top of every
  board until claimed. Up to four contracts can be open at once. An abandoned
  contract is withdrawn (-5 standing as before).
- The flight objective panel shows how much haulage cargo is aboard.
- Save format 15 stores each station's posted offers. Format 14 and older saves
  load with empty boards that fill the next time you dock. Saves now also reject
  unknown mission types, unknown bounty targets and invalid rewards.

## Review fixes (on top of v3.26)

- Mission board contracts are always completable. Accepting a contract now
  places its target in the named system: a discovered site of the requested
  type, or a patrol covering the remaining kills (enemies never respawn).
  Systems generated later, and campaigns loaded from older saves, are repaired
  the same way. Previously 4 of 7 site contracts, including Vesper-9's, could
  never finish.
- Every save is checked against the loader before it is written. A state the
  loader would reject now shows "Save blocked" and keeps the previous file
  instead of reporting success.
- Fixed campaigns with fractional legacy cargo writing saves that could not be
  loaded again (cargo_used is now stored as a number, not an integer).
- Successful autosaves are silent, so they no longer hide the message that
  caused them (for example ship-recovery losses or a depleted site). Failures
  are still reported.
- Unscanned deposits and survey sites are no longer named or offered by the
  Interact hint; other unscanned sites show as "unidentified signal".
- The welcome message and the extraction hint use your key bindings.
- Launching with no reachable desktop display now exits with an explanation
  instead of running invisibly.
- Removed six dead methods that other mixins silently overrode, and moved jump
  reach, reveal radius and jump pricing into shared route_planner constants.
- Mining Focus / Salvage Processor rigs now say they only affect fitted tools.
- Added .gitignore for the local .venv. Save format remains 14.

# v3.26 — actionable travel shortcut

- Replaced the vague "Travel: other systems" flight hint with the assigned key,
  destination selection, and the station/beacon departure requirement.
- Added the assigned Travel key to the system boundary hint and named its
  Controls entry "Travel / sector map". Existing custom bindings are preserved.
- Verified default G and a saved/reloaded F8 binding through real flight input,
  the toolbar, and contextual HUD hints, including maximum text size.
- Save format remains 14.

# v3.25 — removed blue engine dots

- Removed both procedural engine-glow circles from Player.draw. This removes
  the bright blue/white dot on all ten player hulls, as shown in the report.
- Retained the PNG artwork, correct ship heading, forward weapon fire, and
  temporary shield-hit rings. Gameplay and save format 14 are unchanged.
- Updated the existing orientation check to retain nose/tail/projectile checks
  without requiring the removed glow. All 11 orientation/rendering tests pass;
  headless gameplay/menu smoke passes. Visually inspected all ten hulls.

# v3.24 — multi-system route planner

- Added up to six ordered destination stops, automatic intermediate hops, return
  trips, and Fewest Jumps / Cheapest / Safer preferences. Search models actual
  per-jump discovery and destination-based credit costs; planning is free.
- Added a paged itinerary with per-leg cost/threat/hazard/departure information,
  total budget and shortfall, stop removal/clearing, and next-jump confirmation.
- Highlighted the planned path on the sector chart and added a compact flight
  route readout. Travel selects the next planned hop. Arrival advances stops;
  detours and newly revealed systems recalculate the remaining itinerary.
- Departure/affordability checks remain in place. No automatic jumps, credit
  reservation, or mining interruptions merely from planning. Existing travel,
  mining feedback, hull artwork, cargo sizes, and combat balance are retained.
- Format 14 stores route stops/preferences. Imports formats 2–14; older saves
  receive an empty route. Invalid route metadata is rejected before loading.
- 307 tests passed; smoke covers 120 flight frames, 27 menu views, tactical map.
  Inspected planner pages, sector chart, and flight at 130% text size.

# v3.23 — better mining and salvage feedback

- Added animated cyan mining / amber salvage beams with surface contact sparks
  and brief local yield labels. Effects render before HUD panels and consume
  no gameplay RNG; pause/map screens freeze their clock.
- Added cycle bars/countdowns, next-yield previews, remaining deposits, cargo
  space/percentage, range, last yield, run totals, and explicit stop reasons.
  Preview and actual recovery share the same stock/cargo-limited yield plan.
- Added clickable Start / Stop / Resume to the contextual extraction panel,
  honoring rebound keys and suppressing weapon fire when clicking the panel.
- Replaced routine cycle notification spam with local feedback. Added a 90%
  cargo warning and amber bar; depletion and full-hold stops remain explicit.
- Retained mining/salvage rates, costs, cargo sizes, sound assets, and format-13
  saves. Existing partial cycles resume manually; transient feedback resets.
- 299 tests passed; gameplay/menu smoke passed. Inspected mining, salvage, and
  full-cargo views at 130% text size; effects also tested at 1440p density.

# v3.22 — varied exploration sites

- Added six authored optional sites: Fractured Comet, Silent Convoy Graveyard,
  Ion Storm Observatory, Drifting Lifeboat Beacon, Ancient Survey Relay, and
  Sealed Fabrication Vault. Two contacts per system, with all six types across
  the first three systems, complement existing story discoveries.
- Each site offers two one-time approaches with visible costs and rewards:
  fitted mining/salvage opportunities, shield/energy tradeoffs, rescue dispatch,
  research, faction reputation, or mapping the local system. No added hostiles
  or direct hull damage. Safe scanner-only alternatives remain available.
- Added survey pages, Journal → Sites, and navigation/scan integration. Menus
  pause flight and support Escape, mouse, tab focus, and 130% text.
- Bulk rewards remain in finite extractable deposits; full holds cannot discard
  them. Choices, partial extraction, and depletion persist across saves/travel.
- Save format 13 imports formats 2–13, appending sites without moving existing
  objects. Validation rejects duplicate rewards and inconsistent site/deposit
  state before applying a load. Older builds cannot read new format-13 saves.
- 293 tests passed; smoke test rendered 120 flight frames, 26 menu views, and
  tactical map. Existing hull art, cargo capacities, and combat balance retained.

# v3.21 — distinct hull artwork

- Added individual HD sprites for Prospector, Magpie, Kestrel, Bastion, and
  Shrike; replaced the Mule sprite with a cargo-pod transport design. All ten
  hulls now have unique PNGs and recognizable silhouettes.
- Added thumbnails to Shipyard and Specialist builds lists; placed the selected
  hull portrait clear of its tabs. Supports 130% text and native HD rendering.
- Included HULL_GUIDE.png with enlarged and flight-size views of all ten hulls.
- Preserved save format 12, ship orientation, gameplay stats, larger cargo holds,
  existing environment artwork, and audio.
- Full regression suite: 286 tests passed; headless gameplay/menu smoke passed.

# v3.20 — four times the cargo capacity

- Quadrupled base cargo capacity on all ten hulls. Rustwing: 45 → 180; Mule:
  95 → 380; Prospector: 135 → 540. Cargo specialists retain their advantage.
- Quadrupled cargo upgrade bonuses: Expanded Hold research +100, Advanced Frames
  +180, Expanded Cargo Rig +180, Belt Reclaimer Controller +60. Updated item
  descriptions and README tables to match actual fitting previews and HUD values.
- Existing campaigns receive the new capacities on load. Resource quantities,
  unit space, prices, research costs, fitting requirements, speed penalties,
  mission reservations, and unlimited station hangars remain unchanged.
- Capacity-boundary tests now exercise the larger holds; an old full starter-save
  fixture loads with extra space, mines a 100-unit deposit without docking,
  and saves/reloads all 145 carried units intact. Save format remains 12.
- Full regression suite: 284 tests passed.

# v3.19 — repaired asteroids and subtle nebula haze

- Replaced the plain and ore asteroid PNGs with complete high-resolution sprites:
  removed interior transparency holes, clipped ore-rock edges, and the stray
  neighboring sprite strip. Transparent padding keeps silhouettes intact.
- Replaced the large solid purple placeholder disc with faint procedural haze
  behind the starfield; removed the fixed Ancient Signal placeholder outline.
- Cached haze generation once; no new dependencies or per-frame pixel generation.
- Existing saves, resources, mining, hazards, combat balance, and actual contact
  rings are unchanged. The same repaired sprites serve all graphics modes.
- 283 tests passed, with pixel/mask regressions for asteroid integrity, subtle
  backdrop transitions, visible stars, and all three graphics modes.

# v3.18 — native HD graphics

- Added display-density rendering up to 3840×2160 for the world, menus, HUD,
  map, and text. Higher display modes no longer simply stretch a 720p frame.
- Preserved original source artwork when drawing ships, enemies, stations,
  projectiles, environment objects, and icons; filtered rotations at HD sizes.
- Added Native, Balanced (1440p cap), and Performance (720p) graphics modes in
  Video settings. Native is the default; the choice saves immediately.
- Kept logical layout, field of view, mouse aiming, and button hitboxes stable.
  Ultrawide/other aspect ratios retain letterboxing. Resolution previews still
  revert unless confirmed. Safe-video starts with Performance graphics.
- Bounded transformed-image and text caches. No new dependencies or art pack.
- Save format 12 and v3.17 combat tuning are retained. 280 tests passed.

# v3.17 — lower hostile damage and slower fire

- Halved incoming hostile damage relative to v3.16 at every system difficulty.
- Doubled ordinary and boss weapon cooldowns, including charged beams and both
  Forge Warden phases. Normal projectile sustained damage is about 75% lower.
- Added 0.8–1.6 seconds before newly spawned enemies' first normal shot.
- Doubled repeat reinforcement intervals to 10–15 seconds and mine drops to 8
  seconds. Existing engagement-distance and reinforcement limits still apply.
- Existing saves receive the tuning without a new campaign. Player weapons,
  ship stats, destruction/recovery rules, and save schema remain unchanged.
- 272 tests passed, including a starter-ship encounter against four gunships,
  projectile counts over time, boss phases, and reinforcement/minelayer spacing.

# v3.16 — weapons fire from the nose

- Corrected the shared ship-sprite rotation offset by 180 degrees. Player and
  enemy artwork now faces the same direction as weapon aim and muzzle placement.
- Engine glow now aligns with the stern. Original art files are unchanged.
- Added rendered-pixel checks for nose/exhaust alignment across eight directions,
  mouse aiming across all ten hulls, and enemy orientation.
- 268 tests passed; all five source hull sprites were visually checked firing
  up, right, down, and left. Save format remains 12.

# v3.15 — combat balance and reliable ship destruction

- Fixed lethal damage going below zero and subsequent hits continually resetting
  the recovery countdown. Destroyed ships cannot move, fire, regenerate, extract,
  collect loot, or issue flight commands during the countdown.
- Added a visible 2.5-second destruction/recovery screen. Recovery costs up to
  10 unreserved scrap, protects mission cargo/station storage/equipment, returns
  to the departure point, clears dangerous ordnance, and grants five seconds of
  protection. Pause and save/load remain available.
- Hostile damage is 50/60/70/80/85% of previous values in difficulties 1/2/3/4/5+.
  Normal firing cooldowns are 20% longer. Boss attack timings remain unchanged.
- Distant enemies disengage; offscreen summoners no longer build unlimited armies.
  New reinforcements are limited to 24 simultaneous enemies.
- Existing negative-hull saves recover safely. The optional saved recovery timer
  retains schema-12 compatibility; older saves default to no recovery shield.

# v3.14 — clearer flight and reachable travel

- Replaced persistent empty target/command panels with compact, contextual HUD
  cards; reduced labels/rings to selected or nearby sites, dimmed nebula backdrop,
  and added a bottom action bar with clickable weapon selection.
- Travel opens anywhere. Reachable routes show names, difficulty, and cost;
  destination selection and purchase confirmation are separate actions.
- Starting and jump-arrival positions are within the 240 m departure radius.
  Distant ships can approach their station/beacon from the travel screen.
- Nav contacts now offer automatic Approach to sites, with manual cancellation.
  System-edge guidance explains inter-system travel.
- Manual thrust reaches hull speed; idle drag scales with elapsed time.
- Saves retain format 12. Audio and all existing assets remain bundled unchanged.
- 248 automated tests passed, including real departure/return, distant approach,
  stationless travel, HUD input handling, flight speed, and save restoration.

# v3.13 — sound and atmosphere

- Added 31 original offline audio assets: adaptive exploration/station/combat/boss
  scores, environmental ambience, engine and extraction loops, and gameplay effects.
- Combat effects attenuate and pan with distance. Nearby threats drive the score;
  menus stop flight loops. Audio supplements existing visible feedback.
- Added master/music/ambience/effects volume, mute, focus-loss mute, test sound,
  and device retry in Settings → Sound / atmosphere.
- Missing devices/assets fail safely to silent play; --no-audio skips initialization.
- Saves remain format 12. Existing art and gameplay features are retained.

# v3.12 — selectable video resolutions

- Settings now has a Video / resolution page with windowed presets through 4K,
  ultrawide and other aspect ratios, and display-reported fullscreen modes.
  Desktop/native fullscreen and separately remembered window/fullscreen sizes
  are supported. Manual resize and custom --window-size remain available.
- Applying a change pauses gameplay for a 15-second real-time preview. Keep or
  Enter confirms and saves; Esc, F11, Revert, or timeout restores the previous
  display. F11 toggles use this same recovery flow.
- Failed changes restore the previous mode, with a safe-window fallback. A saved
  fullscreen size unavailable on the current display opens windowed instead.
  --safe-video starts in a safe 960x540 window without changing campaign saves.
- Original 1280x720 logical rendering and aspect-preserving scaling are retained.
  Mouse coordinates track the viewport at every size; non-16:9 displays have bars.
  These are output-resolution options, not higher-detail assets or increased FOV.
- Save schema remains 12. Existing campaigns, settings, and custom controls remain
  supported; legacy fullscreen settings migrate to Desktop/native.
- 221 tests passed, including 16 video regressions. Normal and --safe-video Linux
  smoke checks each render 23 menus and the tactical map. Ten output-resolution
  views inspected at 130% text, including 800x450, 1080p, QHD, 4K, and ultrawide.
- Native GPU/compositor fullscreen switching still needs a check on the user's
  desktop; automated tests use the SDL dummy backend with injected mode lists.

# v3.11 — faction reputation

- Three civilian station factions: Frontier Union, Helix Research, Belt Cooperative.
- Mission sponsors and +10 standing shown on mission cards. First discovery
  recovery grants +4 to the relevant faction; final Silent Forge hand-in grants
  +15 to all three. Claim/recovery state prevents repeat awards.
- Six ranks from Disfavored to Allied, bounded -100 to +100. Matching stations
  apply up to 15% discounts or 10% surcharges to repairs, new hulls, and purchased
  fitting equipment, including complete-build invoices. Services always remain open.
- Three free permanent utility modules claimable at Respected (50). Claims are
  saved and checked against equipment ownership. Gear must be fitted normally.
- Repeatable local supply deliveries consume unreserved ship/local-hangar stock
  for +5 standing. Confirmation shows the exact cost and capped gain; no stock
  is spent at maximum standing or when resources are insufficient.
- Confirmed abandonment of a tracked unfinished mission costs 5 sponsor standing
  and resets progress; completed and claimed contracts cannot be abandoned.
- Optional paused reputation screen from Station [8] or Pause, with ranks,
  rewards, station locations, recent changes, and visible action requirements.
- Save format 12 imports formats 2–12. Old campaigns receive standing for claimed
  missions, archived discoveries and completed Silent Forge, without duplicating
  material/credit rewards. Keep a backup before upgrading for use with old builds.
- 205 regression tests passed, including 14 new faction tests and an extended
  full Silent Forge combat/reload test. Linux smoke renders 22 menus.
- v3.10.1 version-label and dismissible-help fixes retained; no art replaced.

# v3.10.1 — launch version and flight-help fixes

- Fixes the main menu's hardcoded v3.7 label. Menu, window title, command-line
  output, and save metadata share the release value in version.py. Added
  `bash run_linux.sh --version` to identify the extracted copy being launched.
- Removes the persistent in-flight wall of key mappings. New and loaded games
  enter normal gameplay with help closed, including profiles with an old
  `show_help: true` setting. Other preferences and key bindings are retained.
- Optional two-page help opens from H, a small HUD Help button, Pause, or Settings.
  It pauses gameplay and has a prominent Close button. Escape and the rebound
  Help key both dismiss it and return to the previous screen.
- Closing help cannot fire through the button, and gameplay resumes after closing.
  Reading help freezes combat, movement, extraction, cooldowns, and maneuvers.
- Save format remains 11; no campaign migration or new game is required for
  v3.10 saves. The ten hulls and specialist builds remain available.
- Eight targeted regression tests plus the existing suite: 191 tests passed.
  Linux smoke renders 21 menus; seven startup/help/menu views checked at 130% text.

# v3.10 — specialized builds and ten ship hulls

- Five new hulls: Kestrel Pathfinder, Prospector Mining Barge, Magpie Recovery
  Tug, Bastion Siege Cruiser, and Shrike Missile Corvette. Each has distinct
  durability, speed, cargo, fitting capacity, and role bonuses/tradeoffs.
- Original hull base stats and fitting slots remain. Viper gains energy-weapon
  damage, Mule salvage rate, Bulwark kinetic damage, and Horizon a shorter scan
  cooldown while retaining its scan-range bonus. Rustwing stays a generalist.
- Five specialist rigs tune mining, salvage, scanning, missiles, and kinetic
  weapons. Their bonuses affect real extraction cycles, energy use, scanner
  timing, projectile damage, and target prediction.
- Ten complete build recipes with role/stat previews and itemized equipment,
  costs, ownership, and unlock requirements. Assemble at any station; only
  missing purchasable gear and the hull are charged. Research and discovery
  fabrication remain progression requirements, with no reward bypass.
- Shipyard cards now preview before purchase. Keyboard and mouse pagination
  reach all hulls/builds, and Saved loadouts also opens Specialist builds.
- Assembly validates the complete fit, current cargo, unlocks, credits, and
  station access before committing. Owned equipment, previous hulls, mission
  cargo, hangars, and custom saved loadouts are preserved. Successful changes
  trigger enabled autosaves; failed transactions spend nothing.
- Hull switching no longer refills health or energy for free. Existing current
  values and cooldowns carry over, capped at the new maximums. Use station repair.
- Save format 11 imports formats 2–10, retaining v3.9 flight commands. New hull
  ownership and fits save/load with existing validation; unknown or unowned
  active hulls reject before changing the campaign.
- 19 new regression tests; all 183 tests pass. Linux smoke renders 20 menu
  screens. Twelve fleet/fitting views inspected at 130% text.

New hulls reuse existing ship sprites; all 104 original PNG assets are unchanged.
This remains a Python source release. Physical CachyOS/NVIDIA testing and extended
combat/economy balance testing are still outstanding. Read README.md for the full
roster, recipe workflow, rig details, and save upgrade instructions.

# v3.9 — approach, orbit, and keep at range

- B approaches the selected contact and brakes within interaction range; N orbits
  it; I approaches or backs away to hold a chosen range. All keys are rebindable.
- X brakes to a stop. Manual movement and boost immediately take over; a changed,
  cleared, destroyed, or lost target cancels the command and brakes.
- Z opens flight command options: orbit/keep distances from 100–1,200 m in 50 m
  steps and clockwise/counterclockwise orbit. Defaults are 300 m and 450 m.
- Clickable flight controls show the current mode, range, and orbit direction.
  The tactical map also opens command options for its selected contact. Expanded
  two-column help and five Controls pages support the new actions at 130% text.
- Guidance follows target velocity with bounded ship acceleration and speed.
  Approach stops inside station/site/resource interaction range; docking, mining,
  firing, boost, and sector travel remain explicit player actions.
- Pause, map, and menus suspend commands. Docking, successful travel, death, and
  New Game clear them. Starting extraction cancels movement assistance.
- Save format 10 retains valid active commands with the existing selected target
  and ship velocity. Formats 2–9 import with manual flight and all prior campaign
  features retained. Malformed command records are rejected before mutation.
- Preferred ranges and direction persist in settings; older custom keybindings
  survive collisions with new defaults. Check H or Controls after upgrading.
- 19 new regression tests cover real flight physics, 20/60/120 Hz stability,
  moving targets, braking/manual override, interactions, command UI, preference
  migration, save continuation, and invalid-save rejection. All 164 tests pass.

Read README.md for controls, limitations, and upgrade instructions. Back up saves
before upgrading: older versions cannot read new format-10 saves. Commands do not
avoid hazards or perform travel autopilot, and faster targets may escape.

# v3.8 — station hangars and mission cargo protection

- New station hangars [7] hold ordinary materials separately at each station.
  Store/take 1, 10, or all of a material; Store all materials deposits everything
  supported. Retrieval is limited by available cargo capacity without losing stock.
- Inspect known remote hangars with View next station. Transfers require docking
  at the station that owns the stock. Stored resources persist through travel,
  saves, and ship loss; a new campaign starts with empty hangars.
- The cargo exchange [6] now selects ship or local hangar stock. Ordinary sales
  exclude mission reserves. Sell reserved opens an explicit confirmation for
  that transaction, without disabling protection afterward.
- The active Silent Forge hand-in reserves 20 ore or 8 scrap + 4 engine parts.
  Quantities are allocated once across home storage, ship, and other hangars;
  transfers and objective changes automatically update the allocation.
- Research uses unreserved ship plus local-hangar supplies. Mission hand-ins can
  consume reserved ship/home-hangar stock and still enforce their mining/salvage
  proof. Completed research and hangar transfers trigger enabled autosaves.
- Mission progress and objective routing account for materials stored at home.
  Updated station, hangar, exchange, confirmation, research, and mission screens
  remain readable at 130% text.
- Save format 9 validates station identifiers, known materials, and integer stock
  before loading. Formats 2–8 import with empty hangars and retain existing player
  and mission progress. Backup recovery and New Game are covered by tests.
- 18 new regression tests cover conservation, full and overloaded holds,
  zero-weight resources, station access, remote views, protected sales/research,
  confirmed overrides, mixed-source hand-ins, migrations, and corrupt-save rejection.

# v3.7 — Operation: Silent Forge

- One complete authored mission links ship-log recovery, a marked mining deposit,
  a salvage hulk, earned fittings, travel, a boss encounter, and a return reward.
- Accept at the Vesper-9 station mission board or through O. Starting support
  supplies 100 credits and owned mining/salvage tools; equipment remains an
  explicit fitting choice.
- Mine 20 ore at SF-01, deliver it, then recover and deliver 8 scrap and 4 engine
  parts from SF-02. Material hand-ins consume cargo and advance only once.
- Earn the Forge Relay Shield and Breach Coupler, fit both, then claim full ship
  service and a travel allowance before heading to Kharon Belt.
- Scan and approach the relay, then explicitly deploy the code to spawn the
  Forge Warden. Its charged plasma attacks accelerate at half hull, when it
  deploys a single two-drone escort wave.
- Return the secured archive for 900 credits, 12 research data, and an owned
  Railgun. The two breach modules remain available for later loadouts.
- O opens the mission journal, with briefings, exact progress, reward previews,
  requirements, and objective waypoints. Tracking from a station correctly
  undocks into flight. A flight tracker shows the current step and boss phase.
- Save format 8 persists objectives, hand-ins, equipment, relay survey, boss
  damage/attack timers, and the escort wave. Milestones, relay surveying, and
  victory trigger enabled autosaves. Loading or revisiting cannot duplicate
  the boss or mission rewards.
- Formats 2–7 remain importable. Existing campaigns gain the story sites and
  unaccepted contract without resetting encounters or stock. A previously
  archived home-system log satisfies the first objective without another payout.
- Existing custom flight keys are retained when the new O action conflicts.
  The expanded help and mission screens support 130% text.
- Tests cover the complete route with real extraction, fitting, travel charges,
  projectiles and boss AI; mid-battle save/resume; reward gates; migrations;
  malformed-save rejection; and station tracking followed by saving in flight.

# v3.6 — mining and salvaging

- Two finite mining deposits and an industrial salvage hulk in every system,
  with Resources contact filtering and reliable scanner discovery.
- Mining Laser, Strip Miner, and Salvage Cutter utility modules. Existing Salvage
  Drone and Prospector Recovery Array now actively salvage while retaining their
  other benefits. The starting credits cover either basic extraction tool.
- Visible extraction beams, cycle progress, remaining stock, and cargo usage.
  Range, speed, energy, combat interruption, and hold capacity affect operations.
- Enemy deaths leave persistent salvage wrecks in addition to normal loot;
  boss wrecks contain more material. Original asteroid/wreck/station encounters
  also expose workable resources when activated.
- Station Cargo exchange buys ore, scrap, and components. Sell a small batch or
  confirm a whole-material sale; retain materials needed for research.
- Partial work and remaining stocks persist; depleted sites stay depleted.
  Loading requires manually restarting extraction. No excess yield is discarded
  when a cycle reaches the cargo limit.
- F starts/stops extraction, E works at nearby resources, station 6 opens sales.
  Flight binding migration preserves existing custom keys.
- Save format 7 imports formats 2–6 and adds deposits to existing visited systems
  without resetting encounters. Older game builds cannot read new saves.
- Fixed save rejection after flight advanced a fractional damage timer, mission
  reward cargo accounting, and zero-cargo loot collection with overloaded old holds.
- 110 regression tests, 16-menu Linux smoke test, and 130% text visual checks.

Read README.md for a first mining trip, tool statistics, and upgrade instructions.

# v3.5 — deeper ship fitting

- Two utility slots on most hulls and three on the Horizon; one or two rig slots
  depending on hull. Engines, shields, and three weapon hardpoints remain.
- Hull-specific power and CPU budgets, including all three fitted weapons.
  Existing saves retain their loadouts and gain empty additional slots.
- Two support utilities and six rigs introduce damage, armor, cargo, capacitor,
  speed, recharge, and fitting-capacity tradeoffs. Distinct utility traits combine;
  scanner bonuses use the strongest array and damage bonuses add together.
- Slot-based fitting screen with equipment previews, credit costs, actual ship
  statistics, and clear rejection reasons. Applying is an explicit action.
- Three player-defined loadouts per owned hull: Combat, Exploration, and Salvage.
  Replacing a preset requires confirmation; applying uses already-owned equipment.
- Invalid fits and incompatible hull changes preserve credits and equipment.
  Cargo-reducing changes cannot discard materials, and refitting does not heal.
- Cargo usage follows physical inventory; spending materials frees space.
- Autosaves after fitting changes, hull changes, and loadout storage/application.
- Save format 6 includes additional slots and per-hull loadouts, validates them
  before loading, and imports formats 2–5. New saves require v3.5.
- 84 automated tests; fitting, weapon, loadout, and shipyard screens inspected at
  130% text. Original integrated artwork is unchanged.

Read README.md for fitting controls, hull limits, item costs, and upgrade steps.

# v3.4 — meaningful discoveries

- Four discovery sites in every system: ship log, abandoned research station,
  unusual signal, and rare material deposit; 48 sites across the standard sector.
- Sixteen authored records across four expedition stories, with clues that reveal
  the next local site and offer a waypoint. Story variants recur across systems.
- Scan, investigate, and explicitly recover each record/sample. Recoveries pay
  out once and persist through saving, loading, and return visits.
- Persistent exploration journal with Records, Blueprints, and Samples pages.
- Three rare materials in dedicated storage, protected from full cargo holds.
- Four equipment projects unlocked by exploration and fabricated at stations:
  Cartographer Survey Array, Living-Lattice Shield, Echo-Stabilized Drive,
  and Prospector Recovery Array. Fabricated equipment is fitted in the equipment bay.
- Discoveries filter in the contact list; K opens the journal; scan/interaction
  prompts follow rebound controls. Existing key bindings migrate safely.
- Autosaves after recovery and fabrication when autosaves are enabled.
- Older saves gain discovery sites without resetting existing encounters.
- Save format 5 validates journal/site references, sample balances, and fabricated
  equipment before loading. Earlier game versions cannot read format-5 saves.
- 65 automated tests, including an exploration-only path to all four new modules.

Read README.md for the discovery loop, recipe costs, and upgrade instructions.

# v3.3 — navigation and targeting

- Right-click selection, nearest-hostile and next-hostile shortcuts, and clear target.
- Target brackets, off-screen direction markers, distance, hull/shields, and weapon readiness.
- Predictive lead marker for the selected hostile, plus optional persistent aim assist.
- Tactical map with 1–8× zoom, middle-button panning, ship centering, and fit-to-system.
- Remembered label/site/hostile/loot layers; map labels avoid overlapping each other.
- Map and minimap selection/waypoints; map clicks keep the tactical map open.
- Contacts menu with distance sorting and site/hostile/loot filters.
- Waypoint arrival feedback, closing-speed ETA, clear and return-home shortcuts.
- Jump beacons provide a reachable departure point in systems without a station.
- Selected targets save with encounters; existing v3.2 saves and custom bindings load.
- In-game help and three control-binding pages include the new actions.
- 51 automated tests, including targeting math, save compatibility, and beacon travel.

Aim assist starts off. It helps aiming only; the player still flies and fires.
Read README.md for map controls and upgrade instructions.

# v3.2 — usability and saves

- Start menu with Continue, New Game, Resume session, Load, Settings, and Quit.
- Pause on Esc or loss of window focus; confirmations protect unsaved progress.
- Three manual slots, Quicksave, three rotating autosaves, metadata, and backups.
- Atomic save writes and fully staged validation before loading a session.
- Save enemy/loot/projectile/mine state and restore visited-system encounters.
- Import older v2/v3 saves without overwriting them.
- Clickable, paginated station menus; no inaccessible entries beyond old list limits.
- Persistent 100/115/130% text sizes, fullscreen/windowed mode, window size,
  flight bindings, help preference, and autosave interval.
- Local waypoint list, click-to-mark system map, distance/direction indicators,
  mission progress tracker, and sector-travel confirmation.
- Original integrated artwork and Linux launcher retained.

Read README.md before upgrading. Format-4 saves cannot be read by the original v2/v3 application.

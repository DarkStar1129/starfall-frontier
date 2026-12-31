# Starfall Frontier v3.77 — validation

## v3.77 The Last Watch (2026-12-31 UTC)

**Nobody has played the ending by hand yet.** Everything below was done by scripts and by looking at screenshots.

- `check.sh` passed: compile, lint, 985 tests in 80 modules and the smoke test (51 menu views).
- 20 new tests: every stage and reward, who comes and why not, what each ally does, the waves, the Witness and
  what it has learned, leaving, losing and saving during the battle, every decision, the epilogue, New Game+,
  other stories in progress, saves from before the ending, and damaged saves.
- A test pilot fought the whole battle with five ships (Bulwark, Shrike, Kestrel, Horizon, Viper) on standard
  difficulty, 30 battles for each row:

  | Equipment | Pilot | Help | Won | Length |
  |---|---|---|---|---|
  | Specialist build | Dodges | None | 43% | 307 s |
  | Late game | Dodges | None | 83% | 322 s |
  | Late game | Drifts | The three factions | 90% | 157 s |
  | Specialist build | Drifts | Everyone and two wingmen | 100% | 120 s |
  | Specialist build or late game | Dodges | Everyone and two wingmen | 100% | 109 s |

  Alone, the ship decides: the Horizon and Bulwark nearly always won, the Kestrel lost most battles. Relaxed
  was always won with the three factions, and Hard mostly by a pilot who dodges.
- Random play for ten minutes through all stages: no errors, and the saves made on the way were valid.
- Campaigns saved by v3.76 load. All older screens have the same layout, and contracts and bounties earn the same.
- The new screens were looked at with 100% and 130% text size, and the new guide page.
- The Windows download was built and its smoke test passed with Wine, as did the tests of the ending with Python for
  Windows. The rest of the tests did not run with it this time.
- Not tested: the difficulty as people will feel it, and a real Windows computer.

## v3.76 Windows version (2026-12-24 UTC)

**Nobody has started it on a real Windows computer yet.** Everything below about Windows was done with
Wine 9.0 on Linux, which runs Windows programs without Windows.

- `check.sh` passed: compile, lint, 965 tests in 79 modules and the smoke test (48 menu views).
- 12 new tests: the log and the messages of the Windows start, where Windows saves go, that the download has
  every module the game loads and nothing that makes the art, the font, and the first window on large screens.
- The unit tests also ran with Python 3.13.17 for Windows and pygame-ce 2.5.8 for Windows: all 965 passed,
  except two that are only for Linux and were skipped.
- `tools/build_windows.py --test` unpacked the finished zip into a folder with spaces and an umlaut in its
  name and ran the smoke test with `Starfall Frontier.exe`: passed.
- Played with mouse and keyboard in a real window on a virtual screen: title screen, new game, flying,
  shooting, quicksave, loading it after a restart, pause, fullscreen (also remembered), `Safe window.bat`.
  That save loads on Linux.
- Seen: the messages for wrong options, for the version, and for an exe without its files (started inside the zip).
- The bundled font gives the same pixels as the system's DejaVu Sans did, in regular and bold from size 15 to 52.
  The layout of all screens is the same as in v3.75, and saves of v3.75 load.
- Not tested: a real Windows 10 or 11, its graphics drivers, sound, controllers, the warning for unsigned
  programs, virus scanners, and scaled displays (125%, 150%).

## v3.75 difficulty tuning (2026-12-24 UTC)

- `check.sh` passed: compile, lint, 953 tests in 78 modules and the smoke test (48 menu views).
- 6 new tests: a rail or void shot does the damage that is shown and hits a ship once, hostiles with those
  weapons are unchanged, warlords aim by rank, who hunts passengers, Blink's shield and the thrown charge.
  Nine older tests were changed for the new values.
- A test pilot flew rematches with five ships (Viper, Bulwark, Paragon, Umbra, Bastion), late-game gear
  and standard difficulty, 10 fights for each figure. Share of the ship left on average, a loss counting as 0:

  | Warlord | Pilot who dodges, rank 1 / 3 / 5 | Pilot who circles | Pilot who drifts |
  |---|---|---|---|
  | Excavator Prime | 97 / 92 / 77% | 97 / 70 / 55% | 77 / 38 / 16% |
  | Grim Voss | 97 / 87 / 82% | 95 / 65 / 52% | 63 / 33 / 4% |
  | Hollow Prophet | 96 / 95 / 90% | 97 / 82 / 50% | 66 / 25 / 0% |
  | Stoker | 94 / 83 / 64% | 95 / 47 / 12% | 48 / 9 / 0% |
  | Warden of Axiom | 96 / 73 / 61% | 95 / 73 / 57% | 80 / 49 / 33% |

  Before, the Viper lost every Warden rematch from rank 3 and the Kestrel all of them, while circling was
  safe against the other four at any rank.
- Light ships still have the hardest time: the Viper lost the rank 5 Warden in every fight.
- The first Warden fight, late-game gear: won in 100% of fights by a pilot who dodges (67% before).
  With starting gear the Viper and Rustwing still lose it.
- Bounty hunters, 300 fights with five ships: before, every ship ended the fight with at least 88% of
  its hull and shield, even at difficulty 5. Now ships that keep moving always win but take real damage from difficulty 3 on, and
  one that drifts loses about a quarter of its fights at difficulty 5.
- Abilities, with and without, in five kinds of fight: Blast charge adds about 40% to the Prospector's
  damage (3% before). Flash pulse, Blink and Tractor beam cut the damage taken by 7 to 12% for the pilot they
  help most. The Magpie's stays the weakest in a fight; its use is loot.
- Survival arena, three runs each: Bastion 22 waves on average (20 before), Umbra 20 (23), Viper 13 (12),
  Bulwark 15, Hive 16, Prospector 10.
- Campaign income from bounties and contracts is the same as in v3.74 to the credit, and saves of v3.74 load.
- The changed screens were inspected at 130% text, and the changed pages of the guide.
- Not tested: nobody has played these fights by hand. The test pilot aims better than most people but flies
  more simply. Relaxed and hard difficulty were measured with values slightly different from the final ones:
  relaxed never lost, hard is much harder for a pilot who only circles.

## v3.74 survival arena (2026-12-24 UTC)

- `check.sh` passed: compile, lint, 947 tests in 78 modules and the smoke test (48 menu views).
- 28 new tests (`tests/test_arena.py`): how waves grow, who appears when, points, late arrivals, every
  upgrade, the emergency core, the table of best runs with damaged files, keys and large text. A whole
  run leaves the campaign, its random numbers and the ship's figures exactly as they were.
- A test pilot flew 52 runs with six hulls, choosing upgrades well, at random or badly. Every run ended by
  itself:

  | Ship | Waves cleared | Minutes a run |
  |---|---|---|
  | Rustwing Scout | 7 to 15 | 4 to 5 |
  | Viper Interceptor | 9 to 13 | 4 |
  | Bulwark, Paragon, Horizon | 6 to 18 | 8 to 11 |
  | Bastion Siege Cruiser | 20 to 24 | 6 to 7 |

- With the starting ship, choosing upgrades well cleared 11.3 waves on average and choosing badly 8.7.
- Random play inside the arena (93 runs in two sessions, up to wave 40) and in the campaign found no
  fault in the game.
- Campaign income from bounties and contracts is the same as in v3.73 to the credit, and saves of v3.73 load.
- The new screens were inspected at 100% and 130% text and in high contrast.
- Not tested: nobody has played the arena by hand. The test pilot aims better than most people
  but flies more simply, so how hard it feels is for the player to judge.

## v3.73 more music (2026-12-24 UTC)

- `check.sh` passed: compile, lint, 919 tests in 77 modules and the smoke test (47 menu views).
- 19 new tests (`tests/test_music.py`): the files, how their parts join, which piece plays where,
  how a fight builds and calms down, fading, pausing, missing files, memory and the music player.
  Four older audio tests were changed for the new files and channels.
- A staged flight of 74 seconds was recorded from the mixer itself. It had no gaps, the layers of
  the combat and warlord music were in step to the sample, and each stage was louder than
  the one before.
- The joins between the short files were compared with other moments of each piece: no more of a
  click there than elsewhere.
- Reading music in the background held up a frame by less than 10 ms in about 2,200 updates. Reading
  a whole minute at once, as first tried, held it up by 60 to 100 ms, long enough to hear.
- Every tune was checked against its chords, and every piece for loudness, balance and clipping.
- Random play with sound on, two runs at 960x540 and one at 1920x1080 of 50 seconds each, found no
  fault in the game.
- The sound screen was inspected at 100% and 130% text.
- Saves, combat, prices and rewards were not touched.
- Not tested: listening. The music was written and checked by measurement, so how it sounds
  is for the player to judge. No real sound device was used.

## v3.72 a clearer station menu (2026-12-24 UTC)

- `check.sh` passed: compile, lint, 900 tests in 76 modules and the smoke test (47 menu views).
- 9 new tests (`tests/test_station_menu.py`): every key has a card that does the same, what marks
  a card and what does not, wording that fits at 130% text, and moving between the groups.
- Two older tests were changed because they looked for the old button labels.
- Random play, one run at 960x540 and one at 1920x1080 of 50 seconds each, raised no errors.
- The screen was inspected at 100% and 130% text and in high contrast, with and without a
  battle for the station.
- Time to draw the menu at 2560x1440: 10 ms, about 1 ms more than in v3.71.
- Saves, combat, prices and rewards were not touched.
- Not tested: hands-on play, a real controller.

## v3.71 review, speed and polish (2026-12-24 UTC)

- `check.sh` passed: compile, lint, 891 tests in 75 modules and the smoke test (47 menu views).
- 15 new tests (`tests/test_ui_style.py`). One draws cloaked ships and a disabled one at
  1920x1080. In v3.70 a cloaked hostile, the player's cloak and a decoy each stopped the game
  there; all three were reproduced in v3.70 and draw in v3.71.
- Random play on the final game code, two runs at 960x540 and two at 1920x1080 of 55 seconds each,
  raised no errors. Runs above 1280x720 are new, which is why the crash went unseen before.
- Read line by line: drawing, effects, interface, flight, combat, stations, saving and most
  of the ship code. The rest was checked by linters, tests and random play only.
- Time to draw a frame, median of repeated runs without a real display, v3.70 then v3.71:
  station at 1920x1080 12 and 6 ms, at 2560x1440 20 and 9 ms, at 3840x2160 (one run) 35 and 19 ms;
  sector map at 1920x1080 13 and 5.5 ms, at 2560x1440 21 and 10 ms; flight at
  1280x720 5.6 and 5.3 ms, at 1920x1080 14 and 13 ms, at 2560x1440 19 and 18 ms.
- Memory at 2560x1440 levelled off at about 520 MB over 24 jumps.
- A save made by v3.70 loaded in v3.71 and flew on, and one made by v3.71 loaded in v3.70.
  All 12 systems of the old frontier have the same sites and hostiles, and contract and
  bounty income is the same (two 15-minute runs each).
- 60 screens inspected at 100% and 130% text, main scenes at 2560x1440, station and flight
  in high contrast.
- Not tested: hands-on play, a real display.

## v3.70 mystery signals (2026-12-24 UTC)

- Compile, lint, 876 tests in 74 modules and the smoke test (47 menu views) passed. The
  modules ran in parallel rather than through `check.sh`.
- 17 new tests (`tests/test_mystery.py`). One plays every choice of every signal, honest and
  not, through its later consequences and a save. Others cover how rare signals are,
  attackers, each lasting consequence, costs, damaged saves and older saves.
- A save made by v3.69 loaded in v3.70 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty
  income of a bot that ignores the signals is the same (two 15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.69 passengers (2026-12-24 UTC)

- Compile, lint, 859 tests in 73 modules and the smoke test (46 menu views) passed. The
  modules ran in parallel rather than through `check.sh`.
- 15 new tests (`tests/test_passengers.py`): offers, berths, every wish, both fares, bounty
  hunters, docking, losing the ship, saves during a hunt, damaged saves and older saves.
- Income measured over 150 direct jumps carrying only the three easy wishes: 191
  credits per jump after fuel with two berths, 219 with four. All fares were between 219
  and 701 credits.
- A save made by v3.68 loaded in v3.69 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income without passengers is
  the same (two 15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.68 your own freighters (2026-12-24 UTC)

- Compile, lint, 844 tests in 72 modules and the smoke test (45 menu views) passed. The
  modules ran in parallel rather than through `check.sh`.
- 17 new tests (`tests/test_freighters.py`): earning and losing a captain, pay and terms,
  one place per hull, distress calls, saving, losing and ignoring a freighter, saves during
  a raid, damaged saves and older saves.
- Income measured for every route and five hulls at standing 50: a Mule earns 34 to 138
  credits per minute of flight, a combat hull such as the Bastion 15 to 63.
- Raids left alone while the player watched from afar, four per case: in the calm first
  system local patrols always saved the freighter; in a difficulty 4 system a Mule was lost
  in three of four, after 81 to 113 seconds, and a Bastion in two of four.
- A save made by v3.67 loaded in v3.68 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income without freighters is
  the same (two 15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.67 warlord rematches (2026-12-24 UTC)

- Compile, lint, 827 tests in 71 modules and the smoke test (44 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 20 new tests (`tests/test_warlords.py`). They cover every move (it warns, it hurts a ship
  that stays), avoiding five of them, both phases, leaving a fight in three ways, pay and trophies, New Game+,
  saves in the middle of a fight, older saves and the simulator.
- A bot fought all five warlords at ranks 1, 3 and 5 with four specialist builds, without
  using ship abilities. It won 18 of 20 fights at rank 1, 13 at rank 3 and 8 at rank 5; five
  fights were unfinished after 100 seconds. The Warden beat it every time above rank 1.
  A fast ship finds the Hollow Prophet easy.
- A save made by v3.66 loaded in v3.67 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income is the same (two
  15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.66 ship abilities (2026-12-24 UTC)

- Compile, lint, 807 tests in 70 modules and the smoke test (43 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 25 new tests (`tests/test_abilities.py`). They cover what each ability does, its cost and
  waiting time, docking, jumping and losing the ship, saves, the simulator and the shared
  random stream. In one test fight the jammer cut the damage taken by more than half.
- A bot fought six simulated fights with every specialist build, with and without its
  abilities. Most abilities changed the damage dealt or taken in the intended direction.
  Patch, Blink, Blast charge and Tractor beam made little difference in the bot's hands; it does not
  dodge or choose its moment.
- A save made by v3.65 loaded in v3.66 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income is the same (two
  15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play, and the new controller layout on a real controller.

## v3.65 combat simulator (2026-12-24 UTC)

- Compile, lint, 782 tests in 69 modules and the smoke test (43 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 16 new tests (`tests/test_simulator.py`). They compare the whole campaign, the random
  stream and the files on disk before and after won, lost, stopped and restarted fights,
  in ironman campaigns too.
- A bot fought all 24 opponents once with random settings. The campaign was unchanged after
  every fight.
- A save made by v3.64 loaded in v3.65 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income is the same (two
  15-minute runs each).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.64 captain's log (2026-12-24 UTC)

- Compile, lint, 766 tests in 68 modules and the smoke test (42 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 13 new tests (`tests/test_captains_log.py`) cover each kind of entry, milestones, the
  500-entry limit, the screen, ironman, New Game+, older saves and invalid records.
- A save made by v3.63 loaded in v3.64 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income is the same (two
  15-minute runs each).
- Two simulated campaigns of 26 jumps through The Last Lantern made only valid saves.
- New and changed screens inspected at 100% and 130% text.
- `test_achievements` assumed every first board has a special offer; about 1 campaign in 60
  has none, in v3.63 too, so the test failed at random. The test now refreshes the board.
- `test_station_trade` failed in about 3 of 90 campaigns, in v3.63 too, when a random shortage
  took the tested good off the shelf. The game was right; the test now runs without shortages.
- Not tested: hands-on play.

## v3.63 ship paint (2026-12-23 UTC)

- Compile, lint, 753 tests in 67 modules and the smoke test (41 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 10 new tests (`tests/test_paint.py`) cover every color on every hull, markings, engine
  colors, the unchanged outline, windows, trails, the Paint shop, saving, New Game+, older
  saves and invalid records. Two older tests changed, because the player's ship and the hull
  thumbnails are now drawn through the paint code.
- A save made by v3.62 loaded in v3.63 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles, and contract and bounty income is the same (two
  15-minute runs each).
- Unpainted ships are drawn from exactly the same art as before.
- Painting a hull takes 25 to 75 ms the first time and about 5 ms after that. In flight, a
  painted ship and the busiest trail added 0.3 to 1.2 ms to a 3.3 ms frame.
- All ten hulls and the new screen inspected, the screen at 100% and 130% text.
- Not tested: hands-on play.

## v3.62 the Ashfall (2026-12-23 UTC)

- Compile, lint, 743 tests in 66 modules and the smoke test (40 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 19 new tests (`tests/test_ashfall.py`) cover opening the region, every step and both
  endings of the story, leaving fights, gravity wells, the tether, thrown wells, the
  region buttons, saving, older saves and invalid records. Three older tests changed: the
  number of achievements, the list of hazards, and the trophies (a fifth warlord, and a
  bonus where lower is better).
- A save made by v3.61 loaded in v3.62 and flew on. All 12 systems of the old frontier
  have the same sites and hostiles.
- Three simulated campaigns of 26 jumps each played the story to its end, closing taps,
  flying into wells and jumping at random: all 312 saves made on the way were valid and
  loaded.
- Contract and bounty income is exactly the same as in v3.61. Contracts flown from
  Lantern Rest earned 34,000 credits an hour against 28,000 in the old frontier (two
  15-minute runs each, in a Bastion).
- A simulated pilot beat the Stoker with starter weapons in 50 seconds, taking about 500
  damage in a Bastion and 30 in a Viper. The Warden of Axiom took 45 and 40 seconds, for
  about 490 and 455 damage. A fast ship that keeps circling has an easy time.
- A busy 1080p frame beside a gravity well took 6.9 ms to draw, against 5.7 ms in Vesper-9.
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.61 boarding (2026-12-23 UTC)

- Compile, lint, 724 tests in 65 modules and the smoke test (39 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 16 new tests (`tests/test_boarding.py`) cover disabling, each job, captives, the
  explosion, the Boarding Bay, saving, older saves and invalid records. One older test
  changed: the number of achievements.
- A save made by v3.60 loaded in v3.61 and flew on. All 12 systems have the same sites
  and hostiles.
- Three simulated trips of 16 jumps disabled 211 ships and boarded 78, doing random jobs:
  every save made on the way was valid and loaded.
- Contract and bounty income is exactly the same as in v3.60. A simulated bounty hunter
  who also boards the last ship of each fight earned 23,000 credits an hour instead of
  16,600 (four 15-minute runs each). One who boarded in the middle of fights lost one to
  three ships in 15 minutes.
- Time to draw a busy 1080p frame did not change (4 to 5 ms on the cloud test machine).
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.60 smuggling (2026-12-23 UTC)

- Compile, lint, 708 tests in 64 modules and the smoke test (38 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 26 new tests (`tests/test_smuggling.py`) cover the black market, inspections and every
  way out of them, the hidden hold, caches, saving, older saves and invalid records. One
  older test changed: the number of achievements.
- A save made by v3.59 loaded in v3.60 and flew on. All 12 systems have the same sites
  and hostiles.
- Four simulated trips of 24 jumps with contraband and random answers: every save made on
  the way was valid and loaded.
- Contract and bounty income is exactly the same as in v3.59. Simulated smugglers with a
  Smuggler's Hold earned 23,000 to 31,000 credits an hour (contracts: about 34,600).
  Without one, a fast Kestrel earned 27,000, a Rustwing 12,000, and a slow Mule lost money.
- Time to draw a busy 1080p frame stayed at about 4 ms on the cloud test machine.
- New and changed screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.59 living traffic (2026-12-23 UTC)

- Compile, lint, 682 tests in 63 modules and the smoke test (36 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 28 new tests (`tests/test_traffic.py`) cover routes, mining, unrest, ambushes and
  their pay, patrols, hailing and trade, robbery, fines, the maps, saving, older saves
  and 19 kinds of invalid record. Three older tests changed: the number of achievements,
  and two where a patrol or a rescue would interfere.
- A save made by v3.58 loaded in v3.59 and flew on. All 12 systems have the same sites
  and hostiles.
- Six simulated minutes in each system without helping: one or two ambushes each. Some
  ships were lost, some escaped and patrols saved the rest. Each minute's save was valid.
- Twelve simulated 15-minute runs in each version: average hourly income 20,300 credits
  in v3.58 and 20,000 in v3.59, with no more ships lost. The pilot never robs ships.
- Time to draw a busy 1080p frame stayed at about 4 ms on the cloud test machine.
- New screens and the changed map, contacts, reputation and statistics screens inspected
  at 100% and 130% text.
- Not tested: hands-on play.

## v3.58 sharper graphics (2026-12-23 UTC)

- Compile, lint, 654 tests in 62 modules and the smoke test (35 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 7 new tests (`tests/test_sprite_art.py`) check that every ship sprite is one whole,
  centred, uncut body of at least 300 pixels, unlike any other, and cover laser colors,
  shield hits, bloom, loot crystals and Reduce flashes. Two older tests that expected
  the old sprite sizes and an empty effects list after a jump were updated.
- A save made by v3.57 loaded in v3.58 and flew on. All 12 systems have the same sites
  and hostiles. Three simulated 15-minute runs gave the same income, kills, losses and
  distance in both versions.
- Average time to draw a frame in four busy scenes, on the cloud test machine without a
  graphics card, v3.57 to v3.58: 1080p 4.6 to 7.0 ms, 1440p 6.5 to 9.5 ms, 4K (no
  bloom) 15.0 to 14.8 ms. A frame at 60 a second has 16.7 ms.
- All sprites inspected on a bright background, and flight scenes compared side by side.
- Not tested: hands-on play, or a real display.

## v3.57 challenge runs (2026-12-23 UTC)

- Compile, lint, 647 tests in 61 modules and the smoke test (35 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 13 new tests (`tests/test_challenges.py`) cover choosing rules, each rule with and
  without its effect, running out of time, finishing, giving up, ironman, New Game+,
  saving, older and invalid saves, and a damaged list of finished runs.
- A save made by v3.56 loaded in v3.57 and flew on. All 12 systems have the same
  sites and hostiles as before. With no challenge, three simulated 15-minute runs
  gave the same income, kills, losses and distance in both versions.
- The hardest combination can be won: a simulated pilot alone in a Rustwing Scout with
  shop equipment, starting-mark weapons and 60% hull beat each warlord in all 4 tries
  (22 to 244 s each). Contracts flown alone paid 33,000 to 40,000 credits an hour.
  The full three-hour run was not simulated.
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.56 combat log (2026-12-22 UTC)

- Compile, lint, 634 tests in 60 modules and the smoke test (32 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 12 new tests (`tests/test_combat_log.py`) cover damage, accuracy and kills,
  piercing shots, every source of damage to your ship, fights won, broken off and
  lost, wingmen, turrets, full tables, saving, older saves and invalid saves.
- A save made by v3.55 loaded in v3.56 and flew on. All 12 systems have the same
  sites and hostiles as before.
- The log changes nothing in a fight: with the clock and random ids fixed, three
  simulated 15-minute runs gave the same income, kills, losses and distance in v3.55
  and v3.56. The kills it recorded matched the campaign's count (180 in all).
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.55 smarter wingmen (2026-12-22 UTC)

- Compile, lint, 622 tests in 59 modules and the smoke test (32 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 9 new tests (`tests/test_wing_tactics.py`) cover target choice, falling back,
  the Guard order, covering things under attack, rocks, getting behind a Sentinel
  Aegis, support and salvage. The existing wingmen tests pass unchanged.
- A save made by v3.54 loaded in v3.55 and flew on. All 12 systems have the same
  sites and hostiles as before.
- Simulated fights, a gunner and a support pilot beside a pilot who never shoots,
  10 of each, rookies then aces, v3.54 to v3.55. Every fight was won in v3.55:

  | Hostiles | Rookies | Aces |
  |---|---|---|
  | 3 scouts | 9.7 to 9.3 s | 6.4 to 6.0 s |
  | 2 gunships | 14.8 to 13.4 s | 9.3 to 8.8 s |
  | Missile boat, gunship, scout | 22.7 to 15.9 s | 14.1 to 10.4 s |
  | Sentinel Aegis and probe | 43.0 to 29.0 s | 26.5 to 17.7 s |
  | Siphoner, 2 interceptors | 23.5 to 28.7 s | 15.0 to 15.2 s |
  | Repair Tender, 3 drones | never to 17.9 s | never to 11.7 s |

- Simulated income, 14 runs of 20 minutes each, credits an hour: bounties with two
  gunners 13,990 to 13,659 (no real change); contracts with a gunner and support
  31,076 to 35,800. One v3.54 run got stuck losing 54 ships; without it v3.54 made
  33,600. Ships lost in the other 13 seeds fell from 14 to 8.
- An early Guard order let two rookies win every outpost raid and story defence
  while the player stayed in a far corner. The order now needs you within 1,000 m,
  and the same runs lose the site again.
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.54 faction stories (2026-12-22 UTC)

- Compile, lint, 613 tests in 58 modules and the smoke test (32 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 13 new tests (`tests/test_faction_stories.py`) play each story through, saving
  and loading at every step, and cover both decisions, standing, defences won,
  lost and abandoned, named ships, tracking, older and invalid saves, and drawing.
- A save made by v3.53 loaded in v3.54 and flew on. All 12 systems have the same
  sites and hostiles as before until a story adds its own.
- Simulated defences, Standard, starter ship: all 12 held, with 12% to 79% of the
  site's hull left. Left alone, the sites fell in 51 to 53 seconds.
- Simulated fights, Standard, 4 each with the starter ship and the Bastion: Old
  Number Four 8 of 8 won, Sister Vael 6 of 8, the Broker 4 of 8 (all lost in the
  Bastion). The same pilot lost all 12 fights against Grim Voss, the Hush and the
  Hollow Prophet, so these are easier than the existing bosses.
- Simulation found two problems, both fixed: attackers in a nebula ignored the site
  they came for, and fights began at point-blank range.
- An outpost test from v3.53 failed at random because it placed the pilot too close
  to the raiders. Fixed, then run 12 times.
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.53 your outpost (2026-12-22 UTC)

- Compile, lint, 600 tests in 57 modules and the smoke test (31 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 15 new tests (`tests/test_outpost.py`) cover building, storage, modules,
  repairs, refining, raids fought and missed, turrets, shelter, dismantling,
  saving mid-raid, older saves, invalid saves and drawing.
- A save made by v3.52 loaded in v3.53 and flew on. All 12 systems have the same
  sites and hostiles as before.
- Simulated raids, Standard, 2 to 4 raiders. With a pilot fighting (28 raids in
  all six systems), every raid was won and the outpost kept 53% to 100% of its
  hull. With nobody helping and no turrets, it lasted from about 30 seconds to
  three minutes.
- Simulation found two problems, both fixed: an outpost could fall in 12 seconds
  at difficulty 5, and minelayers never ended a raid.
- Refining gains 16 to 28 credits per 10 ore at base prices, at most 84 a jump.
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play.

## v3.52 specialist hostiles (2026-12-22 UTC)

- Compile, lint, 585 tests in 56 modules and the smoke test passed. The modules
  ran in parallel rather than through `check.sh`.
- 15 new tests (`tests/test_hostile_roles.py`) cover each ship, where they appear,
  loot, drawing, saving and loading a format 31 save. Two older tests changed: one
  expected hostile list now has a stalker, and one stand-in takes a new argument.
- Compared with v3.51, all 12 systems have the same sites, and the same hostiles
  in the same places apart from the 15 that became specialists.
- Simulated income, Standard, 14 runs of 20 minutes, credits an hour: contracts
  33,931 before and 34,406 after; bounties about 17,900 (16 runs) and 17,562;
  bounties by a pilot who rarely dodges 17,249 and 14,887, about 14% less.
- Ships lost in those runs: contracts 29 and 20; the pilot who rarely dodges 5
  and 7.
- Simulation found two problems, both fixed: a siphoner could hold energy at zero
  for good, and ships pinned at the edge of a system could not be hit with aim
  assist. The Aegis was also softened.
- Screens inspected at 100% and 130% text.
- Not tested: hands-on play, and specialists in battles and escorts.

## v3.51 hazards (2026-12-22 UTC)

- Compile, lint, 570 tests in 55 modules and the smoke test passed. The modules
  ran in parallel rather than through `check.sh`.
- 12 new tests (`tests/test_hazards.py`) cover each hazard, its warnings, saves
  and drawing. Two older tests' stand-ins for hostiles take the new argument.
- The sites, hostiles and missions of all 12 systems were compared before and
  after: identical.
- Screens inspected at 100% and 130% text.
- Simulated income, Standard, 16 runs of 20 minutes each way, in credits an hour:
  bounties 18,367 before and 16,958 after (a second set of 16: 18,363 with hazards
  off, 17,668 with them on); contracts 36,432 before and 34,850 after, within
  normal variation. Mining (10 runs, before the loot fix below): 21,561 and 21,563.
- The first version cost bounties about 14%: loot was stuck inside rocks. Rocks
  now push loot out, with a test.
- Ships lost on simulated contracts are inconclusive: 53 before and 47 after in 24
  runs, but 20 and 32 in the 16 runs above. Earlier settings lost more at Mara's
  Wake and Riftward, so pulses and waves were softened. The simulated pilot
  ignores warnings and rocks.
- `test_docking_posts_one_offer_of_each_kind_first_on_the_board` failed about 1
  time in 30, on v3.50 too, when a random campaign dropped a repeated offer. It
  now uses a fixed campaign.
- With 20 hostiles and 95 rocks, a frame's update took 0.3 ms.
- Not tested: hands-on play, and battles or escorts played through in a nebula.

## v3.50 repeating loot fix (2026-12-22 UTC)

- Compile, lint and the smoke test passed. All 558 tests in 54 modules passed
  four times in a row, since some could have relied on the repeating numbers.
- 3 new tests (`tests/test_system_random.py`): loot differs between visits;
  layouts and missions stay the same; entering a system leaves the random
  numbers alone, even if it fails.
- The first-visit layout of all 12 systems and the standing missions were
  compared before and after the fix: identical.
- Economy simulation, Standard, 20 minutes, 10 runs each, before and after:
  bounty hunting 17,761 and 18,039 cr/h, contracts 37,053 and 37,767 cr/h.

## v3.50 weapon upgrades (2026-12-22 UTC)

- Compile, lint, 555 tests in 53 modules and the smoke test (30 menu views)
  passed. The modules ran in parallel rather than through `check.sh`.
- 9 new tests (`tests/test_weapon_upgrades.py`): costs, refusals that spend
  nothing, each specialty's numbers, Overpenetrator hits, replacing a specialty,
  the screen and keys, fitting and saves, older saves and bad records.
- Screens inspected at 100% and 130% text; no new text is cut off.
- Bounty simulation, Standard, 20 minutes, 12 runs each, with the starting
  weapons: damage taken fell from 1,450 to 1,089 at Mk V and 1,071-1,193 with a
  specialty; kills stayed at 76-79. Income moved between 15,700 and 19,000 cr/h
  with no pattern, against 17,100 without upgrades.
- The simulation was changed for these runs: arriving in a system resets the
  random numbers, so loot repeats on every visit and between runs. The runs
  above used fresh random numbers after each jump. The game is unchanged.
- Not tested: upgraded weapons against bosses, and hands-on play.

## v3.49 code cleanup (2026-12-22 UTC)

- Compile, lint, 546 tests in 52 modules and the smoke test passed. The test
  modules ran in four parallel processes rather than through `check.sh`.
- The old and new code were given identical input and compared; every recorded
  line matched:
  - five flights of 140 seconds each with random flying, firing and commands
    against every hostile kind: full game state every second, and the screen
    every 20 seconds;
  - nearly every menu, docked and in flight: its picture at 100% and 130%
    text, 34 keys, a click on every button, and window close and focus events.
  - Not in the comparison: renaming and copying saves, the survey, discovery
    and battle screens as starting points, and a real controller.
- 2 new tests (`tests/test_back_navigation.py`): each screen has one Back rule,
  and repeated Back always reaches flight.

## v3.49 accessibility (2026-12-22 UTC)

- Compile, lint, 544 tests in 51 modules and the smoke test passed. The test
  modules ran in four parallel processes rather than through `check.sh`.
- Accessibility: 9 new tests (`tests/test_accessibility.py`) cover:
  - every option reached from Settings, saved and restored; damaged values
    falling back to defaults;
  - high contrast: secondary text at least 12:1 on panels, outlines, disabled
    labels and every palette color at least 4.5:1 on cards, and switching back;
  - reduced flashing: a rendered explosion, hit and muzzle flash at under 40%
    of the normal brightness;
  - captions: names, directions, repeats, distance, warnings first, expiry;
  - message time, press-to-fire (stopped by menus) and slow motion that leaves
    menus at full speed;
  - no text cut off at 130% on the cargo exchange and Accessibility page.
- An audit script drew the menus and flight displays at 130% text and listed
  every shortened text: 6 places before this version, none after.
- The Accessibility page and flight view were inspected with the new options
  off (100% text) and on (130%); the cargo exchange, Settings and station menu
  with them on. The guide was rebuilt (62 pages) and the new chapter checked.
- Not tested with players who use these options.


## v3.48 Operation Long Echo (2026-12-22 UTC)

- Compile, lint, 535 tests in 50 modules and the smoke test passed. The test
  modules ran in four parallel processes rather than through `check.sh`.
- Long Echo: 14 new tests (`tests/test_long_echo.py`) cover:
  - staying locked until Silent Forge is complete, and the two story screens
    linking to each other;
  - acceptance, receiver delivery and each ending paying once; receiver parts
    protected from sale;
  - buoys needing a scan in range; the array pausing out of range, surviving a
    reload and sending each group once;
  - the nodes' guard, the single rebuild, retreating mid-fight, and the whole
    boss fight won with real shots;
  - saves at every stage, format-29 saves, and damaged records refused.
- A separate probe carried a campaign that ended with the Quiet Core fitted
  into New Game+: the operation restarts and the rig is not kept.
- Difficulty, from the economy simulation's bot in the starting hull with the
  Silent Forge kit (standard, 2 seeds, circling and slow flight). It won every
  run without hull damage; damage taken, shields included:

  | Fight | Time | Damage taken |
  |---|---|---|
  | Echo Array hold | 60 s | 394-599 |
  | The Hush | 37-38 s | 219-331 |
  | Forge Warden | 12 s | 26-77 |
  | Grim Voss (threat 3) | 30-32 s | 409-525 |
  | Hollow Prophet (threat 4) | 41 s | 62-369 |

- The Long Echo and Silent Forge screens, station menu, mission board, array
  and boss fight were inspected; menus at 130% text, flight mainly at 100%.
  The guide was rebuilt (61 pages) and the new chapter checked.


## v3.47 pilot skills (2026-12-22 UTC)

- `bash check.sh`: compile, lint, 521 tests and the smoke test passed.
- Pilot skills: 4 new tests (`tests/test_pilot_skills.py`) cover:
  - the level curve, including that level 25 has enough points for every rank;
  - XP from a kill, contracts, jumps, mining (fractions carrying over),
    elites, bosses and a battle won; none from scanner pulses or outside a
    campaign; the level-up notice;
  - training: no points, the P key and screen, highest rank, the stat change,
    fitting previews and hull changes keeping the skills;
  - retraining: too few credits, the confirmation, the refund, and no
    retraining away from a station; the Pause menu entry;
  - saves: a round trip, no skills in the ship record, format-28 saves, 10
    damaged records and a missing one refused; New Game+ keeping the pilot.
- XP per hour of play, from the economy simulation's bots (standard, 60
  minutes, 3 seeds). This set the curve at 250 XP a level step and the
  mining, salvage and sale rates:

  | Activity | XP | Level reached |
  |---|---|---|
  | Contracts | 4,202-5,740 | 6-7 |
  | Bounty | 3,495-3,562 | 5 |
  | Trade | 2,409-2,679 | 4-5 |
  | Mining | 1,183-1,205 | 3 |

  The bots never spend skill points, so credit rates are unchanged.
- The station menu with Pilot [P], the Pilot screen and the Pause menu were
  inspected at 100% and 130% text. The guide was rebuilt (59 pages) and the
  new chapter checked.


## v3.46 elite hostiles (2026-12-22 UTC)

- `bash check.sh`: compile, lint, 517 tests and the smoke test passed.
- Elites: 6 new tests (`tests/test_elites.py`) cover:
  - who becomes elite: never in difficulty-1 systems, at most one alive,
    never a boss or an offensive wave; the stat changes for each trait; the
    arrival notice;
  - 400 real spawns at difficulty 3 making a plausible share of elites;
  - Regenerating repairing only after 3 s without a hit, and Volatile
    damaging you inside its blast radius but not outside it;
  - the bounty, research data, extra loot, the elites statistic and Elite
    hunter progress, with ordinary kills paying nothing extra;
  - the contacts list and target panel, and the statistics screen;
  - saves: a round trip with an elite, format-27 saves without elite fields
    or the statistic, and bad, missing or boss elites refused in format 28.
- The achievements test now expects 19 achievements.
- Economy simulation (standard, 30 minutes, 3 seeds; main for comparison):
  - bounty: 20,790 cr/h (main 16,440), deaths 0 on both;
  - contracts: 35,560 cr/h (main 37,389), within the spread between seeds.
- An elite in flight with its notice and target panel, and the statistics
  screen, were inspected at 130% text. The guide was rebuilt (58 pages) and
  the new chapter checked.


## v3.45 sector news (2026-12-20 UTC)

- `bash check.sh`: compile, lint, 511 tests and the smoke test passed.
- Sector news: 5 new tests (`tests/test_sector_news.py`) cover:
  - the feed: an offensive starting and being won, a contract handover at
    another station, and unrest rising in a system you are away from;
  - reading the feed: the unread count on the station menu, the N key, the
    count clearing on reading, and the screen refusing to open in flight;
  - the 40-report limit, and paging with N and B;
  - shortages: never at your station, a 40% higher price with nothing to sell,
    the news report and notice, at most two at once (one per station), Add to
    route, and the price returning to normal after 8 jumps;
  - 40 real jumps posting shortages;
  - saves: a round trip, format-26 saves with an empty feed, 18 damaged feeds
    and a missing one refused.
- Saves older than format 27 ignore any news key, since their jump counter can
  be older than the reports. This was found by the living-sector save test,
  which loads a format-15 save edited from a newer one.
- Economy simulation (standard, 30 minutes, 3 seeds; main for comparison):
  - trade: 6,556 cr/h (main 5,154); 2,818-8,863 depending on the reports;
  - contracts: 33,247 cr/h (main 36,782), within the spread between seeds
    (26-41k on both).
- The station menu, the news screen and the cargo exchange were inspected at
  100% and 130% text. The guide was rebuilt (57 pages) and the new chapter
  checked.


## v3.44 faction offensives (2026-12-20 UTC)

- `bash check.sh`: compile, lint, 506 tests and the smoke test passed.
- Offensives: 5 new tests (`tests/test_offensives.py`) cover:
  - starting: a contract pushing a station to contested starts one, with the
    right attacker, defender, notice and flight-panel line; a second contested
    station waits its turn; after unrest, the rival you stand best with
    attacks; the 12-jump rest after an offensive;
  - defending through the 0 key and the Battle screen: both choices offered,
    the choice holding, three tagged waves near the station after undocking,
    and the win (hold +4, credits, research data, +12 standing, no loss with
    the attacker, cooldown set);
  - attacking: hostiles hired by the owner, and the station handed over at
    hold 5;
  - unsettled battles: the clock running on jumps, the wave waiting in the
    saved system, the attacker taking a still-contested station at the
    deadline with its leftover raiders removed, a firm hold surviving, and a
    contract handover ending the offensive;
  - saves: a round trip mid-battle, format-25 saves with none under way, and
    14 damaged records and a missing one refused.
- The palette test opens the Battle screen with no battle under way, which
  shows a short explanation.
- Economy simulation (standard, 30 minutes, 3 seeds); the bots never pick a
  side, so offensives settle at their deadlines:
  - trade: 5,154 cr/h (4,686 in v3.42); 18 offensives and 15 changes of owner
    across 264 jumps;
  - contracts: 32,850-38,472 cr/h, deaths 1-3; 7 offensives and 4 changes of
    owner across 73 jumps.
- The station menu with Battle [0], the Battle screen before and after
  choosing a side, and a wave arriving were inspected at 130% text. The guide
  was rebuilt (56 pages) and the new chapter checked.


## v3.43 wingman orders (2026-12-19 UTC)

- `bash check.sh`: compile, lint, 501 tests and the smoke test passed.
- `tests/test_wingmen.py` (8 tests, passing in 6 repeat runs):
  - a new orders test covers refusing orders with no wing; the 4 key and
    cycling, with Attack target skipped until a hostile is selected; Attack
    target sending both wingmen after that hostile alone, leaving the other
    untouched, then returning to Escort; Form up keeping formation without
    firing; Hold position staying put while you fly 1,600 m away and engaging
    a hostile in range; the Flight commands row giving an order and returning
    to flight; and orders resetting.
  - the wages test now checks that docked time and jumps cost nothing, nothing
    is paid before a full minute of flight, both wages are paid after it, and
    an unpaid pilot leaves (and their ship goes).
- Controller and key-binding tests pass with the 23rd assignable action. A
  settings file from v3.42 with Scan moved to 4 keeps it there, and Wingman
  orders takes the free key instead.
- Economy simulation (standard, 30 minutes, 3 seeds), solo → with rookie
  wingmen, fees and wages counted against earnings:
  - bounty, casual pilot with two gunners: 12,923 → 11,114 cr/h (it was
    10,045 with per-jump wages). Over 90 minutes, once the signing fees are
    spread out, 17,128 with the wing against 17,161 alone (it was 15,703).
  - contracts, casual pilot: 29,988 → 36,413 cr/h.
- The Flight commands screen, the flight panel with an order, the controller
  remap page (23 actions) and the last Flight controls page were inspected at
  130% text. The guide was rebuilt (55 pages) and its wingmen page checked.


## v3.42 hired wingmen (2026-12-19 UTC)

- `bash check.sh`: compile, lint, 500 tests and the smoke test passed (run
  twice).
- Wingmen: 7 new tests (`tests/test_wingmen.py`, all passing in 12 repeat runs)
  cover:
  - station rosters: none away from a station; the owner's role first, for
    each of the three owners; stable between visits and changing every 10
    jumps; the game's random stream untouched; hired pilots left off the list;
    rookies at difficulty 1 and only veterans and aces at difficulty 6;
  - hiring through Wingmen [9] and the confirmation, at the Allied discount;
    the two-pilot limit, Disfavored and credit refusals, dismissing, the
    stance toggle, Back, and no Wingmen screen away from a station;
  - wages paid on a jump alongside the fare, and an unpaid pilot leaving;
  - a fight the wing wins alone, with their kills counting for missions;
    hostiles going for the nearest ship; hostile fire hitting wingmen until one
    is disabled; promotion to Veteran (extra hull, higher wage, notice);
    docking repairs, and paid recovery of a disabled pilot (it waits when you
    cannot pay);
  - Defend and Engage ranges, Support recharging your shields only when close,
    and the Salvager towing loot to you;
  - saves: a round trip, format-24 saves with no wingmen, and 15 damaged wing
    records and a missing one refused.
- Existing tests unchanged. Freighter targeting moved to `escort_target`, so
  no mixin method is shadowed.
- Economy simulation (standard, 30 minutes, 3 seeds), solo → with rookie
  wingmen hired at the start (fees and wages counted against earnings):
  - contracts with a casual pilot: 30,897 → 36,745 cr/h, with deaths falling
    from 5-9 to 1-2 per run;
  - bounty hunting with a casual pilot, two gunners: 13,247 → 10,045 cr/h
    (90 minutes: 17,161 → 15,703). That pilot rarely dies, so the wing saves
    no recovery fees; extra kills do not cover the wages on a jump-heavy patrol
    route. Wages were halved after a first run that showed 7,750.
- The station menu, the Wingmen screen (empty, full, and with a disabled
  veteran and an ace), a fight, and the flight panel with a disabled pilot
  were inspected at 130% text. The guide was rebuilt (55 pages) and the new
  chapter checked.


## v3.41 faction territory (2026-12-19 UTC)

- `bash check.sh`: compile, lint, 493 tests and the smoke test passed (run
  twice).
- Territory: 7 new tests (`tests/test_territory.py`) cover the founding layout
  (the old sponsors, every system in one territory); claims strengthening the
  owner and wearing down a rival until it takes over, the Respected doubling
  and work in another station's territory; owner prices, terms, the reputation
  discount, the +10% contested sale price, the owner's extra contract and
  supply deliveries following the owner; unrest wearing a station down every
  4 jumps, the rival with the best standing moving in, the territory calming
  and not flipping straight back; 40 board seeds posting no duplicate offers
  and keeping no terms for dropped ones; saves (round trip, format-23 saves
  getting the founding layout; seven bad entries, a missing layout and a
  non-station key refused); and the sector
  list and Faction reputation labels.
- Fixed while testing: a board could post the same contract twice in one
  refresh, and dropping a duplicate special offer left its terms behind,
  which blocked saving.
- `tests/test_special_contracts.py` now reads terms from all five offers.
- Economy simulation (standard, 30 minutes, 3 seeds), main → this branch:
  contracts 34,561 → 37,647 cr/h (the contract bot varies run to run;
  deaths 1-3), mining 20,352 → 19,932, trade 4,996 → 4,686 (station owners
  now change over a campaign, which moves demand). The static exploit checks
  still find no same-station profit and no delivery fillable at its
  destination. An early version let neglected stations flip every few jumps;
  the crackdown after an unrest takeover and the 4-jump erosion interval fixed
  that (about one flip per 24 jumps for a neglected station in the trade run).
- The station header (including the longest contested, Disfavored line with
  7-digit credits), the takeover notice, the sector list and Faction
  reputation were inspected at 130% text; the guide was rebuilt (54 pages)
  and the new Faction territory chapter checked.


## v3.40 New Game+ (2026-12-19 UTC)

- `bash check.sh`: compile, lint, 486 tests and the smoke test passed.
- New Game+: 7 new tests (`tests/test_new_game_plus.py`) cover it staying
  locked (pause menu and direct open) until the Warden of Axiom falls, and
  announcing itself once; a full start from the pause menu keeping trophy
  counts, trophy modules and the chosen hull while resetting credits,
  research, weapons, cargo and statistics, with a valid fit, the campaign
  label, the New horizons achievement and a save and load; hostiles made at
  the start of the cycle and later, damage, pay and boss summons scaling, with
  no double scaling on load and a second cycle stacking (Mk II trophy
  earned); the hull list paging and refusing hulls not owned; ironman
  campaigns continuing as ironman in their slot; format-22 and older saves
  loading as cycle 0 and six bad cycles refused, with old saves still labelled
  in the save list; and the NG+99 limit.
- Existing tests updated for the campaign's new `cycle` key and the 18th
  achievement.
- The pause menu (13 buttons), New Game+ screen and first moments of NG+1 were
  inspected at 130% text; the guide was rebuilt (53 pages) and checked.


## v3.39 controller remap and map cursor (2026-12-17 UTC)

- `bash check.sh`: compile, lint, 479 tests and the smoke test passed.
- Controller: 8 new tests (`tests/test_pad_remap.py`) cover the assignable
  actions plus the fixed ones matching the key bindings exactly; assignment
  swaps, never duplicating an action and refusing fixed or unknown actions and
  Start; the Remap buttons page driven by the controller itself (the A that
  selects is not captured, the next button is), notices for moved and
  keyboard-only actions, settings saved and reloaded, and flight buttons and
  the layout table following the new layout; Start, Esc and B on the page and
  Reset buttons; seven damaged or inconsistent saved layouts falling back to
  the standard one and defaults not being shared; the first flight naming
  remapped buttons and falling back to the key; and the map cursor (speed,
  game paused beneath, X selecting a hostile, A setting a waypoint at the
  cursor and pressing a layer button, staying on the map area, resetting when
  the map closes), zoom, pan and centering, and the mouse taking over.
- Existing gamepad, first-flight and navigation tests pass unchanged; the map
  click handler was moved into `map_click` so mouse and cursor share it.
- The Controller page, Remap buttons page (with an assignment pending) and the
  system map with the cursor were inspected at 130% text; the guide was rebuilt
  and its Controller chapter checked.


## v3.38 save management (2026-12-16 UTC)

- `bash check.sh`: compile, lint, 471 tests and the smoke test passed.
- Save management: 8 new tests (`tests/test_save_manager.py`) cover which of
  Rename, Copy and Delete each slot offers (and the screen staying closed in an
  ironman run); renaming by typing, with menu shortcut letters typed rather
  than acted on, the name kept after saving over the slot and read by a new
  game instance; Esc, the 32-character limit, Use built-in name and refusing
  names for other slots; cleaning names and ignoring damaged or unknown entries
  in save_names.json; copying into empty and used slots (confirmation, old save
  kept as backup, name passed on, the copy loading); refusing copies that fail
  the load check, unreadable sources and non-manual targets; deleting a save,
  its backup and its name after confirmation, deleting a backup-only slot, and
  the ironman warning; and paging and drawing the Manage, Rename and Copy pages.
- The Manage tab, Rename page, Copy page and delete confirmation were inspected
  at 130% text; the guide was rebuilt and its Save system page checked.


## v3.37 guided first flight (2026-12-16 UTC)

- `bash check.sh`: compile, lint, 463 tests and the smoke test passed.
- First flight: 7 new tests (`tests/test_first_flight.py`) cover the New game
  toggle (on by default, Off starts without it) and a plain new game starting
  with it off; a full walkthrough of all seven goals through real game actions
  (flying out, braking, scanning, approaching and recovering the ship log,
  docking, accepting Silent Forge) paying the 100-credit bonus exactly once;
  goals not advancing out of order, from a scan made before the scan step, or
  while the flight is off; Skip from a click on the card and from the pause
  menu, both confirmed and paying nothing; the card text following rebound
  keys and switching to controller wording; and saves (round trip, format-21
  saves loading with it off, a format-22 save missing the key refused, and
  seven malformed values rejected).
- The goal card at 100% and 130% text, the campaign screen with the new toggle
  and the pause menu with Skip first flight (12 buttons) were inspected at 130%
  text; the guide (52 pages) was rebuilt and its Quick start page checked.


## v3.36 economy pass (2026-12-14 UTC)

- `bash check.sh`: compile, lint, 456 tests and the smoke test passed.
- Economy: 14 new tests (`tests/test_economy.py`) cover 2-4 loot drops at
  every threat; research data per kill staying within 12% of its old average
  at threat 1 and 5; the trimmed part and credit drop ceilings; bounty and
  standing-mission credits using the 1.5x pay; the lead values per difficulty,
  a fully led shot passing within 20 m of a moving ship while an unled one
  misses by more than 60 m, and the game passing each difficulty's lead to
  hostiles; the recovery fee per difficulty and system and its cap at the
  credits on hand; haulage and rush offers at every station only naming goods
  the destination does not sell; the stranding warning; and the free emergency
  tow (offered only when broke outside a station system, listed in Travel,
  confirmed in a dialog and charging nothing).
- Two existing tests were adjusted: the maneuver test's stand-in for
  `Enemy.update` accepts the new `lead` argument, and the special-contract
  board test fixes its session seed (it was random, so about 1 run in 130
  could see no rush offer in 12 refreshes and fail).
- `tools/economy_sim.py --minutes 30 --seeds 3` (8 activities x 3
  difficulties x 3 seeds) before and after the pass, credits per hour on
  Standard: contracts 54,883 -> 36,503; patrol hunting 55,298 -> 15,153;
  hunting while rarely dodging 51,242 -> 13,815; mining 23,803 -> 20,412;
  salvage 19,736 -> 12,812; trading 4,996 (unchanged). Damage taken while
  circling hostiles rose from about 340 to 4,200 per hour on Standard and
  7,800 on Hard. The static checks report no same-station profit and no
  delivery that can be filled at its destination.
- The new campaign screen, destruction notice, Travel list with a free tow and
  both travel dialogs were inspected at 130% text; the guide (52 pages) was
  rebuilt and its changed pages checked.


## Local checks (2026-12-14 UTC)

- New `check.sh` runs compile, pyflakes, the unit tests and the smoke test
  headless against a temporary save folder; 442 tests passed and lint is clean.
- The failure path was exercised with a deliberately failing test and an
  unused import: both steps reported FAILED with their output and the script
  exited non-zero. `--install-hook` was tried in a scratch repository.
- Lint cleanup removed every pyflakes warning (unused imports and dead local
  variables) with no behaviour change; `main.py` now lists its re-exports in
  `REEXPORTS` instead of relying on `noqa` comments that pyflakes ignores.

## v3.35 (2026-12-11 UTC)

- Full suite: 442 tests passed; `--smoke-test` passed (it now renders the
  statistics screen). Headless SDL only.
- Statistics and achievements: 9 new tests cover kills and bosses being
  counted through the real defeat path, unlocking First blood and Boss hunter
  with a notice and writing them to `achievements.json`; contract claims
  counting credits (including the Hard bonus), special contracts and Hard
  claims; buying, selling, a real mining cycle, scans, distance flown, jumps
  and a ship loss counted once; save round trip, format 20 saves starting at
  zero, and six kinds of corrupt statistics rejected; achievements surviving a
  new game and a new session while statistics reset, and nothing counting
  without a session; loading a save that already qualifies unlocking it;
  damaged or tampered achievement files being tolerated; the screen's tabs,
  paging and pause and main menu entry points; and every achievement having
  text and an integer progress.
- The statistics tab, achievements tab and pause menu were inspected at 100%
  and 130% text; the guide (52 pages) was rebuilt and the new chapter checked
  for fit.

## v3.34 (2026-12-10 UTC)

- Full suite: 433 tests passed; `--smoke-test` passed. Headless SDL only.
- Palettes: 7 new tests cover the Standard palette matching the original
  colors exactly; applying a palette recoloring every shared reference in place
  (rarities, weapon colors, menu notices) and unknown names falling back to
  Standard; each color-blind palette keeping every meaningful color pair at
  least 25 CIE76 delta E apart under a full-severity Machado (2009)
  simulation of its target deficiencies (protanopia and deuteranopia;
  tritanopia) and at least 35 apart for typical vision, where the Standard
  palette falls below 25; every palette color keeping a contrast ratio of at
  least 4.5:1 on menu panels; the Settings button cycling, saving and applying
  the palette, a new session restoring it, and invalid values being rejected;
  flight, the tactical map and every menu rendering in all three palettes; and
  saves storing palette colors (on projectiles in flight) as the same plain RGB
  triples as before, found when two existing save tests failed mid-change.
- Not verified: review by players with color vision deficiencies; the
  simulation is a model, not a substitute.
- The settings page with preview chips and the tactical map were inspected in
  all three palettes; the guide (50 pages) was rebuilt and the new Color
  palettes chapter checked for fit.

## v3.33 (2026-12-10 UTC)

- Full suite: 426 tests passed; `--smoke-test` passed (it now renders the
  controller settings page). Headless SDL only.
- Gamepad: 13 new tests drive the game with posted SDL controller events (no
  physical controller is available in the test environment). They cover
  starting a new game from the main menu with only the controller; the first
  menu press showing focus and confirmations focusing Cancel; every flight
  button group (scan, weapon cycle, map open and close, pause and resume, help,
  navigation); buttons following rebound keys; analog thrust in proportion to
  the stick with the dead zone; right-stick aim holding its direction and the
  mouse taking aim back; facing the flight direction before the right stick is
  used; trigger fire and boost; the stick cancelling a flight command; menu
  stick repeat timing; the settings page, saved and validated `gamepad` and
  `stick_deadzone` settings, and input being ignored when switched off;
  rebinding ignoring buttons with B cancelling; and unplugging pausing flight
  while an unopenable device is reported without a crash.
- Not verified: behaviour with real controller hardware and SDL's mapping
  database for specific models.
- The controller page (100% and 130% text) and the flight aim ring were
  inspected in rendered screenshots; the guide (49 pages) was rebuilt and the
  new Controller chapter checked for fit.

## v3.32 (2026-12-10 UTC)

- Full suite: 413 tests passed; `--smoke-test` passed (it now renders the new
  campaign screen). Headless SDL only.
- Difficulty and ironman: 12 new tests cover starting each campaign from the
  new game screen and backing out of it; damage, wreck share and the Hard
  mission bonus at each difficulty, including a real claim; Pause > Difficulty
  cycling and being locked (with Save and Load disabled) in ironman; ironman
  refusing F5, F9, manual slots and the load browser while writing every
  autosave to its own slot with autosaves off; normal campaigns never writing
  the ironman slot; leaving and resuming an ironman run from the main menu and
  saving on quit; losing the ship ending the run, deleting the save and its
  backup and leaving other slots alone; quitting mid-explosion still ending the
  run; normal campaigns still recovering the ship; save round trip, format 19
  saves loading as Standard, and five kinds of corrupt campaign data rejected;
  and the save browser naming the campaign.
- Existing new-game tests now pass through the campaign screen, including the
  keyboard-only path (Tab, Enter twice).
- The new campaign, pause (ironman) and campaign over screens were inspected
  in rendered screenshots; the guide (47 pages) was rebuilt and the new
  Difficulty and ironman chapter and the Save system chapter checked for fit.

## v3.31 (2026-12-10 UTC)

- Full suite: 401 tests passed; `--smoke-test` passed. Headless SDL only.
- Boss trophies: 7 new tests cover every boss having a free Mk I and a
  stronger Mk II module; the first, second and later defeats (trophies, the
  old unlock still happening, the repeat bounty, equipment bay listing);
  fitting all three slot types for free with the expected stat changes and a
  save/load of the fit; overrun systems raising the right warlord as a
  scannable boss site, never a second one while a boss waits, and never below
  Overrun; Raider systems giving Grim Voss; save round trip; format 18 saves
  loading with none earned; and eight kinds of corrupt trophy data (including
  owned trophy gear that was never earned) being rejected.
- The trophy notification and the equipment bay's "Boss trophy" label were
  inspected in rendered screenshots; the guide (45 pages) was rebuilt and the
  two changed chapters checked for fit.

## v3.30 (2026-12-10 UTC)

- Full suite: 394 tests passed; `--smoke-test` passed. Headless SDL only.
- Special contracts: 12 new tests cover boards posting all three kinds without
  touching the shared random stream and dropping stale terms; a full escort run
  (waiting while docked, setting off, both ambushes, arrival, claiming the
  reward and standing); hostiles choosing the freighter only when it is closer;
  the freighter holding when you stray; freighter loss, jumping away and ship
  loss failing an escort while a waiting freighter keeps; on-time and late rush
  deliveries; the strike clock running only in its system, completing, and
  timing out; save round trip of a freighter mid-run; format 17 saves loading;
  and eleven kinds of corrupt terms being rejected.
- The board's first-offers test now expects a fourth, special offer.
- Three earlier save-corruption tests now copy the snapshot before corrupting
  it (the snapshot shares live dictionaries), so each case is checked alone.
- The escort was inspected in rendered screenshots (freighter, ambush, tracked
  objective); the guide (45 pages) was rebuilt and its new chapter checked.

## v3.29 (2026-12-10 UTC)

- Full suite: 382 tests passed; `--smoke-test` passed. Headless SDL only.
- Buying goods: 11 new tests cover buy prices above sell prices at every
  station for every reputation tier, high-demand goods not being sold, every
  good being sold somewhere, profitable hauls existing, credits/stock/cargo
  after a purchase, stock, credit and cargo-space limits, docking required,
  Buy max confirmation and stale confirmations at another station, restocking
  over jumps, a full haul from Delta Crown to Vesper-9, both cargo tabs
  rendering, save round trip, format 16 saves loading fully stocked, and eight
  kinds of corrupt stock being rejected.
- One existing test now clicks the renamed "Sell from hangar" tab.
- The Buy goods tab was inspected in a rendered 1280x720 screenshot; the
  guide (44 pages) was rebuilt and the cargo chapter checked for fit.

## v3.28 (2026-12-10 UTC)

- Full suite: 371 tests passed; `--smoke-test` passed. Headless SDL only.
- Code organization: `main.py` split into eight modules; every moved function
  and class was compared with the previous build, and the suite passed
  unchanged apart from three patch targets.
- Living sector: 9 new tests cover the growth rules (grace jumps, half rate in
  station systems), a quick return changing nothing, unrest rising to Overrun
  with the warning notification and the sector map drawn, patrols regrouping to
  exactly the cap at a higher threat and away from the player, kills and
  cleared sites easing unrest, new sites appearing with unique names and never
  more than two, deterministic arrivals after a reload, save round trip, format
  15 saves loading as Calm, and eight kinds of corrupt activity records being
  rejected.
- Player's guide: rebuilt (44 pages); the new chapter was rendered and checked
  for fit on one page.

## v3.27 (2026-12-09 UTC)

- Full suite: 362 tests passed; `--smoke-test` passed (120 flight frames,
  27 menu views, tactical map). Headless SDL only, as below.
- Scan intel: 9 new tests cover range, exact hostile counts versus the actual
  encounter (60 sites incl. lures, rescues, traps and unguarded caches), boss
  order, contract tagging, save/load, saves without the flag, rejected bad
  flags, and that plans never touch the shared random stream. The flight label,
  target panel and map target panel were inspected in rendered screenshots.
- Recoverable wreck: ore pod and salvage wreck moved apart after a screenshot
  showed their labels overlapping.
- Player's guide: rebuilt with `docs/guide/build_guide.py` (43 pages); every
  page was rendered and visually reviewed; bookmarks and contents links checked.

## Earlier release

Date: 2026-10-07 (UTC)

## Test environment

Ubuntu 24.04.3 LTS, Linux x86-64; Python 3.12.14; Pygame Community
Edition 2.5.8; SDL 2.32.10. Rendering used the SDL dummy video backend.
No physical desktop session or GPU/compositor was available.

## Travel shortcut validation (v3.26)

- 43 targeted flight-flow, help, and usability tests passed. New coverage posts
  real G/F8 key events after saving and reloading preferences: the current key
  opens sector travel from open space, and the former key stops opening it.
- Checked the toolbar, open-space, departure-point, and boundary hints against
  the saved binding. Maximum-size text fits the existing 650 px hint row.
- Visually inspected the actual flight HUD at 130% text size.
- Smoke: 120 flight frames, 27 menu views, and tactical map rendered.
- Full 307-test suite was last run in v3.24; this change received targeted checks.
  Save schema remains 14. Headless SDL only; no desktop or physical keyboard test.

## Engine dot removal validation (v3.25)

- The supplied screenshot shows the blue/white procedural engine circles.
  Removed their two draw calls and their now-unused position calculation.
- Targeted orientation and native-rendering suite: 11 tests passed. The existing
  test retains nose/tail and projectile alignment across eight headings.
- Smoke: 120 flight frames, 27 menu views, and tactical map rendered.
- Visually inspected all ten player hulls through actual Player.draw at an
  angled heading; the overlay is absent and source artwork remains intact.
- Full 307-test suite was last run in v3.24; this small visual change received
  targeted rendering checks. All asset files are byte-identical to v3.24.
- Save schema remains 14; no gameplay changes. Headless SDL only.

## Multi-system route validation (v3.24)

- Full regression suite: 307 tests passed. Eight new tests cover deterministic
  route search, future discovery rules, preference selection, ordered return
  trips, unreachable destinations, real confirmed travel, save migration,
  validation, editing limits, and mouse/keyboard control paths.
- An uncharted fixture requires an initial 300 m hop, then a 320 m hop legal
  only after arrival reveals it. Each leg is checked against actual travel
  discovery rules and the shared fee function. Planning preserves RNG/world data.
- Cheapest/Safer avoid the expensive high-difficulty transit in a branched
  fixture. Return trips retain ordered stops; disconnected destinations return
  a clear error instead of an illegal route.
- A real multi-hop journey to system 12 and back confirms every jump, charges
  its exact fee, advances stops, and validates save snapshots after arrival.
  Unaffordable travel, cancelled confirmation, and approach-only movement keep
  the itinerary intact. Manual detours replan from the actual current system.
- Save/load retains mode and ordered stops; a format-13 fixture without itinerary
  metadata loads empty and rewrites as format 14. Unknown/duplicate stops,
  invalid preferences, and current-system first stops are rejected transactionally.
- Actual menu clicks add a stop/change preference; number keys select systems;
  Escape returns to sector travel. Travel selects the next planned hop.
- Inspected multi-page planner, sector path, and flight status at 130% text size.
  Smoke now covers 27 menu views, 120 flight frames, and tactical map.
- Original art/audio are unchanged. Validation uses headless SDL; physical
  GPU/compositor testing remains outside this environment.

## Mining feedback validation (v3.23)

- Full regression suite: 299 tests passed. Six new tests compare displayed
  next-yield predictions with actual mining/salvage recovery at cargo and stock
  boundaries, including mixed salvage materials.
- Verified hull-adjusted countdowns, preserved fractional progress, persistent
  firing-interruption reasons, and clear restart behavior.
- Near-full cargo warns once while continuing a run; a full hold predicts no
  yield, disables starting, and displays the cargo problem. Normal cycle
  recovery no longer generates center-screen notifications.
- Actual mouse events start/stop extraction and suppress weapon fire. Rebound
  extraction keys remain functional. Tool panel avoids target and bottom bars.
- Pixel comparisons show animated effects at 720p and 1440p render density;
  map mode draws no extraction effects. Drawing preserves gameplay RNG and
  saved player/world state. Pause freezes the effect clock and yield pulse.
- Actual save/reload preserves a 25%-complete cycle and stock, resets transient
  feedback, and requires manual resume. Schema remains 13.
- Inspected active mining, active salvage, stopped extraction, and full cargo
  at 130% text. The smoke test renders 120 gameplay frames, 26 menu views,
  and tactical map. Original artwork/audio remain unchanged.
- Headless SDL validation only; physical GPU/compositor testing remains open.

## Varied exploration validation (v3.22)

- Full regression suite: 293 tests passed. Seven new integration tests exercise
  all twelve site approaches, real mouse actions, navigation, save migration,
  corruption rejection, resource extraction, and persistence.
- Generation covers six types across the sector, adds exactly two sites per
  system, is deterministic and idempotent, and does not consume gameplay RNG.
- All approaches verify exact credit/data/energy/shield changes, valid snapshots,
  and rejection of both repeated and alternative claims after completion.
- Scan range, approach distance, speed, fitted tool, and available charge gate
  choices. Hull is unchanged. Relay mapping exposes contacts for later scans.
- A full hold leaves the 160-ore reward intact. Actual extraction consumes four
  ore, saves fractional progress, reloads with 156 ore, and retains the balance
  after cached system regeneration. Normal extraction tests cover depletion.
- A format-12 fixture without survey metadata loads with exactly two new sites,
  preserving original POIs and RNG state, and writes format 13 successfully.
- Corrupted IDs, keys, choices, survey flags, times, duplicate sites, missing
  metadata, and missing/unearned reward deposits are rejected without mutation.
- Inspected survey choices, journal, completed records, and flight with 130% text;
  shortened the shield option label to avoid truncation. Mouse choice and Escape
  operate through the actual input handler. Smoke now includes both new views.
- Save schema is 13. All artwork/audio remain byte-identical to v3.21. Physical
  Linux desktop/GPU validation remains outside this headless test environment.

## Hull artwork validation (v3.21)

- Full regression suite: 286 tests passed. Smoke test: 120 flight frames,
  24 menus, and tactical map rendered; startup reports v3.21.
- New tests verify ten distinct PNG filenames and contents, real source artwork
  loading (no fallback), transparent edges, unclipped significant silhouettes,
  and 64-pixel portraits that retain their HD source images.
- Visually inspected all ten hulls at enlarged and normal 76-pixel flight size,
  and all six new sprites facing up/right/down/left with actual player drawing
  and forward projectile spawn positions. Engines remain behind each hull.
- Inspected Shipyard and Specialist builds at 130% text size. List thumbnails
  fit alongside text; the selected portrait stays above its tabs.
- Original assets other than the intended Mule replacement are byte-identical
  to v3.20. Five additional hull PNGs are included. Save schema remains 12;
  no gameplay stats changed, and starter cargo remains 180.
- Physical Linux desktop/GPU validation remains outside this headless run.

## Cargo capacity validation (v3.20)

- Full regression suite: 284 tests passed.
- All ten hull capacities and all cargo module/research bonuses increased fourfold;
  UI values are derived from the same catalog and stat calculation as gameplay.
- A v3.19-format starter-save fixture with a formerly full 45-unit hold loads
  at 45/180, completes a 100-ore deposit through actual Game.update frames
  without returning to a station, and saves/reloads at 145/180.
- Updated existing full-hold, partial mining yield, hangar withdrawal, overloaded
  legacy hold, rig removal, hull switching, loadout, reputation fitting, and
  mission-proof scenarios to keep exercising their original limits and guards.
- Save schema remains 12. No inventory quantities, resource prices, or extraction
  rates changed. Original artwork and audio remain byte-identical to v3.19.

## Asteroid and atmosphere validation (v3.19)

- Full regression suite: 283 tests passed. Smoke test: 120 flight frames,
  24 menu screens, and the tactical map rendered using SDL dummy video.
- Inspected the user's screenshot and the original PNGs. The ore sprite contained
  a clipped rock and a strip from its neighbor; dark asteroid regions had been
  made transparent. The oversized purple disc came from a hard-coded draw call.
- Replacement sprite masks verify one dominant connected rock, padding on all
  sides, and no significant interior alpha holes. Original source atlas retained.
- Pixel regressions verify smooth low-contrast nebula transitions, stars drawn
  on top, and removal of the former disc boundary in actual flight frames at
  Native, Balanced, and Performance settings.
- Visually inspected repaired asteroid fields and ore deposits at 1080p and 4K.
  Two generated PNG replacements are documented in ASSET_NOTES.md. Other assets
  and audio remain byte-identical to v3.18; saved gameplay data is unchanged.
- Physical Linux desktop/compositor validation remains outside this headless run.

## Native HD rendering validation (v3.18)

- Full regression suite: 280 tests passed, including eight new rendering tests.
- Verified actual render surfaces at 1080p, 1440p, 4K, small windows, 5:4, and
  ultrawide letterboxing. Native render allocation is capped at 4K.
- A one-pixel source-stripe fixture proves source detail survives native drawing;
  tests also verify higher-density glyphs retain stable layout metrics, clipping
  and primitive placement, and ship nose alignment at eight headings.
- Real 4K-position mouse clicks switch all three quality modes, persist settings,
  and retain player/save state. Legacy/invalid settings and safe-video recover.
- Exercised cache eviction under a small memory budget. Transformed pixel cache
  is capped at 48 MiB; each font retains at most 128 rendered labels.
- Inspected 4K flight, main menu, Video settings at 130% text size, and tactical
  map screenshots. Existing smoke test renders 120 flight frames, 24 menus, map.
- A 60-frame rotating-ship draw exercise at 4K output averaged 7.52 ms Native,
  12.45 ms Balanced, and 8.09 ms Performance in this headless environment.
  These are CPU draw checks, not physical-display FPS guarantees; final upscaling
  can outweigh the rendering savings from lower quality on some systems.
- Original artwork and audio are byte-identical to the prior release. This
  release improves rendering; texture detail remains limited by source art.

## Gentler combat validation (v3.17)

- Full regression suite: 272 tests passed.
- A controlled four-gunship encounter runs through actual Game.update frames.
  The unarmed, stationary starter dies within 10 seconds under previous tuning;
  it survives 15 seconds with over 60 hull under v3.17. This is a repeatable
  regression scenario, not a guarantee for all encounters or higher difficulties.
- A ten-second scout simulation verifies 16–20 shots instead of roughly 37.
- Tests verify longer boss recharge in both Forge Warden phases; slower ordinary
  and boss beams; first-shot reaction time; reinforcement and mine spacing.
- Existing damage-scaling tests now cover 25/30/35/40/42.5% baseline damage through
  the real projectile and mine paths. Recovery, saves, and orientation still pass.

## Ship orientation validation (v3.16)

- Full regression suite: 268 tests passed.
- Three orientation regressions inspect rendered nose/tail/exhaust pixels against
  actual projectile position and velocity at eight bearings; check mouse aiming
  for all ten hulls; and verify enemy rendering at four cardinal bearings.
- Visually inspected all five original hull sprites firing in four directions.
  The nose and projectile agree, and the engine glow remains at the stern.
- Save schema 12, original artwork, and gameplay angle conventions are retained.

## Combat and recovery validation (v3.15)

- 17 new regressions cover shield spillover, lethal clamping, repeated-hit countdown
  stability, dead-ship input/movement/fire/regen restrictions, a real projectile
  kill, interrupted loot/extraction, recovery shield expiry, ordnance clearance,
  protected mission scrap and hangars, pause behavior, damage scaling across all
  tiers (including actual projectile and mine hits), ramming, distant summons,
  ordinary/boss weapon cooldowns, negative-hull legacy saves, and saved timers.
- Full regression suite: 265 tests passed. Existing Silent Forge boss encounter,
  fitting, navigation, mining, hangar, audio, video, and save tests remain passing.
- Destroyed-ship screen visually inspected at 130% text size. Safe-video/no-audio
  smoke rendered 120 flight frames, 24 menus, and the tactical map.
- Balance checks verify the numeric changes; broader playtesting of difficulty
  and fleet combinations on a physical desktop remains useful.

## Flight and travel validation (v3.14)

- 14 new flow regressions cover immediate docking from spawn, mouse-operated
  departure and return with starting credits, remote approach through actual game
  updates, stationless beacon return, affordability, route selection, contextual
  panels, input suppression, site approach, weapon clicks, manual hull speed,
  frame-independent coasting, and save/load after travel.
- The command-click regression follows the newly positioned actual command button.
- Visually inspected initial flight, selected station, resource/mission HUD, and
  sector travel at 130% text size. Adjusted compact labels and Approach width to fit.
- Headless smoke passed with --safe-video --no-audio: 120 flight frames, 24 menus,
  and the tactical map. Physical CachyOS desktop interaction remains unverified.

## Audio validation (v3.13)

- SDL dummy audio exercised actual WAV loading and mixer channels. All 31 files
  have stereo 16-bit PCM at 22050 Hz, non-silent samples, and no sample clipping.
- Tests cover missing devices/assets, explicit disabled mode, mute/focus handling,
  independent music/effects levels, distance and repetition limits, nearby threat
  scoring, menu engine silence, scan cooldown, persisted/validated preferences,
  and unchanged gameplay random state.
- Sound settings rendered and visually inspected at 130% text size.
- Physical speakers, optical/TOSLINK routing, and subjective listening quality
  cannot be verified with the headless audio backend used here.

## Executed checks

- `python -m unittest discover -s tests -v`: **272 tests passed**.
- `bash run_linux.sh --smoke-test`: **passed**, rendering 120 gameplay frames
  and 24 menu screens plus the tactical map with an isolated temporary data directory.
- `bash -n setup_linux.sh run_linux.sh`: **passed**.
- Discovery reading/recovery, all journal tabs, fabrication, updated station,
  contact filters, pause, and help screens inspected at 130% text. Every authored
  brief/body/clue was checked to fit its text area at that setting. Existing map,
  targeting, save, and station workflows remain covered by regression tests.
- All 104 original PNG assets remain byte-for-byte unchanged and load with Pygame.
- Fitting slots, selected rig and utility previews, an over-budget rejection,
  weapon fitting, saved loadouts, and shipyard inspected at 130% text.
- Mining and salvaging beams/progress, full-cargo feedback, resource contacts,
  tool fitting, cargo exchange, sale confirmation, station, and expanded flight
  help inspected at 130% text.
- Silent Forge journal screens for every stage, relay deployment, both boss
  phases in flight, completion, and expanded help inspected at 130% text.
- Nine station/logistics menu captures inspected at 130% text: station, local
  and remote hangars, full hold, ship/hangar sales, override confirmation,
  research balance, and mission hand-in. Each captured campaign snapshot validates.
- Release ZIP integrity checked; no virtual environments, cache files, personal
  saves, user settings, or development-only temporary files included.
- Initial v3.1 Linux setup and launcher tests remain applicable: unchanged
  pygame-ce dependency and Bash scripts, launch from unrelated directories and
  paths containing spaces, and no system Python package installation.

## Video resolution verification

- Sixteen new tests cover preference migration/validation; standard, QHD, 4K and
  ultrawide presets; driver mode lists, empty lists, and all-modes responses.
- Real Pygame window surfaces at 800x450, 1280x720, 1920x1080, 2560x1440,
  3840x2160, 3440x1440 and 1280x1024: rendered menus, scaled help-button clicks,
  Close clicks, viewport coordinate mapping, and black-bar clicks are checked.
- Mouse selection, paging, Apply, Keep, persistence and a recreated Game instance
  exercise the actual resolution workflow. F11 confirms/reverts safely and
  restores the last window size. Manual resize persistence remains covered.
- Preview timeout follows monotonic real time while frame dt is clamped; focus
  loss does not stop it. Gameplay remains frozen. Late confirmation and repeated
  Enter cannot accept an expired/unintended mode. Escape and mouse exits work.
- Resize events, quicksave/quickload and other gameplay keys cannot persist or
  escape a preview. Even a preference write during preview uses prior video values.
  Quit reverts before opening the normal save/quit prompt.
- Injected display failures exercise previous-mode restoration and safe-window
  fallback. Unavailable saved modes and failed startup fullscreen recover to a
  window. --safe-video preserves other preferences and campaign-save bytes.
- Ten output-resolution screenshots inspected at 130% text: 1080p selection and
  confirmation, 800x450, ultrawide selection and confirmation, QHD flight/help,
  4K selection, 5:4 selection, and detected fullscreen choices. Snapshots validate.
- Normal and --safe-video smoke commands each pass: 120 frames, 24 menus and map.
- SDL dummy cannot verify physical monitor switching. High-resolution desktop
  reporting and fullscreen mode enumeration were injected for those tests; no
  native NVIDIA, Wayland/X11, multi-monitor, or refresh-rate guarantee is claimed.

## Faction reputation verification

- Fourteen new tests cover all rank boundaries, standing caps, civilian station
  ownership, actual mission acceptance/progress/claim, station-only hand-in,
  first discovery recovery, and no duplicate awards on reread or reload.
- Actual hull purchase, utility fitting, repair charges, ownership reuse, local
  discounts and surcharges match their previews. New rank modules fit within
  budgets and affect real scanner, shield, mining/salvage and cargo statistics.
- Supply delivery uses ship then local-hangar stock, ignores remote storage,
  preserves Silent Forge reserves, rejects insufficient stock without mutation,
  confirms capped gains, and cannot spend resources at maximum standing.
- Abandonment confirmation can be cancelled; committed abandonment applies the
  sponsor penalty once and resets progress. Reacceptance and completion work.
- Rank equipment requires the threshold and matching station, cannot be claimed
  twice, and remains fitted/owned after standing loss and save/reload.
- The existing full Silent Forge test performs actual extraction and combat,
  saves/reloads mid-boss-fight, and now checks +15 to all factions exactly once.
  Its completed format-11 migration produces the same standings.
- Legacy format-11 migration awards historical mission/discovery standing with
  unchanged credits and inventory. Malformed/missing standings, invalid values,
  forged reward ledgers, and bad history leave player state and RNG unchanged.
  A valid previous backup recovers when the primary reputation data is corrupt.
- Station [8], scaled mouse selection, Pause entry, paused simulation, and Escape
  return are checked at 130% text. Existing startup/help tests still pass.
- Ten faction/station/mission/Pause/confirmation views inspected at 130% text.
  Disabled-action requirements remain within the panel, above notifications.
  Every captured campaign snapshot validates with the current loader.
- Civilian diplomacy and economy balance need human campaign playtesting. No
  hostile-AI allegiance, faction war, or station service lockout was added.

## Launch and help regression coverage

- The reported screenshots showed a v3.9 window title with a v3.7 menu footer,
  and a large in-flight controls overlay without a clickable close affordance.
  The same hardcoded footer and overlay design were still present in v3.10.
- One version constant now drives menu text, window caption, CLI --version,
  launch output, and snapshot game_version. Tests compare the actual values.
- A profile with show_help=true and 130% text is used for the new startup tests.
  Clicking New game enters unobstructed flight; real mapped movement advances
  the ship, and the tactical map still opens/closes normally.
- Help opens/closes with H, Escape, a rebound F1 help key, the HUD mouse button,
  and the visible Close button. Escape dismisses help directly before Pause.
- Scaled clicks close the panel without firing; held fire remains suppressed
  until released. Both help pages expose every current binding at 130% text.
- While help is open, real player/enemy state, cooldowns, play time, and active
  orbit remain frozen. Flight resumes afterward. Pause, Settings, and tactical
  map contexts are restored correctly on closing.
- Loading a save or starting a new session closes help. Current saves use format 12;
  deprecated overlay preferences are ignored and omitted on the next settings
  write. Existing preferences and bindings retain normal validation/migration.
- Seven new captures inspected at 130% text: corrected main menu, new game,
  both help pages, flight after Close, Pause, and Settings. Earlier help-overlay
  captures listed below are historical; these checks cover its replacement.

## Save-system coverage

- F5/F9 and manual save/load round trips.
- Player state, equipment, cooldowns, missions, and POI progress.
- Enemy position, velocity, health, shields, special/attack timers; loose loot,
  mines, projectiles, waypoints, play time, and random-generator continuation.
- Leaving and returning to visited systems without resurrecting defeated enemies
  or discarding uncollected loot.
- Three rotating autosaves; docking, travel, and timed triggers; manual-slot isolation.
- Valid prior-version backups; recovery from structurally damaged and semantically
  invalid saves; preservation of a good backup when replacing a damaged primary.
- Transactional rejection of malformed versions, player records, RNG state,
  system histories, missions, and non-finite numbers. Current session and RNG
  remain unchanged after failed loading.
- Legacy v2/v3-format import without changing the original file.
- Continue skips unusable recent saves and requires confirmation for an active session.
- Save failures, interrupted atomic replacement, missing saves, and custom data paths.

## Usability coverage

- Mouse clicks at scaled window coordinates and keyboard navigation.
- New Game, Pause, Resume, docking, Save / Load, overwrite cancellation, quit
  cancellation, and keeping the game open if Save and quit fails.
- Closing the window while another confirmation is open can be cancelled safely.
- Persistent control rebinding, conflicting-key swaps, reserved-key rejection,
  continuous movement/fire mapping, and removal of the old rebound action.
- Focus-loss pause, map waypoints, and prevention of a menu click also firing.
- Paginated access to all modules; menu rendering at larger text sizes.
- Settings validation, fullscreen/windowed toggling, and window-size persistence
  through SDL's dummy driver. These do not substitute for hardware testing.

## Navigation and targeting coverage

- Intercept solutions checked against projectile and moving-target positions,
  including inherited ship velocity, equal-speed cases, and unreachable targets.
- Map projection/unprojection, cursor-anchored zoom, zoom limits, panning, and
  off-screen bearing markers.
- Nearest/cycle/clear target actions, scaled right-click selection, destruction,
  sensor-range loss, and keeping undiscovered sites hidden.
- Aim assist defaults off, changes aim only, and persists as a preference.
- Saved hostile/site/loot/station references, filtered dead entities, malformed
  target metadata rejected before mutation, and v3.2 saves without target metadata.
- Migration of prior custom bindings that conflict with new default targeting keys.
- Map filters and waypoints, minimap click fire suppression, and map remains open
  after setting a waypoint. Arrival notification triggers once per approach.
- Stationless jump beacon, return-home waypoint, departure confirmation, and
  target/waypoint cleanup after travel.
- Map, target panel, help, and all five controls pages render at 130% text.

## Flight command coverage

- Station approach brakes inside interaction range without automatic docking;
  E docks afterward. Resource approach followed by actual F extraction works;
  loot approach collects through normal proximity rules, and beacons use E.
- Orbit converges from close, distant, and coincident positions, at 100 m and
  300 m settings. Real player updates at 20, 60, and 120 Hz verify stability and
  both directions. Stationary 300 m orbits settle within 5 m of the requested
  distance across those update rates.
- Keep-at-range approaches and retreats to the requested separation, including
  coincident starts. A moving-target case verifies velocity matching using real
  player physics and a fixed-velocity enemy fixture with enemy AI disabled.
- Stop respects the acceleration bound and resumes correctly from a mid-braking
  save. Rebound movement keys, arrow keys, and boost immediately override.
- Target clearing, switching, destruction, and sensor loss brake the ship without
  silently retargeting. Boundary cancellation does not teleport the player.
- Pause, map, and command options freeze movement and resume it on return;
  docking, travel, death, and New Game clear commands. Extraction cancels them.
- Flight-panel clicks suppress firing. Options change active distance/direction
  and persist preferences. Missing/hidden/unavailable targets cannot start them.
- A mid-orbit save/load produces the same subsequent trajectory. Format-9 saves
  migrate into manual flight. Invalid mode, range, type, target, docked state,
  or disabled-ship records reject transactionally, preserving session and RNG.
- Legacy custom B/N keys retain their actions; new key assignment, rebinding, and
  malformed range preferences are covered.
- Eight captures inspected at 130% text: orbit HUD, command options, help, map,
  resource approach, combat orbit, final Controls page, and no-target options.
  Each captured campaign snapshot validates. The command footer was adjusted to
  clear the notification area and the two options views were checked again.

## Discovery and fabrication coverage

- Stable generation of four sites per system; repeat generation does not duplicate
  sites, move existing points of interest, or consume the game's random stream.
- Scanner range/cooldown and mandatory survey before investigation; reading pauses
  flight, and reading without recovery does not pay out.
- Mouse recovery, journal navigation, known-discovery filtering, and clue waypoints.
- Exactly-once rewards; full cargo does not discard rare samples; remote recovery
  is rejected; clues reveal contacts without automatically surveying them.
- Docking, blueprint, credit, and sample fabrication requirements; duplicate
  fabrication rejected; built modules appear in fitting and change real ship stats.
- All four modules earned from discoveries in the first four systems using a
  fresh starting balance and actual travel charges, without random loot drops.
  This is a deterministic progression simulation, not a live combat playthrough.
- Journal, samples, surveyed/completed sites, fabricated equipment, and selected
  targets survive save/load and travel. New Game resets the current expedition
  while retaining manual slots.
- v3.3-format migration adds sites while preserving original site completion,
  damaged enemy state, target selection, and the saved random stream.
- Malformed/duplicate journal entries, missing sites, impossible sample balances,
  unearned equipment, and mismatched references fail before changing the session.
- Discovery/fabrication autosaves, format-5 backups/recovery, journal pagination,
  old bindings using K, and largest-font record layouts.

## Ship fitting coverage

- Preview without mutation; mouse Apply commits the shown price and equipment.
- Hull utility/rig slot limits, duplicate-module rejection, and combined traits.
- Earned exploration equipment works alongside salvage utilities and survives loading.
- Independent maximum-cost legacy fits remain within each hull's new budgets.
- Power and CPU rejection preserves credits, inventory, and fitting; every weapon
  hardpoint counts even when it is not selected for firing.
- Actual projectile damage, energy use, cooldown, and insufficient-energy readiness
  reflect weapon rigs. Support units and rigs apply their advertised drawbacks.
- Reactor and processor rigs adjust capacity while retaining their costs.
- Cargo reductions are blocked without discarding materials; research spending
  frees cargo; hull changes enforce fitting limits before purchase.
- Station proximity, affordability, ownership, and discovery availability gates.
- Per-hull presets round-trip, confirm overwrites, preserve current health/energy,
  check current cargo, reset on New Game, and trigger enabled autosaves.
- Format-5 migration keeps advanced equipment, progression, and health while
  initializing new slots. Earlier migration paths remain in the regression suite.
- Malformed slot arrays, unknown items, unowned equipment, excess resource use,
  and malformed presets are rejected without changing the active session.
- Largest-text rendering covers every slot and choice, weapon fitting, and presets.

## Specialized hulls and build coverage

- All ten hulls have role definitions, fitting budgets, renderable artwork, valid
  standard equipment, and successful save validation after actual purchases.
- All ten recipes pass power, CPU, slot, duplicate, and ownership checks after
  their required unlocks become available. Fresh Starter assembly costs 120;
  a newly purchased Belt Harvester with its research costs 3,540 credits.
- Mouse preview does not spend money; explicit assembly buys once and reuses owned
  items. Switching builds preserves the previous hulls, gear, custom presets,
  health/energy, and cooldowns. No-op changes cannot be used to repair for free.
- Insufficient/stale credits, locked research or discovery items, invalid indices,
  undocked/distant access, and overloaded cargo fail without changing the player.
  A full recipe can safely replace slots incompatible with a smaller hull.
- Real player updates complete a Prospector Strip Miner cycle in 1.6 seconds and
  transfer six ore from existing stock. Rig modifiers do not mutate tool data.
  Magpie salvage tests verify faster cycles and exact energy consumption.
- Full cargo retains uncollected material; energy exhaustion stops a partial
  specialist cycle without unearned output. Mining and salvage bonuses remain
  independent and still require a fitted extraction tool.
- Kestrel scan pulses use the larger range and 2.25-second configured cooldown.
  Stronger scanner arrays take precedence over weaker scanner rigs.
- Actual Shrike missile and Bastion rail projectiles carry hull, rig, research,
  and utility damage modifiers. Missile velocity, fixed range/lifetime, energy
  cost, and predictive target intercepts agree with the weapon model.
- New hulls, specialist rigs, per-hull presets, and active orbit commands survive
  save/load. Format-11 backups recover a damaged primary. A format-10 migration
  retains hangar stock, custom fits, selected target, and a keep-range command.
- Unknown/unowned hulls and invalid rigs reject transactionally without changing
  the player or random-generator state. New Game resets ownership and presets.
- Keyboard pagination reaches all ten entries in both menus; scaled mouse clicks,
  back navigation, and autosave success/failure behavior are covered.
- A Deep Survey test actually recovers records from four systems, pays travel
  and fabrication costs, assembles the discovery-based fit, then saves/loads it.
  It starts with funded hull-purchase credits and scripts positions; it is a
  progression-gate test, not a fresh-campaign economy or combat playthrough.
- Twelve screenshots inspected at 130% text: initial shipyard, new hull previews,
  locked/ready/assembled mining fit, item costs, discovery locks, missile fit,
  saved-loadout entry point, and manual specialist-rig fitting. Every captured
  campaign snapshot validates. Original ship artwork is reused, not replaced.

## Mining and salvage coverage

- Stable resource generation across all 12 systems; no duplicate sites or changes
  to the gameplay random stream when resource sites are added.
- A purchased starter miner operates through the real flight update loop.
  Partial work and continuous energy usage match completed cycles; frame-size
  partitioning produces the same yield and energy cost.
- Full/partly full cargo holds retain untransferred material at the site. Energy
  exhaustion retains partial progress and produces no unearned output.
- Equipment, range, speed, hull, docking, damage, and firing gates; pause/map
  suspension; manual stop; docking/travel cancellation without erasing work.
- Partial progress, selected resource, stock, inventory, and energy round-trip.
  Loading stops active work; depleted resources persist across travel and saves.
- Salvage cycles recover scrap and components once. Faster tools take precedence;
  existing salvage drones and Prospector arrays expose the new capabilities.
- Enemy death creates one wreck while retaining ordinary loot; the wreck saves
  and reloads. Original resource-bearing encounters add one workable site.
- Scanner discovery, Resources filtering, rebound F, and older custom-F migration.
- Mouse/keyboard cargo sales, whole-material sale confirmation and cancellation,
  stock/quantity/material/proximity validation, and immediate cargo accounting.
- Starting credits fund a miner; 32 mined ore fund the second extraction tool
  through real sales. This is an economy simulation, not a live combat playthrough.
- v3.5 migration retains fittings, damaged enemies, and RNG state while adding
  deposits. Invalid stocks, progress, identities, duplicates, missing fields, and
  missing deposits fail without changing the live session or random stream.
- Depletion/sale autosaves and New Game reset; mission material cargo accounting
  and zero-cargo loot pickup for overloaded legacy holds.
- A real flight/save/load case exposed and now covers the fractional damage-timer
  validation regression from the prior build.

## Silent Forge mission coverage

- Complete contract progression from acceptance through log recovery, actual
  extraction and cargo hand-ins, earned fittings, paid travel, projectile combat,
  boss defeat, return travel, and the one-time final claim.
- The simulation uses the starter ship, earned funds, ordinary fitting limits,
  real extraction/energy usage, real weapons, boss AI, and damage. Positions
  between objectives are scripted; unrelated procedural enemies are removed to
  isolate the authored fight. Optional aim assist is enabled for stationary
  firing. This verifies completion mechanically, not human difficulty balance.
- A phase-two save/load retains boss health, shield, and charge timers and the
  existing two escorts. Travel away and back retains the encounter; the escort
  wave cannot spawn twice. Final rewards cannot be claimed again after loading.
- Mouse acceptance and supplied tool ownership; home-station, named-deposit,
  cargo quantity, full salvage, fitted kit, relay scan, proximity, and explicit
  deployment gates. Failed hand-ins leave credits and mission state unchanged.
- Mining proof survives selling required ore; replacement cargo allows progress.
  Already archived log reuse does not grant duplicate discovery rewards.
- Both breach fittings affect real stats, and service/funding happen only once.
  The boss has the expected two charge times and one escort wave.
- Local objective and remote station/beacon waypoints; tracking from the docked
  journal undocks, permits saving away from the station, and continues recovery.
- Stable story-site generation with no duplicates or gameplay RNG changes.
  v3.6 migration retains player state and RNG while adding the unaccepted chain.
- Invalid progression, missing or duplicate bosses/sites, mismatched relay state,
  and unearned/missing equipment fail before changing the live session or RNG.
- Enabled milestone autosaves, New Game reset, O rebinding, and collision-safe
  migration when an older custom control already uses O.
- Sequential captures validated a snapshot at every story stage, including
  battle and return; all mission briefings and rewards fit at 130% text.

## Hangars and mission cargo coverage

- Station [7] keyboard entry, scaled mouse transfers, quantity selection, Store
  all, retrieval, and return to station; transfers conserve stock and update cargo.
- Invalid quantities, directions, unknown materials, insufficient stock, undocked
  access, and distant-station access fail without changing balances.
- Full/overloaded holds, partial All retrieval, zero-weight material retrieval,
  storage bounds, and fractional legacy inventory cannot corrupt integer storage.
- Local storage remains separate across paid travel; remote hangar views disable
  transfer controls, and stationless systems do not expose storage services.
- Reservations allocate exactly the current requirement across home, ship, and
  remote stock; transfers recalculate allocation without duplicating reserves.
- Ordinary sales and research cannot spend protected stock. Surplus sales work,
  explicit override confirmations can be cancelled, and protection remains on
  after an override. Stale confirmations cannot sell at another station.
- Research consumes combined ship/local supplies and autosaves only after the
  unlock is granted. Insufficient multi-resource costs change no balances.
- Mining and salvage hand-ins consume split ship/home-hangar materials exactly
  once; saving/loading retains supplies, objective routing sees home storage,
  and objective advancement releases or changes reservations. Stored resources
  cannot bypass named-site proof or remote hand-in restrictions.
- Station stock survives ordinary ship respawn loss. Transfer autosaves, schema-9
  backups and recovery, schema-8 migration, and New Game reset are covered.
- Missing/unknown hangars, unknown resources, negative/fractional/boolean/oversized
  balances, and missing schema-9 storage reject the candidate transactionally,
  preserving the live campaign and RNG.

## Scope and remaining verification

This release is a Python source package, not an AppImage or standalone binary.
CachyOS, physical keyboard/mouse input, NVIDIA graphics, native Wayland/X11,
real fullscreen transitions, and compositor scaling still need a local launch
check. Other Python versions and distributions were not executed here.
No full campaign playthrough or performance benchmark was performed.

Old saves cannot recover encounter data their previous format omitted.
v3.17 retains schema version 12 and imports versions 2–12. Builds older than
v3.11 cannot read format-12 saves. Inactive systems freeze; floating combat text and scanner animation are
intentionally transient. The lead marker assumes constant velocity; it cannot
guarantee hits on maneuvering enemies. Aim assist does not steer or fire for you.
The discovery set contains four authored story variants reused across systems;
it is not an unlimited story generator. New site types reuse the original art.
Sound and inter-system travel autopilot are outside this update. The five new
hulls reuse existing sprites; dedicated new hull art is not part of this release.
Specialist hull pricing and combat balance still need an extended manual campaign.
Flight commands do not avoid hazards or obstacles and cannot exceed ship speed.
Moving enemies can outrun the controller; combat feel still needs human testing.
Mining deposits are finite ore sources, not a procedural mineral economy.
Station sale prices are fixed and there is no buyback, refining, or offline
extraction. Economy tuning still needs an extended playthrough.

Silent Forge is one authored chain with two boss phases and existing artwork.
Its full-world travel difficulty and combat balance still need a manual playthrough.

Hangars store the seven ordinary resource types; remote stock requires a visit.
Protection covers the active Silent Forge material objective, not future steps or
ship-loss penalties. Dedicated discovery samples retain their prior container.

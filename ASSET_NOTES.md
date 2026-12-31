# v3.77 the Witness

`tools/make_hull_art.py` also builds `assets/enemies/witness.png`: the Warden of Axiom's body with
the Hollow Prophet's blades and a Sentinel Guardian's arms, recolored in pale stone and gold.
No new art was generated. The rings around the gate are drawn by the game.

# v3.76 font and icon

- `assets/fonts`: DejaVu Sans, regular and bold, unchanged from the DejaVu project (version 2.37).
  `LICENSE.txt` beside them allows using and passing them on.
- `assets/ui/icon.png` and `tools/windows/starfall.ico` are drawn by `tools/make_icon.py` from the
  Rustwing's sprite. No new art was generated.

# v3.73 music

`tools/make_music.py` holds the notes of all ten pieces and synthesizes every instrument. No
recordings, samples, generated audio or outside compositions. `assets/music/README.md` tells
how the files are laid out. The four older music loops in `assets/audio` were removed.

# v3.71 planets, icons and panels

All drawn by the game itself; no image files and no generated art. `visual_fx.py` paints the
planets (a cloud, crater or band texture wrapped around a ball) and `ui_style.py` the shaded
cards, their outlines and the button icons.

# v3.66 stealth ship, carrier and command ship

`tools/make_hull_art.py` puts these together from parts of ships already in the game and
recolors them. No new art was generated.

| Sprite | Parts |
|---|---|
| assets/ships/umbra.png | Flat wing plates cut from the Bastion's armor around the Kestrel's hull |
| assets/ships/hive.png | Grim Voss's flagship with a hatch over its skull, the Prospector's booms, and small Vipers as drones |
| assets/ships/paragon.png | The Horizon's upper deck on the Bulwark, with the Shrike's pods |

# v3.59 civilian ships

`tools/make_hostile_art.py` recolors three existing hulls for each faction: the Mule for
traders, the Prospector for miners and the Bulwark for patrols. No new art was generated.

# v3.58 sprites cut from the source sheets again

`tools/extract_art.py` cuts every sprite that comes from `assets/source_sheets` at the
sheet's own resolution, removes the painted checkerboard, keeps glows and outlines soft,
and brightens the ships a little. The crop boxes, the gaps to open and the flame areas are
listed at the top of the script. No new art was generated. `tools/make_hostile_art.py` then
recolors and combines existing art: the cult minelayer is the Mule's hull with four mines,
the drone controller the Prospector's, and the sentinel probe the front of the guardian.

# v3.19 asteroid sprite repairs

Produced with the built-in image-generation tool, in edit/reference mode with
transparent backgrounds. The original source atlas is retained unchanged at
`assets/source_sheets/sci_fi_game_asset_collection_sheet.png`.

Project assets (PNG output copied without further image editing):

- `assets/environment/asteroid.png`: complete plain cratered rock.
- `assets/environment/ore_asteroid.png`: complete rock with blue mineral seams.

The user reported broken asteroid imagery. These replace the two defective
sprite slices only. Existing world sizes and game collision/resource data remain
unchanged. The alpha channel is retained; shadows inside the rocks are solid.

## Plain asteroid prompt

Use case: background-extraction / precise-object-edit. Asset type: single transparent PNG sprite for an existing top-down space game. Input image is the source artwork/style reference atlas. Extract and reconstruct ONLY the large plain cratered asteroid in the top row (third asteroid from left, just left of the blue crystal ore rock). Produce ONE intact solitary dark gray-brown cratered asteroid centered in a square image with 10% transparent padding on EVERY edge. Preserve the reference's hand-painted realistic sci-fi game style, top-left directional light, rugged oval silhouette and muted colors. Repair all missing rock surface: the interior of the asteroid must be solid OPAQUE rock including its darkest shadows and craters, no transparent holes. True alpha transparency OUTSIDE silhouette only, no checkerboard drawn, no background, no shadow on ground, no other rocks, no debris, no border, no text. Whole asteroid visible, no clipping at image edges. Target 512x512 or 1024x1024.

## Ore asteroid prompt

Use case: background-extraction / precise-object-edit. Asset type: single transparent PNG ore asteroid sprite for a top-down space game. Input is the original source atlas/style reference. Extract and reconstruct ONLY the ore asteroid with BLUE CRYSTAL deposits in the top row (fourth asteroid from left, between large plain rock and wreck). Produce ONE complete intact solitary dark gray-brown rock with embedded bright cyan-blue crystalline mineral seams, centered in a square image with 10% fully transparent padding on every edge. Preserve the original painted realistic sci-fi style, craters, rugged irregular oval silhouette, top-left directional illumination. All of the asteroid's rock interior including darkest shadows must be OPAQUE, NO transparent holes. Only the exterior is true alpha transparent. No neighboring rock strips, no separate debris, no other objects, no groundshadow, no checkerboard painted into image, no border, no text. Whole silhouette visible, no clipping at any edge. Target 512x512 or 1024x1024.

## Nebula backdrop

Superseded: `atmosphere.py` was replaced by `visual_fx.py`, which paints a
per-system sky in code (no image files): fractal gas clouds tinted by hazard,
baked far stars, often a lit planet and a soft vignette. Each system's sky
is generated once from its seed when you arrive and cached.


# v3.21 player hull sprites

Six individual transparent PNGs were created with the built-in image-generation
tool using `assets/source_sheets/futuristic_spacecraft_lineup_showcase.png` as
an art-style reference. Each generated PNG was copied directly into the game,
retaining its full-resolution pixels and alpha channel. No atlas slicing or
background-key removal was used. The existing Rustwing, Viper, Bulwark, and
Horizon sprites are retained. HULL_GUIDE.png is a labeled Pygame contact sheet; it has shown all
thirteen hulls since v3.66.

| Project asset | Design brief | Generated source filename |
|---|---|---|
| assets/ships/prospector.png | Wide yellow H-shaped mining barge with industrial booms | exec-e8d231fd-f9e4-4fef-8529-679016d459f1.png |
| assets/ships/magpie.png | Orange U-shaped recovery tug with forward grapple arms | exec-7580a400-e506-44f4-ba0c-417607f3c680.png |
| assets/ships/mule.png | Boxy olive cargo pods around a transport spine | exec-9ed6ecfb-7b1f-4022-a911-2270c385fa42.png |
| assets/ships/kestrel.png | Thin ivory/teal needle scout with sensor outriggers | exec-6b316642-7009-495e-b14d-af96092dc9b2.png |
| assets/ships/bastion.png | Broad armored red/steel siege ship | exec-83fb5774-d4b2-4970-a71d-deaf5ba7ea4a.png |
| assets/ships/shrike.png | Swept blue/white missile corvette with prominent missile pods | exec-1c874975-44c0-40ad-97ec-681d5eacd5ae.png |

Shared generation direction: one isolated ship, orthographic dorsal view, nose
up and engines down, realistic painted industrial sci-fi style, weathered metal,
restrained running lights, top-left light, readable silhouette at 76 pixels,
transparent exterior and open gaps, opaque metal, complete ship inside the
canvas. No stars, background, ground shadow, text, debris, or detached parts.
Each design was generated separately. Source sizes and alpha masks are checked
by tests/test_hull_art.py; heading was additionally inspected with real sprites.

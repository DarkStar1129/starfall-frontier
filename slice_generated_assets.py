"""
Asset integration note
======================
The v3 package already contains the generated sprite-sheet art sliced into the
filenames used by the game. The original source sheets are stored in
assets/source_sheets/.

If you regenerate new source sheets later, replace the PNGs in
assets/source_sheets/ and re-run the same crop/removal process used to build
this release. The shipped main.py already knows how to use the sliced ship,
enemy, boss, environment, projectile, and UI PNGs.
"""

print("Starfall Frontier v3 already includes integrated generated art assets.")
print("Source sheets are in assets/source_sheets/. Replace slices manually or reuse the packaging script if you generate new sheets.")

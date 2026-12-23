# How the opening film's files are made

- `satellite2.py` (Blender 5.2): the satellite with its unfolding wing, exported as `satellite2.glb` and kept as
  `../web/satellite.glb`. `blender -b --factory-startup -P satellite2.py`
- `models.py` (Blender 5.2): the grain elevator and the tree, `../web/elevator.glb` and `../web/tree.glb`.
- `bake.py`, `bake.js`: draw the earth under a district once, as `../web/<district>/earth.webp`
  (`python site/opening/make/bake.py esil`). Needed again only when that district's outline changes; `outlines.json` notes
  the outlines they were drawn for, and a test compares the two.
- `../web/three.module.min.js`, `GLTFLoader.js`, `BufferGeometryUtils.js`: three.js 0.170 (MIT licence), unchanged but for
  the import paths.

The fields, the numbers and the land picture come from the built site data: `site/build/opening.py`.

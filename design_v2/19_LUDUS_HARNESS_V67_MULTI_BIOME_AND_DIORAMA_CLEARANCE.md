# LUDUS-HARNESS `v6.7` — Multi-Biome HD-2D Foundry, Gurney Nocturnal Gamut & 2.5D Diorama Clearance

> **Zero-Hack Universal Upgrade** distilled from clean-room multi-IP Track-D HD-2D JRPG validation (*Emberbell Chronicles* warm eastern dusk → *Painted Skin: Taiyuan Nocturne* rainy gothic nocturne).

## 1. Universal Multi-Biome Blender Asset Foundry (`--palette`)
`design_v2/foundry/blender_hd2d_asset_foundry.py` supports `--palette eastern_dusk|gothic_nocturne` (extensible to arbitrary biome palettes) so clean-room projects never reuse stale textures across distinct moods:
- `eastern_dusk`: Warm sandstone flagstones, cream plaster, amber paper lanterns, sage meadow grass, autumn crimson maple & warm evergreen pine cards.
- `gothic_nocturne`: Rain-slicked cool slate flagstones, weathered grey-ivory plaster with dark mahogany timber, vermilion paper lanterns, damp midnight moss, crimson-plum & midnight cypress curved bowl-leaf cards, and cinnabar/ghost-jade boss sanctum floor decals.
- Both palettes strictly enforce `HD2D-MAT-01` (`roughness >= 0.96`, `metallic = 0.0`, `Closest` nearest-neighbor pixel filtering) and `HD2D-FOLIAGE-01` (`120+` curved pixel-leaf alpha-scissor cards).

## 2. Gurney Nocturnal Gamut Mask & Pale-Sprite ACES Bloom Headroom (`HD2D-GAMUT-01`)
Rooted in James Gurney (*Color and Light*):
1. **Desaturated Nocturnal Foundations**: Night/rainy HD-2D scenes MUST avoid over-saturated cobalt/royal-blue ambient & fog lights (`sat > 0.55`), which trigger `NORTH_STAR_PALETTE_SATURATION_DRIFT` and flatten warm lantern contrast. Use neutral ink-slate ambient/fog (`sat <= 0.25`) + Godot `Environment.adjustment_saturation` (`0.65–0.78`) so 10% warm vermilion/amber lanterns pop cleanly.
2. **Pale-Sprite ACES Bloom Headroom**: Never attach a high-energy (`> 0.8`) local `OmniLight3D` in front of a pale/white pixel `Sprite3D`/`AnimatedSprite3D` under ACES glow (`glow_hdr_threshold < 1.0`). Offset local rim lights behind the sprite (`z = -0.5`), cap local energy (`<= 0.65`), and keep `glow_hdr_threshold >= 1.05` so delicate pixel facial features never wash out to white.

## 3. 2.5D Diorama Camera-Ray & Parapet Clearance (`HD2D-CLEAR-01`)
Rooted in Scott Rogers (*Level Up!*) and *Framed Ink*:
1. **Parapet & Lantern Clearance**: Under tilted `-26°..-30°` HD-2D telephoto cameras, never spawn heroes or NPCs immediately behind 3D stone bridge parapets or foreground lantern posts. Place party formations in wide horizontal/diagonal staggered arcs on unobstructed plazas.
2. **Foreground Portal Framing**: Gate/portal pillars located near the camera-facing (`+Z`) edge of a diorama MUST span wider than the central camera corridor (`span_x >= 3.2m`, height `<= 2.3m`) so dark vertical posts never bisect the foreground focal plane.
3. **Annular Boss Break VFX**: High-impact shatter bursts (`36` crystal shards on `BREAK!` or Phase-2 Boss transformation) should launch from an annular ring (`radius >= 1.6m`) around the Boss rather than directly across the Boss's face, preserving silhouette readability at peak impact.
4. **HUD Pips Width Reserve**: Multi-column CJK + stat/BP HUD panels (`HP / SP / BP ●●●●●`) MUST reserve sufficient horizontal width (`>= 520px` at `1280×720`) so pip indicators never clip at the right border.

## 4. Live Multi-Phase Boss Transformation Pattern
Dual-form RPG bosses (`Phase 1` guise → `Phase 2` true form at `<= 50% HP`) execute deterministically by:
1. Live-swapping the `HD2DAnimatedActor` to the Phase-2 `SpriteFrames` resource (via `ResourceLoader.load`) with bottom-anchored pivot preserved (`0.0px` foot jump).
2. Flipping arena `OmniLight3D` braziers & fog mood atomically and firing an annular 36-shard burst + `AdaptiveBGM.set_mood("boss_p2")`.
3. Emitting a narrative bark signal (`phase2_transform_requested`) routed cleanly through `CinematicCutsceneUI` without HUD bleed.

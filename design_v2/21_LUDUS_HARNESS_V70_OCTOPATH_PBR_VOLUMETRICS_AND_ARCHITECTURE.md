# LUDUS-HARNESS `v7.0` — Octopath-Grade Pixel PBR Normals, Selective Rain Wetness, Curved-Eave Architecture & Volumetric Lighting

> **Zero-Hack Universal Upgrade** bridging the real visual gap between flat-box 3D-pixel prototypes and commercial Square Enix *Octopath Traveler* HD-2D fidelity across ALL Track-D projects.

## 1. Pixel-Art PBR Map Foundry (`HD2D-PBR-01`)
Flat 64×64 procedural grids with uniform `roughness = 0.98` look lifeless under 3D lights. `design_v2/foundry/hd2d_pbr_pixel_foundry.py` converts any seamless artist-painted pixel-art albedo tile into a matched 4-map PBR set (`256×256`, nearest-neighbor `Closest` filtering):
1. `<name>.png` — palette-quantized seamless pixel albedo with subtle baked crevice AO.
2. `<name>_normal.png` — wrap-aware Sobel tangent-space OpenGL normal map (`normal_strength = 2.2..3.0`) so warm 3D lanterns rake across every cobblestone bevel, mortar crack, wood grain, and curved roof tile.
3. `<name>_roughness.png` — selective wetness roughness map: dry stone/plaster stays tactile matte (`0.82..0.95`), while optional rain-puddle pockets (`--wetness 0.5..0.8`) drop to glossy mirror sheen (`0.16..0.30`), producing iconic Octopath golden lantern reflections on dark rainy streets.
4. `<name>_ao.png` — crevice ambient occlusion map accentuating dark masonry and tile joints.

## 2. Curved-Eave Multi-Part Architecture & Town Props (`HD2D-ARCH-01`)
`design_v2/foundry/blender_hd2d_asset_foundry.py` (`--use-existing-tex`) consumes external artist pixel PBR sets (`albedo + _normal + _roughness`) and replaces primitive boxes with authentic modular architecture:
- Swept upturned curved eaves (`飞檐翘角`) with ridge beams & corner finials inside detachable `Roof` nodes.
- Recessed glowing lattice windows with crisp wooden mullions (`窗棂`) and sculpted rounded silk lanterns (`红灯笼`) with tassels — zero glowing orange cubes.
- Rich environmental prop kits (`hd2d_market_stall.glb` with barrels/crates/jars, `hd2d_stone_lantern_prop.glb` carved hexagonal stone lanterns) + stepped foundations & foreground bokeh framing eliminating empty bottom-half pancake floors.

## 3. Volumetric Light Shafts, SSAO, Sparkling Water & Horizon Depth (`HD2D-ATMO-01`)
- **Volumetric Depth**: Enable Godot 4 `ssao_enabled = true` + `volumetric_fog_enabled = true` on Forward+ desktop, paired with cross-renderer additive `volumetric_light_beam.gdshader` light shafts (works identically on Metal 4.0 and WebGL2!).
- **Shadow-Casting Hero Lanterns**: Enable soft `shadow_enabled = true` on 2–3 primary focal lanterns so characters and market props cast warm directional shadows across normal-mapped cobblestones.
- **Octopath Sparkling Reflective Water**: Dual-layer pixel ripples + animated warm lantern specular glints + shoreline foam (`hd2d_water.gdshader`).
- **3-Layer Depth Composition**: Foreground bokeh framing (`z = +5.5..+7.5` curbs/stone lanterns/overhanging leaves) → Hero midground stage → Distant horizon panorama backdrop (`bg_night_horizon.png`) + drifting ground mist & raindrop ripples.

## 4. Octopath-Style Diegetic Battle UI (`HD2D-UI-01`)
- Top turn-order bar with framed mini character portraits (`38×38`).
- World-space projected enemy Shield Crest + colored Weakness Pills + HP bar anchored directly beneath the Boss silhouette.
- Grounded dark contact occlusion shadows beneath every `HD2DAnimatedActor`.

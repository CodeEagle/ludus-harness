# LUDUS-HARNESS v8.9 — Dynamic Day/Night Cycle, Real-Time Planar Puddle Reflections & Crystal-Clear Translucent Water (`HD2D-DAYNIGHT-WATER-REFLECTION-01`)

## 1. Theoretical & Optical Foundation (Book ↔ Harness ↔ Code Alignment)
1. **Dynamic Time-of-Day Architecture (James Gurney — *Color and Light*, Ch. "Time of Day" & "Light Sources")**:
   - Outdoor HD-2D worlds must never be frozen in one static lighting rig. Time of Day (`dawn`, `day`, `dusk`, `night`) owns the **solar/lunar elevation & azimuth shadow arc**, sky/horizon color grading, and **diegetic emissive switching** (street lanterns, window paper glow, and ground light pools turn OFF in daylight and ignite at dusk/night).
   - Weather (`rain`, `wind`, `storm`, `snow`, `clear`) composes **orthogonally** on top of Time of Day so players can experience daytime rain, sunset rain, dawn snow, or night thunderstorms.
2. **Real-Time Planar Reflections Without WebGL2 Feedback Loops (`PlanarReflectionViewport`)**:
   - Fake radial light blobs inside puddles do not read as true reflections (`倒影`). For any zero-roll HD-2D camera looking downward across horizontal mirror plane `y = P`, a right-handed reflection `Camera3D` inside a quarter-res `SubViewport` (`own_world_3d = false`, `world_3d = main_vp.world_3d`) placed at `(C.x, 2P - C.y, C.z)` looking at `(T.x, 2P - T.y, T.z)` projects exact pixel-aligned upside-down world & character reflections at `vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y)`.
   - **Strict Visual Layer Isolation**:
     - `layers = 1`: Above-water world geometry, sky backdrop, lanterns, and lit 2D character sprites.
     - `layers = 2`: Planar-reflection consumers (puddles, water surface), x-ray occlusion silhouettes, and precipitation particles.
     - `layers = 4`: Submerged underwater geometry (riverbed, cobbles, aquatic weeds, fish).
     - Reflection camera sets `cull_mask = 1` — guaranteeing **zero WebGL2 framebuffer feedback loops** and clean reflections free of underwater or x-ray artifacts.
3. **Crystal-Clear Translucent River Water (Beer-Lambert Depth Absorption + Underwater Caustics)**:
   - Opaque `ALPHA = 1.0` dark planes read as muddy oil paint. Translucent water (`hd2d_water.gdshader`, `ALPHA = 0.22` shallow banks → `0.54` deep center) layered over a sculpted Layer-4 stone riverbed with animated dual-octave Voronoi/wave caustics (`hd2d_riverbed_caustics.gdshader`), submerged cobbles, swaying aquatic weeds, and swimming aquatic life creates unmistakable crystal-clear depth.

## 2. Automated Verification Gate (`HD2D-DAYNIGHT-WATER-REFLECTION-01`)
`design_v2/verifiers/hd2d_godot_gate.py` audits outdoor HD-2D projects and flags:
- `HD2D_DAY_NIGHT_CYCLE_MISSING`: dynamic weather controller lacks `cycle_time_of_day` / `set_time_of_day` time-of-day cycling.
- `HD2D_PUDDLE_PLANAR_REFLECTION_MISSING`: ground puddle system lacks real-time planar reflection (`planar_refl_tex` + `SubViewport`).
- `HD2D_WATER_OPAQUE_MURKY`: `hd2d_water.gdshader` fails to write translucent `ALPHA` or lacks a submerged caustic riverbed shader (`hd2d_riverbed_caustics.gdshader`).

## 3. v8.10 Daylight Anti-Smog & Stationary Roof Occlusion Axioms (`HD2D-ROOF-NO-SCALE-POP-01`)
1. **Eliminating Daytime Smog / Milky Washout (James Gurney — *Color and Light*, "Outdoor Chiaroscuro" & "Atmospheric Perspective")**:
   - **Sky Backdrop Must Disable Fog (`fog_disabled`)**: Distant sky/mountain backdrop shaders (`hd2d_horizon_sky.gdshader`) MUST declare `render_mode unshaded, depth_draw_opaque, cull_back, fog_disabled;` so `WorldEnvironment` exponential fog never turns the distant sky quad into a flat grey smog wall.
   - **Cool Shadow Floor & Controlled Ambient Energy**: Daytime ambient fill must remain cool-toned and disciplined (`ambient_light_energy` in `0.42–0.58`, cool sky-blue `ambient_light_color`) paired with crisp warm key sunlight (`1.40–1.60`) and minimal clear-day fog (`fog_density <= 0.0005`), rather than uniform bright grey ambient (`~1.0+`) that lifts dark tiles, foliage, and cast shadows into hazy mid-grey.
   - **Per-Phase HDR Bloom & Contrast Grading**: Nighttime HDR bloom settings (`glow_bloom ~0.22`, `glow_hdr_threshold ~1.02`) must automatically tighten during daytime (`glow_bloom <= 0.05`, `glow_hdr_threshold >= 1.28`, `adjustment_contrast ~1.12`, `adjustment_saturation ~1.14`) so sunlit plaster/stone never blooms into milky glare.
   - **Suppress Daytime Additive Smog Curtains & 2D Lens Washes**: Giant additive volumetric light-shaft quads, screen-space `sun_warmth_amount` full-rect haze washes, and oversized river-mist bokeh emitters must attenuate or hide during clear daytime (`daylight_factor >= 0.85`).
2. **Stationary Architectural Roofs (`HD2D-ROOF-NO-SCALE-POP-01`)**:
   - **Never Scale-Shrink Building Roofs**: Tweening a 3D roof node's `scale` down to `0.01` and back to `1.0` when the player walks near a building porch produces a jarring cartoon balloon-pop artifact (`屋顶隐藏和出现的动画出戏`).
   - Exterior non-enterable buildings MUST keep their roofs 100% stationary; when foreground roofs or stalls occlude characters, rely on the WebGL2-safe 2-pass occluded silhouette rim (`hd2d_occluded_silhouette.gdshader`), or use a smooth spatial alpha/dither cutout shader only for genuinely enterable interiors.
   - `hd2d_godot_gate.py` enforces **`HD2D_ROOF_SCALE_SHRINK_BANNED`** as a hard error in `--strict` / `--commercial` mode whenever a `.gd` script tweens any roof node's `scale` property.

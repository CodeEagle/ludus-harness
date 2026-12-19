# LUDUS-HARNESS v8.8 — Physically Grounded HD-2D Weather, World-Surface Puddles & Character Interaction (`HD2D-WEATHER-INTERACTION-01`)

## 1. Theoretical & Optical Foundation (Book ↔ Harness ↔ Code Alignment)
Weather that exists only as camera-space particles detached from ground materials and character silhouettes reads as a flat screen-sticker overlay. LUDUS-HARNESS v8.8 enforces **three-way physical coupling** between **Sky/Atmosphere ↔ Ground Surfaces ↔ 2D Pixel Actors**, grounded in:

- **James Gurney — *Color and Light* (Ch. "Wet Surfaces", "Specular Reflections", "Snow & Atmosphere")**:
  - Porous stone and woven textiles darken significantly when wet (`albedo * 0.56–0.70`) with slightly higher chroma saturation because water fills surface micro-pits and reduces diffuse scatter.
  - Standing rain puddles behave as **planar horizontal mirrors**: deep dark sky-slate contrast against matte cobblestone, low roughness (`ROUGHNESS = 0.06`), high Fresnel specular, and **distorted inverted reflection lobes of nearby warm point lights (2700K lanterns/windows)**.
  - Snow accumulation must preserve underlying stone/tile micro-relief and warm light-source melt pockets rather than painting a flat opaque chalk wash over every upward surface.
- **Steve Swink — *Game Feel* (Environmental & Kinesthetic Feedback Coupling)**:
  - Every player footstep in rain, standing water, or snow must trigger synchronized **visual, physical, and acoustic response**: expanding concentric water-ripple waves in puddles, upward splash droplet crowns + hem/boot soaking, fading indented snow footprint decals + snow powder kicks, and surface-switched audio (`"water"`, `"wet_stone"`, `"snow"` crunch).
- **HD-2D Miniature Diorama Scale Discipline (Particle Craft)**:
  - Precipitation scale must match miniature diorama human proportions (a `0.30m`-wide character head must NEVER share the frame with `0.36m` asterisk snowflakes or `0.62m` chalk wind stripes).
  - Rain streaks stay razor-slender (`0.016–0.028m` width, `14–24 m/s`, tilted via `slant_rad`).
  - Snow uses delicate soft-faceted grains (`0.045–0.072m` + subtle `0.115m` foreground bokeh at `alpha <= 0.35`).
  - Wind is carried 90% by world motion (trees, reeds, banners, lanterns, dual-tone tumbling leaf flocks, character posture lean) and 10% by gossamer translucent filaments (`alpha <= 0.20`).
  - Storm sky lightning renders via a **procedural fractal SDF plasma shader** (`hd2d_lightning_bolt.gdshader`) — never wide mitered polygon ribbons.

## 2. Universal WebGL2-Safe Runtime Kits & Shaders (`design_v2/runtime/godot/` & `design_v2/runtime/godot/shaders/`)
1. **`hd2d_rain_puddle.gdshader`**: Organic FBM cobblestone-depression puddle shader with damp soaked-stone fringe, dark mirror depth, directional warm light reflection lobe, concentric raindrop impact rings strictly inside liquid water, interactive `actor_ripple` footstep wave, gradual post-rain evaporation, and winter `freeze_amount` ice transition.
2. **`hd2d_actor_weather.gdshader`**: Shaded `BILLBOARD_FIXED_Y` pixel actor shader locked pixel-for-pixel at `render_priority = 2` with `hd2d_occluded_silhouette.gdshader` (`render_priority = 1`) via shared `lean_rad`:
   - Top-down rain soaking (`wetness`) + bottom-up boot/hem splash soaking (`puddle_splash_wet`) with skin-tone preservation.
   - Upward-facing pixel ledge wet sheen + storm lightning rim flash + low wet `ROUGHNESS`/`SPECULAR` catching nearby lanterns.
   - Crisp pixel-stepped `snow_frost` accumulation on hat brims, hair crowns, and shoulders.
3. **`hd2d_lightning_bolt.gdshader`**: Procedural fractal FBM sky plasma lightning + 3 forked branches with top-to-bottom strike propagation.
4. **`hd2d_weather_controller.gd`**: Universal controller exposing:
   - `add_puddle_zone(world_pos, size_xz, nearest_lantern_pos)`
   - `add_roof_shelter_box(aabb)` & `is_position_sheltered(world_pos)`
   - `is_position_in_puddle(world_pos)`
   - `notify_actor_footstep(world_pos, move_dir_xz)` (puddle ripple + pooled `spawn_snow_footprint` + acoustic surface override)

## 3. Automated Verification Gate (`HD2D-WEATHER-INTERACTION-01`)
`design_v2/verifiers/hd2d_godot_gate.py` audits any project combining `HD2DWeatherController` with animated 3D sprite actors and flags `HD2D_WEATHER_WORLD_CHAR_UNCOUPLED` if either ground-water puddle coupling (`hd2d_rain_puddle.gdshader` / `add_puddle_zone`) or character weather/shelter coupling (`hd2d_actor_weather.gdshader` + `is_position_sheltered`) is missing.

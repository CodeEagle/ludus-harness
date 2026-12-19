# LUDUS-HARNESS v8.5 — Dynamic Multi-State Weather System & Diorama Micro-Detail Craft (`HD2D-WEATHER-SYS-01`)

> Universal engineering patterns for living HD-2D weather (Wind, Rain, Thunderstorm & Forked Lightning, Dual-Depth Snowfall, Clear Dawn) and lived-in diorama storytelling micro-detail. Strictly zero game-specific coupling (`AGENTS.md`).

---

## 1. Universal Dynamic Weather Architecture (`HD2D-WEATHER-SYS-01`)

Mount `design_v2/runtime/godot/hd2d_weather_controller.gd` (`HD2DWeatherController`) on every outdoor exploration scene so weather is a **unified coupled simulation** rather than disconnected static emitters:

1. **Five Cohesive States (`rain`, `wind`, `storm`, `snow`, `clear`)**:
   - **`rain`**: 3-depth parallax SDF rain (far mist curtain, mid slanted world streaks, near bright close-lens streaks) + warm-backlit roof-eave drip curtains + wet ground splash crowns + world-surface wetness darkening & puddle sheen (`hd2d_weather_surface.gdshader` `next_pass`).
   - **`wind`**: Calligraphic S-curved dual-filament flowing wind-gust ribbons (`hd2d_wind_ribbon.gdshader`) + gust-wave surging tumbling foliage + amplified banner/lantern/reed/bamboo wind sway.
   - **`storm`**: Torrential diagonal 3-depth rain + wind ribbons + **rolling sheet-lit storm cloud bank** (`hd2d_storm_cloud.gdshader`) + **dual-layer plasma forked 3D sky lightning bolt** (blinding core + wide additive electric halo) + double-strobe directional flash + momentary lantern contrast dip + wet roof lightning specular glaze + speed-of-sound delayed (`0.24s`) procedural rolling thunderclap WAV.
   - **`snow`**: 3-depth parallax snowfall (far spindrift, mid flakes, near large soft bokeh orbs) + **real-time world-surface snow accumulation** (`hd2d_weather_surface.gdshader` piling organic noise-masked blue-white snow onto upward-facing roofs, bridge steps, lantern caps, and curbs with cool-indigo underside thickness rims!) + crystalline corner frost vignette (`hd2d_weather_lens.gdshader`).
   - **`clear`**: Warm sunlit golden bloom corner lens + drifting golden pollen/dust motes + cleanly melted dry stone surfaces + calm reflective water.
2. **Real-Time Scene & Shader Coupling**:
   - Feed live `speed`, `rain_rings`, `lightning_flash`, and `snow_tint` uniforms directly into the reflective water shader so lightning strobes illuminate ripples and snow calms the river surface.
   - Drive hanging cloth banners, bridge lanterns, canal reeds, bamboo stalks, and moored boats from `weather.get_wind_sway(clock, freq, phase)`.
   - Expose clean player-accessible weather cycling (`[V]` key + Pause Menu button) alongside story-act defaults so players and QA can experience every weather state seamlessly on both desktop and mobile.
3. **WebGL2-Safe Audio & Mobile Performance**:
   - Pre-bake looping rain/wind/snow ambience and rolling thunderclaps ONCE into `AudioStreamWAV` (0.00ms/frame steady WASM audio cost — never use `AudioStreamGenerator` per-frame loops).
   - Scale particle counts automatically on mobile (`~55–60%` of desktop) to sustain smooth frame pacing.

---

## 2. Diorama Architectural & Environmental Micro-Detail Checklist

Elevate outdoor scenes from "blocked-out 3D assets" to handcrafted *Octopath Traveler II*-grade dioramas:
- **Bridge Craft**: Lacquered corner posts with metallic brass finials, hanging wind-swaying lanterns, underside arch shadows on water.
- **Building & Stall Storytelling**: Gilded carved doorway plaque, stacked ceramic jars/crates, charcoal brazier + kettle + rising SDF steam wisps, swaying cloth awning banner, warm additive ground light-pool decals beneath every lantern and window.
- **Waterfront Life**: Wooden mooring wharf/dock pilings, gently bobbing moored riverboat with glowing bow lantern, swaying shoreline reed clusters along wet stone banks.
- **Horizon Frustum Alignment**: Position horizon mountain/sky panoramas inside the telephoto camera frustum (`y ≈ 3.0, z ≈ -16.8`), paired with moon glow, distant bokeh lantern pinpoints, and low drifting water mist.

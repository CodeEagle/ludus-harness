# LUDUS-HARNESS v8.5 — Dynamic Multi-State Weather System & Diorama Micro-Detail Craft (`HD2D-WEATHER-SYS-01`)

> Universal engineering patterns for living HD-2D weather (Wind, Rain, Thunderstorm & Forked Lightning, Dual-Depth Snowfall, Clear Dawn) and lived-in diorama storytelling micro-detail. Strictly zero game-specific coupling (`AGENTS.md`).

---

## 1. Universal Dynamic Weather Architecture (`HD2D-WEATHER-SYS-01`)

Mount `design_v2/templates/hd2d_weather_controller.gd` (`HD2DWeatherController`) on every outdoor exploration scene so weather is a **unified coupled simulation** rather than disconnected static emitters:

1. **Five Cohesive States (`rain`, `wind`, `storm`, `snow`, `clear`)**:
   - **`rain`**: Wind-slanted SDF precipitation streaks + wet ground splash ripples + moderate wind sway.
   - **`wind`**: Sweeping translucent SDF air-gust ribbons + dense swirling foliage + high banner/lantern/reed sway amplitude.
   - **`storm`**: Heavy diagonal torrential rain + wind ribbons + **procedural 3D forked sky lightning bolts** (`SurfaceTool` branched emissive ribbon high on the horizon) + **double-strobe `DirectionalLight3D` flash** + subtle screen-wide sky-flash pulse + camera micro-rumble + **speed-of-sound delayed (`0.20s`) procedural rolling thunderclap WAV**!
   - **`snow`**: Dual-depth snowfall (far fine flurries + near puffy bokeh flakes with lateral wind drift) + frosty silver-blue environment lighting & water tint.
   - **`clear`**: Warm sunlit/moon-clear atmosphere + drifting golden dust motes + calm reflective water.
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

# LUDUS-HARNESS v8.0 — Book-Grounded HD-2D Particle & Hurt-Impact VFX Craft (`HD2D-PARTICLE-CRAFT-01`)

> Triangulated from **Steve Swink (*Game Feel*)**, **Richard Williams (*The Animator's Survival Kit*)**, **Frank Thomas & Ollie Johnston (*The Illusion of Life*)**, **James Gurney (*Color and Light*)**, and **Bruce Block (*The Visual Story*)**.
> Strictly universal per `AGENTS.md` Law 1 — zero game-specific names, skills, or coordinates.

---

## 1. Why Programmer Particles Fail (And What the Books Mandate)
Raw `BoxMesh` cubes or unshaded flat `QuadMesh` squares spraying uniformly in 360° destroy HD-2D craft:
1. **No Figure-Ground Contrast (*Gurney / Block*)**: Pure additive bright dots vanish into sunlit stone or wash out to white fog.
2. **Floaty Linear Motion (*Williams / Swink*)**: Constant velocity particles feel like a screensaver instead of kinetic impact.
3. **Uniform Clone Silhouettes (*Thomas & Johnston*)**: Identical-sized squares read as raw debug geometry rather than organic sparks, ink, smoke, or bokeh.

---

## 2. Constitutional Laws (`HD2D-PARTICLE-CRAFT-01`)

### Law 1 — Ban Raw Unshaded Cube/Square Particles
- **Ambient Motes / Embers / Spirit Fireflies**: NEVER spawn raw `BoxMesh` or untextured solid `QuadMesh` squares. Use `design_v2/runtime/godot/shaders/hd2d_vfx_particle.gdshader` (`shape_mode = 0` radial bokeh orb) + `scale_amount_min..max` `>= 2.5:1` ratio + 4-stop alpha fade-in/out `color_ramp` (`0 -> peak -> 0`).

### Law 2 — The 4-Layer Hurt / Hit Impact Stack (*Swink + Gurney + Williams*)
Every combat hit, hurt reaction, or shield-break MUST compose **4 distinct temporal & depth layers** (shipped ready-to-use in `design_v2/runtime/godot/hd2d_particle_vfx_kit.gd` `HD2DParticleVFXKit.spawn_hurt_impact()`):
1. **Layer 1 — Contact Starburst Cross (`0..190ms`)**: Two counter-rotated 4-point pixel SDF starburst crosses (`shape_mode = 1`) punching `0.25 -> 1.25 -> 0.0` + transient `OmniLight3D` ground illumination flash (`<= 220ms`).
2. **Layer 2 — Dark Ink / Smoke Contrast Backing (`0..550ms`, alpha-blended)**: 5–8 expanding dark charcoal/crimson wisps (`shape_mode = 3`) placed slightly behind the impact plane so hot additive sparks POP with razor contrast on BOTH bright daylight plazas and dark caverns.
3. **Layer 3 — Directional Ballistic Velocity-Stretched Sparks (`0..440ms`, exponential drag)**: 14–26 tapered needle sparks (`shape_mode = 2`) firing in a directional recoil cone (`±34°`) along the attack vector, decelerating exponentially (`v *= exp(-6.4 * dt)` — **70% of travel in first 25% of life!**), using a **3:1 Hero / Mid / Micro size ratio** and a **3-stop blackbody temperature color ramp** (`White-Hot -> Vivid Elemental Hue -> Dark Cooling Ember`).
4. **Layer 4 — Ground-Bouncing Shards / Embers / Crimson Droplets (`0..820ms`)**: Secondary-arc heavier fragments/droplets arcing under gravity and bouncing off the arena floor (`y = 0.05`, restitution `~0.46`) before fading cleanly out.

### Law 3 — Struck-Target Hurt Recoil & Squash-Stretch
- Pair every hurt particle burst with `HD2DParticleVFXKit.apply_hurt_recoil(target, hit_dir)`:
  - 1-frame hot white/crimson `modulate` hurt flash decaying in `180ms`,
  - Directional knockback displacement (`~0.35..0.50m`) with `TRANS_EXPO` snap-out + `TRANS_BACK` recovery,
  - Volume-preserving impact squash (`1.16×` wide, `0.86×` tall) springing back via `TRANS_ELASTIC`.

---

## 3. Automated Gate Enforcement (`hd2d_godot_gate.py`)
`HD2D-PARTICLE-CRAFT-01` automatically verifies:
- `has_sdf_particle_shader`: project ships `hd2d_vfx_particle.gdshader` (or radial SDF particle shader) rather than raw flat squares.
- `has_layered_hurt_particles`: combat VFX implements multi-layer hurt impacts (`spawn_hurt_impact`, `apply_hurt_recoil`, starburst/smoke contrast backing, exponential drag / blackbody ramp).
- `raw_cube_ambient_particles`: warns if ambient ember/mote emitters use raw `BoxMesh` without a particle shader or soft radial alpha texture.


## 5. Live WebGL2 Visual-Verification Refinement Lessons (v8.0)

1. **Smooth Analytical SDF > Coarse UV Quantization on Large VFX Quads**: Quantizing a `1.5m–2.2m` starburst or smoke quad to `18–22` UV steps creates giant `12×12px` mosaic "censor blocks" across character faces. Keep pixel-art crispness on the sprites themselves while rendering optical particles (starburst rays, bokeh orbs, smoke wisps, velocity needles) with smooth analytical SDF gradients (`ray_width <= 0.095`, cubic radial bokeh falloff).
2. **Offset & Restrained Smoke Contrast Backing**: Keep dark ink/smoke backing opacity restrained (`alpha 0.42–0.48`) and offset slightly behind (`z - 0.22`) along the hit recoil vector (`+hit_dir * 0.28`) so bright sparks pop with crisp figure-ground contrast without obscuring the struck actor's face.

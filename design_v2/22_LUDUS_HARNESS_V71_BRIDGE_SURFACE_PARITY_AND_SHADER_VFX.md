# LUDUS-HARNESS v7.1 — Universal HD-2D Bridge/Ramp Surface Parity & Shader-Driven Combat VFX

> Universal Track-D HD-2D engineering rules (`ZERO` game-specific hacks; applies to every 3D-diorama + 2D-sprite RPG/action project).

---

## 1. `HD2D-TRAVERSAL-01` — Exact 3D Bridge/Ramp Surface Parity & Recessed Water Geometry

### Root Cause Diagnosed in Production
When a 3D arched bridge `.glb` (generated in Blender or a DCC tool) is placed over a waterway in a 2.5D/HD-2D world, two severe traversal bugs routinely appear unless enforced by contract:
1. **Deck Height Desync & False Behind-Wall Occlusion**: If the Blender deck rises `0.60–0.90m` at the arch crest while runtime movement clamps `y` to `0.0` (or uses an approximate mismatched span/rise), 2D sprite feet sink `40–65cm` through solid stone and trigger behind-wall silhouette shaders *while standing on top of the bridge*.
2. **Covered Invisible Canal & Sideways Rail Clipping**: If a single flat ground plane at `y = 0.0` covers the waterway plane at `y = -0.05`, the water becomes invisible and the canal collider reads as an inexplicable invisible wall; without side-parapet containment, actors clip sideways through bridge stone railings.

### Universal Contract (Superseded by Physics-First `-col` Colliders in `v7.2` Doc 23)
1. **Single Source of Truth Between DCC Geometry & Runtime Traversal**:
   - **Preferred (`v7.2`, `HD2D-ENV-BOUNDARY-01`)**: Export true `-col` / `-colonly` deck, ramp, and parapet collision meshes directly inside every bridge/ramp `.glb` from the DCC foundry (`blender_hd2d_asset_foundry.py`), and move every actor via Godot `CharacterBody3D.move_and_slide()` with `floor_snap_length >= 0.30` and `floor_max_angle >= 38°`. Runtime height comes directly from physical floor contact (`0.00m` desync for any asset shape or scale — zero per-asset magic constants!).
   - **Fallback (Analytic Surface Sampler when physics colliders are not yet active)**: If a lightweight prototype samples an analytic arch curve $y_{\text{deck}}(d, S) = (B + R \cdot \cos^2(\frac{\pi |d|}{2 H S})) \cdot S$, parameters $(H, B, R)$ MUST be read from asset metadata or shared config — never hardcoded per-asset constants inside a universal harness contract — and every actor (leader, followers, escorts) MUST query the identical surface source.
2. **Physically Recessed Canal / Trench Geometry**:
   - Split terrain into explicit bank meshes flanking a genuinely open trench where the water shader surface sits visibly below stone embankment retaining walls — never hide water underneath a continuous `y = 0.0` floor plane.
3. **Physical Parapet & Embankment Colliders (No Invisible Clamps)**:
   - Bridge side parapets and canal embankment guardrails MUST be real visible 3D barriers coupled 1:1 with `StaticBody3D` / `-col` colliders so actors slide naturally along stone rails and can never walk sideways through railings or hit unexplained invisible air walls.

---

## 2. `HD2D-VFX-SHADER-01` — Shader-Driven Calligraphic Combat VFX (Banning Primitive Block Slop)

### Root Cause Diagnosed in Production
Untextured `BoxMesh` cubes, raw flat unshaded yellow ribbons, and oversized pastel `PrismMesh` triangles read immediately as prototype developer placeholders next to high-craft pixel characters and PBR environments — directly violating *Action Game VFX* (impact frame / flash / calligraphic sweep / material decay) and *Octopath Traveler* combat spectacle standards.

### Universal Contract
1. **Custom Spatial VFX Shaders (`.gdshader`)**:
   - **Calligraphic Blade Arc (`vfx_slash_arc.gdshader`)**: UV-mapped swept crescent with animated `progress` wipe, blazing white-gold core, elemental colored trailing edge, tapering tail decay, and crisp additive glow (compatible with both Forward+ Metal/Vulkan and Compatibility WebGL2).
   - **Radial Shockwave & Elemental Seal Ring (`vfx_impact_ring.gdshader`)**: Expanding crisp outer ring, inner energy wash, and optional geometric/ritual notches for heavy skills and Shield Break detonations.
2. **Multi-Layer Silhouette Discipline per Hit**:
   - **Layer 1 (Frame 0–3)**: High-contrast additive 4-point impact starburst cross + radial shockwave ring (`vfx_impact_ring.gdshader`).
   - **Layer 2 (Sweep)**: Shader-driven calligraphic slash crescent or jagged branching 3D lightning bolt / spiraling elemental talismans — never flat untextured solid ribbons.
   - **Layer 3 (Debris)**: Velocity-aligned thin needle sparks (oriented along velocity vector with aerodynamic drag + gravity) and sleek faceted diamond shards for Shield Break — never spinning giant cubes.

---

## 3. Automated Gate Signals (`hd2d_godot_gate.py`)
- `has_bridge_surface_parity`: Verifies shared bridge/ramp surface height sampling (`sample_bridge_surface_y` / `bridge_surface_y`) in Godot traversal scripts.
- `has_shader_combat_vfx`: Verifies dedicated combat VFX `.gdshader` files (e.g., slash arc / impact ring / lightning / shockwave shaders) alongside 3D combat VFX emitters.

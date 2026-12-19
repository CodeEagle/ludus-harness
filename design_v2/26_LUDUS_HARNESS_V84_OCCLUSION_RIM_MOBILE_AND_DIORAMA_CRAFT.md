# LUDUS-HARNESS v8.4 — WebGL2 Occluded Character Rim Highlight, True Mobile Responsive Craft & Diorama Polish (`HD2D-OCCLUSION-RIM-01` / `HD2D-MOBILE-RESPONSIVE-01`)

> Universal engineering patterns distilled from live desktop + mobile Portrait (`390×844`) & Landscape (`844×390`) audits and Octopath-grade visual critiques. Strictly zero game-specific coupling (`AGENTS.md`).

---

## 1. WebGL2-Safe 2-Pass Occluded Character Silhouette Rim Highlight (`HD2D-OCCLUSION-RIM-01`)

Never rely on Forward+-only depth-texture X-ray shaders that silently fail on WebGL2 / mobile GPUs. Use a **2-pass `render_priority` transparent-queue architecture** (plus a `SHADOWS_ONLY` twin):

1. **Opaque Pass (`ActorShadowCaster3D`)**: `ALPHA_CUT_DISCARD` + `SHADOW_CASTING_SETTING_SHADOWS_ONLY` so the character still casts crisp real-time directional shadows without writing camera depth ahead of Pass 1.
2. **Pass 1 (`OccludedSilhouetteSprite3D`, `render_priority = 1`)**: Uses `design_v2/runtime/godot/shaders/hd2d_occluded_silhouette.gdshader` (`render_mode unshaded, depth_test_disabled, depth_draw_never, blend_mix`). Discards outside `a < 0.35`, samples 8 neighbors clamped strictly within the current `AtlasTexture` `uv_bounds`, and renders a glowing `2px` inner rim contour + subtle translucent fill.
3. **Pass 2 (`ActorSprite3D`, `render_priority = 2`, transparent queue `ALPHA_CUT_DISABLED`, normal depth test ENABLED)**:
   - Unoccluded pixels pass depth test and completely overwrite Pass 1 (`alpha = 1.0`) → zero unwanted glow halo in the open.
   - Occluded pixels behind roofs, market stalls, stone lanterns, trees, or pillars fail depth test in Pass 2 → Pass 1's luminous rim contour shines cleanly through the obstacle (including partial half-body occlusion!).

---

## 2. True Portrait & Landscape Mobile Responsive UI + Camera Framing (`HD2D-MOBILE-RESPONSIVE-01`)

1. **Dynamic Viewport Clamping (`size_changed`)**:
   - NEVER leave fixed desktop pixel widths (`offset_right = 456`, `offset_left = -380`) unclamped on narrow portrait phones (`~584px` logical width under `stretch/aspect="expand"`). Every HUD card, toast, prompt pill, dialogue panel, pause/prologue modal, and battle command deck MUST hook `get_viewport().size_changed` and clamp to `min(target_w, vp_w - 28)`.
   - Hide redundant desktop top-right menu buttons and keyboard hints (`WASD` / `[ESC]`) whenever touch controls are active so top HUD cards NEVER overlap top-right buttons.
2. **Clean 2-Button Commercial Touch Ergonomics**:
   - Limit the bottom-right touch cluster to **2 primary ergonomic actions** (`Interact` + `Menu/Save`) — NEVER ship prototype quick-jump cheat buttons (`Road` / `Boss`) in the touch overlay.
   - Auto-hide virtual thumbstick & touch buttons while dialogue panels are open (`set_dialogue_open(true)`).
3. **Portrait Camera Framing**:
   - When `vp_w < vp_h`, pull telephoto camera distance back (`~1.30–1.42×`), widen FOV gently (`+6°–7.5°`), and shift camera focus directly onto the Hero (`lerp(..., 0.14)` instead of `0.52` toward stage center) so the player is never clipped off the left/right screen edge.

---

## 3. High-Craft HD-2D Water, Wet-Stone Atmosphere, Props & Refined Tilt-Shift Bokeh

1. **Smooth Reflective Water (No Coarse UV Pixel Blocks)**:
   - Never quantize water reflections with coarse `floor(UV * 96.0) / 96.0` blocks across long canal planes. Use world-proportional multi-octave smooth ripples, animated expanding raindrop rings, shoreline bank AO + foam, bridge underside contact shadows, and vertical-stretched rippling lantern reflection columns.
2. **Wet-Stone Lighting & Foreground Storytelling Density**:
   - Keep PBR normal & roughness maps active on desktop WebGL2 so warm 2700K lanterns rake across cobblestone mortar seams against cool indigo ambient shadows (`roughness ~0.40`, `specular ~0.55` in rain).
   - Dress foreground stalls/docks with lived-in micro-props (glowing brazier + kettle + SDF steam wisps, swaying hanging cloth banner, stacked bowls/stools, gently bobbing moored riverboat with bow lantern).
   - Position horizon panoramas within the telephoto camera frustum + add moon glow, distant bokeh lantern pinpoints, and low water-level mist ribbons so the upper frame never drops into an empty dark void.
3. **Refined Focal-Band Tilt-Shift Bokeh**:
   - Keep `top_blur_end <= 0.24`, `bottom_blur_start >= 0.80`, and cap blur radius (`<= 11.5px`) so foreground bridges and water stay razor-crisp while only far eaves/edges bloom into golden optical bokeh discs.

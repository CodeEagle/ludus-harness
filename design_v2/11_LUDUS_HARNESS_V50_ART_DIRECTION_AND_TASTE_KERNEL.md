# LUDUS-HARNESS v5.0 — Art Direction Kernel, Single-Medium Purity & Taste Verification Constitution
## (`11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md`)

> **Why `v5.0` Exists**:
> In `v4.x`, automated CV proxies (`CV_TASTE: 9.0/10`) repeatedly passed screens that human players instantly rejected as *"cheap AI sticker collages"*. Post-mortem analysis uncovered 5 structural flaws inside the Harness itself:
> 1. Forcing isolated AI sprite stickers on top of blank backgrounds while letting `Canvas2D` draw crude vector roads/pads/buildings (`FRANKEN_VECTOR_OVERLAY`), while forbidding pure stylized 2.5D/geometric/pixel art (`ART-V3-02` over-ban);
> 2. Missing a **Step-0 North-Star Style Frame** (complete mock in-game key-frame approved before generating individual assets);
> 3. Hardcoding dark-navy + thin gold/cyan border + `clip-path` CSS panel templates directly inside `anti_slop_taste_constitution.json` (`AI_BOX_HUD_SLOP`);
> 4. Goodharting high-contrast/high-edge CV histograms that reward rainbow clutter and punish quiet negative space and palette restraint;
> 5. Letting `local_cv_taste_rubric` silently stamp `PASS` when real multimodal visual review was skipped.

---

## 1. The 5 Pillars of `LUDUS-HARNESS v5.0` Art Taste

### Pillar 1 — North-Star Visual Target First (`NORTH_STAR_STYLE_FRAME_LOCK`)
- Before generating any spritesheet or writing a single line of renderer code, Wave-2A MUST generate and visually verify **ONE complete mock in-game screenshot** (`audit/north_star_style_frame.png`) showing the exact camera angle, lighting/shadow direction, 60-30-10 color restraint, quiet negative space, entity scale, and ultra-minimal HUD.
- Every subsequent environment map, character/tower/enemy sprite, and VFX sheet MUST derive its color temperature, line weight, and material finish directly from that locked Style Frame.

### Pillar 2 — Single-Medium Purity Law (3 Honest Tracks, Zero Franken-Collages)
Every game MUST commit to **EXACTLY ONE** visual medium track in `ART_BIBLE.json` (`visual_medium_track`):
1. **`layout_guided_painted`** (*Kingdom Rush / Ori / Hollow Knight / Hades*):
   - Use `foundry/layout_guided_map_foundry.py` to convert `SPACE_TIME_LOCK.json` waypoints/pads/rooms into a structural layout blueprint, then paint the **ENTIRE playable terrain (roads, bridges, ground clearings, gates, foliage, shadows)** as ONE seamless hand-painted artwork.
   - **STRICTLY FORBIDDEN**: Drawing gameplay roads, build-pad ovals, or buildings with `Canvas2D` `ctx.stroke()` / `ctx.fillRect()` / `ctx.ellipse()` over a painted raster backdrop!
   - Dynamic entities MUST share the map's ambient light tint, unified line weight, and **unified directional ground cast shadows** (`sun_shadow_angle_deg`).
2. **`pure_stylized_25d_procedural`** (*Thronefall / Bad North / Monument Valley / Mini Motorways / Dorfromantik*):
   - Zero AI raster sticker pasting! 100% unified stylized 2.5D / WebGL / crisp geometric diorama with real directional sunlight, long soft cast shadows, curated 4–5 swatch editorial palette, atmospheric mist/water shaders, and generous quiet negative space.
   - Explicitly permitted by `ART-V3-02` when `visual_medium_track == "pure_stylized_25d_procedural"` (no forced AI sticker laundry!).
3. **`integer_grid_pixel`** (*Into the Breach / Celeste / Sea of Stars*):
   - Strict 1:1 integer pixel grid (`imageSmoothingEnabled = false`) across terrain, sprites, VFX, cast shadows, and pixel typography — zero mixed smooth vector gradients or blurry Gaussian glow overlays.

### Pillar 3 — Editorial Palette Restraint & Negative Space (`60-30-10` Rule)
- **60% Dominant Quiet Ground**: Low-chroma, restful negative space (`>= 35%` visually calm area so the player's eye breathes).
- **30% Structural Architecture & Secondary Mood**: Cohesive mid-value landmarks, paths, and architecture sharing the ground's lighting temperature.
- **10% Intentional Focal Accents**: Strictly 1–2 curated focal hues for player/interactive units and enemy threats. **FORBID 7+ competing saturated rainbow hues on screen simultaneously.**
- **Camera Pitch Honesty**: Top-down tactical genres (`tower_defense`, `shmup_survivors`, isometric tactics) MUST lock `camera_pitch_deg >= 50` (full playable ground/water diorama, **0% distant horizon sky strip** so units never float in midair over mountains).

### Pillar 4 — Zero-Box Minimalist Diegetic HUD (`hud_area_budget_pct <= 6%`)
- **BANNED**: The old `v4.3` dark-navy/black rectangular CSS cards with `1.5px` gold/cyan borders and chamfered `clip-path` polygons (`AI_BOX_HUD_SLOP`).
- Replace with **frameless floating iconography + crisp typography with soft natural drop shadow**, or genuinely organic minimal accents occupying **`<= 6%` of viewport area**, letting `>= 92%` of the frame live as pure cohesive game art.

### Pillar 5 — Honest Visual Verification (`NO_CV_FAKE_TASTE_PASS`)
- Deterministic CV checks (`ART-V2-01`, `ART-V3-02`, `CRAFT-V46-01`, `TASTE-V50-01`) catch **hard engineering & structural defects** (black seams, magenta fringe, vector-tape roads over painted maps, dark-box HUD slop, visual-physics desync).
- **CV heuristics NEVER grant a final Taste Pass on their own.** Without real multimodal VLM / Carbon inspection (`--enable-vlm-critic` or `audit/carbon_blind_review.json`), the taste verdict explicitly reports `visual_taste_status: "UNVERIFIED_CV_ONLY"` instead of faking `9.0/10 PASS`.
- VLM blind critique explicitly checks 5 ruthless fatal defect classes:
  - `FRANKEN_VECTOR_OVERLAY`
  - `HORIZON_PERSPECTIVE_BREAK`
  - `STICKER_PASTE_DETACHMENT`
  - `RAINBOW_PALETTE_CHAOS`
  - `AI_BOX_HUD_SLOP`

---

## 2. Proven 4-Step One-Shot Production Pipeline (`v5.1` — "一次生成" 工程闭环)

Validated empirically via live build vs. North-Star `visual-gate` split/overlay comparison (`ludus_td_kami_bastion_v5`):

1. **Step 0 — North-Star Style Frame First (`style_archetype_loader.py`)**:
   - Select a curated Style Archetype (`kingdom_diorama_painted` | `bad_north_sunlit_diorama` | `graphic_cel_editorial` | `modern_integer_pixel`), compile the exact prompt, generate `audit/north_star_style_frame.png`, and visually approve BEFORE producing any other asset.
2. **Step 1 — Layout-Guided 1:1 Unified Map (`foundry/layout_guided_map_foundry.py`)**:
   - Render `SPACE_TIME_LOCK.json` waypoints/build-pads/gates into `audit/map_layout_blueprint.png`.
   - Pass **BOTH** `map_layout_blueprint.png` (spatial lock) AND `north_star_style_frame.png` (brushwork/color lock) as reference images to paint ONE seamless map (`baked_assets/bg_*.png`) requiring **0px of Canvas2D road/pad/gate drawing**.
3. **Step 2 — Reference-Anchored Sprite Sheets (NEVER Text-Only Sprites!)**:
   - Always pass **BOTH** `audit/north_star_style_frame.png` AND `baked_assets/bg_*.png` as direct visual style references when generating `#FF00FF` chroma-key sprite sheets.
   - Apply `5–8%` ambient map-light glaze + bottom-align cutouts so architectural bases seat cleanly on painted plazas.
4. **Step 3 — Unified Cast Shadows, Harmonized VFX, Frameless HUD & Fidelity Gate**:
   - Load `runtime/ludus_diorama_lighting_kit.js` to project soft blurred `sun_shadow_angle_deg` cast shadows (`blur(4px)` + `0.30–0.36` opacity) matching the painted environment shadows.
   - Harmonize all projectile/beam/lightning/explosion hues strictly inside the archetype's 60-30-10 palette (never drop sci-fi neon cyan into a warm watercolor world!).
   - Build frameless floating editorial HUD (`<= 5%` viewport footprint, zero dark chamfered CSS boxes) and run `verifiers/north_star_fidelity_gate.py` (`FIDELITY-V51-01`) + `visual-gate compare` (`overlay` & `split`) + `TASTE-V50-01` + `CRAFT-V46-01`.

---

## 3. Cross-Track Empirical Findings & `v5.2` One-Shot Precision Rules

Validated across 4 distinct playable games covering ALL 3 visual medium tracks (`ludus_td_kami_bastion_v5`, `ludus_v51_cel_boss_arena`, `ludus_v51_nordic_island`, `ludus_v51_pixel_tactics`):

| Track | Proven Reference Implementation | What Split-Diff Caught | `v5.2` Permanent Harness Upgrade |
|---|---|---|---|
| **Track A (`layout_guided_painted`)** | Watercolor TD + Hades Cel Boss Arena (`Δsat=0.0064`, `SSIM=0.77–0.90`) | 1) Concentric `ctx.arc()` slashes look like blunt geometric donut slices; 2) First-draft sprites consistently under-scaled by ~15–20% vs North-Star | Added `drawCalligraphicSlash()` (needle-tapered variable-width Bezier crescent + secondary whip trail) to `runtime/ludus_vfx_kit.js`; added explicit `scale_budget` (`hero_height_pct`, `boss_height_pct`, `tower_to_pad_ratio`) in prompts & `ART_BIBLE.json` |
| **Track B (`pure_stylized_25d_procedural`)** | Nordic Sunlit 2.5D Island (`Δsat=0.0046`, `SSIM=0.74`, `UI=1.52%`) | Big island cast a sea shadow, but individual cottages/trees/stairs/cliffs lacked **local directional cast shadows + crevice AO + >=38% lit/shade face contrast**, making cliff walls look slightly flat (`sobel_ratio < 0.62`) | Added `LOW_25D_FACET_SHADOW_CONTRAST` warning in `FIDELITY-V52-01` and mandatory per-object local cast shadow polygons + stepped crag ribs + `>=38%` lit-to-shade luminance split in `bad_north_sunlit_diorama.json` |
| **Track C (`integer_grid_pixel`)** | 8×8 Isometric Pixel Tactics (`Δsat=0.0166`, `SSIM=0.76`, `0 mixels`, `23 colors`) | Clean `320×180 Uint32Array` 4× nearest-neighbor buffer virtually eliminates style seam; main micro-polish is organic stepped cliff crags & hue-shifted shadow ramps | Added automated `audit_integer_pixel_grid()` (`mixel_ratio <= 0.01`, `unique_colors <= 64`) directly into `FIDELITY-V52-01` — guaranteeing 0 mixels & 0 high-res HTML box contamination |



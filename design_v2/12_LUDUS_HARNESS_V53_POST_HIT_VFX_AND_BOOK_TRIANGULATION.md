# LUDUS-HARNESS v5.3 — 13-Book ↔ Harness ↔ Live-Game Triangulation & 9-Layer Post-Hit VFX Architecture
## (`12_LUDUS_HARNESS_V53_POST_HIT_VFX_AND_BOOK_TRIANGULATION.md`)

> **Why `v5.3` Exists**:
> After `v5.0–v5.2` solved visual art direction & cross-track North-Star fidelity (`SSIM 0.74–0.90`, `0 mixels`, frameless HUD across all 3 visual tracks), a systematic **3-way triangulation** across our **13 game-design books (Clusters A–D)**, our **Harness rules/runtime**, and our **5 real generated games** (`ludus_shmup_v43`, `ludus_td_kami_bastion_v5`, `ludus_v51_cel_boss_arena`, `ludus_v51_nordic_island`, `ludus_v51_pixel_tactics`) revealed where the books still outrun both the Harness and the games.

---

## 1. 13-Book ↔ Harness ↔ Real Games Triangulation Audit

| # | Book Dimension (13-Book Source) | Harness `v5.2` Status | Live Games Reality (5-Game Empirical Audit) | Gap Severity & Root Cause | Upgrade Path |
|---|---|---|---|---|---|
| **1** | **Post-Hit VFX & Isolated Hitstop** (*Swink*, *Cooper*, *Williams*, *Gilland*, Sakurai / *Hades* / *Nine Sols*) | Had basic 3-tier trauma shake + round radial glow + 360° isotropic streak sparks (`ludus_vfx_kit.js`). | `cel_boss_arena` froze **particles & slashes** inside `if (hitStopFrames > 0) return;`! Zero cross-star, zero cut-line, zero material-differentiated directional sparks, zero ground decals, zero Williams hitstop tremor, zero zoom-punch. | **P0 (Closed in `v5.3`)** — Dispersed 5-call API caused agents to drop half of the post-hit layers and freeze VFX with actors. | **`v5.3` (Now)**: 9-layer `ludus_vfx_kit.js` + dual-clock `createTimeScaleController` + `triggerActorHitReaction` + single-call `emitHitConfirm()` + `FEEL-V53-01` gate. |
| **2** | **Anti-Repetition Vertical Audio & Pre-Ducking** (*Stevens & Raybould*, *Aaron Marks*, *Swink*) | Mentioned in text specs only; **zero reusable audio runtime kit** in `design_v2/runtime/`. | `cel_boss_arena` had `0` pitch variation / `0` ducking (identical flat triangle beep on every hit); `nordic_island` & `pixel_tactics` had bare oscillators with no voice-avalanche cap. | **P0 (Closed in `v5.3`)** — Without a zero-CDN WebAudio kit, agents default to 1-oscillator monotone beeps. | **`v5.3` (Now)**: `runtime/ludus_audio_feel_kit.js` (3-layer vertical impact synthesis, ±9% pitch jitter, non-repeating shuffle, `0.3s` voice cap, `DynamicsCompressor` + pre-ducking, `playRejectTing`). |
| **3** | **Robust Negative Feedback & State Affordance** (*Anthropy & Clark* `"shovel ting"`, *Hodent* State-Enumeration, *Norman* System Image) | Documented in `design/` v1 schemas, not enforced in `design_v2` live games. | Clicking an unaffordable tower pad, hitting armored/invulnerable phases, or pressing dash on cooldown often stays silent or gives no physical recoil. | **P1 (Partial in `v5.3` → Full in `v5.4`)** — Missing runtime helper for negative feedback. | **`v5.3` (Now)**: `emitNegativeFeedback()` + `playRejectTing()` + lock tremor; **`v5.4`**: `AFFORDANCE-V54-01` state-coverage audit. |
| **4** | **Zero-Death Safe Onboarding & Kishōtenketsu Pacing** (*Anthropy & Clark* Safe Intro + Inversion, *Hodent* Lock-before-Key & 3–4 WM Chunks, *Lemarchand* Mid-Game First) | `visual_cognitive_pacing_verifier.py` checks HUD clutter & wave deltas, not safe-intro / Lock-before-Key / inversion beats. | `cel_boss_arena` & `nordic_island` had `0` onboarding / contextual hints; games jump straight into combat without an interactive 5-second safe discovery beat or mid-fight inversion twist. | **P1 (`v5.4` Priority)** — Harness prompts prioritize frame-1 visual spectacle over *Hodent*'s Learning-by-Doing onboarding beat. | **`v5.4`**: Contextual diegetic micro-hint trigger (`<= 2` chunks, auto-clears on first action, zero modal wall) + `ONBOARD-V54-01`. |
| **5** | **Verb Elegance & Risk-Reward Triangularity** (*Schell* Lens #44 & Triangularity, *Sylvester* Elegance = Emergence/Rules & Mixed Nash, *Anthropy* Anti-Orphan Verbs) | `source_bound_selftest_gate.py` verifies `Skilled > Weak > Idle`, not strategic triangularity or meaningful trade-offs. | `pixel_tactics` had only `1` risk-reward hook (`MeaningfulChoice=1`); `nordic_island` lacked enemy attack telegraphs (`Telegraph=0`). | **P1 (`v5.4` Priority)** — Single-button optimal play still passes `Skilled > Weak`. | **`v5.4`**: Mandatory enemy telegraph gate (`>= 20f` PvE windup) + multi-policy ablation (verify aggressive/defensive/counter play beats naive spam). |
| **6** | **Accessibility & Motion/Audio Hygiene** (*Hodent* 4 Defaults, *Kramarzewski* 6 Pillars, *Swink* reduced motion) | `prefersReducedMotion()` existed in `ludus_game_feel_kit.js`, but not enforced in game HTML shells. | `cel_boss_arena` & `pixel_tactics` had `0` mute/pause/reduced-motion controls; color-only telegraphing in some builds. | **P1 (`v5.3` Runtime → `v5.4` Gate)** — Agents forget mute/pause/shape+color dual-coding when rushing frameless HUDs. | **`v5.3`**: Reduced-motion guards inside `ludus_vfx_kit.js` + `ludus_game_feel_kit.js` + `setMuted()` in `ludus_audio_feel_kit.js`; **`v5.4`**: `A11Y-V54-01` gate. |
| **7** | **Visual Story & Single-Medium Art Taste** (*Bruce Block* 7 Components, 60-30-10, Cast Shadows, Notan) | **Strongest pillar (`v5.0–v5.2`)**: North-Star Lock, Layout-Guided Map Foundry, 3 honest tracks, `TASTE-V50-01`, `FIDELITY-V52-01`. | All 4 v5.x builds achieved `SSIM 0.74–0.90`, `Δsat <= 0.017`, `0 mixels`, `UI <= 5%`. | **Mature** — Maintain as locked baseline while adding dynamic Bruce Block intensity progression (`Exposition → Conflict → Climax → Resolution`). | Keep `v5.2` gates strict; tie `renderImpactPostFx` & palette accents to conflict intensity. |

---

## 2. `LUDUS-HARNESS v5.3` — 9-Layer Post-Hit VFX & Multi-Channel Feel Architecture

To stop AI agents from equating "game feel" with "shaking the whole canvas + round yellow circle", `v5.3` upgrades `design_v2/runtime/` into a **3-kit cohesive combat-impact stack** orchestrated by **ONE single call**:

```js
bus.emitHitConfirm({
  x: hitX, y: hitY,
  angle: swingAngle,
  damage: dmg,
  tier: isKill ? 'kill' : isParry ? 'parry' : isCrit ? 'crit' : isHeavy ? 'heavy' : 'medium',
  surface: 'armor', // 'armor' | 'flesh' | 'energy' | 'wood'
  target: enemy,
  combo: state.combo,
  isCrit, isKill, isParry,
  groundY: enemy.y + 38,
});
```

### The 9 Synchronized Post-Hit Channels (0ms → 300ms)

| Timing Window | Layer | Runtime API | Visual / Physical Law |
|---|---|---|---|
| **T + 0–2f** | **1. Cross-Star Ignition Flash** | `vfx.spawnHitCross()` | Sharp 4/6-point needle starburst rotated to `hitAngle` + pure white core; cuts crisply against busy backdrops. |
| **T + 0–6f** | **2. Bisecting Slash Cut-Line** | `vfx.spawnCutLine()` | Tapered razor-thin white/accent slash bisecting the target along `hitAngle`, stretching fast then snapping to `0px`. |
| **T + 0–6f** | **3. Decoupled Dual-Clock Hitstop & Kill Slow-Mo** | `time.step(realDt) -> { simDt, vfxDt }` | Freezes combatants (`simDt = 0`) for `2–6f` while keeping `vfxDt > 0` so sparks, cut-lines, rings & tremor keep moving! Smooth quadratic `0.20x → 1.0x` kill/parry slow-mo. |
| **T + 0–8f** | **4. Target Hit-Reaction (Tremor + Squash + 2-Stage Flash)** | `triggerActorHitReaction()` / `stepActorHitReaction()` | Williams perpendicular hitstop tremor `(-1)^k A0 γ^k`, directional squash-stretch spring (`scaleX/Y`), and 2-stage flash (`white` F0–2 → `tint` F3–5). |
| **T + 1–16f** | **5. Directional Material Sparks** | `vfx.spawnDirectionalSparks()` | Cone spray along `hitAngle` + counter-ricochet + exponential drag + gravity + floor bounce + Gilland Big/Med/Small sizing across 4 surfaces (`armor`, `flesh`, `energy`, `wood`). |
| **T + 1–16f** | **6. Grounded Elliptical Double-Ring & Dust** | `vfx.spawnEllipticalRing()` + `vfx.spawnKnockbackDust()` | 2.5D foreshortened ellipse (`perspectiveY: 0.56`) + double ring + optional 4f localized RGB chromatic split (zero WebGL) + sliding foot dust. |
| **T + 0–3f** | **7. Localized Impact Frame & Camera Zoom-Punch** | `vfx.triggerImpactFrame()` + `feedback.trigger(tier, { angle })` | Brief `<= 3f` perimeter contrast vignette + radial speed-lines (disabled under `prefers-reduced-motion`) + directional trauma + `1.0 → 1.045 → 1.0` zoom-punch. |
| **T + 0–38f** | **8. Overshoot Popups & Afterimage Ghosts** | `floaters.spawn()` + `createAfterimagePool()` | Elastic pop-in scale (`0.45 → 1.38 → 1.0`), parabolic hit-vector arc, `CRIT! / PARRY / BREAK` typography + dash/knockback ghost trail. |
| **T + 15f–420f** | **9. Ground Aftermath Decals & 3-Layer Audio** | `vfx.spawnDecal()` + `audio.playHitImpact()` | Pooled ground scars (`scorch`, `ink_splat`, `slash_scar`, `crater`) rendered UNDER actors + 3-layer vertical WebAudio impact (`transient × body × chime/sub`), ±9% pitch jitter, `0.3s` voice-avalanche cap & ambient pre-ducking. |

---

## 3. Automated Enforcement Gate (`FEEL-V53-01`)

Implemented in `verifiers/vfx_and_style_gate.py` (`audit_post_hit_feel_v53`):
1. **Blocks Frozen-VFX Hitstop Anti-Pattern (`HITSTOP_FREEZES_VFX`)**: Detects `if (hitStopFrames > 0) { ... return; }` when VFX/particle updates are skipped during hitstop instead of using a decoupled `vfxDt` or updating VFX before returning.
2. **Checks Post-Hit VFX Depth (`SHALLOW_POST_HIT_VFX`)**: Verifies combat/action/shmup/TD builds wire at least 3 distinct post-hit feedback mechanisms (directional/cross-star/cut-line/elliptical-ring/decal/squash-stretch/tremor/emitHitConfirm) rather than uniform 360° dot sprays.
3. **Checks Anti-Repetition Combat Audio (`MONOTONE_COMBAT_AUDIO`)**: Warns/flags action builds that synthesize WebAudio SFX without pitch/detune randomization or `createAudioFeelEngine`.

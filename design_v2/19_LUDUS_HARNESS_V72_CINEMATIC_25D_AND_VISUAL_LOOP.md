# LUDUS-HARNESS `v7.2` — Cinematic 2.5D Pixel-PBR (`Three.js`), Motion Quality, Detail Density, Anti-Goodhart Law & North-Star Visual Convergence Loop

> **Design Principle (`AGENTS.md` Constitution)**: Every upgrade across `v7.0`–`v7.2` was forged through 4 closed-loop iterations building ***NEON ECHO // SECTOR 09*** (a complete 3-zone 2.5D cyberpunk action-platformer in Three.js) + 4 rounds of empirical North-Star Visual Convergence against *The Last Night* benchmarks + deep external architectural audits — **zero game-specific hacks**.

---

## 1. Universal Harness Upgrades (`v7.0 → v7.2`)

### A. Hardware Metal GPU Headless Capture & OpenGL Normal Pipeline (`v7.0`)
- **[`verifiers/blackbox_playtest_runner.mjs`](verifiers/blackbox_playtest_runner.mjs)**: Prioritizes real hardware GPU full Chromium (`ANGLE Metal` / WebGPU, ~3.9× faster than SwiftShader CPU software fallback) and emits `gpu_info`.
- **[`foundry/sprite_normal_baker.py`](foundry/sprite_normal_baker.py)**: Adds `--convention opengl|directx` (default `opengl` Y-up) and `normal_convention` metadata, eliminating inverted top/bottom sprite lighting.
- **[`style_archetypes/cinematic_25d_pixel_noir.json`](style_archetypes/cinematic_25d_pixel_noir.json)**: Track E (`cinematic_25d_pixel_pbr`) archetype with data-driven `roughness_bands` distribution constraints (zero enum hacks).

### B. Universal Action-Feel, Freeze-Safe Runtime Kits & Combat Fairness (`v7.0`)
- **Fixed `dt || 1/60` Hitstop Freeze Bug**: Repaired all 7 freeze-breaking fallbacks in [`runtime/ludus_skeletal_2d_kit.js`](runtime/ludus_skeletal_2d_kit.js) and [`runtime/ludus_living_character_kit.js`](runtime/ludus_living_character_kit.js) so `simDt <= 0` strictly freezes animation state (`M-FREEZE`), and fixed `ActionEnvelope` default `anticipationF = 2` (`<= 4f` light startup).
- **[`runtime/ludus_action_timeline_kit.js`](runtime/ludus_action_timeline_kit.js)**: Zero-CDN 60Hz integer-tick frame-data timeline with input buffering, cancel windows, `simDt <= 0` freeze, and exact integer `warpedRootDelta`.
- **[`runtime/ludus_combat_fairness_kit.js`](runtime/ludus_combat_fairness_kit.js)**: Universal Millington Attack-Token coordinator (`tokenBudget`, `minActiveSeparationTicks`, `1.4×` back-attack telegraph multiplier) + 250ms-latency Reaction Bot (`C-BOT`) falsification harness.

### C. Evidence Integrity, Motion Quality, Detail Density & Visual Loop Diff (`v7.1–v7.2`)
- **Anti-Goodhart Constitution (`AGENTS.md` Iron Rule 3.3)**: Every new gate must ship with a paired Goodhart cheat-fixture negative test proving the cheapest fake implementation is deterministically blocked; `test_ludus_*.py` wildcard regression mandatory pre-commit.
- **Evidence Integrity (`PASS / WARN / FAIL / UNVERIFIED`)**: Eliminated zero-evidence silent `PASS` and static `genre in {...}` whitelists across [`ludus_v6_triangulation_audit.py`](verifiers/ludus_v6_triangulation_audit.py), [`vfx_and_style_gate.py`](verifiers/vfx_and_style_gate.py), [`craft_and_alignment_gate.py`](verifiers/craft_and_alignment_gate.py), and [`ai_and_arch_gate.py`](verifiers/ai_and_arch_gate.py); added Vite `src/**/*.{ts,js}` scanning and Three.js `AdditiveBlending` / `camShake` recognition.
- **[`verifiers/readability_25d_gate.py`](verifiers/readability_25d_gate.py) (`READABILITY-25D-V71-01`)**: Exact render-layer mask OKLab readability gate (`R-FG1`, `R-LUM`, bounded two-sided `R-NOTAN` `1.10..3.50`, `R-OCC`, `R-SQUINT`) with multi-frame P10 worst-case batch evaluation (`--pairs`).
- **[`verifiers/anim_motion_gate.py`](verifiers/anim_motion_gate.py) (`ANIM-MOTION-V72-01`)**: Pixel-level boundary displacement (`d_bar`), non-loop timing rhythm variance (`CV >= 0.22` + hold), anti-duplicate Goodhart block, and runtime trace playback fidelity + zero-statue-in-motion check.
- **[`verifiers/detail_density_gate.py`](verifiers/detail_density_gate.py) (`DETAIL-DENSITY-V72-01`)**: Character internal value tiers (`>= 3`) + Di Zenzo 2×2 Structure Tensor coherence-filtered interior crease density (`rho >= 0.25`, blocking ±20 random noise cheats!) + scene DoG mid-band floor (`bg_mid_energy >= 0.004`).
- **[`verifiers/north_star_visual_loop_diff.py`](verifiers/north_star_visual_loop_diff.py) (`VISUAL-LOOP-DIFF-V72-01`)**: Automated letterbox-stripped Reference-vs-Live comparison sheet + 4-quadrant OKLab color/exposure delta, OKLCH gamut Bhattacharyya similarity, and DoG spectrum ratio (`0..100` parity score).
- **Decoupled 540-Line Declarative Blender Foundry ([`foundry/blender_pixel_sprite_renderer.py`](foundry/blender_pixel_sprite_renderer.py))**: Stripped ~1,000 lines of game-specific character code out of the universal kernel into declarative `--spec <character.json>` cartridges; produces pure Unlit Albedo (zero double-lighting!), zero-dither Part-ID + Depth 1px interior structural crease lines, OpenGL Y-up camera-space normals, and automatic 2nd-order spring secondary-motion lag.

---

## 2. Empirical Proof: *NEON ECHO // SECTOR 09* Convergence (`showcase/v72_last_night_convergence_proof.jpg`)

| Loop Round | Visual Parity Score | 4-Quad Mean `ΔE_OK` | Global `\|ΔL\|` | OKLCH Gamut BC | `capture_iter3` Gates |
|---|---:|---:|---:|---:|---|
| **R0 (Iter 3 Initial)** | `75.72` | `0.0964` | `0.0523` | `0.6919` | Baseline (broccoli tree, milky mist, thin beams) |
| **R1** | `80.70` | `0.0557` | `0.0447` | `0.8781` | 11/14 (90+ pixel-leaf cards, bridge & canal mirror) |
| **R2** | `85.68` | `0.0420` | `0.0295` | `0.8785` | 12/14 (3/4 glossy taxi, Z1 strict readability PASS) |
| **R3** | `86.37` | `0.0426` | `0.0206` | `0.8702` | 13/14 (4/4 quadrants aligned, wide molten headlight cones) |
| **R4 Final** | **`84.86`** (peak `86.73`) | **`0.0479`** | **`0.0301`** | **`0.8631`** | **`14/14` PASS** (Z1/Z2/Boss strict readability, C-BOT, 300f SHA-256, 120f anim trace) |

- **Regression Suite**: `design_v2/verifiers/test_ludus_*.py` **53/53 PASS** + `design/verifiers/test_ludus_verifiers.py` **9/9 PASS** (**62/62 PASS**).

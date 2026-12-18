# LUDUS-HARNESS v6.0 — 10-Book Master Distillation, Living 2D Character Architecture & 23-Book Triangulation Audit

> **Constitution Compliance (`AGENTS.md`)**: Every runtime module, prompt compiler, and verifier gate introduced in `v6.0` is strictly **universal and game-agnostic** (zero genre `if/else` thresholds, zero demo-specific regexes, zero copyrighted book excerpts).

---

## 1. The 10 Newly Distilled Masterworks → Universal Harness Architecture

Building on the original 13-book foundation (`v1.0–v5.8`), `v6.0` completes the **23-Book Game Engineering & Art Direction Canon** by distilling 10 foundational books across Color & Light, Composition, Animation, Pixel Art, Level Architecture, Balance, Systemic Economies, Game AI, and Real-Time Engine Patterns directly into zero-CDN JS runtimes and pure-Python/NumPy CI verifiers:

| # | Book | Core Principles Distilled | New / Upgraded Harness Modules |
|---|---|---|---|
| 1 | **James Gurney** — *Color and Light* | OKLab Gamut Masking (`mood_and_accent`, `atmospheric_triad`, `complementary_split`), Anti-"Fruit Salad" & "Green Problem", 3-System Lighting (Key + Cool Sky Fill + Warm Ground Bounce + Core Shadow + Terminator SSS), Contact Occlusion + Distance-Widening Penumbra Cast Shadows, Aerial / Reverse-Aerial Perspective, Dual-Gradient Sky, Edge Spatial Hierarchy | `verifiers/oklch_palette_engine.py`, `runtime/ludus_diorama_lighting_kit.js`, `runtime/sprite_normal_rim_shader.js`, `style_archetypes/*.json`, `verifiers/art_direction_v5_gate.py` |
| 2 | **Marcos Mateu-Mestre** — *Framed Ink* | 2–3 Spatially Coherent Notan Value Masses (`notan_transition_rate`), "Where Highest Contrast Lives" Focal Contrast Concentration Ratio (`FCCR`), 3-Plane Depth & Lens Framing, Big/Medium/Small Rhythm, Anti-Tangent Silhouette Clarity | `verifiers/composition_and_silhouette_gate.py` (`COMP-V60-01`), `style_archetypes/style_archetype_loader.py` |
| 3 | **Frank Thomas & Ollie Johnston** — *The Illusion of Life* | Strict Flour-Sack Volume Conservation (`scaleX * scaleY === 1.0`), 2nd-Order Slow In/Out + Overshoot, Follow-Through Appendage Chains, Moving Hold, Arcs, 4-Phase Action Envelopes, Staging Silhouette Clarity, Anti-"Twins" Solid Drawing | `runtime/ludus_living_character_kit.js`, `runtime/ludus_game_feel_kit.js` (fixed `11.3%` area drift bug!), `verifiers/composition_and_silhouette_gate.py` (`SILH-V60-01`) |
| 4 | **Mike Mattesi** — *Force: Dynamic Life Drawing* | Fulcrum-Anchored Spine Bend (C/S-Curve), Asymmetric Straight-vs-Curve ("D-Shape"), Ribcage-vs-Pelvis Contrapposto, Leading Edge, Anti-Mannequin Spritesheet Prompting & PCA Tilt / Spine Sagitta Audit | `runtime/ludus_living_character_kit.js`, `style_archetypes/style_archetype_loader.py` (`compile_character_spritesheet_prompt`), `foundry/cel_spritesheet_slicer.py` |
| 5 | **Michael Azzi** — *Pixel Logic* | Zero Mixels, Orphan 1px Noise Cap, Pure `#000000` Mud Ban, High-Contrast 2×2 Sprite Dither Ban, Lockstep Banding Proxy, `<= 50ms` Smears, Track-C `VFX-V44-01` Exemption (never force blurry `lighter` glow on pixel art!) | `style_archetypes/modern_integer_pixel.json` (`pixel_craft_contract`), `verifiers/north_star_fidelity_gate.py`, `verifiers/vfx_and_style_gate.py`, `verifiers/art_direction_v5_gate.py` |
| 6 | **Christopher W. Totten** — *An Architectural Approach to Level Design (2nd Ed.)* | Metric-Grounded Narrow/Intimate/Prospect Scale, Arrival Compression→Expansion Contrast, Prospect–Refuge Coverage, Molecule Topology Cyclomatic Complexity & Zero Pointless Dead-Ends, Zero Blind Leaps, Kishōtenketsu Safe Sandbox & Demonstrative Teaching | `verifiers/balance_and_level_gate.py` (`ARCH-LVL-V60-01`), `runtime/ludus_onboarding_kit.js` (`createKishotenketsuDirector`) |
| 7 | **Ian Schreiber & Brenda Romero** — *Game Balance* | Transitive Cost-Curve OLS Outlier Detection (`OP > +25%`, `UP < -35%`), God/Dump Stat Sensitivity, Intransitive Payoff Matrix Dominance Pruning + Mixed Nash Equilibrium + Normalized Entropy + 3-Cycle Yomi Depth, Progress-Decaying Hybrid Rubber-Banding | `verifiers/balance_and_level_gate.py` (`BAL-MATH-V60-01`), `runtime/ludus_economy_balance_kit.js` |
| 8 | **Ernest Adams & Joris Dormans** — *Game Mechanics: Advanced Game Design* | Machinations Primitives (`Pool`, `Source`, `Drain`, `Converter`, `Trader`), Dynamic Friction (anti-snowball), Stopping Mechanism (diminishing returns), Standardized Economy Telemetry (`netFlowRatioByPool`, `hoardRatioByPool`, `deadlockTicks`, `lockInRatio`) | `runtime/ludus_economy_balance_kit.js` |
| 9 | **Ian Millington** — *AI for Games* | Dynamic Steering (`Seek`, `Flee`, `Arrive`, `Pursue`, `Evade`, `Separation`, `ObstacleAvoidance`, `OrbitRing`, `Priority` Blending), Non-Cheating Perception with Reaction Delay (`>= 100ms`), Readable Telegraph Attack Cycles, Tactical Attack-Token & Flanking Coordinator, Deterministic BT & Hysteresis Utility | `runtime/ludus_ai_steering_kit.js`, `verifiers/ai_and_arch_gate.py` (`ARCH-AI-V60-01`) |
| 10 | **Robert Nystrom** — *Game Programming Patterns* | Fixed-Timestep Accumulator + Anti-Spiral `dt <= 0.1s` Clamp, Zero-GC Dense Swap-Pop Object Pool, Flat `Int32Array` Uniform Spatial Grid (4-of-8 half-neighbor pair dedup), Pushdown Automaton State Stack, Coalescing Ring Event Queue, Reified Command Buffer (Input Buffer + Coyote + Replay Trace), Copy-Down Type Object Registry | `runtime/ludus_engine_core_kit.js`, `verifiers/ai_and_arch_gate.py` (`ARCH-AI-V60-01`) |

---

## 2. Dual-Layer 2D Living Character Animation Architecture (Open-Source Benchmark Findings)

Alongside the 10-book distillation, we benchmarked live Canvas2D character animation architectures (zero-CDN single HTML, 1280×720, Playwright `~60 FPS`, `2.11 ms/frame` combined across 3 simultaneous lanes, `0` errors):

1. **Default Universal Layer (`runtime/ludus_living_character_kit.js`, ~7 KB minified, 0 external deps)**:
   - Works out-of-the-box on **any single-image or 2×2 AI-generated spritesheet** with zero manual part splitting.
   - Delivers 18-strip floor-pinned deformation (`0.0px` foot slip), Mattesi asymmetric straight-vs-curve spine bend & contrapposto breathing, strict flour-sack volume conservation, smooth crossfade + `<= 48ms` kinetic smear, 7-node Verlet cloth/ribbon physics, Monotone Hermite interpolation, and hysteresis-gated 2-Bone analytical foot-planting IK (absorbing MIT algorithms from `selimagirel/OpenSprite`).
2. **Optional Flagship Skeletal Cartridge (`UXCentury/open-bone` Lite v0.4.20, MIT, pure Canvas2D)**:
   - Aliasing `@openbone/core` → `@openbone/core/lite` strips `zod` and shrinks the full Spine-style 22-bone + 2-IK + 42-vertex weighted mesh + animation-mixing Canvas2D runtime from `688.7 KB` down to **`82.9 KB` (`30.7 KB` gzipped)** with a single tiny dependency (`earcut`).
   - Pairs cleanly with `OpenSprite`'s zero-ML alpha-run 19-joint inference & connected-component part segmentation for future multi-part skeletal protagonists/bosses.

---

## 3. Mandatory 3-Way Alignment Audit (`Books ↔ Harness v6.0 ↔ Live Games`)

Running the brand-new `v6.0` universal gates against 4 previously built live-verified games immediately validated zero game-specific hacks and uncovered real, actionable insights (plus caught and fixed 1 universal false positive):

| Live Game | Gurney Gamut & Lighting | Framed Ink Composition | Silhouette / Pixel Logic | Arch & Fair AI | Key Insight & Action |
|---|---|---|---|---|---|
| **Sunken Temple Boss Arena** (`platformer_action`, Track A) | ✅ `3` hue sectors, `warm_key_cool_shadow` (`ΔT=+0.067`), `0%` clipped black, `L_ratio=0.386` | ✅ `FCCR=3.277`, `notan_trans=0.036`, `edge_unif=0.266` | ✅ `0` silhouette issues | ✅ Fixed-step + `dt` clamp + telegraph + FSM (`0` warnings) | Benchmark reference across all v6.0 gates! |
| **Neo-Kyoto Duel** (`fighting_2d`, Track A, `v0.4`) | ✅ `5` hue sectors, `warm_key_cool_shadow` (`ΔT=+0.048`), `0%` clipped black, `L_ratio=0.314` | ✅ `FCCR=2.174`, `notan_trans=0.025`, `edge_unif=0.164` | ✅ All 8 poses PASS (`ryuji` `IoU=0.58`, `kurogane` `IoU=0.45`, foot jitter `<= 0.003`) | ⚠️ `dt` clamp + telegraph OK; flagged missing fixed-step accumulator (`ARCH_LOOP_VARIABLE_DT`) | Exposed real 120Hz determinism debt; future builds wire `createFixedStepLoop`. |
| **Pixel Tactics** (`ccg_strategy_avg`, Track C) | ✅ `2` hue sectors, `warm_key_cool_shadow` (`ΔT=+0.038`), `0%` clipped black | ⚠️ `FCCR=7.63`, flagged midtone compression (`L_span=0.304`) | ✅ `mixel=0.0%`, `23` colors, `orphan=0.0094`, `pure_black=0.0`, `dither=0.0022` | ⚠️ Flagged variable `dt` & missing enemy telegraph cues | Confirmed Track-C `VFX-V44-01` fix works cleanly; highlighted Notan value-span expansion opportunity. |
| **Kami Bastion TD** (`tower_defense`, Track A) | ✅ `warm_key_cool_shadow` (`ΔT=+0.043`), `0%` clipped black | ✅ `notan_trans=0.020` | 🔧 **Caught universal false positive**: static `tower_*.png` buildings triggered living-actor symmetry warning → generalized `non_actor_prefixes` exclusion in `SILH-V60-01`! | ⚠️ Flagged missing `dt` clamp & enemy telegraph | Direct win from `AGENTS.md` Iron Law #2 empirical verification! |

---

## 4. Verification Summary

- **Full Syntax Hygiene**: All `design_v2/{verifiers,foundry,orchestrator,style_archetypes}/*.py`, `design_v2/runtime/*.js` (13 kits), and `blackbox_playtest_runner.mjs` pass `py_compile` & `node --check`.
- **Full Regression Suite**: **`38/38` tests PASS** (`design_v2`: `29/29` across `test_ludus_v42_gates.py`, `test_ludus_v43_regression.py`, `test_ludus_v60_regression.py`; `design` v1: `9/9` across `test_ludus_verifiers.py`).

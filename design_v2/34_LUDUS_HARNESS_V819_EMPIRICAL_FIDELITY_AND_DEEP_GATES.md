# LUDUS-HARNESS `v8.19.0` — Empirical 23-Book Fidelity, Deep Domain Gates & Modular Art Taste Architecture

> **Constitution Compliance (`AGENTS.md`)**: Every verifier rule, DSP check, balance auditor, and modular rule package introduced in `v8.19.0` is 100% universal and game-agnostic — zero game-specific branches, zero hardcoded machine paths, zero copyrighted book excerpts.

---

## 1. Executive Summary of `v8.19.0` Upgrades

`LUDUS-HARNESS v8.19.0` elevates the 23-book verification harness from static presence checks to **empirical, non-vacuous, signal-level enforcement** while completing modularization of the remaining monolithic verifier (`art_taste_and_bible_verifier.py`) and eliminating Python 3.14 `ResourceWarning` leaks:

1. **Dynamic Empirical 23-Book Coverage & Anti-Vacuous-Pass Guard (`EMPIRICAL-V819-01`)**:
   - Replaces static hardcoded book coverage counts with live runtime aggregation across the executed pillar auditors in `design_v2/verifiers/ludus_v6_triangulation_audit.py`.
   - Enforces an **anti-vacuous-pass empty-directory guard**: running gates against an empty or missing project directory cannot silently pass with zero inspected artifacts; every pillar must inspect real source/asset/spec inputs or explicitly report missing-evidence failure.

2. **Aaron Marks `.wav` DSP Mastering Gate (`AUD-MARKS-WAV-V819-01`)**:
   - Extends `design_v2/verifiers/ux_audio_a11y_gate.py` with binary PCM `.wav` waveform DSP auditing: checks sample rate, bit depth, peak headroom (`<= -0.3 dBFS`, anti-clipping), DC offset, RMS loudness floor/ceiling, and seamless loop boundary zero-crossing continuity for pre-baked BGM/SFX assets.

3. **Kramarzewski 5-Tier MBT Formula Stat Pyramid Gate (`BAL-MBT-V819-01`)**:
   - Extends `design_v2/verifiers/balance_and_level_gate.py` with a 5-tier **Mathematical Balancing Tool (MBT)** stat-pyramid auditor verifying monotonic tier progression, combat role budget conservation, time-to-kill (TTK) envelope stability, and formula-driven (non-arbitrary) stat derivation across tiers.

4. **Celia Hodent 8 Predatory Dark Patterns Gate (`UX-ETHICS-V819-01`)**:
   - Audits game UI/economy/progression schemas and runtime scripts against **8 predatory dark patterns** (forced grinding/pay-to-skip walls, disguised odds/loot-box obfuscation, artificial FOMO countdown pressure, nagging/interruption loops, bait-and-switch pricing, confirmshaming copy, hidden opt-outs/trapped cancellation, and punitive appointment/energy stamina locks) to preserve ethical intrinsic motivation.

5. **Bruce Block 26-D Visual Structure Lock (`VIS-BLOCK26-V819-01`)**:
   - Validates structured 26-dimensional visual contrast & affinity specifications (deep/flat/limited/ambiguous space, linear/curved/diagonal motif, tone/hue/saturation contrast, movement vectors, and climax visual-intensity shift) so *The Visual Story* is machine-verified rather than purely descriptive.

6. **Godot Runtime Kit Drift Detection (`HD2D-KIT-DRIFT-V819-01`)**:
   - Compares a Godot project's synced `scripts/hd2d_*.gd` and `shaders/*.gdshader` files against canonical templates in `design_v2/runtime/godot/` (checksum/manifest verification) so silent local drift or stale shader copies are caught immediately by `hd2d_godot_gate.py` and resolved via `python3 -m ludus sync-godot-kits`.

7. **Modular `art_taste_rules/` Package & Python 3.14 Resource Hygiene (`P3-1` & `P3-2`)**:
   - Decomposes the 2,042-line `design_v2/verifiers/art_taste_and_bible_verifier.py` monolith into a thin orchestration facade (`<= 240` lines, 100% backward-compatible symbol re-exports) backed by 5 cohesive domain modules under `design_v2/verifiers/art_taste_rules/`:
     - `constants_and_color.py` — rubric weights, Q-Align anchors, JSON schema, VLM critic prompt template, genre config loader, luma & HSV vectorizers.
     - `art_bible_contract.py` — `ART_BIBLE.json` discovery & OKLCH contract validation, baked sprite K-Medoids separation, source CSS pill/typography auditing.
     - `screenshot_forensics.py` — cheap radial glow & top washout detection, monochrome foreground mud + local OKLCH saliency patch detector, offline SaaS pill chrome detector, unframed Canvas2D HP bar detector, 1D/2D ground wallpaper autocorrelation, foot Contact AO defect detector, and CV taste issue aggregation.
     - `animation_forensics.py` — adjacent-frame L1 pixel diff & alpha silhouette XOR verification across slices, `2x2` atlases, and wide horizontal strips.
     - `vlm_taste_critic.py` — hardened `agy` CLI command builder & transient retry runner, `JSONDecoder.raw_decode` extractor, `stream-json` `read_file` coverage verifier, deterministic local CV taste rubric, and BBox-localized VLM blind critic.
   - Wraps all PIL `Image.open(...)` handles in `with` context managers across `test_ludus_v70_pbr_and_volumetrics.py` and `art_taste_rules/`, guaranteeing zero `ResourceWarning`s under `python3 -W error::ResourceWarning`.

---

## 2. Modular Verifier Architecture (`art_taste_rules/`)

```text
design_v2/verifiers/
├── art_taste_and_bible_verifier.py     # Thin facade (<= 240 lines): audit_art_taste_and_bible(), main(), 100% re-exports
└── art_taste_rules/
    ├── __init__.py                     # Unified package export surface
    ├── constants_and_color.py          # Rubric constants, JSON schema, prompt template, genre loader, luma/HSV helpers
    ├── art_bible_contract.py           # ART_BIBLE.json OKLCH contract, baked palette cross-check, source pill/font audit
    ├── screenshot_forensics.py         # Radial glow/washout, monochrome mud, pill fallback, HP bars, tiling, contact AO
    ├── animation_forensics.py          # Adjacent-frame L1 & alpha-XOR motion verifier (slices, atlases, strips)
    └── vlm_taste_critic.py             # agy CLI retry/builder, stream-json read_file check, CV rubric, VLM blind critic
```

All legacy callers (`commercial_art_and_depth_gate.py`, `visual_cognitive_pacing_verifier.py`, `pairwise_visual_arena.py`, `ludus_multi_agent_dispatcher.py`, `test_ludus_v42_gates.py`, `test_ludus_v43_regression.py`) continue importing directly from `art_taste_and_bible_verifier` without modification.

---

## 3. Empirical 23-Book Verification Matrix (`v8.19.0`)

| ID | Canonical Book | Enforcing Pillar | Empirical `v8.19.0` Verification Signal |
| :---: | :--- | :--- | :--- |
| **B01** | Jesse Schell — *The Art of Game Design* | 6. Balance & Level | Interest curve, onboarding pacing, non-vacuous triangulation coverage |
| **B02** | Tynan Sylvester — *Designing Games* | 6. Balance & Level | Verb-object matrix, feedback-loop singularity, cascading certainty DAG |
| **B03** | Anna Anthropy & Naomi Clark — *A Game Design Vocabulary* | 4. UX, Onboarding & A11y | Non-silent negative feedback, verb-object coupling, clarity cues |
| **B04** | Adam Kramarzewski & Ennio De Nucci — *Practical Game Design* | 6. Balance & Level | Lanchester attrition law + **5-tier MBT formula stat pyramid** |
| **B05** | Richard Lemarchand — *A Playful Production Process* | 4. UX, Onboarding & A11y | Concentric temp/placeholder hygiene + source-bound self-test |
| **B06** | Celia Hodent — *The Gamer's Brain* | 4. UX, Onboarding & A11y | CVD readability + **8 predatory dark patterns ethical UX gate** |
| **B07** | Steve Swink — *Game Feel* | 3. Game Feel, VFX & Audio | Live input latency, coyote/buffer, decoupled hitstop `simDt`/`vfxDt` |
| **B08** | Jonathan Cooper — *Game Anim* | 3. Game Feel, VFX & Audio | Attack startup/active/recovery, 8-dir stride phase verification |
| **B09** | Richard Williams — *The Animator's Survival Kit* | 3. Game Feel, VFX & Audio | `animation_forensics.py` real adjacent-frame L1/alpha-XOR pose diff |
| **B10** | Joseph Gilland — *Elemental Magic, Vol. 1* | 3. Game Feel, VFX & Audio | Multi-layer VFX stagecraft, additive energy cores, 4-layer hurt FX |
| **B11** | Bruce Block — *The Visual Story* | 1. Art Direction & Color | Notan 3-value, Movie Barcode, **26-D visual structure lock** |
| **B12** | Richard Stevens & Dave Raybould — *The Game Audio Tutorial* | 3. Game Feel, VFX & Audio | 3-layer procedural impact, ±9% pitch jitter, voice cap, adaptive stems |
| **B13** | Aaron Marks — *The Complete Guide to Game Audio* | 3. Game Feel, VFX & Audio | **`.wav` DSP mastering gate** (headroom, DC offset, RMS, loop seam) |
| **B14** | James Gurney — *Color and Light* | 1. Art Direction & Color | OKLCH gamut masks, directional light & Contact AO shadow physics |
| **B15** | Marcos Mateu-Mestre — *Framed Ink* | 2. Composition & Silhouette | Framing hierarchy, figure-ground value separation, rule of thirds |
| **B16** | Frank Thomas & Ollie Johnston — *The Illusion of Life* | 2. Composition & Silhouette | Squash/stretch, anticipation/follow-through sprite sheet checks |
| **B17** | Mike Mattesi — *Force: Dynamic Life Drawing* | 2. Composition & Silhouette | Silhouette readability & directional line-of-action force metrics |
| **B18** | Michael Azzi — *Pixel Logic* | 1. Art Direction & Color | Native integer pixel grid, 0 mixels, unified texel density ratio |
| **B19** | Christopher W. Totten — *An Architectural Approach to Level Design* | 6. Balance & Level | Kishotenketsu pacing, landmark sightlines, diegetic boundary craft |
| **B20** | Ian Schreiber & Brenda Romero — *Game Balance* | 6. Balance & Level | Transitive cost curve & Nash intransitive RPS payoff matrix |
| **B21** | Ernest Adams & Joris Dormans — *Game Mechanics* | 6. Balance & Level | Machinations economy graph & positive-feedback singularity guard |
| **B22** | Ian Millington — *AI for Games* | 5. Engine Arch & Fair AI | Fair telegraphing, steering smoothness, sim-trace fairness audit |
| **B23** | Robert Nystrom — *Game Programming Patterns* | 5. Engine Arch & Fair AI | Fixed timestep, pooling, command buffer, **Godot kit drift guard** |

---

## 4. Verification Checklist

```bash
python3 -m compileall -q design_v2/verifiers ludus
python3 -W error::ResourceWarning -m unittest design_v2/verifiers/test_ludus_v70_pbr_and_volumetrics.py -v
python3 -m unittest design_v2/verifiers/test_ludus_v819_modular_art_taste_and_hygiene.py -v
python3 -m unittest discover -s design_v2/verifiers -p "test_*.py"
```

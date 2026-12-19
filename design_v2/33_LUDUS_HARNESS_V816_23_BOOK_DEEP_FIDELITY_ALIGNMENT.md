# LUDUS-HARNESS `v8.16` — 23-Book Deep Fidelity Alignment & Scorecard

> **Constitution Compliance (`AGENTS.md`)**: Every runtime helper, mathematical verifier, and scorecard entry in `v8.16` is 100% universal and game-agnostic (zero game-specific branches, zero hardcoded personal paths, zero copyrighted book excerpts).

---

## 1. Executive Summary of `v8.16` Deep-Fidelity Upgrades

Building on the `v6.0` 10-book distillation and `v8.15` consolidation/CLI architecture, **`v8.16`** closes the remaining documentation-to-code fidelity gaps across the full **23-Book Game Engineering & Art Direction Canon** (`13` core foundation books from `design/01_THEORETICAL_AXIOMS_AND_TRACEABILITY.md` + `10` visual/systems distillation books from `design_v2/14_LUDUS_HARNESS_V60_TEN_BOOKS_DISTILLATION_AND_ALIGNMENT.md`):

1. **Lanchester Encounter Attrition Law (`BAL-LANCHESTER-V816-01`)** — *Kramarzewski & De Nucci Ch. 11*:
   - Python gate `audit_lanchester_encounter_balance()` in `design_v2/verifiers/balance_and_level_gate.py` and JS runtime simulator `simulateLanchesterAttrition(sideA, sideB, mode)` in `design_v2/runtime/ludus_economy_balance_kit.js`.
   - Evaluates engagement geometry exponents (`ranged_focus -> 2.0`, `melee_choke -> 1.0`, `hybrid -> 1.5`), combat power $P = N^\alpha \cdot \text{DPS} \cdot \text{EHP}$, power ratio, and closed-form survivor fractions.
   - Hard-blocks impossible stat walls (`LANCHESTER_IMPOSSIBLE_STAT_WALL`, `power_ratio < 0.65`) and warns on trivial boss stomps (`LANCHESTER_TRIVIAL_CLIMAX_STOMP`, `role == "boss"` and `power_ratio > 3.2`).

2. **Verb-Object Elegance, Non-Silent Negative Feedback & Commensurate Scale (`SYS-VERB-V816-01`, Axiom `A04`)** — *Anthropy & Clark Ch. 2; Sylvester Ch. 2*:
   - `audit_verb_object_elegance_and_scale()` blocks low-coupling orphan verbs (`ORPHAN_VERB_LOW_COUPLING`, `< 25%` valid objects) and silent invalid interactions lacking feedback (`SILENT_INVALID_INTERACTION`), and warns when core numeric scales span `> 1000x` (`INCOMMENSURATE_NUMBER_SCALE`).

3. **Positive Feedback Singularity & Flow-Cup Guard (`SYS-FLOW-V816-01`, Axiom `A11`)** — *Sylvester Ch. 5–7; Adams & Dormans*:
   - `audit_feedback_loops_and_flow_cup()` blocks unbounded Morrowind-style positive feedback loops (`MORROWIND_POSITIVE_FEEDBACK_SINGULARITY`, `polarity == "positive"`, `cycle_gain >= 1.0`, `not has_dynamic_friction`) and excessive loss-of-control stuns (`EXCESSIVE_PLAYER_STUN_LOSS_OF_CONTROL`, `> 1.0s`), and warns on decision droughts (`FLOW_CUP_DECISION_DROUGHT`, `> 2.0s`).
   - Runtime `createEconomyGraph().getTelemetry()` adds `inflationGrowthRatioByPool`, `starvationRatio`, and `runawaySingularityDetected` while preserving all existing telemetry keys.

4. **Cascading Certainty DAG & Concentric Hygiene (`SYS-CASC-V816-01`, Axioms `A02` & `A07`)** — *Sylvester Ch. 13; Lemarchand Ch. 10–13*:
   - `audit_cascading_certainty_and_concentric_hygiene()` computes DAG ancestor survival probability $P_{\text{survive}}(u) = c_u \cdot \prod_{d \in \text{ancestors}(u)} c_d$, detects dependency cycles (`DEPENDENCY_CYCLE_DETECTED`), blocks `"production"` stage nodes with $P_{\text{survive}} < 0.50$ (`CASCADING_CERTAINTY_BELOW_050`), and flags `temp_*` / `placeholder_*` / `todo_*` files in non-ignored directories (`LEMARCHAND_TEMP_PLACEHOLDER_HYGIENE`).

5. **23-Book Fidelity Scorecard & Modular Cross-Pillar Wiring (`LOOP-V816-01`)**:
   - `design_v2/verifiers/ludus_v6_triangulation_audit.py` exposes `CANONICAL_23_BOOKS_REGISTRY`, wires all Pillar 6 `SPACE_TIME_LOCK.json` auditors (`lanchester_encounters`, `verb_object_matrix`, `feedback_loops`, `dependency_stack`), probes optional cross-module Pillar 1/3 auditors (`audit_colorblind_palette_and_frame`, `audit_block_color_value_hierarchy`, `audit_gilland_vfx_stagecraft`), emits `book_fidelity_summary` (`books_total: 23`, `books_enforced_in_code: 23`, `coverage_ratio: 1.0`), and prints the 23-Book Fidelity line in Markdown reports while keeping `pillars_total` backward-compatible (`6` non-Godot / `7` Godot).

---

## 2. Complete 23-Book Deep Fidelity Matrix

| ID | Author & Canonical Book | Primary Pillar | Runtime Kits (`design_v2/runtime/`) | Automated Verifier Gates (`design_v2/verifiers/`) |
| :---: | :--- | :--- | :--- | :--- |
| **B01** | **Jesse Schell** — *The Art of Game Design (3e, 2020)* | 6. Balance & Level Arch | `ludus_onboarding_kit.js`, `ludus_economy_balance_kit.js` | `balance_and_level_gate.py`, `ux_audio_a11y_gate.py`, `game_feel_live_probe.py` |
| **B02** | **Tynan Sylvester** — *Designing Games (2013)* | 6. Balance & Level Arch | `ludus_economy_balance_kit.js` | `balance_and_level_gate.py` (`audit_verb_object_elegance_and_scale`, `audit_feedback_loops_and_flow_cup`, `audit_cascading_certainty_and_concentric_hygiene`) |
| **B03** | **Anna Anthropy & Naomi Clark** — *A Game Design Vocabulary (2014)* | 4. UX, Onboarding & A11y | `ludus_onboarding_kit.js`, `ludus_audio_feel_kit.js` | `balance_and_level_gate.py` (`audit_verb_object_elegance_and_scale`), `ux_audio_a11y_gate.py`, `composition_and_silhouette_gate.py` |
| **B04** | **Adam Kramarzewski & Ennio De Nucci** — *Practical Game Design (2e, 2023)* | 6. Balance & Level Arch | `ludus_economy_balance_kit.js` (`simulateLanchesterAttrition`), `ludus_onboarding_kit.js` | `balance_and_level_gate.py` (`audit_lanchester_encounter_balance`, `audit_level_architecture`) |
| **B05** | **Richard Lemarchand** — *A Playful Production Process (2021)* | 4. UX, Onboarding & A11y | `ludus_engine_core_kit.js` | `balance_and_level_gate.py` (`audit_cascading_certainty_and_concentric_hygiene`), `source_bound_selftest_gate.py`, `hd2d_godot_gate.py` |
| **B06** | **Celia Hodent** — *The Gamer's Brain (2e, 2026)* | 4. UX, Onboarding & A11y | `ludus_onboarding_kit.js`, `ludus_one_hand_input.js` | `ux_audio_a11y_gate.py`, `oklch_palette_engine.py` |
| **B07** | **Steve Swink** — *Game Feel (2009)* | 3. Game Feel, VFX & Audio | `ludus_game_feel_kit.js`, `ludus_engine_core_kit.js` | `game_feel_live_probe.py`, `fighting_2d_feel_probe.py`, `vfx_and_style_gate.py` |
| **B08** | **Jonathan Cooper** — *Game Anim (2e, 2021)* | 3. Game Feel, VFX & Audio | `ludus_game_feel_kit.js`, `ludus_skeletal_2d_kit.js`, `godot/hd2d_animated_actor.gd` | `fighting_2d_feel_probe.py`, `craft_and_alignment_gate.py`, `hd2d_godot_gate.py` |
| **B09** | **Richard Williams** — *The Animator's Survival Kit (2001)* | 3. Game Feel, VFX & Audio | `ludus_living_character_kit.js`, `ludus_game_feel_kit.js` | `composition_and_silhouette_gate.py`, `vfx_and_style_gate.py` |
| **B10** | **Joseph Gilland** — *Elemental Magic, Vol. 1 (2009)* | 3. Game Feel, VFX & Audio | `ludus_vfx_kit.js`, `godot/hd2d_particle_vfx_kit.gd` | `vfx_and_style_gate.py`, `craft_and_alignment_gate.py` |
| **B11** | **Bruce Block** — *The Visual Story (3e, 2020)* | 1. Art Direction, Color & Light | `ludus_diorama_lighting_kit.js`, `agx_tonemap_canvas_webgl.js` | `oklch_palette_engine.py`, `art_direction_v5_gate.py`, `visual_cognitive_pacing_verifier.py` |
| **B12** | **Richard Stevens & Dave Raybould** — *The Game Audio Tutorial (2011)* | 3. Game Feel, VFX & Audio | `ludus_audio_feel_kit.js`, `ludus_adaptive_bgm_kit.js` | `vfx_and_style_gate.py`, `ux_audio_a11y_gate.py` |
| **B13** | **Aaron Marks** — *The Complete Guide to Game Audio (3e, 2017)* | 3. Game Feel, VFX & Audio | `ludus_audio_feel_kit.js`, `ludus_adaptive_bgm_kit.js` | `ux_audio_a11y_gate.py`, `hd2d_godot_gate.py` |
| **B14** | **James Gurney** — *Color and Light (2010)* | 1. Art Direction, Color & Light | `ludus_diorama_lighting_kit.js`, `sprite_normal_rim_shader.js` | `oklch_palette_engine.py` (`audit_screenshot_gamut_mask`, `audit_lighting_and_shadow_physics`) |
| **B15** | **Marcos Mateu-Mestre** — *Framed Ink (2010)* | 2. Composition & Silhouettes | `ludus_diorama_lighting_kit.js` | `composition_and_silhouette_gate.py` (`audit_framed_ink_composition`) |
| **B16** | **Frank Thomas & Ollie Johnston** — *The Illusion of Life (1981)* | 2. Composition & Silhouettes | `ludus_living_character_kit.js`, `ludus_game_feel_kit.js` | `composition_and_silhouette_gate.py` (`audit_sprite_sheet_directory`) |
| **B17** | **Mike Mattesi** — *Force: Dynamic Life Drawing (2017)* | 2. Composition & Silhouettes | `ludus_living_character_kit.js`, `ludus_skeletal_2d_kit.js` | `composition_and_silhouette_gate.py` (`audit_sprite_force_and_silhouette`) |
| **B18** | **Michael Azzi** — *Pixel Logic (2020)* | 1. Art Direction, Color & Light | `godot/hd2d_animated_actor.gd` | `north_star_fidelity_gate.py` (`audit_integer_pixel_grid`), `art_direction_v5_gate.py` |
| **B19** | **Christopher W. Totten** — *An Architectural Approach to Level Design (2e, 2019)* | 6. Balance & Level Arch | `ludus_onboarding_kit.js` (`createKishotenketsuDirector`) | `balance_and_level_gate.py` (`audit_level_architecture`) |
| **B20** | **Ian Schreiber & Brenda Romero** — *Game Balance (2021)* | 6. Balance & Level Arch | `ludus_economy_balance_kit.js` | `balance_and_level_gate.py` (`audit_transitive_cost_curve`, `audit_intransitive_payoff_matrix`) |
| **B21** | **Ernest Adams & Joris Dormans** — *Game Mechanics: Advanced Game Design (2012)* | 6. Balance & Level Arch | `ludus_economy_balance_kit.js` (`createEconomyGraph`) | `balance_and_level_gate.py` (`audit_feedback_loops_and_flow_cup`) |
| **B22** | **Ian Millington** — *AI for Games (3e, 2019)* | 5. Engine Arch & Fair AI | `ludus_ai_steering_kit.js` | `ai_and_arch_gate.py` (`audit_sim_trace_fairness`, `audit_ai_and_arch_static`) |
| **B23** | **Robert Nystrom** — *Game Programming Patterns (2014)* | 5. Engine Arch & Fair AI | `ludus_engine_core_kit.js` | `ai_and_arch_gate.py` (`audit_ai_and_arch_static`), `deterministic_replay_fuzzer.py` |

---

## 3. Declarative `SPACE_TIME_LOCK.json` Schema Extensions (`v8.16`)

Any project may opt into the new Pillar 6 deep-fidelity gates simply by declaring any subset of these keys in `SPACE_TIME_LOCK.json`:
- `lanchester_encounters`: `[{"id", "role", "mode", "ally": {"count", "dps", "ehp"}, "enemy": {"count", "dps", "ehp"}}]`
- `verb_object_matrix`: `{"verbs": [...], "objects": [...], "interactions": {verb: {obj: {"valid": bool, "feedback": str}}}, "core_numeric_scales": {name: float}}`
- `feedback_loops`: `{"loops": [{"id", "polarity", "cycle_gain", "has_dynamic_friction"}], "max_player_stun_sec": float, "max_flow_gap_sec": float}`
- `dependency_stack`: `[{"id", "local_certainty", "depends_on": [...], "stage": "prototype" | "production"}]`

---

## 4. Verification Checklist

```bash
python3 -m compileall -q design_v2/verifiers ludus
node --check design_v2/runtime/ludus_economy_balance_kit.js
python3 -m unittest discover -s design_v2/verifiers -p "test_*.py" -v
python3 -m ludus doctor --json
```

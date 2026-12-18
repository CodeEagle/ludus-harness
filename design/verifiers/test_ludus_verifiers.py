#!/usr/bin/env python3
"""
Comprehensive unittest suite for LUDUS-HARNESS deterministic symbolic verifiers.

Verifies:
  1. Benchmark valid_vertical_slice_bundle.json passes 100% of all 45 gates across 7 modules (0 HARD_BLOCK, 0 WARN).
  2. Benchmark defective_anti_pattern_bundle.json triggers all 45 Gate IDs and accurately detects all 18+ canonical
     anti-patterns from the 13 game R&D reference books with actionable remediation diagnostics.
  3. Targeted mathematical & state-machine boundary cases (DAG cycle detection, WARN bands, all 8 dark patterns,
     2-player game-theoretic Nash equilibrium solver, directed cycle gain detector, and CLI subcommands).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import ludus_harness_cli as harness  # noqa: E402


CLI_PATH = VERIFIERS_DIR / "ludus_harness_cli.py"
VALID_BUNDLE_PATH = VERIFIERS_DIR / "examples" / "valid_vertical_slice_bundle.json"
DEFECTIVE_BUNDLE_PATH = VERIFIERS_DIR / "examples" / "defective_anti_pattern_bundle.json"

ALL_45_EXPECTED_GATES = sorted(
    [f"SYS-GATE-{i:02d}" for i in range(1, 9)]
    + [f"UX-GATE-{i:02d}" for i in range(1, 11)]
    + [f"FEEL-GATE-{i:02d}" for i in range(1, 9)]
    + [f"VIS-GATE-{i:02d}" for i in range(1, 7)]
    + [f"AUD-GATE-{i:02d}" for i in range(1, 11)]
    + [f"GOV-GATE-{i:02d}" for i in range(1, 4)]
)


class TestLudusHarnessVerifiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.valid_bundle = harness.load_bundle(VALID_BUNDLE_PATH)
        cls.defective_bundle = harness.load_bundle(DEFECTIVE_BUNDLE_PATH)

    # ------------------------------------------------------------------
    # 1. Benchmark Valid Vertical Slice Bundle (100% PASS)
    # ------------------------------------------------------------------

    def test_valid_vertical_slice_passes_all_modules_zero_findings(self) -> None:
        verdict = harness.verify_all(self.valid_bundle)
        self.assertEqual(verdict.overall_status, harness.STATUS_PASS)
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.total_hard_blocks, 0)
        self.assertEqual(verdict.total_warnings, 0)
        self.assertEqual(verdict.failed_gate_ids, [])
        self.assertEqual(verdict.warn_gate_ids, [])

        checked_union = sorted(
            {gid for mod in verdict.modules.values() for gid in mod.checked_gates}
        )
        self.assertEqual(checked_union, ALL_45_EXPECTED_GATES)

        for mod_name, mod_verdict in verdict.modules.items():
            with self.subTest(module=mod_name):
                self.assertEqual(mod_verdict.status, harness.STATUS_PASS)
                self.assertEqual(mod_verdict.hard_block_count, 0)
                self.assertEqual(mod_verdict.warn_count, 0)

    def test_valid_bundle_exact_symbolic_simulation_metrics(self) -> None:
        verdict = harness.verify_all(self.valid_bundle)

        # Module 1: Cascading certainty product math
        dep_metrics = verdict.modules["dependency_and_scope"].metrics
        certs = dep_metrics["cascading_certainties"]
        self.assertAlmostEqual(certs["core_3cs_locomotion"], 0.95, places=5)
        self.assertAlmostEqual(certs["radium_charge_verbs"], 0.95 * 0.92, places=5)
        self.assertAlmostEqual(certs["magnetic_tether_combat"], 0.95 * 0.92 * 0.88, places=5)
        self.assertAlmostEqual(certs["hazard_chain_ecology"], 0.95 * 0.92 * 0.88 * 0.80, places=5)
        self.assertAlmostEqual(
            certs["deep_dynasty_diplomacy"], 0.95 * 0.92 * 0.88 * 0.80 * 0.45, places=5
        )
        self.assertLess(certs["deep_dynasty_diplomacy"], 0.50)
        self.assertEqual(dep_metrics["total_remaining_hours"], 21.0)

        # Module 2: Verb coupling & Moment of Inversion
        gram_metrics = verdict.modules["verb_scene_grammar"].metrics
        for vid, ratio in gram_metrics["verb_coupling_ratios"].items():
            self.assertGreaterEqual(ratio, 0.25, msg=f"Verb {vid} below 0.25 coupling")
        self.assertEqual(gram_metrics["moments_of_inversion_count"], 1)

        # Module 3: Zero pure Nash equilibrium (row_maximin < col_minimax)
        bal_metrics = verdict.modules["balance_and_economy"].metrics
        self.assertEqual(bal_metrics["pure_nash_equilibria"], [])
        self.assertLess(bal_metrics["row_maximin"], bal_metrics["col_minimax"])

        # Module 6: Block dual-graph correlation & SoundCue combinatorial explosion
        av_metrics = verdict.modules["audiovisual_structure"].metrics
        self.assertGreaterEqual(av_metrics["pearson_r"], 0.85)
        self.assertGreaterEqual(av_metrics["spearman_rho"], 0.85)
        self.assertFalse(av_metrics["premature_climax_peak"])
        self.assertEqual(av_metrics["sound_cue_cardinalities"]["SC_Footstep_Basalt_Heel_x_Toe"], 16)
        self.assertEqual(av_metrics["sound_cue_cardinalities"]["SC_Chisel_Impact_Layered"], 18)

    # ------------------------------------------------------------------
    # 2. Defective Anti-Pattern Bundle (Exact Detection of All 18+ Anti-Patterns)
    # ------------------------------------------------------------------

    def test_defective_bundle_triggers_all_45_gates_and_all_7_modules(self) -> None:
        verdict = harness.verify_all(self.defective_bundle)
        self.assertEqual(verdict.overall_status, harness.STATUS_HARD_BLOCK)
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.failed_gate_ids, ALL_45_EXPECTED_GATES)

        for mod_name, mod_verdict in verdict.modules.items():
            with self.subTest(module=mod_name):
                self.assertEqual(mod_verdict.status, harness.STATUS_HARD_BLOCK)
                self.assertGreater(mod_verdict.hard_block_count, 0)
                for finding in mod_verdict.findings:
                    self.assertTrue(finding.gate_id)
                    self.assertTrue(finding.remediation.strip())
                    self.assertTrue(finding.theory_anchor.strip())

    def test_defective_bundle_detects_each_seeded_anti_pattern_by_rule_and_gate(self) -> None:
        verdict = harness.verify_all(self.defective_bundle)
        all_findings = [
            f for mod in verdict.modules.values() for f in mod.findings
        ]
        by_rule = {(f.gate_id, f.rule_code): f for f in all_findings}

        expected_anti_patterns = [
            # 1. Cascading certainty < 0.50 premature mass production + S1 Act 1 tutorial + Crunch + Granularity
            ("SYS-GATE-01", "PREMATURE_PRODUCTION_LOW_CASCADING_CERTAINTY"),
            ("SYS-GATE-01", "NON_DISCRETE_TASK_GRANULARITY"),
            ("SYS-GATE-01", "CRUNCH_WEEKLY_HOURS_CLIFF"),
            ("SYS-GATE-01", "VERTICAL_SLICE_ON_ACT1_OPENING_TUTORIAL"),
            # 2. Orphan verb (<0.25) & NULL collision feedback & missing zero-cost fallback
            ("SYS-GATE-02", "ORPHAN_VERB_LOW_COUPLING_RATIO"),
            ("SYS-GATE-02", "NULL_VERB_OBJECT_COLLISION_FEEDBACK"),
            ("SYS-GATE-03", "MISSING_ZERO_COST_FALLBACK_VERB"),
            # 3. Teach-by-death & Sargent popup, unintroduced layered object, single-rule AI blob, dead-end reward
            ("SYS-GATE-03", "TEACH_BY_DEATH_ON_LETHAL_INTRO"),
            ("SYS-GATE-03", "SARGENT_TUTORIAL_PURE_TEXT_POPUP"),
            ("SYS-GATE-04", "LAYERED_SCENE_UNINTRODUCED_OBJECTS"),
            ("SYS-GATE-04", "SINGLE_AI_RULE_SWARM_COLLAPSE"),
            ("SYS-GATE-04", "MISSING_MOMENT_OF_INVERSION"),
            ("SYS-GATE-08", "DEAD_END_REWARD_NO_CORE_LOOP_RETURN"),
            # 4. Unique pure-strategy Nash equilibrium & Morrowind positive feedback > 1.0 & S4 multi-param
            ("SYS-GATE-05", "UNIQUE_PURE_NASH_DEGENERATE_STRATEGY"),
            ("SYS-GATE-06", "MORROWIND_POSITIVE_FEEDBACK_SINGULARITY"),
            ("SYS-GATE-07", "LOCKED_IDENTITY_KNOB_TAMPERED"),
            ("SYS-GATE-07", "S4_POSTPROD_MULTI_VARIABLE_PATCH"),
            # 5. Working memory > 3 chunks, adjacent Difficult tutorials, Streak-reset dark pattern
            ("UX-GATE-01", "MISSING_INVALID_INPUT_FEEDBACK_STATE"),
            ("UX-GATE-02", "WORKING_MEMORY_CHUNK_OVERLOAD"),
            ("UX-GATE-03", "DUAL_PHONOLOGICAL_LOOP_COLLISION"),
            ("UX-GATE-07", "ADJACENT_DIFFICULT_ONBOARDING_NODES"),
            ("UX-GATE-08", "BENEVOLENCE_DARK_PATTERN_VETO"),
            ("UX-GATE-09", "VR_CYBERSICKNESS_FPS_BELOW_90"),
            ("UX-GATE-10", "AUTOMATION_BIAS_MISSING_HUMAN_PLAYTEST"),
            # 6. 140ms sticky startup, hitstop on miss, 12f enemy sneak attack, bone camera pitch drift, 12f smoke occlusion, temp_player
            ("FEEL-GATE-01", "INPUT_TO_MOTION_LATENCY_OVER_100MS"),
            ("FEEL-GATE-02", "ADSR_LOCOMOTION_OR_WALL_FRICTION_BREACH"),
            ("FEEL-GATE-03", "JUMP_ENVELOPE_OR_BUFFER_OUT_OF_BOUNDS"),
            ("FEEL-GATE-04", "PLAYER_COMBAT_FRAME_OR_MISS_HITSTOP_BREACH"),
            ("FEEL-GATE-05", "PVE_ENEMY_UNREACTABLE_SNEAK_TELEGRAPH"),
            ("FEEL-GATE-06", "CAMERA_BONE_PITCH_DRIFT_OR_CONTROL_SNATCH"),
            ("FEEL-GATE-07", "HITBOX_ASYMMETRY_OR_GILLAND_VFX_OCCLUSION_BREACH"),
            ("FEEL-GATE-08", "TEMP_NAMING_OR_DEFAULT_SKYBOX_HYGIENE_BREACH"),
            # 7. Premature visual contrast climax + fast-cut cross-quadrant jump + 3-variant footsteps + 800 RPM single-shot voice explosion
            ("VIS-GATE-01", "VISUAL_INTENSITY_DECORRELATION_OR_PREMATURE_CLIMAX"),
            ("VIS-GATE-04", "FAST_CUT_CROSS_QUADRANT_EYE_TRACE_JUMP"),
            ("AUD-GATE-06", "REPETITIVE_SOUNDCUE_LOW_CARDINALITY"),
            ("AUD-GATE-07", "HIGH_RPM_SINGLE_SHOT_VOICE_STARVATION"),
            # 8. RING_1_AUTHOR illegally marking Fixed + Wave 1/2 freeze breach + RC soak timer unreset
            ("GOV-GATE-01", "AUTHOR_PRIVILEGE_ESCALATION_ON_BUG_STATUS"),
            ("GOV-GATE-02", "WAVE_1_ART_AUDIO_WRITE_FREEZE_VIOLATION"),
            ("GOV-GATE-02", "WAVE_2_DESIGN_SCRIPT_WRITE_FREEZE_VIOLATION"),
            ("GOV-GATE-03", "RC_SOAK_CLOCK_NOT_RESET_ON_CODE_CHANGE"),
        ]

        for gate_id, rule_code in expected_anti_patterns:
            with self.subTest(gate_id=gate_id, rule_code=rule_code):
                self.assertIn(
                    (gate_id, rule_code),
                    by_rule,
                    msg=f"Expected ({gate_id}, {rule_code}) not detected!",
                )
                self.assertEqual(by_rule[(gate_id, rule_code)].severity, harness.SEVERITY_HARD_BLOCK)

        # Check specific numerical measurements on key anti-patterns
        self.assertEqual(
            by_rule[("FEEL-GATE-01", "INPUT_TO_MOTION_LATENCY_OVER_100MS")].measured, 140.0
        )
        self.assertEqual(
            by_rule[("FEEL-GATE-05", "PVE_ENEMY_UNREACTABLE_SNEAK_TELEGRAPH")].measured, 12
        )
        self.assertIn(
            "temp_player",
            by_rule[("FEEL-GATE-08", "TEMP_NAMING_OR_DEFAULT_SKYBOX_HYGIENE_BREACH")].measured[
                "illegal_temp_names"
            ],
        )
        self.assertEqual(
            by_rule[("AUD-GATE-06", "REPETITIVE_SOUNDCUE_LOW_CARDINALITY")].measured[
                "combinatorial_cardinality"
            ],
            3,
        )
        self.assertEqual(
            by_rule[("AUD-GATE-07", "HIGH_RPM_SINGLE_SHOT_VOICE_STARVATION")].measured["rpm"],
            800.0,
        )

    # ------------------------------------------------------------------
    # 3. Targeted Mathematical & Edge-Case Boundary Tests
    # ------------------------------------------------------------------

    def test_dependency_cycle_detection_triggers_sys_gate_01(self) -> None:
        mutated = copy.deepcopy(self.valid_bundle)
        mutated["dependency_and_scope"]["dependency_stack"] = [
            {"module_id": "mod_a", "depends_on": ["mod_c"], "local_certainty": 0.95, "allocation_stage": "GREYBOX_PROTOTYPE"},
            {"module_id": "mod_b", "depends_on": ["mod_a"], "local_certainty": 0.95, "allocation_stage": "GREYBOX_PROTOTYPE"},
            {"module_id": "mod_c", "depends_on": ["mod_b"], "local_certainty": 0.95, "allocation_stage": "GREYBOX_PROTOTYPE"},
        ]
        res = harness.verify_dependency_and_scope(mutated)
        self.assertEqual(res.status, harness.STATUS_HARD_BLOCK)
        codes = {f.rule_code for f in res.findings}
        self.assertIn("DEPENDENCY_CYCLE_DETECTED", codes)

    def test_feel_latency_and_telegraph_warn_bands(self) -> None:
        mutated = copy.deepcopy(self.valid_bundle)
        # 66.7ms is in (50ms, 100ms] -> WARN, not HARD_BLOCK
        mutated["feel_anim_vfx"]["input_to_motion_ms"] = 66.7
        # 20 frames is in [18, 24) -> WARN, not HARD_BLOCK
        mutated["feel_anim_vfx"]["pve_enemy_heavy_attacks"][0]["telegraph_frames"] = 20
        res = harness.verify_60fps_feel_anim_vfx(mutated)
        self.assertEqual(res.status, harness.STATUS_WARN)
        self.assertEqual(res.hard_block_count, 0)
        self.assertEqual(res.warn_count, 2)
        self.assertEqual(res.warn_gate_ids, ["FEEL-GATE-01", "FEEL-GATE-05"])

    def test_all_eight_dark_patterns_individually_trigger_ux_gate_08_veto(self) -> None:
        for pattern in sorted(harness.FORBIDDEN_DARK_PATTERNS):
            with self.subTest(dark_pattern=pattern):
                mutated = copy.deepcopy(self.valid_bundle)
                mutated["cognitive_ux_and_ethics"]["ethics_and_safety"][
                    "detected_dark_patterns"
                ] = [pattern]
                res = harness.verify_cognitive_ux_and_ethics(mutated)
                self.assertEqual(res.status, harness.STATUS_HARD_BLOCK)
                self.assertIn("UX-GATE-08", res.failed_gate_ids)

    def test_matching_pennies_passes_while_dominant_matrix_blocks(self) -> None:
        mutated = copy.deepcopy(self.valid_bundle)
        mutated["balance_and_economy"]["core_combat_payoff_matrix"] = {
            "row_strategies": ["Breach_Front", "Flank_Tunnel"],
            "col_strategies": ["Hold_Front", "Guard_Tunnel"],
            "row_payoffs": [[1.0, -1.0], [-1.0, 1.0]],
        }
        res_mp = harness.verify_balance_and_economy(mutated)
        self.assertEqual(res_mp.status, harness.STATUS_PASS)
        self.assertEqual(res_mp.metrics["pure_nash_equilibria"], [])

        # Strictly dominant row 0 & col 1 -> unique saddle point
        mutated["balance_and_economy"]["core_combat_payoff_matrix"]["row_payoffs"] = [
            [3.0, 2.0],
            [1.0, 0.0],
        ]
        res_dom = harness.verify_balance_and_economy(mutated)
        self.assertEqual(res_dom.status, harness.STATUS_HARD_BLOCK)
        self.assertIn("SYS-GATE-05", res_dom.failed_gate_ids)

    def test_cli_verify_all_and_subcommands_end_to_end(self) -> None:
        # 1. verify-all --json on valid bundle -> exit 0
        proc_ok = subprocess.run(
            [
                sys.executable,
                str(CLI_PATH),
                "verify-all",
                "--bundle",
                str(VALID_BUNDLE_PATH),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_ok.returncode, 0, msg=proc_ok.stderr)
        payload_ok = json.loads(proc_ok.stdout)
        self.assertEqual(payload_ok["overall_status"], "PASS")
        self.assertEqual(payload_ok["total_hard_blocks"], 0)

        # 2. verify-all --json on defective bundle -> exit 1
        proc_bad = subprocess.run(
            [
                sys.executable,
                str(CLI_PATH),
                "verify-all",
                "--bundle",
                str(DEFECTIVE_BUNDLE_PATH),
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_bad.returncode, 1)
        payload_bad = json.loads(proc_bad.stdout)
        self.assertEqual(payload_bad["overall_status"], "HARD_BLOCK")
        self.assertEqual(payload_bad["failed_gate_ids"], ALL_45_EXPECTED_GATES)

        # 3. All 7 individual subcommands exit 0 on valid bundle
        subcommands = [
            "verify-dependency",
            "verify-grammar",
            "verify-balance",
            "verify-cognitive-ux",
            "verify-feel",
            "verify-audiovisual",
            "verify-governance",
        ]
        for cmd in subcommands:
            with self.subTest(subcommand=cmd):
                sub_proc = subprocess.run(
                    [
                        sys.executable,
                        str(CLI_PATH),
                        cmd,
                        "--bundle",
                        str(VALID_BUNDLE_PATH),
                        "--json",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(sub_proc.returncode, 0, msg=sub_proc.stderr)
                sub_data = json.loads(sub_proc.stdout)
                self.assertEqual(sub_data["status"], "PASS")


if __name__ == "__main__":
    unittest.main()

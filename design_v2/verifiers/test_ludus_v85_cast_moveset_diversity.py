#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.5 — Regression & Anti-Goodhart Tests for:
  1. `verifiers/cast_moveset_diversity_gate.py` (`CAST-MOVESET-DIVERSITY-01`)
  2. `foundry/blender_turntable_video_renderer.py` (`_resolve_clip_frame_eval` &
     `_resolve_showcase_config` declarative showcase contract, zero hardcoded actions)
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

VERIFIERS_DIR = Path(__file__).resolve().parent
FOUNDRY_DIR = VERIFIERS_DIR.parent / "foundry"
for _p in (VERIFIERS_DIR, FOUNDRY_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from anim_biomechanics_gate import audit_character_biomechanics
from blender_turntable_video_renderer import (
    _resolve_clip_frame_eval,
    _resolve_showcase_config,
)
from cast_moveset_diversity_gate import (
    GATE_ID,
    evaluate_cast_moveset_diversity,
    main as gate_cli_main,
)
from gltf_character_foundry import (
    BODY_BUILD_PRESETS,
    CHOREO_POSE_PRESETS,
    COMBAT_ACTION_CHOREO_PRESETS,
    STAGE_PROP_TYPES,
    STANDING_IDLE_CHOREO_PRESETS,
    _sample_choreo_keyframes,
)


def _make_role_manifest(
    name: str,
    archetype: str,
    *,
    idle_actions: List[str],
    attack_actions: List[str],
    skill_actions: List[str],
    extra_utility_count: int = 4,
    include_basic_loco: bool = True,
) -> Dict[str, Any]:
    """Synthesize a clean, game-agnostic character atlas manifest for unit testing."""
    anims: Dict[str, Any] = {}

    def _add_clip(cname: str, category: str, src_act: str, *, loop: bool = False) -> None:
        anims[cname] = {
            "row": len(anims),
            "fps": 12,
            "loop": loop,
            "category": category,
            "label": cname.replace("_", " ").title(),
            "frame_count": 2,
            "frames": [
                {"index": 0, "duration_frames": 4, "source_action": src_act, "frame_t": 0.1},
                {"index": 1, "duration_frames": 4, "source_action": src_act, "frame_t": 0.6},
            ],
        }

    # Idle variants
    for idx, act in enumerate(idle_actions):
        cname = "idle" if idx == 0 else f"idle_var_{idx}"
        _add_clip(cname, "idle", act, loop=True)

    # Basic locomotion & survival
    if include_basic_loco:
        for cname, act in (
            ("walk", f"{archetype}_Walk"),
            ("run", f"{archetype}_Run"),
            ("jump", f"{archetype}_Jump"),
            ("fall", f"{archetype}_Fall"),
            ("land", f"{archetype}_Land"),
            ("hit", f"{archetype}_Hit"),
            ("dead", f"{archetype}_Dead"),
        ):
            _add_clip(cname, "locomotion" if cname in {"walk", "run", "jump", "fall", "land"} else "defense", act)

    # Attacks
    for idx, act in enumerate(attack_actions, start=1):
        _add_clip(f"combo_{idx}", "attack", act)

    # Skills
    for idx, act in enumerate(skill_actions, start=1):
        _add_clip(f"skill_{idx}", "skill", act)

    # Utility / social / defense identity actions
    for idx in range(extra_utility_count):
        cat = "utility" if idx % 2 == 0 else "social"
        _add_clip(f"work_action_{idx + 1}", cat, f"{archetype}_Work_{idx + 1}")

    return {
        "schema": "ludus.actor_atlas.v2",
        "name": name,
        "motion_archetype": archetype,
        "motion_archetype_label": f"{archetype.upper()} ROLE",
        "animations": anims,
    }


class TestCastMovesetDiversityGate(unittest.TestCase):
    def _build_diverse_cast(self) -> List[Dict[str, Any]]:
        return [
            _make_role_manifest(
                "actor_alpha",
                "blade_duelist",
                idle_actions=["Sword_Idle_Ready", "Sword_Idle_Calm", "Sword_Meditate"],
                attack_actions=["Sword_Slash_A", "Sword_Slash_B", "Sword_Thrust", "Sword_Spin"],
                skill_actions=["Sword_Draw_Dash", "Sword_Parry_Counter", "Sword_Arc_Wave"],
                extra_utility_count=4,
            ),
            _make_role_manifest(
                "actor_beta",
                "stealth_hacker",
                idle_actions=["Crouch_Idle_Loop", "Holo_Deck_Idle", "Lean_Scan_Idle"],
                attack_actions=["Dagger_Jab", "Dagger_Backstab", "Shock_Tap", "Pistol_Hipfire"],
                skill_actions=["Holo_Breach_Cast", "Holo_Overload", "Stealth_Cloak_Drop"],
                extra_utility_count=4,
            ),
            _make_role_manifest(
                "actor_gamma",
                "riot_vanguard",
                idle_actions=["Shield_Guard_Idle", "Heavy_Stance_Idle", "Buckler_Check_Idle"],
                attack_actions=["Shield_Bash", "Baton_Overhead", "Baton_Sweep", "Shotgun_Blast"],
                skill_actions=["Shield_Wall_Plant", "Shockwave_Slam", "Tactical_Taunt"],
                extra_utility_count=4,
            ),
            _make_role_manifest(
                "actor_delta",
                "field_mechanic",
                idle_actions=["Wrench_Idle", "Inspect_Blueprint_Idle", "Toolbelt_Stretch"],
                attack_actions=["Wrench_Swing", "Wrench_Slam", "Rivet_Shot", "Torch_Sweep"],
                skill_actions=["Turret_Deploy", "Repair_Pulse", "Overclock_Burst"],
                extra_utility_count=4,
            ),
        ]

    # ---- 1. Positive: Diverse multi-archetype cast passes ----
    def test_diverse_multi_archetype_cast_passes(self) -> None:
        cast = self._build_diverse_cast()
        res = evaluate_cast_moveset_diversity(cast)
        self.assertEqual(res["gate"], GATE_ID)
        self.assertTrue(res["passed"], f"Expected diverse cast to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertEqual(res["metrics"]["cast_size"], 4)
        self.assertEqual(res["metrics"]["unique_archetype_count"], 4)
        self.assertEqual(res["metrics"]["required_unique_archetypes"], 3)
        self.assertEqual(res["metrics"]["max_cross_archetype_core_overlap"], 0.0)
        for name in ("actor_alpha", "actor_beta", "actor_gamma", "actor_delta"):
            cm = res["metrics"]["characters"][name]
            self.assertGreaterEqual(cm["total_clips"], 20)
            self.assertGreaterEqual(cm["idle_variant_count"], 3)
            self.assertGreaterEqual(cm["signature_action_count"], 6)

    # ---- 2. Positive: Moderate legitimate shared actions across distinct archetypes still pass ----
    def test_moderate_shared_actions_below_threshold_passes(self) -> None:
        a = _make_role_manifest(
            "actor_one",
            "tactical_marksman",
            idle_actions=["Idle_Loop", "Rifle_Idle_Aim", "Rifle_Check"],
            attack_actions=["Pistol_Shoot", "Rifle_Burst", "Rifle_Snipe", "Rifle_Butt_Strike"],
            skill_actions=["Scope_Focus", "Flash_Grenade", "Suppressive_Fire"],
            extra_utility_count=4,
        )
        b = _make_role_manifest(
            "actor_two",
            "street_brawler",
            idle_actions=["Idle_Loop", "Boxing_Idle", "Knuckle_Crack"],
            attack_actions=["Pistol_Shoot", "Punch_Left", "Punch_Right", "Uppercut_Heavy"],
            skill_actions=["Shoulder_Charge", "Guard_Break", "Adrenaline_Roar"],
            extra_utility_count=4,
        )
        res = evaluate_cast_moveset_diversity([a, b])
        self.assertTrue(res["passed"], f"Expected moderate shared actions (2/10 = 0.20) to pass: {res}")
        self.assertAlmostEqual(res["metrics"]["max_cross_archetype_core_overlap"], 0.2, places=3)

    # ---- 3. Negative: Copy-pasted identical moveset with fake distinct archetype fails ----
    def test_rejects_copypasted_moveset_across_distinct_archetypes(self) -> None:
        orig = _make_role_manifest(
            "actor_a",
            "archetype_alpha",
            idle_actions=["Idle_A", "Idle_B", "Idle_C"],
            attack_actions=["Atk_1", "Atk_2", "Atk_3", "Atk_4"],
            skill_actions=["Skill_1", "Skill_2", "Skill_3"],
            extra_utility_count=4,
        )
        clone = _make_role_manifest(
            "actor_b",
            "archetype_beta",
            idle_actions=["Idle_A", "Idle_B", "Idle_C"],
            attack_actions=["Atk_1", "Atk_2", "Atk_3", "Atk_4"],
            skill_actions=["Skill_1", "Skill_2", "Skill_3"],
            extra_utility_count=4,
        )
        res = evaluate_cast_moveset_diversity([orig, clone])
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("CAST_COPYPASTED_MOVESET" in v for v in res["violations"]),
            f"Expected CAST_COPYPASTED_MOVESET violation, got: {res}",
        )
        self.assertEqual(res["metrics"]["max_cross_archetype_core_overlap"], 1.0)

    # ---- 4. Negative: Shallow repertoire (<20 clips, <3 idles, <6 signature actions, missing archetype) ----
    def test_rejects_shallow_repertoire_and_missing_archetype(self) -> None:
        shallow = _make_role_manifest(
            "actor_shallow",
            "",
            idle_actions=["Idle_Only_One", "Idle_Second"],
            attack_actions=["Atk_1", "Atk_2"],
            skill_actions=["Skill_1"],
            extra_utility_count=1,
        )
        res = evaluate_cast_moveset_diversity([shallow])
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("CAST_MISSING_MOTION_ARCHETYPE", joined)
        self.assertIn("CAST_SHALLOW_REPERTOIRE", joined)
        self.assertIn("CAST_INSUFFICIENT_IDLE_VARIANTS", joined)
        self.assertIn("CAST_INSUFFICIENT_SIGNATURE_ACTIONS", joined)

    # ---- 5. Negative: Idle-padding anti-Goodhart check ----
    def test_rejects_idle_padded_repertoire_with_few_signature_actions(self) -> None:
        padded = _make_role_manifest(
            "actor_padded",
            "sleepy_npc",
            idle_actions=[f"Idle_Act_{i}" for i in range(14)],
            attack_actions=["Punch_1"],
            skill_actions=[],
            extra_utility_count=1,
        )
        res = evaluate_cast_moveset_diversity([padded])
        self.assertFalse(res["passed"])
        self.assertGreaterEqual(res["metrics"]["characters"]["actor_padded"]["total_clips"], 20)
        self.assertTrue(
            any("CAST_INSUFFICIENT_SIGNATURE_ACTIONS" in v for v in res["violations"]),
            f"Expected CAST_INSUFFICIENT_SIGNATURE_ACTIONS for idle-padded manifest, got: {res}",
        )

    # ---- 6. Negative: Cast-wide low unique archetype count ----
    def test_rejects_low_unique_archetype_diversity(self) -> None:
        # 5 characters sharing only 2 archetypes -> required = min(6, max(2, ceil(3.0))) = 3
        cast = [
            _make_role_manifest(
                f"actor_{i}",
                "archetype_one" if i < 3 else "archetype_two",
                idle_actions=[f"Idle_{i}_1", f"Idle_{i}_2", f"Idle_{i}_3"],
                attack_actions=[f"Atk_{i}_1", f"Atk_{i}_2", f"Atk_{i}_3", f"Atk_{i}_4"],
                skill_actions=[f"Skill_{i}_1", f"Skill_{i}_2", f"Skill_{i}_3"],
                extra_utility_count=4,
            )
            for i in range(5)
        ]
        res = evaluate_cast_moveset_diversity(cast)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("CAST_LOW_ARCHETYPE_DIVERSITY" in v for v in res["violations"]),
            f"Expected CAST_LOW_ARCHETYPE_DIVERSITY, got: {res}",
        )
        self.assertEqual(res["metrics"]["unique_archetype_count"], 2)
        self.assertEqual(res["metrics"]["required_unique_archetypes"], 3)

    # ---- 7. CLI end-to-end test (--manifests + --json-out) ----
    def test_cli_manifests_and_json_out(self) -> None:
        cast = self._build_diverse_cast()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = []
            for m in cast:
                p = root / f"{m['name']}_atlas.json"
                p.write_text(json.dumps(m), encoding="utf-8")
                paths.append(str(p))
            out_json = root / "reports" / "diversity_report.json"

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = gate_cli_main(["--manifests", *paths, "--json-out", str(out_json)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_json.is_file())
            saved = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], GATE_ID)
            self.assertEqual(saved["metrics"]["cast_size"], 4)

    # ---- 8. Positive v8.6: Distinct choreo_pose idles & joint_angles L1 >= 22 deg pass ----
    def test_v86_distinct_choreo_idles_and_joint_l1_pass(self) -> None:
        a = _make_role_manifest(
            "actor_stoic",
            "stoic_enforcer",
            idle_actions=["Idle_Loop", "Idle_Calm", "Idle_Scan"],
            attack_actions=["Atk_A1", "Atk_A2", "Atk_A3", "Atk_A4"],
            skill_actions=["Skill_A1", "Skill_A2", "Skill_A3"],
        )
        b = _make_role_manifest(
            "actor_idol",
            "stage_idol",
            idle_actions=["Idle_Loop", "Idle_Dance", "Idle_Wave"],
            attack_actions=["Atk_B1", "Atk_B2", "Atk_B3", "Atk_B4"],
            skill_actions=["Skill_B1", "Skill_B2", "Skill_B3"],
        )
        a["body_build"] = "broad_bruiser"
        b["body_build"] = "slim_female"
        a["animations"]["idle"]["choreo_pose"] = "arms_crossed_stoic"
        b["animations"]["idle"]["choreo_pose"] = "idol_hip_pop_mic"
        for fr in a["animations"]["idle"]["frames"]:
            fr["joint_angles"] = {
                "knee_l_deg": 6.0, "knee_r_deg": 7.0,
                "elbow_l_deg": 112.0, "elbow_r_deg": 114.0,
                "shoulder_raise_l_deg": 32.0, "shoulder_raise_r_deg": 34.0,
            }
        for fr in b["animations"]["idle"]["frames"]:
            fr["joint_angles"] = {
                "knee_l_deg": 5.0, "knee_r_deg": 11.0,
                "elbow_l_deg": 94.0, "elbow_r_deg": 128.0,
                "shoulder_raise_l_deg": 48.0, "shoulder_raise_r_deg": 78.0,
            }
        res = evaluate_cast_moveset_diversity([a, b])
        self.assertTrue(res["passed"], f"Expected distinct choreo idles & L1 >= 22deg to pass: {res}")
        self.assertEqual(res["metrics"]["max_chars_sharing_primary_idle_signature"], 1)
        self.assertGreaterEqual(res["metrics"]["min_primary_idle_joint_l1_deg"], 22.0)

    # ---- 9. Negative v8.6: >2 characters sharing identical primary idle signature ----
    def test_v86_rejects_more_than_two_chars_sharing_primary_idle_signature(self) -> None:
        cast = [
            _make_role_manifest(
                f"actor_rep_{i}",
                f"archetype_{i}",
                idle_actions=["Idle_Talking_Loop", f"Idle_Sub_{i}_A", f"Idle_Sub_{i}_B"],
                attack_actions=[f"Atk_{i}_1", f"Atk_{i}_2", f"Atk_{i}_3", f"Atk_{i}_4"],
                skill_actions=[f"Skill_{i}_1", f"Skill_{i}_2", f"Skill_{i}_3"],
            )
            for i in range(3)
        ]
        res = evaluate_cast_moveset_diversity(cast)
        self.assertFalse(res["passed"])
        self.assertEqual(res["metrics"]["max_chars_sharing_primary_idle_signature"], 3)
        self.assertTrue(
            any("CAST_REPEATED_PRIMARY_IDLE_SIGNATURE" in v for v in res["violations"]),
            f"Expected CAST_REPEATED_PRIMARY_IDLE_SIGNATURE, got: {res}",
        )

    # ---- 10. Negative v8.6: Indistinct 3D primary idle joint angles (L1 < 22 deg) ----
    def test_v86_rejects_indistinct_primary_idle_joint_angles(self) -> None:
        a = _make_role_manifest(
            "actor_twin_1",
            "role_one",
            idle_actions=["Idle_A", "Idle_A2", "Idle_A3"],
            attack_actions=["Atk_A1", "Atk_A2", "Atk_A3", "Atk_A4"],
            skill_actions=["Skill_A1", "Skill_A2", "Skill_A3"],
        )
        b = _make_role_manifest(
            "actor_twin_2",
            "role_two",
            idle_actions=["Idle_B", "Idle_B2", "Idle_B3"],
            attack_actions=["Atk_B1", "Atk_B2", "Atk_B3", "Atk_B4"],
            skill_actions=["Skill_B1", "Skill_B2", "Skill_B3"],
        )
        # Almost identical 3D joint angles (L1 = 6.0 deg < 22.0 deg) despite different signature labels!
        for fr in a["animations"]["idle"]["frames"]:
            fr["joint_angles"] = {
                "knee_l_deg": 8.0, "knee_r_deg": 9.0,
                "elbow_l_deg": 24.0, "elbow_r_deg": 25.0,
                "shoulder_raise_l_deg": 14.0, "shoulder_raise_r_deg": 15.0,
            }
        for fr in b["animations"]["idle"]["frames"]:
            fr["joint_angles"] = {
                "knee_l_deg": 9.0, "knee_r_deg": 10.0,
                "elbow_l_deg": 25.0, "elbow_r_deg": 26.0,
                "shoulder_raise_l_deg": 15.0, "shoulder_raise_r_deg": 16.0,
            }
        res = evaluate_cast_moveset_diversity([a, b])
        self.assertFalse(res["passed"])
        self.assertLess(res["metrics"]["min_primary_idle_joint_l1_deg"], 22.0)
        self.assertTrue(
            any("CAST_INDISTINCT_PRIMARY_IDLE_POSE" in v for v in res["violations"]),
            f"Expected CAST_INDISTINCT_PRIMARY_IDLE_POSE, got: {res}",
        )

    # ---- 11. Proportional v8.6 primary idle signature scaling across 28-character cast ----
    def test_v86_primary_idle_cap_scales_proportionally_for_28_char_cast(self) -> None:
        # 28 characters -> allowed ceiling = max(2, ceil(28 * 0.15)) = 5
        cast_ok = [
            _make_role_manifest(
                f"actor_28_{i}",
                f"archetype_{i % 10}",
                idle_actions=[
                    "Idle_Shared_Top" if i < 5 else f"Idle_Unique_{i}",
                    f"Idle_Sub_{i}_A",
                    f"Idle_Sub_{i}_B",
                ],
                attack_actions=[f"Atk_{i}_1", f"Atk_{i}_2", f"Atk_{i}_3", f"Atk_{i}_4"],
                skill_actions=[f"Skill_{i}_1", f"Skill_{i}_2", f"Skill_{i}_3"],
            )
            for i in range(28)
        ]
        res_ok = evaluate_cast_moveset_diversity(cast_ok)
        self.assertTrue(res_ok["passed"], f"Expected 5/28 shared primary idles to pass ceiling=5: {res_ok}")
        self.assertEqual(res_ok["metrics"]["thresholds"]["max_chars_sharing_primary_idle_signature"], 5)

        # Adding a 6th character sharing the same primary idle signature must FAIL (6 > 5)
        cast_ok[5]["animations"]["idle"]["frames"][0]["source_action"] = "Idle_Shared_Top"
        cast_ok[5]["animations"]["idle"]["frames"][1]["source_action"] = "Idle_Shared_Top"
        res_bad = evaluate_cast_moveset_diversity(cast_ok)
        self.assertFalse(res_bad["passed"])
        self.assertTrue(any("CAST_REPEATED_PRIMARY_IDLE_SIGNATURE" in v for v in res_bad["violations"]))


class TestTurntableDeclarativeResolver(unittest.TestCase):
    def test_resolve_clip_frame_eval_respects_spec_idle_and_overrides(self) -> None:
        spec = {
            "name": "unit_role_actor",
            "facing_yaw_deg": 68.0,
            "turntable_showcase": {
                "sheet_subtitle": "CUSTOM ROLE SHOWCASE",
                "sheet_poses": [
                    {"label": "Stealth", "clip": "stealth_walk", "frame": 1, "flags": {"prop_holo": True}},
                    {"label": "Breach", "clip": "holo_breach", "frame": 0, "flags": {}},
                ],
                "orbit_clips": ["stealth_walk", "run"],
                "video_clips": [
                    {"clip": "holo_breach", "label": "ACTION SHOWCASE  |  HOLO BREACH"},
                    {"clip": "dagger_slash", "label": "ACTION SHOWCASE  |  DAGGER SLASH"},
                ],
            },
        }
        anims_by_name = {
            "idle": {
                "name": "idle",
                "loop": True,
                "source_action": "Crouch_Idle_Loop",
                "gltf_pose_override": {"max_knee_flex_deg": 18.0},
                "flags": {"prop_holo": True},
                "frames": [
                    {"frame_t": 0.0, "flags": {"prop_holo": True}},
                    {"frame_t": 0.5, "gltf_pose_override": {"bone_world_rot_deg": {"head": [0, 0, 5]}}},
                ],
            },
            "stealth_walk": {
                "name": "stealth_walk",
                "loop": True,
                "source_action": "Crouch_Walk_Loop",
                "label": "Stealth Stride",
                "frames": [
                    {"frame_t": 0.0},
                    {"frame_t": 0.5},
                ],
            },
            "holo_breach": {
                "name": "holo_breach",
                "loop": False,
                "frames": [
                    {
                        "source_action": "Cast_Prepare",
                        "frame_t": 0.2,
                        "flags": {"prop_holo": True},
                        "root_z_offset_m": 0.0,
                    },
                    {
                        "source_action": "Cast_Release",
                        "frame_t": 0.75,
                        "flags": {"prop_holo": True, "holo_burst": True},
                        "ground_lock": False,
                        "root_z_offset_m": 0.14,
                    },
                ],
            },
            "dagger_slash": {
                "name": "dagger_slash",
                "loop": False,
                "source_action": "Dagger_Combo",
                "frames": [{"frame_t": 0.1}, {"frame_t": 0.9}],
            },
        }

        # Static idle frame 0 resolves custom source_action, flags, and pose override
        act, t_norm, gl, rz, ov, flags = _resolve_clip_frame_eval(spec, anims_by_name, "idle", 0.0, frame_index=0)
        self.assertEqual(act, "Crouch_Idle_Loop")
        self.assertAlmostEqual(t_norm, 0.0, places=4)
        self.assertTrue(gl)
        self.assertEqual(rz, 0.0)
        self.assertEqual(ov["max_knee_flex_deg"], 18.0)
        self.assertTrue(flags["prop_holo"])

        # Continuous interpolation across looping idle at u=0.25 -> t_norm=0.25
        act_m, t_m, _, _, _, _ = _resolve_clip_frame_eval(spec, anims_by_name, "idle", 0.25)
        self.assertEqual(act_m, "Crouch_Idle_Loop")
        self.assertAlmostEqual(t_m, 0.25, places=4)

        # Multi-action non-looping clip switches cleanly between source_actions without cross-action lerp
        act_b0, t_b0, gl_b0, rz_b0, _, fl_b0 = _resolve_clip_frame_eval(spec, anims_by_name, "holo_breach", 0.2)
        self.assertEqual(act_b0, "Cast_Prepare")
        self.assertAlmostEqual(t_b0, 0.2, places=4)
        self.assertTrue(gl_b0)
        self.assertEqual(rz_b0, 0.0)
        self.assertTrue(fl_b0.get("prop_holo"))

        act_b1, t_b1, gl_b1, rz_b1, _, fl_b1 = _resolve_clip_frame_eval(spec, anims_by_name, "holo_breach", 0.8)
        self.assertEqual(act_b1, "Cast_Release")
        self.assertAlmostEqual(t_b1, 0.75, places=4)
        self.assertFalse(gl_b1)
        self.assertAlmostEqual(rz_b1, 0.14, places=4)
        self.assertTrue(fl_b1.get("holo_burst"))

        # Missing clip falls back safely to Idle_Loop
        act_fb, t_fb, gl_fb, rz_fb, ov_fb, fl_fb = _resolve_clip_frame_eval(spec, anims_by_name, "missing_clip", 0.35)
        self.assertEqual(act_fb, "Idle_Loop")
        self.assertAlmostEqual(t_fb, 0.35, places=4)
        self.assertTrue(gl_fb)
        self.assertEqual(rz_fb, 0.0)
        self.assertEqual(ov_fb, {})
        self.assertEqual(fl_fb, {})

        # Declarative showcase config reads sheet_poses, sheet_subtitle, orbit_clips, video_clips
        scfg = _resolve_showcase_config(spec, anims_by_name)
        self.assertEqual(scfg["sheet_subtitle"], "CUSTOM ROLE SHOWCASE")
        self.assertEqual([p["clip"] for p in scfg["sheet_poses"]], ["stealth_walk", "holo_breach"])
        self.assertEqual(scfg["orbit_clips"], ["stealth_walk", "run"])
        self.assertIn("STEALTH STRIDE", scfg["orbit_labels"][0])
        self.assertEqual(len(scfg["video_clips"]), 4)
        self.assertEqual(scfg["video_clips"][0]["label"], "ACTION SHOWCASE  |  HOLO BREACH")

    def test_turntable_renderer_has_no_hardcoded_legacy_action_names(self) -> None:
        src = (FOUNDRY_DIR / "blender_turntable_video_renderer.py").read_text(encoding="utf-8")
        for forbidden in (
            "Walk_Loop",
            "Jog_Fwd_Loop",
            "Jump_Start",
            "Sword_Attack",
            "Pistol_Shoot",
            "Pistol_Aim_Neutral",
            'act_name = "Roll"',
        ):
            self.assertNotIn(forbidden, src, f"Hardcoded action {forbidden!r} should not remain in turntable renderer")

    def test_anim_biomechanics_defers_gltf_action_driven_clips_but_blocks_procedural_flat_clips(self) -> None:
        gltf_spec = {
            "schema": "ludus.character_spec.v1",
            "mesh_mode": "gltf_humanoid_v3",
            "name": "gltf_role_actor",
            "pivots": [
                {"id": "root", "parent": None, "loc": [0.0, 0.0, 0.0]},
                {"id": "pelvis", "parent": "root", "loc": [0.0, 0.0, 0.92]},
                {"id": "spine", "parent": "pelvis", "loc": [0.0, 0.0, 0.35]},
            ],
            "animations": [
                {
                    "name": "chair_sit",
                    "fps": 12,
                    "loop": True,
                    "category": "social",
                    "role": "social",
                    "source_action": "Sitting_Idle_Loop",
                    "frames": [{"frame_t": i / 6.0} for i in range(6)],
                },
                {
                    "name": "signature_jab",
                    "fps": 12,
                    "loop": False,
                    "category": "attack",
                    "role": "attack",
                    "source_action": "Punch_Jab",
                    "frames": [{"frame_t": i / 4.0, "hold": i == 2} for i in range(5)],
                },
            ],
        }
        res_gltf = audit_character_biomechanics(gltf_spec)
        self.assertTrue(res_gltf["passed"], f"Expected glTF-action-driven clips to defer cleanly: {res_gltf}")
        self.assertEqual(
            sorted(res_gltf["metrics"]["gltf_action_driven_clips_skipped"]),
            ["chair_sit", "signature_jab"],
        )

        # Legacy procedural spec (no glTF mesh_mode) with flat 0-excursion action must still HARD BLOCK
        proc_spec = {
            "schema": "ludus.character_spec.v1",
            "name": "proc_flat_actor",
            "pivots": gltf_spec["pivots"],
            "animations": [
                {
                    "name": "flat_strike",
                    "fps": 12,
                    "loop": False,
                    "role": "attack",
                    "frames": [{"phase": f"f{i}", "pose": {"spine.rot_z": 0.0}} for i in range(5)],
                },
            ],
        }
        res_proc = audit_character_biomechanics(proc_spec)
        self.assertFalse(res_proc["passed"])
        self.assertTrue(any("BIOMECH_FLAT_ACTION_ARC" in v for v in res_proc["violations"]))

    def test_v86_foundry_presets_and_turntable_choreo_stage_prop_resolution(self) -> None:
        # All 6 body builds, 3 stage props, 12 standing idles, and 14 combat choreo presets exist
        self.assertEqual(
            set(BODY_BUILD_PRESETS.keys()),
            {"slim_female", "athletic_female", "lean_male", "athletic_male", "broad_bruiser", "heavy_juggernaut"},
        )
        self.assertEqual(set(STAGE_PROP_TYPES), {"neon_barstool", "cyber_bike_cockpit", "work_pedestal_console"})
        self.assertEqual(len(STANDING_IDLE_CHOREO_PRESETS), 12)
        self.assertEqual(len(COMBAT_ACTION_CHOREO_PRESETS), 14)
        self.assertEqual(len(CHOREO_POSE_PRESETS), 26)
        for pname in STANDING_IDLE_CHOREO_PRESETS + COMBAT_ACTION_CHOREO_PRESETS:
            self.assertIn(pname, CHOREO_POSE_PRESETS)
            s_mid = _sample_choreo_keyframes(CHOREO_POSE_PRESETS[pname], 0.45)
            self.assertIn("upper_arm_r", s_mid)
            self.assertIn("forearm_r", s_mid)

        # Universal standing-idle ergonomics gate: every standing idle preset must keep BOTH upper arms
        # naturally lowered (upper_arm_l[2] < -0.35 and upper_arm_r[2] < -0.35 across all loop phases),
        # preventing raised/overhead rigid arm idles.
        def _audit_standing_idle_upper_arms(preset_dict: Dict[str, Any], preset_id: str) -> List[str]:
            errs: List[str] = []
            for t_sample in (0.0, 0.25, 0.5, 0.75, 1.0):
                sampled = _sample_choreo_keyframes(preset_dict, t_sample)
                for arm_key in ("upper_arm_l", "upper_arm_r"):
                    vec = sampled.get(arm_key)
                    if not isinstance(vec, tuple) or len(vec) != 3:
                        errs.append(f"{preset_id}@{t_sample}:{arm_key}_missing")
                    elif float(vec[2]) >= -0.35:
                        errs.append(f"{preset_id}@{t_sample}:{arm_key}[2]={vec[2]:.3f}>=-0.35")
            return errs

        for idle_name in STANDING_IDLE_CHOREO_PRESETS:
            idle_errs = _audit_standing_idle_upper_arms(CHOREO_POSE_PRESETS[idle_name], idle_name)
            self.assertEqual(idle_errs, [], f"Standing idle ergonomics violation in {idle_name}: {idle_errs}")

        # Verify waist-side weapon resting carry stays well below horizontal
        w_rest = _sample_choreo_keyframes(CHOREO_POSE_PRESETS["weapon_on_shoulder"], 0.0)
        self.assertLessEqual(float(w_rest["upper_arm_r"][2]), -0.78)
        self.assertLessEqual(float(w_rest["forearm_r"][2]), -0.55)

        # Universal lowered weapon-carry blade ergonomics gate:
        # Both arms lowered AND held blade axis (+Z_bone via hand_r_z_dir) must angle cleanly
        # downward (-0.88 <= z <= -0.40) so the weapon never sticks upward by the ear OR clips the floor!
        def _audit_lowered_weapon_carry(preset_dict: Dict[str, Any], preset_id: str) -> List[str]:
            errs: List[str] = []
            s0 = _sample_choreo_keyframes(preset_dict, 0.0)
            for ak in ("upper_arm_r", "forearm_r"):
                v = s0.get(ak)
                if not isinstance(v, tuple) or len(v) != 3 or float(v[2]) > -0.80:
                    errs.append(f"{preset_id}:{ak}_not_lowered")
            zd = s0.get("hand_r_z_dir")
            if not isinstance(zd, tuple) or len(zd) != 3:
                errs.append(f"{preset_id}:hand_r_z_dir_missing")
            else:
                zl = math.sqrt(zd[0] ** 2 + zd[1] ** 2 + zd[2] ** 2) + 1e-8
                zn = float(zd[2]) / zl
                if zn > -0.40:
                    errs.append(f"{preset_id}:blade_axis_too_high({zn:.3f}>-0.40)")
                if 0.85 + 0.98 * zn < 0.08:
                    errs.append(f"{preset_id}:blade_tip_floor_clip({0.85 + 0.98 * zn:.3f}m)")
            return errs

        for carry_name in ("low_side_weapon_carry", "weapon_on_shoulder"):
            c_errs = _audit_lowered_weapon_carry(CHOREO_POSE_PRESETS[carry_name], carry_name)
            self.assertEqual(c_errs, [], f"Lowered weapon carry ergonomics violation in {carry_name}: {c_errs}")

        bad_upward_blade_carry = {
            "kind": "idle",
            "breath_amp": 2.0,
            "keyframes": [
                (0.0, {
                    "upper_arm_l": (0.20, 0.0, -0.98), "forearm_l": (0.10, 0.20, -0.97),
                    "upper_arm_r": (-0.22, 0.0, -0.97), "forearm_r": (-0.10, 0.20, -0.97),
                    "hand_r_z_dir": (-0.08, 0.82, 0.56),
                }),
            ],
        }
        self.assertTrue(
            len(_audit_lowered_weapon_carry(bad_upward_blade_carry, "synthetic_upward_blade")) > 0,
            "Anti-Goodhart check failed: upward-pointing idle weapon blade was not rejected",
        )

        # Anti-Goodhart negative check: a synthetic raised-arm idle preset MUST be caught
        bad_raised_idle = {
            "kind": "idle",
            "breath_amp": 2.0,
            "keyframes": [
                (0.0, {
                    "upper_arm_l": (0.20, 0.10, -0.97),
                    "forearm_l": (0.10, 0.25, -0.96),
                    "upper_arm_r": (-0.84, 0.50, 0.18),
                    "forearm_r": (0.48, -0.42, 0.77),
                }),
            ],
        }
        self.assertTrue(
            len(_audit_standing_idle_upper_arms(bad_raised_idle, "synthetic_raised_arm_idle")) > 0,
            "Anti-Goodhart check failed: raised-arm standing idle was not rejected",
        )

        # Verify turntable resolver propagates choreo_pose and stage_prop cleanly
        spec = {
            "name": "unit_v86",
            "turntable_showcase": {
                "sheet_poses": [
                    {"label": "Bar Sit", "clip": "lounge_sit", "frame": 0, "stage_prop": "neon_barstool"},
                ],
                "video_clips": [
                    {"clip": "kick_high", "label": "ACTION SHOWCASE  |  HIGH KICK"},
                ],
            },
        }
        anims = {
            "idle": {
                "name": "idle",
                "loop": True,
                "source_action": "Idle_Loop",
                "choreo_pose": "arms_crossed_stoic",
                "frames": [{"frame_t": 0.0}, {"frame_t": 0.5}],
            },
            "lounge_sit": {
                "name": "lounge_sit",
                "loop": True,
                "source_action": "Sitting_Idle_Loop",
                "stage_prop": "neon_barstool",
                "frames": [{"frame_t": 0.0}],
            },
            "kick_high": {
                "name": "kick_high",
                "loop": False,
                "source_action": "Idle_Loop",
                "choreo_pose": "high_roundhouse_kick",
                "frames": [{"frame_t": 0.0}, {"frame_t": 0.45}, {"frame_t": 1.0}],
            },
        }
        _, _, _, _, ov_idle, _ = _resolve_clip_frame_eval(spec, anims, "idle", 0.0, frame_index=0)
        self.assertEqual(ov_idle.get("choreo_pose"), "arms_crossed_stoic")

        _, _, _, _, ov_sit, fl_sit = _resolve_clip_frame_eval(spec, anims, "lounge_sit", 0.0, frame_index=0)
        self.assertEqual(ov_sit.get("stage_prop"), "neon_barstool")
        self.assertTrue(fl_sit.get("stage_prop_neon_barstool"))

        scfg = _resolve_showcase_config(spec, anims)
        self.assertEqual(scfg["sheet_poses"][0]["stage_prop"], "neon_barstool")
        self.assertTrue(scfg["sheet_poses"][0]["flags"].get("stage_prop_neon_barstool"))


if __name__ == "__main__":
    unittest.main()

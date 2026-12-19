#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Regression Suite for Honest Triangulation, Dynamic 2-Tier
23-Book Empirical Fidelity, Unconditional Concentric Hygiene, Track-D Auto-Detection,
Long-Form Flag Passthrough, Optional v8.19 Hooks, and 7-Genre Recommended Book Keys
(`verifiers/test_ludus_v819_triangulation_and_empirical_fidelity.py`).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
GENRES_DIR = DESIGN_V2_DIR / "genres"
ORCH_DIR = DESIGN_V2_DIR / "orchestrator"
DISPATCHER_PY = ORCH_DIR / "ludus_multi_agent_dispatcher.py"
TRIANGULATION_PY = VERIFIERS_DIR / "ludus_v6_triangulation_audit.py"

for _p in (str(VERIFIERS_DIR), str(ORCH_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import balance_and_level_gate  # noqa: E402
import ux_audio_a11y_gate  # noqa: E402
from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track  # noqa: E402
from ludus_v6_triangulation_audit import (  # noqa: E402
    render_markdown_report,
    run_v6_triangulation_audit,
)

ALL_SEVEN_GENRES = (
    "ccg_strategy_avg",
    "fighting_2d",
    "jrpg_hd2d",
    "platformer_action",
    "rhythm",
    "shmup_survivors",
    "tower_defense",
)

EXPECTED_RECOMMENDED_BOOK_KEYS = [
    "verb_object_matrix",
    "lanchester_encounters",
    "feedback_loops",
    "dependency_stack",
    "mbt_stat_ledger",
]


def _make_sample_png(path: Path, size: tuple[int, int] = (320, 180)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.full((size[1], size[0], 3), [70, 95, 130], dtype=np.uint8)
    arr[40:140, 100:220] = [225, 175, 90]
    Image.fromarray(arr, "RGB").save(path)


def _make_sample_sprite_rgba(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (64, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((24, 6, 42, 24), fill=(230, 195, 165, 255))
    d.polygon([(20, 24), (44, 24), (50, 62), (16, 62)], fill=(60, 110, 180, 255))
    d.polygon([(18, 62), (28, 62), (14, 92), (6, 90)], fill=(45, 55, 80, 255))
    d.polygon([(34, 62), (46, 62), (56, 88), (46, 92)], fill=(45, 55, 80, 255))
    d.polygon([(44, 28), (60, 12), (62, 18), (48, 36)], fill=(210, 180, 75, 255))
    im.save(path)


class TestLudusV819EmptyDirAndHygiene(unittest.TestCase):
    def test_empty_directory_fails_with_zero_empirical_books(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = run_v6_triangulation_audit(root, genre="platformer_action", round_num=1, enforce_strict=False)
            self.assertFalse(report["overall_ok"])
            p5 = [p for p in report["pillars"] if p["pillar"].startswith("5.")][0]
            self.assertEqual(p5["status"], "FAIL")
            self.assertTrue(any("NO_EXECUTABLE_PROJECT_SOURCES" in i for i in p5["issues"]), p5["issues"])

            bfs = report["book_fidelity_summary"]
            self.assertEqual(bfs["books_total"], 23)
            self.assertEqual(bfs["books_enforced_in_code"], 23)
            self.assertEqual(bfs["coverage_ratio"], 1.0)
            self.assertEqual(bfs["books_exercised_count"], 0)
            self.assertEqual(bfs["books_passed_empirically_count"], 0)
            self.assertEqual(bfs["empirical_coverage_ratio"], 0.0)
            self.assertEqual(len(bfs["books_skipped_missing_artifacts"]), 23)
            self.assertTrue(all(v == "SKIPPED_MISSING_ARTIFACT" for v in bfs["per_book_status"].values()))

            md = render_markdown_report(report)
            self.assertIn("23-Book Fidelity", md)
            self.assertIn("23/23", md)
            self.assertIn("Empirical", md)

            proc = subprocess.run(
                [sys.executable, str(TRIANGULATION_PY), "--project-root", str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            cli_out = json.loads(proc.stdout)
            self.assertFalse(cli_out["overall_ok"])
            self.assertEqual(cli_out["book_fidelity_empirical"]["books_exercised"], 0)
            self.assertEqual(cli_out["book_fidelity_empirical"]["books_total"], 23)
            self.assertEqual(cli_out["book_fidelity_empirical"]["empirical_coverage_ratio"], 0.0)

    def test_unconditional_lemarchand_hygiene_catches_temp_file_without_dependency_stack(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "dist").mkdir()
            (root / "dist" / "index.html").write_text("<script>const x = 1;</script>", encoding="utf-8")
            (root / "src").mkdir()
            (root / "src" / "temp_debug.txt").write_text("scratch\n", encoding="utf-8")

            report = run_v6_triangulation_audit(root, genre="platformer_action", round_num=1, enforce_strict=False)
            p6 = [p for p in report["pillars"] if p["pillar"].startswith("6.")][0]
            self.assertEqual(p6["status"], "FAIL")
            self.assertTrue(p6["metrics"]["concentric_hygiene_checked"])
            self.assertFalse(p6["metrics"]["has_dependency_stack"])
            self.assertTrue(any("LEMARCHAND_TEMP_PLACEHOLDER_HYGIENE" in i for i in p6["issues"]), p6["issues"])


class TestLudusV819DynamicBookProgressionAndHooks(unittest.TestCase):
    def test_per_book_status_progresses_as_artifacts_are_added(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # Stage 1: empty -> 0 exercised
            r0 = run_v6_triangulation_audit(root, genre="platformer_action")
            self.assertEqual(r0["book_fidelity_summary"]["books_exercised_count"], 0)

            # Stage 2: add playable HTML -> core web/runtime books exercised, art/balance still skipped
            (root / "dist").mkdir()
            (root / "dist" / "index.html").write_text(
                "<script>LudusEngineCoreKit.createFixedStepLoop({});</script>",
                encoding="utf-8",
            )
            r1 = run_v6_triangulation_audit(root, genre="platformer_action")
            bfs1 = r1["book_fidelity_summary"]
            self.assertGreater(bfs1["books_exercised_count"], 0)
            self.assertLess(bfs1["books_exercised_count"], 23)
            self.assertNotEqual(bfs1["per_book_status"]["B07"], "SKIPPED_MISSING_ARTIFACT")
            self.assertNotEqual(bfs1["per_book_status"]["B23"], "SKIPPED_MISSING_ARTIFACT")
            self.assertEqual(bfs1["per_book_status"]["B15"], "SKIPPED_MISSING_ARTIFACT")
            self.assertEqual(bfs1["per_book_status"]["B16"], "SKIPPED_MISSING_ARTIFACT")
            self.assertEqual(bfs1["per_book_status"]["B20"], "SKIPPED_MISSING_ARTIFACT")

            # Stage 3: add screenshot + pixel art bible + sprite -> B11, B14, B15, B16, B17, B18 exercised
            _make_sample_png(root / "audit" / "live_gameplay.png")
            (root / "ART_BIBLE.json").write_text(
                json.dumps({"visual_medium_track": "integer_grid_pixel"}),
                encoding="utf-8",
            )
            _make_sample_sprite_rgba(root / "baked_assets" / "hero_pose_01.png")
            r2 = run_v6_triangulation_audit(root, genre="platformer_action")
            bfs2 = r2["book_fidelity_summary"]
            self.assertGreater(bfs2["books_exercised_count"], bfs1["books_exercised_count"])
            for bid in ("B11", "B14", "B15", "B16", "B17", "B18"):
                self.assertNotEqual(bfs2["per_book_status"][bid], "SKIPPED_MISSING_ARTIFACT", bid)

            # Stage 4: add SPACE_TIME_LOCK.json with Pillar-6 balance/level contracts -> 23/23 exercised!
            space_lock = {
                "cost_curve": {
                    "mode": "pvp_identity",
                    "anchor_weights": {"hp": 1.0, "dps": 5.0},
                    "items": [
                        {"id": "a", "cost": 100, "benefits": {"hp": 50, "dps": 10}},
                        {"id": "b", "cost": 200, "benefits": {"hp": 100, "dps": 20}},
                    ],
                },
                "level_topology": {
                    "avatar_unit": 32,
                    "viewport_w": 1280,
                    "max_jump_dist": 180,
                    "rooms": [
                        {"id": "start", "width": 160, "kind": "start", "hazard_density": 0.05},
                        {"id": "hall", "width": 320, "kind": "combat", "hazard_density": 0.5, "refuge_ratio": 0.3},
                    ],
                    "edges": [["start", "hall"]],
                    "visual_sightlines": [["start", "hall"]],
                    "gaps": [80],
                },
                "lanchester_encounters": [
                    {
                        "id": "skirmish",
                        "role": "standard",
                        "mode": "melee_choke",
                        "ally": {"count": 4, "dps": 10, "ehp": 100},
                        "enemy": {"count": 4, "dps": 10, "ehp": 100},
                    }
                ],
                "verb_object_matrix": {
                    "verbs": ["slash"],
                    "objects": ["foe", "crate"],
                    "interactions": {
                        "slash": {
                            "foe": {"valid": True, "feedback": "hit"},
                            "crate": {"valid": True, "feedback": "break"},
                        }
                    },
                },
                "feedback_loops": {
                    "loops": [{"id": "bounded", "polarity": "positive", "cycle_gain": 0.8, "has_dynamic_friction": False}],
                    "max_player_stun_sec": 0.5,
                    "max_flow_gap_sec": 1.2,
                },
                "dependency_stack": [
                    {"id": "core", "local_certainty": 0.9, "depends_on": [], "stage": "production"},
                ],
            }
            (root / "SPACE_TIME_LOCK.json").write_text(json.dumps(space_lock, indent=2), encoding="utf-8")
            r3 = run_v6_triangulation_audit(root, genre="platformer_action")
            bfs3 = r3["book_fidelity_summary"]
            self.assertEqual(bfs3["books_exercised_count"], 23, bfs3["books_skipped_missing_artifacts"])
            self.assertEqual(bfs3["empirical_coverage_ratio"], 1.0)
            self.assertEqual(bfs3["books_skipped_missing_artifacts"], [])

    def test_optional_v819_reflection_hooks_activate_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (gdir / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gdir / "scripts" / "shop.gd").write_text("extends Node\n", encoding="utf-8")
            (root / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({"mbt_stat_ledger": {"tiers": [1, 2, 3, 4, 5]}}),
                encoding="utf-8",
            )

            fake_mbt = mock.MagicMock(
                return_value={"issues": ["MBT_LEDGER_DRIFT: tier 4 mismatch"], "warnings": []}
            )
            fake_wav = mock.MagicMock(
                return_value={"wav_files_audited": 3, "issues": [], "warnings": ["WAV_CLIP_WARN: near 0dBFS"]}
            )
            fake_dp = mock.MagicMock(
                return_value={"issues": ["DARK_PATTERN_GACHA: lootbox detected"], "warnings": []}
            )

            with (
                mock.patch.object(balance_and_level_gate, "audit_mbt_five_tier_stat_ledger", fake_mbt, create=True),
                mock.patch.object(ux_audio_a11y_gate, "audit_wav_mastering_dsp", fake_wav, create=True),
                mock.patch.object(ux_audio_a11y_gate, "audit_dark_patterns", fake_dp, create=True),
            ):
                rep = run_v6_triangulation_audit(root, genre="jrpg_hd2d", enforce_strict=False)

            by_num = {int(p["pillar"].split(".", 1)[0]): p for p in rep["pillars"]}
            self.assertEqual(by_num[3]["metrics"].get("wav_files_audited"), 3)
            self.assertIn("WAV_CLIP_WARN: near 0dBFS", by_num[3]["warnings"])
            self.assertIn("DARK_PATTERN_GACHA: lootbox detected", by_num[4]["issues"])
            self.assertTrue(by_num[6]["metrics"]["has_mbt_stat_ledger"])
            self.assertIn("MBT_LEDGER_DRIFT: tier 4 mismatch", by_num[6]["issues"])
            fake_dp.assert_called_once()


class TestLudusV819TrackDGodotDiscoveryAndLongForm(unittest.TestCase):
    def test_track_d_godot_autodetect_multidir_discovery_and_no_web_palette_false_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (gdir / "project.godot").write_text(
                "config_version=5\n[rendering]\ntextures/canvas_textures/default_texture_filter=0\n",
                encoding="utf-8",
            )
            (gdir / "scripts" / "hero.gd").write_text("extends CharacterBody3D\n", encoding="utf-8")

            # Add screenshot in docs/screenshots/ plus excluded thumb/contact_sheet files
            _make_sample_png(root / "docs" / "screenshots" / "live_play.png")
            _make_sample_png(root / "docs" / "screenshots" / "thumb_preview.png")
            _make_sample_png(root / "docs" / "screenshots" / "contact_sheet_all.png")
            # Add Godot sprite under godot_project/assets/sprites (no baked_assets/)
            _make_sample_sprite_rgba(gdir / "assets" / "sprites" / "hero_walk.png")

            # 1. Auto-detects hd2d_3d_pixel_diorama without ART_BIBLE.json
            self.assertEqual(detect_visual_medium_track(root), "hd2d_3d_pixel_diorama")

            # 2. art_direction_v5 strict does NOT false-fail on Web-only MISSING_PALETTE_60_30_10_RESTRAINT,
            #    and demotes MISSING_NORTH_STAR_STYLE_FRAME to warning when no ART_BIBLE.json is present.
            art_res = audit_art_direction_v5([], project_root=root, genre="jrpg_hd2d", enforce_v5_strict=True)
            self.assertEqual(art_res["visual_medium_track"], "hd2d_3d_pixel_diorama")
            self.assertFalse(any("MISSING_PALETTE_60_30_10_RESTRAINT" in i for i in art_res["issues"]))
            self.assertFalse(any("MISSING_NORTH_STAR_STYLE_FRAME" in i for i in art_res["issues"]))
            self.assertTrue(any("MISSING_NORTH_STAR_STYLE_FRAME" in w for w in art_res["warnings"]))

            # 3. Triangulation discovers docs/screenshots/live_play.png & godot_project/assets/sprites
            rep = run_v6_triangulation_audit(root, genre="jrpg_hd2d", enforce_strict=True)
            self.assertEqual(rep["visual_medium_track"], "hd2d_3d_pixel_diorama")
            self.assertIsNotNone(rep["screenshot"])
            self.assertTrue(str(rep["screenshot"]).endswith("docs/screenshots/live_play.png"))
            by_num = {int(p["pillar"].split(".", 1)[0]): p for p in rep["pillars"]}
            self.assertFalse(any("MISSING_PALETTE_60_30_10_RESTRAINT" in i for i in by_num[1]["issues"]))
            self.assertGreaterEqual(by_num[2]["metrics"]["sprites_audited"], 1)

            # 4. North-star in docs/screenshots/ is recognized by both art_direction_v5 and triangulation
            _make_sample_png(root / "docs" / "screenshots" / "north_star_style_frame.png")
            art_res_ns = audit_art_direction_v5([], project_root=root, genre="jrpg_hd2d", enforce_v5_strict=True)
            self.assertTrue(art_res_ns["has_north_star_style_frame"])
            rep_ns = run_v6_triangulation_audit(root, genre="jrpg_hd2d", enforce_strict=True)
            self.assertTrue(str(rep_ns["north_star"]).endswith("docs/screenshots/north_star_style_frame.png"))

    def test_long_form_flag_forwarding_in_api_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (gdir / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gdir / "scripts" / "main.gd").write_text("extends Node3D\n", encoding="utf-8")

            rep_off = run_v6_triangulation_audit(root, genre="jrpg_hd2d", enforce_long_form=False)
            rep_on = run_v6_triangulation_audit(root, genre="jrpg_hd2d", enforce_long_form=True)

            p7_off = [p for p in rep_off["pillars"] if p["pillar"].startswith("7.")][0]
            p7_on = [p for p in rep_on["pillars"] if p["pillar"].startswith("7.")][0]
            self.assertFalse(p7_off["metrics"]["enforce_long_form"])
            self.assertTrue(p7_on["metrics"]["enforce_long_form"])
            self.assertGreater(len(p7_on["issues"]), len(p7_off["issues"]))

            proc = subprocess.run(
                [
                    sys.executable,
                    str(TRIANGULATION_PY),
                    "--project-root",
                    str(root),
                    "--genre",
                    "jrpg_hd2d",
                    "--long-form",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            cli_out = json.loads(proc.stdout)
            self.assertEqual(cli_out["pillars_total"], 7)
            self.assertIn("book_fidelity_empirical", cli_out)


class TestLudusV819SevenGenresAndDispatcher(unittest.TestCase):
    def test_all_seven_genres_declare_recommended_book_keys_and_dispatch_dry_run(self) -> None:
        forbidden_platformer_words = ("jump", "platform", "gravity", "coyote", "doubleJump", "wallJump", "Hollow Knight")

        with tempfile.TemporaryDirectory() as td:
            for genre_id in ALL_SEVEN_GENRES:
                with self.subTest(genre=genre_id):
                    cartridge = json.loads((GENRES_DIR / f"{genre_id}.json").read_text(encoding="utf-8"))
                    w1_contract = cartridge.get("wave1_lock_contract") or {}
                    self.assertEqual(
                        w1_contract.get("recommended_book_keys"),
                        EXPECTED_RECOMMENDED_BOOK_KEYS,
                        f"{genre_id} missing expected recommended_book_keys",
                    )

                    proj_dir = Path(td) / f"proj_{genre_id}"
                    proc = subprocess.run(
                        [
                            sys.executable,
                            str(DISPATCHER_PY),
                            "--project-root",
                            str(proj_dir),
                            "--project-tag",
                            f"T_{genre_id}",
                            "--genre",
                            genre_id,
                            "--backend",
                            "agy-cli",
                            "--wave",
                            "all",
                            "--game-prompt",
                            f"Test prompt for {genre_id}",
                            "--dry-run",
                        ],
                        capture_output=True,
                        text=True,
                        check=True,
                    )
                    out = json.loads(proc.stdout.strip().splitlines()[-1])
                    self.assertEqual(out["status"], "LUDUS_V43_DISPATCHED")
                    self.assertEqual(out["harness_version"], "8.15")
                    self.assertEqual(out["genre"], genre_id)

                    manifest = json.loads((proj_dir / "orchestration_manifest.json").read_text(encoding="utf-8"))
                    self.assertEqual(manifest["schema"], "ludus.multi_agent_orchestration.v4.5")
                    self.assertEqual(manifest["harness_version"], "8.15")

                    w1_prompt = (proj_dir / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
                    for rk in EXPECTED_RECOMMENDED_BOOK_KEYS:
                        self.assertIn(rk, w1_prompt)

                    if genre_id == "rhythm":
                        self.assertIn("严禁覆盖", w1_prompt)
                        self.assertIn("beatmap_note_times_ms", w1_prompt)
                        # Check only the genre-specific Wave-1 body and ensure no forbidden platformer words leaked into body
                        body_idx = w1_prompt.index("你的职责（`rhythm`")
                        body_txt = w1_prompt[body_idx:]
                        for bad_w in forbidden_platformer_words:
                            self.assertNotIn(bad_w.lower(), body_txt.lower(), f"Forbidden word '{bad_w}' in rhythm body")

                    if genre_id == "shmup_survivors":
                        body_idx = w1_prompt.index("你的职责（`shmup_survivors`")
                        body_txt = w1_prompt[body_idx:]
                        for bad_w in forbidden_platformer_words:
                            self.assertNotIn(bad_w.lower(), body_txt.lower(), f"Forbidden word '{bad_w}' in shmup body")


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""LUDUS-HARNESS v8.19.0 Regression Tests: Modular art_taste_rules/, ResourceWarning Hygiene & Version Sync."""

from __future__ import annotations

import gc
import io
import re
import sys
import tomllib
import unittest
import warnings
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parents[1]
for p in (str(REPO_ROOT), str(VERIFIERS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import art_taste_and_bible_verifier as facade
import ludus
import test_ludus_v70_pbr_and_volumetrics as v70_tests

ART_TASTE_FACADE_PATH = VERIFIERS_DIR / "art_taste_and_bible_verifier.py"
ART_TASTE_RULES_DIR = VERIFIERS_DIR / "art_taste_rules"
V819_DOC_PATH = REPO_ROOT / "design_v2" / "34_LUDUS_HARNESS_V819_EMPIRICAL_FIDELITY_AND_DEEP_GATES.md"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"

EXPECTED_SUBMODULES = (
    "constants_and_color.py",
    "art_bible_contract.py",
    "screenshot_forensics.py",
    "animation_forensics.py",
    "vlm_taste_critic.py",
)

EXPECTED_LEGACY_SYMBOLS = (
    "REQUIRED_PALETTE_ROLES",
    "VLM_RUBRIC_DIMENSIONS",
    "VLM_RUBRIC_WEIGHTS",
    "Q_ALIGN_GRADE_TO_SCORE",
    "VLM_TASTE_JSON_SCHEMA",
    "VLM_TASTE_JSON_SCHEMA_STR",
    "ACTION_MULTI_FRAME_GENRES",
    "TRANSIENT_AGY_CLI_ERROR_RE",
    "_load_genre_art_cfg",
    "_luma_array",
    "_hsv_arrays",
    "find_art_bible_path",
    "audit_art_bible_contract",
    "_audit_baked_palette_separation",
    "_audit_source_saas_pill_chrome",
    "detect_cheap_radial_glow_and_top_washout",
    "_detect_screenshot_monochrome_foreground",
    "_detect_screenshot_saas_pill_chrome",
    "detect_unframed_canvas_hp_bars",
    "detect_ground_wallpaper_repetition",
    "detect_foot_contact_ao_defects",
    "_compute_adjacent_frame_motion_pairs",
    "audit_multi_frame_animation_assets",
    "run_agy_cli_with_retry",
    "build_agy_vlm_critic_command",
    "_extract_json_object",
    "parse_stream_json_vlm_output",
    "_compute_local_cv_taste_rubric",
    "run_vlm_taste_critic",
    "audit_art_taste_and_bible",
    "main",
)

PERSONAL_HOME_PATH_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|C:\\\\Users\\\\)")


class TestLudusV819ModularArtTasteAndHygiene(unittest.TestCase):
    def test_a_facade_line_budget_and_five_domain_submodules(self) -> None:
        facade_lines = ART_TASTE_FACADE_PATH.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(
            len(facade_lines),
            250,
            f"art_taste_and_bible_verifier.py facade must be <= 250 lines (got {len(facade_lines)})",
        )
        self.assertTrue((ART_TASTE_RULES_DIR / "__init__.py").is_file(), "Missing art_taste_rules/__init__.py")
        for mod_name in EXPECTED_SUBMODULES:
            mod_path = ART_TASTE_RULES_DIR / mod_name
            self.assertTrue(mod_path.is_file(), f"Missing submodule art_taste_rules/{mod_name}")
            mod_lines = mod_path.read_text(encoding="utf-8").splitlines()
            self.assertLess(
                len(mod_lines),
                550,
                f"Submodule art_taste_rules/{mod_name} must stay < 550 lines (got {len(mod_lines)})",
            )

    def test_b_all_legacy_public_and_internal_symbols_importable_from_facade(self) -> None:
        missing = [sym for sym in EXPECTED_LEGACY_SYMBOLS if not hasattr(facade, sym)]
        self.assertEqual(missing, [], f"Missing re-exported symbols on art_taste_and_bible_verifier: {missing}")

    def test_c_v70_pbr_tests_emit_zero_resource_warnings(self) -> None:
        suite = unittest.defaultTestLoader.loadTestsFromModule(v70_tests)
        buf = io.StringIO()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            result = unittest.TextTestRunner(stream=buf, verbosity=0).run(suite)
            gc.collect()
        self.assertTrue(result.wasSuccessful(), f"v70 PBR tests failed:\n{buf.getvalue()}")
        res_warnings = [w for w in caught if issubclass(w.category, ResourceWarning)]
        self.assertEqual(
            res_warnings,
            [],
            f"Expected 0 ResourceWarnings from test_ludus_v70_pbr_and_volumetrics, got: {[str(w.message) for w in res_warnings]}",
        )

    def test_d_version_819_matches_pyproject(self) -> None:
        self.assertEqual(ludus.__version__, "8.19.0")
        pyproject = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(pyproject["project"]["version"], "8.19.0")
        self.assertEqual(pyproject["project"]["version"], ludus.__version__)

    def test_e_v819_architecture_doc_exists_and_has_zero_personal_paths(self) -> None:
        self.assertTrue(V819_DOC_PATH.is_file(), f"Missing {V819_DOC_PATH}")
        text = V819_DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("v8.19.0", text)
        self.assertIn("art_taste_rules/", text)
        self.assertIsNone(
            PERSONAL_HOME_PATH_RE.search(text),
            f"Personal machine path detected in {V819_DOC_PATH.name}",
        )


if __name__ == "__main__":
    unittest.main()

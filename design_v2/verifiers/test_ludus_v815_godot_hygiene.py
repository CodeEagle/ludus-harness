#!/usr/bin/env python3
"""LUDUS-HARNESS v8.15 Regression Tests: Godot Runtime Decoupling, Template Dedup, Skill Links & CI Hygiene."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DESIGN_V2 = REPO_ROOT / "design_v2"
GODOT_DIR = DESIGN_V2 / "runtime" / "godot"
SHADERS_DIR = GODOT_DIR / "shaders"
TEMPLATES_DIR = DESIGN_V2 / "templates"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"
ROOT_SKILL = REPO_ROOT / "SKILL.md"
PACKAGED_SKILL = REPO_ROOT / "skills" / "ludus-harness" / "SKILL.md"

LINK_RE = re.compile(r"\]\(([^)]+)\)")
STRING_LITERAL_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')


class TestLudusV815GodotHygiene(unittest.TestCase):
    def test_a_canonical_godot_kits_and_deduped_templates(self) -> None:
        self.assertTrue(TEMPLATES_DIR.is_dir(), "design_v2/templates/ should exist with README.md")
        stale_templates = [
            p.name
            for p in TEMPLATES_DIR.iterdir()
            if p.suffix in {".gd", ".gdshader"}
        ]
        self.assertEqual(
            stale_templates,
            [],
            f"Stale duplicated Godot files found in design_v2/templates/: {stale_templates}",
        )
        self.assertTrue(
            (TEMPLATES_DIR / "README.md").is_file(),
            "design_v2/templates/README.md must explain canonical runtime/godot locations",
        )

        self.assertFalse(
            (GODOT_DIR / "tilt_shift_dof.gdshader").exists(),
            "Duplicate top-level design_v2/runtime/godot/tilt_shift_dof.gdshader must be removed",
        )
        self.assertTrue(
            (SHADERS_DIR / "tilt_shift_dof.gdshader").is_file(),
            "Canonical shaders/tilt_shift_dof.gdshader must exist",
        )

        gd_files = sorted(p.name for p in GODOT_DIR.glob("*.gd"))
        shader_files = sorted(p.name for p in SHADERS_DIR.glob("*.gdshader"))
        self.assertEqual(len(gd_files), 11, f"Expected 11 .gd files in runtime/godot/, got {len(gd_files)}: {gd_files}")
        self.assertEqual(
            len(shader_files),
            17,
            f"Expected 17 .gdshader files in runtime/godot/shaders/, got {len(shader_files)}: {shader_files}",
        )

    def test_b_skill_markdown_links_resolve_and_stay_in_sync(self) -> None:
        root_text = ROOT_SKILL.read_text(encoding="utf-8")
        packaged_text = PACKAGED_SKILL.read_text(encoding="utf-8")

        self.assertEqual(
            root_text.replace("](./", "](../../"),
            packaged_text,
            "SKILL.md.replace('](./', '](../../') must match skills/ludus-harness/SKILL.md exactly",
        )

        for md_path, text in [(ROOT_SKILL, root_text), (PACKAGED_SKILL, packaged_text)]:
            links = LINK_RE.findall(text)
            self.assertGreater(len(links), 0, f"No markdown links found in {md_path}")
            for raw_target in links:
                target = raw_target.strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                clean_target = target.split("#", 1)[0]
                resolved = (md_path.parent / clean_target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative link '{raw_target}' in {md_path} -> resolved to missing {resolved}",
                )

    def test_c_zero_personal_machine_paths_in_docs_and_sources(self) -> None:
        forbidden = "/" + "Users" + "/" + "lincoln" + "/"
        allowed_exts = {".py", ".js", ".mjs", ".gd", ".gdshader", ".json", ".md"}
        this_file = Path(__file__).resolve()

        offenders: list[str] = []
        for path in DESIGN_V2.rglob("*"):
            if not path.is_file() or path.suffix not in allowed_exts:
                continue
            if path.resolve() == this_file:
                continue
            content = path.read_text(encoding="utf-8", errors="ignore")
            if forbidden in content:
                offenders.append(str(path.relative_to(REPO_ROOT)))

        for root_md in REPO_ROOT.glob("*.md"):
            content = root_md.read_text(encoding="utf-8", errors="ignore")
            if forbidden in content:
                offenders.append(str(root_md.relative_to(REPO_ROOT)))

        self.assertEqual(
            offenders,
            [],
            f"Hardcoded personal machine path '{forbidden}' found in: {offenders}",
        )

    def test_d_godot_runtime_autoload_decoupling(self) -> None:
        gd_files = sorted(GODOT_DIR.glob("*.gd"))
        self.assertEqual(len(gd_files), 11)

        bare_mobile_hits: list[str] = []
        unguarded_footstep_hits: list[str] = []

        for gd_path in gd_files:
            text = gd_path.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), start=1):
                code_part = line.split("#", 1)[0]
                stripped_strings = STRING_LITERAL_RE.sub('""', code_part)
                if re.search(r"\.is_mobile_web\b", stripped_strings):
                    bare_mobile_hits.append(f"{gd_path.name}:{idx}: {line.strip()}")
                if 'AudioManager").play_footstep(' in code_part:
                    unguarded_footstep_hits.append(f"{gd_path.name}:{idx}: {line.strip()}")

        self.assertEqual(
            bare_mobile_hits,
            [],
            f"Bare .is_mobile_web dot access found in Godot runtime kits: {bare_mobile_hits}",
        )
        self.assertEqual(
            unguarded_footstep_hits,
            [],
            f"Unguarded AudioManager.play_footstep call found: {unguarded_footstep_hits}",
        )

        helpers_src = (GODOT_DIR / "hd2d_scene_helpers.gd").read_text(encoding="utf-8")
        self.assertIn("static func is_mobile_runtime(", helpers_src)
        self.assertIn("static func notify_audio_method(", helpers_src)

        actor_src = (GODOT_DIR / "hd2d_animated_actor.gd").read_text(encoding="utf-8")
        self.assertIn("signal footstep_triggered(surface: String, world_pos: Vector3)", actor_src)
        self.assertIn("footstep_triggered.emit(", actor_src)

    def test_e_ci_workflow_uses_full_unittest_discovery_and_compileall(self) -> None:
        ci_text = CI_YML.read_text(encoding="utf-8")
        self.assertIn("unittest discover", ci_text, "CI must run full unittest discovery")
        self.assertIn("compileall", ci_text, "CI must run recursive python -m compileall")
        self.assertNotIn(
            "test_ludus_v42_gates.py test_ludus_v43_regression.py test_ludus_v60_regression.py",
            ci_text,
            "CI must not hardcode only 3 legacy test files",
        )


if __name__ == "__main__":
    unittest.main()

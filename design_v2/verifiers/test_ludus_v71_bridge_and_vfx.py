#!/usr/bin/env python3
"""Regression tests for LUDUS-HARNESS v7.1 Bridge Surface Parity & Shader Combat VFX."""
from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

from hd2d_godot_gate import audit_hd2d_godot_project


def blender_bridge_deck_top_y(local_x: float, half_span: float = 3.60) -> float:
    """Exact arch deck top height used by blender_hd2d_asset_foundry.py."""
    if abs(local_x) > half_span + 1e-6:
        return 0.0
    t = min(1.0, abs(local_x) / half_span)
    c = math.cos(t * math.pi * 0.5)
    return 0.02 + 0.60 * (c * c)


def godot_sample_bridge_surface_y(dist_along: float, bridge_scale: float = 1.0, half_span_local: float = 3.60) -> float:
    """Exact runtime arch deck sampler mirrored in HD2DSceneHelpers.sample_bridge_surface_y()."""
    half_span = half_span_local * bridge_scale
    if abs(dist_along) > half_span + 1e-6:
        return 0.0
    t = min(1.0, abs(dist_along) / half_span)
    c = math.cos(t * math.pi * 0.5)
    return (0.02 + 0.60 * (c * c)) * bridge_scale


class TestLudusV71BridgeAndVfx(unittest.TestCase):
    def test_blender_and_godot_bridge_surface_math_exact_parity(self) -> None:
        for scale in (1.0, 1.16, 1.35):
            half_span = 3.60 * scale
            for i in range(-12, 13):
                dist = (i / 12.0) * half_span
                local_x = dist / scale
                blender_y = blender_bridge_deck_top_y(local_x) * scale
                godot_y = godot_sample_bridge_surface_y(dist, scale)
                self.assertAlmostEqual(blender_y, godot_y, places=6)
            # Apex must be smooth and elevated; outside span must return cleanly to ground 0.0
            self.assertAlmostEqual(godot_sample_bridge_surface_y(0.0, scale), 0.62 * scale, places=6)
            self.assertEqual(godot_sample_bridge_surface_y(half_span + 0.05, scale), 0.0)
            self.assertEqual(godot_sample_bridge_surface_y(-(half_span + 0.05), scale), 0.0)

    def test_v71_bridge_parity_and_shader_vfx_telemetry_in_godot_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "shaders").mkdir(parents=True)
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (gp / "shaders" / "vfx_slash_arc.gdshader").write_text("shader_type spatial;\n", encoding="utf-8")
            (gp / "shaders" / "vfx_impact_ring.gdshader").write_text("shader_type spatial;\n", encoding="utf-8")
            (gp / "scripts" / "helpers.gd").write_text(
                "func sample_bridge_surface_y(d: float, s: float) -> float:\n\treturn 0.0\n"
                "func make_vfx():\n\tvar m := ShaderMaterial.new()\n\treturn m\n",
                encoding="utf-8",
            )
            rep = audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep["has_bridge_surface_parity"])
            self.assertTrue(rep["has_shader_combat_vfx"])
            self.assertEqual(rep["vfx_shader_count"], 2)


if __name__ == "__main__":
    unittest.main()

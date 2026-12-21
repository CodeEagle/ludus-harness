#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Comprehensive Unit & Anti-Goodhart Test Suite
for `foreground_craft_gate.py` (`verifiers/test_ludus_v76_foreground_craft.py`).

Tests all 6 generic gates + 3 local degradation probes with BOTH healthy positive cases
AND Anti-Goodhart cheat/degradation probes:
  1. `DEPTH-BAND-DETAIL-PARITY-01` + `generate_local_degradation_probes`:
     - Passes rich native scenes & `2x NEAREST` upscaled rich scenes (including odd-offset letterbox)
     - Rejects `band_blur` (sigma=8 on bottom 30% only)
     - Rejects `primitive_replace` (4-color k-means rectangles on bottom 30% only)
     - Rejects `region_clone` (tile-repeating a small high-detail patch across bottom 30% only)
     - Rejects `band_blur + i.i.d. white noise` (incoherent noise spoof)
     - Rejects `2x NEAREST` upscaled degraded bottom-band scene (stair-step aliasing spoof)
  2. `PRIMITIVE-COVERAGE-01`:
     - Passes textured `playable + fg` manifests (ignoring sky backdrop & transient VFX)
     - Rejects untextured analytic primitive heavy scenes (Z1 68% primitive box regression)
     - Rejects fake flat-texture spoofs (`hasAlbedo=True, textureEntropy < 1.5`)
  3. `TEXEL-ID-HONESTY-01`:
     - Passes authentic non-black hash `texel_id` consistent with `draw_manifest`
     - Rejects sparse/empty `texel_id`, flat single-color spoofs, AND synthetic world-coord
       fake grids overclaiming coverage relative to textured meshes in `draw_manifest`
  4. `FG-PRESENCE-01`:
     - Passes 5-class layer masks & binary masks with >=2 varied foreground silhouettes (5%-28%)
     - Rejects Z1-style sparse foreground (1.35%), over-occluding walls (38%), single giant
       solid black bar hack, AND double full-width solid framing bar hack
  5. `BLUR-BUDGET-01`:
     - Passes sharp playable plane + real optical DOF over detailed foreground/background
     - Rejects over-blurred playable plane AND fake bokeh/haze over flat empty planes
  6. `POST-QUANTIZATION-01`:
     - Passes true HD optical bloom composited over `2x`/`3x` pixel-art base (`hd_optics=True`)
     - Rejects low-res NEAREST-upscaled `2x`/`3x` mosaic bloom (`phase_lock_ratio >= 0.85`)
     - Rejects no-op bloom toggle
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import foreground_craft_gate as fcg  # noqa: E402
from detail_density_gate import _gaussian_blur_f32  # noqa: E402
from oklch_palette_engine import parse_hex_rgb  # noqa: E402
from readability_25d_gate import DEFAULT_LAYER_MASK_PALETTE  # noqa: E402


def _save_rgb(arr: np.ndarray, path: Path) -> Path:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path)
    return path


def _make_rich_25d_scene(h: int = 240, w: int = 480, seed: int = 11) -> np.ndarray:
    """
    Build a 100% synthetic, varied, non-repeating 2.5D scene with distinct multi-scale craft
    in top (sky/buildings), mid (playable architecture & actors), and bottom (varied foreground
    props, cracked masonry, diagonal beams, warm/cool puddles) — zero periodic cloning!
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / float(w)
    yn = yy / float(h)

    # Smooth atmospheric base gradient (cool slate top -> deep amber-teal mid -> warm/dark ground)
    r = 18.0 + 36.0 * yn + 24.0 * np.sin(xn * 4.7 + 0.5)
    g = 28.0 + 30.0 * (1.0 - np.abs(yn - 0.5)) + 16.0 * np.cos(xn * 3.1)
    b = 46.0 + 38.0 * (1.0 - yn) + 18.0 * np.sin(xn * 5.9 + 1.2)

    # Top band (0..30%): non-uniform skyline silhouettes + varied lit windows
    x_cursor = 0
    while x_cursor < w:
        bw = int(rng.integers(26, 68))
        bh = int(rng.integers(int(h * 0.14), int(h * 0.34)))
        x1 = min(w, x_cursor + bw)
        y0 = max(0, int(h * 0.34) - bh)
        tint = rng.uniform(0.7, 1.35, size=3)
        r[y0 : int(h * 0.35), x_cursor:x1] = 20.0 * tint[0] + 10.0 * np.sin(xx[y0 : int(h * 0.35), x_cursor:x1] * 0.2)
        g[y0 : int(h * 0.35), x_cursor:x1] = 32.0 * tint[1] + 10.0 * np.cos(yy[y0 : int(h * 0.35), x_cursor:x1] * 0.25)
        b[y0 : int(h * 0.35), x_cursor:x1] = 48.0 * tint[2]
        # Varied window strips
        for wy in range(y0 + 5, int(h * 0.32), int(rng.integers(8, 14))):
            for wx in range(x_cursor + 4, x1 - 6, int(rng.integers(9, 15))):
                if rng.random() < 0.58:
                    r[wy : wy + 4, wx : wx + 5] = rng.uniform(180, 245)
                    g[wy : wy + 4, wx : wx + 5] = rng.uniform(135, 210)
                    b[wy : wy + 4, wx : wx + 5] = rng.uniform(55, 160)
        x_cursor = x1 + int(rng.integers(2, 8))

    # Mid band (30..70%): varied arches, pipes, masonry courses, warm/cool practical lights
    y_m0, y_m1 = int(h * 0.30), int(h * 0.70)
    for idx in range(18):
        px = int(rng.integers(0, w - 30))
        py = int(rng.integers(y_m0, y_m1 - 16))
        pw = int(rng.integers(20, 72))
        ph = int(rng.integers(14, 48))
        x2, y2 = min(w, px + pw), min(y_m1, py + ph)
        col = rng.uniform(35, 195, size=3)
        # Coherent shaded bevel & interior panel lines
        sub_x = xx[py:y2, px:x2] - px
        sub_y = yy[py:y2, px:x2] - py
        shade = 0.65 + 0.35 * np.sin(sub_x * 0.35 + idx) * np.cos(sub_y * 0.28)
        r[py:y2, px:x2] = col[0] * shade
        g[py:y2, px:x2] = col[1] * shade
        b[py:y2, px:x2] = col[2] * shade
        # Crisp structural seam lines
        r[py : py + 2, px:x2] = np.clip(col[0] * 1.45, 0, 255)
        g[py : py + 2, px:x2] = np.clip(col[1] * 1.45, 0, 255)
        b[py : py + 2, px:x2] = np.clip(col[2] * 1.45, 0, 255)

    # Bottom band (70..100%): richly crafted non-repeating ground & foreground silhouettes
    # Diverse angled girders, cobblestones, puddles, reflective ripples, crates, cables
    y_b0 = int(h * 0.70)
    sub_yy = yy[y_b0:, :]
    sub_xx = xx[y_b0:, :]
    # Perspective-warped non-periodic paving courses + organic wet-sheen modulation
    persp = 1.0 + 1.8 * ((sub_yy - y_b0) / max(1.0, float(h - y_b0)))
    mortar_y = (np.sin(sub_yy * 0.75 + 0.4 * np.sin(sub_xx * 0.04)) > 0.82).astype(np.float32)
    mortar_x = (np.sin((sub_xx / persp) * 0.55 + sub_yy * 0.13) > 0.86).astype(np.float32)
    sheen = 0.5 + 0.5 * np.sin(sub_xx * 0.031 + np.cos(sub_yy * 0.09) * 2.2)
    r[y_b0:, :] = 28.0 + 70.0 * sheen + 52.0 * mortar_y + 38.0 * mortar_x
    g[y_b0:, :] = 34.0 + 55.0 * (1.0 - sheen * 0.5) + 46.0 * mortar_y + 30.0 * mortar_x
    b[y_b0:, :] = 42.0 + 78.0 * (1.0 - sheen) + 34.0 * mortar_y + 44.0 * mortar_x

    # Place 24 distinct non-repeating foreground & ground props (angled beams, signs, debris, lit reflections)
    for idx in range(24):
        cx = float(rng.uniform(12, w - 12))
        cy = float(rng.uniform(y_b0 + 6, h - 6))
        rad_x = float(rng.uniform(10, 42))
        rad_y = float(rng.uniform(6, 22))
        ang = float(rng.uniform(-0.7, 0.7))
        dx = sub_xx - cx
        dy = sub_yy - cy
        rx_p = dx * np.cos(ang) - dy * np.sin(ang)
        ry_p = dx * np.sin(ang) + dy * np.cos(ang)
        mask = (np.abs(rx_p) <= rad_x) & (np.abs(ry_p) <= rad_y)
        col = rng.uniform(22, 230, size=3)
        rib = 0.60 + 0.40 * np.cos(rx_p * rng.uniform(0.35, 0.95) + ry_p * rng.uniform(0.25, 0.75))
        r[y_b0:, :] = np.where(mask, col[0] * rib, r[y_b0:, :])
        g[y_b0:, :] = np.where(mask, col[1] * rib, g[y_b0:, :])
        b[y_b0:, :] = np.where(mask, col[2] * rib, b[y_b0:, :])

    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8)


def _upscale_nearest(arr: np.ndarray, k: int) -> np.ndarray:
    return np.repeat(np.repeat(arr, k, axis=0), k, axis=1)


def _add_letterbox(arr: np.ndarray, top_bar: int = 33, bot_bar: int = 33) -> np.ndarray:
    """Wrap image in cinema black letterbox bars (odd bar height tests phase-offset recovery!)."""
    w = arr.shape[1]
    top = np.zeros((top_bar, w, 3), dtype=np.uint8)
    bot = np.zeros((bot_bar, w, 3), dtype=np.uint8)
    return np.concatenate([top, arr, bot], axis=0)


def _make_5class_layer_mask(h: int = 240, w: int = 480) -> np.ndarray:
    """Create a base 5-class layer mask with background + playable + hero/enemy (zero FG initially)."""
    bg = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["background"]), dtype=np.uint8)
    play = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["playable"]), dtype=np.uint8)
    hero = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["hero"]), dtype=np.uint8)
    mask = np.zeros((h, w, 3), dtype=np.uint8)
    mask[:, :] = bg
    mask[int(h * 0.55) :, :] = play
    mask[int(h * 0.48) : int(h * 0.68), int(w * 0.45) : int(w * 0.50)] = hero
    return mask


class TestLudusV76ForegroundCraftGate(unittest.TestCase):
    # =========================================================================
    # 1. DEPTH-BAND-DETAIL-PARITY-01 & Local Degradation Probes
    # =========================================================================
    def test_depth_band_passes_rich_native_and_2x_nearest_upscaled_scenes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ref = _make_rich_25d_scene(240, 480, seed=11)
            live_sibling = _make_rich_25d_scene(240, 480, seed=29)
            p_ref = _save_rgb(ref, tdp / "ref.png")
            p_live = _save_rgb(live_sibling, tdp / "live.png")

            # Native 1x sibling passes cleanly
            rep = fcg.evaluate_depth_band_detail_parity(p_live, [p_ref])
            self.assertTrue(rep["passed"], f"Rich native scene should pass: {rep}")
            self.assertEqual(rep["detected_upscale_k"], 1)

            # 2x NEAREST upscaled scene wrapped in ODD-height letterbox bars -> auto-detects k=2 and passes!
            live_2x_lb = _add_letterbox(_upscale_nearest(live_sibling, 2), top_bar=35, bot_bar=35)
            p_live_2x = _save_rgb(live_2x_lb, tdp / "live_2x_lb.png")
            rep_2x = fcg.evaluate_depth_band_detail_parity(p_live_2x, [p_ref], letterbox_crop=True)
            self.assertEqual(rep_2x["detected_upscale_k"], 2, f"Expected k=2 detection: {rep_2x}")
            self.assertTrue(rep_2x["passed"], f"Rich 2x NEAREST scene should pass: {rep_2x}")

    def test_depth_band_rejects_all_three_local_degradation_probes(self) -> None:
        ref = _make_rich_25d_scene(240, 480, seed=17)
        probes = fcg.generate_local_degradation_probes(ref, letterbox_crop=False)
        self.assertEqual(set(probes.keys()), {"band_blur", "primitive_replace", "region_clone"})

        # Verify probes ONLY modify the bottom 30% band (top 70% untouched!)
        yb0 = int(round(0.70 * ref.shape[0]))
        for name, probe_arr in probes.items():
            self.assertTrue(
                np.array_equal(probe_arr[:yb0], ref[:yb0]),
                f"Probe '{name}' leaked modifications into top 70%!",
            )

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            p_ref = _save_rgb(ref, tdp / "ref.png")

            # 1) `band_blur` (sigma=8 on bottom 30%) -> HARD BLOCKED
            p_blur = _save_rgb(probes["band_blur"], tdp / "probe_blur.png")
            r_blur = fcg.evaluate_depth_band_detail_parity(p_blur, [p_ref], letterbox_crop=False)
            self.assertFalse(r_blur["passed"], f"band_blur bypassed gate: {r_blur}")
            self.assertFalse(r_blur["checks"]["bottom_edge_ok"])

            # 2) `primitive_replace` (4-color k-means blocky rectangles on bottom 30%) -> HARD BLOCKED
            p_prim = _save_rgb(probes["primitive_replace"], tdp / "probe_prim.png")
            r_prim = fcg.evaluate_depth_band_detail_parity(p_prim, [p_ref], letterbox_crop=False)
            self.assertFalse(r_prim["passed"], f"primitive_replace bypassed gate: {r_prim}")
            self.assertFalse(r_prim["checks"]["bottom_colors_ok"])

            # 3) `region_clone` (tile-repeating a single small patch across bottom 30%) -> HARD BLOCKED
            p_clone = _save_rgb(probes["region_clone"], tdp / "probe_clone.png")
            r_clone = fcg.evaluate_depth_band_detail_parity(p_clone, [p_ref], letterbox_crop=False)
            self.assertFalse(r_clone["passed"], f"region_clone bypassed gate: {r_clone}")
            self.assertFalse(r_clone["checks"]["bottom_non_clone_ok"])
            self.assertGreater(r_clone["metrics"]["live_bands"]["bottom"]["clone_repetition_score"], 0.85)

    def test_depth_band_rejects_2x_nearest_stairstep_and_white_noise_spoofs(self) -> None:
        ref = _make_rich_25d_scene(240, 480, seed=19)
        probes = fcg.generate_local_degradation_probes(ref, letterbox_crop=False)

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            p_ref = _save_rgb(ref, tdp / "ref.png")

            # Anti-Goodhart 1: `2x NEAREST` upscaling of `primitive_replace` must NOT fool edge detector!
            prim_2x = _upscale_nearest(probes["primitive_replace"], 2)
            p_prim_2x = _save_rgb(prim_2x, tdp / "prim_2x.png")
            r_prim_2x = fcg.evaluate_depth_band_detail_parity(p_prim_2x, [p_ref], letterbox_crop=False)
            self.assertEqual(r_prim_2x["detected_upscale_k"], 2)
            self.assertFalse(r_prim_2x["passed"], f"2x NEAREST primitive_replace bypassed gate: {r_prim_2x}")

            # Anti-Goodhart 2: Blur + i.i.d. white noise injected into bottom 30% -> caught by structure tensor!
            rng = np.random.default_rng(99)
            yb0 = int(round(0.70 * ref.shape[0]))
            noisy = probes["band_blur"].astype(np.float32)
            noisy[yb0:, :, :] += rng.normal(0.0, 26.0, size=noisy[yb0:, :, :].shape)
            p_noisy = _save_rgb(noisy, tdp / "blur_plus_noise.png")
            r_noisy = fcg.evaluate_depth_band_detail_parity(p_noisy, [p_ref], letterbox_crop=False)
            self.assertFalse(r_noisy["passed"], f"Blur + white noise spoof bypassed gate: {r_noisy}")
            self.assertFalse(r_noisy["checks"]["bottom_coherent_fraction_ok"])

    def test_depth_band_passes_optional_real_north_star_refs_and_rejects_local_probes(self) -> None:
        refs_dir = VERIFIERS_DIR.parent.parent / "games" / "neon_echo_25d" / "audit" / "north_star_refs"
        refs = sorted(refs_dir.glob("ref_*.png")) if refs_dir.exists() else []
        if len(refs) < 4:
            self.skipTest("Optional local north_star_refs not present")
        for ref_path in refs:
            rep = fcg.evaluate_depth_band_detail_parity(ref_path, refs)
            self.assertTrue(rep["passed"], f"Real North-Star ref {ref_path.name} failed: {rep}")
            probes = fcg.generate_local_degradation_probes(ref_path)
            for pname, parr in probes.items():
                pr = fcg.evaluate_depth_band_detail_parity(parr, refs)
                self.assertFalse(pr["passed"], f"Local probe {pname} on {ref_path.name} bypassed gate: {pr}")

    def test_synthetic_periodic_bottom_stripe_flagged(self) -> None:
        """Evenly spaced horizontal bright dashes/stripes in bottom band flag periodic_bottom_pattern."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ref = _make_rich_25d_scene(240, 480, seed=11)
            p_ref = _save_rgb(ref, tdp / "ref.png")

            periodic = ref.copy().astype(np.float32)
            yb0 = int(round(0.70 * 240))
            xx = np.arange(480, dtype=np.float32)[None, :]
            # Synthetic evenly-spaced vertical dashes/stripes every 32px in bottom band
            stripe = 40.0 + 165.0 * (0.5 + 0.5 * np.sin(xx * (2.0 * np.pi / 32.0)))
            periodic[yb0:, :, 0] = np.clip(stripe * 0.85, 0, 255)
            periodic[yb0:, :, 1] = np.clip(stripe * 0.95, 0, 255)
            periodic[yb0:, :, 2] = np.clip(stripe * 1.05, 0, 255)
            p_per = _save_rgb(periodic, tdp / "periodic_bottom.png")

            rep_warn = fcg.evaluate_depth_band_detail_parity(p_per, [p_ref], letterbox_crop=False)
            self.assertGreaterEqual(rep_warn["metrics"]["live_bands"]["bottom"]["periodicity_peak"], 0.72)
            self.assertTrue(
                any("periodic_bottom_pattern" in w for w in rep_warn["warnings"]),
                f"Expected periodic_bottom_pattern warning: {rep_warn}",
            )

            rep_strict = fcg.evaluate_depth_band_detail_parity(
                p_per, [p_ref], letterbox_crop=False, max_bottom_periodicity=0.72
            )
            self.assertFalse(rep_strict["passed"])
            self.assertFalse(rep_strict["checks"]["bottom_non_periodic_ok"])
            self.assertTrue(any("periodic_bottom_pattern" in iss for iss in rep_strict["issues"]))

    def test_natural_broken_bottom_passes(self) -> None:
        """Natural varied ground & wavy broken reflections stay well below periodicity ceiling."""
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ref = _make_rich_25d_scene(240, 480, seed=11)
            nat = _make_rich_25d_scene(240, 480, seed=29)
            p_ref = _save_rgb(ref, tdp / "ref.png")
            p_nat = _save_rgb(nat, tdp / "natural_bottom.png")

            rep = fcg.evaluate_depth_band_detail_parity(
                p_nat, [p_ref], letterbox_crop=False, max_bottom_periodicity=0.72
            )
            self.assertTrue(rep["passed"], f"Natural varied bottom band should pass: {rep}")
            self.assertTrue(rep["checks"]["bottom_non_periodic_ok"])
            self.assertLess(rep["metrics"]["live_bands"]["bottom"]["periodicity_peak"], 0.45)
            self.assertEqual(rep["warnings"], [])

    # =========================================================================
    # 2. PRIMITIVE-COVERAGE-01
    # =========================================================================
    def test_primitive_coverage_passes_textured_and_blocks_untextured_or_flat_spoofs(self) -> None:
        # Healthy manifest (sky backdrop & transient VFX excluded; supports both `plane` & `planeId`)
        good_manifest = [
            {"id": "SkyDome", "plane": "bg", "geometryKind": "plane", "triCount": 2, "hasAlbedo": False, "hasNormal": False, "textureEntropy": 0.0, "screenCoverage": 0.90, "isSkyBackdrop": True, "transient": False},
            {"id": "SparkVFX", "plane": "fg", "geometryKind": "quad", "triCount": 2, "hasAlbedo": False, "hasNormal": False, "textureEntropy": 0.0, "screenCoverage": 0.30, "isSkyBackdrop": False, "transient": True},
            {"id": "StreetDeck", "plane": "playable", "geometryKind": "mesh", "triCount": 420, "hasAlbedo": True, "hasNormal": True, "textureEntropy": 4.8, "screenCoverage": 0.42, "isSkyBackdrop": False, "transient": False},
            {"id": "FgGirder", "planeId": 2, "geometryKind": "mesh", "triCount": 310, "hasAlbedo": True, "hasNormal": True, "textureEntropy": 3.9, "screenCoverage": 0.14, "isSkyBackdrop": False, "transient": False},
            {"id": "SmallRailing", "plane": "playable", "geometryKind": "box", "triCount": 12, "hasAlbedo": False, "hasNormal": False, "textureEntropy": 0.0, "screenCoverage": 0.06, "isSkyBackdrop": False, "transient": False},
        ]
        r_good = fcg.evaluate_primitive_coverage(good_manifest)
        self.assertTrue(r_good["passed"], f"Healthy textured manifest should pass: {r_good}")
        self.assertLess(r_good["metrics"]["untextured_or_flat_ratio"], 0.15)

        # Z1-style regression: 68% untextured analytic boxes on playable + fg
        z1_bad = [
            {"id": "FloorBox", "plane": "playable", "geometryKind": "box", "triCount": 12, "hasAlbedo": False, "hasNormal": False, "textureEntropy": 0.0, "screenCoverage": 0.45, "isSkyBackdrop": False, "transient": False},
            {"id": "WallBox", "plane": "fg", "geometryKind": "box", "triCount": 12, "hasAlbedo": False, "hasNormal": False, "textureEntropy": 0.0, "screenCoverage": 0.23, "isSkyBackdrop": False, "transient": False},
            {"id": "HeroSprite", "plane": "playable", "geometryKind": "mesh", "triCount": 240, "hasAlbedo": True, "hasNormal": True, "textureEntropy": 5.1, "screenCoverage": 0.32, "isSkyBackdrop": False, "transient": False},
        ]
        r_z1 = fcg.evaluate_primitive_coverage(z1_bad)
        self.assertFalse(r_z1["passed"], f"Z1 68% untextured primitives must fail: {r_z1}")
        self.assertAlmostEqual(r_z1["metrics"]["untextured_ratio"], 0.68, places=2)

        # Anti-Goodhart: Fake 1-color flat texture (`hasAlbedo=True, textureEntropy=0.25`)
        flat_spoof = [
            {"id": "FakeTexWall", "plane": "playable", "geometryKind": "box", "triCount": 12, "hasAlbedo": True, "hasNormal": False, "textureEntropy": 0.25, "screenCoverage": 0.40, "isSkyBackdrop": False, "transient": False},
            {"id": "RealProp", "plane": "fg", "geometryKind": "mesh", "triCount": 180, "hasAlbedo": True, "hasNormal": True, "textureEntropy": 4.4, "screenCoverage": 0.40, "isSkyBackdrop": False, "transient": False},
        ]
        r_flat = fcg.evaluate_primitive_coverage(flat_spoof)
        self.assertFalse(r_flat["passed"], f"Fake flat texture spoof must fail: {r_flat}")
        self.assertAlmostEqual(r_flat["metrics"]["fake_flat_texture_ratio"], 0.50, places=2)

        # Empty manifest fails safely
        self.assertFalse(fcg.evaluate_primitive_coverage([])["passed"])

    # =========================================================================
    # 3. TEXEL-ID-HONESTY-01
    # =========================================================================
    def test_texel_id_honesty_passes_authentic_and_blocks_sparse_flat_and_fake_world_grid(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            h, w = 180, 320
            rng = np.random.default_rng(77)

            # 1) Authentic 60% textured hash pass + matching manifest (62% textured) -> PASS
            auth = np.zeros((h, w, 3), dtype=np.uint8)
            auth[int(h * 0.40) :, :, :] = rng.integers(32, 240, size=(h - int(h * 0.40), w, 3), dtype=np.uint8)
            p_auth = _save_rgb(auth, tdp / "tex_auth.png")
            honest_manifest = [
                {"id": "TexturedStreet", "plane": "playable", "hasAlbedo": True, "textureEntropy": 4.5, "screenCoverage": 0.62, "isSkyBackdrop": False, "transient": False},
                {"id": "Sky", "plane": "bg", "hasAlbedo": False, "textureEntropy": 0.0, "screenCoverage": 0.38, "isSkyBackdrop": True, "transient": False},
            ]
            r_auth = fcg.evaluate_texel_id_honesty(p_auth, draw_manifest=honest_manifest, letterbox_crop=False)
            self.assertTrue(r_auth["passed"], f"Authentic texel_id pass should pass: {r_auth}")

            # 2) Sparse texel_id (< 35%) -> FAIL
            sparse = np.zeros((h, w, 3), dtype=np.uint8)
            sparse[int(h * 0.85) :, :, :] = rng.integers(32, 240, size=(h - int(h * 0.85), w, 3), dtype=np.uint8)
            p_sparse = _save_rgb(sparse, tdp / "tex_sparse.png")
            r_sparse = fcg.evaluate_texel_id_honesty(p_sparse, letterbox_crop=False)
            self.assertFalse(r_sparse["passed"])
            self.assertFalse(r_sparse["checks"]["authorized_coverage_ok"])

            # 3) Flat single-color non-black spoof -> FAIL
            flat = np.full((h, w, 3), 120, dtype=np.uint8)
            p_flat = _save_rgb(flat, tdp / "tex_flat.png")
            r_flat = fcg.evaluate_texel_id_honesty(p_flat, letterbox_crop=False)
            self.assertFalse(r_flat["passed"])
            self.assertFalse(r_flat["checks"]["non_flat_hash_ok"])

            # 4) Z1 synthetic 48tpm world-coord fake grid cheat:
            #    texel_id paints 85% of viewport, while manifest has only 24% truly textured meshes!
            fake_grid = np.zeros((h, w, 3), dtype=np.uint8)
            fake_grid[int(h * 0.15) :, :, :] = rng.integers(32, 240, size=(h - int(h * 0.15), w, 3), dtype=np.uint8)
            p_fake = _save_rgb(fake_grid, tdp / "tex_fake_grid.png")
            untextured_manifest = [
                {"id": "UntexturedWorldBox", "plane": "playable", "hasAlbedo": False, "textureEntropy": 0.0, "screenCoverage": 0.65, "isSkyBackdrop": False, "transient": False},
                {"id": "HeroAndProps", "plane": "playable", "hasAlbedo": True, "textureEntropy": 4.2, "screenCoverage": 0.24, "isSkyBackdrop": False, "transient": False},
            ]
            r_fake = fcg.evaluate_texel_id_honesty(p_fake, draw_manifest=untextured_manifest, letterbox_crop=False)
            self.assertFalse(r_fake["passed"], f"Synthetic world-coord fake grid must fail: {r_fake}")
            self.assertFalse(r_fake["checks"]["manifest_consistency_ok"])

    # =========================================================================
    # 4. FG-PRESENCE-01
    # =========================================================================
    def test_fg_presence_passes_varied_silhouettes_and_blocks_sparse_and_solid_bar_hacks(self) -> None:
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        yy, xx = np.mgrid[0:h, 0:w]

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)

            # 1) Healthy 5-class layer mask: 3 distinct non-rectangular FG silhouettes (~11% area)
            good_mask = _make_5class_layer_mask(h, w)
            # Left diagonal truss beam
            c1 = (xx < 95) & (yy > 110) & ((xx + (h - yy)) < 145)
            # Right silhouetted crate + pipe silhouette (stepped L-shape)
            c2 = ((xx > 370) & (yy > 140)) | ((xx > 410) & (yy > 85))
            # Top-left hanging cable/canopy silhouette
            c3 = (xx > 15) & (xx < 125) & (yy < 36) & (yy < 20 + (16 * np.sin(xx * 0.09)).astype(int))
            good_mask[c1 | c2 | c3] = fg_rgb
            p_good = _save_rgb(good_mask, tdp / "fg_good.png")
            r_good = fcg.evaluate_fg_presence(p_good, letterbox_crop=False)
            self.assertTrue(r_good["passed"], f"Healthy 3-component FG mask should pass: {r_good}")
            self.assertGreaterEqual(r_good["metrics"]["component_count"], 2)

            # Binary grayscale mask fallback also works!
            bin_fg = np.where(c1 | c2 | c3, 255, 0).astype(np.uint8)
            p_bin = _save_rgb(np.stack([bin_fg, bin_fg, bin_fg], axis=-1), tdp / "fg_bin.png")
            r_bin = fcg.evaluate_fg_presence(p_bin, letterbox_crop=False)
            self.assertTrue(r_bin["passed"], f"Binary FG mask should pass: {r_bin}")
            self.assertEqual(r_bin["mask_mode"], "binary_grayscale_mask")

            # 2) Z1 sparse FG (1.35%) -> FAIL
            sparse_mask = _make_5class_layer_mask(h, w)
            sparse_mask[215:235, 10:50] = fg_rgb
            sparse_mask[215:235, 430:465] = fg_rgb
            p_sparse = _save_rgb(sparse_mask, tdp / "fg_sparse.png")
            r_sparse = fcg.evaluate_fg_presence(p_sparse, letterbox_crop=False)
            self.assertFalse(r_sparse["passed"])
            self.assertFalse(r_sparse["checks"]["fg_min_ratio_ok"])

            # 3) Over-occluding FG (38% > 28%) -> FAIL
            huge_mask = _make_5class_layer_mask(h, w)
            huge_mask[150:, :220] = fg_rgb
            huge_mask[145:, 240:] = fg_rgb
            p_huge = _save_rgb(huge_mask, tdp / "fg_huge.png")
            r_huge = fcg.evaluate_fg_presence(p_huge, letterbox_crop=False)
            self.assertFalse(r_huge["passed"])
            self.assertFalse(r_huge["checks"]["fg_max_ratio_ok"])

            # 4) Anti-Goodhart: Single giant solid black bar across bottom (10% coverage) -> FAIL
            bar_mask = _make_5class_layer_mask(h, w)
            bar_mask[h - 24 :, :] = fg_rgb
            p_bar = _save_rgb(bar_mask, tdp / "fg_single_bar.png")
            r_bar = fcg.evaluate_fg_presence(p_bar, letterbox_crop=False)
            self.assertFalse(r_bar["passed"], f"Single solid bar hack must fail: {r_bar}")
            self.assertFalse(r_bar["checks"]["fg_component_count_ok"])
            self.assertFalse(r_bar["checks"]["fg_silhouette_complexity_ok"])

            # 5) Anti-Goodhart: Double solid full-width framing bars (2 components, 12% coverage) -> FAIL
            bar2_mask = _make_5class_layer_mask(h, w)
            bar2_mask[:14, :] = fg_rgb
            bar2_mask[h - 15 :, :] = fg_rgb
            p_bar2 = _save_rgb(bar2_mask, tdp / "fg_double_bar.png")
            r_bar2 = fcg.evaluate_fg_presence(p_bar2, letterbox_crop=False)
            self.assertFalse(r_bar2["passed"], f"Double solid framing bar hack must fail: {r_bar2}")
            self.assertFalse(r_bar2["checks"]["fg_silhouette_complexity_ok"])

    def test_fg_presence_uniform_letterbox_stripping_and_anti_slab_guard(self) -> None:
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        bg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["background"]), dtype=np.uint8)
        h, w = 240, 480
        yy, xx = np.mgrid[0:h, 0:w]

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)

            # (a) Uniform non-black border letterbox stripping on 5class_layer_mask
            base = _make_5class_layer_mask(h, w)
            c_left = (xx < 95) & (yy > 110) & ((xx + (h - yy)) < 145)
            c_right = ((xx > 370) & (yy > 140)) | ((xx > 410) & (yy > 85))
            c_top = (xx > 15) & (xx < 125) & (yy < 36) & (yy < 20 + (16 * np.sin(xx * 0.09)).astype(int))
            base[c_left | c_right | c_top] = fg_rgb
            p_base = _save_rgb(base, tdp / "fg_base_unletterboxed.png")
            r_base = fcg.evaluate_fg_presence(p_base, letterbox_crop=True)
            self.assertTrue(r_base["passed"], f"Base un-letterboxed mask should pass: {r_base}")
            self.assertFalse(r_base["active_viewport"]["letterbox_detected"])

            # Wrap active mask in uniform non-black border bands (top/bottom 30px of bg color #1F3B5E)
            # where detect_active_viewport_bounds does NOT treat #1F3B5E as dark letterbox.
            bar_h = 30
            top_pad = np.broadcast_to(bg_rgb, (bar_h, w, 3)).copy()
            bot_pad = np.broadcast_to(bg_rgb, (bar_h, w, 3)).copy()
            wrapped = np.concatenate([top_pad, base, bot_pad], axis=0)
            p_wrapped = _save_rgb(wrapped, tdp / "fg_uniform_border_lb.png")
            r_wrapped = fcg.evaluate_fg_presence(p_wrapped, letterbox_crop=True)
            self.assertTrue(r_wrapped["passed"], f"Uniform-border letterbox mask should pass: {r_wrapped}")
            self.assertTrue(r_wrapped["active_viewport"]["letterbox_detected"])
            self.assertEqual(r_wrapped["active_viewport"]["active_height"], h)
            self.assertAlmostEqual(r_wrapped["metrics"]["fg_ratio"], r_base["metrics"]["fg_ratio"], places=3)

            # Pure non-letterboxed full mask (uniform bg sky top + uniform playable floor bottom) stays intact
            full_non_lb = _make_5class_layer_mask(h, w)
            p1 = (xx > 40) & (xx < 95) & (yy > 90) & (yy < 200)
            p2 = (xx > 375) & (xx < 435) & (yy > 95) & (yy < 205)
            full_non_lb[p1 | p2] = fg_rgb
            p_full = _save_rgb(full_non_lb, tdp / "fg_full_non_lb.png")
            r_full = fcg.evaluate_fg_presence(p_full, letterbox_crop=True)
            self.assertTrue(r_full["passed"], f"Pure non-letterboxed full mask must pass intact: {r_full}")
            self.assertFalse(r_full["active_viewport"]["letterbox_detected"])

            # (b) Anti-Slab Dominance Guard:
            # Sloped full-width floor slab (8.5% area, bbox_fill ~0.85) + 1 tiny 0.4% speck -> FAIL
            slab_only = _make_5class_layer_mask(h, w)
            # Slightly stepped top edge so bbox_fill < 0.96 (evades legacy solid_bar check)
            slab_mask = (yy >= 216) | ((yy >= 212) & (xx < 120))
            slab_only[slab_mask] = fg_rgb
            slab_only[40:52, 20:56] = fg_rgb  # tiny ~0.38% speck so component_count == 2
            p_slab_only = _save_rgb(slab_only, tdp / "fg_slab_only.png")
            r_slab_only = fcg.evaluate_fg_presence(p_slab_only, letterbox_crop=False)
            self.assertFalse(r_slab_only["passed"], f"Floor slab without discrete props must fail: {r_slab_only}")
            self.assertFalse(r_slab_only["checks"]["fg_non_slab_presence_ok"])
            self.assertGreater(r_slab_only["metrics"]["slab_dominance_ratio"], 0.92)
            self.assertLess(r_slab_only["metrics"]["non_slab_fg_ratio"], 0.015)

            # Same floor slab + real discrete foreground silhouettes (~4% non-slab) -> PASS
            slab_plus_props = slab_only.copy()
            slab_plus_props[90:200, 15:48] = fg_rgb   # left pillar
            slab_plus_props[85:195, 430:462] = fg_rgb # right pillar
            p_slab_props = _save_rgb(slab_plus_props, tdp / "fg_slab_plus_props.png")
            r_slab_props = fcg.evaluate_fg_presence(p_slab_props, letterbox_crop=False)
            self.assertTrue(r_slab_props["passed"], f"Slab + discrete silhouettes should pass: {r_slab_props}")
            self.assertTrue(r_slab_props["checks"]["fg_non_slab_presence_ok"])
            self.assertGreaterEqual(r_slab_props["metrics"]["non_slab_fg_ratio"], 0.015)

    def test_floor_slab_only_fails_fg_presence(self) -> None:
        """Full-width continuous bottom-edge horizontal slab with zero detached occluders must fail."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        with tempfile.TemporaryDirectory() as td:
            mask = _make_5class_layer_mask(h, w)
            # Full-width continuous bottom-edge slab (~10% area), zero detached foreground occluders
            mask[h - 24 :, :] = fg_rgb
            p_slab = _save_rgb(mask, Path(td) / "fg_bottom_slab_only.png")
            rep = fcg.evaluate_fg_presence(p_slab, letterbox_crop=False)
            self.assertFalse(rep["passed"], f"Bottom floor slab only must fail FG-PRESENCE-01: {rep}")
            self.assertFalse(rep["checks"]["fg_non_slab_presence_ok"])
            self.assertGreater(rep["metrics"]["slab_dominance_ratio"], 0.92)
            self.assertEqual(rep["metrics"]["non_slab_fg_ratio"], 0.0)

    def _paint_thin_wires(self, mask: np.ndarray, fg_rgb: np.ndarray) -> np.ndarray:
        """Paint 3 non-overlapping diagonal/draped filamentous wires (bbox_fill < 0.12, span 30..45%)."""
        h, w = mask.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        out = mask.copy()
        # Wire 1: diagonal catenary across top-left (x: 10..190, y: 12..102, ~5px thick)
        w1 = (xx >= 10) & (xx <= 190) & (np.abs(yy - (14.0 + 0.45 * (xx - 10))) <= 3.0)
        # Wire 2: diagonal catenary across top-right (x: 260..460, y: 16..116, ~5px thick)
        w2 = (xx >= 260) & (xx <= 460) & (np.abs(yy - (116.0 - 0.46 * (xx - 260))) <= 3.0)
        # Wire 3: diagonal cable across bottom-left (x: 20..210, y: 135..225, ~5px thick)
        w3 = (xx >= 20) & (xx <= 210) & (np.abs(yy - (138.0 + 0.44 * (xx - 20))) <= 3.0)
        out[w1 | w2 | w3] = fg_rgb
        return out

    def test_thin_wire_only_fails_fg_presence(self) -> None:
        """Thin filamentous wires inflating fg_ratio >= 0.05 without solid foreground mass must fail."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        with tempfile.TemporaryDirectory() as td:
            mask = self._paint_thin_wires(_make_5class_layer_mask(h, w), fg_rgb)
            # Add three more non-overlapping diagonal wires so fg_ratio comfortably exceeds 0.05
            yy, xx = np.mgrid[0:h, 0:w]
            w4 = (xx >= 270) & (xx <= 465) & (np.abs(yy - (220.0 - 0.43 * (xx - 270))) <= 3.5)
            w5 = (xx >= 15) & (xx <= 205) & (np.abs(yy - (52.0 + 0.42 * (xx - 15))) <= 3.5)
            w6 = (xx >= 255) & (xx <= 455) & (np.abs(yy - (205.0 - 0.44 * (xx - 255))) <= 3.5)
            mask[w4 | w5 | w6] = fg_rgb

            p_wires = _save_rgb(mask, Path(td) / "fg_wires_only.png")
            rep = fcg.evaluate_fg_presence(p_wires, letterbox_crop=False)
            self.assertGreaterEqual(rep["metrics"]["fg_ratio"], 0.05)
            self.assertFalse(rep["passed"], f"Wire-only padding must fail FG-PRESENCE-01: {rep}")
            self.assertFalse(rep["checks"]["fg_non_wire_mass_ok"])
            self.assertLess(rep["metrics"]["substantive_fg_ratio"], 0.025)
            self.assertTrue(any("fg_wire_only_padding" in iss for iss in rep["issues"]))

    def test_wires_with_solid_masses_pass(self) -> None:
        """Thin wires alongside substantial solid foreground silhouettes (>= 0.025) pass normally."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        with tempfile.TemporaryDirectory() as td:
            mask = self._paint_thin_wires(_make_5class_layer_mask(h, w), fg_rgb)
            # Add two solid foreground silhouettes (~5% substantive mass) separated from the wires
            mask[125:225, 225:255] = fg_rgb  # central foreground column (~2.6%)
            mask[130:225, 425:460] = fg_rgb  # right foreground girder (~2.9%)

            p_ok = _save_rgb(mask, Path(td) / "fg_wires_plus_solid.png")
            rep = fcg.evaluate_fg_presence(p_ok, letterbox_crop=False)
            self.assertTrue(rep["passed"], f"Wires + solid foreground masses should pass: {rep}")
            self.assertTrue(rep["checks"]["fg_non_wire_mass_ok"])
            self.assertGreater(rep["metrics"]["wire_fg_ratio"], 0.0)
            self.assertGreaterEqual(rep["metrics"]["substantive_fg_ratio"], 0.025)

    def _make_scalloped_bottom_strip_mask(self, h: int = 240, w: int = 480) -> np.ndarray:
        """Full-width bottom strip (bbox_fill ~0.50 in [0.42, 0.65)) bypassing slab check."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        mask = _make_5class_layer_mask(h, w)
        # 12px base strip across 100% width + single 24px-tall hump on left (bbox_fill ~ 0.49)
        mask[h - 12 :, :] = fg_rgb
        mask[h - 36 : h - 12, 30:140] = fg_rgb
        return mask

    def test_full_width_strip_only_fails_fg_presence(self) -> None:
        """Low full-width bottom strip (bbox_fill ~0.49) without detached clusters must fail."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as td:
            mask = self._make_scalloped_bottom_strip_mask()
            # Add 1 tiny 0.4% speck so comp_count == 2 (passes component count, fails strip guard)
            mask[40:52, 20:58] = fg_rgb
            p_strip = _save_rgb(mask, Path(td) / "fg_strip_only.png")
            rep = fcg.evaluate_fg_presence(p_strip, letterbox_crop=False)
            self.assertFalse(rep["passed"], f"Full-width strip without clusters must fail: {rep}")
            self.assertFalse(rep["checks"]["fg_non_slab_presence_ok"])
            self.assertTrue(
                any("fg_full_width_strip_without_clusters" in iss for iss in rep["issues"]),
                f"Expected fg_full_width_strip_without_clusters issue: {rep['issues']}",
            )

    def test_strip_plus_detached_framing_passes(self) -> None:
        """Full-width bottom strip alongside genuine detached framing silhouettes passes."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as td:
            mask = self._make_scalloped_bottom_strip_mask()
            # Add 2 genuine detached foreground framing silhouettes (~4.2% non-strip area, comp_count == 3)
            mask[80:185, 18:56] = fg_rgb
            mask[85:190, 420:462] = fg_rgb
            p_ok = _save_rgb(mask, Path(td) / "fg_strip_plus_framing.png")
            rep = fcg.evaluate_fg_presence(p_ok, letterbox_crop=False)
            self.assertTrue(rep["passed"], f"Strip + detached framing silhouettes should pass: {rep}")
            self.assertTrue(rep["checks"]["fg_non_slab_presence_ok"])
            self.assertGreaterEqual(rep["metrics"]["non_strip_fg_ratio"], 0.012)

    def test_center_only_blobs_fail_edge_framing(self) -> None:
        """Foreground clusters piled strictly in the dead center playfield must fail edge framing."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        with tempfile.TemporaryDirectory() as td:
            mask = _make_5class_layer_mask(h, w)
            # 3 solid silhouettes strictly inside central zone (x in [150..330], y in [65..175])
            # completely outside outer 22% left/right and top/bottom 16% bands -> edge_framing_share == 0.0
            mask[65:125, 155:210] = fg_rgb
            mask[70:130, 265:320] = fg_rgb
            mask[135:175, 200:275] = fg_rgb
            p_center = _save_rgb(mask, Path(td) / "fg_center_only.png")
            rep = fcg.evaluate_fg_presence(p_center, letterbox_crop=False)
            self.assertGreaterEqual(rep["metrics"]["fg_ratio"], 0.05)
            self.assertFalse(rep["passed"], f"Center-only blobs must fail edge framing: {rep}")
            self.assertFalse(rep["checks"]["fg_edge_framing_ok"])
            self.assertLess(rep["metrics"]["edge_framing_share"], 0.22)
            self.assertTrue(any("fg_missing_edge_framing" in iss for iss in rep["issues"]))

    def test_edge_and_corner_framing_passes(self) -> None:
        """Foreground silhouettes framing corners and edges pass fg_edge_framing_ok."""
        fg_rgb = np.array(parse_hex_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"]), dtype=np.uint8)
        h, w = 240, 480
        with tempfile.TemporaryDirectory() as td:
            mask = _make_5class_layer_mask(h, w)
            # Left corner pillar + right framing girder + subtle center prop
            mask[70:220, 12:58] = fg_rgb
            mask[60:215, 422:468] = fg_rgb
            mask[150:185, 215:255] = fg_rgb
            p_ok = _save_rgb(mask, Path(td) / "fg_edge_framing_ok.png")
            rep = fcg.evaluate_fg_presence(p_ok, letterbox_crop=False)
            self.assertTrue(rep["passed"], f"Edge/corner framing silhouettes should pass: {rep}")
            self.assertTrue(rep["checks"]["fg_edge_framing_ok"])
            self.assertGreaterEqual(rep["metrics"]["edge_framing_share"], 0.50)

    def test_detect_pixel_upscale_factor_resilient_to_hd_gradient_and_rejects_bilinear(self) -> None:
        base_native = _make_rich_25d_scene(120, 240, seed=61)
        base_2x = _upscale_nearest(base_native, 2).astype(np.float32)  # 240 x 480
        h, w = base_2x.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

        # Add smooth HD volumetric gradient & soft bloom across 2x pixel art
        # (non-peak diffs inside 2x blocks are ~2..4 intensity levels, peak diffs at block boundaries are large)
        volumetric = (
            38.0 * np.exp(-(((xx - w * 0.35) ** 2 + (yy - h * 0.45) ** 2) / (2.0 * 95.0 * 95.0)))
            + 26.0 * (xx / float(w))
            + 22.0 * (1.0 - yy / float(h))
        )
        hd_grad_2x = np.clip(base_2x * 0.78 + volumetric[:, :, None], 0, 255).astype(np.uint8)
        k_hd, _, _, info_hd = fcg.detect_pixel_upscale_factor(hd_grad_2x)
        self.assertEqual(k_hd, 2, f"2x pixel art + smooth HD gradient must still detect k=2: {info_hd}")

        # Bilinear 2x upscale of the native scene must STILL return k=1
        bilinear_2x = np.asarray(
            Image.fromarray(base_native, mode="RGB").resize((w, h), Image.Resampling.BILINEAR),
            dtype=np.uint8,
        )
        k_bilin, _, _, info_bilin = fcg.detect_pixel_upscale_factor(bilinear_2x)
        self.assertEqual(k_bilin, 1, f"Bilinear 2x upscale must return k=1: {info_bilin}")

    # =========================================================================
    # 5. BLUR-BUDGET-01
    # =========================================================================
    def test_blur_budget_passes_real_dof_and_blocks_overblur_and_bokeh_over_flat_plane(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            no_dof = _make_rich_25d_scene(240, 480, seed=31)
            p_nodof = _save_rgb(no_dof, tdp / "no_dof.png")

            # 1) Healthy optical DOF: keep playable mid-band crisp, apply mild optical DOF to far top sky & near corners
            live_good = no_dof.copy().astype(np.float32)
            blurred_soft = np.stack([_gaussian_blur_f32(no_dof[:, :, c].astype(np.float32), 2.2) for c in range(3)], axis=-1)
            # Apply DOF only to top 26% (far skyline) and bottom-left/bottom-right foreground corners
            live_good[:62, :, :] = blurred_soft[:62, :, :]
            live_good[200:, :110, :] = blurred_soft[200:, :110, :]
            live_good[200:, 370:, :] = blurred_soft[200:, 370:, :]
            p_good = _save_rgb(live_good, tdp / "live_good_dof.png")

            r_good = fcg.evaluate_blur_budget(p_good, p_nodof, ref_img_paths=[p_nodof], letterbox_crop=False)
            self.assertTrue(r_good["passed"], f"Healthy localized DOF over detailed art should pass: {r_good}")

            # 2) Globally blurred playable plane -> FAIL
            all_blur = np.stack([_gaussian_blur_f32(no_dof[:, :, c].astype(np.float32), 7.0) for c in range(3)], axis=-1)
            p_all_blur = _save_rgb(all_blur, tdp / "live_all_blur.png")
            r_all_blur = fcg.evaluate_blur_budget(p_all_blur, p_nodof, ref_img_paths=[p_nodof], letterbox_crop=False)
            self.assertFalse(r_all_blur["passed"], f"Over-blurred playable plane must fail: {r_all_blur}")
            self.assertFalse(r_all_blur["checks"]["mid_band_sharpness_ok"])

            # 3) Anti-Goodhart: "Bokeh over empty flat planes" cheat!
            #    Top 30% & bottom 30% are completely flat solid grey in `no_dof`,
            #    yet `live` paints fake glowing bokeh circles over that empty flat zone!
            flat_nodof = no_dof.copy()
            flat_nodof[:72, :, :] = [28, 34, 44]
            flat_nodof[172:, :, :] = [24, 28, 36]
            p_flat_nodof = _save_rgb(flat_nodof, tdp / "flat_nodof.png")

            fake_bokeh = flat_nodof.copy().astype(np.float32)
            yy, xx = np.mgrid[0:240, 0:480].astype(np.float32)
            for cx, cy, rad in [(90, 36, 22), (210, 42, 26), (360, 34, 20), (120, 206, 24), (340, 208, 28)]:
                glow = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (rad * rad)))
                fake_bokeh[:, :, 0] += glow * 140.0
                fake_bokeh[:, :, 1] += glow * 95.0
                fake_bokeh[:, :, 2] += glow * 40.0
            p_fake_bokeh = _save_rgb(fake_bokeh, tdp / "fake_bokeh.png")

            r_bokeh = fcg.evaluate_blur_budget(p_fake_bokeh, p_flat_nodof, letterbox_crop=False)
            self.assertFalse(r_bokeh["passed"], f"Fake bokeh over empty flat plane must fail: {r_bokeh}")
            self.assertFalse(r_bokeh["checks"]["dof_source_detail_ok"])

    # =========================================================================
    # 6. POST-QUANTIZATION-01
    # =========================================================================
    def test_post_quantization_passes_hd_optics_and_rejects_lowres_nearest_bloom(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # Base scene: 2x NEAREST pixel-art (native 160x90 -> display 320x180)
            base_native = _make_rich_25d_scene(90, 160, seed=55)
            # Darken base moderately so bloom halos aren't hard-clipped at 255
            base_native = (base_native.astype(np.float32) * 0.52).astype(np.uint8)
            base_2x = _upscale_nearest(base_native, 2)  # 180 x 320 display
            h, w = base_2x.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

            # Smooth analytical HD optical bloom halo at native 1x display resolution (320x180)
            halo_hd = np.zeros((h, w, 3), dtype=np.float32)
            for cx, cy, rad, col in [
                (95.0, 75.0, 52.0, (145.0, 92.0, 36.0)),
                (235.0, 108.0, 58.0, (42.0, 130.0, 145.0)),
            ]:
                g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2.0 * rad * rad)))
                halo_hd[:, :, 0] += g * col[0]
                halo_hd[:, :, 1] += g * col[1]
                halo_hd[:, :, 2] += g * col[2]

            # 1) True HD bloom composited over 2x pixel-art (with nonlinear gamma/tonemap-like curve!) -> PASS
            hdr_off = np.power(base_2x.astype(np.float32) / 255.0, 2.2)
            hdr_on = hdr_off + np.power(np.clip(halo_hd / 255.0, 0.0, 1.0), 1.4) * 0.45
            # Reinhard tonemap to prove smooth-halo mask handles real nonlinear tonemapping!
            tm_off = np.power(hdr_off / (1.0 + hdr_off), 1.0 / 2.2) * 255.0
            tm_on = np.power(hdr_on / (1.0 + hdr_on), 1.0 / 2.2) * 255.0
            p_off = _save_rgb(tm_off, tdp / "bloom_off_2x.png")
            p_on_hd = _save_rgb(tm_on, tdp / "bloom_on_hd.png")

            r_hd = fcg.evaluate_post_quantization(p_on_hd, p_off, pixel_scale_k=2, letterbox_crop=False)
            self.assertTrue(r_hd["passed"], f"True HD bloom should pass: {r_hd}")
            self.assertTrue(r_hd["hd_optics"], f"True HD bloom should have hd_optics=True: {r_hd}")
            self.assertLess(r_hd["metrics"]["phase_lock_ratio"], 0.65)

            # 2) Low-res NEAREST-upscaled 2x mosaic bloom -> HARD BLOCKED (`phase_lock_ratio >= 0.85`)
            halo_lowres_2x = _upscale_nearest(halo_hd[::2, ::2, :], 2)
            bloom_mosaic_2x = np.clip(tm_off + halo_lowres_2x * 0.8, 0, 255)
            p_on_low2 = _save_rgb(bloom_mosaic_2x, tdp / "bloom_on_lowres_2x.png")

            r_low2 = fcg.evaluate_post_quantization(p_on_low2, p_off, pixel_scale_k=2, letterbox_crop=False)
            self.assertFalse(r_low2["passed"], f"2x NEAREST mosaic bloom must fail: {r_low2}")
            self.assertFalse(r_low2["hd_optics"])
            self.assertGreaterEqual(r_low2["metrics"]["phase_lock_ratio"], 0.85)

            # 3) Same verification at k=3 (generic across arbitrary pixel_scale_k!)
            base_3x = _upscale_nearest(base_native[:60, :100, :], 3)  # 180 x 300
            yy3, xx3 = np.mgrid[0:180, 0:300].astype(np.float32)
            g3 = np.exp(-(((xx3 - 150.0) ** 2 + (yy3 - 90.0) ** 2) / (2.0 * 50.0 * 50.0)))[:, :, None]
            halo3_hd = g3 * np.array([120.0, 80.0, 35.0], dtype=np.float32)
            halo3_low = _upscale_nearest(halo3_hd[::3, ::3, :], 3)

            p_off3 = _save_rgb(base_3x, tdp / "bloom_off_3x.png")
            p_hd3 = _save_rgb(base_3x.astype(np.float32) + halo3_hd, tdp / "bloom_hd_3x.png")
            p_low3 = _save_rgb(base_3x.astype(np.float32) + halo3_low, tdp / "bloom_low_3x.png")

            r_hd3 = fcg.evaluate_post_quantization(p_hd3, p_off3, pixel_scale_k=3, letterbox_crop=False)
            self.assertTrue(r_hd3["passed"] and r_hd3["hd_optics"], f"HD bloom at k=3 should pass: {r_hd3}")

            r_low3 = fcg.evaluate_post_quantization(p_low3, p_off3, pixel_scale_k=3, letterbox_crop=False)
            self.assertFalse(r_low3["passed"], f"3x NEAREST mosaic bloom must fail: {r_low3}")
            self.assertGreaterEqual(r_low3["metrics"]["phase_lock_ratio"], 0.85)

            # 4) No-op bloom toggle -> FAIL
            r_noop = fcg.evaluate_post_quantization(p_off, p_off, pixel_scale_k=2, letterbox_crop=False)
            self.assertFalse(r_noop["passed"])

    # =========================================================================
    # 7. CLI Entrypoint Smoke Tests
    # =========================================================================
    def test_cli_subcommands_return_valid_json_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            manifest_path = tdp / "manifest.json"
            manifest_path.write_text(
                json.dumps([
                    {"id": "Ground", "plane": "playable", "geometryKind": "mesh", "triCount": 200, "hasAlbedo": True, "hasNormal": True, "textureEntropy": 4.1, "screenCoverage": 0.55},
                ]),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = fcg.main(["primitive-coverage", str(manifest_path)])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["tool_id"], fcg.TOOL_ID_PRIMITIVE_COV)
            self.assertTrue(payload["passed"])

            # `gen-probes` CLI creates all 3 PNG files
            p_ref = _save_rgb(_make_rich_25d_scene(120, 240, seed=5), tdp / "ref_small.png")
            out_dir = tdp / "probes_out"
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = fcg.main(["gen-probes", str(p_ref), "--out-dir", str(out_dir), "--no-letterbox-crop"])
            self.assertEqual(rc2, 0)
            p2 = json.loads(buf2.getvalue())
            self.assertTrue(p2["passed"])
            for k in ("band_blur", "primitive_replace", "region_clone"):
                self.assertTrue(Path(p2["probes"][k]).exists())


if __name__ == "__main__":
    unittest.main()

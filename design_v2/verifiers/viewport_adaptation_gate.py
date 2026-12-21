#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.9 — Universal Portrait & Multi-Aspect Viewport Adaptation Gate
(`verifiers/viewport_adaptation_gate.py`, Gate ID: `PORTRAIT-VIEWPORT-ADAPTATION-01`)

100% game-agnostic, genre-agnostic, pure NumPy + Pillow verifier adhering strictly to
AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Catches common mobile-portrait web/3D game adaptation failures:
  - Postage-stamp 16:9 horizontal slit in portrait mode (`stage_height_ratio < 0.55`,
    leaving 60–75% of the vertical phone screen as an empty black void);
  - Dead-void horizontal bands in the rendered portrait screenshot (contiguous near-black
    flat rows exceeding `max_dead_void_ratio`);
  - Shrunk desktop HUD scaled to illegible <9 CSS px text or untappable <30 CSS px targets;
  - Tunnel-vision portrait 3D camera cropping (failing Hor+ horizontal playfield preservation).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np
from PIL import Image

GATE_ID = "PORTRAIT-VIEWPORT-ADAPTATION-01"
ALWAYS_LANDSCAPE_GATE_ID = "ALWAYS-LANDSCAPE-DPAD-01"
MOBILE_ZOOM_PERF_GATE_ID = "MOBILE-ZOOM-LOCK-AND-PERF-BUDGET-01"
MOBILE_TBDR_BOOT_GATE_ID = "MOBILE-TBDR-AND-INSTANT-OPEN-01"
NATIVE_HD_GPU_GATE_ID = "NATIVE-HD-GPU-EFFICIENCY-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

DEFAULT_PORTRAIT_THRESHOLDS: Dict[str, float] = {
    "min_stage_height_ratio_playing": 0.55,
    "min_stage_height_ratio_title": 0.78,
    "min_stage_width_ratio": 0.92,
    "max_dead_void_row_ratio": 0.38,
    "min_ui_font_css_px": 9.0,
    "min_touch_target_css_px": 30.0,
    "min_camera_hor_span_m": 7.5,
    "min_backing_short_edge_px": 600.0,
}

DEFAULT_ALWAYS_LANDSCAPE_THRESHOLDS: Dict[str, float] = {
    "min_stage_aspect_ratio": 1.55,
    "max_stage_aspect_ratio": 2.35,
    "min_area_coverage": 0.78,
    "min_dpad_size_css_px": 108.0,
    "min_action_btn_css_px": 42.0,
    "max_dead_void_row_ratio": 0.42,
    "min_cardinal_axis_mag": 0.40,
    "max_cardinal_cross_axis": 0.45,
    "min_diagonal_axis_mag": 0.30,
}

DEFAULT_MOBILE_ZOOM_PERF_THRESHOLDS: Dict[str, float] = {
    "max_visual_viewport_scale": 1.01,
    "max_mobile_scene_pixels": 2_350_000.0,
    "max_planar_reflection_pixel_ratio": 0.30,
    "max_volumetric_pixel_ratio": 0.20,
}

DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS: Dict[str, float] = {
    "max_mobile_scene_pixels": 560_000.0,
    "max_post_fbo_passes": 14.0,
    "max_per_frame_mipgen_rts": 0.0,
    "max_live_scene_renders_per_frame": 3.5,
    "max_backdrop_filter_overlays": 0.0,
    "max_canvas2d_shadow_blur_calls": 0.0,
    "max_vault_eager_full_atlas_fetches": 1.0,
    "max_vault_initial_transfer_mb": 6.0,
}

DEFAULT_NATIVE_HD_GPU_THRESHOLDS: Dict[str, float] = {
    "min_scene_short_edge_px": 720.0,
    "min_scene_pixels": 900_000.0,
    "max_scene_pixels": 2_350_000.0,
    "max_main_pass_draw_calls": 130.0,
    "max_shadow_pass_draw_calls": 150.0,
    "max_continuous_cpu_vbo_uploads": 2.0,
    "max_backdrop_filter_overlays": 0.0,
    "max_canvas2d_shadow_blur_calls": 0.0,
    "max_vault_eager_full_atlas_fetches": 1.0,
    "max_vault_initial_transfer_mb": 6.0,
    "min_actor_texel_density_tpm": 80.0,
    "max_actor_screen_magnification": 1.45,
    "min_3d_actor_mesh_triangles": 500.0,
}


def _load_rgb(source: ImageInput) -> np.ndarray:
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            return np.repeat(arr[:, :, None], 3, axis=-1).astype(np.uint8)
        return np.ascontiguousarray(arr[:, :, :3].astype(np.uint8))
    im = source if isinstance(source, Image.Image) else Image.open(Path(source))
    return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8))


def _measure_dead_void_row_ratio(rgb: np.ndarray) -> float:
    """
    Fraction of screen rows that are completely flat near-black dead void (max channel <= 16
    and row std <= 1.2). Captures giant empty black voids between a small 16:9 slit and bottom buttons.
    """
    if rgb.size == 0:
        return 1.0
    row_max = np.max(rgb, axis=(1, 2))
    # Spatial horizontal std per channel (avoid conflating R/G/B tint with spatial variation)
    row_spatial_std = np.max(np.std(rgb.astype(np.float32), axis=1), axis=1)
    dead = (row_max <= 22) & (row_spatial_std <= 1.5)
    return float(np.mean(dead))


def evaluate_portrait_viewport_adaptation(
    screenshot: Optional[ImageInput],
    telemetry: Dict[str, Any],
    *,
    phase: str = "playing",
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `PORTRAIT-VIEWPORT-ADAPTATION-01`:
    Audits mobile portrait layout telemetry and optional full-screen portrait capture.
    """
    th = dict(DEFAULT_PORTRAIT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    vw = float(telemetry.get("viewport_w") or telemetry.get("viewportWidth") or 0.0)
    vh = float(telemetry.get("viewport_h") or telemetry.get("viewportHeight") or 0.0)
    sw = float(telemetry.get("stage_css_w") or telemetry.get("cssWidth") or 0.0)
    sh = float(telemetry.get("stage_css_h") or telemetry.get("cssHeight") or 0.0)
    cw = float(telemetry.get("canvas_w") or telemetry.get("canvasWidth") or 0.0)
    ch = float(telemetry.get("canvas_h") or telemetry.get("canvasHeight") or 0.0)

    violations: List[str] = []
    if vw <= 0 or vh <= 0 or vh <= vw:
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": [f"PORTRAIT_INVALID_VIEWPORT:{vw}x{vh}"],
            "metrics": {"viewport_wh": [vw, vh]},
        }

    stage_w_ratio = sw / max(vw, 1.0)
    stage_h_ratio = sh / max(vh, 1.0)
    min_h_ratio = (
        th["min_stage_height_ratio_title"]
        if phase.lower() in {"title", "menu", "victory", "gameover"}
        else th["min_stage_height_ratio_playing"]
    )

    if stage_w_ratio < th["min_stage_width_ratio"]:
        violations.append(
            f"PORTRAIT_NARROW_STAGE:width_ratio={stage_w_ratio:.3f} < {th['min_stage_width_ratio']:.2f}"
        )
    if stage_h_ratio < min_h_ratio:
        violations.append(
            f"PORTRAIT_POSTAGE_STAMP_SLIT:height_ratio={stage_h_ratio:.3f} < {min_h_ratio:.2f} (phase={phase})"
        )

    dead_void_ratio: Optional[float] = None
    if screenshot is not None:
        rgb = _load_rgb(screenshot)
        dead_void_ratio = _measure_dead_void_row_ratio(rgb)
        if dead_void_ratio > th["max_dead_void_row_ratio"]:
            violations.append(
                f"PORTRAIT_EXCESSIVE_DEAD_VOID:dead_row_ratio={dead_void_ratio:.3f} > {th['max_dead_void_row_ratio']:.2f}"
            )

    min_font = telemetry.get("min_ui_font_css_px")
    if min_font is not None and float(min_font) < th["min_ui_font_css_px"]:
        violations.append(
            f"PORTRAIT_ILLEGIBLE_SHRUNK_HUD:min_font={float(min_font):.2f}px < {th['min_ui_font_css_px']:.1f}px"
        )

    min_touch = telemetry.get("min_touch_target_css_px")
    if min_touch is not None and float(min_touch) < th["min_touch_target_css_px"]:
        violations.append(
            f"PORTRAIT_UNTAPPABLE_CONTROL:min_target={float(min_touch):.1f}px < {th['min_touch_target_css_px']:.1f}px"
        )

    hor_span = telemetry.get("camera_hor_span_m")
    if hor_span is not None and float(hor_span) < th["min_camera_hor_span_m"]:
        violations.append(
            f"PORTRAIT_TUNNEL_VISION_CAMERA:hor_span={float(hor_span):.2f}m < {th['min_camera_hor_span_m']:.1f}m"
        )

    if cw > 0 and ch > 0:
        short_edge = min(cw, ch)
        if short_edge < th["min_backing_short_edge_px"]:
            violations.append(
                f"PORTRAIT_SUB_HD_BACKING:short_edge={short_edge:.0f}px < {th['min_backing_short_edge_px']:.0f}px"
            )

    return {
        "gate": GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "phase": phase,
            "viewport_wh": [int(vw), int(vh)],
            "stage_css_wh": [int(sw), int(sh)],
            "canvas_wh": [int(cw), int(ch)],
            "stage_width_ratio": round(stage_w_ratio, 4),
            "stage_height_ratio": round(stage_h_ratio, 4),
            "dead_void_row_ratio": round(dead_void_ratio, 4) if dead_void_ratio is not None else None,
            "min_ui_font_css_px": round(float(min_font), 2) if min_font is not None else None,
            "min_touch_target_css_px": round(float(min_touch), 2) if min_touch is not None else None,
            "camera_hor_span_m": round(float(hor_span), 2) if hor_span is not None else None,
        },
    }


def evaluate_always_landscape_dpad_adaptation(
    screenshot: Optional[ImageInput],
    telemetry: Dict[str, Any],
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `ALWAYS-LANDSCAPE-DPAD-01`:
    Audits always-landscape stage adaptation (including automatic 90-degree CSS rotation
    on portrait phones), touch D-pad/action-button sizing, 5-way rotated D-pad axis
    mapping (`up`, `down`, `left`, `right`, `up_right`), and cinema letterbox void bounds.
    """
    th = dict(DEFAULT_ALWAYS_LANDSCAPE_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    vw = float(telemetry.get("viewport_w") or telemetry.get("viewportWidth") or 0.0)
    vh = float(telemetry.get("viewport_h") or telemetry.get("viewportHeight") or 0.0)
    sw = float(telemetry.get("stage_css_w") or telemetry.get("cssWidth") or 0.0)
    sh = float(telemetry.get("stage_css_h") or telemetry.get("cssHeight") or 0.0)
    auto_rotated = bool(telemetry.get("auto_rotated_landscape", False))

    violations: List[str] = []
    if vw <= 0 or vh <= 0:
        return {
            "gate": ALWAYS_LANDSCAPE_GATE_ID,
            "passed": False,
            "violations": [f"LANDSCAPE_INVALID_VIEWPORT:{vw}x{vh}"],
            "metrics": {"viewport_wh": [vw, vh]},
        }

    is_portrait_viewport = vh > vw
    if is_portrait_viewport and not auto_rotated:
        violations.append(
            f"LANDSCAPE_PORTRAIT_NOT_ROTATED:viewport={int(vw)}x{int(vh)},auto_rotated_landscape=False"
        )

    long_edge = max(sw, sh)
    short_edge = min(sw, sh)
    stage_aspect = long_edge / max(1.0, short_edge) if (sw > 0 and sh > 0) else 0.0
    if not (th["min_stage_aspect_ratio"] <= stage_aspect <= th["max_stage_aspect_ratio"]):
        violations.append(
            f"LANDSCAPE_STAGE_ASPECT_OUT_OF_RANGE:aspect={stage_aspect:.3f} not in "
            f"[{th['min_stage_aspect_ratio']:.2f}, {th['max_stage_aspect_ratio']:.2f}]"
        )

    area_coverage = (sw * sh) / max(1.0, vw * vh) if (sw > 0 and sh > 0) else 0.0
    if area_coverage < th["min_area_coverage"]:
        violations.append(
            f"LANDSCAPE_LOW_AREA_COVERAGE:coverage={area_coverage:.3f} < {th['min_area_coverage']:.2f}"
        )

    dpad_size = telemetry.get("dpad_size_css_px")
    if dpad_size is not None and float(dpad_size) < th["min_dpad_size_css_px"]:
        violations.append(
            f"LANDSCAPE_DPAD_TOO_SMALL:dpad={float(dpad_size):.1f}px < {th['min_dpad_size_css_px']:.1f}px"
        )

    action_btn_min = telemetry.get("action_btn_min_css_px")
    if action_btn_min is not None and float(action_btn_min) < th["min_action_btn_css_px"]:
        violations.append(
            f"LANDSCAPE_ACTION_BTN_TOO_SMALL:min_btn={float(action_btn_min):.1f}px < {th['min_action_btn_css_px']:.1f}px"
        )

    dpad_probe = telemetry.get("dpad_probe")
    probe_results: Optional[Dict[str, Any]] = None
    if isinstance(dpad_probe, dict):
        probe_results = {}
        card_mag = th["min_cardinal_axis_mag"]
        card_cross = th["max_cardinal_cross_axis"]
        diag_mag = th["min_diagonal_axis_mag"]

        def _read_xy(entry: Any) -> Optional[tuple[float, float]]:
            if not isinstance(entry, dict):
                return None
            if "moveX" not in entry or "moveY" not in entry:
                return None
            return (float(entry["moveX"]), float(entry["moveY"]))

        checks = {
            "up": lambda mx, my: my > card_mag and abs(mx) < card_cross,
            "down": lambda mx, my: my < -card_mag and abs(mx) < card_cross,
            "left": lambda mx, my: mx < -card_mag and abs(my) < card_cross,
            "right": lambda mx, my: mx > card_mag and abs(my) < card_cross,
            "up_right": lambda mx, my: mx > diag_mag and my > diag_mag,
        }
        for direction, predicate in checks.items():
            if direction not in dpad_probe:
                continue
            xy = _read_xy(dpad_probe[direction])
            if xy is None:
                violations.append(f"LANDSCAPE_DPAD_PROBE_MALFORMED:{direction}")
                probe_results[direction] = {"passed": False, "error": "missing moveX/moveY"}
                continue
            mx, my = xy
            ok = bool(predicate(mx, my))
            probe_results[direction] = {
                "moveX": round(mx, 4),
                "moveY": round(my, 4),
                "passed": ok,
            }
            if not ok:
                violations.append(
                    f"LANDSCAPE_DPAD_AXIS_MISMATCH:{direction}:moveX={mx:.3f},moveY={my:.3f}"
                )

    dead_void_ratio: Optional[float] = None
    if screenshot is not None:
        rgb = _load_rgb(screenshot)
        dead_void_ratio = _measure_dead_void_row_ratio(rgb)
        if dead_void_ratio > th["max_dead_void_row_ratio"]:
            violations.append(
                f"LANDSCAPE_EXCESSIVE_DEAD_VOID:dead_row_ratio={dead_void_ratio:.3f} > {th['max_dead_void_row_ratio']:.2f}"
            )

    return {
        "gate": ALWAYS_LANDSCAPE_GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "viewport_wh": [int(vw), int(vh)],
            "stage_css_wh": [int(sw), int(sh)],
            "is_portrait_viewport": is_portrait_viewport,
            "auto_rotated_landscape": auto_rotated,
            "stage_aspect_ratio": round(stage_aspect, 4),
            "area_coverage": round(area_coverage, 4),
            "dpad_size_css_px": round(float(dpad_size), 2) if dpad_size is not None else None,
            "action_btn_min_css_px": round(float(action_btn_min), 2) if action_btn_min is not None else None,
            "dead_void_row_ratio": round(dead_void_ratio, 4) if dead_void_ratio is not None else None,
            "dpad_probe": probe_results,
        },
    }


def evaluate_mobile_zoom_lock_and_perf_budget(
    telemetry: Dict[str, Any],
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `MOBILE-ZOOM-LOCK-AND-PERF-BUDGET-01`:
    Verifies mobile pinch/double-tap zoom lock, one-tap view reset recovery,
    `visualViewport.scale <= 1.01`, and GPU render-target pixel budgets
    (`mobile_scene_pixels <= 2_350_000`, `planar_reflection_pixel_ratio <= 0.30`,
    `volumetric_pixel_ratio <= 0.20`).
    """
    th = dict(DEFAULT_MOBILE_ZOOM_PERF_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    if not isinstance(telemetry, dict):
        return {
            "gate": MOBILE_ZOOM_PERF_GATE_ID,
            "passed": False,
            "violations": ["MOBILE_ZOOM_PERF_INVALID_TELEMETRY"],
            "metrics": {},
        }

    def _get_any(*keys: str) -> Any:
        for k in keys:
            if k in telemetry and telemetry[k] is not None:
                return telemetry[k]
        return None

    viewport_meta_locks = bool(_get_any("viewport_meta_locks_scale", "viewportMetaLocksScale") is True)
    touch_action_locked = bool(_get_any("touch_action_locked", "touchActionLocked") is True)
    double_tap_blocked = bool(_get_any("double_tap_zoom_blocked", "doubleTapZoomBlocked") is True)
    has_reset_control = bool(_get_any("has_reset_view_control", "hasResetViewControl") is True)

    raw_scale = _get_any("visual_viewport_scale", "visualViewportScale")
    raw_scene_px = _get_any("mobile_scene_pixels", "mobileScenePixels")
    raw_refl_ratio = _get_any("planar_reflection_pixel_ratio", "planarReflectionPixelRatio")
    raw_vol_ratio = _get_any("volumetric_pixel_ratio", "volumetricPixelRatio")

    violations: List[str] = []
    if not viewport_meta_locks:
        violations.append("MOBILE_ZOOM_META_NOT_LOCKED:viewport_meta_locks_scale!=True")
    if not touch_action_locked:
        violations.append("MOBILE_TOUCH_ACTION_NOT_LOCKED:touch_action_locked!=True")
    if not double_tap_blocked:
        violations.append("MOBILE_DOUBLE_TAP_ZOOM_UNBLOCKED:double_tap_zoom_blocked!=True")
    if not has_reset_control:
        violations.append("MOBILE_MISSING_RESET_VIEW_CONTROL:has_reset_view_control!=True")

    scale_val: Optional[float] = None
    if raw_scale is None:
        violations.append("MOBILE_MISSING_VISUAL_VIEWPORT_SCALE")
    else:
        scale_val = float(raw_scale)
        if scale_val <= 0.0 or scale_val > float(th["max_visual_viewport_scale"]):
            violations.append(
                f"MOBILE_VIEWPORT_ZOOMED_IN:visual_viewport_scale={scale_val:.4f} "
                f"> {float(th['max_visual_viewport_scale']):.2f}"
            )

    scene_px_val: Optional[int] = None
    if raw_scene_px is None:
        violations.append("MOBILE_MISSING_SCENE_PIXEL_BUDGET")
    else:
        scene_px_val = int(round(float(raw_scene_px)))
        if scene_px_val <= 0 or scene_px_val > int(th["max_mobile_scene_pixels"]):
            violations.append(
                f"MOBILE_SCENE_PIXEL_BUDGET_EXCEEDED:mobile_scene_pixels={scene_px_val} "
                f"> {int(th['max_mobile_scene_pixels'])}"
            )

    refl_ratio_val: Optional[float] = None
    if raw_refl_ratio is None:
        violations.append("MOBILE_MISSING_PLANAR_REFLECTION_RATIO")
    else:
        refl_ratio_val = float(raw_refl_ratio)
        if refl_ratio_val < 0.0 or refl_ratio_val > float(th["max_planar_reflection_pixel_ratio"]):
            violations.append(
                f"MOBILE_PLANAR_REFLECTION_BUDGET_EXCEEDED:planar_reflection_pixel_ratio={refl_ratio_val:.4f} "
                f"> {float(th['max_planar_reflection_pixel_ratio']):.2f}"
            )

    vol_ratio_val: Optional[float] = None
    if raw_vol_ratio is None:
        violations.append("MOBILE_MISSING_VOLUMETRIC_RATIO")
    else:
        vol_ratio_val = float(raw_vol_ratio)
        if vol_ratio_val < 0.0 or vol_ratio_val > float(th["max_volumetric_pixel_ratio"]):
            violations.append(
                f"MOBILE_VOLUMETRIC_BUDGET_EXCEEDED:volumetric_pixel_ratio={vol_ratio_val:.4f} "
                f"> {float(th['max_volumetric_pixel_ratio']):.2f}"
            )

    return {
        "gate": MOBILE_ZOOM_PERF_GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "viewport_meta_locks_scale": viewport_meta_locks,
            "touch_action_locked": touch_action_locked,
            "double_tap_zoom_blocked": double_tap_blocked,
            "has_reset_view_control": has_reset_control,
            "visual_viewport_scale": round(scale_val, 4) if scale_val is not None else None,
            "mobile_scene_pixels": scene_px_val,
            "planar_reflection_pixel_ratio": round(refl_ratio_val, 4) if refl_ratio_val is not None else None,
            "volumetric_pixel_ratio": round(vol_ratio_val, 4) if vol_ratio_val is not None else None,
        },
    }


def evaluate_mobile_tbdr_and_instant_open_budget(
    telemetry: Dict[str, Any],
    thresholds: Optional[Dict[str, float]] = None,
    *,
    require_vault_metrics: bool = False,
) -> Dict[str, Any]:
    """
    `MOBILE-TBDR-AND-INSTANT-OPEN-01`:
    Universal, game-agnostic mobile Tile-Based Deferred Rendering (TBDR) GPU/compositor
    and instant-open asset-transfer budget verifier.

    Always enforces the 6 core mobile TBDR & DOM/Canvas2D compositor budgets:
      - `mobile_scene_pixels <= 560_000` (and `> 0`)
      - `post_fbo_passes <= 14` (and `>= 0`)
      - `per_frame_mipgen_rts <= 0` (and `>= 0`)
      - `live_scene_renders_per_frame <= 3.5` (and `> 0`)
      - `backdrop_filter_overlays <= 0` (and `>= 0`)
      - `canvas2d_shadow_blur_calls <= 0` (and `>= 0`)

    Conditionally enforces instant-open catalog/vault transfer budgets whenever
    either vault metric key is present in `telemetry` OR `require_vault_metrics` is True:
      - `vault_eager_full_atlas_fetches <= 1` (and `>= 0`)
      - `vault_initial_transfer_mb <= 6.0` (and `>= 0`)

    Accepts both snake_case and camelCase telemetry keys.
    """
    th = dict(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    if not isinstance(telemetry, dict):
        return {
            "gate": MOBILE_TBDR_BOOT_GATE_ID,
            "passed": False,
            "violations": ["MOBILE_TBDR_INVALID_TELEMETRY"],
            "metrics": {},
        }

    def _get_any(*keys: str) -> Any:
        for k in keys:
            if k in telemetry and telemetry[k] is not None:
                return telemetry[k]
        return None

    eff_require_vault = bool(
        require_vault_metrics
        or (_get_any("require_vault_metrics", "requireVaultMetrics") is True)
    )

    raw_scene_px = _get_any("mobile_scene_pixels", "mobileScenePixels")
    raw_fbo_passes = _get_any("post_fbo_passes", "postFboPasses")
    raw_mipgen = _get_any("per_frame_mipgen_rts", "perFrameMipgenRts")
    raw_live_renders = _get_any("live_scene_renders_per_frame", "liveSceneRendersPerFrame")
    raw_backdrop = _get_any("backdrop_filter_overlays", "backdropFilterOverlays")
    raw_shadow_blur = _get_any("canvas2d_shadow_blur_calls", "canvas2dShadowBlurCalls")
    raw_vault_fetches = _get_any("vault_eager_full_atlas_fetches", "vaultEagerFullAtlasFetches")
    raw_vault_mb = _get_any("vault_initial_transfer_mb", "vaultInitialTransferMb")

    violations: List[str] = []

    scene_px_val: Optional[int] = None
    if raw_scene_px is None:
        violations.append("MOBILE_TBDR_MISSING_SCENE_PIXELS")
    else:
        scene_px_val = int(round(float(raw_scene_px)))
        if scene_px_val <= 0:
            violations.append(f"MOBILE_TBDR_INVALID_SCENE_PIXELS:mobile_scene_pixels={scene_px_val} <= 0")
        elif scene_px_val > int(th["max_mobile_scene_pixels"]):
            violations.append(
                f"MOBILE_TBDR_SCENE_PIXELS_EXCEEDED:mobile_scene_pixels={scene_px_val} "
                f"> {int(th['max_mobile_scene_pixels'])}"
            )

    fbo_passes_val: Optional[int] = None
    if raw_fbo_passes is None:
        violations.append("MOBILE_TBDR_MISSING_POST_FBO_PASSES")
    else:
        fbo_passes_val = int(round(float(raw_fbo_passes)))
        if fbo_passes_val < 0 or fbo_passes_val > int(th["max_post_fbo_passes"]):
            violations.append(
                f"MOBILE_TBDR_POST_FBO_PASSES_EXCEEDED:post_fbo_passes={fbo_passes_val} "
                f"> {int(th['max_post_fbo_passes'])}"
            )

    mipgen_val: Optional[int] = None
    if raw_mipgen is None:
        violations.append("MOBILE_TBDR_MISSING_PER_FRAME_MIPGEN_RTS")
    else:
        mipgen_val = int(round(float(raw_mipgen)))
        if mipgen_val < 0 or mipgen_val > int(th["max_per_frame_mipgen_rts"]):
            violations.append(
                f"MOBILE_TBDR_PER_FRAME_MIPGEN_EXCEEDED:per_frame_mipgen_rts={mipgen_val} "
                f"> {int(th['max_per_frame_mipgen_rts'])}"
            )

    live_renders_val: Optional[float] = None
    if raw_live_renders is None:
        violations.append("MOBILE_TBDR_MISSING_LIVE_SCENE_RENDERS")
    else:
        live_renders_val = float(raw_live_renders)
        if live_renders_val <= 0.0:
            violations.append(
                f"MOBILE_TBDR_INVALID_LIVE_SCENE_RENDERS:live_scene_renders_per_frame={live_renders_val:.3f} <= 0"
            )
        elif live_renders_val > float(th["max_live_scene_renders_per_frame"]):
            violations.append(
                f"MOBILE_TBDR_LIVE_SCENE_RENDERS_EXCEEDED:live_scene_renders_per_frame={live_renders_val:.3f} "
                f"> {float(th['max_live_scene_renders_per_frame']):.2f}"
            )

    backdrop_val: Optional[int] = None
    if raw_backdrop is None:
        violations.append("MOBILE_TBDR_MISSING_BACKDROP_FILTER_OVERLAYS")
    else:
        backdrop_val = int(round(float(raw_backdrop)))
        if backdrop_val < 0 or backdrop_val > int(th["max_backdrop_filter_overlays"]):
            violations.append(
                f"MOBILE_TBDR_BACKDROP_FILTER_OVERLAYS_EXCEEDED:backdrop_filter_overlays={backdrop_val} "
                f"> {int(th['max_backdrop_filter_overlays'])}"
            )

    shadow_blur_val: Optional[int] = None
    if raw_shadow_blur is None:
        violations.append("MOBILE_TBDR_MISSING_CANVAS2D_SHADOW_BLUR")
    else:
        shadow_blur_val = int(round(float(raw_shadow_blur)))
        if shadow_blur_val < 0 or shadow_blur_val > int(th["max_canvas2d_shadow_blur_calls"]):
            violations.append(
                f"MOBILE_TBDR_CANVAS2D_SHADOW_BLUR_EXCEEDED:canvas2d_shadow_blur_calls={shadow_blur_val} "
                f"> {int(th['max_canvas2d_shadow_blur_calls'])}"
            )

    vault_fetches_val: Optional[int] = None
    if raw_vault_fetches is not None:
        vault_fetches_val = int(round(float(raw_vault_fetches)))
        if vault_fetches_val < 0 or vault_fetches_val > int(th["max_vault_eager_full_atlas_fetches"]):
            violations.append(
                f"MOBILE_TBDR_VAULT_EAGER_ATLAS_FETCHES_EXCEEDED:vault_eager_full_atlas_fetches={vault_fetches_val} "
                f"> {int(th['max_vault_eager_full_atlas_fetches'])}"
            )
    elif eff_require_vault:
        violations.append("MOBILE_TBDR_MISSING_VAULT_EAGER_ATLAS_FETCHES")

    vault_mb_val: Optional[float] = None
    if raw_vault_mb is not None:
        vault_mb_val = float(raw_vault_mb)
        if vault_mb_val < 0.0 or vault_mb_val > float(th["max_vault_initial_transfer_mb"]):
            violations.append(
                f"MOBILE_TBDR_VAULT_INITIAL_TRANSFER_EXCEEDED:vault_initial_transfer_mb={vault_mb_val:.3f} "
                f"> {float(th['max_vault_initial_transfer_mb']):.2f}"
            )
    elif eff_require_vault:
        violations.append("MOBILE_TBDR_MISSING_VAULT_INITIAL_TRANSFER_MB")

    return {
        "gate": MOBILE_TBDR_BOOT_GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "mobile_scene_pixels": scene_px_val,
            "post_fbo_passes": fbo_passes_val,
            "per_frame_mipgen_rts": mipgen_val,
            "live_scene_renders_per_frame": round(live_renders_val, 4) if live_renders_val is not None else None,
            "backdrop_filter_overlays": backdrop_val,
            "canvas2d_shadow_blur_calls": shadow_blur_val,
            "vault_eager_full_atlas_fetches": vault_fetches_val,
            "vault_initial_transfer_mb": round(vault_mb_val, 4) if vault_mb_val is not None else None,
            "vault_metrics_audited": bool(
                eff_require_vault or raw_vault_fetches is not None or raw_vault_mb is not None
            ),
        },
    }


def evaluate_native_hd_gpu_efficiency(
    telemetry: Dict[str, Any],
    thresholds: Optional[Dict[str, float]] = None,
    *,
    require_vault_metrics: bool = False,
    require_actor_hd: bool = False,
    require_3d_actors: bool = False,
) -> Dict[str, Any]:
    """
    `NATIVE-HD-GPU-EFFICIENCY-01`:
    Universal, game-agnostic Native-HD rendering fidelity and GPU efficiency gate.
    Prevents trading away Native-HD resolution (e.g., degrading to blurry 960x540)
    to mask draw-call bloat or CPU VBO thrash, while enforcing batched main/shadow
    draw calls, GPU-resident particle updates, zero CSS `backdrop-filter` overlays,
    zero Canvas2D `shadowBlur` stalls, and optional instant-open asset vault transfer limits.
    """
    th = dict(DEFAULT_NATIVE_HD_GPU_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    if not isinstance(telemetry, dict):
        return {
            "gate": NATIVE_HD_GPU_GATE_ID,
            "passed": False,
            "violations": ["NATIVE_HD_GPU_INVALID_TELEMETRY"],
            "metrics": {},
        }

    def _get_any(*keys: str) -> Any:
        for k in keys:
            if k in telemetry and telemetry[k] is not None:
                return telemetry[k]
        return None

    eff_require_vault = bool(
        require_vault_metrics
        or (_get_any("require_vault_metrics", "requireVaultMetrics") is True)
    )
    eff_require_actor_hd = bool(
        require_actor_hd
        or (_get_any("require_actor_hd", "requireActorHd") is True)
    )
    eff_require_3d_actors = bool(
        require_3d_actors
        or (_get_any("require_3d_actors", "require3dActors") is True)
    )

    raw_w = _get_any("scene_width", "sceneWidth", "internal_width", "internalWidth")
    raw_h = _get_any("scene_height", "sceneHeight", "internal_height", "internalHeight")
    raw_short_edge = _get_any("scene_short_edge_px", "sceneShortEdgePx")
    raw_scene_px = _get_any("scene_pixels", "scenePixels", "mobile_scene_pixels", "mobileScenePixels")

    scene_w_val: Optional[int] = int(round(float(raw_w))) if raw_w is not None else None
    scene_h_val: Optional[int] = int(round(float(raw_h))) if raw_h is not None else None

    short_edge_val: Optional[int] = None
    if raw_short_edge is not None:
        short_edge_val = int(round(float(raw_short_edge)))
    elif scene_w_val is not None and scene_h_val is not None:
        short_edge_val = min(scene_w_val, scene_h_val)

    scene_px_val: Optional[int] = None
    if raw_scene_px is not None:
        scene_px_val = int(round(float(raw_scene_px)))
    elif scene_w_val is not None and scene_h_val is not None:
        scene_px_val = scene_w_val * scene_h_val

    raw_main_draws = _get_any("main_pass_draw_calls", "mainPassDrawCalls")
    raw_shadow_draws = _get_any("shadow_pass_draw_calls", "shadowPassDrawCalls")
    raw_cpu_vbo = _get_any("continuous_cpu_vbo_uploads", "continuousCpuVboUploads")
    raw_backdrop = _get_any("backdrop_filter_overlays", "backdropFilterOverlays")
    raw_shadow_blur = _get_any("canvas2d_shadow_blur_calls", "canvas2dShadowBlurCalls")
    raw_vault_fetches = _get_any("vault_eager_full_atlas_fetches", "vaultEagerFullAtlasFetches")
    raw_vault_mb = _get_any("vault_initial_transfer_mb", "vaultInitialTransferMb")
    raw_actor_tpm = _get_any(
        "actor_texel_density_tpm",
        "actorTexelDensityTpm",
        "min_actor_texel_density_tpm",
        "minActorTexelDensityTpm",
        "hero_texel_density_tpm",
        "heroTexelDensityTpm",
    )
    raw_frustum_h = _get_any("playable_frustum_height_m", "playableFrustumHeightM")
    raw_actor_mag = _get_any("actor_screen_magnification", "actorScreenMagnification")
    raw_actor_mode = _get_any("actor_render_mode", "actorRenderMode")
    raw_actor_tris = _get_any("actor_mesh_triangles", "actorMeshTriangles")

    violations: List[str] = []

    if short_edge_val is None:
        violations.append("NATIVE_HD_GPU_MISSING_SCENE_SHORT_EDGE")
    elif short_edge_val < int(th["min_scene_short_edge_px"]):
        violations.append(
            f"SUB_HD_BLURRY_RESOLUTION:scene_short_edge_px={short_edge_val} "
            f"< {int(th['min_scene_short_edge_px'])}"
        )

    if scene_px_val is None:
        violations.append("NATIVE_HD_GPU_MISSING_SCENE_PIXELS")
    elif scene_px_val < int(th["min_scene_pixels"]):
        violations.append(
            f"SUB_HD_BLURRY_RESOLUTION:scene_pixels={scene_px_val} "
            f"< {int(th['min_scene_pixels'])}"
        )
    elif scene_px_val > int(th["max_scene_pixels"]):
        violations.append(
            f"UNBOUNDED_OVERDRAW_PIXELS:scene_pixels={scene_px_val} "
            f"> {int(th['max_scene_pixels'])}"
        )

    main_draws_val: Optional[int] = None
    if raw_main_draws is None:
        violations.append("NATIVE_HD_GPU_MISSING_MAIN_PASS_DRAW_CALLS")
    else:
        main_draws_val = int(round(float(raw_main_draws)))
        if main_draws_val <= 0 or main_draws_val > int(th["max_main_pass_draw_calls"]):
            violations.append(
                f"UNBATCHED_MAIN_PASS_DRAW_CALLS:main_pass_draw_calls={main_draws_val} "
                f"> {int(th['max_main_pass_draw_calls'])}"
            )

    shadow_draws_val: Optional[int] = None
    if raw_shadow_draws is None:
        violations.append("NATIVE_HD_GPU_MISSING_SHADOW_PASS_DRAW_CALLS")
    else:
        shadow_draws_val = int(round(float(raw_shadow_draws)))
        if shadow_draws_val < 0 or shadow_draws_val > int(th["max_shadow_pass_draw_calls"]):
            violations.append(
                f"UNBATCHED_SHADOW_PASS_DRAW_CALLS:shadow_pass_draw_calls={shadow_draws_val} "
                f"> {int(th['max_shadow_pass_draw_calls'])}"
            )

    cpu_vbo_val: Optional[int] = None
    if raw_cpu_vbo is None:
        violations.append("NATIVE_HD_GPU_MISSING_CPU_VBO_UPLOADS")
    else:
        cpu_vbo_val = int(round(float(raw_cpu_vbo)))
        if cpu_vbo_val < 0 or cpu_vbo_val > int(th["max_continuous_cpu_vbo_uploads"]):
            violations.append(
                f"CONTINUOUS_CPU_VBO_THRASH:continuous_cpu_vbo_uploads={cpu_vbo_val} "
                f"> {int(th['max_continuous_cpu_vbo_uploads'])}"
            )

    backdrop_val: Optional[int] = None
    if raw_backdrop is None:
        violations.append("NATIVE_HD_GPU_MISSING_BACKDROP_FILTER_OVERLAYS")
    else:
        backdrop_val = int(round(float(raw_backdrop)))
        if backdrop_val < 0 or backdrop_val > int(th["max_backdrop_filter_overlays"]):
            violations.append(
                f"DOM_BACKDROP_FILTER_BLUR_OVERHEAD:backdrop_filter_overlays={backdrop_val} "
                f"> {int(th['max_backdrop_filter_overlays'])}"
            )

    shadow_blur_val: Optional[int] = None
    if raw_shadow_blur is None:
        violations.append("NATIVE_HD_GPU_MISSING_CANVAS2D_SHADOW_BLUR")
    else:
        shadow_blur_val = int(round(float(raw_shadow_blur)))
        if shadow_blur_val < 0 or shadow_blur_val > int(th["max_canvas2d_shadow_blur_calls"]):
            violations.append(
                f"CANVAS2D_SHADOW_BLUR_STALL:canvas2d_shadow_blur_calls={shadow_blur_val} "
                f"> {int(th['max_canvas2d_shadow_blur_calls'])}"
            )

    vault_fetches_val: Optional[int] = None
    if raw_vault_fetches is not None:
        vault_fetches_val = int(round(float(raw_vault_fetches)))
        if vault_fetches_val < 0 or vault_fetches_val > int(th["max_vault_eager_full_atlas_fetches"]):
            violations.append(
                f"VAULT_EAGER_ATLAS_FETCH_EXCEEDED:vault_eager_full_atlas_fetches={vault_fetches_val} "
                f"> {int(th['max_vault_eager_full_atlas_fetches'])}"
            )
    elif eff_require_vault:
        violations.append("NATIVE_HD_GPU_MISSING_VAULT_EAGER_ATLAS_FETCHES")

    vault_mb_val: Optional[float] = None
    if raw_vault_mb is not None:
        vault_mb_val = float(raw_vault_mb)
        if vault_mb_val < 0.0 or vault_mb_val > float(th["max_vault_initial_transfer_mb"]):
            violations.append(
                f"VAULT_INITIAL_TRANSFER_EXCEEDED:vault_initial_transfer_mb={vault_mb_val:.3f} "
                f"> {float(th['max_vault_initial_transfer_mb']):.2f}"
            )
    elif eff_require_vault:
        violations.append("NATIVE_HD_GPU_MISSING_VAULT_INITIAL_TRANSFER_MB")

    actor_tpm_val: Optional[float] = float(raw_actor_tpm) if raw_actor_tpm is not None else None
    frustum_h_val: Optional[float] = float(raw_frustum_h) if raw_frustum_h is not None else None
    actor_mag_val: Optional[float] = float(raw_actor_mag) if raw_actor_mag is not None else None
    if (
        actor_mag_val is None
        and actor_tpm_val is not None
        and actor_tpm_val > 0.0
        and frustum_h_val is not None
        and frustum_h_val > 0.0
        and short_edge_val is not None
        and short_edge_val > 0
    ):
        actor_mag_val = (float(short_edge_val) / frustum_h_val) / actor_tpm_val

    actor_hd_audited = bool(
        eff_require_actor_hd or raw_actor_tpm is not None or raw_actor_mag is not None
    )
    if actor_hd_audited:
        if eff_require_actor_hd and (actor_tpm_val is None or actor_mag_val is None):
            violations.append(
                f"MISSING_ACTOR_HD_METRICS:actor_texel_density_tpm={actor_tpm_val},actor_screen_magnification={actor_mag_val}"
            )
        if actor_tpm_val is not None and actor_tpm_val < float(th["min_actor_texel_density_tpm"]):
            violations.append(
                f"LOW_RES_ACTOR_TEXEL_DENSITY:actor_texel_density_tpm={actor_tpm_val:.2f} "
                f"< {float(th['min_actor_texel_density_tpm']):.2f}"
            )
        if actor_mag_val is not None and actor_mag_val > float(th["max_actor_screen_magnification"]):
            violations.append(
                f"BLURRY_ACTOR_TEXEL_MAGNIFICATION:actor_screen_magnification={actor_mag_val:.4f} "
                f"> {float(th['max_actor_screen_magnification']):.2f}"
            )

    actor_mode_val: Optional[str] = (
        raw_actor_mode.strip() if isinstance(raw_actor_mode, str) and raw_actor_mode.strip() else None
    )
    actor_tris_val: Optional[int] = None
    actor_tris_invalid = False
    if raw_actor_tris is not None:
        if isinstance(raw_actor_tris, bool):
            actor_tris_invalid = True
        else:
            try:
                parsed_tris = float(raw_actor_tris)
                if not np.isfinite(parsed_tris):
                    actor_tris_invalid = True
                else:
                    actor_tris_val = int(round(parsed_tris))
            except (TypeError, ValueError):
                actor_tris_invalid = True

    if eff_require_3d_actors:
        if actor_mode_val != "realtime_3d_glb":
            violations.append(
                f"NON_3D_SPRITE_ACTOR_FALLBACK:actor_render_mode={raw_actor_mode!r} != 'realtime_3d_glb'"
            )
        min_3d_tris = int(th["min_3d_actor_mesh_triangles"])
        if actor_tris_invalid or actor_tris_val is None or actor_tris_val < min_3d_tris:
            violations.append(
                f"DEGENERATE_3D_ACTOR_GEOMETRY:actor_mesh_triangles={raw_actor_tris!r} < {min_3d_tris}"
            )

    return {
        "gate": NATIVE_HD_GPU_GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "scene_wh": [scene_w_val, scene_h_val] if (scene_w_val is not None and scene_h_val is not None) else None,
            "scene_short_edge_px": short_edge_val,
            "scene_pixels": scene_px_val,
            "main_pass_draw_calls": main_draws_val,
            "shadow_pass_draw_calls": shadow_draws_val,
            "continuous_cpu_vbo_uploads": cpu_vbo_val,
            "backdrop_filter_overlays": backdrop_val,
            "canvas2d_shadow_blur_calls": shadow_blur_val,
            "vault_eager_full_atlas_fetches": vault_fetches_val,
            "vault_initial_transfer_mb": round(vault_mb_val, 4) if vault_mb_val is not None else None,
            "vault_metrics_audited": bool(
                eff_require_vault or raw_vault_fetches is not None or raw_vault_mb is not None
            ),
            "actor_texel_density_tpm": round(actor_tpm_val, 3) if actor_tpm_val is not None else None,
            "playable_frustum_height_m": round(frustum_h_val, 3) if frustum_h_val is not None else None,
            "actor_screen_magnification": round(actor_mag_val, 4) if actor_mag_val is not None else None,
            "actor_hd_audited": actor_hd_audited,
            "actor_render_mode": actor_mode_val,
            "actor_mesh_triangles": actor_tris_val,
            "actors_3d_audited": eff_require_3d_actors,
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.9 Viewport, Always-Landscape D-Pad, Mobile Zoom/Perf, TBDR Boot & Native-HD GPU Efficiency Gate"
    )
    ap.add_argument("--screenshot", type=str, help="Full-page viewport screenshot PNG")
    ap.add_argument("--telemetry-json", type=str, required=True, help="JSON file with viewport/stage/HUD/perf telemetry")
    ap.add_argument("--json-out", type=str, default="", help="Optional output path to save JSON gate report")
    ap.add_argument("--phase", type=str, default="playing", help="Screen phase (title/playing/victory) for portrait mode")
    ap.add_argument(
        "--require-vault-metrics",
        action="store_true",
        help="Require vault instant-open transfer metrics when running --mode mobile-tbdr-boot or --mode native-hd-gpu",
    )
    ap.add_argument(
        "--require-actor-hd",
        action="store_true",
        help="Require Actor-HD texel density & screen magnification coherence checks when running --mode native-hd-gpu",
    )
    ap.add_argument(
        "--require-3d-actors",
        action="store_true",
        help="Require real-time 3D GLB actor rendering and non-degenerate 3D actor geometry when running --mode native-hd-gpu",
    )
    ap.add_argument(
        "--mode",
        choices=("portrait", "always-landscape", "zoom-perf", "mobile-tbdr-boot", "native-hd-gpu"),
        default="portrait",
        help=(
            "Verification mode: 'portrait' (PORTRAIT-VIEWPORT-ADAPTATION-01), "
            "'always-landscape' (ALWAYS-LANDSCAPE-DPAD-01), "
            "'zoom-perf' (MOBILE-ZOOM-LOCK-AND-PERF-BUDGET-01), "
            "'mobile-tbdr-boot' (MOBILE-TBDR-AND-INSTANT-OPEN-01), or "
            "'native-hd-gpu' (NATIVE-HD-GPU-EFFICIENCY-01)"
        ),
    )
    args = ap.parse_args(argv)

    telemetry = json.loads(Path(args.telemetry_json).read_text(encoding="utf-8"))
    if args.mode == "native-hd-gpu":
        res = evaluate_native_hd_gpu_efficiency(
            telemetry,
            require_vault_metrics=bool(args.require_vault_metrics),
            require_actor_hd=bool(args.require_actor_hd),
            require_3d_actors=bool(args.require_3d_actors),
        )
    elif args.mode == "mobile-tbdr-boot":
        res = evaluate_mobile_tbdr_and_instant_open_budget(
            telemetry, require_vault_metrics=bool(args.require_vault_metrics)
        )
    elif args.mode == "zoom-perf":
        res = evaluate_mobile_zoom_lock_and_perf_budget(telemetry)
    elif args.mode == "always-landscape":
        res = evaluate_always_landscape_dpad_adaptation(args.screenshot, telemetry)
    else:
        res = evaluate_portrait_viewport_adaptation(args.screenshot, telemetry, phase=args.phase)
    payload = json.dumps(res, indent=2, ensure_ascii=False)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

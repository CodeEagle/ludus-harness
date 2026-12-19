#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.2 — Unified Commercial Art Taste, Art Bible, Multi-Frame Animation, Pluggable
VLM Art Director Critic, Live 3Cs Game Feel Causal Probes, Non-Bypassable Black-Box Playwright
Probe, Bruce Block Visual Separation & Sawtooth Pacing Gate (`verifiers/commercial_art_and_depth_gate.py`)

v4.2 Upgrades over v4.1:
1. `ART-V42-01` [Art Bible Contract]: Requires `ART_BIBLE.json` locking commercial benchmarks,
   hue/luma-separated `palette_roles`, `key_light_direction_deg`, Bruce Block constants & 2-4
   dynamic axes, `diegetic_ui_spec` (banning SaaS CSS pills), and `animation_frame_plan`.
2. `ART-V42-02` [CV Art Taste Hard Matrix]: Blocks monochrome beige foreground mud, oversized
   `radialGradient` glow silhouette washout, top white-haze bands, and SaaS pill UI chrome.
3. `ART-V42-03` [Anti-Static Puppet Gate]: Requires >=4 movement animation frames (`hero_run_*`)
   for real-time action genres.
4. `VLM-TASTE-GATE`: Pluggable independent multimodal Art Director blind review (`overall >= 8.0`,
   min dim `>= 6.5`, zero fatal defects; defaults to strict local CV Taste rubric `>= 7.5`).
5. `FEEL-V42-01`: Closes keyword-only feel loophole, blocks zero-Roll-shake empty shells across
   bot runs, and executes 8 deterministic Node live 3Cs & combat feel causal probes.
"""

from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_taste_and_bible_verifier import (
    Q_ALIGN_GRADE_TO_SCORE,
    VLM_RUBRIC_DIMENSIONS,
    audit_art_taste_and_bible,
)
from game_feel_telemetry_verifier import audit_game_feel_and_impact_readiness
from genre_cartridge_verifier import audit_genre_cartridge_and_wave1_lock
from visual_cognitive_pacing_verifier import (
    audit_block_visual_separation,
    audit_onboarding_and_sawtooth_pacing,
)

STRICT_OFFLINE_GAME_CSP = (
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "img-src data: blob:; media-src data: blob:; font-src data:; "
    "connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
)

SECRET_TOKEN_RE = re.compile(r"(?:sk-|hb_|AIzaSy)[a-zA-Z0-9_-]{20,}")
FORBIDDEN_HTML_TAGS = {"iframe", "object", "embed", "base", "form", "frame"}
EXTERNAL_URI_RE = re.compile(r"^(?:https?:|wss?:|//)", re.IGNORECASE)
STUDIO_BG_RGB = np.array([216.0, 220.0, 226.0], dtype=np.float32)


class _StaticSecurityHTMLParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.csp_policies: List[str] = []
        self.has_viewport_meta = False
        self.forbidden_tags: List[str] = []
        self.external_refs: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t in FORBIDDEN_HTML_TAGS:
            self.forbidden_tags.append(t)
        if t == "meta":
            http_equiv = attr_map.get("http-equiv", "").strip().lower()
            name = attr_map.get("name", "").strip().lower()
            content = attr_map.get("content", "").strip()
            if http_equiv == "refresh":
                self.forbidden_tags.append("meta[http-equiv=refresh]")
            elif http_equiv == "content-security-policy" and content:
                self.csp_policies.append(content)
            if name == "viewport" and content:
                self.has_viewport_meta = True
        for attr_name in ("src", "href", "poster"):
            val = attr_map.get(attr_name, "").strip()
            if val and EXTERNAL_URI_RE.match(val):
                self.external_refs.append(f"<{t} {attr_name}={val[:120]}>")


def inject_strict_offline_csp(html_path: Path) -> bool:
    if not html_path.is_file():
        return False
    raw = html_path.read_text(encoding="utf-8")
    if re.search(r'http-equiv=["\']Content-Security-Policy["\']', raw, re.IGNORECASE):
        return False
    meta_tag = (
        '<meta charset="utf-8">'
        f'<meta http-equiv="Content-Security-Policy" content="{STRICT_OFFLINE_GAME_CSP}">'
    )
    m = re.search(r"<head(?:\s[^>]*)?>", raw, re.IGNORECASE)
    if not m:
        return False
    html_path.write_text(raw[: m.end()] + meta_tag + raw[m.end() :], encoding="utf-8")
    return True


def audit_offline_csp_and_static_security(
    source_files: List[Path],
    require_csp: bool = False,
) -> Dict[str, Any]:
    secret_hits: List[str] = []
    forbidden_tags: List[str] = []
    external_refs: List[str] = []
    csp_policies: List[str] = []
    has_viewport_meta = False
    html_checked = 0

    for p in source_files:
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if SECRET_TOKEN_RE.search(txt):
            secret_hits.append(p.name)
        for m in re.finditer(
            r"\b(?:fetch|WebSocket|EventSource|importScripts)\s*\(\s*['\"`]((?:https?:|wss?:|//)[^'\"`]+)['\"`]",
            txt,
            re.IGNORECASE,
        ):
            external_refs.append(f"{p.name}:runtime({m.group(1)[:120]})")
        for m in re.finditer(r"url\(\s*['\"]?((?:https?:|//)[^)'\"\s]+)['\"]?\s*\)", txt, re.IGNORECASE):
            external_refs.append(f"{p.name}:css_url({m.group(1)[:120]})")

        if p.suffix.lower() in {".html", ".htm"}:
            html_checked += 1
            parser = _StaticSecurityHTMLParser()
            parser.feed(txt)
            forbidden_tags.extend(f"{p.name}:{t}" for t in parser.forbidden_tags)
            external_refs.extend(f"{p.name}:{r}" for r in parser.external_refs)
            csp_policies.extend(parser.csp_policies)
            if parser.has_viewport_meta:
                has_viewport_meta = True

    csp_strict_ok = any(
        "default-src 'none'" in pol.lower() and "connect-src 'none'" in pol.lower()
        for pol in csp_policies
    )
    ok = not secret_hits and not forbidden_tags and not external_refs and (not require_csp or csp_strict_ok)
    return {
        "security_ok": ok,
        "html_files_checked": html_checked,
        "secret_leaks_in": secret_hits,
        "forbidden_tags": forbidden_tags,
        "external_network_refs": external_refs,
        "csp_policies_found": csp_policies,
        "strict_offline_csp_ok": csp_strict_ok,
        "has_viewport_meta": has_viewport_meta,
    }


def run_blackbox_browser_probe(
    html_path: Path,
    out_dir: Path,
    format_mode: str = "landscape",
    min_shots: int = 4,
) -> Dict[str, Any]:
    runner_mjs = VERIFIERS_DIR / "blackbox_playtest_runner.mjs"
    node_bin = shutil.which("node") or "/opt/homebrew/bin/node"
    if not os.path.exists(node_bin) or not runner_mjs.is_file():
        return {
            "probed": False,
            "ok": False,
            "issues": ["node_or_blackbox_playtest_runner_missing"],
            "captured_screenshots": [],
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    report_json = out_dir / "blackbox_probe_report.json"
    env = os.environ.copy()
    extra_nm: List[str] = []
    for cand_nm in (Path.cwd() / "node_modules", Path.home() / "node_modules"):
        if cand_nm.is_dir():
            extra_nm.append(str(cand_nm))
    if env.get("NODE_PATH"):
        extra_nm.append(env["NODE_PATH"])
    if extra_nm:
        env["NODE_PATH"] = os.pathsep.join(extra_nm)

    cmd = [
        node_bin,
        str(runner_mjs),
        "--html",
        str(html_path.resolve()),
        "--out-dir",
        str(out_dir.resolve()),
        "--format",
        format_mode if format_mode in ("landscape", "portrait") else "landscape",
        "--min-shots",
        str(min_shots),
        "--json-out",
        str(report_json),
    ]
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=140)
        if report_json.is_file():
            return json.loads(report_json.read_text(encoding="utf-8"))
        if proc.stdout.strip():
            return json.loads(proc.stdout.strip())
        return {
            "probed": False,
            "ok": False,
            "issues": [f"blackbox_runner_failed_rc_{proc.returncode}:{proc.stderr[:240]}"],
            "captured_screenshots": [],
        }
    except Exception as exc:
        return {
            "probed": False,
            "ok": False,
            "issues": [f"blackbox_runner_exception:{str(exc)[:200]}"],
            "captured_screenshots": [],
        }


def run_visual_gate_metrics(image_paths: List[Path]) -> Dict[str, Dict[str, Any]]:
    by_name: Dict[str, Dict[str, Any]] = {}
    for p in image_paths:
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        arr = np.array(im).astype(np.float32)
        h, w, _ = arr.shape
        luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        row_std = np.std(luma, axis=1)
        col_std = np.std(luma, axis=0)
        flat_solid_rows = int(np.sum(row_std < 0.8))
        flat_solid_cols = int(np.sum(col_std < 1.2))

        # P1-10: Detect contiguous dark viewport edge seams on left/right border (gameplay band y: 12%..86%)
        gp_band = luma[int(h * 0.12) : int(h * 0.86), :]
        gp_col_mean = np.mean(gp_band, axis=0)
        gp_col_std = np.std(gp_band, axis=0)
        left_seam = 0
        for x in range(min(w // 4, 160)):
            if gp_col_mean[x] < 12.5 and gp_col_std[x] < 5.0:
                left_seam += 1
            else:
                break
        right_seam = 0
        for x in range(w - 1, max(w - w // 4, w - 161), -1):
            if gp_col_mean[x] < 12.5 and gp_col_std[x] < 5.0:
                right_seam += 1
            else:
                break
        edge_black_seam_cols = max(left_seam, right_seam)

        p05, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
        gx = np.abs(np.diff(luma, axis=1, prepend=luma[:, :1]))
        gy = np.abs(np.diff(luma, axis=0, prepend=luma[:1, :]))
        sobel = np.hypot(gx, gy) * 2.0
        by_name[p.name] = {
            "width": im.width,
            "height": im.height,
            "flat_solid_rows": flat_solid_rows,
            "flat_solid_cols": flat_solid_cols,
            "edge_black_seam_cols": edge_black_seam_cols,
            "luma_dr_p95_p05": round(p95 - p05, 3),
            "sobel_p90": round(float(np.percentile(sobel, 90)), 4),
            "high_freq_edge_ratio": round(float(np.mean(sobel > 12.0)), 4),
        }
    return by_name


def scan_project_for_procedural_baker_laundry(project_root: Optional[Path]) -> Dict[str, Any]:
    if not project_root or not project_root.exists():
        return {"scanned_files": 0, "offending_scripts": []}

    offenders: List[Dict[str, Any]] = []
    scanned = 0
    skip_dirs = {"node_modules", ".git", "dist", "audit", "qa", "__pycache__", "vgate_work"}

    for p in sorted(project_root.rglob("*")):
        if not p.is_file() or any(part in skip_dirs for part in p.parts):
            continue
        if p.suffix.lower() not in {".py", ".js", ".mjs", ".cjs", ".html"}:
            continue
        if p.name.startswith("compare_") or p.name.endswith("_assets.js"):
            continue
        is_baker_or_builder = any(
            kw in p.name.lower() for kw in ("foundry", "baker", "bake", "gen_art", "draw_art", "synth_art")
        )
        txt = p.read_text(encoding="utf-8", errors="ignore")
        scanned += 1

        bezier_calls = len(re.findall(r"\b(?:bezierCurveTo|quadraticCurveTo)\s*\(", txt))
        canvas_export = bool(re.search(r"toDataURL\s*\(\s*['\"]image/(?:webp|png|jpeg)", txt))
        synthetic_grain_hack = bool(
            re.search(r"addFilmMicroTexture|putImageData[\s\S]{0,240}mulberry32", txt)
        )
        pil_draw_primitives = len(re.findall(r"\b(?:ImageDraw|d|rd|draw)\.(?:polygon|chord|pieslice|arc)\s*\(", txt))

        if (is_baker_or_builder and bezier_calls >= 6 and canvas_export) or synthetic_grain_hack or pil_draw_primitives >= 12:
            offenders.append({
                "file": str(p.relative_to(project_root)),
                "bezier_curve_calls": bezier_calls,
                "exports_baked_data_uri": canvas_export,
                "synthetic_noise_injection": synthetic_grain_hack,
                "pil_geometric_primitives": pil_draw_primitives,
            })

    return {"scanned_files": scanned, "offending_scripts": offenders}


def _compute_sprite_matte_and_palette_signature(arr: np.ndarray) -> Dict[str, Any]:
    alpha = arr[:, :, 3]
    rgb = arr[:, :, :3].astype(np.float32)
    fg_boundary_mask = alpha > 80
    trans = alpha <= 24
    near_trans = np.zeros_like(trans)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dx == 0 and dy == 0:
                continue
            near_trans |= np.roll(np.roll(trans, dy, axis=0), dx, axis=1)
    near_trans[:2, :] = False
    near_trans[-2:, :] = False
    near_trans[:, :2] = False
    near_trans[:, -2:] = False

    boundary = fg_boundary_mask & near_trans
    b_rgb = rgb[boundary]
    fringe_ratio = 0.0
    if len(b_rgb) > 20:
        dist_bg = np.linalg.norm(b_rgb - STUDIO_BG_RGB[None, :], axis=1)
        grey_halo = (b_rgb.min(axis=1) > 175.0) & ((b_rgb.max(axis=1) - b_rgb.min(axis=1)) < 18.0)
        fringe_ratio = float(np.mean((dist_bg < 34.0) | grey_halo))

    solid_px = rgb[alpha > 180]
    hbins = np.zeros(16, dtype=np.float32)
    cool_hue_share = 0.0
    neutral_share = 0.0
    mean_luma = 0.0
    if len(solid_px) >= 40:
        lum = 0.2126 * solid_px[:, 0] + 0.7152 * solid_px[:, 1] + 0.0722 * solid_px[:, 2]
        sat = solid_px.max(axis=1) - solid_px.min(axis=1)
        neutral_share = float(np.mean(sat <= 24.0))
        mean_luma = float(np.mean(lum))
        chroma_px = solid_px[(lum > 35.0) & (lum < 225.0) & (sat > 18.0)]
        if len(chroma_px) < 50:
            chroma_px = solid_px[(lum > 35.0) & (lum < 225.0)]
        if len(chroma_px) > 10:
            angles = np.arctan2(chroma_px[:, 1] - chroma_px[:, 2], chroma_px[:, 0] - chroma_px[:, 2])
            hbins = np.histogram(angles, bins=16, range=(-np.pi, np.pi))[0].astype(np.float32)
            hbins /= float(np.linalg.norm(hbins) + 1e-8)
        cool_hue_share = float(np.mean((solid_px[:, 2] - solid_px[:, 0] > 14.0) & (solid_px[:, 1] - solid_px[:, 0] > 8.0)))

    return {
        "fringe_ratio": round(fringe_ratio, 4),
        "cool_hue_share": round(cool_hue_share, 4),
        "neutral_share": round(neutral_share, 4),
        "mean_luma": round(mean_luma, 2),
        "hbins": hbins,
    }


def audit_baked_sprites_multimodal_forensics(
    project_root: Optional[Path],
    require_provenance: bool = False,
) -> Dict[str, Any]:
    if not project_root or not project_root.exists():
        return {
            "audited_sprites": {},
            "self_drawn_suspects": [],
            "matte_fringe_defects": [],
            "character_consistency_defects": [],
            "provenance_ok": not require_provenance,
        }

    candidate_dirs = [
        project_root / "baked_assets",
        project_root / "v2_foundry" / "baked_assets",
    ]
    baked_dir = next((d for d in candidate_dirs if d.exists()), None)
    if not baked_dir:
        return {
            "audited_sprites": {},
            "self_drawn_suspects": [],
            "matte_fringe_defects": [],
            "character_consistency_defects": [],
            "provenance_ok": not require_provenance,
            "provenance_status": "baked_assets directory missing",
        }

    subject_prefixes = ("hero", "heroine", "char", "partner", "enemy", "boss", "npc", "navigator", "rival")
    matte_prefixes = (*subject_prefixes, "tile")
    audited: Dict[str, Dict[str, Any]] = {}
    suspects: List[Dict[str, Any]] = []
    matte_fringe_defects: List[Dict[str, Any]] = []
    protagonist_sigs: Dict[str, Dict[str, Any]] = {}

    for png in sorted(baked_dir.glob("*.png")):
        low = png.name.lower()
        if not low.startswith(matte_prefixes) or "contact_sheet" in low or png.stem.lower().endswith("_n"):
            continue
        im = Image.open(png).convert("RGBA")
        arr = np.array(im)
        alpha = arr[:, :, 3]
        fg = alpha > 128
        rgb = arr[:, :, :3].astype(np.float32)

        has_transparency = float(np.mean(alpha <= 24)) > 0.02
        if not has_transparency and float(np.mean(fg)) > 0.98:
            corners = np.concatenate(
                [rgb[:8, :8].reshape(-1, 3), rgb[:8, -8:].reshape(-1, 3), rgb[-8:, :8].reshape(-1, 3), rgb[-8:, -8:].reshape(-1, 3)],
                axis=0,
            )
            if float(np.mean(np.std(corners, axis=0))) < 9.0:
                bg_col = np.median(corners, axis=0)
                cand_fg = np.linalg.norm(rgb - bg_col[None, None, :], axis=2) > 14.0
                if int(cand_fg.sum()) >= 500:
                    fg = cand_fg

        fg_count = int(fg.sum())
        if fg_count < 250:
            continue

        sig = _compute_sprite_matte_and_palette_signature(arr)
        if has_transparency and sig["fringe_ratio"] > 0.105:
            matte_fringe_defects.append({
                "sprite": png.name,
                "studio_grey_fringe_ratio": sig["fringe_ratio"],
            })

        if low.startswith(("hero_", "heroine_")):
            protagonist_sigs[png.name] = sig

        if not low.startswith(subject_prefixes):
            continue

        med_rgb = np.array(im.convert("RGB").filter(ImageFilter.MedianFilter(size=3))).astype(np.float32)
        gx = np.abs(np.diff(med_rgb, axis=1, prepend=med_rgb[:, :1, :])).mean(axis=2)
        gy = np.abs(np.diff(med_rgb, axis=0, prepend=med_rgb[:1, :, :])).mean(axis=2)
        grad_mag = np.hypot(gx, gy)
        flat_piecewise_ratio = float(np.mean(grad_mag[fg] < 1.2))

        q5 = (
            ((med_rgb[fg, 0].astype(np.int32) >> 3) << 10)
            | ((med_rgb[fg, 1].astype(np.int32) >> 3) << 5)
            | (med_rgb[fg, 2].astype(np.int32) >> 3)
        )
        denoised_clusters = int(len(np.unique(q5)))

        metrics = {
            "fg_pixels": fg_count,
            "flat_piecewise_ratio": round(flat_piecewise_ratio, 4),
            "denoised_rgb5_clusters": denoised_clusters,
            "studio_grey_fringe_ratio": sig["fringe_ratio"],
            "cool_hue_share": sig["cool_hue_share"],
        }
        audited[png.name] = metrics
        if flat_piecewise_ratio > 0.25:
            suspects.append({"sprite": png.name, **metrics})

    # v4.1 Cross-pose character identity consistency audit (`hero_*` vs `hero_idle.png`)
    character_consistency_defects: List[Dict[str, Any]] = []
    if len(protagonist_sigs) >= 2:
        anchor_name = (
            "hero_idle.png"
            if "hero_idle.png" in protagonist_sigs
            else "heroine_idle.png"
            if "heroine_idle.png" in protagonist_sigs
            else sorted(protagonist_sigs.keys())[0]
        )
        base_sig = protagonist_sigs[anchor_name]
        for sname, ssig in sorted(protagonist_sigs.items()):
            if sname == anchor_name:
                continue
            chroma_cos = float(np.dot(base_sig["hbins"], ssig["hbins"]))
            cool_delta = abs(float(ssig["cool_hue_share"]) - float(base_sig["cool_hue_share"]))
            is_metallic_neutral = (
                float(base_sig.get("neutral_share", 0.0)) >= 0.70
                and abs(float(ssig.get("mean_luma", 0.0)) - float(base_sig.get("mean_luma", 0.0))) <= 24.0
            )
            is_overdrive_pose = sname.lower().endswith(("_3.png", "overdrive.png", "boost.png"))
            cos_min = 0.70 if is_metallic_neutral else 0.93
            cool_max = 0.28 if (is_metallic_neutral and is_overdrive_pose and chroma_cos >= 0.85) else (
                0.08 if is_metallic_neutral else 0.045
            )
            if chroma_cos < cos_min or cool_delta > cool_max:
                character_consistency_defects.append({
                    "anchor": anchor_name,
                    "sprite": sname,
                    "chromatic_cosine_sim": round(chroma_cos, 4),
                    "cool_hue_share_delta": round(cool_delta, 4),
                })

    prov_path = baked_dir / "multimodal_provenance.json"
    prov_ok = True
    prov_reason = "ok"
    if require_provenance:
        if not prov_path.exists():
            prov_ok = False
            prov_reason = f"Missing {prov_path.name}: multimodal SHA-256 provenance manifest is mandatory."
        else:
            try:
                prov = json.loads(prov_path.read_text(encoding="utf-8"))
                assets = prov.get("assets", [])
                if not assets or prov.get("procedural_self_drawing_allowed") is not False:
                    prov_ok = False
                    prov_reason = "Invalid multimodal_provenance.json: require procedural_self_drawing_allowed=false and non-empty assets."
                for item in assets:
                    raw_p = project_root / item.get("raw_path", "")
                    if not raw_p.exists():
                        prov_ok = False
                        prov_reason = f"Provenance raw multimodal file missing on disk: {raw_p}"
                        break
                    digest = hashlib.sha256(raw_p.read_bytes()).hexdigest()
                    if digest != item.get("sha256"):
                        prov_ok = False
                        prov_reason = f"SHA-256 mismatch for {raw_p.name}"
                        break
                    # P1-08: Verify raw_art asset is not flat procedural geometry
                    # Atmospheric backdrops (`bg_*`) & pure-black additive VFX sheets (`vfx_*`) allow smooth gradients up to 0.85
                    # provided rich denoised RGB5 cluster diversity (>= 120), while sprites keep strict <= 0.30.
                    is_atm_bg = raw_p.name.lower().startswith(("bg_", "vfx_"))
                    eff_limit = 0.85 if is_atm_bg else 0.30
                    fpr = item.get("flat_piecewise_ratio")
                    clusters = item.get("denoised_rgb5_clusters")
                    if fpr is None or float(fpr) > 0.30 or (is_atm_bg and clusters is None):
                        try:
                            raw_im = Image.open(raw_p).convert("RGB")
                            med = np.array(raw_im.filter(ImageFilter.MedianFilter(size=3))).astype(np.float32)
                            rgx = np.abs(np.diff(med, axis=1, prepend=med[:, :1, :])).mean(axis=2)
                            rgy = np.abs(np.diff(med, axis=0, prepend=med[:1, :, :])).mean(axis=2)
                            # Exclude pure #FF00FF magenta chroma-key margins when auditing raw sprite sheets (v4.4+ workflow)
                            mag_bg = (np.minimum(med[:, :, 0], med[:, :, 2]) - med[:, :, 1] > 80.0) & (np.abs(med[:, :, 0] - med[:, :, 2]) < 50.0)
                            fg_mask = ~mag_bg if int(np.sum(~mag_bg)) >= 500 else np.ones(med.shape[:2], dtype=bool)
                            live_fpr = float(np.mean(np.hypot(rgx, rgy)[fg_mask] < 1.2))
                            eff_fpr = float(fpr) if fpr is not None else live_fpr
                            if clusters is None:
                                q5 = (
                                    ((med[:, :, 0].astype(np.int32) >> 3) << 10)
                                    | ((med[:, :, 1].astype(np.int32) >> 3) << 5)
                                    | (med[:, :, 2].astype(np.int32) >> 3)
                                )
                                clusters = int(len(np.unique(q5)))
                        except Exception:
                            eff_fpr = float(fpr or 0.0)
                            clusters = int(clusters or 0)
                        if eff_fpr > eff_limit or (is_atm_bg and eff_fpr > 0.30 and int(clusters or 0) < 120):
                            prov_ok = False
                            prov_reason = (
                                f"Suspected procedural flat raw_art in provenance: {raw_p.name} "
                                f"flat_piecewise_ratio={eff_fpr:.4f} (limit={eff_limit}, clusters={clusters})"
                            )
                            break
            except Exception as exc:
                prov_ok = False
                prov_reason = f"Failed parsing multimodal_provenance.json: {exc}"

    return {
        "baked_dir": str(baked_dir),
        "audited_sprites": audited,
        "self_drawn_suspects": suspects,
        "matte_fringe_defects": matte_fringe_defects,
        "character_consistency_defects": character_consistency_defects,
        "provenance_ok": prov_ok,
        "provenance_status": prov_reason,
    }


def audit_multi_agent_orchestration(
    project_root: Optional[Path],
    require_multi_agent: bool = False,
) -> Dict[str, Any]:
    if not project_root or not project_root.exists():
        return {"multi_agent_ok": not require_multi_agent, "track_count": 0, "tracks": [], "status": "no_project_root"}

    tracks_dir = project_root / "tracks"
    track_names = sorted(d.name for d in tracks_dir.iterdir() if d.is_dir()) if tracks_dir.is_dir() else []
    manifest_path = project_root / "orchestration_manifest.json"
    has_manifest = manifest_path.is_file()
    dispatched_agents: List[str] = []
    concentric_two_wave = False

    if has_manifest:
        try:
            mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
            if mdata.get("solo_monolith_allowed") is not False:
                return {
                    "multi_agent_ok": False,
                    "track_count": len(track_names),
                    "tracks": track_names,
                    "status": "orchestration_manifest.json must enforce solo_monolith_allowed=false",
                }
            dispatched_agents = [str(a.get("role") or a.get("title") or "") for a in mdata.get("agents", [])]
            concentric_two_wave = bool(mdata.get("concentric_two_wave_gated"))
        except Exception as exc:
            return {
                "multi_agent_ok": False,
                "track_count": len(track_names),
                "tracks": track_names,
                "status": f"Invalid orchestration_manifest.json: {exc}",
            }

    ok = (not require_multi_agent) or (len(track_names) >= 3 and has_manifest and len(dispatched_agents) >= 3)
    status = "ok" if ok else (
        f"SOLO_AGENT_MONOLITH_PROHIBITED: Found {len(track_names)} tracks ({track_names}) and manifest={has_manifest}."
    )
    return {
        "multi_agent_ok": ok,
        "concentric_two_wave_gated": concentric_two_wave,
        "track_count": len(track_names),
        "tracks": track_names,
        "has_orchestration_manifest": has_manifest,
        "dispatched_agents": dispatched_agents,
        "status": status,
    }


def audit_carbon_blind_review(
    project_root: Optional[Path],
    require_carbon_review: bool = False,
) -> Dict[str, Any]:
    """
    `P0-03` & `[P1-V43-01]`: Wire `audit/carbon_blind_review.json` directly into the master gate!
    Whenever the file exists (or `require_carbon_review=True`), enforce:
      - `final_verdict == "APPROVE"`
      - `overall_score >= 8.0`
      - every present rubric dimension score `>= 6.5` (and `min_dimension_score >= 6.5` if present)
      - empty `fatal_taste_defects`
      - zero `localized_defects` with `severity in {"fatal", "major"}`
    """
    review_path = (project_root / "audit" / "carbon_blind_review.json") if (project_root and project_root.is_dir()) else None
    if not review_path or not review_path.is_file():
        passed = not require_carbon_review
        return {
            "present": False,
            "checked": bool(require_carbon_review),
            "passed": passed,
            "carbon_review_ok": passed,
            "path": str(review_path) if review_path else None,
            "issues": ["MISSING_CARBON_BLIND_REVIEW: audit/carbon_blind_review.json is required."] if require_carbon_review else [],
        }

    try:
        data = json.loads(review_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("carbon_blind_review.json root must be a JSON object")
    except Exception as exc:
        return {
            "present": True,
            "checked": True,
            "passed": False,
            "carbon_review_ok": False,
            "path": str(review_path),
            "issues": [f"INVALID_CARBON_BLIND_REVIEW_JSON: {exc}"],
        }

    verdict = str(data.get("final_verdict") or "").strip().upper()
    overall = data.get("overall_score")
    overall_f = (
        float(overall)
        if isinstance(overall, (int, float)) and not isinstance(overall, bool) and math.isfinite(float(overall))
        else 0.0
    )
    fatal = [str(x) for x in (data.get("fatal_taste_defects") or []) if str(x).strip()]

    # Collect per-dimension scores from nested dicts, top-level VLM_RUBRIC_DIMENSIONS, or Q-Align grades
    dimension_scores: Dict[str, float] = {}
    for container_key in ("dimension_scores", "dimensions", "scores"):
        sub = data.get(container_key)
        if isinstance(sub, dict):
            for k, v in sub.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    dimension_scores[str(k)] = float(v)
    for k in VLM_RUBRIC_DIMENSIONS:
        v = data.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            dimension_scores[k] = float(v)
    grades = data.get("dimension_grades")
    if isinstance(grades, dict):
        for k, g in grades.items():
            if str(k) not in dimension_scores and isinstance(g, str):
                g_low = g.strip().lower()
                if g_low in Q_ALIGN_GRADE_TO_SCORE:
                    dimension_scores[str(k)] = float(Q_ALIGN_GRADE_TO_SCORE[g_low])

    low_dimensions: Dict[str, float] = {
        k: v for k, v in dimension_scores.items() if (not math.isfinite(v)) or v < 6.5
    }
    min_dim_raw = data.get("min_dimension_score")
    if isinstance(min_dim_raw, (int, float)) and not isinstance(min_dim_raw, bool):
        min_dim_f = float(min_dim_raw)
        if (not math.isfinite(min_dim_f)) or min_dim_f < 6.5:
            low_dimensions.setdefault("min_dimension_score", min_dim_f)

    localized_raw = data.get("localized_defects")
    localized_defects = localized_raw if isinstance(localized_raw, list) else []
    severe_localized = [
        d
        for d in localized_defects
        if isinstance(d, dict) and str(d.get("severity") or "").strip().lower() in {"fatal", "major"}
    ]

    issues: List[str] = []
    if verdict != "APPROVE":
        issues.append(f"CARBON_BLIND_REVIEW_REJECTED: final_verdict={verdict!r} (require 'APPROVE').")
    if overall_f < 8.0:
        issues.append(f"CARBON_BLIND_REVIEW_LOW_SCORE: overall_score={overall_f:.2f} (< 8.0).")
    if low_dimensions:
        issues.append(f"CARBON_BLIND_REVIEW_LOW_DIMENSION_SCORE: {low_dimensions} (all dimensions require >= 6.5).")
    if fatal:
        issues.append(f"CARBON_BLIND_REVIEW_FATAL_DEFECTS: {fatal[:4]}")
    if severe_localized:
        severe_tags = [
            f"localized_{str(sd.get('severity', '')).strip().lower()}:{sd.get('taxonomy_id', 'DEFECT')}@{sd.get('screenshot', '?')}:{sd.get('bbox_norm_1000')}"
            for sd in severe_localized
        ]
        issues.append(f"CARBON_BLIND_REVIEW_SEVERE_LOCALIZED_DEFECTS: {severe_tags[:4]}")

    passed = len(issues) == 0
    return {
        "present": True,
        "checked": True,
        "passed": passed,
        "carbon_review_ok": passed,
        "path": str(review_path),
        "final_verdict": verdict,
        "overall_score": overall_f,
        "dimension_scores": dimension_scores,
        "low_dimensions": low_dimensions,
        "fatal_taste_defects": fatal,
        "severe_localized_defects": severe_localized,
        "issues": issues,
    }


def analyze_render_medium(html_or_js_paths: List[Path]) -> Dict[str, Any]:
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in html_or_js_paths if p.exists())
    has_cinematic_lighting = bool(
        re.search(
            r"agxTonemap|haldLut|LudusAgxLookDev|LudusSpriteRimLighting|directionalRim|contactAO|"
            r"drawContactAOShadow|fresnel|normalMap|_n\.png|kawase|bloomPass|emissiveMask|u_bloomThreshold|bokeh|bloom",
            combined,
            re.IGNORECASE,
        )
    )
    return {
        "uses_webgl": bool(re.search(r"webgl2|getContext\(['\"]webgl", combined, re.IGNORECASE)),
        "uses_sprite_atlas_or_baked_textures": bool(
            re.search(r"drawImage\s*\(|createImageBitmap|data:image/(?:png|webp)", combined)
        ),
        "raw_canvas2d_primitive_calls": len(
            re.findall(r"\bctx\.(?:lineTo|ellipse|quadraticCurveTo|strokeRect|roundRect)\s*\(", combined)
        ),
        "has_altitude_drop_shadows": bool(
            re.search(r"shadowOffset|drawDropShadow|drawContactAOShadow|contactAO|altitudeShadow|u_shadowOffset|shadowBlur", combined)
        ),
        "has_multi_pass_hdr_bloom": has_cinematic_lighting,
        "has_cinematic_lighting_or_tonemap": has_cinematic_lighting,
        "supports_dokidoki_platform_bridge": bool(re.search(r"window\.Dokidoki\b", combined)),
    }


def infer_project_root(source_files: List[Path], screenshots: List[Path]) -> Optional[Path]:
    for p in [*source_files, *screenshots]:
        resolved = p.resolve()
        for parent in [resolved.parent, *resolved.parents]:
            if (parent / "baked_assets").exists() or (parent / "v2_foundry").exists() or (parent / "tracks").exists():
                return parent
    return None


def evaluate_ludus_gates(
    screenshots: List[Path],
    source_files: List[Path],
    iteration_round: int,
    work_dir: Path,
    project_root: Optional[Path] = None,
    genre: str = "auto",
    v4_strict: bool = False,
    run_blackbox: bool = False,
    min_screenshots: int = 4,
    require_wave1_lock: bool = False,
    block_cargo_cult: bool = False,
    require_visual_separation: bool = False,
    require_pacing: bool = False,
    require_provenance: bool = False,
    require_multi_agent: bool = False,
    require_csp: bool = False,
    check_viewports: bool = False,
    require_feel: bool = False,
    feel_telemetry: Optional[Path] = None,
    format_mode: str = "landscape",
    ablation_json: Optional[Path] = None,
    require_art_taste: bool = False,
    enable_vlm_critic: bool = False,
    vlm_critic_cmd: Optional[str] = None,
    vlm_model: str = "gemini-4-carbon-high",
    require_live_feel_probe: bool = False,
    require_carbon_review: bool = False,
    historical_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if v4_strict:
        run_blackbox = True
        block_cargo_cult = True
        require_visual_separation = True
        require_pacing = True
        require_provenance = True
        require_multi_agent = True
        require_csp = True
        check_viewports = True
        require_feel = True
        require_art_taste = True
        require_live_feel_probe = True

    resolved_root = project_root.resolve() if project_root else infer_project_root(source_files, screenshots)
    primary_html = next((p for p in source_files if p.suffix.lower() in {".html", ".htm"} and p.is_file()), None)

    blackbox_report: Optional[Dict[str, Any]] = None
    effective_shots = [p for p in screenshots if p.is_file()]
    if run_blackbox and primary_html:
        bb_dir = (resolved_root / "audit" / "blackbox_shots") if resolved_root else (work_dir / "blackbox_shots")
        blackbox_report = run_blackbox_browser_probe(
            html_path=primary_html,
            out_dir=bb_dir,
            format_mode=format_mode,
            min_shots=min_screenshots,
        )
        bb_shots = [Path(sp) for sp in blackbox_report.get("captured_screenshots", []) if Path(sp).is_file()]
        if bb_shots:
            effective_shots = bb_shots

    pixel_metrics = run_visual_gate_metrics(effective_shots) if effective_shots else {}
    render_metrics = analyze_render_medium(source_files)
    baker_scan = scan_project_for_procedural_baker_laundry(resolved_root)
    # Allow Track B (`pure_stylized_25d_procedural`, e.g. Thronefall / Bad North / Monument Valley)
    # to bypass AI-raster provenance mandate cleanly under v5.0 Single-Medium Purity Law!
    from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track
    visual_track = detect_visual_medium_track(resolved_root)
    eff_require_provenance = require_provenance and (visual_track != "pure_stylized_25d_procedural")
    sprite_forensics = audit_baked_sprites_multimodal_forensics(resolved_root, require_provenance=eff_require_provenance)
    orch_audit = audit_multi_agent_orchestration(resolved_root, require_multi_agent=require_multi_agent)
    security_audit = audit_offline_csp_and_static_security(source_files, require_csp=require_csp)

    genre_audit = audit_genre_cartridge_and_wave1_lock(
        project_root=resolved_root,
        source_files=source_files,
        genre=genre,
        require_wave1_lock=require_wave1_lock,
        block_cargo_cult=block_cargo_cult,
    )
    visual_sep_audit = audit_block_visual_separation(effective_shots, project_root=resolved_root)
    pacing_audit = audit_onboarding_and_sawtooth_pacing(
        project_root=resolved_root,
        source_files=source_files,
        blackbox_report=blackbox_report,
    )
    feel_audit = audit_game_feel_and_impact_readiness(
        source_files=source_files,
        telemetry_path=feel_telemetry or ablation_json,
        require_feel=require_feel or require_live_feel_probe,
        project_root=resolved_root,
        genre=genre_audit["genre"],
        run_live_probe=True if require_live_feel_probe else None,
        blackbox_report=blackbox_report,
    )
    carbon_review_audit = audit_carbon_blind_review(
        project_root=resolved_root,
        require_carbon_review=require_carbon_review,
    )
    art_taste_audit = audit_art_taste_and_bible(
        screenshots=effective_shots,
        source_files=source_files,
        project_root=resolved_root,
        genre=genre_audit["genre"],
        ui_chrome_audit=(blackbox_report or {}).get("ui_chrome_audit") if blackbox_report else None,
        historical_report=historical_report,
        enable_vlm_critic=enable_vlm_critic,
        vlm_critic_cmd=vlm_critic_cmd,
        vlm_model=vlm_model,
    )

    blocks: List[Dict[str, str]] = []

    # Gate A: BLACKBOX-V4-01/02/03 & Anti-Vacuous-Screenshot Gate
    if run_blackbox:
        if not blackbox_report or not blackbox_report.get("probed"):
            blocks.append({
                "gate": "BLACKBOX-V4-01",
                "target": "headless_browser_probe",
                "reason": f"BLACKBOX_BROWSER_NOT_EXECUTED: {blackbox_report.get('issues') if blackbox_report else 'missing --html'}",
            })
        else:
            if len(pixel_metrics) < min_screenshots:
                blocks.append({
                    "gate": "BLACKBOX-V4-01",
                    "target": "live_screenshots",
                    "reason": f"VACUOUS_SCREENSHOT_PASS_BLOCKED: Captured {len(pixel_metrics)} screenshots (require >= {min_screenshots} real live gameplay PNGs).",
                })
            for iss in blackbox_report.get("issues", []):
                gate_id = (
                    "BLACKBOX-V4-02"
                    if "latency" in iss
                    else "BLACKBOX-V4-03"
                    if "webaudio" in iss
                    else "UX-V4-01"
                    if "hud_overload" in iss or "title_key_hint" in iss
                    else "VIEWPORT-V3-01"
                    if "overflow" in iss or "empty_entry" in iss
                    else "BLACKBOX-V4-01"
                )
                blocks.append({"gate": gate_id, "target": "live_browser_runtime", "reason": iss})
    elif v4_strict and len(pixel_metrics) < min_screenshots:
        blocks.append({
            "gate": "BLACKBOX-V4-01",
            "target": "live_screenshots",
            "reason": f"VACUOUS_SCREENSHOT_PASS_BLOCKED: Only {len(pixel_metrics)} screenshots audited (require >= {min_screenshots}).",
        })

    # Gate B: ART-V2-01/02/03, ART-V3-01/02 & v4.1 Cross-Pose Consistency + Studio Matte Fringe
    for img_name, m in pixel_metrics.items():
        if m.get("flat_solid_rows", 999) > 5:
            blocks.append({
                "gate": "ART-V2-01",
                "target": img_name,
                "reason": f"Detected {m['flat_solid_rows']} flat solid-color rows (limit <= 5).",
            })
        if m.get("flat_solid_cols", 0) > 8 or m.get("edge_black_seam_cols", 0) > 8:
            blocks.append({
                "gate": "ART-V2-01",
                "target": img_name,
                "reason": (
                    f"VIEWPORT_BLACK_SEAM_OR_PILLARBOX: Detected flat_solid_cols={m.get('flat_solid_cols', 0)}, "
                    f"edge_black_seam_cols={m.get('edge_black_seam_cols', 0)} (limit <= 8; extend cover backdrop without black border seams)."
                ),
            })
        if m.get("luma_dr_p95_p05", 0.0) < 90.0:
            blocks.append({
                "gate": "ART-V2-01",
                "target": img_name,
                "reason": f"Low scene luminance dynamic range luma_dr_p95_p05={m['luma_dr_p95_p05']:.2f} (< 90.0).",
            })
        if m.get("sobel_p90", 0.0) < 12.0 or m.get("high_freq_edge_ratio", 0.0) < 0.14:
            blocks.append({
                "gate": "ART-V2-01",
                "target": img_name,
                "reason": f"Insufficient surface texture density (sobel_p90={m['sobel_p90']:.2f}, high_freq={m['high_freq_edge_ratio']:.4f}).",
            })

    if not render_metrics["uses_sprite_atlas_or_baked_textures"] and render_metrics["raw_canvas2d_primitive_calls"] > 40:
        blocks.append({
            "gate": "ART-V2-02",
            "target": "render_pipeline",
            "reason": f"Raw Canvas2D vector primitive coding ({render_metrics['raw_canvas2d_primitive_calls']} calls) without baked multimodal textures.",
        })
    if source_files and (not render_metrics["has_altitude_drop_shadows"] or not render_metrics["has_cinematic_lighting_or_tonemap"]):
        blocks.append({
            "gate": "ART-V2-03",
            "target": "optical_stack",
            "reason": (
                f"Missing Look-Dev optical layers (contact_ao_or_drop_shadows={render_metrics['has_altitude_drop_shadows']}, "
                f"agx_lut_rim_or_lighting={render_metrics['has_cinematic_lighting_or_tonemap']})."
            ),
        })

    for off in baker_scan["offending_scripts"]:
        blocks.append({
            "gate": "ART-V3-01",
            "target": off["file"],
            "reason": f"PROCEDURAL_SELF_DRAWN_ART_PROHIBITED: {off}",
        })
    for sus in sprite_forensics["self_drawn_suspects"]:
        blocks.append({
            "gate": "ART-V3-02",
            "target": sus["sprite"],
            "reason": f"SELF_DRAWN_VECTOR_SPRITE_DETECTED: flat_piecewise_ratio={sus['flat_piecewise_ratio']:.4f} (> 0.25).",
        })
    if v4_strict or require_provenance:
        for cd in sprite_forensics.get("character_consistency_defects", []):
            blocks.append({
                "gate": "ART-V4-03",
                "target": cd["sprite"],
                "reason": (
                    f"CHARACTER_IDENTITY_SPLIT_ACROSS_SPRITES: {cd['sprite']} diverges from {cd['anchor']} "
                    f"(chromatic_cosine={cd['chromatic_cosine_sim']:.4f} [require >= 0.93], "
                    f"cool_hue_delta={cd['cool_hue_share_delta']:.4f} [require <= 0.045])."
                ),
            })
        for fd in sprite_forensics.get("matte_fringe_defects", []):
            blocks.append({
                "gate": "ART-V4-03",
                "target": fd["sprite"],
                "reason": (
                    f"STUDIO_MATTE_FRINGE_DEFECT: {fd['sprite']} retains {fd['studio_grey_fringe_ratio']:.1%} "
                    f"#D8DCE2 studio-grey halo along alpha boundary (limit <= 10.5%; apply alpha choke + edge color decontamination)."
                ),
            })
    if require_provenance and not sprite_forensics["provenance_ok"]:
        blocks.append({
            "gate": "ART-V3-02",
            "target": "multimodal_provenance.json",
            "reason": sprite_forensics["provenance_status"],
        })

    # Gate C: GENRE-V4-01/02 & WAVE1-V4-01
    if not genre_audit["genre_depth_ok"]:
        blocks.append({
            "gate": "GENRE-V4-01",
            "target": f"genre:{genre_audit['genre']}",
            "reason": f"GENRE_DEPTH_OR_KINEMATIC_DEFECT ({genre_audit['genre']}): {genre_audit['genre_depth_issues']}",
        })
    if block_cargo_cult and not genre_audit["cargo_cult_clean"]:
        blocks.append({
            "gate": "GENRE-V4-02",
            "target": f"genre:{genre_audit['genre']}",
            "reason": (
                f"CROSS_GENRE_CARGO_CULT_ZOMBIE_CODE_DETECTED: Found irrelevant mechanics stuffed into '{genre_audit['genre']}' project: "
                f"{genre_audit['cross_genre_contamination']}"
            ),
        })
    if not genre_audit["wave1_lock_ok"]:
        blocks.append({
            "gate": "WAVE1-V4-01",
            "target": "SPACE_TIME_LOCK_AND_ABLATION",
            "reason": f"WAVE1_SPACE_TIME_OR_BOT_PROGRESSION_DEFECT: {genre_audit['wave1_lock_issues']}",
        })

    # Gate D: VIS-V4-01 & PACING-V4-01
    if require_visual_separation and not visual_sep_audit["visual_separation_ok"]:
        blocks.append({
            "gate": "VIS-V4-01",
            "target": "block_squint_separation",
            "reason": f"FOREGROUND_BACKGROUND_VALUE_COLLISION: {visual_sep_audit.get('issues') or visual_sep_audit.get('reason')}",
        })
    if require_pacing and not pacing_audit["pacing_ok"]:
        blocks.append({
            "gate": "PACING-V4-01",
            "target": "onboarding_and_sawtooth_pacing",
            "reason": f"ONBOARDING_OR_SAWTOOTH_PACING_DEFECT: {pacing_audit['issues']}",
        })

    # Gate B2 (v4.2): ART-V42-01 (Art Bible), ART-V42-02 (CV Taste/Anti-Glow/Anti-Pill), ART-V42-03 (Multi-Frame), VLM-TASTE-GATE
    if require_art_taste or enable_vlm_critic or bool(vlm_critic_cmd):
        if not art_taste_audit["art_bible_ok"]:
            blocks.append({
                "gate": "ART-V42-01",
                "target": "ART_BIBLE.json",
                "reason": f"ART_BIBLE_CONTRACT_DEFECT: {art_taste_audit['art_bible_audit']['issues'][:4]}",
            })
        if not art_taste_audit["cv_art_taste_ok"]:
            blocks.append({
                "gate": "ART-V42-02",
                "target": "cv_art_taste_matrix",
                "reason": f"ART_TASTE_CV_DEFECT ({len(art_taste_audit['cv_taste_issues'])} issues): {art_taste_audit['cv_taste_issues'][:4]}",
            })
        if not art_taste_audit["multi_frame_ok"]:
            blocks.append({
                "gate": "ART-V42-03",
                "target": "character_animation_frames",
                "reason": f"ANTI_STATIC_PUPPET_DEFECT: {art_taste_audit['multi_frame_animation_audit']['issues']}",
            })
        if not art_taste_audit["vlm_taste_gate_ok"]:
            critic = art_taste_audit["vlm_taste_critic"]
            blocks.append({
                "gate": "VLM-TASTE-GATE",
                "target": str(critic.get("mode", "taste_critic")),
                "reason": (
                    f"ART_TASTE_SCORE_BELOW_COMMERCIAL_BAR: overall_score={critic.get('overall_score')} "
                    f"(defects={critic.get('fatal_taste_defects', [])[:4]})"
                ),
            })

    # P0-03: Enforce audit/carbon_blind_review.json whenever present or required!
    if carbon_review_audit["checked"] and not carbon_review_audit["passed"]:
        blocks.append({
            "gate": "VLM-TASTE-GATE",
            "target": "audit/carbon_blind_review.json",
            "reason": f"CARBON_BLIND_REVIEW_BLOCKED: {carbon_review_audit['issues'][:4]}",
        })

    from vfx_and_style_gate import audit_gilland_vfx_stagecraft, audit_vfx_and_style_craft
    from craft_and_alignment_gate import audit_craft_and_alignment
    from oklch_palette_engine import audit_block_color_value_hierarchy, audit_colorblind_palette_and_frame
    from ux_audio_a11y_gate import audit_dark_patterns, audit_wav_mastering_dsp

    vfx_style_audit = audit_vfx_and_style_craft(
        source_files=source_files,
        project_root=resolved_root,
        genre=genre_audit["genre"],
    )
    if v4_strict and not vfx_style_audit["vfx_style_ok"]:
        blocks.append({
            "gate": "VFX-V44-01",
            "target": "commercial_vfx_and_style",
            "reason": f"VFX_OR_STYLE_CRAFT_DEFECT: {vfx_style_audit['issues'][:4]}",
        })

    craft_alignment_audit = audit_craft_and_alignment(
        source_files=source_files,
        project_root=resolved_root,
        genre=genre_audit["genre"],
    )
    if v4_strict and not craft_alignment_audit["craft_ok"]:
        blocks.append({
            "gate": "CRAFT-V46-01",
            "target": "entity_alignment_and_hit_feel_craft",
            "reason": f"CRAFT_OR_ALIGNMENT_DEFECT: {craft_alignment_audit['issues'][:4]}",
        })

    # LUDUS-HARNESS v8.19 Non-Breaking Book-Fidelity Sub-Audits (P1-1)
    cvd_frame_audit: Optional[Dict[str, Any]] = None
    block_cv_audit: Optional[Dict[str, Any]] = None
    if effective_shots:
        cvd_frame_audit = audit_colorblind_palette_and_frame(screenshot_path=effective_shots[0])
        block_cv_audit = audit_block_color_value_hierarchy(effective_shots[0])

    gilland_vfx_audit: Optional[Dict[str, Any]] = None
    dark_pattern_audit: Optional[Dict[str, Any]] = None
    if source_files:
        gilland_vfx_audit = audit_gilland_vfx_stagecraft(source_files, enforce_strict=False)
        dark_pattern_audit = audit_dark_patterns(source_files, enforce_strict=False)

    wav_dsp_audit: Optional[Dict[str, Any]] = None
    if resolved_root and resolved_root.exists():
        wav_dsp_audit = audit_wav_mastering_dsp(resolved_root, enforce_strict=False)

    book_fidelity_v819: Dict[str, Any] = {
        "colorblind_frame_audit": cvd_frame_audit,
        "block_color_value_hierarchy": block_cv_audit,
        "gilland_vfx_stagecraft": gilland_vfx_audit,
        "dark_pattern_audit": dark_pattern_audit,
        "wav_mastering_dsp": wav_dsp_audit,
    }

    if dark_pattern_audit:
        dp_issues = [iss for iss in dark_pattern_audit.get("issues", []) if "DARK_PATTERN_DETECTED" in iss]
        if dp_issues:
            blocks.append({
                "gate": "ETHICS-UX-V819-01",
                "target": "hodent_dark_patterns",
                "reason": f"PREDATORY_DARK_PATTERN_VETO: {dp_issues[:4]}",
            })

    if wav_dsp_audit:
        clip_issues = [iss for iss in wav_dsp_audit.get("issues", []) if "WAV_BRICKWALL_CLIPPING_DETECTED" in iss]
        if clip_issues:
            blocks.append({
                "gate": "AUDIO-DSP-V819-01",
                "target": "wav_mastering_dsp",
                "reason": f"AUDIO_MASTERING_BRICKWALL_CLIPPING: {clip_issues[:4]}",
            })

    vlm_actually_verified = bool(
        (art_taste_audit.get("vlm_taste_critic") or {}).get("mode") not in (None, "", "local_cv_taste_rubric")
        or (carbon_review_audit.get("checked") and carbon_review_audit.get("passed"))
    )
    taste_v5_audit = audit_art_direction_v5(
        source_files=source_files,
        project_root=resolved_root,
        genre=genre_audit["genre"],
        vlm_verified=vlm_actually_verified,
        enforce_v5_strict=bool(
            v4_strict and resolved_root and (resolved_root / "audit" / "north_star_style_frame.png").is_file()
        ),
    )
    if v4_strict and not taste_v5_audit["taste_v5_ok"]:
        blocks.append({
            "gate": "TASTE-V50-01",
            "target": f"art_direction_v5:{taste_v5_audit['visual_medium_track']}",
            "reason": f"ART_DIRECTION_V5_DEFECT: {taste_v5_audit['issues'][:4]}",
        })

    # Gate E: FEEL-V42-01 / FEEL-V3-01, ORCH-V3-01, SEC-V3-01, AUTONOMY-V2-01
    if (require_feel or require_live_feel_probe) and not feel_audit["feel_ok"]:
        reasons = [v.get("remediation_directive", "") for v in feel_audit.get("telemetry_violations", [])[:4]]
        blocks.append({
            "gate": "FEEL-V42-01",
            "target": "live_game_feel_and_impact",
            "reason": f"LIVE_GAME_FEEL_OR_TELEMETRY_DEFECT ({feel_audit['telemetry_violation_count']} violations): {reasons}",
        })
    if require_multi_agent and not orch_audit["multi_agent_ok"]:
        blocks.append({
            "gate": "ORCH-V3-01",
            "target": "multi_agent_orchestration",
            "reason": orch_audit["status"],
        })
    if security_audit["secret_leaks_in"] or security_audit["forbidden_tags"] or security_audit["external_network_refs"]:
        blocks.append({
            "gate": "SEC-V3-01",
            "target": "offline_security",
            "reason": (
                f"secrets={security_audit['secret_leaks_in']}, tags={security_audit['forbidden_tags']}, "
                f"external={security_audit['external_network_refs'][:3]}"
            ),
        })
    if require_csp and not security_audit["strict_offline_csp_ok"]:
        blocks.append({
            "gate": "SEC-V3-01",
            "target": "Content-Security-Policy",
            "reason": "MISSING_STRICT_OFFLINE_CSP: Require default-src 'none' and connect-src 'none'.",
        })

    has_ablation = bool(
        (ablation_json and ablation_json.is_file())
        or (resolved_root and list(resolved_root.glob("tracks/**/*ablation*.json")))
    )
    eff_round = max(iteration_round, 2) if has_ablation else iteration_round
    if eff_round < 2:
        blocks.append({
            "gate": "AUTONOMY-V2-01",
            "target": "lifecycle_ratchet",
            "reason": "First-draft builds without causal ablation / multi-bot verification are prohibited.",
        })

    return {
        "harness_version": "4.4",
        "verdict": "PASS" if not blocks else "HARD_BLOCK",
        "hard_block_count": len(blocks),
        "blocks": blocks,
        "genre_cartridge_audit": genre_audit,
        "blackbox_browser_probe": blackbox_report,
        "block_visual_separation": visual_sep_audit,
        "onboarding_and_sawtooth_pacing": pacing_audit,
        "art_taste_and_bible": art_taste_audit,
        "vfx_and_style_craft": vfx_style_audit,
        "craft_and_alignment": craft_alignment_audit,
        "art_direction_v5": taste_v5_audit,
        "book_fidelity_v819": book_fidelity_v819,
        "visual_taste_status": taste_v5_audit["visual_taste_status"],
        "carbon_blind_review_audit": carbon_review_audit,
        "pixel_metrics": pixel_metrics,
        "render_medium_metrics": render_metrics,
        "procedural_baker_scan": baker_scan,
        "sprite_multimodal_forensics": sprite_forensics,
        "multi_agent_orchestration": orch_audit,
        "offline_csp_and_security": security_audit,
        "game_feel_telemetry": feel_audit,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="LUDUS-HARNESS v4.2 Unified Gate (Art Taste, Art Bible, VLM Critic, Live 3Cs Feel Probes & Non-Bypassable Black-Box Probe)"
    )
    parser.add_argument("--screenshots", nargs="*", default=[], help="Pre-captured gameplay PNG paths")
    parser.add_argument("--screenshots-dir", default="", help="Directory containing gameplay PNGs")
    parser.add_argument("--sources", nargs="*", default=[], help="HTML/JS source paths")
    parser.add_argument("--html", default="", help="Single-file HTML bundle path")
    parser.add_argument("--project-root", default="", help="Project root directory")
    parser.add_argument(
        "--genre",
        default="auto",
        choices=[
            "auto",
            "rhythm",
            "platformer_action",
            "shmup_survivors",
            "ccg_strategy_avg",
            "tower_defense",
            "fighting_2d",
            "jrpg_hd2d",
        ],
        help="Genre cartridge ID (auto-detected if 'auto')",
    )
    parser.add_argument("--v4", action="store_true", help="Enable all LUDUS-HARNESS v4.2 strict gates")
    parser.add_argument("--run-blackbox", action="store_true", help="Run isolated Headless Playwright continuous progression probe")
    parser.add_argument("--min-screenshots", type=int, default=4, help="Minimum live screenshots required in blackbox/v4 mode")
    parser.add_argument("--require-wave1-lock", action="store_true", help="Enforce SPACE_TIME_LOCK.json & multi-bot progression from Wave 1")
    parser.add_argument("--block-cargo-cult", action="store_true", help="Block cross-genre zombie code markers (GENRE-V4-02)")
    parser.add_argument("--require-visual-separation", action="store_true", help="Enforce Bruce Block active-zone figure-ground separation (VIS-V4-01)")
    parser.add_argument("--require-pacing", action="store_true", help="Enforce gentle onboarding & sawtooth pacing (PACING-V4-01)")
    parser.add_argument("--require-art-taste", action="store_true", help="Enforce v4.2 Art Bible, CV Art Taste & Multi-Frame Animation gates (ART-V42-01/02/03 & VLM-TASTE-GATE)")
    parser.add_argument("--enable-vlm-critic", action="store_true", help="Invoke external independent VLM Art Director critic (default agy gemini-4-carbon-high)")
    parser.add_argument("--vlm-critic-cmd", default="", help="Custom shell command for VLM Art Director critic returning rubric JSON")
    parser.add_argument("--vlm-model", default="gemini-4-carbon-high", help="Model ID for external VLM critic (default: gemini-4-carbon-high)")
    parser.add_argument("--require-live-feel-probe", action="store_true", help="Enforce deterministic genre-routed live feel verification (FEEL-V42-01)")
    parser.add_argument("--require-carbon-review", action="store_true", help="Require audit/carbon_blind_review.json with APPROVE and overall_score >= 8.0")
    parser.add_argument("--historical-report", default="", help="Optional historical v4 gate report JSON for offline audit replay")
    parser.add_argument("--ablation-json", default="", help="Causal ablation verification JSON report")
    parser.add_argument("--json-out", default="", help="Output path to write final JSON verdict report")
    parser.add_argument("--require-provenance", action="store_true", help="Enforce SHA-256 multimodal_provenance.json")
    parser.add_argument("--require-live2d", action="store_true", help="Deprecated no-op")
    parser.add_argument("--require-multi-agent", action="store_true", help="Enforce multi-agent specialist track dispatch (ORCH-V3-01)")
    parser.add_argument("--require-csp", action="store_true", help="Enforce strict offline Content-Security-Policy (SEC-V3-01)")
    parser.add_argument("--inject-csp", action="store_true", help="Auto-inject strict offline CSP <meta> into --html")
    parser.add_argument("--check-viewports", action="store_true", help="Enforce dual-viewport overflow readiness")
    parser.add_argument("--require-feel", action="store_true", help="Enforce 60fps Game Feel readiness (FEEL-V42-01)")
    parser.add_argument("--feel-telemetry", default="", help="Optional 60fps telemetry JSON path")
    parser.add_argument("--format", choices=["auto", "landscape", "portrait"], default="landscape", help="Target viewport orientation")
    parser.add_argument("--round", type=int, default=1, help="Autonomous ratchet iteration round")
    parser.add_argument("--work-dir", default="", help="Scratch directory for probes (defaults to an isolated temp dir)")
    return parser


def main(default_v4: bool = False) -> int:
    parser = build_arg_parser()
    args = parser.parse_args()
    v4_mode = bool(args.v4 or default_v4)

    if args.inject_csp and args.html:
        inject_strict_offline_csp(Path(args.html))

    shots = [Path(p) for p in args.screenshots]
    if args.screenshots_dir:
        sdir = Path(args.screenshots_dir)
        if sdir.is_dir():
            shots.extend(sorted(p for p in sdir.glob("*.png") if "contact_sheet" not in p.name.lower()))

    srcs = [Path(p) for p in args.sources]
    if args.html:
        srcs.append(Path(args.html))

    hist_data = None
    if args.historical_report and Path(args.historical_report).is_file():
        hist_data = json.loads(Path(args.historical_report).read_text(encoding="utf-8"))

    tmp_work_dir = tempfile.TemporaryDirectory(prefix="ludus_v42_gate_") if not args.work_dir else None
    try:
        resolved_work_dir = Path(tmp_work_dir.name) if tmp_work_dir is not None else Path(args.work_dir)
        result = evaluate_ludus_gates(
            screenshots=shots,
            source_files=srcs,
            iteration_round=args.round,
            work_dir=resolved_work_dir,
            project_root=Path(args.project_root) if args.project_root else None,
            genre=args.genre,
            v4_strict=v4_mode,
            run_blackbox=args.run_blackbox,
            min_screenshots=args.min_screenshots,
            require_wave1_lock=args.require_wave1_lock,
            block_cargo_cult=args.block_cargo_cult,
            require_visual_separation=args.require_visual_separation,
            require_pacing=args.require_pacing,
            require_provenance=args.require_provenance,
            require_multi_agent=args.require_multi_agent,
            require_csp=args.require_csp,
            check_viewports=args.check_viewports,
            require_feel=args.require_feel,
            feel_telemetry=Path(args.feel_telemetry) if args.feel_telemetry else None,
            format_mode=args.format,
            ablation_json=Path(args.ablation_json) if args.ablation_json else None,
            require_art_taste=args.require_art_taste,
            enable_vlm_critic=args.enable_vlm_critic,
            vlm_critic_cmd=args.vlm_critic_cmd or None,
            vlm_model=args.vlm_model,
            require_live_feel_probe=args.require_live_feel_probe,
            require_carbon_review=args.require_carbon_review,
            historical_report=hist_data,
        )
    finally:
        if tmp_work_dir is not None:
            tmp_work_dir.cleanup()
    formatted = json.dumps(result, ensure_ascii=False, indent=2)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(formatted, encoding="utf-8")
    print(formatted)
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(default_v4=False))

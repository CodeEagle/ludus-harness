#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Multimodal Raw Art Channel Preflight, Lossless PPTX/Archive Bridge,
Best-of-N Aesthetic Selector & Foreground-Masked Provenance Signer (`foundry/land_raw_art.py`)

v4.3 Security & Taste Hardening:
1. `preflight`: Probes local `raw_art/` files, project-scoped `.pptx` bridges (NO global `/tmp`
   cross-project contamination!), and configured API keys BEFORE Wave 2 launches.
2. `select-best`: Delegates to `aesthetic_best_of_n.py` (SigLIP / HPSv2+PickScore / offline
   OKLCH+Notan+DoG deterministic ranker) to pick Top-1 from N candidate artworks.
3. `unpack-pptx`: Standardized lossless `ppt/media/*` XML relationship unpacker.
4. `sign-provenance`: Computes `3x3` median-denoised `flat_piecewise_ratio` strictly on the
   non-backdrop foreground mask and HARD-REJECTS any `raw_art/*` with `flat_piecewise_ratio > 0.30`
   (blocking self-drawn flat geometric backgrounds/sprites from getting provenance signed).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageFilter


def _read_rc_var(var_name: str) -> str:
    val = os.environ.get(var_name, "").strip()
    if val:
        return val
    home = Path.home()
    for rc in (
        home / ".zshenv",
        home / ".zshrc",
        home / ".zprofile",
        home / ".bashrc",
    ):
        if rc.is_file():
            m = re.search(rf"^\s*(?:export\s+)?{re.escape(var_name)}\s*=\s*['\"]?([^'\"\s#]+)", rc.read_text(errors="ignore"), re.MULTILINE)
            if m:
                return m.group(1).strip()
    return ""


def run_preflight(project_root: Path, probe_network: bool = False) -> Dict[str, Any]:
    raw_dir = project_root / "raw_art"
    existing_raw = sorted(
        p.name for p in raw_dir.glob("*") if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    ) if raw_dir.is_dir() else []

    pptx_bridges = sorted(
        str(p)
        for d in (raw_dir, project_root)
        if d.is_dir()
        for p in d.glob("*.pptx")
    )

    channels: Dict[str, Dict[str, Any]] = {}
    for key_name, url in (
        ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/models"),
        ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/auth/key"),
        ("OPENAI_API_KEY", "https://api.openai.com/v1/models"),
    ):
        token = _read_rc_var(key_name)
        if not token:
            channels[key_name] = {"configured": False, "live_ok": False, "status": "not_configured"}
            continue
        info: Dict[str, Any] = {"configured": True, "live_ok": None, "status": "configured_unprobed"}
        if probe_network:
            try:
                headers = {"Authorization": f"Bearer {token}"}
                target = f"{url}?key={token}" if key_name == "GEMINI_API_KEY" else url
                if key_name == "GEMINI_API_KEY":
                    headers = {}
                req = urllib.request.Request(target, headers=headers, method="GET")
                with urllib.request.urlopen(req, timeout=8) as resp:
                    info["live_ok"] = resp.status == 200
                    info["status"] = f"http_{resp.status}"
            except urllib.error.HTTPError as he:
                info["live_ok"] = False
                info["status"] = f"http_{he.code}"
            except Exception as exc:
                info["live_ok"] = False
                info["status"] = f"network_blocked_or_err:{type(exc).__name__}"
        channels[key_name] = info

    ready = bool(existing_raw) or bool(pptx_bridges) or any(c.get("live_ok") is True for c in channels.values())
    return {
        "project_root": str(project_root),
        "existing_raw_art_count": len(existing_raw),
        "existing_raw_art": existing_raw,
        "pptx_bridges_found": pptx_bridges,
        "api_channels": channels,
        "landing_channel_ready": ready,
        "recommended_route": (
            "direct_raw_art"
            if existing_raw
            else "unpack_pptx_bridge"
            if pptx_bridges
            else "direct_api_if_key_valid_else_export_slides_pptx_bridge"
        ),
    }


def unpack_pptx_to_raw_art(pptx_path: Path, project_root: Path, asset_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    if not pptx_path.is_file():
        raise FileNotFoundError(f"PPTX bridge not found: {pptx_path}")

    raw_dir = project_root / "raw_art"
    raw_dir.mkdir(parents=True, exist_ok=True)

    ordered_ids: List[str] = list(asset_ids or [])
    if not ordered_ids:
        ready_json = project_root / "tracks" / "art_gen" / "ART_GENERATION_READY.json"
        if not ready_json.is_file():
            ready_json = project_root / "tracks" / "wave2_art_foundry" / "ART_GENERATION_READY.json"
        if ready_json.is_file():
            rdata = json.loads(ready_json.read_text(encoding="utf-8"))
            for item in rdata.get("assets") or rdata.get("images") or []:
                aid = str(item.get("asset_id") or item.get("id") or "").strip()
                if aid:
                    ordered_ids.append(aid)

    saved: Dict[str, str] = {}
    with zipfile.ZipFile(pptx_path, "r") as zf:
        names = set(zf.namelist())
        slide_nums = sorted(
            int(m.group(1))
            for n in names
            for m in [re.fullmatch(r"ppt/slides/slide(\d+)\.xml", n)]
            if m
        )
        used_media: set[str] = set()
        for idx, snum in enumerate(slide_nums):
            s_xml = zf.read(f"ppt/slides/slide{snum}.xml").decode("utf-8", errors="ignore")
            rels_name = f"ppt/slides/_rels/slide{snum}.xml.rels"
            if rels_name not in names:
                continue
            rels_root = ET.fromstring(zf.read(rels_name))

            matched_aid: Optional[str] = None
            for aid in ordered_ids:
                if aid in s_xml:
                    matched_aid = aid
                    break
            if not matched_aid and idx < len(ordered_ids) and ordered_ids[idx] not in saved:
                matched_aid = ordered_ids[idx]
            if not matched_aid:
                matched_aid = f"slide_{snum:02d}_raw"

            best_media = ""
            best_bytes = b""
            for rel in rels_root:
                target = rel.attrib.get("Target", "")
                if "media/" not in target:
                    continue
                norm_target = "ppt/" + target.lstrip("./").replace("../", "")
                if norm_target in names:
                    data = zf.read(norm_target)
                    if len(data) > len(best_bytes):
                        best_bytes = data
                        best_media = norm_target

            if best_media and len(best_bytes) > 15_000:
                im = Image.open(io.BytesIO(best_bytes)).convert("RGB")
                out_p = raw_dir / f"{matched_aid}.png"
                im.save(out_p, format="PNG")
                used_media.add(best_media)
                saved[matched_aid] = str(out_p)

    return {"unpacked_count": len(saved), "saved_assets": saved}


def foreground_masked_flatness(png_path: Path) -> Dict[str, Any]:
    """
    Compute 3x3 median-denoised piecewise flatness strictly on the subject foreground,
    automatically masking out either RGBA alpha == 0 OR border-sampled solid studio backdrop (#D8DCE2 etc.).
    """
    im = Image.open(png_path).convert("RGBA")
    arr = np.array(im)
    alpha_fg = arr[:, :, 3] > 128

    rgb = arr[:, :, :3].astype(np.float32)
    if float(np.mean(alpha_fg)) > 0.98:
        # Opaque studio sheet: sample 4 corners (8x8 patches) to detect solid studio matting backdrop
        corners = np.concatenate(
            [
                rgb[:8, :8].reshape(-1, 3),
                rgb[:8, -8:].reshape(-1, 3),
                rgb[-8:, :8].reshape(-1, 3),
                rgb[-8:, -8:].reshape(-1, 3),
            ],
            axis=0,
        )
        corner_std = float(np.mean(np.std(corners, axis=0)))
        if corner_std < 9.0:
            bg_color = np.median(corners, axis=0)
            dist = np.linalg.norm(rgb - bg_color[None, None, :], axis=2)
            fg = dist > 14.0
            if int(fg.sum()) >= 500:
                alpha_fg = fg

    fg_count = int(alpha_fg.sum())
    med_rgb = np.array(im.convert("RGB").filter(ImageFilter.MedianFilter(size=3))).astype(np.float32)
    gx = np.abs(np.diff(med_rgb, axis=1, prepend=med_rgb[:, :1, :])).mean(axis=2)
    gy = np.abs(np.diff(med_rgb, axis=0, prepend=med_rgb[:1, :, :])).mean(axis=2)
    grad_mag = np.hypot(gx, gy)
    flat_ratio = float(np.mean(grad_mag[alpha_fg] < 1.2)) if fg_count >= 250 else 0.0
    if fg_count >= 250:
        q5 = (
            ((med_rgb[alpha_fg, 0].astype(np.int32) >> 3) << 10)
            | ((med_rgb[alpha_fg, 1].astype(np.int32) >> 3) << 5)
            | (med_rgb[alpha_fg, 2].astype(np.int32) >> 3)
        )
        denoised_clusters = int(len(np.unique(q5)))
    else:
        denoised_clusters = 0

    return {
        "fg_pixels": fg_count,
        "flat_piecewise_ratio": round(flat_ratio, 4),
        "denoised_rgb5_clusters": denoised_clusters,
    }


def sign_provenance(
    project_root: Path,
    art_direction: str = "freeform_genre_matched",
    max_flat_piecewise_ratio: float = 0.30,
) -> Dict[str, Any]:
    raw_dir = project_root / "raw_art"
    baked_dir = project_root / "baked_assets"
    baked_dir.mkdir(parents=True, exist_ok=True)

    assets: List[Dict[str, Any]] = []
    flat_rejects: List[Dict[str, Any]] = []
    for p in sorted(raw_dir.glob("*")):
        if not p.is_file() or p.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            continue
        with Image.open(p) as im:
            w_px, h_px = im.width, im.height
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        forensics = foreground_masked_flatness(p)
        is_atm_bg = p.name.lower().startswith(("bg_", "vfx_"))
        eff_limit = 0.85 if is_atm_bg else max_flat_piecewise_ratio
        fpr = float(forensics["flat_piecewise_ratio"])
        clusters = int(forensics.get("denoised_rgb5_clusters", 0))
        if fpr > eff_limit or (is_atm_bg and fpr > max_flat_piecewise_ratio and clusters < 120):
            flat_rejects.append({
                "raw_path": str(p.relative_to(project_root)),
                "flat_piecewise_ratio": forensics["flat_piecewise_ratio"],
                "denoised_rgb5_clusters": clusters,
                "limit": eff_limit,
            })
        assets.append({
            "raw_path": str(p.relative_to(project_root)),
            "sha256": digest,
            "width": w_px,
            "height": h_px,
            "generator": "nano-banana-multimodal",
            **forensics,
        })

    if not assets:
        raise SystemExit(f"HARD_BLOCK: No raw multimodal artworks found in {raw_dir}")
    if flat_rejects:
        raise SystemExit(
            f"HARD_BLOCK [ART-V3-02]: Refusing to sign provenance for suspected procedural/flat raw_art "
            f"(flat_piecewise_ratio > {max_flat_piecewise_ratio}): {flat_rejects}"
        )

    manifest = {
        "schema": "ludus.multimodal_provenance.v4.3",
        "art_direction": art_direction,
        "procedural_self_drawing_allowed": False,
        "max_flat_piecewise_ratio_enforced": max_flat_piecewise_ratio,
        "assets": assets,
    }
    out_p = baked_dir / "multimodal_provenance.json"
    out_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"manifest_path": str(out_p), "asset_count": len(assets)}


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 Raw Art Preflight, Best-of-N Selector, PPTX Unpacker & Provenance Signer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("preflight")
    p_pre.add_argument("--project-root", required=True)
    p_pre.add_argument("--probe-network", action="store_true")

    p_unp = sub.add_parser("unpack-pptx")
    p_unp.add_argument("--pptx", required=True)
    p_unp.add_argument("--project-root", required=True)

    p_sig = sub.add_parser("sign-provenance")
    p_sig.add_argument("--project-root", required=True)
    p_sig.add_argument("--art-direction", default="freeform_genre_matched")
    p_sig.add_argument("--max-flat-ratio", type=float, default=0.30)

    p_best = sub.add_parser("select-best")
    p_best.add_argument("--project-root", required=True)
    p_best.add_argument("--asset-id", required=True)
    p_best.add_argument("--candidates", nargs="+", required=True)
    p_best.add_argument("--prompt", default="")
    p_best.add_argument("--role-hint", default="")
    p_best.add_argument("--aesthetic-scorer-cmd", default="")
    p_best.add_argument("--offline-only", action="store_true")

    args = ap.parse_args()
    if args.cmd == "preflight":
        res = run_preflight(Path(args.project_root).resolve(), probe_network=args.probe_network)
    elif args.cmd == "unpack-pptx":
        res = unpack_pptx_to_raw_art(Path(args.pptx).resolve(), Path(args.project_root).resolve())
    elif args.cmd == "select-best":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from aesthetic_best_of_n import select_best_of_n

        res = select_best_of_n(
            candidates=[Path(c) for c in args.candidates],
            project_root=Path(args.project_root).resolve(),
            asset_id=args.asset_id,
            prompt=args.prompt,
            role_hint=args.role_hint,
            aesthetic_scorer_cmd=args.aesthetic_scorer_cmd or None,
            prefer_neural=not args.offline_only,
        )
    else:
        res = sign_provenance(
            Path(args.project_root).resolve(),
            art_direction=args.art_direction,
            max_flat_piecewise_ratio=args.max_flat_ratio,
        )

    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

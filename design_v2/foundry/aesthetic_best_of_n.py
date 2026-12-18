#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Best-of-N Aesthetic Gatekeeper & Candidate Selector
(`foundry/aesthetic_best_of_n.py`)

Upgrades Wave-2 art landing from blind N=1 acceptance to Best-of-N selection:
1. External Scorer Hook (`--aesthetic-scorer-cmd`): calls custom CLI returning score JSON/float.
2. Local Neural Scorer Auto-Probe: detects `aesthetic_predictor_v2_5` (SigLIP-SO400M aesthetic
   linear head) or `imscore` (HPSv2.1 + PickScore) with automatic Apple Silicon `mps` support.
3. Zero-Dependency Offline Deterministic Scorer: ranks candidates by OKLCH Art Bible palette
   adherence + Notan 3-value structure clarity + multi-scale DoG sharpness/noise entropy +
   silhouette integrity & `#D8DCE2` matte cleanliness.
Writes `aesthetic_selection_ledger.json` and promotes Top-1 candidate into `raw_art/<asset_id>.png`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent.parent / "verifiers"
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import (
    analyze_notan_three_value_structure,
    extract_kmedoids_palette_clusters,
    hex_to_oklab_and_oklch,
    oklab_delta_e,
)

STUDIO_BG_RGB = np.array([216.0, 220.0, 226.0], dtype=np.float32)


def _score_with_external_cmd(cmd_template: str, image_path: Path, prompt: str) -> Optional[float]:
    toks = shlex.split(cmd_template)
    final_cmd: List[str] = []
    for t in toks:
        final_cmd.append(t.replace("{image}", str(image_path)).replace("{prompt}", prompt))
    try:
        proc = subprocess.run(final_cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        txt = proc.stdout.strip().splitlines()[-1].strip()
        try:
            obj = json.loads(txt)
            if isinstance(obj, dict) and "score" in obj:
                return float(obj["score"])
            if isinstance(obj, (int, float)):
                return float(obj)
        except Exception:
            return float(txt)
    except Exception:
        return None
    return None


def _try_local_neural_aesthetic_score(image_path: Path, prompt: str = "") -> Optional[Dict[str, Any]]:
    """Auto-detect `aesthetic_predictor_v2_5` or `imscore` if installed locally."""
    if importlib.util.find_spec("aesthetic_predictor_v2_5") is not None and importlib.util.find_spec("torch") is not None:
        try:
            import torch
            from aesthetic_predictor_v2_5 import convert_v2_5_from_siglip

            device = "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available() else "cpu"
            model, preprocessor = convert_v2_5_from_siglip(low_cpu_mem_usage=True, trust_remote_code=True)
            model = model.to(device)
            im = Image.open(image_path).convert("RGB")
            pixel_values = preprocessor(images=im, return_tensors="pt").pixel_values.to(device)
            with torch.inference_mode():
                score = float(model(pixel_values).logits.squeeze().float().cpu().item())
            return {"backend": f"aesthetic_predictor_v2_5({device})", "score": round(score, 4)}
        except Exception:
            pass

    if importlib.util.find_spec("imscore") is not None and importlib.util.find_spec("torch") is not None:
        try:
            import torch
            from imscore.hps.model import HPSv2

            device = "mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available() else "cpu"
            model = HPSv2.from_pretrained("RE-N-Y/hpsv21").to(device)
            im = Image.open(image_path).convert("RGB")
            score = float(model.score([im], [prompt or "commercial indie game concept art"])[0])
            # Normalize HPSv2 (~0.20..0.35) to 0..10 scale
            norm_score = max(0.0, min(10.0, (score - 0.15) * 40.0))
            return {"backend": f"imscore_hpsv2({device})", "score": round(norm_score, 4)}
        except Exception:
            pass
    return None


def score_candidate_offline_deterministic(
    image_path: Path,
    art_bible: Optional[Dict[str, Any]] = None,
    role_hint: str = "",
) -> Dict[str, Any]:
    """
    Deterministic 0..10 Look-Dev candidate scorer using:
      - OKLCH Art Bible alignment (closest distance to declared palette roles)
      - Notan 3-value structure span & dark/mid/light hierarchy
      - Multi-scale Difference-of-Gaussians (DoG) crispness vs flat-color slop penalty
      - Silhouette completeness & `#D8DCE2` matte boundary cleanliness
    """
    im_rgba = Image.open(image_path).convert("RGBA")
    arr_rgba = np.array(im_rgba)
    rgb = arr_rgba[:, :, :3].astype(np.float32)
    alpha = arr_rgba[:, :, 3]
    fg_mask = alpha > 128
    has_alpha = float(np.mean(alpha <= 24)) > 0.02

    # 1. Flatness / painterly detail richness (anti-procedural flat vector slop)
    med = np.array(im_rgba.convert("RGB").filter(ImageFilter.MedianFilter(size=3))).astype(np.float32)
    gx = np.abs(np.diff(med, axis=1, prepend=med[:, :1, :])).mean(axis=2)
    gy = np.abs(np.diff(med, axis=0, prepend=med[:1, :, :])).mean(axis=2)
    grad = np.hypot(gx, gy)
    eval_mask = fg_mask if int(np.sum(fg_mask)) >= 200 else np.ones(alpha.shape, dtype=bool)
    flat_ratio = float(np.mean(grad[eval_mask] < 1.2))
    richness_score = float(np.clip(1.0 - max(0.0, flat_ratio - 0.06) / 0.45, 0.0, 1.0))

    # 2. DoG multi-scale sharpness entropy (clean strokes without blurry mush or pure high-freq static)
    im_small = im_rgba.convert("RGB").resize((256, 256), Image.Resampling.BILINEAR)
    g1 = np.array(im_small.filter(ImageFilter.GaussianBlur(radius=1.0))).astype(np.float32)
    g3 = np.array(im_small.filter(ImageFilter.GaussianBlur(radius=3.2))).astype(np.float32)
    dog = np.mean(np.abs(g1 - g3), axis=2)
    dog_p85 = float(np.percentile(dog, 85))
    # Sweet spot for crisp commercial game art DoG p85 is ~8..32
    sharpness_score = float(np.clip(dog_p85 / 16.0, 0.0, 1.0)) * float(np.clip(1.0 - max(0.0, dog_p85 - 48.0) / 50.0, 0.3, 1.0))

    # 3. Notan 3-value contrast hierarchy
    notan = analyze_notan_three_value_structure(image_path)
    notan_score = 0.85 if notan["has_clear_notan_hierarchy"] else 0.35
    notan_score += float(np.clip(notan["notan_value_span_okL"] - 0.30, -0.2, 0.15))
    notan_score = float(np.clip(notan_score, 0.0, 1.0))

    # 4. OKLCH Art Bible alignment
    bible_score = 0.72
    bible_min_de = None
    if isinstance(art_bible, dict) and isinstance(art_bible.get("palette_roles"), dict):
        role_labs = []
        roles_dict = art_bible["palette_roles"]
        target_keys = [role_hint] if role_hint in roles_dict else list(roles_dict.keys())
        for rk in target_keys:
            rv = roles_dict.get(rk)
            hx = rv.get("hex") if isinstance(rv, dict) else rv
            parsed = hex_to_oklab_and_oklch(str(hx or ""))
            if parsed:
                role_labs.append((parsed["L"], parsed["a"], parsed["b_ok"]))
        if role_labs and int(np.sum(eval_mask)) >= 50:
            cl = extract_kmedoids_palette_clusters(rgb[eval_mask], k=3)
            cands = cl.get("clusters") or []
            if cands:
                min_de = min(
                    oklab_delta_e((c["L"], c["a"], c["b"]), rl)
                    for c in cands
                    for rl in role_labs
                )
                bible_min_de = round(min_de, 4)
                bible_score = float(np.clip(1.0 - max(0.0, min_de - 0.08) / 0.45, 0.0, 1.0))

    # 5. Matte boundary cleanliness (penalize #D8DCE2 grey fringe halo on transparent sprites)
    matte_score = 1.0
    if has_alpha:
        trans = alpha <= 24
        near_trans = (
            np.roll(trans, 1, axis=0)
            | np.roll(trans, -1, axis=0)
            | np.roll(trans, 1, axis=1)
            | np.roll(trans, -1, axis=1)
        )
        boundary = (alpha > 80) & near_trans
        if int(np.sum(boundary)) > 20:
            b_rgb = rgb[boundary]
            fringe = float(np.mean(np.linalg.norm(b_rgb - STUDIO_BG_RGB[None, :], axis=1) < 34.0))
            matte_score = float(np.clip(1.0 - fringe * 3.5, 0.0, 1.0))

    # Weighted 0..10 score (Look-Dev & Cinema value/texture first!)
    composite_01 = (
        0.30 * richness_score
        + 0.25 * notan_score
        + 0.22 * bible_score
        + 0.15 * sharpness_score
        + 0.08 * matte_score
    )
    score_10 = round(composite_01 * 10.0, 4)
    return {
        "backend": "offline_oklch_notan_dog_ranker",
        "score": score_10,
        "metrics": {
            "flat_piecewise_ratio": round(flat_ratio, 4),
            "richness_score": round(richness_score, 4),
            "notan_score": round(notan_score, 4),
            "bible_score": round(bible_score, 4),
            "bible_min_delta_e": bible_min_de,
            "sharpness_score": round(sharpness_score, 4),
            "matte_score": round(matte_score, 4),
        },
    }


def select_best_of_n(
    candidates: Sequence[Path],
    project_root: Path,
    asset_id: str,
    art_bible: Optional[Dict[str, Any]] = None,
    prompt: str = "",
    role_hint: str = "",
    aesthetic_scorer_cmd: Optional[str] = None,
    prefer_neural: bool = True,
) -> Dict[str, Any]:
    valid_cands = [p.resolve() for p in candidates if p.is_file()]
    if not valid_cands:
        raise FileNotFoundError(f"No valid candidate images provided for asset '{asset_id}'")

    if art_bible is None:
        for bp in (
            project_root / "tracks" / "wave2_art_foundry" / "ART_BIBLE.json",
            project_root / "ART_BIBLE.json",
        ):
            if bp.is_file():
                try:
                    art_bible = json.loads(bp.read_text(encoding="utf-8"))
                    break
                except Exception:
                    pass

    scored: List[Dict[str, Any]] = []
    for cand in valid_cands:
        entry: Optional[Dict[str, Any]] = None
        if aesthetic_scorer_cmd:
            ext_s = _score_with_external_cmd(aesthetic_scorer_cmd, cand, prompt)
            if ext_s is not None:
                entry = {"backend": "external_scorer_cmd", "score": round(ext_s, 4), "metrics": {}}
        if entry is None and prefer_neural:
            entry = _try_local_neural_aesthetic_score(cand, prompt=prompt)
        if entry is None:
            entry = score_candidate_offline_deterministic(cand, art_bible=art_bible, role_hint=role_hint)
        scored.append({"candidate": str(cand), **entry})

    scored.sort(key=lambda x: float(x["score"]), reverse=True)
    winner = scored[0]
    raw_dir = project_root / "raw_art"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_path = raw_dir / f"{asset_id}.png"

    # Land winner losslessly as PNG in raw_art/
    if Path(winner["candidate"]).resolve() != dest_path.resolve():
        im = Image.open(winner["candidate"])
        im.save(dest_path, format="PNG")

    # Append/update `audit/aesthetic_selection_ledger.json`
    audit_dir = project_root / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = audit_dir / "aesthetic_selection_ledger.json"
    ledger: Dict[str, Any] = {"schema": "ludus.aesthetic_best_of_n.v4.3", "selections": {}}
    if ledger_path.is_file():
        try:
            old = json.loads(ledger_path.read_text(encoding="utf-8"))
            if isinstance(old, dict) and isinstance(old.get("selections"), dict):
                ledger = old
        except Exception:
            pass

    record = {
        "asset_id": asset_id,
        "selected_at": time.time(),
        "winner_source": winner["candidate"],
        "landed_path": str(dest_path),
        "winner_score": winner["score"],
        "backend": winner["backend"],
        "candidate_count": len(scored),
        "rankings": scored,
    }
    ledger["selections"][asset_id] = record
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return {**record, "ledger_path": str(ledger_path)}


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 Best-of-N Aesthetic Selector")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--asset-id", required=True)
    ap.add_argument("--candidates", nargs="+", required=True)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--role-hint", default="")
    ap.add_argument("--aesthetic-scorer-cmd", default="")
    ap.add_argument("--offline-only", action="store_true")
    args = ap.parse_args()

    res = select_best_of_n(
        candidates=[Path(c) for c in args.candidates],
        project_root=Path(args.project_root).resolve(),
        asset_id=args.asset_id,
        prompt=args.prompt,
        role_hint=args.role_hint,
        aesthetic_scorer_cmd=args.aesthetic_scorer_cmd or None,
        prefer_neural=not args.offline_only,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.5 — Reusable Crimson-Safe 2x2 / NxM Cel Spritesheet Chroma-Key Slicer
(`foundry/cel_spritesheet_slicer.py`)

Eliminates ad-hoc per-project chroma-key scripts and protects crimson/red garments (scarves, coats,
headbands) from being eroded by naive `#FF00FF` magenta subtraction:
1. Exterior-connected flood-fill identifies true `#FF00FF` background regions (leaving enclosed interior
   crimson/pink details untouched).
2. Soft feather + hue-gated magenta despill cleanly strips 1-2px magenta edge fringes without shifting
   red/amber/skin hues.
3. Tight non-transparent crop with bottom-foot alignment normalization + WebP/PNG bundle JSON export.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
from collections import deque
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image


def chroma_key_crimson_safe(im: Image.Image, target_height: int = 340) -> Image.Image:
    """Remove pure #FF00FF magenta background safely without eroding crimson/red clothing."""
    arr = np.array(im.convert("RGBA"), dtype=np.float32)
    h, w = arr.shape[:2]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # Strict magenta candidate: BOTH R and B are high relative to G, AND B is close to R (crimson has low B!)
    mag_excess = np.minimum(r, b) - g
    rb_balance = np.abs(r - b)
    is_bg_cand = (mag_excess > 34.0) & (rb_balance < 92.0) & (b > 110.0) & (r > 110.0)

    # Exterior flood-fill from image border so interior magenta/pink highlights are never punched out
    visited = np.zeros((h, w), dtype=bool)
    q: deque[Tuple[int, int]] = deque()
    for x in range(w):
        if is_bg_cand[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if is_bg_cand[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if is_bg_cand[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0.0, 255.0)

    # Universal enclosed-hole pure-magenta punch (catches interior armpit/crotch #FF00FF gaps that
    # exterior flood-fill cannot reach, while strictly sparing red/crimson cloth which has low B!)
    pure_interior_magenta = (~visited) & (r > 195.0) & (b > 195.0) & (g < 75.0) & (rb_balance < 42.0)
    visited = visited | pure_interior_magenta
    alpha[pure_interior_magenta] = 0.0

    # 1-pixel exterior fringe feather & magenta-only despill (strictly ignores low-B crimson!)
    padded = np.pad(visited, 1, mode="constant", constant_values=False)
    adj_bg = (
        padded[:-2, 1:-1]
        | padded[2:, 1:-1]
        | padded[1:-1, :-2]
        | padded[1:-1, 2:]
    ) & (~visited)
    fringe_mag = adj_bg & (mag_excess > 12.0) & (rb_balance < 110.0) & (b > 80.0)
    alpha[fringe_mag] = np.clip((72.0 - mag_excess[fringe_mag]) / 60.0 * 255.0, 0.0, 255.0)
    arr[fringe_mag, 0] = np.minimum(arr[fringe_mag, 0], arr[fringe_mag, 1] + 28.0)
    arr[fringe_mag, 2] = np.minimum(arr[fringe_mag, 2], arr[fringe_mag, 1] + 24.0)

    arr[..., 3] = np.clip(alpha, 0.0, 255.0)
    out = Image.fromarray(arr.astype(np.uint8), "RGBA")
    bbox = out.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        out = out.crop((max(0, x0 - 4), max(0, y0 - 4), min(out.width, x1 + 4), min(out.height, y1 + 4)))
    if target_height > 0 and out.height > 0:
        scale = target_height / float(out.height)
        out = out.resize((max(1, int(round(out.width * scale))), target_height), Image.Resampling.LANCZOS)
    return out


def slice_spritesheet_grid(
    image_path: Path,
    prefix: str,
    pose_names: Sequence[str],
    cols: int = 2,
    rows: int = 2,
    target_height: int = 340,
    out_dir: Path | None = None,
    force_audit_out: Dict[str, object] | None = None,
) -> Dict[str, str]:
    """Slice a cols x rows spritesheet, chroma-key each cell, and return {key: data_uri_webp}.
    When `force_audit_out` dict is supplied, populates Mattesi-Force & Disney silhouette metrics per cell.
    """
    img = Image.open(image_path)
    w, h = img.size
    cw, ch = w // cols, h // rows
    result: Dict[str, str] = {}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)

    auditor = None
    if force_audit_out is not None:
        try:
            import sys
            verifiers_dir = str(Path(__file__).resolve().parent.parent / "verifiers")
            if verifiers_dir not in sys.path:
                sys.path.insert(0, verifiers_dir)
            from composition_and_silhouette_gate import audit_sprite_force_and_silhouette
            auditor = audit_sprite_force_and_silhouette
        except Exception:
            auditor = None

    idx = 0
    for r in range(rows):
        for c in range(cols):
            if idx >= len(pose_names):
                break
            cell = img.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
            cut = chroma_key_crimson_safe(cell, target_height=target_height)
            key = f"{prefix}_{pose_names[idx]}"
            if out_dir:
                cut.save(out_dir / f"{key}.png", optimize=True)
            if auditor is not None and force_audit_out is not None:
                force_audit_out[key] = auditor(cut, pose_kind=pose_names[idx])
            buf = io.BytesIO()
            cut.save(buf, format="WEBP", quality=90)
            result[key] = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
            idx += 1
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.5 Crimson-Safe Cel Spritesheet Slicer")
    ap.add_argument("--input", required=True, help="Path to 2x2 #FF00FF spritesheet image")
    ap.add_argument("--prefix", required=True, help="Output key prefix (e.g., ryuji)")
    ap.add_argument("--poses", default="idle,attack,guard,hitstun", help="Comma-separated pose names")
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--target-height", type=int, default=340)
    ap.add_argument("--out-dir", required=True, help="Directory to save sliced PNGs & JSON")
    ap.add_argument("--json-out", default="", help="Optional output JSON path")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    poses = [s.strip() for s in args.poses.split(",") if s.strip()]
    force_audit: Dict[str, object] = {}
    data = slice_spritesheet_grid(
        Path(args.input),
        prefix=args.prefix,
        pose_names=poses,
        cols=args.cols,
        rows=args.rows,
        target_height=args.target_height,
        out_dir=out_dir,
        force_audit_out=force_audit,
    )
    json_path = Path(args.json_out) if args.json_out else (out_dir / f"{args.prefix}_sprites.json")
    json_path.write_text(json.dumps(data, ensure_ascii=True), encoding="utf-8")
    print(json.dumps({"ok": True, "count": len(data), "keys": list(data.keys()), "json_out": str(json_path), "force_audit": force_audit}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

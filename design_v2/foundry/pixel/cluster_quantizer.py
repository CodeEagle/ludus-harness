#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Universal 4x-to-1x Pixel-Cluster Quantizer & Inward Sel-Out Engine
(`foundry/pixel/cluster_quantizer.py`)

Pure Python + NumPy (zero Pillow/scipy dependencies — runs identically inside headless
Blender 5.x and standalone unit tests). 100% declarative & game-agnostic.

Pipeline per cell (`4*W x 4*H` -> `W x H`):
  1. Subpixel binary foreground coverage (`>= 8/16`, or `>= 5/16` for thin protected details).
  2. Mode-pooled `mat_id` & `semantic_group_id` (with priority preservation for micro focal accents).
  3. Area-averaged & re-normalized smooth camera-space normals (`normal_1x`).
  4. Area-averaged cavity AO + uniform material-group roughness/porosity (`orm_1x`).
  5. Declarative OKLab/ramp quantization (2-3 tones per material, total palette <= 24 colors).
  6. Selective 1px interior depth/overlap creases strictly across distinct `semantic_group_id`
     boundaries, colored with the occluded material's own `ramp[0]` (never `* 0.2` black).
  7. 1px INWARD Selective Outline (`inward_selout`) with thin-feature protection and
     lit-edge preservation (`N.y > 0.22`) — never expands outside the silhouette!
  8. 4-connected orphan speckle merging (`<= 2px` clusters absorbed into majority neighbor).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def hex_to_rgb_u8(hex_str: str) -> Tuple[int, int, int]:
    h = str(hex_str).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _erode4(mask: np.ndarray) -> np.ndarray:
    if mask.shape[0] < 3 or mask.shape[1] < 3:
        return np.zeros_like(mask)
    out = np.zeros_like(mask)
    out[1:-1, 1:-1] = (
        mask[1:-1, 1:-1]
        & mask[:-2, 1:-1]
        & mask[2:, 1:-1]
        & mask[1:-1, :-2]
        & mask[1:-1, 2:]
    )
    return out


def _merge_orphan_speckles(
    alb_rgb: np.ndarray,
    fg: np.ndarray,
    sem_1x: np.ndarray,
    keep_mask: np.ndarray,
    max_orphan_area: int = 2,
    passes: int = 2,
) -> np.ndarray:
    """
    Merge 4-connected same-RGB clusters of area <= `max_orphan_area` into the majority
    4-connected neighbor color (preferring same semantic group).
    """
    h, w = fg.shape
    out = alb_rgb.copy()

    for _ in range(passes):
        packed = (
            (out[:, :, 0].astype(np.int32) << 16)
            | (out[:, :, 1].astype(np.int32) << 8)
            | out[:, :, 2].astype(np.int32)
        )
        visited = np.zeros((h, w), dtype=np.bool_)
        if max_orphan_area == 2:
            # Exact iff filter: a 4-connected component has area <= 2 iff every pixel in it
            # has <= 1 same-color 4-neighbor and no same-color neighbor has degree >= 2.
            same_u = np.zeros((h, w), dtype=np.bool_)
            same_d = np.zeros((h, w), dtype=np.bool_)
            same_l = np.zeros((h, w), dtype=np.bool_)
            same_r = np.zeros((h, w), dtype=np.bool_)
            if h >= 2:
                eq_v = fg[:-1, :] & fg[1:, :] & (packed[:-1, :] == packed[1:, :])
                same_d[:-1, :] = eq_v
                same_u[1:, :] = eq_v
            if w >= 2:
                eq_h = fg[:, :-1] & fg[:, 1:] & (packed[:, :-1] == packed[:, 1:])
                same_r[:, :-1] = eq_h
                same_l[:, 1:] = eq_h
            deg = (
                same_u.astype(np.uint8)
                + same_d.astype(np.uint8)
                + same_l.astype(np.uint8)
                + same_r.astype(np.uint8)
            )
            has_hi_nb = np.zeros((h, w), dtype=np.bool_)
            if h >= 2:
                has_hi_nb[1:, :] |= same_u[1:, :] & (deg[:-1, :] >= 2)
                has_hi_nb[:-1, :] |= same_d[:-1, :] & (deg[1:, :] >= 2)
            if w >= 2:
                has_hi_nb[:, 1:] |= same_l[:, 1:] & (deg[:, :-1] >= 2)
                has_hi_nb[:, :-1] |= same_r[:, :-1] & (deg[:, 1:] >= 2)
            ys, xs = np.where(fg & (deg <= 1) & (~has_hi_nb))
        else:
            ys, xs = np.where(fg)
        changed = False

        for sy, sx in zip(ys.tolist(), xs.tolist()):
            if visited[sy, sx]:
                continue
            col = int(packed[sy, sx])
            visited[sy, sx] = True
            stack = [(sy, sx)]
            pts: List[Tuple[int, int]] = []
            while stack:
                cy, cx = stack.pop()
                pts.append((cy, cx))
                if cy > 0 and fg[cy - 1, cx] and not visited[cy - 1, cx] and int(packed[cy - 1, cx]) == col:
                    visited[cy - 1, cx] = True
                    stack.append((cy - 1, cx))
                if cy + 1 < h and fg[cy + 1, cx] and not visited[cy + 1, cx] and int(packed[cy + 1, cx]) == col:
                    visited[cy + 1, cx] = True
                    stack.append((cy + 1, cx))
                if cx > 0 and fg[cy, cx - 1] and not visited[cy, cx - 1] and int(packed[cy, cx - 1]) == col:
                    visited[cy, cx - 1] = True
                    stack.append((cy, cx - 1))
                if cx + 1 < w and fg[cy, cx + 1] and not visited[cy, cx + 1] and int(packed[cy, cx + 1]) == col:
                    visited[cy, cx + 1] = True
                    stack.append((cy, cx + 1))

            if len(pts) > max_orphan_area:
                continue
            if any(bool(keep_mask[py, px]) for py, px in pts):
                continue

            pts_set = set(pts)
            same_sem_counts: Dict[int, int] = {}
            any_counts: Dict[int, int] = {}
            ref_sem = int(sem_1x[pts[0][0], pts[0][1]])
            for py, px in pts:
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = py + dy, px + dx
                    if 0 <= ny < h and 0 <= nx < w and fg[ny, nx] and (ny, nx) not in pts_set:
                        ncol = int(packed[ny, nx])
                        if ncol == col:
                            continue
                        any_counts[ncol] = any_counts.get(ncol, 0) + 1
                        if int(sem_1x[ny, nx]) == ref_sem:
                            same_sem_counts[ncol] = same_sem_counts.get(ncol, 0) + 1

            pick_map = same_sem_counts if same_sem_counts else any_counts
            if not pick_map:
                continue
            best_col = max(pick_map.items(), key=lambda kv: kv[1])[0]
            br, bg, bb = (best_col >> 16) & 255, (best_col >> 8) & 255, best_col & 255
            for py, px in pts:
                out[py, px, 0] = br
                out[py, px, 1] = bg
                out[py, px, 2] = bb
            changed = True

        if not changed:
            break
    return out


def quantize_4x_cell_to_1x(
    id_depth_4x: np.ndarray,
    normal_4x: np.ndarray,
    ao_4x: np.ndarray,
    material_table: Dict[int, Dict[str, Any]],
    *,
    emi_4x: Optional[np.ndarray] = None,
    ssaa: int = 4,
    depth_crease_threshold: float = 0.045,
    orm_levels: int = 6,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Downsample & cluster-quantize 4x Cycles passes `(H*ssaa, W*ssaa, 4)` uint8 into
    crisp 1x `(H, W, 4)` uint8 `(albedo, normal, emission, orm)`.

    `id_depth_4x` channel encoding (Linear Raw):
      - R: `mat_id * 4` (decoded via `round(R / 4.0)`)
      - G: `semantic_group_id * 8` (decoded via `round(G / 8.0)`)
      - B: orthographic camera depth in `[0..255]` (`0` = nearest to camera, `255` = farthest)
      - A: alpha (`>= 128` = foreground)
    """
    h4, w4, _ = id_depth_4x.shape
    h = h4 // ssaa
    w = w4 // ssaa
    sub_n = ssaa * ssaa

    # Decode 4x buffers into (H, W, sub_n) blocks
    a4 = (id_depth_4x[:, :, 3] >= 128).reshape(h, ssaa, w, ssaa).transpose(0, 2, 1, 3).reshape(h, w, sub_n)
    mat4 = np.rint(id_depth_4x[:, :, 0].astype(np.float32) / 4.0).astype(np.int32)
    mat4 = mat4.reshape(h, ssaa, w, ssaa).transpose(0, 2, 1, 3).reshape(h, w, sub_n)
    mat4 = np.where(a4, mat4, 0)

    dep4 = (id_depth_4x[:, :, 2].astype(np.float32) / 255.0).reshape(h, ssaa, w, ssaa).transpose(0, 2, 1, 3).reshape(h, w, sub_n)
    ao4 = (ao_4x[:, :, 0].astype(np.float32) / 255.0).reshape(h, ssaa, w, ssaa).transpose(0, 2, 1, 3).reshape(h, w, sub_n)
    nrm4 = (normal_4x[:, :, :3].astype(np.float32) / 255.0 * 2.0 - 1.0).reshape(h, ssaa, w, ssaa, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, sub_n, 3)

    # Pre-build fast lookup arrays indexed by mat_id
    max_mid = max([0] + list(material_table.keys()))
    n_lut = max_mid + 2
    sem_lut = np.zeros(n_lut, dtype=np.int32)
    thin_lut = np.zeros(n_lut, dtype=np.bool_)
    priority_lut = np.zeros(n_lut, dtype=np.int32)
    protect_outline_lut = np.zeros(n_lut, dtype=np.bool_)
    keep_micro_lut = np.zeros(n_lut, dtype=np.bool_)
    rough_lut = np.full(n_lut, 178, dtype=np.uint8)
    porosity_lut = np.full(n_lut, 180, dtype=np.uint8)
    tint_lut = np.full(n_lut, 255, dtype=np.uint8)
    ramp_len_lut = np.ones(n_lut, dtype=np.int32)
    ramp_lut = np.zeros((n_lut, 3, 3), dtype=np.uint8)
    contour_lut = np.zeros((n_lut, 3), dtype=np.uint8)

    def _q_orm(v01: float, is_rough: bool = False) -> int:
        v = max(0, min(255, int(round(v01 * 255.0))))
        if is_rough and 0 < v <= 30:
            return 16
        step = 255.0 / float(max(1, orm_levels - 1))
        q = int(round(round(v / step) * step))
        if is_rough and v > 0 and q < 16:
            return 16
        return max(0, min(255, q))

    for mid, mcfg in material_table.items():
        if mid <= 0 or mid >= n_lut:
            continue
        sem_lut[mid] = int(mcfg.get("semantic_group_id", mid))
        thin_lut[mid] = bool(mcfg.get("thin_feature", False))
        priority_lut[mid] = int(mcfg.get("priority", 0))
        protect_outline_lut[mid] = bool(mcfg.get("protect_outline", False))
        keep_micro_lut[mid] = bool(mcfg.get("keep_micro_detail", False))
        rough_lut[mid] = _q_orm(float(mcfg.get("roughness", 0.68)), is_rough=True)
        por = float(mcfg.get("porosity") if mcfg.get("porosity") is not None else mcfg.get("metallic", 0.0))
        porosity_lut[mid] = _q_orm(por, is_rough=False)
        tint_lut[mid] = 255 if float(mcfg.get("tint_mask", 1.0)) >= 0.5 else 0

        raw_ramp = mcfg.get("ramp")
        if isinstance(raw_ramp, (list, tuple)) and len(raw_ramp) >= 1:
            rgbs = [hex_to_rgb_u8(c) if isinstance(c, str) else tuple(int(v) for v in c[:3]) for c in raw_ramp[:3]]
        else:
            base = hex_to_rgb_u8(str(mcfg.get("color", "#607080")))
            rgbs = [base]
        ramp_len_lut[mid] = len(rgbs)
        for ri, col in enumerate(rgbs):
            ramp_lut[mid, ri] = col
        for ri in range(len(rgbs), 3):
            ramp_lut[mid, ri] = rgbs[-1]

        if mcfg.get("contour_color"):
            cc = mcfg["contour_color"]
            contour_lut[mid] = hex_to_rgb_u8(cc) if isinstance(cc, str) else tuple(int(v) for v in cc[:3])
        else:
            contour_lut[mid] = ramp_lut[mid, 0]

    # Step 1 & 2: Coverage & mode-pooled mat_id per 1x pixel (vectorized NumPy + SSAA-proportional priority)
    cov = np.sum(a4, axis=-1)  # (H, W)
    # Check thin-feature subpixels so delicate nose tip / blade survives at >= 5/16 coverage
    clamped_mat4 = np.clip(mat4, 0, n_lut - 1)
    thin_cov = np.sum(thin_lut[clamped_mat4], axis=-1)
    valid_sub = clamped_mat4 > 0
    valid_cnt = np.sum(valid_sub, axis=-1)
    fg = ((cov >= max(1, sub_n // 2)) | (thin_cov >= max(1, (sub_n * 5) // 16))) & (valid_cnt > 0)

    mat_1x = np.zeros((h, w), dtype=np.int32)
    sem_1x = np.zeros((h, w), dtype=np.int32)
    dep_1x = np.ones((h, w), dtype=np.float32)
    ao_1x = np.ones((h, w), dtype=np.float32)
    nrm_1x = np.zeros((h, w, 3), dtype=np.float32)
    nrm_1x[:, :, 2] = 1.0

    # Priority threshold and bonus scale proportionally with SSAA subpixel count (sub_n = ssaa*ssaa)
    min_prio_cov = max(1, sub_n // 4)
    prio_weight = float(4.5 * (float(sub_n) / 16.0))

    has_fg = bool(np.any(fg))
    if has_fg:
        m_fg = clamped_mat4[fg]  # (N_fg, sub_n)
        n_fg = m_fg.shape[0]
        active_mids = np.unique(m_fg)
        active_mids = active_mids[active_mids > 0]

        best_score = np.full(n_fg, -1.0, dtype=np.float32)
        best_mid = np.zeros(n_fg, dtype=np.int32)
        for mid_val in active_mids.tolist():
            cnt = np.sum(m_fg == mid_val, axis=-1)
            prio = int(priority_lut[mid_val])
            if prio != 0:
                score = cnt.astype(np.float32) + np.where(
                    cnt >= min_prio_cov, float(prio) * prio_weight, 0.0
                ).astype(np.float32)
            else:
                score = cnt.astype(np.float32)
            better = (cnt > 0) & (score > best_score)
            best_score = np.where(better, score, best_score)
            best_mid = np.where(better, mid_val, best_mid)

        mat_1x[fg] = best_mid
        sem_1x[fg] = sem_lut[best_mid]

        # Depth averaged over winning material subpixels (clean surface depth!)
        m_match = m_fg == best_mid[:, None]
        m_match_cnt = np.maximum(1, np.sum(m_match, axis=-1)).astype(np.float32)
        dep_fg = dep4[fg]
        dep_1x[fg] = np.sum(np.where(m_match, dep_fg, 0.0), axis=-1) / m_match_cnt

        # AO & normal area-averaged over all fg subpixels in block for smooth cylindrical shading
        v_fg = valid_sub[fg]
        v_cnt_f = np.maximum(1, np.sum(v_fg, axis=-1)).astype(np.float32)
        ao_fg = ao4[fg]
        ao_1x[fg] = np.sum(np.where(v_fg, ao_fg, 0.0), axis=-1) / v_cnt_f

        nrm_fg = nrm4[fg]
        nv = np.sum(np.where(v_fg[:, :, None], nrm_fg, 0.0), axis=1) / v_cnt_f[:, None]
        nv[:, 2] = np.maximum(0.18, nv[:, 2])
        nlen = np.linalg.norm(nv, axis=-1, keepdims=True) + 1e-8
        nrm_1x[fg] = nv / nlen

    # Step 4: Declarative Material Ramp Quantization (2-3 tones per material)
    alb_rgb = np.zeros((h, w, 3), dtype=np.uint8)
    if has_fg:
        fg_mid = mat_1x[fg]
        fg_rlen = ramp_len_lut[fg_mid]
        fg_ny = nrm_1x[fg, 1]
        fg_nz = nrm_1x[fg, 2]
        fg_ao = ao_1x[fg]
        # Subtle form-driven cluster tone score (0..1)
        tone = 0.48 * (fg_ny * 0.55 + fg_nz * 0.45 + 0.35) + 0.52 * fg_ao
        idx = np.zeros(fg_mid.shape, dtype=np.int32)
        m2 = fg_rlen == 2
        idx = np.where(m2 & (tone >= 0.50), 1, idx)
        m3 = fg_rlen >= 3
        idx = np.where(m3 & (tone >= 0.48) & (tone <= 0.77), 1, idx)
        idx = np.where(m3 & (tone > 0.77), 2, idx)
        alb_rgb[fg] = ramp_lut[fg_mid, idx]

    # Step 5: Selective 1px interior depth/overlap creases across distinct semantic groups
    # Uses the occluded pixel's own `ramp[0]` (zero new dark colors, never `* 0.2` black!)
    crease_eligible = fg & (~protect_outline_lut[mat_1x]) & (~keep_micro_lut[mat_1x])
    crease_mask = np.zeros((h, w), dtype=np.bool_)
    if h >= 2:
        crease_mask[1:, :] |= (
            crease_eligible[1:, :]
            & fg[:-1, :]
            & (sem_1x[:-1, :] != sem_1x[1:, :])
            & ((dep_1x[1:, :] - dep_1x[:-1, :]) > depth_crease_threshold)
        )
        crease_mask[:-1, :] |= (
            crease_eligible[:-1, :]
            & fg[1:, :]
            & (sem_1x[1:, :] != sem_1x[:-1, :])
            & ((dep_1x[:-1, :] - dep_1x[1:, :]) > depth_crease_threshold)
        )
    if w >= 2:
        crease_mask[:, 1:] |= (
            crease_eligible[:, 1:]
            & fg[:, :-1]
            & (sem_1x[:, :-1] != sem_1x[:, 1:])
            & ((dep_1x[:, 1:] - dep_1x[:, :-1]) > depth_crease_threshold)
        )
        crease_mask[:, :-1] |= (
            crease_eligible[:, :-1]
            & fg[:, 1:]
            & (sem_1x[:, 1:] != sem_1x[:, :-1])
            & ((dep_1x[:, :-1] - dep_1x[:, 1:]) > depth_crease_threshold)
        )
    if np.any(crease_mask):
        alb_rgb[crease_mask] = ramp_lut[mat_1x[crease_mask], 0]

    # Step 6: 1px INWARD Selective Outline (`inward_selout`) — never expands outside `fg`!
    eroded = _erode4(fg)
    perim = fg & (~eroded) & (~protect_outline_lut[mat_1x]) & (~keep_micro_lut[mat_1x])
    if np.any(perim):
        p_mid = mat_1x[perim]
        p_nx = nrm_1x[perim, 0]
        p_ny = nrm_1x[perim, 1]
        p_rlen = ramp_len_lut[p_mid]
        p_is_metal = porosity_lut[p_mid] <= 36
        # Glossy/metallic limbs preserve gleaming ramp on front/top and only contour rear-underside;
        # matte surfaces keep upward/front-lit edges readable and contour rear/underside edges.
        p_use_contour = np.where(
            p_is_metal,
            (p_ny < -0.20) | (p_nx < -0.25),
            ~((p_ny > 0.18) | (p_nx > 0.24)),
        )
        lit_idx = np.where(p_rlen >= 2, 1, 0)
        alb_rgb[perim] = np.where(
            p_use_contour[:, None],
            contour_lut[p_mid],
            ramp_lut[p_mid, lit_idx],
        )

    # Step 7: Merge <= 2px orphan speckles into majority same-semantic-group neighbor
    keep_mask = np.zeros((h, w), dtype=np.bool_)
    keep_mask[fg] = keep_micro_lut[mat_1x[fg]]
    alb_rgb = _merge_orphan_speckles(alb_rgb, fg, sem_1x, keep_mask, max_orphan_area=2, passes=2)

    # Assemble 1x RGBA Albedo, Normal, ORM, and Emission
    alb_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    alb_rgba[fg, :3] = alb_rgb[fg]
    alb_rgba[fg, 3] = 255

    nrm_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    nrm_u8 = np.clip(np.rint((nrm_1x * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    nrm_rgba[fg, :3] = nrm_u8[fg]
    nrm_rgba[fg, 3] = 255

    orm_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    ao_q = np.clip(np.rint(ao_1x * float(max(1, orm_levels - 1))) / float(max(1, orm_levels - 1)) * 255.0, 0, 255).astype(np.uint8)
    orm_rgba[fg, 0] = ao_q[fg]
    orm_rgba[fg, 1] = rough_lut[mat_1x[fg]]
    orm_rgba[fg, 2] = porosity_lut[mat_1x[fg]]
    orm_rgba[fg, 3] = tint_lut[mat_1x[fg]]

    emi_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    if emi_4x is not None:
        e_rgb4 = emi_4x[:, :, :3].reshape(h, ssaa, w, ssaa, 3).transpose(0, 2, 1, 3, 4).reshape(h, w, sub_n, 3)
        e_a4 = (emi_4x[:, :, 3] >= 128).reshape(h, ssaa, w, ssaa).transpose(0, 2, 1, 3).reshape(h, w, sub_n)
        e_bright = e_a4 & (np.max(e_rgb4, axis=-1) > 16)
        e_cov = np.sum(e_bright, axis=-1)
        e_fg = e_cov >= max(1, (sub_n * 5) // 16)
        if np.any(e_fg):
            eb = e_bright[e_fg]
            ec = e_rgb4[e_fg].astype(np.float32)
            cnt = np.maximum(1, np.sum(eb, axis=-1)).astype(np.float32)[:, None]
            col = np.clip(np.rint(np.sum(np.where(eb[:, :, None], ec, 0.0), axis=1) / cnt), 0, 255).astype(np.uint8)
            emi_rgba[e_fg, :3] = col
            emi_rgba[e_fg, 3] = 255
    else:
        # Synthesize exact occluded emission directly from 4x `mat_id` subpixel buffer (zero extra Cycles pass!)
        emi_lut = np.zeros((n_lut, 3), dtype=np.uint8)
        has_emi_lut = np.zeros(n_lut, dtype=np.bool_)
        for mid, mcfg in material_table.items():
            if 0 < mid < n_lut and mcfg.get("emission_color"):
                ec = mcfg["emission_color"]
                emi_lut[mid] = hex_to_rgb_u8(ec) if isinstance(ec, str) else tuple(int(v) for v in ec[:3])
                has_emi_lut[mid] = True
        if np.any(has_emi_lut):
            e_sub = has_emi_lut[clamped_mat4]
            e_cov = np.sum(e_sub, axis=-1)
            e_fg = e_cov >= max(1, (sub_n * 5) // 16)
            if np.any(e_fg):
                es = e_sub[e_fg]
                e_cols = emi_lut[clamped_mat4[e_fg]].astype(np.float32)
                cnt = np.maximum(1, np.sum(es, axis=-1)).astype(np.float32)[:, None]
                col = np.clip(np.rint(np.sum(np.where(es[:, :, None], e_cols, 0.0), axis=1) / cnt), 0, 255).astype(np.uint8)
                emi_rgba[e_fg, :3] = col
                emi_rgba[e_fg, 3] = 255

    return alb_rgba, nrm_rgba, emi_rgba, orm_rgba

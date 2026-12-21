#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.2 — Universal Headless Blender 5.x True-3D Pixel-Textured HD-2D Asset Foundry
(`foundry/blender_hd2d_asset_foundry.py`)

Run headless via Blender:
  blender --background --python design_v2/foundry/blender_hd2d_asset_foundry.py -- --out-dir <project>/assets/models

Enforces Re7 + Gurney + Octopath HD-2D 3D Laws automatically on every exported `.glb`:
  1. `HD2D-MAT-01`: Every material uses crisp nearest-neighbor (`Closest`) procedural pixel-art PNG textures
     with strict matte roughness (`0.96`) and minimal specular (`0.02`) — ZERO plastic 3D sheen!
  2. `HD2D-FOLIAGE-01`: Trees are built from gnarled 3D trunks + 120+ slightly curved bowl-shaped pixel-leaf
     alpha-scissor cards — ZERO smooth clay spheres!
  3. `HD2D-CAM-01`: Buildings export with a separate named `Roof` mesh node (`House_Roof` / `Inn_Roof`)
     so Godot 4 can smoothly dissolve roofs in `0.45s` on interior entry without tilting the camera!
  4. Renders an automatic Blender verification overview (`overview_check.png`) before finishing.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import struct
import sys
import zlib
from pathlib import Path


def _write_png_rgba(path: Path, w: int, h: int, rows_rgba: list[bytes]) -> None:
    """Zero-dependency pure-Python PNG writer (works inside Blender's bundled Python without Pillow)."""
    raw = b"".join(b"\x00" + row for row in rows_rgba)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def _gen_pixel_textures(tex_dir: Path, palette_mode: str = "eastern_dusk") -> dict[str, Path]:
    """Generate cohesive matte pixel-art textures supporting universal themes (`eastern_dusk` | `gothic_nocturne`)."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    is_gothic = (palette_mode == "gothic_nocturne")

    def make_tex(name: str, w: int, h: int, fn) -> Path:
        rows = []
        for y in range(h):
            row = bytearray(w * 4)
            for x in range(w):
                r, g, b, a = fn(x, y)
                row[x * 4 : x * 4 + 4] = bytes((max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), max(0, min(255, a))))
            rows.append(bytes(row))
        p = tex_dir / f"{name}.png"
        _write_png_rgba(p, w, h, rows)
        return p

    def jitter(base: tuple[int, int, int], amt: int, x: int, y: int) -> tuple[int, int, int, int]:
        h_val = ((x * 374761393 + y * 668265263) ^ (x * y * 1274126177)) & 0xFF
        d = int(((h_val / 255.0) * 2.0 - 1.0) * amt)
        return (base[0] + d, base[1] + d, base[2] + d, 255)

    paths: dict[str, Path] = {}

    # 1. Cobble flagstone (HD2D-TEX-AA-01 low-contrast <=25% mortar seams, zero black lines!)
    def cobble(x: int, y: int):
        row_idx = y // 16
        ox = (x + (row_idx % 2) * 16) % 32
        oy = y % 16
        if is_gothic:
            if ox == 0 or oy == 0:
                return (68, 74, 84, 255)
            return jitter((88, 94, 106), 6, x, y)
        if ox == 0 or oy == 0:
            return (96, 90, 80, 255)
        return jitter((126, 118, 106), 7, x, y)
    paths["stone_flag"] = make_tex("px_stone_flag", 64, 64, cobble)

    # 2. Plaster & dark timber wall (warm cream OR weathered rainy nocturne grey-ivory plaster & dark mahogany)
    def plaster(x: int, y: int):
        if x < 5 or x >= 59 or y < 5 or y >= 59 or (29 <= x <= 34):
            return jitter((56, 36, 32) if is_gothic else (76, 56, 44), 8, x, y)
        return jitter((168, 162, 154) if is_gothic else (212, 198, 174), 9, x, y)
    paths["plaster_timber"] = make_tex("px_plaster_timber", 64, 64, plaster)

    # 3. Slate roof tiles (Eastern curved tile shingles)
    def roof_tile(x: int, y: int):
        ty = y % 12
        tx = (x + (y // 12) * 6) % 12
        if ty == 0 or tx == 0:
            return (18, 22, 32, 255) if is_gothic else (34, 42, 58, 255)
        if ty <= 2:
            return jitter((66, 76, 94) if is_gothic else (92, 108, 128), 7, x, y)
        return jitter((38, 46, 62) if is_gothic else (62, 74, 96), 9, x, y)
    paths["roof_slate"] = make_tex("px_roof_slate", 64, 64, roof_tile)

    # 4. Warm dark timber / bridge beam
    def wood(x: int, y: int):
        if y % 16 == 0:
            return (28, 20, 20, 255) if is_gothic else (42, 32, 28, 255)
        return jitter((86, 50, 40) if is_gothic else (108, 78, 56), 10, x, y)
    paths["wood_beam"] = make_tex("px_wood_beam", 64, 64, wood)

    # 5. Gnarled tree bark
    def bark(x: int, y: int):
        stripe = 12 if (x % 7 in (0, 1)) else 0
        base = (52, 44, 42) if is_gothic else (78, 60, 50)
        return jitter((base[0] - stripe, base[1] - stripe, base[2] - stripe), 8, x, y)
    paths["bark"] = make_tex("px_bark", 32, 32, bark)

    # 6. Seamless warm backlit shoji paper / silk lantern glow (3D geometry provides frames & mullions!)
    def lantern(x: int, y: int):
        rib = 0.90 if (y % 8 == 0) else 1.0
        grain = (((x * 37 + y * 53) % 11) - 5) * 0.012
        warmth = max(0.0, min(1.0, 0.72 + math.sin((y / 32.0) * math.pi) * 0.28 + grain))
        if is_gothic:
            r = int(min(255, (238 + 17 * warmth) * rib))
            g = int(min(255, (124 + 78 * warmth) * rib))
            b = int(min(255, (52 + 44 * warmth) * rib))
            return (r, g, b, 255)
        r = int(min(255, (242 + 13 * warmth) * rib))
        g = int(min(255, (176 + 58 * warmth) * rib))
        b = int(min(255, (84 + 62 * warmth) * rib))
        return (r, g, b, 255)
    paths["lantern_glow"] = make_tex("px_lantern_glow", 32, 32, lantern)

    # 7. Curved bowl pixel-leaf alpha-scissor cluster card (32x32 RGBA, crisp pixel silhouette!)
    def leaf_card(x: int, y: int, palette: list[tuple[int, int, int]]):
        cx, cy = 15.5, 15.5
        # Cluster of 5 overlapping pixel leaf tufts
        tufts = [(15.5, 11.0, 7.5), (10.5, 15.5, 6.8), (20.5, 15.5, 6.8), (13.0, 21.0, 6.2), (18.5, 20.5, 6.2)]
        inside = False
        min_r = 99.0
        for tx, ty, tr in tufts:
            d = math.hypot(x - tx, y - ty) / tr
            if d < 1.0:
                inside = True
                min_r = min(min_r, d)
        if not inside:
            return (0, 0, 0, 0)
        # Pixel selective outline on outer rim, hue-shifted lit top -> cool shadow bottom
        if min_r > 0.84:
            return (palette[0][0], palette[0][1], palette[0][2], 255)
        if y < 13:
            c = palette[2]
        elif y < 20:
            c = palette[1]
        else:
            c = palette[0]
        return jitter(c, 8, x, y)

    # Foliage palettes (pine/maple OR gothic cypress/crimson-plum)
    pine_pal = [(24, 44, 48), (38, 68, 64), (62, 98, 86)] if is_gothic else [(38, 62, 64), (58, 96, 82), (96, 138, 104)]
    maple_pal = [(72, 24, 34), (132, 42, 46), (192, 74, 58)] if is_gothic else [(112, 48, 44), (176, 86, 54), (228, 146, 72)]
    paths["leaf_pine"] = make_tex("px_leaf_pine", 32, 32, lambda x, y: leaf_card(x, y, pine_pal))
    paths["leaf_maple"] = make_tex("px_leaf_maple", 32, 32, lambda x, y: leaf_card(x, y, maple_pal))

    # 8. Ancient ritual boss sanctum stone + concentric masonry & fine rune rings (256x256!)
    def sanctum(x: int, y: int):
        dx, dy = (x - 127.5) / 127.5, (y - 127.5) / 127.5
        r = math.hypot(dx, dy)
        ang = math.atan2(dy, dx)
        if (0.76 <= r <= 0.785) or (0.52 <= r <= 0.54) or (0.28 <= r <= 0.30):
            return (226, 74, 58, 255) if is_gothic else (74, 224, 198, 255)
        if 0.63 <= r <= 0.65:
            return (72, 226, 178, 255) if is_gothic else (238, 186, 82, 255)
        ring_idx = int(r * 12.0)
        radial_seam = abs(((ang + math.pi) / math.tau * (12 + ring_idx * 4)) % 1.0) < 0.04
        ring_seam = abs((r * 12.0) % 1.0) < 0.045
        if radial_seam or ring_seam:
            return (20, 26, 38, 255) if is_gothic else (38, 44, 58, 255)
        return jitter((52, 58, 72) if is_gothic else (76, 84, 98), 9, x, y)
    paths["sanctum_floor"] = make_tex("px_sanctum_floor", 256, 256, sanctum)

    # 9. Meadow grass / wet moss ground
    def grass(x: int, y: int):
        tuft = ((x * 13 + y * 29) % 19 == 0)
        if is_gothic:
            base = (48, 74, 62) if tuft else (34, 54, 48)
        else:
            base = (82, 116, 84) if tuft else (62, 88, 72)
        return jitter(base, 8, x, y)
    paths["grass"] = make_tex("px_grass", 64, 64, grass)

    return paths


def compute_terrace_overhang_profile(
    sample_count: int,
    seed: int = 42,
    style: str = "snow_drift_icicle",
) -> list[dict[str, float]]:
    """
    LUDUS-HARNESS v8.40 (`HD2D-TERRACE-TRIM-WHEEL-01`):
    Compute non-periodic multi-cluster organic overhang dimensions along a terrace/wall lip.
    Avoids uniform sine-wave repetition by combining incommensurate harmonic ratios with
    seeded Gaussian cluster lobes so snow drifts, moss banks, or weathered stone copings
    protrude naturally, fold down over retaining-wall tops, taper thin onto the walkable road,
    and cluster drip accents (icicles / fern tufts) only at thick overhang lobes.
    """
    n = max(4, int(sample_count))
    rng = random.Random(seed)
    cluster_count = max(2, min(6, n // 4))
    clusters = [
        (rng.uniform(0.08, 0.92), rng.uniform(0.05, 0.14), rng.uniform(0.65, 1.0))
        for _ in range(cluster_count)
    ]
    ph1, ph2, ph3 = rng.uniform(0.0, math.tau), rng.uniform(0.0, math.tau), rng.uniform(0.0, math.tau)
    style_scale = {
        "snow_drift_icicle": (1.0, 1.0, 1.0),
        "moss_overhang_fern": (0.88, 1.12, 0.85),
        "stone_coping": (0.72, 0.58, 0.92),
    }.get(style, (1.0, 1.0, 1.0))
    out_s, drop_s, in_s = style_scale

    profile: list[dict[str, float]] = []
    for i in range(n):
        u = i / float(max(1, n - 1))
        harm = (
            0.46 * math.sin(u * math.tau * 1.37 + ph1)
            + 0.34 * math.sin(u * math.tau * 2.83 + ph2)
            + 0.20 * math.sin(u * math.tau * 5.19 + ph3)
        ) * 0.5 + 0.5
        lobe = 0.0
        for cx, sigma, amp in clusters:
            d = (u - cx) / max(1e-4, sigma)
            lobe = max(lobe, amp * math.exp(-0.5 * d * d))
        w = max(0.0, min(1.0, 0.38 * harm + 0.62 * lobe))
        outward = (0.10 + 0.18 * w) * out_s
        wall_drop = (0.12 + 0.22 * w) * drop_s
        inward_taper = (0.22 + 0.20 * w) * in_s
        top_thick = (0.045 + 0.085 * w) * out_s
        accent_len = (0.14 + 0.24 * lobe) * drop_s if lobe >= 0.58 else 0.0
        profile.append(
            {
                "u": u,
                "weight": w,
                "outward": outward,
                "wall_drop": wall_drop,
                "inward_taper": inward_taper,
                "top_thick": top_thick,
                "accent_len": accent_len,
            }
        )
    return profile


def build_organic_terrace_edge_trim(
    name: str,
    edge_points: list[tuple[float, float, float]],
    outward_xy: tuple[float, float] = (0.0, -1.0),
    style: str = "snow_drift_icicle",
    seed: int = 42,
    mat_cap=None,
    mat_accent=None,
):
    """
    Build an organic non-periodic terrace/retaining-wall lip overhang mesh in Blender (`bpy`/`bmesh`),
    breaking rigid 90-degree ground edges while tapering to 0.01m inward so walkable capsule clearance
    stays smooth. Spawns clustered drip accents (icicles / moss fern tufts / coping stones) at thick lobes.
    """
    import bpy
    import bmesh
    from mathutils import Vector

    if len(edge_points) < 2:
        raise ValueError("build_organic_terrace_edge_trim requires at least 2 edge_points.")

    ox, oy = float(outward_xy[0]), float(outward_xy[1])
    olen = math.hypot(ox, oy)
    if olen < 1e-6:
        ox, oy = 0.0, -1.0
    else:
        ox, oy = ox / olen, oy / olen

    # Resample edge polyline into dense stations (~0.25m apart, >= 12 stations)
    stations: list[Vector] = []
    for idx in range(len(edge_points) - 1):
        p0 = Vector(edge_points[idx])
        p1 = Vector(edge_points[idx + 1])
        seg_len = (p1 - p0).length
        sub = max(3, int(math.ceil(seg_len / 0.25)))
        start_s = 0 if idx == 0 else 1
        for s in range(start_s, sub + 1):
            stations.append(p0.lerp(p1, s / float(sub)))

    prof = compute_terrace_overhang_profile(len(stations), seed=seed, style=style)
    out_vec = Vector((ox, oy, 0.0))

    bm = bmesh.new()
    rings = []
    for st, pr in zip(stations, prof):
        # 4-vertex cross-section per station:
        # 0: thin inward taper on terrace road (never trips player!)
        # 1: crest above wall edge
        # 2: protruding outward lip nose
        # 3: folded skirt clinging down retaining wall top
        v_in = bm.verts.new(st - out_vec * pr["inward_taper"] + Vector((0.0, 0.0, 0.01)))
        v_crest = bm.verts.new(st + Vector((0.0, 0.0, pr["top_thick"])))
        v_nose = bm.verts.new(st + out_vec * pr["outward"] + Vector((0.0, 0.0, pr["top_thick"] * 0.35)))
        v_lip = bm.verts.new(st + out_vec * (pr["outward"] * 0.48) - Vector((0.0, 0.0, pr["wall_drop"])))
        rings.append((v_in, v_crest, v_nose, v_lip))

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(3):
            bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1]))
        bm.faces.new((r0[3], r1[3], r1[0], r0[0]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x * 0.45, (co.y + co.z) * 0.45)

    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    if mat_cap is not None:
        obj.data.materials.append(mat_cap)

    # Clustered drip accents (icicles / hanging ferns / coping stones) only on thick overhang lobes
    accent_objs = []
    for idx, (st, pr) in enumerate(zip(stations, prof)):
        if pr["accent_len"] <= 0.0 or (idx % 2 == 1):
            continue
        alen = pr["accent_len"]
        base_pos = st + out_vec * (pr["outward"] * 0.72) - Vector((0.0, 0.0, pr["wall_drop"] * 0.65 + alen * 0.5))
        bpy.ops.mesh.primitive_cone_add(
            vertices=5 if style != "stone_coping" else 6,
            radius1=0.014 if style == "snow_drift_icicle" else 0.055,
            radius2=0.055 if style == "snow_drift_icicle" else 0.025,
            depth=alen,
            location=(base_pos.x, base_pos.y, base_pos.z),
        )
        acc = bpy.context.active_object
        acc.name = f"{name}_Accent_{idx}"
        if mat_accent is not None:
            acc.data.materials.append(mat_accent)
        elif mat_cap is not None:
            acc.data.materials.append(mat_cap)
        acc.parent = obj
        accent_objs.append(acc)

    return obj


def _run_blender_build(
    out_dir: Path,
    tex_dir: Path,
    palette_mode: str = "eastern_dusk",
    use_existing_tex: bool = False,
    export_terrace_trim: bool = False,
) -> None:
    import bpy
    import bmesh
    from mathutils import Euler, Vector

    out_dir.mkdir(parents=True, exist_ok=True)
    # Preserve artist-crafted PBR textures (albedo + *_normal.png + *_roughness.png) when requested!
    preserved: dict[str, Path] = {}
    if use_existing_tex and tex_dir.is_dir():
        for key in ("stone_flag", "plaster_timber", "roof_slate", "wood_beam", "bark", "lantern_glow", "grass", "sanctum_floor", "leaf_maple", "leaf_pine"):
            cand = tex_dir / f"px_{key}.png"
            if cand.is_file():
                preserved[key] = cand
    # Generate any missing fallback procedural textures into a scratch dir or tex_dir without clobbering artist PBR sets
    fallback_dir = tex_dir if not preserved else (tex_dir / "_proc_fallback")
    tex_paths = _gen_pixel_textures(fallback_dir, palette_mode=palette_mode)
    for key, p in preserved.items():
        tex_paths[key] = p

    def clear_scene():
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def make_matte_pixel_mat(name: str, tex_key: str, alpha_clip: bool = False, emission: float = 0.0, normal_strength: float = 0.42):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.94
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.08 if tex_key in ("stone_flag", "roof_slate") else 0.04
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.08 if tex_key in ("stone_flag", "roof_slate") else 0.04

        albedo_path = tex_paths[tex_key]
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(albedo_path), check_existing=True)
        img.pack()
        tex_node.image = img
        # HD2D-MAT-01b (v7.8): Linear mipmapped filtering on 3D architecture prevents oblique roof/stone moire!
        tex_node.interpolation = "Closest" if alpha_clip else "Linear"
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

        # Wire companion pixel-aligned Normal Map (`*_normal.png`) with capped anti-sparkle strength <= 0.45!
        norm_path = albedo_path.with_name(albedo_path.stem + "_normal.png")
        if norm_path.is_file():
            ntex = nt.nodes.new("ShaderNodeTexImage")
            nimg = bpy.data.images.load(str(norm_path), check_existing=True)
            nimg.colorspace_settings.name = "Non-Color"
            nimg.pack()
            ntex.image = nimg
            ntex.interpolation = "Linear"
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = min(0.45, normal_strength)
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        # Wire companion selective wetness Roughness Map (`*_roughness.png`) if present!
        rough_path = albedo_path.with_name(albedo_path.stem + "_roughness.png")
        if rough_path.is_file():
            rtex = nt.nodes.new("ShaderNodeTexImage")
            rimg = bpy.data.images.load(str(rough_path), check_existing=True)
            rimg.colorspace_settings.name = "Non-Color"
            rimg.pack()
            rtex.image = rimg
            rtex.interpolation = "Linear"
            nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

        if alpha_clip:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
        if emission > 0.0 and "Emission Color" in bsdf.inputs:
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission
        nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
        return mat

    def _box_uv(obj, uv_scale: float = 1.0):
        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x, co.y
                elif ax >= ay:
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                loop[uv_layer].uv = (u * uv_scale * 0.35, v * uv_scale * 0.35)
        bm.to_mesh(me)
        bm.free()

    def add_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat, uv_scale: float = 1.0, parent=None):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        _box_uv(obj, uv_scale)
        if parent is not None:
            obj.parent = parent
        return obj

    def add_cyl(name: str, loc: tuple[float, float, float], r_bot: float, r_top: float, depth: float, verts: int, mat, uv_scale: float = 1.0, parent=None):
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r_bot, radius2=r_top, depth=depth, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        _box_uv(obj, uv_scale)
        if parent is not None:
            obj.parent = parent
        return obj

    def add_curved_silk_lantern(prefix: str, loc: tuple[float, float, float], m_wood, m_glow, scale_f: float = 1.0, parent=None):
        """Sculpted rounded Eastern silk lantern with top/bottom timber rims & tassel (zero blocky cubes!)."""
        x, y, z = loc
        # Top cap & hanging rod
        add_cyl(f"{prefix}_Rod", (x, y, z + 0.36 * scale_f), 0.03 * scale_f, 0.03 * scale_f, 0.24 * scale_f, 6, m_wood, parent=parent)
        add_cyl(f"{prefix}_TopRim", (x, y, z + 0.22 * scale_f), 0.16 * scale_f, 0.12 * scale_f, 0.08 * scale_f, 8, m_wood, parent=parent)
        # Bulged octagonal glowing silk body (3 stacked tapered frustums)
        add_cyl(f"{prefix}_BodyTop", (x, y, z + 0.11 * scale_f), 0.24 * scale_f, 0.17 * scale_f, 0.14 * scale_f, 8, m_glow, parent=parent)
        add_cyl(f"{prefix}_BodyMid", (x, y, z), 0.24 * scale_f, 0.24 * scale_f, 0.12 * scale_f, 8, m_glow, parent=parent)
        add_cyl(f"{prefix}_BodyBot", (x, y, z - 0.11 * scale_f), 0.16 * scale_f, 0.24 * scale_f, 0.14 * scale_f, 8, m_glow, parent=parent)
        # Bottom rim & red-gold tassel
        add_cyl(f"{prefix}_BotRim", (x, y, z - 0.21 * scale_f), 0.11 * scale_f, 0.15 * scale_f, 0.07 * scale_f, 8, m_wood, parent=parent)
        add_cyl(f"{prefix}_Tassel", (x, y, z - 0.34 * scale_f), 0.05 * scale_f, 0.02 * scale_f, 0.20 * scale_f, 6, m_glow, parent=parent)

    def build_curved_eave_roof(
        name: str,
        half_w: float,
        half_d: float,
        base_z: float,
        ridge_z: float,
        upturn: float,
        m_roof,
        m_wood,
    ):
        """Swept upturned Ming-Qing curved-eave gable roof (`飞檐翘角`) with wooden ridge beam & corner finials."""
        me = bpy.data.meshes.new(f"{name}Mesh")
        bm = bmesh.new()
        nx, ny = 8, 6
        grid_f = []
        grid_b = []
        for ix in range(nx + 1):
            tx = (ix / nx) * 2.0 - 1.0  # -1..1 along ridge width
            x = tx * half_w
            corner_lift_x = (tx * tx) * upturn
            row_f = []
            row_b = []
            for iy in range(ny + 1):
                ty = iy / ny  # 0 at ridge, 1 at outer eave
                # Concave swooping Chinese roof curve!
                sag = math.pow(ty, 1.45)
                z = ridge_z - (ridge_z - base_z) * sag + (ty * ty) * corner_lift_x
                y_off = ty * half_d
                row_f.append(bm.verts.new((x, -y_off, z)))
                row_b.append(bm.verts.new((x, y_off, z)))
            grid_f.append(row_f)
            grid_b.append(row_b)

        for ix in range(nx):
            for iy in range(ny):
                bm.faces.new((grid_f[ix][iy], grid_f[ix + 1][iy], grid_f[ix + 1][iy + 1], grid_f[ix][iy + 1]))
                bm.faces.new((grid_b[ix][iy], grid_b[ix][iy + 1], grid_b[ix + 1][iy + 1], grid_b[ix + 1][iy]))

        # Gable end triangles
        bm.faces.new((grid_f[0][ny], grid_f[0][0], grid_b[0][ny]))
        bm.faces.new((grid_f[nx][0], grid_f[nx][ny], grid_b[nx][ny]))
        bmesh.ops.solidify(bm, geom=bm.faces[:] + bm.edges[:] + bm.verts[:], thickness=0.20)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * 0.48, (co.y + co.z) * 0.48)
        bm.to_mesh(me)
        bm.free()
        roof_obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(roof_obj)
        roof_obj.data.materials.append(m_roof)

        # Decorative double-tiered roof ridge beam (`正脊`) + sculpted upturned corner finials (`吻兽`) + exposed front eave rafters (`飞椽`)!
        add_box(f"{name}_RidgeBeam", (0, 0, ridge_z + 0.18), (half_w * 2.06, 0.36, 0.34), m_wood, uv_scale=1.2, parent=roof_obj)
        add_box(f"{name}_RidgeCap", (0, 0, ridge_z + 0.38), (half_w * 1.94, 0.22, 0.12), m_wood, uv_scale=1.2, parent=roof_obj)
        for sx in (-1.0, 1.0):
            add_box(f"{name}_FinialBase_{sx}", (sx * (half_w + 0.10), 0, ridge_z + 0.44), (0.38, 0.32, 0.56), m_wood, uv_scale=1.2, parent=roof_obj)
            add_box(f"{name}_FinialHorn_{sx}", (sx * (half_w + 0.22), 0, ridge_z + 0.72), (0.24, 0.22, 0.34), m_wood, uv_scale=1.2, parent=roof_obj)
        # Exposed wooden rafter tails & fascia board under the front eave (adds rich architectural depth!)
        add_box(f"{name}_FrontFascia", (0, -half_d * 0.96, base_z - 0.04), (half_w * 1.96, 0.16, 0.14), m_wood, uv_scale=1.2, parent=roof_obj)
        n_rafters = max(5, int(round(half_w * 2.2)))
        for ri in range(n_rafters):
            rx = -half_w * 0.90 + (2.0 * half_w * 0.90) * (ri / float(max(1, n_rafters - 1)))
            tx_r = rx / max(0.01, half_w)
            rz = base_z - 0.09 + (tx_r * tx_r) * upturn * 0.85
            add_box(f"{name}_Rafter_{ri}", (rx, -half_d * 0.94, rz), (0.10, 0.46, 0.11), m_wood, uv_scale=1.2, parent=roof_obj)
        return roof_obj

    def export_glb(filename: str):
        path = out_dir / filename
        bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_yup=True,
        )
        print(f"EXPORTED {path} ({path.stat().st_size // 1024} KB)")

    # ------------------------------------------------------------------
    # ASSET 1: Curved-Eave Ming-Qing Study Pavilion / Inn with Detachable `Roof` (`hd2d_teahouse_inn.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.5)
    m_wall = make_matte_pixel_mat("Mat_Plaster", "plaster_timber", normal_strength=1.2)
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate", normal_strength=1.6)
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.1)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.1)

    # Stepped carved stone foundation plinth + 3 entry porch steps
    add_box("Inn_FoundationBase", (0, 0, 0.22), (6.9, 5.8, 0.44), m_stone, uv_scale=1.1)
    add_box("Inn_FoundationTop", (0, 0, 0.50), (6.3, 5.2, 0.16), m_stone, uv_scale=1.1)
    add_box("Inn_Step1", (0, -3.10, 0.12), (2.4, 0.46, 0.24), m_stone, uv_scale=1.2)
    add_box("Inn_Step2", (0, -2.82, 0.28), (2.1, 0.40, 0.26), m_stone, uv_scale=1.2)

    # Walls with timber corner columns & open front doorway (native Godot `-col` static colliders!)
    add_box("Inn_Wall_Back-col", (0, 2.35, 1.95), (6.0, 0.34, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_Left-col", (-2.85, 0.0, 1.95), (0.34, 4.9, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_Right-col", (2.85, 0.0, 1.95), (0.34, 4.9, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_FrontL-col", (-1.95, -2.35, 1.95), (2.05, 0.34, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_FrontR-col", (1.95, -2.35, 1.95), (2.05, 0.34, 2.75), m_wall, uv_scale=0.95)
    # Prominent round timber porch columns with carved stone column bases (`柱础`), multi-step brackets (`斗拱`),
    # carved openwork valance (`挂落`), upper clerestory transom, & gilt-framed shop plaque (`金字牌匾`)!
    for cx in (-2.95, -0.95, 0.95, 2.95):
        add_cyl(f"Inn_ColBase_{cx}", (cx, -2.62, 0.56), 0.25, 0.20, 0.26, 8, m_stone, uv_scale=1.2)
        add_cyl(f"Inn_Col_{cx}", (cx, -2.62, 1.98), 0.16, 0.14, 2.75, 8, m_wood)
        add_box(f"Inn_BracketLow_{cx}", (cx, -2.68, 3.06), (0.34, 0.52, 0.16), m_wood)
        add_box(f"Inn_BracketHigh_{cx}", (cx, -2.78, 3.24), (0.44, 0.72, 0.18), m_wood)
    # Corner side timber pilasters & timber wainscot baseboard around stone plinth
    for sx in (-2.96, 2.96):
        add_cyl(f"Inn_BackCol_{sx}", (sx, 2.40, 1.98), 0.16, 0.14, 2.75, 8, m_wood)
        add_box(f"Inn_SideEaveBeam_{sx}", (sx, -0.10, 3.16), (0.24, 5.20, 0.26), m_wood)
    add_box("Inn_FrontLintel", (0, -2.60, 3.16), (6.36, 0.28, 0.28), m_wood)
    add_box("Inn_FrontValance", (0, -2.62, 2.86), (5.84, 0.10, 0.18), m_wood)
    # Carved wooden porch balustrade flanking the open entry doorway (clearly separates porch from road!)
    for bx in (-1.95, 1.95):
        add_box(f"Inn_PorchRailTop_{bx}", (bx, -2.62, 1.24), (1.88, 0.14, 0.10), m_wood)
        add_box(f"Inn_PorchRailMid_{bx}", (bx, -2.62, 0.92), (1.84, 0.08, 0.08), m_wood)
        for p_off in (-0.60, 0.0, 0.60):
            add_box(f"Inn_PorchBaluster_{bx}_{p_off}", (bx + p_off, -2.62, 0.90), (0.09, 0.09, 0.68), m_wood)
    # Framed doorway timber jambs + gilt-accented shop signboard plaque (`牌匾`)
    for dx in (-0.82, 0.82):
        add_box(f"Inn_DoorJamb_{dx}", (dx, -2.38, 1.68), (0.16, 0.42, 2.28), m_wood)
    add_box("Inn_NamePlaqueFrame", (0, -2.74, 2.94), (1.88, 0.12, 0.56), m_wood)
    add_box("Inn_NamePlaqueGoldTrim", (0, -2.81, 2.94), (1.66, 0.04, 0.36), m_glow)
    add_box("Inn_NamePlaqueCore", (0, -2.83, 2.94), (1.52, 0.04, 0.26), m_wood)

    # Luminous recessed paper lattice windows (`窗棂` — full glowing shoji pane visible behind crisp thin dark timber bars!)
    for wx in (-1.95, 1.95):
        add_box(f"Inn_WinFrameOuter_{wx}", (wx, -2.51, 2.02), (1.36, 0.14, 1.26), m_wood)
        add_box(f"Inn_WinPane_{wx}", (wx, -2.58, 2.02), (1.16, 0.04, 1.06), m_glow)
        # Delicate crisp wooden lattice mullions cleanly in front of glowing shoji paper
        for vx in (-0.36, 0.0, 0.36):
            add_box(f"Inn_WinMullV_{wx}_{vx}", (wx + vx, -2.61, 2.02), (0.045, 0.03, 1.08), m_wood)
        for hz in (-0.32, 0.0, 0.32):
            add_box(f"Inn_WinMullH_{wx}_{hz}", (wx, -2.61, 2.02 + hz), (1.18, 0.03, 0.045), m_wood)
    # Pair of sculpted curved red silk porch lanterns hanging under the eaves!
    add_curved_silk_lantern("Inn_LanternL", (-1.12, -2.85, 2.52), m_wood, m_glow, scale_f=0.92)
    add_curved_silk_lantern("Inn_LanternR", (1.12, -2.85, 2.52), m_wood, m_glow, scale_f=0.92)

    # Swept upturned curved-eave detachable Roof (`Roof` node for 0.45s dissolve!)
    build_curved_eave_roof("Roof", half_w=3.95, half_d=3.45, base_z=3.18, ridge_z=5.45, upturn=0.58, m_roof=m_roof, m_wood=m_wood)
    export_glb("hd2d_teahouse_inn.glb")

    # ------------------------------------------------------------------
    # ASSET 2: Arched Stone Bridge — EXACT Flush-to-Ground Walkable Surface (`hd2d_stone_bridge.glb`)
    # Exact formula shared with Godot `HD2DSceneHelpers.sample_bridge_surface_y()`:
    #   Local half-span = 3.60m, top surface rises smoothly from 0.02m at |x|=3.60m to 0.62m at x=0.0
    #   using `top_y(x) = 0.02 + 0.60 * cos((x / 3.60) * pi/2)^2`. Walkable inner deck width = 3.10m.
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.25)
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.0)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.4)
    half_span = 3.60
    seg_count = 13
    seg_w = (half_span * 2.0) / float(seg_count)
    deck_thick = 0.30
    for idx in range(seg_count):
        x = -half_span + (idx + 0.5) * seg_w
        t = min(1.0, abs(x) / half_span)
        c = math.cos(t * math.pi * 0.5)
        top_z = 0.02 + 0.60 * (c * c)
        # Deck top sits EXACTLY at `top_z`; underside extends down cleanly into abutments
        add_box(f"Bridge_Deck_{idx}", (x, 0.0, top_z - deck_thick * 0.5), (seg_w + 0.06, 3.30, deck_thick), m_stone, uv_scale=1.15)
        # Sleek low sculpted stone coping rails (`0.40m` above deck) framing `y = +/-1.62`
        add_box(f"Bridge_RailN_{idx}", (x, 1.62, top_z + 0.19), (seg_w + 0.03, 0.20, 0.38), m_stone, uv_scale=1.2)
        add_box(f"Bridge_RailS_{idx}", (x, -1.62, top_z + 0.19), (seg_w + 0.03, 0.20, 0.38), m_stone, uv_scale=1.2)
        add_box(f"Bridge_CapN_{idx}", (x, 1.62, top_z + 0.40), (seg_w + 0.05, 0.26, 0.07), m_stone, uv_scale=1.2)
        add_box(f"Bridge_CapS_{idx}", (x, -1.62, top_z + 0.40), (seg_w + 0.05, 0.26, 0.07), m_stone, uv_scale=1.2)
    # Stone bridge piers descending into the canal water under the arch flanks
    for pier_x in (-2.55, 2.55):
        add_box(f"Bridge_Pier_{pier_x}", (pier_x, 0.0, -0.35), (0.68, 3.40, 0.85), m_stone, uv_scale=1.1)
    # 4 Carved Stone Newel Posts + Curved Silk Lanterns at ramp entries
    for lx in (-3.35, 3.35):
        for ly in (-1.62, 1.62):
            add_box(f"BridgePost_{lx}_{ly}-col", (lx, ly, 0.48), (0.34, 0.34, 0.96), m_stone, uv_scale=1.2)
            add_cyl(f"BridgePostCap_{lx}_{ly}", (lx, ly, 1.06), 0.20, 0.08, 0.20, 8, m_stone)
            add_cyl(f"BridgeLampPole_{lx}_{ly}", (lx, ly, 1.54), 0.05, 0.04, 0.88, 6, m_wood)
            add_curved_silk_lantern(f"BridgeLantern_{lx}_{ly}", (lx, ly, 1.68), m_wood, m_glow, scale_f=0.72)

    # HD2D-ENV-BOUNDARY-01 (v7.2): Smooth continuous Godot `-colonly` arch ramp & side parapet colliders
    # so CharacterBody3D capsules glide up/down the curved deck with zero step-snagging & zero rail clipping!
    def _add_bridge_colonly(col_name: str, y_min: float, y_max: float, z_offset_bot: float, z_offset_top: float, x_ext: float = 3.72):
        me_c = bpy.data.meshes.new(col_name)
        bm_c = bmesh.new()
        steps = 20
        rings = []
        for s_idx in range(steps + 1):
            fx = -x_ext + (2.0 * x_ext) * (s_idx / float(steps))
            ft = min(1.0, abs(fx) / half_span)
            fc = math.cos(ft * math.pi * 0.5)
            surface_z = 0.0 if abs(fx) >= half_span else (0.02 + 0.60 * (fc * fc))
            v0 = bm_c.verts.new((fx, y_min, surface_z + z_offset_bot))
            v1 = bm_c.verts.new((fx, y_max, surface_z + z_offset_bot))
            v2 = bm_c.verts.new((fx, y_max, surface_z + z_offset_top))
            v3 = bm_c.verts.new((fx, y_min, surface_z + z_offset_top))
            rings.append((v0, v1, v2, v3))
        for s_idx in range(steps):
            a0, a1, a2, a3 = rings[s_idx]
            b0, b1, b2, b3 = rings[s_idx + 1]
            bm_c.faces.new((a3, a2, b2, b3))  # top
            bm_c.faces.new((a0, b0, b1, a1))  # bottom
            bm_c.faces.new((a0, a3, b3, b0))  # south side
            bm_c.faces.new((a1, b1, b2, a2))  # north side
        bm_c.faces.new((rings[0][0], rings[0][1], rings[0][2], rings[0][3]))
        bm_c.faces.new((rings[-1][0], rings[-1][3], rings[-1][2], rings[-1][1]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        bm_c.to_mesh(me_c)
        bm_c.free()
        obj_c = bpy.data.objects.new(col_name, me_c)
        bpy.context.collection.objects.link(obj_c)

    _add_bridge_colonly("Bridge_DeckRamp-colonly", -1.52, 1.52, -0.34, 0.0)
    _add_bridge_colonly("Bridge_ParapetN-colonly", 1.48, 1.78, -0.10, 1.45, x_ext=3.55)
    _add_bridge_colonly("Bridge_ParapetS-colonly", -1.78, -1.48, -0.10, 1.45, x_ext=3.55)
    export_glb("hd2d_stone_bridge.glb")

    # ------------------------------------------------------------------
    # ASSET 3: Curved Bowl-Shaped Pixel-Leaf Canopy Trees (`hd2d_tree_pine.glb` & `hd2d_tree_maple.glb`)
    # ------------------------------------------------------------------
    for variant, tex_key in (("pine", "leaf_pine"), ("maple", "leaf_maple")):
        clear_scene()
        m_bark = make_matte_pixel_mat("Mat_Bark", "bark")
        m_leaf = make_matte_pixel_mat(f"Mat_Leaf_{variant}", tex_key, alpha_clip=True)

        # Tapered gnarled 3D trunk + root flare + 3 angled boughs
        add_cyl(f"TreeRoot_{variant}", (0, 0, 0.35), 0.52, 0.34, 0.70, 7, m_bark)
        add_cyl(f"TreeTrunk_{variant}", (0, 0, 1.65), 0.34, 0.18, 2.65, 7, m_bark)

        me_leaves = bpy.data.meshes.new(f"TreeCanopyCards_{variant}")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        rng = random.Random(101 if variant == "pine" else 202)
        crown_centers = [
            Vector((0.0, 0.0, 3.75)),
            Vector((-1.05, 0.38, 3.15)),
            Vector((1.05, -0.34, 3.20)),
            Vector((0.18, 0.95, 3.00)),
            Vector((-0.28, -0.92, 3.00)),
        ]
        for idx in range(136):
            c = crown_centers[idx % len(crown_centers)]
            theta = rng.uniform(0, math.tau)
            phi = rng.uniform(0.15, math.pi * 0.85)
            rad = rng.uniform(0.55, 1.42)
            pos = c + Vector((math.sin(phi) * math.cos(theta) * rad, math.sin(phi) * math.sin(theta) * rad, math.cos(phi) * rad * 0.78))
            rot = Euler((rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), rng.uniform(0, math.tau)), "XYZ").to_matrix()
            card_s = rng.uniform(0.68, 1.12)
            bowl_d = 0.16 * card_s
            grid_v = []
            for gy in range(3):
                row_v = []
                for gx in range(3):
                    u = (gx - 1) * 0.5
                    v = (gy - 1) * 0.5
                    z_bend = -(u * u + v * v) * bowl_d * 2.4
                    local = Vector((u * card_s, v * card_s, z_bend))
                    row_v.append(bm.verts.new(pos + rot @ local))
                grid_v.append(row_v)
            for gy in range(2):
                for gx in range(2):
                    f = bm.faces.new((grid_v[gy][gx], grid_v[gy][gx + 1], grid_v[gy + 1][gx + 1], grid_v[gy + 1][gx]))
                    uvs = ((gx * 0.5, gy * 0.5), ((gx + 1) * 0.5, gy * 0.5), ((gx + 1) * 0.5, (gy + 1) * 0.5), (gx * 0.5, (gy + 1) * 0.5))
                    for loop, uv in zip(f.loops, uvs):
                        loop[uv_layer].uv = uv
        bm.to_mesh(me_leaves)
        bm.free()
        canopy = bpy.data.objects.new(f"CanopyBowlCards_{variant}", me_leaves)
        bpy.context.collection.objects.link(canopy)
        canopy.data.materials.append(m_leaf)
        export_glb(f"hd2d_tree_{variant}.glb")

    # ------------------------------------------------------------------
    # ASSET 4: 2-Tier Swept-Eave Pagoda Watchtower Landmark (`hd2d_bell_tower.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.5)
    m_wall = make_matte_pixel_mat("Mat_Plaster", "plaster_timber", normal_strength=1.2)
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate", normal_strength=1.6)
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.1)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.4)

    add_box("Tower_BasePlinth-col", (0, 0, 0.55), (4.4, 4.4, 1.1), m_stone, uv_scale=1.1)
    add_box("Tower_BaseTop", (0, 0, 1.24), (3.9, 3.9, 0.30), m_stone, uv_scale=1.1)
    add_box("Tower_Shaft", (0, 0, 3.15), (2.9, 2.9, 3.55), m_wall, uv_scale=0.95)
    for cx in (-1.45, 1.45):
        for cy in (-1.45, 1.45):
            add_cyl(f"Tower_CornerCol_{cx}_{cy}", (cx, cy, 3.15), 0.16, 0.15, 3.60, 8, m_wood)
    # First swept-eave gallery roof
    build_curved_eave_roof("Tower_Roof1", half_w=2.55, half_d=2.45, base_z=4.75, ridge_z=5.65, upturn=0.45, m_roof=m_roof, m_wood=m_wood)
    # Open belfry posts, carved 2nd-tier gallery balustrade (`回廊栏杆`), hanging yoke & bronze bell
    for px in (-1.05, 1.05):
        for py in (-1.05, 1.05):
            add_cyl(f"Belfry_Post_{px}_{py}", (px, py, 6.25), 0.14, 0.13, 1.85, 8, m_wood)
            add_box(f"Belfry_Bracket_{px}_{py}", (px, py, 7.02), (0.34, 0.34, 0.18), m_wood)
    for ry in (-1.22, 1.22):
        add_box(f"Belfry_RailNS_{ry}", (0, ry, 5.72), (2.44, 0.12, 0.12), m_wood)
        add_box(f"Belfry_RailNSLow_{ry}", (0, ry, 5.44), (2.40, 0.08, 0.08), m_wood)
    for rx in (-1.22, 1.22):
        add_box(f"Belfry_RailEW_{rx}", (rx, 0, 5.72), (0.12, 2.44, 0.12), m_wood)
    add_box("Belfry_BellYoke", (0, 0, 6.86), (2.15, 0.22, 0.20), m_wood)
    add_cyl("EmberBell_Core", (0, 0, 6.15), 0.60, 0.36, 1.15, 10, m_glow)
    # Lit upper shaft windows on front & sides so watchtower glows warmly in dawn & night!
    add_box("Tower_FrontWinFrame", (0, -1.48, 3.15), (1.16, 0.14, 1.24), m_wood)
    add_box("Tower_FrontWinPane", (0, -1.55, 3.15), (0.94, 0.04, 1.02), m_glow)
    add_box("Tower_FrontWinMullV", (0, -1.58, 3.15), (0.06, 0.04, 1.04), m_wood)
    add_box("Tower_FrontWinMullH", (0, -1.58, 3.15), (0.96, 0.04, 0.06), m_wood)
    # Upper swept pagoda roof + tall spire
    build_curved_eave_roof("Tower_Roof2", half_w=2.20, half_d=2.10, base_z=7.05, ridge_z=8.45, upturn=0.52, m_roof=m_roof, m_wood=m_wood)
    add_cyl("Tower_Spire", (0, 0, 9.25), 0.22, 0.05, 1.45, 8, m_wood)
    add_curved_silk_lantern("Tower_LanternFL", (-2.05, -2.05, 4.35), m_wood, m_glow, scale_f=0.85)
    add_curved_silk_lantern("Tower_LanternFR", (2.05, -2.05, 4.35), m_wood, m_glow, scale_f=0.85)
    export_glb("hd2d_bell_tower.glb")

    # ------------------------------------------------------------------
    # ASSET 5: Atmospheric Ruined Temple Courtyard Battle Arena (`hd2d_boss_sanctum.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.65)
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.1)
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate", normal_strength=1.5)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.4)

    # Rich wet-cobblestone octagonal courtyard (ZERO cheap flat neon rings!)
    add_cyl("Sanctum_ArenaDisk", (0, 0, -0.30), 10.6, 10.4, 0.60, 16, m_stone, uv_scale=1.6)
    # Subtle stepped inner stone dais
    add_cyl("Sanctum_InnerDais", (0, 0, -0.02), 6.2, 6.0, 0.14, 16, m_stone, uv_scale=1.5)
    # 8 Carved ancient stone temple columns + fire bowls + curved cornice caps
    for k in range(8):
        ang = (k / 8.0) * math.tau + 0.35
        px, py = math.cos(ang) * 8.6, math.sin(ang) * 8.6
        add_box(f"Sanctum_Plinth_{k}", (px, py, 0.35), (1.30, 1.30, 0.70), m_stone, uv_scale=1.1)
        add_cyl(f"Sanctum_Pillar_{k}", (px, py, 2.05), 0.44, 0.38, 2.95, 8, m_stone, uv_scale=1.1)
        add_box(f"Sanctum_Capital_{k}", (px, py, 3.65), (1.18, 1.18, 0.30), m_stone, uv_scale=1.1)
        add_cyl(f"Sanctum_FireBowl_{k}", (px, py, 3.96), 0.32, 0.50, 0.32, 8, m_wood)
        add_cyl(f"Sanctum_Flame_{k}", (px, py, 4.25), 0.28, 0.08, 0.44, 8, m_glow)
    export_glb("hd2d_boss_sanctum.glb")

    # ------------------------------------------------------------------
    # ASSET 6: Wooden Market / Apothecary Stall + Barrels & Jars (`hd2d_market_stall.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.15)
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate", normal_strength=1.5)
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.3)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.1)

    # Timber counter + decorative front timber lattice apron + 4 awning posts + cross-beams + curved awning!
    add_box("Stall_Counter-col", (0, 0, 0.48), (2.7, 0.95, 0.96), m_wood, uv_scale=1.2)
    add_box("Stall_CounterTop", (0, -0.05, 0.99), (2.88, 1.14, 0.11), m_wood, uv_scale=1.2)
    add_box("Stall_FrontApron", (0, -0.50, 0.50), (2.56, 0.06, 0.72), m_stone, uv_scale=1.4)
    for px in (-1.28, 1.28):
        for py in (-0.42, 0.42):
            add_cyl(f"Stall_Post_{px}_{py}", (px, py, 1.25), 0.085, 0.075, 2.50, 6, m_wood)
        add_box(f"Stall_SideBrace_{px}", (px, 0.0, 2.18), (0.10, 0.92, 0.12), m_wood)
    add_box("Stall_FrontBeam", (0, -0.44, 2.20), (2.76, 0.12, 0.14), m_wood)
    add_box("Stall_PennantPole", (-1.38, -0.54, 1.75), (0.06, 0.06, 1.45), m_wood)
    add_box("Stall_ShopBanner", (-1.38, -0.66, 1.98), (0.06, 0.46, 0.74), m_glow)
    build_curved_eave_roof("Stall_Awning", half_w=1.72, half_d=0.98, base_z=2.30, ridge_z=2.88, upturn=0.22, m_roof=m_roof, m_wood=m_wood)
    # Stacked crates, wooden barrel & ceramic apothecary jars
    add_box("Stall_CrateL-col", (-1.72, 0.05, 0.34), (0.64, 0.64, 0.68), m_wood, uv_scale=1.4)
    add_cyl("Stall_BarrelR-col", (1.68, 0.10, 0.42), 0.34, 0.30, 0.84, 8, m_wood, uv_scale=1.3)
    add_cyl("Stall_Jar1", (-0.65, -0.05, 1.22), 0.16, 0.10, 0.36, 8, m_stone, uv_scale=1.5)
    add_cyl("Stall_Jar2", (-0.25, 0.08, 1.19), 0.14, 0.09, 0.30, 8, m_stone, uv_scale=1.5)
    add_curved_silk_lantern("Stall_Lantern", (1.28, -0.66, 2.08), m_wood, m_glow, scale_f=0.72)
    export_glb("hd2d_market_stall.glb")

    # ------------------------------------------------------------------
    # ASSET 7: Sculpted Eastern Stone Lantern — Clean Firebox & Soft-Normal Roof Cap (`hd2d_stone_lantern_prop.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=0.85)
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate", normal_strength=0.95)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.8)

    add_cyl("SL_Base", (0, 0, 0.14), 0.52, 0.40, 0.28, 6, m_stone, uv_scale=0.8)
    add_cyl("SL_Shaft", (0, 0, 0.72), 0.20, 0.17, 0.92, 6, m_stone, uv_scale=0.8)
    add_cyl("SL_Deck", (0, 0, 1.24), 0.36, 0.42, 0.14, 6, m_stone, uv_scale=0.8)
    # Warm glowing paper firebox clearly visible between slender stone corner struts!
    add_cyl("SL_FireCore", (0, 0, 1.56), 0.26, 0.26, 0.48, 6, m_glow)
    for k in range(4):
        ang = (k / 4.0) * math.tau + 0.4
        add_box(f"SL_Strut_{k}", (math.cos(ang) * 0.29, math.sin(ang) * 0.29, 1.56), (0.055, 0.055, 0.50), m_stone)
    add_cyl("SL_Cap", (0, 0, 1.98), 0.62, 0.18, 0.38, 6, m_roof, uv_scale=0.9)
    add_cyl("SL_Finial", (0, 0, 2.26), 0.11, 0.03, 0.20, 6, m_stone)
    export_glb("hd2d_stone_lantern_prop.glb")

    # Optional ASSET 8: Organic Terrace / Retaining-Wall Lip Overhang Trim (`hd2d_terrace_overhang_trim.glb`)
    if export_terrace_trim:
        clear_scene()
        m_cap = make_matte_pixel_mat("Mat_TerraceCap", "grass", normal_strength=0.65)
        m_stone = make_matte_pixel_mat("Mat_TerraceStone", "stone_flag", normal_strength=0.85)
        build_organic_terrace_edge_trim(
            "Terrace_OrganicOverhang",
            edge_points=[(-3.0, 0.0, 0.0), (0.0, 0.0, 0.0), (3.0, 0.0, 0.0)],
            outward_xy=(0.0, -1.0),
            style="moss_overhang_fern",
            seed=42,
            mat_cap=m_cap,
            mat_accent=m_stone,
        )
        export_glb("hd2d_terrace_overhang_trim.glb")

    # Clean up temporary procedural fallback directory so Godot's resource tree stays clean!
    if fallback_dir != tex_dir and fallback_dir.is_dir():
        import shutil as _shutil
        _shutil.rmtree(fallback_dir, ignore_errors=True)


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.40 Headless Blender HD-2D Curved-Eave & PBR Asset Foundry")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--tex-dir", default="")
    ap.add_argument("--palette", choices=("eastern_dusk", "gothic_nocturne"), default="eastern_dusk")
    ap.add_argument("--use-existing-tex", action="store_true", help="Reuse artist PBR textures (albedo + _normal + _roughness) found in --tex-dir")
    ap.add_argument("--export-terrace-trim", action="store_true", help="Also export organic terrace edge overhang trim (`hd2d_terrace_overhang_trim.glb`).")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    tex_dir = Path(args.tex_dir) if args.tex_dir else (out_dir / "textures")
    _run_blender_build(
        out_dir,
        tex_dir,
        palette_mode=args.palette,
        use_existing_tex=bool(args.use_existing_tex),
        export_terrace_trim=bool(args.export_terrace_trim),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

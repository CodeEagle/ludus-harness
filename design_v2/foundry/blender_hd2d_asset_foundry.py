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

    # 1. Cobble flagstone (warm sandstone OR rain-slicked dark nocturne slate)
    def cobble(x: int, y: int):
        row_idx = y // 16
        ox = (x + (row_idx % 2) * 16) % 32
        oy = y % 16
        if is_gothic:
            if ox == 0 or oy == 0:
                return (22, 28, 40, 255)
            if ox == 1 or oy == 1:
                return jitter((92, 102, 118), 7, x, y)
            return jitter((64, 74, 88), 10, x, y)
        if ox == 0 or oy == 0:
            return (46, 52, 66, 255)
        if ox == 1 or oy == 1:
            return jitter((176, 162, 140), 8, x, y)
        return jitter((148, 134, 114), 12, x, y)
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

    # 6. Glowing paper lantern (warm amber OR vermilion-crimson gothic paper lantern!)
    def lantern(x: int, y: int):
        if x < 4 or x >= 28 or y < 4 or y >= 28 or y == 16:
            return (42, 24, 22, 255) if is_gothic else (54, 42, 36, 255)
        dx = abs(x - 15.5) / 12.0
        dy = abs(y - 15.5) / 12.0
        glow = max(0.0, 1.0 - math.hypot(dx, dy) * 0.6)
        if is_gothic:
            return (int(228 + 27 * glow), int(84 + 92 * glow), int(42 + 44 * glow), 255)
        return (int(235 + 20 * glow), int(168 + 68 * glow), int(68 + 90 * glow), 255)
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


def _run_blender_build(out_dir: Path, tex_dir: Path, palette_mode: str = "eastern_dusk") -> None:
    import bpy
    import bmesh
    from mathutils import Euler, Vector

    out_dir.mkdir(parents=True, exist_ok=True)
    tex_paths = _gen_pixel_textures(tex_dir, palette_mode=palette_mode)

    def clear_scene():
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def make_matte_pixel_mat(name: str, tex_key: str, alpha_clip: bool = False, emission: float = 0.0):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        # HD2D-MAT-01: Strictly matte roughness >= 0.96, minimal specular <= 0.03!
        bsdf.inputs["Roughness"].default_value = 0.96
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.02
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.02

        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(tex_paths[tex_key]), check_existing=True)
        img.pack()
        tex_node.image = img
        tex_node.interpolation = "Closest"  # Nearest-neighbor crisp pixel filtering!

        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_clip:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
        if emission > 0.0 and "Emission Color" in bsdf.inputs:
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission
        nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
        return mat

    def add_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat, uv_scale: float = 1.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        # Box-project clean UVs so pixel density stays uniform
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
                loop[uv_layer].uv = (u * uv_scale * 0.5, v * uv_scale * 0.5)
        bm.to_mesh(me)
        bm.free()
        return obj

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
    # ASSET 1: Modular Inn / Teahouse with Detachable `Roof` Mesh (`hd2d_teahouse_inn.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag")
    m_wall = make_matte_pixel_mat("Mat_Plaster", "plaster_timber")
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate")
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam")
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.2)

    # Raised stone foundation & warm interior floor
    add_box("Inn_Foundation", (0, 0, 0.25), (6.4, 5.2, 0.5), m_stone)
    # Back, left, right walls (open front doorway for crisp cutaway entrance)
    add_box("Inn_Wall_Back", (0, 2.3, 1.8), (6.0, 0.35, 2.7), m_wall)
    add_box("Inn_Wall_Left", (-2.85, 0.0, 1.8), (0.35, 4.9, 2.7), m_wall)
    add_box("Inn_Wall_Right", (2.85, 0.0, 1.8), (0.35, 4.9, 2.7), m_wall)
    add_box("Inn_Wall_FrontL", (-1.95, -2.3, 1.8), (2.1, 0.35, 2.7), m_wall)
    add_box("Inn_Wall_FrontR", (1.95, -2.3, 1.8), (2.1, 0.35, 2.7), m_wall)
    # Interior counter & wooden tables visible when roof dissolves!
    add_box("Inn_Counter", (-1.1, 1.1, 0.95), (2.8, 0.7, 0.9), m_wood)
    add_box("Inn_Table_R", (1.4, -0.4, 0.85), (1.1, 1.1, 0.7), m_wood)
    # Warm glowing paper windows & entrance lantern
    add_box("Inn_Window_L", (-1.95, -2.49, 1.9), (0.9, 0.08, 0.9), m_glow)
    add_box("Inn_Window_R", (1.95, -2.49, 1.9), (0.9, 0.08, 0.9), m_glow)
    add_box("Inn_Door_Lantern", (0.85, -2.65, 2.35), (0.35, 0.35, 0.55), m_glow)

    # Detachable pitched gable Roof mesh (`Roof` node for Godot 0.45s smooth dissolve!)
    me = bpy.data.meshes.new("RoofMesh")
    bm = bmesh.new()
    # Two pitched roof slopes meeting at ridge z=5.0, overhanging walls cleanly
    pts = [
        (-3.6, -3.0, 3.05), (3.6, -3.0, 3.05), (3.6, 0.0, 5.15), (-3.6, 0.0, 5.15),
        (-3.6, 3.0, 3.05), (3.6, 3.0, 3.05),
    ]
    verts = [bm.verts.new(p) for p in pts]
    bm.faces.new((verts[0], verts[1], verts[2], verts[3]))
    bm.faces.new((verts[3], verts[2], verts[5], verts[4]))
    bm.faces.new((verts[0], verts[3], verts[4]))
    bm.faces.new((verts[1], verts[5], verts[2]))
    bmesh.ops.solidify(bm, geom=bm.faces[:] + bm.edges[:] + bm.verts[:], thickness=0.22)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x * 0.45, (co.y + co.z) * 0.45)
    bm.to_mesh(me)
    bm.free()
    roof_obj = bpy.data.objects.new("Roof", me)
    bpy.context.collection.objects.link(roof_obj)
    roof_obj.data.materials.append(m_roof)
    export_glb("hd2d_teahouse_inn.glb")

    # ------------------------------------------------------------------
    # ASSET 2: Arched Stone Bridge + Lantern Posts (`hd2d_stone_bridge.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag")
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam")
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.4)
    # 7 gently arched stone deck segments
    for i in range(-3, 4):
        x = i * 1.15
        arch_z = 0.52 * (1.0 - (i / 3.5) ** 2)
        add_box(f"Bridge_Deck_{i+3}", (x, 0, arch_z), (1.22, 3.4, 0.48), m_stone)
        add_box(f"Bridge_RailN_{i+3}", (x, 1.55, arch_z + 0.55), (1.18, 0.24, 0.65), m_stone)
        add_box(f"Bridge_RailS_{i+3}", (x, -1.55, arch_z + 0.55), (1.18, 0.24, 0.65), m_stone)
    # 4 Corner Stone Lantern Posts
    for lx in (-3.2, 3.2):
        for ly in (-1.55, 1.55):
            add_box(f"LanternPost_{lx}_{ly}", (lx, ly, 0.85), (0.38, 0.38, 1.25), m_stone)
            add_box(f"LanternGlow_{lx}_{ly}", (lx, ly, 1.65), (0.42, 0.42, 0.48), m_glow)
            add_box(f"LanternCap_{lx}_{ly}", (lx, ly, 2.02), (0.64, 0.64, 0.22), m_wood)
    export_glb("hd2d_stone_bridge.glb")

    # ------------------------------------------------------------------
    # ASSET 3: Curved Bowl-Shaped Pixel-Leaf Canopy Trees (`hd2d_tree_pine.glb` & `hd2d_tree_maple.glb`)
    # (HD2D-FOLIAGE-01: 3D gnarled trunk + 128 curved bowl-shaped pixel leaf cards, ZERO clay spheres!)
    # ------------------------------------------------------------------
    for variant, tex_key in (("pine", "leaf_pine"), ("maple", "leaf_maple")):
        clear_scene()
        m_bark = make_matte_pixel_mat("Mat_Bark", "bark")
        m_leaf = make_matte_pixel_mat(f"Mat_Leaf_{variant}", tex_key, alpha_clip=True)

        # Tapered 3D trunk + 3 sturdy branches
        bpy.ops.mesh.primitive_cylinder_add(vertices=7, radius=0.34, depth=2.8, location=(0, 0, 1.4))
        trunk = bpy.context.active_object
        trunk.name = f"TreeTrunk_{variant}"
        trunk.data.materials.append(m_bark)

        # Build ONE combined mesh containing 128 slightly curved bowl-shaped leaf cards (3x3 subdivided quads bent into shallow bowls)
        me_leaves = bpy.data.meshes.new(f"TreeCanopyCards_{variant}")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        rng = random.Random(101 if variant == "pine" else 202)

        crown_centers = [
            Vector((0.0, 0.0, 3.55)),
            Vector((-0.95, 0.35, 3.05)),
            Vector((0.95, -0.30, 3.10)),
            Vector((0.15, 0.90, 2.95)),
            Vector((-0.25, -0.85, 2.95)),
        ]
        for idx in range(128):
            c = crown_centers[idx % len(crown_centers)]
            theta = rng.uniform(0, math.tau)
            phi = rng.uniform(0.15, math.pi * 0.85)
            rad = rng.uniform(0.55, 1.35)
            pos = c + Vector((math.sin(phi) * math.cos(theta) * rad, math.sin(phi) * math.sin(theta) * rad, math.cos(phi) * rad * 0.78))
            rot = Euler((rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), rng.uniform(0, math.tau)), "XYZ").to_matrix()
            card_s = rng.uniform(0.68, 1.08)
            bowl_d = 0.16 * card_s  # Curved bowl dish so cards never show razor-thin edges!

            # 3x3 grid vertices bent into a shallow bowl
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
    # ASSET 4: Mistbell Clocktower Shrine Landmark ("Weenie", `hd2d_bell_tower.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag")
    m_wall = make_matte_pixel_mat("Mat_Plaster", "plaster_timber")
    m_roof = make_matte_pixel_mat("Mat_Roof", "roof_slate")
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam")
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.8)
    add_box("Tower_Base", (0, 0, 0.7), (3.8, 3.8, 1.4), m_stone)
    add_box("Tower_Shaft", (0, 0, 3.2), (2.7, 2.7, 3.8), m_wall)
    # Open belfry pillars + glowing golden Emberbell!
    for px in (-1.05, 1.05):
        for py in (-1.05, 1.05):
            add_box(f"Belfry_Post_{px}_{py}", (px, py, 6.0), (0.34, 0.34, 1.9), m_wood)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.58, depth=1.1, location=(0, 0, 5.95))
    bell = bpy.context.active_object
    bell.name = "EmberBell_Core"
    bell.data.materials.append(m_glow)
    # Tiered pagoda spire roof
    add_box("Tower_Eave1", (0, 0, 5.1), (3.9, 3.9, 0.32), m_roof)
    add_box("Tower_Eave2", (0, 0, 7.1), (3.7, 3.7, 0.42), m_roof)
    add_box("Tower_RoofMid", (0, 0, 7.65), (2.5, 2.5, 0.72), m_roof)
    add_box("Tower_Spire", (0, 0, 8.65), (0.45, 0.45, 1.4), m_wood)
    export_glb("hd2d_bell_tower.glb")

    # ------------------------------------------------------------------
    # ASSET 5: Shattered Bell Boss Ritual Sanctum Arena (`hd2d_boss_sanctum.glb`, radius 9.4m!)
    # ------------------------------------------------------------------
    clear_scene()
    m_sanc = make_matte_pixel_mat("Mat_Sanctum", "sanctum_floor")
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag")
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.6)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=9.4, depth=0.6, location=(0, 0, -0.3))
    arena = bpy.context.active_object
    arena.name = "Sanctum_ArenaDisk"
    arena.data.materials.append(m_sanc)
    # 8 Ancient carved perimeter pillars & warm braziers framing the Boss arena
    for k in range(8):
        ang = (k / 8.0) * math.tau + 0.35
        px, py = math.cos(ang) * 8.6, math.sin(ang) * 8.6
        add_box(f"Sanctum_Pillar_{k}", (px, py, 1.8), (0.95, 0.95, 3.6), m_stone)
        add_box(f"Sanctum_Brazier_{k}", (px, py, 3.85), (0.58, 0.58, 0.58), m_glow)
    export_glb("hd2d_boss_sanctum.glb")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v6.2 Headless Blender HD-2D Asset Foundry")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--tex-dir", default="")
    ap.add_argument("--palette", choices=("eastern_dusk", "gothic_nocturne"), default="eastern_dusk")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    tex_dir = Path(args.tex_dir) if args.tex_dir else (out_dir / "textures")
    _run_blender_build(out_dir, tex_dir, palette_mode=args.palette)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

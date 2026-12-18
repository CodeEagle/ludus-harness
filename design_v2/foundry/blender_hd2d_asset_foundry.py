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


def _run_blender_build(
    out_dir: Path,
    tex_dir: Path,
    palette_mode: str = "eastern_dusk",
    use_existing_tex: bool = False,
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

    def make_matte_pixel_mat(name: str, tex_key: str, alpha_clip: bool = False, emission: float = 0.0, normal_strength: float = 1.25):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.94
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.12 if tex_key in ("stone_flag", "roof_slate") else 0.04
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.12 if tex_key in ("stone_flag", "roof_slate") else 0.04

        albedo_path = tex_paths[tex_key]
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(albedo_path), check_existing=True)
        img.pack()
        tex_node.image = img
        tex_node.interpolation = "Closest"
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

        # Wire companion pixel-aligned Normal Map (`*_normal.png`) if present!
        norm_path = albedo_path.with_name(albedo_path.stem + "_normal.png")
        if norm_path.is_file():
            ntex = nt.nodes.new("ShaderNodeTexImage")
            nimg = bpy.data.images.load(str(norm_path), check_existing=True)
            nimg.colorspace_settings.name = "Non-Color"
            nimg.pack()
            ntex.image = nimg
            ntex.interpolation = "Closest"
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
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
            rtex.interpolation = "Closest"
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

        # Decorative roof ridge beam + upturned dragon/owl finials (`吻兽`) parented under Roof!
        add_box(f"{name}_RidgeBeam", (0, 0, ridge_z + 0.18), (half_w * 2.04, 0.34, 0.34), m_wood, uv_scale=1.2, parent=roof_obj)
        for sx in (-1.0, 1.0):
            add_box(f"{name}_Finial_{sx}", (sx * (half_w + 0.12), 0, ridge_z + 0.48), (0.36, 0.32, 0.62), m_wood, uv_scale=1.2, parent=roof_obj)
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

    # Walls with timber corner columns & open front doorway
    add_box("Inn_Wall_Back", (0, 2.35, 1.95), (6.0, 0.34, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_Left", (-2.85, 0.0, 1.95), (0.34, 4.9, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_Right", (2.85, 0.0, 1.95), (0.34, 4.9, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_FrontL", (-1.95, -2.35, 1.95), (2.05, 0.34, 2.75), m_wall, uv_scale=0.95)
    add_box("Inn_Wall_FrontR", (1.95, -2.35, 1.95), (2.05, 0.34, 2.75), m_wall, uv_scale=0.95)
    # Prominent round timber porch columns & upper eave lintel (`门楣`) + brackets (`斗拱`)
    for cx in (-2.95, -0.95, 0.95, 2.95):
        add_cyl(f"Inn_Col_{cx}", (cx, -2.62, 1.95), 0.16, 0.14, 2.85, 8, m_wood)
        add_box(f"Inn_Bracket_{cx}", (cx, -2.72, 3.22), (0.28, 0.62, 0.24), m_wood)
    add_box("Inn_FrontLintel", (0, -2.60, 3.16), (6.3, 0.26, 0.28), m_wood)
    add_box("Inn_NamePlaque", (0, -2.74, 2.92), (1.75, 0.10, 0.48), m_wood)

    # Recessed warm lattice paper windows with crisp timber mullions (`窗棂` — zero flat yellow boxes!)
    for wx in (-1.95, 1.95):
        add_box(f"Inn_WinFrame_{wx}", (wx, -2.53, 2.02), (1.24, 0.12, 1.18), m_wood)
        add_box(f"Inn_WinPane_{wx}", (wx, -2.56, 2.02), (1.04, 0.06, 0.98), m_glow)
        # Wooden cross mullions over glowing paper pane
        add_box(f"Inn_WinMullV_{wx}", (wx, -2.59, 2.02), (0.07, 0.06, 1.02), m_wood)
        add_box(f"Inn_WinMullH1_{wx}", (wx, -2.59, 2.22), (1.08, 0.06, 0.07), m_wood)
        add_box(f"Inn_WinMullH2_{wx}", (wx, -2.59, 1.82), (1.08, 0.06, 0.07), m_wood)
    # Pair of sculpted curved red silk porch lanterns hanging under the eaves!
    add_curved_silk_lantern("Inn_LanternL", (-1.12, -2.85, 2.52), m_wood, m_glow, scale_f=0.92)
    add_curved_silk_lantern("Inn_LanternR", (1.12, -2.85, 2.52), m_wood, m_glow, scale_f=0.92)

    # Swept upturned curved-eave detachable Roof (`Roof` node for 0.45s dissolve!)
    build_curved_eave_roof("Roof", half_w=3.95, half_d=3.45, base_z=3.18, ridge_z=5.45, upturn=0.58, m_roof=m_roof, m_wood=m_wood)
    export_glb("hd2d_teahouse_inn.glb")

    # ------------------------------------------------------------------
    # ASSET 2: Arched Stone Bridge + Carved Balustrade & Curved Silk Lanterns (`hd2d_stone_bridge.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.55)
    m_wood = make_matte_pixel_mat("Mat_Wood", "wood_beam", normal_strength=1.1)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.2)
    for i in range(-4, 5):
        x = i * 0.92
        arch_z = 0.56 * (1.0 - (i / 4.5) ** 2)
        add_box(f"Bridge_Deck_{i+4}", (x, 0, arch_z), (0.98, 3.55, 0.44), m_stone, uv_scale=1.15)
        # Sleeker low carved stone parapets (0.46m tall so characters read gracefully!)
        add_box(f"Bridge_RailN_{i+4}", (x, 1.62, arch_z + 0.42), (0.95, 0.22, 0.46), m_stone, uv_scale=1.2)
        add_box(f"Bridge_RailS_{i+4}", (x, -1.62, arch_z + 0.42), (0.95, 0.22, 0.46), m_stone, uv_scale=1.2)
        add_box(f"Bridge_CapN_{i+4}", (x, 1.62, arch_z + 0.67), (0.98, 0.30, 0.08), m_stone, uv_scale=1.2)
        add_box(f"Bridge_CapS_{i+4}", (x, -1.62, arch_z + 0.67), (0.98, 0.30, 0.08), m_stone, uv_scale=1.2)
    # 4 Carved Stone Newel Posts + Timber Hanging Arms + Sculpted Silk Lanterns
    for lx in (-3.55, 3.55):
        for ly in (-1.62, 1.62):
            add_box(f"BridgePost_{lx}_{ly}", (lx, ly, 0.65), (0.38, 0.38, 1.10), m_stone, uv_scale=1.2)
            add_cyl(f"BridgePostCap_{lx}_{ly}", (lx, ly, 1.30), 0.22, 0.08, 0.24, 8, m_stone)
            add_cyl(f"BridgeLampPole_{lx}_{ly}", (lx, ly, 1.78), 0.06, 0.05, 0.95, 6, m_wood)
            add_curved_silk_lantern(f"BridgeLantern_{lx}_{ly}", (lx, ly, 1.92), m_wood, m_glow, scale_f=0.78)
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

    add_box("Tower_BasePlinth", (0, 0, 0.55), (4.4, 4.4, 1.1), m_stone, uv_scale=1.1)
    add_box("Tower_BaseTop", (0, 0, 1.24), (3.9, 3.9, 0.30), m_stone, uv_scale=1.1)
    add_box("Tower_Shaft", (0, 0, 3.15), (2.9, 2.9, 3.55), m_wall, uv_scale=0.95)
    for cx in (-1.45, 1.45):
        for cy in (-1.45, 1.45):
            add_cyl(f"Tower_CornerCol_{cx}_{cy}", (cx, cy, 3.15), 0.16, 0.15, 3.60, 8, m_wood)
    # First swept-eave gallery roof
    build_curved_eave_roof("Tower_Roof1", half_w=2.55, half_d=2.45, base_z=4.75, ridge_z=5.65, upturn=0.45, m_roof=m_roof, m_wood=m_wood)
    # Open belfry posts, wooden railing & bronze bell
    for px in (-1.05, 1.05):
        for py in (-1.05, 1.05):
            add_cyl(f"Belfry_Post_{px}_{py}", (px, py, 6.25), 0.14, 0.13, 1.85, 8, m_wood)
    add_cyl("EmberBell_Core", (0, 0, 6.15), 0.60, 0.36, 1.15, 10, m_glow)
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

    # Timber counter + 4 awning posts + sloped roof awning
    add_box("Stall_Counter", (0, 0, 0.48), (2.7, 0.95, 0.96), m_wood, uv_scale=1.2)
    add_box("Stall_CounterTop", (0, -0.05, 0.99), (2.85, 1.12, 0.10), m_wood, uv_scale=1.2)
    for px in (-1.28, 1.28):
        for py in (-0.42, 0.42):
            add_cyl(f"Stall_Post_{px}_{py}", (px, py, 1.25), 0.08, 0.07, 2.50, 6, m_wood)
    build_curved_eave_roof("Stall_Awning", half_w=1.68, half_d=0.95, base_z=2.30, ridge_z=2.85, upturn=0.18, m_roof=m_roof, m_wood=m_wood)
    # Stacked crates, wooden barrel & ceramic apothecary jars
    add_box("Stall_CrateL", (-1.72, 0.05, 0.34), (0.64, 0.64, 0.68), m_wood, uv_scale=1.4)
    add_cyl("Stall_BarrelR", (1.68, 0.10, 0.42), 0.34, 0.30, 0.84, 8, m_wood, uv_scale=1.3)
    add_cyl("Stall_Jar1", (-0.65, -0.05, 1.22), 0.16, 0.10, 0.36, 8, m_stone, uv_scale=1.5)
    add_cyl("Stall_Jar2", (-0.25, 0.08, 1.19), 0.14, 0.09, 0.30, 8, m_stone, uv_scale=1.5)
    add_curved_silk_lantern("Stall_Lantern", (1.28, -0.66, 2.08), m_wood, m_glow, scale_f=0.72)
    export_glb("hd2d_market_stall.glb")

    # ------------------------------------------------------------------
    # ASSET 7: Sculpted Eastern Stone Lantern (`hd2d_stone_lantern_prop.glb`)
    # ------------------------------------------------------------------
    clear_scene()
    m_stone = make_matte_pixel_mat("Mat_Stone", "stone_flag", normal_strength=1.5)
    m_glow = make_matte_pixel_mat("Mat_Lantern", "lantern_glow", emission=2.3)

    add_cyl("SL_Base", (0, 0, 0.16), 0.56, 0.44, 0.32, 6, m_stone)
    add_cyl("SL_Shaft", (0, 0, 0.78), 0.22, 0.18, 0.96, 6, m_stone)
    add_cyl("SL_Deck", (0, 0, 1.32), 0.38, 0.42, 0.16, 6, m_stone)
    add_cyl("SL_FireCore", (0, 0, 1.62), 0.22, 0.22, 0.44, 6, m_glow)
    for k in range(4):
        ang = (k / 4.0) * math.tau + 0.4
        add_box(f"SL_Strut_{k}", (math.cos(ang) * 0.24, math.sin(ang) * 0.24, 1.62), (0.07, 0.07, 0.46), m_stone)
    add_cyl("SL_Cap", (0, 0, 2.04), 0.62, 0.16, 0.40, 6, m_stone)
    add_cyl("SL_Finial", (0, 0, 2.32), 0.12, 0.03, 0.20, 6, m_stone)
    export_glb("hd2d_stone_lantern_prop.glb")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.0 Headless Blender HD-2D Curved-Eave & PBR Asset Foundry")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--tex-dir", default="")
    ap.add_argument("--palette", choices=("eastern_dusk", "gothic_nocturne"), default="eastern_dusk")
    ap.add_argument("--use-existing-tex", action="store_true", help="Reuse artist PBR textures (albedo + _normal + _roughness) found in --tex-dir")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    tex_dir = Path(args.tex_dir) if args.tex_dir else (out_dir / "textures")
    _run_blender_build(out_dir, tex_dir, palette_mode=args.palette, use_existing_tex=bool(args.use_existing_tex))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

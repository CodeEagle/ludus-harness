#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Universal Sculpted Organic HD-2D Cavern Cliff & Stalactite Foundry (Blender 5.1)

Implements Principal Art Director guidance (ZERO tiled brick boxes, ZERO uniform smooth cone teeth):
  1. `hd2d_cavern_wall.glb`: Multi-tiered stratified cavern cliff wall sculpted with Voronoi fracture
     displacement + horizontal sedimentary Wave strata + craggy noise, textured with a quantized
     14-color pixel-art slate-rock texture (zero tile repetition!).
  2. `hd2d_cavern_stalactites.glb`: Organic log-normal irregular clustered ceiling stalactite curtains
     framing top-left and top-right corners (leaving center-top cleanly open for Boss & HUD).
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, noise


def _parse_out_dir() -> Path:
    argv = sys.argv
    if "--" in argv:
        extra = argv[argv.index("--") + 1 :]
        if "--out-dir" in extra:
            idx = extra.index("--out-dir")
            if idx + 1 < len(extra):
                return Path(extra[idx + 1]).resolve()
        for tok in extra:
            if not tok.startswith("-"):
                return Path(tok).resolve()
    return Path.cwd()


def _make_stratified_rock_image(name: str, out_path: Path, size: int = 512, dark_mode: bool = False) -> bpy.types.Image:
    """Generates a crisp quantized 16-color pixel-art carved cavern cliff texture (vertical crags + stepped ledges, ZERO blurry blobs!)."""
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    pixels = [0.0] * (size * size * 4)

    # Muted cool slate-blue/charcoal rock strata palette (quantized Octopath cavern gamut)
    if dark_mode:
        palette = [
            (0.05, 0.07, 0.10), (0.07, 0.10, 0.14), (0.09, 0.13, 0.18),
            (0.12, 0.16, 0.22), (0.15, 0.20, 0.26), (0.19, 0.24, 0.31),
        ]
    else:
        # Deep moody Octopath cavern cliff palette (dark blue-charcoal recesses -> warm-slate chiseled rock tops!)
        palette = [
            (0.04, 0.06, 0.09), (0.06, 0.09, 0.13), (0.08, 0.12, 0.17), (0.10, 0.15, 0.20),
            (0.13, 0.18, 0.24), (0.16, 0.21, 0.27), (0.19, 0.24, 0.30), (0.22, 0.27, 0.33),
            (0.25, 0.30, 0.35), (0.29, 0.33, 0.37), (0.33, 0.36, 0.39), (0.37, 0.39, 0.41),
            (0.40, 0.41, 0.42), (0.24, 0.26, 0.29), (0.17, 0.20, 0.24), (0.12, 0.15, 0.19),
        ]

    # Pixel-art grid resolution (256x256 crisp texels on 512x512 -> 2x2 sharp pixel clusters, zero Minecraft-block magnification)
    grid = max(128, size // 2)
    n_pal = len(palette)
    # Periodic (seamless toroidal) sampling coordinates so wall UVs wrap with ZERO seam!
    two_pi = math.tau
    for y in range(size):
        gy = (y * grid) // size
        v = gy / float(grid)
        ang_v = v * two_pi
        for x in range(size):
            gx = (x * grid) // size
            u = gx / float(grid)
            ang_u = u * two_pi
            # Seamless 3D torus embedding for continuous rock grain
            tx = math.cos(ang_u) * 1.4
            ty = math.sin(ang_u) * 1.4
            tz = math.cos(ang_v) * 1.4
            tw = math.sin(ang_v) * 1.4

            # Organic multi-scale fractured cavern rock crags (ZERO regular sinusoidal waves!)
            flute_main = noise.fractal(Vector((tx * 3.8 + 1.1, ty * 3.8, tz * 0.85 + tw * 0.65)), 0.72, 2.15, 4) * 0.5 + 0.5
            flute_fine = noise.noise(Vector((tx * 9.5 + 4.2, ty * 9.5, tz * 2.4))) * 0.5 + 0.5
            # Irregular broken limestone strata outcrops (multi-frequency, non-periodic!)
            rock_block = noise.fractal(Vector((tx * 2.4 + 3.1, ty * 2.4, tz * 4.2 + tw * 3.6)), 0.65, 2.2, 4)
            outcrop_lip = max(0.0, rock_block - 0.18) * 0.55 - max(0.0, -0.22 - rock_block) * 0.65
            crag = noise.fractal(Vector((tx * 3.0 + 7.1, ty * 3.0 + 3.4, tz * 2.8 + tw * 2.1)), 0.68, 2.1, 4) * 0.5 + 0.5
            # Deep organic rock fractures via ridged multifractal abs(noise)
            ridge_v = abs(noise.noise(Vector((tx * 4.2 + 5.7, ty * 4.2, tz * 1.4 + 0.8))))
            ridge_h = abs(noise.noise(Vector((tx * 1.9 + 2.1, ty * 1.9, tz * 5.2 + 3.3))))
            fissure_cut = -0.32 * max(0.0, 1.0 - min(ridge_v, ridge_h * 1.15) * 4.5)

            val = 0.32 * flute_main + 0.16 * flute_fine + 0.36 * crag + 0.16 + outcrop_lip + fissure_cut
            bayer = ((gx & 1) * 2 + (gy & 1) - 1.5) * 0.015
            val = max(0.0, min(0.999, val + bayer))
            idx = int(val * (n_pal - 3))
            if min(ridge_v, ridge_h) < 0.12 and not dark_mode:
                idx = max(0, idx - 2)
            r, g, b = palette[min(n_pal - 1, max(0, idx))]
            off = (y * size + x) * 4
            pixels[off] = r
            pixels[off + 1] = g
            pixels[off + 2] = b
            pixels[off + 3] = 1.0

    img.pixels.foreach_set(pixels)
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    return img


def _make_rock_material(name: str, img: bpy.types.Image, roughness: float = 0.94) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.08
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_cavern_wall(out_dir: Path) -> Path:
    _clear_scene()
    tex_path = out_dir / "hd2d_cavern_rock_strata.png"
    rock_img = _make_stratified_rock_image("CavernRockStrata", tex_path, size=512, dark_mode=False)
    rock_mat = _make_rock_material("CavernRockMat", rock_img, roughness=0.95)

    # Create sculpted curved/stepped organic cavern cliff backdrop (width 28m, height 11m)
    mesh = bpy.data.meshes.new("CavernCliffWallMesh")
    obj = bpy.data.objects.new("CavernCliffWall", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(rock_mat)

    bm = bmesh.new()
    nx, ny = 84, 38
    width, height = 28.0, 11.2
    verts_grid = []
    for iy in range(ny + 1):
        row = []
        v = iy / float(ny)
        y_pos = v * height - 0.4
        for ix in range(nx + 1):
            u = ix / float(nx)
            x_pos = (u - 0.5) * width
            # Organic horseshoe cavern recess + prominent right-center buttress like Reference 2!
            arch_curve = -0.028 * (x_pos * x_pos)
            # Prominent craggy buttress mass around x in [+1.5, +7.0] & far flanks
            buttress_r = 2.1 * math.exp(-((x_pos - 3.6) / 3.4) ** 2) * (1.0 - 0.25 * v)
            buttress_l = 1.6 * math.exp(-((x_pos + 7.2) / 3.2) ** 2)
            # Horizontal carved cliff ledges (stepped rock strata)
            strata_step = math.sin(y_pos * 2.15 + noise.noise(Vector((x_pos * 0.28, y_pos * 0.18, 0.5))) * 1.4) * 0.42
            # Multi-scale Voronoi-like craggy fracture displacement
            p_large = Vector((x_pos * 0.26, y_pos * 0.34, 1.1))
            p_detail = Vector((x_pos * 0.85, y_pos * 1.10, 3.7))
            crag_l = abs(noise.noise(p_large)) * 1.25
            crag_d = noise.fractal(p_detail, 0.6, 2.2, 3) * 0.36
            z_pos = -6.8 + arch_curve + buttress_r + buttress_l + strata_step + crag_l + crag_d
            # Keep bottom skirt rooted smoothly into ground floor
            if iy == 0:
                z_pos += 0.6
            # Blender is Z-up (glTF exporter maps Blender (X, Y, Z) -> Godot (X, Z, -Y))
            # So Godot (x, y_up, z_depth) maps from Blender (x, -z_depth, y_up)!
            row.append(bm.verts.new((x_pos, -z_pos, y_pos)))
        verts_grid.append(row)

    uv_layer = bm.loops.layers.uv.new("UVMap")
    for iy in range(ny):
        for ix in range(nx):
            v00 = verts_grid[iy][ix]
            v10 = verts_grid[iy][ix + 1]
            v11 = verts_grid[iy + 1][ix + 1]
            v01 = verts_grid[iy + 1][ix]
            # Face normal pointing toward +Z Godot (toward camera, -Y in Blender!)
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = False  # Crisp faceted chiseled HD-2D rock planes!
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * 0.26, co.z * 0.34)

    bm.to_mesh(mesh)
    bm.free()

    glb_path = out_dir / "hd2d_cavern_wall.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_apply=True)
    return glb_path


def _add_craggy_stalactite(bm: bmesh.types.BMesh, uv_layer, base_pos: Vector, radius: float, length: float, seed: float) -> None:
    """Adds one organic gnarled hanging stalactite (irregular taper + rock noise displacement)."""
    segs = 7
    rings = 7
    ring_verts = []
    for ir in range(rings + 1):
        t = ir / float(rings)  # 0 = ceiling root, 1 = sharp tip
        # Organic concave taper + slight bend
        rad = radius * ((1.0 - t) ** 1.35)
        if ir == rings:
            rad = max(0.015, radius * 0.04)
        bend_x = math.sin(t * 2.8 + seed) * radius * 0.25 * t
        bend_z = math.cos(t * 2.2 + seed * 1.3) * radius * 0.22 * t
        y = base_pos.y - t * length
        row = []
        for iseg in range(segs):
            ang = (iseg / float(segs)) * math.tau
            n = noise.noise(Vector((math.cos(ang) * 1.6 + seed, t * 3.5, math.sin(ang) * 1.6)))
            r_local = rad * (1.0 + 0.38 * n)
            vx = base_pos.x + bend_x + math.cos(ang) * r_local
            vz = base_pos.z + bend_z + math.sin(ang) * r_local
            # Convert Godot (vx, y_up, vz) -> Blender Z-up (vx, -vz, y_up)
            row.append(bm.verts.new((vx, -vz, y)))
        ring_verts.append(row)

    for ir in range(rings):
        for iseg in range(segs):
            nxt = (iseg + 1) % segs
            v00 = ring_verts[ir][iseg]
            v10 = ring_verts[ir][nxt]
            v11 = ring_verts[ir + 1][nxt]
            v01 = ring_verts[ir + 1][iseg]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = False
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * 0.3, co.z * 0.3)

    # Cap tip
    tip_f = bm.faces.new(ring_verts[-1])
    tip_f.smooth = False


def build_cavern_stalactites(out_dir: Path) -> Path:
    _clear_scene()
    tex_path = out_dir / "hd2d_cavern_stalactite_dark.png"
    dark_img = _make_stratified_rock_image("CavernStalactiteDark", tex_path, size=256, dark_mode=True)
    dark_mat = _make_rock_material("CavernStalactiteMat", dark_img, roughness=0.96)

    mesh = bpy.data.meshes.new("CavernStalactiteCurtainsMesh")
    obj = bpy.data.objects.new("CavernStalactiteCurtains", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(dark_mat)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rng = random.Random(20261219)

    # Clustered irregular log-normal stalactite curtains (top-right foreground silhouette + top-left framing,
    # leaving center-top cleanly open for Boss & Turn Bar HUD — matching Octopath Reference 2!)
    clusters = [
        # Prominent top-right dark overhang curtain (z = +1.4..+2.8)
        (4.8, 6.2, 2.0, 6, 1.3, 0.72),
        # Upper-right midground cluster
        (7.4, 6.4, -2.5, 5, 1.6, 0.65),
        # Top-left corner framing curtain
        (-6.6, 6.3, 1.4, 5, 1.4, 0.68),
        # Far-back ceiling fringe (subtle irregular teeth, zero uniform fence!)
        (-3.2, 6.8, -5.2, 4, 2.2, 0.45),
        (2.4, 6.9, -5.0, 4, 2.0, 0.48),
    ]
    seed_i = 0.0
    for cx, cy, cz, count, spread_x, max_r in clusters:
        for _ in range(count):
            seed_i += 1.73
            ox = rng.uniform(-spread_x, spread_x)
            oz = rng.uniform(-0.85, 0.85)
            # Log-normal length distribution (varied short + long gnarled icicles!)
            length = min(4.2, max(0.75, math.exp(rng.gauss(0.55, 0.55))))
            radius = rng.uniform(max_r * 0.35, max_r)
            _add_craggy_stalactite(bm, uv_layer, Vector((cx + ox, cy, cz + oz)), radius, length, seed_i)

    bm.to_mesh(mesh)
    bm.free()

    glb_path = out_dir / "hd2d_cavern_stalactites.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_apply=True)
    return glb_path


if __name__ == "__main__":
    target_dir = _parse_out_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    w_glb = build_cavern_wall(target_dir)
    s_glb = build_cavern_stalactites(target_dir)
    print(f"SCULPTED_CAVERN_GLBS: {w_glb} | {s_glb}")

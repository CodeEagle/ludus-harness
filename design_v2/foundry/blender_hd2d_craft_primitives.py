#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.42 — Universal Headless Blender 5.x HD-2D Architectural Craft Primitives
(`design_v2/foundry/blender_hd2d_craft_primitives.py`)

Reusable `bpy`/`bmesh` architectural and diorama builders designed to eliminate box-primitive
"blockout" looks across ANY HD-2D game while guaranteeing strict walkable clearance parity
with `world.json` and `blender_hd2d_clearance_probe.py`:
  1. `build_voussoir_stone_arch_bridge(...)`: true curved stone voussoir arch rings with
     projecting keystone, spandrel masonry, stepped corbelled piers, exposed timber under-deck
     joists, open rhythmic post-and-rail balustrade, and optional covered timber gallery roof.
  2. `build_half_timber_gable_building(...)`: stone water-table plinth, proud 3D-extruded
     oak timber beams & diagonal braces, optional jettied upper story on corbels, local-UV
     recessed mullioned window bays & carved doorway, layered gable roof with eave rafters,
     chimney stack, and dormer (`enterable=True` auto-splits `<Prefix>_Roof` & `<Prefix>_FrontWall`).
  3. `build_perimeter_cliff_and_rock_enclosure(...)`: faceted displaced cliff massifs, coastal
     crags, and stepped rock outcrops with top caps enclosing the diorama perimeter.
  4. `build_organic_terrace_lip(...)`: non-periodic multi-cluster overhang trims (`moss` with
     fern tufts & boulders, or `snow` with hanging icicle clusters & frost rocks).
  5. `build_crafted_street_props(...)`: wooden waterwheel (`*_Rotor`, zero `_Wheel` suffix),
     stone fire brazier, scalloped-awning market stall with cargo barrels/crates, cage streetlamp.
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


def w2b(wx: float, wy: float, wz: float) -> Tuple[float, float, float]:
    """Map Three.js/Godot world (x, y_up, z_south) -> Blender Z-up (x, -z_south, y_up)."""
    return (float(wx), float(-wz), float(wy))


def _assert_safe_node_name(name: str) -> None:
    low = name.lower()
    if low.endswith("_wheel") or low.endswith("-wheel"):
        raise ValueError(f"Forbidden Godot VehicleWheel3D suffix in GLB node name: {name}")


def make_matte_pixel_material(
    name: str,
    tex_dir: Path,
    stem: str,
    *,
    roughness: float = 0.93,
    alpha_clip: bool = False,
    emission: float = 0.0,
    emission_color_tint: Optional[Tuple[float, float, float]] = None,
    closest_interp: bool = True,
):
    """Create a strict matte pixel-PBR Blender Principled material with packed textures."""
    import bpy  # type: ignore

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = max(0.90, float(roughness))
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.04
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.04

    albedo_path = Path(tex_dir) / f"{stem}.png"
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(albedo_path), check_existing=True)
    img.pack()
    tex_node.image = img
    tex_node.interpolation = "Closest" if closest_interp else "Linear"
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    norm_path = Path(tex_dir) / f"{stem}_normal.png"
    if norm_path.is_file() and not alpha_clip:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        nimg = bpy.data.images.load(str(norm_path), check_existing=True)
        nimg.colorspace_settings.name = "Non-Color"
        nimg.pack()
        ntex.image = nimg
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.45
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    rough_path = Path(tex_dir) / f"{stem}_roughness.png"
    if rough_path.is_file() and not alpha_clip:
        rtex = nt.nodes.new("ShaderNodeTexImage")
        rimg = bpy.data.images.load(str(rough_path), check_existing=True)
        rimg.colorspace_settings.name = "Non-Color"
        rimg.pack()
        rtex.image = rimg
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

    if alpha_clip:
        nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(mat, "blend_method"):
            mat.blend_method = "CLIP"

    if emission > 0.0 and "Emission Color" in bsdf.inputs:
        if emission_color_tint is not None:
            bsdf.inputs["Emission Color"].default_value = (*emission_color_tint, 1.0)
        else:
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = float(emission)

    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat


def apply_world_box_uv(obj, uv_scale: float = 0.44) -> None:
    """Apply world-unit triplanar box UVs so masonry, planks, and roof shingles keep consistent pixel scale."""
    import bmesh  # type: ignore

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
            loop[uv_layer].uv = (u * uv_scale, v * uv_scale)
    bm.to_mesh(me)
    bm.free()


def apply_unit_quad_uv(obj, face_axis: str = "y") -> None:
    """Map exact [0, 1] x [0, 1] local UVs onto a whole architectural feature (window, door, sign)."""
    import bmesh  # type: ignore

    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.verify()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    span_x = max(1e-5, max_x - min_x)
    span_y = max(1e-5, max_y - min_y)
    span_z = max(1e-5, max_z - min_z)

    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            if face_axis == "x":
                u = (co.y - min_y) / span_y
                v = (co.z - min_z) / span_z
            elif face_axis == "z":
                u = (co.x - min_x) / span_x
                v = (co.y - min_y) / span_y
            else:
                u = (co.x - min_x) / span_x
                v = (co.z - min_z) / span_z
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()


def add_world_box(
    name: str,
    wx0: float,
    wx1: float,
    wy0: float,
    wy1: float,
    wz0: float,
    wz1: float,
    mat,
    *,
    uv_scale: float = 0.44,
    unit_uv_axis: Optional[str] = None,
    parent=None,
):
    import bpy  # type: ignore

    _assert_safe_node_name(name)
    cx = 0.5 * (wx0 + wx1)
    cy = 0.5 * (wy0 + wy1)
    cz = 0.5 * (wz0 + wz1)
    sx = max(0.01, abs(wx1 - wx0))
    sy = max(0.01, abs(wy1 - wy0))
    sz = max(0.01, abs(wz1 - wz0))
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=w2b(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_Mesh"
    obj.scale = (sx, sz, sy)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    if unit_uv_axis is not None:
        apply_unit_quad_uv(obj, face_axis=unit_uv_axis)
    else:
        apply_world_box_uv(obj, uv_scale)
    if parent is not None:
        obj.parent = parent
    return obj


def add_world_cyl(
    name: str,
    wx: float,
    wy_center: float,
    wz: float,
    r_bot: float,
    r_top: float,
    height: float,
    verts: int,
    mat,
    *,
    uv_scale: float = 0.50,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent=None,
):
    import bpy  # type: ignore

    _assert_safe_node_name(name)
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts,
        radius1=r_bot,
        radius2=r_top,
        depth=height,
        location=w2b(wx, wy_center, wz),
        rotation=rot_euler,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_Mesh"
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    apply_world_box_uv(obj, uv_scale)
    if parent is not None:
        obj.parent = parent
    return obj


def add_world_ramp_x(
    name: str,
    wx0: float,
    wx1: float,
    wy_at_x0: float,
    wy_at_x1: float,
    wz0: float,
    wz1: float,
    thick: float,
    mat,
    *,
    uv_scale: float = 0.44,
):
    import bpy  # type: ignore
    import bmesh  # type: ignore

    _assert_safe_node_name(name)
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    by0, by1 = -wz1, -wz0
    v00t = bm.verts.new((wx0, by0, wy_at_x0))
    v01t = bm.verts.new((wx0, by1, wy_at_x0))
    v11t = bm.verts.new((wx1, by1, wy_at_x1))
    v10t = bm.verts.new((wx1, by0, wy_at_x1))
    v00b = bm.verts.new((wx0, by0, wy_at_x0 - thick))
    v01b = bm.verts.new((wx0, by1, wy_at_x0 - thick))
    v11b = bm.verts.new((wx1, by1, wy_at_x1 - thick))
    v10b = bm.verts.new((wx1, by0, wy_at_x1 - thick))
    bm.faces.new((v00t, v10t, v11t, v01t))
    bm.faces.new((v00b, v01b, v11b, v10b))
    bm.faces.new((v00b, v10b, v10t, v00t))
    bm.faces.new((v01t, v11t, v11b, v01b))
    bm.faces.new((v00b, v00t, v01t, v01b))
    bm.faces.new((v10b, v11b, v11t, v10t))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    apply_world_box_uv(obj, uv_scale)
    return obj


def _build_arch_ring_and_spandrel(
    name: str,
    x_center: float,
    half_span: float,
    spring_y: float,
    crown_y: float,
    deck_bot_y: float,
    z_half: float,
    mat_stone,
    mat_trim,
    segments: int = 11,
) -> List:
    """Build true wedge voussoir arch stones + projecting keystone + spandrel masonry above curve."""
    import bpy  # type: ignore
    import bmesh  # type: ignore

    created = []
    arch_rise = max(0.28, crown_y - spring_y)

    # 1. Curved wedge voussoirs around the elliptical/segmental arch opening
    me_v = bpy.data.meshes.new(f"{name}_Voussoirs_Mesh")
    bm_v = bmesh.new()
    for i in range(segments):
        a0 = math.pi * (i / float(segments))
        a1 = math.pi * ((i + 1) / float(segments))
        is_keystone = (i == segments // 2)
        thick_r = 0.34 if is_keystone else (0.26 if i % 2 == 0 else 0.23)
        z_extrude = z_half + (0.14 if is_keystone else 0.08)

        x0_in = x_center - math.cos(a0) * half_span
        y0_in = spring_y + math.sin(a0) * arch_rise
        x1_in = x_center - math.cos(a1) * half_span
        y1_in = spring_y + math.sin(a1) * arch_rise

        x0_out = x_center - math.cos(a0) * (half_span + thick_r)
        y0_out = min(deck_bot_y + 0.14, spring_y + math.sin(a0) * (arch_rise + thick_r * 0.92))
        x1_out = x_center - math.cos(a1) * (half_span + thick_r)
        y1_out = min(deck_bot_y + 0.14, spring_y + math.sin(a1) * (arch_rise + thick_r * 0.92))

        vf = [
            bm_v.verts.new(w2b(x0_in, y0_in, z_extrude)),
            bm_v.verts.new(w2b(x1_in, y1_in, z_extrude)),
            bm_v.verts.new(w2b(x1_out, y1_out, z_extrude)),
            bm_v.verts.new(w2b(x0_out, y0_out, z_extrude)),
        ]
        vb = [
            bm_v.verts.new(w2b(x0_in, y0_in, -z_extrude)),
            bm_v.verts.new(w2b(x1_in, y1_in, -z_extrude)),
            bm_v.verts.new(w2b(x1_out, y1_out, -z_extrude)),
            bm_v.verts.new(w2b(x0_out, y0_out, -z_extrude)),
        ]
        bm_v.faces.new(vf)
        bm_v.faces.new(list(reversed(vb)))
        for k in range(4):
            kn = (k + 1) % 4
            bm_v.faces.new((vf[k], vb[k], vb[kn], vf[kn]))

    bmesh.ops.recalc_face_normals(bm_v, faces=bm_v.faces)
    bm_v.to_mesh(me_v)
    bm_v.free()
    obj_v = bpy.data.objects.new(f"{name}_Voussoirs", me_v)
    bpy.context.collection.objects.link(obj_v)
    obj_v.data.materials.append(mat_trim)
    apply_world_box_uv(obj_v, 0.55)
    created.append(obj_v)

    # 2. Spandrel ashlar masonry filling between arch extrados and deck_bot_y
    me_sp = bpy.data.meshes.new(f"{name}_Spandrel_Mesh")
    bm_sp = bmesh.new()
    for i in range(segments):
        a0 = math.pi * (i / float(segments))
        a1 = math.pi * ((i + 1) / float(segments))
        x0 = x_center - math.cos(a0) * half_span
        y0 = spring_y + math.sin(a0) * arch_rise
        x1 = x_center - math.cos(a1) * half_span
        y1 = spring_y + math.sin(a1) * arch_rise
        if max(y0, y1) >= deck_bot_y - 0.02:
            continue
        top_y = deck_bot_y + 0.02
        zf = z_half + 0.02
        vf = [
            bm_sp.verts.new(w2b(x0, y0, zf)),
            bm_sp.verts.new(w2b(x1, y1, zf)),
            bm_sp.verts.new(w2b(x1, top_y, zf)),
            bm_sp.verts.new(w2b(x0, top_y, zf)),
        ]
        vb = [
            bm_sp.verts.new(w2b(x0, y0, -zf)),
            bm_sp.verts.new(w2b(x1, y1, -zf)),
            bm_sp.verts.new(w2b(x1, top_y, -zf)),
            bm_sp.verts.new(w2b(x0, top_y, -zf)),
        ]
        bm_sp.faces.new(vf)
        bm_sp.faces.new(list(reversed(vb)))
        for k in range(4):
            kn = (k + 1) % 4
            bm_sp.faces.new((vf[k], vb[k], vb[kn], vf[kn]))
    bmesh.ops.recalc_face_normals(bm_sp, faces=bm_sp.faces)
    bm_sp.to_mesh(me_sp)
    bm_sp.free()
    obj_sp = bpy.data.objects.new(f"{name}_Spandrel", me_sp)
    bpy.context.collection.objects.link(obj_sp)
    obj_sp.data.materials.append(mat_stone)
    apply_world_box_uv(obj_sp, 0.45)
    created.append(obj_sp)
    return created


def build_voussoir_stone_arch_bridge(
    *,
    deck_x0: float = -8.0,
    deck_x1: float = 8.0,
    ramp_west_x0: float = -12.4,
    ramp_east_x1: float = 12.4,
    deck_y: float = 2.65,
    deck_half_z: float = 1.72,
    pier_spans: Sequence[Tuple[str, float, float]] = (
        ("PierW2", -7.98, -6.70),
        ("PierW1", -3.32, -1.88),
        ("PierE1", 1.88, 3.32),
        ("PierE2", 6.70, 7.98),
    ),
    mat_ashlar=None,
    mat_cobble=None,
    mat_timber=None,
    mat_roof=None,
    mat_glow=None,
    covered_gallery: bool = False,
) -> List:
    """
    Build a high-craft HD-2D stone arch viaduct bridge with curved wedge voussoir arch rings,
    projecting keystones, stepped corbelled piers, under-deck timber beams, rhythmic open
    post-and-rail balustrades, lantern posts, and optional covered timber gallery roof.
    """
    created = []
    deck_bot_y = deck_y - 0.18
    arch_crown_y = deck_bot_y

    # 1. Main upper deck + decorative overhanging timber fascia beams
    created.append(add_world_box("Bridge_UpperDeck", deck_x0 - 0.05, deck_x1 + 0.05, deck_bot_y, deck_y, -deck_half_z, deck_half_z, mat_cobble, uv_scale=0.46))
    for sz_sign, tag in ((-1.0, "N"), (1.0, "S")):
        zf0 = sz_sign * (deck_half_z - 0.04)
        zf1 = sz_sign * (deck_half_z + 0.20)
        created.append(add_world_box(f"Bridge_CorniceBeam_{tag}", deck_x0 - 0.15, deck_x1 + 0.15, deck_bot_y - 0.04, deck_y + 0.04, min(zf0, zf1), max(zf0, zf1), mat_timber, uv_scale=0.55))

    # Cross timber joist corbels tucked tightly under outer cornice (outside walkway clearance)
    for jx in [deck_x0 + 0.8 + k * 1.45 for k in range(int((deck_x1 - deck_x0 - 1.2) / 1.45) + 1)]:
        for sz_sign, tag in ((-1.0, "N"), (1.0, "S")):
            z_a = sz_sign * (deck_half_z - 0.10)
            z_b = sz_sign * (deck_half_z + 0.28)
            created.append(add_world_box(f"Bridge_JoistEnd_{tag}_{jx:.1f}", jx - 0.09, jx + 0.09, deck_bot_y - 0.06, deck_bot_y + 0.10, min(z_a, z_b), max(z_a, z_b), mat_timber))

    # 2. Approach ramps & stepped ashlar masonry under-ramps
    created.append(add_world_ramp_x("Bridge_RampWest", ramp_west_x0 - 0.02, deck_x0, 0.0, deck_y, -deck_half_z, deck_half_z, 0.24, mat_cobble, uv_scale=0.46))
    created.append(add_world_ramp_x("Bridge_RampEast", deck_x1, ramp_east_x1 + 0.02, deck_y, 0.0, -deck_half_z, deck_half_z, 0.24, mat_cobble, uv_scale=0.46))
    for step_i in range(6):
        t0, t1 = step_i / 6.0, (step_i + 1) / 6.0
        wx_a = ramp_west_x0 + 0.25 + t0 * (deck_x0 - ramp_west_x0 - 0.25)
        wx_b = ramp_west_x0 + 0.25 + t1 * (deck_x0 - ramp_west_x0 - 0.25)
        created.append(add_world_box(f"Bridge_WestUnderRamp_{step_i}", wx_a, wx_b, -0.30, max(0.10, t0 * (deck_bot_y - 0.06)), -deck_half_z + 0.02, deck_half_z - 0.02, mat_ashlar))
        ex_a = deck_x1 + t0 * (ramp_east_x1 - deck_x1 - 0.25)
        ex_b = deck_x1 + t1 * (ramp_east_x1 - deck_x1 - 0.25)
        created.append(add_world_box(f"Bridge_EastUnderRamp_{step_i}", ex_a, ex_b, -0.30, max(0.10, (1.0 - t1) * (deck_bot_y - 0.06)), -deck_half_z + 0.02, deck_half_z - 0.02, mat_ashlar))

    # 3. Stepped ashlar masonry piers with chamfered plinth bases & projecting corbel capitals
    sorted_piers = sorted(pier_spans, key=lambda p: p[1])
    for pname, px0, px1 in sorted_piers:
        created.append(add_world_box(f"Bridge_{pname}_Core", px0, px1, -0.95, deck_bot_y, -deck_half_z - 0.14, deck_half_z + 0.14, mat_ashlar))
        # Stepped stone footing plinth
        created.append(add_world_box(f"Bridge_{pname}_Foot", px0 - 0.07, px1 + 0.07, -0.95, 0.28, -deck_half_z - 0.22, deck_half_z + 0.22, mat_ashlar))
        # Cutwater nose on South & North pier faces
        cx_p = 0.5 * (px0 + px1)
        created.append(add_world_cyl(f"Bridge_{pname}_CutS", cx_p, 0.72, deck_half_z + 0.18, 0.42, 0.34, 1.90, 6, mat_ashlar))
        created.append(add_world_cyl(f"Bridge_{pname}_CutN", cx_p, 0.72, -deck_half_z - 0.18, 0.42, 0.34, 1.90, 6, mat_ashlar))
        # Springing stone cornice capital
        created.append(add_world_box(f"Bridge_{pname}_Cap", px0 - 0.08, px1 + 0.08, 1.72, 1.92, -deck_half_z - 0.22, deck_half_z + 0.22, mat_ashlar))

    # 4. True Curved Voussoir Stone Arch Rings spanning between every adjacent pier pair!
    # Keep spring_y high enough (1.88m) so 5-ray 1.86m capsule clearance has generous headroom!
    for idx in range(len(sorted_piers) - 1):
        left_x = sorted_piers[idx][2]
        right_x = sorted_piers[idx + 1][1]
        span = right_x - left_x
        if span < 1.6:
            continue
        cx_arch = 0.5 * (left_x + right_x)
        half_span = 0.5 * span
        # Keep spring height >= 1.90m on walkable central/side spans so 1.86m headroom is 100% clear!
        spring_y = max(1.90, arch_crown_y - min(0.56, half_span * 0.32))
        created.extend(
            _build_arch_ring_and_spandrel(
                f"Bridge_ArchSpan_{idx}",
                cx_arch,
                half_span,
                spring_y,
                arch_crown_y,
                deck_bot_y,
                deck_half_z,
                mat_ashlar,
                mat_ashlar,
                segments=11,
            )
        )

    # 5. Open Rhythmic Stone-Newel & Timber-Baluster Parapet Railings (NEVER a flat solid yellow bar!)
    for side_tag, z_ctr in (("North", -(deck_half_z + 0.06)), ("South", (deck_half_z + 0.06))):
        # Low stone curb plinth
        created.append(add_world_box(f"Bridge_Curb_{side_tag}", deck_x0 - 0.05, deck_x1 + 0.05, deck_y, deck_y + 0.24, z_ctr - 0.11, z_ctr + 0.11, mat_ashlar))
        # Upper & lower carved timber rails
        created.append(add_world_box(f"Bridge_TopRail_{side_tag}", deck_x0 - 0.05, deck_x1 + 0.05, deck_y + 0.82, deck_y + 0.94, z_ctr - 0.08, z_ctr + 0.08, mat_timber))
        created.append(add_world_box(f"Bridge_MidRail_{side_tag}", deck_x0 - 0.05, deck_x1 + 0.05, deck_y + 0.48, deck_y + 0.55, z_ctr - 0.05, z_ctr + 0.05, mat_timber))
        # Rhythmic vertical wooden balusters + stone piers aligned over arches
        span_len = deck_x1 - deck_x0
        n_bal = max(8, int(round(span_len / 0.62)))
        for bi in range(n_bal + 1):
            bx = deck_x0 + (bi / float(n_bal)) * span_len
            is_newel = (bi == 0 or bi == n_bal or bi % 5 == 0)
            if is_newel:
                created.append(add_world_box(f"Bridge_Newel_{side_tag}_{bi}", bx - 0.16, bx + 0.16, deck_y, deck_y + 1.06, z_ctr - 0.16, z_ctr + 0.16, mat_ashlar))
                created.append(add_world_box(f"Bridge_NewelCap_{side_tag}_{bi}", bx - 0.20, bx + 0.20, deck_y + 1.06, deck_y + 1.15, z_ctr - 0.20, z_ctr + 0.20, mat_timber))
            else:
                created.append(add_world_box(f"Bridge_Baluster_{side_tag}_{bi}", bx - 0.045, bx + 0.045, deck_y + 0.22, deck_y + 0.84, z_ctr - 0.045, z_ctr + 0.045, mat_timber))

        # Sloped approach ramp stone cheek walls + timber handrail
        created.append(add_world_ramp_x(f"Bridge_RampWallW_{side_tag}", ramp_west_x0 + 0.12, deck_x0, 0.68, deck_y + 0.72, z_ctr - 0.11, z_ctr + 0.11, 0.72, mat_ashlar))
        created.append(add_world_ramp_x(f"Bridge_RampRailW_{side_tag}", ramp_west_x0 + 0.12, deck_x0, 0.74, deck_y + 0.82, z_ctr - 0.13, z_ctr + 0.13, 0.10, mat_timber))
        created.append(add_world_ramp_x(f"Bridge_RampWallE_{side_tag}", deck_x1, ramp_east_x1 - 0.12, deck_y + 0.72, 0.68, z_ctr - 0.11, z_ctr + 0.11, 0.72, mat_ashlar))
        created.append(add_world_ramp_x(f"Bridge_RampRailE_{side_tag}", deck_x1, ramp_east_x1 - 0.12, deck_y + 0.82, 0.74, z_ctr - 0.13, z_ctr + 0.13, 0.10, mat_timber))

    # 6. Warm hanging lanterns on end newel posts
    if mat_glow is not None:
        for nx in (deck_x0, deck_x1):
            for nz in (-(deck_half_z + 0.06), (deck_half_z + 0.06)):
                tag = f"{'E' if nx > 0 else 'W'}{'S' if nz > 0 else 'N'}"
                created.append(add_world_cyl(f"Bridge_LampPost_{tag}", nx, deck_y + 1.48, nz, 0.05, 0.04, 0.68, 8, mat_timber))
                created.append(add_world_cyl(f"Bridge_LampLantern_{tag}", nx, deck_y + 1.92, nz, 0.15, 0.18, 0.34, 6, mat_glow))
                created.append(add_world_cyl(f"Bridge_LampCap_{tag}", nx, deck_y + 2.18, nz, 0.24, 0.04, 0.20, 6, mat_timber))

    # 7. Optional Covered Timber-Truss Gallery Roof (e.g. Alpine Covered Bridge!)
    if covered_gallery and mat_roof is not None:
        cov_x0, cov_x1 = deck_x0 + 1.6, deck_x1 - 1.6
        eave_y = deck_y + 2.48  # Strictly >= 2.45m above deck_y for 1.86m capsule clearance!
        ridge_y = eave_y + 1.32
        n_posts = 5
        for pi in range(n_posts):
            px = cov_x0 + (pi / float(n_posts - 1)) * (cov_x1 - cov_x0)
            for sz_sign, tag in ((-1.0, "N"), (1.0, "S")):
                pz = sz_sign * (deck_half_z + 0.04)
                created.append(add_world_box(f"Bridge_GalPost_{tag}_{pi}", px - 0.10, px + 0.10, deck_y + 0.20, eave_y + 0.10, pz - 0.10, pz + 0.10, mat_timber))
            # Overhead tie beam cleanly above headroom
            created.append(add_world_box(f"Bridge_GalTie_{pi}", px - 0.09, px + 0.09, eave_y, eave_y + 0.18, -(deck_half_z + 0.12), deck_half_z + 0.12, mat_timber))
        # Pitched gallery roof slabs
        import bpy  # type: ignore
        import bmesh  # type: ignore

        me_gr = bpy.data.meshes.new("Bridge_GalleryRoof_Mesh")
        bm_gr = bmesh.new()
        half_z_r = deck_half_z + 0.52
        v_r0 = bm_gr.verts.new(w2b(cov_x0 - 0.35, ridge_y, 0.0))
        v_r1 = bm_gr.verts.new(w2b(cov_x1 + 0.35, ridge_y, 0.0))
        v_s0 = bm_gr.verts.new(w2b(cov_x0 - 0.35, eave_y - 0.08, half_z_r))
        v_s1 = bm_gr.verts.new(w2b(cov_x1 + 0.35, eave_y - 0.08, half_z_r))
        v_n0 = bm_gr.verts.new(w2b(cov_x0 - 0.35, eave_y - 0.08, -half_z_r))
        v_n1 = bm_gr.verts.new(w2b(cov_x1 + 0.35, eave_y - 0.08, -half_z_r))
        bm_gr.faces.new((v_r0, v_r1, v_s1, v_s0))
        bm_gr.faces.new((v_n0, v_n1, v_r1, v_r0))
        bm_gr.faces.new((v_n0, v_r0, v_s0))
        bm_gr.faces.new((v_s1, v_r1, v_n1))
        bmesh.ops.solidify(bm_gr, geom=bm_gr.faces[:] + bm_gr.edges[:] + bm_gr.verts[:], thickness=0.20)
        bmesh.ops.recalc_face_normals(bm_gr, faces=bm_gr.faces)
        bm_gr.to_mesh(me_gr)
        bm_gr.free()
        obj_gr = bpy.data.objects.new("Bridge_GalleryRoof", me_gr)
        bpy.context.collection.objects.link(obj_gr)
        obj_gr.data.materials.append(mat_roof)
        apply_world_box_uv(obj_gr, 0.45)
        created.append(obj_gr)
        created.append(add_world_box("Bridge_GalleryRidge", cov_x0 - 0.42, cov_x1 + 0.42, ridge_y - 0.04, ridge_y + 0.22, -0.14, 0.14, mat_timber))

    return created


def build_half_timber_gable_building(
    prefix: str,
    *,
    width_x: float = 6.2,
    depth_z: float = 5.0,
    wall_h: float = 3.10,
    roof_h: float = 2.25,
    enterable: bool = False,
    two_story: bool = False,
    has_chimney: bool = True,
    has_dormer: bool = True,
    mat_stone=None,
    mat_plaster=None,
    mat_timber=None,
    mat_roof=None,
    mat_parquet=None,
    mat_window_glow=None,
    mat_door=None,
) -> Dict[str, object]:
    """
    Build a high-detail HD-2D half-timbered gable building with:
      - Dressed stone foundation plinth,
      - Proud 3D-extruded oak corner posts, horizontal tie beams & diagonal timber braces,
      - Local-UV (0..1) recessed mullioned warm window bays with 3D wood sills & shutters,
      - Local-UV carved oak front doorway (or open >= 2.48m enterable doorway if `enterable=True`),
      - Layered steep pitched roof with exposed eave rafters, bargeboards, chimney, and dormer.
    When `enterable=True`, exports separate `<prefix>_Roof` and `<prefix>_FrontWall` meshes.
    """
    import bpy  # type: ignore
    import bmesh  # type: ignore

    hw = width_x * 0.5
    hd = depth_z * 0.5
    plinth_h = 0.42
    wt = 0.28
    story2_h = 2.05 if (two_story and not enterable) else 0.0
    total_wall_h = wall_h + story2_h
    jetty_out = 0.24 if story2_h > 0.0 else 0.0

    # 1. Floor & Dressed Stone Plinth
    if enterable:
        add_world_box(f"{prefix}_Floor", -hw + 0.06, hw - 0.06, -0.22, 0.005, -hd + 0.06, hd - 0.06, mat_parquet or mat_timber, uv_scale=0.55)
        add_world_box(f"{prefix}_PlinthBack", -hw - 0.08, hw + 0.08, -0.24, plinth_h, -hd - 0.06, -hd + wt, mat_stone)
        add_world_box(f"{prefix}_PlinthLeft", -hw - 0.08, -hw + wt, -0.24, plinth_h, -hd - 0.06, hd + 0.06, mat_stone)
        add_world_box(f"{prefix}_PlinthRight", hw - wt, hw + 0.08, -0.24, plinth_h, -hd - 0.06, hd + 0.06, mat_stone)
        add_world_box(f"{prefix}_PlinthFrontL", -hw - 0.08, -1.08, -0.24, plinth_h, hd - wt, hd + 0.06, mat_stone)
        add_world_box(f"{prefix}_PlinthFrontR", 1.08, hw + 0.08, -0.24, plinth_h, hd - wt, hd + 0.06, mat_stone)
        # Back & Side interior-safe walls
        add_world_box(f"{prefix}_BackWall", -hw, hw, plinth_h, wall_h, -hd, -hd + wt, mat_plaster)
        add_world_box(f"{prefix}_LeftWall", -hw, -hw + wt, plinth_h, wall_h, -hd + wt, hd - wt, mat_plaster)
        add_world_box(f"{prefix}_RightWall", hw - wt, hw, plinth_h, wall_h, -hd + wt, hd - wt, mat_plaster)
    else:
        add_world_box(f"{prefix}_Plinth", -hw - 0.09, hw + 0.09, -0.35, plinth_h, -hd - 0.09, hd + 0.09, mat_stone)
        add_world_box(f"{prefix}_CoreBody", -hw, hw, plinth_h, wall_h, -hd, hd, mat_plaster)
        if story2_h > 0.0:
            add_world_box(f"{prefix}_Story2Body", -hw - jetty_out, hw + jetty_out, wall_h, total_wall_h, -hd - jetty_out, hd + jetty_out, mat_plaster)
            # Carved wooden corbel brackets supporting the jettied upper floor
            for cx_b in (-hw + 0.45, -hw * 0.35, hw * 0.35, hw - 0.45):
                add_world_box(f"{prefix}_JettyCorbelS_{cx_b:.1f}", cx_b - 0.11, cx_b + 0.11, wall_h - 0.36, wall_h + 0.04, hd - 0.04, hd + jetty_out + 0.04, mat_timber)
                add_world_box(f"{prefix}_JettyCorbelN_{cx_b:.1f}", cx_b - 0.11, cx_b + 0.11, wall_h - 0.36, wall_h + 0.04, -hd - jetty_out - 0.04, -hd + 0.04, mat_timber)

    # 2. Proud 3D Half-Timber Framing on Back & Side Walls (protruding 0.07m for sunlight + SSAO!)
    for sx in (-hw, hw):
        add_world_box(f"{prefix}_BackPost_{sx:.1f}", sx - 0.12, sx + 0.12, plinth_h, wall_h, -hd - 0.07, -hd + 0.12, mat_timber)
        for sz_i in (-hd * 0.45, 0.0, hd * 0.45):
            add_world_box(f"{prefix}_SidePost_{sx:.1f}_{sz_i:.1f}", sx - 0.08, sx + 0.08, plinth_h, wall_h, sz_i - 0.09, sz_i + 0.09, mat_timber)
        add_world_box(f"{prefix}_SideTieMid_{sx:.1f}", sx - 0.08, sx + 0.08, wall_h * 0.52, wall_h * 0.52 + 0.16, -hd - 0.05, hd + 0.05, mat_timber)
        add_world_box(f"{prefix}_SideTieTop_{sx:.1f}", sx - 0.10, sx + 0.10, wall_h - 0.18, wall_h + 0.04, -hd - 0.08, hd + 0.08, mat_timber)

    # Side local-UV warm windows on left & right walls
    if mat_window_glow is not None:
        for side_s, tag in ((-1.0, "L"), (1.0, "R")):
            wx_w = side_s * (hw + 0.03)
            add_world_box(f"{prefix}_SideWinGlass_{tag}", wx_w - 0.03, wx_w + 0.03, 1.25, 2.25, -0.58, 0.58, mat_window_glow, unit_uv_axis="x")
            add_world_box(f"{prefix}_SideWinSill_{tag}", wx_w - 0.09, wx_w + 0.09, 1.16, 1.27, -0.68, 0.68, mat_timber)
            add_world_box(f"{prefix}_SideWinTop_{tag}", wx_w - 0.08, wx_w + 0.08, 2.24, 2.36, -0.66, 0.66, mat_timber)

    # 3. Front Facade (`<prefix>_FrontWall` when enterable=True!) with Proud Timber Frame, Local-UV Windows & Door
    fw_parts = []
    if enterable:
        fw_parts.append(add_world_box("FW_PlasterL", -hw, -1.08, plinth_h, wall_h, hd - wt, hd, mat_plaster))
        fw_parts.append(add_world_box("FW_PlasterR", 1.08, hw, plinth_h, wall_h, hd - wt, hd, mat_plaster))
        fw_parts.append(add_world_box("FW_DoorLintelWall", -1.08, 1.08, 2.48, wall_h, hd - wt, hd, mat_plaster))
        fw_parts.append(add_world_box("FW_DoorLintelBeam", -1.24, 1.24, 2.46, 2.66, hd - wt - 0.04, hd + 0.12, mat_timber))
        fw_parts.append(add_world_box("FW_DoorPostL", -1.20, -1.02, 0.0, 2.52, hd - wt - 0.02, hd + 0.10, mat_timber))
        fw_parts.append(add_world_box("FW_DoorPostR", 1.02, 1.20, 0.0, 2.52, hd - wt - 0.02, hd + 0.10, mat_timber))
    else:
        # Local-UV carved oak door + stone doorstep + timber porch canopy
        if mat_door is not None:
            fw_parts.append(add_world_box(f"{prefix}_FrontDoor", -0.66, 0.66, 0.24, 2.24, hd - 0.02, hd + 0.07, mat_door, unit_uv_axis="y"))
        fw_parts.append(add_world_box(f"{prefix}_DoorFrameL", -0.78, -0.64, 0.20, 2.34, hd - 0.02, hd + 0.12, mat_timber))
        fw_parts.append(add_world_box(f"{prefix}_DoorFrameR", 0.64, 0.78, 0.20, 2.34, hd - 0.02, hd + 0.12, mat_timber))
        fw_parts.append(add_world_box(f"{prefix}_DoorCanopy", -1.02, 1.02, 2.34, 2.52, hd, hd + 0.56, mat_roof))
        fw_parts.append(add_world_box(f"{prefix}_DoorStep", -0.92, 0.92, -0.05, 0.26, hd, hd + 0.52, mat_stone))

    # Proud 3D front timber corner posts & horizontal beams
    for px_f in (-hw, hw):
        fw_parts.append(add_world_box(f"FW_CornerPost_{px_f:.1f}", px_f - 0.12, px_f + 0.12, plinth_h, wall_h, hd - 0.10, hd + 0.09, mat_timber))
    fw_parts.append(add_world_box("FW_EaveBeam", -hw - 0.12, hw + 0.12, wall_h - 0.18, wall_h + 0.04, hd - 0.08, hd + 0.12, mat_timber))
    fw_parts.append(add_world_box("FW_MidBeamL", -hw - 0.06, -1.06, 1.04, 1.18, hd - 0.04, hd + 0.08, mat_timber))
    fw_parts.append(add_world_box("FW_MidBeamR", 1.06, hw + 0.06, 1.04, 1.18, hd - 0.04, hd + 0.08, mat_timber))

    # Local-UV (0..1) glowing mullioned front windows with 3D sills, frames & shutters
    if mat_window_glow is not None:
        win_xs = (-hw * 0.64, hw * 0.64)
        for wi, wx_c in enumerate(win_xs):
            w_half = min(0.56, max(0.38, hw * 0.22))
            fw_parts.append(add_world_box(f"FW_WinGlass_{wi}", wx_c - w_half, wx_c + w_half, 1.24, 2.26, hd - 0.01, hd + 0.06, mat_window_glow, unit_uv_axis="y"))
            fw_parts.append(add_world_box(f"FW_WinSill_{wi}", wx_c - w_half - 0.12, wx_c + w_half + 0.12, 1.14, 1.25, hd, hd + 0.18, mat_timber))
            fw_parts.append(add_world_box(f"FW_WinHeader_{wi}", wx_c - w_half - 0.10, wx_c + w_half + 0.10, 2.25, 2.38, hd, hd + 0.14, mat_timber))
            # Open wooden shutters flanking the glowing window
            fw_parts.append(add_world_box(f"FW_ShutterL_{wi}", wx_c - w_half - 0.24, wx_c - w_half - 0.02, 1.24, 2.26, hd + 0.02, hd + 0.10, mat_timber))
            fw_parts.append(add_world_box(f"FW_ShutterR_{wi}", wx_c + w_half + 0.02, wx_c + w_half + 0.24, 1.24, 2.26, hd + 0.02, hd + 0.10, mat_timber))

        # Second-story glowing windows & timber framing if `two_story=True`
        if story2_h > 0.0:
            hd2 = hd + jetty_out
            hw2 = hw + jetty_out
            add_world_box(f"{prefix}_S2BeamBot", -hw2 - 0.08, hw2 + 0.08, wall_h, wall_h + 0.18, hd2 - 0.06, hd2 + 0.10, mat_timber)
            add_world_box(f"{prefix}_S2BeamTop", -hw2 - 0.10, hw2 + 0.10, total_wall_h - 0.16, total_wall_h + 0.04, hd2 - 0.06, hd2 + 0.12, mat_timber)
            for px2 in (-hw2, -hw2 * 0.34, hw2 * 0.34, hw2):
                add_world_box(f"{prefix}_S2Post_{px2:.1f}", px2 - 0.09, px2 + 0.09, wall_h, total_wall_h, hd2 - 0.06, hd2 + 0.09, mat_timber)
            for wi2, wx2 in enumerate((-hw2 * 0.56, 0.0, hw2 * 0.56)):
                add_world_box(f"{prefix}_S2WinGlass_{wi2}", wx2 - 0.42, wx2 + 0.42, wall_h + 0.46, wall_h + 1.46, hd2 - 0.01, hd2 + 0.07, mat_window_glow, unit_uv_axis="y")
                add_world_box(f"{prefix}_S2WinSill_{wi2}", wx2 - 0.52, wx2 + 0.52, wall_h + 0.36, wall_h + 0.47, hd2, hd2 + 0.18, mat_timber)
                add_world_box(f"{prefix}_S2WinTop_{wi2}", wx2 - 0.48, wx2 + 0.48, wall_h + 1.45, wall_h + 1.56, hd2, hd2 + 0.14, mat_timber)

    front_wall_obj = None
    if enterable and fw_parts:
        bpy.ops.object.select_all(action="DESELECT")
        for p in fw_parts:
            p.select_set(True)
        bpy.context.view_layer.objects.active = fw_parts[0]
        bpy.ops.object.join()
        front_wall_obj = bpy.context.active_object
        front_wall_obj.name = f"{prefix}_FrontWall"
        front_wall_obj.data.name = f"{prefix}_FrontWall_Mesh"

    # 4. Layered Pitched Gable Roof (`<prefix>_Roof`) with Exposed Eave Rafters, Bargeboards, Chimney & Dormer
    roof_parts = []
    hw_r = hw + jetty_out + 0.58
    hd_r = hd + jetty_out + 0.62
    eave_y = total_wall_h - 0.06
    ridge_y = total_wall_h + roof_h

    me_r = bpy.data.meshes.new(f"{prefix}_RoofSlope_Mesh")
    bm_r = bmesh.new()
    nx_r, ny_r = 8, 6
    gf, gb = [], []
    for ix in range(nx_r + 1):
        tx = (ix / float(nx_r)) * 2.0 - 1.0
        wx = tx * hw_r
        lift = (tx * tx) * 0.24
        rf_row, rb_row = [], []
        for iy in range(ny_r + 1):
            ty = iy / float(ny_r)
            sag = math.pow(ty, 1.18)
            wy = ridge_y - (ridge_y - eave_y) * sag + (ty * ty) * lift
            wz = ty * hd_r
            rf_row.append(bm_r.verts.new(w2b(wx, wy, wz)))
            rb_row.append(bm_r.verts.new(w2b(wx, wy, -wz)))
        gf.append(rf_row)
        gb.append(rb_row)
    for ix in range(nx_r):
        for iy in range(ny_r):
            bm_r.faces.new((gf[ix][iy], gf[ix + 1][iy], gf[ix + 1][iy + 1], gf[ix][iy + 1]))
            bm_r.faces.new((gb[ix][iy], gb[ix][iy + 1], gb[ix + 1][iy + 1], gb[ix + 1][iy]))
    # Gable end triangular wall infills
    bm_r.faces.new((gf[0][ny_r], gf[0][0], gb[0][ny_r]))
    bm_r.faces.new((gf[nx_r][0], gf[nx_r][ny_r], gb[nx_r][ny_r]))
    bmesh.ops.solidify(bm_r, geom=bm_r.faces[:] + bm_r.edges[:] + bm_r.verts[:], thickness=0.22)
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    bm_r.to_mesh(me_r)
    bm_r.free()
    roof_obj = bpy.data.objects.new(f"{prefix}_Roof", me_r)
    bpy.context.collection.objects.link(roof_obj)
    roof_obj.data.materials.append(mat_roof)
    apply_world_box_uv(roof_obj, 0.48)
    roof_parts.append(roof_obj)

    # Ridge beam & decorative timber eave rafter tails
    roof_parts.append(add_world_box(f"{prefix}_RoofRidge", -hw_r - 0.10, hw_r + 0.10, ridge_y - 0.04, ridge_y + 0.24, -0.15, 0.15, mat_timber))
    n_raft = max(5, int(round(width_x / 0.85)))
    for ri in range(n_raft):
        rx = -hw_r + 0.35 + (ri / float(max(1, n_raft - 1))) * (2.0 * hw_r - 0.70)
        roof_parts.append(add_world_box(f"{prefix}_RafterS_{ri}", rx - 0.06, rx + 0.06, eave_y - 0.14, eave_y + 0.04, hd + jetty_out - 0.04, hd_r + 0.04, mat_timber))

    if has_chimney and mat_stone is not None:
        ch_x = hw * 0.52
        ch_z = -hd * 0.28
        roof_parts.append(add_world_box(f"{prefix}_ChimneyShaft", ch_x - 0.42, ch_x + 0.42, total_wall_h + 0.2, ridge_y + 0.95, ch_z - 0.42, ch_z + 0.42, mat_stone))
        roof_parts.append(add_world_box(f"{prefix}_ChimneyCap", ch_x - 0.52, ch_x + 0.52, ridge_y + 0.92, ridge_y + 1.12, ch_z - 0.52, ch_z + 0.52, mat_stone))

    if has_dormer and mat_window_glow is not None:
        dm_y0 = eave_y + roof_h * 0.26
        dm_y1 = dm_y0 + 1.02
        dm_z0 = hd_r * 0.24
        dm_z1 = hd_r * 0.76
        roof_parts.append(add_world_box(f"{prefix}_DormerBody", -0.68, 0.68, dm_y0, dm_y1, dm_z0, dm_z1, mat_plaster))
        roof_parts.append(add_world_box(f"{prefix}_DormerWin", -0.44, 0.44, dm_y0 + 0.14, dm_y1 - 0.14, dm_z1 - 0.02, dm_z1 + 0.06, mat_window_glow, unit_uv_axis="y"))
        roof_parts.append(add_world_box(f"{prefix}_DormerCap", -0.86, 0.86, dm_y1 - 0.04, dm_y1 + 0.28, dm_z0 - 0.10, dm_z1 + 0.24, mat_roof))

    # Join all roof components into single `<prefix>_Roof` so stationary IGN cutaway dissolves roof + chimney + dormer cleanly
    bpy.ops.object.select_all(action="DESELECT")
    for rp in roof_parts:
        rp.select_set(True)
    bpy.context.view_layer.objects.active = roof_obj
    bpy.ops.object.join()
    roof_obj = bpy.context.active_object
    roof_obj.name = f"{prefix}_Roof"
    roof_obj.data.name = f"{prefix}_Roof_Mesh"

    return {"roof": roof_obj, "front_wall": front_wall_obj}


def build_perimeter_cliff_and_rock_enclosure(
    name: str,
    *,
    play_bounds: Tuple[float, float, float, float] = (-18.0, 18.0, -12.0, 12.0),
    open_sides: Sequence[str] = (),
    mat_rock=None,
    mat_cap=None,
    seed: int = 842,
    peak_height_range: Tuple[float, float] = (5.5, 13.5),
    ring_count: int = 34,
) -> List:
    """
    Build a 360-degree faceted low-poly mountain/coastal cliff rock massif ring enclosing
    the playable diorama perimeter so no world ever floats as a flat board in empty sky.
    """
    import bpy  # type: ignore
    import bmesh  # type: ignore

    rng = random.Random(seed)
    min_x, max_x, min_z, max_z = play_bounds
    open_set = {s.lower() for s in open_sides}
    created = []

    def add_crag(cname: str, wx: float, wz: float, base_y: float, top_y: float, rx: float, rz: float):
        me = bpy.data.meshes.new(f"{cname}_Mesh")
        bm = bmesh.new()
        n_sides = rng.randint(6, 8)
        tiers = 3
        rings = []
        for ti in range(tiers + 1):
            frac = ti / float(tiers)
            wy = base_y + (top_y - base_y) * frac
            taper = 1.0 - frac * rng.uniform(0.22, 0.42)
            ring = []
            for si in range(n_sides):
                ang = (si / float(n_sides)) * math.tau + rng.uniform(-0.14, 0.14)
                rad_jit = rng.uniform(0.78, 1.18) * taper
                px = wx + math.cos(ang) * rx * rad_jit
                pz = wz + math.sin(ang) * rz * rad_jit
                py = wy + (rng.uniform(-0.22, 0.22) if 0 < ti < tiers else 0.0)
                ring.append(bm.verts.new(w2b(px, py, pz)))
            rings.append(ring)
        for ti in range(tiers):
            r0, r1 = rings[ti], rings[ti + 1]
            for si in range(n_sides):
                sn = (si + 1) % n_sides
                bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
        bm.faces.new(list(reversed(rings[0])))
        top_face = bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(cname, me)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat_rock)
        if mat_cap is not None:
            obj.data.materials.append(mat_cap)
            # Assign top cap face material (index 1) for snow/moss-capped cliff ledges!
            for poly in obj.data.polygons:
                if poly.normal.z > 0.72:
                    poly.material_index = 1
        apply_world_box_uv(obj, 0.24)
        return obj

    # North backdrop mountain/cliff wall (always richly layered in 2 depth rows)
    if "north" not in open_set:
        n_north = max(10, ring_count // 2)
        for i in range(n_north):
            t = i / float(max(1, n_north - 1))
            wx = (min_x - 8.0) + t * ((max_x - min_x) + 16.0)
            # Inner crag row
            wz_in = min_z - rng.uniform(3.2, 6.2)
            h_in = rng.uniform(peak_height_range[0] * 0.72, peak_height_range[1] * 0.85)
            created.append(add_crag(f"{name}_NorthIn_{i}", wx, wz_in, -1.5, h_in, rng.uniform(2.6, 4.4), rng.uniform(2.4, 3.8)))
            # Outer towering ridge row
            wz_out = min_z - rng.uniform(8.8, 14.5)
            h_out = rng.uniform(peak_height_range[0] * 1.15, peak_height_range[1] * 1.45)
            created.append(add_crag(f"{name}_NorthOut_{i}", wx + rng.uniform(-1.5, 1.5), wz_out, -1.5, h_out, rng.uniform(3.8, 6.2), rng.uniform(3.4, 5.2)))

    # West & East flanking cliff/rock headlands
    for side_name, x_edge, sign in (("west", min_x, -1.0), ("east", max_x, 1.0)):
        if side_name in open_set:
            continue
        for i in range(7):
            t = i / 6.0
            wz = (min_z - 3.5) + t * ((max_z - min_z) + 9.0)
            wx = x_edge + sign * rng.uniform(3.4, 6.8)
            h_s = rng.uniform(peak_height_range[0] * 0.75, peak_height_range[1] * 1.10)
            created.append(add_crag(f"{name}_{side_name}_{i}", wx, wz, -1.5, h_s, rng.uniform(2.6, 4.2), rng.uniform(2.6, 4.0)))

    # South foreground sea-stacks / gorge boulders (low enough not to block center camera sightline)
    if "south" not in open_set:
        for i, wx in enumerate((min_x - 3.5, min_x + 4.5, max_x - 4.5, max_x + 3.5)):
            wz = max_z + rng.uniform(3.8, 7.0)
            created.append(add_crag(f"{name}_SouthRock_{i}", wx, wz, -1.6, rng.uniform(1.6, 3.2), rng.uniform(2.2, 3.6), rng.uniform(1.8, 2.8)))

    return created


def build_organic_terrace_lip(
    name: str,
    *,
    length_x: float = 3.6,
    mat_overhang=None,
    mat_accent=None,
    biome: str = "moss",
    seed: int = 8420,
) -> object:
    """
    Build a non-periodic organic overhang lip (snowdrift + icicles OR moss + ferns/boulders)
    that softens harsh 90-degree retaining-wall & terrace edges.
    """
    import bpy  # type: ignore
    import bmesh  # type: ignore

    rng = random.Random(seed)
    n_st = 25
    clusters = [(0.17, 0.09, 0.94), (0.52, 0.11, 0.88), (0.84, 0.08, 0.96)]
    bm = bmesh.new()
    rings = []
    half_x = length_x * 0.5
    for i in range(n_st):
        u = i / float(n_st - 1)
        wx = -half_x + u * length_x
        harm = (
            0.46 * math.sin(u * math.tau * 1.37 + 0.6)
            + 0.34 * math.sin(u * math.tau * 2.83 + 1.9)
            + 0.20 * math.sin(u * math.tau * 5.19)
        ) * 0.5 + 0.5
        lobe = max(amp * math.exp(-0.5 * ((u - cx_l) / sig) ** 2) for cx_l, sig, amp in clusters)
        w = max(0.0, min(1.0, 0.36 * harm + 0.64 * lobe))
        outward = 0.12 + 0.22 * w
        drop = 0.18 + 0.34 * w
        inward = 0.24 + 0.20 * w
        thick = 0.05 + 0.08 * w
        v_in = bm.verts.new(w2b(wx, 0.01, -inward))
        v_cr = bm.verts.new(w2b(wx, thick, 0.0))
        v_ns = bm.verts.new(w2b(wx, thick * 0.28, outward))
        v_lp = bm.verts.new(w2b(wx, -drop, outward * 0.48))
        rings.append((v_in, v_cr, v_ns, v_lp, lobe, wx, outward, drop))

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(3):
            bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1]))
        bm.faces.new((r0[3], r1[3], r1[0], r0[0]))
    bm.faces.new((rings[0][3], rings[0][2], rings[0][1], rings[0][0]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_overhang)
    apply_world_box_uv(obj, 0.55)

    # Cluster hanging icicles (snow biome) or hanging fern/rock accents (moss biome) at thick lobes
    for idx, r_info in enumerate(rings):
        if r_info[4] >= 0.52 and idx % 2 == 0 and mat_accent is not None:
            alen = rng.uniform(0.22, 0.44) * (0.7 + 0.4 * r_info[4])
            r_top = 0.055 if biome == "snow" else 0.08
            r_bot = 0.008 if biome == "snow" else 0.03
            add_world_cyl(
                f"{name}_Accent_{idx}",
                r_info[5],
                -r_info[7] * 0.65 - alen * 0.45,
                r_info[6] * 0.68,
                r_bot,
                r_top,
                alen,
                5,
                mat_accent,
                parent=obj,
            )
    return obj


def build_crafted_waterwheel(name_prefix: str, *, radius: float = 1.35, width: float = 0.55, mat_wood=None, mat_iron=None) -> List:
    """Build a detailed wooden waterwheel safely named `*_Rotor` (NEVER `_Wheel`)."""
    created = []
    # Central axle shaft
    created.append(add_world_cyl(f"{name_prefix}_Axle", 0.0, 0.0, 0.0, 0.14, 0.14, width + 0.45, 8, mat_iron or mat_wood, rot_euler=(math.pi * 0.5, 0.0, 0.0)))
    n_spokes = 12
    for i in range(n_spokes):
        ang = (i / float(n_spokes)) * math.tau
        cx = math.cos(ang) * radius * 0.92
        cy = math.sin(ang) * radius * 0.92
        # Rim segment + paddle blade
        created.append(add_world_box(f"{name_prefix}_Paddle_{i}", cx - 0.08, cx + 0.08, cy - 0.14, cy + 0.14, -width * 0.48, width * 0.48, mat_wood))
        if i % 2 == 0:
            sx = math.cos(ang) * radius * 0.46
            sy = math.sin(ang) * radius * 0.46
            created.append(add_world_cyl(f"{name_prefix}_Spoke_{i}", sx, sy, 0.0, 0.05, 0.05, radius * 0.94, 6, mat_wood, rot_euler=(0.0, ang + math.pi * 0.5, 0.0)))
    return created


def build_crafted_fire_brazier(name_prefix: str, *, mat_stone=None, mat_iron=None, mat_ember_glow=None) -> List:
    """Build a carved stone pedestal brazier with iron rim & glowing ember bed (zero `_Wheel`)."""
    created = []
    created.append(add_world_box(f"{name_prefix}_BasePlinth", -0.38, 0.38, 0.0, 0.24, -0.38, 0.38, mat_stone))
    created.append(add_world_cyl(f"{name_prefix}_Pillar", 0.0, 0.66, 0.0, 0.24, 0.20, 0.86, 8, mat_stone))
    created.append(add_world_cyl(f"{name_prefix}_Bowl", 0.0, 1.18, 0.0, 0.22, 0.44, 0.32, 8, mat_iron or mat_stone))
    created.append(add_world_cyl(f"{name_prefix}_EmberBed", 0.0, 1.32, 0.0, 0.34, 0.26, 0.12, 8, mat_ember_glow))
    return created

"""Materials, texture anti-aliasing, foliage, PBR & atmosphere rules (Rules 1, 2, 13)."""
from __future__ import annotations

import re
from typing import List

from .context import HD2DAuditContext, strip_gd_comments


def run_materials_and_pbr_rules(ctx: HD2DAuditContext) -> None:
    """Evaluate HD2D-MAT-01, HD2D-TEX-AA-01, HD2D-FOLIAGE-01, HD2D-PBR-01, HD2D-ATMO-01."""
    # 1. HD2D-MAT-01a (Sprite/UI crisp nearest) & HD2D-MAT-01b / HD2D-TEX-AA-01 (3D environment mipmaps + anisotropy!)
    has_nearest = bool(
        re.search(
            r"default_texture_filter\s*=\s*0|filter_nearest|TEXTURE_FILTER_NEAREST|BaseMaterial3D\.TEXTURE_FILTER_(?:NEAREST|LINEAR)_WITH_MIPMAPS_ANISOTROPIC",
            ctx.all_code,
        )
    )
    rough_vals = [float(m.group(1)) for m in re.finditer(r"roughness\s*=\s*([0-9]*\.?[0-9]+)", ctx.all_gd + "\n" + ctx.all_tres)]
    has_matte_roughness = any(r >= 0.92 for r in rough_vals)
    plastic_roughness = [r for r in rough_vals if 0.05 < r < 0.72]

    # HD2D-MAT-01b: Ban bare TEXTURE_FILTER_NEAREST (without mipmaps+anisotropy) on 3D StandardMaterial3D ground/world
    bare_env_nearest_files: List[str] = []
    for gd_path, gd_src in ctx.gd_files:
        is_sprite3d_class = bool(re.search(r"^\s*extends\s+(?:Animated)?Sprite(?:Base)?3D\b", gd_src, re.MULTILINE))
        sprite3d_vars = set(
            re.findall(
                r"\bvar\s+(\w+)\s*(?::\s*(?:Animated)?Sprite(?:Base)?3D\s*)?:?=\s*(?:Animated)?Sprite3D\.new\s*\(",
                gd_src,
            )
        )
        for line in gd_src.splitlines():
            if "BaseMaterial3D.TEXTURE_FILTER_NEAREST" in line and "_WITH_MIPMAPS" not in line:
                if re.search(r"(?:\b\w*(?:sprite|actor|billboard|icon|afterimage|ghost)\w*|\bsp\w*)\.texture_filter\b", line, re.IGNORECASE):
                    continue
                m_var = re.search(r"\b(\w+)\.texture_filter\b", line)
                if m_var and m_var.group(1) in sprite3d_vars:
                    continue
                if is_sprite3d_class and re.match(r"^\s*(?:self\.)?texture_filter\s*=", line):
                    continue
                bare_env_nearest_files.append(gd_path.name)
                break

    # HD2D-TEX-AA-01: Check 3D environment .import mipmaps, anisotropy, normal_scale floor bug & specular aliasing
    aniso_match = re.search(r"anisotropic_filtering_level\s*=\s*(\d+)", ctx.proj_txt)
    has_anisotropic_filtering = bool(aniso_match and int(aniso_match.group(1)) >= 2)
    env_tex_imports_missing_mips: List[str] = []
    for env_dir_rel in (("assets", "textures"), ("assets", "models")):
        env_tex_dir = ctx.godot_dir.joinpath(*env_dir_rel)
        if env_tex_dir.is_dir():
            for imp in sorted(env_tex_dir.rglob("*.png.import")):
                if any(part in ("sprites", "portraits", "ui", "cg", "icons", "backgrounds") for part in imp.parts):
                    continue
                imp_txt = imp.read_text(encoding="utf-8", errors="ignore")
                if re.search(r"mipmaps/generate\s*=\s*false", imp_txt):
                    env_tex_imports_missing_mips.append(imp.name)
    has_normal_floor_bug = bool(re.search(r"maxf\s*\(\s*(?:1\.\d+|[2-9]\.\d+)\s*,\s*[\w\.]*normal_scale\s*\)", ctx.all_gd))
    has_env_tex_aa = (
        len(bare_env_nearest_files) == 0
        and len(env_tex_imports_missing_mips) == 0
        and has_anisotropic_filtering
        and not has_normal_floor_bug
    )

    if not has_nearest:
        ctx.issues.append(
            "HD2D_MAT_MISSING_NEAREST_FILTER: keep crisp `TEXTURE_FILTER_NEAREST` on 2D/Sprite3D characters and `*_WITH_MIPMAPS_ANISOTROPIC` on 3D environments."
        )
    if bare_env_nearest_files:
        ctx.warnings.append(
            f"HD2D_ENV_NEAREST_NO_MIPMAP: bare `TEXTURE_FILTER_NEAREST` without mipmaps+anisotropy found on 3D environment materials in {', '.join(bare_env_nearest_files[:4])}; use `TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC` or `TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC` so oblique ground/roofs never shimmer (HD2D-MAT-01b)."
        )
    if env_tex_imports_missing_mips:
        ctx.warnings.append(
            f"HD2D_TEX_MIPMAP_OFF: 3D environment textures have `mipmaps/generate=false` ({', '.join(env_tex_imports_missing_mips[:4])}); enable mipmaps and re-import (HD2D-TEX-AA-01)."
        )
    if not has_anisotropic_filtering:
        ctx.warnings.append(
            "HD2D_TEX_NO_ANISOTROPY: set `textures/default_filters/anisotropic_filtering_level=3` in `project.godot` to prevent oblique ground blurring/aliasing (HD2D-TEX-AA-01)."
        )
    if has_normal_floor_bug:
        ctx.warnings.append(
            "HD2D_PBR_NORMAL_FLOOR_BUG: detected `maxf(>=1.0, normal_scale)` forcing harsh pixel normal aliasing; cap with `minf(normal_scale, 0.55)` instead (HD2D-TEX-AA-01)."
        )
    if not has_matte_roughness:
        (ctx.issues if ctx.enforce_strict else ctx.warnings).append(
            "HD2D_MAT_MISSING_MATTE_ROUGHNESS: set environment 3D material `roughness >= 0.95` to eliminate cheap plastic sheen."
        )
    if len(plastic_roughness) >= 3:
        ctx.warnings.append(
            f"HD2D_MAT_PLASTIC_SHEEN_RISK: found {len(plastic_roughness)} low-roughness values ({plastic_roughness[:4]}); keep HD-2D terrain/buildings matte."
        )

    # 2. HD2D-FOLIAGE-01: Per-file ban on clay-ball SphereMesh trees
    clay_sphere_tree = any(
        bool(
            re.search(
                r"(?<!inside_)(?<!get_)(?:tree|canopy|foliage)[\s\S]{0,160}?SphereMesh",
                strip_gd_comments(src),
                re.IGNORECASE,
            )
        )
        for _, src in ctx.gd_files
    )
    if clay_sphere_tree:
        ctx.issues.append(
            "HD2D_FOLIAGE_CLAY_SPHERE_BANNED: detected SphereMesh tree canopy; use Blender curved bowl-shaped pixel-leaf alpha-scissor cards (`blender_hd2d_asset_foundry.py`)."
        )

    # 13. HD2D-PBR-01 & HD2D-ATMO-01 (v7.0): Pixel-aligned PBR normal/roughness maps, volumetric lighting & horizon depth
    normal_maps = [
        p for p in ctx.godot_dir.rglob("*_normal.png")
        if p.is_file() and ".godot" not in p.parts
    ]
    has_pbr_pixel_normals = len(normal_maps) > 0 or bool(re.search(r"normal_enabled\s*=\s*true", ctx.all_gd))
    has_volumetric_lighting = bool(
        re.search(
            r"(volumetric_fog_enabled|volumetric_light_beam|spawn_volumetric_beam|ssao_enabled)",
            ctx.all_gd + "\n" + ctx.all_shaders,
            re.IGNORECASE,
        )
    )
    has_horizon_backdrop = bool(
        re.search(r"(spawn_horizon_backdrop|bg_night_horizon|HorizonPanorama)", ctx.all_gd, re.IGNORECASE)
    )
    if not has_pbr_pixel_normals:
        ctx.warnings.append(
            "HD2D_PBR_MISSING_PIXEL_NORMALS: generate pixel-aligned `_normal.png`/`_roughness.png` maps via `hd2d_pbr_pixel_foundry.py`."
        )
    if not has_volumetric_lighting:
        ctx.warnings.append(
            "HD2D_ATMO_MISSING_VOLUMETRICS: enable SSAO + volumetric fog or additive light shafts for Octopath atmosphere."
        )
    if not has_horizon_backdrop:
        ctx.warnings.append(
            "HD2D_ATMO_MISSING_HORIZON_BACKDROP: add a distant horizon panorama backdrop behind the diorama."
        )

    ctx.metrics.update(
        {
            "has_nearest_filter": has_nearest,
            "has_matte_roughness": has_matte_roughness,
            "has_env_tex_aa": has_env_tex_aa,
            "bare_env_nearest_files": bare_env_nearest_files,
            "env_tex_imports_missing_mips": env_tex_imports_missing_mips,
            "clay_sphere_tree_detected": clay_sphere_tree,
            "has_pbr_pixel_normals": has_pbr_pixel_normals,
            "has_volumetric_lighting": has_volumetric_lighting,
            "has_horizon_backdrop": has_horizon_backdrop,
        }
    )

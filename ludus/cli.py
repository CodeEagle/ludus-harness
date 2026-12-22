#!/usr/bin/env python3
"""LUDUS-HARNESS v8.43.1 Unified CLI (`python3 -m ludus <subcmd>` or `ludus <subcmd>`)."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import __version__

REPO_ROOT = Path(__file__).resolve().parent.parent
GODOT_KITS_DIR = REPO_ROOT / "design_v2" / "runtime" / "godot"
GODOT_SHADERS_DIR = GODOT_KITS_DIR / "shaders"
WEB_KITS_DIR = REPO_ROOT / "design_v2" / "runtime"
MANIFEST_FILENAME = ".ludus_kits_manifest.json"
WEB_MANIFEST_FILENAME = ".ludus_web_kits_manifest.json"

PASSTHROUGH_SCRIPTS: Dict[str, Path] = {
    "godot-build": REPO_ROOT / "design_v2" / "foundry" / "godot_headless_builder.py",
    "godot-gate": REPO_ROOT / "design_v2" / "verifiers" / "hd2d_godot_gate.py",
    "hd2d-web-gate": REPO_ROOT / "design_v2" / "verifiers" / "hd2d_web_gate.py",
    "cinematic-25d-gate": REPO_ROOT / "design_v2" / "verifiers" / "cinematic_25d_gate.py",
    "three-vfx-gate": REPO_ROOT / "design_v2" / "verifiers" / "threejs_vfx_and_diagnostics_gate.py",
    "evidence-gate": REPO_ROOT / "design_v2" / "verifiers" / "evidence_manifest_and_scorecard_gate.py",
    "lookdev-gate": REPO_ROOT / "design_v2" / "verifiers" / "lookdev_ablation_and_purity_gate.py",
    "char-360": REPO_ROOT / "design_v2" / "foundry" / "character_360_pipeline.py",
    "prop-360": REPO_ROOT / "design_v2" / "foundry" / "scene_prop_360_pipeline.py",
    "char-glb": REPO_ROOT / "design_v2" / "foundry" / "blender_character_glb_exporter.py",
    "world-check": REPO_ROOT / "design_v2" / "verifiers" / "hd2d_world_clearance_and_stage_gate.py",
    "parity": REPO_ROOT / "design_v2" / "verifiers" / "hd2d_visual_parity_loop.py",
    "audit": REPO_ROOT / "design_v2" / "verifiers" / "ludus_v6_triangulation_audit.py",
    "dispatch": REPO_ROOT / "design_v2" / "orchestrator" / "ludus_multi_agent_dispatcher.py",
    "v4-gate": REPO_ROOT / "design_v2" / "verifiers" / "ludus_v4_gate.py",
}


def _safe_is_file(path_str: str) -> bool:
    try:
        return Path(path_str).is_file()
    except OSError:
        return False


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_godot_kits() -> Tuple[List[Path], List[Path]]:
    scripts = sorted(GODOT_KITS_DIR.glob("*.gd")) if GODOT_KITS_DIR.is_dir() else []
    shaders = sorted(GODOT_SHADERS_DIR.glob("*.gdshader")) if GODOT_SHADERS_DIR.is_dir() else []
    return scripts, shaders


def _canonical_web_kits() -> List[Path]:
    return sorted(p for p in WEB_KITS_DIR.glob("*.js") if p.is_file()) if WEB_KITS_DIR.is_dir() else []


def _canonical_web_dts() -> List[Path]:
    return sorted(p for p in WEB_KITS_DIR.glob("*.d.ts") if p.is_file()) if WEB_KITS_DIR.is_dir() else []


def _probe_binary(candidates: Sequence[str], version_args: Sequence[str]) -> Dict[str, Any]:
    found: Optional[str] = None
    for cand in candidates:
        if "/" in cand:
            if _safe_is_file(cand):
                found = cand
                break
        else:
            resolved = shutil.which(cand)
            if resolved:
                found = resolved
                break
    if not found:
        return {"available": False, "path": None, "version": None}
    version_out: Optional[str] = None
    try:
        proc = subprocess.run(
            [found, *version_args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        if raw:
            version_out = raw.splitlines()[0].strip()
    except Exception:
        version_out = None
    return {"available": True, "path": found, "version": version_out}


def cmd_sync_godot_kits(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus sync-godot-kits",
        description="Sync or drift-check canonical LUDUS-HARNESS Godot 4 HD-2D runtime scripts & shaders.",
    )
    ap.add_argument("--godot-dir", required=True, help="Target Godot project directory containing scripts/ and shaders/.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="Verify SHA-256 parity against canonical harness kits without modifying target files.",
    )
    args = ap.parse_args(list(argv))

    godot_dir = Path(args.godot_dir).expanduser().resolve()
    scripts, shaders = _canonical_godot_kits()

    if args.check:
        missing: List[str] = []
        drifted: List[str] = []
        checked = 0
        for src in scripts:
            rel = f"scripts/{src.name}"
            dst = godot_dir / "scripts" / src.name
            checked += 1
            if not dst.is_file():
                missing.append(rel)
            elif _sha256_file(dst) != _sha256_file(src):
                drifted.append(rel)
        for src in shaders:
            rel = f"shaders/{src.name}"
            dst = godot_dir / "shaders" / src.name
            checked += 1
            if not dst.is_file():
                missing.append(rel)
            elif _sha256_file(dst) != _sha256_file(src):
                drifted.append(rel)
        in_sync = len(missing) == 0 and len(drifted) == 0
        payload = {
            "mode": "check",
            "harness_version": __version__,
            "godot_dir": str(godot_dir),
            "scripts_count": len(scripts),
            "shaders_count": len(shaders),
            "checked_files": checked,
            "in_sync": in_sync,
            "missing": missing,
            "drifted": drifted,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if in_sync else 1

    scripts_dst = godot_dir / "scripts"
    shaders_dst = godot_dir / "shaders"
    scripts_dst.mkdir(parents=True, exist_ok=True)
    shaders_dst.mkdir(parents=True, exist_ok=True)

    manifest_files: Dict[str, str] = {}
    for src in scripts:
        dst = scripts_dst / src.name
        shutil.copy2(src, dst)
        manifest_files[f"scripts/{src.name}"] = _sha256_file(dst)
    for src in shaders:
        dst = shaders_dst / src.name
        shutil.copy2(src, dst)
        manifest_files[f"shaders/{src.name}"] = _sha256_file(dst)

    manifest = {
        "harness_version": __version__,
        "scripts_count": len(scripts),
        "shaders_count": len(shaders),
        "files": manifest_files,
    }
    manifest_path = godot_dir / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = {
        "mode": "sync",
        "ok": True,
        "harness_version": __version__,
        "godot_dir": str(godot_dir),
        "manifest_path": str(manifest_path),
        "scripts_count": len(scripts),
        "shaders_count": len(shaders),
        "total_files": len(manifest_files),
        "files": manifest_files,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def cmd_sync_web_kits(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus sync-web-kits",
        description="Sync or drift-check canonical LUDUS-HARNESS zero-CDN HTML5 / Three.js WebGL2 runtime JS kits.",
    )
    ap.add_argument("--web-dir", required=True, help="Target Web project directory to receive vendor/ludus/*.js (or --dest-subdir).")
    ap.add_argument(
        "--dest-subdir",
        default=None,
        help="Optional relative vendor subdirectory (default: auto-detect vendor/ludus-runtime if present, else vendor/ludus).",
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="Verify SHA-256 parity and .ludus_web_kits_manifest.json without modifying target files.",
    )
    args = ap.parse_args(list(argv))

    web_dir = Path(args.web_dir).expanduser().resolve()
    if args.dest_subdir:
        dest_subdir = args.dest_subdir.strip("/\\")
    elif (web_dir / "vendor" / "ludus-runtime").is_dir() and not (web_dir / "vendor" / "ludus").is_dir():
        dest_subdir = "vendor/ludus-runtime"
    else:
        dest_subdir = "vendor/ludus"

    web_kits = _canonical_web_kits()
    web_dts = _canonical_web_dts()
    manifest_path = web_dir / WEB_MANIFEST_FILENAME

    if args.check:
        missing: List[str] = []
        drifted: List[str] = []
        checked = 0
        manifest_files_recorded: Dict[str, str] = {}
        manifest_present = manifest_path.is_file()
        if not manifest_present:
            missing.append(WEB_MANIFEST_FILENAME)
        else:
            try:
                manifest_obj = json.loads(manifest_path.read_text(encoding="utf-8"))
                raw_files = manifest_obj.get("files", {})
                if isinstance(raw_files, dict):
                    manifest_files_recorded = {str(k): str(v) for k, v in raw_files.items()}
            except Exception:
                drifted.append(WEB_MANIFEST_FILENAME)

        for src in web_kits:
            rel = f"{dest_subdir}/{src.name}"
            dst = web_dir / dest_subdir / src.name
            checked += 1
            src_hash = _sha256_file(src)
            if not dst.is_file():
                missing.append(rel)
            else:
                dst_hash = _sha256_file(dst)
                if dst_hash != src_hash or (manifest_present and manifest_files_recorded.get(rel) != src_hash):
                    drifted.append(rel)

        in_sync = len(missing) == 0 and len(drifted) == 0
        payload = {
            "mode": "check",
            "harness_version": __version__,
            "web_dir": str(web_dir),
            "dest_subdir": dest_subdir,
            "kits_count": len(web_kits),
            "checked_files": checked,
            "manifest_present": manifest_present,
            "in_sync": in_sync,
            "missing": missing,
            "drifted": drifted,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if in_sync else 1

    vendor_dst = web_dir / dest_subdir
    vendor_dst.mkdir(parents=True, exist_ok=True)

    manifest_files: Dict[str, str] = {}
    for src in web_kits:
        dst = vendor_dst / src.name
        shutil.copy2(src, dst)
        manifest_files[f"{dest_subdir}/{src.name}"] = _sha256_file(dst)
    dts_synced: List[str] = []
    for src in web_dts:
        dst = vendor_dst / src.name
        shutil.copy2(src, dst)
        dts_synced.append(f"{dest_subdir}/{src.name}")

    manifest = {
        "harness_version": __version__,
        "dest_subdir": dest_subdir,
        "kits_count": len(web_kits),
        "dts_files": dts_synced,
        "primary_hd2d_kit": f"{dest_subdir}/ludus_hd2d_three_kit.js",
        "files": manifest_files,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = {
        "mode": "sync",
        "ok": True,
        "harness_version": __version__,
        "web_dir": str(web_dir),
        "dest_subdir": dest_subdir,
        "manifest_path": str(manifest_path),
        "kits_count": len(web_kits),
        "dts_count": len(dts_synced),
        "total_files": len(manifest_files),
        "files": manifest_files,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def cmd_doctor(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="ludus doctor",
        description="Inspect local LUDUS-HARNESS toolchain, Python packages, test suites, and canonical Godot & Web kits.",
    )
    ap.add_argument("--json", action="store_true", help="Emit structured JSON diagnostics (default).")
    ap.parse_args(list(argv))

    py_ver = platform.python_version()
    py_ok = sys.version_info >= (3, 9)

    pillow_info: Dict[str, Any] = {"available": False, "version": None}
    try:
        import PIL

        pillow_info = {"available": True, "version": getattr(PIL, "__version__", "unknown")}
    except Exception:
        pass

    numpy_info: Dict[str, Any] = {"available": False, "version": None}
    try:
        import numpy

        numpy_info = {"available": True, "version": getattr(numpy, "__version__", "unknown")}
    except Exception:
        pass

    node_candidates = ["node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]
    try:
        nvm_root = Path.home() / ".nvm" / "versions" / "node"
        if nvm_root.is_dir():
            for p in sorted(nvm_root.glob("*/bin/node"), reverse=True):
                node_candidates.append(str(p))
    except OSError:
        pass
    node_info = _probe_binary(node_candidates, ["--version"])
    godot_info = _probe_binary(
        ["godot", "godot4", "/Applications/Godot.app/Contents/MacOS/Godot"],
        ["--version"],
    )
    blender_info = _probe_binary(
        ["blender", "/Applications/Blender.app/Contents/MacOS/Blender"],
        ["--version"],
    )

    v2_tests = sorted((REPO_ROOT / "design_v2" / "verifiers").glob("test_*.py"))
    v1_tests = sorted((REPO_ROOT / "design" / "verifiers").glob("test_*.py"))
    scripts, shaders = _canonical_godot_kits()
    web_kits = _canonical_web_kits()
    hd2d_three_kit_ok = (WEB_KITS_DIR / "ludus_hd2d_three_kit.js").is_file()
    canonical_kits_ok = len(scripts) >= 12 and len(shaders) >= 19 and hd2d_three_kit_ok

    ok = bool(py_ok and pillow_info["available"] and numpy_info["available"] and node_info["available"] and canonical_kits_ok)
    report = {
        "ok": ok,
        "harness_version": __version__,
        "repo_root": str(REPO_ROOT),
        "python": {
            "available": py_ok,
            "version": py_ver,
            "executable": sys.executable,
        },
        "packages": {
            "pillow": pillow_info,
            "numpy": numpy_info,
        },
        "tools": {
            "node": node_info,
            "godot": godot_info,
            "blender": blender_info,
        },
        "tests": {
            "design_v2_verifiers_count": len(v2_tests),
            "design_verifiers_count": len(v1_tests),
            "total_test_files": len(v2_tests) + len(v1_tests),
        },
        "godot_kits": {
            "scripts_count": len(scripts),
            "shaders_count": len(shaders),
            "canonical_ok": len(scripts) >= 12 and len(shaders) >= 19,
        },
        "web_kits": {
            "kits_count": len(web_kits),
            "hd2d_three_kit_ok": hd2d_three_kit_ok,
        },
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


def _run_passthrough(subcmd: str, rest: Sequence[str]) -> int:
    script = PASSTHROUGH_SCRIPTS[subcmd]
    if not script.is_file():
        print(f"ludus: target script for '{subcmd}' not found: {script}", file=sys.stderr)
        return 2
    proc = subprocess.run([sys.executable, str(script), *rest], check=False)
    return int(proc.returncode)


def _print_help() -> None:
    lines = [
        f"LUDUS-HARNESS v{__version__} Unified CLI",
        "",
        "Usage: ludus <subcommand> [args...]",
        "       python3 -m ludus <subcommand> [args...]",
        "",
        "Built-in subcommands:",
        "  doctor [--json]                              Inspect toolchain, dependencies, tests, and kits",
        "  sync-godot-kits --godot-dir <dir> [--check]  Sync or drift-check canonical Godot HD-2D kits",
        "  sync-web-kits --web-dir <dir> [--check]      Sync or drift-check canonical zero-CDN Web/Three.js kits",
        "",
        "Pass-through subcommands:",
        "  godot-build        -> design_v2/foundry/godot_headless_builder.py",
        "  godot-gate         -> design_v2/verifiers/hd2d_godot_gate.py",
        "  hd2d-web-gate      -> design_v2/verifiers/hd2d_web_gate.py",
        "  cinematic-25d-gate -> design_v2/verifiers/cinematic_25d_gate.py",
        "  three-vfx-gate     -> design_v2/verifiers/threejs_vfx_and_diagnostics_gate.py",
        "  evidence-gate      -> design_v2/verifiers/evidence_manifest_and_scorecard_gate.py",
        "  lookdev-gate       -> design_v2/verifiers/lookdev_ablation_and_purity_gate.py",
        "  char-360           -> design_v2/foundry/character_360_pipeline.py",
        "  prop-360           -> design_v2/foundry/scene_prop_360_pipeline.py",
        "  char-glb           -> design_v2/foundry/blender_character_glb_exporter.py",
        "  world-check        -> design_v2/verifiers/hd2d_world_clearance_and_stage_gate.py",
        "  parity             -> design_v2/verifiers/hd2d_visual_parity_loop.py",
        "  audit              -> design_v2/verifiers/ludus_v6_triangulation_audit.py",
        "  dispatch           -> design_v2/orchestrator/ludus_multi_agent_dispatcher.py",
        "  v4-gate            -> design_v2/verifiers/ludus_v4_gate.py",
    ]
    print("\n".join(lines))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help", "help"}:
        _print_help()
        return 0
    if args[0] in {"-V", "--version", "version"}:
        print(f"ludus-harness {__version__}")
        return 0

    subcmd, rest = args[0], args[1:]
    if subcmd == "sync-godot-kits":
        return cmd_sync_godot_kits(rest)
    if subcmd == "sync-web-kits":
        return cmd_sync_web_kits(rest)
    if subcmd == "doctor":
        return cmd_doctor(rest)
    if subcmd in PASSTHROUGH_SCRIPTS:
        return _run_passthrough(subcmd, rest)

    print(f"ludus: unknown subcommand '{subcmd}'. Run 'ludus --help' for usage.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

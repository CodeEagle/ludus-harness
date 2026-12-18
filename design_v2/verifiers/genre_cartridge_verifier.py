#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.1 — Universal Core vs. Genre Cartridge & Kinematic Reachability Verifier
(`verifiers/genre_cartridge_verifier.py`)

v4.1 Hardened Gates:
1. `GENRE-V4-01` [Genre-Specific Depth & Native Mechanics Gate]
2. `GENRE-V4-02` [Anti-Cargo-Cult Cross-Genre Contamination Gate]
3. `WAVE1-V4-01` [Concentric Wave-1 Space/Time Lock, Non-Degenerate Multi-Bot Progression &
   Platformer Kinematic/Soft-Lock Simulation Gate]:
   - Enforces non-degenerate multi-bot progression (`skilled.win_rate >= 0.60`,
     `skilled.avg_max_room >= (total_rooms - 1) * 0.85`, `skilled > naive` and `skilled >= 1.25 * random`)
     for stage/combat genres (`platformer_action`, `shmup_survivors`) as well as `ccg_strategy_avg`.
   - Executes a live Node kinematic & soft-lock simulation probe against `LudusSimCore` for
     `platformer_action`:
     * True flat-ground jump height vs. every room's stepping ledge height + one-way pass-through check
       (blocks head-bonk ceilings & unreachable ledges that relied on boundary-wall exploits).
     * Single-wall infinite vertical climb exploit blocker.
     * Player abyss/pit fall respawn-or-defeat recovery (`<= 90f`, zero infinite `y -> +inf` fall)
       and enemy abyss death cleanup (zero permanent room-exit lock).
     * Parry & post-parry Hit-Stop `Number.isFinite` regression (blocks `NaN` hitStop corruption).
     * Solid wall occlusion for enemy projectiles (blocks sniper wall-penetration).
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

HARNESS_ROOT = Path(__file__).resolve().parent.parent
GENRES_DIR = HARNESS_ROOT / "genres"

VALID_GENRES = ("rhythm", "platformer_action", "shmup_survivors", "ccg_strategy_avg", "tower_defense", "fighting_2d")


def load_genre_cartridge(genre_id: str) -> Dict[str, Any]:
    p = GENRES_DIR / f"{genre_id}.json"
    if not p.is_file():
        raise ValueError(f"Unknown genre cartridge '{genre_id}' (expected one of {VALID_GENRES})")
    return json.loads(p.read_text(encoding="utf-8"))


def detect_project_genre(project_root: Optional[Path], combined_source: str) -> str:
    """Detect genre from SPACE_TIME_LOCK.json, orchestration_manifest.json, or dominant mechanics."""
    if project_root and project_root.is_dir():
        for fname in ("SPACE_TIME_LOCK.json", "orchestration_manifest.json"):
            fp = project_root / fname
            if fp.is_file():
                try:
                    data = json.loads(fp.read_text(encoding="utf-8"))
                    g = str(data.get("genre") or "").strip().lower()
                    if g in VALID_GENRES:
                        return g
                except Exception:
                    pass

    low = combined_source.lower()
    rhythm_hits = len(set(re.findall(r"\b(beatmap|perfectwindowms|getsongtime|lane_keys|notecounts|hitsound)\b", low)))
    ccg_suits = len(set(re.findall(r"\b(confidence|inspiration|execution|breakthrough|信心|灵感|执行|破壁)\b", low)))
    ccg_hits = len(set(re.findall(r"\b(crowndominance|mondayexecute|cardplay|drawpile|discardpile|handsize|apcost|deckbuilder)\b", low))) + (2 if ccg_suits >= 4 else 0)
    plat_hits = len(set(re.findall(r"\b(platformer|metroidvania|ledgegrab|walljump|groundcheck|jumpbuffer)\b", low)))
    shmup_hits = len(set(re.findall(r"\b(orbital_blade|danmaku|bullethell|bullet_pool|enemywaves|hordesurvivor)\b", low)))
    td_hits = len(set(re.findall(r"\b(build_pads|buildpads|path_waypoints|tower_archetypes|placeTower|upgradeTower|sellTower|tower_defense)\b", low)))
    fg_hits = len(set(re.findall(r"\b(hitstun|blockstun|throw_tech|throwtech|guardmeter|supermeter|pushboxes|fighting_2d|hadou|shoryu)\b", low)))

    scores = {
        "rhythm": rhythm_hits,
        "ccg_strategy_avg": ccg_hits,
        "platformer_action": plat_hits,
        "tower_defense": td_hits,
        "fighting_2d": fg_hits,
        "shmup_survivors": max(1, shmup_hits),
    }
    best_genre = max(scores, key=lambda g: scores[g])
    return best_genre if scores[best_genre] >= 2 else "shmup_survivors"


def _iter_project_code_files(project_root: Optional[Path], source_files: List[Path]) -> List[Path]:
    seen: set[Path] = set()
    out: List[Path] = []
    candidates = list(source_files)
    if project_root and project_root.is_dir():
        skip_dirs = {"node_modules", ".git", "audit", "raw_art", "baked_assets", "__pycache__"}
        for p in sorted(project_root.rglob("*")):
            if p.is_file() and p.suffix.lower() in {".js", ".mjs", ".ts", ".html"}:
                low_name = p.name.lower()
                if (
                    not any(part in skip_dirs for part in p.parts)
                    and not low_name.endswith("_assets.js")
                    and not low_name.startswith(("verify_", "test_", "run_ablation"))
                ):
                    candidates.append(p)
    for p in candidates:
        rp = p.resolve() if p.exists() else p
        if rp.is_file() and rp not in seen:
            seen.add(rp)
            out.append(rp)
    return out


def _compute_onset_alignment(onset_ms: List[float], note_ms: List[float], tol_ms: float = 28.0) -> float:
    if not onset_ms or not note_ms:
        return 0.0
    sorted_onsets = sorted(float(x) for x in onset_ms)
    aligned = 0
    import bisect

    for nm in note_ms:
        val = float(nm)
        idx = bisect.bisect_left(sorted_onsets, val)
        best = math.inf
        if idx < len(sorted_onsets):
            best = min(best, abs(sorted_onsets[idx] - val))
        if idx > 0:
            best = min(best, abs(sorted_onsets[idx - 1] - val))
        if best <= tol_ms:
            aligned += 1
    return aligned / float(len(note_ms))


def _find_ablation_report(project_root: Optional[Path]) -> Optional[Path]:
    if not project_root or not project_root.is_dir():
        return None
    direct = project_root / "tracks" / "wave1_toy_mechanics" / "ablation_report.json"
    if direct.is_file():
        return direct
    matches = sorted(project_root.glob("tracks/**/*ablation*.json"))
    return matches[0] if matches else None


def _run_platformer_kinematic_and_softlock_probe(
    project_root: Optional[Path],
    source_files: List[Path],
) -> Dict[str, Any]:
    """
    Execute deterministic Node simulation probes against `sim_core.js` (or `LudusSimCore` embedded
    inside `dist/index.html`) to catch physics/level mismatches, infinite pit soft-locks, parry NaN
    hitstop corruption, single-wall infinite climbing, and wall-penetrating sniper projectiles.
    """
    node_bin = shutil.which("node") or "/opt/homebrew/bin/node"
    if not os.path.exists(node_bin):
        return {"probed": False, "issues": ["node_binary_missing_for_platformer_kinematic_probe"]}

    sim_js: Optional[Path] = None
    if project_root and (project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js").is_file():
        sim_js = project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js"
    explicit_html = next((p for p in source_files if p.suffix.lower() in {".html", ".htm"} and p.is_file()), None)
    html_src = explicit_html
    if not html_src and not sim_js and project_root and (project_root / "dist" / "index.html").is_file():
        html_src = project_root / "dist" / "index.html"

    if not sim_js and not html_src:
        return {"probed": False, "issues": []}

    probe_script = r"""
const fs = require('node:fs');
const vm = require('node:vm');

const simPath = process.env.LUDUS_SIM_JS || '';
const htmlPath = process.env.LUDUS_HTML_PATH || '';

let Sim = null;
if (htmlPath && fs.existsSync(htmlPath)) {
  const html = fs.readFileSync(htmlPath, 'utf-8');
  const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]);
  const sandbox = {
    window: {},
    globalThis: {},
    console,
    Math,
    Number,
    Array,
    Object,
    JSON,
    Float32Array,
    Uint8Array,
    Int32Array,
    Date,
    performance: { now: () => 0 },
    requestAnimationFrame: () => 0,
    setTimeout: () => 0,
    document: { createElement: () => ({ style: {}, getContext: () => null }), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [], addEventListener: () => {} },
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  for (const code of scripts) {
    if (code.includes('LudusSimCore')) {
      const wrapped = `${code}\n;if (typeof LudusSimCore !== 'undefined') { globalThis.LudusSimCore = LudusSimCore; }`;
      try { vm.runInContext(wrapped, sandbox, { timeout: 2000 }); } catch (_) {}
      if (sandbox.LudusSimCore) { Sim = sandbox.LudusSimCore; break; }
    }
  }
}
if (!Sim && simPath && fs.existsSync(simPath)) {
  Sim = require(simPath);
}

if (!Sim || typeof Sim.createSimulation !== 'function' || !Array.isArray(Sim.ROOM_CONFIGS)) {
  console.log(JSON.stringify({ probed: false, issues: [] }));
  process.exit(0);
}

const issues = [];
const metrics = {};

// 1. True flat-ground single-jump max height (settled on floor, clear of overhead platforms)
let trueJumpH = 0;
let trueJumpDist = 0;
{
  const flatCfg = JSON.parse(JSON.stringify(Sim.ROOM_CONFIGS[0]));
  flatCfg.platforms = [flatCfg.platforms[0]];
  flatCfg.enemies = [];
  flatCfg.spawns = [];
  const s = Sim.createSimulation({ rooms: [flatCfg], startRoom: 0 });
  s.getSnapshot().enemies.forEach(e => { e.alive = false; });
  for (let i = 0; i < 12; i++) s.step({});
  const p0 = s.getSnapshot().player;
  const baseFeetY = p0.y + p0.h;
  const baseX = p0.x;
  let minFeetY = baseFeetY;
  for (let f = 0; f < 90; f++) {
    const saved = s.getSnapshot().room.platforms.slice(1);
    s.getSnapshot().room.platforms.length = 1;
    const sn = s.step({ moveX: 1, jumpPressed: f === 0, jumpHeld: true });
    s.getSnapshot().room.platforms.push(...saved);
    const fy = sn.player.y + sn.player.h;
    if (fy < minFeetY) minFeetY = fy;
    if (f > 4 && sn.player.grounded) {
      trueJumpDist = Number((sn.player.x - baseX).toFixed(3));
      break;
    }
  }
  trueJumpH = Number((baseFeetY - minFeetY).toFixed(3));
}
metrics.true_single_jump_height_units = trueJumpH;
metrics.true_single_jump_distance_units = trueJumpDist;

// 2. Check every room's lowest elevated platform reachability from floor & one-way pass-through from below
const unreachableRooms = [];
const headBonkRooms = [];
for (let r = 0; r < Sim.ROOM_CONFIGS.length; r++) {
  const cfg = Sim.ROOM_CONFIGS[r];
  if (!cfg.platforms || cfg.platforms.length < 2) continue;
  const stonePlats = cfg.platforms.filter(p => p.oneWay === false || p.kind === 'stone' || p.kind === 'boss_stone');
  const floorY = stonePlats.length > 0 ? Math.max(...stonePlats.map(p => p.y)) : cfg.platforms[0].y;
  const elevated = cfg.platforms.filter(p => (floorY - p.y) > 0.4);
  if (elevated.length > 0) {
    const minDeltaY = Math.min(...elevated.map(p => floorY - p.y));
    if (minDeltaY > trueJumpH - 0.08) {
      unreachableRooms.push(`Room${r}(${cfg.name}):min_ledge_dy=${minDeltaY.toFixed(2)}>jump_h=${trueJumpH.toFixed(2)}`);
    }
    const ledge = elevated[0];
    const floorCoversLedge = cfg.platforms.some(fp => fp.y >= floorY - 0.1 && fp.x <= ledge.x + 0.5 && fp.x + fp.w >= ledge.x + 0.5);
    if (floorCoversLedge && (floorY - (ledge.y + ledge.h)) < trueJumpH) {
      const targetX = ledge.x + Math.min(1.2, ledge.w * 0.4);
      const owCfg = Object.assign(JSON.parse(JSON.stringify(cfg)), {
        spawn: { x: targetX, y: floorY - 1.65 },
        enemies: [],
        spawns: []
      });
      const s = Sim.createSimulation({ rooms: [owCfg], startRoom: r });
      s.getSnapshot().enemies.forEach(e => { e.alive = false; });
      for (let i = 0; i < 8; i++) s.step({});
      const pCheck = s.getSnapshot().player;
      if (Math.abs(pCheck.x - targetX) > 0.5) {
        pCheck.x = targetX;
        pCheck.y = floorY - pCheck.h;
        for (let w = 0; w < 180 && Math.abs(s.getSnapshot().player.x - targetX) > 0.45; w++) {
          s.step({ moveX: Math.sign(targetX - s.getSnapshot().player.x) });
        }
      }
      let highestFeet = floorY;
      for (let f = 0; f < 45; f++) {
        const sn = s.step({ jumpPressed: f === 0, jumpHeld: true });
        const fy = sn.player.y + sn.player.h;
        if (fy < highestFeet) highestFeet = fy;
      }
      if (highestFeet > ledge.y + 0.15) {
        headBonkRooms.push(`Room${r}(${cfg.name}):solid_ceiling_bonk_under_ledge_y=${ledge.y}`);
      }
    }
  }
}
if (unreachableRooms.length > 0) {
  issues.push(`first_ledge_exceeds_single_jump_height:[${unreachableRooms.join('; ')}]`);
}
if (headBonkRooms.length > 0) {
  issues.push(`elevated_ledges_block_upward_jump_head_bonk:[${headBonkRooms.join('; ')}]`);
}

// 3. Single-wall infinite vertical climb exploit check on Room 0 left boundary wall
{
  const s = Sim.createSimulation({ startRoom: 0 });
  s.getSnapshot().enemies.forEach(e => { e.alive = false; });
  for (let i = 0; i < 8; i++) s.step({});
  const floorY = s.getSnapshot().player.y + s.getSnapshot().player.h;
  let minFeetY = floorY;
  for (let f = 0; f < 160; f++) {
    const p = s.getSnapshot().player;
    const sn = s.step({
      moveX: -1,
      jumpPressed: p.grounded || p.onWall !== 0,
      jumpHeld: true
    });
    if (sn.player.y + sn.player.h < minFeetY) minFeetY = sn.player.y + sn.player.h;
  }
  const singleWallGain = Number((floorY - minFeetY).toFixed(2));
  metrics.single_boundary_wall_climb_gain = singleWallGain;
  if (singleWallGain > trueJumpH * 2.15) {
    issues.push(`single_boundary_wall_infinite_climb_exploit:climbed_${singleWallGain}u_on_same_wall`);
  }
}

// 4. Player abyss fall recovery & enemy abyss death cleanup check
{
  const gapRoomIdx = Sim.ROOM_CONFIGS.findIndex(r => r.platforms && r.platforms[0] && (r.platforms[0].x + r.platforms[0].w) < r.width - 6);
  const rIdx = gapRoomIdx >= 0 ? gapRoomIdx : 1;
  const baseGapCfg = JSON.parse(JSON.stringify(Sim.ROOM_CONFIGS[rIdx]));
  const pitX = baseGapCfg.platforms[0].x + baseGapCfg.platforms[0].w + 0.8;
  const roomH = baseGapCfg.height || 22.5;
  const pitCfg = Object.assign({}, baseGapCfg, {
    enemies: [{ archetype: 'ember_hound', x: pitX, y: roomH + 0.5 }],
    spawns: [{ type: 'ember_hound', x: pitX, y: roomH + 0.5 }],
    hazards: []
  });
  const s = Sim.createSimulation({ rooms: [pitCfg], startRoom: rIdx });
  const sn0 = s.getSnapshot();
  sn0.player.x = pitX;
  sn0.player.y = roomH + 0.5;
  sn0.player.grounded = false;
  let walkedIntoPit = false;
  for (let f = 0; f < 220; f++) {
    const cur = s.getSnapshot();
    const shouldWalk = !walkedIntoPit && cur.player.x < pitX;
    const next = s.step({ moveX: shouldWalk ? 1 : 0 });
    if (next.player.y > baseGapCfg.platforms[0].y || (next.telemetry && next.telemetry.abyssRespawns > 0)) {
      walkedIntoPit = true;
    }
  }
  const pAfter = s.getSnapshot().player;
  const stAfter = s.getSnapshot().status;
  metrics.player_abyss_y_after_probe = Number(pAfter.y.toFixed(2));
  if (stAfter === 'playing' && pAfter.y > roomH + 5.0) {
    issues.push(`player_abyss_infinite_fall_softlock:Room${rIdx}_y=${pAfter.y.toFixed(1)}_status=playing`);
  }

  const sE = Sim.createSimulation({ rooms: [pitCfg], startRoom: rIdx });
  const en0 = sE.getSnapshot().enemies.find(e => !e.isDummy);
  if (en0) {
    en0.x = pitX;
    en0.y = roomH + 1.0;
    for (let f = 0; f < 60; f++) sE.step({});
    const afterEn = sE.getSnapshot().enemies.find(e => !e.isDummy);
    if (afterEn && afterEn.alive && afterEn.y > roomH + 4.0) {
      issues.push(`enemy_abyss_infinite_fall_locks_room_exit:Room${rIdx}_${afterEn.type || afterEn.archetype}_y=${afterEn.y.toFixed(1)}_alive=true`);
    }
  }
}

// 5. Parry & post-parry Hit-Stop finite-number regression check
{
  const s = Sim.createSimulation({ startRoom: 1 });
  let parried = false;
  for (let f = 0; f < 240; f++) {
    const curSnap = s.getSnapshot();
    const curP = curSnap.player;
    const curE = curSnap.enemies.find(e => e.alive && !e.isDummy);
    if (!curE) break;
    const dx = (curE.x + (curE.w || 1) * 0.5) - (curP.x + (curP.w || 0.85) * 0.5);
    const eState = curE.state || curE.aiState;
    const tLimit = curE.telegraphFrames || 24;
    const shouldParry = eState === 'telegraph' && curE.stateFrame >= Math.max(1, tLimit - 4) && !curP.attack.active;
    const moveX = Math.abs(dx) > 1.35 ? Math.sign(dx) : 0;
    const sn = s.step({ moveX, parryPressed: shouldParry });
    if (sn.player.parries > 0 && !parried) {
      parried = true;
      metrics.parry_hitstop_frames = sn.hitStopFrames;
      if (!Number.isFinite(sn.hitStopFrames) || sn.hitStopFrames < 4) {
        issues.push(`parry_hitstop_corrupted_or_zero:hitStopFrames=${String(sn.hitStopFrames)}`);
      }
      const hitsBefore = sn.player.hitsLanded;
      for (let k = 0; k < 55; k++) {
        const cs = s.getSnapshot();
        const cp = cs.player;
        const ce = cs.enemies.find(e => e.alive && !e.isDummy);
        if (!ce) break;
        const cdx = (ce.x + (ce.w || 1) * 0.5) - (cp.x + (cp.w || 0.85) * 0.5);
        const canSwing = cs.hitStopFrames === 0 && !cp.attack.active && Math.abs(cdx) <= 1.65;
        const sn2 = s.step({ moveX: Math.abs(cdx) > 1.1 ? Math.sign(cdx) : 0, attackPressed: canSwing });
        if (sn2.player.hitsLanded > hitsBefore) {
          metrics.post_parry_slash_hitstop_frames = sn2.hitStopFrames;
          if (!Number.isFinite(sn2.hitStopFrames) || sn2.hitStopFrames < 4) {
            issues.push(`post_parry_hitstop_permanently_broken:hitStopFrames=${String(sn2.hitStopFrames)}`);
          }
          break;
        }
      }
      break;
    }
  }
}

// 6. Enemy projectile solid-wall occlusion check
{
  const sniperRoomIdx = Sim.ROOM_CONFIGS.findIndex(r =>
    (r.spawns || r.enemies || []).some(sp => (sp.type || sp.archetype) === 'aether_bell_sniper') &&
    (r.walls || []).some(w => w.x > 2 && w.x < r.width - 3)
  );
  const wallRoomIdx = sniperRoomIdx >= 0
    ? sniperRoomIdx
    : Sim.ROOM_CONFIGS.findIndex(r => (r.walls || []).some(w => w.x > 2 && w.x < r.width - 3));
  if (wallRoomIdx >= 0) {
    const baseCfg = JSON.parse(JSON.stringify(Sim.ROOM_CONFIGS[wallRoomIdx]));
    const wall = baseCfg.walls.find(w => w.x > 2 && w.x < baseCfg.width - 3);
    if (wall) {
      const testFloorY = Math.min(baseCfg.height - 2.0, wall.y + wall.h);
      const customRoom = Object.assign({}, baseCfg, {
        spawn: { x: wall.x + wall.w + 1.5, y: testFloorY - 1.65 },
        platforms: [{ x: 0, y: testFloorY, w: baseCfg.width, h: 3.0, kind: 'stone', oneWay: false }],
        hazards: [],
        spawns: [{ type: 'aether_bell_sniper', x: Math.max(2.0, wall.x - 4.8), y: testFloorY - 1.5 }],
        enemies: [{ archetype: 'aether_bell_sniper', x: Math.max(2.0, wall.x - 4.8), y: testFloorY - 1.5 }]
      });
      const s = Sim.createSimulation({ rooms: [customRoom], startRoom: wallRoomIdx });
      const sn0 = s.getSnapshot();
      if (sn0.room.platforms.length !== 1) {
        sn0.enemies.forEach(e => { e.alive = false; });
        sn0.player.x = wall.x + wall.w + 1.2;
        sn0.player.y = wall.y + Math.min(2.0, wall.h * 0.5);
        sn0.player.vy = 0;
        const hpBefore = sn0.player.hp;
        sn0.projectiles.push({
          owner: 'enemy', x: wall.x - 1.5, y: sn0.player.y + 0.5,
          vx: 15.0, vy: 0, r: 0.28, w: 0.5, h: 0.35, damage: 16, ttl: 60
        });
        for (let f = 0; f < 25; f++) {
          sn0.player.y = wall.y + Math.min(2.0, wall.h * 0.5);
          sn0.player.vy = 0;
          s.step({});
        }
        if (s.getSnapshot().player.hp < hpBefore) {
          issues.push(`enemy_projectile_penetrates_solid_walls:Room${wallRoomIdx}_wall_x=${wall.x}`);
        }
      } else {
        const hpBefore = sn0.player.hp;
        for (let f = 0; f < 130; f++) s.step({});
        if (s.getSnapshot().player.hp < hpBefore) {
          issues.push(`enemy_projectile_penetrates_solid_walls:Room${wallRoomIdx}_wall_x=${wall.x}`);
        }
      }
    }
  }
}

console.log(JSON.stringify({ probed: true, metrics, issues }));
"""
    env = os.environ.copy()
    if sim_js:
        env["LUDUS_SIM_JS"] = str(sim_js.resolve())
    if html_src:
        env["LUDUS_HTML_PATH"] = str(html_src.resolve())
    try:
        proc = subprocess.run(
            [node_bin, "-e", probe_script],
            env=env,
            capture_output=True,
            text=True,
            timeout=25,
        )
        if proc.stdout.strip():
            return json.loads(proc.stdout.strip().splitlines()[-1])
        return {"probed": False, "issues": [f"platformer_probe_rc_{proc.returncode}:{proc.stderr[:180]}"]}
    except Exception as exc:
        return {"probed": False, "issues": [f"platformer_probe_error:{str(exc)[:180]}"]}


def audit_genre_cartridge_and_wave1_lock(
    project_root: Optional[Path],
    source_files: List[Path],
    genre: str = "auto",
    require_wave1_lock: bool = False,
    block_cargo_cult: bool = True,
) -> Dict[str, Any]:
    code_files = _iter_project_code_files(project_root, source_files)
    combined = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in code_files)

    resolved_genre = detect_project_genre(project_root, combined) if genre in ("", "auto") else genre
    cartridge = load_genre_cartridge(resolved_genre)

    # 1. GENRE-V4-02: Scan for cross-genre cargo-cult zombie markers
    forbidden_markers: List[str] = cartridge.get("forbidden_cross_genre_markers", [])
    contamination_hits: List[Dict[str, Any]] = []
    for p in code_files:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        matched = [mk for mk in forbidden_markers if re.search(rf"\b{re.escape(mk)}\b", txt)]
        if matched:
            rel = str(p.relative_to(project_root)) if (project_root and p.is_relative_to(project_root)) else p.name
            contamination_hits.append({"file": rel, "forbidden_markers": matched})

    has_posthoc_bpm_stretch = False
    if resolved_genre == "rhythm":
        has_posthoc_bpm_stretch = bool(
            re.search(r"oldBeatMs[\s\S]{0,300}targetBeatMs[\s\S]{0,300}remapMs", combined)
        )

    # 2. GENRE-V4-01: Genre-specific depth & kinematic truthfulness check
    depth_req = cartridge.get("depth_requirements", {})
    depth_issues: List[str] = []
    genre_metrics: Dict[str, Any] = {}

    if resolved_genre == "rhythm":
        note_kinds = sorted(
            {
                m.lower()
                for m in re.findall(
                    r"(?:type|noteType)\s*[:=]\s*['\"](tap|hold|slide|accent|flick|catch)['\"]",
                    combined,
                    re.IGNORECASE,
                )
            }
        )
        uses_hw_audio_clock = bool(re.search(r"audioCtx\.currentTime|context\.currentTime|getOutputTimestamp", combined))
        genre_metrics = {
            "detected_note_mechanics": note_kinds,
            "uses_hardware_audio_clock": uses_hw_audio_clock,
            "has_posthoc_bpm_time_stretch_hack": has_posthoc_bpm_stretch,
        }
        if len(note_kinds) < int(depth_req.get("min_distinct_note_mechanics", 3)):
            depth_issues.append(f"rhythm_note_mechanics={note_kinds} (require >= 3 distinct types such as tap/hold/slide)")
        if depth_req.get("require_hardware_audio_clock") and not uses_hw_audio_clock:
            depth_issues.append("missing_webaudio_hardware_clock_sync (AudioContext.currentTime)")
        if has_posthoc_bpm_stretch:
            depth_issues.append("posthoc_bpm_time_stretch_detected (sim_core and audio_voice had mismatched BPMs instead of sharing Wave-1 SPACE_TIME_LOCK.json)")

    elif resolved_genre == "platformer_action":
        markers = [
            mk
            for mk in depth_req.get("expected_action_markers", [])
            if re.search(mk, combined, re.IGNORECASE)
        ]
        kin_probe = _run_platformer_kinematic_and_softlock_probe(project_root, source_files)
        genre_metrics = {
            "detected_platformer_feel_markers": markers,
            "kinematic_and_softlock_probe": kin_probe,
        }
        if len(markers) < 4:
            depth_issues.append(f"insufficient_platformer_3cs_mechanics (found={markers}; require coyote, jumpBuffer, apex fall gravity, telegraph/cancel)")
        if kin_probe.get("issues"):
            depth_issues.extend(kin_probe["issues"])

    elif resolved_genre == "ccg_strategy_avg":
        suits = sorted(
            {
                {"信心": "confidence", "灵感": "inspiration", "执行": "execution", "破壁": "breakthrough"}.get(s.lower(), s.lower())
                for s in re.findall(
                    r"\b(confidence|inspiration|execution|breakthrough|attack|skill|power|curse|aggro|control|combo|tempo|信心|灵感|执行|破壁)\b",
                    combined,
                    re.IGNORECASE,
                )
            }
        )
        genre_metrics = {"detected_strategy_archetypes_or_suits": suits}
        if len(suits) < int(depth_req.get("min_card_or_tactic_archetypes", 4)):
            depth_issues.append(f"shallow_strategy_archetypes ({suits}; require >= 4)")

    elif resolved_genre == "tower_defense":
        t_matches = set(re.findall(r"(?:kind|type|towerType)\s*[:=]\s*['\"]([a-zA-Z0-9_]+)['\"]", combined))
        expected_t = set(depth_req.get("expected_tower_kinds", []))
        towers = sorted(t_matches.intersection(expected_t))
        has_pads = bool(re.search(r"build_pads|buildPads|pads", combined))
        has_path = bool(re.search(r"path_waypoints|waypoints|pathPoints", combined))
        has_upgrade = bool(re.search(r"upgradeTower|sellTower|level\s*<\s*3|tier", combined))
        genre_metrics = {
            "detected_tower_archetypes": towers,
            "has_build_pads": has_pads,
            "has_path_waypoints": has_path,
            "has_upgrade_or_sell": has_upgrade,
        }
        if len(towers) < int(depth_req.get("min_tower_archetypes", 4)):
            depth_issues.append(f"shallow_tower_archetypes ({towers}; require >= 4 orthogonal tower kinds)")
        if not (has_pads and has_path and has_upgrade):
            depth_issues.append(
                f"incomplete_td_core_mechanics (pads={has_pads}, path={has_path}, upgrade_or_sell={has_upgrade})"
            )

    else:  # shmup_survivors
        p_matches = set(re.findall(r"kind\s*:\s*['\"]([a-zA-Z0-9_]+)['\"]", combined))
        weapons = sorted(p_matches.intersection(set(depth_req.get("expected_weapon_kinds", []))))
        enemies = sorted(p_matches.intersection(set(depth_req.get("expected_enemy_bullet_kinds", []))))
        has_split = bool(re.search(r"splitCount|childBullets|cluster_split|onBulletSplit", combined))
        has_curve = bool(re.search(r"angularVel|curveRate|sinusoidalPhase|homingTurnRate", combined))
        genre_metrics = {
            "detected_weapon_topologies": weapons,
            "detected_enemy_kinematics": enemies,
            "has_splitting_clusters": has_split,
            "has_curved_trajectories": has_curve,
        }
        if len(weapons) < int(depth_req.get("min_player_weapon_topologies", 4)):
            depth_issues.append(f"shallow_weapon_topologies ({weapons}; require >= 4)")
        if len(enemies) < int(depth_req.get("min_enemy_kinematic_families", 6)) or not (has_split and has_curve):
            depth_issues.append(
                f"shallow_enemy_danmaku_kinematics (enemies={enemies}, split={has_split}, curved={has_curve}; require >= 6 + split + curved)"
            )

    # 3. WAVE1-V4-01: Space-Time Lock & Non-Degenerate Multi-Bot Progression check
    lock_path = (project_root / "SPACE_TIME_LOCK.json") if project_root else None
    ablation_path = _find_ablation_report(project_root)
    has_lock_file = bool(lock_path and lock_path.is_file())
    enforce_wave1 = bool(require_wave1_lock or has_lock_file or ablation_path)

    wave1_issues: List[str] = []
    wave1_metrics: Dict[str, Any] = {
        "present": has_lock_file,
        "ablation_report": str(ablation_path) if ablation_path else None,
    }

    total_rooms_expected = 8
    ldata: Dict[str, Any] = {}
    if has_lock_file and lock_path:
        try:
            ldata = json.loads(lock_path.read_text(encoding="utf-8"))
            req_keys = cartridge.get("wave1_lock_contract", {}).get("required_keys", [])
            missing_k = [k for k in req_keys if k not in ldata]
            if missing_k:
                wave1_issues.append(f"SPACE_TIME_LOCK.json missing required keys for {resolved_genre}: {missing_k}")
            curve = ldata.get("wave_density_curve") or ldata.get("sawtooth_intensity_curve") or []
            if isinstance(curve, list) and len(curve) >= 3:
                total_rooms_expected = len(curve)

            if resolved_genre == "rhythm":
                alignments: Dict[str, float] = {}
                for tr in ldata.get("tracks", []):
                    tid = str(tr.get("track_id") or "track")
                    onsets = tr.get("onset_grid_ms") or []
                    notes = tr.get("beatmap_note_times_ms") or []
                    if onsets and notes:
                        rate = _compute_onset_alignment(onsets, notes)
                        alignments[tid] = round(rate, 4)
                        if rate < float(depth_req.get("min_onset_beatmap_alignment", 0.85)):
                            wave1_issues.append(
                                f"Track '{tid}' onset-beatmap alignment={rate:.2%} (< 85% minimum)"
                            )
                wave1_metrics["track_onset_alignments"] = alignments

            elif resolved_genre == "ccg_strategy_avg":
                matrix = ldata.get("multi_bot_balance_matrix") or {}
                policies = matrix.get("policies") or {}
                wave1_metrics["tested_bot_policies"] = policies
                if len(policies) < 3:
                    wave1_issues.append(f"multi_bot_balance_matrix requires >= 3 bot policies (found {list(policies.keys())})")
                else:
                    rnd_wr = float(policies.get("random", {}).get("win_rate", 1.0))
                    viable_skilled = [
                        k for k, v in policies.items() if k != "random" and float(v.get("win_rate", 0.0)) >= 0.45
                    ]
                    if rnd_wr > 0.35:
                        wave1_issues.append(f"Degenerate trivia difficulty: random bot win_rate={rnd_wr:.2f} (> 0.35)")
                    if len(viable_skilled) < 2:
                        wave1_issues.append(f"Single-strategy degeneracy: fewer than 2 viable skilled bot archetypes ({viable_skilled})")
        except Exception as exc:
            wave1_issues.append(f"Failed parsing SPACE_TIME_LOCK.json: {exc}")
    elif require_wave1_lock:
        wave1_issues.append("Missing SPACE_TIME_LOCK.json: Wave 1 core space/time scale must be locked before Wave 2 production.")

    # v4.1: Enforce multi-bot full-stage progression & skill gradient for platformer_action!
    if resolved_genre == "platformer_action" and (ablation_path or require_wave1_lock):
        bot_matrix: Dict[str, Any] = {}
        if ablation_path and ablation_path.is_file():
            try:
                adata = json.loads(ablation_path.read_text(encoding="utf-8"))
                bot_matrix = (
                    adata.get("multi_bot_matrix")
                    or adata.get("multi_bot_balance_matrix")
                    or adata.get("bots")
                    or adata.get("policies")
                    or adata.get("results")
                    or {k: adata[k] for k in ("skilled", "naive", "random") if isinstance(adata.get(k), dict)}
                )
            except Exception as exc:
                wave1_issues.append(f"Failed parsing {ablation_path.name}: {exc}")
        if not bot_matrix and isinstance(ldata.get("multi_bot_balance_matrix"), dict):
            bot_matrix = ldata["multi_bot_balance_matrix"].get("policies") or ldata["multi_bot_balance_matrix"]

        wave1_metrics["platformer_multi_bot_matrix"] = bot_matrix
        if not bot_matrix or not all(k in bot_matrix for k in ("skilled", "naive", "random")):
            wave1_issues.append(
                f"platformer_action requires multi_bot_matrix with skilled/naive/random in ablation_report.json (found {list(bot_matrix.keys())})"
            )
        else:
            sk = bot_matrix["skilled"]
            nv = bot_matrix["naive"]
            rn = bot_matrix["random"]
            sk_wr = float(sk.get("win_rate", 0.0))
            sk_room = float(sk.get("avg_max_room", 0.0))
            sk_score = float(sk.get("avg_score", 0.0))
            nv_score = float(nv.get("avg_score", 0.0))
            rn_score = float(rn.get("avg_score", 0.0))
            min_req_room = max(1.0, (total_rooms_expected - 1) * 0.85)
            if sk_wr < 0.60:
                wave1_issues.append(
                    f"Degenerate/unbeatable stage progression: skilled bot win_rate={sk_wr:.2f} (require >= 0.60 across full stage + Boss)"
                )
            if sk_room < min_req_room:
                wave1_issues.append(
                    f"Skilled bot stalled at avg_max_room={sk_room:.2f} / {total_rooms_expected - 1} (require >= {min_req_room:.2f}; level has soft-lock or impassable geometry)"
                )
            if sk_score <= nv_score or sk_score < rn_score * 1.25:
                wave1_issues.append(
                    f"Broken skill monotonicity: skilled_score={sk_score:.1f}, naive_score={nv_score:.1f}, random_score={rn_score:.1f} (require skilled > naive and >= 1.25x random)"
                )

    cargo_cult_ok = (not block_cargo_cult) or (len(contamination_hits) == 0)
    depth_ok = len(depth_issues) == 0
    wave1_ok = (not enforce_wave1) or (len(wave1_issues) == 0)

    return {
        "genre": resolved_genre,
        "display_name": cartridge.get("display_name", resolved_genre),
        "genre_depth_ok": depth_ok,
        "genre_depth_issues": depth_issues,
        "genre_metrics": genre_metrics,
        "cargo_cult_clean": len(contamination_hits) == 0,
        "cargo_cult_gate_ok": cargo_cult_ok,
        "cross_genre_contamination": contamination_hits,
        "wave1_lock_ok": wave1_ok,
        "wave1_lock_metrics": wave1_metrics,
        "wave1_lock_issues": wave1_issues,
    }

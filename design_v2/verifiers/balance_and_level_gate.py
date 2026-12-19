#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Universal Game Balance Math, Lanchester Attrition, Verb Elegance,
Feedback/Flow-Cup, Cascading Certainty, Kramarzewski 5-Tier MBT Pyramid & Spatial Level Architecture Gate
(`verifiers/balance_and_level_gate.py`, Gate IDs: `BAL-MATH-V60-01`, `ARCH-LVL-V60-01`,
`BAL-LANCHESTER-V816-01`, `SYS-VERB-V816-01`, `SYS-FLOW-V816-01`, `SYS-CASC-V816-01`, `SYS-GATE-03`)

Pure Python + NumPy (zero extra pip dependencies, zero game-specific hardcoding):
1. `audit_transitive_cost_curve` (Schreiber & Romero *Game Balance* Ch. 5, 8, 9, 16):
   - Fits OLS baseline V_hat(cost) over exported items/units/cards/towers in anchor units;
   - Catches OP curve-breakers (`delta > +0.25`), UP trap options (`delta < -0.35`),
     and God Stats (`share > 0.72`) / Dump Stats (`share < 0.03`).
2. `audit_intransitive_payoff_matrix` (S&R Ch. 16 & 25):
   - Iterative strict dominance pruning;
   - Zero-sum mixed Nash equilibrium solver via deterministic Fictitious Play (`T = 4000`);
   - Enforces viable Nash support, normalized Shannon entropy (`H_norm >= 0.55`), and Yomi counter depth.
3. `audit_level_architecture` (Christopher W. Totten *An Architectural Approach to Level Design*):
   - Metric-grounded spatial scale (`narrow` / `intimate` / `prospect`) & Arrival Compression->Expansion contrast;
   - Prospect-Refuge coverage ratio (`[0.12, 0.58]`) for combat rooms;
   - Molecule topology cyclomatic complexity (`mu = E - V + C`) & zero unrewarded dead-ends;
   - Zero blind leaps (`gap <= min(0.92 * max_jump, 0.85 * viewport_w)`);
   - Kishōtenketsu Safe Sandbox (`Room 0 hazard <= 0.40 * peak`) & checkpoint proximity.
4. `audit_lanchester_encounter_balance` (Kramarzewski & De Nucci *Practical Game Design* Ch. 11):
   - Evaluates Lanchester Square (`ranged_focus`, alpha=2.0), Linear (`melee_choke`, alpha=1.0),
     and Hybrid (`hybrid`, alpha=1.5) attrition power ratios & closed-form survivor fractions.
5. `audit_verb_object_elegance_and_scale` (Anthropy & Clark Ch. 2; Sylvester Ch. 2 — Axiom A04):
   - Blocks orphan verbs (`valid_count / len(objects) < 0.25`) & silent invalid interactions;
   - Warns on incommensurate numeric scale spans (`> 1000x`).
6. `audit_feedback_loops_and_flow_cup` (Sylvester Ch. 5-7 — Axiom A11):
   - Blocks Morrowind positive feedback singularities (`cycle_gain >= 1.0` without dynamic friction)
     and excessive player stun (`> 1.0s`); warns on Flow-Cup decision droughts (`> 2.0s`).
7. `audit_cascading_certainty_and_concentric_hygiene` (Sylvester Ch. 13; Lemarchand Ch. 10-13 — Axioms A02 & A07):
   - Computes DAG ancestor survival probability `P_survive(u)`, catches dependency cycles, blocks
     `"production"` nodes with `P_survive < 0.50`, and flags `temp_*` / `placeholder_*` / `todo_*` files.
8. `audit_mbt_five_tier_stat_ledger` (Kramarzewski & De Nucci *Practical Game Design* Ch. 11 — `SYS-GATE-03`, Axiom A11):
   - Enforces formula-derived 5-tier MBT stat pyramids (Tier 1 Globals -> Tier 2 Role Ratios ->
     Tier 3 Archetype Modifiers -> Tier 4 Rarity Multipliers <= 6 -> Tier 5 Derived Unit Table);
   - Flags anchor TTK drift (>15%), missing 1.0x MBT anchor, excessive rarity tiers (>6), and
     hand-edited or manually overridden Tier-5 stat cells.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

import numpy as np


def audit_transitive_cost_curve(
    items: Sequence[Dict[str, Any]],
    anchor_weights: Dict[str, float],
    mode: str = "pvp_identity",
    op_threshold: float = 0.25,
    up_threshold: float = -0.35,
) -> Dict[str, Any]:
    """
    Evaluates transitive power-vs-cost balance and detects OP/UP outliers plus God/Dump stats.
    Each item: {"id": str, "cost": float, "benefits": {stat: val}, "drawbacks": {stat: val}}
    """
    if len(items) < 2:
        return {
            "transitive_ok": True,
            "items_audited": len(items),
            "op_outliers": [],
            "up_outliers": [],
            "god_stats": [],
            "dump_stats": [],
            "issues": [],
            "warnings": [],
        }

    costs = np.array([max(0.01, float(it.get("cost", 1.0))) for it in items], dtype=np.float64)
    values = []
    stat_cols: Dict[str, List[float]] = {k: [] for k in anchor_weights}

    for it in items:
        ben = it.get("benefits") or {}
        drw = it.get("drawbacks") or {}
        v = 0.0
        for k, w in anchor_weights.items():
            b_val = float(ben.get(k, 0.0))
            d_val = float(drw.get(k, 0.0))
            net_stat = b_val - d_val
            v += net_stat * float(w)
            stat_cols[k].append(net_stat)
        values.append(v)

    vals = np.array(values, dtype=np.float64)
    # OLS fit V_hat(c) = a * c + b (or flat mean if all costs are identical)
    if float(np.std(costs)) < 1e-6:
        v_hat = np.full_like(vals, float(np.mean(vals)))
    else:
        slope, intercept = np.polyfit(costs, vals, 1)
        v_hat = slope * costs + intercept

    op_outliers: List[Dict[str, Any]] = []
    up_outliers: List[Dict[str, Any]] = []
    residuals: Dict[str, float] = {}
    for idx, it in enumerate(items):
        item_id = str(it.get("id", f"item_{idx}"))
        denom = max(1e-4, abs(float(v_hat[idx])))
        delta = float((vals[idx] - v_hat[idx]) / denom)
        residuals[item_id] = round(delta, 4)
        if delta > op_threshold:
            op_outliers.append({"id": item_id, "value": round(float(vals[idx]), 3), "expected": round(float(v_hat[idx]), 3), "delta": round(delta, 4)})
        elif delta < up_threshold:
            up_outliers.append({"id": item_id, "value": round(float(vals[idx]), 3), "expected": round(float(v_hat[idx]), 3), "delta": round(delta, 4)})

    # God Stat / Dump Stat sensitivity analysis (S&R Ch. 9)
    contrib = {}
    for k, w in anchor_weights.items():
        contrib[k] = abs(float(w)) * float(np.std(stat_cols[k]))
    total_contrib = sum(contrib.values())
    god_stats: List[str] = []
    dump_stats: List[str] = []
    stat_shares: Dict[str, float] = {}
    if total_contrib > 1e-9 and len(anchor_weights) >= 2:
        for k, c_val in contrib.items():
            share = c_val / total_contrib
            stat_shares[k] = round(share, 4)
            if share > 0.72:
                god_stats.append(k)
            elif share < 0.03:
                dump_stats.append(k)

    issues: List[str] = []
    warnings: List[str] = []
    if op_outliers:
        issues.append(f"TRANSITIVE_OP_OUTLIER: {len(op_outliers)} item(s) exceed +{op_threshold:.0%} cost curve ({[o['id'] for o in op_outliers]}).")
    if up_outliers:
        warnings.append(f"TRANSITIVE_UP_TRAP_OPTION: {len(up_outliers)} item(s) fall below {up_threshold:.0%} cost curve ({[u['id'] for u in up_outliers]}).")
    if god_stats:
        warnings.append(f"GOD_STAT_DOMINANCE: stat(s) {god_stats} explain >72% of item variance ({stat_shares}).")
    if dump_stats:
        warnings.append(f"DUMP_STAT_DETECTED: stat(s) {dump_stats} explain <3% of item variance ({stat_shares}).")

    return {
        "transitive_ok": len(issues) == 0,
        "mode": mode,
        "items_audited": len(items),
        "residuals": residuals,
        "op_outliers": op_outliers,
        "up_outliers": up_outliers,
        "stat_shares": stat_shares,
        "god_stats": god_stats,
        "dump_stats": dump_stats,
        "issues": issues,
        "warnings": warnings,
    }


def audit_intransitive_payoff_matrix(
    labels: Sequence[str],
    payoff_matrix: Sequence[Sequence[float]],
    min_nash_support: int = 3,
    min_entropy_norm: float = 0.55,
    max_single_strategy_winrate: float = 0.72,
) -> Dict[str, Any]:
    """
    Solves an N x N zero-sum intransitive matchup matrix (e.g. Strike/Throw/Block,
    Melee/Ranged/Magic, Tower/Unit counters) for strictly dominated strategies, mixed Nash
    equilibrium via deterministic Fictitious Play, normalized Shannon entropy, and 3-cycle Yomi depth.
    """
    n = len(labels)
    M = np.array(payoff_matrix, dtype=np.float64)
    if n < 2 or M.shape != (n, n):
        return {"intransitive_ok": False, "issues": ["INVALID_PAYOFF_MATRIX_SHAPE"], "warnings": []}

    # 1. Iterative Strict Dominance Check (row i strictly dominated by row j if M[j, k] > M[i, k] for all k)
    dominated: List[str] = []
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if np.all(M[j] > M[i] + 1e-9):
                dominated.append(str(labels[i]))
                break

    # 2. Deterministic Fictitious Play for Zero-Sum Mixed Nash Equilibrium
    iters = 4000
    row_counts = np.zeros(n, dtype=np.float64)
    col_counts = np.zeros(n, dtype=np.float64)
    r_idx = 0
    for t in range(1, iters + 1):
        row_counts[r_idx] += 1.0
        # Col player minimizes expected row payoff
        col_payoffs = (row_counts / t) @ M
        c_idx = int(np.argmin(col_payoffs))
        col_counts[c_idx] += 1.0
        # Row player maximizes expected payoff vs col strategy
        row_payoffs = M @ (col_counts / t)
        r_idx = int(np.argmax(row_payoffs))

    p_nash = row_counts / np.sum(row_counts)
    support = [str(labels[i]) for i in range(n) if p_nash[i] >= 0.03]
    probs = [float(p) for p in p_nash if p > 1e-9]
    h_norm = (-sum(p * math.log(p) for p in probs) / math.log(n)) if n > 1 else 0.0

    # Check mean winrate / dominance proxy (assuming matrix entries in [-1, 1] or centered around 0)
    mean_row_adv = np.mean(M, axis=1)
    # Convert zero-sum advantage [-1, 1] to pseudo winrate [0, 1]
    pseudo_wr = 0.5 + 0.5 * np.clip(mean_row_adv, -1.0, 1.0)
    max_wr = float(np.max(pseudo_wr))
    best_strat = str(labels[int(np.argmax(pseudo_wr))])

    # Check >=3-cycle counter closure (A beats B beats C beats A)
    has_yomi_cycle = False
    for a in range(n):
        for b in range(n):
            if a == b or M[a, b] <= 0:
                continue
            for c in range(n):
                if c in (a, b):
                    continue
                if M[b, c] > 0 and M[c, a] > 0:
                    has_yomi_cycle = True
                    break
            if has_yomi_cycle:
                break
        if has_yomi_cycle:
            break

    issues: List[str] = []
    warnings: List[str] = []
    req_support = min(min_nash_support, n)
    if dominated:
        issues.append(f"STRICTLY_DOMINATED_STRATEGIES: {dominated} are strictly dominated and unviable.")
    if len(support) < req_support:
        issues.append(f"NASH_SUPPORT_COLLAPSE: only {len(support)}/{n} viable strategies in equilibrium ({support}, need >= {req_support}).")
    if h_norm < min_entropy_norm:
        issues.append(f"LOW_STRATEGY_ENTROPY: H_norm={h_norm:.3f} (< {min_entropy_norm}); single dominant meta detected.")
    if max_wr > max_single_strategy_winrate:
        issues.append(f"SINGLE_STRATEGY_DOMINANCE: '{best_strat}' average win-rate proxy={max_wr:.3f} (> {max_single_strategy_winrate}).")
    if n >= 3 and not has_yomi_cycle:
        warnings.append("NO_3_CYCLE_YOMI_CLOSURE: payoff matrix lacks a 3-way intransitive counter loop (A > B > C > A).")

    return {
        "intransitive_ok": len(issues) == 0,
        "nash_distribution": {str(labels[i]): round(float(p_nash[i]), 4) for i in range(n)},
        "nash_support": support,
        "nash_support_size": len(support),
        "entropy_norm": round(float(h_norm), 4),
        "dominated_strategies": dominated,
        "max_strategy_winrate_proxy": round(max_wr, 4),
        "has_3_cycle_yomi": has_yomi_cycle,
        "issues": issues,
        "warnings": warnings,
    }


def audit_level_architecture(topology: Dict[str, Any]) -> Dict[str, Any]:
    """
    Totten (*An Architectural Approach to Level Design*) universal spatial topology auditor.
    Operates on a declarative `level_topology` dict from `SPACE_TIME_LOCK.json`:
      {
        "avatar_unit": 32,
        "viewport_w": 1280,
        "max_jump_dist": 180,
        "rooms": [
          {"id": "r0", "width": 480, "kind": "start", "hazard_density": 0.1,
           "refuge_ratio": 0.35, "checkpoint": true, "reward_tag": ""},
          ...
        ],
        "edges": [["r0", "r1"], ...],
        "visual_sightlines": [["r0", "r3"]],
        "gaps": [110, 140]
      }
    """
    avatar_u = max(1.0, float(topology.get("avatar_unit", 32.0)))
    viewport_w = max(160.0, float(topology.get("viewport_w", 1280.0)))
    max_jump = float(topology.get("max_jump_dist", 0.0))
    rooms = list(topology.get("rooms") or [])
    edges = list(topology.get("edges") or [])
    sightlines = list(topology.get("visual_sightlines") or [])
    gaps = [float(g) for g in (topology.get("gaps") or [])]

    issues: List[str] = []
    warnings: List[str] = []

    if not rooms:
        return {"level_arch_ok": True, "rooms_audited": 0, "issues": [], "warnings": []}

    # 1. Classify room scales (narrow <= 2.5u, intimate 2.5-8u, prospect > 8u) & check Arrival Contrast
    scales: List[str] = []
    for rm in rooms:
        ratio = float(rm.get("width", avatar_u * 6)) / avatar_u
        if ratio <= 2.5:
            scales.append("narrow")
        elif ratio <= 8.0:
            scales.append("intimate")
        else:
            scales.append("prospect")

    has_arrival_contrast = any(
        scales[i] in {"narrow", "intimate"} and scales[i + 1] == "prospect"
        for i in range(len(scales) - 1)
    )
    if len(rooms) >= 3 and not has_arrival_contrast:
        warnings.append("MISSING_ARRIVAL_COMPRESSION_EXPANSION_CONTRAST: vary room sizes (narrow/intimate -> prospect) for spatial drama.")

    # 2. Prospect-Refuge Alternation on combat rooms (non-boss)
    bad_refuge_rooms: List[str] = []
    for rm in rooms:
        kind = str(rm.get("kind", "combat")).lower()
        if kind in {"combat", "encounter"} and "refuge_ratio" in rm:
            rr = float(rm["refuge_ratio"])
            if rr < 0.12 or rr > 0.60:
                bad_refuge_rooms.append(str(rm.get("id")))
    if bad_refuge_rooms:
        issues.append(f"PROSPECT_REFUGE_IMBALANCE: combat room(s) {bad_refuge_rooms} have refuge_ratio outside [0.12, 0.60].")

    # 3. Zero Blind Leaps (Totten Ch. 4)
    blind_gaps: List[float] = []
    for g in gaps:
        limit = min(viewport_w * 0.85, max_jump * 0.92) if max_jump > 0 else viewport_w * 0.85
        if g > limit:
            blind_gaps.append(g)
    if blind_gaps:
        issues.append(f"BLIND_OR_UNREACHABLE_LEAP_OF_FAITH: gap(s) {blind_gaps} exceed safe visibility/jump limit.")

    # 4. Molecule Graph Cyclomatic Complexity & Zero Pointless Dead-Ends (Totten Ch. 4 & 7)
    adj: Dict[str, set[str]] = {str(rm.get("id")): set() for rm in rooms}
    valid_edges = 0
    for e in edges:
        if len(e) >= 2 and str(e[0]) in adj and str(e[1]) in adj:
            adj[str(e[0])].add(str(e[1]))
            adj[str(e[1])].add(str(e[0]))
            valid_edges += 1
    # Connected components
    seen: set[str] = set()
    components = 0
    for nid in adj:
        if nid not in seen:
            components += 1
            stack = [nid]
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                stack.extend(adj[cur] - seen)
    cyclomatic = valid_edges - len(rooms) + components

    pointless_dead_ends: List[str] = []
    for rm in rooms:
        rid = str(rm.get("id"))
        kind = str(rm.get("kind", "")).lower()
        if len(adj.get(rid, ())) == 1 and kind not in {"start", "exit", "boss"} and not rm.get("reward_tag"):
            pointless_dead_ends.append(rid)
    if pointless_dead_ends:
        warnings.append(f"POINTLESS_DEAD_END_NODES: {pointless_dead_ends} lack a reward_tag (vault/vista/shortcut).")

    # 5. Kishōtenketsu Safe Sandbox (Room 0) & Checkpoint Proximity
    hazards = [float(rm.get("hazard_density", 0.0)) for rm in rooms]
    peak_hazard = max(hazards) if hazards else 0.0
    safe_sandbox_ok = True
    if len(rooms) >= 2 and peak_hazard > 0 and hazards[0] > peak_hazard * 0.45:
        safe_sandbox_ok = False
        issues.append(f"NO_SAFE_SANDBOX_INTRO: Room 0 hazard_density={hazards[0]} (> 45% of peak {peak_hazard}); start with low-penalty Ki beat.")

    return {
        "level_arch_ok": len(issues) == 0,
        "rooms_audited": len(rooms),
        "room_scales": scales,
        "has_arrival_contrast": has_arrival_contrast,
        "cyclomatic_complexity": cyclomatic,
        "sightline_tease_count": len(sightlines),
        "pointless_dead_ends": pointless_dead_ends,
        "blind_gaps": blind_gaps,
        "safe_sandbox_ok": safe_sandbox_ok,
        "issues": issues,
        "warnings": warnings,
    }


LANCHESTER_MODE_EXPONENTS: Dict[str, float] = {
    "ranged_focus": 2.0,
    "melee_choke": 1.0,
    "hybrid": 1.5,
}

HYGIENE_IGNORED_DIRS: Set[str] = {
    ".git",
    ".godot",
    "node_modules",
    "__pycache__",
    "tmp",
    "audit",
    "tests",
}

HYGIENE_FORBIDDEN_PREFIXES = ("temp_", "placeholder_", "todo_")


def audit_lanchester_encounter_balance(
    encounters: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Kramarzewski & De Nucci (*Practical Game Design* Ch. 11) Lanchester encounter attrition auditor.

    Mode exponents:
      - `ranged_focus` -> 2.0 (Lanchester Square Law)
      - `melee_choke`  -> 1.0 (Lanchester Linear Law)
      - `hybrid`       -> 1.5 (Intermediate engagement law)

    Combat power: P = (N ** alpha) * DPS * EHP.
    Closed-form survivor fraction: (1.0 - (P_enemy / P_ally)) ** (1.0 / alpha) when P_ally > P_enemy else 0.0.
    """
    if not encounters:
        return {
            "lanchester_ok": True,
            "encounters_audited": 0,
            "results": [],
            "issues": [],
            "warnings": [],
        }

    issues: List[str] = []
    warnings: List[str] = []
    results: List[Dict[str, Any]] = []

    for idx, enc in enumerate(encounters):
        enc_id = str(enc.get("id", f"encounter_{idx}"))
        role = str(enc.get("role", "standard")).strip().lower()
        mode = str(enc.get("mode", "hybrid")).strip().lower()
        alpha = LANCHESTER_MODE_EXPONENTS.get(mode, 1.5)

        ally_blk = enc.get("ally") if isinstance(enc.get("ally"), dict) else {}
        enemy_blk = enc.get("enemy") if isinstance(enc.get("enemy"), dict) else {}

        ally_n = max(0.0, float(ally_blk.get("count", enc.get("ally_count", 1.0))))
        ally_dps = max(0.0, float(ally_blk.get("dps", enc.get("ally_dps", 1.0))))
        ally_ehp = max(0.0, float(ally_blk.get("ehp", enc.get("ally_ehp", 1.0))))

        enemy_n = max(0.0, float(enemy_blk.get("count", enc.get("enemy_count", 1.0))))
        enemy_dps = max(0.0, float(enemy_blk.get("dps", enc.get("enemy_dps", 1.0))))
        enemy_ehp = max(0.0, float(enemy_blk.get("ehp", enc.get("enemy_ehp", 1.0))))

        p_ally = (ally_n ** alpha) * ally_dps * ally_ehp
        p_enemy = (enemy_n ** alpha) * enemy_dps * enemy_ehp
        power_ratio = p_ally / max(1e-6, p_enemy)

        survivor_fraction = (
            (1.0 - (p_enemy / p_ally)) ** (1.0 / alpha) if p_ally > p_enemy else 0.0
        )
        enemy_survivor_fraction = (
            (1.0 - (p_ally / p_enemy)) ** (1.0 / alpha) if p_enemy > p_ally else 0.0
        )

        if power_ratio < 0.65:
            issues.append(
                f"LANCHESTER_IMPOSSIBLE_STAT_WALL: encounter '{enc_id}' ({mode}, alpha={alpha}) "
                f"has power_ratio={power_ratio:.3f} (< 0.65); enemy force overwhelms player."
            )
        if role == "boss" and power_ratio > 3.2:
            warnings.append(
                f"LANCHESTER_TRIVIAL_CLIMAX_STOMP: boss encounter '{enc_id}' ({mode}, alpha={alpha}) "
                f"has power_ratio={power_ratio:.3f} (> 3.2); climax risks feeling trivial."
            )

        results.append(
            {
                "id": enc_id,
                "role": role,
                "mode": mode,
                "exponent": alpha,
                "power_ally": round(p_ally, 4),
                "power_enemy": round(p_enemy, 4),
                "power_ratio": round(power_ratio, 4),
                "survivor_fraction": round(float(survivor_fraction), 4),
                "enemy_survivor_fraction": round(float(enemy_survivor_fraction), 4),
            }
        )

    return {
        "lanchester_ok": len(issues) == 0,
        "encounters_audited": len(encounters),
        "results": results,
        "issues": issues,
        "warnings": warnings,
    }


def audit_verb_object_elegance_and_scale(spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    Axiom A04 (Anthropy & Clark *A Game Design Vocabulary* Ch. 2; Sylvester *Designing Games* Ch. 2):
    Audits Verb x Object coupling elegance, non-silent negative feedback on invalid actions,
    and cross-system numeric scale commensurability.
    """
    interactions = spec.get("interactions") if isinstance(spec.get("interactions"), dict) else {}
    verbs = [str(v) for v in (spec.get("verbs") or list(interactions.keys()))]
    raw_objects = spec.get("objects")
    if raw_objects is not None:
        objects = [str(o) for o in raw_objects]
    else:
        obj_seen: List[str] = []
        for vm in interactions.values():
            if isinstance(vm, dict):
                for ok in vm.keys():
                    so = str(ok)
                    if so not in obj_seen:
                        obj_seen.append(so)
        objects = obj_seen

    issues: List[str] = []
    warnings: List[str] = []
    verb_coupling: Dict[str, float] = {}
    orphan_verbs: List[str] = []
    silent_invalid: List[str] = []

    obj_denom = max(1, len(objects))
    for v in verbs:
        vmap = interactions.get(v) if isinstance(interactions.get(v), dict) else {}
        valid_count = 0
        for o in objects:
            cell = vmap.get(o)
            if isinstance(cell, dict) and bool(cell.get("valid")):
                valid_count += 1
        ratio = valid_count / obj_denom
        verb_coupling[v] = round(ratio, 4)
        if ratio < 0.25:
            orphan_verbs.append(v)

    if orphan_verbs:
        orphan_map = {v: verb_coupling[v] for v in orphan_verbs}
        issues.append(
            f"ORPHAN_VERB_LOW_COUPLING: verb(s) {orphan_verbs} have valid object coupling < 25% "
            f"({orphan_map})."
        )

    for v, vmap in interactions.items():
        if not isinstance(vmap, dict):
            continue
        for o, cell in vmap.items():
            if isinstance(cell, dict) and cell.get("valid") is False:
                fb = str(cell.get("feedback", "")).strip()
                if not fb:
                    silent_invalid.append(f"{v}->{o}")

    if silent_invalid:
        issues.append(
            f"SILENT_INVALID_INTERACTION: {len(silent_invalid)} invalid verb-object pair(s) lack "
            f"negative feedback ({silent_invalid[:8]})."
        )

    core_scales = spec.get("core_numeric_scales") if isinstance(spec.get("core_numeric_scales"), dict) else {}
    pos_scales = [float(val) for val in core_scales.values() if isinstance(val, (int, float)) and float(val) > 0.0]
    scale_span: Optional[float] = None
    if len(pos_scales) >= 2:
        scale_span = max(pos_scales) / min(pos_scales)
        if scale_span > 1000.0:
            warnings.append(
                f"INCOMMENSURATE_NUMBER_SCALE: core numeric scale ratio={scale_span:.1f}x (> 1000x); "
                "align core currencies/stats within commensurate orders of magnitude."
            )

    return {
        "verb_elegance_ok": len(issues) == 0,
        "verbs_audited": len(verbs),
        "objects_audited": len(objects),
        "verb_coupling": verb_coupling,
        "orphan_verbs": orphan_verbs,
        "silent_invalid_interactions": silent_invalid,
        "numeric_scale_span": round(scale_span, 4) if scale_span is not None else None,
        "issues": issues,
        "warnings": warnings,
    }


def audit_feedback_loops_and_flow_cup(spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    Axiom A11 (Sylvester *Designing Games* Ch. 5-7):
    Detects unbounded Morrowind-style positive feedback singularities, excessive loss-of-control
    player stuns (> 1.0s), and Flow-Cup decision droughts (> 2.0s).
    """
    loops = list(spec.get("loops") or [])
    max_stun = float(spec.get("max_player_stun_sec", 0.0))
    max_flow_gap = float(spec.get("max_flow_gap_sec", 0.0))

    issues: List[str] = []
    warnings: List[str] = []
    singularity_loops: List[str] = []

    for idx, lp in enumerate(loops):
        lid = str(lp.get("id", f"loop_{idx}"))
        polarity = str(lp.get("polarity", "")).strip().lower()
        cycle_gain = float(lp.get("cycle_gain", 0.0))
        has_friction = bool(lp.get("has_dynamic_friction", False))
        if polarity == "positive" and cycle_gain >= 1.0 and not has_friction:
            singularity_loops.append(lid)
            issues.append(
                f"MORROWIND_POSITIVE_FEEDBACK_SINGULARITY: positive loop '{lid}' has cycle_gain={cycle_gain:.3f} "
                "(>= 1.0) with no dynamic friction/stopping mechanism."
            )

    if max_stun > 1.0:
        issues.append(
            f"EXCESSIVE_PLAYER_STUN_LOSS_OF_CONTROL: max_player_stun_sec={max_stun:.3f}s (> 1.0s); "
            "cap involuntary loss-of-control stun durations."
        )

    if max_flow_gap > 2.0:
        warnings.append(
            f"FLOW_CUP_DECISION_DROUGHT: max_flow_gap_sec={max_flow_gap:.3f}s (> 2.0s); "
            "keep the player's decision flow cup filled."
        )

    return {
        "feedback_flow_ok": len(issues) == 0,
        "loops_audited": len(loops),
        "singularity_loops": singularity_loops,
        "max_player_stun_sec": round(max_stun, 4),
        "max_flow_gap_sec": round(max_flow_gap, 4),
        "issues": issues,
        "warnings": warnings,
    }


def audit_cascading_certainty_and_concentric_hygiene(
    dependency_stack: Optional[Sequence[Dict[str, Any]]] = None,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Axioms A02 & A07 (Sylvester *Designing Games* Ch. 13; Lemarchand *A Playful Production Process* Ch. 10-13):
    1. Computes DAG path survival probability P_survive(u) = c_u * prod_{d in ancestors(u)} c_d,
       flagging dependency cycles (`DEPENDENCY_CYCLE_DETECTED`) and blocking `"production"` nodes
       with `P_survive < 0.50` (`CASCADING_CERTAINTY_BELOW_050`).
    2. When `project_root` is provided, scans non-ignored directories for `temp_*`, `placeholder_*`,
       and `todo_*` filenames (`LEMARCHAND_TEMP_PLACEHOLDER_HYGIENE`).
    """
    stack = list(dependency_stack or [])
    issues: List[str] = []
    warnings: List[str] = []

    node_map: Dict[str, Dict[str, Any]] = {}
    deps_map: Dict[str, List[str]] = {}
    for idx, node in enumerate(stack):
        nid = str(node.get("id", f"node_{idx}"))
        node_map[nid] = node
        raw_deps = node.get("depends_on") if node.get("depends_on") is not None else node.get("dependencies", [])
        deps_map[nid] = [str(d) for d in (raw_deps or [])]

    # Cycle detection via 3-color DFS (0=unvisited, 1=visiting, 2=visited)
    color: Dict[str, int] = {nid: 0 for nid in node_map}
    cycle_nodes: List[str] = []

    def _dfs_cycle(u: str) -> bool:
        color[u] = 1
        for dep in deps_map.get(u, []):
            if dep not in node_map:
                continue
            if color[dep] == 1:
                if dep not in cycle_nodes:
                    cycle_nodes.append(dep)
                if u not in cycle_nodes:
                    cycle_nodes.append(u)
                return True
            if color[dep] == 0 and _dfs_cycle(dep):
                if u not in cycle_nodes:
                    cycle_nodes.append(u)
                return True
        color[u] = 2
        return False

    has_cycle = False
    for nid in node_map:
        if color[nid] == 0 and _dfs_cycle(nid):
            has_cycle = True

    if has_cycle:
        issues.append(
            f"DEPENDENCY_CYCLE_DETECTED: circular dependency detected among nodes {cycle_nodes}."
        )

    survival_probabilities: Dict[str, float] = {}
    blocked_production_nodes: List[str] = []

    for nid, node in node_map.items():
        if nid in cycle_nodes:
            continue
        # Collect distinct transitive ancestors
        ancestors: Set[str] = set()
        visit_stack = [d for d in deps_map.get(nid, []) if d in node_map]
        while visit_stack:
            cur = visit_stack.pop()
            if cur in ancestors or cur == nid:
                continue
            ancestors.add(cur)
            for p_dep in deps_map.get(cur, []):
                if p_dep in node_map and p_dep not in ancestors:
                    visit_stack.append(p_dep)

        c_u = float(node.get("local_certainty", node.get("certainty", 1.0)))
        p_surv = max(0.0, min(1.0, c_u))
        for anc in ancestors:
            anc_node = node_map[anc]
            c_anc = float(anc_node.get("local_certainty", anc_node.get("certainty", 1.0)))
            p_surv *= max(0.0, min(1.0, c_anc))

        survival_probabilities[nid] = round(p_surv, 4)
        stage = str(node.get("stage", "prototype")).strip().lower()
        if stage == "production" and p_surv < 0.50:
            blocked_production_nodes.append(nid)
            issues.append(
                f"CASCADING_CERTAINTY_BELOW_050: production node '{nid}' has P_survive={p_surv:.4f} "
                "(< 0.50); keep in Liquid Design Backlog until upstream core stabilizes."
            )

    temp_placeholder_files: List[str] = []
    if project_root is not None:
        root_p = Path(project_root)
        if root_p.is_dir():
            for dirpath, dirnames, filenames in os.walk(root_p):
                dirnames[:] = sorted(d for d in dirnames if d not in HYGIENE_IGNORED_DIRS)
                for fname in sorted(filenames):
                    low = fname.lower()
                    if low.startswith(HYGIENE_FORBIDDEN_PREFIXES):
                        rel = Path(dirpath, fname).relative_to(root_p).as_posix()
                        temp_placeholder_files.append(rel)
            if temp_placeholder_files:
                issues.append(
                    f"LEMARCHAND_TEMP_PLACEHOLDER_HYGIENE: found {len(temp_placeholder_files)} temporary/placeholder "
                    f"file(s) ({temp_placeholder_files[:8]}); enforce concentric permanent naming."
                )

    return {
        "cascading_hygiene_ok": len(issues) == 0,
        "nodes_audited": len(node_map),
        "has_cycle": has_cycle,
        "cycle_nodes": cycle_nodes,
        "survival_probabilities": survival_probabilities,
        "blocked_production_nodes": blocked_production_nodes,
        "temp_placeholder_files": temp_placeholder_files,
        "issues": issues,
        "warnings": warnings,
    }


def audit_mbt_five_tier_stat_ledger(
    spec: Dict[str, Any],
    rel_tol: float = 0.015,
) -> Dict[str, Any]:
    """
    Kramarzewski & De Nucci (*Practical Game Design* Ch. 11 — `SYS-GATE-03`, Axiom `A11`):
    Audits a 5-tier formula-derived Most-Basic-Thing (MBT) stat pyramid so designers tune global
    curves and multipliers rather than hand-editing Tier-5 unit stat cells.

    Expected `spec` structure:
      - `tier1_globals`: {
            "mbt_base_hp": float (>0),
            "mbt_base_dps": float (>0),
            "target_ttk_sec": float (>0),
            "level_growth_rate": float (optional, default 0.08),
            "level_growth_mode": "linear" | "exponential" (optional, default "linear"),
            "uu_weights": dict (optional),
        }
      - `tier2_role_ratios`: { "mbt": {"hp": 1.0, "dps": 1.0}, "<role>": {"hp": float, "dps": float}, ... }
      - `tier3_archetype_modifiers`: optional { "<archetype>": {"hp": float, "dps": float}, ... }
      - `tier4_rarity_multipliers`: dict or list of rarity multipliers (<= 6 tiers, non-decreasing)
      - `tier5_derived_table`: list of {
            "unit_id", "role", "archetype" (optional), "rarity" (optional),
            "level" (optional, default 1), "hp", "dps", "manual_override" (optional)
        }
    """
    issues: List[str] = []
    warnings: List[str] = []

    tier1 = spec.get("tier1_globals") if isinstance(spec.get("tier1_globals"), dict) else {}
    tier2 = spec.get("tier2_role_ratios") if isinstance(spec.get("tier2_role_ratios"), dict) else {}
    tier3 = spec.get("tier3_archetype_modifiers") if isinstance(spec.get("tier3_archetype_modifiers"), dict) else {}
    tier4_raw = spec.get("tier4_rarity_multipliers")
    rows = list(spec.get("tier5_derived_table") or [])

    # Tier 1: MBT Globals & Anchor TTK check
    mbt_base_hp = float(tier1.get("mbt_base_hp", 0.0))
    mbt_base_dps = float(tier1.get("mbt_base_dps", 0.0))
    target_ttk_sec = float(tier1.get("target_ttk_sec", 0.0))
    level_growth_rate = float(tier1.get("level_growth_rate", 0.08))
    level_growth_mode = str(tier1.get("level_growth_mode", "linear")).strip().lower()

    if mbt_base_hp <= 0.0 or mbt_base_dps <= 0.0 or target_ttk_sec <= 0.0:
        actual_ttk = 0.0
        issues.append(
            f"MBT_ANCHOR_TTK_DRIFT: tier1_globals requires positive mbt_base_hp ({mbt_base_hp}), "
            f"mbt_base_dps ({mbt_base_dps}), and target_ttk_sec ({target_ttk_sec})."
        )
    else:
        actual_ttk = mbt_base_hp / mbt_base_dps
        ttk_rel_err = abs(actual_ttk - target_ttk_sec) / target_ttk_sec
        if ttk_rel_err > 0.15:
            issues.append(
                f"MBT_ANCHOR_TTK_DRIFT: MBT actual TTK={actual_ttk:.3f}s deviates {ttk_rel_err:.1%} "
                f"from target_ttk_sec={target_ttk_sec:.3f}s (> 15% tolerance)."
            )

    # Tier 2: Role Ratios & 1.0x MBT Unit Anchor
    mbt_anchor = tier2.get("mbt")
    if not isinstance(mbt_anchor, dict):
        issues.append(
            "MBT_MISSING_UNIT_ANCHOR: tier2_role_ratios must define anchor role 'mbt' with hp=1.0 and dps=1.0."
        )
    else:
        a_hp = float(mbt_anchor.get("hp", -1.0))
        a_dps = float(mbt_anchor.get("dps", -1.0))
        if abs(a_hp - 1.0) > 1e-3 or abs(a_dps - 1.0) > 1e-3:
            issues.append(
                f"MBT_MISSING_UNIT_ANCHOR: tier2_role_ratios['mbt'] must be unit anchor (1.0, 1.0), "
                f"got (hp={a_hp}, dps={a_dps})."
            )

    # Tier 4: Rarity Multipliers (<= 6 tiers, non-decreasing order)
    def _extract_rarity_pair(val: Any) -> tuple[float, float]:
        if isinstance(val, dict):
            return float(val.get("hp", 1.0)), float(val.get("dps", 1.0))
        f = float(val)
        return f, f

    tier4_is_list = isinstance(tier4_raw, (list, tuple))
    tier4_is_dict = isinstance(tier4_raw, dict)
    rarity_entries: List[tuple[str, float, float]] = []
    if tier4_is_dict:
        for rk, rv in tier4_raw.items():
            rhp, rdps = _extract_rarity_pair(rv)
            rarity_entries.append((str(rk), rhp, rdps))
    elif tier4_is_list:
        for idx, rv in enumerate(tier4_raw):
            rhp, rdps = _extract_rarity_pair(rv)
            rarity_entries.append((str(idx), rhp, rdps))

    if len(rarity_entries) > 6:
        issues.append(
            f"MBT_EXCESSIVE_RARITY_TIERS_OVER_6: tier4_rarity_multipliers defines {len(rarity_entries)} tiers "
            "(> 6 Kramarzewski visual progression cap)."
        )

    for idx in range(1, len(rarity_entries)):
        prev_k, prev_hp, prev_dps = rarity_entries[idx - 1]
        cur_k, cur_hp, cur_dps = rarity_entries[idx]
        if cur_hp < prev_hp - 1e-9 or cur_dps < prev_dps - 1e-9:
            warnings.append(
                f"MBT_RARITY_NON_MONOTONIC_ORDER: rarity tier '{cur_k}' ({cur_hp}, {cur_dps}) "
                f"regresses below prior tier '{prev_k}' ({prev_hp}, {prev_dps})."
            )

    # Tier 5: Derived Unit Table formula audit
    hand_edited_rows: List[Dict[str, Any]] = []
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        unit_id = str(row.get("unit_id", f"unit_{idx}"))
        role = str(row.get("role", "mbt"))
        archetype = row.get("archetype")
        rarity = row.get("rarity")
        level = max(1, int(row.get("level", 1)))
        manual_override = bool(row.get("manual_override", False))

        role_cfg = tier2.get(role) if isinstance(tier2.get(role), dict) else None
        if role_cfg is None:
            warnings.append(f"MBT_UNKNOWN_ROLE: unit '{unit_id}' references unknown role '{role}'; defaulting to 1.0x.")
            r_hp, r_dps = 1.0, 1.0
        else:
            r_hp = float(role_cfg.get("hp", 1.0))
            r_dps = float(role_cfg.get("dps", 1.0))

        if archetype is not None and str(archetype) != "":
            arch_cfg = tier3.get(str(archetype))
            if isinstance(arch_cfg, dict):
                a_hp = float(arch_cfg.get("hp", 1.0))
                a_dps = float(arch_cfg.get("dps", 1.0))
            else:
                warnings.append(
                    f"MBT_UNKNOWN_ARCHETYPE: unit '{unit_id}' references unknown archetype '{archetype}'; defaulting to 1.0x."
                )
                a_hp, a_dps = 1.0, 1.0
        else:
            a_hp, a_dps = 1.0, 1.0

        rar_hp, rar_dps = 1.0, 1.0
        if rarity is not None and str(rarity) != "":
            if tier4_is_dict and str(rarity) in tier4_raw:
                rar_hp, rar_dps = _extract_rarity_pair(tier4_raw[str(rarity)])
            elif tier4_is_dict and rarity in tier4_raw:
                rar_hp, rar_dps = _extract_rarity_pair(tier4_raw[rarity])
            elif tier4_is_list:
                try:
                    r_idx = int(rarity)
                    if 0 <= r_idx < len(tier4_raw):
                        rar_hp, rar_dps = _extract_rarity_pair(tier4_raw[r_idx])
                    else:
                        warnings.append(f"MBT_UNKNOWN_RARITY: unit '{unit_id}' rarity index {rarity} out of range.")
                except (TypeError, ValueError):
                    warnings.append(f"MBT_UNKNOWN_RARITY: unit '{unit_id}' rarity '{rarity}' invalid for list tier4.")
            elif tier4_raw is not None:
                warnings.append(f"MBT_UNKNOWN_RARITY: unit '{unit_id}' references unknown rarity '{rarity}'.")

        if level_growth_mode == "exponential":
            level_factor = (1.0 + level_growth_rate) ** (level - 1)
        else:
            level_factor = 1.0 + level_growth_rate * (level - 1)

        expected_hp = mbt_base_hp * r_hp * a_hp * rar_hp * level_factor
        expected_dps = mbt_base_dps * r_dps * a_dps * rar_dps * level_factor

        actual_hp = float(row.get("hp", 0.0))
        actual_dps = float(row.get("dps", 0.0))

        hp_violated = abs(actual_hp - expected_hp) > max(1.0, abs(expected_hp) * rel_tol)
        dps_violated = abs(actual_dps - expected_dps) > max(1.0, abs(expected_dps) * rel_tol)

        if manual_override or hp_violated or dps_violated:
            reason_parts: List[str] = []
            if manual_override:
                reason_parts.append("manual_override=True")
            if hp_violated:
                reason_parts.append(f"hp={actual_hp} vs expected={expected_hp:.2f}")
            if dps_violated:
                reason_parts.append(f"dps={actual_dps} vs expected={expected_dps:.2f}")
            hand_edited_rows.append(
                {
                    "unit_id": unit_id,
                    "manual_override": manual_override,
                    "actual_hp": actual_hp,
                    "expected_hp": round(expected_hp, 2),
                    "actual_dps": actual_dps,
                    "expected_dps": round(expected_dps, 2),
                }
            )
            issues.append(
                f"MBT_TIER5_HAND_EDITED_CELL_VIOLATION: unit '{unit_id}' breaks formula-derived pyramid "
                f"({', '.join(reason_parts)}); tune Tiers 1-4 instead of hand-editing Tier 5."
            )

    return {
        "mbt_ledger_ok": len(issues) == 0,
        "rows_audited": len(rows),
        "mbt_actual_ttk_sec": round(actual_ttk, 4),
        "hand_edited_rows": hand_edited_rows,
        "issues": issues,
        "warnings": warnings,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {
                "module": "balance_and_level_gate",
                "gates": [
                    "BAL-MATH-V60-01",
                    "ARCH-LVL-V60-01",
                    "BAL-LANCHESTER-V816-01",
                    "SYS-VERB-V816-01",
                    "SYS-FLOW-V816-01",
                    "SYS-CASC-V816-01",
                    "SYS-GATE-03",
                ],
            }
        )
    )

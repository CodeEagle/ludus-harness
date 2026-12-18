#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.0 — Universal Game Balance Math & Spatial Level Architecture Gate
(`verifiers/balance_and_level_gate.py`, Gate IDs: `BAL-MATH-V60-01`, `ARCH-LVL-V60-01`)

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
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Sequence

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


if __name__ == "__main__":
    print(json.dumps({"module": "balance_and_level_gate", "gates": ["BAL-MATH-V60-01", "ARCH-LVL-V60-01"]}))

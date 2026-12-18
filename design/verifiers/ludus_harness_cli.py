#!/usr/bin/env python3
"""
LUDUS-HARNESS Deterministic Symbolic Simulation & Multimodal Gate Verification Engine.

Grounded in first principles from 13 canonical game R&D texts (specifically Celia Hodent 2026
Ch 18.3: symbolic deterministic verifiers must counterbalance connectionist LLM math blindness,
stochastic-parrot hallucinations, automation bias, and metric gaming).

Pure Python 3 standard-library implementation (zero third-party dependencies).

Modules & Gate Coverage:
  1. verify_dependency_and_scope        -> SYS-GATE-01 (Sylvester Ch 13 + Lemarchand Ch 11/15/19)
  2. verify_verb_scene_grammar          -> SYS-GATE-02, 03, 04, 08 (Anthropy & Clark + Sylvester + Kramarzewski + Schell)
  3. verify_balance_and_economy         -> SYS-GATE-05, 06, 07 (Sylvester Ch 5-7 + Kramarzewski Ch 11)
  4. verify_cognitive_ux_and_ethics     -> UX-GATE-01..10 (Hodent 2026 Ch 2-18)
  5. verify_60fps_feel_anim_vfx         -> FEEL-GATE-01..08 (Swink + Cooper + Williams + Gilland + Lemarchand)
  6. verify_audiovisual_structure       -> VIS-GATE-01..06 & AUD-GATE-01..10 (Block + Stevens/Raybould + Marks)
  7. verify_governance_and_qa_transition-> GOV-GATE-01..03 (Lemarchand Ch 27 & Ch 32-33)
"""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple


ENGINE_VERSION = "1.0.0"

SEVERITY_HARD_BLOCK = "HARD_BLOCK"
SEVERITY_WARN = "WARN"

STATUS_PASS = "PASS"
STATUS_WARN = "WARN"
STATUS_HARD_BLOCK = "HARD_BLOCK"

VALID_DISCRETE_TASK_HOURS: Set[int] = {1, 2, 4, 8}
NON_PRODUCTION_ALLOCATIONS: Set[str] = {"LIQUID_BACKLOG", "GREYBOX_PROTOTYPE"}

FORBIDDEN_DARK_PATTERNS: Set[str] = {
    "GUILT_TRIPPING",
    "MONETIZED_LOSS_AVERSION",
    "PREDATORY_FOMO_PASS",
    "PUNISHING_DISENGAGEMENT_STREAK_RESET",
    "INSIDIOUS_PAY_TO_WIN",
    "ARTIFICIAL_FRICTION_PAID_SKIP",
    "REAL_MONEY_VARIABLE_RATIO_LOOTBOX",
    "AUTO_PLAY_COUNTDOWN_OPT_OUT",
}

TEMP_ASSET_NAME_REGEX = re.compile(r"(?i)(^temp|temp_|_temp|playerTest)")

LEMARCHAND_11_BUG_STATES: Set[str] = {
    "New",
    "Acknowledged",
    "Request_information",
    "Claim_fixed",
    "Unable_to_reproduce",
    "Duplicate",
    "Fix_failed",
    "Fixed",
    "Closed_cant_fix",
    "Closed_wont_fix",
    "Closed_wont_or_cant_fix",
    "Reopened",
}

AUTHOR_FORBIDDEN_TARGET_BUG_STATES: Set[str] = {
    "Fixed",
    "Closed_cant_fix",
    "Closed_wont_fix",
    "Closed_wont_or_cant_fix",
}

WAVE_1_FROZEN_STAGES: Set[str] = {
    "S4_WAVE_1_FROZEN",
    "S4_WAVE_2_FROZEN",
    "S4_WAVE_3_CODE_ONLY",
    "S5_RC_SOAK",
}

WAVE_2_FROZEN_STAGES: Set[str] = {
    "S4_WAVE_2_FROZEN",
    "S4_WAVE_3_CODE_ONLY",
    "S5_RC_SOAK",
}

WAVE_1_ART_AUDIO_DISCIPLINES: Set[str] = {
    "ART",
    "ART_2D",
    "ART_3D",
    "ANIMATION",
    "AUDIO",
    "MUSIC",
    "VFX",
}

WAVE_2_DESIGN_DISCIPLINES: Set[str] = {
    "DESIGN",
    "GAME_DESIGN",
    "LEVEL_DESIGN",
    "SYSTEM_DESIGN",
    "SCRIPTING",
    "WRITING",
}


# ============================================================================
# Core Verdict Data Structures
# ============================================================================


@dataclass
class GateFinding:
    """Single deterministic symbolic gate violation or warning with remediation."""

    gate_id: str
    severity: str
    rule_code: str
    subject: str
    measured: Any
    threshold: Any
    theory_anchor: str
    message: str
    remediation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gate_id": self.gate_id,
            "severity": self.severity,
            "rule_code": self.rule_code,
            "subject": self.subject,
            "measured": self.measured,
            "threshold": self.threshold,
            "theory_anchor": self.theory_anchor,
            "message": self.message,
            "remediation": self.remediation,
        }


@dataclass
class ModuleVerdict:
    """Deterministic evaluation summary for a single verification domain."""

    module_name: str
    checked_gates: List[str]
    findings: List[GateFinding] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

    @property
    def hard_block_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == SEVERITY_HARD_BLOCK)

    @property
    def warn_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == SEVERITY_WARN)

    @property
    def status(self) -> str:
        if self.hard_block_count > 0:
            return STATUS_HARD_BLOCK
        if self.warn_count > 0:
            return STATUS_WARN
        return STATUS_PASS

    @property
    def passed(self) -> bool:
        return self.hard_block_count == 0

    @property
    def failed_gate_ids(self) -> List[str]:
        return sorted({f.gate_id for f in self.findings if f.severity == SEVERITY_HARD_BLOCK})

    @property
    def warn_gate_ids(self) -> List[str]:
        return sorted({f.gate_id for f in self.findings if f.severity == SEVERITY_WARN})

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "module_name": self.module_name,
            "status": self.status,
            "passed": self.passed,
            "hard_block_count": self.hard_block_count,
            "warn_count": self.warn_count,
            "checked_gates": list(self.checked_gates),
            "failed_gate_ids": self.failed_gate_ids,
            "warn_gate_ids": self.warn_gate_ids,
            "metrics": self.metrics,
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass
class HarnessVerdict:
    """Aggregated multi-domain symbolic verification verdict across all 7 engines."""

    bundle_id: str
    modules: Dict[str, ModuleVerdict]

    @property
    def total_hard_blocks(self) -> int:
        return sum(m.hard_block_count for m in self.modules.values())

    @property
    def total_warnings(self) -> int:
        return sum(m.warn_count for m in self.modules.values())

    @property
    def overall_status(self) -> str:
        if self.total_hard_blocks > 0:
            return STATUS_HARD_BLOCK
        if self.total_warnings > 0:
            return STATUS_WARN
        return STATUS_PASS

    @property
    def passed(self) -> bool:
        return self.total_hard_blocks == 0

    @property
    def failed_gate_ids(self) -> List[str]:
        gates: Set[str] = set()
        for mod in self.modules.values():
            gates.update(mod.failed_gate_ids)
        return sorted(gates)

    @property
    def warn_gate_ids(self) -> List[str]:
        gates: Set[str] = set()
        for mod in self.modules.values():
            gates.update(mod.warn_gate_ids)
        return sorted(gates)

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "LUDUS-HARNESS",
            "version": ENGINE_VERSION,
            "bundle_id": self.bundle_id,
            "overall_status": self.overall_status,
            "passed": self.passed,
            "total_hard_blocks": self.total_hard_blocks,
            "total_warnings": self.total_warnings,
            "failed_gate_ids": self.failed_gate_ids,
            "warn_gate_ids": self.warn_gate_ids,
            "modules": {name: verdict.to_dict() for name, verdict in self.modules.items()},
        }


# ============================================================================
# Pure-Python Symbolic Math & Graph Helpers
# ============================================================================


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _product(values: Iterable[float]) -> float:
    acc = 1.0
    for val in values:
        acc *= float(val)
    return acc


def pearson_correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute exact Pearson linear correlation coefficient r in [-1, 1]."""
    n = len(xs)
    if n != len(ys) or n < 2:
        return 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = sum((x - mean_x) ** 2 for x in xs)
    den_y = sum((y - mean_y) ** 2 for y in ys)
    if den_x <= 1e-12 or den_y <= 1e-12:
        return 0.0
    return num / math.sqrt(den_x * den_y)


def _average_tie_ranks(values: Sequence[float]) -> List[float]:
    """Assign 1-based average ranks for ties to compute exact Spearman rho."""
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda pair: pair[1])
    ranks = [0.0] * n
    idx = 0
    while idx < n:
        end = idx
        while end + 1 < n and abs(indexed[end + 1][1] - indexed[idx][1]) <= 1e-12:
            end += 1
        avg_rank = (idx + 1 + end + 1) / 2.0
        for pos in range(idx, end + 1):
            ranks[indexed[pos][0]] = avg_rank
        idx = end + 1
    return ranks


def spearman_rank_correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute exact Spearman rank correlation coefficient rho with tie correction."""
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    return pearson_correlation(_average_tie_ranks(xs), _average_tie_ranks(ys))


def enumerate_elementary_cycles(
    adj: Dict[str, List[Tuple[str, Dict[str, Any]]]]
) -> List[Tuple[List[str], List[Dict[str, Any]]]]:
    """
    Enumerate all simple directed cycles in a finite graph without duplicates.
    Each cycle is canonicalized so its lexicographically smallest vertex appears first.
    Returns list of (cycle_nodes_closed, cycle_edge_dicts).
    """
    vertices = sorted(adj.keys())
    vertex_index = {v: i for i, v in enumerate(vertices)}
    cycles: List[Tuple[List[str], List[Dict[str, Any]]]] = []
    seen_signatures: Set[Tuple[Tuple[str, str], ...]] = set()

    for start_idx, start_node in enumerate(vertices):

        def _dfs(
            current: str,
            path_nodes: List[str],
            path_edges: List[Dict[str, Any]],
            visited: Set[str],
        ) -> None:
            for neighbor, edge_data in adj.get(current, []):
                if vertex_index.get(neighbor, -1) < start_idx:
                    continue
                if neighbor == start_node:
                    sig = tuple(
                        (path_nodes[k], path_nodes[(k + 1) % len(path_nodes)])
                        for k in range(len(path_nodes))
                    )
                    if sig not in seen_signatures:
                        seen_signatures.add(sig)
                        cycles.append((path_nodes + [start_node], list(path_edges) + [edge_data]))
                elif neighbor not in visited:
                    visited.add(neighbor)
                    path_nodes.append(neighbor)
                    path_edges.append(edge_data)
                    _dfs(neighbor, path_nodes, path_edges, visited)
                    path_edges.pop()
                    path_nodes.pop()
                    visited.remove(neighbor)

        _dfs(start_node, [start_node], [], {start_node})

    return cycles


# ============================================================================
# 1. Dependency Stack & Dual-Dimension Work-Hour Budget Verifier (SYS-GATE-01)
# ============================================================================


def verify_dependency_and_scope(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify SYS-GATE-01 & Dual-Budget Work-Hour Scoping:
      - Topological sort & cycle detection on dependency stack;
      - Cascading certainty P(v) = c(v) * prod_{u in deps(v)} P(u);
      - Any P(v) < 0.50 allocated to production (not LIQUID_BACKLOG / GREYBOX_PROTOTYPE) -> HARD_BLOCK;
      - All sprint tasks estimated_hours in {1, 2, 4, 8};
      - Zero-crunch budget: weekly_hours_per_member < 50h and sum(remaining_hours) <= budget_cap;
      - S1 Vertical Slice forbidden on 'act_1_opening_tutorial'.
    """
    findings: List[GateFinding] = []
    section = bundle.get("dependency_and_scope", {})
    raw_nodes: List[Dict[str, Any]] = section.get("dependency_stack", [])

    nodes_by_id: Dict[str, Dict[str, Any]] = {}
    for node in raw_nodes:
        nid = str(node.get("module_id", "")).strip()
        if not nid:
            continue
        nodes_by_id[nid] = node

    # Validate dependency references and build graph for Kahn topological sort
    in_degree: Dict[str, int] = {nid: 0 for nid in nodes_by_id}
    dependents: Dict[str, List[str]] = {nid: [] for nid in nodes_by_id}
    valid_deps: Dict[str, List[str]] = {nid: [] for nid in nodes_by_id}

    for nid, node in nodes_by_id.items():
        for dep in node.get("depends_on", []):
            if dep not in nodes_by_id:
                findings.append(
                    GateFinding(
                        gate_id="SYS-GATE-01",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="UNKNOWN_DEPENDENCY_NODE",
                        subject=nid,
                        measured=dep,
                        threshold="existing module_id in dependency_stack",
                        theory_anchor="Sylvester 2013 Ch 13 (Dependency Stack)",
                        message=f"Module '{nid}' depends on undeclared module '{dep}'.",
                        remediation=f"Declare '{dep}' in dependency_stack or move '{nid}' to LIQUID_BACKLOG.",
                    )
                )
            else:
                valid_deps[nid].append(dep)
                dependents[dep].append(nid)
                in_degree[nid] += 1

    queue: deque[str] = deque(sorted(nid for nid, deg in in_degree.items() if deg == 0))
    topo_order: List[str] = []
    working_deg = dict(in_degree)

    while queue:
        u = queue.popleft()
        topo_order.append(u)
        for w in sorted(dependents[u]):
            working_deg[w] -= 1
            if working_deg[w] == 0:
                queue.append(w)

    if len(topo_order) < len(nodes_by_id):
        cycle_nodes = sorted(nid for nid in nodes_by_id if nid not in set(topo_order))
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="DEPENDENCY_CYCLE_DETECTED",
                subject=",".join(cycle_nodes),
                measured=cycle_nodes,
                threshold="DAG (0 cycles)",
                theory_anchor="Sylvester 2013 Ch 13 (Dependency Stack Acyclicity)",
                message=f"Cyclic dependency detected among modules: {cycle_nodes}.",
                remediation="Break circular coupling and isolate foundational Core Gameplay floor.",
            )
        )

    cascading_p: Dict[str, float] = {}
    for nid in topo_order:
        node = nodes_by_id[nid]
        c_val = float(node.get("local_certainty", 0.0))
        if not (0.0 <= c_val <= 1.0):
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="INVALID_CERTAINTY_PROBABILITY",
                    subject=nid,
                    measured=c_val,
                    threshold="[0.0, 1.0]",
                    theory_anchor="Sylvester 2013 Ch 13 [PAGE 336-337]",
                    message=f"Module '{nid}' local_certainty={c_val} outside probability range [0, 1].",
                    remediation="Calibrate local_certainty in [0.0, 1.0] based on playtest validation tier.",
                )
            )
        p_val = c_val * _product(cascading_p[u] for u in valid_deps[nid])
        cascading_p[nid] = round(p_val, 6)
        allocation = str(node.get("allocation_stage", "PRODUCTION")).upper()
        if p_val < 0.50 and allocation not in NON_PRODUCTION_ALLOCATIONS:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="PREMATURE_PRODUCTION_LOW_CASCADING_CERTAINTY",
                    subject=nid,
                    measured={"cascading_certainty": round(p_val, 4), "allocation_stage": allocation},
                    threshold="P(v) >= 0.50 or allocation_stage in {LIQUID_BACKLOG, GREYBOX_PROTOTYPE}",
                    theory_anchor="Sylvester 2013 Ch 13 [PAGE 336-340] (Cascading Uncertainty & Liquid Backlog)",
                    message=(
                        f"Module '{nid}' has cascading certainty P(v)={p_val:.4f} < 0.50 "
                        f"but is prematurely assigned to '{allocation}'."
                    ),
                    remediation=(
                        f"Demote '{nid}' to LIQUID_BACKLOG or GREYBOX_PROTOTYPE until upstream "
                        "Core Gameplay modules reach >= 0.90 playtest-validated certainty."
                    ),
                )
            )

    # Dual-dimension work-hour & anti-crunch scoping checks
    scope_cfg = section.get("sprint_scope", {})
    team_size = int(scope_cfg.get("team_size", 1))
    weekly_hours = float(scope_cfg.get("weekly_hours_per_member", 40.0))
    sprint_weeks = float(scope_cfg.get("sprint_weeks", 2.0))

    if weekly_hours >= 50.0:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="CRUNCH_WEEKLY_HOURS_CLIFF",
                subject="sprint_scope.weekly_hours_per_member",
                measured=weekly_hours,
                threshold="< 50.0 hours/week",
                theory_anchor="Lemarchand 2021 Ch 15 [PAGE 126-130] (Anti-Crunch 50h Productivity Cliff)",
                message=f"Weekly schedule {weekly_hours}h/member breaches the < 50h zero-crunch redline.",
                remediation="Cap weekly_hours_per_member below 50h (target 35-40h) and cut P3/P2 non-load-bearing tasks.",
            )
        )

    computed_capacity = team_size * min(weekly_hours, 49.999) * sprint_weeks
    explicit_cap = scope_cfg.get("zero_crunch_budget_cap_hours")
    budget_cap = min(float(explicit_cap), computed_capacity) if explicit_cap is not None else computed_capacity

    tasks: List[Dict[str, Any]] = scope_cfg.get("tasks", [])
    total_remaining = 0.0
    for task in tasks:
        tid = str(task.get("task_id", "unnamed_task"))
        est = task.get("estimated_hours")
        rem = float(task.get("remaining_hours", est if isinstance(est, (int, float)) else 0.0))
        is_cut = bool(task.get("is_strikethrough_cut", False))

        if not _is_strict_int(est) or est not in VALID_DISCRETE_TASK_HOURS:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="NON_DISCRETE_TASK_GRANULARITY",
                    subject=tid,
                    measured=est,
                    threshold="estimated_hours in {1, 2, 4, 8}",
                    theory_anchor="Lemarchand 2021 Ch 19 [PAGE 167] (Jeremy Gibson Bond {1,2,4,8}h Rule)",
                    message=f"Task '{tid}' has illegal estimated_hours={est} (must be in {{1, 2, 4, 8}}).",
                    remediation="Decompose >8h tasks into {4, 8}h subtasks and round sub-hour tasks into {1, 2}h.",
                )
            )
        if is_cut and abs(rem) > 1e-9:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="STRIKETHROUGH_CUT_TASK_NONZERO_REMAINING",
                    subject=tid,
                    measured=rem,
                    threshold=0.0,
                    theory_anchor="Lemarchand 2021 Ch 19 [PAGE 175] (Burndown Pruning Protocol)",
                    message=f"Strikethrough-cut task '{tid}' still carries remaining_hours={rem}.",
                    remediation="Set remaining_hours=0 while retaining the strikethrough row for audit history.",
                )
            )
        total_remaining += rem

    if total_remaining > budget_cap + 1e-9:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="REMAINING_HOURS_OVER_ZERO_CRUNCH_BUDGET",
                subject="sprint_scope.tasks",
                measured=round(total_remaining, 2),
                threshold=f"<= {budget_cap:.2f} hours",
                theory_anchor="Lemarchand 2021 Ch 19 [PAGE 168-175] (Scoping Gate W_work <= T)",
                message=f"Total remaining hours ({total_remaining:.2f}h) exceed zero-crunch budget ({budget_cap:.2f}h).",
                remediation="Strikethrough non-load-bearing P3/P2 tasks (especially in Act 2B buffer) and zero their remaining hours.",
            )
        )

    # S1 Vertical Slice opening tutorial prohibition
    vs_cfg = section.get("vertical_slice", {})
    vs_seq = str(vs_cfg.get("target_sequence_id", "")).strip()
    if vs_seq.lower() == "act_1_opening_tutorial" or bool(vs_cfg.get("is_opening_tutorial", False)):
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="VERTICAL_SLICE_ON_ACT1_OPENING_TUTORIAL",
                subject="vertical_slice.target_sequence_id",
                measured=vs_seq or "is_opening_tutorial=True",
                threshold="!= 'act_1_opening_tutorial' (choose Act 2A mid-early core loop sequence)",
                theory_anchor="Lemarchand 2021 Ch 11 & Ch 22 [PAGE 91, 198] / Kramarzewski 2023 Ch 3 [PAGE 86]",
                message="S1 Vertical Slice illegally targets 'act_1_opening_tutorial' before Core Loop is mastered.",
                remediation="Select an Act 2A mid-early gameplay sequence with a paper Controls Cheat Sheet; build Act 1 second.",
            )
        )

    return ModuleVerdict(
        module_name="dependency_and_scope",
        checked_gates=["SYS-GATE-01"],
        findings=findings,
        metrics={
            "topological_order": topo_order,
            "cascading_certainties": cascading_p,
            "total_remaining_hours": round(total_remaining, 2),
            "zero_crunch_budget_cap_hours": round(budget_cap, 2),
        },
    )


# ============================================================================
# 2. Verb-Object Matrix & Kishotenketsu Scene Grammar Verifier (SYS-GATE-02,03,04,08)
# ============================================================================


def verify_verb_scene_grammar(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify SYS-GATE-02, SYS-GATE-03, SYS-GATE-04, SYS-GATE-08:
      - SYS-GATE-02: Every core verb coupling ratio >= 0.25 (anti-orphan verb),
                     and every (verb, object) cell non-empty (positive transition or 'ting' robust negative feedback);
      - SYS-GATE-03: Resource-consuming primary action requires zero_cost_fallback: true auxiliary verb;
                     first INTRODUCE scene of a lethal object must have teach_by_death_risk == 0.0 and no pure text popup;
      - SYS-GATE-04: LAYERED scenes require all referenced objects previously INTRODUCEd;
                     mid/late combat scenes forbid unique_ai_movement_rules < 2;
                     at least 1 Moment_of_Inversion across scene sequence;
      - SYS-GATE-08: Block Dead_End_Reward that fails to feed back into core loop.
    """
    findings: List[GateFinding] = []
    section = bundle.get("verb_scene_grammar", {})

    core_verbs: List[Dict[str, Any]] = section.get("core_verbs", [])
    objects: List[Dict[str, Any]] = section.get("interactive_objects", [])
    matrix: Dict[str, Dict[str, Any]] = section.get("verb_object_matrix", {})

    object_ids = [str(obj.get("object_id")) for obj in objects if obj.get("object_id")]
    lethal_objects = {
        str(obj.get("object_id")) for obj in objects if bool(obj.get("is_lethal", False))
    }

    coupling_ratios: Dict[str, float] = {}
    has_resource_consuming_primary = False
    has_zero_cost_fallback = False

    for verb in core_verbs:
        vid = str(verb.get("verb_id", "")).strip()
        if not vid:
            continue
        if bool(verb.get("consumes_resource", False)):
            has_resource_consuming_primary = True
        if bool(verb.get("zero_cost_fallback", False)) and not bool(verb.get("consumes_resource", False)):
            has_zero_cost_fallback = True

        row = matrix.get(vid, {})
        positive_couplings = 0
        for oid in object_ids:
            cell = row.get(oid)
            is_empty = False
            is_positive = False

            if cell is None:
                is_empty = True
            elif isinstance(cell, str):
                cleaned = cell.strip()
                if not cleaned or cleaned.upper() in {"NULL", "NONE", "NO_OP"}:
                    is_empty = True
                elif not cleaned.upper().startswith(("NEGATIVE:", "TING:")):
                    is_positive = True
            elif isinstance(cell, dict):
                outcome = str(cell.get("outcome_type", "")).strip().upper()
                feedback = str(cell.get("feedback", "")).strip()
                if not outcome or outcome in {"NULL", "NONE", "NO_OP"} or not feedback:
                    is_empty = True
                elif outcome == "POSITIVE_TRANSITION":
                    is_positive = True
                elif outcome == "ROBUST_NEGATIVE_FEEDBACK":
                    is_positive = False
                else:
                    is_empty = True
            else:
                is_empty = True

            if is_empty:
                findings.append(
                    GateFinding(
                        gate_id="SYS-GATE-02",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="NULL_VERB_OBJECT_COLLISION_FEEDBACK",
                        subject=f"({vid}, {oid})",
                        measured="NULL/Empty",
                        threshold="Explicit POSITIVE_TRANSITION or ROBUST_NEGATIVE_FEEDBACK ('ting')",
                        theory_anchor="Anthropy & Clark 2014 Ch 2 [PAGE 37-39] (Making Verbs Robust)",
                        message=f"Verb-object pair '({vid}, {oid})' is NULL/empty without feedback.",
                        remediation=(
                            f"Define either a positive state transition or a 'ting'-style audio-visual "
                            f"deflection feedback for '{vid}' acting on '{oid}'."
                        ),
                    )
                )
            elif is_positive:
                positive_couplings += 1

        total_objs = max(len(object_ids), 1)
        ratio = positive_couplings / total_objs
        coupling_ratios[vid] = round(ratio, 4)
        if ratio < 0.25:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-02",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="ORPHAN_VERB_LOW_COUPLING_RATIO",
                    subject=vid,
                    measured=round(ratio, 4),
                    threshold=">= 0.25",
                    theory_anchor="Anthropy & Clark 2014 Ch 2 [PAGE 37, 40-41] / Sylvester 2013 Ch 2 [PAGE 60]",
                    message=(
                        f"Orphan/vestigial verb '{vid}' only couples positively with "
                        f"{positive_couplings}/{total_objs} objects (ratio={ratio:.2f} < 0.25)."
                    ),
                    remediation=f"Fold '{vid}' into a primary high-frequency verb (e.g., shoot cage/door instead of bespoke key).",
                )
            )

    if has_resource_consuming_primary and not has_zero_cost_fallback:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-03",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="MISSING_ZERO_COST_FALLBACK_VERB",
                subject="core_verbs",
                measured={"has_resource_consuming_primary": True, "zero_cost_fallback_present": False},
                threshold="At least 1 verb with zero_cost_fallback == True",
                theory_anchor="Anthropy & Clark 2014 Ch 2 [PAGE 53-55] / Sylvester 2013 Ch 3 [PAGE 87] (Anti-Softlock)",
                message="Resource-consuming primary action lacks a zero_cost_fallback auxiliary verb, risking mid-level softlocks.",
                remediation="Add a zero-resource fallback verb (e.g., slow Hand Dig or melee bash) so ammo depletion never dead-ends.",
            )
        )

    # Kishotenketsu Scene Progression Checks
    scenes: List[Dict[str, Any]] = section.get("scenes", [])
    introduced_so_far: Set[str] = set()
    lethal_first_intro_checked: Set[str] = set()
    inversion_count = 0

    for scene in scenes:
        sid = str(scene.get("scene_id", "unnamed_scene"))
        role = str(scene.get("scene_role", "DEVELOP")).upper()
        stage = str(scene.get("stage", "EARLY")).upper()
        is_combat = bool(scene.get("is_combat", False))
        intro_objs = [str(x) for x in scene.get("introduced_objects", [])]
        ref_objs = [str(x) for x in scene.get("referenced_objects", [])]
        death_risk = float(scene.get("teach_by_death_risk", 0.0))
        pure_text_popup = bool(scene.get("has_pure_text_popup", False))

        if role == "INTRODUCE":
            if pure_text_popup:
                findings.append(
                    GateFinding(
                        gate_id="SYS-GATE-03",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="SARGENT_TUTORIAL_PURE_TEXT_POPUP",
                        subject=sid,
                        measured=True,
                        threshold="has_pure_text_popup == False",
                        theory_anchor="Anthropy & Clark 2014 Ch 1 [PAGE 23-25] (Signs vs. Design)",
                        message=f"INTRODUCE scene '{sid}' relies on a pure-text Sargent Tutorial popup.",
                        remediation="Replace text popup with safe spatial affordances (SMB 1-1 / Tombed safe chamber geometry).",
                    )
                )
            for oid in intro_objs:
                if oid in lethal_objects and oid not in lethal_first_intro_checked:
                    lethal_first_intro_checked.add(oid)
                    if death_risk > 0.0:
                        findings.append(
                            GateFinding(
                                gate_id="SYS-GATE-03",
                                severity=SEVERITY_HARD_BLOCK,
                                rule_code="TEACH_BY_DEATH_ON_LETHAL_INTRO",
                                subject=f"{sid}:{oid}",
                                measured=death_risk,
                                threshold="teach_by_death_risk == 0.0",
                                theory_anchor="Anthropy & Clark 2014 Ch 3 [PAGE 64-67] / Kramarzewski 2023 Ch 9 [PAGE 209] (Ki Safe Intro)",
                                message=(
                                    f"Lethal object '{oid}' is first introduced in '{sid}' with "
                                    f"teach_by_death_risk={death_risk} > 0.0."
                                ),
                                remediation="Reshape geometry (e.g., L-corridor or protective wall/floor) so player observes lethality at 0.0 death risk.",
                            )
                        )

        if role == "LAYERED":
            missing_prereqs = sorted(oid for oid in ref_objs if oid not in introduced_so_far)
            if missing_prereqs:
                findings.append(
                    GateFinding(
                        gate_id="SYS-GATE-04",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="LAYERED_SCENE_UNINTRODUCED_OBJECTS",
                        subject=sid,
                        measured=missing_prereqs,
                        threshold="All referenced_objects must complete INTRODUCE in earlier scenes",
                        theory_anchor="Anthropy & Clark 2014 Ch 3 [PAGE 75-78] / Kramarzewski 2023 Ch 9 (Kishotenketsu Ten)",
                        message=f"LAYERED scene '{sid}' references objects not yet INTRODUCEd: {missing_prereqs}.",
                        remediation="Insert dedicated single-object safe INTRODUCE scenes prior to combining them in a LAYERED encounter.",
                    )
                )

        if role == "INTRODUCE":
            introduced_so_far.update(intro_objs)

        if is_combat and stage in {"MID", "LATE"}:
            unique_ai_rules = int(scene.get("unique_ai_movement_rules", 0))
            if unique_ai_rules < 2:
                findings.append(
                    GateFinding(
                        gate_id="SYS-GATE-04",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="SINGLE_AI_RULE_SWARM_COLLAPSE",
                        subject=sid,
                        measured=unique_ai_rules,
                        threshold="unique_ai_movement_rules >= 2 in MID/LATE combat",
                        theory_anchor="Anthropy & Clark 2014 Ch 3 [PAGE 75-78] (Layering Objects: Imp + Pinky / Fast + Half-Speed)",
                        message=(
                            f"{stage} combat scene '{sid}' has unique_ai_movement_rules={unique_ai_rules} < 2, "
                            "causing enemies to collapse into a single overlapping blob."
                        ),
                        remediation="Layer orthogonal movement archetypes (e.g., shortest-path chaser + flanker or ranged zoning turret).",
                    )
                )

        if bool(scene.get("moment_of_inversion", False)):
            inversion_count += 1

    if inversion_count < 1:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-04",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="MISSING_MOMENT_OF_INVERSION",
                subject="scenes",
                measured=inversion_count,
                threshold=">= 1 Moment_of_Inversion",
                theory_anchor="Anthropy & Clark 2014 Ch 3 [PAGE 79-81] (Wizard of Wor Hunter/Hunted Inversion)",
                message="Scene progression contains zero Moments of Inversion.",
                remediation="Orchestrate at least one role/space inversion beat (e.g., hunted turns hunter or hazard becomes player weapon).",
            )
        )

    # Dead-End Reward Check (SYS-GATE-08)
    for reward in section.get("rewards", []):
        rid = str(reward.get("reward_id", "unnamed_reward"))
        reward_kind = str(reward.get("reward_type", "")).upper()
        feeds_core = bool(reward.get("feeds_back_to_core_loop", True))
        if reward_kind == "DEAD_END_REWARD" or not feeds_core:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-08",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="DEAD_END_REWARD_NO_CORE_LOOP_RETURN",
                    subject=rid,
                    measured={"reward_type": reward_kind, "feeds_back_to_core_loop": feeds_core},
                    threshold="feeds_back_to_core_loop == True (Endogenous Value > 0)",
                    theory_anchor="Anthropy & Clark 2014 Ch 6 [PAGE 158-160] / Schell 2020 Ch 4 Lens #7 (Endogenous Value)",
                    message=f"Reward '{rid}' is a Dead-End Reward disconnected from core verbs and resource decisions.",
                    remediation="Convert extrinsic badge/cutscene trinket into spendable endogenous currency, new verb utility, or tactical risk-reward fuel.",
                )
            )

    return ModuleVerdict(
        module_name="verb_scene_grammar",
        checked_gates=["SYS-GATE-02", "SYS-GATE-03", "SYS-GATE-04", "SYS-GATE-08"],
        findings=findings,
        metrics={
            "verb_coupling_ratios": coupling_ratios,
            "introduced_objects_count": len(introduced_so_far),
            "moments_of_inversion_count": inversion_count,
        },
    )


# ============================================================================
# 3. Game-Theoretic Balance & Economy Verifier (SYS-GATE-05, 06, 07)
# ============================================================================


def verify_balance_and_economy(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify SYS-GATE-05, SYS-GATE-06, SYS-GATE-07:
      - SYS-GATE-05: 2-player zero-sum / constant-sum payoff matrix saddle-point solver;
                     unique Pure Strategy Nash Equilibrium -> HARD_BLOCK (degenerate strategy);
      - SYS-GATE-06: Directed cycle enumeration on attribute/economy graph;
                     any positive feedback closed loop with product(gain) >= 1.0 and no hard-cap damper -> HARD_BLOCK;
      - SYS-GATE-07: UU Unified Unit exchange matrix positivity & no-arbitrage consistency,
                     5-tier modifiers integrity, locked_identity_knobs immutability,
                     S4_POSTPROD modified_parameter_count == 1,
                     max_stun_ms <= 1000 and max_flow_gap_ms <= 2000.
    """
    findings: List[GateFinding] = []
    section = bundle.get("balance_and_economy", {})

    # --- SYS-GATE-05: 2-Player Zero/Constant-Sum Saddle Point & PSNE Solver ---
    combat_game = section.get("core_combat_payoff_matrix", {})
    row_labels: List[str] = combat_game.get("row_strategies", [])
    col_labels: List[str] = combat_game.get("col_strategies", [])
    matrix: List[List[float]] = combat_game.get("row_payoffs", [])

    saddle_points: List[Dict[str, Any]] = []
    row_maximin_val: Optional[float] = None
    col_minimax_val: Optional[float] = None

    if len(matrix) >= 2 and all(len(r) == len(matrix[0]) and len(r) >= 2 for r in matrix):
        num_rows = len(matrix)
        num_cols = len(matrix[0])
        row_mins = [min(float(val) for val in row) for row in matrix]
        col_maxs = [max(float(matrix[r][c]) for r in range(num_rows)) for c in range(num_cols)]
        row_maximin_val = max(row_mins)
        col_minimax_val = min(col_maxs)

        for r_idx in range(num_rows):
            for c_idx in range(num_cols):
                val = float(matrix[r_idx][c_idx])
                if abs(val - row_mins[r_idx]) <= 1e-9 and abs(val - col_maxs[c_idx]) <= 1e-9:
                    saddle_points.append(
                        {
                            "row_index": r_idx,
                            "col_index": c_idx,
                            "row_strategy": row_labels[r_idx] if r_idx < len(row_labels) else f"R{r_idx}",
                            "col_strategy": col_labels[c_idx] if c_idx < len(col_labels) else f"C{c_idx}",
                            "payoff": val,
                        }
                    )

        if len(saddle_points) == 1:
            sp = saddle_points[0]
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-05",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="UNIQUE_PURE_NASH_DEGENERATE_STRATEGY",
                    subject=f"({sp['row_strategy']}, {sp['col_strategy']})",
                    measured={
                        "pure_nash_count": 1,
                        "saddle_point": sp,
                        "row_maximin": row_maximin_val,
                        "col_minimax": col_minimax_val,
                    },
                    threshold="0 pure-strategy Nash equilibria (Mixed Equilibrium RPS / Matching Pennies required)",
                    theory_anchor="Sylvester 2013 Ch 6 & Ch 7 [PAGE 167-169, 187-195] (Anti-Degenerate Strategy & Yomi)",
                    message=(
                        f"Core payoff matrix collapses to a unique Pure-Strategy Nash Equilibrium at "
                        f"({sp['row_strategy']}, {sp['col_strategy']}) with saddle value {sp['payoff']}."
                    ),
                    remediation=(
                        "Introduce cyclic RPS / Matching-Pennies counter-playoffs so row_maximin < col_minimax "
                        "and optimal play requires mixed-strategy Yomi prediction."
                    ),
                )
            )
    else:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-05",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="INVALID_PAYOFF_MATRIX_DIMENSIONS",
                subject="core_combat_payoff_matrix",
                measured=f"{len(matrix)} rows",
                threshold="Rectangular M x N matrix with M >= 2, N >= 2",
                theory_anchor="Sylvester 2013 Ch 7 [PAGE 187-191]",
                message="Core combat payoff matrix is missing or has fewer than 2x2 strategies.",
                remediation="Provide at least a 2x2 (asymmetric) or 3x3 (symmetric) core strategy payoff matrix.",
            )
        )

    # --- SYS-GATE-06: Feedback Loop Gain Cycle Enumeration (Morrowind Singularity) ---
    fb_graph = section.get("feedback_graph", {})
    node_caps: Dict[str, bool] = {
        str(n.get("node_id")): bool(n.get("has_hard_cap_damper", False))
        for n in fb_graph.get("nodes", [])
        if n.get("node_id")
    }
    adj: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {nid: [] for nid in node_caps}
    for edge in fb_graph.get("edges", []):
        src = str(edge.get("source", ""))
        dst = str(edge.get("target", ""))
        if not src or not dst:
            continue
        adj.setdefault(src, []).append((dst, edge))
        adj.setdefault(dst, [])

    evaluated_cycles: List[Dict[str, Any]] = []
    for cycle_nodes, cycle_edges in enumerate_elementary_cycles(adj):
        signed_gain = 1.0
        edge_damped = False
        for edge in cycle_edges:
            g = float(edge.get("gain", 0.0))
            polarity = str(edge.get("polarity", "POSITIVE")).upper()
            if polarity == "NEGATIVE" and g > 0:
                g = -g
            signed_gain *= g
            if bool(edge.get("has_hard_cap_damper", False)):
                edge_damped = True
        node_damped = any(node_caps.get(nid, False) for nid in cycle_nodes[:-1])
        has_damper = edge_damped or node_damped
        is_positive_loop = signed_gain > 0.0

        cycle_info = {
            "cycle": " -> ".join(cycle_nodes),
            "net_signed_gain": round(signed_gain, 4),
            "is_positive_feedback": is_positive_loop,
            "has_hard_cap_damper": has_damper,
        }
        evaluated_cycles.append(cycle_info)

        if is_positive_loop and signed_gain >= 1.0 - 1e-9 and not has_damper:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-06",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="MORROWIND_POSITIVE_FEEDBACK_SINGULARITY",
                    subject=cycle_info["cycle"],
                    measured={"cycle_gain": round(signed_gain, 4), "has_hard_cap_damper": False},
                    threshold="cycle_gain < 1.0 or has_hard_cap_damper == True",
                    theory_anchor="Sylvester 2013 Ch 6 [PAGE 168] (Morrowind Alchemy Singularity) / Schell Lens #52",
                    message=(
                        f"Undamped positive feedback cycle '{cycle_info['cycle']}' has loop gain "
                        f"{signed_gain:.4f} >= 1.0, causing exponential runaway inflation."
                    ),
                    remediation="Reduce edge conversion multipliers so loop product < 1.0 or attach a hard-cap saturation damper.",
                )
            )

    # --- SYS-GATE-07: UU Exchange Matrix, 5-Tier Modifiers, Identity Knobs & Flow Cup ---
    uu_spec = section.get("uu_economy", {})
    resources: List[str] = uu_spec.get("resources", [])
    uu_rates: Dict[str, float] = uu_spec.get("units_per_1_uu", {})
    ex_matrix: List[List[float]] = uu_spec.get("exchange_rate_matrix", [])

    if not resources or len(ex_matrix) != len(resources) or any(len(r) != len(resources) for r in ex_matrix):
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-07",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="INVALID_UU_EXCHANGE_MATRIX_SHAPE",
                subject="uu_economy.exchange_rate_matrix",
                measured=len(ex_matrix),
                threshold=f"{len(resources)}x{len(resources)} square matrix",
                theory_anchor="Kramarzewski 2023 Ch 11 [PAGE 258] (Unified Unit Conversion Matrix)",
                message="UU resource exchange rate matrix dimensions do not match declared resources.",
                remediation="Define a KxK strictly positive, transitive exchange matrix anchored to 1 UU.",
            )
        )
    else:
        k_dim = len(resources)
        matrix_consistent = True
        for i in range(k_dim):
            res_i = resources[i]
            if float(uu_rates.get(res_i, -1.0)) <= 0.0:
                matrix_consistent = False
            for j in range(k_dim):
                rij = float(ex_matrix[i][j])
                if rij <= 0.0:
                    matrix_consistent = False
                    continue
                if i == j and abs(rij - 1.0) > 1e-3:
                    matrix_consistent = False
                rji = float(ex_matrix[j][i])
                if rji <= 0.0 or abs(rij * rji - 1.0) > 1e-2:
                    matrix_consistent = False
                if res_i in uu_rates and resources[j] in uu_rates and float(uu_rates[res_i]) > 0:
                    expected_rij = float(uu_rates[resources[j]]) / float(uu_rates[res_i])
                    if abs(rij - expected_rij) / max(expected_rij, 1e-9) > 1e-2:
                        matrix_consistent = False
                for m in range(k_dim):
                    rjm = float(ex_matrix[j][m])
                    rim = float(ex_matrix[i][m])
                    if rim > 0 and abs(rij * rjm - rim) / rim > 1e-2:
                        matrix_consistent = False

        if not matrix_consistent:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="UU_EXCHANGE_MATRIX_ARBITRAGE_OR_NONPOSITIVE",
                    subject="uu_economy",
                    measured="Inconsistent / non-positive / arbitrageable rates",
                    threshold="R_ij > 0, R_ii == 1, R_ij * R_jk == R_ik == rate_j / rate_i",
                    theory_anchor="Kramarzewski 2023 Ch 11 [PAGE 258] (UU Unified Value Unit Anti-Arbitrage)",
                    message="Resource exchange matrix violates positive-definite UU self-consistency, opening arbitrage loops.",
                    remediation="Derive all pairwise rates R_ij = UU_rate(j) / UU_rate(i) from strictly positive UU anchors.",
                )
            )

    modifiers = section.get("five_tier_modifiers", {})
    required_tiers = (
        "tier_1_globals",
        "tier_2_classes",
        "tier_3_archetypes",
        "tier_4_upgrade_paths",
        "tier_5_auto_derived",
    )
    missing_tiers = [t for t in required_tiers if t not in modifiers]
    manual_t5_edits = int(modifiers.get("tier_5_manual_cell_edits", 0))
    if missing_tiers or manual_t5_edits > 0:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-07",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="FIVE_TIER_MODIFIER_PIPELINE_VIOLATION",
                subject="five_tier_modifiers",
                measured={"missing_tiers": missing_tiers, "tier_5_manual_cell_edits": manual_t5_edits},
                threshold="All 5 tiers present and tier_5_manual_cell_edits == 0",
                theory_anchor="Kramarzewski 2023 Ch 11 [PAGE 261-264] (5-Tier Layered Modifiers)",
                message="5-tier stat modifier hierarchy is incomplete or contains manual Tier-5 cell edits.",
                remediation="Generate Tier-5 troop/level tables 100% deterministically from Tier 1-4 curves.",
            )
        )

    locked_knobs = {str(k) for k in section.get("locked_identity_knobs", [])}
    for patch in section.get("balance_patches", []):
        pid = str(patch.get("patch_id", "unnamed_patch"))
        stage = str(patch.get("stage", "")).upper()
        mod_params = [str(p) for p in patch.get("modified_parameters", [])]
        mod_count = int(patch.get("modified_parameter_count", len(mod_params)))
        effective_count = max(mod_count, len(mod_params)) if mod_params else mod_count

        tampered = sorted(locked_knobs.intersection(mod_params))
        if tampered:
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="LOCKED_IDENTITY_KNOB_TAMPERED",
                    subject=pid,
                    measured=tampered,
                    threshold="Zero overlap with locked_identity_knobs",
                    theory_anchor="Sylvester 2013 Ch 6 [PAGE 175-176] (Lock Identity Knobs at Extreme)",
                    message=f"Balance patch '{pid}' illegally alters locked identity knobs: {tampered}.",
                    remediation="Keep identity knobs locked at extreme; tune peripheral cost, cooldown, noise, or drawback knobs.",
                )
            )

        if stage.startswith("S4") and (mod_count != 1 or effective_count != 1):
            findings.append(
                GateFinding(
                    gate_id="SYS-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="S4_POSTPROD_MULTI_VARIABLE_PATCH",
                    subject=pid,
                    measured={"modified_parameter_count": mod_count, "parameters": mod_params},
                    threshold="modified_parameter_count == 1 in S4_POSTPROD",
                    theory_anchor="Lemarchand 2021 Ch 32 [PAGE 280] (Postproduction Single-Variable Balancing)",
                    message=f"S4 Postproduction patch '{pid}' modifies {effective_count} parameters simultaneously (!= 1).",
                    remediation="Split into isolated single-parameter commits and playtest each change independently.",
                )
            )

    pacing = section.get("decision_flow_pacing", {})
    max_stun_ms = float(pacing.get("max_stun_ms", 0.0))
    max_flow_gap_ms = float(pacing.get("max_flow_gap_ms", 0.0))

    if max_stun_ms > 1000.0:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-07",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="HARD_STUN_EXCEEDS_1000MS",
                subject="decision_flow_pacing.max_stun_ms",
                measured=max_stun_ms,
                threshold="<= 1000.0 ms",
                theory_anchor="Sylvester 2013 Ch 5 [PAGE 149-150] (Anti-Stun Decision Flow Cup Rule)",
                message=f"Hard control-lock stun duration {max_stun_ms}ms exceeds 1000ms player agency limit.",
                remediation="Replace total input paralysis >1000ms with partial debuffs (turn-rate slow or sensory flash) preserving choices.",
            )
        )

    if max_flow_gap_ms > 2000.0:
        findings.append(
            GateFinding(
                gate_id="SYS-GATE-07",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="FLOW_GAP_EXCEEDS_2000MS",
                subject="decision_flow_pacing.max_flow_gap_ms",
                measured=max_flow_gap_ms,
                threshold="<= 2000.0 ms",
                theory_anchor="Sylvester 2013 Ch 5 [PAGE 148-151] (Decision Flow Cup Dry-Out Prevention)",
                message=f"Decision vacuum max_flow_gap_ms={max_flow_gap_ms}ms exceeds 2000ms threshold.",
                remediation="Fill dead cooldown/menu gaps with active cooling, positioning micro-decisions, or sighting intel.",
            )
        )

    return ModuleVerdict(
        module_name="balance_and_economy",
        checked_gates=["SYS-GATE-05", "SYS-GATE-06", "SYS-GATE-07"],
        findings=findings,
        metrics={
            "row_maximin": row_maximin_val,
            "col_minimax": col_minimax_val,
            "pure_nash_equilibria": saddle_points,
            "evaluated_feedback_cycles": evaluated_cycles,
            "max_stun_ms": max_stun_ms,
            "max_flow_gap_ms": max_flow_gap_ms,
        },
    )


# ============================================================================
# 4. Cognitive Neuroscience UX & Benevolent Ethics Verifier (UX-GATE-01..10)
# ============================================================================


def verify_cognitive_ux_and_ethics(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify UX-GATE-01..10 (Hodent 2026):
      - UX-GATE-01: Pre-coding state enumeration completeness (must include invalid_input_feedback);
      - UX-GATE-02: Working memory compiler: non-combat wm_chunk_count <= 3, combat <= 2;
      - UX-GATE-03: Zero timed auto-disappearing critical tutorial popups; zero NPC VO + mismatched popup overlap;
      - UX-GATE-04: Visual typography clarity: font_count <= 3, no red_overload, no near-death black/red blindness;
      - UX-GATE-05: Colorblind dual-channel shape_plus_color == True;
      - UX-GATE-06: Four golden accessibility & anti-toxicity defaults;
      - UX-GATE-07: 10-column Onboarding sequence: no adjacent Difficult nodes, lock_before_key == True, learning_penalty_fatal == False;
      - UX-GATE-08: Eight Dark Patterns zero-tolerance veto scan;
      - UX-GATE-09: VR min_fps >= 90 (when VR enabled);
      - UX-GATE-10: human_playtest_required == True (anti-75% automation bias).
    """
    findings: List[GateFinding] = []
    section = bundle.get("cognitive_ux_and_ethics", {})

    # UX-GATE-01: State enumeration completeness
    specs: List[Dict[str, Any]] = section.get("state_affordance_specs", [])
    if not specs:
        findings.append(
            GateFinding(
                gate_id="UX-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="EMPTY_STATE_ENUMERATION_SPECS",
                subject="state_affordance_specs",
                measured=0,
                threshold=">= 1 pre-code state affordance spec",
                theory_anchor="Hodent 2026 Ch 11 [PAGE 143-144] (Pillar 1: Signs & Feedback State-Enumeration)",
                message="No pre-code state affordance specifications declared.",
                remediation="Enumerate all discrete states (including cooldown/locked invalid_input_feedback) before coding.",
            )
        )
    for spec in specs:
        eid = str(spec.get("entity_name", "unnamed_entity"))
        states = spec.get("states", [])
        has_invalid_feedback = any(
            bool(str(st.get("invalid_input_feedback", "")).strip()) for st in states
        ) or bool(str(spec.get("invalid_input_feedback", "")).strip())
        if not states or not has_invalid_feedback:
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="MISSING_INVALID_INPUT_FEEDBACK_STATE",
                    subject=eid,
                    measured={"state_count": len(states), "has_invalid_input_feedback": has_invalid_feedback},
                    threshold="Non-empty states including explicit invalid_input_feedback",
                    theory_anchor="Hodent 2026 Ch 11 [PAGE 143-144] (No Silent Input Failure)",
                    message=f"Entity '{eid}' state enumeration lacks 'invalid_input_feedback' for locked/cooldown presses.",
                    remediation="Add distinct audio-visual negative feedback (error clunk + icon shake) on invalid/cooldown input.",
                )
            )

    # UX-GATE-02 & UX-GATE-03: Working Memory Compiler & Attention Dual-Task Guard
    for seq in section.get("sequences", []):
        sid = str(seq.get("sequence_id", "unnamed_seq"))
        is_combat = bool(seq.get("is_combat", False))
        wm_chunks = int(seq.get("wm_chunk_count", 0))
        wm_limit = 2 if is_combat else 3

        if wm_chunks > wm_limit:
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-02",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="WORKING_MEMORY_CHUNK_OVERLOAD",
                    subject=sid,
                    measured={"wm_chunk_count": wm_chunks, "is_combat": is_combat},
                    threshold=f"<= {wm_limit} chunks",
                    theory_anchor="Hodent 2026 Ch 4 & Ch 5 [PAGE 55-56, 69] (Baddeley WM 3-4 Chunk Limit)",
                    message=(
                        f"Sequence '{sid}' ({'combat' if is_combat else 'non-combat'}) presents "
                        f"wm_chunk_count={wm_chunks} > {wm_limit} concurrent new chunks."
                    ),
                    remediation="Offload memory to persistent HUD/world affordances (Recognition over Recall) and space tutorials.",
                )
            )

        if bool(seq.get("has_timed_auto_disappearing_critical_popup", False)):
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-03",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="TIMED_AUTO_DISAPPEARING_TUTORIAL_POPUP",
                    subject=sid,
                    measured=True,
                    threshold="False",
                    theory_anchor="Hodent 2026 Ch 5 [PAGE 76] (Onboarding Attention Anti-Pattern #4)",
                    message=f"Sequence '{sid}' uses a timed auto-disappearing critical tutorial popup.",
                    remediation="Keep contextual prompt active until the player performs the target action or acknowledges it.",
                )
            )

        vo_overlap = bool(seq.get("npc_vo_and_mismatched_popup_overlap", False))
        vo_win = seq.get("npc_vo_window_s")
        pop_win = seq.get("mismatched_popup_window_s")
        if (
            isinstance(vo_win, list)
            and isinstance(pop_win, list)
            and len(vo_win) == 2
            and len(pop_win) == 2
            and max(float(vo_win[0]), float(pop_win[0])) < min(float(vo_win[1]), float(pop_win[1]))
        ):
            vo_overlap = True

        if vo_overlap:
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-03",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="DUAL_PHONOLOGICAL_LOOP_COLLISION",
                    subject=sid,
                    measured=True,
                    threshold="Zero temporal overlap between NPC VO and heterotext popup",
                    theory_anchor="Hodent 2026 Ch 5 [PAGE 69-70, 76] (Just et al. fMRI >50% Language Activation Drop)",
                    message=f"Sequence '{sid}' overlaps NPC spoken dialogue with a mismatched tutorial text popup.",
                    remediation="Serialize NPC speech and tutorial prompts into separate non-competing windows.",
                )
            )

    # UX-GATE-04 & UX-GATE-05: Clarity Typography, Anti-Blindness & Colorblind Dual-Channel
    clarity = section.get("visual_clarity", {})
    font_count = int(clarity.get("font_count", 1))
    red_overload = bool(clarity.get("red_overload", False))
    near_death_blindness = bool(clarity.get("near_death_black_red_blindness", False))
    shape_plus_color = bool(clarity.get("shape_plus_color", False))

    if font_count > 3 or red_overload or near_death_blindness:
        findings.append(
            GateFinding(
                gate_id="UX-GATE-04",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="VISUAL_TYPOGRAPHY_OR_RED_BLINDNESS_BREACH",
                subject="visual_clarity",
                measured={
                    "font_count": font_count,
                    "red_overload": red_overload,
                    "near_death_black_red_blindness": near_death_blindness,
                },
                threshold="font_count <= 3, red_overload == False, near_death_black_red_blindness == False",
                theory_anchor="Hodent 2026 Ch 11 & Ch 12 [PAGE 144-147, 192] (Clarity & Anti-Low-HP Blindness)",
                message="UI breaches typography budget (>3 fonts), Red Overload, or near-death screen-blinding blood overlay.",
                remediation="Cap fonts <= 3 sans-serif, reserve pure red strictly for lethal threats, and keep low-HP center view clear.",
            )
        )

    if not shape_plus_color:
        findings.append(
            GateFinding(
                gate_id="UX-GATE-05",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="SINGLE_CHANNEL_COLOR_ONLY_ENCODING",
                subject="visual_clarity.shape_plus_color",
                measured=False,
                threshold="shape_plus_color == True",
                theory_anchor="Hodent 2026 Ch 3 & Ch 11 [PAGE 37, 158] (8% Male Colorblindness Dual-Coding)",
                message="Critical state/faction distinctions rely on hue alone without shape/icon redundant encoding.",
                remediation="Pair every gameplay color signal with distinct geometric shapes/icons (e.g., circle ally vs triangle enemy).",
            )
        )

    # UX-GATE-06: Four Accessibility & Anti-Toxicity 3E Defaults
    acc = section.get("accessibility_defaults", {})
    expected_defaults = {
        "full_remapping": True,
        "subtitles_default": True,
        "public_voip_default": False,
        "anti_toxicity_3e_engineering": True,
    }
    mismatched_acc = {
        key: acc.get(key) for key, exp in expected_defaults.items() if acc.get(key) is not exp
    }
    if mismatched_acc:
        findings.append(
            GateFinding(
                gate_id="UX-GATE-06",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="ACCESSIBILITY_OR_3E_DEFAULT_VIOLATION",
                subject="accessibility_defaults",
                measured=mismatched_acc,
                threshold=expected_defaults,
                theory_anchor="Hodent 2026 Ch 11 & Ch 12 [PAGE 158-160, 173-176] (Accessibility & 3E Engineering)",
                message=f"Golden accessibility / anti-toxicity defaults violated: {mismatched_acc}.",
                remediation="Enforce full_remapping=True, subtitles_default=True, public_voip_default=False (Opt-In), and 3E rules.",
            )
        )

    # UX-GATE-07: 10-Column Onboarding Sequence
    onboarding: List[Dict[str, Any]] = sorted(
        section.get("onboarding_plan", []),
        key=lambda item: float(item.get("tutorial_order", 0.0)),
    )
    required_10_cols = {
        "what",
        "category",
        "priority",
        "when",
        "tutorial_order",
        "difficulty",
        "why",
        "how",
        "narrative_wrapper",
        "ux_feedback",
    }
    prev_diff = ""
    prev_id = ""
    for idx, node in enumerate(onboarding):
        nid = str(node.get("what", f"step_{idx}"))
        missing_cols = sorted(col for col in required_10_cols if col not in node)
        if missing_cols:
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="ONBOARDING_10_COLUMN_SCHEMA_INCOMPLETE",
                    subject=nid,
                    measured=missing_cols,
                    threshold="All 10 Hodent Onboarding Plan columns populated",
                    theory_anchor="Hodent 2026 Ch 13 [PAGE 206-210] (10-Column Onboarding Plan)",
                    message=f"Onboarding node '{nid}' is missing required 10-column fields: {missing_cols}.",
                    remediation="Populate all 10 Onboarding Plan columns (locking player WHY and order before narrative_wrapper).",
                )
            )
        diff = str(node.get("difficulty", "")).strip()
        if diff == "Difficult" and prev_diff == "Difficult":
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="ADJACENT_DIFFICULT_ONBOARDING_NODES",
                    subject=f"{prev_id} -> {nid}",
                    measured=[prev_diff, diff],
                    threshold="No two consecutive 'Difficult' onboarding steps",
                    theory_anchor="Hodent 2026 Ch 13 [PAGE 208-210] (Fortnite Onboarding Spacing Rule)",
                    message=f"Adjacent onboarding nodes '{prev_id}' and '{nid}' are both rated 'Difficult'.",
                    remediation="Insert Simple/Moderate consolidation beats between Difficult mechanics using the Spacing Effect.",
                )
            )
        if not bool(node.get("lock_before_key", False)) or bool(node.get("learning_penalty_fatal", False)):
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="ONBOARDING_LOCK_BEFORE_KEY_OR_FATAL_PENALTY",
                    subject=nid,
                    measured={
                        "lock_before_key": node.get("lock_before_key"),
                        "learning_penalty_fatal": node.get("learning_penalty_fatal"),
                    },
                    threshold="lock_before_key == True and learning_penalty_fatal == False",
                    theory_anchor="Hodent 2026 Ch 8 & Ch 12 [PAGE 111, 167, 208]",
                    message=f"Onboarding step '{nid}' violates Lock-Before-Key or inflicts fatal punishment during learning.",
                    remediation="Expose the obstacle/pain-point before granting the key mechanic, and remove fatal resets during learning.",
                )
            )
        prev_diff = diff
        prev_id = nid

    # UX-GATE-08: Eight Dark Patterns Veto Scan
    ethics = section.get("ethics_and_safety", {})
    active_patterns = [str(p).upper() for p in ethics.get("detected_dark_patterns", [])]
    if bool(ethics.get("streak_reset_on_missed_day", False)):
        if "PUNISHING_DISENGAGEMENT_STREAK_RESET" not in active_patterns:
            active_patterns.append("PUNISHING_DISENGAGEMENT_STREAK_RESET")

    matched_dark = sorted(set(active_patterns).intersection(FORBIDDEN_DARK_PATTERNS) | set(active_patterns))
    if matched_dark:
        findings.append(
            GateFinding(
                gate_id="UX-GATE-08",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="BENEVOLENCE_DARK_PATTERN_VETO",
                subject="ethics_and_safety.detected_dark_patterns",
                measured=matched_dark,
                threshold="0 dark patterns (100% clean across all 8 forbidden categories)",
                theory_anchor="Hodent 2026 Ch 17 [PAGE 250-256] (Benevolence & 8 Forbidden Dark Patterns)",
                message=f"One-vote ethical veto triggered by predatory dark pattern(s): {matched_dark}.",
                remediation="Purge streak-reset punishments, FOMO coercion, opt-out auto-queue, and real-money variable lootboxes; use Rested XP nudges.",
            )
        )

    # UX-GATE-09: VR >= 90 FPS Redline
    if bool(ethics.get("vr_enabled", False)):
        vr_min_fps = float(ethics.get("vr_min_fps", 0.0))
        if vr_min_fps < 90.0:
            findings.append(
                GateFinding(
                    gate_id="UX-GATE-09",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="VR_CYBERSICKNESS_FPS_BELOW_90",
                    subject="ethics_and_safety.vr_min_fps",
                    measured=vr_min_fps,
                    threshold=">= 90.0 FPS",
                    theory_anchor="Hodent 2026 Ch 2 & Ch 18 [PAGE 32, 268-270] / Schell Ch 22 (VR Proprioceptive Comfort)",
                    message=f"VR mode minimum framerate {vr_min_fps} FPS falls below 90 FPS vestibular comfort threshold.",
                    remediation="Optimize frame budget to lock >= 90 FPS and provide a cockpit/grid static Rest Frame.",
                )
            )

    # UX-GATE-10: Human-in-the-Loop Playtest Mandate
    if not bool(ethics.get("human_playtest_required", False)):
        findings.append(
            GateFinding(
                gate_id="UX-GATE-10",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="AUTOMATION_BIAS_MISSING_HUMAN_PLAYTEST",
                subject="ethics_and_safety.human_playtest_required",
                measured=False,
                threshold="human_playtest_required == True",
                theory_anchor="Hodent 2026 Ch 18 [PAGE 279-283] (75% Automation Bias & Diverse Human-in-the-Loop Mandate)",
                message="Pipeline attempts to bypass real human playtesters with purely synthetic AI/bot sign-off.",
                remediation="Mandate Kleenex external human playtesting (6-10 diverse testers including players with disabilities).",
            )
        )

    return ModuleVerdict(
        module_name="cognitive_ux_and_ethics",
        checked_gates=[f"UX-GATE-{i:02d}" for i in range(1, 11)],
        findings=findings,
        metrics={
            "enumerated_entities_count": len(specs),
            "onboarding_steps_count": len(onboarding),
            "detected_dark_patterns": matched_dark,
        },
    )


# ============================================================================
# 5. 60fps Game Feel, Animation & Elemental VFX Verifier (FEEL-GATE-01..08)
# ============================================================================


def verify_60fps_feel_anim_vfx(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify FEEL-GATE-01..08 (Swink + Cooper + Williams + Gilland + Lemarchand):
      - FEEL-GATE-01: input_to_motion_ms <= 100 (>50ms WARN, >100ms HARD_BLOCK);
      - FEEL-GATE-02: frame1_impulse > 0, decay_speed <= sustain_speed, wall_side_friction == 0.0;
      - FEEL-GATE-03: early_release_clamp == True, apex_gravity_multiplier >= 2.0,
                      coyote_frames in [3..8], input_buffer_frames in [4..10];
      - FEEL-GATE-04: Player attack anticipation_frames <= 6, pure_contact_frame_before_hitstop == True,
                      hitstop_on_miss_frames == 0, early_cancel_ratio <= 0.70;
      - FEEL-GATE-05: PvE enemy heavy attack telegraph_frames >= 18 (target 24-48f; 18-23f WARN, <18f HARD_BLOCK);
      - FEEL-GATE-06: camera_attached_to_anim_bone == False, shake_preserves_center_reticle == True,
                      camera_snatch_cutscenes_in_gameplay == 0;
      - FEEL-GATE-07: player_hitbox_ge_visual == True, player_hurtbox_lt_visual == True,
                      vfx_mirror_symmetry == False, vfx_full_flash_frames <= 3, vfx_hitbox_opaque_occlusion_frames <= 6;
      - FEEL-GATE-08: Zero regex hits on (?i)(^temp|temp_|_temp|playerTest) and uses_default_skybox == False.
    """
    findings: List[GateFinding] = []
    section = bundle.get("feel_anim_vfx", {})

    # FEEL-GATE-01: Input-to-first-motion latency
    latency_ms = float(section.get("input_to_motion_ms", 999.0))
    if latency_ms > 100.0:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="INPUT_TO_MOTION_LATENCY_OVER_100MS",
                subject="input_to_motion_ms",
                measured=latency_ms,
                threshold="<= 100.0 ms (target <= 50.0 ms)",
                theory_anchor="Swink 2009 Ch 2-3 [PAGE 55, 63-64] / Schell Lens #63 (100ms Perceptual Causality Limit)",
                message=f"Input-to-first-motion latency {latency_ms}ms breaches 100ms perceptual causality fusion limit.",
                remediation="Apply Frame-1 velocity impulse > 0 and Williams/Cooper Frame-1 Invisible Broken Squash Pose.",
            )
        )
    elif latency_ms > 50.0:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-01",
                severity=SEVERITY_WARN,
                rule_code="INPUT_TO_MOTION_LATENCY_ABOVE_TIGHT_50MS",
                subject="input_to_motion_ms",
                measured=latency_ms,
                threshold="<= 50.0 ms tight window (hard cap 100.0 ms)",
                theory_anchor="Swink 2009 Ch 3 [PAGE 63-64] (<= 50ms Tightness Band)",
                message=f"Input-to-motion latency {latency_ms}ms is legal (<=100ms) but exceeds 50ms tight action target.",
                remediation="Trim input buffering delay or render pipeline lag toward <= 3 frames @60fps (50ms).",
            )
        )

    # FEEL-GATE-02: ADSR Locomotion & Wall Friction
    adsr = section.get("adsr_locomotion", {})
    f1_impulse = float(adsr.get("frame1_impulse", 0.0))
    decay_spd = float(adsr.get("decay_speed", 0.0))
    sustain_spd = float(adsr.get("sustain_speed", 0.0))
    wall_friction = float(adsr.get("wall_side_friction", 1.0))

    if f1_impulse <= 0.0 or decay_spd > sustain_spd + 1e-9 or abs(wall_friction) > 1e-9:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-02",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="ADSR_LOCOMOTION_OR_WALL_FRICTION_BREACH",
                subject="adsr_locomotion",
                measured={
                    "frame1_impulse": f1_impulse,
                    "decay_speed": decay_spd,
                    "sustain_speed": sustain_spd,
                    "wall_side_friction": wall_friction,
                },
                threshold="frame1_impulse > 0, decay_speed <= sustain_speed, wall_side_friction == 0.0",
                theory_anchor="Swink 2009 Ch 6 & Ch 9 [PAGE 145, 232, 273] (Anti-Tap-Spam Speed Exploit & Zero Wall Snag)",
                message="ADSR locomotion envelope lacks Frame-1 impulse, permits Decay>Sustain tap-spam exploit, or snags walls.",
                remediation="Enforce frame1_impulse > 0, clamp decay_speed <= sustain_speed, and set capsule wall_side_friction = 0.0.",
            )
        )

    # FEEL-GATE-03: Jump Non-Newtonian Envelope & Forgiveness Buffers
    jump = section.get("jump_envelope", {})
    early_clamp = bool(jump.get("early_release_clamp", False))
    apex_grav = float(jump.get("apex_gravity_multiplier", 1.0))
    coyote_f = int(jump.get("coyote_frames", 0))
    buffer_f = int(jump.get("input_buffer_frames", 0))

    if not early_clamp or apex_grav < 2.0 or not (3 <= coyote_f <= 8) or not (4 <= buffer_f <= 10):
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-03",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="JUMP_ENVELOPE_OR_BUFFER_OUT_OF_BOUNDS",
                subject="jump_envelope",
                measured={
                    "early_release_clamp": early_clamp,
                    "apex_gravity_multiplier": apex_grav,
                    "coyote_frames": coyote_f,
                    "input_buffer_frames": buffer_f,
                },
                threshold="early_release_clamp==True, apex_gravity>=2.0, coyote in [3..8], input_buffer in [4..10]",
                theory_anchor="Swink 2009 Ch 9 [PAGE 232-235] / Hodent 2026 Ch 11 [PAGE 156] / Sylvester Ch 9 [PAGE 246]",
                message="Jump envelope fails non-Newtonian crispness or Coyote/Input-Buffer forgiveness window bounds.",
                remediation="Clamp Vy on early release, set apex falling gravity >= 2.0x-3.0x, coyote 3-8f, input buffer 4-10f.",
            )
        )

    # FEEL-GATE-04: Player Combat Frame Budget & Ghost Hitstop Ban
    p_atk = section.get("player_combat", {})
    antic_f = int(p_atk.get("anticipation_frames", 99))
    pure_contact = bool(p_atk.get("pure_contact_frame_before_hitstop", False))
    miss_hitstop = int(p_atk.get("hitstop_on_miss_frames", 1))
    cancel_ratio = float(p_atk.get("early_cancel_ratio", 1.0))

    if antic_f > 6 or not pure_contact or miss_hitstop != 0 or cancel_ratio > 0.70 + 1e-9:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-04",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="PLAYER_COMBAT_FRAME_OR_MISS_HITSTOP_BREACH",
                subject="player_combat",
                measured={
                    "anticipation_frames": antic_f,
                    "pure_contact_frame_before_hitstop": pure_contact,
                    "hitstop_on_miss_frames": miss_hitstop,
                    "early_cancel_ratio": cancel_ratio,
                },
                threshold="anticipation<=6f, pure_contact==True, hitstop_on_miss==0f, early_cancel_ratio<=0.70",
                theory_anchor="Cooper 2021 Ch 4 & Ch 7 [PAGE 57, 155, 190] / Williams 2001 [PAGE 99, 288]",
                message="Player combat animation breaches <=6f startup, Pure Contact rule, ghost Hitstop on miss, or <=70% cancel window.",
                remediation="Branch Hitstop strictly on confirmed Hitbox-Hurtbox contact (0f on miss), render 1f Pure Contact before freeze, open cancel <=70%.",
            )
        )

    # FEEL-GATE-05: Asymmetric PvE Enemy Telegraphing
    for enemy_atk in section.get("pve_enemy_heavy_attacks", []):
        aid = str(enemy_atk.get("attack_id", "enemy_heavy"))
        tele_f = int(enemy_atk.get("telegraph_frames", 0))
        if tele_f < 18:
            findings.append(
                GateFinding(
                    gate_id="FEEL-GATE-05",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="PVE_ENEMY_UNREACTABLE_SNEAK_TELEGRAPH",
                    subject=aid,
                    measured=tele_f,
                    threshold=">= 18 frames @60fps (300ms > 240ms human loop; target 24-48f)",
                    theory_anchor="Cooper 2021 Ch 4 & Ch 7 [PAGE 55, 184-185] / Swink 2009 [PAGE 55] (240ms MHP Loop)",
                    message=f"PvE enemy heavy attack '{aid}' has only {tele_f}f telegraph (< 18f human reaction minimum).",
                    remediation="Extend exaggerated silhouette telegraphing startup to 24-48 frames @60fps so players can read and parry/dodge.",
                )
            )
        elif tele_f < 24:
            findings.append(
                GateFinding(
                    gate_id="FEEL-GATE-05",
                    severity=SEVERITY_WARN,
                    rule_code="PVE_ENEMY_TIGHT_TELEGRAPH_BELOW_24F_TARGET",
                    subject=aid,
                    measured=tele_f,
                    threshold=">= 24 frames target (18f minimum)",
                    theory_anchor="Cooper 2021 Ch 7 [PAGE 184-185]",
                    message=f"PvE enemy heavy attack '{aid}' telegraph ({tele_f}f) passes 18f floor but is tighter than 24-48f target.",
                    remediation="Consider widening silhouette hold toward 24-48 frames for broader accessibility.",
                )
            )

    # FEEL-GATE-06: Camera Sovereignty & Center Reticle Preservation
    cam = section.get("camera_rig", {})
    cam_on_bone = bool(cam.get("camera_attached_to_anim_bone", False))
    reticle_stable = bool(cam.get("shake_preserves_center_reticle", False))
    cam_snatches = int(cam.get("camera_snatch_cutscenes_in_gameplay", 0))

    if cam_on_bone or not reticle_stable or cam_snatches != 0:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-06",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="CAMERA_BONE_PITCH_DRIFT_OR_CONTROL_SNATCH",
                subject="camera_rig",
                measured={
                    "camera_attached_to_anim_bone": cam_on_bone,
                    "shake_preserves_center_reticle": reticle_stable,
                    "camera_snatch_cutscenes_in_gameplay": cam_snatches,
                },
                threshold="attached_to_bone==False, shake_preserves_reticle==True, camera_snatches==0",
                theory_anchor="Cooper 2021 Ch 7 [PAGE 166-167] / Anthropy & Clark Ch 4 [PAGE 115] / Hodent Ch 12 [PAGE 183]",
                message="Camera is parented to animated skeleton bone (inducing pitch/reticle drift), destabilizes reticle on shake, or snatches control.",
                remediation="Attach camera to damped collision capsule root, restrict shake to pure Roll-axis rotation preserving center reticle, and use diegetic sightlines instead of camera snatches.",
            )
        )

    # FEEL-GATE-07: Hitbox Asymmetry & Gilland Elemental VFX Readability
    vfx = section.get("hitbox_and_vfx", {})
    p_hit_ge = bool(vfx.get("player_hitbox_ge_visual", False))
    p_hurt_lt = bool(vfx.get("player_hurtbox_lt_visual", False))
    vfx_sym = bool(vfx.get("vfx_mirror_symmetry", False))
    flash_f = int(vfx.get("vfx_full_flash_frames", 99))
    occ_f = int(vfx.get("vfx_hitbox_opaque_occlusion_frames", 99))

    if not p_hit_ge or not p_hurt_lt or vfx_sym or flash_f > 3 or occ_f > 6:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-07",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="HITBOX_ASYMMETRY_OR_GILLAND_VFX_OCCLUSION_BREACH",
                subject="hitbox_and_vfx",
                measured={
                    "player_hitbox_ge_visual": p_hit_ge,
                    "player_hurtbox_lt_visual": p_hurt_lt,
                    "vfx_mirror_symmetry": vfx_sym,
                    "vfx_full_flash_frames": flash_f,
                    "vfx_hitbox_opaque_occlusion_frames": occ_f,
                },
                threshold="hitbox>=visual, hurtbox<visual, mirror_symmetry==False, flash<=3f, opaque_occlusion<=6f",
                theory_anchor="Cooper 2021 Ch 11 [PAGE 303, 324] / Gilland 2009 [PAGE 58, 70, 200, 242] (Stagecraft & Negative-Space Holes)",
                message="Combat breaches player-favoring collision asymmetry or Gilland VFX stagecraft (mirror symmetry, >3f flash, or >6f opaque smoke over hitbox).",
                remediation="Widen player attack hitbox >= visual, shrink player hurtbox < visual, break emitter symmetry, cap flash <=3f, and erode smoke via internal negative-space holes <=6f.",
            )
        )

    # FEEL-GATE-08: Asset Naming Hygiene & Non-Default Environment
    hygiene = section.get("engineering_hygiene", {})
    asset_names = [str(a) for a in hygiene.get("asset_names", [])]
    bad_names = [name for name in asset_names if TEMP_ASSET_NAME_REGEX.search(name)]
    default_skybox = bool(hygiene.get("uses_default_skybox", False))

    if bad_names or default_skybox:
        findings.append(
            GateFinding(
                gate_id="FEEL-GATE-08",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="TEMP_NAMING_OR_DEFAULT_SKYBOX_HYGIENE_BREACH",
                subject="engineering_hygiene",
                measured={"illegal_temp_names": bad_names, "uses_default_skybox": default_skybox},
                threshold="0 regex hits on (?i)(^temp|temp_|_temp|playerTest) and uses_default_skybox == False",
                theory_anchor="Lemarchand 2021 Ch 11, Ch 13 & Ch 29 [PAGE 92-93, 117, 262] (Permanent Naming & No Engine Defaults)",
                message=f"Project contains temporary asset identifiers {bad_names} or unreplaced engine default skybox.",
                remediation="Rename all stubs/assets to permanent canonical identifiers (e.g., heroRig, bigBlastDoor) and configure bespoke skybox/lighting immediately.",
            )
        )

    return ModuleVerdict(
        module_name="feel_anim_vfx_60fps",
        checked_gates=[f"FEEL-GATE-{i:02d}" for i in range(1, 9)],
        findings=findings,
        metrics={
            "input_to_motion_ms": latency_ms,
            "vfx_hitbox_opaque_occlusion_frames": occ_f,
            "illegal_temp_asset_names": bad_names,
        },
    )


# ============================================================================
# 6. Audiovisual Structure & Interactive Soundscape Verifier (VIS-01..06 & AUD-01..10)
# ============================================================================


def verify_audiovisual_structure(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify VIS-GATE-01..06 & AUD-GATE-01..10 (Block + Stevens/Raybould + Marks):
      - VIS-GATE-01: Pearson / Spearman correlation >= 0.85 between conflict_intensity_curve and primary dynamic visual curve,
                     and no pre-climax sequence hits global visual maximum;
      - VIS-GATE-02: constant_visual_variables_count >= 20;
      - VIS-GATE-03: Tonal affinity segment gray_span_pct <= 33.3;
      - VIS-GATE-04: Fast cuts (duration_s < 1.2) satisfy pre_quadrant == post_quadrant;
      - VIS-GATE-05: Pairwise silhouette overlap < 0.80;
      - VIS-GATE-06: Directorial beats flip >= 1 visual component and space cues have 0 violations;
      - AUD-GATE-01: Zero whitespace in audio filenames and replica_count >= 3;
      - AUD-GATE-02: uses_commercial_temp_track == False;
      - AUD-GATE-03: head_silence_ms <= 5.0, abs(dc_offset) <= 0.001, true_peak_dbfs <= -0.01;
      - AUD-GATE-04: Reverb-tail music loops satisfy has_first_play_and_loop_pair == True;
      - AUD-GATE-05: 3D spatial sources force channels == 1 and lfe_contains_exclusive_gameplay_cue == False;
      - AUD-GATE-06: High-frequency SoundCue prod(layer_variants) >= 12 and without_replacement == True;
      - AUD-GATE-07: Weapons with rpm >= 600 use 'loop_plus_endfire';
      - AUD-GATE-08: Rigid-body collisions enable 0.3s > 4 aggregation throttling;
      - AUD-GATE-09: Stress test mission_vo_dropped == 0, player_weapon_dropped == 0, lifo_snapshot_stack_restored == True;
      - AUD-GATE-10: Three extreme bots (Creeper/Blazer/Completist) music transition quantization error < 5.0 ms.
    """
    findings: List[GateFinding] = []
    section = bundle.get("audiovisual_structure", {})
    vis = section.get("visual", {})
    aud = section.get("audio", {})

    # --- VIS-GATE-01: Dual-Graph Correlation & Premature Climax Guard ---
    conflict_curve = [float(x) for x in vis.get("conflict_intensity_curve", [])]
    visual_curve = [
        float(x)
        for x in vis.get("primary_visual_contrast_curve", vis.get("tonal_contrast_curve", []))
    ]
    pearson_r = pearson_correlation(conflict_curve, visual_curve)
    spearman_rho = spearman_rank_correlation(conflict_curve, visual_curve)

    climax_idx = int(
        vis.get(
            "climax_index",
            conflict_curve.index(max(conflict_curve)) if conflict_curve else 0,
        )
    )
    premature_peak = False
    if visual_curve and 0 < climax_idx < len(visual_curve):
        global_vis_max = max(visual_curve)
        premature_peak = any(val >= global_vis_max - 1e-9 for val in visual_curve[:climax_idx])

    if len(conflict_curve) < 3 or pearson_r < 0.85 or spearman_rho < 0.85 or premature_peak:
        findings.append(
            GateFinding(
                gate_id="VIS-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="VISUAL_INTENSITY_DECORRELATION_OR_PREMATURE_CLIMAX",
                subject="visual.primary_visual_contrast_curve",
                measured={
                    "pearson_r": round(pearson_r, 4),
                    "spearman_rho": round(spearman_rho, 4),
                    "premature_pre_climax_global_max": premature_peak,
                },
                threshold="pearson_r >= 0.85, spearman_rho >= 0.85, premature_pre_climax_global_max == False",
                theory_anchor="Block 2020 Ch 9 [SECTION 17] (Story Intensity <-> Visual Structure Dual-Graph Synchronization)",
                message=(
                    f"Visual contrast curve violates dual-graph synchronization "
                    f"(r={pearson_r:.3f}, rho={spearman_rho:.3f}, premature_peak={premature_peak})."
                ),
                remediation="Reserve maximum visual component contrast strictly for the Climax beat and align progression monotonically with conflict intensity.",
            )
        )

    # --- VIS-GATE-02: Constant Visual Variables Lock (>= 20) ---
    const_count = int(vis.get("constant_visual_variables_count", 0))
    if const_count < 20:
        findings.append(
            GateFinding(
                gate_id="VIS-GATE-02",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="INSUFFICIENT_VISUAL_CONSTANTS_DONT_GO_CRAZY",
                subject="visual.constant_visual_variables_count",
                measured=const_count,
                threshold=">= 20 locked visual constants (only 2-4 dynamic axes)",
                theory_anchor="Block 2020 Ch 9-10 [SECTION 17-18] ('Don't Go Crazy' Constants Principle)",
                message=f"Only {const_count} visual variables are locked constant (< 20), causing incoherent visual chaos.",
                remediation="Lock 21-23 visual sub-components as style constants and drive at most 2-4 dynamic axes via conflict intensity.",
            )
        )

    # --- VIS-GATE-03: Tonal Affinity 1/3 Grayscale Span ---
    for seg in vis.get("tonal_affinity_segments", []):
        seg_id = str(seg.get("segment_id", "affinity_seg"))
        span_pct = float(seg.get("gray_span_pct", 100.0))
        if span_pct > 33.3 + 1e-9:
            findings.append(
                GateFinding(
                    gate_id="VIS-GATE-03",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="TONAL_AFFINITY_EXCEEDS_ONE_THIRD_GRAY_SPAN",
                    subject=seg_id,
                    measured=span_pct,
                    threshold="<= 33.3%",
                    theory_anchor="Block 2020 Ch 5 [SECTION 13] (1/3 Gray-Scale Span Rule for True Tonal Affinity)",
                    message=f"Tonal affinity segment '{seg_id}' spans {span_pct}% of grayscale (> 33.3%).",
                    remediation="Compress pixel luminance span within upper, middle, or lower 1/3 of the grayscale.",
                )
            )

    # --- VIS-GATE-04: Fast-Cut Eye-Trace 3x3 Quadrant Continuum ---
    for cut in vis.get("shot_cuts", []):
        cid = str(cut.get("cut_id", "shot_cut"))
        dur_s = float(cut.get("duration_s", 2.0))
        pre_q = str(cut.get("pre_quadrant", ""))
        post_q = str(cut.get("post_quadrant", ""))
        if dur_s < 1.2 and pre_q != post_q:
            findings.append(
                GateFinding(
                    gate_id="VIS-GATE-04",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="FAST_CUT_CROSS_QUADRANT_EYE_TRACE_JUMP",
                    subject=cid,
                    measured={"duration_s": dur_s, "pre_quadrant": pre_q, "post_quadrant": post_q},
                    threshold="pre_quadrant == post_quadrant whenever duration_s < 1.2s",
                    theory_anchor="Block 2020 Ch 7 [SECTION 15] (Continuum of Movement / 3x3 Eye-Trace Affinity)",
                    message=f"Fast cut '{cid}' ({dur_s}s < 1.2s) jumps focal quadrant from {pre_q} to {post_q}.",
                    remediation="Anchor pre- and post-cut focal subjects in the same 3x3 screen quadrant (e.g., Q5 center) during rapid action cuts.",
                )
            )

    # --- VIS-GATE-05: Silhouette Blackout Overlap (< 0.80) ---
    max_sil_overlap = float(vis.get("max_silhouette_overlap", 0.0))
    if max_sil_overlap >= 0.80:
        findings.append(
            GateFinding(
                gate_id="VIS-GATE-05",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="SILHOUETTE_OVERLAP_COLLISION",
                subject="visual.max_silhouette_overlap",
                measured=max_sil_overlap,
                threshold="< 0.80",
                theory_anchor="Block 2020 Ch 4 [SECTION 12] / Anthropy & Clark Ch 4 [PAGE 102-105] (Silhouette Blackout Test)",
                message=f"Character/object pairwise silhouette overlap {max_sil_overlap:.2f} >= 0.80 degrades instant recognition.",
                remediation="Differentiate silhouettes using orthogonal Circle/Square/Triangle primitives and weapon protrusions.",
            )
        )

    # --- VIS-GATE-06: Directorial Beat Visual Flip & Space Purity ---
    space_violations = int(vis.get("space_clue_violations", 0))
    unflipped_beats = [
        str(b.get("beat_id", "beat"))
        for b in vis.get("directorial_beats", [])
        if int(b.get("flipped_components_count", 0)) < 1
    ]
    if space_violations > 0 or unflipped_beats:
        findings.append(
            GateFinding(
                gate_id="VIS-GATE-06",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="SPACE_IMPURITY_OR_UNMARKED_DIRECTORIAL_BEAT",
                subject="visual.directorial_beats",
                measured={"space_clue_violations": space_violations, "unflipped_beats": unflipped_beats},
                threshold="space_clue_violations == 0 and every Directorial Beat flips >= 1 visual component",
                theory_anchor="Block 2020 Ch 3 & Ch 8 [SECTION 11, 16, 19]",
                message="Visual space topology contains forbidden depth clues or Directorial Beat fails to flip any visual component.",
                remediation="Enforce pure Flat/Limited/Deep space rules and flip line motif, tone, color temperature, or space at every Directorial Beat.",
            )
        )

    # --- AUD-GATE-01: Zero-Whitespace Filenames & 3-Site SHA-256 Backups ---
    audio_files: List[Dict[str, Any]] = aud.get("audio_files", [])
    whitespace_files = [
        str(af.get("filename", ""))
        for af in audio_files
        if " " in str(af.get("filename", "")) or "\t" in str(af.get("filename", ""))
    ]
    replica_count = int(aud.get("replica_count", 0))
    if whitespace_files or replica_count < 3:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-01",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="AUDIO_FILENAME_WHITESPACE_OR_UNDER_3_BACKUPS",
                subject="audio.pipeline_hygiene",
                measured={"whitespace_filenames": whitespace_files, "replica_count": replica_count},
                threshold="0 filenames with whitespace and replica_count >= 3",
                theory_anchor="Stevens & Raybould 2011 [PAGE 406-409] / Marks 2017 [PAGE 174, 523]",
                message="Audio pipeline contains whitespace filenames or fewer than 3 geo-redundant SHA-256 backups.",
                remediation="Replace spaces with underscores in all asset/cue filenames and maintain 3/3 verified backup replicas.",
            )
        )

    # --- AUD-GATE-02: Anti-'Temp Love' Commercial Temp-Track Ban ---
    if bool(aud.get("uses_commercial_temp_track", False)):
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-02",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="COMMERCIAL_TEMP_TRACK_LOVE_HAZARD",
                subject="audio.uses_commercial_temp_track",
                measured=True,
                threshold="False (use spoken-word/TTS stubs or bespoke palette sketches)",
                theory_anchor="Marks 2017 [PAGE 257, 345, 541] / Stevens & Raybould 2011 [PAGE 279-281]",
                message="Build uses commercial film/music temp tracks, inducing 'Temp Love' and copyright risk.",
                remediation="Replace commercial temp tracks immediately with spoken-word TTS stubs ('boom', 'footstep') or original 12-instrument palette drafts.",
            )
        )

    # --- AUD-GATE-03, AUD-GATE-04, AUD-GATE-05: Waveform Mastering, Loop Pairs, 3D Mono & LFE ---
    waveform_violations: List[str] = []
    missing_loop_pairs: List[str] = []
    stereo_3d_violations: List[str] = []

    for af in audio_files:
        fname = str(af.get("filename", "unnamed.wav"))
        head_ms = float(af.get("head_silence_ms", 0.0))
        dc_off = abs(float(af.get("dc_offset", 0.0)))
        peak_db = float(af.get("true_peak_dbfs", -1.0))

        if head_ms > 5.0 or dc_off > 0.001 or peak_db > -0.01:
            waveform_violations.append(
                f"{fname}(silence={head_ms}ms, dc={dc_off}, peak={peak_db}dBFS)"
            )

        if bool(af.get("is_music_loop_with_tail", False)) and not bool(
            af.get("has_first_play_and_loop_pair", False)
        ):
            missing_loop_pairs.append(fname)

        if bool(af.get("is_3d_spatialized", False)) and int(af.get("channels", 1)) != 1:
            stereo_3d_violations.append(f"{fname}(channels={af.get('channels')})")

    if waveform_violations:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-03",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="WAVEFORM_4STEP_MASTERING_BREACH",
                subject="audio.audio_files",
                measured=waveform_violations,
                threshold="head_silence_ms <= 5.0, abs(dc_offset) <= 0.001, true_peak_dbfs <= -0.01",
                theory_anchor="Marks 2017 [PAGE 298-302, 320-322] / Stevens & Raybould 2011 [PAGE 56-57]",
                message=f"Waveform mastering checks failed on: {waveform_violations}.",
                remediation="Trim head/tail silence <=5ms, remove DC offset <=0.001, and brickwall-limit true peak <= -0.01 dBFS.",
            )
        )

    if missing_loop_pairs:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-04",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="MISSING_DECAY_WRAP_FIRST_PLAY_LOOP_PAIR",
                subject="audio.music_loops",
                measured=missing_loop_pairs,
                threshold="has_first_play_and_loop_pair == True for reverb-tail loops",
                theory_anchor="Stevens & Raybould 2011 Ch 5 [PAGE 228-231] (Decay Wrap-Around Dual Delivery)",
                message=f"Reverb-tail music chunks lack clean-head First-Play + wrapped-tail Loop pairs: {missing_loop_pairs}.",
                remediation="Export dual chunks (First_Play clean entry + Looping wrapped reverb tail) to eliminate loop seam clicks.",
            )
        )

    lfe_exclusive = bool(aud.get("lfe_contains_exclusive_gameplay_cue", False))
    if stereo_3d_violations or lfe_exclusive:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-05",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="SPATIAL_3D_NON_MONO_OR_ILLEGAL_LFE_CUE",
                subject="audio.spatial_and_lfe",
                measured={
                    "non_mono_3d_sources": stereo_3d_violations,
                    "lfe_contains_exclusive_gameplay_cue": lfe_exclusive,
                },
                threshold="3D spatialized channels == 1 and lfe_contains_exclusive_gameplay_cue == False",
                theory_anchor="Stevens & Raybould 2011 [PAGE 57-58, 113-114] / Marks 2017 [PAGE 85, 248]",
                message="3D spatialized point source is non-Mono (wasting 50% RAM & breaking panning) or LFE (.1) carries exclusive gameplay cues.",
                remediation="Fold all 3D spatialized SFX/VO to Mono (channels=1) and never put exclusive gameplay signals in LFE.",
            )
        )

    # --- AUD-GATE-06: High-Frequency SoundCue Combinatorial Cardinality >= 12 ---
    cue_cardinalities: Dict[str, int] = {}
    for cue in aud.get("high_freq_sound_cues", []):
        cid = str(cue.get("cue_id", "sound_cue"))
        layers = [int(v) for v in cue.get("layer_variants", []) if int(v) > 0]
        cardinality = int(_product(layers)) if layers else 0
        cue_cardinalities[cid] = cardinality
        no_replace = bool(cue.get("without_replacement", False))
        if cardinality < 12 or not no_replace:
            findings.append(
                GateFinding(
                    gate_id="AUD-GATE-06",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="REPETITIVE_SOUNDCUE_LOW_CARDINALITY",
                    subject=cid,
                    measured={"combinatorial_cardinality": cardinality, "without_replacement": no_replace},
                    threshold="prod(layer_variants) >= 12 and without_replacement == True",
                    theory_anchor="Stevens & Raybould 2011 Ch 2 [PAGE 62-93] (Footstep Repetition Madness & Combinatorial Explosion)",
                    message=(
                        f"High-frequency SoundCue '{cid}' has combinatorial cardinality {cardinality} < 12 "
                        f"(or without_replacement={no_replace}), triggering listener repetition fatigue."
                    ),
                    remediation="Split into orthogonal Heel x Toe / Transient x Body x Tail layers (e.g., 4x4=16 >= 12) with Randomize Without Replacement.",
                )
            )

    # --- AUD-GATE-07: High-RPM (>= 600) Weapon Voice Explosion Guard ---
    for wpn in aud.get("weapons", []):
        wid = str(wpn.get("weapon_id", "weapon"))
        rpm = float(wpn.get("rpm", 0.0))
        mode = str(wpn.get("fire_audio_mode", ""))
        if rpm >= 600.0 and mode != "loop_plus_endfire":
            findings.append(
                GateFinding(
                    gate_id="AUD-GATE-07",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="HIGH_RPM_SINGLE_SHOT_VOICE_STARVATION",
                    subject=wid,
                    measured={"rpm": rpm, "fire_audio_mode": mode},
                    threshold="fire_audio_mode == 'loop_plus_endfire' for rpm >= 600",
                    theory_anchor="Stevens & Raybould 2011 Ch 9 [PAGE 355-367] (Rapid-Fire Weapon Loop + Spatial EndFire Tail)",
                    message=(
                        f"Rapid-fire weapon '{wid}' ({rpm} RPM >= 600) uses '{mode}', flooding hardware voices and comb-filtering."
                    ),
                    remediation="Refactor to StartFire transient + seamless FiringLoop + release-triggered spatial EndFire tail.",
                )
            )

    # --- AUD-GATE-08: Rigid-Body Collision 0.3s > 4 Group Throttling ---
    phys = aud.get("rigid_body_collision_throttle", {})
    win_s = float(phys.get("sliding_window_s", 99.0))
    max_hits = int(phys.get("max_individual_hits_in_window", 99))
    agg_on = bool(phys.get("group_aggregation_enabled", False))
    if not agg_on or abs(win_s - 0.3) > 0.05 or max_hits > 4:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-08",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="MISSING_RIGID_BODY_CASCADE_THROTTLE",
                subject="audio.rigid_body_collision_throttle",
                measured={
                    "group_aggregation_enabled": agg_on,
                    "sliding_window_s": win_s,
                    "max_individual_hits_in_window": max_hits,
                },
                threshold="group_aggregation_enabled == True, sliding_window_s == 0.3, max_individual_hits <= 4",
                theory_anchor="Stevens & Raybould 2011 Ch 4 [PAGE 158-164] ('One, Two, Many' 0.3s > 4 Physics Gate)",
                message="Rigid-body physics collisions lack '0.3s > 4' group aggregation throttling.",
                remediation="Gate individual impact SFX with a 0.3s sliding counter (>4 hits switches to composite RocksMultiple cue).",
            )
        )

    # --- AUD-GATE-09: Mix Voice Culling & LIFO Snapshot Stack ---
    mix = aud.get("mix_stress_test", {})
    vo_drop = int(mix.get("mission_vo_dropped", 1))
    wpn_drop = int(mix.get("player_weapon_dropped", 1))
    lifo_ok = bool(mix.get("lifo_snapshot_stack_restored", False))
    if vo_drop != 0 or wpn_drop != 0 or not lifo_ok:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-09",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="VOICE_CULLING_DROP_OR_SNAPSHOT_STACK_CORRUPTION",
                subject="audio.mix_stress_test",
                measured={
                    "mission_vo_dropped": vo_drop,
                    "player_weapon_dropped": wpn_drop,
                    "lifo_snapshot_stack_restored": lifo_ok,
                },
                threshold="mission_vo_dropped == 0, player_weapon_dropped == 0, lifo_snapshot_stack_restored == True",
                theory_anchor="Stevens & Raybould 2011 Ch 8 [PAGE 314-351] (Voice Priority Tree & 4-Layer LIFO Snapshot Stack)",
                message="Combat mix stress test dropped Tier-1/2 critical waves or failed LIFO snapshot restoration.",
                remediation="Mark Mission_Dialogue & Player_Weapons as AlwaysPlay top priorities and restore prior active snapshot via LIFO stack.",
            )
        )

    # --- AUD-GATE-10: Adaptive Music 3 Extreme Bots Beat Quantization (< 5.0 ms) ---
    bots = aud.get("extreme_bot_music_quantization_ms", {})
    required_bots = ("creeper", "blazer", "completist")
    failed_bots = {
        b: bots.get(b)
        for b in required_bots
        if b not in bots or float(bots[b]) >= 5.0 or float(bots[b]) < 0.0
    }
    if failed_bots:
        findings.append(
            GateFinding(
                gate_id="AUD-GATE-10",
                severity=SEVERITY_HARD_BLOCK,
                rule_code="ADAPTIVE_MUSIC_QUANTIZATION_DRIFT_OVER_5MS",
                subject="audio.extreme_bot_music_quantization_ms",
                measured=failed_bots,
                threshold="Creeper, Blazer, and Completist transition errors all < 5.0 ms",
                theory_anchor="Stevens & Raybould 2011 Ch 5 [PAGE 188, 199-227] (3 Extreme Player Archetypes & Clock Drift Resync)",
                message=f"Adaptive music transition quantization error >= 5.0ms (or missing bot run): {failed_bots}.",
                remediation="Resync logical beat clock to audio stream every 16 beats and quantize transitions strictly to Beat/Measure grids (<5ms).",
            )
        )

    return ModuleVerdict(
        module_name="audiovisual_structure",
        checked_gates=[f"VIS-GATE-{i:02d}" for i in range(1, 7)]
        + [f"AUD-GATE-{i:02d}" for i in range(1, 11)],
        findings=findings,
        metrics={
            "pearson_r": round(pearson_r, 4),
            "spearman_rho": round(spearman_rho, 4),
            "premature_climax_peak": premature_peak,
            "sound_cue_cardinalities": cue_cardinalities,
        },
    )


# ============================================================================
# 7. Governance, 11-State QA Separation & 3-Wave Write Freeze Verifier (GOV-01..03)
# ============================================================================


def verify_governance_and_qa_transition(bundle: Dict[str, Any]) -> ModuleVerdict:
    """
    Verify GOV-GATE-01..03 (Lemarchand 2021 Ch 27 & Ch 32-33):
      - GOV-GATE-01: 11-state Bug FSM separation of powers — RING_1_AUTHOR attempting to transition
                     any bug into 'Fixed' or 'Closed_wont_or_cant_fix' triggers immediate HARD_BLOCK
                     (Author ceiling is 'Claim_fixed');
      - GOV-GATE-02: Three-Wave Postproduction Write Freeze —
                     at/after S4_WAVE_1_FROZEN block unapproved Art/Audio trunk commits;
                     at/after S4_WAVE_2_FROZEN block unapproved Level/Design trunk commits;
      - GOV-GATE-03: During S5_RC_SOAK, any code change MUST reset soak_elapsed_hours to 0.
    """
    findings: List[GateFinding] = []
    section = bundle.get("governance_and_qa", {})
    project_stage = str(section.get("project_stage", "S1_PREPRODUCTION")).upper()

    # --- GOV-GATE-01: 11-State QA Separation of Powers ---
    transitions: List[Dict[str, Any]] = section.get("bug_transitions", [])
    illegal_author_transitions: List[str] = []

    for tr in transitions:
        bug_id = str(tr.get("bug_id", "BUG-UNKNOWN"))
        actor_role = str(tr.get("actor_role", "")).upper()
        from_state = str(tr.get("from_state", ""))
        to_state = str(tr.get("to_state", ""))

        if from_state not in LEMARCHAND_11_BUG_STATES or to_state not in LEMARCHAND_11_BUG_STATES:
            findings.append(
                GateFinding(
                    gate_id="GOV-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="UNKNOWN_QA_BUG_STATE",
                    subject=bug_id,
                    measured=f"{from_state} -> {to_state}",
                    threshold=f"States in Lemarchand 11-state enum",
                    theory_anchor="Lemarchand 2021 Ch 27 [PAGE 246-248] (17-Column 11-State Bug Database)",
                    message=f"Bug '{bug_id}' uses non-canonical QA status transition '{from_state} -> {to_state}'.",
                    remediation="Use canonical 11-state QA statuses (New, Acknowledged, Claim_fixed, Fixed, Fix_failed, etc.).",
                )
            )
            continue

        if actor_role == "RING_1_AUTHOR" and to_state in AUTHOR_FORBIDDEN_TARGET_BUG_STATES:
            illegal_author_transitions.append(f"{bug_id}:{from_state}->{to_state}")
            findings.append(
                GateFinding(
                    gate_id="GOV-GATE-01",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="AUTHOR_PRIVILEGE_ESCALATION_ON_BUG_STATUS",
                    subject=bug_id,
                    measured={"actor_role": actor_role, "from_state": from_state, "to_state": to_state},
                    threshold="RING_1_AUTHOR max target status == 'Claim_fixed' (Fixed reserved for RING_2_QA; Closed for Human Lead)",
                    theory_anchor="Lemarchand 2021 Ch 27 [PAGE 247-248] / Hodent Ch 2 (Curse of Knowledge Separation)",
                    message=(
                        f"RING_1_AUTHOR illegally transitioned bug '{bug_id}' from '{from_state}' to '{to_state}'."
                    ),
                    remediation=(
                        "Restrict RING_1_AUTHOR transitions to 'Claim_fixed'; route standalone build to "
                        "independent QA Gatekeeper for regression verification before marking 'Fixed'."
                    ),
                )
            )

    # --- GOV-GATE-02: Three-Wave Postproduction Trunk Write Freeze ---
    commits: List[Dict[str, Any]] = section.get("trunk_commits", [])
    for commit in commits:
        cid = str(commit.get("commit_id", "commit"))
        commit_stage = str(commit.get("stage", project_stage)).upper()
        discipline = str(commit.get("discipline", "")).upper()
        approved_override = bool(commit.get("executive_emergency_override", False))

        if commit_stage in WAVE_1_FROZEN_STAGES and discipline in WAVE_1_ART_AUDIO_DISCIPLINES and not approved_override:
            findings.append(
                GateFinding(
                    gate_id="GOV-GATE-02",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="WAVE_1_ART_AUDIO_WRITE_FREEZE_VIOLATION",
                    subject=cid,
                    measured={"stage": commit_stage, "discipline": discipline, "override": False},
                    threshold="Art/Audio trunk writes frozen at/after S4_WAVE_1_FROZEN without executive override",
                    theory_anchor="Lemarchand 2021 Ch 32 [PAGE 283] (Postproduction Wave 1 Content Ramp-Off)",
                    message=f"Unapproved {discipline} commit '{cid}' pushed to trunk during '{commit_stage}'.",
                    remediation="Revert commit or obtain signed Lead/Director emergency override token under Wave-1 freeze.",
                )
            )

        if commit_stage in WAVE_2_FROZEN_STAGES and discipline in WAVE_2_DESIGN_DISCIPLINES and not approved_override:
            findings.append(
                GateFinding(
                    gate_id="GOV-GATE-02",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="WAVE_2_DESIGN_SCRIPT_WRITE_FREEZE_VIOLATION",
                    subject=cid,
                    measured={"stage": commit_stage, "discipline": discipline, "override": False},
                    threshold="Level/Design trunk writes frozen at/after S4_WAVE_2_FROZEN without executive override",
                    theory_anchor="Lemarchand 2021 Ch 32 [PAGE 283] (Postproduction Wave 2 Design Ramp-Off)",
                    message=f"Unapproved {discipline} commit '{cid}' pushed to trunk during '{commit_stage}'.",
                    remediation="Revert design/script modification; only Wave-3 critical stability fixes + QA regression are permitted.",
                )
            )

    # --- GOV-GATE-03: S5_RC_SOAK Code Change Soak-Clock Zero-Reset Enforcement ---
    rc_soak = section.get("rc_soak_state", {})
    soak_events: List[Dict[str, Any]] = rc_soak.get("events", [])
    simulated_soak_hours = float(rc_soak.get("initial_soak_elapsed_hours", 0.0))

    for ev in soak_events:
        ev_type = str(ev.get("event_type", "")).upper()
        if ev_type == "SOAK_PROGRESS":
            simulated_soak_hours += float(ev.get("hours", 0.0))
        elif ev_type == "CODE_CHANGE":
            # Deterministic symbolic enforcement: any code change during S5_RC_SOAK resets clock to 0
            simulated_soak_hours = 0.0
            reported_after = ev.get("reported_soak_elapsed_hours")
            if reported_after is not None and abs(float(reported_after)) > 1e-9:
                findings.append(
                    GateFinding(
                        gate_id="GOV-GATE-03",
                        severity=SEVERITY_HARD_BLOCK,
                        rule_code="RC_SOAK_CLOCK_NOT_RESET_ON_CODE_CHANGE",
                        subject=str(ev.get("commit_id", "rc_code_change")),
                        measured=reported_after,
                        threshold="soak_elapsed_hours == 0.0 immediately after any S5_RC_SOAK code change",
                        theory_anchor="Lemarchand 2021 Ch 33 [PAGE 285-287] (Going Silver & Soak Test Clock Reset Rule)",
                        message=(
                            f"S5_RC_SOAK code change '{ev.get('commit_id', 'rc_patch')}' retained "
                            f"soak_elapsed_hours={reported_after} instead of resetting to 0."
                        ),
                        remediation="Reset soak_elapsed_hours to 0 and restart full 48-72h uninterrupted Soak Test.",
                    )
                )

    if project_stage == "S5_RC_SOAK":
        has_unreset_change = bool(rc_soak.get("code_changed_during_soak", False))
        current_reported_soak = float(rc_soak.get("soak_elapsed_hours", simulated_soak_hours))
        if has_unreset_change and current_reported_soak > 0.0:
            findings.append(
                GateFinding(
                    gate_id="GOV-GATE-03",
                    severity=SEVERITY_HARD_BLOCK,
                    rule_code="S5_RC_SOAK_DIRTY_CODE_NONZERO_TIMER",
                    subject="rc_soak_state.soak_elapsed_hours",
                    measured=current_reported_soak,
                    threshold=0.0,
                    theory_anchor="Lemarchand 2021 Ch 33 [PAGE 286-287]",
                    message=(
                        f"Project is in S5_RC_SOAK with code_changed_during_soak=True "
                        f"but soak_elapsed_hours={current_reported_soak} != 0."
                    ),
                    remediation="Force soak_elapsed_hours = 0 immediately upon any 1-line RC code change.",
                )
            )

    return ModuleVerdict(
        module_name="governance_and_qa_transition",
        checked_gates=["GOV-GATE-01", "GOV-GATE-02", "GOV-GATE-03"],
        findings=findings,
        metrics={
            "project_stage": project_stage,
            "illegal_author_transitions": illegal_author_transitions,
            "enforced_soak_elapsed_hours": round(simulated_soak_hours, 2),
        },
    )


# ============================================================================
# Master Multi-Domain Orchestrator
# ============================================================================


MODULE_REGISTRY: Dict[str, Callable[[Dict[str, Any]], ModuleVerdict]] = {
    "dependency_and_scope": verify_dependency_and_scope,
    "verb_scene_grammar": verify_verb_scene_grammar,
    "balance_and_economy": verify_balance_and_economy,
    "cognitive_ux_and_ethics": verify_cognitive_ux_and_ethics,
    "feel_anim_vfx_60fps": verify_60fps_feel_anim_vfx,
    "audiovisual_structure": verify_audiovisual_structure,
    "governance_and_qa_transition": verify_governance_and_qa_transition,
}


def verify_all(bundle: Dict[str, Any]) -> HarnessVerdict:
    """Run all 7 deterministic symbolic verification modules on a contract bundle."""
    bundle_id = str(bundle.get("bundle_id", "unnamed_bundle"))
    results = {name: fn(bundle) for name, fn in MODULE_REGISTRY.items()}
    return HarnessVerdict(bundle_id=bundle_id, modules=results)


# ============================================================================
# CLI Formatting & Entrypoint
# ============================================================================


def load_bundle(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Bundle root in '{path}' must be a JSON object.")
    return data


def _format_human_module(verdict: ModuleVerdict) -> str:
    lines = [
        f"[{verdict.status}] Module: {verdict.module_name} "
        f"(HARD_BLOCK={verdict.hard_block_count}, WARN={verdict.warn_count}) "
        f"Gates={','.join(verdict.checked_gates)}"
    ]
    for finding in verdict.findings:
        lines.append(
            f"  - [{finding.severity}] {finding.gate_id} ({finding.rule_code}) @ {finding.subject}: "
            f"{finding.message}"
        )
        lines.append(f"      Measured={finding.measured} | Threshold={finding.threshold}")
        lines.append(f"      Anchor: {finding.theory_anchor}")
        lines.append(f"      Fix: {finding.remediation}")
    return "\n".join(lines)


def _format_human_all(verdict: HarnessVerdict) -> str:
    header = [
        "=" * 84,
        f"LUDUS-HARNESS v{ENGINE_VERSION} — Deterministic Symbolic & Multimodal Gate Verdict",
        f"Bundle ID      : {verdict.bundle_id}",
        f"Overall Status : {verdict.overall_status}",
        f"Hard Blocks    : {verdict.total_hard_blocks}",
        f"Warnings       : {verdict.total_warnings}",
        f"Blocked Gates  : {', '.join(verdict.failed_gate_ids) if verdict.failed_gate_ids else 'NONE'}",
        "=" * 84,
    ]
    body = [_format_human_module(m) for m in verdict.modules.values()]
    footer = ["=" * 84]
    return "\n".join(header + body + footer)


def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ludus_harness_cli.py",
        description="LUDUS-HARNESS pure-stdlib deterministic symbolic game R&D gate verifier.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def _add_cmd(name: str, help_text: str, aliases: Sequence[str] = ()) -> None:
        sub = subparsers.add_parser(name, aliases=list(aliases), help=help_text)
        sub.add_argument("--bundle", required=True, type=Path, help="Path to bundle JSON contract.")
        sub.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON output.")

    _add_cmd("verify-all", "Run all 7 deterministic symbolic verification modules.")
    _add_cmd(
        "verify-dependency",
        "Run SYS-GATE-01 cascading certainty & dual-dimension scoping verifier.",
        aliases=["dependency-and-scope"],
    )
    _add_cmd(
        "verify-grammar",
        "Run SYS-GATE-02,03,04,08 verb-object matrix & Kishotenketsu scene verifier.",
        aliases=["verb-scene-grammar"],
    )
    _add_cmd(
        "verify-balance",
        "Run SYS-GATE-05,06,07 Nash saddle-point, feedback-loop & UU economy verifier.",
        aliases=["balance-and-economy"],
    )
    _add_cmd(
        "verify-cognitive-ux",
        "Run UX-GATE-01..10 cognitive neuroscience UX & 8 dark-pattern veto verifier.",
        aliases=["cognitive-ux-and-ethics"],
    )
    _add_cmd(
        "verify-feel",
        "Run FEEL-GATE-01..08 60fps game feel, asymmetric frame-data & Gilland VFX verifier.",
        aliases=["feel-anim-vfx"],
    )
    _add_cmd(
        "verify-audiovisual",
        "Run VIS-GATE-01..06 & AUD-GATE-01..10 Block visual & Stevens/Marks audio verifier.",
        aliases=["audiovisual-structure"],
    )
    _add_cmd(
        "verify-governance",
        "Run GOV-GATE-01..03 Lemarchand 11-state QA separation & 3-wave freeze verifier.",
        aliases=["governance-and-qa"],
    )
    return parser


COMMAND_TO_MODULE: Dict[str, str] = {
    "verify-dependency": "dependency_and_scope",
    "dependency-and-scope": "dependency_and_scope",
    "verify-grammar": "verb_scene_grammar",
    "verb-scene-grammar": "verb_scene_grammar",
    "verify-balance": "balance_and_economy",
    "balance-and-economy": "balance_and_economy",
    "verify-cognitive-ux": "cognitive_ux_and_ethics",
    "cognitive-ux-and-ethics": "cognitive_ux_and_ethics",
    "verify-feel": "feel_anim_vfx_60fps",
    "feel-anim-vfx": "feel_anim_vfx_60fps",
    "verify-audiovisual": "audiovisual_structure",
    "audiovisual-structure": "audiovisual_structure",
    "verify-governance": "governance_and_qa_transition",
    "governance-and-qa": "governance_and_qa_transition",
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_cli_parser()
    args = parser.parse_args(argv)
    bundle = load_bundle(args.bundle)

    if args.command == "verify-all":
        verdict = verify_all(bundle)
        if args.as_json:
            print(json.dumps(verdict.to_dict(), indent=2, ensure_ascii=False))
        else:
            print(_format_human_all(verdict))
        return 0 if verdict.passed else 1

    module_key = COMMAND_TO_MODULE[args.command]
    mod_verdict = MODULE_REGISTRY[module_key](bundle)
    if args.as_json:
        print(json.dumps(mod_verdict.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(_format_human_module(mod_verdict))
    return 0 if mod_verdict.passed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)

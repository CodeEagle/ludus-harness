#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.16 — Regression Suite for Balance Math, Lanchester Attrition, Verb Elegance,
Morrowind Singularity / Flow-Cup, Cascading Certainty DAG + Lemarchand Hygiene, Economy Kit
Upgrades, and 23-Book Fidelity Scorecard (`test_ludus_v816_balance_econ_and_23book_fidelity.py`).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"
REPO_ROOT = DESIGN_V2_DIR.parent

for _p in (str(REPO_ROOT), str(VERIFIERS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ludus  # noqa: E402
from balance_and_level_gate import (  # noqa: E402
    audit_cascading_certainty_and_concentric_hygiene,
    audit_feedback_loops_and_flow_cup,
    audit_lanchester_encounter_balance,
    audit_verb_object_elegance_and_scale,
)
from ludus_v6_triangulation_audit import (  # noqa: E402
    CANONICAL_23_BOOKS_REGISTRY,
    render_markdown_report,
    run_v6_triangulation_audit,
)


class TestLudusV816LanchesterBalance(unittest.TestCase):
    def test_square_vs_linear_laws_pass_wall_and_boss_stomp(self) -> None:
        # Balanced engagement: 4 ranged units vs 3 slightly tougher ranged units -> ratio ~1.18
        balanced = [
            {
                "id": "skirmish_ranged",
                "role": "standard",
                "mode": "ranged_focus",
                "ally": {"count": 4, "dps": 10, "ehp": 100},
                "enemy": {"count": 3, "dps": 12, "ehp": 125},
            },
            {
                "id": "corridor_choke",
                "role": "standard",
                "mode": "melee_choke",
                "ally": {"count": 4, "dps": 15, "ehp": 120},
                "enemy": {"count": 4, "dps": 14, "ehp": 115},
            },
        ]
        res_ok = audit_lanchester_encounter_balance(balanced)
        self.assertTrue(res_ok["lanchester_ok"], res_ok)
        self.assertEqual(res_ok["issues"], [])
        self.assertEqual(res_ok["warnings"], [])
        r_sq = res_ok["results"][0]
        self.assertEqual(r_sq["exponent"], 2.0)
        self.assertAlmostEqual(r_sq["power_ally"], 16000.0)
        self.assertAlmostEqual(r_sq["power_enemy"], 13500.0)
        expected_surv = (1.0 - (13500.0 / 16000.0)) ** 0.5
        self.assertAlmostEqual(r_sq["survivor_fraction"], expected_surv, places=3)

        # Impossible stat wall under Lanchester Square Law (2 vs 5 identical ranged units -> ratio = 4/25 = 0.16 < 0.65)
        wall = [
            {
                "id": "impossible_ambush",
                "role": "standard",
                "mode": "ranged_focus",
                "ally": {"count": 2, "dps": 10, "ehp": 100},
                "enemy": {"count": 5, "dps": 10, "ehp": 100},
            }
        ]
        res_wall = audit_lanchester_encounter_balance(wall)
        self.assertFalse(res_wall["lanchester_ok"])
        self.assertTrue(any("LANCHESTER_IMPOSSIBLE_STAT_WALL" in i for i in res_wall["issues"]))
        self.assertEqual(res_wall["results"][0]["survivor_fraction"], 0.0)

        # Boss stomp warning (power_ratio > 3.2, still passes hard gate with warning)
        stomp = [
            {
                "id": "final_boss",
                "role": "boss",
                "mode": "melee_choke",
                "ally": {"count": 4, "dps": 40, "ehp": 300},
                "enemy": {"count": 1, "dps": 20, "ehp": 500},
            }
        ]
        res_stomp = audit_lanchester_encounter_balance(stomp)
        self.assertTrue(res_stomp["lanchester_ok"])
        self.assertTrue(any("LANCHESTER_TRIVIAL_CLIMAX_STOMP" in w for w in res_stomp["warnings"]))


class TestLudusV816VerbEleganceAndScale(unittest.TestCase):
    def test_orphan_verb_silent_feedback_and_scale_warning(self) -> None:
        good_spec = {
            "verbs": ["slash", "dash"],
            "objects": ["enemy", "crate", "switch", "vine"],
            "interactions": {
                "slash": {
                    "enemy": {"valid": True, "feedback": "spark_hit"},
                    "crate": {"valid": True, "feedback": "wood_splinter"},
                    "switch": {"valid": True, "feedback": "metal_clank"},
                    "vine": {"valid": False, "feedback": "dull_thud"},
                },
                "dash": {
                    "enemy": {"valid": True, "feedback": "iframe_whoosh"},
                    "crate": {"valid": False, "feedback": "bounce_dust"},
                    "switch": {"valid": False, "feedback": "metallic_scrape"},
                    "vine": {"valid": True, "feedback": "leaf_burst"},
                },
            },
            "core_numeric_scales": {"hp": 100, "mana": 20, "gold": 500},
        }
        res_ok = audit_verb_object_elegance_and_scale(good_spec)
        self.assertTrue(res_ok["verb_elegance_ok"], res_ok)
        self.assertEqual(res_ok["issues"], [])
        self.assertEqual(res_ok["warnings"], [])

        bad_spec = {
            "verbs": ["slash", "obscure_ritual"],
            "objects": ["enemy", "crate", "switch", "vine", "altar"],
            "interactions": {
                "slash": {
                    "enemy": {"valid": True, "feedback": "spark"},
                    "crate": {"valid": True, "feedback": "break"},
                    "switch": {"valid": False, "feedback": "   "},
                },
                "obscure_ritual": {
                    "altar": {"valid": True, "feedback": "glow"},
                    "enemy": {"valid": False, "feedback": ""},
                },
            },
            "core_numeric_scales": {"ap": 3, "damage": 15000},
        }
        res_bad = audit_verb_object_elegance_and_scale(bad_spec)
        self.assertFalse(res_bad["verb_elegance_ok"])
        self.assertIn("obscure_ritual", res_bad["orphan_verbs"])
        self.assertTrue(any("ORPHAN_VERB_LOW_COUPLING" in i for i in res_bad["issues"]))
        self.assertTrue(any("SILENT_INVALID_INTERACTION" in i for i in res_bad["issues"]))
        self.assertTrue(any("INCOMMENSURATE_NUMBER_SCALE" in w for w in res_bad["warnings"]))


class TestLudusV816FeedbackLoopsAndFlowCup(unittest.TestCase):
    def test_morrowind_singularity_stun_block_and_flow_drought(self) -> None:
        clean = audit_feedback_loops_and_flow_cup(
            {
                "loops": [
                    {"id": "gold_upkeep", "polarity": "positive", "cycle_gain": 1.15, "has_dynamic_friction": True},
                    {"id": "bounded_combo", "polarity": "positive", "cycle_gain": 0.85, "has_dynamic_friction": False},
                    {"id": "catchup", "polarity": "negative", "cycle_gain": 1.2, "has_dynamic_friction": False},
                ],
                "max_player_stun_sec": 0.65,
                "max_flow_gap_sec": 1.5,
            }
        )
        self.assertTrue(clean["feedback_flow_ok"], clean)
        self.assertEqual(clean["warnings"], [])

        broken = audit_feedback_loops_and_flow_cup(
            {
                "loops": [
                    {"id": "alchemy_int_exploit", "polarity": "positive", "cycle_gain": 1.25, "has_dynamic_friction": False},
                ],
                "max_player_stun_sec": 1.75,
                "max_flow_gap_sec": 3.4,
            }
        )
        self.assertFalse(broken["feedback_flow_ok"])
        self.assertIn("alchemy_int_exploit", broken["singularity_loops"])
        self.assertTrue(any("MORROWIND_POSITIVE_FEEDBACK_SINGULARITY" in i for i in broken["issues"]))
        self.assertTrue(any("EXCESSIVE_PLAYER_STUN_LOSS_OF_CONTROL" in i for i in broken["issues"]))
        self.assertTrue(any("FLOW_CUP_DECISION_DROUGHT" in w for w in broken["warnings"]))


class TestLudusV816CascadingCertaintyAndHygiene(unittest.TestCase):
    def test_dag_survival_cycle_detection_and_temp_file_hygiene(self) -> None:
        # 1. Production node with P_survive = 0.9 * 0.7 * 0.7 = 0.441 < 0.50 MUST block
        stack_low = [
            {"id": "core_3cs", "local_certainty": 0.9, "depends_on": [], "stage": "production"},
            {"id": "combat_loop", "local_certainty": 0.7, "depends_on": ["core_3cs"], "stage": "production"},
            {"id": "endgame_raid", "local_certainty": 0.7, "depends_on": ["combat_loop"], "stage": "production"},
            {"id": "experimental_pvp", "local_certainty": 0.4, "depends_on": ["combat_loop"], "stage": "prototype"},
        ]
        res_low = audit_cascading_certainty_and_concentric_hygiene(stack_low)
        self.assertFalse(res_low["cascading_hygiene_ok"])
        self.assertIn("endgame_raid", res_low["blocked_production_nodes"])
        self.assertNotIn("experimental_pvp", res_low["blocked_production_nodes"])
        self.assertAlmostEqual(res_low["survival_probabilities"]["endgame_raid"], 0.441, places=3)
        self.assertTrue(any("CASCADING_CERTAINTY_BELOW_050" in i for i in res_low["issues"]))

        # 2. Cycle detection
        stack_cycle = [
            {"id": "sys_a", "local_certainty": 0.9, "depends_on": ["sys_b"], "stage": "prototype"},
            {"id": "sys_b", "local_certainty": 0.9, "depends_on": ["sys_a"], "stage": "prototype"},
        ]
        res_cyc = audit_cascading_certainty_and_concentric_hygiene(stack_cycle)
        self.assertFalse(res_cyc["cascading_hygiene_ok"])
        self.assertTrue(res_cyc["has_cycle"])
        self.assertTrue(any("DEPENDENCY_CYCLE_DETECTED" in i for i in res_cyc["issues"]))

        # 3. Lemarchand concentric hygiene scans non-ignored dirs & ignores tmp/audit/tests
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src").mkdir()
            (root / "tmp").mkdir()
            (root / "tests").mkdir()
            (root / "src" / "hero.js").write_text("// clean\n", encoding="utf-8")
            (root / "tmp" / "temp_scratch.txt").write_text("ignored\n", encoding="utf-8")
            (root / "tests" / "todo_mock.py").write_text("ignored\n", encoding="utf-8")

            res_clean = audit_cascading_certainty_and_concentric_hygiene([], project_root=root)
            self.assertTrue(res_clean["cascading_hygiene_ok"], res_clean)
            self.assertEqual(res_clean["temp_placeholder_files"], [])

            (root / "src" / "temp_boss_mesh.glb").write_text("junk\n", encoding="utf-8")
            (root / "src" / "placeholder_icon.png").write_text("junk\n", encoding="utf-8")
            res_dirty = audit_cascading_certainty_and_concentric_hygiene([], project_root=root)
            self.assertFalse(res_dirty["cascading_hygiene_ok"])
            self.assertEqual(
                res_dirty["temp_placeholder_files"],
                ["src/placeholder_icon.png", "src/temp_boss_mesh.glb"],
            )
            self.assertTrue(any("LEMARCHAND_TEMP_PLACEHOLDER_HYGIENE" in i for i in res_dirty["issues"]))


class TestLudusV816EconomyKitNodeRuntime(unittest.TestCase):
    def test_lanchester_and_runaway_singularity_in_node(self) -> None:
        kit_path = RUNTIME_DIR / "ludus_economy_balance_kit.js"
        js = f"""
        const assert = require('assert');
        const kit = require({json.dumps(str(kit_path))});

        // 1. Lanchester Square Law: 5 vs 3 identical ranged units -> sqrt(25 - 9) = 4 survivors
        const sq = kit.simulateLanchesterAttrition(
          {{ count: 5, dps: 10, ehp: 100 }},
          {{ count: 3, dps: 10, ehp: 100 }},
          'ranged_focus'
        );
        assert.strictEqual(sq.winner, 'A');
        assert.strictEqual(sq.exponent, 2.0);
        assert(Math.abs(sq.remainingSurvivorsA - 4.0) < 1e-6, 'Square law survivors mismatch: ' + sq.remainingSurvivorsA);
        assert.strictEqual(sq.remainingSurvivorsB, 0);

        // 2. Lanchester Linear Law: 5 vs 3 identical melee units -> 5 - 3 = 2 survivors
        const lin = kit.simulateLanchesterAttrition(
          {{ count: 5, dps: 10, ehp: 100 }},
          {{ count: 3, dps: 10, ehp: 100 }},
          'melee_choke'
        );
        assert.strictEqual(lin.winner, 'A');
        assert.strictEqual(lin.exponent, 1.0);
        assert(Math.abs(lin.remainingSurvivorsA - 2.0) < 1e-6, 'Linear law survivors mismatch: ' + lin.remainingSurvivorsA);

        // 3. Economy graph telemetry: runaway singularity via exponential powerTrace + inflation + starvation
        const gRunaway = kit.createEconomyGraph({{
          pools: {{ gold: {{ init: 10 }} }},
          nodes: [
            {{ id: 'mine', type: 'source', target: 'gold', rate: 2, auto: true, interval: 1 }},
            {{ id: 'expensive_craft', type: 'converter', inPool: 'gold', inRate: 9999, outPool: 'gold', outRate: 1 }},
          ],
        }});
        for (let t = 0; t < 10; t++) {{
          gRunaway.step(1, {{ powerScore: Math.pow(1.45, t) }});
        }}
        const tel = gRunaway.getTelemetry();
        assert.strictEqual(tel.ticks, 10);
        assert.strictEqual(tel.starvationRatio, 1);
        assert(tel.inflationGrowthRatioByPool.gold > 2.5);
        assert.strictEqual(tel.runawaySingularityDetected, true);

        // 4. Pool accelerating > 12x growth triggers runawaySingularityDetected even without powerTrace
        const gPoolRunaway = kit.createEconomyGraph({{
          pools: {{ shards: {{ init: 10 }} }},
          nodes: [],
        }});
        let delta = 5;
        for (let t = 0; t < 8; t++) {{
          gPoolRunaway.addPool('shards', delta);
          delta *= 1.8;
          gPoolRunaway.step(1);
        }}
        const telPool = gPoolRunaway.getTelemetry();
        assert(telPool.inflationGrowthRatioByPool.shards > 12);
        assert.strictEqual(telPool.runawaySingularityDetected, true);

        // 5. Bounded linear graph does NOT trigger runaway singularity
        const gHealthy = kit.createEconomyGraph({{
          pools: {{ gold: {{ init: 10 }} }},
          nodes: [
            {{ id: 'mine', type: 'source', target: 'gold', rate: 20, auto: true, interval: 1 }},
          ],
        }});
        for (let t = 0; t < 10; t++) {{
          gHealthy.step(1, {{ powerScore: 10 + t * 5 }});
        }}
        const telOk = gHealthy.getTelemetry();
        assert.strictEqual(telOk.runawaySingularityDetected, false);
        assert.strictEqual(telOk.starvationRatio, 0);
        console.log('V816_ECON_KIT_OK');
        """
        proc = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Node runtime failed: {proc.stderr}\n{proc.stdout}")
        self.assertIn("V816_ECON_KIT_OK", proc.stdout)


class TestLudusV816Triangulation23BookScorecard(unittest.TestCase):
    def test_triangulation_audit_emits_23_book_summary_and_wires_pillar6(self) -> None:
        self.assertEqual(len(CANONICAL_23_BOOKS_REGISTRY), 23)
        self.assertGreaterEqual(tuple(int(p) for p in ludus.__version__.split(".")[:2]), (8, 16))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "dist").mkdir()
            (root / "dist" / "index.html").write_text(
                "<script>LudusEngineCoreKit.createFixedStepLoop({}); LudusLivingCharacterKit.createLivingActor({});</script>",
                encoding="utf-8",
            )
            space_lock = {
                "lanchester_encounters": [
                    {
                        "id": "impossible_wall",
                        "role": "standard",
                        "mode": "ranged_focus",
                        "ally": {"count": 1, "dps": 10, "ehp": 100},
                        "enemy": {"count": 4, "dps": 10, "ehp": 100},
                    }
                ],
                "verb_object_matrix": {
                    "verbs": ["attack", "orphan_emote"],
                    "objects": ["foe", "door", "chest", "crate", "lever"],
                    "interactions": {
                        "attack": {
                            "foe": {"valid": True, "feedback": "hit"},
                            "crate": {"valid": True, "feedback": "crack"},
                        },
                        "orphan_emote": {
                            "foe": {"valid": False, "feedback": ""},
                        },
                    },
                },
                "feedback_loops": {
                    "loops": [{"id": "exploit", "polarity": "positive", "cycle_gain": 1.5, "has_dynamic_friction": False}],
                    "max_player_stun_sec": 1.4,
                    "max_flow_gap_sec": 2.5,
                },
                "dependency_stack": [
                    {"id": "core", "local_certainty": 0.6, "depends_on": [], "stage": "production"},
                    {"id": "feature", "local_certainty": 0.7, "depends_on": ["core"], "stage": "production"},
                ],
            }
            (root / "SPACE_TIME_LOCK.json").write_text(json.dumps(space_lock, indent=2), encoding="utf-8")

            report = run_v6_triangulation_audit(root, genre="platformer_action", round_num=1, enforce_strict=False)
            # Backward-compatible 6 pillars for non-Godot projects
            self.assertEqual(report["pillars_total"], 6)
            bfs = report["book_fidelity_summary"]
            self.assertEqual(bfs["books_total"], 23)
            self.assertEqual(bfs["books_enforced_in_code"], 23)
            self.assertEqual(bfs["coverage_ratio"], 1.0)
            self.assertEqual(len(bfs["catalog"]), 23)

            p6 = [p for p in report["pillars"] if p["pillar"].startswith("6.")][0]
            self.assertEqual(p6["status"], "FAIL")
            joined_issues = "\n".join(p6["issues"])
            self.assertIn("LANCHESTER_IMPOSSIBLE_STAT_WALL", joined_issues)
            self.assertIn("ORPHAN_VERB_LOW_COUPLING", joined_issues)
            self.assertIn("SILENT_INVALID_INTERACTION", joined_issues)
            self.assertIn("MORROWIND_POSITIVE_FEEDBACK_SINGULARITY", joined_issues)
            self.assertIn("EXCESSIVE_PLAYER_STUN_LOSS_OF_CONTROL", joined_issues)
            self.assertIn("CASCADING_CERTAINTY_BELOW_050", joined_issues)

            md = render_markdown_report(report)
            self.assertIn("23-Book Fidelity", md)
            self.assertIn("23/23", md)


if __name__ == "__main__":
    unittest.main()

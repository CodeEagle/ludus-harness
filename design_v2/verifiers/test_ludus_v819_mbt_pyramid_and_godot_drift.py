#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Regression Suite for Worker W3:
  1. Kramarzewski 5-Tier MBT Formula-Derived Stat Pyramid (`SYS-GATE-03`, Axiom `A11`):
     - Python `audit_mbt_five_tier_stat_ledger` (valid, hand-edited, manual_override, TTK drift, >6 rarities, missing anchor)
     - Node `LudusEconomyBalanceKit.deriveMbtFiveTierStats` -> Python auditor round-trip
     - Godot 4 headless `--check-only` & live SceneTree smoke for `HD2DJRPGCampaignKit.derive_mbt_five_tier_stats`
  2. Generic Endgame Floor Extraction & Campaign-Hours Alignment (`P1-3`):
     - Zero hardcoded `37` signature in `hd2d_rules/combat_and_commercial.py`
     - Generic `range(1, 25)` -> 24 floors & zone/dialogue alignment with `HD2DJRPGCampaignKit.estimate_campaign_hours`
  3. Downstream Godot Runtime Kit SHA-256 Drift Gate (`HD2D-RUNTIME-KIT-SYNC-01`, `P1-2`)
     & `v8.16` Track-D Book-Fidelity Telemetry Booleans.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"
GODOT_DIR = RUNTIME_DIR / "godot"
REPO_ROOT = DESIGN_V2_DIR.parent

for _p in (str(REPO_ROOT), str(VERIFIERS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hd2d_godot_gate as gate  # noqa: E402
from balance_and_level_gate import audit_mbt_five_tier_stat_ledger  # noqa: E402


def _make_valid_mbt_spec(growth_mode: str = "linear") -> Dict[str, Any]:
    tier1 = {
        "mbt_base_hp": 100.0,
        "mbt_base_dps": 20.0,
        "target_ttk_sec": 5.0,
        "level_growth_rate": 0.10,
        "level_growth_mode": growth_mode,
        "uu_weights": {"hp": 1.0, "dps": 5.0},
    }
    tier2 = {
        "mbt": {"hp": 1.0, "dps": 1.0},
        "vanguard": {"hp": 1.6, "dps": 0.75},
        "striker": {"hp": 0.7, "dps": 1.45},
    }
    tier3 = {
        "standard": {"hp": 1.0, "dps": 1.0},
        "armored": {"hp": 1.15, "dps": 0.9},
        "berserker": {"hp": 0.85, "dps": 1.2},
    }
    tier4 = {
        "common": 1.0,
        "uncommon": 1.15,
        "rare": 1.35,
        "epic": 1.6,
    }

    def _row(uid: str, role: str, arch: str, rarity: str, level: int) -> Dict[str, Any]:
        lf = (1.10 ** (level - 1)) if growth_mode == "exponential" else (1.0 + 0.10 * (level - 1))
        hp = round(100.0 * tier2[role]["hp"] * tier3[arch]["hp"] * tier4[rarity] * lf, 2)
        dps = round(20.0 * tier2[role]["dps"] * tier3[arch]["dps"] * tier4[rarity] * lf, 2)
        return {
            "unit_id": uid,
            "role": role,
            "archetype": arch,
            "rarity": rarity,
            "level": level,
            "hp": hp,
            "dps": dps,
        }

    return {
        "tier1_globals": tier1,
        "tier2_role_ratios": tier2,
        "tier3_archetype_modifiers": tier3,
        "tier4_rarity_multipliers": tier4,
        "tier5_derived_table": [
            _row("mbt_base_lv1", "mbt", "standard", "common", 1),
            _row("vanguard_armored_rare_lv5", "vanguard", "armored", "rare", 5),
            _row("striker_berserker_epic_lv10", "striker", "berserker", "epic", 10),
        ],
    }


class TestLudusV819MbtFiveTierPyramid(unittest.TestCase):
    def test_valid_linear_and_exponential_ledgers_pass(self) -> None:
        for mode in ("linear", "exponential"):
            spec = _make_valid_mbt_spec(growth_mode=mode)
            res = audit_mbt_five_tier_stat_ledger(spec)
            self.assertTrue(res["mbt_ledger_ok"], f"mode={mode} failed: {res}")
            self.assertEqual(res["rows_audited"], 3)
            self.assertAlmostEqual(res["mbt_actual_ttk_sec"], 5.0, places=4)
            self.assertEqual(res["hand_edited_rows"], [])
            self.assertEqual(res["issues"], [])
            self.assertEqual(res["warnings"], [])

    def test_hand_edited_cell_and_manual_override_fail(self) -> None:
        # 1. Hand-edited cell drifts HP by +25%
        spec_drift = _make_valid_mbt_spec("linear")
        spec_drift["tier5_derived_table"][1]["hp"] += 120.0
        res_drift = audit_mbt_five_tier_stat_ledger(spec_drift)
        self.assertFalse(res_drift["mbt_ledger_ok"])
        self.assertEqual(len(res_drift["hand_edited_rows"]), 1)
        self.assertEqual(res_drift["hand_edited_rows"][0]["unit_id"], "vanguard_armored_rare_lv5")
        self.assertTrue(any("MBT_TIER5_HAND_EDITED_CELL_VIOLATION" in i for i in res_drift["issues"]))

        # 2. manual_override=True fails even if numeric values happen to match formula
        spec_ov = _make_valid_mbt_spec("linear")
        spec_ov["tier5_derived_table"][0]["manual_override"] = True
        res_ov = audit_mbt_five_tier_stat_ledger(spec_ov)
        self.assertFalse(res_ov["mbt_ledger_ok"])
        self.assertEqual(len(res_ov["hand_edited_rows"]), 1)
        self.assertTrue(res_ov["hand_edited_rows"][0]["manual_override"])
        self.assertTrue(any("MBT_TIER5_HAND_EDITED_CELL_VIOLATION" in i for i in res_ov["issues"]))

    def test_anchor_ttk_drift_excessive_rarities_and_missing_mbt_anchor_fail(self) -> None:
        # 1. Anchor TTK drift (>15% off target_ttk_sec)
        spec_ttk = _make_valid_mbt_spec("linear")
        spec_ttk["tier1_globals"]["target_ttk_sec"] = 8.0  # actual=5.0 -> 37.5% drift
        res_ttk = audit_mbt_five_tier_stat_ledger(spec_ttk)
        self.assertFalse(res_ttk["mbt_ledger_ok"])
        self.assertTrue(any("MBT_ANCHOR_TTK_DRIFT" in i for i in res_ttk["issues"]))

        # 2. >6 rarity tiers fails
        spec_rar = _make_valid_mbt_spec("linear")
        spec_rar["tier4_rarity_multipliers"] = [1.0, 1.1, 1.2, 1.35, 1.5, 1.7, 2.0]
        spec_rar["tier5_derived_table"] = [
            {"unit_id": "u0", "role": "mbt", "archetype": "standard", "rarity": 0, "level": 1, "hp": 100.0, "dps": 20.0}
        ]
        res_rar = audit_mbt_five_tier_stat_ledger(spec_rar)
        self.assertFalse(res_rar["mbt_ledger_ok"])
        self.assertTrue(any("MBT_EXCESSIVE_RARITY_TIERS_OVER_6" in i for i in res_rar["issues"]))

        # 3. Missing MBT 1.0x anchor (missing key & non-1.0 value)
        spec_no_mbt = _make_valid_mbt_spec("linear")
        del spec_no_mbt["tier2_role_ratios"]["mbt"]
        spec_no_mbt["tier5_derived_table"] = spec_no_mbt["tier5_derived_table"][1:]
        res_no_mbt = audit_mbt_five_tier_stat_ledger(spec_no_mbt)
        self.assertFalse(res_no_mbt["mbt_ledger_ok"])
        self.assertTrue(any("MBT_MISSING_UNIT_ANCHOR" in i for i in res_no_mbt["issues"]))

        spec_bad_mbt = _make_valid_mbt_spec("linear")
        spec_bad_mbt["tier2_role_ratios"]["mbt"] = {"hp": 1.2, "dps": 1.0}
        res_bad_mbt = audit_mbt_five_tier_stat_ledger(spec_bad_mbt)
        self.assertFalse(res_bad_mbt["mbt_ledger_ok"])
        self.assertTrue(any("MBT_MISSING_UNIT_ANCHOR" in i for i in res_bad_mbt["issues"]))

    def test_node_derive_mbt_five_tier_stats_pipes_cleanly_into_python_auditor(self) -> None:
        kit_path = RUNTIME_DIR / "ludus_economy_balance_kit.js"
        js = f"""
        const vm = require('vm');
        const fs = require('fs');
        const assert = require('assert');
        const kit = require({json.dumps(str(kit_path))});

        // Also verify browser global window.LudusEconomyBalanceKit export
        const sandbox = {{ window: {{}}, globalThis: undefined }};
        sandbox.globalThis = sandbox.window;
        vm.runInNewContext(fs.readFileSync({json.dumps(str(kit_path))}, 'utf8'), sandbox);
        assert.strictEqual(typeof sandbox.window.LudusEconomyBalanceKit.deriveMbtFiveTierStats, 'function');
        assert.strictEqual(typeof sandbox.window.LudusEconomyKit.deriveMbtFiveTierStats, 'function');

        const linearLedger = kit.deriveMbtFiveTierStats({{
          tier1_globals: {{
            mbt_base_hp: 120,
            mbt_base_dps: 24,
            target_ttk_sec: 5.0,
            level_growth_rate: 0.08,
            level_growth_mode: 'linear',
          }},
          tier2_role_ratios: {{
            mbt: {{ hp: 1.0, dps: 1.0 }},
            guardian: {{ hp: 1.8, dps: 0.65 }},
            marksman: {{ hp: 0.65, dps: 1.55 }},
          }},
          tier3_archetype_modifiers: {{
            baseline: {{ hp: 1.0, dps: 1.0 }},
            agile: {{ hp: 0.9, dps: 1.15 }},
          }},
          tier4_rarity_multipliers: {{
            common: 1.0,
            uncommon: 1.18,
            rare: 1.4,
            legendary: 1.75,
          }},
          levels: [1, 5, 12],
        }});

        const expLedger = kit.deriveMbtFiveTierStats({{
          tier1_globals: {{
            mbt_base_hp: 200,
            mbt_base_dps: 40,
            target_ttk_sec: 5.0,
            level_growth_rate: 0.06,
            level_growth_mode: 'exponential',
          }},
          tier2_role_ratios: {{
            mbt: {{ hp: 1.0, dps: 1.0 }},
            mage: {{ hp: 0.72, dps: 1.4 }},
          }},
          tier3_archetype_modifiers: {{
            pyro: {{ hp: 0.95, dps: 1.1 }},
          }},
          tier4_rarity_multipliers: [1.0, 1.25, 1.55],
          specs: [
            {{ unit_id: 'mbt_lv1', role: 'mbt', rarity: 0, level: 1 }},
            {{ unit_id: 'mage_pyro', role: 'mage', archetype: 'pyro', rarity: 2, levels: [1, 10] }},
          ],
        }});

        console.log(JSON.stringify({{ linearLedger, expLedger }}));
        """
        proc = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Node deriveMbtFiveTierStats failed:\n{proc.stderr}\n{proc.stdout}")
        payload = json.loads(proc.stdout)

        res_lin = audit_mbt_five_tier_stat_ledger(payload["linearLedger"])
        self.assertTrue(res_lin["mbt_ledger_ok"], res_lin)
        self.assertEqual(res_lin["rows_audited"], 3 * 2 * 4 * 3)
        self.assertEqual(res_lin["issues"], [])

        res_exp = audit_mbt_five_tier_stat_ledger(payload["expLedger"])
        self.assertTrue(res_exp["mbt_ledger_ok"], res_exp)
        self.assertEqual(res_exp["rows_audited"], 3)
        self.assertEqual(res_exp["issues"], [])

    @unittest.skipUnless(shutil.which("godot"), "godot binary not found on PATH")
    def test_godot_campaign_kit_derive_mbt_five_tier_stats_headless(self) -> None:
        godot_bin = shutil.which("godot")
        assert godot_bin is not None
        kit_src = GODOT_DIR / "hd2d_jrpg_campaign_kit.gd"
        kit_text = kit_src.read_text(encoding="utf-8")
        self.assertIn("LUDUS-HARNESS v8.", kit_text)
        self.assertIn("derive_mbt_five_tier_stats", kit_text)

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "mbt_godot"
            proj.mkdir(parents=True)
            (proj / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="MbtCheck"\n',
                encoding="utf-8",
            )
            shutil.copy2(kit_src, proj / "hd2d_jrpg_campaign_kit.gd")

            chk = subprocess.run(
                [godot_bin, "--headless", "--path", str(proj), "--check-only", "--script", "res://hd2d_jrpg_campaign_kit.gd"],
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
            )
            self.assertEqual(chk.returncode, 0, f"Godot --check-only failed:\n{chk.stdout}\n{chk.stderr}")

            smoke = proj / "smoke_mbt.gd"
            smoke.write_text(
                "extends SceneTree\n"
                'const CampaignKit = preload("res://hd2d_jrpg_campaign_kit.gd")\n'
                "var _done := false\n"
                "func _process(_delta: float) -> bool:\n"
                "\tif _done:\n"
                "\t\treturn true\n"
                "\t_done = true\n"
                '\tvar g := {"mbt_base_hp": 100.0, "mbt_base_dps": 20.0, "level_growth_rate": 0.10, "level_growth_mode": "linear"}\n'
                '\tvar r := {"hp": 1.6, "dps": 0.75}\n'
                '\tvar a := {"hp": 1.15, "dps": 0.9}\n'
                "\tvar st := CampaignKit.derive_mbt_five_tier_stats(g, r, a, 1.35, 5)\n"
                '\tassert(is_equal_approx(float(st["hp"]), 347.76))\n'
                '\tassert(is_equal_approx(float(st["dps"]), 25.52))\n'
                '\tvar g_exp := {"mbt_base_hp": 100.0, "mbt_base_dps": 20.0, "level_growth_rate": 0.10, "level_growth_mode": "exponential"}\n'
                '\tvar st_exp := CampaignKit.derive_mbt_five_tier_stats(g_exp, {"hp": 1.0, "dps": 1.0}, {}, 1.0, 3)\n'
                '\tassert(is_equal_approx(float(st_exp["hp"]), 121.0))\n'
                '\tassert(is_equal_approx(float(st_exp["dps"]), 24.2))\n'
                '\tprint("V819_GODOT_MBT_OK")\n'
                "\tquit(0)\n"
                "\treturn true\n",
                encoding="utf-8",
            )
            run = subprocess.run(
                [godot_bin, "--headless", "--path", str(proj), "--script", "res://smoke_mbt.gd"],
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
            )
            self.assertEqual(run.returncode, 0, f"Godot MBT smoke failed:\n{run.stdout}\n{run.stderr}")
            self.assertIn("V819_GODOT_MBT_OK", run.stdout)


class TestLudusV819GenericCampaignHoursAndKitDrift(unittest.TestCase):
    def test_generic_floor_extraction_and_no_hardcoded_37_in_combat_rules(self) -> None:
        combat_rules_path = VERIFIERS_DIR / "hd2d_rules" / "combat_and_commercial.py"
        combat_src = combat_rules_path.read_text(encoding="utf-8")
        self.assertNotIn("37", combat_src, "combat_and_commercial.py must not contain hardcoded 37 floor signature!")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            (gp / "scripts").mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")

            # Generic range(1, 25) inside a gauntlet/tower script -> 24 floors
            (gp / "scripts" / "gauntlet.gd").write_text(
                "extends Node\n"
                "var tower_floor := 1\n"
                "func build_gauntlet() -> Array:\n"
                "\tvar floors := []\n"
                "\tfor fl in range(1, 25):\n"
                "\t\tfloors.append(fl)\n"
                "\treturn floors\n",
                encoding="utf-8",
            )
            rep = gate.audit_hd2d_godot_project(root, enforce_long_form=False)
            self.assertEqual(rep["tower_floor_count"], 24)
            # 1 chapter * 0.65 + 24 floors * 0.11 = 3.29h
            self.assertAlmostEqual(rep["estimated_campaign_hours"], 3.29, places=2)

            # Explicit ENDGAME_FLOORS constant overrides generic range scan
            (gp / "scripts" / "gauntlet.gd").write_text(
                "extends Node\n"
                "const ENDGAME_FLOORS := 30\n"
                "func build_gauntlet() -> Array:\n"
                "\treturn range(1, 10)\n",
                encoding="utf-8",
            )
            rep_const = gate.audit_hd2d_godot_project(root, enforce_long_form=False)
            self.assertEqual(rep_const["tower_floor_count"], 30)

            # Distinct zone IDs + dialogue lines align with HD2DJRPGCampaignKit.estimate_campaign_hours
            zones_lit = ", ".join(f'"zone_region_{i}"' for i in range(1, 61))  # 60 zones -> 10.0h
            dlg_lines = "\n".join(f'\t{{"speaker": "NPC", "text": "Line {i}"}},' for i in range(600))  # 600 * 0.0038 = 2.28h
            (gp / "scripts" / "world_content.gd").write_text(
                "extends Node\n"
                f"const ZONES := [{zones_lit}]\n"
                f"const SCRIPT := [\n{dlg_lines}\n]\n",
                encoding="utf-8",
            )
            rep_zones = gate.audit_hd2d_godot_project(root, enforce_long_form=False)
            # kit_aligned_hours = 60*(10/60) + 30*(3.5/60) + 600*0.0038 = 10.0 + 1.75 + 2.28 = 14.03h
            self.assertGreaterEqual(rep_zones["estimated_campaign_hours"], 14.0)

    def test_runtime_kit_drift_triggers_warning_clears_on_sync_and_reports_track_d_telemetry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = root / "godot_project"
            gp.mkdir(parents=True)
            (gp / "project.godot").write_text("config_version=5\n", encoding="utf-8")

            # 1. Sync canonical Godot kits via unified CLI
            sync1 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(gp)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sync1.returncode, 0, sync1.stderr)

            rep_clean = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_clean["has_synced_ludus_kits"])
            self.assertEqual(rep_clean["drifted_ludus_kits"], [])
            self.assertFalse(any("HD2D_RUNTIME_KIT_DRIFT" in w for w in rep_clean["warnings"]))
            # Track-D book-fidelity telemetry booleans are True when canonical kits are synced
            self.assertTrue(rep_clean["has_stevens_audio_buses"])
            self.assertTrue(rep_clean["has_reduced_motion_camera"])
            self.assertTrue(rep_clean["has_gilland_erosion_vfx"])

            # 2. CRLF normalization: converting a canonical file to CRLF must NOT false-trigger drift
            cam_path = gp / "scripts" / "hd2d_camera_rig.gd"
            orig_bytes = cam_path.read_bytes()
            cam_path.write_bytes(orig_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            rep_crlf = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_crlf["has_synced_ludus_kits"])
            self.assertEqual(rep_crlf["drifted_ludus_kits"], [])

            # 3. Mutate vendored hd2d_camera_rig.gd -> warning emitted (NEVER hard issue!)
            cam_path.write_text(cam_path.read_text(encoding="utf-8") + "\n# local drift edit\n", encoding="utf-8")
            rep_drift = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(rep_drift["has_synced_ludus_kits"])
            self.assertEqual(rep_drift["drifted_ludus_kits"], ["scripts/hd2d_camera_rig.gd"])
            self.assertTrue(any("HD2D_RUNTIME_KIT_DRIFT" in w for w in rep_drift["warnings"]))
            self.assertFalse(any("HD2D_RUNTIME_KIT_DRIFT" in e for e in rep_drift["issues"]))

            # 4. Re-run `python3 -m ludus sync-godot-kits` -> drift clears cleanly
            sync2 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(gp)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sync2.returncode, 0, sync2.stderr)

            rep_resynced = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_resynced["has_synced_ludus_kits"])
            self.assertEqual(rep_resynced["drifted_ludus_kits"], [])
            self.assertFalse(any("HD2D_RUNTIME_KIT_DRIFT" in w for w in rep_resynced["warnings"]))


if __name__ == "__main__":
    unittest.main()

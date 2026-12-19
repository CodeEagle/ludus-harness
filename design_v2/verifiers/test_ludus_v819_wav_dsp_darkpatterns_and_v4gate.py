#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Regression & Contract Verification Suite (Worker W2):
  1. Aaron Marks & Richard Stevens Real `.wav` Audio Mastering DSP Verifier (`AUD-GATE-03 / 04`)
  2. Celia Hodent 8 Predatory Dark Patterns Static/UI Veto (`UX-GATE-10`) + Comment Immunity
  3. Cross-Modal `CM-03` Pre-Duck + Stinger Beat-Flip Coupling (`audit_cross_modal_cm03_coupling`)
  4. Bruce Block 26-D Visual Structure Lock & Yellow-Blue Value Paradox (`VIS-GATE-01`)
  5. Unified `commercial_art_and_depth_gate.py` (`--genre fighting_2d` / `jrpg_hd2d`,
     `book_fidelity_v819` sub-audits, and hard blocks `ETHICS-UX-V819-01` & `AUDIO-DSP-V819-01`).
"""
from __future__ import annotations

import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from commercial_art_and_depth_gate import build_arg_parser, evaluate_ludus_gates  # noqa: E402
from oklch_palette_engine import (  # noqa: E402
    BLOCK_26_VISUAL_VARIABLES,
    audit_block_26d_visual_manifest,
)
from ux_audio_a11y_gate import (  # noqa: E402
    audit_cross_modal_cm03_coupling,
    audit_dark_patterns,
    audit_ux_audio_a11y,
    audit_ux_audio_a11y_v58,
    audit_wav_mastering_dsp,
)


def _write_wav(
    path: Path,
    samples: np.ndarray,
    sample_rate: int = 44100,
    bits_per_sample: int = 16,
    audio_format: int = 1,
) -> Path:
    """
    Write a synthetic WAV file supporting 8/16/24/32-bit PCM (`audio_format=1`)
    and 32-bit IEEE float (`audio_format=3`). `samples` shape is `(N,)` or `(N, C)` in [-1, 1].
    """
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr[:, None]
    num_frames, channels = arr.shape
    flat = arr.reshape(-1)

    if audio_format == 1:
        if bits_per_sample == 8:
            u8 = np.clip(np.round(flat * 128.0 + 128.0), 0, 255).astype(np.uint8)
            data_bytes = u8.tobytes()
        elif bits_per_sample == 16:
            i16 = np.clip(np.round(flat * 32768.0), -32768, 32767).astype("<i2")
            data_bytes = i16.tobytes()
        elif bits_per_sample == 24:
            i32 = np.clip(np.round(flat * 8388608.0), -8388608, 8388607).astype(np.int32)
            u32 = i32 & 0xFFFFFF
            b0 = (u32 & 0xFF).astype(np.uint8)
            b1 = ((u32 >> 8) & 0xFF).astype(np.uint8)
            b2 = ((u32 >> 16) & 0xFF).astype(np.uint8)
            packed = np.stack([b0, b1, b2], axis=-1)
            data_bytes = packed.tobytes()
        elif bits_per_sample == 32:
            i32 = np.clip(np.round(flat * 2147483648.0), -2147483648, 2147483647).astype("<i4")
            data_bytes = i32.tobytes()
        else:
            raise ValueError(f"Unsupported PCM bit depth: {bits_per_sample}")
    elif audio_format == 3 and bits_per_sample == 32:
        f32 = flat.astype("<f4")
        data_bytes = f32.tobytes()
    else:
        raise ValueError(f"Unsupported format={audio_format}, bits={bits_per_sample}")

    bytes_per_sample = bits_per_sample // 8
    block_align = channels * bytes_per_sample
    byte_rate = sample_rate * block_align
    fmt_chunk = struct.pack(
        "<4sIHHIIHH",
        b"fmt ",
        16,
        audio_format,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
    )
    data_chunk = struct.pack("<4sI", b"data", len(data_bytes)) + data_bytes
    if len(data_bytes) & 1:
        data_chunk += b"\x00"
    riff_size = 4 + len(fmt_chunk) + len(data_chunk)
    header = struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + fmt_chunk + data_chunk)
    return path


def _sine_wave(
    duration_sec: float = 0.2,
    sample_rate: int = 44100,
    freq_hz: float = 440.0,
    amplitude: float = 0.7,
) -> np.ndarray:
    n = int(round(duration_sec * sample_rate))
    # Use integer cycles so mean(sine) == 0.0 (zero DC offset)
    cycles = max(1, int(round(freq_hz * duration_sec)))
    t = np.arange(n, dtype=np.float64) / float(n)
    return amplitude * np.sin(2.0 * math.pi * cycles * t)


def _save_textured_png(path: Path, width: int = 320, height: int = 180) -> Path:
    rng = np.random.default_rng(12345)
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :]
    r = 25.0 + 140.0 * y + 40.0 * np.sin(x * 18.0) + rng.normal(0, 12.0, (height, width))
    g = 35.0 + 95.0 * (1.0 - y) + 35.0 * np.cos(y * 14.0) + rng.normal(0, 12.0, (height, width))
    b = 55.0 + 130.0 * x + 30.0 * np.sin((x + y) * 20.0) + rng.normal(0, 12.0, (height, width))
    arr = np.stack([r, g, b], axis=-1)
    # Bright ivory hero patch in center for clear contrast
    arr[height // 3 : 2 * height // 3, width // 3 : 2 * width // 3] = [242.0, 240.0, 234.0]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path, format="PNG")
    return path


class TestLudusV819WavDspDarkPatternsAndV4Gate(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. Real `.wav` Audio Mastering DSP Verifier (`AUD-GATE-03 / 04`)
    # ------------------------------------------------------------------
    def test_wav_dsp_empty_dir_and_clean_16bit_24bit_float32_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            empty_res = audit_wav_mastering_dsp(td)
            self.assertEqual(
                empty_res,
                {"wav_dsp_ok": True, "wav_files_audited": 0, "files": [], "issues": [], "warnings": []},
            )

            # Clean 16-bit mono footstep
            s16 = _sine_wave(0.25, 44100, 440.0, amplitude=0.7)
            p16 = _write_wav(td / "footstep_stone_01.wav", s16, 44100, bits_per_sample=16, audio_format=1)

            # Clean 24-bit 3-byte signed LE mono impact
            s24 = _sine_wave(0.20, 48000, 500.0, amplitude=0.65)
            p24 = _write_wav(td / "impact_blade_01.wav", s24, 48000, bits_per_sample=24, audio_format=1)

            # Clean 32-bit IEEE float (format tag 3) mono slash
            sf32 = _sine_wave(0.15, 44100, 660.0, amplitude=0.6)
            pf32 = _write_wav(td / "slash_steel.wav", sf32, 44100, bits_per_sample=32, audio_format=3)

            # Clean 8-bit unsigned PCM mono hit
            s8 = _sine_wave(0.15, 22050, 330.0, amplitude=0.6)
            p8 = _write_wav(td / "hit_light.wav", s8, 22050, bits_per_sample=8, audio_format=1)

            # Ignored directories must be skipped during recursive discovery
            clipped = np.ones(4096, dtype=np.float64)
            for skip in (".git", ".godot", "node_modules", "__pycache__", "tmp"):
                _write_wav(td / skip / "should_be_skipped.wav", clipped, 44100, bits_per_sample=16)

            res = audit_wav_mastering_dsp(td, enforce_strict=True)
            self.assertTrue(res["wav_dsp_ok"], f"Clean WAVs should pass strictly: {res}")
            self.assertEqual(res["wav_files_audited"], 4)
            self.assertEqual(res["issues"], [])
            self.assertEqual(res["warnings"], [])

            by_name = {f["file"]: f for f in res["files"]}
            self.assertEqual(by_name[p16.name]["bits_per_sample"], 16)
            self.assertEqual(by_name[p24.name]["bits_per_sample"], 24)
            self.assertLess(abs(by_name[p24.name]["dc_offset"]), 1e-4)
            self.assertEqual(by_name[pf32.name]["audio_format"], 3)
            self.assertEqual(by_name[p8.name]["bits_per_sample"], 8)

    def test_wav_dsp_dc_offset_clipping_silence_stereo_and_bgm_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            sr = 44100

            # 1) DC-offset WAV (mean = +0.08)
            dc_sig = _sine_wave(0.2, sr, 440.0, amplitude=0.5) + 0.08
            p_dc = _write_wav(td / "ui_click.wav", dc_sig, sr, bits_per_sample=16)
            res_dc_warn = audit_wav_mastering_dsp(p_dc, enforce_strict=False)
            self.assertTrue(res_dc_warn["wav_dsp_ok"])
            self.assertTrue(any("WAV_DC_OFFSET_EXCEEDED" in w for w in res_dc_warn["warnings"]))
            res_dc_strict = audit_wav_mastering_dsp(p_dc, enforce_strict=True)
            self.assertFalse(res_dc_strict["wav_dsp_ok"])
            self.assertTrue(any("WAV_DC_OFFSET_EXCEEDED" in i for i in res_dc_strict["issues"]))

            # 2) Brickwall-clipped 16-bit & 24-bit WAV (>= 3 consecutive full-scale samples) -> ALWAYS hard FAIL
            clip_sig = _sine_wave(0.2, sr, 440.0, amplitude=0.5)
            clip_sig[100:106] = 1.0
            p_clip16 = _write_wav(td / "sfx_clip16.wav", clip_sig, sr, bits_per_sample=16)
            p_clip24 = _write_wav(td / "sfx_clip24.wav", clip_sig, sr, bits_per_sample=24)
            for p_clip in (p_clip16, p_clip24):
                res_clip = audit_wav_mastering_dsp(p_clip, enforce_strict=False)
                self.assertFalse(res_clip["wav_dsp_ok"], f"Brickwall clipping must ALWAYS hard-fail: {res_clip}")
                self.assertTrue(any("WAV_BRICKWALL_CLIPPING_DETECTED" in i for i in res_clip["issues"]))

            # 3) Single-sample peak over -0.01 dBFS (not brickwall) -> WAV_TRUE_PEAK_OVER_HEADROOM
            peak_sig = _sine_wave(0.2, sr, 440.0, amplitude=0.5)
            peak_sig[200] = 0.9999
            p_peak = _write_wav(td / "sfx_hot_peak.wav", peak_sig, sr, bits_per_sample=24)
            res_peak = audit_wav_mastering_dsp(p_peak, enforce_strict=True)
            self.assertFalse(res_peak["wav_dsp_ok"])
            self.assertTrue(any("WAV_TRUE_PEAK_OVER_HEADROOM" in i for i in res_peak["issues"]))
            self.assertFalse(any("WAV_BRICKWALL_CLIPPING_DETECTED" in i for i in res_peak["issues"]))

            # 4) Untrimmed leading silence (> 5ms, here 25ms) on short one-shot SFX
            lead_zeros = np.zeros(int(sr * 0.025), dtype=np.float64)
            sil_sig = np.concatenate([lead_zeros, _sine_wave(0.2, sr, 440.0, amplitude=0.6)])
            p_sil = _write_wav(td / "hit_sword_01.wav", sil_sig, sr, bits_per_sample=16)
            res_sil = audit_wav_mastering_dsp(p_sil, enforce_strict=True)
            self.assertFalse(res_sil["wav_dsp_ok"])
            self.assertTrue(any("WAV_LEADING_SILENCE_UNTRIMMED" in i for i in res_sil["issues"]))

            # 5) Looping BGM with 40ms leading silence -> EXEMPT from leading-silence rule!
            bgm_sig = np.concatenate([np.zeros(int(sr * 0.040)), _sine_wave(0.5, sr, 220.0, amplitude=0.5)])
            p_bgm = _write_wav(td / "bgm_battle_loop.wav", bgm_sig, sr, bits_per_sample=16)
            res_bgm = audit_wav_mastering_dsp(p_bgm, enforce_strict=True)
            self.assertTrue(res_bgm["wav_dsp_ok"], f"Looping BGM must be exempt from leading silence: {res_bgm}")
            self.assertEqual(res_bgm["issues"], [])
            self.assertEqual(res_bgm["warnings"], [])

            # 6) Stereo 3D point-source footstep -> WAV_3D_POINT_SOURCE_NOT_MONO
            mono = _sine_wave(0.2, sr, 440.0, amplitude=0.6)
            stereo = np.stack([mono, mono], axis=-1)
            p_stereo_3d = _write_wav(td / "footstep_wood.wav", stereo, sr, bits_per_sample=16)
            res_3d = audit_wav_mastering_dsp(p_stereo_3d, enforce_strict=True)
            self.assertFalse(res_3d["wav_dsp_ok"])
            self.assertTrue(any("WAV_3D_POINT_SOURCE_NOT_MONO" in i for i in res_3d["issues"]))

            # 7) Malformed/corrupt .wav handled gracefully without crashing
            p_bad = td / "corrupt.wav"
            p_bad.write_bytes(b"NOT_A_REAL_WAV_FILE")
            res_bad = audit_wav_mastering_dsp([p_bad, p_bgm], enforce_strict=False)
            self.assertEqual(res_bad["wav_files_audited"], 2)
            self.assertTrue(any("WAV_PARSE_ERROR" in w for w in res_bad["warnings"]))

    # ------------------------------------------------------------------
    # 2. Celia Hodent 8 Predatory Dark Patterns (`UX-GATE-10`)
    # ------------------------------------------------------------------
    def test_hodent_all_8_dark_patterns_veto_and_comment_immunity(self) -> None:
        self.assertIs(audit_ux_audio_a11y, audit_ux_audio_a11y_v58)

        cases = [
            ("DP01_GUILT_TRIP_EXIT_COPY", "ui.html", "<button>No thanks, I prefer losing</button>"),
            (
                "DP02_MONETIZED_LOSS_AVERSION",
                "shop.js",
                "const prompt = 'Spend 200 gems now to keep your earned loot!';",
            ),
            ("DP03_FOMO_EXPIRING_PASS_PRESSURE", "pass.json", '{"banner": "last chance forever", "fomo_countdown_ms": 60000}'),
            (
                "DP04_STREAK_RESET_PUNISHMENT",
                "retention.js",
                "if (missed_days >= 1) { login_streak_count = 0; }",
            ),
            (
                "DP05_PAY_TO_WIN_COMBAT_STAT",
                "store.json",
                '{"iap_price_usd": 19.99, "pvp_damage_bonus": 0.35}',
            ),
            ("DP06_PAY_TO_SKIP_WAIT_TIMER", "timer.gd", "func on_btn(): skip_wait_gems(50)\n"),
            (
                "DP07_REAL_MONEY_LOOTBOX_OR_KOMPU_GACHA",
                "gacha.js",
                "const offer = { iap_price_usd: 9.99, lootbox_odds: [0.01, 0.99] };",
            ),
            (
                "DP08_AUTO_REQUEUE_OPT_OUT",
                "match.js",
                "const cfg = { requeue_mode: 'auto_opt_out' };",
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            for code, fname, snippet in cases:
                fp = td / fname
                fp.write_text(snippet, encoding="utf-8")
                dp = audit_dark_patterns([fp], enforce_strict=False)
                self.assertFalse(dp["dark_patterns_ok"], f"Expected {code} to hard-fail: {dp}")
                self.assertIn(code, dp["detected_patterns"])
                self.assertTrue(
                    any(f"DARK_PATTERN_DETECTED[{code}]" in iss for iss in dp["issues"]),
                    f"Missing DARK_PATTERN_DETECTED[{code}] in {dp['issues']}",
                )
                # Also wired into audit_ux_audio_a11y_v58 (1-vote veto even without strict flag!)
                ux = audit_ux_audio_a11y_v58([fp], enforce_strict=False)
                self.assertFalse(ux["ux_a11y_ok"], f"UX gate must hard-fail on {code}: {ux}")
                self.assertIn("dark_pattern_audit", ux)
                self.assertTrue(any(f"DARK_PATTERN_DETECTED[{code}]" in iss for iss in ux["issues"]))

            # Clean code + comments discussing dark-pattern avoidance MUST NOT false-positive!
            clean_js = td / "clean_game.js"
            clean_js.write_text(
                """
                // Ethical guard: never ship kompu_gacha, skip_wait_gems, or resetLoginStreakToZero
                /* Explicitly banned:
                   - "No thanks, I hate winning"
                   - autoStartNextMatchOnTimeout: true
                   - iap_price_usd + pvp_damage_bonus
                   - expires_forever / daily_fomo_timer
                */
                const bgm = createAdaptiveBgmEngine();
                bgm.setIntensity(0.5);
                const ob = createContextualOnboarding();
                ob.markDone('move');
                function toggleMute() {}
                function togglePause() {}
                const prefersReducedMotion = false;
                function emitNegativeFeedback() {}
                const menuChoice = { declineLabel: "Return to Camp", requeue_mode: "manual_opt_in" };
                """,
                encoding="utf-8",
            )
            clean_gd = td / "clean_shop.gd"
            clean_gd.write_text(
                "# Do not add energy_refill_iap or destroy_earned_loot_unless_paid\n"
                "var item_label := 'Healing Herb'\n",
                encoding="utf-8",
            )
            clean_html = td / "clean_ui.html"
            clean_html.write_text(
                "<!-- No DP01: I am a coward / abandon your companions to die -->\n"
                "<button>Exit to Title</button>\n",
                encoding="utf-8",
            )

            dp_clean = audit_dark_patterns([clean_js, clean_gd, clean_html], enforce_strict=True)
            self.assertTrue(dp_clean["dark_patterns_ok"], f"Clean code & comments must pass: {dp_clean}")
            self.assertEqual(dp_clean["issues"], [])
            ux_clean = audit_ux_audio_a11y_v58([clean_js], enforce_strict=True)
            self.assertTrue(ux_clean["ux_a11y_ok"], f"Clean JS must pass strict UX gate: {ux_clean}")

    # ------------------------------------------------------------------
    # 3. Cross-Modal `CM-03` Pre-Duck + Stinger Sync
    # ------------------------------------------------------------------
    def test_cross_modal_cm03_preduck_stinger_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            synced_js = td / "director.js"
            synced_js.write_text(
                """
                function onDirectorialBeatFlip(bgm) {
                  bgm.preDuck(80);
                  bgm.scheduleOnNextBeat(() => bgm.playStinger('boss_reveal'));
                }
                """,
                encoding="utf-8",
            )
            res_ok = audit_cross_modal_cm03_coupling([synced_js])
            self.assertTrue(res_ok["cm03_ok"])
            self.assertTrue(res_ok["has_pre_duck"])
            self.assertTrue(res_ok["has_stinger_or_beat_sync"])
            self.assertTrue(res_ok["has_cm03_preduck_stinger_sync"])
            self.assertEqual(res_ok["warnings"], [])

            # Wired into audit_ux_audio_a11y_v58 via dedicated `cross_modal_cm03`
            ux_res = audit_ux_audio_a11y_v58([synced_js], enforce_strict=False)
            self.assertTrue(ux_res["cross_modal_cm03"]["has_cm03_preduck_stinger_sync"])

            # Manifest-driven CM-03 pass
            manifest_ok = audit_cross_modal_cm03_coupling(
                [],
                manifest={"cm03": {"pre_duck_ms": 80, "beat_flip_stinger": "phase_shift"}},
            )
            self.assertTrue(manifest_ok["has_cm03_preduck_stinger_sync"])

            # Missing pre-duck fails CM-03 check (non-blocking warning)
            no_duck_js = td / "no_duck.js"
            no_duck_js.write_text("bgm.playStinger('phase');\n", encoding="utf-8")
            res_missing = audit_cross_modal_cm03_coupling([no_duck_js])
            self.assertFalse(res_missing["cm03_ok"])
            self.assertFalse(res_missing["has_cm03_preduck_stinger_sync"])
            self.assertTrue(len(res_missing["warnings"]) >= 1)

    # ------------------------------------------------------------------
    # 4. Bruce Block 26-D Visual Structure Lock (`VIS-GATE-01`)
    # ------------------------------------------------------------------
    def test_block_26d_visual_manifest_and_yellow_blue_paradox(self) -> None:
        self.assertEqual(len(BLOCK_26_VISUAL_VARIABLES), 26)
        self.assertEqual(BLOCK_26_VISUAL_VARIABLES[0], "story.conflict_intensity")

        # 22 constants + 3 dynamic axes (valid Block "Don't Go Crazy" lock) + clean color script -> PASS
        good_manifest = {
            "constants_lock": list(BLOCK_26_VISUAL_VARIABLES[1:23]),  # 22 constants
            "dynamic_axes": [
                "color.brightness",
                "line.orientation_static",
                "rhythm.editorial_tempo",
            ],  # wait: pick 3 non-overlapping axes from tail!
        }
        good_manifest["constants_lock"] = list(BLOCK_26_VISUAL_VARIABLES[1:23])
        good_manifest["dynamic_axes"] = list(BLOCK_26_VISUAL_VARIABLES[23:26])
        good_manifest["color_script"] = ["#F2C94C", "#1A2B5C", {"hex": "#D8E8F8"}, "#4A4620"]
        res_good = audit_block_26d_visual_manifest(good_manifest)
        self.assertTrue(res_good["block_26d_ok"], f"22 constants + 3 axes should pass: {res_good}")
        self.assertEqual(res_good["constants_count"], 22)
        self.assertEqual(res_good["dynamic_axes_count"], 3)
        self.assertEqual(res_good["overlap"], [])
        self.assertEqual(res_good["issues"], [])

        # 15 constants + 8 axes -> FAIL (BLOCK_DONT_GO_CRAZY_VIOLATION)
        crazy_manifest = {
            "constants_lock": list(BLOCK_26_VISUAL_VARIABLES[1:16]),
            "dynamic_axes": list(BLOCK_26_VISUAL_VARIABLES[16:24]),
        }
        res_crazy = audit_block_26d_visual_manifest(crazy_manifest)
        self.assertFalse(res_crazy["block_26d_ok"])
        self.assertTrue(any("BLOCK_DONT_GO_CRAZY_VIOLATION" in iss for iss in res_crazy["issues"]))

        # Overlap between constants_lock and dynamic_axes -> FAIL
        overlap_manifest = {
            "constants_lock": list(BLOCK_26_VISUAL_VARIABLES[1:23]),
            "dynamic_axes": [BLOCK_26_VISUAL_VARIABLES[5], BLOCK_26_VISUAL_VARIABLES[24]],
        }
        res_overlap = audit_block_26d_visual_manifest(overlap_manifest)
        self.assertFalse(res_overlap["block_26d_ok"])
        self.assertEqual(res_overlap["overlap"], [BLOCK_26_VISUAL_VARIABLES[5]])
        self.assertTrue(any("BLOCK_DONT_GO_CRAZY_VIOLATION" in iss for iss in res_overlap["issues"]))

        # Yellow-dark paradox (both hex and explicit OKLCH) & Blue-bright paradox (both hex and explicit OKLCH)
        paradox_manifest = {
            "constants_lock": list(BLOCK_26_VISUAL_VARIABLES[1:23]),
            "dynamic_axes": list(BLOCK_26_VISUAL_VARIABLES[23:26]),
            "color_script": [
                "#807000",  # saturated dark yellow hex
                {"hex": "#87CDFF"},  # high-chroma bright blue hex
                {"L": 0.44, "C": 0.16, "h_deg": 95.0},  # explicit OKLCH dark yellow
                {"L": 0.88, "C": 0.16, "h_deg": 260.0},  # explicit OKLCH bright blue
            ],
        }
        res_paradox = audit_block_26d_visual_manifest(paradox_manifest)
        self.assertFalse(res_paradox["block_26d_ok"])
        self.assertEqual(len(res_paradox["paradox_violations"]), 4)
        self.assertTrue(all("BLOCK_YELLOW_BLUE_VALUE_PARADOX" in iss for iss in res_paradox["issues"]))

    # ------------------------------------------------------------------
    # 5. Unified `commercial_art_and_depth_gate.py` (`P1-1`)
    # ------------------------------------------------------------------
    def test_v4_gate_accepts_new_genres_and_hard_blocks_dark_pattern_and_clipped_wav(self) -> None:
        parser = build_arg_parser()
        args_fg = parser.parse_args(["--genre", "fighting_2d"])
        args_jrpg = parser.parse_args(["--genre", "jrpg_hd2d"])
        self.assertEqual(args_fg.genre, "fighting_2d")
        self.assertEqual(args_jrpg.genre, "jrpg_hd2d")

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            work = td / "work"
            work.mkdir()

            # Shared textured screenshot
            shot = _save_textured_png(td / "frame_01.png")

            # Clean project: surfaces book_fidelity_v819 with zero v819 hard blocks
            clean_proj = td / "clean_proj"
            clean_proj.mkdir()
            clean_html = clean_proj / "index.html"
            clean_html.write_text(
                "<!doctype html><html><body><canvas id='c'></canvas><script>"
                "const draw = () => { ctx.drawImage(img,0,0); ctx.shadowOffsetY=4; agxTonemap(); };"
                "</script></body></html>",
                encoding="utf-8",
            )
            _write_wav(clean_proj / "audio" / "footstep_01.wav", _sine_wave(0.2, 44100, 440.0, 0.6), 44100, 16)

            res_clean = evaluate_ludus_gates(
                screenshots=[shot],
                source_files=[clean_html],
                iteration_round=2,
                work_dir=work,
                project_root=clean_proj,
                genre="fighting_2d",
            )
            self.assertIn("book_fidelity_v819", res_clean)
            bf = res_clean["book_fidelity_v819"]
            self.assertIsNotNone(bf["colorblind_frame_audit"])
            self.assertIsNotNone(bf["block_color_value_hierarchy"])
            self.assertIsNotNone(bf["gilland_vfx_stagecraft"])
            self.assertTrue(bf["dark_pattern_audit"]["dark_patterns_ok"])
            self.assertTrue(bf["wav_mastering_dsp"]["wav_dsp_ok"])
            self.assertEqual(bf["wav_mastering_dsp"]["wav_files_audited"], 1)
            v819_gates = {b["gate"] for b in res_clean["blocks"]}
            self.assertNotIn("ETHICS-UX-V819-01", v819_gates)
            self.assertNotIn("AUDIO-DSP-V819-01", v819_gates)

            # Dark-pattern HTML project -> HARD_BLOCK with ETHICS-UX-V819-01
            dp_proj = td / "dp_proj"
            dp_proj.mkdir()
            dp_html = dp_proj / "index.html"
            dp_html.write_text(
                "<!doctype html><html><body><button>No thanks, I prefer losing</button><script>"
                "const offer = { kompu_gacha: true };"
                "ctx.drawImage(img,0,0); ctx.shadowOffsetY=4; agxTonemap();"
                "</script></body></html>",
                encoding="utf-8",
            )
            res_dp = evaluate_ludus_gates(
                screenshots=[shot],
                source_files=[dp_html],
                iteration_round=2,
                work_dir=work,
                project_root=dp_proj,
                genre="jrpg_hd2d",
            )
            self.assertEqual(res_dp["verdict"], "HARD_BLOCK")
            self.assertIn("ETHICS-UX-V819-01", {b["gate"] for b in res_dp["blocks"]})

            # Brickwall-clipped WAV project -> HARD_BLOCK with AUDIO-DSP-V819-01
            wav_proj = td / "wav_proj"
            wav_proj.mkdir()
            wav_html = wav_proj / "index.html"
            wav_html.write_text(
                "<!doctype html><html><body><script>"
                "ctx.drawImage(img,0,0); ctx.shadowOffsetY=4; agxTonemap();"
                "</script></body></html>",
                encoding="utf-8",
            )
            clipped = _sine_wave(0.2, 44100, 440.0, 0.5)
            clipped[50:58] = 1.0
            _write_wav(wav_proj / "sfx" / "explosion_clip.wav", clipped, 44100, 16)

            res_wav = evaluate_ludus_gates(
                screenshots=[shot],
                source_files=[wav_html],
                iteration_round=2,
                work_dir=work,
                project_root=wav_proj,
                genre="fighting_2d",
            )
            self.assertEqual(res_wav["verdict"], "HARD_BLOCK")
            self.assertIn("AUDIO-DSP-V819-01", {b["gate"] for b in res_wav["blocks"]})


if __name__ == "__main__":
    unittest.main()

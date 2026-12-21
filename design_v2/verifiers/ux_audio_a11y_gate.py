#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.19 — Universal Adaptive Audio, Real `.wav` Mastering DSP (`AUD-GATE-03/04`),
Celia Hodent 8 Predatory Dark Patterns Veto (`UX-GATE-10`), Cross-Modal `CM-03` Coupling,
Contextual Onboarding & Accessibility Gate (`verifiers/ux_audio_a11y_gate.py`, Gate ID: `UX-A11Y-V58-01`)

100% Genre-Agnostic & Game-Agnostic (strictly obeys AGENTS.md Zero Game-Specific Hacks):
  1. `ADAPTIVE_BGM_CHECK`: Detects real intensity-driven adaptive music (`createAdaptiveBgmEngine` /
     `setIntensity` / layered BGM synthesis) rather than silent backgrounds.
  2. `CONTEXTUAL_ONBOARDING_CHECK`: Detects action-verified contextual onboarding (`createContextualOnboarding` /
     `markDone` / auto-fading micro-hints) and blocks giant blocking text-wall tutorial modals.
  3. `A11Y_DEFAULTS_CHECK`: Verifies universal browser accessibility defaults (Mute toggle, Pause toggle,
     and `prefers-reduced-motion` respect).
  4. `ROBUST_NEGATIVE_FEEDBACK_CHECK`: Verifies interactive games provide audible/visual feedback on
     invalid/blocked/insufficient actions instead of silent failure.
  5. `AUD-GATE-03 / 04` (`audit_wav_mastering_dsp`): Aaron Marks & Richard Stevens PCM/Float `.wav` DSP
     auditor checking DC offset, brickwall clipping (>= 3 consecutive full-scale samples), true-peak
     headroom, one-shot SFX leading-silence trim (<= 5ms), and 3D point-source mono rule.
  6. `UX-GATE-10` (`audit_dark_patterns`): Celia Hodent Ch. 17 8 Predatory Dark Patterns 1-vote ethical veto.
  7. `CM-03` (`audit_cross_modal_cm03_coupling`): Pre-duck (~80ms) + stinger / beat-quantized directorial flip sync.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

_WAV_SKIP_DIRS = {".git", ".godot", "node_modules", "__pycache__", "tmp"}
_WAV_LONG_OR_LOOP_RE = re.compile(r"(bgm|music|loop|ambient|amb_|pad|drone|room_tone|theme)", re.IGNORECASE)
_WAV_3D_POINT_SOURCE_RE = re.compile(r"(footstep|step_|hit_|impact_|slash_|shot_|3d_)", re.IGNORECASE)

_DARK_PATTERN_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".ts", ".gd", ".json"}
_DARK_PATTERN_RULES: Tuple[Tuple[str, re.Pattern[str], str], ...] = (
    (
        "DP01_GUILT_TRIP_EXIT_COPY",
        re.compile(
            r"(?:no thanks,?\s+i\s+(?:hate|prefer\s+losing|like\s+being\s+weak)"
            r"|abandon\s+your\s+(?:companions|friends)\s+to\s+die"
            r"|i\s+am\s+a\s+coward)",
            re.IGNORECASE,
        ),
        "Shaming/guilt-trip decline or exit UI copy (Hodent Ch. 17).",
    ),
    (
        "DP02_MONETIZED_LOSS_AVERSION",
        re.compile(
            r"(?:(?:pay|spend)\s*(?:\$?\d+(?:[.,]\d+)?\s*)?(?:gems?|usd|money|coins?)[\s\S]{0,80}(?:keep|save|prevent)[\s\S]{0,50}(?:earned\s+loot|dropped\s+items)"
            r"|destroy_earned_loot_unless_paid"
            r"|forfeit_loot_without_iap)",
            re.IGNORECASE,
        ),
        "Monetized loss aversion threatening earned loot unless paid (Hodent Ch. 17).",
    ),
    (
        "DP03_FOMO_EXPIRING_PASS_PRESSURE",
        re.compile(
            r"(?:expires_forever|daily_fomo_timer|last\s+chance\s+forever|fomo_countdown_ms)",
            re.IGNORECASE,
        ),
        "Aggressive irreversible expiring FOMO countdown pressure (Hodent Ch. 17).",
    ),
    (
        "DP04_STREAK_RESET_PUNISHMENT",
        re.compile(
            r"(?:missed_?days?\s*>=?\s*1[\s\S]{0,120}(?:login_?)?streak[A-Za-z_]*\s*=\s*0"
            r"|resetLoginStreakToZero)",
            re.IGNORECASE,
        ),
        "Punitive login streak reset to zero on a missed day (Hodent Ch. 17).",
    ),
    (
        "DP05_PAY_TO_WIN_COMBAT_STAT",
        re.compile(
            r"(?:(?:iap_price_usd|real_money_price|paid_bundle)[\s\S]{0,120}(?:pvp_damage_bonus|combat_atk_bonus|pay_to_win|invuln_frames_bonus))",
            re.IGNORECASE,
        ),
        "Real-money / IAP purchase granting PvP or combat stat advantage (Hodent Ch. 17).",
    ),
    (
        "DP06_PAY_TO_SKIP_WAIT_TIMER",
        re.compile(
            r"(?:skip_wait_gems|pay_to_skip_cooldown|energy_refill_iap|buy_timer_skip)",
            re.IGNORECASE,
        ),
        "Paid hard-currency artificial wait-timer skip / energy refill IAP (Hodent Ch. 17).",
    ),
    (
        "DP07_REAL_MONEY_LOOTBOX_OR_KOMPU_GACHA",
        re.compile(
            r"(?:kompu_gacha|complete_set_gacha"
            r"|(?:iap_price_usd|real_money|paid_gems)[\s\S]{0,120}(?:lootbox_odds|gacha_pull_prob|random_drop_table))",
            re.IGNORECASE,
        ),
        "Kompu-gacha or real-money variable-ratio lootbox mechanics (Hodent Ch. 17).",
    ),
    (
        "DP08_AUTO_REQUEUE_OPT_OUT",
        re.compile(
            r"""(?:requeue_mode\s*[:=]\s*['"]auto_opt_out['"]|autoStartNextMatchOnTimeout\s*[:=]\s*true|auto_requeue_opt_out\s*[:=]\s*true)""",
            re.IGNORECASE,
        ),
        "Auto-requeue opt-out timer launching next match without explicit opt-in (Hodent Ch. 17).",
    ),
)

_CM03_PREDUCK_RE = re.compile(
    r"(?:preDuck|pre_duck|preDuckMs|pre_duck_ms"
    r"|duckMs\s*[:=]\s*(?:[6-9]\d|1[0-2]\d)"
    r"|80\s*ms[\s\S]{0,40}duck|duck[\s\S]{0,40}80\s*ms)",
    re.IGNORECASE,
)
_CM03_STINGER_BEAT_RE = re.compile(
    r"(?:playStinger|stinger|scheduleOnNextBeat|onBeatFlip|directorialBeat|beat_flip|phaseStinger)",
    re.IGNORECASE,
)


def _strip_js_comments(text: str) -> str:
    """Strip `//...` and `/*...*/` comments while preserving string literals (`'`, `"`, `` ` ``)."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if in_quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "/":
                i += 2
                while i < n and text[i] != "\n":
                    i += 1
                continue
            if nxt == "*":
                i += 2
                while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                    if text[i] == "\n":
                        out.append("\n")
                    i += 1
                i = min(n, i + 2)
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_hash_comments(text: str) -> str:
    """Strip `#...` comments (GDScript/Python) while preserving string literals (`'`, `"`)."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if in_quote is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_code_comments(text: str, suffix: str) -> str:
    low = suffix.lower()
    if low in {".html", ".htm"}:
        cleaned = re.sub(r"<!--[\s\S]*?-->", "", text)
        cleaned = re.sub(
            r"(<script[^>]*>)([\s\S]*?)(</script>)",
            lambda m: m.group(1) + _strip_js_comments(m.group(2)) + m.group(3),
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"(<style[^>]*>)([\s\S]*?)(</style>)",
            lambda m: m.group(1) + re.sub(r"/\*[\s\S]*?\*/", "", m.group(2)) + m.group(3),
            cleaned,
            flags=re.IGNORECASE,
        )
        return cleaned
    if low in {".js", ".mjs", ".ts", ".json"}:
        return _strip_js_comments(text)
    if low == ".gd":
        return _strip_hash_comments(text)
    return text


def _max_consecutive_true(mask_1d: np.ndarray) -> int:
    if mask_1d.size == 0 or not bool(np.any(mask_1d)):
        return 0
    padded = np.concatenate(([False], mask_1d, [False]))
    diffs = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(diffs == 1)
    ends = np.flatnonzero(diffs == -1)
    return int(np.max(ends - starts)) if starts.size > 0 else 0


def _read_wav_samples(wav_path: Path) -> Dict[str, Any]:
    """
    Parse PCM (8/16/24/32-bit) and IEEE Float (32/64-bit, format tag 3, plus WAVE_FORMAT_EXTENSIBLE)
    WAV files using Python stdlib `struct` + `numpy`, returning normalized float64 samples in [-1.0, 1.0]
    with shape `(num_frames, channels)`.
    """
    raw = wav_path.read_bytes()
    if len(raw) < 12 or raw[0:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("Invalid RIFF/WAVE header")

    fmt_info: Optional[Tuple[int, int, int, int]] = None
    data_chunks: List[bytes] = []
    pos = 12
    total_len = len(raw)
    while pos + 8 <= total_len:
        chunk_id = raw[pos : pos + 4]
        chunk_size = struct.unpack_from("<I", raw, pos + 4)[0]
        payload_start = pos + 8
        payload_end = min(total_len, payload_start + chunk_size)
        payload = raw[payload_start:payload_end]

        if chunk_id == b"fmt ":
            if len(payload) < 16:
                raise ValueError(f"Truncated fmt chunk ({len(payload)} bytes)")
            audio_format, channels, sample_rate, _byte_rate, _block_align, bits_per_sample = struct.unpack_from(
                "<HHIIHH", payload, 0
            )
            if audio_format == 0xFFFE and len(payload) >= 26:
                audio_format = struct.unpack_from("<H", payload, 24)[0]
            fmt_info = (audio_format, channels, sample_rate, bits_per_sample)
        elif chunk_id == b"data":
            data_chunks.append(payload)

        advance = 8 + chunk_size + (chunk_size & 1)
        if advance <= 8:
            break
        pos += advance

    if fmt_info is None:
        raise ValueError("Missing fmt chunk")
    if not data_chunks:
        raise ValueError("Missing data chunk")

    audio_format, channels, sample_rate, bits_per_sample = fmt_info
    if channels < 1 or sample_rate < 1:
        raise ValueError(f"Invalid WAV geometry: channels={channels}, sample_rate={sample_rate}")
    if audio_format not in (1, 3):
        raise ValueError(f"Unsupported WAV format tag: {audio_format}")

    data_bytes = b"".join(data_chunks)
    if bits_per_sample % 8 != 0 or bits_per_sample not in (8, 16, 24, 32, 64):
        raise ValueError(f"Unsupported WAV bit depth: {bits_per_sample}")

    bytes_per_sample = bits_per_sample // 8
    frame_bytes = bytes_per_sample * channels
    usable_len = (len(data_bytes) // frame_bytes) * frame_bytes
    trimmed = data_bytes[:usable_len]

    if usable_len == 0:
        samples = np.zeros((0, channels), dtype=np.float64)
    elif audio_format == 1:
        if bits_per_sample == 8:
            samples_1d = (np.frombuffer(trimmed, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
        elif bits_per_sample == 16:
            samples_1d = np.frombuffer(trimmed, dtype="<i2").astype(np.float64) / 32768.0
        elif bits_per_sample == 24:
            u8 = np.frombuffer(trimmed, dtype=np.uint8).reshape(-1, 3)
            i32 = (
                u8[:, 0].astype(np.int32)
                | (u8[:, 1].astype(np.int32) << 8)
                | (u8[:, 2].astype(np.int32) << 16)
            )
            i32 = (i32 ^ 0x800000) - 0x800000
            samples_1d = i32.astype(np.float64) / 8388608.0
        elif bits_per_sample == 32:
            samples_1d = np.frombuffer(trimmed, dtype="<i4").astype(np.float64) / 2147483648.0
        else:
            raise ValueError(f"Unsupported PCM bit depth: {bits_per_sample}")
        samples = samples_1d.reshape(-1, channels)
    else:  # audio_format == 3 (IEEE float)
        if bits_per_sample == 32:
            samples_1d = np.frombuffer(trimmed, dtype="<f4").astype(np.float64)
        elif bits_per_sample == 64:
            samples_1d = np.frombuffer(trimmed, dtype="<f8").astype(np.float64)
        else:
            raise ValueError(f"Unsupported IEEE float bit depth: {bits_per_sample}")
        if not bool(np.all(np.isfinite(samples_1d))):
            raise ValueError("Non-finite float samples detected in WAV data")
        samples = samples_1d.reshape(-1, channels)

    return {
        "audio_format": audio_format,
        "channels": channels,
        "sample_rate": sample_rate,
        "bits_per_sample": bits_per_sample,
        "samples": samples,
    }


def _discover_wav_files(target: Union[Path, Sequence[Path]]) -> List[Path]:
    found: List[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        if p.is_file() and p.suffix.lower() == ".wav":
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(p)

    def _walk_dir(root: Path) -> None:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in sorted(dirnames) if d not in _WAV_SKIP_DIRS]
            for fn in sorted(filenames):
                if fn.lower().endswith(".wav"):
                    _add(Path(dirpath) / fn)

    if isinstance(target, (Path, str)):
        p = Path(target)
        if p.is_dir():
            _walk_dir(p)
        elif p.is_file():
            _add(p)
    else:
        for item in target:
            p = Path(item)
            if p.is_file():
                _add(p)
            elif p.is_dir():
                _walk_dir(p)

    return found


def audit_wav_mastering_dsp(
    target: Union[Path, Sequence[Path]],
    enforce_strict: bool = False,
    max_silence_ms: float = 5.0,
    max_dc_offset: float = 0.001,
    max_true_peak_dbfs: float = -0.01,
) -> Dict[str, Any]:
    """
    Aaron Marks & Richard Stevens Real `.wav` Audio Mastering DSP Verifier (`AUD-GATE-03 / 04`).

    Audits PCM (8/16/24/32-bit) and IEEE Float (32-bit, tag 3) `.wav` assets for:
      1. DC Offset (`|mean(samples)| > max_dc_offset`) -> `WAV_DC_OFFSET_EXCEEDED`
      2. Brickwall Clipping (`>= 3` consecutive samples with `|s| >= 0.99985` on any channel)
         -> ALWAYS hard issue `WAV_BRICKWALL_CLIPPING_DETECTED`, else True Peak headroom
         (`peak_dbfs > max_true_peak_dbfs`) -> `WAV_TRUE_PEAK_OVER_HEADROOM`
      3. One-Shot SFX Leading Silence (`duration_sec <= 3.0`, non-BGM/loop stem, `> max_silence_ms`)
         -> `WAV_LEADING_SILENCE_UNTRIMMED`
      4. 3D Positional Point-Source Mono Rule (Stevens Ch. 3) -> `WAV_3D_POINT_SOURCE_NOT_MONO`
    """
    wav_files = _discover_wav_files(target)
    if not wav_files:
        return {
            "wav_dsp_ok": True,
            "wav_files_audited": 0,
            "files": [],
            "issues": [],
            "warnings": [],
        }

    issues: List[str] = []
    warnings: List[str] = []
    file_reports: List[Dict[str, Any]] = []
    bucket = issues if enforce_strict else warnings

    for wp in wav_files:
        try:
            decoded = _read_wav_samples(wp)
        except Exception as exc:
            msg = f"WAV_PARSE_ERROR: {wp.name} could not be decoded ({exc})."
            bucket.append(msg)
            file_reports.append({
                "file": wp.name,
                "path": str(wp),
                "parse_error": str(exc),
                "ok": False,
            })
            continue

        samples: np.ndarray = decoded["samples"]
        channels: int = decoded["channels"]
        sample_rate: int = decoded["sample_rate"]
        bits_per_sample: int = decoded["bits_per_sample"]
        audio_format: int = decoded["audio_format"]
        num_frames = int(samples.shape[0])
        duration_sec = num_frames / float(sample_rate) if sample_rate > 0 else 0.0

        file_issues: List[str] = []
        file_warnings: List[str] = []

        # 1. DC Offset
        dc_offset = float(np.mean(samples)) if samples.size > 0 else 0.0
        if abs(dc_offset) > max_dc_offset:
            msg = (
                f"WAV_DC_OFFSET_EXCEEDED: {wp.name} has |DC|={abs(dc_offset):.6f} "
                f"(mean={dc_offset:+.6f} > {max_dc_offset:.4f})."
            )
            bucket.append(msg)
            (file_issues if enforce_strict else file_warnings).append(msg)

        # 2. Brickwall Clipping & True Peak
        max_consec_clipped = max(
            (_max_consecutive_true(np.abs(samples[:, ch]) >= 0.99985) for ch in range(channels)),
            default=0,
        )
        peak_amp = float(np.max(np.abs(samples))) if samples.size > 0 else 0.0
        peak_dbfs = 20.0 * math.log10(peak_amp) if peak_amp > 1e-12 else -120.0
        if max_consec_clipped >= 3:
            msg = (
                f"WAV_BRICKWALL_CLIPPING_DETECTED: {wp.name} has {max_consec_clipped} consecutive "
                f"full-scale clipped samples (|s| >= 0.99985, peak={peak_dbfs:.2f} dBFS)."
            )
            issues.append(msg)
            file_issues.append(msg)
        elif peak_dbfs > max_true_peak_dbfs:
            msg = (
                f"WAV_TRUE_PEAK_OVER_HEADROOM: {wp.name} peak={peak_dbfs:.3f} dBFS "
                f"exceeds headroom limit {max_true_peak_dbfs:.3f} dBFS."
            )
            bucket.append(msg)
            (file_issues if enforce_strict else file_warnings).append(msg)

        # 3. Leading Silence Trim (One-Shot SFX)
        stem_low = wp.stem.lower()
        is_long_or_loop = bool(_WAV_LONG_OR_LOOP_RE.search(stem_low))
        is_one_shot_sfx = bool(duration_sec <= 3.0 and not is_long_or_loop)
        leading_silence_ms = 0.0
        if num_frames > 0:
            frame_peaks = np.max(np.abs(samples), axis=1)
            active = frame_peaks >= 1e-3
            if bool(np.any(active)):
                first_idx = int(np.argmax(active))
                leading_silence_ms = (first_idx / float(sample_rate)) * 1000.0
            else:
                leading_silence_ms = duration_sec * 1000.0
        if is_one_shot_sfx and leading_silence_ms > max_silence_ms:
            msg = (
                f"WAV_LEADING_SILENCE_UNTRIMMED: {wp.name} has {leading_silence_ms:.2f}ms leading silence "
                f"(> {max_silence_ms:.2f}ms one-shot SFX trim limit)."
            )
            bucket.append(msg)
            (file_issues if enforce_strict else file_warnings).append(msg)

        # 4. 3D Positional SFX Mono Rule (Stevens Ch. 3)
        is_3d_point_source = bool(_WAV_3D_POINT_SOURCE_RE.search(stem_low))
        if is_3d_point_source and channels > 1:
            msg = (
                f"WAV_3D_POINT_SOURCE_NOT_MONO: {wp.name} has {channels} channels; "
                "3D positional point-source SFX must be mono (1 channel) per Stevens Ch. 3."
            )
            bucket.append(msg)
            (file_issues if enforce_strict else file_warnings).append(msg)

        file_reports.append({
            "file": wp.name,
            "path": str(wp),
            "channels": channels,
            "sample_rate": sample_rate,
            "bits_per_sample": bits_per_sample,
            "audio_format": audio_format,
            "duration_sec": round(duration_sec, 4),
            "dc_offset": round(dc_offset, 6),
            "peak_dbfs": round(peak_dbfs, 3),
            "max_consecutive_clipped_samples": max_consec_clipped,
            "leading_silence_ms": round(leading_silence_ms, 3),
            "is_one_shot_sfx": is_one_shot_sfx,
            "is_3d_point_source": is_3d_point_source,
            "ok": len(file_issues) == 0,
        })

    return {
        "wav_dsp_ok": len(issues) == 0,
        "wav_files_audited": len(file_reports),
        "files": file_reports,
        "issues": issues,
        "warnings": warnings,
    }


def audit_dark_patterns(
    source_files: Sequence[Path],
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    Celia Hodent (*The Gamer's Brain* Ch. 17) — 8 Predatory Dark Patterns 1-Vote Ethical Veto (`UX-GATE-10`).
    Strips code comments (`//`, `/* */`, `#`, HTML `<!-- -->`) prior to scanning so comments discussing
    dark-pattern avoidance never trigger false positives.
    """
    issues: List[str] = []
    warnings: List[str] = []
    matches: List[Dict[str, str]] = []
    detected_codes: List[str] = []
    seen_codes: set[str] = set()
    files_audited = 0

    for p in source_files:
        fp = Path(p)
        if not fp.is_file() or fp.suffix.lower() not in _DARK_PATTERN_SUFFIXES:
            continue
        try:
            raw = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        files_audited += 1
        stripped = _strip_code_comments(raw, fp.suffix)
        for code, pattern, desc in _DARK_PATTERN_RULES:
            m = pattern.search(stripped)
            if m:
                snippet = re.sub(r"\s+", " ", m.group(0)).strip()[:100]
                matches.append({
                    "code": code,
                    "file": fp.name,
                    "snippet": snippet,
                    "description": desc,
                })
                if code not in seen_codes:
                    seen_codes.add(code)
                    detected_codes.append(code)
                issues.append(
                    f"DARK_PATTERN_DETECTED[{code}]: {fp.name} matched predatory pattern ({snippet!r}) — {desc}"
                )

    return {
        "dark_patterns_ok": len(issues) == 0,
        "enforce_strict": bool(enforce_strict),
        "files_audited": files_audited,
        "detected_patterns": detected_codes,
        "matches": matches,
        "issues": issues,
        "warnings": warnings,
    }


def audit_cross_modal_cm03_coupling(
    source_files: Sequence[Path],
    manifest: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Cross-Modal `CM-03` Directorial Beat Flip Coupling Auditor (Block + Stevens/Raybould):
    Detects `preDuck` / `pre_duck` / `80ms` pre-duck paired with `stinger` / `scheduleOnNextBeat`
    on directorial beat flips across source files and/or an audiovisual manifest.
    """
    combined = ""
    for p in source_files:
        fp = Path(p)
        if not fp.is_file() or fp.suffix.lower() not in _DARK_PATTERN_SUFFIXES:
            continue
        try:
            raw = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        combined += "\n" + _strip_code_comments(raw, fp.suffix)

    if isinstance(manifest, dict):
        try:
            combined += "\n" + json.dumps(manifest, ensure_ascii=False)
        except Exception:
            pass

    has_pre_duck = bool(_CM03_PREDUCK_RE.search(combined))
    has_stinger_or_beat_sync = bool(_CM03_STINGER_BEAT_RE.search(combined))
    has_cm03 = bool(has_pre_duck and has_stinger_or_beat_sync)

    warnings: List[str] = []
    if not has_cm03:
        warnings.append(
            "CM03_MISSING_PREDUCK_STINGER_SYNC: wire ~80ms pre-duck (`preDuck`/`pre_duck`) + "
            "beat-synced stinger (`playStinger`/`scheduleOnNextBeat`) on directorial beat flips."
        )

    return {
        "cm03_ok": has_cm03,
        "has_pre_duck": has_pre_duck,
        "has_stinger_or_beat_sync": has_stinger_or_beat_sync,
        "has_cm03_preduck_stinger_sync": has_cm03,
        "warnings": warnings,
    }


def audit_ux_audio_a11y_v58(
    source_files: Sequence[Path],
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    combined_js = ""
    combined_html = ""
    for p in source_files:
        if not p.is_file():
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = p.suffix.lower()
        if low in {".html", ".htm"}:
            combined_html += "\n" + txt
            for m in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", txt, re.IGNORECASE):
                combined_js += "\n" + m.group(1)
        elif low in {".js", ".mjs", ".ts"}:
            combined_js += "\n" + txt

    issues: List[str] = []
    warnings: List[str] = []

    dark_pattern_audit = audit_dark_patterns(source_files, enforce_strict=enforce_strict)
    cm03_audit = audit_cross_modal_cm03_coupling(source_files)
    if dark_pattern_audit["issues"]:
        issues.extend(dark_pattern_audit["issues"])

    if not combined_js.strip():
        return {
            "ux_a11y_ok": len(issues) == 0,
            "has_adaptive_bgm": False,
            "has_contextual_onboarding": False,
            "has_mute_control": False,
            "has_pause_control": False,
            "has_reduced_motion": False,
            "has_negative_feedback": False,
            "has_blocking_tutorial_wall": False,
            "book_fidelity_signals": {
                "has_rebindable_controls": False,
                "has_subtractive_eq_or_lifo_mix": False,
                "has_dual_task_narrative_guard": False,
                "has_beat_quantized_events": False,
            },
            "dark_pattern_audit": dark_pattern_audit,
            "cross_modal_cm03": cm03_audit,
            "issues": issues,
            "warnings": warnings,
        }

    # 1. Real Adaptive BGM (excludes mere `ambientBus` ducking-only helpers without music scheduling!)
    has_adaptive_bgm = bool(
        re.search(
            r"(createAdaptiveBgmEngine|LudusAdaptiveBgmKit|setIntensity\s*\(|bgmLayer|adaptiveMusic|musicIntensity)",
            combined_js,
        )
    )

    # 2. Action-Verified Contextual Onboarding (and anti-text-wall guard)
    has_contextual_onboarding = bool(
        re.search(
            r"(createContextualOnboarding|LudusOnboardingKit|onboardingStepsDone|onboardingAlpha|markDone\s*\(|onboarding_step|advanceOnboarding|completeOnboardingStep|onboarding\.step)",
            combined_js,
        )
    )
    # Catch bloated blocking modal tutorial text walls (> 360 chars inside a tutorial/howto overlay div)
    has_blocking_tutorial_wall = False
    for m in re.finditer(
        r"<div[^>]*(?:id|class)\s*=\s*['\"][^'\"]*(?:tutorial|howto|instructions|guide-modal)[^'\"]*['\"][^>]*>([\s\S]{0,1600}?)</div>",
        combined_html,
        re.IGNORECASE,
    ):
        plain = re.sub(r"<[^>]+>", " ", m.group(1))
        plain = re.sub(r"\s+", " ", plain).strip()
        if len(plain) > 360:
            has_blocking_tutorial_wall = True
            break

    # 3. Universal Accessibility Defaults (Mute, Pause, Reduced Motion)
    has_mute_control = bool(re.search(r"\b(setMuted|toggleMute|isMuted|KeyM)\b", combined_js))
    has_pause_control = bool(re.search(r"\b(setPaused|togglePause|paused|KeyP)\b", combined_js))
    has_reduced_motion = bool(re.search(r"(prefers-reduced-motion|prefersReducedMotion)", combined_js + "\n" + combined_html))

    # 4. Robust Negative Feedback (Anthropy & Clark: never silently ignore blocked/invalid actions)
    has_negative_feedback = bool(
        re.search(
            r"(emitNegativeFeedback|playRejectTing|hit_blocked|negative_feedback|playError|playDenied)",
            combined_js,
        )
    )

    bucket = issues if enforce_strict else warnings
    if not has_adaptive_bgm:
        bucket.append(
            "MISSING_ADAPTIVE_BGM: no conflict-intensity adaptive BGM engine detected; wire `runtime/ludus_adaptive_bgm_kit.js` "
            "(`createAdaptiveBgmEngine` + `setIntensity`) routed through the shared ducking bus."
        )
    if not has_contextual_onboarding:
        bucket.append(
            "MISSING_CONTEXTUAL_ONBOARDING: no action-verified contextual onboarding detected; wire `runtime/ludus_onboarding_kit.js` "
            "(`createContextualOnboarding` <= 3 chunks, auto-fades after player executes verbs)."
        )
    if has_blocking_tutorial_wall:
        issues.append(
            "BLOCKING_TUTORIAL_TEXT_WALL: tutorial/guide modal exceeds 360 chars (violates Hodent <=3-4 working-memory chunks); "
            "replace with frameless action-verified micro-onboarding."
        )
    missing_a11y = []
    if not has_mute_control:
        missing_a11y.append("mute")
    if not has_pause_control:
        missing_a11y.append("pause")
    if not has_reduced_motion:
        missing_a11y.append("prefers-reduced-motion")
    if missing_a11y:
        bucket.append(
            f"MISSING_A11Y_DEFAULTS: missing universal accessibility controls ({', '.join(missing_a11y)}); "
            "every playable build must support Mute, Pause, and prefers-reduced-motion."
        )
    if not has_negative_feedback:
        bucket.append(
            "MISSING_ROBUST_NEGATIVE_FEEDBACK: no explicit invalid/blocked-action feedback detected (`emitNegativeFeedback` / `playRejectTing`)."
        )

    # 5. v8.16 Book-Fidelity Signals (non-breaking telemetry for Hodent / Stevens-Marks / Sweet / Schell)
    book_fidelity_signals = {
        "has_rebindable_controls": bool(
            re.search(r"(setKeyBindings|rebind|InputMap|keyBindings)", combined_js)
        ),
        "has_subtractive_eq_or_lifo_mix": bool(
            re.search(r"(setMidrangeCarveDb|setDialogueCarve|createMixSnapshotStack|peaking)", combined_js)
        ),
        "has_dual_task_narrative_guard": bool(
            re.search(r"(setNarrativeActive|isSuppressedByNarrative|dialogueActive)", combined_js)
        ),
        "has_beat_quantized_events": bool(
            re.search(r"(scheduleOnNextBeat|getNextBeatMs)", combined_js)
        ),
    }

    return {
        "ux_a11y_ok": len(issues) == 0,
        "has_adaptive_bgm": has_adaptive_bgm,
        "has_contextual_onboarding": has_contextual_onboarding,
        "has_blocking_tutorial_wall": has_blocking_tutorial_wall,
        "has_mute_control": has_mute_control,
        "has_pause_control": has_pause_control,
        "has_reduced_motion": has_reduced_motion,
        "has_negative_feedback": has_negative_feedback,
        "book_fidelity_signals": book_fidelity_signals,
        "dark_pattern_audit": dark_pattern_audit,
        "cross_modal_cm03": cm03_audit,
        "issues": issues,
        "warnings": warnings,
    }


audit_ux_audio_a11y = audit_ux_audio_a11y_v58


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.8 Universal UX, Adaptive BGM & Accessibility Gate")
    ap.add_argument("--source", required=True, nargs="+", help="Playable HTML/JS source file(s)")
    ap.add_argument("--strict", action="store_true", help="Treat missing universal UX/Audio/A11y items as hard failures")
    args = ap.parse_args()
    res = audit_ux_audio_a11y_v58([Path(s) for s in args.source], enforce_strict=args.strict)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ux_a11y_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

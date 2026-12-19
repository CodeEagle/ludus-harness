#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — Topological Three-Wave Gated, Dual-Model (Neon Executor / Carbon Reviewer),
Cinema Look-Dev & Genre-Cartridge Multi-Agent Dispatcher (`orchestrator/ludus_multi_agent_dispatcher.py`)

v4.3 Critical Fixes (clears Carbon Audit P0-01, P0-03, P0-04, P1-10):
1. Correct `agy` CLI Argument Order (`P0-01`): ALL session options (`--model`, `--add-dir HARNESS_ROOT`,
   `--add-dir project_root`, `--dangerously-skip-permissions`, `--disable-slash-commands`) precede
   `"--print", prompt` strictly at the end of argv.
2. Topological Staged Execution with Barriers (`P0-03`):
   - `wave2_carbon_audit` is strictly `wave = 3` (never runs concurrently with Wave 1/2!).
   - Under `--backend agy-cli --wave all`: executes Stage 1 (Wave 1) -> host `verify_wave1_completion()`
     barrier -> Stage 2a (`wave2_art_foundry`) -> Stage 2b (`wave2_stage_integrator`) -> Stage 3
     (`wave2_carbon_audit`), awaiting exit codes and verifying each track's `ready_artifact` with
     exponential backoff retry (`run_agy_cli_with_retry`) on transient CLI errors.
3. Genre-Specific Wave-1 Prompts (`P0-04`):
   - `rhythm` and `ccg_strategy_avg` NEVER receive forbidden platformer jump/coyote instructions,
     and `rhythm`'s `wave1_toy_mechanics` read-only consumes / appends `beatmap_note_times_ms`
     without overwriting `wave1_audio_clock`'s `onset_grid_ms` in `SPACE_TIME_LOCK.json`!
   - `shmup_survivors` receives dedicated 2D omni-directional & bullet-hell feel probes (`F1_SHMUP`,
     `F2`, `F7_SHMUP`, `F8_SHMUP`) instead of melee platformer probes.
4. Cinema & Game Look-Dev Directives (`P1-10` & v4.3):
   - Embeds `anti_slop_taste_constitution.json`, Best-of-N `select-best`, Hald-LUT + AgX, 2D `_n.png`
     normal rim light, 9-Slice platforms, Surface-Top vs Deep-Fill tiles, dedicated `title_key_art`,
     no unframed Canvas Boss bars, dark Contact AO, deterministic replay fuzzer, and 6-frame Contact Filmstrip.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

HARNESS_ROOT = Path(__file__).resolve().parent.parent
GENRES_DIR = HARNESS_ROOT / "genres"
VERIFIERS_DIR = HARNESS_ROOT / "verifiers"
FOUNDRY_DIR = HARNESS_ROOT / "foundry"
FOUNDRY_SCRIPT = FOUNDRY_DIR / "land_raw_art.py"

if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_taste_and_bible_verifier import run_agy_cli_with_retry
from commercial_art_and_depth_gate import audit_carbon_blind_review

DEFAULT_EXECUTOR_MODEL = "gemini-4-neon-high"
DEFAULT_REVIEWER_MODEL = "gemini-4-carbon-high"


def resolve_dispatch_queue_bin() -> Path:
    found = shutil.which("gemini-dispatch-queue")
    if found:
        return Path(found)
    return Path.home() / ".local" / "bin" / "gemini-dispatch-queue"


def resolve_agy_bin() -> Path:
    found = shutil.which("agy")
    if found:
        return Path(found)
    return Path.home() / ".local" / "bin" / "agy"


def resolve_backend(requested: str) -> str:
    if requested in ("agy-cli", "gemini-dispatch-queue"):
        return requested
    if resolve_agy_bin().is_file():
        return "agy-cli"
    if resolve_dispatch_queue_bin().is_file():
        return "gemini-dispatch-queue"
    return "agy-cli"


def infer_genre_from_prompt(prompt: str) -> str:
    low = prompt.lower()
    if re.search(r"(hd-?2d|octopath|八方旅人|歧路旅人|jrpg|回合制\s*rpg|像素\s*3d|godot.*rpg|break\s*&\s*boost)", low):
        return "jrpg_hd2d"
    if re.search(r"(格斗|街霸|拳皇|搓招|立回|fighting|street\s*fighter|\bkof\b|guilty\s*gear|1v1\s*duel)", low):
        return "fighting_2d"
    if re.search(r"(音游|节奏|谱面|rhythm|beatmap|bpm|音乐游戏)", low):
        return "rhythm"
    if re.search(r"(卡牌|牌组|奇点|策略|肉鸽卡|战棋|avg|视觉小说|deck|ccg|card)", low):
        return "ccg_strategy_avg"
    if re.search(r"(塔防|防御塔|tower\s*defense|\btd\b|守塔|百鬼夜行)", low):
        return "tower_defense"
    if re.search(r"(弹幕|飞机|射击|割草|幸存者|shmup|bullet|survivor)", low):
        return "shmup_survivors"
    return "platformer_action"


def load_cartridge(genre_id: str) -> Dict[str, Any]:
    p = GENRES_DIR / f"{genre_id}.json"
    if not p.is_file():
        raise SystemExit(f"Unknown --genre '{genre_id}' (missing {p})")
    return json.loads(p.read_text(encoding="utf-8"))


def get_v4_tracks(genre_id: str, include_carbon_audit: bool = True) -> List[Dict[str, Any]]:
    if genre_id == "rhythm":
        tracks = [
            {
                "slug": "wave1_audio_clock",
                "wave": 1,
                "stage": "1a",
                "model_tier": "executor",
                "role": "Wave-1 44.1kHz Score, Onset Grid & 0ms Micro-Pitch SFX Architect",
                "title_suffix": "W1配乐合成与拍点母表锁定",
                "priority": 40,
                "depends_on_slugs": [],
                "ready_artifact": "SPACE_TIME_LOCK.json",
            },
            {
                "slug": "wave1_toy_mechanics",
                "wave": 1,
                "stage": "1b",
                "model_tier": "executor",
                "role": "Wave-1 Native Beatmap, Sawtooth Pacing & 60fps Judgment Core Agent",
                "title_suffix": "W1原生谱面心流与判定仿真核",
                "priority": 35,
                "depends_on_slugs": ["wave1_audio_clock"],
                "ready_artifact": "tracks/wave1_toy_mechanics/SIM_READY.json",
            },
            {
                "slug": "wave2_art_foundry",
                "wave": 2,
                "stage": "2a",
                "model_tier": "executor",
                "role": "Wave-2 Look-Dev Art Bible, Hald-LUT/AgX & Multimodal Art Foundry Agent",
                "title_suffix": "W2电影级视觉圣经与多模态原画铸造",
                "priority": 25,
                "depends_on_slugs": ["wave1_audio_clock", "wave1_toy_mechanics"],
                "ready_artifact": "tracks/wave2_art_foundry/ART_GENERATION_READY.json",
            },
            {
                "slug": "wave2_stage_integrator",
                "wave": 2,
                "stage": "2b",
                "model_tier": "executor",
                "role": "Wave-2 Cinema Look-Dev Stage Integrator & v4.3 Black-Box Gate Agent",
                "title_suffix": "W2电影光影总装与v4.3实机验收",
                "priority": 10,
                "depends_on_slugs": ["wave1_toy_mechanics", "wave2_art_foundry"],
                "ready_artifact": "audit/v4_gate_final_report.json",
            },
        ]
    elif genre_id == "jrpg_hd2d":
        tracks = [
            {
                "slug": "wave1_toy_mechanics",
                "wave": 1,
                "stage": "1",
                "model_tier": "executor",
                "role": "Wave-1 Track-D HD-2D SPACE_TIME_LOCK, Persistent docs/ 4-Pack & Balance/Topology Architect (jrpg_hd2d)",
                "title_suffix": "W1-HD2D时空契约四文档与平衡拓扑锁",
                "priority": 40,
                "depends_on_slugs": [],
                "ready_artifact": "SPACE_TIME_LOCK.json",
            },
            {
                "slug": "wave1_audio_clock",
                "wave": 1,
                "stage": "1",
                "model_tier": "executor",
                "role": "Wave-1 Track-D Pre-Baked Looping WAV Adaptive BGM & 4-Surface Footsteps Audio Architect",
                "title_suffix": "W1-HD2D预烘焙WAV自适应配乐与四材质脚步声核",
                "priority": 35,
                "depends_on_slugs": [],
                "ready_artifact": "tracks/wave1_audio_clock/AUDIO_READY.json",
            },
            {
                "slug": "wave2_art_foundry",
                "wave": 2,
                "stage": "2a",
                "model_tier": "executor",
                "role": "Wave-2 Track-D Blender .glb Diorama, Pixel PBR Normal/Roughness & 8-Dir SpriteFrames Foundry Agent",
                "title_suffix": "W2-Blender建筑模型PBR法线与八向像素精灵铸造",
                "priority": 25,
                "depends_on_slugs": ["wave1_toy_mechanics"],
                "ready_artifact": "tracks/wave2_art_foundry/ART_GENERATION_READY.json",
            },
            {
                "slug": "wave2_stage_integrator",
                "wave": 2,
                "stage": "2b",
                "model_tier": "executor",
                "role": "Wave-2 Track-D Godot 4 HD-2D Scene Integrator, Commercial Gate & Visual Parity Loop Agent",
                "title_suffix": "W2-Godot4场景总装商业门禁与视觉对齐闭环",
                "priority": 10,
                "depends_on_slugs": ["wave1_toy_mechanics", "wave1_audio_clock", "wave2_art_foundry"],
                "ready_artifact": "audit/v6_triangulation_audit.json",
            },
        ]
    else:
        tracks = [
            {
                "slug": "wave1_toy_mechanics",
                "wave": 1,
                "stage": "1",
                "model_tier": "executor",
                "role": f"Wave-1 Greybox Toy, Live Feel Probes, Golden Replay & Multi-Bot Agent ({genre_id})",
                "title_suffix": "W1灰盒标尺实机手感与确定性回放核",
                "priority": 40,
                "depends_on_slugs": [],
                "ready_artifact": "SPACE_TIME_LOCK.json",
            },
            {
                "slug": "wave1_audio_clock",
                "wave": 1,
                "stage": "1",
                "model_tier": "executor",
                "role": "Wave-1 44.1kHz Adaptive Score & Anti-Comb Micro-Pitch SFX Agent",
                "title_suffix": "W1自适应配乐与防梳状滤波音效核",
                "priority": 35,
                "depends_on_slugs": [],
                "ready_artifact": "tracks/wave1_audio_clock/AUDIO_READY.json",
            },
            {
                "slug": "wave2_art_foundry",
                "wave": 2,
                "stage": "2a",
                "model_tier": "executor",
                "role": "Wave-2 Look-Dev Art Bible, Best-of-N, Hald-LUT/AgX & 2D Normal Foundry Agent",
                "title_suffix": "W2电影级视觉圣经多帧动画与法线铸造",
                "priority": 25,
                "depends_on_slugs": ["wave1_toy_mechanics"],
                "ready_artifact": "tracks/wave2_art_foundry/ART_GENERATION_READY.json",
            },
            {
                "slug": "wave2_stage_integrator",
                "wave": 2,
                "stage": "2b",
                "model_tier": "executor",
                "role": "Wave-2 Cinema Look-Dev Stage Integrator & v4.3 Black-Box Gate Agent",
                "title_suffix": "W2电影光影总装与v4.3黑盒实机验收",
                "priority": 10,
                "depends_on_slugs": ["wave1_toy_mechanics", "wave1_audio_clock", "wave2_art_foundry"],
                "ready_artifact": "audit/v4_gate_final_report.json",
            },
        ]

    if include_carbon_audit:
        if genre_id == "jrpg_hd2d":
            tracks.append({
                "slug": "wave2_carbon_audit",
                "wave": 3,
                "stage": "3",
                "model_tier": "reviewer",
                "role": "Wave-3 Independent Carbon Live WebGL2 Playwright HD-2D Screenshot & Visual Parity Blind Reviewer",
                "title_suffix": "W3独立WebGL2实机截图与HD2D视觉盲审收口",
                "priority": 5,
                "depends_on_slugs": ["wave2_stage_integrator"],
                "ready_artifact": "audit/carbon_blind_review.json",
            })
        else:
            tracks.append({
                "slug": "wave2_carbon_audit",
                "wave": 3,
                "stage": "3",
                "model_tier": "reviewer",
                "role": "Wave-3 Independent Carbon Cinema Look-Dev & Live Feel Blind Reviewer",
                "title_suffix": "W3独立电影审美与手感盲审收口",
                "priority": 5,
                "depends_on_slugs": ["wave2_stage_integrator"],
                "ready_artifact": "audit/carbon_blind_review.json",
            })
    return tracks


def _build_genre_specific_wave1_toy_body(
    genre_id: str,
    cartridge: Dict[str, Any],
    project_root: Path,
    py_bin: str,
) -> str:
    sim_js_path = project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js"
    lock_path = project_root / "SPACE_TIME_LOCK.json"
    ablation_path = project_root / "tracks" / "wave1_toy_mechanics" / "ablation_report.json"
    rec_book_keys = cartridge.get("wave1_lock_contract", {}).get("recommended_book_keys", [])
    rec_book_hint = (
        f" 同时建议补充 23 本原典 Pillar-6 数值与拓扑推荐键 `{rec_book_keys}`，以便三方审计自动执行平衡/心流/同心圆门禁。"
        if rec_book_keys
        else ""
    )

    if genre_id == "rhythm":
        rhythm_book_hint = (
            f" 同时建议以增量方式补充 23 本原典 Pillar-6 数值与拓扑推荐键 `{rec_book_keys}`，以便三方审计自动执行平衡/心流/同心圆门禁。\n"
            if rec_book_keys
            else ""
        )
        return (
            f"你的职责（`rhythm` 音游专属 Wave-1 谱面与硬件时钟判定核 — 严禁任何平台跳跃机制！）：\n"
            f"1. **只读消费并增量补充 `{lock_path}`（严禁覆盖 `wave1_audio_clock` 的 `onset_grid_ms`！）**：\n"
            f"   - 读取 `wave1_audio_clock` 已生成的 `SPACE_TIME_LOCK.json`（保留其中的 `onset_grid_ms`、`bpm`、`duration_ms`、`lead_in_ms` 与 `judgment_windows_ms`）；\n"
            f"   - 基于真实的 `onset_grid_ms` 生成原生对齐的谱面音符时间数组，**仅以增量方式追加 `beatmap_note_times_ms` 字段**写回各曲目，确保对齐率 `>= 85%` 且绝不出现事后拉伸 `remapMs`！\n"
            + (f"   -{rhythm_book_hint}" if rhythm_book_hint else "")
            + f"2. 在 `{sim_js_path}` 构建 60fps 音游判定与连击状态核：\n"
            f"   - 必须使用硬件 WebAudio 时钟同步（`AudioContext.currentTime` / `getOutputTimestamp`）；\n"
            f"   - 必须包含 `>= 3` 种不同音符机制（如 `tap` / `hold` / `slide` / `accent`）；\n"
            f"   - 判定窗严格满足 `Perfect <= 33ms`，前端命中瞬态白闪 `<= 3f`，轨道前奏低密度引导 + 锯齿状乐句密度起伏。\n"
            f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
            f"   `{py_bin} {VERIFIERS_DIR / 'game_feel_live_probe.py'} --project-root {project_root} --genre rhythm`\n"
            f"   全部音游探针 PASS 后写入 `{project_root / 'tracks' / 'wave1_toy_mechanics' / 'SIM_READY.json'}`。"
        )

    if genre_id == "ccg_strategy_avg":
        return (
            f"你的职责（`ccg_strategy_avg` 卡牌策略专属 Wave-1 经济与多策略蒙特卡洛仿真核 — 严禁平台/弹幕僵尸码！）：\n"
            f"1. **优先落盘 `{lock_path}`**：声明 `{cartridge['wave1_lock_contract']['required_keys']}`，锁死 `>= 4` 大策略流派/花色、`>= 16` 张差异化卡牌与完整经济曲线。{rec_book_hint}\n"
            f"2. 在 `{sim_js_path}` 构建确定性回合制战斗与策略状态机：\n"
            f"   - 保证所有状态数值有限（零 `NaN`/`Infinity`），提供悬停算术预览与撤销保护，重击终结技带 `>= 0.15°` Roll 震屏或顿帧反馈；\n"
            f"   - 运行至少 3 种策略 Bot（`random` + 至少 2 个差异化策略流派）的蒙特卡洛消融矩阵，写入 `SPACE_TIME_LOCK.json` 与 `{ablation_path}`，确保 `random.win_rate <= 0.35` 且至少 2 种高阶流派 `win_rate >= 0.45`。\n"
            f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
            f"   `{py_bin} {VERIFIERS_DIR / 'game_feel_live_probe.py'} --project-root {project_root} --genre ccg_strategy_avg`\n"
            f"   全部策略探针 PASS 后写入 `{project_root / 'tracks' / 'wave1_toy_mechanics' / 'SIM_READY.json'}`。"
        )

    if genre_id == "tower_defense":
        return (
            f"你的职责（`tower_defense` 风格化塔防专属 Wave-1 路径/建造位、实体解剖挂点、确定性波次与多策略平衡仿真核）：\n"
            f"1. **优先落盘 `{lock_path}`**：声明 `{cartridge['wave1_lock_contract']['required_keys']}`，锁死路径关键点 `path_waypoints`、`>= 6` 个 `build_pads`、`>= 4` 种正交防御塔（如箭塔/迫击炮/链式雷塔/寒霜光束塔）、`entity_anatomy` 炮口与 Boss 多部位挂点、8 段锯齿 `wave_density_curve` 以及多策略平衡矩阵。{rec_book_hint}\n"
            f"2. 在 `{sim_js_path}` 构建浏览器（`window.LudusSimCore`）与 Node 双端运行的 60fps 确定性塔防仿真核：\n"
            f"   - 支持建塔、3 级升级、拆塔返金、提前呼叫下一波（奖励金币+连击）、1x/2x 变速与主动战术技能（如天雷降，带 `>= 20f` 预警圈）；\n"
            f"   - 所有链式闪电/寒霜激光/Boss 光束必须绑定 `ownerId` 实时跟随发射器挂点，塔被拆除或 Boss 部件被击毁时立刻中断；\n"
            f"   - 完整输出 6 层受击状态（`hitFlashFrames`、`hitRecoilX/Y`、`hitSquashFrames`、精确撞击点事件、金币/伤害飘字事件、`comboCount/comboTimer`、Boss 护盾破损与残骸状态）；\n"
            f"   - 运行至少 3 种策略 Bot（`idle` 必败 `<= 0.05`、`random <= 0.45`、均衡升级策略 `balanced >= 0.60` 且显著胜过随机），落盘 `{ablation_path}` 与 `SPACE_TIME_LOCK.json`。\n"
            f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
            f"   `{py_bin} {VERIFIERS_DIR / 'game_feel_live_probe.py'} --project-root {project_root} --genre tower_defense`\n"
            f"   全部探针 PASS 后写入 `{project_root / 'tracks' / 'wave1_toy_mechanics' / 'SIM_READY.json'}`。"
        )

    if genre_id == "fighting_2d":
        required_moves = cartridge.get("sim_core_contract", {}).get(
            "required_move_keys",
            ["LP", "HP", "CR_K", "JUMP_K", "THROW", "SPECIAL_WAVE", "SPECIAL_UPPER", "SUPER_ART"],
        )
        return (
            f"你的职责（`fighting_2d` 2D 格斗专属 Wave-1 帧数据契约、四向立回 RPS 与确定性仿真核 — 严禁任何平台跳跃/塔防/弹幕僵尸码！）：\n"
            f"1. **优先落盘 `{lock_path}`**：声明格斗舞台尺寸（`STAGE_W`/`STAGE_H`/`GROUND_Y`）、角色站立与受击盒比例（`entity_anatomy`）、必杀帧数据表与立回平衡矩阵（`payoff_matrix`）。{rec_book_hint}\n"
            f"2. 在 `{sim_js_path}` 构建浏览器与 Node 双端运行的 60fps 确定性 1v1 格斗仿真核，**严格导出 `MOVES`、`STAGE_W`、`STAGE_H`、`GROUND_Y`、`createMatch`、`getHurtbox`、`getActiveHitbox`**：\n"
            f"   - `MOVES` 必须完整定义 `{required_moves}` 的 `startup` / `active` / `recovery` / `hitstun` / `blockstun` / `damage` / `pushback` 帧数据，且轻攻击 `LP.startup <= 4f`、空挥零 `hit_confirm` 与零 `hitstop`；\n"
            f"   - **四向 RPS 三角制衡与上下段择（`FG2`）**：站防格挡中段/重击（`hit_blocked`）、投技破防（`hit_confirm` 且 `isThrow: true`）、下段攻破站防、蹲防格挡下段；\n"
            f"   - **必杀取消真实连段（`FG3`）**：轻攻击 `LP` 仅在命中或被防时可取消派生必杀技（如 `SPECIAL_UPPER`）形成 `>= 2` 连段；\n"
            f"   - **版边推力反传（`FG4`）**：防守方被压至版边时，推力必须反向传导至进攻方且双方永不越界穿出舞台；\n"
            f"   - **读心博弈反制与输入（`FG5`）**：实现精准防御弹反（`hit_parried`）、拆投（`throw_tech`）、经典 `236` 搓招发射波动（`projectile_spawn`）与现代一键必杀双轨、第 1 帧后撤无敌（`invulnFrames >= 4`）；\n"
            f"   - **非退化可通关性（`FG6`）**：`createMatch({{ seed, aiEnabled: true, aiDifficulty: 'normal', skipIntro: true }})` 下 P1 挂机必须在 `< 2500f` 内战败（`phase === 'match_over' && winnerId === 'p2'`）。\n"
            f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
            f"   - 2D 格斗 6 项实机帧数据与 RPS 探针：`{py_bin} {VERIFIERS_DIR / 'fighting_2d_feel_probe.py'} --sim-js {sim_js_path}`\n"
            f"   全部 6 项格斗探针 PASS 后写入 `{project_root / 'tracks' / 'wave1_toy_mechanics' / 'SIM_READY.json'}`。"
        )

    if genre_id == "jrpg_hd2d":
        req_keys = cartridge.get("wave1_lock_contract", {}).get("required_keys", [])
        req_docs = cartridge.get("steam_release_contract", {}).get(
            "required_docs",
            ["docs/PROJECT_SPEC.md", "docs/ASSET_MANIFEST.md", "docs/MILESTONES.md", "docs/PROGRESS_LOG.md"],
        )
        return (
            f"你的职责（`jrpg_hd2d` Track-D Godot 4 + Blender HD-2D 专属 Wave-1 时空契约、长程四文档与数值/关卡拓扑锁 — 严禁任何 Canvas2D 单页或平台跳跃僵尸码！）：\n"
            f"1. **优先落盘 `{lock_path}`**：严格声明 `genre: \"jrpg_hd2d\"` 与全部必填字段 `{req_keys}`：{rec_book_hint}\n"
            f"   - `party_roster`（主角团与职业/武器覆盖）、`weakness_taxonomy`（物理/元素弱点体系）、`bp_boost_multipliers`（0~3 档 BP 增幅倍率与破防 2x 眩晕规则）；\n"
            f"   - `cost_curve`（道具/技能/敌人强度传递性费用曲线）、`payoff_matrix`（战术流派/弱点博弈非传递矩阵）、`level_topology`（城镇广场 Weenie 地标 -> 野外通道 -> 圣殿 Prospect-Refuge 空间拓扑与循环连通度）；\n"
            f"   - `scene_manifest`（各 Godot 4 场景节点、相机 `-29°` 俯角与长焦 FOV、出生点与进门/室内剖切清单）。\n"
            f"2. **落盘 Steam 商业化长程记忆四文档 + 分镜脚本**：\n"
            f"   - 完整创建 `{req_docs}` 以及 `docs/STORYBOARD.md`（写明开篇序章、关键运镜与结局演职员表节拍）。\n"
            f"3. **签发 Wave-1 锁前的强制自测命令**：\n"
            f"   - 验证 `SPACE_TIME_LOCK.json` 中的 `cost_curve` / `payoff_matrix` / `level_topology` 通过 `{VERIFIERS_DIR / 'balance_and_level_gate.py'}` 平衡与空间拓扑门禁；\n"
            f"   - 执行 `{py_bin} {HARNESS_ROOT / 'orchestrator' / 'ludus_multi_agent_dispatcher.py'} --project-root {project_root} --project-tag HD2DCheck --game-prompt \"HD-2D JRPG\" --genre jrpg_hd2d --verify-wave1 --wave 1` 确认 Wave-1 门禁全部 PASS。"
        )

    if genre_id == "shmup_survivors":
        return (
            f"你的职责（`shmup_survivors` 弹幕/割草专属 Wave-1 全向移动手感、实体解剖挂点、确定性回放与多武器仿真核）：\n"
            f"1. **优先落盘 `{lock_path}`**：锁死 `{cartridge['wave1_lock_contract']['required_keys']}`、8 段锯齿刷怪波次曲线 `wave_density_curve` 以及 **`entity_anatomy` 挂点单一真相**（每个多部位 Boss/敌机/主角显式声明 `sockets: [{{id, relX, relY, partSlot, weaponType}}]`；多部位 Boss 的两侧翼炮与主机体必须在同一坐标系共享锚点，严禁把“下移补丁”留给渲染层！）。{rec_book_hint}\n"
            f"2. 在 `{sim_js_path}` 构建浏览器（`window.LudusSimCore`）与 Node 双端运行的 60fps 确定性弹幕仿真核（**`getSnapshot()` 推荐不可变/干净快照**），必须实机通过专属弹幕手感探针与 v4.6 微工艺铁律：\n"
            f"   - `F1_SHMUP_2D_VECTOR_AND_DIAG_NORM`：首帧移动响应 `|vx| > 0`，单轴连点与**持续 30 帧斜向 `{{moveX:1, moveY:1}}` 移动速度严格归一化 `<= 1.015 * sustainMax`**（杜绝 `1.414x` 斜向超速！）；\n"
            f"   - `F2_TURNAROUND_SNAP`：满速急停反向归零 `<= 6f` 或 `<= 0.70 * coast`；\n"
            f"   - `F7_SHMUP_HURTBOX_AND_FIRE_LATENCY`：玩家受击盒宽容度 `hurtboxRatio <= 0.82`，开火/自动索敌首帧响应 `<= 4f`；\n"
            f"   - `F8_SHMUP_IMPACT_FLASH_AND_SHAKE` + **比例化三档受击（v4.6）**：空射 `hitStop === 0`；常规芯片命中**零全局顿帧**（只触发敌方 `hitFlashFrames <= 3f` + 局部 `hitRecoilX/Y` + `hitSquashFrames` + 精确碰撞点 `(hitX, hitY)` 事件与连击计时器 `comboTimer`）；仅精英/Boss 击杀或重击触发 `3–6f` 顿帧与真实非零震屏（`>= 0.15°`），准星零偏移 `<= 0.05°`；\n"
            f"   - **激光/光束挂点跟踪铁律**：凡持续激光/光束（如 `corridorBeams` / `laserBeams` / `playerBeam`）必须绑定 `ownerId` 与 `socketOffset`（每帧从发射器实时坐标更新起点；若对应翼炮或 Boss 被击毁则立刻收束中断，严禁凭空漂浮！）；且若玩法/文案承诺了激光武器，必须在仿真核真实落地；\n"
            f"   - **部位破坏合理性**：多部位 Boss 的侧翼部位血量需与主躯干协调（不可脆如纸一碰就消失），并在被摧毁时保留受损残骸/焦痕状态字段供渲染层绘制；\n"
            f"   - 实现 `>= 4` 种正交武器拓扑与 `>= 6` 种敌弹运动学（含分裂弹与曲率/追踪弹），且严禁 AFK 自动无敌（`fire: false` 挂机必须在 `< 2500f` 内战败）。\n"
            f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
            f"   - 实机弹幕手感探针：`{py_bin} {VERIFIERS_DIR / 'game_feel_live_probe.py'} --sim-js {sim_js_path} --genre shmup_survivors`\n"
            f"   - 确定性回放 SHA-256 + 对抗 Fuzzer：`{py_bin} {VERIFIERS_DIR / 'deterministic_replay_fuzzer.py'} --sim-js {sim_js_path}`\n"
            f"   - 源码哈希绑定三档通关性门禁：`{py_bin} {VERIFIERS_DIR / 'source_bound_selftest_gate.py'} --project-root {project_root} --sim-js {sim_js_path} --genre shmup_survivors`\n"
            f"   - 多策略消融落盘 `{ablation_path}`（含 `>=120` 帧 `telemetry_frames_60fps_sample` 与真实非零 `max_shake_roll_deg`）后签发 `SIM_READY.json`！"
        )

    # Default: platformer_action
    return (
        f"你的职责（`platformer_action` v4.6 实机物理手感铁律 `FEEL-V42-01` + 实体解剖挂点 + 确定性回放 Fuzzer）：\n"
        f"1. **第一步（开场 2 分钟内优先落盘解锁下游）**：计算并签发 `{lock_path}`（必填顶层字段：`{cartridge['wave1_lock_contract']['required_keys']}`，含 8 段锯齿强度数组 `wave_density_curve` 与 `entity_anatomy` 角色/Boss 武器挂点与受击盒契约）。{rec_book_hint}\n"
        f"2. 在 `{sim_js_path}` 构建浏览器（`window.LudusSimCore`）与 Node 双端运行的 60fps 确定性核心玩法引擎，**必须真实落地并实机通过全部 8 项 3Cs & 战斗手感因果探针 + 比例化 6 层受击反馈**：\n"
        f"   - `F1_ADSR_AND_IMPULSE`：静止首帧输入右移 `|vx| > 0`，单轴连点峰值速度 `<= 1.015 * sustainMax`；\n"
        f"   - `F2_TURNAROUND_SNAP`：满速反方向急刹归零帧数 `<= 6f` 或 `<= 0.70 * coast_stop_frames`；\n"
        f"   - `F3_VARIABLE_JUMP_CUT`：短按 `3f` 松键小跳截断 vs 长按 `22f` 满跳高度满足 `0.25 <= short_h / full_h <= 0.75`；\n"
        f"   - `F4_NON_NEWTONIAN_FALL`：满跳下落耗时 / 上升耗时 `<= 0.80`；\n"
        f"   - `F5_COYOTE_TIME_LIVE`：走离高台悬空第 `3f` 按跳必成（二段跳角色不可扣空中跳额度），第 `10f` 按跳拒绝（或扣空中跳）；\n"
        f"   - `F6_JUMP_BUFFER_LIVE`：落地前 `3f` 预输入跳跃并松开，触地后 `<= 2f` 内自动起跳；\n"
        f"   - `F7_COMBAT_ASYMMETRY_AND_CANCEL`：主角轻击 `startup <= 4f`，早收招窗口支持 `dash`/连招打断；敌人攻击 `telegraph >= 20f`；\n"
        f"   - `F8_IMPACT_ENVELOPE_LIVE`：空挥 3 次 `hitStopFrames === 0`；命中触发 `2..10f` **真实物理冻结 Hit-Stop**（冻结期位移为 0，绝不允许空壳计数器！）、**真实非零 Roll 震屏（`>= 0.15°`）**、准星偏移 `<= 0.05°`、且敌方触发 `hitRecoil`/`hitSquashFrames`/受击硬直 + 精确碰撞点 `(hitX, hitY)` 事件 + `comboTimer`；\n"
        f"   - 同步满足运动学可达性（所有高台 `<= 单跳高 - 0.35u`、单向踏板零撞头、禁外墙无限单墙爬、深渊回传/怪坠崖判死、弹幕撞墙阻挡、零 `NaN`；若含射线/激光攻击必须绑定 `ownerId` 发射器坐标）。\n"
        f"3. **签发 `SIM_READY.json` 前的强制自测命令**：\n"
        f"   - 实机手感 8 探针：`{py_bin} {VERIFIERS_DIR / 'game_feel_live_probe.py'} --sim-js {sim_js_path} --genre platformer_action`\n"
        f"   - 确定性回放 SHA-256 + 对抗 Fuzzer：`{py_bin} {VERIFIERS_DIR / 'deterministic_replay_fuzzer.py'} --sim-js {sim_js_path}`\n"
        f"   - 源码哈希绑定三档通关性门禁：`{py_bin} {VERIFIERS_DIR / 'source_bound_selftest_gate.py'} --project-root {project_root} --sim-js {sim_js_path} --genre platformer_action`\n"
        f"   - 多策略 Bot（Skilled vs Naive vs Random）全程通关消融测试，落盘 `{ablation_path}`（含 `>= 120` 帧含输入与位移的 `telemetry_frames_60fps_sample` 与真实非零 `max_shake_roll_deg`，且 `skilled.win_rate >= 0.60`）后签发 `SIM_READY.json`！"
    )


def build_v4_track_prompt(
    track: Dict[str, Any],
    cartridge: Dict[str, Any],
    game_prompt: str,
    project_root: Path,
    art_direction: str,
    executor_model: str = DEFAULT_EXECUTOR_MODEL,
    reviewer_model: str = DEFAULT_REVIEWER_MODEL,
) -> str:
    slug = track["slug"]
    genre_id = cartridge["genre_id"]
    py_bin = sys.executable or "python3"
    forbidden_list = cartridge.get("forbidden_cross_genre_markers") or cartridge.get("forbidden_words_in_prompts") or []
    forbidden = ", ".join(f"`{m}`" for m in forbidden_list)
    if cartridge.get("book_anchors"):
        anchors = "\n".join(f"  - {a}" for a in cartridge.get("book_anchors", []))
    elif isinstance(cartridge.get("book_axioms"), dict):
        anchors = "\n".join(f"  - {k}: {v}" for k, v in cartridge["book_axioms"].items())
    else:
        anchors = ""
    GENRE_ART_BENCHMARKS = {
        "shmup_survivors": "以《Sky Force Reloaded》《雷电 V》《斑鸠》《Danmaku Unlimited 3》级写实高精 PBR 金属航拍 / 商业街机光效美学为核心（同源 PBR 材质、局部 `lighter` 能量辉光、纯黑体积火焰爆炸、一体化金属飞翼标题铭牌、工业无衬线 HUD + 微缩战机命数）",
        "platformer_action": "以《空洞骑士》《奥日》《渎神》《九日》级电影摄影与手绘厚涂 Look-Dev 美学为核心（Notan 三值素描、Pixar Color Script 跨房演进、9-Slice 跳台、2D 法线 Rim Light、深色 Contact AO 接地）",
        "rhythm": "以《Cytus II》《Muse Dash》《DJMAX》级动态舞台视觉与节拍同步光效美学为核心（高可读音符轨道、节拍脉冲反馈、零遮挡判定区）",
        "ccg_strategy_avg": "以《杀戮尖塔》《Balatro》《邪恶冥刻》级实体牌桌材质与清晰数值层级美学为核心（高反差牌面/意图标注、清晰悬停预览与出牌反馈）",
        "tower_defense": "以《Kingdom Rush》《Bad North》《Thronefall》《浮世绘手绘微缩沙盘》级高风格化手绘水粉/木刻版画微缩沙盘美学为核心（单一英文风格前缀、冷深谷地衬托暖灯石路与高反差敌群、清晰炮台剪影与挂点对齐、环形建造轮盘、纯黑体积爆炸/雷光 VFX）",
        "fighting_2d": "以《Street Fighter III: 3rd Strike》《KOF XIII》《Guilty Gear -Strive-》级 Graphic Cel Editorial 商业格斗美学为核心（60-30-10 暮光沉静舞台背景、非对称多姿态格斗精灵图集、渲染在双角色之上的大尺度十字星火/火焰打击特效、剪影地面投射影、顶部双斜角 Ghost-HP 血条+中央 99 计时器+底角必杀槽）",
        "jrpg_hd2d": "以《Octopath Traveler（歧路旅人）》级真 3D 哑光像素微缩沙盘（HD-2D Diorama）美学为核心（环境粗糙度 >= 0.95 零塑料反光、最近邻锐利像素角色+Mipmap各向异性3D环境贴图、移轴浅景深焦外散景 Bokeh、暖色提灯主光 vs 冷靛蓝阴影、飞檐翘角建筑与体积光束/水洼镜面反射）",
    }
    style_note = (
        art_direction.strip()
        or GENRE_ART_BENCHMARKS.get(genre_id, GENRE_ART_BENCHMARKS["platformer_action"])
    )
    assigned_model = reviewer_model if track.get("model_tier") == "reviewer" else executor_model

    if genre_id == "jrpg_hd2d":
        hd2d_header = (
            f"你是 LUDUS-HARNESS v8.15 Track-D（Godot 4 + Blender HD-2D 真 3D 像素微缩沙盘）拓扑三波架构的专业子会话【{track['role']}】"
            f"（轨道：`tracks/{slug}`，Wave {track['wave']}，指定模型：`{assigned_model}`）。\n"
            f"用户游戏命题：「{game_prompt}」\n"
            f"项目根目录：`{project_root}`\n"
            f"绑定品类插件包：`{genre_id}`（{cartridge['display_name']}） -> `{GENRES_DIR / (genre_id + '.json')}`\n"
            f"HD-2D Look-Dev 方向：{style_note}\n"
            f"必读规范：`{HARNESS_ROOT.parent / 'AGENTS.md'}`、`{GENRES_DIR / 'jrpg_hd2d.json'}` 与 `{GENRES_DIR / 'anti_slop_taste_constitution.json'}`\n\n"
            f"【本品类必须落地的原典工程准则】\n{anchors}\n\n"
            f"【Track-D Godot 4 + Blender HD-2D 商业级铁律】\n"
            f"1. **零塑料感哑光真 3D 像素微缩沙盘**：3D 场景材料 `roughness >= 0.95`，角色 `Sprite3D`/`AnimatedSprite3D` 保持 `TEXTURE_FILTER_NEAREST`，3D 环境材质开启 `*_WITH_MIPMAPS_ANISOTROPIC` + `anisotropic_filtering_level=3` 防止斜角闪烁；禁止低模球树（`SphereMesh` 树冠）；\n"
            f"2. **零空气墙与出口安全**：严禁在非相机脚本中手写 `clampf(pos.x/z)` 空气墙，必须使用 `CharacterBody3D.move_and_slide()` + `StaticBody3D`/`-col` 物理阻挡；严禁对 `res://` 资产调用 `Image.load_from_file`，统一走 `ResourceLoader.load` 与内置 CJK 字体；\n"
            f"3. **严禁跨品类污染 (`GENRE-V4-02`)**：禁止出现以下跨品类僵尸标识：{forbidden or '无'}；严禁退回单页 HTML Canvas2D 模板。\n\n"
        )
        if slug == "wave1_audio_clock":
            return hd2d_header + (
                f"你的职责（Track-D Godot 4 预烘焙循环 WAV 自适应配乐与四材质脚步声核）：\n"
                f"1. 在 `{project_root / 'tracks' / 'wave1_audio_clock'}` 与 `godot_project/assets/audio/` 生成预烘焙循环 `.wav`（`AudioStreamWAV` WebGL2 零爆音快路径），覆盖城镇/探索/战斗/Boss 情绪切换（`set_mood`/`crossfade_bgm`）与受击/破防瞬态压低（`duck_bgm`）；\n"
                f"2. 覆盖 `stone` / `wood` / `grass` / `water` 四材质差异化脚步声、菜单轻点、BP 3 档递增音高音效与 Shield Break 水晶碎裂重音；\n"
                f"3. 完成后写入 `{project_root / 'tracks' / 'wave1_audio_clock' / 'AUDIO_READY.json'}`。"
            )
        if slug == "wave1_toy_mechanics":
            return hd2d_header + _build_genre_specific_wave1_toy_body(genre_id, cartridge, project_root, py_bin)
        if slug == "wave2_art_foundry":
            return hd2d_header + (
                f"你的职责（Track-D Blender `.glb` 微缩建筑 + 像素 PBR 法线/粗糙度 + 8 向 SpriteFrames 铸造）：\n"
                f"1. 先读取 `{project_root / 'SPACE_TIME_LOCK.json'}` 与 `docs/ASSET_MANIFEST.md`，产出基准定调图 `{project_root / 'audit' / 'north_star_style_frame.png'}`；\n"
                f"2. 使用 `{FOUNDRY_DIR / 'blender_hd2d_asset_foundry.py'}` 批量铸造飞檐翘角建筑、桥梁、灯笼与弧形碗状像素叶卡树木 `.glb`（带 `-col`/`-colonly` 碰撞体与可剖切屋顶/前墙节点）；\n"
                f"3. 使用 `{FOUNDRY_DIR / 'hd2d_pbr_pixel_foundry.py'}` 烘焙像素对齐的 `_normal.png` / `_roughness.png` 材质贴图（严禁低粗糙度塑料反光，开启 Mipmap）；\n"
                f"4. 使用 `{FOUNDRY_DIR / 'hd2d_spriteframes_foundry.py'}` 打包全员 8 向行走与战斗动作 `SpriteFrames` 与 `*_anim_meta.json`，确保每张图集 `<= 4096x4096` WebGL2 上限且全队像素单元格高度比 `<= 1.85x`；\n"
                f"5. 完成后签发 `{project_root / 'tracks' / 'wave2_art_foundry' / 'ART_GENERATION_READY.json'}`。"
            )
        if slug == "wave2_stage_integrator":
            return hd2d_header + (
                f"你的职责（Track-D Godot 4 场景总装、商业级门禁与视觉对齐闭环）：\n"
                f"1. **优先同步官方 Godot 4 HD-2D 运行时套件**：\n"
                f"   `{py_bin} -m ludus sync-godot-kits --project-root {project_root}`\n"
                f"   复用 `HD2DCameraRig`（`-29°` 俯角 + 移轴 DoF + 移动端防出画跟随）、`HD2DRoofCutawayController`（`register_building_cutaway` 屋顶+前墙娃娃屋剖切）、`HD2DWeatherController`、`HD2DMobileTouchOverlay` 与自定义 `.gdshader` 斩击/破防光环特效；\n"
                f"2. 使用 `{FOUNDRY_DIR / 'godot_headless_builder.py'}` 无头构建/装配 Godot 4 场景与 WebGL2 导出包，完整接入 Break & Boost 战斗（`Label3D` 伤害跳字 + `GPUParticles3D`）、标题/续档流程、`user://` 多槽位存档与手柄+触屏双轨输入；\n"
                f"3. **强制运行商业级 Godot 门禁、视觉对齐闭环与 23 本原典三方审计直至零 `HARD_BLOCK`**：\n"
                f"   ```bash\n"
                f"   {py_bin} {VERIFIERS_DIR / 'hd2d_godot_gate.py'} --project-root {project_root} --strict --commercial\n"
                f"   {py_bin} {VERIFIERS_DIR / 'hd2d_visual_parity_loop.py'} \\\n"
                f"     --ref {project_root / 'audit' / 'north_star_style_frame.png'} \\\n"
                f"     --live {project_root / 'audit' / 'live_overworld.png'} \\\n"
                f"     --out-sheet {project_root / 'audit' / 'hd2d_parity_comparison.jpg'}\n"
                f"   PYTHONPATH={VERIFIERS_DIR} {py_bin} {VERIFIERS_DIR / 'ludus_v6_triangulation_audit.py'} \\\n"
                f"     --project-root {project_root} --genre jrpg_hd2d --round 1 --strict --commercial \\\n"
                f"     --json-out {project_root / 'audit' / 'v6_triangulation_audit.json'} \\\n"
                f"     --md-out {project_root / 'audit' / 'V6_TRIANGULATION_REPORT.md'}\n"
                f"   ```"
            )
        # Wave 3 Carbon Blind Reviewer for Track-D jrpg_hd2d
        return hd2d_header + (
            f"你的职责（Wave 3 Track-D 独立实机 WebGL2 Playwright 截图与 HD-2D 美术盲审收口 — 由 `{reviewer_model}` 主审）：\n"
            f"1. **必须逐张调用 `read_file` 亲眼核验全部实机 WebGL2 Playwright 截图**（`audit/north_star_style_frame.png`、`audit/live_overworld.png`、`audit/live_battle.png`、`audit/live_mobile.png`、`audit/hd2d_parity_comparison.jpg`）以及 `audit/v6_triangulation_audit.json`；\n"
            f"2. **HD-2D 商业级一票否决核查**：\n"
            f"   - 3D 地形/屋檐是否为哑光质感且斜角无颗粒闪烁？树冠是否为 Blender 叶卡而非塑料球？\n"
            f"   - 移轴 DoF 景深、暖提灯 vs 冷靛蓝阴影、体积光束与水面/水洼反射是否与 `north_star_style_frame.png` 视觉对齐（`hd2d_visual_parity_loop.py` 达标）？\n"
            f"   - 8 向像素主角与 NPC 像素密度是否统一、室内屋顶+前墙剖切是否通透、战斗 Break & Boost `Label3D` 与 Shader VFX 是否清晰可读、CJK 字体在 WebGL2 与移动端是否零豆腐块且无裁切？\n"
            f"3. 落盘 `{project_root / 'audit' / 'carbon_blind_review.json'}`：仅当 `overall_score >= 8.0`、单项 `>= 6.5` 且零 `fatal/major` 缺陷时签发 `\"final_verdict\": \"APPROVE\"`，否则输出带截图坐标与脚本/资产路径的 `targeted_rebake_tickets[]` 并签发 `\"REJECT\"`。"
        )

    header = (
        f"你是 LUDUS-HARNESS v6.1（23 本游戏工程与艺术原典内核）拓扑分层同心圆架构的专业子会话【{track['role']}】"
        f"（轨道：`tracks/{slug}`，Wave {track['wave']}，指定模型：`{assigned_model}`）。\n"
        f"用户游戏命题：「{game_prompt}」\n"
        f"项目根目录：`{project_root}`\n"
        f"绑定品类插件包：`{genre_id}`（{cartridge['display_name']}） -> `{GENRES_DIR / (genre_id + '.json')}`\n"
        f"电影/游戏 Look-Dev 方向：{style_note}\n"
        f"必读规范：`{HARNESS_ROOT.parent / 'AGENTS.md'}`、`{HARNESS_ROOT / '14_LUDUS_HARNESS_V60_TEN_BOOKS_DISTILLATION_AND_ALIGNMENT.md'}`、`{HARNESS_ROOT / '11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md'}`、`{HARNESS_ROOT / '12_LUDUS_HARNESS_V53_POST_HIT_VFX_AND_BOOK_TRIANGULATION.md'}` 与 `{GENRES_DIR / 'anti_slop_taste_constitution.json'}`\n\n"
        f"【v6.1 23 本原典核心工程闭环（务必在编码与美术阶段直接落到代码，严禁只停留在文档）】\n"
        f"0. **Step-0 North-Star 定调图 + Color & Light + Framed Ink**：用 `style_archetypes/style_archetype_loader.py` 编译 North-Star 提示词（强制 Gurney Gamut Mask 色域遮罩、三光源非死黑阴影与冷暖极性、Framed Ink Notan 三明度块与最高对比度焦点锚点、>=35% 安静负空间、极简无框 HUD `<=5%`）；角色精灵用 `compile_character_spritesheet_prompt` 强制 Mattesi Force 动势与非对称剪影（杜绝僵硬对称人偶），或用 `foundry/opensprite_autorig_foundry.py` 对单张 A-pose 角色图零 ML 自动推理 19 关节并拆件导出 `*_rig_bundle.json` / `.obone`！\n"
        f"   - **Step-1 布局蓝图 1:1 一体化整图**（路线 A `layout_guided_painted`）：先用 `foundry/layout_guided_map_foundry.py` 从 `SPACE_TIME_LOCK.json` 生成 `audit/map_layout_blueprint.png`，再**同时传入蓝图与定调图作为参考图**一次性绘出完整含道路/石台/大门的一体化地图，**严禁代码层用 Canvas2D 铺路或画黑圆饼 `+` 按钮**；俯视品类 `camera_pitch_deg >= 50`（0% 远山天空条）；\n"
        f"   - **Step-2 参考图锚定生成精灵（严禁纯文字盲生精灵！）**：所有 `#FF00FF` 色键精灵图集必须**直接传入 `north_star_style_frame.png` 与一体化地图作为视觉参考图**，锁死同一线宽、水彩/厚涂笔触与暖午后色温，烘焙时叠 `5–8%` 环境光釉色并贴底对齐；\n"
        f"   - **Step-3 统一方向软阴影 + 同色板特效 + 极简无框 HUD + 叠图验证**：复用 `runtime/ludus_diorama_lighting_kit.js` 投射带 `4px` 柔边的同角度太阳长阴影，特效色彩严格留在 60-30-10 色板内，完成后必跑 `verifiers/north_star_fidelity_gate.py`（`FIDELITY-V51-01`）与 `visual-gate compare` 叠图/分屏对比！\n"
        f"   - 路线 B（`pure_stylized_25d_procedural`）：如《Thronefall / Bad North / Monument Valley》，全屏统一 2.5D 日光几何与长阴影，零 AI 贴纸拼贴；路线 C（`integer_grid_pixel`）：如《Into the Breach / Celeste》，严格 1:1 整数像素网格。\n\n"
        f"【本品类必须落地的原典工程准则】\n{anchors}\n\n"
        f"【精益求精全局铁律（v4.6 Craft Precision — 编码前先过 10 点微工艺预检）】\n"
        f"1. **实体解剖与挂点单一真相源**：多部件 Boss/机体/枪口/激光炮口必须在 `SPACE_TIME_LOCK.json` 共享逻辑坐标与挂点，**严禁渲染层私加 `visOffY` 造成画面与碰撞/激光错位**；激光/光束必须绑定 `ownerId + socketOffset` 每帧跟随炮口并在部件损毁时干净中断；\n"
        f"2. **六层完整打击感（绝不止震屏）**：严禁常规轻击全局顿帧或让主角自身随镜头抖动！必须完整落地「攻击方枪口焰/弧光 + 精确撞击点火花 + 受击方白闪/挤压后坐/个体微停 + 机上延迟白条追血(Ghost-HP)/残血冒烟 + 伤害/击杀跳字 + 连击弹跳/衰减条/音高爬升 + 解耦世界冲击」；\n"
        f"3. **文案与实机 100% 兑现**：标题/副标/提示中承诺的每种武器、激光、拆件或技能必须在实机画面清晰可见、从正确挂点发射且手感鲜明。\n\n"
        f"【严禁跨品类僵尸代码污染 (`GENRE-V4-02`)】\n"
        f"严禁为了凑指标在 `{genre_id}` 品类中塞入无关品类的伪参数或僵尸系统！以下跨品类标识符一旦出现直接 `HARD_BLOCK`：\n"
        f"{forbidden or '无'}\n\n"
    )

    if slug == "wave1_audio_clock":
        extra_rhythm = (
            f"由于本品类为 `rhythm`，你必须率先合成全部 44.1kHz 原创曲目并从真实音频能量包络提取毫秒级鼓点/重音数组 `onset_grid_ms`，"
            f"连同精确 `bpm`、`lead_in_ms`、`duration_ms` 与 `judgment_windows_ms` 写入项目根目录 `{project_root / 'SPACE_TIME_LOCK.json'}`，"
            f"供 `wave1_toy_mechanics` 只读对齐谱面（彻底杜绝事后拉伸时间戳 `remapMs`）！\n"
            if genre_id == "rhythm"
            else ""
        )
        return header + extra_rhythm + (
            f"你的职责：在 `{project_root / 'tracks' / 'wave1_audio_clock'}` 下构建可浏览器与 Node 双端加载的 44.1kHz 立体声自适应配乐与 `0.0ms` 起音瞬态（`leading_silence_ms <= 2ms`）WebAudio 音效引擎（挂载 `window.LudusAudioEngine`）：\n"
            f"1. 覆盖全角色动作与战斗/交互反馈音效以及 2~3 段随张力演进的原创配乐；\n"
            f"2. 所有高频重复音效必须带微音高/失谐无放回随机变化（`playbackRate` 在 `0.95..1.05` + `detune` 微扰，消除 `1-35ms` 梳状滤波机械感），并响应按键/点击自动解锁 `AudioContext`；\n"
            f"3. 主总线峰值严格 `<= 0.92`（零削波），完成后写入 `{project_root / 'tracks' / 'wave1_audio_clock' / 'AUDIO_READY.json'}`。"
        )

    if slug == "wave1_toy_mechanics":
        return header + _build_genre_specific_wave1_toy_body(genre_id, cartridge, project_root, py_bin)

    if slug == "wave2_art_foundry":
        genre_tile_rule = (
            "   - **关卡拼装与构图铁律**：跳台必须提供 **9-Slice 左/中/右三段式端头与中段**；表层地皮与深层内芯分离；地面至少 `>= 3` 种破损/青苔变体砖。\n"
            if genre_id == "platformer_action"
            else "   - **材质同源与多部件对称铁律**：全部背景、主角、敌方、Boss 部件、标题铭牌必须在**同一段 5 要素英文风格前缀**下生成（严禁一幕漫画描边、一幕写实 3D）；多部件 Boss 必须保持左右对称挂点与清晰完好/受损/断口结构；必须提供**纯黑底 `#000000` 加法特效图集（`vfx_explosion_*.png`）**与**带空白铭牌框的一体化金属/主题标题徽章**。\n"
        )
        return header + (
            f"你的职责（v4.6 同源 Look-Dev 美术铸造与实景预演引擎 — 美术与光影核心占 90% 权重，UI 占 10%）：\n"
            f"1. **同心圆门控同步**：先等待 `{project_root / 'SPACE_TIME_LOCK.json'}` 落盘，严格对齐其中的 `entity_anatomy` 比例与挂点。\n"
            f"2. **第一步签发视觉圣经 `{project_root / 'tracks' / 'wave2_art_foundry' / 'ART_BIBLE.json'}` (`ART-V42-01`)**：\n"
            f"   - 锁死匹配本品类的 `benchmark_titles`（>=2 款商业标杆）与**唯一一段 5 要素风格前缀**（媒介/剪影/明度分工/光照/视角）；\n"
            f"   - 锁死 OKLCH `palette_roles`（支持高明度钛银/象牙白主角 `|ΔL_OK| >= 0.35` 或高色度色相剥离），确保烘焙后主角与圣经色差 `ΔE_OK <= 0.22`；\n"
            f"   - 锁死 `key_light_direction_deg`、`block_visual_constants`、题材契合的 `diegetic_ui_spec`（现代科幻/空战用工业无衬线+微缩机体图标，严禁乱用宋体！）与 `animation_frame_plan`。\n"
            f"3. **色键抠图、纯黑加法 VFX 与真实多帧 (`ART-V42-03` & `VFX-V44-01`)**：\n"
            f"   - 精灵与标题铭牌优先用纯品红 `#FF00FF` 底色 + `{FOUNDRY_DIR / 'lookdev_coherence_preview.py'}` 精准去紫边抠图（避免灰底误伤银白金属）；爆炸/能量特效用纯黑 `#000000` 加法图集；\n"
            f"   - 动作/弹幕类主角必须产出 `>= 4` 帧真实姿态变化切片（相邻帧 L1 差分 `>= 3.5` 或 Alpha 异或 `>= 4%`）；\n"
            + genre_tile_rule +
            f"4. **高光保护 Hald-LUT、2D 法线烘焙与实景拼贴预演**：\n"
            f"   - 生成并应用高光/自发光保护 Hald-LUT（`{FOUNDRY_DIR / 'lut_and_agx_foundry.py'}`，**绝不把金属和发光核心压成泥塑灰**！）；\n"
            f"   - 为角色/Boss 烘焙 2D 法线 `_n.png`（`{FOUNDRY_DIR / 'sprite_normal_baker.py'}`）；\n"
            f"   - **强制生成实景拼贴预演图**：`{py_bin} {FOUNDRY_DIR / 'lookdev_coherence_preview.py'} --project-root {project_root}`，亲眼用 `read_file` 检查 `audit/lookdev_coherence_preview.png` 确认全套资产同源无违和后，再签发 `sign-provenance` 与 `ART_GENERATION_READY.json`！"
        )

    if slug == "wave2_stage_integrator":
        return header + (
            f"你的职责（v6.1 23 本原典全套件总装 + 活体骨骼角色 + 9 层打击感 + 三方闭环收口）：\n"
            f"1. 等待前置三轨就绪，**必须优先复用 `{HARNESS_ROOT / 'runtime'}` 全套零 CDN 运行时套件**，严禁手写带缺陷的重复轮子：\n"
            f"   - 引擎骨架与零 GC：`ludus_engine_core_kit.js`（固定步长主循环 `createFixedStepLoop` + `dt<=0.1s`、零 GC 对象池、空间网格、推栈状态机、命令缓冲）；\n"
            f"   - 活体角色与骨骼：`ludus_living_character_kit.js`（18 条带锁脚变形 + 体积守恒挤压 + Verlet 飘带 + 2-Bone IK）与 `ludus_skeletal_2d_kit.js`（直接驱动 `opensprite_autorig_foundry.py` 自动绑骨角色或 `OpenBone Lite`）；\n"
            f"   - 公平 AI 与经济：`ludus_ai_steering_kit.js`（动态转向防聚堆 + 反应延迟感知 + 强制前摇攻击周期 + 攻击令牌）与 `ludus_economy_balance_kit.js`（Machinations 动态摩擦反滚雪球）；\n"
            f"   - 打击感、光影、音频与引导：`ludus_game_feel_kit.js`、`ludus_vfx_kit.js`、`ludus_audio_feel_kit.js`、`ludus_adaptive_bgm_kit.js`、`ludus_diorama_lighting_kit.js`（半影投影）、`ludus_onboarding_kit.js`（<=3 块动作引导 + 起承转合导演）。\n"
            f"2. **坐标对齐与实体解剖铁律 (`CRAFT-V46-01`)**：\n"
            f"   - **严禁在渲染层对 Boss/敌机/玩家私加 `visOffY`/`visOffX` 视觉偏移**！如需避让顶部 HUD，必须统一调整 `sim_core` 坐标；\n"
            f"   - 所有激光/射线/枪口火光必须锚定发射体真实炮口并随 `ownerId` 实时追踪，部件摧毁后光束立刻中断并渲染焦黑冒烟断口；\n"
            f"   - 所有在标题、副标或提示中承诺的武器与技能（如聚束激光/追踪导弹/折跃棱镜）必须实机真实可见且符合描述。\n"
            f"3. **商业级局部光效 + 六层打击感 + 连击递增 (`VFX-V44-01` & `FEEL-V42-01`)**：\n"
            f"   - 武器、尾焰、反应堆、激光与体积火焰爆炸必须使用**预渲染发光贴图/纯黑 `vfx_*` + 受控 `globalCompositeOperation = 'lighter'` 局部叠光**（只禁全屏泛白雾带，严禁平涂 `fillRect` 火柴棍子弹！）；\n"
            f"   - **解耦世界层与主角层**：世界层（背景+敌机+Boss+爆炸）承载击杀/重击平动与微滚转冲击，**主角机体与准星永远渲染在零抖动独立层**；\n"
            f"   - 完整实现六层打击感：攻击方枪口焰 + 精确撞击点拉丝火星 + 受击方 2-3f 锐利白闪/挤压回弹/个体微停 + 多血量敌机实景延迟白条追血（`Ghost-HP`）与 `<45%` 重伤冒烟 + 伤害/击杀/擦弹跳字 + HUD 连击弹跳/倒计时衰减条/分档变色，并暴露 `window.arcade.tuning` 零重载实时调参；\n"
            f"   - 标题文字必须自然嵌入一体化金属/主题铭牌框内，HUD 使用契合题材的字体与图标，杜绝空 `<img src=\"\">`，并保证 `inset: 0` 回退、Touch/Pointer 双轨与 `blur`/`visibilitychange` 防粘键。\n"
            f"   - 严禁在手绘底图上用 Canvas2D 硬铺宽路或黑圆饼建造位（`FRANKEN_VECTOR_STAGE_OVERLAY`），严禁使用深蓝暗盒+细金边 `clip-path: polygon(...)` AI 模板 HUD（`AI_DARK_BOX_HUD_SLOP`），统一使用极简无框浮字图标（`<= 6%` 屏占比）与同方向地面太阳长影。\n"
            f"4. **强制运行 v6.1 23 本原典闭环三方审计 + 全量门禁直至零 `HARD_BLOCK`**：\n"
            f"   ```bash\n"
            f"   PYTHONPATH={VERIFIERS_DIR} {py_bin} {VERIFIERS_DIR / 'ludus_v6_triangulation_audit.py'} \\\n"
            f"     --project-root {project_root} --html {project_root / 'dist' / 'index.html'} \\\n"
            f"     --genre {genre_id} --round 1 --strict \\\n"
            f"     --json-out {project_root / 'audit' / 'v6_triangulation_audit.json'} \\\n"
            f"     --md-out {project_root / 'audit' / 'V6_TRIANGULATION_REPORT.md'}\n"
            f"   PYTHONPATH={VERIFIERS_DIR} {py_bin} {VERIFIERS_DIR / 'ludus_v4_gate.py'} \\\n"
            f"     --project-root {project_root} --html {project_root / 'dist' / 'index.html'} \\\n"
            f"     --genre {genre_id} --v4 --run-blackbox --require-csp \\\n"
            f"     --json-out {project_root / 'audit' / 'v4_gate_final_report.json'}\n"
            f"   {py_bin} {VERIFIERS_DIR / 'source_bound_selftest_gate.py'} \\\n"
            f"     --html {project_root / 'dist' / 'index.html'} --sim-js {project_root / 'tracks' / 'wave1_toy_mechanics' / 'sim_core.js'} \\\n"
            f"     --json-out {project_root / 'audit' / 'self_test_verification.json'}\n"
            f"   ```"
        )

    # Wave 3: Independent Carbon Cinema Look-Dev, Craft Alignment & Pairwise Blind Reviewer
    return header + (
        f"你的职责（Wave 3 独立盲审收口 — 由 `{reviewer_model}` 担任商业级美术总监与 3Cs 工艺主审）：\n"
        f"1. **必须逐张调用 `read_file` 亲眼读取全部截图**（`audit/lookdev_coherence_preview.png`、`blackbox_01..04.png`、`blackbox_mobile_viewport.png`、`blackbox_impact_filmstrip.png`）及 `ART_BIBLE.json`、`audit/v4_gate_final_report.json`、`audit/self_test_verification.json`。\n"
        f"2. **一票否决级工艺细查（严禁因为指标高就放水！）**：\n"
        f"   - **材质同源与特效光感**：是否全图同一渲染媒介（无漫画描边混写实/无泥塑发灰 Boss）？弹幕/尾焰/爆炸是否具备局部 `lighter` 光感与体积层次（严禁火柴棍矩形子弹）？\n"
        f"   - **挂点对齐与多部件完整**：Boss 左右翼/炮台是否对称且真实挂载？激光与子弹是否从真实炮口发出、文案承诺的激光/技能是否实机可见？\n"
        f"   - **标题锁合与题材字体**：标题是否自然嵌入铭牌框内？HUD 字体与生命图标是否契合题材且在 `390×844` 峰值密度下零裁切？\n"
        f"   - **六层打击感与主角稳定**：受击白闪/后坐/追血/跳字/连击反馈是否齐备？主角机体是否零晃动且 `Idle / Weak / Skilled` 3 档求解健康？\n"
        f"3. 如有历史基线或商业对标图，优先运行 `{py_bin} {VERIFIERS_DIR / 'pairwise_visual_arena.py'}` 做并排两两盲评；任何严重缺陷必须输出带坐标与资产/代码路径的定向返工单（`targeted_rebake_tickets[]`）。\n"
        f"4. **落盘结构化盲审结论 `{project_root / 'audit' / 'carbon_blind_review.json'}`**：仅当全部细项达标且 `overall_score >= 8.0`、单项 `>= 6.5`、零 `fatal/major` 缺陷时签发 `\"final_verdict\": \"APPROVE\"`，否则签发 `\"REJECT\"`。"
    )


def verify_wave1_completion(project_root: Path, genre_id: str) -> Dict[str, Any]:
    from genre_cartridge_verifier import audit_genre_cartridge_and_wave1_lock

    res = audit_genre_cartridge_and_wave1_lock(
        project_root=project_root,
        source_files=[],
        genre=genre_id,
        require_wave1_lock=True,
        block_cargo_cult=True,
    )

    if genre_id == "fighting_2d":
        from fighting_2d_feel_probe import run_fighting_2d_feel_probe

        fg_res = run_fighting_2d_feel_probe(project_root / "tracks" / "wave1_toy_mechanics" / "sim_core.js")
        ok = res["wave1_lock_ok"] and res["cargo_cult_gate_ok"] and bool(fg_res.get("fighting_feel_ok"))
        return {"wave1_verified": ok, "details": res, "live_feel_probe": fg_res}

    if genre_id == "jrpg_hd2d":
        from balance_and_level_gate import (
            audit_intransitive_payoff_matrix,
            audit_level_architecture,
            audit_transitive_cost_curve,
        )

        req_docs = ["PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"]
        missing_docs = [d for d in req_docs if not (project_root / "docs" / d).is_file()]
        docs_ok = len(missing_docs) == 0

        balance_report: Dict[str, Any] = {}
        balance_ok = True
        lock_file = project_root / "SPACE_TIME_LOCK.json"
        if lock_file.is_file():
            try:
                lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
                if isinstance(lock_data.get("cost_curve"), dict):
                    cc = lock_data["cost_curve"]
                    bt = audit_transitive_cost_curve(
                        cc.get("items", []),
                        cc.get("anchor_weights", {}),
                        mode=cc.get("mode", "pvp_identity"),
                    )
                    balance_report["cost_curve"] = bt
                    balance_ok = balance_ok and bool(bt.get("transitive_ok", True))
                if isinstance(lock_data.get("payoff_matrix"), dict):
                    pm = lock_data["payoff_matrix"]
                    bi = audit_intransitive_payoff_matrix(pm.get("labels", []), pm.get("matrix", []))
                    balance_report["payoff_matrix"] = bi
                    balance_ok = balance_ok and bool(bi.get("intransitive_ok", True))
                if isinstance(lock_data.get("level_topology"), dict):
                    la = audit_level_architecture(lock_data["level_topology"])
                    balance_report["level_topology"] = la
                    balance_ok = balance_ok and bool(la.get("level_arch_ok", True))
            except Exception as exc:
                balance_report["parse_error"] = str(exc)
                balance_ok = False

        ok = res["wave1_lock_ok"] and res["cargo_cult_gate_ok"] and docs_ok and balance_ok
        return {
            "wave1_verified": ok,
            "details": res,
            "docs_check": {"docs_ok": docs_ok, "missing_docs": missing_docs},
            "balance_and_level": balance_report,
        }

    from game_feel_live_probe import run_game_feel_live_probe

    feel_res = run_game_feel_live_probe(project_root=project_root, genre=genre_id)
    ok = (
        res["wave1_lock_ok"]
        and res["cargo_cult_gate_ok"]
        and bool(feel_res.get("passed"))
        and int(feel_res.get("probes_run", 0)) > 0
    )
    return {"wave1_verified": ok, "details": res, "live_feel_probe": feel_res}


def _build_agy_cli_command(
    agy_bin: Path,
    model: str,
    project_root: Path,
    prompt_file: Path,
) -> List[str]:
    """
    Build valid `agy` CLI command (fixes P0-01 & P0-03):
    ALL session flags (`--model`, `--add-dir HARNESS_ROOT`, `--add-dir project_root`,
    `--dangerously-skip-permissions`, `--disable-slash-commands`) strictly precede `"--print", prompt`.
    """
    return [
        str(agy_bin),
        "--model",
        str(model),
        "--add-dir",
        str(HARNESS_ROOT.resolve()),
        "--add-dir",
        str(project_root.resolve()),
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--print",
        f"Read and execute all instructions in {prompt_file} strictly.",
    ]


def _execute_agy_track_blocking(
    tr: Dict[str, Any],
    dispatch_cmd: List[str],
    project_root: Path,
    tdir: Path,
    timeout_sec: int = 1800,
) -> Dict[str, Any]:
    """Run one `agy-cli` track to completion with retry, log persistence, rc check & ready_artifact verification."""
    log_path = tdir / "agy_dispatch.log"
    proc = run_agy_cli_with_retry(
        dispatch_cmd,
        timeout_sec=timeout_sec,
        max_attempts=4,
        base_backoff_sec=3.0,
        cwd=str(project_root),
    )
    log_path.write_text(
        f"$ {shlex.join(dispatch_cmd)}\n\n--- STDOUT ---\n{proc.stdout}\n\n--- STDERR ---\n{proc.stderr}\n",
        encoding="utf-8",
    )
    ready_rel = tr.get("ready_artifact", "")
    ready_ok = bool(ready_rel and (project_root / ready_rel).is_file())
    return {
        "track": tr["slug"],
        "returncode": proc.returncode,
        "ready_artifact": ready_rel,
        "ready_artifact_exists": ready_ok,
        "log_path": str(log_path),
        "ok": proc.returncode == 0 and ready_ok,
    }


def _group_tracks_into_topological_stages(tracks: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    """Order tracks into strict topological execution stages respecting `depends_on_slugs` & `stage`."""
    stage_order = ["1a", "1b", "1", "2a", "2b", "3"]
    stages: List[List[Dict[str, Any]]] = []
    seen: set[str] = set()
    for st in stage_order:
        grp = [t for t in tracks if t.get("stage") == st and t["slug"] not in seen]
        if grp:
            stages.append(grp)
            for t in grp:
                seen.add(t["slug"])
    rem = [t for t in tracks if t["slug"] not in seen]
    if rem:
        stages.append(rem)
    return stages


def main() -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v4.3 Topological Three-Wave & Dual-Model (Neon/Carbon) Multi-Agent Dispatcher"
    )
    ap.add_argument("--project-root", required=True, help="Target game project directory")
    ap.add_argument("--project-tag", required=True, help="Short [项目] bracket tag (e.g. ActionV43)")
    ap.add_argument("--game-prompt", required=True, help="User's game generation prompt")
    ap.add_argument(
        "--genre",
        default="auto",
        choices=[
            "auto",
            "rhythm",
            "platformer_action",
            "shmup_survivors",
            "ccg_strategy_avg",
            "tower_defense",
            "fighting_2d",
            "jrpg_hd2d",
        ],
        help="Genre cartridge ID (auto-inferred from prompt if 'auto')",
    )
    ap.add_argument(
        "--wave",
        default="all",
        choices=["1", "2", "3", "all"],
        help="Dispatch Wave 1, Wave 2, Wave 3 (Carbon review), or all in strict topological stages",
    )
    ap.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "agy-cli", "gemini-dispatch-queue"],
        help="Execution backend: local agy CLI (Neon executor + Carbon reviewer) or gemini-dispatch-queue",
    )
    ap.add_argument("--executor-model", default=DEFAULT_EXECUTOR_MODEL, help="Model for Wave 1 & Wave 2 execution tracks")
    ap.add_argument("--reviewer-model", default=DEFAULT_REVIEWER_MODEL, help="Independent reviewer model for Wave 3 Carbon blind audit")
    ap.add_argument("--skip-carbon-audit", action="store_true", help="Omit the Wave 3 Carbon independent review track")
    ap.add_argument("--verify-wave1", action="store_true", help="Verify Wave-1 SPACE_TIME_LOCK.json & live feel probes")
    ap.add_argument("--art-direction", default="", help="Optional freeform Look-Dev art direction")
    ap.add_argument(
        "--track",
        default="full",
        choices=["fast", "full"],
        help="OpenGame-inspired adaptive pipeline track: 'fast' (single-pass polish/iteration, max 1 visual pass) or 'full' (3-wave concentric + Look-Dev coherence preview + Carbon Pairwise Arena)",
    )
    ap.add_argument("--max-polish-passes", type=int, default=1, help="Stop-loss cap on focused visual polish passes after playable build (default: 1)")
    ap.add_argument("--dry-run", action="store_true", help="Write workspace, prompts, preflight & manifest without launching jobs")
    args = ap.parse_args()

    root = Path(args.project_root).resolve()
    for sub in ("raw_art", "baked_assets", "dist", "audit"):
        (root / sub).mkdir(parents=True, exist_ok=True)

    genre_id = infer_genre_from_prompt(args.game_prompt) if args.genre == "auto" else args.genre
    cartridge = load_cartridge(genre_id)
    backend = resolve_backend(args.backend)
    home_str = str(Path.home())

    # P0-03 Fix: Only pre-verify Wave 1 BEFORE dispatch when starting at Wave 2/3 or running standalone --verify-wave1
    if (args.wave in ("2", "3")) or (args.verify_wave1 and args.wave != "all" and args.wave != "1"):
        w1_check = verify_wave1_completion(root, genre_id)
        if not w1_check["wave1_verified"]:
            print(json.dumps({"status": "WAVE1_GATE_BLOCKED", **w1_check}, ensure_ascii=False, indent=2))
            return 2
        if args.verify_wave1 and args.wave not in ("2", "3"):
            print(json.dumps({"status": "WAVE1_VERIFIED_OK", **w1_check}, ensure_ascii=False, indent=2))
            return 0

    # Run Raw Art Channel Preflight upfront and persist `audit/art_channel_preflight.json`
    sys.path.insert(0, str(FOUNDRY_DIR))
    try:
        from land_raw_art import run_preflight

        preflight_info = run_preflight(root, probe_network=False)
        (root / "audit" / "art_channel_preflight.json").write_text(
            json.dumps(preflight_info, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception as exc:
        preflight_info = {"error": str(exc)}

    spec_path = root / "SPEC_CONTRACT_V4.md"
    spec_path.write_text(
        f"# LUDUS-HARNESS v4.3 Topological Three-Wave Cinema Look-Dev & Dual-Model Contract (`{args.project_tag}`)\n\n"
        f"- **User Prompt**: {args.game_prompt}\n"
        f"- **Genre Cartridge**: `{genre_id}` ({cartridge['display_name']})\n"
        f"- **Dispatch Backend**: `{backend}` (Executor=`{args.executor_model}`, Reviewer=`{args.reviewer_model}`)\n"
        f"- **Look-Dev Direction**: {args.art_direction or 'Cinema & Game Look-Dev first (OKLCH separation, Notan 3-value, Hald-LUT+AgX, 2D _n.png Rim Light, Contact AO, 9-Slice tiles)'}\n"
        f"- **Topological Execution**: Stage 1 (Wave 1: `SPACE_TIME_LOCK.json` + Live Feel + Golden Replay + Audio) -> **Host Wave-1 Barrier** -> Stage 2a (`wave2_art_foundry`) -> Stage 2b (`wave2_stage_integrator`) -> Stage 3 (Wave 3: Independent Carbon Blind Audit -> `audit/carbon_blind_review.json`)\n"
        f"- **Mandatory v4.3 Gates**: `ART-V3-01/02`, `ART-V4-03`, `ART-V42-01/02/03`, `VLM-TASTE-GATE` (with `carbon_blind_review.json` & `stream-json` `read_file` verification), `FEEL-V42-01`, `GENRE-V4-01/02`, `WAVE1-V4-01`, `BLACKBOX-V4-01/02/03` (with 6-frame Contact Filmstrip), `VIS-V4-01`, `PACING-V4-01`, `SEC-V3-01`, `VIEWPORT-V3-01`, `ORCH-V3-01`\n",
        encoding="utf-8",
    )

    tracks = get_v4_tracks(genre_id, include_carbon_audit=not args.skip_carbon_audit)
    if args.track == "fast":
        # OpenGame Fast Track: focused single-pass build/iteration (toy mechanics + stage integrator only, max 1 polish pass)
        tracks = [t for t in tracks if t["slug"] in {"wave1_toy_mechanics", "wave2_stage_integrator"}]
    selected_waves = {1, 2, 3} if args.wave == "all" else {int(args.wave)}

    job_id_by_slug: Dict[str, str] = {}
    entries_by_slug: Dict[str, Dict[str, Any]] = {}

    manifest_path = root / "orchestration_manifest.json"
    prior_agents_by_slug: Dict[str, Dict[str, Any]] = {}
    if manifest_path.is_file():
        try:
            old_m = json.loads(manifest_path.read_text(encoding="utf-8"))
            for a in old_m.get("agents", []):
                prior_agents_by_slug[str(a.get("track"))] = a
                if a.get("queue_job_id") and a["queue_job_id"] != "dry_run":
                    job_id_by_slug[str(a.get("track"))] = str(a["queue_job_id"])
        except Exception:
            pass

    agy_bin = resolve_agy_bin()
    dq_bin = resolve_dispatch_queue_bin()

    # Always write all track PROMPT.md files up front
    prompt_files: Dict[str, Path] = {}
    for tr in tracks:
        tdir = root / "tracks" / tr["slug"]
        tdir.mkdir(parents=True, exist_ok=True)
        pf = tdir / "PROMPT.md"
        pf.write_text(
            build_v4_track_prompt(
                tr,
                cartridge,
                args.game_prompt,
                root,
                args.art_direction,
                executor_model=args.executor_model,
                reviewer_model=args.reviewer_model,
            ),
            encoding="utf-8",
        )
        prompt_files[tr["slug"]] = pf

    selected_tracks = [t for t in tracks if t["wave"] in selected_waves]
    stages = _group_tracks_into_topological_stages(selected_tracks)

    def _build_entry(tr: Dict[str, Any], dispatch_cmd: List[str], queue_job_id: str, dep_job_ids: List[str], stage_status: str = "planned") -> Dict[str, Any]:
        assigned_model = args.reviewer_model if tr.get("model_tier") == "reviewer" else args.executor_model
        tdir = root / "tracks" / tr["slug"]
        return {
            "track": tr["slug"],
            "wave": tr["wave"],
            "stage": tr.get("stage", str(tr["wave"])),
            "model_tier": tr.get("model_tier", "executor"),
            "model": assigned_model,
            "role": tr["role"],
            "title": f"[进行中][{args.project_tag}]{tr['title_suffix']}",
            "worktree": str(tdir),
            "attached_root": home_str,
            "depends_on_tracks": tr.get("depends_on_slugs", []),
            "depends_on_job_ids": dep_job_ids,
            "priority": tr["priority"],
            "ready_artifact": tr["ready_artifact"],
            "prompt_file": str(prompt_files[tr["slug"]]),
            "dispatch_command": shlex.join(dispatch_cmd),
            "queue_job_id": queue_job_id,
            "execution_status": stage_status,
        }

    wave1_barrier_passed = False
    stage_results: List[Dict[str, Any]] = []

    if backend == "agy-cli":
        if not args.dry_run and not agy_bin.is_file():
            raise SystemExit(f"HARD_BLOCK [ORCH-V3-01]: agy CLI binary missing at {agy_bin}")

        for stage_tracks in stages:
            # Before entering Wave 2 when Wave 1 was just executed in `--wave all` live mode, enforce Wave-1 host barrier!
            stage_wave = stage_tracks[0]["wave"]
            if not args.dry_run and stage_wave >= 2 and 1 in selected_waves and not wave1_barrier_passed:
                w1_check = verify_wave1_completion(root, genre_id)
                if not w1_check["wave1_verified"]:
                    print(json.dumps({"status": "WAVE1_GATE_BLOCKED", **w1_check}, ensure_ascii=False, indent=2))
                    return 2
                wave1_barrier_passed = True

            cmds_for_stage: Dict[str, List[str]] = {}
            for tr in stage_tracks:
                assigned_model = args.reviewer_model if tr.get("model_tier") == "reviewer" else args.executor_model
                cmds_for_stage[tr["slug"]] = _build_agy_cli_command(agy_bin, assigned_model, root, prompt_files[tr["slug"]])

            if args.dry_run:
                for tr in stage_tracks:
                    job_id_by_slug[tr["slug"]] = "dry_run"
                    entries_by_slug[tr["slug"]] = _build_entry(tr, cmds_for_stage[tr["slug"]], "dry_run", [], "dry_run")
            else:
                # Execute all tracks in the current topological stage in parallel, then WAIT & verify rc + ready_artifact!
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(stage_tracks)) as pool:
                    futs = {
                        pool.submit(
                            _execute_agy_track_blocking,
                            tr,
                            cmds_for_stage[tr["slug"]],
                            root,
                            root / "tracks" / tr["slug"],
                        ): tr
                        for tr in stage_tracks
                    }
                    for fut in concurrent.futures.as_completed(futs):
                        tr = futs[fut]
                        res_info = fut.result()
                        stage_results.append(res_info)
                        status_str = "completed" if res_info["ok"] else f"failed_rc_{res_info['returncode']}"
                        qid = f"agy_stage_{tr.get('stage')}_{tr['slug']}"
                        job_id_by_slug[tr["slug"]] = qid
                        entries_by_slug[tr["slug"]] = _build_entry(tr, cmds_for_stage[tr["slug"]], qid, [], status_str)
                        if not res_info["ok"]:
                            print(
                                json.dumps(
                                    {"status": "STAGE_TRACK_FAILED", "failed_track": res_info, "stage_results": stage_results},
                                    ensure_ascii=False,
                                    indent=2,
                                )
                            )
                            return 2
                        if tr["slug"] == "wave2_carbon_audit":
                            carbon_audit = audit_carbon_blind_review(root, require_carbon_review=True)
                            res_info["carbon_blind_review_audit"] = carbon_audit
                            if not carbon_audit.get("carbon_review_ok", carbon_audit.get("passed", False)):
                                entries_by_slug[tr["slug"]] = _build_entry(
                                    tr,
                                    cmds_for_stage[tr["slug"]],
                                    qid,
                                    [],
                                    "rejected_by_carbon_blind_review",
                                )
                                print(
                                    json.dumps(
                                        {
                                            "status": "CARBON_BLIND_REVIEW_REJECTED",
                                            "track": tr["slug"],
                                            "carbon_blind_review_audit": carbon_audit,
                                            "stage_results": stage_results,
                                        },
                                        ensure_ascii=False,
                                        indent=2,
                                    )
                                )
                                return 3
    else:
        for tr in selected_tracks:
            tdir = root / "tracks" / tr["slug"]
            title = f"[进行中][{args.project_tag}]{tr['title_suffix']}"
            dep_job_ids = [
                job_id_by_slug[dep_slug]
                for dep_slug in tr.get("depends_on_slugs", [])
                if dep_slug in job_id_by_slug and job_id_by_slug[dep_slug] != "dry_run"
            ]
            dispatch_cmd = [
                str(dq_bin),
                "add",
                "--title",
                title,
                "--dir",
                str(tdir),
                "--needs-home",
                "--force",
                "--prompt-file",
                str(prompt_files[tr["slug"]]),
                "--priority",
                str(tr["priority"]),
                "--urgent",
            ]
            for dep_id in dep_job_ids:
                dispatch_cmd.extend(["--depends-on", dep_id])
            queue_job_id = "dry_run"
            if not args.dry_run:
                if not dq_bin.is_file():
                    raise SystemExit(f"HARD_BLOCK [ORCH-V3-01]: Dispatch queue binary missing at {dq_bin}")
                res = subprocess.run(dispatch_cmd, capture_output=True, text=True, check=True)
                payload = json.loads(res.stdout.strip().splitlines()[-1])
                queue_job_id = str(payload.get("id") or "")
            job_id_by_slug[tr["slug"]] = queue_job_id
            entries_by_slug[tr["slug"]] = _build_entry(
                tr, dispatch_cmd, queue_job_id, dep_job_ids, "dry_run" if args.dry_run else "queued"
            )

    dispatched_entries: List[Dict[str, Any]] = []
    for tr in tracks:
        if tr["slug"] in entries_by_slug:
            dispatched_entries.append(entries_by_slug[tr["slug"]])
        elif tr["slug"] in prior_agents_by_slug:
            dispatched_entries.append(prior_agents_by_slug[tr["slug"]])

    manifest = {
        "schema": "ludus.multi_agent_orchestration.v4.5",
        "harness_version": "8.15",
        "created_at": time.time(),
        "project_tag": args.project_tag,
        "genre": genre_id,
        "pipeline_track": args.track,
        "max_polish_passes": int(args.max_polish_passes),
        "wave_mode": args.wave,
        "game_prompt": args.game_prompt,
        "art_direction": args.art_direction or "cinema_game_lookdev_oklch_agx_normal_rim",
        "solo_monolith_allowed": False,
        "concentric_two_wave_gated": True,
        "topological_three_wave_gated": True,
        "dual_model_review_enabled": not args.skip_carbon_audit,
        "dispatch_backend": backend,
        "executor_model": args.executor_model,
        "reviewer_model": args.reviewer_model,
        "art_channel_preflight": preflight_info.get("recommended_route"),
        "topological_stages": [[t["slug"] for t in st] for st in stages],
        "agents": dispatched_entries,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "LUDUS_V43_DISPATCHED",
                "harness_version": "8.15",
                "pipeline_track": args.track,
                "max_polish_passes": int(args.max_polish_passes),
                "backend": backend,
                "executor_model": args.executor_model,
                "reviewer_model": args.reviewer_model,
                "genre": genre_id,
                "wave": args.wave,
                "agent_count": len(dispatched_entries),
                "topological_stages": manifest["topological_stages"],
                "manifest": str(manifest_path),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

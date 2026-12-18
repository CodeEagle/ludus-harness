# LUDUS-HARNESS v4.2 → v4.3：商业美术品味引擎、实机物理手感因果探针与双模型闭环派发架构
## (`08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md`)

> **v4.3 闭环升级说明**：本文档记录 v4.2 门禁体系基线；针对 Carbon 独立审核（`CARBON_AUDIT_REPORT_V42.md`）发现的全部 4 项 P0 与 10 项 P1 缺陷修复、电影/游戏 Look-Dev 美学栈（OKLCH、Notan/Movie Barcode、3D Hald-LUT/AgX、2D 法线 `_n.png`、Best-of-$N$）与确定性回放 Fuzzer / 6 帧 Contact Filmstrip，请参阅最新规范 [`09_LUDUS_HARNESS_V43_CINEMA_LOOKDEV_AND_OPEN_HARNESS.md`](09_LUDUS_HARNESS_V43_CINEMA_LOOKDEV_AND_OPEN_HARNESS.md)。

> **演进动因（`ludus_platformer_v4` v4.1 假阳性复盘）**：
> 在 v4.1 中，实机作品《烬羽回廊》（`reference_audit/ludus_platformer_v4/`）虽以 `verdict: "PASS", hard_block_count: 0` 通关，但人工肉眼验收与实玩暴露出两大系统性漏洞：
> 1. **美术品味被低级 CV 指标绕过**：廉价 SaaS 圆角胶囊按钮与顶部黑条 HUD、默认系统无衬线直铺、平庸单色细条 Boss 血条、主角/敌人/Boss/地砖/锯齿全挤在同一发白土黄色段（近 90%~99.9% 前景高光色陷入单一 30° 土黄区间）、超大粗糙 `radialGradient` 亮黄光球糊脸与顶部泛白雾带、单张静态 `hero_run.png` 木偶滑步；且 `ART_BIBLE.json` 与 `VLM-TASTE-GATE >= 8.0` 在 v4.1 代码中完全缺位。
> 2. **手感优化流于源码关键字空壳**：`game_feel_telemetry_verifier.py` 在无逐帧遥测时仅靠正则 grep `coyote`/`hitStop` 就放行；15 局 Bot 报告中 `max_shake_roll_deg` 全部为 `0` 却未被拦截；`blackbox_playtest_runner.mjs` 的 `probeInputToPixelLatency` 甚至在循环里主动调用 `window.arcade.step()` 绕过了真实 DOM 键盘事件到 `requestAnimationFrame` 主循环的真实延迟链路。

---

## 1. v4.2 新增门禁矩阵

| Gate ID | 校验模块 | 核心拦截目标 | 放行阈值 |
|---|---|---|---|
| **`ART-V42-01`** | `art_taste_and_bible_verifier.py` | 校验 `ART_BIBLE.json` 视觉圣经契约：`>=2` 商业参考、`palette_roles` 五角色色相/明度分离、`key_light_direction_deg`、Bruce Block 2–4 动态主轴、`diegetic_ui_spec`（禁 CSS 胶囊）、`animation_frame_plan` | 全部结构与色差约束满足 |
| **`ART-V42-02`** | `art_taste_and_bible_verifier.py` + `visual_cognitive_pacing_verifier.py` + `blackbox_playtest_runner.mjs` | CV 美术品味硬矩阵：主角色板 vs 敌群/地砖剥离 + 截图土黄单色泥浆检出、`anti_cheap_radial_glow_washout`（大光球糊脸）、`top_washout_band`（顶部泛白雾带）、三层 `anti_web_pill_chrome`（DOM + 源码 + 截图） | 0 项致命品味缺陷 |
| **`ART-V42-03`** | `art_taste_and_bible_verifier.py` | 反静态单帧木偶门禁：动作类主角核心移动必须具备 `>= 4` 帧序列切片（`hero_run_0..3.png`）或已核验宽幅多帧精灵条 | `hero_run_frames >= 4` |
| **`VLM-TASTE-GATE`** | `art_taste_and_bible_verifier.py` | 6 维 0–10 独立多模态美术总监盲审（支持 `--enable-vlm-critic` 调用 `agy --model gemini-4-carbon-high` 或 `--vlm-critic-cmd`；未开启外部调用时执行严格本地 CV Taste 6 维评分） | 外部 VLM `overall >= 8.0` & 单项 `>= 6.5` & 0 致命缺陷；本地 CV `>= 7.5` & 0 致命缺陷 |
| **`FEEL-V42-01`** | `game_feel_live_probe.py` + `game_feel_telemetry_verifier.py` | 封堵源码关键字假阳性后门；审计 `ablation_report.json` 阻断 `hits_landed > 0` 但 `max_shake_roll_deg == 0` 的震屏空壳；通过 Node 实机仿真跑通 8 项 3Cs & 战斗手感因果探针 | 8 项探针全 PASS + 非零 Roll 震屏 + 零遥测违例 |
| **`BLACKBOX-V4-02` (v4.2 强化)** | `blackbox_playtest_runner.mjs` | 删除 `probeInputToPixelLatency` 内的 `window.arcade.step()` 作弊调用，纯真实 DOM 键盘事件（移动/跳跃/攻击）经由 `rAF` 实测输入到像素帧延迟，并附加 `ui_chrome_audit` | `usedArcadeStepCheat === false` & `firstResponseFrame <= 6` |

---

## 2. `FEEL-V42-01` 八项确定性 Node 实机物理手感因果探针（`game_feel_live_probe.py`）

1. **`F1_ADSR_AND_IMPULSE`**：静止首帧输入右移 `|vx| > 0`；连点与斜向峰值速度 `<= 1.015 * sustainMax`。
2. **`F2_TURNAROUND_SNAP`**：满速反方向急刹归零帧数 `<= 6f` 或 `<= 0.70 * coast_stop_frames`。
3. **`F3_VARIABLE_JUMP_CUT`**：短按 `3f` 小跳截断 vs 长按 `22f` 满跳高度，要求 `0.25 <= short_h / full_h <= 0.75`。
4. **`F4_NON_NEWTONIAN_FALL`**：满跳下落耗时 / 上升耗时 `<= 0.80`。
5. **`F5_COYOTE_TIME_LIVE`**：走离悬崖边缘悬空第 `3f` 按跳必须成功起跳；第 `10f` 按跳必须被拒绝。
6. **`F6_JUMP_BUFFER_LIVE`**：干跑测得精确着地帧 `L` 后，在 `L - 3f` 预输入跳跃并松开，着地后 `<= 2f` 内自动起跳。
7. **`F7_COMBAT_ASYMMETRY_AND_CANCEL`**：主角轻击起手 `<= 4f`；主动/早收招窗口输入 `dash` 或连招真实打断收招；敌方 `telegraph >= 20f`。
8. **`F8_IMPACT_ENVELOPE_LIVE`**：空挥 3 次 `hitStopFrames === 0`；实打命中触发 `2..10f` 顿帧、真实非零相机 Roll 震屏（`abs(cameraShakeRollDeg) >= 0.15`）、准星偏移 `<= 0.05°`、且敌方触发真实击退或受击硬直/闪白。

---

## 3. 双模型（Neon 执行 / Carbon 盲审）派发与本地可移植 Runbook

v4.2 彻底清除所有 `/Users/lincoln.law`、`/Volumes/ORICO` 硬编码路径，全面支持本地 `Path.home()`、`sys.executable`、自动探测 `~/Library/Caches/ms-playwright` 与 `~/.cache/ms-playwright`。

### 3.1 使用 `agy-cli` 双模型派发（默认 Neon 执行 + Carbon 独立盲审收口）
```bash
python3 design_v2/orchestrator/ludus_multi_agent_dispatcher.py \
  --project-root ~/tasks/my_game_v42 \
  --project-tag ActionV42 \
  --genre platformer_action \
  --backend agy-cli \
  --executor-model gemini-4-neon-high \
  --reviewer-model gemini-4-carbon-high \
  --wave all \
  --game-prompt "横版动作恶魔城游戏：高对比度视觉层次与精准打击手感"
```

### 3.2 单独运行实机物理手感 8 项因果探针（Wave 1 签发前置自检）
```bash
python3 design_v2/verifiers/game_feel_live_probe.py \
  --sim-js ~/tasks/my_game_v42/tracks/wave1_toy_mechanics/sim_core.js \
  --genre platformer_action
```

### 3.3 运行 v4.2 终极总门禁（含美术品味、实机手感与可选 Carbon VLM 盲审）
```bash
PYTHONPATH=design_v2/verifiers python3 design_v2/verifiers/ludus_v4_gate.py \
  --project-root ~/tasks/my_game_v42 \
  --html ~/tasks/my_game_v42/dist/index.html \
  --genre auto \
  --require-wave1-lock \
  --require-art-taste \
  --require-live-feel-probe \
  --enable-vlm-critic \
  --vlm-model gemini-4-carbon-high \
  --inject-csp \
  --round 2 \
  --json-out ~/tasks/my_game_v42/audit/v42_gate_final_report.json
```

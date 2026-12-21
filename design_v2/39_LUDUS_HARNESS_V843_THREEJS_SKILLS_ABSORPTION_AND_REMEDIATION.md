# LUDUS-HARNESS `v8.43.0` — `threejs-game-skills` 体系吸收与统合架构修复规范

> **版本**：`v8.43.0`
> **前序诊断基准**：[`38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md`](./38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md)
> **架构铁律**：严格遵循 [`AGENTS.md`](../AGENTS.md) 三大铁律——零游戏特例硬编码、反 Goodhart 作弊夹具成对落地、公开仓库零敏感路径/密钥/版权摘录。

---

## 一、从 `majidmanzarpour/threejs-game-skills`（MIT）吸收的 7 项通用第一性原理能力

针对 `38_...` 自省报告揭示的 **“静态代码门禁严密，但实机截图复用、自评注水、VFX 过曝/NaN 黑块、缺乏确定性浏览器测试钩子”** 四大盲区，`v8.43.0` 将 `threejs-game-skills` 的高价值工程机制提炼为跨轨道通用套件与门禁：

| 上游模块 | 提炼的第一性原理机制 | 落地的 `ludus-harness` 文件与门禁 ID |
|---|---|---|
| `threejs-game-director` | 每次验收强制生成全新 `run_id` + 预声明 `(viewport, state)` 截图槽位（防复用旧图、防删失败状态）+ 仅输出 `SET/MISSING` 的资产凭证布尔探针 | `design_v2/verifiers/evidence_manifest_and_scorecard_gate.py` (`EVIDENCE-SCORECARD-V843-01`) |
| `threejs-gameplay-systems` | 代码前 3 份玩法契约（`design_brief` 5–30s 循环、`core_loop_contract` 五元组代码绑定、`encounter_plan` 20–60s 升降拍）+ `window.__THREE_GAME_TEST_HOOKS__` (`setSeed` / `setState` / `setPausedForScreenshot`) | `ludus_three_vfx_and_test_hooks_kit.js` + `evidence_manifest_and_scorecard_gate.py` |
| `threejs-aaa-graphics-builder` | 10 维 `0–3` 视觉评分卡（`Less-Basic` / `Premium` / `Showcase` 三档）+ 6 条一票否决红线（Auto-Fail） | `evidence_manifest_and_scorecard_gate.py:evaluate_visual_scorecard_10cat` |
| `threejs-qa-release` | 像素级自评证伪：`color_entropy_bits < 3.0`、`dominant_color_share > 0.60`、`edge_density < 0.04`、`luminance_contrast_255 < 60` 直接推翻虚高自评；新增 **梯度方向一致性 (`coherent_edge_ratio`)** 反噪点作弊护栏 | `evidence_manifest_and_scorecard_gate.py:measure_screenshot_falsification_metrics` |
| `threejs-aaa-vfx-builder` | 6 大铁律：先 3 阶明度造型再开高阈值 Bloom (`>=1.05`)、5 拍时间语法（含 `50–110ms` 命中前静默蓄力谷值 + 可任意拖拽无分配 `evaluateAt(t)`）、11 种反“旋转圆片” 3D 拓扑、双通道 `opaqueGroup`/`vfxRootGroup` 软深度交界、防 NaN 黑块 `safePow`/`safeNormalize`、峰值战斗预算（桌面 `<=45` / 移动 `<=20` Draw Calls，4 张共享程序纹理 `<=384px`/`<=256px`） | `design_v2/runtime/ludus_three_vfx_and_test_hooks_kit.js` + `design_v2/verifiers/threejs_vfx_and_diagnostics_gate.py` (`THREE-VFX-DIAG-V843-01`) |
| `threejs-game-ui-designer` & `threejs-debug-profiler` | 7 态完整 UI 状态机覆盖（`gameplay`、`pause`、`settings`、`fail_retry`、`win_milestone`、`loading`、`touch_controls`）+ `window.__THREE_GAME_DIAGNOSTICS__` 实时渲染指标导出 | `ludus_three_vfx_and_test_hooks_kit.js` + `threejs_vfx_and_diagnostics_gate.py` |
| `threejs-3d-generator` | 二进制 `.glb` 人形骨骼四肢链深度校验（手臂/腿部 `>= 3` 节骨骼，拦截单骨骼扭曲假腿）+ 动画轨破坏性缩放（`<0.25` 或 `>3.5`）与非根骨骼拉伸位移拦截 | `threejs_vfx_and_diagnostics_gate.py:audit_glb_limb_chain_and_clip_scale` |

---

## 二、`38_...` 深度自省暴露问题的逐项根治清单

1. **消除 `ai_and_arch_gate.py` 指数级正则回溯挂起（ReDoS）**：
   - 将 `Math.min` 时间步钳制检测中的 `(?:[^(),]*|\([^()]*\))+`（空匹配分支导致嵌套括号调用处触发 $O(2^N)$ 灾难回溯）收敛为线性确定性表达式 `(?:[^(),]|\([^()]*\))+`，实测复杂源码扫描耗时 `< 5ms`。
2. **消除 macOS Seatbelt 沙盒 `/Applications/...` `PermissionError` 崩溃**：
   - 在 `ludus/cli.py`、7 个 Foundry 构建器及回归测试中统一采用 `OSError` 安全包装的文件探测，受限沙盒环境下 `python3 -m ludus doctor` 与全套单测 100% 稳定运行。
3. **打通 `SKILL.md`、`ludus` CLI 与 `ludus_v6_triangulation_audit.py` 的全轨道统一路由**：
   - 版本统一升级至 `v8.43.0`（同步 `pyproject.toml`、`ludus/__init__.py`、根 `SKILL.md` 与 `skills/ludus-harness/SKILL.md`）。
   - `python3 -m ludus` 新增直通子命令：`cinematic-25d-gate`、`evidence-gate`、`three-vfx-gate`。
   - `CANONICAL_23_BOOKS_REGISTRY` 完整登记 `ludus_hd2d_three_kit.js`、`ludus_cinematic_25d_three_kit.js`、`ludus_action_timeline_kit.js`、`ludus_combat_fairness_kit.js`、`ludus_three_vfx_and_test_hooks_kit.js` 及对应门禁。
   - `ludus_v6_triangulation_audit.py` 原生激活 Track D-Web (`hd2d_html_threejs_diorama`) 与 Track E (`cinematic_25d_pixel_pbr`) 的 **Pillar 7** 引擎级门禁，并自动识别 `artifacts/evidence.json` 运行新鲜度与评分卡核验。
4. **根除跨门禁口径漂移与误报**：
   - `art_direction_v5_gate.py` 原生注册 `hd2d_html_threejs_diorama`，兼容 `palette_oklch` 与 `camera_and_scale.pitch_deg`。
   - `ludus_v6_triangulation_audit.py` 独立精灵扫描跳过 `*_orm.png`、`*_roughness.png`、`*_ao.png`、`*_depth.png` 与 `*_360_turnaround_8view.png` 展示联系表，并识别 `createPixelNoir3DActor` 实时 3D GLB 角色管线。
   - `cinematic_25d_gate.py` 改为递归扫描 `public/assets/**/*.glb` 与 `assets/**/*.glb`，不再因顶层道具 `.glb` 存在而漏检 `cast/*.glb` 角色资产。
   - `ux_audio_a11y_gate.py` 识别状态驱动式渐进引导（`onboarding_step` / `advanceOnboarding`），并将 `.wav` 母带削波与 Hodent 暗黑模式门禁无缝接入 `hd2d_godot_gate.py` 与 `hd2d_web_gate.py`。
   - `anim_motion_gate.py` 在保持重复静帧反作弊（`ANIM_STATIC_DUPLICATE_FRAMES`）100% 严格拦截的前提下，对已通过 `character_360_pipeline` 3D 生物力学验证的角色图集支持细腻呼吸待机与短促战术微动作。
   - `hd2d_rules/combat_and_commercial.py` Rules 67–72 解耦题材绑定：任何科幻/西幻/奇幻 JRPG 只要通过通用 `SECONDARY_GAMEPLAY_LOOPS` 声明并实现闭环副玩法，即可与国风民俗命名同等通过商业长线校验。

---

## 三、统一 CLI 速查（`v8.43.0`）

```bash
# 1. 环境、依赖、套件与测试总盘自检
python3 -m ludus doctor --json

# 2. 同步零 CDN Web / Three.js 运行时套件（含 ludus_three_vfx_and_test_hooks_kit.js）
python3 -m ludus sync-web-kits --web-dir <project>

# 3. 23 本经典著作 + 引擎原生 Pillar 7 闭环三角审计
python3 -m ludus audit --project-root <project>

# 4. Track E Cinematic 2.5D Pixel-Noir 门禁 & Three.js AAA VFX/测试钩子门禁
python3 -m ludus cinematic-25d-gate --project-root <project> --strict
python3 -m ludus three-vfx-gate --project-root <project> --strict --require-hooks-and-ui

# 5. 新鲜 run_id 证据清单 + 10 维视觉评分卡像素证伪门禁
python3 -m ludus evidence-gate --manifest <project>/artifacts/evidence.json --project-root <project>
```

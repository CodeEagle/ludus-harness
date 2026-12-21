# 38 · LUDUS-HARNESS `v8.43` 统合深水区自省报告：23 本经典书籍 ↔ 多轨统合底座 ↔ 四款实机游戏三方对齐诊断

- **基线版本**：`ludus-harness` `HEAD = 57dd875`（合并于 `ba2e6be` `v8.42.1` 之上，`ludus/__init__.py` 当前标称 `__version__ = "8.42.1"`）
- **诊断性质**：只读全景盘点 + 跨仓库门禁实测 + 反 Goodhart 架构自省（零源码篡改、零外部游戏仓库改动）
- **实测样本**：
  1. `ludus-harness/demos/cinematic_25d_spike`（Track E 原型技术验证切片，Vite + TypeScript + Three.js）
  2. `neon-echo-25d`（`HEAD = 26d99a3`，Track E 赛博黑色电影 2.5D 动作横版实机项目）
  3. `liaozhai-hd2d-chronicles`（`HEAD = 6a398b6`，Track D Godot 4 长篇国风志怪 HD-2D JRPG 实机项目）
  4. `painted-skin-chronicles`（`HEAD = a23dab1`，Track D Godot 4 早期垂直切片 HD-2D JRPG 实机项目）

---

## 执行摘要：六个必须直面的硬核真相

在 `57dd875` 将 **Cinematic 2.5D Pixel-Noir 运行时 + 连续 3D GLB 转 360° 像素铸造管线 + Look-Dev/生物力学/水洼反射门禁** 合并进 `ba2e6be`（`v8.42.1` HD-2D WebGL2 & Godot 4.8 体系）之后，`ludus-harness` 已经成长为一个拥有 **18 套 Web Runtime Kits、31 个 Godot 4 核心组件（12 `.gd` + 19 `.gdshader`）、28 个 Python Foundry 铸造模块、41 个顶层 Verifier 门禁（外加 10 个规则子模块）以及 50 组单测文件（394 个测试用例）** 的重型游戏工程底座。

然而，只读运行全部门禁并交叉比对四款实机项目的源码与资产后，实测数据揭示了六个不能粉饰的结构性真相：

1. **物理文件“合仓”已完成，但控制面与审计总线“未接线”**：`57dd875` 新增的 Track E 运行时、铸造管线与 12+ 个专项门禁，尚未写入 `SKILL.md`、`ludus/cli.py` 与 `CANONICAL_23_BOOKS_REGISTRY`；甚至连提交标题（`feat(v8.16)`）与底座主版本（`v8.42.1`）都处于双线叙事割裂状态。
2. **主审计入口存在致命正则灾难性回溯（ReDoS）与沙箱越界崩溃**：对 `demos/cinematic_25d_spike` 或 `neon-echo-25d` 直接执行 `python3 -m ludus audit`，会在 `design_v2/verifiers/ai_and_arch_gate.py:53` 的嵌套量词正则 `(?:[^(),]*|\([^()]*\))+` 处触发 $O(2^N)$ 指数级回溯（CPU 100% 永久挂起）；而在受限沙箱环境下运行 `python3 -m ludus doctor`，会在 `ludus/cli.py:54` 探测系统级二进制路径时因未捕获 `PermissionError` 直接崩溃退出。
3. **“Kit 已抽取、实机未引用”的空转悖论**：全局检索证实，`demos/cinematic_25d_spike/src` 与 `neon-echo-25d/src/render` 对 `ludus_cinematic_25d_three_kit.js` 的实际 `import` 次数均为 **0**。`neon-echo-25d` 虽然在 `vendor/ludus-runtime/` 中拷贝了该文件，但其真实渲染跑在项目内自维护的 98.3 KB `src/render/CinematicPipeline.ts`（已进化至 `1280×720` Native-HD、`64³ Data3DTexture` 体积雾 LUT、GTAO、Tile-Dilated Scatter-as-Gather 近景散景与三层镜头雨滴折射），反超了 Harness 内的 `85.1 KB` `640×360` Kit——形成了**“游戏单飞进化、底座快照滞后”**的倒挂。
4. **专项门禁全绿，不等于总审计通过（门禁间契约互相打架）**：
   - `neon-echo-25d` 跑 `cinematic_25d_gate.py` 拿到了 **5/5 子门禁全绿（0 违规）**，且 49 名角色的 `*_pipeline_manifest.json` 全部通过 `character_360_pipeline.py`；但跑 `ludus_v6_triangulation_audit.py --strict`（内存修复 ReDoS 后）却报出 **FAIL（1/6 支柱通过，1,032 项 Issue）**——根源是 `character_360_pipeline` 产出的呼吸待机位移（`max_d_bar = 0.580 texel`）低于旧门禁 `ANIM-MOTION-V72-01` 的 `0.75 texel` 阈值、`ludus.art_bible.v2` 的 `palette_oklch` 字段不被 `art_direction_v5_gate.py`（要求 `palette_60_30_10`）识别，且精灵目录扫描器误把 `*_orm.png` 与 `*_360_turnaround_8view.png` 当作独立角色立绘审计。
   - `liaozhai-hd2d-chronicles` 跑 `hd2d_godot_gate.py --strict --commercial --long-form` 拿到了 **76 条规则全绿（0 Issue、0 Warning）**；但跑 `ludus_v6_triangulation_audit.py --strict` 却在 Pillar 3 **FAIL（6 项 WAV 直流偏置超标，如 `sfx_erhu_dramatic_slide.wav` `|DC|=0.005754 > 0.0010`）**，且缺失 `north_star_style_frame.png` 与 `SPACE_TIME_LOCK.json`。
5. **通用门禁已出现违反 `AGENTS.md` 铁律一的“单一游戏特性清单过拟合”**：`hd2d_rules/combat_and_commercial.py` 的 Rules 63–72 将茶道（`TEA_CEREMONY_CATALOG`）、占星（`STAR_CHART_DIVINATIONS`）、雕版印书（`WOODBLOCK_FOLIO_CATALOG`）、灯谜（`LANTERN_RIDDLE_CATALOG`）、灵田蚕桑（`SPIRIT_HOMESTEAD_CROPS`）、皮影戏曲（`SHADOW_PUPPET_REPERTOIRE`）写进了通用 Godot HD-2D 门禁；同时 `neon-echo-25d` 为满足阵容多样性门禁在 `asset_vault` 中堆砌了 45 名高规格展示角色（20+ 动作、3 套服装），但真正在 `sim_core.js` 里参战的 3 类敌人（`enforcer`、`marksman`、`warden`）却只有 7 个动作切片，恰恰触发 `CAST_SHALLOW_REPERTOIRE` 违规。
6. **Pillar 6（数值经济、Lanchester 战损与关卡拓扑图论）在四款实机游戏中实测覆盖率为 0/4**：四款游戏无一在 `SPACE_TIME_LOCK.json` 中填写 `cost_curve`、`payoff_matrix`、`lanchester_encounters`、`verb_object_matrix`、`feedback_loops` 或 `level_topology`，导致 **B02（Sylvester）、B20（Schreiber & Romero）、B21（Adams & Dormans）** 在全部四个实机项目中均处于 `SKIPPED_MISSING_ARTIFACT` 状态。

---

## 一、新版统合 Harness 架构版图与“双轨并存”真相

### 1.1 `HEAD = 57dd875` 全景资产与工具链盘点

通过运行 `ludus doctor --json` 与工作树精确清点，当前仓库真实家底如下：

| 维度 | 数量 / 体量 | 核心组成与工程定位 | 实测健康度 |
|---|---|---|---|
| **主控 CLI 与包入口** | `ludus/` 3 文件 (`__init__.py`, `__main__.py`, `cli.py`) | `__version__ = "8.42.1"`；提供 `doctor`、`sync-godot-kits`、`sync-web-kits` 及 8 个子命令透传 | 宿主环境 `ok: true`；受限沙箱下 `_probe_binary` 未捕获 `PermissionError` 会崩溃 |
| **Web Runtime Kits** | `18` 个 `.js` + `1` 个 `.d.ts`（共 `948 KiB`） | 通用微内核（`engine_core` / `game_feel` / `vfx` / `audio_feel` / `adaptive_bgm` / `onboarding` / `one_hand_input` / `ai_steering` / `economy_balance` / `living_character` / `skeletal_2d` / `diorama_lighting` / `agx` / `sprite_normal_rim`）+ `ludus_hd2d_three_kit.js` (`115.5 KB`) + `57dd875` 新增 `ludus_cinematic_25d_three_kit.js` (`85.1 KB`)、`ludus_action_timeline_kit.js` (`15.6 KB`)、`ludus_combat_fairness_kit.js` (`22.5 KB`) | **模块制式分裂**：17 个旧 Kit + 动作/公平 Kit 为 UMD/IIFE，唯独 `ludus_cinematic_25d_three_kit.js` 为纯 ESM `export` |
| **Godot 4 Runtime Kits** | `12` 个 `.gd` + `19` 个 `.gdshader` | 覆盖 `HD2DSceneHelpers`、`HD2DWorldBuilder`、`HD2DAnimatedActor`、`HD2DCombatVFX`、`HD2DParticleVFXKit`、`HD2DWeatherManager`、`HD2DJRPGCampaignKit`、微距倾角景深、屋顶/前墙剖切、水洼平面反射与魔法阵着色器 | `liaozhai-hd2d-chronicles` `31/31` SHA-256 完全同步；`painted-skin-chronicles` 缺失 `25` 个、漂移 `6` 个 |
| **Foundry 铸造管线** | `23` 个顶层 `.py` + `5` 个子模块 `.py` + `vendor/quaternius_ual_cc0` (`3.9 MiB`，总计 `8.0 MiB`) | 2D/HD-2D 铸造（`blender_hd2d_craft_primitives.py`、`blender_hd2d_clearance_probe.py`、`hd2d_pixel_art_purifier.py`、`godot_headless_builder.py`、`hd2d_spriteframes_foundry.py`）+ `57dd875` 新增 3D-to-Pixel 管线（`character_360_pipeline.py`、`scene_prop_360_pipeline.py`、`gltf_character_foundry.py`、`blender_character_glb_exporter.py` 及 `mesh/continuous_body_mesher.py`、`mesh/garment_layers.py`、`rig/humanoid_rig_builder.py`、`rig/contact_ik_solver.py`、`pixel/cluster_quantizer.py`） | 纯 Python + NumPy + Pillow + 可选 Blender Headless 架构扎实，但与 Track D/D-Web 尚未互通 |
| **Verifier 审计门禁** | `41` 个顶层 `.py` + `10` 个规则子模块 + `1` 个 `.mjs`（共 `9.2 MiB`） | `ludus_v6_triangulation_audit.py` 总审计器、`hd2d_godot_gate.py`（76 规则）、`hd2d_web_gate.py`（19 规则）、`hd2d_world_clearance_and_stage_gate.py`、`cinematic_25d_gate.py` 及 `57dd875` 新增 10+ 个视觉/生物力学/水洼/前景门禁 | `ai_and_arch_gate.py:53` 含致命 ReDoS；多门禁阈值与文件命名过滤不一致 |
| **自动化回归测试** | `50` 个 `test_*.py`（`design_v2` 49 + `design` 1，共 `394` 用例） | 含正例、Anti-Goodhart 作弊反例及 Node VM 跨语言契约测试 | 纯 Python `361` 用例全通；`25` 个调 `node` 的用例未加 `shutil.which("node")` 跳过保护；`1` 个 CLI 用例在受限沙箱触发 `PermissionError` |
| **仓库附属原型与样张** | `demos/cinematic_25d_spike` (`464 KiB`, `9,825 LOC`) + `showcase/` (`3.4 MiB`) | `57dd875` 直接合入主仓的早期 TypeScript 渲染验证原型及收敛截图 | `demos/cinematic_25d_spike` 自身已无法通过 `cinematic_25d_gate.py` 与 `audit` |

### 1.2 “5 + 1”条视觉与工程轨道的定位、共享内核与边界

统合后的 `ludus-harness` 实际上承载了 **5 条在册轨道 + 1 条新合入未登记轨道（Track E）**：

| 轨道代号 | `ART_BIBLE` 轨道标识 | 目标体验北极星 | 渲染与物理底座 | 专属 Foundry 管线 | 主门禁入口 |
|---|---|---|---|---|---|
| **Track A** | `layout_guided_painted` | *Hades* / *Hollow Knight* / *Streets of Rage 4* 手绘高精 2D | HTML5 Canvas2D / WebGL + 骨骼/呼吸形变（`ludus_skeletal_2d_kit.js`、`ludus_living_character_kit.js`） | `layered_anatomy_rig_foundry.py`、`cel_spritesheet_slicer.py`、`layered_scene_foundry.py` | `art_direction_v5_gate.py` + `composition_and_silhouette_gate.py` |
| **Track B** | `pure_stylized_25d_procedural` | * Monument Valley* / *Inside* / *TUNIC* 程序化立体微缩景观 | Three.js / Canvas PBR + `ludus_diorama_lighting_kit.js` + `agx_tonemap_canvas_webgl.js` | `normal_depth_foundry.py`、`svg_vector_art_foundry.py` | `art_direction_v5_gate.py` + `readability_25d_gate.py` |
| **Track C** | `integer_grid_pixel` | *Celeste* / * Katana ZERO* 严格整数网格像素艺术 | 整数倍视口缩放 Canvas2D / WebGL（严禁亚像素旋转撕裂） | `cel_spritesheet_slicer.py`、`hd2d_pixel_art_purifier.py` | `north_star_fidelity_gate.py:audit_integer_pixel_grid` |
| **Track D** | `hd2d_3d_pixel_diorama` | *Octopath Traveler II* / *Dragon Quest III HD-2D* 商业长篇 JRPG | **Godot 4.3+ Forward+**（`12` `.gd` + `19` `.gdshader`：3D 粗砺体素/木石微缩模型 + 8 向 `Alpha-Cut` 像素立牌 + 倾角移轴 DoF + 屋顶剖切 + 无空气墙 `CharacterBody3D`） | `blender_hd2d_craft_primitives.py`、`blender_hd2d_clearance_probe.py`、`hd2d_spriteframes_foundry.py`、`godot_headless_builder.py` | `hd2d_godot_gate.py` (Rules 1–76) + `hd2d_world_clearance_and_stage_gate.py` |
| **Track D-Web** | `hd2d_html_threejs_diorama` | 零构建单页/轻量 Web 端纯正 HD-2D 微缩沙盘 | **HTML5 + Three.js WebGL2**（`ludus_hd2d_three_kit.js` v8.42.1：`DepthTexture` 物理移轴 DoF + Laplacian 沟槽 SSAO + 半分辨率 Bloom + AgX + `renderOrder=12` Opaque 镂空金边剪影 + `moveAndSlide3D`） | `hd2d_pixel_art_purifier.py`、`blender_hd2d_craft_primitives.py` | `hd2d_web_gate.py` (Rules 1–19) + `hd2d_world_clearance_and_stage_gate.py` |
| **Track E（新合入）** | 文档称 `cinematic_25d_pixel_noir`，代码检测器称 `cinematic_25d_pixel_pbr` | *The Last Night* / *REPLACED* 赛博黑色电影 2.5D 像素横版动作 | **Vite/TS + Three.js WebGL2**（`ludus_cinematic_25d_three_kit.js`：实时 3D 骨骼 GLB 离屏正交低分像素化 + 4 通道 PBR/法线/自发光/ORM 受光立牌 + 真实倒置相机水洼平面反射 + 半分辨率丁达尔体积聚光灯 + 变形宽银幕横拉眩光 + 双时钟顿帧残影） | `character_360_pipeline.py`、`scene_prop_360_pipeline.py`、`gltf_character_foundry.py`（连续人体放样网格 + 阻尼最小二乘接触 IK + OKLab 聚类像素量化 + 内向 Selout） | `cinematic_25d_gate.py` + `planar_puddle_reflection_gate.py` + `cinema_lookdev_gate.py` + `lookdev_ablation_and_purity_gate.py` |

**共享微内核边界**：所有 Web 轨道（Track A / B / C / D-Web / E）在设计上共享同一层 **纯确定性模拟与体验微内核**——即 `ludus_engine_core_kit.js`（固定步长与确定性 PRNG）、`ludus_action_timeline_kit.js`（整数帧启动/持续/硬直与 Root-Motion 扭曲）、`ludus_combat_fairness_kit.js`（攻击令牌协调与 250ms 人类反应延迟 C-BOT 验证）、`ludus_game_feel_kit.js`、`ludus_audio_feel_kit.js`、`ludus_adaptive_bgm_kit.js`、`ludus_onboarding_kit.js` 与 `ludus_economy_balance_kit.js`。Track D（Godot 4）则在 GDScript 侧平行复刻了对应的套件（如 `hd2d_combat_vfx.gd`、`hd2d_jrpg_campaign_kit.gd`）。

### 1.3 `57dd875` 合并后尚未打通的 8 处真实接线缺口（逐一点名）

1. **Agent 认知主入口 `SKILL.md` 与 `skills/ludus-harness/SKILL.md` 完全缺失 Track E**：
   - 两份 `SKILL.md`（内容一致，仅相对链接前缀不同）停留在 `v8.42.1` 的 5 轨表格（Track A / B / C / D / D-Web），**全文 0 次提及** `cinematic_25d_pixel_noir`、`ludus_cinematic_25d_three_kit.js`、`ludus_action_timeline_kit.js`、`ludus_combat_fairness_kit.js`、`character_360_pipeline.py`、`scene_prop_360_pipeline.py` 或 `cinematic_25d_gate.py`。新接入的编码 Agent 阅读 `SKILL.md` 时根本不知道这套 3D-to-Pixel 管线和 2.5D 电影级运行时的存在。
2. **统一 CLI `ludus/cli.py` 路由断层与同步目录错位**：
   - `PASSTHROUGH_SCRIPTS` 仅注册了 8 个命令（`godot-build`、`godot-gate`、`hd2d-web-gate`、`world-check`、`parity`、`audit`、`dispatch`、`v4-gate`），**未接入** `cinematic-25d-gate`（`cinematic_25d_gate.py`）、`char-360`（`character_360_pipeline.py`）、`prop-360`（`scene_prop_360_pipeline.py`）、`char-glb`（`blender_character_glb_exporter.py`）或 `lookdev-gate`。
   - `ludus sync-web-kits` 硬编码同步目标为 `<project>/vendor/ludus/` 且只匹配 `*.js`（漏掉 `ludus_cinematic_25d_three_kit.d.ts`），而 Track E 实机项目 `neon-echo-25d` 实际存放路径为 `vendor/ludus-runtime/`，导致 `ludus sync-web-kits --check` 无法直接校验现有 Track E 项目，且 `neon-echo-25d` 中已有 **7 个基础 Kit 发生版本漂移**（`adaptive_bgm`、`audio_feel`、`economy_balance`、`game_feel`、`onboarding`、`one_hand_input`、`vfx`）。
3. **23 本书总审计器 `ludus_v6_triangulation_audit.py` 与新模块完全脱钩**：
   - `CANONICAL_23_BOOKS_REGISTRY` 既未登记 `ba2e6be` 的 `ludus_hd2d_three_kit.js` / `hd2d_web_gate.py` / `hd2d_world_clearance_and_stage_gate.py`，也未登记 `57dd875` 的 `ludus_cinematic_25d_three_kit.js` / `ludus_action_timeline_kit.js` / `ludus_combat_fairness_kit.js` 及 `cinematic_25d_gate.py` 等 10 余个新门禁。
   - `run_v6_triangulation_audit()` 仅为 Godot 项目挂载了专属的 `Pillar 7 (HD-2D 3D-Pixel Diorama & Steam Readiness)`，对 **Track D-Web（`hd2d_web_gate`）和 Track E（`cinematic_25d_gate`）均无原生 Pillar 7 挂载**。
4. **版本号叙事倒挂与 `design_v2/` 文档编号严重撞车**：
   - 提交历史中，`de723e7` (`v8.40.0`) -> `f0794ec` (`v8.41.1`) -> `ba2e6be` (`v8.42.1`) 之后，合入的 `57dd875` 却命名为 `feat(v8.16): merge Cinematic 2.5D Pixel-Noir runtime kit...`，且 `ludus_cinematic_25d_three_kit.js` 导出 `LUDUS_CINEMATIC_25D_KIT_VERSION = '8.16.0'`，`ludus/cli.py` 顶部文档字符串仍写着 `v8.41`，`ludus/__init__.py` 停在 `8.42.1`。
   - `design_v2/` 存在 **3 组同号前缀撞车** 与 **5 组跨支线版本号重名**：
     - `19_LUDUS_HARNESS_V67_MULTI_BIOME_AND_DIORAMA_CLEARANCE.md` vs `19_LUDUS_HARNESS_V72_CINEMATIC_25D_AND_VISUAL_LOOP.md`
     - `20_LUDUS_HARNESS_V68_8DIR_ANIMATION_AND_DYNAMIC_CAST.md` vs `20_LUDUS_HARNESS_V83_CHARACTER_360_PIPELINE_AND_25D_DEPTH.md`
     - `21_LUDUS_HARNESS_V70_OCTOPATH_PBR_VOLUMETRICS_AND_ARCHITECTURE.md` vs `21_LUDUS_HARNESS_V815_CINEMATIC_25D_RUNTIME_AND_CLEANROOM_LOOP.md`
     - 同一版本号在不同支线指代完全不同的功能：如 `V72`（`19_...V72` 2.5D 视觉循环 vs `23_...V72` Godot 零空气墙物理）、`V83`（`20_...V83` 360° 角色管线 vs `25_...V83` Godot 镜头剖切）、`V815`（`21_...V815` Cinematic 2.5D Kit vs `32_...V815` 模块化 CLI）。
5. **轨道枚举名与 `ART_BIBLE.json` Schema 双重分裂**：
   - 设计文档 `21_...V815.md` 与 `neon-echo-25d/ART_BIBLE.json` 的 `style_profile` 使用 `"cinematic_25d_pixel_noir"`，而 `art_direction_v5_gate.py:detect_visual_medium_track` 返回的是 `"cinematic_25d_pixel_pbr"`。
   - Track E 采用 `"schema": "ludus.art_bible.v2"` 并将色板声明为 `palette_oklch`，但主审计器 Pillar 1 调用的 `art_direction_v5_gate.py` 仍强制检查 v1 字段 `palette_60_30_10`，导致合规的 Track E 项目在 `--strict` 下必报 `MISSING_PALETTE_60_30_10_RESTRAINT`。
6. **ESM vs UMD 模块制式分裂与“死拷贝（Dead Vendoring）”**：
   - `ludus_hd2d_three_kit.js`、`ludus_action_timeline_kit.js`、`ludus_combat_fairness_kit.js` 均采用 UMD 包装（同时支持浏览器 `<script>` 全局挂载、CommonJS `require` 与 Vite 打包），唯独 `ludus_cinematic_25d_three_kit.js` 使用裸 ESM `export`，无法在零构建单 HTML 项目中直接通过传统 `<script src>` 加载。
   - 更严峻的是，`demos/cinematic_25d_spike` 和 `neon-echo-25d` 均**未导入** `ludus_cinematic_25d_three_kit.js`，各自维护了一套私有的 `CinematicPipeline.ts`（分别为 `30.7 KB` 与 `98.3 KB`），意味着 `ludus_cinematic_25d_three_kit.js` 目前尚无任何一个实机项目真正通过 `import` 驱动其完整主循环。
7. **工具链健壮性缺陷（ReDoS 死循环 + 沙箱 `PermissionError` + `node` 路径假设）**：
   - `design_v2/verifiers/ai_and_arch_gate.py:53` 的 `dt` 钳制检测正则 `r"Math\.min\s*\(\s*(?:0?\.(?:0\d+|10*)\b\s*,|(?:[^(),]*|\([^()]*\))+\s*,\s*0?\.(?:0\d+|10*)\b\s*\))"` 中，`[^(),]*` 可匹配空串且被外层 `+` 包裹，遇到 `CinematicPipeline.ts` 中任何形如 `Math.min(spotlights.length, MAX_VOL_SPOTS)` 的非 `0.1` 表达式即陷入 $O(2^N)$ 灾难性回溯。
   - `ludus/cli.py:54`、`godot_headless_builder.py:319`、`character_360_pipeline.py:102`、`scene_prop_360_pipeline.py:424` 在探测系统应用目录二进制时直接调用 `Path(cand).is_file()` 而未包裹 `try ... except OSError:`，在 macOS Seatbelt 等受限 Agent 沙箱中直接抛出 `PermissionError` 中断执行。
8. **主仓体积与边界卫生隐患（`demos/` 与 `vendor/quaternius_ual_cc0`）**：
   - `demos/cinematic_25d_spike`（`464 KiB`、`9,825 LOC`）作为早期探索性 TypeScript 原型留在 `ludus-harness` 主仓内，不仅没有复用任何 `ludus_*_kit.js`，自身跑 `cinematic_25d_gate.py` 还会报出 5 项严重违规（无实时 3D 角色管线、无水洼平面反射、无 `.glb` 资产），极易误导新 Agent 将其当作标准参考模板。
   - `design_v2/foundry/vendor/quaternius_ual_cc0/`（`3.9 MiB` CC0 骨骼动作库 `.gltf` + `.bin`）与 `showcase/`（`3.4 MiB` 历史验证截图）直接混存于核心包目录，缺乏清晰的资产包分层或按需拉取说明。

---

## 二、23 本经典书籍 ↔ 新版统合 Harness 全量对齐矩阵（诚实三档评估）

严格对照 `CANONICAL_23_BOOKS_REGISTRY` 登记的 **B01–B23** 二十三本游戏工程、美术、动画与音频经典著作（仅核对原理到代码/门禁的工程转化，零版权正文摘录），当前真实落地深度分为以下三档：

- **第一档 `[已硬闭环]`（7 本）**：具备通用 Runtime Kit + Foundry/DSP 工具 + **防作弊（Anti-Goodhart）像素/波形/状态哈希实测门禁** + 至少 1 款实机项目跑通验证。
- **第二档 `[已落地但割裂在单一轨道]`（11 本）**：已有高质量代码与门禁落地，但能力被锁死在 Track E 或 Track D/D-Web 单一轨道内（或因跨门禁阈值打架尚未形成跨轨合力）。
- **第三档 `[仍停留在纸面或易被“应试绕过”]`（5 本）**：虽有计算模块或门禁函数，但因实机项目 `0/4` 接入对应契约字段，或门禁仅靠正则匹配函数名/表面关键词，极易被空壳代码绕过。

### 2.1 B01–B23 逐本对齐总表

| 编号 | 经典书目（作者 / 年份） | 核心工程原理转化 | 当前 Runtime / Foundry 载体 | 当前 Verifier 门禁载体 | 四款实机验证覆盖度 | 诚实分档 |
|---|---|---|---|---|---|---|
| **B01** | *The Art of Game Design, 3e* (Jesse Schell, 2020) | 体验透镜三角校验、核心循环清晰度、玩家心理预期与反馈闭环 | `ludus_onboarding_kit.js`、`ludus_economy_balance_kit.js` | `ludus_v6_triangulation_audit.py`、`game_feel_live_probe.py` | 4/4 触发（但均停留在 `WARN`/`FAIL`，无一全支柱闭环） | **[已落地但割裂在单一轨道]** |
| **B02** | *Designing Games* (Tynan Sylvester, 2013) | 动词×宾语优雅度矩阵（交互涌现比）、情绪触发器与同心圆依赖卫生 | `ludus_economy_balance_kit.js` | `balance_and_level_gate.py` (`audit_verb_object_elegance_and_scale` / `audit_cascading_certainty_and_concentric_hygiene`) | **0/4 实机覆盖**（4 款游戏全部缺失 `verb_object_matrix` 与 `dependency_stack` -> `SKIPPED`） | **[仍停留在纸面或易被“应试绕过”]** |
| **B03** | *A Game Design Vocabulary* (Anthropy & Clark, 2014) | 核心动词语法可读性、安全教学房间→高压挑战递进、负反馈明确性 | `ludus_onboarding_kit.js`、`ludus_audio_feel_kit.js` (`playRejectTing`) | `ux_audio_a11y_gate.py`、`balance_and_level_gate.py` | Web/Godot 仅做符号名正则检查；`verb_object_matrix` 0/4 接入 | **[仍停留在纸面或易被“应试绕过”]** |
| **B04** | *Practical Game Design, 2e* (Kramarzewski & De Nucci, 2023) | Lanchester 平方律遭遇战战损模拟、MBT 五层属性金字塔账本、长线留存系统 | `ludus_economy_balance_kit.js` (`simulateLanchesterAttrition` / `deriveMbtFiveTierStats`)、`hd2d_jrpg_campaign_kit.gd` | `balance_and_level_gate.py` (`audit_lanchester_encounter_balance` / `audit_mbt_five_tier_stat_ledger`)、`hd2d_godot_gate.py` | 仅 `liaozhai` 通过 Godot `exp_level_curve` 间接覆盖；Lanchester 与 MBT 账本在 4 款游戏中 **0/4 接入** | **[仍停留在纸面或易被“应试绕过”]** |
| **B05** | *A Playful Production Process* (Richard Lemarchand, 2021) | 同心圆生产纪律、垂直切片零报错自检门禁、防功能蔓延（Anti-Feature-Creep） | `ludus_engine_core_kit.js`、`godot_headless_builder.py` | `source_bound_selftest_gate.py`、`hd2d_godot_gate.py` (Rules 6, 73–75) | Track D 编译导出与自检扎实；但 Rules 63–72 自身陷入特性清单膨胀，背离同心圆克制精神 | **[已落地但割裂在单一轨道]** |
| **B06** | *The Gamer's Brain, 2e* (Celia Hodent, 2026) | 工作记忆 $\le 3$ 块情境教学、韦伯-费希纳输入曲线、色盲安全与反暗黑模式 | `ludus_onboarding_kit.js`、`ludus_one_hand_input.js` | `ux_audio_a11y_gate.py`、`viewport_adaptation_gate.py`、`oklch_palette_engine.py` | `ux_audio_a11y_gate` 强绑定 `createContextualOnboarding` 函数名，误判 `neon-echo-25d` 原生四步动作教学 | **[已落地但割裂在单一轨道]** |
| **B07** | *Game Feel* (Steve Swink, 2009) | 输入响应包络（60Hz 首帧冲量、土狼时间、预输入、短跳截断、双时钟顿帧与非对称重力） | `ludus_game_feel_kit.js`、`ludus_action_timeline_kit.js`、`ludus_cinematic_25d_three_kit.js` (`DualClockCoordinator`) | `game_feel_live_probe.py`、`fighting_2d_feel_probe.py`、`cinematic_25d_gate.py` (`CIN25D-DUAL-CLOCK-GHOST-01`) | **硬闭环**：`neon-echo-25d` 实测 83ms 土狼时间、100ms 预输入、2.8× 下落重力与双时钟顿帧 | **[已硬闭环]** |
| **B08** | *Game Anim, 2e* (Jonathan Cooper, 2021) | 游戏动作三阶段帧表、Root-Motion 位移扭曲对齐、宽容判定框、8 向移动与接触 IK | `ludus_action_timeline_kit.js` (`warpedRootDelta`)、`contact_ik_solver.py`、`hd2d_animated_actor.gd` | `anim_biomechanics_gate.py`、`fighting_2d_feel_probe.py`、`hd2d_godot_gate.py` (Rules 12, 17, 19) | Track E 有 3D 骨骼 + 接触 IK + Root-Motion 扭曲；Track D 有 8 向步幅校验，但两套管线完全未打通 | **[已落地但割裂在单一轨道]** |
| **B09** | *The Animator's Survival Kit* (Richard Williams, 2001) | 非均匀帧间隔（预备/爆发/保持）、步态反向骨盆重心起伏、腾空上升/下落姿态分化与落地缓冲 | `gltf_character_foundry.py`、`humanoid_rig_builder.py`、`ludus_living_character_kit.js` | `actor_craft_and_airborne_gate.py` (`AIRBORNE-ARC-PHASE-01`)、`anim_biomechanics_gate.py`、`anim_motion_gate.py` | Track E 已实现关节角度与重心物理审计，但与旧 `anim_motion_gate` 阈值冲突导致 69 套图集在总审计报错 | **[已落地但割裂在单一轨道]** |
| **B10** | *Elemental Magic, Vol. 1* (Joseph Gilland, 2009) | 负空间侵蚀消散、能量体积感、受击闪白 $\le 3$ 帧上限、角色遮挡预算与多层粒子 | `ludus_vfx_kit.js`、`hd2d_particle_vfx_kit.gd`、`hd2d_vfx_particle.gdshader` | `vfx_and_style_gate.py` (`audit_gilland_vfx_stagecraft`)、`hd2d_godot_gate.py` (Rule 18) | `liaozhai` 通过 SDF 粒子栈；`neon-echo-25d` 被精准抓出 `>=7` 帧过长白闪与缺少负空间侵蚀信号 | **[已落地但割裂在单一轨道]** |
| **B11** | *The Visual Story, 3e* (Bruce Block, 2020) | 近/中/远三层景深空间分离、明度对比集中度、60-30-10 色彩克制与宽银幕构图节奏 | `ludus_hd2d_three_kit.js`、`ludus_cinematic_25d_three_kit.js`、`CinematicPipeline.ts` | `cinema_lookdev_gate.py`、`readability_25d_gate.py`、`foreground_craft_gate.py`、`visual_cognitive_pacing_verifier.py` | **硬闭环**：像素级明度层次、前景遮挡率、散景分离与消融实验门禁（`lookdev_ablation_and_purity_gate`）完备 | **[已硬闭环]** |
| **B12** | *The Game Audio Tutorial* (Stevens & Raybould, 2011) | 组合音效防机关枪效应（音高/增益微扰、并发声部窃取）、冲突强度驱动自适应混音与闪避（Ducking） | `ludus_audio_feel_kit.js`、`ludus_adaptive_bgm_kit.js` | `ux_audio_a11y_gate.py`、`hd2d_godot_gate.py` (Rules 8, 56) | Web 与 Godot 均有运行时与门禁覆盖，`liaozhai` 与 `neon-echo-25d` 均实现冲突强度自适应混音 | **[已落地但割裂在单一轨道]** |
| **B13** | *The Complete Guide to Game Audio, 3e* (Aaron Marks, 2017) | 母带级 `.wav` 音频工程卫生：零削波失真、直流偏置 $|DC| \le 0.001$、首尾零交叉防爆音与有效动态范围 | `ludus_audio_feel_kit.js`、音频资产构建脚本 | `ux_audio_a11y_gate.py:audit_wav_mastering_dsp` | **硬闭环（真抓实弊）**：直接对磁盘 `.wav` 采样点做 DSP 数学检验，在 `liaozhai` 中抓出 6 个直流偏置超标音频文件 | **[已硬闭环]** |
| **B14** | *Color and Light* (James Gurney, 2010) | OKLCH 色域蒙版（Gamut Mask）、冷暖互补受光与非纯黑环境色阴影物理、AgX 胶片色调映射 | `oklch_palette_engine.py`、`agx_tonemap_canvas_webgl.js`、`ludus_hd2d_three_kit.js`、`ludus_cinematic_25d_three_kit.js` | `oklch_palette_engine.py` (`audit_screenshot_gamut_mask` / `audit_lighting_and_shadow_physics`)、`planar_puddle_reflection_gate.py` | **硬闭环**：OKLab/OKLCH 感知色度数学计算 + 阴影黑死率与反射几何实测，无法用空壳代码伪造 | **[已硬闭环]** |
| **B15** | *Framed Ink* (Marcos Mateu-Mestre, 2010) | 三值黑白灰（Notan 3-Mass）团块凝聚度、视觉焦点对比度集中比（FCCR）、前景剪影框景叙事 | `ludus_diorama_lighting_kit.js`、`scene_prop_360_pipeline.py` (`fg_frame_silhouette`) | `composition_and_silhouette_gate.py` (`audit_framed_ink_composition`)、`foreground_craft_gate.py` | 门禁数学扎实，但因 `liaozhai` 与 `neon-echo-25d` 均未在 `audit/` 固化基准实机截图而在总审计中被跳过 | **[已落地但割裂在单一轨道]** |
| **B16** | *The Illusion of Life* (Thomas & Johnston, 1981) | 挤压拉伸体积守恒、预备动作、跟随与重叠动作、呼吸生命感（拒绝僵死静态贴图平移） | `ludus_living_character_kit.js`、`gltf_character_foundry.py` (`garment_layers.py`) | `composition_and_silhouette_gate.py`、`anim_motion_gate.py` (`ANIM-MOTION-V72-01`) | 有像素级帧间差分校验，但 Track E 烘焙帧与 `ANIM-MOTION-V72-01` 阈值失配，Track D 仅查水平步幅宽度比 | **[已落地但割裂在单一轨道]** |
| **B17** | *Force: Dynamic Life Drawing* (Mike Mattesi, 2017) | 动态力线不对称性（拒绝木偶双胞胎镜像站姿 `mirror_iou`）、剪影负空间可读性（`solidity`）与服装分层体块 | `continuous_body_mesher.py`、`garment_layers.py`、`layered_anatomy_rig_foundry.py` | `composition_and_silhouette_gate.py`、`actor_craft_and_airborne_gate.py` (`ACTOR-LAYER-SEPARATION-01`)、`character_craft_and_raster_gate.py` | **硬闭环**：OKLab 三段身体明度/色差分层 + 腐蚀内平面凝聚度 + 镜像对称率与实心度像素硬审计 | **[已硬闭环]** |
| **B18** | *Pixel Logic* (Michael Azzi, 2020) | 像素簇凝聚度（消除孤立杂色单像素）、内向选择性描边（Inward Selout）、统一世界纹素密度（TPM）与禁脏抗锯齿半透明黑边 | `cluster_quantizer.py`、`hd2d_pixel_art_purifier.py`、`character_360_pipeline.py` | `character_craft_and_raster_gate.py` (`PIXEL-CLUSTER-INTEGRITY-01`)、`hd2d_web_gate.py` (Rule 18)、`north_star_fidelity_gate.py` | **硬闭环**：`neon-echo-25d` 实测孤立像素率 `0.22%–0.47%`、受光内描边率 `75%–87%`；Track D-Web 具备自动像素提纯器 | **[已硬闭环]** |
| **B19** | *An Architectural Approach to Level Design, 2e* (Christopher W. Totten, 2019) | 路线优先（Route-First）空间构建、5 射线净空防堵路探针、窄道→开阔→高地空间节奏、视线引导与无空气墙物理边界 | `HD2DWorldBuilder` (`hd2d_world_builder.gd`)、`ludus_hd2d_three_kit.js` (`moveAndSlide3D`)、`blender_hd2d_clearance_probe.py` | `hd2d_world_clearance_and_stage_gate.py` (`world-check`)、`hd2d_godot_gate.py` (Rules 15, 24, 31, 37) | Track D / D-Web 已形成 Blender 5 射线真实网格净空闭环，但尚未反哺 Track E；且 `SPACE_TIME_LOCK` 关卡拓扑图 0/4 填写 | **[已落地但割裂在单一轨道]** |
| **B20** | *Game Balance* (Schreiber & Romero, 2021) | 传递性费用-战力曲线残差审计、非传递性克制收益矩阵（石头剪刀布纳什均衡防绝对最优解） | `ludus_economy_balance_kit.js` | `balance_and_level_gate.py` (`audit_transitive_cost_curve` / `audit_intransitive_payoff_matrix`) | **0/4 实机覆盖**（4 款游戏均未提供 `cost_curve` 或 `payoff_matrix` -> `SKIPPED`） | **[仍停留在纸面或易被“应试绕过”]** |
| **B21** | *Game Mechanics: Advanced Game Design* (Adams & Dormans, 2012) | Machinations 源/汇/转换器/正负反馈回路图论分析、防失控指数级经济通胀奇点与心流杯曲线 | `ludus_economy_balance_kit.js` (`createEconomyGraph`) | `balance_and_level_gate.py` (`audit_feedback_loops_and_flow_cup`) | **0/4 实机覆盖**（4 款游戏均未声明 `feedback_loops` -> `SKIPPED`） | **[仍停留在纸面或易被“应试绕过”]** |
| **B22** | *AI for Games, 3e* (Ian Millington, 2019) | 攻击令牌协调器（杜绝多敌同帧无解夹击）、背袭预警延长倍率、15 帧（250ms）感知延迟公平性机器人（C-BOT）与反扎堆分离力 | `ludus_combat_fairness_kit.js`、`ludus_ai_steering_kit.js` | `ai_and_arch_gate.py` (`audit_sim_trace_fairness`)、`neon-echo-25d` `runReactionBot` C-BOT 实证 | Track E（`neon-echo-25d`）已实现 15f 零伤通关 / 24f 受击的严密 C-BOT 闭环，但尚未复用到 Track D 回合/ATB 之外的动作场景 | **[已落地但割裂在单一轨道]** |
| **B23** | *Game Programming Patterns* (Robert Nystrom, 2014) | 零 DOM/零渲染耦合纯确定性 60Hz 状态机模拟内核、固定步长防死亡螺旋、双缓冲/对象池与输入序列 SHA-256 比特级一致重放 | `ludus_engine_core_kit.js`、`neon-echo-25d/src/sim/sim_core.js` (`Mulberry32` + 显式 FSM) | `deterministic_replay_fuzzer.py`、`ai_and_arch_gate.py` | **硬闭环**：`sim_core.js` 零 `Math.random()` / 零墙钟依赖，支持跨轮次比特级重放与状态注入调试（注：需立修 `ai_and_arch_gate.py:53` ReDoS） | **[已硬闭环]** |

> **统计汇总**：23 本经典著作中，**第一档 `[已硬闭环]` 7 本（30.4%）**，**第二档 `[已落地但割裂在单一轨道]` 11 本（47.8%）**，**第三档 `[仍停留在纸面或易被“应试绕过”]` 5 本（21.7%）**。

### 2.2 一旦打通将产生“指数级跃升”的四大跨轨反哺闭环

当前 `ludus-harness` 最大的宝藏，恰恰在于 **Track D/D-Web（空间微缩建筑与几何净空极强、但角色高度依赖外部 2D 序列帧切片）** 与 **Track E（连续 3D 人体/服装建模→生物力学 IK→360° 多通道像素铸造与动作公平内核极强、但关卡空间构建仍靠手写坐标段）** 形成了完美互补：

1. **【Track E → Track D & D-Web】用 `character_360_pipeline` 彻底终结 HD-2D JRPG 的“8 向角色与多套纸娃娃资产荒”**：
   - **现状痛点**：Track D（Godot HD-2D）与 Track D-Web 目前依赖 AI 生成雪碧图后用 `cel_spritesheet_slicer.py` + `hd2d_spriteframes_foundry.py` 修补步幅，极易出现多角色比例失调（Rule 36）、侧面步态滑步（Rule 17）或换装即重绘整套图的瓶颈。
   - **跨轨打通收益**：`gltf_character_foundry.py` + `continuous_body_mesher.py` + `contact_ik_solver.py` + `cluster_quantizer.py` 已经能够从一份声明式 `.character.json` 生成带骨骼动画的连续 3D `.glb`，并在任意正交/俯仰角（把相机俯仰角从 Track E 的 `-4°` 切到 Track D HD-2D 的 `-22° ~ -28°`，按 8 个方位角 `0°/45°/.../315°` 烘焙）一次性铸造出 **像素簇纯净、足底零滑步、自带 `albedo + normal + emission + orm` 四通道且支持多套服装零基线漂移（`foot_baseline_drift_px = 0`）** 的 `SpriteFrames` / WebGL2 图集！这会让 HD-2D 轨道的角色与换装生产力直接跃升一个数量级。
2. **【Track D & D-Web → Track E】将“路线优先世界构建 + 5 射线几何净空 + 镂空金边遮挡剪影”反哺给 2.5D 电影横版**：
   - **现状痛点**：检视 `neon-echo-25d/src/sim/sim_core.js:146-156` 与 `747-774` 可见，其 Z 轴可行走边界（`getWalkableZBounds`）和桥面悬浮出租车碰撞盒（`tx0=1.20, tx1=3.62, tz0=-0.92, tz1=-0.12`）仍是**手工硬编码分段坐标**；一旦前景大型钢梁或场景道具遮挡主角，缺少类似 HD-2D 的受控镂空剪影反馈。
   - **跨轨打通收益**：将 `hd2d_world_clearance_and_stage_gate.py`（`world-check`）、`blender_hd2d_clearance_probe.py`（5 射线净空探针）、`ludus_hd2d_three_kit.js` 的 `moveAndSlide3D` 碰撞解算器以及 `v8.42.1` 刚攻克的 **Opaque Pass `renderOrder=12` `GreaterDepth` 镂空暖金遮挡剪影（`createActorSilhouetteMesh`）** 抽入共享 WebGL2 内核，可令 Track E 彻底告别手写碰撞盒并获得商业级前景遮挡可读性。
3. **【双向渲染融合】抽取统一的 `ludus_webgl2_post_core.js`，合流两套 Three.js 管线的最高级光学原语**：
   - Track D-Web 的 `ludus_hd2d_three_kit.js` 拥有极佳的 **Laplacian 深度沟槽接触 SSAO**（零法线缓冲依赖、专治微缩地面漂浮感）与 **零构建 UMD 易用性**；
   - Track E（尤其是 `neon-echo-25d/src/render/CinematicPipeline.ts`）则攻克了 **`64³ Data3DTexture` 硬件三线性体积雾/斜雨幕 LUT、半分辨率双平面（地面水洼 + 运河水面）倒置相机真实平面反射、RG16F/R16F 窄带宽 Tile-Dilated 24-Tap Bayer-Vogel 近景散景、硬件双线性折半采样（Tap-Folded）高斯/宽银幕眩光模糊、物理胶片乳剂赤琥珀色晕（Film Halation）以及 AgX Punchy 色调映射**。
   - 将这两套高度重叠但各自偏科的 WebGL2 后处理底座收敛为统一的模块化 RenderGraph，能让所有 Web 3D/2.5D/HD-2D 游戏同时享受到最高画质与移动端帧率预算保护。
4. **【玩法与数值闭环】将 `ludus_combat_fairness_kit` (C-BOT) + `SPACE_TIME_LOCK.v2` 升级为跨类型强制可执行仿真门禁**：
   - 把 `neon-echo-25d` 验证成功的“人类反应延迟机器人（15 帧无伤 / 24 帧受击可证伪测试）”推广到所有动作/ARPG 轨道；同时为 JRPG/策略轨道提供基于 `SPACE_TIME_LOCK.json` 的自动 Lanchester 遭遇战推演与 Machinations 经济通胀仿真（无需手写冗长配置，直接从游戏战斗配置表导出校验），一举激活长期休眠的 **B02、B04、B20、B21**。

---

## 三、Harness ↔ 四款实机游戏实测真相（用真实门禁跑分说话）

以下全部数据均来自本次只读实测的真实门禁输出（未对任何游戏仓库做任何写入）。

### 3.1 四款实机项目门禁跑分全景对比表

| 实机项目（轨道 / 规模） | 轨道专项门禁结果 | Kit 同步校验 (`--check`) | 23 本书总审计 (`ludus_v6_triangulation_audit --strict`) | 书籍实测激活 / 实测通过 | 关键阻塞项与实测暴露问题 |
|---|---|---|---|---|---|
| **`demos/cinematic_25d_spike`**<br>Track E 原型<br>`0` GLB / `9,825` LOC TS | `cinematic_25d_gate`:<br>**FAIL**（`1/5` 子门禁通过，5 项违规） | 未接入 `vendor/`（源码 **0 引用** `ludus`） | 原始命令：**ReDoS 永久挂起**；<br>内存修正则后：**FAIL**（`1/6` 支柱通过，`1` 未验证，`11` Issue，`1` Warn） | `14 / 23` 激活<br>**`2 / 23` 通过**<br>（仅 B22, B23） | 误判为 `layout_guided_painted` 轨；无 `.glb` 角色、无水洼反射、无双时钟残影；`hero_atlas.json` 待机亚像素冻结（`max_d_bar=0.705<0.75`）且攻击帧间隔机械均匀（`CV=0.143<0.22`） |
| **`neon-echo-25d`**<br>Track E 垂直切片<br>`49` 角色规范 / `69` 套图集 (`7,644` 帧) / `3` 区域战斗 | `cinematic_25d_gate`:<br>**PASS**（`5/5` 全绿，0 违规，仅扫顶层 `4` 个 GLB）；<br>`anim_biomechanics`: **`49/49` PASS**；<br>`cast_diversity`: **FAIL** | `vendor/ludus-runtime`：`17/18` 存在，`10` 同步，**`7` 个核心 Kit 漂移**，且 `CinematicPipeline.ts` **0 导入** `cinematic_25d_three_kit.js` | 原始命令：**ReDoS 永久挂起**；<br>内存修正则后：**FAIL**（`1/6` 支柱通过，`1` 未验证，**`1,032` Issue**，`7` Warn） | `17 / 23` 激活<br>**`2 / 23` 通过**<br>（仅 B22, B23） | 1. 69 套角色图集 `verified_living = 0/69`（待机位移与非循环动作 `max/mu` 与旧门禁阈值冲突）；<br>2. 误扫 `*_orm.png` 与 `*_360_turnaround_8view.png`；<br>3. `ART_BIBLE.v2` `palette_oklch` 缺 `palette_60_30_10`；<br>4. 参战敌人 `enforcer`/`marksman`/`warden` 仅 7 动作切片（`<20`）；<br>5. 受击白闪 `>=7` 帧超 Gilland 3 帧上限 |
| **`liaozhai-hd2d-chronicles`**<br>Track D 长篇旗舰<br>`501` GLB / `44` `.gd` / `120` `.gdshader` | `hd2d_godot_gate`:<br>`default` / `--strict --commercial --long-form` **全部 PASS（76 规则 0 Issue、0 Warn）** | `ludus sync-godot-kits --check`:<br>**PASS**（`31/31` SHA-256 100% 同步） | `--strict --commercial --long-form`:<br>**FAIL**（`5/7` 支柱通过，**`6` Issue**，`1` Warn） | `19 / 23` 激活<br>**`10 / 23` 通过**<br>跳过：`B02, B15, B20, B21` | 1. Pillar 3 检出 **6 个 `.wav` 音效直流偏置超标**（`sfx_erhu_dramatic_slide.wav` `\|DC\|=0.005754 > 0.0010` 等）；<br>2. 缺失 `audit/north_star_style_frame.png` 与实机截图（Pillar 1 北极星对比与 B15 构图跳过）；<br>3. 缺失 `SPACE_TIME_LOCK.json`（Pillar 6 未启用） |
| **`painted-skin-chronicles`**<br>Track D 早期切片<br>`10` GLB / `23` `.gd` / `8` `.gdshader` | `hd2d_godot_gate`:<br>`default` `ok: True` (`0` Issue, `12` Warn)；<br>`--strict --commercial --long-form` **FAIL**（`4` Issue，`10` Warn） | `ludus sync-godot-kits --check`:<br>**FAIL**（缺失 `25` 个标准组件，已有 `6` 个着色器全部漂移） | `--strict --commercial --long-form`:<br>**FAIL**（`3/7` 支柱通过，**`6` Issue**，`11` Warn） | `19 / 23` 激活<br>**`11 / 23` 通过**<br>跳过：`B02, B04, B20, B21` | 1. **实机画面北极星对齐分仅 `38.7 / 100` (`<78.0`)**：中景过亮（`luma=0.384 vs 0.216`）、结构相似度负相关（`SSIM=-0.260 < 0.42`）、对比度跨度失衡；<br>2. `story_director.gd:834` 存在 Godot 4 强类型 `Array[T]` 三元表达式运行期崩溃隐患；<br>3. 移动端暴露 `quick_battle_pressed` 开发跳关按钮；<br>4. 流程体量仅 `1` 章 / 预估 `0.65h`（`<12.0h`） |

### 3.2 深度追问：为什么门禁越来越严（41 个门禁、50 组单测），不同项目之间依然存在显著体验与美术落差？

对照上述四款项目的真实表现，落差并非因为“门禁数量不够多”，而是源自以下四个层面的结构性失真：

#### 第一层：Goodhart 应试漏洞（“符号存在性检查”与“展示柜刷分”）
1. **源码正则只认符号名，不认真实运行时行为**：
   - 典型证物 A：`neon-echo-25d/src/sim/sim_core.js:186-380` 完整实现了符合 Hodent 工作记忆理论的四步动作验证引导（移动+跳跃 → 近战/弹反 → 脉冲手枪 → 进入二区自动收起），但因为它没有调用 `ludus_onboarding_kit.js` 的 `createContextualOnboarding` 函数名，`ux_audio_a11y_gate.py` 直接判其 `MISSING_CONTEXTUAL_ONBOARDING`。反过来，任何项目只要在死代码分支写一句 `createContextualOnboarding()` 就能骗过静态正则。
   - 典型证物 B：`hd2d_rules/combat_and_commercial.py` 中大量长线系统规则（Rules 39, 45, 55–72）通过正则检索常量名或函数名（如 `TEA_CEREMONY_CATALOG`、`WOODBLOCK_FOLIO_CATALOG`、`SHADOW_PUPPET_REPERTOIRE`）。这只能证明“字典和 UI 按钮存在”，无法衡量茶道、雕版或皮影戏在玩法循环中是否真的有趣、是否有策略张力，还是仅仅沦为点击即加数值的菜单打卡。
2. **“资产展示柜膨胀（Asset Vault Inflation）”掩盖了核心战斗切片的动作单薄**：
   - 在 `neon-echo-25d` 中，为了展示 360° 管线产能，仓库烘焙了 **49 名角色、69 套服装图集、7,644 帧像素贴图**，其中 45 名非参战阵容角色均配置了 20+ 个动作与 3 套服装；然而打开真正驱动游戏体验的 `src/sim/sim_core.js` 可以看到，整场战役只有 **3 个区域、3 波战斗、3 种敌人原型（`enforcer`、`marksman`、`warden`）**，而这 3 种真正与玩家交手的敌人恰恰只有 **7 个基础动作切片**（在 `cast_moveset_diversity_gate.py` 中实测报错 `total_clips=7 < 20`），且 `cinematic_25d_gate.py` 的 `ACTOR-GLB-CRAFT-01` 只扫描了 `public/assets/*.glb` 顶层的 4 个 GLB 文件。**海量后台展示资产与短短 3 分钟的可玩战斗流程之间形成了巨大反差。**

#### 第二层：门禁孤岛与跨代契约撕裂（左口袋造资产，右口袋判死刑）
- `57dd875` 合入的 `character_360_pipeline.py` 与 `ludus_v6_triangulation_audit.py` 从未做过联合端到端校准：
  1. `character_360_pipeline` 内部的 `anim_biomechanics_gate` 认为呼吸待机微幅起伏是自然克制的（49 名角色 `49/49` 全通），但总审计器里的 `anim_motion_gate.py` (`ANIM-MOTION-V72-01`) 硬性要求待机至少 2 个相位满足 `d_bar >= 0.75 texel`，且所有非循环动作（`jump`/`fall`/`land`/`dodge`/`shoot`）必须同时满足帧时长变异系数 `CV >= 0.22` 与峰值均值比 `max/mu >= 1.35`，导致 `neon-echo-25d` 的 69 套合规烘焙图集被判出 **1,025 条动画违规，`verified_living = 0`**。
  2. `_audit_all_sprite_dirs()`（`ludus_v6_triangulation_audit.py:390`）排除了 `_albedo.png`、`_normal.png`、`_emission.png`、`_partid.png`，却**漏排了 `57dd875` 新增的 `_orm.png` 四通道粗糙度金属度贴图与 `_360_turnaround_8view.png` 八视图白底/深底检视板**，导致总审计器把法线/粗糙度通道贴图当成“边缘破碎的精灵”（`isoperimetric_complexity = 904.85 > 26.0`），把八宫格检视整图当成“实心度 1.000 的方块木偶”报错。
- 同样地，`liaozhai-hd2d-chronicles` 日常只跑 `hd2d_godot_gate.py`（未集成 `audit_wav_mastering_dsp`），因此 6 个直流偏置超标的 `.wav` 音效一直潜伏在仓库中未被清理。

#### 第三层：资产代际断层与套件漂移（`painted-skin` vs `liaozhai` 的美术鸿沟根源）
- `painted-skin-chronicles` 在默认模式（不加 `--strict --commercial`）下运行 `hd2d_godot_gate.py` 依然能拿到 `hd2d_godot_ok: True`（12 项关键问题全部降级为 `warnings`），导致其停留在早期 `10` 个简单 GLB、无屋顶剖切、全屏移轴模糊糊掉战斗区、浑浊不透明水面且缺失 25 个新版 Godot Kit 的状态，实机截图与北极星参考帧的对齐度只有 **`38.7 / 100`**。
- 相比之下，`liaozhai-hd2d-chronicles` 紧跟 `v8.42.1` 同步了全部 `31/31` 个 Godot Kit，拥有 `501` 个精细 GLB 与 `120` 个着色器，美术完成度跨越了代际。**这证明默认模式的宽松告警（Warn-Only）无法阻止早期粗糙切片“带病过关”，唯有实时渲染画面与北极星基准帧的闭环指标（如 `hd2d_visual_parity_loop` 与 `lookdev_ablation_and_purity_gate`）具备不可伪造的美术辨别力。**

#### 第四层：玩法纵深、空间节奏与叙事张力仍是当前静态门禁的最大盲区
- 当前 41 个门禁中，约 85% 聚焦于**渲染管线配置、着色器代码特征、静态贴图/网格拓扑指标与 UI 卫生**；真正审计“好不好玩”的动态探针只有 `fighting_2d_feel_probe.py`、`game_feel_live_probe.py`、`deterministic_replay_fuzzer.py` 与 `neon-echo-25d` 自带的 `runReactionBot`（C-BOT）。
- 对于关卡的**空间探索惊喜感（Totten 视线引导与迂回捷径）、遭遇战波次呼吸曲线（Schereiber/Sylvester 紧张度交替）、经济成长边际收益递减以及叙事抉择的真实后果**，由于 4 款游戏均未生成或验证 `SPACE_TIME_LOCK.json` 的拓扑与经济账本，且缺少自动化黑盒游玩代理（`blackbox_playtest_runner.mjs` 尚未纳入必跑闭环），门禁对“3 分钟打完 3 波怪的单薄切片”与“有纵深的可重玩关卡”缺乏定量区分能力。

---

## 四、“防过拟合、防臃肿”的 Harness 健康度深度自省

面对 `design_v2/` 下 **41 个门禁、18 套 Web Kit、37 篇设计文档、50 组单测** 的庞大体量，必须警惕 Harness 自身走向“叠床架屋”与“认知过载”：

### 4.1 重复造轮子审计：三套同源却彼此割裂的 Three.js WebGL2 渲染管线

对比 `ludus_hd2d_three_kit.js`（`115.5 KB`，Track D-Web）、`ludus_cinematic_25d_three_kit.js`（`85.1 KB`，Track E）以及 `neon-echo-25d/src/render/CinematicPipeline.ts`（`98.3 KB`，实机演进版）和早期独立小套件（`agx_tonemap_canvas_webgl.js`、`sprite_normal_rim_shader.js`、`ludus_diorama_lighting_kit.js`），至少有 **6 类底层 WebGL2 渲染原语被重复编写了 3 到 4 遍**：

| 公共 WebGL2 渲染原语 | `agx_tonemap` / `sprite_normal_rim` (早期 Kit) | `ludus_hd2d_three_kit.js` (v8.42.1, UMD) | `ludus_cinematic_25d_three_kit.js` (v8.16, ESM) | `neon-echo-25d` 私有 `CinematicPipeline.ts` | 诊断结论 |
|---|---|---|---|---|---|
| **AgX 色调映射与 sRGB 转换** | 独立实现 1 份 | 内联 GLSL 实现第 2 份 | 内联 GLSL 实现第 3 份 | 内联 `agxTonemapPunchy` + 胶片软膝压缩（第 4 份） | **4 处重复**，`Punchy` 饱和度保持与软膝防过曝最优但未回流 |
| **DepthTexture 物理景深 (DoF)** | 无 | 12-Tap 圆盘移轴前后景分离 CoC | 24-Tap Vogel 螺旋椭圆变形宽银幕散景 | Signed CoC + Tile Max/Dilate + Half-HD 24-Tap Bayer-Vogel + 4-Tap Tent Resolve | **3 处重复**，`neon-echo` 的 Tile Early-Out 带宽省 50%+ 但锁在业务仓 |
| **屏幕空间环境光遮蔽 (AO)** | 无 | 深度缓冲 Laplacian 沟槽 SSAO（零法线依赖） | 无 | 世界坐标重建 2×4 步接触 GTAO | **互补未互通**：两套 Kit 各缺一半 |
| **HDR 阈值提取与可分离高斯 Bloom** | 无 | 半分辨率 9-Tap 高斯 Bloom | 四分之一分辨率 9-Tap Bloom + 13-Tap 横向宽银幕眩光 | 硬件双线性折半采样 **5-Tap 高斯 + 7-Tap 眩光**（少 45% 纹理采样）+ 胶片赤晕 | **3 处重复**，双线性折半采样数学等价但未沉淀进 Kit |
| **4 通道像素受光立牌着色器** | `sprite_normal_rim_shader.js` (Canvas/基础 WebGL) | `Alpha-Cut` 像素立牌 + `renderOrder=12` Opaque 镂空金边 | 3D 骨骼离屏烘焙 + 4 通道 PBR 立牌 + 残影 | 80 KB `ActorQuad.ts`（支持 `ludus.actor_glb.v1` 多套服装 Mesh 显隐切换） | **4 处分裂**，HD-2D 缺多通道法线/换装，2.5D 缺 Opaque 遮挡金边 |
| **水洼 / 水面真实平面反射** | 无 | Godot 侧有 `.gdshader`，Web HD-2D Kit 尚无独立双平面反射封装 | `PlanarPuddleReflector` 单平面反射 | 双平面 Half-HD Mipmap 反射（街道水洼 + 前景运河）+ 镜头三层雨滴滑落折射 | **能力滞后**，Web HD-2D 与 Kit 均未吸收双平面低带宽反射 |

### 4.2 门禁重叠、阈值打架与“特性清单过拟合”清单

1. **像素角色工艺门禁四重叠加且口径不一**：
   - 同一张角色图集先后受到 `composition_and_silhouette_gate.py`、`anim_motion_gate.py`、`detail_density_gate.py`、`actor_craft_and_airborne_gate.py`、`character_craft_and_raster_gate.py`、`anim_biomechanics_gate.py` 共 **6 个门禁模块** 的审查。
   - 其中 `character_craft_and_raster_gate` / `anim_biomechanics_gate`（服务 360° 3D-to-Pixel 管线）与 `anim_motion_gate` / `composition_and_silhouette_gate`（服务早期 2D 管线）对**待机帧像素位移下限、非循环动作帧时长分布、附属通道贴图后缀过滤**的定义互相冲突，造成“生产管线自检 100% 通过、总审计 100% 挂掉”的内耗。
2. **`hd2d_godot_gate.py` 的“76 条规则膨胀症”**：
   - Rules 1–57 以及 Rules 73–76（WebGL2 `.pck` 90 MiB 拆包预算、按需章节流式加载、无固定短超时静默预取、`-wheel` GLB 后缀陷阱拦截）属于**极高价值的通用引擎与平台工程铁律**。
   - 但 **Rules 63–72** 将特定国风志怪题材的支线玩法命名（茶道、古董鉴定、星图占卜、雕版印书、灯谜诗社、灵田蚕桑、商队坐骑、皮影戏曲）直接硬编码进通用 Track D 校验器，虽然挂载在 `warnings` 级别（多级前置条件触发），但一旦任何西方奇幻、科幻或蒸汽朋克题材的 Godot HD-2D JRPG 开启严苛审计，就会收到荒谬的题材告警。这违背了 `AGENTS.md` 铁律一（零具体游戏特例硬编码）。

### 4.3 新 Agent 接入时的认知过载评估

如果今天启动一个全新的游戏开发会话，Agent 面临的认知摩擦极高：
- 读 `SKILL.md`：只看到 5 条轨道和 `v8.42.1`，看不到 Track E 与 360° 3D-to-Pixel 铸造管线；
- 列 `design_v2/`：看到 37 篇跨度从 `v4.3` 到 `v8.42`、夹杂着重复编号（两个 `19_`、两个 `20_`、两个 `21_`）和交错版本号（`v8.16` 比 `v8.42.1` 更新）的历史演进文档；
- 跑 `python3 -m ludus --help`：找不到任何 Track E 铸造或验证子命令；
- 跑 `python3 -m ludus audit`：在 TypeScript/WebGL2 项目上直接陷入 ReDoS 无响应假死。

**结论**：`ludus-harness` 当前最迫切的任务不是继续堆砌第 42、43 个新门禁，而是**收敛控制面、修复阻塞级缺陷、打通跨轨复用内核、剥离题材过拟合规则**。

---

## 五、可落地的 `v8.43` → `v9.0` 统合演进路线图（按 P0 / P1 / P2 排序）

每一项行动均严格遵循 `AGENTS.md` **铁律一（第一性原理通用抽象，零游戏特例硬编码）** 与 **反 Goodhart 可证伪原则（每项修复必须配对作弊反例单测）**。

### P0（`v8.43.0` 止血与控制面统合 —— 消除阻塞缺陷、接通双轨总线、零新造轮子）

#### P0-1：修复 `ai_and_arch_gate` ReDoS 死循环、受限沙箱 `PermissionError` 与 Node 测试探针健壮性
- **目标文件**：
  - `design_v2/verifiers/ai_and_arch_gate.py`（第 51–56 行）
  - `ludus/cli.py`（`_probe_binary`）、`design_v2/foundry/godot_headless_builder.py`（`resolve_godot_bin`）、`design_v2/foundry/character_360_pipeline.py`、`design_v2/foundry/scene_prop_360_pipeline.py`
  - 调用 `subprocess.run(["node", ...])` 的测试辅助函数
- **抽象原则**：
  - 将 `Math.min` `dt` 钳制检测正则中的嵌套量词 `(?:[^(),]*|\([^()]*\))+` 替换为严格单字符/单层括号无回溯分支 `(?:[^(),]|\([^()]*\))+`（严格 $O(N)$ 线性时间复杂度）。
  - 统一抽取 `safe_is_file(path: Path) -> bool`（捕获 `OSError` / `PermissionError` 返回 `False`），并支持从 `/opt/homebrew/bin`、`/usr/local/bin` 解析 `node` 二进制；若宿主机确实无 `node` 则显式 `skipTest` 而非抛 `FileNotFoundError`。
- **防作弊反例测试**：构造一段包含 80 字符嵌套算术表达式的非钳制调用 `Math.min(spotlights.length + dynamicLights.length * 2, MAX_VOL_SPOTS)`，断言 `audit_ai_and_arch_static` 在 `< 20ms` 内返回 `has_dt_clamp = False`；模拟 `Path.stat` 抛出 `PermissionError` 时断言 `ludus doctor --json` 正常返回 JSON 且不崩溃。
- **实机验收标准**：`python3 -m ludus audit --project-root <neon-echo-25d> --strict` 在 `25s` 内稳定跑完退出（零挂起）；受限沙箱与宿主机下 `python3 -m ludus doctor` 均稳定输出 JSON。

#### P0-2：消除跨门禁契约打架（统一 `ART_BIBLE.v2`、通道贴图后缀过滤与 360° 动画生物力学阈值）
- **目标文件**：
  - `design_v2/verifiers/ludus_v6_triangulation_audit.py`
  - `design_v2/verifiers/art_direction_v5_gate.py`
  - `design_v2/verifiers/anim_motion_gate.py`
  - `design_v2/foundry/gltf_character_foundry.py`
- **抽象原则**：
  - **轨道与色板契约统一**：`detect_visual_medium_track` 与文档统一识别 `cinematic_25d_pixel_noir` / `cinematic_25d_pixel_pbr`；当 `ART_BIBLE.json` 为 `ludus.art_bible.v2` 且定义了角色分层 `palette_oklch`（含环境底色、建筑主色、主角焦点色、敌我预警色）时，自动推导或校验 60-30-10 明度/色度占比，不再机械报错缺失 v1 字段名。
  - **多通道贴图与检视板精确识别**：`_audit_all_sprite_dirs` 按资产语义后缀排除 `*_orm.png`、`*_roughness.png`、`*_ao.png`、`*_depth.png`、`*_360_turnaround_*.png`、`*_ai_*_sheet.png`（这些文件由各自的 PBR 通道门禁与 360° 转台门禁专门审计，绝不混入单帧独立立绘剪影审计）。
  - **动画门禁与 360° 铸造帧表双向对齐**：校准 `gltf_character_foundry.py` 默认动作库时间曲线（赋予跳跃起跳/滞空/落地真实的 Williams 非均匀预备-爆发-保持帧权重 `max/mu >= 1.35`，并保证待机呼吸具备跨纹素可见相位变化），同时允许已通过 `anim_biomechanics_gate` + `AIRBORNE-ARC-PHASE-01` + `PIXEL-CLUSTER-INTEGRITY-01` 三重硬校验的 `ludus.actor_atlas.v2` 进入统一的生物力学评分通道。
- **防作弊反例测试**：
  1. 传入一张真静态复制 8 帧的假 `idle` 图集，断言无论走 2D 还是 360° 通道均被 `ANIM_SUBPIXEL_FROZEN_IDLE` 拦截；
  2. 传入一张全匀速 `[3, 3, 3, 3, 3]` 攻击图集，断言被 `ANIM_MECHANICAL_UNIFORM_TIMING` 拦截；
  3. 传入真实破损的独立角色 PNG，断言不会被 PBR 通道后缀过滤器误放行。
- **实机验收标准**：`neon-echo-25d` 在 `ludus_v6_triangulation_audit.py --strict` 下消除误扫 `_orm.png` / `_turnaround_8view.png` 产生的假阳性，真实暴露出来的有效问题（如 7 帧过长白闪、参战敌人仅 7 动作切片、缺失 `north_star` 基准图）100% 精准聚焦。

#### P0-3：打通统一控制面（`SKILL.md` + `ludus` CLI + `CANONICAL_23_BOOKS_REGISTRY` + Pillar 7 全轨挂载 + 版本号归一）
- **目标文件**：
  - `SKILL.md`、`skills/ludus-harness/SKILL.md`
  - `ludus/__init__.py`（升级至 `8.43.0`）、`ludus/cli.py`
  - `design_v2/verifiers/ludus_v6_triangulation_audit.py`
  - `design_v2/` 撞车文档索引说明（新增 `design_v2/00_INDEX_AND_TRACK_ROUTING.md` 归档历史演进脉络，不破坏既有引用链接）
- **抽象原则**：
  - 在 `SKILL.md` 中正式确立 **6 轨路由表（Track A / B / C / D / D-Web / E）**，明确何时选 `ludus_hd2d_three_kit.js`（俯仰角微缩沙盘 JRPG/策略）、何时选 `ludus_cinematic_25d_three_kit.js`（平视/微俯角电影级 2.5D 像素动作/叙事横版）。
  - 在 `ludus/cli.py` 新增子命令：`cinematic-25d-gate`、`char-360`、`prop-360`、`char-glb`、`lookdev-gate`；增强 `sync-web-kits` 支持 `--dest-dir`（自动兼容 `vendor/ludus` 与 `vendor/ludus-runtime`）并同步 `.d.ts` 类型声明文件。
  - 在 `ludus_v6_triangulation_audit.py` 中更新 `CANONICAL_23_BOOKS_REGISTRY`，并根据检测到的轨道自动挂载原生 **Pillar 7**：Track D 跑 `hd2d_godot_gate`，Track D-Web 跑 `hd2d_web_gate` + `world-check`，Track E 跑 `cinematic_25d_gate`（且将 `ACTOR-GLB-CRAFT-01` 升级为递归扫描参战角色与场景 `.glb`，同时跳过 `node_modules/` 与 `dist/`）。
  - 将 `audit_wav_mastering_dsp`（Aaron Marks 母带级 `.wav` 直流偏置/削波检查）同步接入 `hd2d_godot_gate.py` 与 `hd2d_web_gate.py`，消除“专项门禁全绿、总审计音频挂掉”的盲区。
- **防作弊反例测试**：构造含 `|DC| = 0.004` 污染 `.wav` 的假 Godot/Web 项目，断言专项门禁与总审计同步拦截；构造 `dist/` 含重复资产的项目，断言递归扫描器不重复计数。
- **实机验收标准**：`liaozhai-hd2d-chronicles` 修复 6 个 `.wav` DC 偏置并补齐 `audit/north_star_style_frame.png` 后，在 `hd2d-godot-gate` 与 `audit --strict` 下达成双门禁一致通过。

---

### P1（`v8.44` – `v8.45` 去臃肿与跨轨复用跃升 —— 剥离过拟合、融合 WebGL2 底座、跨轨铸造）

#### P1-1：剥离 `hd2d_godot_gate` Rules 63–72 的具体题材硬编码，重构为题材无关的“长线系统契约插件”
- **目标文件**：
  - `design_v2/verifiers/hd2d_rules/combat_and_commercial.py`（Rules 63–72）
  - 新增 `design_v2/verifiers/jrpg_side_activity_depth_gate.py`（通用支线系统深度验证器）
- **抽象原则**：
  - **严格执行 `AGENTS.md` 铁律一**：从通用 `hd2d_godot_gate.py` 中移除对 `TEA_CEREMONY_CATALOG`、`WOODBLOCK_FOLIO_CATALOG`、`SPIRIT_HOMESTEAD_CROPS`、`SHADOW_PUPPET_REPERTOIRE` 等中国志怪特定名词的硬编码检索！
  - 抽象为**题材无关的 JRPG 次级循环拓扑指标**：长篇商业 JRPG（`--long-form`）只需证明其具备 $\ge N$ 个**闭合的次级玩法回路（Secondary Gameplay Loops）**——即每个支线系统拥有独立的「资源采集/挑战输入 → 状态变换函数 → 战斗/探索可观测增益输出 → 图鉴/CG 持久化记录」，无论游戏题材是东方茶道皮影、北欧锻造符文还是太空机甲改装，均用同一套 AST 数据流准则衡量。
- **防作弊反例测试**：
  1. 构造一个纯西方蒸汽朋克题材的 10 章 HD-2D JRPG（含炼金锻造、飞艇贸易、战术阵型，零茶道/皮影关键词），断言 `--strict --commercial --long-form` 100% 通过；
  2. 构造一个只声明了静态常量字典 `TEA_CEREMONY_CATALOG = {...}` 却从未接入任何战斗属性增益或状态存档的空壳脚本，断言被数据流死代码检测器直接拦截。
- **实机验收标准**：`liaozhai-hd2d-chronicles` 继续保持全绿，同时任意非国风题材 HD-2D 项目不再收到任何文化题材绑架告警。

#### P1-2：融合双 Three.js 渲染底座，回流 `neon-echo-25d` 实机进化成果并统一 UMD+ESM 双导出
- **目标文件**：
  - 新增共享底座 `design_v2/runtime/ludus_webgl2_render_core.js`（及 `.d.ts`）
  - 重构 `design_v2/runtime/ludus_hd2d_three_kit.js` 与 `design_v2/runtime/ludus_cinematic_25d_three_kit.js` 为基于 `ludus_webgl2_render_core` 的轻量轨道预设层
  - 清理或升级 `demos/cinematic_25d_spike`（令其真正 `import` 标准 Kit 并通过 `cinematic_25d_gate.py`，否则移出主仓 `demos/`）
- **抽象原则**：
  - 将 `neon-echo-25d/src/render/CinematicPipeline.ts` 已在实机验证的高性能原语（**`64³ Data3DTexture` 周期体积噪声 LUT、RG16F/R16F 窄格式 CoC + Tile Max/Dilate + 24-Tap Bayer-Vogel 近景散景、硬件双线性折半采样 5-Tap/7-Tap Bloom 与宽银幕眩光、Half-HD Mipmap 双平面反射、胶片软膝防过曝 + AgX Default/Punchy 可选曲线**）与 `ludus_hd2d_three_kit.js` 的 **Laplacian 沟槽 SSAO、`renderOrder=12` Opaque 镂空遮挡金边、`moveAndSlide3D` 碰撞滑移** 统一沉淀进 `ludus_webgl2_render_core.js`。
  - 统一采用 **UMD + ESM 双兼容导出架构**（提供标准构建脚本或双入口封装），既支持零构建单 HTML `<script>` 直引，又支持 Vite/TypeScript 强类型 `import`。
- **防作弊反例测试**：在 Node VM + Headless WebGL2 探针中同时跑 Track D-Web（`pitch=-25°` 移轴微缩）与 Track E（`pitch=-4°` 2.35:1 宽银幕水洼体积光）消融测试（`lookdev_ablation_and_purity_gate.py`），断言关闭任一 Pass（反射/体积光/DoF/SSAO/Bloom）均产生可测量的像素级特征退化（证明无空转假 Pass）。
- **实机验收标准**：`neon-echo-25d` 可直接删减其 98 KB 私有 `CinematicPipeline.ts` 中 70%+ 的样板 Shader 代码，改为直接 `import` 标准 Kit 且画质与帧率零退化；`demos/cinematic_25d_spike` 跑 `cinematic_25d_gate.py` 达成 `5/5` 全绿。

#### P1-3：跨轨打通 360° 3D-to-Pixel 角色/道具铸造管线 → 直接服务 HD-2D（Godot & Web）8 向角色生产
- **目标文件**：
  - `design_v2/foundry/character_360_pipeline.py`
  - `design_v2/foundry/gltf_character_foundry.py`
  - `design_v2/foundry/hd2d_spriteframes_foundry.py`
- **抽象原则**：
  - 为 `character_360_pipeline.py` 增加 `--camera-profile {side_25d, hd2d_oblique_8dir}` 参数：当选择 `hd2d_oblique_8dir` 时，自动按目标项目的 `ART_BIBLE.json` 俯仰角（如 `-24°`）与统一世界纹素密度（TPM），沿 8 个方位角（`s, sw, w, nw, n, ne, e, se`）光栅化连续 3D 骨骼动作与接触 IK 步态，经 `cluster_quantizer.py` + `hd2d_pixel_art_purifier.py` 提纯后，一键同时导出 **Godot `.tres` (`SpriteFrames` + 法线贴图)** 与 **Web HD-2D `ludus.actor_atlas.v2`**！
  - 同时在 `cast_moveset_diversity_gate.py` 中增加 `--active-roster-from-sim` 审计模式：强制优先审计**真正在游戏模拟内核（`sim_core` / 战斗遭遇表）中登场的参战角色与敌人**，杜绝“后台资产库 45 个豪华角色刷分、前台 3 个参战敌人只有 7 个动作”的应试错位。
- **防作弊反例测试**：构造一个 `asset_vault` 有 20 个高分角色但 `sim_core` 引用的 2 个敌人仅有 5 个动作的项目，断言 `--active-roster-from-sim` 精准判败；校验 8 向导出的 `walk_e`/`walk_w` 100% 通过 `hd2d_godot_gate` Rule 17 步幅交替检验与 Rule 36 队伍身高一致性检验。
- **实机验收标准**：用该管线为 `painted-skin-chronicles`（或任一 HD-2D 测试场景）一键铸造 8 向多服装主角与敌人，并在 `neon-echo-25d` 中将 3 类参战敌人的动作库补齐至与主角同级的丰富度。

---

### P2（`v9.0` 迈向真正的“可玩性与纵深”闭环 —— 激活 B02/B04/B19/B20/B21 五本沉睡经典）

#### P2-1：路线优先（Route-First）空间净空与无空气墙物理向 Track E 全量推广
- **目标文件**：
  - `design_v2/verifiers/hd2d_world_clearance_and_stage_gate.py`（升级为跨轨通用的 `world_clearance_and_stage_gate.py`）
  - `design_v2/foundry/blender_hd2d_clearance_probe.py`
  - `design_v2/verifiers/environment_interaction_gate.py`
- **抽象原则**：将 `v8.40` 在 HD-2D 验证成功的“先声明可行走走廊与立体跳台图谱 → 再摆放建筑与前景遮挡物 → 5 射线真实几何净空探针校验零死锁”扩展至 2.5D Z 轴走廊横版（支持多层猫道、跳台攀爬净空与前景框景钢梁的视线通透窗口校验），彻底消灭业务代码里手写 `if (x > 1.20 && x < 3.62)` 坐标空气墙。
- **防作弊反例测试**：在 2.5D 走廊 `z=0` 主干道放置一个碰撞体或无镂空不透明前景板挡死主角视线超过连续 1.2 米，断言净空与视线门禁直接阻断。
- **实机验收标准**：Track D、Track D-Web、Track E 共享同一套 `ludus world-check` 世界空间验收标准。

#### P2-2：从“手填 JSON 算术题”升级为“从真实模拟内核自动提取的动态平衡与关卡图论探针”
- **目标文件**：
  - `design_v2/verifiers/balance_and_level_gate.py`
  - `design_v2/verifiers/blackbox_playtest_runner.mjs`
  - `design_v2/runtime/ludus_combat_fairness_kit.js`、`design_v2/runtime/ludus_economy_balance_kit.js`
- **抽象原则**：
  - 为什么四款游戏 **0/4** 填写 Pillar 6 的 `SPACE_TIME_LOCK.json` 账本？因为让开发者手工把代码里的技能伤害、商店价格、关卡连接关系再抄写一遍成静态 JSON，既繁琐又容易与真实代码脱节（甚至可以手填一份完美假 JSON 骗过门禁，而真实代码里数值完全崩坏！）。
  - **`v9.0` 根本性变革**：禁止静态自报账本！直接通过 Headless Runner（Web 侧 Node/Playwright 加载 `sim_core`，Godot 侧 `--headless` 运行战役探针脚本）从真实运行时**自动抓取**：
    1. 全部招式/武器/技能的真实 `(耗时帧/SP消耗, 期望DPS/削韧/无敌帧)` → 自动喂入 **B20（Schreiber & Romero）** 传递性费用残差与非传递克制矩阵审计；
    2. 每一波真实遭遇战的敌我编制与 AI 攻击令牌时间轴 → 自动喂入 **B04（Kramarzewski Lanchester 战损）** 与 **B22（Millington 15f/24f C-BOT 人类反应延迟胜率探针）**；
    3. 关卡传送点、锁钥开关、存档点与捷径连通图 → 自动喂入 **B19（Totten 空间拓扑与折返比）** 与 **B02/B21（Sylvester 动词涌现度 & Adams/Dormans 经济源汇通胀率）** 审计。
- **防作弊反例测试**：在 `SPACE_TIME_LOCK.json` 写一份看似均衡的静态数值，但在 `sim_core.js` 里把脉冲手枪改成 0 消耗秒杀全屏（破坏非传递均衡与心流曲线），断言运行时提取探针无视静态 JSON、直接捕获真实模拟失衡并报错。
- **实机验收标准**：23 本经典书籍在旗舰项目（`liaozhai-hd2d-chronicles` 与 `neon-echo-25d`）上的实测激活率从 `17~19 / 23` 提升至 **`23 / 23`（100% 运行时实证闭环）**，真正让 `ludus-harness` 从“视觉与代码规范检查器”蜕变为“兼具大师级审美与硬核可玩性纵深的游戏工业母机”。

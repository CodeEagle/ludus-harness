# LUDUS-HARNESS v4.1 → v4.3：通用物理底座 × 品类插件包、拓扑三波次派发与无跳关连续黑盒浏览器探针架构
## (`07_LUDUS_HARNESS_V4_ARCHITECTURE.md`)

> **v4.3 最新升级指针**：v4.3 清零了 Carbon 独立审核的全部 4 项 P0 与 10 项 P1 缺陷，全面升级为**电影摄影与游戏 Look-Dev 核心美学栈**（OKLCH + Notan + Movie Barcode + 3D Hald-LUT/AgX + 2D 法线 `_n.png` + Best-of-$N$ + BBox VLM 盲审）并集成开源游戏 Harness 原语（确定性回放 SHA-256 + Delta-Debug Fuzzer + 6 帧 Contact Filmstrip）。完整 v4.3 规范见 [`09_LUDUS_HARNESS_V43_CINEMA_LOOKDEV_AND_OPEN_HARNESS.md`](09_LUDUS_HARNESS_V43_CINEMA_LOOKDEV_AND_OPEN_HARNESS.md)，v4.2 历史基线见 [`08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md`](08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md)。

> **演进背景（5 款实机游戏深度复盘 + 《烬羽回廊》二次硬核复审）**：
> 在历经《苍穹折跃》（Shmup）、《灰烬圣所》（Survivors）、《奇点纪元 v1/v3》（CCG+AVG）、《谐振纪元》（Rhythm）与《烬羽回廊》（Platformer Action）实战与深度复审后，LUDUS-HARNESS v4.1 在 v4.0 五大支柱基础上封堵了四道假阳性后门：
> 1. **根除跨品类“僵尸代码”硬塞（`GENRE-V4-01 / 02`）**：将通用物理/认知定律与品类专属机制彻底解耦为 `genres/*.json` 插件包，并对跨品类伪造参数执行反向污染阻断。
> 2. **两波次同心圆门控派发 + 真实运动学/通关率铁闸（`WAVE1-V4-01`）**：Wave 1 锁死 `SPACE_TIME_LOCK.json`，并在 v4.1 中直接挂载 Node 仿真探针实测平地单跳高度 vs 各房首块高台高度差、单向穿透跳台零撞头、禁外边界单墙无限蹬墙、玩家坠崖回传与怪物坠崖判死、弹幕撞墙阻挡，同时强制要求 `skilled` Bot 全程通关率 `>= 0.60`、`avg_max_room >= (total_rooms - 1) * 0.85`。
> 3. **永久废除 `?scene=` 跳关捷径的独立黑盒 Playwright 连续闯关探针（`BLACKBOX-V4-01 / 02 / 03`）**：`blackbox_playtest_runner.mjs` 禁止使用 `?scene=` 参数瞬移摆拍，强制从无参数标题页点击开始并闭环操作连续闯关至终局 Boss 房采集 `>= 4` 张真机截图，同时扫描状态树零 `NaN`（拦截弹反 `hitStopFrames = NaN`）、零深渊永坠死锁、标题页角色零悬空展翅定格、键位说明具备深色衬底零亮斑撞车。
> 4. **把 Bruce Block 视觉分层与 Hodent/Anthropy 认知心流转化为像素与序列算子（`VIS-V4-01` & `PACING-V4-01`）**：实测核心交互区的数字眯眼法（Gaussian Squint）前景对比剥离度与背景高光压制比，校验首屏无说明书文字墙、同屏 HUD 信息簇 `<= 6` 以及关卡锯齿状张弛交替。
> 5. **同角色跨精灵板身份统一性与 `#D8DCE2` 灰底毛边净化门禁（`ART-V3-01 / 02` & `ART-V4-03`）**：强制多表角色生成通过 `image_references` 锚定同一张基准原画，像素级校验 `hero_*` 跨姿态色相余弦相似度 `>= 0.93`、冷暖色调漂移 `<= 0.045`，以及全切片透明轮廓 `2px` 邻域内 `#D8DCE2` 摄影棚灰边残留率 `<= 10.5%`。

---

## 1. 目录拓扑与核心组件清单

```text
design_v2/
├── 07_LUDUS_HARNESS_V4_ARCHITECTURE.md          # v4.0/v4.1 架构基线（本文档）
├── 08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md # v4.2 美术品味、8项实机手感探针与双模型派发架构
├── genres/                                      # [Step 1] 品类专属插件包（Genre Cartridges，含 v4.2 阈值）
│   ├── rhythm.json                              # 音游：硬件音频时钟、拍点互相关 >=0.85、禁跳跃/弹幕僵尸码
│   ├── platformer_action.json                   # 平台动作：非牛顿重力、单向平台、8项手感探针阈值与美术品味约束
│   ├── shmup_survivors.json                     # 弹幕/割草：>=4 武器拓扑、>=6 敌弹运动学（含分裂与曲率）
│   └── ccg_strategy_avg.json                    # 卡牌/策略：>=3 策略 Bot 蒙特卡洛非退化矩阵、禁动作/弹幕僵尸码
├── orchestrator/
│   └── ludus_multi_agent_dispatcher.py          # [Step 2] 支持 --backend {auto,agy-cli,gemini-dispatch-queue} 与 Neon/Carbon 双模型派发
├── foundry/
│   └── land_raw_art.py                          # [Step 5] 原画通道 preflight、无损 PPTX 解包桥与前景掩码血统签发器
└── verifiers/
    ├── ludus_v4_gate.py                         # [统一入口] 默认开启全部 v4.2 严格连续黑盒、美术品味与实机手感门禁
    ├── commercial_art_and_depth_gate.py         # 主控审计引擎（v4.2）
    ├── art_taste_and_bible_verifier.py          # [v4.2] Art Bible、反廉价光球/胶囊 UI/土黄泥浆、多帧动画与 VLM 盲审
    ├── game_feel_live_probe.py                  # [v4.2] 8 项确定性 Node 实机物理与战斗手感因果探针
    ├── blackbox_playtest_runner.mjs             # [v4.2] 纯 DOM 延迟探针 + UI 品味审计 + 无头 Chromium 连续闯关探针
    ├── genre_cartridge_verifier.py              # [Step 1 & 2] 品类深度、Node 运动学可达/死锁探针与多 Bot 通关率校验器
    ├── visual_cognitive_pacing_verifier.py      # [Step 4] Block 数字眯眼法前景剥离 + 反过曝雾带 + Hodent/Anthropy 锯齿心流
    ├── game_feel_telemetry_verifier.py          # [v4.2] 60fps 帧级遥测、ablation 震屏空壳审计与实时手感整合校验器
    └── test_ludus_v42_gates.py                  # [v4.2] 历史样本回归、8 项手感沙盒、合成图与派发器全量自动化测试
```

---

## 2. 标准作业命令（本地可移植 CLI Runbook）

### 2.1 一键发起两波次同心圆 + Carbon 独立盲审多 Agent 派发
```bash
python3 design_v2/orchestrator/ludus_multi_agent_dispatcher.py \
  --project-root ~/tasks/my_new_game_v42 \
  --project-tag NewGameV42 \
  --genre auto \
  --backend agy-cli \
  --executor-model gemini-4-neon-high \
  --reviewer-model gemini-4-carbon-high \
  --wave all \
  --game-prompt "你的游戏需求描述"
```

### 2.2 运行独立黑盒终极门禁（`ludus_v4_gate.py`）
```bash
PYTHONPATH=design_v2/verifiers python3 design_v2/verifiers/ludus_v4_gate.py \
  --project-root ~/tasks/my_new_game_v42 \
  --html ~/tasks/my_new_game_v42/dist/index.html \
  --genre auto \
  --require-wave1-lock \
  --require-art-taste \
  --require-live-feel-probe \
  --json-out ~/tasks/my_new_game_v42/audit/v42_gate_final_report.json
```

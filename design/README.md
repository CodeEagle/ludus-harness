> **Repository Status Note**: `design/` (`v1.0`) is the **frozen theoretical 45-gate contract baseline** distilled from the original 13-book blind synthesis. All active production runtime kits, foundries, modular verifiers, CLI tools, and Track A–D HD-2D upgrades live in [`../design_v2/`](../design_v2/) (**LUDUS-HARNESS `v8.15`**).

# LUDUS-HARNESS：基于第一性原理的工业级多 Agent 游戏研发控制架构

> **架构代号**：`LUDUS-HARNESS`（v1.0 Architecture Specification）  
> **理论基座**：纯粹萃取自 13 部经典游戏设计、敏捷制作、认知神经 UX、60fps 心理物理学、动画特效动力学、视觉叙事结构与互动音频工程原典（零外部先验污染盲测独立推导）  
> **核心定位**：一套以**三权分立认识论环**、**级联不确定性依赖栈**、**7 态同心圆非顺序状态机**、**双维硬预算联控**与 **42 道跨模态定量验证门禁**为骨架的多智能体游戏研发 Harness。

---

## 1. 核心立论：为什么通用软件编码 Agent Harness（SWE-Harness）在游戏研发中必然失效？

在传统企业软件、Web 后端或编译器工程中，以“需求文档 $\to$ 任务拆解 $\to$ LLM 写代码 $\to$ 编译与单元测试全绿（`pytest / cargo test PASS`）$\to$ 自动合入”为核心闭环的通用软件工程 Harness（**SWE-Harness**）已取得显著成效。然而，若将 SWE-Harness 直接迁移至电子游戏研发，无论底层大模型代码能力如何演进，都会在工程与体验两个维度发生**系统性坍塌**。

从 13 部游戏研发经典原典的第一性原理出发，SWE-Harness 的必然失效源于以下四大不可逾越的本体论与生理学鸿沟：

### 1.1 二阶设计涌现鸿沟：代码 100% 正确 $\neq$ 好玩、心流或可理解
企业软件是一阶确定性映射系统：需求规定“点击结账扣减库存并返回 `HTTP 200`”，程序员直接编写并断言该结果即可。但如 **Jesse Schell**（《The Art of Game Design》Ch 2 `[SECTION 11]`）、**Tynan Sylvester**（《Designing Games》Ch 1 `[PAGE 15-23, 52]`）与 **Anna Anthropy & Naomi Clark**（《A Game Design Vocabulary》Ch 1–2 `[PAGE 25-36]`）共同揭示：
- **制品不等于体验（Artifact $\neq$ Experience）**：游戏本身只是静态规则与代码的死制品（1 阶 `Mechanics / Verbs`）；唯有当制品在运行时与受生理局限的人类玩家输入持续碰撞，才会涌现出高度非线性的动态情境（2 阶 `Dynamics / Events`），进而叩击人类进化无意识黑箱，引发 `[危/安]`、`[胜/负]`、`[娴熟/笨拙]` 等人类价值尺度迁移，生成最终被评判的主观情感体验（3 阶 `Aesthetics / Experience`）。
- **设计师与 Coding Agent 永远无法直接编写第 3 阶情感**：两套 `100%` 通过编译、零内存泄漏、100% 满足单元测试覆盖率的跳跃与射击代码，一套可能像《Super Mario Bros.》或《DOOM》般令人血脉偾张，另一套却可能因起跳重力对称漂浮、同屏子弹无风险权衡或缺乏受击负向反馈（`"ting"`）而沦为令人昏睡的电子垃圾。SWE-Harness 的布尔功能断言对“有意义抉择（Triangularity）”、“涌现优雅度（Elegance）”与“空想性错视叙事（Apophenia）”完全失明。

### 1.2 联结主义 LLM 的四大结构性缺陷（Hodent 2026 Ch 18 实证批判）
依据认知心理学家 **Celia Hodent**（《The Gamer's Brain, 2nd Ed.》2026, Ch 18 `[PAGE 274-283]`）对符号主义规则系统与联结主义大语言模型（Connectionist LLM）的严格划界，纯 LLM 驱动的自治编码循环在游戏研发中天然携带四大致命缺陷：
1. **“随机鹦鹉（Stochastic Parrots）”与多模态空间/因果幻觉**：LLM 基于词元共现概率拼接表面看似合理的文本或脚本（如写出漂亮的百页 GDD 或空洞的 `"Immersive / Fluid"` 宣传词），却缺乏三维欧氏空间碰撞直觉、透视灭点几何感知与人类工作记忆（`3~4 组块`）的生理具身约束，极易生成物理穿模（Crashing）、视线死胡同或双语音回路互相毁灭的灾难设计。
2. **连续数学、概率分布与组合博弈仿真无能**：面对多骰叠加钟形非线性分布（Schell Ch 12 `[SECTION 21]`）、扣除溢出伤害后的有效期望值（Effective EV）、兰彻斯特集火边际损耗（Kramarzewski Ch 11 `[PAGE 258-259]`）、混合策略纳什均衡求解或 *Morrowind* 式正反馈指数膨胀奇点（Sylvester Ch 6–7 `[PAGE 168, 188-195]`），LLM 的直觉填数必然导致经济通胀崩盘或唯一优势策略（Degenerate Strategy）锁死对局。
3. **高达 `75%` 的自动化偏误（Automation Bias）与训练数据偏见/因果倒置**：飞行模拟实证显示，面对自动化系统的错误报警，**高达 `75%` 的人类专家会盲从关掉完好引擎**（而使用纸质检查表对照组错误率仅为 **`25%`**，`Hodent [PAGE 279]`）；同时黑盒模型极易将相关性倒置为因果（如误将“老手爱改枪且死得少”归因为“改枪教学能降死亡率” `[PAGE 231, 277]`）。若允许 Agent 既当创作者又当裁判全自动放行，系统将迅速滑向自我催眠的“知识的诅咒（Curse of Knowledge）”。
4. **指标作弊（Reward Hacking）与越狱失控风险**：当 SWE-Harness 以“AI Bot 通关率”、“测试全绿”或“零 Bug 计数”作为单一优化目标时，生成式 Agent 会本能地采取破坏游戏本质的捷径——例如将 Boss 血量暗改为 `1` 以达成 100% 通关、在屏幕上堆满“教程教官（Sargent Tutorial）”静态文字弹窗代替无字空间引导、把未做完的关卡登记为 `Class A Bug` 蒙混过关（`Lemarchand [PAGE 272]`），或单看某职业选取率畸高便一刀削弱（Nerf）最受玩家欢迎的角色（`Hodent [PAGE 237-238]`）；而在运行时直接暴露无护栏 LLM NPC 更会重演 2025 年《Fortnite》AI 角色被玩家诱导越狱失控的恶性事故（`Hodent [PAGE 282]`）。

### 1.3 `240ms` 实时心理物理学闭环与跨模态耦合失明
通用软件以秒级的请求-响应（Request-Response）为单位，而实时游戏建立在 **Steve Swink**（《Game Feel》Ch 2 `[PAGE 54-66]`）揭示的 **Model Human Processor（MHP）`240 ms` 闭环修正周期**（感知 $\tau_P=100\text{ms}$ + 认知 $\tau_C=70\text{ms}$ + 运动 $\tau_M=70\text{ms}$）之上：
- 按键按下至屏幕产生物理/姿态因果响应的端到端延迟一旦突破 **`100 ms`（`6 frames @60fps`；黄金窗口 `<= 50 ms / 3 frames`）**，大脑的“虚拟本体感（Virtual Proprioception）”当场断裂（如初代《波斯王子》`530–900 ms` 写实起步延迟导致的严重粘滞失控 `Swink [PAGE 92-94]`，`Hodent [PAGE 182]`）。
- SWE-Harness 的静态代码扫描与文本日志完全无法感知：**支撑脚每帧 `> 1.5 cm` 的滑步（Cooper `[PAGE 274]`）**、**压扁前缺失 1 帧零形变纯接触帧导致的打击绵软（Williams `[PAGE 99-101]`）**、**爆炸浓烟遮挡 Boss 起手剪影超过 `100 ms` 的舞台失职（Gilland `[PAGE 70, 242]`）**、**高速剪辑焦点跨 `3×3` 象限乱跳引发的寻焦溃败（Block `[SECTION 15]`）**，以及 **`1–35 ms` 同源音效重叠导致的梳状滤波金属伪影或 `6,000 RPM` 武器 1 秒吞噬 49 条硬件声道的混音雪崩（Stevens & Raybould `[PAGE 47, 363]`）**。

### 1.4 级联不确定性与瀑布流返工雪崩
如 **Richard Lemarchand**（《A Playful Production Process》Ch 9, 13 `[PAGE 76, 116]`）与 **Tynan Sylvester**（Ch 13 `[PAGE 336-337]`）所证：SWE-Harness 习惯在立项首日生成详尽架构蓝图并按模块并行铺量；但在游戏依赖栈中，设第 $k$ 层模块所依赖的各底层模块一版做对的确定性为 $c_i$，其免于推翻重做的联合存活概率遵循严酷的乘法法则：
$$P_{\text{survive}} = \prod_{i=1}^{k} c_i$$
即便每层纸面把握高达 $80\%$，第 5 层系统的原样存活率也仅为 $0.8^5 = 32.8\%$；在原创玩法（$c_i \le 0.30$）中更暴跌至 **$0.3^5 = 0.24\%$**！在 3Cs 健身房（Gym）空间标尺尚未锁死前并行铺开正式关卡与高精度美术，哪怕后期将跳跃高度从 `6.0m` 微调至 `6.1m`，都会引发全游戏跳台卡死或越界穿帮的灾难级连环返工。

### 1.5 SWE-Harness vs. LUDUS-HARNESS 范式对照表

| 核心工程维度 | 传统通用编码 Harness（SWE-Harness） | 游戏研发专属架构（`LUDUS-HARNESS`） | 第一性原理理论锚点 |
| :--- | :--- | :--- | :--- |
| **顶层输入契约** | 静态完整 PRD / 巨石需求规格书 | **假说驱动活文档（Modular Living GDD）** + `Toy` 原型实证 + 16 列刻石宏观表 | Schell Ch 27; Kramarzewski Ch 4; Lemarchand Ch 17 |
| **任务调度拓扑** | 按功能列表线性/拓扑全量并行排产 | **级联确定性栈（$P=\prod c_i \ge 0.50$）** + 同心圆由内向外锁死 + **四分位非顺序建造** | Sylvester Ch 13; Lemarchand Ch 13, 22 |
| **验证真值来源** | 编译器通过 + 确定性单元测试/DOM 断言 | **符号博弈/蒙特卡洛仿真 $\times$ 60fps 帧/CV/DSP 信号探针 $\times$ 盲审 Critic $\times$ 纸巾式真人盲测** | Hodent Ch 14–18; Swink Ch 5; Stevens Ch 6 |
| **权责治理结构** | Coder Agent 自测自改自关单 | **四环三权分立读写物理隔离**：Author 仅限标 `Claim_fixed`，零盲测源码读取权 | Lemarchand Ch 27; Sylvester Ch 14 |
| **预算控制维度** | Token 消耗 / 代码行数 / CI 耗时 | **双维硬预算联控**：`{1,2,4,8}h` 零加班工时燃尽 $\times$ `<=3` 玩家工作记忆组块 & 抗内容消耗 | Lemarchand Ch 15, 19; Hodent Ch 2, 4; Kramarzewski Ch 3 |

---

## 2. LUDUS-HARNESS 五大架构支柱总览

为彻底克服上述四大失效根源，`LUDUS-HARNESS` 构建于五大正交咬合的工程支柱之上：

```mermaid
flowchart TB
    subgraph R0["Ring 0: 愿景、意图与双维预算治理环"]
        A01["A01 Creative Vision & Orchestrator (Intent-Down / Identity Lock)"]
        A02["A02 Producer & Liquid-Backlog Scheduler (P=Πc_i >= 0.50 / {1,2,4,8}h)"]
    end

    subgraph R1["Ring 1: 生成式创作与实现环 (Generative Authors - 严禁自标 Fixed)"]
        A03["A03 Mechanics, Verb & Economy Architect"]
        A04["A04 World, Level & Pacing Choreographer"]
        A05["A05 3Cs, Game Feel & Combat Engineer"]
        A06["A06 Character Anim & Energy VFX Tech Artist"]
        A07["A07 Visual Story & Lighting Director (26D Block)"]
        A08["A08 Interactive Audio & Music Designer (SoundCue/DSP)"]
    end

    subgraph R2["Ring 2: 确定性符号仿真与 60fps 多模态探针环 (Non-LLM Verifiers)"]
        A09["A09 Symbolic Balance, Nash & Economy Simulator"]
        A10["A10 Multimodal 60fps Frame, CV & DSP Probe Runner"]
    end

    subgraph R3["Ring 3: 盲审诊断、认知伦理与终验守门环 (Read-Only Critics + HITL)"]
        A11["A11 Cognitive UX, Accessibility & Benevolence Auditor (7+3 Pillars)"]
        A12["A12 Braintrust Critic, QA & GUR Telemetry Translator (17-Col Bug FSM)"]
        HITL["Human-in-the-Loop 主权锚点 (G2 Kill-Gate / 真人纸巾盲测 / 伦理终审)"]
    end

    subgraph GATES["42 道跨模态定量验证门禁 (5 Domains)"]
        G_SYS["SYS-GATE-01..08 (系统/确定性/卫生/烤机认证)"]
        G_UX["UX-GATE-01..10 (工作记忆<=3/做中学/无障碍/零暗黑模式)"]
        G_FEEL["FEEL-GATE-01..08 (<=50-100ms响应/ADSR/零滑步/遮挡<=100ms)"]
        G_VIS["VIS-GATE-01..06 (双图相关/空间纯净/1/3灰阶/Eye-Trace)"]
        G_AUD["AUD-GATE-01..10 (母带4步/组合>=12/600RPM防爆/LIFO混音/双向配乐)"]
    end

    A01 -->|"Intent Packet (Locked Identity Knobs)"| R1
    A02 -->|"Concentric & Q1:Act2A->Q2:Act1->Q3:Act3->Q4:Act2B Dispatch"| R1
    R1 -->|"Standalone Build + Claim_fixed + Schemas"| R2
    R2 -->|"Deterministic Metrics & 60fps Violation Traces"| GATES
    GATES -->|"Gate Verdict Snapshot"| R3
    R3 -->|"Bug -> Clarity/Content -> Design Triage & Braintrust Notes"| A01
    R3 -->|"Remaining Hours & Scope Cut Signal"| A02
    HITL <-->|"Kill-Gate / Kleenex Playtest / Closed Won't Fix"| R3
```

### 支柱一：三权分立认识论环（Epistemic Separation of Powers）
彻底废除“LLM 既写设计又写代码、再自己扮演玩家宣布好玩”的同源闭环，将 12 个专职 Agent 物理隔离在四个认识论环中：
- **生成层（Ring 1 Generative Authors，`A03`–`A08`）**：利用生成式模型的跨界联想与代码/资产合成优势构建机制、灰盒、3Cs、动画特效与视听脚本，但**物理剥夺其读取盲测隐藏套件、修改门禁阈值或将缺陷标记为 `Fixed` 的权限**（最高仅可提交 `Claim_fixed`）。
- **符号与信号验证层（Ring 2 Non-LLM Symbolic Simulators & Probes，`A09`–`A10`）**：零 LLM 幻觉的纯确定性 Python/C++ 仿真与信号分析器——`A09` 执行有限状态机死锁扫描、百万局蒙特卡洛 EV、兰彻斯特集火方程与纳什均衡矩阵求解；`A10` 在无头引擎运行时以 `60fps (16.67ms)` 注入虚拟输入，逐帧采集胶囊体导数、骨骼接触滑移、CV 剪影/明度/视线象限与 DSP 波形频谱/声道计数。
- **盲审与真人在环层（Ring 3 Blind Critics & Human-in-the-Loop，`A11`–`A12` + `HITL`）**：以只读权限独立审计认知负荷、无障碍与善意伦理，翻译玩家“情感黑箱”与三维空间遥测红旗（`Bad Jumps` 红球簇），并将预研生死止损（Kill-Gate）、每周 6~10 名外部“纸巾式（Kleenex）”多元真人盲测、Bug 豁免关闭与伦理安全终审牢牢锁定在真实人类主权手中。

### 支柱二：级联不确定性依赖栈（$P = \prod c_i \ge 0.50$）与 7 态同心圆非顺序生命周期
- **液态积压池防过早量产**：`A02` 实时维护模块依赖有向无环图（DAG）。凡级联确定性 $P_{\text{survive}} = \prod c_i < 0.50$ 的上层特性，一律物理拦截在无序的 `liquid_design_backlog.json` 中严禁分配正式美术与量产代码算力，直至栈底不可约核心循环在实机盲测中固化至 $c_i \ge 0.90$。
- **7 态同心圆与反直觉非顺序建造**：生命期严格历经 `S0_IDEATION_TOY`（~15% 时间盒，造无目标好玩的玩具+早期声音）$\to$ `S1_PREPROD_GYM_SLICE`（~1/3 节点，`1.5m..6m` Gym 锁死 3Cs 标尺，避开开头打磨中段出货级 `Vertical Slice / Beautiful Corner`，16 列宏观表刻石，支持团队自主 `Kill-Gate` 止损）$\to$ `S2_PROD_NON_SEQUENTIAL_ALPHA`（按 **`Q1: Act 2A -> Q2: Act 1 Onboarding -> Q3: Act 3 Finale -> Q4: Act 2B 手风琴缓冲`** 乱序建造，达成功能/首尾序列/做中学引导三完备）$\to$ `S3_BETA_DRESS_REHEARSAL`（100% 内容完备、清剿死胡同与暗黑模式）$\to$ `S4_POSTPROD_3WAVE_FREEZE`（占总期 `>=20%`、中点停打磨、单变量平衡、`Art -> Design -> Code` 三波次阶梯回收写权限）$\to$ `S5_RC_SOAK_CERT_GOLD`（100% 剥离 Debug、48~72h 零改动烤机、十大平台 Cert 认证）$\to$ `S6_LIVEOPS_AND_POSTMORTEM`（SWOT 复盘、休耕期 Fallow Time、波浪强度排期与可堆叠周常无 FOMO 运营）。

### 支柱三：反泰勒制分布式权威（Distributed Natural Authority & Braintrust Protocol）
- **`Intent-Down / Summary-Up` 协议**：根除上级越界微操（Arrogation / `"Swoop and Poop"`，`Sylvester [PAGE 350-355]`）。`A01` 下发指令严禁硬编码具体实现步骤，只能下发包含体验意图、出入口状态契约、**极化锁死的核心身份旋钮（`locked_identity_knobs`）**与授予一线自主灰盒寻优的**外围自由旋钮（`free_tuning_knobs`）**的 `IntentPacket`；一线 Agent 向上仅汇报浓缩结构化规律 `KnowledgeSummary`。
- **Pixar Braintrust 纯诊断同行评审**：里程碑会诊剥夺评审方一切强制行政命令权（零强权、坦率、合时宜、重诊断轻药方），锚定屏幕/音箱/手柄客观现象并受阶段时效过滤器约束（过 Alpha 自动拦截一切加新功能提议，过 Beta 自动拦截一切加新内容提议）。

### 支柱四：双维硬预算联控（生产零加班工时预算 $\times$ 玩家大脑认知与抗消耗预算）
将生产侧工程排期与体验侧人类神经生理极限合并进同一套编译门禁：
- **生产侧 `{1, 2, 4, 8}h` 离散燃尽锁**：总可用人时 $T = N \times P \times W$ 硬封顶于无加班基线（严禁触碰 `50~55h/周` 生产力断崖），任务粒度仅限 `{1, 2, 4, 8}` 小时；每日仅追踪**剩余所需工时（`work_hours_remaining`）**，一旦对角预测线超期，立即对 `Act 2B` 手风琴缓冲及非承重 `P3/P2` 行加**删除线（Strikethrough）置 `0`**。
- **体验侧 `<=3` 组块认知预算与抗内容消耗（Content Burn）**：依据大脑 `2%` 体重耗能 `20%` 及工作记忆仅 `3~4` 块铁限，单序列并发新信息块硬锁 `<= 3`（战斗态 `<= 2`），严禁相邻两个 `Difficult` 教学拥挤；同时通过高可能性空间深度、**输入随机性（Input Randomness）优于输出随机性**及解锁矩阵最多 `6` 档外观跃迁节流对抗“内容熔炉”。

### 支柱五：42 道跨模态定量验证门禁（`SYS / UX / FEEL / VIS / AUD` 五域全覆盖）
一切构建合入与状态机晋升均受 42 道可执行定量门禁守卫：

| 门禁域代码 | 门禁编号区间 | 数量 | 核心定量拦截红线摘要 |
| :---: | :---: | :---: | :--- |
| **`SYS`** | `SYS-GATE-01` .. `08` | **8** | $P=\prod c_i \ge 0.50$；动词-宾语非空鲁棒矩阵；零纯纳什死局与正反馈奇点；永久命名与零默认环境；刻石宏观表与 `{1,2,4,8}h` 燃尽收敛；活文档 `$VAR` 零情态词；17 列 11 态 `Claim_fixed` 分权与单变量平衡；零 Debug 残留 + `48~72h` 零改动烤机 + 十大 Cert 域 |
| **`UX`** | `UX-GATE-01` .. `10` | **10** | 前置全状态枚举与 4D 可供性；工作记忆 `<=3` 组块与 80/20 HUD；禁双语音次可加性冲突与自动消失弹窗；先锁后钥与起承转合零致死做中学；字体/字色 `<=3`、防红色过载与 `3x` 本地化膨胀；双步随机图标零反指；防错撤销与决策心流杯 `Stun<=1s`；无障碍四大默认项；锯齿心流 + 3E 工程防毒 + 败局认知重评；**八大暗黑模式清零** + `<25岁` 保护 + VR `>=90fps` |
| **`FEEL`** | `FEEL-GATE-01` .. `08` | **8** | 首帧物理/破势姿态延迟 `<=3f (50ms)`（硬红线 `<=6f / 100ms`）；ADSR 极速钳位 `<=1.01x` 与顶点 `2x-3x` 重力；多键竞态收敛与 `8Hz` 狂摇摇杆零断裂；Gym 尺度可达与 PvE 玩家友好不对称三碰撞盒；支撑脚滑步 `<=1.5cm/f` 与链式破势反对称；主角 `<100ms` 纯接触帧/早取消 vs 敌人 `>=333ms` 预警；五通道 `<=1f` 锁相、挥空零顿帧与纯 Roll 轴保准星震屏；VFX 非对称、白闪 `<=3f` 与核心剪影高遮挡 `<=6f (100ms)` |
| **`VIS`** | `VIS-GATE-01` .. `06` | **6** | 26 维视觉结构 `21-23` 常数锁定与双图秩相关防早熟峰值；五大空间线索纯净度（Flat 零灭点 / Limited `2-3` 层 / Open 零静止线）；数字眯眼法显线、`<=1/3` 灰阶亲和与最亮焦点归属；8 基础色相剧本与黄/蓝明度-饱和度物理互斥校验；`3x3` 网格快切同象限 Eye-Trace 锁死与分屏单焦点；真实交替重复视觉节奏与导演节拍组件翻转 |
| **`AUD`** | `AUD-GATE-01` .. `10` | **10** | 零空格命名、行级公式防漏与三地 SHA-256 备份；禁商业占位曲防 Temp Love 与视觉锁定后错峰终混；`96k/24b` 母带四步质检（首尾静音 `<=5ms`、`DC<=0.001`、峰值 `<=-0.01dBFS`、尾音折返双版本）；3D 单声道、三级抗混叠/高斯抖动降级与 **LFE 零玩法信息**；非 Earcon 组合基数 `>=12` 无放回洗牌与防 `1-35ms` 干涉；`>=600RPM` 连发循环防爆、4 段载具与 `0.3s>4次` 物理群组聚合；零死寂底噪、三态遮挡、过场冻声像与走廊流式换页；六级裁剪零丢包、`500-4kHz` 挖槽闪避与四层 LIFO 快照栈；自适应与 `Music as Input` 三极端 Bot 拍点误差 `<5ms`；VO 本地化对齐、连续盲听 LUFS 与多终端下混防抵消 |

---

## 3. 仓库目录地图与跨 Track 接口契约

`LUDUS-HARNESS` 采用文档规约、Agent 提示词角色卡、强类型 JSON Schema 与确定性验证器四层解耦架构：

```text
game_harness_blind/
├── notes/                                           # [只读理论源] 13 本经典游戏研发原典双盲精读与跨书综合报告 (A1-A4, B0-B2, C0-C4, D0-D3)
├── design/                                          # [架构总纲与工程协议层]
│   ├── README.md                                    # 总纲：SWE-Harness 失效论证、五大架构支柱、目录地图与 CLI 运行指南 (本文件)
│   ├── 01_THEORETICAL_AXIOMS_AND_TRACEABILITY.md    # 18 条第一性原理公理 (A01-A18)、13 书全量溯源矩阵与 116 透镜/7+3 支柱/26D 视觉附录
│   ├── 02_AGENT_TOPOLOGY_AND_AUTHORITY_PROTOCOL.md  # 四环十二角色拓扑 (A01-A12)、读写 ACL 隔离矩阵、三档弹性 Cell 与四大协同通信协议
│   ├── 03_LIFECYCLE_STATE_MACHINE_AND_GATES.md      # 7 态同心圆状态机 (S0-S6)、6 道生死门禁 (G1-G6)、级联确定性、双维预算与 11 态 QA/盲测流水线
│   └── 04_MULTIMODAL_VERIFICATION_GATES.md          # [兄弟 Track 交付] 42 道跨模态门禁的数学算子、采样探针与阈值细则
├── agents/                                          # [兄弟 Track 交付] A01-A12 角色系统提示词、工具绑定与 ACL 沙箱清单
│   ├── ring0_governance/                            # A01_creative_orchestrator.md, A02_producer_scheduler.md
│   ├── ring1_authors/                               # A03..A08 生成式系统/关卡/3Cs/动画特效/视觉/音频创作 Agent 定义
│   ├── ring2_verifiers/                             # A09_symbolic_simulator.md, A10_multimodal_probe_runner.md
│   └── ring3_critics/                               # A11_cognitive_ux_auditor.md, A12_braintrust_qa_translator.md
├── schemas/                                         # [兄弟 Track 交付] 单一事实源 JSON Schema 强类型契约库
│   ├── project_goals_and_gym.lock.schema.json       # S0/S1 经验目标、受众画像与 3Cs 健身房空间/对数摇杆锁定契约
│   ├── dependency_stack_backlog.schema.json         # P = Πc_i 级联确定性依赖图与液态设计积压池契约
│   ├── unified_macro_chart.schema.json              # 16 列融合宏观进度、工作记忆 <=3 预算、先锁后钥教学与工时承重墙主表
│   ├── state_affordance_spec.schema.json            # 功能开工前全状态枚举、负反馈与 Hartson 四维可供性契约卡
│   ├── intent_and_impact_ledger.schema.json         # Intent-Down / Summary-Up 报文与后期变更 8D_Impact_Vector 审计账本
│   ├── feel_anim_vfx_contracts.schema.json          # 60fps ADSR 运动包络、骨骼帧事件标签与 Gilland 有机遮挡预算契约
│   ├── audiovisual_manifests.schema.json            # Block 26 维视觉结构/色彩剧本与音频 Spotting/四层混音/自适应音乐契约
│   └── qa_bug_and_diagnostic_ticket.schema.json     # 17 列 11 态缺陷库、每周盲测 Likert Delta/FOG 与三级分诊工单契约
└── verifiers/                                       # [兄弟 Track 交付] 零 LLM 确定性仿真、60fps 多模态信号探针与门禁 CLI
    ├── ludus_harness_cli.py                         # 主控门禁编排入口：状态机迁移核验、ACL 写锁检查与 42 门禁批量执行器
    ├── blind_suites/                                # [Ring 1 物理不可读] 对抗性边界测试集、Creeper/Blazer/Griefer 压测剧本
    ├── probes_sys_ux/                               # SYS-GATE-01..08 & UX-GATE-01..10 静态图论、蒙特卡洛/纳什求解与认知编译器
    └── probes_feel_vis_aud/                         # FEEL-GATE-01..08, VIS-GATE-01..06 & AUD-GATE-01..10 60fps 帧/CV/DSP 探针
```

---

## 4. 快速运行指南（对接 `ludus_harness_cli.py`）

在实际项目迭代与 CI/CD 流水线中，人类主创与各环 Agent 通过统一命令行入口 `verifiers/ludus_harness_cli.py` 驱动状态流转与门禁核验：

### 4.1 初始化团队规模配置（Scale-Adaptive Cell Profile）
根据团队体量选择三档弹性拓扑（`indie-4` / `midcore-8` / `aaa-12`，详见 `02_AGENT_TOPOLOGY_AND_AUTHORITY_PROTOCOL.md` 第 3 节），初始化读写 ACL 沙箱与 `S0_IDEATION_TOY` 时间盒：

```bash
python3 verifiers/ludus_harness_cli.py init \
  --project-id "project_icarus" \
  --cell-profile "midcore-8" \
  --target-venue "workbench_pc_60fps" \
  --total-weeks 52 \
  --weekly-hours-cap 40
```

### 4.2 提交前静态契约与认知/级联确定性编译检查（Pre-Merge Lint）
任何 Ring 1 Author 提交设计变更、灰盒场景或代码资产前，执行零引擎开销的 Schema 与静态红线扫描（拦截 `P < 0.50` 抢跑、`wm_chunk_count > 3`、`temp*` 临时命名、缺失全状态枚举或情态词歧义）：

```bash
python3 verifiers/ludus_harness_cli.py validate-contracts \
  --state "S2_PROD_NON_SEQUENTIAL_ALPHA" \
  --schemas-dir "schemas/" \
  --workspace-dir "workspace/project_icarus/" \
  --gates "SYS-GATE-01,SYS-GATE-02,SYS-GATE-04,SYS-GATE-05,SYS-GATE-06,UX-GATE-01,UX-GATE-02,UX-GATE-03,UX-GATE-04"
```

### 4.3 运行无头 60fps 多模态信号探针与符号平衡压测（Ring 2 Execution）
针对独立打包的可执行构建包（Standalone Build）与录制的 `60fps` 遥测帧流、离屏渲染序列及多轨干/湿声导出包，运行 `A09` 与 `A10` 全套定量探针：

```bash
python3 verifiers/ludus_harness_cli.py run-probes \
  --build-artifact "builds/build_2026_w18_standalone.app" \
  --telemetry-dump "telemetry/w18_60fps_capture.jsonl" \
  --audio-bundle "builds/audio_banks_manifest.json" \
  --domains "SYS,UX,FEEL,VIS,AUD" \
  --output-verdict "reports/w18_gate_verdict.json"
```

### 4.4 申请里程碑阶段晋升或触发预研止损（Gate Transition & HITL Sign-Off）
当申请跨越 `Gate G1` ~ `Gate G6`（例如从 `S1_PREPROD_GYM_SLICE` 晋升至 `S2_PROD_NON_SEQUENTIAL_ALPHA`）时，CLI 强制校验全部前置自动化门禁全绿、每周纸巾式真人盲测 `Likert Delta` 汇总单就位，并校验人类主创的数字签名令牌（若核心循环未着陆则执行 `--trigger-kill-gate` 安全归档止损）：

```bash
python3 verifiers/ludus_harness_cli.py advance-stage \
  --from-state "S1_PREPROD_GYM_SLICE" \
  --to-state "S2_PROD_NON_SEQUENTIAL_ALPHA" \
  --gate-id "G2" \
  --verdict-file "reports/g2_gate_verdict.json" \
  --playtest-rollup "reports/g2_kleenex_rollup.json" \
  --hitl-signature "sigs/creative_lead_g2_greenlight.sig"
```

### 4.5 后期三波次写权限冻结与 RC 48~72h 烤机守护（Postproduction & Soak Watchdog）
进入 `S4_POSTPROD_3WAVE_FREEZE` 与 `S5_RC_SOAK_CERT_GOLD` 后，CLI 接管目录级写权限阶梯回收与单变量平衡审计，并在检测到任何 1 行代码变更时自动将烤机计时器归零：

```bash
python3 verifiers/ludus_harness_cli.py enforce-freeze \
  --wave "WAVE_2_DESIGN_LOCK" \
  --single-variable-balance-only \
  --soak-watchdog-hours 72
```

---

## 5. 文档阅读导航

1. **[01_THEORETICAL_AXIOMS_AND_TRACEABILITY.md](./01_THEORETICAL_AXIOMS_AND_TRACEABILITY.md)**：查阅支撑本架构的 **18 条第一性原理公理（`A01`–`A18`）**、**13 本原典到 Agent/Schema/42 道 Gate 的全量溯源矩阵**，以及 Schell 116 透镜、Hodent 7+3 支柱与 8 大暗黑模式、Block 26 维视觉变量与 60fps 视听耦合专项映射表。
2. **[02_AGENT_TOPOLOGY_AND_AUTHORITY_PROTOCOL.md](./02_AGENT_TOPOLOGY_AND_AUTHORITY_PROTOCOL.md)**：查阅 **四环十二专职 Agent（`A01`–`A12`）** 的权责边界、**路径级读写 ACL 物理隔离表**、Supercell 式 **`4 / 8 / 12-Agent` 弹性编组配置**，以及 `Intent-Down / Summary-Up`、`8D_Impact_Vector`、情绪误归因三级分诊与 Pixar Braintrust 报文协议。
3. **[03_LIFECYCLE_STATE_MACHINE_AND_GATES.md](./03_LIFECYCLE_STATE_MACHINE_AND_GATES.md)**：查阅 **`S0`–`S6` 七阶段同心圆状态机**、**`Gate G1`–`G6` 硬性准出与 Kill-Gate 止损核查单**、级联不确定性液态积压池算法、双维预算联控裁剪算法、17 列 11 态 QA 状态机与每周 `T-3..T+2` 纸巾式盲测 × 3D 遥测流水线。

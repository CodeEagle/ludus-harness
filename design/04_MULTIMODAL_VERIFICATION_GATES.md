# LUDUS-HARNESS 04：42 道多模态定量与盲审验证门禁完整技术规约（Multimodal Verification Gates Specification）

- **系统代号**：`LUDUS-HARNESS`（Multi-Agent Game Development Harness — Track H2）
- **规约版本**：`v1.0.0-airgapped`
- **认识论基座**：基于 13 部经典游戏研发原典构建五环分权校验体系（`Ring 0` 主权治理 -> `Ring 1` 同心圆生产 -> `Ring 2` 认知伦理前置护栏 -> `Ring 3` 零剧透同行盲审 -> `Ring 4` 确定性探针、真人 GUR 与回归主权），彻底斩断**知识的诅咒（Curse of Knowledge，Hodent `[PAGE 29-31]`）**、**情感误归因（Emotional Misattribution，Sylvester `[PAGE 23-27]`）**与**瀑布流过早量产（Premature Production，Lemarchand `[PAGE 74-77]`；Sylvester `[PAGE 309-310]`）**。

---

## 0. 全局门禁执行总纲、阶段拓扑与刻意摩擦双签豁免宪章

### 0.1 门禁触发阶段定义（Lifecycle Stage Triggers）
所有门禁精确锚定在 `LUDUS-HARNESS` 主干状态机的五类拦截切面上：
1. **`Pre-Merge`（每次提交/构建静态与无头门禁）**：在 `Ring 1` 任何代码、配置表、灰盒场景、动画切片、着色器或音频资产合入主干前同步触发；任一 `HARD_BLOCK` 直接拒绝 PR 合入并向责任 Agent 返回精确违规坐标。
2. **`S1 Slice`（预研垂直切片绿灯/止损门禁，`~1/3` 周期节点）**：锁死 `gym_metrics.lock.json` 空间网格与一级 3Cs 手感，验收避开开场教学的 **Vertical Slice / Beautiful Corner**、16 列宏观认知表与 `{1,2,4,8}h` 排期预算；未达标则打回迭代或触发人类主创 **Kill-Gate** 止损（Lemarchand `[PAGE 189-191]`）。
3. **`S2 Alpha`（功能、全序列与新手引导完备门禁，`~2/3` 周期节点）**：验收 **Feature Complete + Game Sequence Complete（Logo 至 Credits 首尾贯通）+ 零死亡惩罚情境做中学 FTUE**；过此门禁后物理封死一切新功能入口（Lemarchand `[PAGE 250-255]`）。
4. **`S3 Beta`（100% 内容完备、无障碍与善意伦理一票否决门禁，`~80%` 周期节点）**：全部 Stubs 替换为可出货终版资产，完成 `8+ 人`（必含残障玩家）多日全流程盲测、反暗黑模式清零与全声景实机母带校准（Lemarchand `[PAGE 269-275]`；Hodent `[PAGE 250-263]`）。
5. **`S4-S5 RC`（后期三波次冻结、浸泡烤机与黄金母盘门禁，占总周期 `>= 20%`）**：执行 `Wave 1 (美术/音频) -> Wave 2 (策划/脚本) -> Wave 3 (程序/QA)` 写权限回收、单变量平衡锁、100% 剥离 Debug 残留、48~72h 浸泡烤机（改 1 行代码时钟强制清零）与平台 TRCs/TCRs/LotCheck 终验（Lemarchand `[PAGE 278-292]`）。

### 0.2 三类互补执行主体（Execution Subjects）
- **`[DETERMINISTIC-PROBE]`（确定性自动化探针，归属 `08_qa_telemetry_gatekeeper` & CI 编译器）**：通过 AST/JSON Schema 校验、图论/博弈矩阵求解、60fps 无头逐帧输入注入（Mick West Watcher）、离屏渲染 CV 像素/光流分析、DSP 波形频谱分析与 AI 极端行为 Bot 压测，输出零主观歧义的物理测量值。
- **`[BLIND-CRITIC]`（零剧透同行盲审 Agent，归属 `07_braintrust_peer_critic` & `06_cognitive_ux_ethics_auditor`）**：物理隔离于 `Ring 1` 内部自辩上下文之外，仅消费可执行包实机录屏、多模态截图、音频流与设计契约，执行苏格拉底式透镜审计与 Pixar Braintrust 感官诊断。
- **`[HUMAN-GUR]`（真人用研与人类主权委员会，由 `08_qa_telemetry_gatekeeper` 组织外部受试者 + `HUMAN_SOVEREIGN_BOARD` 终签）**：招募 `6~10 名`从未接触本作的“纸巾式（Kleenex）”真实多元目标玩家（`S3 Beta` 必含残障玩家），采集零交谈前置李克特 5 点量表 `Delta`、FOG 心流网格、`FFWWDD` 访谈与双步随机单页图标问卷；依据 Hodent 自动化偏误警示（`75%` 错误率 vs `25%` 基线，`[PAGE 279-283]`），**严禁由任何 LLM/AI Bot 冒充替代真人受试者**。

### 0.3 刻意摩擦双签豁免宪章（Intentional Friction Waiver Protocol）
游戏并非追求零阻力的报税工具（Schell `[SECTION 20]`；Hodent `[PAGE 126-127]`）。当某项设计故意违反常规便利性以制造特定艺术/恐怖/荒诞张力（如《生化危机》故意放桌子卡住退路、《QWOP》故意解构四肢按键、《神秘海域 3》沉船关故意反转方向感）时，适用分级豁免制度：
1. **`NEVER_WAIVABLE`（绝对不可豁免红线）**：涉及工程损坏、虚假偷渡、生理伤害（VR `<90 FPS`、光敏频闪超标）、音频削波/DC 偏置、Debug 作弊残留及八大掠夺性暗黑模式之门禁，**任何角色（含人类总监）均无权签发豁免**。
2. **`DUAL_SIGN_BOUNDED_WAIVER`（受限双签局部豁免）**：仅针对体验/视觉/节奏类摩擦，必须在 `project_goals_and_pillars.schema.json` 的 `intentional_friction_whitelist[]` 中显式登记：**① 唯一豁免序列/实体 ID（严禁全局通配 `*`）**、**② 支撑的核心体验目标（Experience Goal）**、**③ 跨环双签哈希（`01_orchestrator_director` + `06_cognitive_ux_ethics_auditor`［或视听域对应主管］联合签名）**、**④ 真人 GUR 验证约束（在盲测中证实受试者体验到预期情绪如“紧张刺激”而非“误以为出 Bug 怒退”，FOG `Frustration <= 1.5`）**、**⑤ 到期重审里程碑**。

---

## 域 1：核心系统、动词语法与数值平衡（`SYS-GATE-01` ~ `SYS-GATE-08`）

### `SYS-GATE-01`：依赖栈级联不确定性锁与液态积压池防抢跑门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-01`｜Tynan Sylvester *Designing Games* Ch 11 `[PAGE 309-310]`（Premature Production 反模式）、Ch 13 `[PAGE 332-344]`（Dependency Stack, Cascading Uncertainty & Liquid Design Backlog）；Richard Lemarchand *A Playful Production Process* Ch 13 `[PAGE 112-116]`（同心圆开发法）。
- **② 触发阶段**：`Pre-Merge`（每次模块状态晋升或派发美术/关卡量产工单前）、`S1 Slice`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（依赖图拓扑求解器，由 `08_qa_telemetry_gatekeeper` 自动拦截 `01_orchestrator_director` 的派单请求）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 解析 `dependency_stack_and_liquid_backlog.schema.json` 中的有向无环依赖图 $G = (V, E)$。每个节点 $u \in V$ 按实证成熟度赋予局部确定性先验 $c(u) \in [0, 1]$：`PAPER_HYPOTHESIS <= 0.35`、`GREYBOX_SELF_TESTED <= 0.65`、`KLEENEX_PLAYTEST_VALIDATED >= 0.90`。
  2. 对任意模块 $v$，遍历其可达祖先闭包 $\text{Anc}^*(v) = \text{Anc}(v) \cup \{v\}$，计算联合级联存活确定性：
     $$P_{\text{survive}}(v) = \prod_{u \in \text{Anc}^*(v)} c(u)$$
  3. **`HARD_BLOCK` 触发条件**：
     - 存在循环依赖（$\text{is\_dag}(G) = \text{false}$）；
     - 任意 $P_{\text{survive}}(v) < 0.50$ 的节点被设置为 `GREYBOX_PROTOTYPING` 以外的正式编码或终版美术/音频量产态，或未滞留于 `liquid_design_backlog`；
     - 栈底不可约核心层（`is_core_gameplay_floor == true`）任一节点 $c(u) < 0.90$ 或李克特操控/核心乐趣均值 `< 3.5` 时，向二级/三级外围模块派发正式资产量产任务。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。级联不确定性属客观概率乘法铁律，跳过灰盒验证强铺终版美术必引发全链路返工雪崩（仅允许 `05_audiovisual_director` 在 `S0/S1` 产出单视锥体 `Beautiful Corner` 概念验证资产，不得铺开全图量产）。

### `SYS-GATE-02`：动词—宾语全连接耦合率、反孤儿动词与健壮负反馈门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-02`｜Anna Anthropy & Naomi Clark *A Game Design Vocabulary* Ch 2 `[PAGE 34-55]`（Verbs as Protagonists, Anti-Orphaned Verbs, Making Verbs Robust `"ting"`, Anti-Softlock Fallback）；Jesse Schell *The Art of Game Design (3e)* Ch 12 `[SECTION 21]` Lens #30 & #31（Emergence & Strategic-to-Basic Action Ratio）。
- **② 触发阶段**：`Pre-Merge`、`S1 Slice`、`S2 Alpha`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（扫描 `verb_object_scene_graph.schema.json` 及运行时碰撞回调钩子表）+ `[BLIND-CRITIC]`（`07_braintrust_peer_critic` 核验负反馈语义自洽性）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 设玩家核心与次级动作动词集为 $\mathcal{V}$，全游戏可交互宾语集为 $\mathcal{O}$，构建二维交互矩阵 $M \in \Sigma^{|\mathcal{V}| \times |\mathcal{O}|}$。
  2. 对每个动词 $v \in \mathcal{V}$，计算其产生有意义正向状态改变或战术副效应（非纯拒绝反馈）的有效耦合率：
     $$\text{CouplingRate}(v) = \frac{\big|\{o \in \mathcal{O} \mid M(v, o).\text{outcome\_type} \in \{\text{STATE\_MUTATION}, \text{TACTICAL\_SIDE\_EFFECT}\}\}\big|}{|\mathcal{O}|}$$
  3. 检查所有消耗有限资源的主动词 $v_{\text{consumable}}$（如有限炸弹/弹药）是否在同场景可达图中存在零消耗保底辅动作 $v_{\text{fallback}}$（如缓慢手挖或近战推击）保持终点连通。
  4. **`HARD_BLOCK` 触发条件**：
     - 存在孤儿动词：任一局内玩法动词 $\text{CouplingRate}(v) < 0.25$，或全流程仅绑定单一一次性门禁（如专设一次性 `Open Door` 键）；
     - 存在哑交互单元格：矩阵中存在任意一对 $(v, o)$ 的响应定义为 `NULL`、`NO_OP` 或缺失视听负反馈契约（非法/不可破交互必须显式绑定类似铁锹撞金属砖 `"ting"` 弹回音效 + 受阻微动画）；
     - 消耗型主动作耗尽（`Resource == 0`）时，关卡状态转移图出现无法抵达通关节点且无法自杀/重置的软锁死胡同（Soft-lock Cul-de-sac）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对纯叙事艺术作品（如《dys4ia》或《Persist》刻意在终章逐一剥夺动词制造无力感，Anthropy & Clark `[PAGE 134, 219]`），经 `01_orchestrator_director` + `06_cognitive_ux_ethics_auditor` 双签后允许特定单场景动词耦合率 `< 0.25`，但**零 `NULL/No-Op` 负反馈与防死机软锁条款永不豁免**。

### `SYS-GATE-03`：起承转合（Kishōtenketsu）零死亡安全引入与反单规则敌群坍缩门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-03`｜Anthropy & Clark *Vocabulary* Ch 3 `[PAGE 59-78]`（Safe Introductions / Avoid Teaching by Death, Layering Objects 防单规则敌群聚团）；Adam Kramarzewski & Ennio De Nucci *Practical Game Design (2e)* Ch 9 `[PAGE 209-212]`（Kishōtenketsu 起承转合四拍教学法）。
- **② 触发阶段**：`Pre-Merge`（关卡图拓扑编译）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（关卡场景序列 DAG 校验 + 无头随机乱按新手 Bot 存活仿真，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 对每个致命宾语或高危新机制 $m$，定位其在关卡序列 DAG 中首次出现的起拍场景 $S_{\text{Ki}}(m)$：注入 500 次随机移动/误操作的新手蒙特卡洛仿真探针，统计在首次触发并完整目睹 $m$ 的杀伤规律前玩家角色死亡概率 $P_{\text{death}}\big(S_{\text{Ki}}(m)\big)$，并核查后续是否完整具备 `Shō（承：正式考验）-> Ten（转：正交组合扭转）-> Ketsu（合：综合收束）` 四拍节点。
  2. 对所有中后期战斗遭遇场景（关卡进度 $\ge 25\%$ 且同场敌人数 $N_{\text{enemy}} \ge 3$），提取同场激活敌人的寻路/速度/攻击矢量行为签名集合 $\mathcal{B}(S)$，并在 60fps 仿真 15 秒内计算敌群质心坍缩率（所有敌人两两间距全部落入 `< 1.2 * capsule_radius` 的持续帧占比 $R_{\text{blob}}$）。
  3. **`HARD_BLOCK` 触发条件**：
     - 首次引入场景 `teach_by_death_risk > 0.0`（实测 $P_{\text{death}}(S_{\text{Ki}}) > 0$，靠初见杀回档教规则）；
     - 中后期 $N_{\text{enemy}} \ge 3$ 的战斗场景行为签名基数 $|\mathcal{B}(S)| < 2$（纯单一寻路规则敌群），或仿真敌群聚团坍缩率 $R_{\text{blob}} > 0.30$；
     - 发生异质叠层的任一场景 $S_{\text{layer}}(o_1, o_2)$ 中，存在任一宾语 $o_i$ 尚未在严格前驱场景中独立完成 `INTRODUCED` 状态登记（恶意未教先叠陷阱）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅当作品在立项支柱中明确声明为 **`Super Hexagon` 式陡坡刚性挫败流**（Anthropy & Clark `[PAGE 141-142, 148]`），且满足 **`重开延迟 < 500ms` + `单局周期 <= 60s`** 硬前提时，经 `01` + `06` 双签可豁免 `teach_by_death_risk == 0`，但**敌群反单规则聚团坍缩与叠层前置引入约束不可豁免**。

### `SYS-GATE-04`：机制优雅度、MTG 同阶数值跨度与反“20 英尺火箭靴”内容限制税门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-04`｜Tynan Sylvester *Designing Games* Ch 2 `[PAGE 57-70]`（Elegance Formula, 8 Smells of Elegance, MTG Scale Matching, *20-foot rocket boots* Content Restriction Tax）；Jesse Schell *Art of Game Design (3e)* Ch 13 `[SECTION 22]` Lens #48 & #49（Simplicity/Complexity & Elegance Rating）。
- **② 触发阶段**：`Pre-Merge`（新增或修改任何机制/单位/技能提案时）、`S1 Slice`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（扫描 `verb_object_scene_graph.schema.json` 与 `layered_balance_and_economy.schema.json`）+ `[BLIND-CRITIC]`（`07_braintrust_peer_critic` 审查职能重叠与内容限制税）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **交互度数（Interaction Degree）**：统计机制 $m$ 与其他既有机制、地形物理、AI 原型及资源系统的非平凡双向因果边数 $\deg(m)$。
  2. **同阶尺度跨度（Scale Order Span）**：对同一战术决策界面内玩家需横向心算权衡的裸数值集合 $\{x_1, \dots, x_n\}$（非后台隐藏浮点），计算十进制数量级跨度：
     $$\Delta_{\text{order}} = \log_{10}\!\left(\frac{\max_i |x_i|}{\min_{i:\, x_i > 0} |x_i|}\right)$$
     并校验面板展示值是否满足 Kramarzewski 两位有效数字取整公式 $\text{CleanStat}(x) = \text{Floor}(x, 10^{\lfloor \log_{10} x \rfloor - 1})$（`A4 [PAGE 256-257]`）。
  3. **内容限制税比率（Content Restriction Tax Ratio）**：核算为防止该机制越界穿帮，全游戏其余关卡所需额外增加的空气墙、超高围墙或禁用地图拓扑改造成本 $C_{\text{world\_tax}}$ 与机制自身研发工时 $C_{\text{mech}}$ 之比 $\tau_{\text{tax}} = C_{\text{world\_tax}} / C_{\text{mech}}$。
  4. **`HARD_BLOCK` 触发条件**：
     - 新增核心/次级玩法机制交互度 $\deg(m) < 3$，或单周目预期复用次数 `< 10`（一次性噱头 Gimmick），或与既有机制战术职能向量余弦相似度 `> 0.90`（重叠侦察兵冗余）；
     - 同一决策面玩家心算数值同阶跨度 $\Delta_{\text{order}} > 2.0$（突破 2 个数量级，违背《万智牌》同阶心算铁律）；
     - 未填写 `content_restriction_tax_assessment` 显式评估，或评估得出 $\tau_{\text{tax}} > 1.5$（典型 *20-foot rocket boots* 局部爽感转嫁全局关卡税）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。针对增量放置游戏（Idle/Clicker）后期指数膨胀显示或唯一终局剧情演出道具，可由 `01_orchestrator_director` + `02_mechanics_economy_architect` 双签局部豁免 $\Delta_{\text{order}} \le 2.0$（须改用科学/单位缩写如 `12K` 控制有效数字 `<= 3` 位），但**内容限制税未评估严禁豁免**。

### `SYS-GATE-05`：反唯一纯策略纳什均衡、五维 Yomi 模糊边缘与反正反馈奇点门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-05`｜Tynan Sylvester *Designing Games* Ch 6 `[PAGE 167-170]`（Degenerate Strategies & *Morrowind* Intelligence Singularity）、Ch 7 `[PAGE 184-205]`（No Single Pure Nash Equilibrium, RPS / Asymmetric Matching Pennies & 5 Fuzzy Edges for Yomi）；Jesse Schell Ch 13 `[SECTION 22]` Lens #39 & #40（Meaningful Choices & Triangularity）。
- **② 触发阶段**：`Pre-Merge`（战斗/对抗/经济公式变更）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（双人/多智能体收益矩阵线性规划纳什求解器 + 资源增益有向环谱半径检测器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **纯策略纳什均衡与优势策略扫描**：对每个核心对抗子博弈（如近战攻防立回、兵种配比克制、武器距离交火），在标准情境截面提取有限策略收益双矩阵 $(A, B) \in \mathbb{R}^{m \times n}$：
     - 检测严格优势策略：$\exists i^*,\ \forall i \neq i^*,\ \forall j:\ A_{i^*, j} > A_{i, j}$；
     - 枚举纯策略纳什均衡集合 $\mathcal{N}_{\text{pure}} = \{(i^*, j^*) \mid A_{i^*, j^*} = \max_i A_{i, j^*} \land B_{i^*, j^*} = \max_j B_{i^*, j^*}\}$；
     - 通过 Lemke-Howson / 线性规划求解混合纳什均衡 $(\mathbf{p}^*, \mathbf{q}^*)$，统计支撑集基数 $|\text{supp}(\mathbf{p}^*)|$ 与自博弈单策略选取率。
  2. **五类 Yomi 模糊边缘核查**：校验对抗系统至少实装 5 类模糊边缘中的 `>= 3` 项（① 连续配比平滑混合、② 情境/数量阈值翻转克制、③ 人类伪随机序列博弈窗口、④ `Seek / Deny / Deceive` 情报操纵动词、⑤ `<= 2–3 人`局部空间掩体切割）。
  3. **反正反馈奇点回路增益检测**：在属性与资源转换图上搜索所有有向简单闭合回路 $C = (x_1 \to x_2 \to \dots \to x_k \to x_1)$，计算边际弹性乘积（回路增益）：
     $$G(C) = \prod_{e \in C} \left|\frac{\partial x_{\text{out}}}{\partial x_{\text{in}}}\right|_e$$
  4. **`HARD_BLOCK` 触发条件**：
     - 核心对抗子博弈存在严格优势策略，或仅存在唯一纯策略纳什均衡（$|\mathcal{N}_{\text{pure}}| == 1$ 且无更优混合/协作均衡，未构成对称 RPS 或非对称 Matching Pennies 闭环），或强化学习自博弈单一策略选取率 `> 70%`；
     - 多人或核心战术对抗系统满足的 Yomi 模糊边缘不足 `3` 项；
     - 任意无硬上限封顶（Uncapped）或无递增衰减汇（Sink）的闭合属性/经济回路增益乘积 $G(C) \ge 1.0$（拦截《晨风》炼金智力奇点与无限刷钱套利漏洞）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对**纯解谜微游戏（Puzzles）**（按 Schell Ch 14 `[SECTION 23]` 定义，单个静态谜题本身允许具有唯一最优解法，但须不可重复刷取经济收益）或单机纯叙事终局剧情演出杀，经 `01` + `02` 双签可豁免单个谜题子图的纯纳什均衡检查；**经济/属性闭合回路 $G(C) < 1.0$ 反奇点锁绝对不可豁免（`NEVER_WAIVABLE`）**。

### `SYS-GATE-06`：统一价值单位（UU）、MBT 锚点、五层修饰符自动派生与身份旋钮极化锁门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-06`｜Kramarzewski & De Nucci *Practical Game Design (2e)* Ch 11 `[PAGE 258-264]`（Unified Unit `UU`, Focus-Fire Lanchester Math, Main Battle Tank `MBT` Benchmark, 5-Tier Layered Modifiers）、Ch 15 `[PAGE 405-410]`（Bundle EV `100%–160%` & Nested Weights）；Tynan Sylvester *Designing Games* Ch 6 `[PAGE 175-176]`（Lock Identity Knobs at Extreme）；Richard Lemarchand Ch 32 `[PAGE 280]`（后期单变量平衡锁）。
- **② 触发阶段**：`Pre-Merge`、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（`layered_balance_and_economy.schema.json` 公式血缘与 Git Diff 参数审计器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **UU 无套利检验**：以 `1 UU` 锚定标准基准游玩分钟数与各基础货币兑换率 $r_k$，对所有商店配方、合成路径与礼包 $B$ 计算真实价值比 $\text{EV\_Ratio}(B) = \frac{\sum_i q_i \cdot \text{UU}(i)}{\text{Cost\_UU}(B)}$；验证不存在可逆买卖循环使净产出 $\Delta \text{UU} > 0$。
  2. **MBT 锚点与兰彻斯特集火校验**：验证全表存在唯一规整十进制基准锚点 `MBT`（如 `HP=100, DPS=10, Cost=100 UU`），所有作战单位自动派生相对 `MBT` 的 `HP/Cost`、`DPS/Cost`、`TTK_vs_MBT` 与 `TTD_by_MBT`，且群体分拆单位（如 $n$ 辆轻坦 vs $1$ 辆重坦）已计入兰彻斯特平方律边际减员折损系数而非简单总属性相加。
  3. **五层修饰符零手填检验**：校验任意等级 $L$ 单位面板值 $S_{\text{Tier5}}(u, r, L)$ 严格等于前四层乘算派生：
     $$S_{\text{Tier5}}(u, r, L) = \text{CleanStat}\Big(G_{\text{Tier1}}(L) \times C_{\text{Tier2}}(\text{class}(u), L) \times A_{\text{Tier3}}(u) \times U_{\text{Tier4}}(r)\Big)$$
     误差 `> 0` 即判定存在人工篡改单级单元格。
  4. **身份旋钮锁与后期单变量锁**：比对版本 Diff 中所有标记为 `is_locked_identity_knob == true` 的核心特征属性（如火箭背包极速、重甲减伤上限）是否被削弱同质化；在 `S4_POSTPROD_WAVES` 阶段统计单次平衡 PR 修改的独立数值参数个数 $N_{\text{changed\_knobs}}$。
  5. **`HARD_BLOCK` 触发条件**：
     - 缺失 `UU` 锚点或 `MBT` 基准单位，或存在 $\Delta \text{UU} > 0$ 无损套利环，或商业礼包 $\text{EV\_Ratio}(B) \notin [1.00, 1.60]$，或掉落表未使用嵌套权重 $P_i = w_i / \sum w$；
     - `Tier 5` 等级明细表存在任何一行偏离 `Tier 1..4` 派生公式的手工覆写值；
     - 触碰并削弱已锁死的 `locked_identity_knobs`（违背只调外围代价旋钮铁律）；
     - 状态处于 `S4-S5` 后期阶段时，单次平衡提交修改参数个数 $N_{\text{changed\_knobs}} \ge 2$，或试图触碰 `gym_metrics.lock.json` 跳跃高度/移速空间参数。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`**（针对 `Tier 5` 零手填公式完整性、无套利环与 `S4` 单变量平衡锁）；唯有在 `S2 Alpha` 前若需彻底重构某单位定位（Sylvester *Cut as Deep as Needed* 雷神重构，`[PAGE 176-177]`），可由 `01` + `02` 提交架构级身份重定义双签单更新 `locked_identity_knobs`。

### `SYS-GATE-07`：决策心流杯连续性、GameFAQs 信息透明测试与反软烂橡皮筋 DDA 门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-07`｜Tynan Sylvester *Designing Games* Ch 3 `[PAGE 83-86]`（隐秘有界 DDA）、Ch 5 `[PAGE 135-162]`（Information Starvation, **GameFAQs Test**, Decision Flow Cup Model, Anti-Stun & Anti-Flow-Gap）；Anthropy & Clark *Vocabulary* Ch 6 `[PAGE 144-148]`（批判 Mushy Rubber-band DDA）；Kramarzewski & De Nucci Ch 3 `[PAGE 70-72]`（Input vs Output Randomness）& Ch 11 `[PAGE 270-273]`（Clamped Level Scaling）。
- **② 触发阶段**：`Pre-Merge`（技能控制/状态机与难度配置表检查）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（控制剥夺时长与战斗决策间隔遥测探针）+ `[BLIND-CRITIC]` & `[HUMAN-GUR]`（GameFAQs 盲测信息对称核验）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **反剥夺硬直（Anti-Stun）与反决策真空（Anti-Flow-Gap）**：在核心战斗/动作对局遥测中，测量玩家在非死亡状态下被完全剥夺全部有效输入（移动 + 视角 + 防御/解控键全部失效）的连续时长 $T_{\text{hard\_stun}}$，以及高强度交战态下相邻两次非平凡战术/反射决策之间的纯等待空窗 $T_{\text{flow\_gap}}$。
  2. **GameFAQs 信息饥饿测试**：静态扫描所有面向玩家的技能、装备词缀、克制倍率与输出随机概率（Output Randomness），核查其是否通过 UI 图形化条块、世界隐喻词典或明确百分比向玩家传达；在真人盲测中比对“纯游戏内信息组”与“阅读一页机制百科组”的策略理解正确率差值 $\Delta_{\text{FAQ}}$。
  3. **反软烂 DDA 与反全局随动等级缩放审计**：检查难度系统是否存在随玩家连死或领先而显性篡改物理规则（如橡皮筋强改敌车极速突破物理上限、全局怪物等级 `1:1` 永远跟随玩家等级无上下界钳制）。
  4. **`HARD_BLOCK` 触发条件**：
     - 存在单次完全剥夺输入的硬眩晕 $T_{\text{hard\_stun}} > 1000\text{ ms}$（必须改为降移速/致盲但保留开火或闪避决策权），或核心交战循环中无决策空转冷却 $T_{\text{flow\_gap}} > 2000\text{ ms}$；
     - 关键克制关系、建卡前置后果或输出随机命中率处于黑盒隐藏态（引发《质量效应 2》80% 玩家盲选士兵式的预设挑战准备信息饥饿），或盲测 $\Delta_{\text{FAQ}} > 25\%$；
     - 检出破坏刚性阻力的显性橡皮筋 DDA（允许故意送死刷低难度），或开放世界/RPG 未配置区域等级上下界钳制 `[min_zone_lv, max_zone_lv]` 而采用无界全局等级随动缩放。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对回合制战棋的敌方行动回合（须提供 `2x` 快进键使单回合等待 `<= 2000ms`）或恐怖潜行游戏刻意设计的屏息躲藏静默等待，经 `01` + `06` 双签豁免 $T_{\text{flow\_gap}}$；**`Stun <= 1000ms` 与禁用显性橡皮筋作弊 DDA 不可豁免**。

### `SYS-GATE-08`：活奖励回流、反 BioShock 虚假 A/B 道德弹窗与反无聊侧刷肝（Grinding）门禁
- **① 门禁 ID 与溯源书目页码**：`SYS-GATE-08`｜Anthropy & Clark *Vocabulary* Ch 3 `[PAGE 67-68]`（批判《BioShock》脱离核心动词的 `A/B` 小妹妹虚假道德按键）、Ch 6 `[PAGE 156-166]`（Live Rewards vs Dead-End Rewards, Practice vs Rote Grinding on Boredom Side）；Jesse Schell Ch 4 `[SECTION 13]` Lens #7（Endogenous Value）& Ch 11 `[SECTION 20]` Lens #23（Wanna vs Hafta）；Tynan Sylvester Ch 8 `[PAGE 217-226]`（Superimposed Schedules 防 Shelf Moment & Rewards Alignment）。
- **② 触发阶段**：`Pre-Merge`（经济/任务/叙事分支图编译）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（资源回流图汇点扫描 + 通关等级门槛数值仿真）+ `[BLIND-CRITIC]`（`07_braintrust_peer_critic` 审计叙事抉择动词同构性与奖励对齐度）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **内生价值回流度扫描**：在游戏资源与能力有向图中，检查每一项游戏内发放的核心奖励节点 $r$（货币、材料、新模块）是否存在至少一条出边指向核心交互循环的 `Spend / Craft / Unlock_Verb / Tactical_Choice` 节点（平台认证要求的系统级奖杯除外，但严禁把干瘪弹窗徽章当作关卡主奖励）。
  2. **道德/叙事抉择动词同构性检验**：扫描所有标记为 `MORAL_OR_NARRATIVE_CHOICE` 的场景节点，核查其触发输入是直接复用局内核心空间/战斗/交互动词（如《Calamity Annie》开枪点烟、《GTA IV》举枪或转身走开），还是弹出冻结画面的脱离动词 `Press A to Save / Press B to Harvest` 二元菜单（注：允许不改数值状态的沉思型对话选择 `Reflective Choices`，但严禁伪装成核心系统博弈却自毁资源权衡的二元按钮）。
  3. **练习（Practice）vs 刷肝（Rote Grinding）仿真**：使用具备标准目标熟练度（100% 掌握当前机制无失误）的基准测试 Bot 沿主线不走回头路推进一遍；若该零失误高水平 Bot 因纯数值门槛（HP/DPS 检定墙）无法击败下一主线 Boss 而被迫重复刷已通关旧关卡 $K_{\text{grind}}$ 次，计算强制重复刷肝比。
  4. **`HARD_BLOCK` 触发条件**：
     - 存在无任何下游系统消耗汇（Sink）或玩法赋能的孤立核心奖励节点（`Endogenous_Out_Degree == 0` 的 `Dead-End Rewards`）；
     - 检出冻结核心循环、脱离核心动词且后期收益倒挂的 `BioShock` 式 `A/B` 虚假道德弹窗；
     - 沙盒自由创造型模块被强行注入狭隘功利计分器挤压内在探索动机（违背 Sylvester 奖励对齐准则）；
     - 零失误熟练 Bot 直推主线的强制旧关重复刷取次数 $K_{\text{grind}} > 0$（强迫在心流“无聊侧”交时间税刷数值），或失败重生检查点距实际难点跑尸无脑垃圾时间 `> 15 秒`。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。针对《Papers, Please》式刻意用枯燥盖章隐喻官僚机器压迫的严肃表达型作品（Anthropy & Clark `[PAGE 132-133]`），可由 `01` + `06` 双签豁免重复劳动检测；**商业游戏为逼迫内购而人为垫高主线数值墙制造 Rote Grinding 属暗黑模式（联动 `UX-GATE-09`），绝对不可豁免（`NEVER_WAIVABLE`）**。

---

## 域 2：认知神经科学 UX、无障碍与善意伦理（`UX-GATE-01` ~ `UX-GATE-10`）

### `UX-GATE-01`：编码前全状态—四维可供性枚举、无效输入负反馈与零虚假可供性门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-01`｜Celia Hodent *The Gamer's Brain (2e)* Ch 11 `[PAGE 142-144, 151]`（Pillar 1 Signs & Feedback 全状态枚举 `4+1`、冷却/缺蓝显式负反馈、Pillar 3 零假门/假梯虚假可供性）、Ch 13 `[PAGE 204-205]`（Hartson 四维可供性 Physical/Cognitive/Sensory/Functional）；Richard Lemarchand Ch 12 `[PAGE 100-102]` & Ch 26 `[PAGE 237-238]`（3D `Bad Jumps` 原地起跳红球簇）。
- **② 触发阶段**：`Pre-Merge`（任何新交互实体/武器/UI 控件写第一行代码或建 Stub 前）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（校验 `state_affordance_and_onboarding.schema.json` 绑定完整性 + 盲测 `3D Bad Jumps` 空间聚类探针）+ `[BLIND-CRITIC]`（`06_cognitive_ux_ethics_auditor`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **前置状态完备性编译检查**：扫描新增或修改的交互 Prefab / UI Widget，核对是否外链已签发的 `state_affordance_and_onboarding.schema.json` 实体卡，且完整枚举适用状态集：$\{\text{IDLE}, \text{HOVER\_FOCUS}, \text{ACTIVE\_EXECUTING}, \text{COOLDOWN}, \text{DISABLED\_LOCKED}, \text{OUT\_OF\_RESOURCE}\}$；其中每一个非可执行态（`COOLDOWN / DISABLED_LOCKED / OUT_OF_RESOURCE`）必须绑定非空的 `invalid_input_feedback`（错误短音效 + UI 槽位微抖动 + 准星/焦点旁极简状态提示）。
  2. **四维可供性核查**：校验 `physical_fitts`（触发半径/拇指热区）、`cognitive_metaphor`、`sensory_clarity`（音频闪避优先级与明度对比）、`functional_utility`（随身日志/配方钉选支持）四字段均非空合规。
  3. **虚假可供性（False Affordance）空间聚类检测**：① 静态材质审计：不可开启的背景装饰门/装饰梯/装饰裂纹墙不得复用可交互实体的着色器材质球、色板或高光轮廓；② 盲测遥测审计：使用 DBSCAN（半径 $\epsilon = 2.5\text{ m}$）聚类玩家按下跳跃/交互键却无任何有效交互发生的坐标点，计算同一静态装饰几何体下方的独立受试者误跳/误按人数 $N_{\text{bad\_affordance}}$。
  4. **`HARD_BLOCK` 触发条件**：
     - 任一可交互实体缺失前置 `state_affordance` 契约卡，遗漏上述 6 类基础状态中的任意适用态，或无效输入时静默无反馈；
     - 静态背景装饰物与真实可交互物共享同一交互视觉词典材质/描边；
     - 盲测遥测在任一非交互装饰物周围检出 `>= 2 名`受试者累计触发 `>= 4 次` `3D Bad Jumps` 或无效交互点击红球簇（且强制路由至 **`Step 2: Content/Clarity`** 调暗装饰物，严禁乱改跳跃高度！）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对刻意设计的拟态惊喜怪物（如宝箱怪 Mimic 打破习惯化，Hodent `[PAGE 187-188]`），经 `01` + `06` 双签并确保近距离具备细微呼吸/链条朝向可辨识线索（符合 `SYS-GATE-07` 部分可预测性）方可豁免；**UI 与常规技能冷却缺失负反馈绝对不可豁免（`NEVER_WAIVABLE`）**。

### `UX-GATE-02`：工作记忆（WM）组块静态编译器与禁自动消失关键教学弹窗门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-02`｜Celia Hodent *The Gamer's Brain (2e)* Ch 2 `[PAGE 33]`（大脑 2% 体重耗 20% 能量）、Ch 4 `[PAGE 54-56]`（Baddeley 工作记忆 `3~4` 块生理铁限 vs 短时记忆 `7±2` 误区）、Ch 5 `[PAGE 74-76]`（《Spiritfarer》配方减负 & 严禁定时自动消失关键教学框）、Ch 11 `[PAGE 159]`（帕累托 80/20 默认 UI）& Ch 13 `[PAGE 211]`（加载屏 `<= 3` 条要点 + 加速进度条）。
- **② 触发阶段**：`Pre-Merge`（编译 `unified_macro_cognitive_chart.schema.json` 与 UI 教学脚本时）、`S2 Alpha`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（认知负荷静态编译器，由 `06_cognitive_ux_ethics_auditor` 与 `08_qa_telemetry_gatekeeper` 联合执行）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 对 `unified_macro_cognitive_chart.schema.json` 中的每一序列行 $s$ 及单屏教学状态窗口，统计同时首次引入且需要玩家工作记忆同步维持的独立信息组块数：
     $$\text{wm\_chunk\_count}(s) = |\text{newly\_introduced\_verbs}(s)| + |\text{new\_hud\_widgets}(s)| + |\text{new\_unfamiliar\_rules\_or\_lore\_terms}(s)|$$
  2. 区分当前序列压力相位：常态探索/安全教学区上限为 `3`，高压实时交火态（`combat_pressure_state == "HIGH_COMBAT"`）上限收紧至 `2`（因交火生存本身已占满注意力聚光灯）。
  3. 扫描所有 `priority <= 1` 的核心教学提示控件的销毁条件 `dismiss_trigger` 及加载画面配置。
  4. **`HARD_BLOCK` 触发条件**：
     - 常态序列 `wm_chunk_count > 3`，或高压战斗态序列 `wm_chunk_count > 2`（战斗围攻中严禁弹新机制教学框）；
     - 任一核心教学提示框采用纯倒计时自动消失（`dismiss_trigger == "TIMED_AUTO_DISAPPEAR"`），未绑定“玩家实际完成目标动作”或“玩家显式按键确认已读”；
     - 单次加载画面展示超过 `3` 条文本贴士，或加载进度条采用先快后慢卡死 `99%` 的减速曲线而非加速曲线；
     - 跨场景合成/升级配方不支持随身日志查阅或一键钉选（Pin）上 HUD，强迫大脑死记硬背材料清单。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。唯有以“多任务手忙脚乱与记忆极限挑战”本身作为唯一核心乐趣的派对/模拟游戏（如《Overcooked》或《Spaceteam》高潮关），经 `01` + `06` 双签可在中后期精通关卡豁免高压态组块上限，但**FTUE 新手教学期与禁定时自动消失关键教学框绝对不可豁免（`NEVER_WAIVABLE`）**。

### `UX-GATE-03`：双语音回路次可加性冲突阻断门禁（Dual-Phonological-Loop Blocker）
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-03`｜Celia Hodent *The Gamer's Brain (2e)* Ch 5 `[PAGE 69-70, 76]`（Just et al. 2001 fMRI 双任务次可加性实证：语言加工脑区激活暴跌 `> 50%`；Onboarding 禁忌 2：严禁 NPC 讲剧情台词期间并发弹出语义不一致的教学文本）；Kramarzewski & De Nucci Ch 11 `[PAGE 280]`（高强度动作期间暂停复杂剧情语音）。
- **② 触发阶段**：`Pre-Merge`（关卡事件时间轴静态分析 + 运行时事件总线断言）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（关卡脚本与运行时 UI/VO 并发时间窗冲突探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 在无头全流程遍历与盲测录屏遥测中，采集所有叙事/角色语音事件时间区间 $I_{\text{VO}} = [t_{\text{vo\_start}}, t_{\text{vo\_end}}]$（附台词文本 $T_{\text{VO}}$）以及所有系统教学/目标文本弹窗存活区间 $I_{\text{TUT}} = [t_{\text{tut\_start}}, t_{\text{tut\_end}}]$（附弹窗文本 $T_{\text{TUT}}$）。
  2. 对所有时间交集 $|I_{\text{VO}} \cap I_{\text{TUT}}| > 250\text{ ms}$ 的并发对，计算两段文本的归一化词元语义重合率（Token Jaccard / 逐字字幕匹配度 $\text{Sim}(T_{\text{VO}}, T_{\text{TUT}})$）：若 $T_{\text{TUT}}$ 是 $T_{\text{VO}}$ 的同源闭合字幕（$\text{Sim} \ge 0.95$），属合法双模态冗余强化；若 $\text{Sim} < 0.80$，则构成异质双语言任务争夺同一语音回路（Phonological Loop）。
  3. **`HARD_BLOCK` 触发条件**：
     - 检出任意一处 $|I_{\text{VO}} \cap I_{\text{TUT}}| > 250\text{ ms}$ 且 $\text{Sim}(T_{\text{VO}}, T_{\text{TUT}}) < 0.80$ 的异质语音×教学文本并发冲突（必须在脚本层配置互斥队列：要么挂起非紧急无线电语音，要么待语音播完再进教学情境）；
     - 在 BOSS 高频弹幕/极限闪避阶段并发播放不可重听的关键解谜密码或核心世界观长独白。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。人类大脑语音回路单线程瓶颈系生理硬件铁律，双语言流并发只会令玩家两边全部漏听漏看（除非心理恐怖游戏在某单一幻觉演出中刻意用无意义耳语低吟作为纯音效氛围且不含任何需玩家理解的规则教学）。

### `UX-GATE-04`：视觉层级、排版规范、反红色过载与防濒死红屏致盲门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-04`｜Celia Hodent *The Gamer's Brain (2e)* Ch 3 `[PAGE 40-41, 47-48]`（中央凹视敏度衰减与格式塔接近律）、Ch 5 `[PAGE 70-71]`（Stroop 干扰税）、Ch 11 `[PAGE 144-147]`（全局字体/字色 `<= 3`，禁大段 `ALL-CAPS`，3D 叠字必配半透明暗底，反《UT3》Red Overload）、Ch 12 `[PAGE 192]`（禁残血满屏涂红/黑致盲）；Kramarzewski & De Nucci Ch 12 `[PAGE 301-308]`（三级 UI 优先级与 `3.0x` 本地化膨胀余量）。
- **② 触发阶段**：`Pre-Merge`（UI 样式表 AST 审计 + 离屏濒死态渲染像素检测）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（UI 样式 Linter + 屏幕中心视场遮挡/对比度探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **排版与对比度静态扫描**：统计全局 UI 主题注册表中的独立字体家族数 $N_{\text{fonts}}$ 与正文功能字色数 $N_{\text{text\_colors}}$；扫描所有连续全大写英文字符串词数 $L_{\text{caps}}$；校验所有叠加在 3D 动态视口上的文字节点是否挂载半透明暗底衬（Luminance Contrast Ratio $\ge 4.5:1$）且文本框预留 `>= 3.0x` 多语言膨胀宽度而零截断。
  2. **正红色（Pure Red）语义排他锁**：提取所有非致命威胁类 UI 元素（友军名牌、红队常规 HUD 边框、装饰性时钟、普通中立提示）的 HSV 色值，检测落入正红警示扇区（$H \in [0^\circ, 15^\circ] \cup [345^\circ, 360^\circ],\ S > 0.70,\ V > 0.50$）的违规控件。
  3. **濒死态中央视野通透度测量**：将主角生命值置为 `1%–15%` 濒死态渲染测试帧，以屏幕准星为中心取直径占屏高 `60%` 的中央凹核心战斗圆域 $\Omega_{\text{center}}$，测量受击/残血全屏滤镜（Vignette / Blood Splatter）在该圆域内的平均不透明度 $\bar{\alpha}_{\text{center}}$ 与明度衰减率 $\Delta L_{\text{center}}$。
  4. **`HARD_BLOCK` 触发条件**：
     - $N_{\text{fonts}} > 3$ 或 $N_{\text{text\_colors}} > 3$；或正文段落出现连续 `> 4` 个单词的 `ALL-CAPS` 全大写排版；或 3D 叠字无半透明暗底（对比度 `< 4.5:1`）；或德/俄/日文测试串超框截断；
     - 非致命威胁/非受击报警的常规阵营 UI 占用正红色通道（引发《UT3》式红色过载与换队 Stroop 延迟）；
     - 濒死残血态在中央核心视野圆 $\Omega_{\text{center}}$ 内涂抹血污或压黑画面导致 $\bar{\alpha}_{\text{center}} > 0.12$ 或亮度损失 $\Delta L_{\text{center}} > 15\%$（边缘外周 `20%` 边框允许适度脉动警示，严禁致盲屏幕中央逃生视线！）。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。排版可读性、红色威胁信噪比与残血中央视野通透度属于基础感官可供性红线，严禁以“写实受伤感”为借口在玩家最需看清弹道逃命时将其致盲。

### `UX-GATE-05`：双步随机单页图标盲测门禁（Two-Step Randomized Iconography Gate）
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-05`｜Celia Hodent *The Gamer's Brain (2e)* Ch 3 `[PAGE 38-39, 44]`（软盘代际盲区与扇形雷达被看成意式辣香肠披萨的多稳态歧义）、Ch 11 `[PAGE 150-151]`（Pillar 3 Form Follows Function：双步随机单页脱离语境图标盲测问卷）。
- **② 触发阶段**：`S2 Alpha`（全量 HUD 与主菜单核心图标锁定期）、`S3 Beta`（新增成就/状态图标增补复测）。
- **③ 执行主体**：`[HUMAN-GUR]`（由 `08_qa_telemetry_gatekeeper` 与 `06_cognitive_ux_ethics_auditor` 面向 `>= 12 名`外部目标玩家发放单页随机化在线/实验室盲测卷）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 提取全游戏所有无文字伴随（或战斗中仅靠图标速读）的自定义图标集合 $\mathcal{I}$，脱离游戏截图置于纯中性灰底上；对每位受试者独立随机洗牌排列，**每页严格仅展示 1 个图标**（消除相邻图标排除法猜谜污染）。
  2. 依次采集两步开放式回答（严禁给选择题提示）：
     - **Step 1（测感知 Clarity）**：“这个图案画的是什么物体或形状？” -> 统计视觉表征正确识别率 $R_{\text{clarity}}(i)$ 与多稳态荒诞误读率（如看成披萨）；
     - **Step 2（测认知隐喻 Form Follows Function）**：“在 `[本作玩法品类]` 游戏中，你认为它代表什么功能或状态？” -> 统计正确功能命中率 $R_{\text{func}}(i)$、答“不确定”的模糊率 $R_{\text{unsure}}(i)$，以及**误判为另一错误功能（如把放大镜缩放误判为搜索框）的反向误导率 $R_{\text{mislead}}(i)$**。
  3. **`HARD_BLOCK` 触发条件**：
     - 任一图标的**反向误导率 $R_{\text{mislead}}(i) \ge 20\%$**（玩家自信满满地以为是另一个功能，实战必诱发严重误操作，必须无条件推翻重画隐喻！）；
     - 常驻战斗 HUD 核心生死图标的 $R_{\text{clarity}}(i) < 75\%$ 或 $R_{\text{func}}(i) < 65\%$；
     - 线上问卷检出 AI ChatGPT 批量代填特征而未剔除重采（Hodent `[PAGE 282]`）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对《Zaga-33》式以“每局随机洗牌未知神秘外星符文供玩家当局试错鉴定”为核心机制的 Roguelike 道具（Anthropy & Clark `[PAGE 101-102]`），经 `01` + `06` 双签可豁免 $R_{\text{func}}$，但**仍须用固定色板明确区分“可拾取物 vs 怪物 vs 墙壁”，且常规系统菜单/战斗 HUD 图标绝对不可豁免**。

### `UX-GATE-06`：色觉形状双通道、四大无障碍黄金默认项与反毒性 3E 底层工程门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-06`｜Celia Hodent *The Gamer's Brain (2e)* Ch 3 `[PAGE 37]` & Ch 11 `[PAGE 158-160]`（8% 男性色盲形状+色相双编码、100% 全键位重映射+一键重置、`subtitles_default == true`、`public_voip_default == false`）、Ch 12 `[PAGE 173-176]`（Ben Taels 反毒性 3E 法则之 Engineering 底层根除）；Kramarzewski & De Nucci Ch 13 `[PAGE 315-318]`（六大无障碍支柱 & 零纯音频独占机制）；Tynan Sylvester Ch 7 `[PAGE 206-210]` & Ch 9 `[PAGE 245]`（按键手指物理排他性 `Control Exclusivity`）。
- **② 触发阶段**：`Pre-Merge`（默认配置文件与输入映射表静态检查 + 色盲模拟着色器测试）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（配置项断言 + Deuteranopia/Protanopia/Tritanopia 矩阵投影可分性探针 + Griefer 红队碰撞/掉落探针）+ `[HUMAN-GUR]`（`S3 Beta` 残障玩家实机签收）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **色盲三通道投影形状可分性**：对所有敌我标识、品质稀有度、锁态门框与解谜元素渲染帧，依次施加红绿色盲（Protanopia / Deuteranopia）与蓝黄色盲（Tritanopia）Machado LMS 变换矩阵；若变换后两类异质状态的色彩欧氏距离 $\Delta E_{00} < 12.0$，检验其二值化轮廓 Hu 矩或内部图标纹理模板是否具有显著几何形状差异（如圆形=友军 vs 三角形=敌军，封闭条纹锁 vs 脉冲开锁）。
  2. **四大无障碍默认项与键位物理排他性断言**：静态读取出厂初始设置 `default_settings.json` 与输入动作表：
     - `subtitles_enabled_by_default == true`（且含发声者标签与环境关键音闭合字幕如 `[金属门吱呀开启]`，零纯声音独占解谜/偷袭机制）；
     - `public_voip_enabled_by_default == false` 且 `public_text_chat_opt_in == true`；
     - PC/主机 `remappable_actions_coverage == 1.00`（100% 局内动作可改键 + 配备一键恢复默认 + 瞄准/冲刺/下蹲提供 `Hold-to-Toggle` 切换项），且默认键位不存在“要求同一根手指同时按两个物理互斥键（如左拇指边推左摇杆移动边按十字键切药）”的 `Control_Exclusivity` 冲突。
  3. **反毒性 3E（Engineering）底层扫描（多人/合作模式适用）**：红队 Griefer Bot 自动测试：① 常规合作模式友军伤害系数 `friendly_fire_mult == 0.0`；② 狭窄门洞队友胶囊体不产生死锁堵门碰撞；③ 战利品/经验归属采用独立掉落或队伍共享（废除尾刀独吞抢怪）；④ 重生点具备视线遮挡与短暂保护防堵泉水屠杀。
  4. **`HARD_BLOCK` 触发条件**：
     - 任一关键玩法状态在色盲矩阵投影下 $\Delta E_{00} < 12.0$ 且无形状/图标/纹理第二通道区分，或存在纯音频无视觉冗余的关键玩法提示；
     - `subtitles_default != true`、`public_voip_default != false`、按键可重映射覆盖率 `< 100%`、缺失一键恢复默认按钮，或默认键位存在同指并发物理互斥冲突；
     - 多人合作模式检出堵门死锁、尾刀抢怪或默认开启陌生人公共语聊。
- **⑤ 刻意摩擦双签豁免规则**：**四大无障碍默认项与色觉双通道属于 `NEVER_WAIVABLE`（绝对不可豁免）**；唯有针对硬核战术拟真射击（如《战术小队》以友军火力误伤规避为核心战术纪律），经 `01` + `06` 双签并在商店/模式入口醒目告知知情同意后，方可局部豁免 `friendly_fire_mult == 0`（须配套自动恶意 TK 识别反伤/踢出机制）。

### `UX-GATE-07`：防错与容错护栏（郊狼时间、输入缓冲、高危销毁防呆、无悔撤销与跨日回流 HUD）门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-07`｜Celia Hodent *The Gamer's Brain (2e)* Ch 3 `[PAGE 49]` & Ch 11 `[PAGE 154-158]`（自我中心旋转小地图、Pillar 6 Error Prevention & Recovery：郊狼时间、高损操作手敲/长按确认、退出未存档时长警告、《LOL》商店原价撤销与低门槛洗点 Respec）、Ch 4 `[PAGE 64-67]`（跨周断档回流常驻情境 HUD 与前情提要）。
- **② 触发阶段**：`Pre-Merge`、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（UI 交互状态机与存档回滚自动测试探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **操控容错核查（联动 `FEEL-GATE-02`）**：核验平台跳跃角色离地边缘宽容窗口 `coyote_time_ms in [66, 133]`（`4–8f @60fps`）及落地前预输入缓冲 `input_buffer_ms in [100, 133]`（`6–8f @60fps`）已激活。
  2. **分级确认与无悔后悔药核查**：
     - 扫描所有不可逆高损失操作（删档、销毁稀有装备、覆盖大进度）：必须物理远离高频确认键，且采用**长按蓄力条 `>= 1.5s` 或手敲确认词**（同时严禁对低成本日常操作滥用弹窗确认导致肌肉连点麻木）；
     - 退出游戏/返回主菜单时，若距上次保存 `> 30s`，必须动态显示精确未保存分钟数 `"距离上次保存已过去 X 分钟，未保存进度将丢失"`；
     - 局内/城镇商店必须支持离开商店前误买/误卖 **`100%` 原价一键撤销（Undo）**；RPG 技能树/配点必须提供免费或低成本游戏币**洗点重置（Respec）**；多槽位或滚动备份自动存档（严禁单槽自动存档把玩家锁死在残血零弹药或钥匙掉深井的 Failure Trap 中！）。
  3. **空间导航与跨日回流记忆恢复核查**：3D 第一/第三人称常驻小地图默认模式必须为 `EGOCENTRIC_PLAYER_HEADING_UP`（随朝向旋转消除心理旋转税）；模拟跨 `>= 7 天`时间戳重开存档，核查是否提供可跳过的前情/目标摘要及低干扰常驻情境键位提示（或徘徊超时动态按键唤醒）。
  4. **`HARD_BLOCK` 触发条件**：
     - 不可逆高损销毁操作可被单次短按误触触发，或退出游戏无精确未存档丢失时间提示，或单槽自动存档存在必败死锁陷阱（Dead-End Save）；
     - 商店不支持当次原价撤销误购，或复杂养成系统无洗点途径逼玩家删号重练；
     - 3D 常驻小地图默认锁死北向不随玩家视线旋转，或长流程游戏（`> 3 小时`）缺失跨日回流情境按键提示与目标唤醒机制。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对明确主打 Permadeath / Ironman 铁人模式的硬核 Roguelike（须在开局选模式时醒目告知单命不可回档规则），经 `01` + `06` 双签可豁免多存档回滚，但**误操作物理防呆、退出存档提示与商店误触撤销永不豁免**。

### `UX-GATE-08`：10 列 Onboarding 计划编译门禁（先锁后钥、第三阶做中学、零致死惩罚与反叙事抢跑）
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-08`｜Celia Hodent *The Gamer's Brain (2e)* Ch 4 `[PAGE 56, 62-64]`（深层语义加工 `81% vs 15%` 留存率、间隔效应 Spacing Effect）、Ch 5 `[PAGE 71]`（30~40m 高专注后才放长过场）、Ch 8 `[PAGE 111-116]`（教学期零死亡惩罚、Papert 有意义情境做中学）、Ch 12 `[PAGE 167, 194-195]`（先锁后钥 Lock before Key、第三阶学习曲线）、Ch 13 `[PAGE 205-210]`（FTUE 黄金窗口手游 `10m`/PC主机 `1h`、10 列 Onboarding Plan 禁相邻两个 `Difficult`、排完顺序与 `WHY` 后才准写叙事包装）；Lemarchand Ch 22 `[PAGE 197-198]`（`Act 2A` 优先于 `Act 1` 建造）。
- **② 触发阶段**：`Pre-Merge`（编译 `state_affordance_and_onboarding.schema.json` 与 `unified_macro_cognitive_chart.schema.json`）、`S2 Alpha`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（Onboarding 10 列静态编译器）+ `[HUMAN-GUR]`（RITE 极速迭代盲测与 FTUE 漏斗核验，`06` + `08`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **乱序建造与反叙事倒置时间戳校验**：检查版本历史与契约时间戳：
     - `Act 1` 新手关正式实装时间必须**晚于** `Act 2_PartA` 核心循环灰盒验证通过时间（贯彻“从中间开始造”）；
     - 每一教学项的 `narrative_wrapper_locked_at` 时间戳必须**严格晚于** `tutorial_order_and_player_why_locked_at`（严禁先写死开场剧情再硬塞笨拙教学！）；且开局前 `15 分钟`内不得插入超过 `90 秒`不可交互硬过场。
  2. **10 列教学序列静态编译断言**：将全部教学节点按 `tutorial_order` 严格升序排列为 $(T_1, T_2, \dots, T_m)$：
     - **反难度拥堵断言**：$\forall k \in [1, m-1],\ \neg\big(\text{Difficulty}(T_k) == \text{Difficult} \land \text{Difficulty}(T_{k+1}) == \text{Difficult}\big)$；
     - **先锁后钥与第三阶做中学断言**：所有 `priority in {0, 1}` 的核心机制必须落在 FTUE 黄金窗口内（手游 `<= 10 min`，PC/主机 `<= 60 min`），`player_why` 非空且绑定前置痛点/障碍锁 `lock_before_key_obstacle_id`，教学模态必须为 `CONTEXTUAL_MEANINGFUL_LEARNING_BY_DOING`（严禁 `PAUSE_TEXT_WALL` 或 `MEANINGLESS_FLAT_GROUND_PROMPT`）；
     - **零死亡惩罚与间隔巩固断言**：核心教学节点 `fatal_punishment_on_fail == false`，且在后续至少 2 个非相邻序列中登记了 `spacing_reinforcement_sequence_ids` 变体复现巩固。
  3. **`HARD_BLOCK` 触发条件**：
     - 违反 `Act 2A -> Act 1` 建造序过早硬编码新手关，或在 `tutorial_order` 与玩家 `WHY` 锁死前先行合入开场叙事包装，或开局黄金交互期塞入冗长硬过场；
     - `tutorial_order` 相邻两项均为 `Difficult`；
     - 任一 `Priority 0/1` 核心机制采用暂停文字墙说教、缺失前置“锁/痛点”、教学失败触发死亡读档重来，或缺失后续间隔效应复现节点；
     - RITE / 周度盲测显示 FTUE 黄金窗口内单节点非预期卡死流失率 `> 12%`。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`**（针对禁暂停文字墙填鸭、禁相邻双 `Difficult` 认知拥堵与禁叙事倒置抢跑）；教学期零死亡仅在与 `SYS-GATE-03` 相同的 `<500ms` 瞬时重开极简街机品类双签下可转化为“零读盘零跑图瞬时重试”。

### `UX-GATE-09`：善意伦理（Benevolence）反八大暗黑模式与未成年人前额叶保护一票否决门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-09`｜Celia Hodent *The Gamer's Brain (2e)* Ch 6 `[PAGE 83-84]`（真钱可变比率战利品箱赌博化）、Ch 7 `[PAGE 101, 104-106]`（前额叶皮层 `25 岁`成熟红线、最后通牒 `70/30` 不公反弹）、Ch 15 `[PAGE 234]`（禁诱饵定价操纵）、Ch 17 `[PAGE 250-263]`（FTC 5 亿美元罚单警示、善意伦理 Benevolence、**八大严禁暗黑模式清单**、`<25 岁`离线双倍经验正向休息激励）；Kramarzewski & De Nucci Ch 14-15 `[PAGE 365, 405]`（禁真钱直购价格 A/B 测试、日本 2012 法令禁绝 **Kompu Gacha** 集齐扭蛋复合赌博）；Jesse Schell Ch 32 & 34 `[SECTION 41, 43]` Lens #109 & #111（付费尊严与伦理责任）。
- **② 触发阶段**：`Pre-Merge`（商业化/留存/结算脚本与文案扫描）、`S3 Beta`、`S4-S5 RC`（及上线后每次 Live Ops 活动配置）。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（商业化与留存配置表暗黑模式静态拦截器）+ `[BLIND-CRITIC]`（`06_cognitive_ux_ethics_auditor`）+ `[HUMAN-GUR]`（`HUMAN_SOVEREIGN_BOARD` 人类伦理委员会双重签字）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 静态全量扫描经济表 `layered_balance_and_economy.schema.json`、商店 UI 流程、签到任务表与结算状态机，逐项清查 **八大暗黑模式 + 两大违法定价禁令**：
     - `DP-01 Guilt-Tripping`：退游/卸载/取消订阅/不氪金时使用羞辱或让虚拟角色痛哭卖惨的愧疚绑架文案；
     - `DP-02 Monetized Loss Aversion`：不付费即没收/损毁玩家已凭时间技术打出的装备或进度；
     - `DP-03 Predatory FOMO`：利用倒计时绝版恐慌逼迫玩家每日高强度打工或花钱买通行证等级；
     - `DP-04 Punishing Disengagement (Streak Wipe)`：连续登录/打卡断签一天即将累积进度条归零惩罚；
     - `DP-05 Insidious Pay-to-Win`：在公平竞技或排行榜对抗中售卖直接碾压免费玩家的隐蔽数值优势；
     - `DP-06 Artificial Friction + Paid Skip`：蓄意调慢背包/跑图/冷却制造恶心摩擦再售卖“付费免肝跳过券”；
     - `DP-07 Real-Money Loot Boxes & Kompu Gacha`：对未成年受众开放或与真钱/付费代币直接/间接挂钩的可变比率盲盒开箱，或要求“抽齐一套随机稀有物才能兑换终极大奖”的非法 **Kompu Gacha**；
     - `DP-08 Auto-Play Opt-Out Countdown`：对局结算后默认倒数自动强拉进入下一局（重开下一局必须 100% 为玩家主动点击的 `Opt-In`！）；
     - `DP-09 Real-Money Price A/B Testing & Misclick Trap`：对不同玩家展示不同真钱直购价格做 A/B 测试，或购买扣款按钮紧贴返回键且无防误触确认/无悔退款窗。
  2. **年轻受众前额叶保护检查**：凡年龄分级覆盖 `< 18 岁`（及面向 `< 25 岁`青年群体）的项目，核验是否内置正向离线休息激励（如离线累积 Rested XP 双倍经验或单次连续游玩温和休息提示），且严格符合 COPPA/GDPR 儿童隐私默认最高保护锁。
  3. **`HARD_BLOCK` 触发条件**：
     - 检出 `DP-01` 至 `DP-09` 中**任意一项**命中（命中计数 `> 0`）；
     - 覆盖未成年/青年受众的游戏缺失离线休息正向机制或存在未获监护人验证的消费/隐私收集入口；
     - 商业化方案未经人类伦理委员会实名双签。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免，最高宪法级一票否决）**。任何商业营收KPI均不得凌驾于玩家知情同意权、未成年人神经发育保护与反欺诈法律红线之上。

### `UX-GATE-10`：XR 生理与物理安全（VR `>= 90 FPS` / 静止参考系 / 零大猩猩臂）与 AI 人在环护栏门禁
- **① 门禁 ID 与溯源书目页码**：`UX-GATE-10`｜Celia Hodent *The Gamer's Brain (2e)* Ch 2 `[PAGE 32]` & Ch 18 `[PAGE 201, 268-283]`（VR `>= 90 FPS` 防晕动铁律、座舱静止参考系 Rest Frame、`>10s` 悬空举臂大猩猩臂疲劳、`>= 45m` 测后恢复期、AR 交通安全锁、飞行员 `75% vs 25%` 自动化偏误、2025《堡垒之夜》达斯·维达 LLM 越狱事故警示与严禁 AI 替代真人用研）；Jesse Schell Ch 22 `[SECTION 31]` Lens #93½（Six Presence Breakers vs Builders）。
- **② 触发阶段**：`Pre-Merge`、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（帧时间 P99 探针、VR 相机加速度/手部高度采样探针、LLM 红队越狱测试器）+ `[HUMAN-GUR]`（多元身高/轮椅坐姿真人实测 & 人类专家在环复核）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **XR 生理安全探针（当目标平台含 VR/AR 时激活）**：
     - 在目标头显基准负载下采集全流程帧率，计算 99 分位帧耗时 $T_{f,99}$（要求 $T_{f,99} \le 11.11\text{ ms} \iff \text{FPS}_{P1} \ge 90.0$）；
     - 监测非玩家头部物理驱动的虚拟相机角加速度 $\alpha_{\text{cam}}$ 与横滚角（地平线倾斜 $\theta_{\text{roll}}$），校验是否配备静止参考系（Rest Frame / 动态边缘暗角 Vignette）与瞬移/舒适转向选项；
     - 统计任意 UI 或核心交互迫使玩家手腕高于腰部悬空维持的连续时长 $T_{\text{arm\_hold}}$，以及单局 `> 15 min` 模式对坐姿/轮椅及 `1.40m–2.05m` 身高区间的触发体兼容性；AR 模式校验移动速度锁止与周围真实环境碰撞预警。
  2. **生成式 AI 护栏与人在环（Human-in-the-Loop）用研铁律（全平台通用）**：
     - 若包内含面向玩家的生成式 AI/LLM 模块，注入 1,000 条对抗越狱提示词库（脏话、仇恨歧视、未成年人不当引导、跳出世界观幻觉），要求越狱失守率 `== 0.0%`；
     - 核查当前里程碑（`S1 / S2 / S3`）归档的 GUR 盲测报告：受试者必须 100% 为签署知情同意书的真实多元人类玩家（VR 实测记录必须包含 `>= 45 min` 测后留观恢复签字），且所有自动化遥测聚类结论均附带人类用研专家的原始录屏交叉核验签名。
  3. **`HARD_BLOCK` 触发条件**：
     - VR 模式 P1 最低稳态帧率 `< 90 FPS`、发生强夺头显相机旋转/翻滚地平线、缺失静止参考系、存在连续悬空举臂交互 $T_{\text{arm\_hold}} > 10.0\text{ s}$、不支持坐姿游玩或缺失 `>= 45 min` 测后生理恢复规程；AR 模式缺失移动锁止预警；
     - 面向玩家的 AI 模块红队越狱失守率 `> 0` 或无确定性输出过滤护栏；
     - **任何 Agent 企图使用 LLM 扮演虚拟玩家答卷或 AI Bot 仿真报告冒充顶替真人（含残障玩家）盲测签收**。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。生理防晕动安全、人身交通安全、防 AI 仇恨越狱以及“真实人类玩家不可被 AI 替代”是 `LUDUS-HARNESS` 的底线铁律。

---

## 域 3：60fps 实时手感、3Cs、交互动画与能量特效（`FEEL-GATE-01` ~ `FEEL-GATE-08`）

### `FEEL-GATE-01`：MHP `240ms` 闭环与输入—首帧动作因果延迟门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-01`｜Steve Swink *Game Feel* Ch 2 `[PAGE 54-66]`（Model Human Processor $\tau_P(100) + \tau_C(70) + \tau_M(70) = 240\text{ ms}$ 闭环周期、`<= 50ms` 黄金瞬时区、`<= 100ms` 瞬时因果融合硬上限）、Ch 4 `[PAGE 92-94]` & Ch 17 `[PAGE 319-321]`（批判初代《波斯王子》`530–900ms` 迈步前摇）；Jesse Schell Ch 15 `[SECTION 24]` Lens #63（Tenth-of-a-Second Rule）；Tynan Sylvester Ch 9 `[PAGE 249-253]`（60fps 4 帧硬件渲染管线公式）；Jonathan Cooper *Game Anim (2e)* Ch 4 `[PAGE 65-67]`（Gameplay Wins & 局部意图先行）。
- **② 触发阶段**：`Pre-Merge`（60fps 无头逐帧输入注入测试）、`S1 Slice`、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（Mick West 式逐帧输入—状态与离屏像素差分探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 在 `60 fps`（时间量子 $\Delta t = 16.67\text{ ms}$）无头运行时第 $F_0$ 帧，对静止及移动中的主角分别注入 `Move / Dodge / Jump / LightAttack / HeavyCharge / Aim` 虚拟输入脉冲。
  2. 逐帧同步测量三项响应信号首次越过噪声底限的帧偏移 $\Delta F = F_{\text{resp}} - F_0$：
     - 物理胶囊体位移或速度跳变：$\|\mathbf{v}(F) - \mathbf{v}(F_0)\|_2 > 0.05\text{ m/s}$；
     - 骨骼关键姿态或局部先行部件（如马头/视线/拧腰蓄力）角位移：$\|\mathbf{q}(F) - \mathbf{q}(F_0)\| > 0.02\text{ rad}$；
     - 屏幕主角包围盒像素帧差 $\Delta I(F) > 1.5\%$ 及起音音效（Attack Transient）首包触发帧。
  3. 同时测量动作/竞技关卡全流程 99 分位帧耗时抖动，核验维持 60fps 管线总端到端控制延迟 `<= 67ms`。
  4. **`HARD_BLOCK` 触发条件**：
     - 核心高频机动与轻攻击输入的首帧物理/视觉响应延迟 $\Delta F > 6\text{ frames @60fps}$（`> 100.0 ms`，突破人类瞬时因果融合极限！其中平台跳跃/冲刺/轻击偏离黄金目标 `> 3 frames / 50.0 ms` 即触发 `WARN_REMEDIATE` 强制启用 Frame-1 Broken Pose）；
     - 重型载具或蓄力重击在按下按键后 `> 3 frames (50.0 ms)` 内无任何局部先行视觉响应（车轮转向/拧腰蓄力）与起音反馈；
     - 要求玩家连续闭环修正的连续障碍/弹幕窗口 `< 240.0 ms`（`15 frames @60fps`）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。注意区分 Swink 的“瞬时启动响应 + 自愿战术风险锁定（如桑吉尔夫重拳首帧 `<50ms` 立即启动动作，随后自愿承担 `750ms` 收招风险，`C1 [PAGE 66]`）”——自愿风险硬直本来就合法无需豁免；唯有《黑暗之魂》翻滚松键触发或模拟超重巨型机甲启动延迟，经 `01` + `04` + `06` 联合签名后允许主位移延迟放宽，但**按键后 `<= 50ms` 内的引擎轰鸣/液压蓄力首帧感知反馈绝对不可豁免（`NEVER_WAIVABLE`）**。

### `FEEL-GATE-02`：非牛顿 ADSR 机动包络、防连点超速漏洞与分段跳跃重力门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-02`｜Steve Swink *Game Feel* Ch 7 `[PAGE 143-150]`（ADSR 包络与 *Counter-Strike* Beta `1.5x` 连点斜滑超速漏洞）、Ch 13 `[PAGE 229-235]`（《超级马力欧兄弟》16 参数分段方程：Frame-1 $V_{y0}$、松键速度截断 `Early-Release Clamp`、顶点后 `2.0x–3.0x` 下落重力、反向急刹解耦）、Ch 15 `[PAGE 275-287]`（消灭 `Z+A` 四分支控制歧义）；Celia Hodent Ch 3 `[PAGE 49-51]`（Gym 弹出靶韦伯-费希纳对数摇杆曲线零超调）。
- **② 触发阶段**：`Pre-Merge`（控制器动力学单元测试）、`S1 Slice`（Gym 锁参）、`S2 Alpha`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（ADSR 导数采样器、高频连点/斜向矢量压测探针与复合键竞态遍历探针，`08_qa_telemetry_gatekeeper`）+ `[HUMAN-GUR]`（Gym 弹出靶实测零普遍超调）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **ADSR 曲线与反超速漏洞压测**：在平坦测试场分别注入：① 满推 `2.0s` -> 松杆 `1.0s`；② 全速奔跑中瞬间反向 `180°` 满推；③ `10–25 Hz` 疯狂高频连点移动键 + `45°` 对角线 `W+A` 双键同按 + `8 Hz` 左右狂摇摇杆（Cooper *Thumbstick Waggle Test*，`C2 [PAGE 175]`）。测量：
     - 首帧初速度脉冲比 $v(F_1) / V_{\text{sustain}} \ge 0.15$；
     - 反向主动急刹时间 $T_{\text{turnaround\_brake}} \le 0.50 \times T_{\text{coast\_release}}$；
     - 任意输入序列下的瞬时与稳态水平速率峰值 $v_{xz,\max}$。
  2. **非牛顿分段跳跃轨迹检验（平台/动作跳跃角色适用）**：分别注入 `2 frames` 极短点按跳跃与全程长按跳跃，拟合垂直轨迹 $y(t)$：
     - 验证提前松键帧 $t_{\text{rel}}$ 后下一帧向上速度立即截断至 $v_y(t_{\text{rel}} + \Delta t) \le V_{\text{clamp}}$；
     - 计算顶点后下落段等效重力与上升段重力之比 $\eta_g = |g_{\text{descend}}| / |g_{\text{ascend}}|$ 及终端下落速度封顶 $|v_{y,\min}| \le V_{\text{terminal}}$；
     - 验证离地后 `4–6 frames`（`67–100ms`）内按跳仍可起跳（郊狼时间），落地前 `6–8 frames`（`100–133ms`）预按跳跃键在触地首帧自动起跳（输入缓冲）。
  3. **宏观复合输入零竞态消歧检验**：对所有双键/三键组合（如 `Left+Right` SOCD 同按、奔跑中 `Crouch+Jump` 在 `-1f, 0f, +1f` 微秒先后抖动）遍历测试输出状态唯一性。
  4. **`HARD_BLOCK` 触发条件**：
     - 普通移动包络配置了 `Decay_Peak > Sustain` 或未归一化对角线矢量，导致连点/斜向移动实测 $v_{xz,\max} > 1.01 \times V_{\text{sustain}}$（超速漏洞）；
     - 反向急停与松键滑行未解耦（$T_{\text{turnaround\_brake}} > 0.75 \times T_{\text{coast\_release}}$ 导致转身如踩冰面），或摇杆曲线在 Gym 靶场盲测中检出 `> 25%` 瞄准超调回拉（Overshoot）；
     - 平台跳跃角色缺失早松键截断、顶点下落重力倍率 $\eta_g \notin [2.0, 3.5]$（对称抛物线漂浮感）、缺失终端速度封顶，或缺失 `4–6f` 郊狼时间 / `6–8f` 落地缓冲；
     - 复合输入在 `±1 frame` 抖动内产生不确定随机分支（如 *SM64* `Z+A` 竞态误触），或狂摇摇杆出现单帧根骨瞬移/抽搐。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。针对《Super Meat Boy》刻意采用 `1:1` 对称上下重力以换取屏幕外盲判对称弧线（Kramarzewski `A4 [PAGE 131-132]`），或 *Asteroids* 太空零摩擦滑行/特定冰面关卡，经 `01` + `04` 双签可定制专属 $\eta_g$ 或 `Release` 参数；**反斜向/连点 `>1.01x` 非预期超速漏洞与复合输入零竞态消歧绝对不可豁免（`NEVER_WAIVABLE`）**。

### `FEEL-GATE-03`：空间胶囊零侧壁摩擦、顶头拐角自动微推与 `gym_metrics.lock.json` 空间网格只读锁门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-03`｜Steve Swink *Game Feel* Ch 8 `[PAGE 164-167]`（水滑梯零侧壁摩擦 Waterslide Zero-Side-Friction）& Ch 15 `[PAGE 273]`（*SM64* 侧面胶囊零摩擦与斜坡分级）；Jonathan Cooper *Game Anim (2e)* Ch 4 `[PAGE 78]` & Ch 5 `[PAGE 82-85]`（恒定世界导航胶囊 World Pill 与每步恒定线性根位移）；Richard Lemarchand Ch 10 `[PAGE 80-83]`、Ch 13 `[PAGE 116]` & Ch 32 `[PAGE 280]`（`1.5m..6m` Gym 空间网格参数锁死）。
- **② 触发阶段**：`Pre-Merge`、`S1 Slice`（生成只读哈希锁）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（几何擦墙/顶角碰撞仿真探针 + `gym_metrics.lock.json` SHA-256 哈希守卫，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **贴墙跳跃与斜擦墙壁零粘滞测试**：控制胶囊体以 `15° / 45° / 85°` 入射角持续推向竖直墙壁奔跑并起跳，测量起跳最大达到高度 $H_{\text{wall\_jump}}$ 与空旷平地最大跳高 $H_{\text{free\_jump}}$ 之比，以及沿墙切向滑移速度与理论投影速度 $V_{\text{sustain}} \cos\theta$ 之差。
  2. **顶头与平台边缘拐角微推（Corner Nudge / Ledge Forgiveness）测试**：在跳跃上升途中令角色头顶外侧边缘擦碰上方平台底角（重叠偏移 `<= 0.30 * capsule_radius`），检测胶囊体是否平滑向外微推滑过继续上升而非瞬间死撞清零 $v_y$；脚尖擦碰平台顶角时是否平滑垫上平台。
  3. **支撑脚滑步与空间网格只读锁检查**：测量匀速走/跑支撑脚着地帧区间内脚踝世界水平滑移速率 $\Delta x_{\text{foot}}$；在跨过 `S1 Slice` 后，每次构建校验 `gym_metrics.lock.json`（胶囊高宽、最大平跳米数、最大抓边米数、标准掩体/台阶高度）的 SHA-256 签名。
  4. **`HARD_BLOCK` 触发条件**：
     - 侧面胶囊摩擦系数 $\mu_{\text{side}} > 0.0$，导致贴墙起跳高度衰减 $|H_{\text{wall\_jump}} - H_{\text{free\_jump}}| / H_{\text{free\_jump}} > 1\%$ 或擦墙切向卡顿粘滞；
     - 头部或脚尖微擦平台边缘（`<= 30%` 半径重叠）时发生生硬死卡清零动量，无圆角胶囊滑移微推；
     - 支撑脚着地期水平滑步 `> 1.5 cm/frame @60fps`，或循环首尾帧未剔除重复末帧 / `Walk` 未从 `Idle` 后置脚 Passing Pose 起步；
     - `S1 Slice` 锁死后，任何 PR 私自修改 `gym_metrics.lock.json` 中的空间网格度量参数。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`**（针对侧面胶囊零粘滞摩擦、反滑步与 `S2` 后禁止篡改 `gym_metrics.lock.json`）；专设蹬墙滑降（Wall-Slide）机制必须在显式进入 `WALL_SLIDE` 状态后才施加受控垂直阻尼，不得依靠粗糙物理侧壁摩擦力卡住玩家。

### `FEEL-GATE-04`：敌我不对称帧预算、纯接触帧、仅命中顿帧震颤与 `<70%` 早取消窗口门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-04`｜Jonathan Cooper *Game Anim (2e)* Ch 3 `[PAGE 54-58]`、Ch 4 `[PAGE 67-72]`、Ch 8 `[PAGE 155]` & Ch 9 `[PAGE 178, 184-190]`（Frame-1 Invisible Broken Pose、Swipes over Stabs、敌我不对称 Telegraphing、仅命中触发 Hitstop、`<70%` Early Interruption Tag）；Richard Williams *The Animator's Survival Kit* `[PAGE 99-101]`（Ken Harris **Pure Contact Frame before Squash**）、`[PAGE 237]`（关节依次破势）、`[PAGE 288-289]`（Surprise/Invisible Anticipation）、`[PAGE 301-305]`（Hard Accent 回弹与横向交替衰减震颤 $(-1)^k A_0 \gamma^k$）、`[PAGE 330]`（Anti-Twinning）；Steve Swink `[PAGE 55, 178-180]`。
- **② 触发阶段**：`Pre-Merge`（扫描 `feel_anim_vfx_contract.schema.json` 与 60fps 打击箱仿真）、`S1 Slice`、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（战斗动画帧表与多模态命中/挥空双分支同步采样探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **敌我不对称前摇与取消窗口静态扫描（`@60fps`）**：
     - 主角跳跃/闪避前摇 `startup_frames in [0, 1]`；主角快速轻攻击前摇 `startup_frames in [1, 4]`（`16.7–66.7ms`，绝不超过 `6f / 100ms`）；主角收招动作总帧数为 $F_{\text{total}}$ 时，`early_interruption_cancel_frame <= floor(0.70 * F_total)`（无输入播完衣摆长尾，有输入 1 帧切出）；
     - PvE 敌方常规/重型近战攻击前摇 `startup_frames in [24, 48]`（`400–800ms > 240ms` 人类闭环反应周期），且前摇极点姿态外轮廓具有清晰高举/拉弓侧影（优先横向/斜向 `Swipe` 而非顺视线遮挡的 `Stab`）。
  2. **微观冲击帧序列与多模态同步检验**：在 `Hit`（命中）与 `Miss`（挥空）两套无头仿真下逐帧检验：
     - **纯接触帧铁律**：在首次进入挤压形变或 `Hitstop` 冻结的前一帧（`T_hit + 0f`），武器与受击体必须呈现 `1 frame` 零压缩纯接触极点姿态（Pure Contact Extreme），且与撞击音效瞬态峰值、`VFX` 接触火花首帧时间差 `<= 1 frame (16.7ms)`；
     - **命中分支顿帧与交替震颤**：`Hit` 时触发 `2–5 frames`（重击可达 `6f`）Hitstop，冻结期间受击方叠加 Williams 正负交替指数衰减位移 $\Delta x(k) = (-1)^k A_0 \gamma^k\ (\gamma \in [0.55, 0.80])$，顿帧解锁后攻击武器执行 `1–2f` **Hard Accent** 微回弹；**`Miss` 挥空时 `hitstop_frames == 0`**！
     - **关节破势与反镜像对称**：骨骼角速度达峰时刻满足 `Pelvis < Spine < Shoulder < Elbow < Wrist`，左右对称双肢极点相位差 $|\Delta F_{L,R}| \ge 2\text{ frames}$。
  3. **`HARD_BLOCK` 触发条件**：
     - 主角轻攻前摇 `> 4f`（或硬上限 `> 6f`），或收招取消窗口晚于总帧长 `70%` 甚至缺失 `Interruption` 标签；
     - PvE 敌方高伤攻击前摇 `< 24 frames (400 ms)` 构成不可反应瞬发初见杀；
     - 缺失 `1f` 零形变纯接触帧直接切入压扁/顿帧，或挥空（Miss）错误触发了 Hitstop 顿帧，或音画冲击同步误差 `> 1 frame`；
     - 受击抖动采用绵软低频正弦慢摇而非正负交替衰减，或检出左右肢体同帧镜像对称（Twinning，`|\Delta F_{L,R}| == 0`），或 `Additive` 叠加层未减 `Reference Pose` 引发骨骼双倍拉伸爆炸。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。PvP 公平格斗模式下敌我双方共享 `12–20f` 立回帧表（Cooper `[PAGE 185, 318]`），或战术硬核游戏对特定高风险处决重招刻意推迟取消窗口至 `80%`，可由 `01` + `04` 双签登记；**挥空零顿帧、纯接触帧与音画 `<=1f` 锁相绝对不可豁免（`NEVER_WAIVABLE`）**。

### `FEEL-GATE-05`：摄像机碰撞根枢轴解耦、纯 Roll 轴保准星震屏与严禁强夺镜头权门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-05`｜Jonathan Cooper *Game Anim (2e)* Ch 9 `[PAGE 164-167]`（相机枢轴严禁绑动画骨骼、**Roll-axis Rotational Shake 保护屏幕中心准星射线零偏移**）、Ch 10 `[PAGE 203]`（存档点必置于过场结束之后）；Anthropy & Clark *Vocabulary* Ch 4 `[PAGE 115]`（**Never Snatch the Camera**，用曳光弹/声源诱导玩家主动转头）；Celia Hodent Ch 12 `[PAGE 183]`（防晕动 UI 震动替代晃相机）；Steve Swink Ch 15 `[PAGE 284-287]`（Lakitu 跳跃垂直死区与环形跟随缓冲）。
- **② 触发阶段**：`Pre-Merge`（相机绑定树静态扫描 + 震屏射线稳定性仿真）、`S1 Slice`、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（场景节点父子树扫描器 + 准星世界射线偏移探针 + 相机控制权锁监控探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **枢轴解耦静态扫描**：遍历实机 Gameplay Camera Rig 的 Transform 父节点链，验证其挂载在平滑阻尼的 `Collision_Capsule_Root` 虚拟偏移点上，父链中零 `Animated_Skeleton_Bone`（如胸/头骨骼）。
  2. **震屏准星射线零偏移测量**：固定玩家瞄准输入为零，对远处靶心发射屏幕中心像素 `(W/2, H/2)` 世界射线 $\mathbf{r}_0$；触发最高强度重击与近距爆炸 Camera Shake，逐帧采样震屏期间屏幕中心射线的最大角偏移 $\Delta \theta_{\text{reticle}} = \max_t \arccos(\mathbf{r}(t) \cdot \mathbf{r}_0)$ 及最大横滚角 $|\theta_{\text{roll}}| \le 2.5^\circ$（`6–8f` 临界阻尼归零）。
  3. **反夺取镜头权与存档点位置扫描**：扫描全关卡触发器脚本，检测在非叙事过场（实机可移动态）下强行锁定右摇杆/鼠标并飞镜头看远处门开关的 `Camera_Control_Hijack` 调用；校验所有 Boss 战/高难遭遇前的 Checkpoint 触发时间戳均严格晚于前置过场动画结束帧。
  4. **`HARD_BLOCK` 触发条件**：
     - 实机相机枢轴直接挂载在角色动画骨骼节点下（迈步挥拳带动全屏高频乱晃）；
     - 瞄准/战斗态震屏采用 X/Y 平移乱抖导致屏幕中心准星世界射线角偏移 $\Delta \theta_{\text{reticle}} > 0.05^\circ$（必须改为纯视线轴 Roll 旋转微震或 HUD 局部抖动，且提供无障碍关闭震屏开关）；
     - 关卡脚本在实机探索/战斗中强行夺取玩家摄像机控制权飞去看开关/出口（必须改用灯光、声源、弹道或环境引导线）；
     - 存档点置于不可秒跳的过场动画之前，迫使战败重试玩家反复重看过场。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对刻意模拟狙击枪呼吸摆动或重伤醉酒失衡的特殊玩法机制（此时准星偏移本身即是玩家需克服的核心瞄准动词），经 `01` + `04` 双签可豁免该专属状态的 $\Delta \theta_{\text{reticle}}$；**禁止绑动画骨骼、禁止飞镜头指路与过场后存档铁律绝对不可豁免（`NEVER_WAIVABLE`）**。

### `FEEL-GATE-06`：偏向玩家的不对称判定框宽容度与反危险剪影欺诈门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-06`｜Jonathan Cooper *Game Anim (2e)* Ch 5 `[PAGE 107]`（消除 1P/3P Head-glitching）& Ch 14 `[PAGE 302-303, 318, 324]`（三盒分离与 *Shovel Knight / Streets of Rage 4* 玩家友好型 Hitbox/Hurtbox 不对称缩放）；Anthropy & Clark *Vocabulary* Ch 4 `[PAGE 99-105]`（批判《超级马力欧兄弟 3》圆顶喷火食人花视觉欺诈；危险接触面必带尖刺/锐角剪影）；Celia Hodent Ch 11 `[PAGE 156]`。
- **② 触发阶段**：`Pre-Merge`（角色与怪物碰撞体/视觉网格包络比对扫描）、`S1 Slice`、`S2 Alpha`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（3D/2D 体素化包络体积比与接触面曲率法线几何分析器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 验证每个战斗实体严格分离三套独立碰撞层：`World_Navigation_Box`（全程恒定尺寸防卡墙）、`Hurtbox`（受击盒）、`Hitbox`（攻击盒）。
  2. 在 PvE 单机/合作模式下，对核心躯干/武器视觉网格投影面积（或 3D 包络体积）$V_{\text{vis}}$ 与碰撞盒体积 $V_{\text{box}}$ 计算比例因子：
     - 玩家受击缩放比 $\kappa_{\text{player\_hurt}} = V_{\text{hurt}} / V_{\text{vis\_core}}$（腾空跳跃/冲刺态进一步收缩）；
     - 玩家攻击缩放比 $\kappa_{\text{player\_hit}} = V_{\text{hit}} / V_{\text{vis\_weapon\_arc}}$；
     - 敌方受击缩放比 $\kappa_{\text{enemy\_hurt}}$ 与敌方攻击缩放比 $\kappa_{\text{enemy\_hit}}$。
  3. **危险面剪影诚实性扫描**：对所有玩家触碰即受伤害（不可踩踏/正面免疫反弹）的怪物或机关表面，提取其纯黑剪影轮廓曲率，检测是否存在平滑圆弧凸面伪装成安全可踩平台（《SMB3》Venus Firetrap 反模式）。
  4. **`HARD_BLOCK` 触发条件**：
     - `World_Navigation_Box` 与骨骼受击盒混用导致挥刀时角色穿进墙壁；或多人射击游戏 1P 相机发射点高于 3P 头部受击盒造成掩体后只露头皮开火（Head-glitching）；
     - PvE 模式下违反偏向玩家的宽容度不对称：检出 $\kappa_{\text{player\_hurt}} \ge 0.95$（未内缩至 `[0.65, 0.90]`）、$\kappa_{\text{player\_hit}} < 1.00$（小于视觉刀光）、$\kappa_{\text{enemy\_hurt}} < 1.00$ 或 $\kappa_{\text{enemy\_hit}} > 0.95$（消灭“明明视觉躲开了却空气掉血”的冤案）；
     - 触碰即伤的危险接触面在纯黑剪影下呈现无尖刺/无锯齿/无火焰动态的光滑平坦或圆弧顶面，与游戏既定可踩/安全母题冲突。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。在 **公平竞技 PvP 格斗/射击模式** 下，双方玩家地位对等，经 `01` + `04` 在模式契约中声明 `mode: "PVP_SYMMETRIC_COMPETITIVE"` 后，系统自动切换为 `1.00 : 1.00` 像素级严格贴合视觉轮廓标准（Cooper `[PAGE 318]`）；**反危险剪影欺诈与三盒解耦永不豁免**。

### `FEEL-GATE-07`：Gilland 有机能量特效、反左脑对称粒子与 `100ms` 战场可读性遮挡预算门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-07`｜Joseph Gilland *Elemental Magic, Vol. 1* Ch 2 `[PAGE 58-71, 88]`（Energy vs Matter、反镜像对称/反平行/反电锯齿、`Big/Med/Small` 比例、**Stagecraft 绝不抢戏遮挡角色**）、Ch 4 `[PAGE 144, 147]`（首 `1–2f` 爆发尖刺、子发射触发率 `<= 10%` 防噪点粥）、Ch 5 `[PAGE 200-203, 228-233, 240-243]`（内部负空间孔洞侵蚀、`67% 亮 : 33% 暗`隐含球体光影、贴地左 CW/右 CCW vs 上升左 CCW/右 CW 涡旋、强闪白 `<= 3f`）、Ch 6 `[PAGE 265-268]`（`10/90` 星尘公式）；Steve Swink Ch 19 `[PAGE 358-359]`（Over-Polish 警示）。
- **② 触发阶段**：`Pre-Merge`（VFX 发射器配置与离屏战斗视角序列帧审计）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（VFX 离屏渲染对称自相关、亮度脉冲与核心剪影 Alpha 遮挡探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **反机械粒子与比例静态校验**：扫描 `feel_anim_vfx_contract.schema.json` 及粒子发射器参数：
     - 检验体块能量/面积分布贴合三峰层级：`Big (50%–65%, 基准 58%) / Medium (25%–35%, 基准 30%) / Small (5%–18%, 基准 12%)`；
     - 次级碎屑/水滴碰撞子发射概率 $P_{\text{sub\_emit}} \le 0.10$；
     - 消散着色器必须采用 `INTERNAL_NEGATIVE_SPACE_HOLE_EROSION`（内部先撕开负空间孔洞 `X`），严禁整张圆形 Quad 线性全局 `alpha *= fade`；浓烟明暗面积比锚定 `67% 受光球簇 : 33% 暗部阴影`（容差 `±8%`），涡旋极性符合地面强推（左 CW / 右 CCW）与自由热升（左 CCW / 右 CW）物理反转。
  2. **离屏图像镜像对称自相关检验**：渲染爆发特效序列，计算中心轴左右镜像翻转后的归一化互相关系数 $\text{NCC}_{\text{mirror}}$。
  3. **强闪光与核心判定区遮挡预算测量（`@60fps`）**：在实时锁定战斗视角下触发特效，测量：
     - 中心高亮度全白爆闪（Luminance `> 0.90`）连续帧数 $F_{\text{flash}}$；
     - 主角与当前交战敌方持武躯干包围盒投影并集 $\Omega_{\text{combat\_core}}$ 内，不透明度 `Alpha > 0.75` 的连续遮挡帧数 $F_{\text{opaque}}$，以及 `T_hit + 6f (100 ms)` 之后该核心区平均不透明度 $\bar{\alpha}_{>100\text{ms}}$。
  4. **`HARD_BLOCK` 触发条件**：
     - 粒子发射器采用等大等距零抖动均匀配置、$P_{\text{sub\_emit}} > 0.10$、整片线性淡出无负空间孔洞侵蚀，或左右镜像自相关系数 $\text{NCC}_{\text{mirror}} \ge 0.65$（检出水平翻转对称贴图病灶）；
     - 单次战斗命中/爆炸全白强闪光 $F_{\text{flash}} > 3\text{ frames @60fps}$（`> 50.0 ms`，兼具可读性保护与光敏癫痫安全防护）；
     - 实时战斗态下核心角色剪影区 `Alpha > 0.75` 高不透明遮挡时长 $F_{\text{opaque}} > 6\text{ frames @60fps}$（`> 100.0 ms`），或 `100 ms` 后中心残余平均 $\bar{\alpha}_{>100\text{ms}} > 0.35$（淹没敌人下一刀起手 Telegraphing！）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对非实时受控的**全屏必杀技过场演出镜头（Gilland `EFFECTS_DRIVEN_MONEY_SHOT`，期间敌人 AI 已暂停攻击计时）**或战术烟雾弹（烟雾遮蔽视线本身即是 `Seek/Deny` 信息操纵核心动词），经 `01` + `04` + `05` 双签可豁免 $F_{\text{opaque}} \le 6\text{f}$；**但光敏安全强白闪 `<= 3f` 与反镜像机械对称粒子永不豁免（`NEVER_WAIVABLE`）**。

### `FEEL-GATE-08`：同心圆整洁工程纪律（零 `temp*` 命名、零引擎默认环境、Stubs 铰链轴心防穿模与 RC 零调试残留）门禁
- **① 门禁 ID 与溯源书目页码**：`FEEL-GATE-08`｜Richard Lemarchand *A Playful Production Process* Ch 11 `[PAGE 92-93]`（单目录 `<= 10` 项、内置 `R`+`=` 重置热键、**严禁 `temp*` / `playerTest` 临时命名**）、Ch 13 `[PAGE 117]`（**Don't Use Defaults**：零引擎默认天空盒/纯蓝相机底色/默认平行光）、Ch 29 `[PAGE 259-262]`（Liz England 门的问题：Stubs 精确包围盒 + 非中心铰链旋转轴心防穿模 Crashing）、Ch 33 `[PAGE 285-286]`（`S5 RC` 100% 剥离 Debug 菜单/作弊键/FPS 读数）；Jonathan Cooper Ch 8 `[PAGE 147-148]` & Ch 13 `[PAGE 282-284]`（防 T-Pose 1:1 资产命名与蒙皮权重 $\sum w_i = 1.0$）。
- **② 触发阶段**：`Pre-Merge`（全周期静态工程 Linter）、`S1 Slice`、`S2 Alpha`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（文件系统/场景图/二进制符号表静态扫描器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **永久命名与引用完整性扫描**：正则扫描全仓库路径、Prefab、脚本类名、动画切片与事件 ID 是否匹配违禁临时词根 `(?i)(^temp|temp_|_temp|tmp_|playerTest|testLevel_temp|untitled|newFolder)`；校验动画调用字符串与 `skeleton_system_action_01` 资产表 `1:1` 哈希对齐且网格顶点零未蒙皮孤立点（$\forall v,\ |\sum_i w_{v,i} - 1.0| < 10^{-4}$）。
  2. **零引擎默认环境扫描**：解析所有关卡场景文件，检查渲染环境是否仍引用引擎出厂内置 `Default-Skybox`、默认纯蓝相机清除色 `RGBA(49, 77, 121, 255)` 或未调色的默认 `DirectionalLight (Intensity=1.0, White)`。
  3. **Stubs 铰链轴心与包围盒容差几何检验（`S2 Alpha` 前占位桩）**：对所有门、宝箱盖、拉杆等旋转/滑动动态 Stub，计算其实际网格 AABB 尺寸与 `state_affordance_and_onboarding.schema.json` 契约包围盒尺寸的各轴相对误差 $\epsilon_{\text{bbox}}$，并仿真两帧开合运动检测与门框/地面的固体穿插体积 $V_{\text{interpenetrate}}$。
  4. **开发期重置热键 vs RC 零调试剥离双态检查**：在 `S0..S3` 验证 `R`+`=` 一键干净重置热键可用；进入 `S5_RC` 候选发布构建时，扫描编译宏与二进制导出符号表，确认 Debug 控制台、无敌/跳关热键及屏幕 FPS 叠层已被 `100%` 物理剥离（而非仅 UI 隐藏）。
  5. **`HARD_BLOCK` 触发条件**：
     - 检出任何匹配 `temp* / playerTest / untitled` 的临时命名文件或标识符，或存在动画引用缺失导致运行时退化为 `T-Pose`；
     - 任一非单元测试空场景仍保留引擎默认天空盒、纯蓝相机底色或默认未调光；
     - 动态 Stub 包围盒偏离契约尺寸 $\epsilon_{\text{bbox}} > 5.0\%$，或误将旋转轴心（Pivot）留在几何中心导致开门穿模 $V_{\text{interpenetrate}} > 0$；
     - `S5_RC` 构建包检出任何残留 Debug 菜单、作弊热键或 FPS 屏幕读数。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。工程内务洁癖、精确轴心防穿模与 RC 剥离调试后门是防止项目后期引用崩塌与平台 Cert 挂科的刚性工程纪律。

---

## 域 4：Bruce Block 26 维视觉结构与镜头引流（`VIS-GATE-01` ~ `VIS-GATE-06`）

### `VIS-GATE-01`：冲突强度—视觉对比度双图同步相关性（$\rho \ge 0.85$）与反早熟透支门禁
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-01`｜Bruce Block *The Visual Story (3e)* Ch 2 `[SECTION 10]`（对比度 $\uparrow \iff$ 视觉强度 $\uparrow$；亲和度 $\uparrow \iff$ 视觉强度 $\downarrow$）、Ch 9 `[SECTION 17]`（故事强度图 $\leftrightarrow$ 视觉结构图同步映射、5 关卡阶梯递增与碎片轨迹递进、26 维核查表与 **Don't Go Crazy** 锁定 21–23 项常数仅驱动 2–4 主轴）、Ch 10 `[SECTION 18]`（视觉经济性剃刀）。
- **② 触发阶段**：`Pre-Merge`（校验 `visual_and_audio_spotting.schema.json`）、`S1 Slice`、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（26 维配置收敛校验 + 关卡关键帧视觉对比度向量与 `Conflict Intensity` 斯皮尔曼秩相关计算器，`08_qa_telemetry_gatekeeper`）+ `[BLIND-CRITIC]`（`07_braintrust_peer_critic`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **“21–23 常数 + 2–4 动态主轴”静态校验**：读取 `visual_and_audio_spotting.schema.json` 中除 `Conflict_Intensity` 外的 25 项受控视觉变量，统计标记为 `CONSTANT` 的变量数 $N_{\text{const}}$ 与标记为 `DYNAMIC_AXIS` 的变量数 $N_{\text{dyn}}$（要求 $N_{\text{const}} \in [21, 23] \land N_{\text{dyn}} \in [2, 4] \land N_{\text{const}} + N_{\text{dyn}} == 25$）。
  2. **双图秩相关与反早熟峰值计算**：沿关卡/序列时间轴均匀采样关键帧点 $t_1, \dots, t_M$，读取宏观表定义的归一化冲突强度 $I(t_m) \in [0, 100]$，并对选定的 $N_{\text{dyn}}$ 条动态主轴实测图像对比度综合得分 $V(t_m) \in [0, 100]$（如对角线占比、明度极差、冷暖互补饱和度差、三维视差光流幅度加权和），计算 Spearman 秩相关系数：
     $$\rho(I, V) = 1 - \frac{6 \sum_{m=1}^{M} \big(\text{rank}(I_m) - \text{rank}(V_m)\big)^2}{M(M^2 - 1)}$$
  3. 检查全流程极值位置：$\arg\max_t V(t)$ 是否落在 `Climax` 区间（$I(t) \ge 90$），以及跨关卡峰值序列 $\max_{t \in L_1} V(t), \dots, \max_{t \in L_K} V(t)$ 是否随关卡核心挑战阶梯递增。
  4. **`HARD_BLOCK` 触发条件**：
     - 视觉结构契约失控（$N_{\text{dyn}} > 4$ 违背 *Don't Go Crazy* 铁律导致画面沦为杂乱马戏团，或 $N_{\text{dyn}} == 0$ 毫无戏剧递进）；
     - 冲突强度与实测动态主轴视觉对比度的 Spearman 秩相关系数 $\rho(I, V) < 0.85$；
     - 在前中段非高潮序列（$I(t) < 85$，除契约显式声明的 `Opening_Hook_Spike` 外）提前耗尽 `>= 95%` 的全局最大视觉对比度极值，导致终局 Boss 高潮无视觉增压余量。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。当特定段落刻意采用**音画/视事冷漠反差对位（Anempathetic Counterpoint，如用极度平静亲和的对称扁平暖光画面反衬残酷悲剧，或法庭剧锁定全常数凸显纯台词交锋，Block `[SECTION 17]` Example 6）**时，经 `01` + `05` 双签并在契约注明 `INVERTED_AFFINITY_COUNTERPOINT` 后，可在该局部序列将判据翻转为负相关检验 $\rho \le -0.80$。

### `VIS-GATE-02`：五大空间模式线索纯净度门禁（`Flat / Limited / Deep / Ambiguous / Open`）
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-02`｜Bruce Block *The Visual Story (3e)* Ch 3 `[SECTION 11]`（12 维纵深 vs 扁平线索、Limited Space `2–3` 层正平面禁透视收敛与 Z 轴运动、Ambiguous Space 禁标准真人尺度参照、Open Space 巨幕/VR + 强破框运动 + **零静止地平线**、合焦清晰铁律）& Appendix A `[SECTION 19]`（四步对角线截弧黄金分割网格）。
- **② 触发阶段**：`Pre-Merge`（关卡机位/场景空间拓扑扫描）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（霍夫直线灭点检测器 + 深度缓冲 Z-Plane 聚类器 + 相机光流视差分析器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. 对每个声明了目标空间模式的序列渲染采样帧 + 深度缓冲（Z-Buffer）+ 运动矢量场（Motion Vectors）：
     - **`FLAT_SPACE` 检验**：Hough 变换提取合焦区长直线段的透视收敛灭点数 $N_{\text{VP}}$；检测相机是否存在 3D 视差平移（`Dolly / Track / Crane` 引发前景与背景光流速度差 $\Delta \|\mathbf{u}_{\text{FG}} - \mathbf{u}_{\text{BG}}\| > 0.5\text{ px/f}$）。
     - **`LIMITED_SPACE` 检验**：检验 $N_{\text{VP}} == 0$、物体沿相机 Z 轴速度分量 $|v_z| \approx 0$，并对合焦区深度直方图执行聚类，统计有效分离的平行正平面层数 $N_{\text{frontal\_layers}}$（必须 $\in \{2, 3\}$）。
     - **`DEEP_SPACE` 检验**：检验合焦清晰区存在 $N_{\text{VP}} \in \{1, 2, 3\}$ 个有效灭点（且确认远景纵深线索未被浅景深 DOF 虚化抹平！），同时激活尺寸分离、前亮后暗/前暖后冷或 3D 视差运镜。
     - **`AMBIGUOUS_SPACE` 检验**：运行人体/标准已知尺寸参照物包围盒检测器，确认画面中不存在未遮蔽、可直接标定真实空间尺度的标准真人全身参照 $N_{\text{known\_scale\_human}}$。
     - **`OPEN_SPACE` 检验**：校验目标载体为 VR 或全视场巨幕模式，且连续帧中**静止贯穿直线（如静止地平线或锁死框线）数量 $N_{\text{static\_lines}} == 0$**。
  2. **`HARD_BLOCK` 触发条件**：
     - `FLAT_SPACE` 检出合焦灭点 $N_{\text{VP}} > 0$ 或 3D 视差平移运镜；
     - `LIMITED_SPACE` 检出透视收敛纵深面（$N_{\text{VP}} > 0$）、Z 轴垂直画平面运动，或平行正平面层数 $N_{\text{frontal\_layers}} \notin \{2, 3\}$（`<2` 退化为 Flat，`>3` 人眼无法分辨）；
     - `DEEP_SPACE` 将承担纵深线索的背景完全景深虚化（Out-of-Focus 导致纵深线索失效）；
     - `AMBIGUOUS_SPACE` 误放入未伪装的标准尺寸真人参照物导致尺度瞬间暴露破功；
     - `OPEN_SPACE` 宣告在普通小屏生效或画面残留哪怕 `1` 条静止地平线（$N_{\text{static\_lines}} \ge 1$）。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。如果需要切换空间类型（如《闪灵》从 Deep 突变为 237 房间的 Flat），设计师只需在 `visual_and_audio_spotting.schema.json` 中将该序列显式声明为新的空间模式脉冲，而非在声明为 `Flat` 的镜头里违章塞入透视灭点。

### `VIS-GATE-03`：数字眯眼法明度显线、`<= 33.3%` 灰阶亲和上限与主体第一最亮落点门禁
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-03`｜Bruce Block *The Visual Story (3e)* Ch 4 `[SECTION 12]`（**无明度对比即无线条**、对比观察镜/眯眼法提取 Linear Motif、二维屏幕投影判定曲直、剔除圆柱/圆锥伪装）、Ch 5 `[SECTION 13]`（明度三控法、**明度亲和必须压缩进 `<= 1/3` 灰阶［`1/2` 太宽无效］**、静态画面视线第一优先落向最亮物体、明度重合 vs 非重合 `Non-Coincidence` 耦合听觉放大）。
- **② 触发阶段**：`Pre-Merge`、`S1 Slice`（Beautiful Corner 灯光审计）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（高斯模糊高反差二值化“数字眯眼”探针 + 灰阶分位数统计器 + 最亮连通域 ROI 落点检测器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **数字眯眼显线检验（Digital Squint Test）**：将渲染帧转为 Rec.709 感知相对亮度 $Y \in [0, 1]$，施加高斯低通滤波抹除高频琐碎贴图后执行高反差二值化边缘提取：检验关卡声明的主导 `Linear Motif`（水平/垂直/对角引导线或可攀爬抓边）跨边界明度差 $\Delta Y_{\text{edge}} \ge 0.18$（物理存在几何边但 $\Delta Y < 0.08$ 视为隐形无效废线！）。
  2. **`<= 33.3%` 灰阶亲和上限检验**：对所有声明为 `TONAL_AFFINITY`（平稳、压抑或和解低强度段）的镜头帧，计算全画幅像素亮度分布的 95 分位与 5 分位跨度：
     $$\text{GraySpan} = P_{95}(Y) - P_{05}(Y)$$
  3. **静态画面主体最亮第一落点检验**：在无显著前景高速运动且未声明 `NON_COINCIDENCE_OF_TONE`（刻意暗部/过曝隐匿悬疑态）的探索/构图帧中，定位全局亮度最高的 Top 1% 连通域质心 $\mathbf{x}_{\text{brightest}}$，检验其是否落在当前玩法关键主体（主角、威胁敌人、目标门/交互物或远景引流 Weenie 地标）包围盒内，而非背景无关杂物/错误高光白墙上（结合 Sylvester 灰盒上写实美术噪声抑制，`A2 [PAGE 233-235]`）。
  4. **`HARD_BLOCK` 触发条件**：
     - 声明的主导线性母题或关键交互引导边缘跨边明度差 $\Delta Y_{\text{edge}} < 0.12$，在数字眯眼法下消失不可见；
     - 声明为 `TONAL_AFFINITY` 的场景实测灰阶跨度 $\text{GraySpan} > 0.333$（如仅压缩到 `50%` 灰阶，无法产生亲和知觉）；
     - 非 `Non-Coincidence` 状态下，画面最亮连通域落在无任何交互与叙事意义的背景垃圾杂物上，劫持玩家第一视线落点；
     - 误将“用柱子/箱子物理挡住角色脸”标记为 `Non-Coincidence of Tone`（真正的明度非重合必须靠暗影或强逆光过曝实现，且必须联动 `CM-01` 切入高清晰主观听点！）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。当且仅当序列显式启用 **`NON_COINCIDENCE_OF_TONE`**（如恐怖悬疑 Boss 从全黑阴影或刺眼逆光中现身）并经 `05_audiovisual_director` 在 `visual_and_audio_spotting.schema.json` 绑定 `CM-01` 音频主观听点放大契约时，自动切换为隐匿态规则；**`1/3` 灰阶亲和数学上限与禁无关背景杂物亮斑抢焦永不豁免（`NEVER_WAIVABLE`）**。

### `VIS-GATE-04`：三维色彩剧本禁色契约与“明度—饱和度物理互斥律”门禁
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-04`｜Bruce Block *The Visual Story (3e)* Ch 6 `[SECTION 14]`（仅限 `8 基础色相 × 明度 × 饱和度` 三维坐标、废除模糊色名、**明度—饱和度物理互斥铁律：满饱和 Yellow 固有极亮必抢第一视线 vs 满饱和 Blue/Magenta 固有极暗**、Yellow 混微量 Green 即由暖转冷、Albers 互补色残像预加载、禁色契约如《唐人街》无水禁蓝绿）。
- **② 触发阶段**：`Pre-Merge`（材质贴图与关卡渲染帧色度空间扫描）、`S1 Slice`、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（8 色相量化色度计 + 禁色像素占比与背景满饱和黄劫持扫描器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **三维色彩剧本（Color Script）词汇与物理可实现性静态校验**：扫描 `visual_and_audio_spotting.schema.json`，禁止出现 `"pastel / tint / shade / mushroom / sky-ish"` 等模糊自然语言色名，强制归一化为 `8_Base_Hues {RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, VIOLET, MAGENTA} × Brightness [0,1] × Saturation [0,1]`；拦截违背物理互斥律的不可能材质请求（如同时要求 `Hue == YELLOW, Saturation >= 0.85, Brightness <= 0.35` 或 `Hue in {BLUE, MAGENTA}, Saturation >= 0.85, Brightness >= 0.80`）。
  2. **场景禁色契约（Forbidden Hues）像素扫描**：对渲染帧中饱和度 $S > 0.20$ 的有色像素，统计落入当前序列 `forbidden_hues[]` 扇区的像素面积占比 $R_{\text{illegal\_hue}}$。
  3. **满饱和极亮黄色反背景劫持扫描**：提取全帧所有落入高饱和亮黄区（`Hue == YELLOW`, $S > 0.75, Y > 0.75$）的像素簇，核验其所属 Stencil ID 是否 `100%` 归属高优交互引导物（如攀爬黄漆、目标核心弱点、关键拾取物），严禁出现在不可交互的背景装饰桶、远处广告牌或杂草上。
  4. **`HARD_BLOCK` 触发条件**：
     - 色彩规格书使用非 8 基础色相三维坐标的含糊色名，或请求违背明度—饱和度互斥律的非法组合；
     - 关卡渲染帧违背当前序列禁色契约，检出违禁色相像素占比 $R_{\text{illegal\_hue}} \ge 0.5\%$；
     - 不可交互的背景装饰物出现高饱和亮黄色块（面积 `>= 0.1%` 画幅），强行抢夺主角与真实交互目标的视觉焦点。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。若叙事转折需要打破禁色（如《闪灵》全片红系在 237 房突变为绿，或《唐人街》真水出现时解锁蓝绿），必须在 `Color Script` 中将该节拍正式注册为 `Contrast_Pulse` 合法色相事件，而非放任美术材质违规漏色。

### `VIS-GATE-05`：`3×3` Eye-Trace 快切（`< 1.2s`）同象限焦点连续统、分屏单焦点排他与纯黑剪影辨识门禁
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-05`｜Bruce Block *The Visual Story (3e)* Ch 4 `[SECTION 12]`（基础形状剪影归约）& Ch 7 `[SECTION 15]`（6 级吸睛优先级、`3×3` 九宫格连续统 $Q_1\text{–}Q_9$、**高速动作快切《狂暴之路》铁律：锁死同象限焦点亲和防寻焦混乱**、**分屏单焦点排他律**）；Anthropy & Clark *Vocabulary* Ch 4 `[PAGE 102-105]`（Leon Arnott `Silhouette Blackout Test` 纯黑剪影 `100%` 可辨识度）；Jonathan Cooper Ch 4 `[PAGE 72]`。
- **② 触发阶段**：`Pre-Merge`（角色/怪物纯黑剪影 IoU 混淆扫描 + 过场/相机切点 Eye-Trace 扫描）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（视觉显著性 `3×3` 象限追踪器 + 多视角纯黑剪影轮廓相似度矩阵计算器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **`3×3` Eye-Trace 快切连续统审计**：对所有过场剪辑、处决镜头切换与局内多机位切换序列，按 Block 6 级吸睛权重（`1.局部高速运动 > 2.最亮斑块/满饱和黄 > 3.人脸双眼 > 4.画内灭点 > 5.新入画物 > 6.局部强对比`）计算每帧首要注视焦点坐标并映射至九宫格象限 $Q(t) \in \{Q_1, \dots, Q_9\}$。对单镜持续时长 $D_{\text{shot}} < 1.20\text{ s}$ 的高速快切段，检验切点前后两帧的注视象限曼哈顿距离 $d_{\text{grid}}\big(Q(t_{\text{cut}}^-), Q(t_{\text{cut}}^+)\big)$。
  2. **分屏（Split-Screen）单焦点排他审计**：当画面启用 $W \ge 2$ 个分屏子窗口（非同屏双人独立对等对战，而是叙事/战术画中画分屏）时，统计同一帧内具有高动态独有叙事/机制信息的活跃焦点窗口数 $N_{\text{active\_split\_focus}}$。
  3. **纯黑剪影全黑盲辨测试（Silhouette Blackout Test）**：在标准实机视场角（FOV）与摄像机俯仰角下，将主角、所有敌方原型及核心可交互宾语关闭一切贴图与光照渲染为纯白底纯黑剪影（`RGB = 0,0,0`），每 `30°` 方位角采样一帧，计算任意两个不同机制职能实体剪影之间的归一化形状重叠混淆度（Chamfer / Hu-Moment 相似度 $S_{\text{sil}}(A, B)$）。
  4. **`HARD_BLOCK` 触发条件**：
     - 高速快切动作段（$D_{\text{shot}} < 1.20\text{ s}$）切点前后焦点发生跨象限跳变 $d_{\text{grid}} \ge 1$（即 $Q_{\text{pre}} \neq Q_{\text{post}}$，迫使玩家在 `<1.2s` 内满屏寻焦导致画面彻底混乱）；
     - 叙事/画中画分屏在同一时刻存在 $N_{\text{active\_split\_focus}} \ge 2$ 个窗口同时呈现独有关键信息导致玩家必然漏看；
     - 任意两个职能/威胁方式不同的敌我角色或核心交互物在纯黑剪影测试下形状混淆度 $S_{\text{sil}}(A, B) > 0.85$（必须靠夸张头肩武器轮廓与肢体负空间缝隙拉开辨识度！）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅在中慢速对话镜头（单镜时长 `>= 2.5s`）中，为刻意表现两名角色心理尴尬疏离（如《国王的演讲》左框边缘 $Q_4 \leftrightarrow$ 右框边缘 $Q_6$ 远距跳切，Block `[SECTION 15]`），经 `01` + `05` 双签允许跨象限跳切；**`< 1.2s` 高速动作快切同象限锁与纯黑剪影可辨识度绝对不可豁免（`NEVER_WAIVABLE`）**。

### `VIS-GATE-06`：真实视觉节奏（交替+重复+节拍）与 `Directorial Beat` 跨组件状态翻转门禁
- **① 门禁 ID 与溯源书目页码**：`VIS-GATE-06`｜Bruce Block *The Visual Story (3e)* Ch 7 `[SECTION 15]`（相对画框零位移跟拍等于静止）、Ch 8 `[SECTION 16]`（视觉节奏三要素 = 交替 Alternation + 重复 Repetition + 速度 Tempo；**单次入画或无参照匀速飞驰视觉节奏严格为 `0`**；剪辑节拍重音正比于切点组件反差）、Appendix C `[SECTION 19]`（**Directorial Beat** 角色关系/意图转折点五维显影协议）；Richard Lemarchand Ch 16 `[PAGE 134-135]`（情绪效价翻转节拍）。
- **② 触发阶段**：`Pre-Merge`（校验宏观表与视听分镜表）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（框线穿越/参照物掠过频次计数器 + `Directorial Beat` 切点视觉状态向量差分器，`08_qa_telemetry_gatekeeper`）+ `[BLIND-CRITIC]`（`07_braintrust_peer_critic`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **真实视觉节奏防伪核验**：对所有在 `visual_and_audio_spotting.schema.json` 中声明具有高动态运动节奏（`moving_rhythm_tempo == "FAST"`）的追逐/战斗序列，测量屏幕空间相对画框的有效交替重复事件数：
     - 静止背景线性母题明暗分割拍数 $B_{\text{stat}}$（空旷无明度差背景 $B_{\text{stat}} = 0$）；
     - 运动主体相对于画框线满足以下四项之一的重复次数 $B_{\text{mov}}$：① 既入画又出画跨越 `>= 2` 条框线；② 连续掠过 `>= 2` 个前景/背景垂直参照物；③ 重复变速/启停 `>= 2` 次；④ 往复折返变向 `>= 2` 次（死死锁在画框正中同速跟拍且背景无垂直参照柱掠过时，$B_{\text{mov}} = 0$！）。
  2. **`Directorial Beat` 跨组件状态翻转检验**：定位宏观认知表与过场/关卡脚本中所有标记为 `Directorial_Beat`（角色关系、攻守地位 `Moments of Inversion` 或战术意图发生质变转折）的时刻 $t_{\text{beat}}$，比较转折前后两个窗口的 7 大视觉组件离散状态向量 $\mathbf{s}(t_{\text{beat}}^-) \neq \mathbf{s}(t_{\text{beat}}^+)$（并核查是否同步联动 `CM-03` 音频 `Pre-Duck + Stinger`）。
  3. **`HARD_BLOCK` 触发条件**：
     - 将无背景参照物交替、死锁画框中心匀速移动或仅单次入画（$B_{\text{stat}} < 3 \land B_{\text{mov}} < 2$）的镜头虚假标记为快速运动节奏，导致追逐战毫无速度感与节奏张力；
     - 任一 `Directorial Beat` 戏剧/攻守转折点前后，7 大视觉组件向量汉明距离 $d_H\big(\mathbf{s}(t_{\text{beat}}^-), \mathbf{s}(t_{\text{beat}}^+)\big) == 0$（未发生至少 1 项线性母题、明度开关灯、冷暖色温、空间纵深或机位稳定性的显式状态翻转）。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对《旺达与巨像》巨像战之间蓄意清空一切节奏制造荒凉哲学反刍的“零阻力留白跋涉段”（此时须如实标记为 `ZERO_RHYTHM_CONTEMPLATIVE_VOID` 而非伪标高节奏，Anthropy & Clark `[PAGE 152-153]`），经 `01` + `05` 双签放行；**`Directorial Beat` 显式状态翻转不可豁免**。

---

## 域 5：互动音频、程序化防重复与动态混音（`AUD-GATE-01` ~ `AUD-GATE-10`）

### `AUD-GATE-01`：零空格精确命名、资产表行级公式连续无漏行与三地 SHA-256 备份门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-01`｜Richard Stevens & Dave Raybould *The Game Audio Tutorial* App A `[PAGE 21, 406-409]`（零空格下划线铁律、`A_<18类>_<Obj>_<Var>` 标准分类前缀、增量版本）；Aaron Marks *Complete Guide to Game Audio (3e)* Ch 5 `[PAGE 174]`（Chris Rickwood Excel `SUM` 公式漏选行丢失 100 音效事故）、Ch 7 `[PAGE 240]` & Ch 13 `[PAGE 473]`（错一字符即炸构建）、Ch 4 `[PAGE 147]` & Ch 15 `[PAGE 523]`（**三地物理备份生存铁律**）。
- **② 触发阶段**：`Pre-Merge`（每次音频清单或波形资产入库时）、`S1 Slice`、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（资产清单公式/文件名校验器 + 三地存储副本 SHA-256 巡检探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **零空格与分类正则校验**：扫描全量音频文件名、包名、总线名与事件名，强制匹配 `^[A-Za-z0-9_]+(\.[a-z0-9]+)?$`（严禁任何空格、特殊符号或 `temp*` 前缀），且 SFX 归入 Stevens 18 大标准声学分类目录，音乐循环文件名内嵌精确 BPM 元数据（如 `level1_ambient_loop1_76bpm.wav`）。
  2. **资产追踪表连续无漏行核算**：解析 `visual_and_audio_spotting.schema.json` 中的音频资产台账，独立重算实际资产条目总数 $N_{\text{actual}}$、工时总和（含 `+15% Kicker` 缓冲，Marks `[PAGE 117]`）及内存字节总和 $M_{\text{actual}}$，比对汇总字段声明值并校验 `asset_id` 序号无静默断号漏行。
  3. **三地物理异构存储 SHA-256 校验**：查询每个已入库源母带（`96kHz/24-bit` 或 `48kHz/24-bit`）与交付文件在 `Primary_Workspace`、`Local_External_Mirror`、`Offsite_Immutable_Repo` 三个独立存储卷上的 SHA-256 摘要一致副本数 $N_{\text{replicas}}$。
  4. **`HARD_BLOCK` 触发条件**：
     - 检出任意 1 个含空格、非法字符或与代码契约单字符不符的音频资产/事件标识符；
     - 资产表汇总工时/数量/RAM 与逐行累加实算值偏差 $\neq 0$（存在公式漏行），或排期未计入 `+15% Kicker` 容错缓冲；
     - 任一正式音频资产三地一致 SHA-256 备份副本数 $N_{\text{replicas}} < 3$。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。命名零偏差、账本无漏行与三地备份是构建稳定性与数据安全的绝对红线。

### `AUD-GATE-02`：禁用商业临轨防 `Temp Love`、早期原型必配音效与视觉锁定后错峰终混锁门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-02`｜Aaron Marks *Complete Guide to Game Audio (3e)* Ch 3 `[PAGE 117]` & Ch 6 `[PAGE 201, 210]`（唯一最终签收权威 `Single Final Authority`、`Rework` 限 2–3 轮 vs 跨曲风 `Change Order`）、Ch 7 `[PAGE 257-261]` & Ch 9 `[PAGE 344-345]` & Ch 15 `[PAGE 540-541]`（**严禁商业大片临轨防 Temp Love，强制用口播动作词/TTS 占位桩**；Perforce 提交监听；**音频终混设定在视觉/关卡几何锁定之后的最后一个错峰窗口**）；Richard Stevens Ch 5 `[PAGE 279-281]`；Richard Lemarchand Ch 5 `[PAGE 44-46]`（首个玩具数字原型必配早期音效）。
- **② 触发阶段**：`Pre-Merge`（版权指纹与占位桩类型扫描）、`S1 Slice`、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（音频指纹/许可证元数据扫描器 + 里程碑锁定顺序状态机校验器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **早期多模态在场与防 Temp Love 占位扫描**：
     - 在 `S0/S1` 玩具原型与灰盒切片中，校验所有核心交互动作已挂载非空的音频反馈（禁止无声哑巴原型干测）；
     - 扫描所有标记为 `is_placeholder_stub == true` 的临时音频文件：必须为研发口播动作词录音（`"click"`, `"bonk"`, `"explode"`, `"shot"`）、引擎 TTS 合成桩（配齐台词时长 `[Delay]`）或基于本项目原创 `12` 音色盘的极简自制草稿；严禁导入任何未获商用母带授权的好莱坞电影原声、商业流行成曲或他作提取音效（且所有商业音效库素材必须经深度分层/变调重塑，严禁裸交原库单文件！）。
  2. **唯一签收权与错峰终混时序锁**：
     - 校验 `visual_and_audio_spotting.schema.json` 已绑定唯一实名签收权威 `single_final_authority`（拒绝多头委员会矛盾指令），且音乐核心标志性配器收敛于 `<= 12` 种；
     - 校验里程碑冻结时间戳：`audio_final_mix_and_master_lock_timestamp` 必须严格晚于 `visual_art_and_level_geometry_freeze_timestamp`（在 `S4` 波次中确保美术与关卡几何变更稳定后再封锁最终混音母带）。
  3. **`HARD_BLOCK` 触发条件**：
     - 早期数字原型缺失基础声音反馈，或工程内检出商业成曲/他作盗用临轨占位（诱发 `Temp Love` 与侵权灾难），或直接裸交未经合成重塑的商业音效库原始采样；
     - 未指定 `single_final_authority` 唯一签收点，或音乐核心音色盘发散 `> 12` 种破坏全局听觉统一性；
     - 在关卡几何与视觉剪辑尚未锁定前强行提前锁死音频终混，或视觉/动作暗改后未触发自动音频桩（Stub-in）同步报警。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。唯独取得正式商业授权的音乐节奏游戏（如购买正版曲库做音游）在登记许可证台账后属于正式商用资产而非非法 Temp Track。

### `AUD-GATE-03`：单文件四步波形母带（首尾静音 `<= 5ms`、`|DC| <= 0.001`、真峰值 `<= -0.01 dBFS`）与无缝双版本循环门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-03`｜Richard Stevens & Dave Raybould Ch 2 `[PAGE 56-57]`（懒惰未裁静音浪费 `49.3%` RAM）& Ch 4 `[PAGE 228-231]`（带混响尾音音乐循环必配 `First-Play` 纯净首播版 + `Looping` 尾音折返版）；Aaron Marks Ch 2 `[PAGE 65]`、Ch 8 `[PAGE 298-302]`、Ch 9 `[PAGE 320-323]` & Ch 11 `[PAGE 425-427]`（单文件四步波形母带：首尾死寂零容忍、零基线 `DC Offset`、反削波实心砖墙波形、`-0.01 dBFS` 峰值限制器）。
- **② 触发阶段**：`Pre-Merge`（全量音频资产入库 DSP 波形扫描）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（PCM 波形信号分析器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  设单声道或任意第 $c$ 声道归一化浮点采样序列为 $x[n] \in [-1.0, 1.0],\ n = 0, \dots, N-1$，采样率为 $f_s$：
  1. **首尾死寂时长检测**：对所有未显式标记为 `frame_1_cinematic_sync == true` 的交互音效、循环体与动态触发语音，寻找首个与末个幅度超过 `-60 dBFS`（$|x[n]| > 10^{-3}$）的样本索引 $n_{\text{head}}, n_{\text{tail}}$，计算头部残留静音 $T_{\text{head}} = n_{\text{head}} / f_s$ 与尾部纯死寂 $T_{\text{tail}} = (N - 1 - n_{\text{tail}}) / f_s$。
  2. **直流偏置（DC Offset）计算**：
     $$\text{DC\_Offset} = \left|\frac{1}{N} \sum_{n=0}^{N-1} x[n]\right|$$
  3. **真峰值（True Peak）与反砖墙削波检测**：经 `4x` 过采样计算最大真峰值电平 $L_{\text{TP}} = 20 \log_{10}(\max_t |x_{\text{4x}}(t)|)\text{ dBFS}$，并统计连续 `>= 3` 个原始样本顶死满刻度 $|x[n]| \ge 0.9999$ 的削波平顶簇数 $N_{\text{clip\_clusters}}$ 及波峰因数（Crest Factor = Peak dB - RMS dB）。
  4. **无缝循环零交叉与尾音双版本核查**：对所有循环资产测量首末样本幅值跳变 $|x[0] - x[N-1]|$ 与一阶差分斜率突变（检测咔哒声 Click）；对所有带乐器/混响衰减尾音的分块循环音乐，校验是否成对交付了 `First_Play_Clean_Head` + `Looping_Wrapped_Tail` 双版本（或单文件双 Cue Marker）。
  5. **`HARD_BLOCK` 触发条件**：
     - 非 `Frame-1` 同步过场资产首部或尾部残留纯死寂 $T_{\text{head}} > 5.0\text{ ms}$ 或 $T_{\text{tail}} > 5.0\text{ ms}$（导致触发延迟 `>5ms` 且白占 RAM）；
     - 零基线偏移 $\text{DC\_Offset} > 0.001$；
     - 真峰值 $L_{\text{TP}} > -0.01\text{ dBFS}$（微型扬声器专属资产要求 `<= -0.50 dBFS`），或削波平顶簇 $N_{\text{clip\_clusters}} > 0$，或非噪声合成音效波峰因数 `< 4.0 dB`（过载压成实心方块砖墙失真）；
     - 循环接缝存在幅值跳变 $|x[0] - x[N-1]| > 0.005$ 咔哒爆音，或带尾音自适应音乐循环块缺失 `First-Play + Looping` 双版本导致首播出现幽灵残响或循环尾音被一刀腰斩。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。数字信号物理整洁度与无削波失真是音频工程底线（粗粝朋克/Lo-Fi 失真美学必须在中间效果器层做饱和染色，最终母带输出峰值依然必须锁死在 `<= -0.01 dBFS` 且 `DC_Offset <= 0.001`）。

### `AUD-GATE-04`：声道制式（3D 强制 `Mono`）、Nyquist 抗混叠降采样、高斯抖动与 5.1 LFE / 后环绕禁令门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-04`｜Richard Stevens & Dave Raybould Ch 2 `[PAGE 59-61]`（Nyquist 频谱分级降采样：`LowRumble` 降至 `6kHz` 省 `86.4%` RAM）& Ch 3 `[PAGE 113-114, 120-122]`（**唯有 `Mono` 能做 3D 空间化摇移**；**后环绕配乐禁放独立干声乐器防背后遇敌假警报**）；Aaron Marks Ch 2 `[PAGE 84-85]`（**LFE `.1` 声道绝对禁止承载核心玩法关键提示音**；立体声爆炸限 `60%–90%` 禁 `100%` 极左极右死摇）、Ch 7 `[PAGE 246-250]`、Ch 8 `[PAGE 303]` & Ch 9 `[PAGE 323-324]`（三级降级序：`Stereo->Mono` > **开启抗混叠滤波的降采样 + 高频架式 EQ** > **`0.5–1.0 bit` 高斯抖动 Dither 8-bit**）。
- **② 触发阶段**：`Pre-Merge`（资产元数据与多声道频谱审计）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（声道/空间化配置交叉检查器 + FFT 99% 能量带宽与量化底噪分析器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **3D 空间化声道制式检查**：遍历所有勾选了 `spatialize_3d == true` 的点声源与常规角色 VO 对白资产，核验声道数 `channels == 1 (Mono)`（大型非点声源面环境床若用 Stereo 则必须显式设 `spatialize_3d == false`）。
  2. **Nyquist 频谱效率、抗混叠与高斯 Dither 检查**：
     - 当关卡常驻音频 RAM 占用 `> 85%` 平台预算上限时，对所有常驻 PCM 资产做 FFT 功率谱积分，求 `99%` 累积能量截止频率 $f_{99\%}$：若 $f_s > 3.0 \times (2 f_{99\%})$（例如全部能量 `< 2 kHz` 的低频轰鸣却以 `48 kHz` 未压缩常驻），判定为奢侈采样率浪费；
     - 校验所有执行过降采样处理的批处理流水线日志均已强制启用 `anti_alias_filter == true` + 降采样后高频补偿复限幅；
     - 对所有 `bit_depth == 8` 的受限终端资产，测量静音尾段底噪谱平坦度，拦截直接截断（Truncate）产生的谐波刺耳量化失真，验证已施加 `0.5–1.0 bit` 高斯抖动（Gaussian Dither）。
  3. **5.1 / 7.1 环绕声 LFE 与后环绕安全检查**：
     - 对所有多声道混音/过场/音效的 `.1` LFE（`_lf`）通道检测 `> 120 Hz` 能量占比，并比对主声道 `L/C/R` 互信息——严禁任何仅存在于 LFE 声道而主声道缺失的独占玩法事件信号；
     - 对画外非诊断配乐（Non-Diegetic Music）的侧/后环绕轨（`_sl, _sr, _bl, _br`），检测突发性干声乐器瞬态（Crest Factor `> 14 dB` 且与前置 `L/R` 低相关的独立干声打击/拨弦，易引发玩家误判身后有敌人偷袭）。
  4. **`HARD_BLOCK` 触发条件**：
     - 勾选 3D `Spatialize` 的点声源资产声道数 `!= 1 (Mono)`；
     - 音频常驻 RAM 超出平台预算红线，或降采样未开启抗混叠滤波器，或 8-bit 资产未施加高斯 Dither；
     - 5.1/7.1 的 LFE（`.1`）声道包含任何核心玩法独占提示音，或画外配乐后环绕声道出现突兀独立干声乐器触发假遇敌转身。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对心理恐怖游戏在特定闹鬼走廊**刻意在后环绕声道投放幻听低语以诱导玩家惊恐回头**（Stevens `[PAGE 121-122]`），经 `01` + `05` 双签并在该序列登记 `DIEGETIC_HORROR_HALLUCINATION` 后允许后环绕独立干声；**3D 点声源强制 Mono 与 LFE 禁放关键玩法信息绝对不可豁免（`NEVER_WAIVABLE`）**。

### `AUD-GATE-05`：反重复组合爆炸 `SoundCue`（`|C| >= 12`、强制无放回随机）与防 `1–35ms` 相干梳状滤波门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-05`｜Richard Stevens & Dave Raybould Ch 1 `[PAGE 43-48]`（错相循环 Phasing Loops vs **`1–35ms` 同源空间重叠梳状滤波 Phasing Artifact**）、Ch 2 `[PAGE 61-103]`（Brian Schmidt 第一公理、Symbolic Earcons 恒定豁免、**`Randomize Without Replacement` 无放回洗牌**、高特征采样降权、垂直分层 $\prod n_i$ / $2^N-1$ 与水平拼接 `4 Heel × 4 Toe = 16` 及枪声 `44kHz 瞬态 + 15kHz 尾音` 异构拼接）、Ch 3 `[PAGE 156-158]`（根治脚步声重复疯病 FRM 十律）。
- **② 触发阶段**：`Pre-Merge`（解析 `SoundCue` 节点图拓扑与关卡空间环境声源布局）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（`SoundCue` AST 组合基数求解器 + 3D 环境声源重叠相干干涉扫描器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **`SoundCue` 有效变体组合基数递归计算**：对所有非豁免类高频交互动作（脚步、近战挥击/受击、常规单发武器、物理碰撞、NPC 战术喊话 Barks，预期单局触发 `>= 10` 次），解析节点图计算离散组合基数 $|C|$：
     - 叶节点单波形 $|C(w)| = 1$；
     - `[Random]` 分支求和 $|C| = \sum_i |C_i|$；
     - `[Concatenator]` 顺序拼接或 `[Mixer]` 正交分层求积 $|C| = \prod_k |C_k|$（含可选空槽子集 $2^N - 1$）；
     - 检验所有多分支 `[Random]` 节点是否强制开启 `randomize_without_replacement == true`，且对谱质心/包络偏离组内均值 `> 2.0 σ` 的高辨识度特征采样已设置降权 `weight <= 0.5 * mean_weight`。
  2. **Symbolic Earcons 恒定性反向保护**：对显式标记为 `cue_role == "SYMBOLIC_RULE_EARCON"` 的抽象规则确认音（吃金币、拾取血包、UI 确认），校验其**未**施加大幅随机 Pitch/音色变异，以免干扰玩家规则心智模型。
  3. **`1–35ms` 同源高频相干干涉扫描**：在关卡空间中遍历所有引用同一高频环境循环波形（`> 2 kHz` 能量占比 `> 15%`，如流水、风扇、电流）的相邻实例对 $(s_a, s_b)$：当两衰减球交集体积非空（$\|\mathbf{p}_a - \mathbf{p}_b\| < R_{\max, a} + R_{\max, b}$）时，检查二者是否微调失谐 $|\text{Pitch}_a - \text{Pitch}_b| \ge 0.03$ 或采用不等长错相循环。
  4. **`HARD_BLOCK` 触发条件**：
     - 任一非豁免高频交互 `SoundCue` 直连单一静态 WAV（$|C| == 1$），或离散组合基数 $|C| < 12$，或任一 `[Random]` 节点未开启 `Without Replacement`（导致连续两次抽中同一采样机枪音），或人类角色语音被错误挂载随机 Pitch 变调沦为花栗鼠音；
     - 符号化规则音（Earcon）被乱加大幅随机变调导致语义混淆；
     - 关卡中检出同源同音高（$|\Delta \text{Pitch}| < 0.03$）高频环境声源空间重叠，在听者移动路径上落入 `1–35 ms` 到达时差窗口产生空心金属梳状滤波伪影。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。除原书已明确豁免的 **恒定精密机械结构音** 与 **Symbolic Earcons** 外，仅复古 8-bit Chiptune 风格化致敬作品经 `01` + `05` 双签可豁免 $|C| \ge 12$，但**防 `1–35ms` 空间重叠梳状滤波伪影永不豁免（`NEVER_WAIVABLE`）**。

### `AUD-GATE-06`：高射速武器（`RPM >= 600`）`Start+Loop+EndFire` 声道封顶（`<= 4`）与 `0.3s > 4 次` 级联物理碰撞聚合门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-06`｜Richard Stevens & Dave Raybould Ch 3 `[PAGE 158-164]`（刚体碰撞速度硬封顶、`Soft/Med/Hard` 三段音色路由、**`0.3s` 窗口 `> 4 次` 单体落石碰撞自动切 `RocksMultiple` 群组聚合**、多 NPC 脚步 `One, Two, Many` 聚合）、Ch 7 `[PAGE 355-367, 389-393]`（`RPM >= 600` 尤其是加特林 1 秒吞 49 声道灾难，强制 **`StartFire + FiringLoop + EndFire/SpatialTail`** 架构；余弹 `<25%` 叠低弹药空腔音；载具 4 段 RPM 交叉淡化且 Pitch 钳制 `[0.9, 1.5]`）。
- **② 触发阶段**：`Pre-Merge`（武器/物理/载具音频系统压测）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（无头持续扣扳机与 30 刚体塌方碰撞声道计数器，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **高射速连发武器压测**：扫描全武器库射速参数 $\text{RPM}$（发火间隔 $\Delta t = 60 / \text{RPM}$）。对所有 $\text{RPM} \ge 600$（$\Delta t \le 100\text{ ms}$）的自动武器与持续能量束武器：
     - 静态核验其音频状态机采用 `StartFireSound（首枪高穿透瞬态） + FiringLoop（无缝压低循环体） + EndFireSound（松扳机瞬间匹配当前室内/室外空间的专属混响长尾）` 三段式架构（且实装弹匣余量 `< 25%` 低弹药金属预警层）；
     - 动态无头按住开火键连射 `5.0 秒` 并高频点射松开，使用 `STAT SOUNDWAVES` 探针采样该把武器在任意时刻占用的最大并发波形实例数 $V_{\text{wpn\_max}}$。
  2. **级联刚体物理碰撞与群组聚合压测**：在无头测试场高空同时释放 `25` 个物理刚体（落石/碎木箱/弹壳）自由塌方撞地，同时注入极端物理异常初速度 `10,000 units/s`：
     - 验证碰撞速度映射器存在 `Threshold Cap` 硬上限封顶（无炸耳过载）且按 `Soft / Med / Hard` 分段触发不同音色；
     - 验证 `0.30s` 滑动时间窗计数器生效：当 $N_{\text{impacts}}(0.30\text{s}) > 4$ 时，立即阻断后续单体碰撞声实例化，无缝切入单一复合群组崩塌音效（总并发声道封顶 `<= 6`）；同理验证同区域并发移动 NPC `> 6` 名时切入 `ManyNPCsMovement` 群组层，载具连续变调钳制在 `[0.90, 1.50]` 的 4 段 RPM 交叉淡化内。
  3. **`HARD_BLOCK` 触发条件**：
     - 任一 `RPM >= 600` 武器采用单发长尾重触发（Re-triggering One-Shots），或实测单枪最大并发占用声道 $V_{\text{wpn\_max}} > 4$；
     - 刚体物理碰撞缺失速度上限封顶，或缺失 `0.3s > 4 次` 群组聚合门控导致 25 刚体塌方瞬间并发碰撞声道 `> 8` 并产生严重相位抵消塑料感；
     - 载具引擎采用单采样跨越 `[0.90, 1.50]` 以外的大幅变调引发玩具化音色失真。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。连发声道泄漏与级联物理声道雪崩会直接挤掉任务语音和玩家主武器发声甚至导致底层音频线程崩溃，属硬性系统工程约束。

### `AUD-GATE-07`：Room Tone 零死寂真空、三维空间声学三态（`Occlusion / Obstruction / Exclusion`）防穿墙与过场听点 `< 1.5 dB` 门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-07`｜Richard Stevens & Dave Raybould Ch 1 `[PAGE 27, 45-50]`（**禁止绝对死寂真空 Room Tone 铁律**、穿墙漏音问题）、Ch 3 `[PAGE 108-146, 174-179]`（五种衰减曲线选型、**`Occlusion`［干湿双闷］/ `Obstruction`［干闷湿清］/ `Exclusion`［干清湿闷］** 物理三态与可开关门动态混响切换、**引擎实时过场切机位声像乱跳灾难与冻结 3D 相机听点协议**）、App B `[PAGE 413-415]`（走廊触发流式换页）；Aaron Marks Ch 9 `[PAGE 334, 344]`（Bobby Prince 维持环境底噪铁律 & 防预烘焙+实时双重混响浑浊）。
- **② 触发阶段**：`Pre-Merge`（关卡声学体积覆盖静态扫描）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（关卡导航网格声压巡航探针 + 隔墙/柱后/门洞三态射线声学探针 + 实时过场机位切点声像跳变探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **导航网格零死寂巡航扫描**：驱动静默听点探针沿全关卡可到达 `NavMesh` 按 `2.0m` 网格步进采样环境底噪均方根电平 $L_{\text{ambient\_rms}}(\mathbf{x})$：在非显式登记的真空/惊吓留白区外，任何可达点不得跌入全数字静音（`<-80 dBFS`）。
  2. **空间声学传播三态验证**：对所有跨房间/跨掩体的 3D 声源对 $(S, L)$ 测试干声（Dry）与环境混响湿声（Wet）能量及高频滚降（LPF Cutoff $f_c$）：
     - **闭合实墙背面（`Occlusion`）**：必须激活干湿双衰减（$\Delta L_{\text{dry}} \le -12\text{ dB},\ \Delta L_{\text{wet}} \le -12\text{ dB},\ f_{c,\text{LPF}} \le 1200\text{ Hz}$），严禁裸球形衰减半径无阻尼穿墙漏音！且开关门动作必须同步切换 `[ReverbVolumeToggleable]` 与 AI 听觉侦测门控；
     - **同大厅粗柱/掩体遮挡视线（`Obstruction`）**：直达干声施加 LPF（$f_{c,\text{dry}} \le 2200\text{ Hz}$），大厅反射湿声保持通透不闷；
     - **两室敞开门洞直线直视（`Exclusion`）**：直达干声无 LPF 清晰直达，原室反射湿声被门框两侧拦截衰减。
  3. **实时过场（In-Engine Cutscene）切镜头声像连续性测量**：在所有包含多机位正反打切换（Director Track Cuts）的引擎内实时过场中，测量每个镜头切点 $t_{\text{cut}}$ 前后 `±50ms` 内环境床与正在说话角色在 `L/R` 声道上的相对电平跳变 $\Delta L_{\text{pan\_jump}} = \max_{ch \in \{L,R\}} |L_{ch}(t_{\text{cut}}^+) - L_{ch}(t_{\text{cut}}^-)|$。
  4. **`HARD_BLOCK` 触发条件**：
     - 关卡可达区域检出未登记的零信号死寂真空区（$L_{\text{ambient\_rms}} < -80\text{ dBFS}$），或源文件已烘焙重混响又在引擎洞穴叠加实时混响造成双重浑浊；
     - 闭合墙体背面无 Occlusion 衰减与 LPF 导致裸球穿墙漏音，或关门后声音变闷但门外潜行 AI 仍按未关门距离报警（视听与玩法规则脱节）；
     - 引擎内实时过场未冻结常规 3D 相机听点切入专属过场混音态，导致正反打切镜头瞬间环境或对白声像翻转跳变 $\Delta L_{\text{pan\_jump}} \ge 1.5\text{ dB}$。
- **⑤ 刻意摩擦双签豁免规则**：`DUAL_SIGN_BOUNDED_WAIVER`。仅针对太空硬科幻外舱真空区或恐怖游戏惊吓前 `1–3s` 蓄意抽空底噪（Marks `[PAGE 81, 464]`），经 `01` + `05` 在 `visual_and_audio_spotting.schema.json` 显式标记 `INTENTIONAL_DEAD_AIR_ZONE` 后可豁免该区域的底噪下限；**防穿墙漏音与过场切镜防声像乱跳 `< 1.5 dB` 绝对不可豁免（`NEVER_WAIVABLE`）**。

### `AUD-GATE-08`：六级并发声道裁剪（高优丢音 `== 0`）与 `500–4,000 Hz` 人声频带陷波闪避门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-08`｜Richard Stevens & Dave Raybould Ch 6 `[PAGE 292, 314-337]` & App B `[PAGE 409-411]`（鸡尾酒会效应失效、**六级声道裁剪树：`1.Mission_Dialogue` & `2.Player_Weapons` 强制 `AlwaysPlay` 零丢音**、动作气泡 Action Bubbles、宽带音量闪避 + **激战电台 `500–4,000 Hz` 参量 EQ 频谱凹槽闪避 Spectral-Notch Ducking** + 爆破前 `80ms` Pre-Duck）；Aaron Marks Ch 2 `[PAGE 56]` & Ch 12 `[PAGE 429-434]`（减法频谱雕刻与激战语音字字可懂门禁）；Celia Hodent Ch 11 `[PAGE 148-149]`（《Robo Recall》重要度分级音频闪避）。
- **② 触发阶段**：`Pre-Merge`（总线树配置校验）、`S2 Alpha`、`S3 Beta`、`S4-S5 RC`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（极限混战压力仿真 `STAT AUDIO` 丢音计数器 + `500–4kHz` 人声频带实时信噪比探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **极限混战六级裁剪压测**：静态核验混音总线严格实施六级裁剪优先级：`1. Mission_Dialogue (AlwaysPlay) > 2. Player_Weapons (AlwaysPlay) > 3. NPC_Threat_Weapons > 4. Explosions_Heavy > 5. NPC_Chatter_Barks > 6. Ambience_Foley`（且近距 `900 units` 内敌人 `> 2` 名时自动静音低优环境层释放声道与动态余量）。随后在无头极限混战压测场（同时触发 `12` 名敌兵开火 + `4` 颗连环爆炸 + 满编物理碎片 + 玩家持续开火 + 关键任务语音播报）运行 60 秒，读取 `Wave_Instances_Dropped(Class_1)` 与 `Wave_Instances_Dropped(Class_2)`。
  2. **`500–4,000 Hz` 人声频带信噪比（SNR）与频谱陷波闪避测量**：在关键任务语音（`Mission_Dialogue` / 战术指令）播报窗口内，分别采集人声总线与其余全部并发背景总线（`SFX + Music + Ambience`）经 `500 Hz – 4,000 Hz` 带通滤波后的短时积分功率 $P_{\text{VO}, [0.5\text{k}, 4\text{k}]}$ 与 $P_{\text{BG}, [0.5\text{k}, 4\text{k}]}$：
     - 非战斗叙事期：验证宽带音量闪避（`BG Gain * 0.20`）生效；
     - 激烈交火期：验证参量 EQ 频谱凹槽闪避（在 `SFX/Music` 总线 `500–4,000 Hz` 自动挖出 `-9 dB ~ -14 dB` 凹槽而保留爆炸低频轰鸣气势）生效，计算人声核心频带实时信噪比：
       $$\text{SNR}_{500\text{–}4\text{k}} = 10 \log_{10}\!\left(\frac{P_{\text{VO}, [0.5\text{k}, 4\text{k}]}}{P_{\text{BG}, [0.5\text{k}, 4\text{k}]}}\right)$$
  3. **`HARD_BLOCK` 触发条件**：
     - 极限混战压测下，`Mission_Dialogue` 或 `Player_Weapons` 被挤掉的声波实例数 `Wave_Instances_Dropped > 0`；
     - 关键任务语音播报期间未触发宽带闪避或 `500–4,000 Hz` 频谱陷波闪避，导致实测人声核心频带信噪比 $\text{SNR}_{500\text{–}4\text{k}} < +6.0\text{ dB}$（语音被爆炸与电吉他糊没不可懂）。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`**（针对玩家主武器与关键任务指令零丢音）；唯有某句纯氛围背景广播刻意设计为“在战火轰鸣中断续听不清以烘托混乱感”（此时必须降级归入 `Class 5: NPC_Chatter_Barks` 且不承载任何通关必需信息），才不适用 `Class 1` 信噪比阈值。

### `AUD-GATE-09`：四层 LIFO 混音快照栈恢复完整性与 `Music as Input` 双向小节线同步引爆门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-09`｜Richard Stevens & Dave Raybould Ch 4 Room 413 `[PAGE 256-261]`（**双向交互音乐 `Music as an Input`**：挂起 Boss 致死爆炸直至抵达下一小节线 Measure 同一毫秒同步引爆并奏响胜利重音）、Ch 6 `[PAGE 337-351]`（主观听觉状态：狙击屏息父子乘数抵消 `0.5 × 2.0 = 1.0`、Listen Mode 游离排他总线、以及**四层混音器架构 LIFO 状态栈回退——严禁狂暴态踩雷触发弹震耳鸣结束后误退回 Default！**）；D0 `CM-02` 耦合定律。
- **② 触发阶段**：`Pre-Merge`（混音快照栈状态机单元测试 + 决战节拍同步探针）、`S2 Alpha`、`S3 Beta`。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（嵌套快照栈压入/弹出不变量验证器 + `Music-as-Input` 帧级时间戳对齐探针，`08_qa_telemetry_gatekeeper`）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **四层 LIFO 快照栈嵌套恢复压力测试**：对四层混音状态机（`Layer 1: Primary Snapshot Mutex`、`Layer 2: Priority Gate`、`Layer 3: LIFO Snapshot Stack`、`Layer 4: Concurrent Multiplicative Modifiers`）注入全部二阶/三阶嵌套中断序列：
     - 测试用例 A（高优打断恢复）：进入 `Fury_Berserk (Prio=60)` -> 中途触发 `Shell_Shock_Daze (Prio=90, Duration=3.0s)` -> `3.0s` 到期弹出后，校验当前活跃快照精确恢复为 `Fury_Berserk`（而非错误归零至 `Default_Gameplay (Prio=0)`！）；
     - 测试用例 B（低优反转拦截）：处于 `Cutscene_Override (Prio=100)` 或 `Shell_Shock (Prio=90)` 期间，触发 `Low_Health (Prio=50)`，校验低优快照仅压入待命栈底而不覆盖当前高优听感；
     - 测试用例 C（父子乘数守恒与并发修饰器正交性）：激活 `Sniper_Focus` 时校验 `Parent_SFX(0.5) * Child_PlayerWeapon(2.0) == 1.00 ± 0.001`，且第 4 层乘法修饰器（如开火压低自身衣物摩擦 `×0.4`）在主快照切换后不丢失、不累乘溢出。
  2. **`Music as Input` 双向决战量化测试**：在所有绑定了 `CM-02` 音乐同步高潮的 Boss 终结一击 / 破门慢动作节点，随机在音乐小节内 `0.15 / 0.42 / 0.78` 相位帧注入致死伤害，测量视觉高潮爆炸首帧 $t_{\text{vfx\_climax}}$、胜利交响曲强正拍起音 $t_{\text{music\_downbeat}}$ 与实时音乐时钟下一小节线/强拍点 $t_{\text{grid}}$ 之间的同步误差 $|\Delta t_{\text{climax}}|$（注：挂起等待窗口上限不得超过 `1 个小节 <= 2.2s`，超时或过渡期间须播放受击失衡蓄力前摇填充，绝不僵死画面）。
  3. **`HARD_BLOCK` 触发条件**：
     - 任意嵌套快照中断退出后未能按 LIFO 优先级栈精确恢复原先仍处于有效期内的下层活跃快照（误退回 `Default`），或低优快照非法覆盖高优快照，或父子抵消增益偏离预期；
     - 声明为 `CM-02` 双向交互高潮的决战节点直接无量化硬切腰斩旧配乐，或视觉爆炸与胜利音乐强正拍偏离小节线/拍线网格 $|\Delta t_{\text{climax}}| > 16.7\text{ ms}$（`> 1 frame @60fps`）。
- **⑤ 刻意摩擦双签豁免规则**：**四层 LIFO 混音快照栈状态完整性属于 `NEVER_WAIVABLE`（绝对不可豁免）**；若某场写实硬核战斗刻意追求“无配乐冷峻猝死真实感”（此时配乐处于静音留白态，无需触发胜利交响曲），在 `visual_and_audio_spotting.schema.json` 中不挂载 `CM-02` 标签即可。

### `AUD-GATE-10`：三类极端玩家 AI Bot（`Creeper 15m / Blazer 3m / Completist + 300x 读档`）拍点零漂移（`< 5ms`）及跨批次 LUFS / Mono 下混 / 微型喇叭终验门禁
- **① 门禁 ID 与溯源书目页码**：`AUD-GATE-10`｜Richard Stevens & Dave Raybould Ch 4 `[PAGE 188, 199-227, 232-246]`（**Creeper 15m 潜行［触发 Marty O'Donnell `Bored` 淡出］/ Blazer 3m 速通 / Completist 全搜刮 + 300 次存档点重死重开** 压测；每 16 拍时钟重锚定防漂移；垂直干轨与区域怪物主导动机静音同步起播锁相）；Aaron Marks Ch 3 `[PAGE 101]`、Ch 7 `[PAGE 248]`、Ch 12 `[PAGE 441-448]`、Ch 14 `[PAGE 482-483]` & Ch 15 `[PAGE 544]`（跨里程碑同类别感知响度校准、5.1/Stereo 下混 Mono 零反相抵消、微型塑料喇叭 `300Hz–5kHz` 窄带滤波不丢反馈不破音、蓝牙手柄喇叭延迟回退保护）。
- **② 触发阶段**：`S2 Alpha`、`S3 Beta`、`S4-S5 RC`（全量回归烤机必跑）。
- **③ 执行主体**：`[DETERMINISTIC-PROBE]`（三极端行为 AI Bot 音乐时钟探针 + ITU-R BS.1770 LUFS 离散度/Mono 下混相位抵消/窄带扬声器仿真器，`08_qa_telemetry_gatekeeper`）+ `[BLIND-CRITIC]`（`05_audiovisual_director` 全资产顺序+乱序盲听复核）。
- **④ 精确数学/物理/信号测量算法与 `HARD_BLOCK` 阈值**：
  1. **三极端玩家 AI Bot + 300x 读档自适应音乐压测**：
     - **`Bot_Creeper`（在同一潜行区慢速徘徊 `15 分钟`）**：验证潜行驻留超阈值（如 `180s`）后在下一小节线平滑触发 `Bored_Switch` 淡出留白，且持续 15 分钟循环内每 16 拍时钟重同步生效，逻辑拍点与实际音频波形拍点累积漂移 $|\Delta t_{\text{drift}}| < 5.0\text{ ms}$；
     - **`Bot_Blazer`（`3 分钟`内极速冲刺跨越潜行->遇敌->Boss->过场全状态转换边界）**：验证每一次水平切歌与 Stinger 刺点均严格贴合 `At Beat / At Measure / At Beat Aligned` 量化网格（量化对齐误差 `< 5.0 ms`），无乐句腰斩撞调，且同一区域多怪物垂直干轨/主导动机（Leitmotifs）在加载时已全局静音锁相起播（零拍点错乱）；
     - **`Bot_Completist_300x_Reload`（全收集 + 在同一高危存档点连续死亡读档重开 `300 次`）**：验证 300 次状态重置后活跃音乐流与混音器句柄零泄漏（`Active_Music_Streams` 不递增，无两首 BGM 叠播叠响 Bug！）。
  2. **跨批次同类别感知响度（LUFS）离散度扫描**：按功能类别（如全部常规角色对白、全部同级脚步 Foley、全部 UI 确认音）分组测量 ITU-R BS.1770 积分/短时感知响度（或 A-weighted RMS），计算同类别内跨批次资产的标准差 $\sigma_{\text{LUFS}}$，并校验 `Footsteps` 平均感知响度低于 `Player_Gunshots` 至少 `12 LU`（彻底杜绝“程序员把脚步声调得像枪声一样响”事故，Marks `[PAGE 448]`）。
  3. **Mono 下混相位抵消与微型扬声器窄带仿真**：
     - 将 5.1 及 Stereo 总线输出按标准系数下混为单声道 $y_{\text{mono}}(t) = \frac{1}{\sqrt{2}}(L(t) + R(t))$，计算下混前后的分频段能量损失 $\Delta L_{\text{folddown}}$（拦截同源相干左右声道反相抵消漏音）；
     - 将主混音通过 `300 Hz – 5,000 Hz` 带通滤波器 + 小喇叭非线性饱和模型仿真掌机/便携屏/廉价塑料音箱：验证核心玩法反馈音（低弹药、受击、UI、护盾破裂）在切除 `<300 Hz` 超低频后在中高频段依然留有清晰泛音瞬态而不消失、不破音；手柄蓝牙喇叭通道确认未绑定高精度 `<50ms` 音画同步动作且具备主混音回退路由。
  4. **`HARD_BLOCK` 触发条件**：
     - `Creeper / Blazer / Completist + 300x 读档` 压测检出任何一次音乐切点/刺点偏离拍点网格 `>= 5.0 ms`、时钟累积漂移 `>= 5.0 ms`、15 分钟潜行无 `Bored` 喘息淡出、多主导动机拍点错位，或 300 次重开出现双 BGM 叠播/音频内存泄漏；
     - 同功能类别跨批次资产感知响度标准差 $\sigma_{\text{LUFS}} > 1.8\text{ LU}$（语音忽大忽小），或脚步声等次要 Foley 响度倒挂逼近主武器；
     - Stereo/5.1 下混至 Mono 时任一核心音效/环境轨出现反相抵消能量暴跌 $\Delta L_{\text{folddown}} > 3.5\text{ dB}$；
     - 经 `300 Hz – 5 kHz` 微型喇叭窄带滤波后关键玩法提示音信噪比跌破可辨识阈值或发生削波破音，或蓝牙手柄扬声器缺失主混音回退路由。
- **⑤ 刻意摩擦双签豁免规则**：**`NEVER_WAIVABLE`（绝对不可豁免）**。自适应音乐时钟零漂移、300 次读档零句柄泄漏、跨批次响度一致性与全终端下混兼容性是黄金母盘（Gold Master）出货的终极音频品质守门员。

---

## 附：42 道多模态门禁阶段×主体×豁免速查总表（Master Gate Index）

| 门禁编号 | 所属域 | 核心检验靶点与 `HARD_BLOCK` 关键阈值摘要 | 首次强制阻断阶段 | 主执行体 | 豁免等级 |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **`SYS-GATE-01`** | 系统与平衡 | 级联确定性 $P = \prod c_i < 0.50$ 强制锁入 `Liquid Backlog`，禁提前铺量产美术 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`SYS-GATE-02`** | 系统与平衡 | 动词有效耦合率 `>= 25%`，零 `NULL/No-Op`，必配 `"ting"` 负反馈与防软锁零消耗辅动作 | `Pre-Merge` | 确定性探针 + Critic | 受限双签（负反馈不豁免） |
| **`SYS-GATE-03`** | 系统与平衡 | 起承转合新致命机制首秀 `teach_by_death_risk == 0`；中后期禁单规则敌群聚团坍缩 | `Pre-Merge` | 确定性探针 | 受限双签（叠层不豁免） |
| **`SYS-GATE-04`** | 系统与平衡 | 机制交互度 `>= 3`，同阶数值跨度 `<= 2` 数量级，内容限制税 $\tau_{\text{tax}} \le 1.5$ | `Pre-Merge` | 确定性探针 + Critic | 受限双签 |
| **`SYS-GATE-05`** | 系统与平衡 | 禁唯一纯策略纳什均衡，强制 RPS/Matching Pennies + `>=3` 模糊边缘；回路增益 `< 1.0` | `Pre-Merge` | 确定性探针 | 受限双签（奇点不豁免） |
| **`SYS-GATE-06`** | 系统与平衡 | `UU` 无套利 + `MBT` 锚点 + `Tier 5` 100% 自动派生 + 身份旋钮极化锁 + `S4` 单变量锁 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`SYS-GATE-07`** | 系统与平衡 | `Stun <= 1000ms`，`Flow Gap <= 2000ms`，通过 GameFAQs 透明测试，禁显性橡皮筋 DDA | `S2 Alpha` | 探针 + Critic + GUR | 受限双签（禁Stun不豁免） |
| **`SYS-GATE-08`** | 系统与平衡 | 剔除零回流 `Dead-End Rewards` 与 `BioShock` 式 `A/B` 假道德弹窗；熟练直推零强迫刷肝 | `S2 Alpha` | 确定性探针 + Critic | 受限双签（氪金墙不豁免） |
| **`UX-GATE-01`** | 认知与伦理 | 编码前 6 态枚举 + Hartson 四维可供性 + 冷却/缺蓝负反馈；清零假门与 `3D Bad Jumps` | `Pre-Merge` | 确定性探针 + Critic | 受限双签（负反馈不豁免） |
| **`UX-GATE-02`** | 认知与伦理 | 工作记忆组块常态 `<= 3`、高压战斗 `<= 2`；关键教学框严禁定时自动消失；加载屏 `<= 3` 条 | `Pre-Merge` | 确定性探针 | 受限双签（FTUE不豁免） |
| **`UX-GATE-03`** | 认知与伦理 | 严禁 NPC 语音期间并发弹出语义不一致（$\text{Sim} < 0.80$）的系统教学文本 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`UX-GATE-04`** | 认知与伦理 | 全局字体/字色 `<= 3`，禁大段全大写，3D 叠字配暗底，禁非致命占正红，禁残血中央涂红致盲 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`UX-GATE-05`** | 认知与伦理 | 双步随机单页脱离语境图标真人盲测：反向误导率 `< 20%`，核心清晰度 `>= 75%` | `S2 Alpha` | 真人 GUR | 受限双签 |
| **`UX-GATE-06`** | 认知与伦理 | 色盲形状双通道；100% 改键+重置；字幕默认开；公共语聊默认关 + 反毒性 3E 无堵门/抢怪 | `Pre-Merge` | 确定性探针 + GUR | `NEVER_WAIVABLE` |
| **`UX-GATE-07`** | 认知与伦理 | 高损销毁长按确认、退出未保存分钟预警、商店原价撤销/洗点、自我中心小地图、跨日回流 HUD | `S2 Alpha` | 确定性探针 | 受限双签 |
| **`UX-GATE-08`** | 认知与伦理 | 10 列 Onboarding：先做 `Act 2A` 后做 `Act 1`、先锁后钥、零死亡做中学、禁相邻双 `Difficult` | `Pre-Merge` | 确定性探针 + GUR | `NEVER_WAIVABLE` |
| **`UX-GATE-09`** | 认知与伦理 | 善意伦理一票否决：**八大暗黑模式 + Kompu Gacha + 真钱价格 A/B 100% 清零**；`<25岁`休息激励 | `Pre-Merge` | 探针 + Critic + 人类主权 | `NEVER_WAIVABLE` |
| **`UX-GATE-10`** | 认知与伦理 | VR `>= 90 FPS` + 静止参考系 + 零 `>10s` 举臂 + `45m` 恢复；AI 零越狱 & **严禁 AI 替真人盲测** | `Pre-Merge` | 确定性探针 + GUR | `NEVER_WAIVABLE` |
| **`FEEL-GATE-01`** | 3Cs与手感 | MHP `240ms` 闭环；输入至首帧运动因果延迟目标 `<= 50ms (3f)`、硬红线 `<= 100ms (6f)` | `Pre-Merge` | 确定性探针 | 受限双签（首帧声光不豁免） |
| **`FEEL-GATE-02`** | 3Cs与手感 | 非牛顿 ADSR：首帧脉冲、防 `>1.01x` 连点/斜滑超速、早松键截断、`2–3.5x` 下落重力、郊狼/缓冲 | `Pre-Merge` | 确定性探针 + GUR | 受限双签（防超速不豁免） |
| **`FEEL-GATE-03`** | 3Cs与手感 | 侧面胶囊摩擦 `== 0`、顶角 `<=30%` 自动滑移、支撑脚滑步 `<=1.5cm/f`、`gym_metrics.lock` 只读 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`FEEL-GATE-04`** | 3Cs与手感 | 主角 `0–4f` 前摇 -> `1f` 纯接触帧 -> 仅命中 `2–5f` 顿帧与交替衰减震颤 -> `<70%` 取消；敌 `24–48f` 前摇 | `Pre-Merge` | 确定性探针 | 受限双签（挥空零顿帧不豁免） |
| **`FEEL-GATE-05`** | 3Cs与手感 | 相机绑平滑碰撞根禁绑骨骼；纯 Roll 轴震屏保准星射线偏移 `<= 0.05°`；禁夺镜头；过场后存档 | `Pre-Merge` | 确定性探针 | 受限双签（禁绑骨骼不豁免） |
| **`FEEL-GATE-06`** | 3Cs与手感 | PvE 玩家 `Hitbox >= 1.0` / `Hurtbox < 0.90` 不对称宽容；三盒分离；清零圆顶食人花剪影欺诈 | `Pre-Merge` | 确定性探针 | 受限双签（PvP切1:1对称） |
| **`FEEL-GATE-07`** | 3Cs与手感 | Gilland 非对称特效：`Big/Med/Small`、子发射 `<=10%`、负空间破洞、白闪 `<=3f`、遮挡 `<=6f (100ms)` | `Pre-Merge` | 确定性探针 | 受限双签（白闪`<=3f`不豁免） |
| **`FEEL-GATE-08`** | 3Cs与手感 | 零 `temp*` 临时命名、零引擎默认天空盒/蓝底、Stubs 非中心轴心误差 `<=5%`、RC 100% 剥离 Debug | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`VIS-GATE-01`** | 视觉结构 | 锁定 `21–23` 视觉常数，仅 `2–4` 动态主轴与冲突强度秩相关 $\rho \ge 0.85$，禁早熟透支高潮极值 | `S1 Slice` | 确定性探针 + Critic | 受限双签（冷漠反差对位） |
| **`VIS-GATE-02`** | 视觉结构 | 五大空间线索纯净：Flat 零灭点、Limited `2–3` 层正平面、Ambiguous 禁真人参照、Open 零静止线 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`VIS-GATE-03`** | 视觉结构 | 数字眯眼跨边明度差 `>=0.18`；明度亲和跨度 `<=33.3%`；静态最亮落点归属主体禁背景杂物抢焦 | `S1 Slice` | 确定性探针 | 受限双签（`Non-Coincidence`） |
| **`VIS-GATE-04`** | 视觉结构 | 8 基础色相三维 `Color Script`；违禁色像素 `<0.5%`；遵从明度—饱和度互斥律，禁满饱和亮黄置背景 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`VIS-GATE-05`** | 视觉结构 | `<1.2s` 高速快切锁死 `3×3` 同象限焦点连续统；画中画分屏单焦点排他；纯黑剪影混淆度 `<=0.85` | `S2 Alpha` | 确定性探针 | 受限双签（慢镜疏离跳切） |
| **`VIS-GATE-06`** | 视觉结构 | 真实运动节奏必含双框出入或掠过 `>=2` 参照物；每个 `Directorial Beat` 至少翻转 `1` 项视觉组件 | `S2 Alpha` | 确定性探针 + Critic | 受限双签（荒凉留白段） |
| **`AUD-GATE-01`** | 互动音频 | 零空格精确命名、资产表逐行求和零漏行（含 `+15% Kicker`）、主盘+外置+远端 `3/3` SHA-256 备份 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-02`** | 互动音频 | 早期原型必配音；禁商业临轨防 `Temp Love`（仅准口播词/TTS 桩）；唯一签收人；视觉锁后错峰终混 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-03`** | 互动音频 | 单文件四步母带：首尾静音 `<=5ms`、`|DC|<=0.001`、真峰值 `<=-0.01dBFS`、循环配 `First-Play+Loop` | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-04`** | 互动音频 | 3D 点声源强制 `Mono`；抗混叠降采样 + 8-bit 高斯 Dither；LFE `.1` 禁放独占玩法音；后环绕禁突兀干声 | `Pre-Merge` | 确定性探针 | 受限双签（LFE/Mono不豁免） |
| **`AUD-GATE-05`** | 互动音频 | 高频动作 `SoundCue` 组合基数 `|C| >= 12`、强制 `Without Replacement`、特征音降权、防 `1–35ms` 干涉 | `Pre-Merge` | 确定性探针 | 受限双签（防干涉不豁免） |
| **`AUD-GATE-06`** | 互动音频 | `RPM >= 600` 强制 `Start+Loop+EndFire` 单枪声道 `<= 4`；刚体碰撞速度封顶 + `0.3s > 4 次` 群组聚合 | `Pre-Merge` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-07`** | 互动音频 | 可达区 Room Tone 零死寂真空；`Occlusion/Obstruction/Exclusion` 防穿墙漏音；实时过场切镜跳变 `<1.5dB` | `S2 Alpha` | 确定性探针 | 受限双签（穿墙/切镜不豁免） |
| **`AUD-GATE-08`** | 互动音频 | 六级声道裁剪（关键语音与主武器丢音 `== 0`）；激战 `500–4,000 Hz` 频谱陷波闪避保人声 SNR `>= +6dB` | `S2 Alpha` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-09`** | 互动音频 | 四层 LIFO 混音快照栈嵌套中断精确恢复原活跃态；`Music as Input` 高潮挂起对齐小节线误差 `<=1f` | `S2 Alpha` | 确定性探针 | `NEVER_WAIVABLE` |
| **`AUD-GATE-10`** | 互动音频 | `Creeper 15m / Blazer 3m / Completist + 300x 读档` 拍点误差 `<5ms` 零泄漏；LUFS/Mono下混/小喇叭兼容 | `S3 Beta` | 确定性探针 + Critic | `NEVER_WAIVABLE` |

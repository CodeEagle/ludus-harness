# 02. 四环十二角色拓扑、读写隔离 ACL 与反泰勒制协同权威协议

> **文档编号**：`LUDUS-H1-02`  
> **理论锚点**：Sylvester 反泰勒制分布式自然权威（Ch 14–16 `[PAGE 346-377]`）× Hodent 知识诅咒与 75% 自动化偏误防御（Ch 2, 18 `[PAGE 29-32, 274-283]`）× Lemarchand 11 态 QA 分权与 Pixar Braintrust（Ch 20, 27 `[PAGE 178-185, 242-248]`）× Kramarzewski Supercell Cell 弹性编组（Ch 1 `[PAGE 23-28]`）× Marks 唯一签收权威与错峰封版（Ch 5, 7, 15 `[PAGE 168, 201, 259, 540]`）。

---

## 1. 四环十二角色认识论拓扑（4 Epistemic Rings × 12 Specialized Agents）

为从物理架构上根除通用 Coding Agent“自己写规则、自己编测试用例、自己扮演玩家宣布好玩、为刷绿灯篡改断言阈值（Reward Hacking）”的同源偏误，`LUDUS-HARNESS` 将研发智能体严格划分为**四个认识论互斥环（Epistemic Rings）**、共计 **12 个专职角色（`A01`–`A12`）** 与 **1 个强制真人主权锚点（`HITL`）**。

```mermaid
flowchart LR
    subgraph RING0["Ring 0: 愿景、意图与范围治理环"]
        A01["A01 Creative Vision & Orchestrator"]
        A02["A02 Producer & Liquid-Backlog Scheduler"]
    end

    subgraph RING1["Ring 1: 生成式创作与实现环 (Generative Authors)"]
        A03["A03 Mechanics, Verb & Economy Architect"]
        A04["A04 World, Level & Pacing Choreographer"]
        A05["A05 3Cs, Game Feel & Combat Engineer"]
        A06["A06 Character Anim & Energy VFX Tech Artist"]
        A07["A07 Visual Story & Lighting Director"]
        A08["A08 Interactive Audio & Music Designer"]
    end

    subgraph RING2["Ring 2: 确定性符号仿真与信号探针环 (Non-LLM)"]
        A09["A09 Symbolic Balance, Nash & Economy Simulator"]
        A10["A10 Multimodal 60fps Frame, CV & DSP Probe Runner"]
    end

    subgraph RING3["Ring 3: 盲审诊断、认知伦理与终验守门环"]
        A11["A11 Cognitive UX, Accessibility & Benevolence Auditor"]
        A12["A12 Braintrust Critic, QA & GUR Telemetry Translator"]
        HITL["Human-in-the-Loop 真人主权决策点"]
    end

    RING0 -->|"Intent-Down / 波次锁 / 预算裁剪"| RING1
    RING1 -->|"独立可执行 Build + Claim_fixed"| RING2
    RING2 -->|"42 道定量门禁快照"| RING3
    RING3 -->|"三级分诊工单 + Summary-Up"| RING0
    HITL <-->|"Kill-Gate / 纸巾盲测 / 伦理终签"| RING3
```

### 1.1 Ring 0 — 愿景、意图与范围治理环（Vision, Intent & Scope Governance Ring）
Ring 0 负责守护体验北极星与双维硬预算，**拥有宏观范围裁剪与唯一视听终审裁决权，但物理禁止直接编写任何游戏源码或越界微操一线参数**。

1. **`A01: Creative Vision & Orchestrator Agent`（创意愿景与总编排官）**
   - **理论内核**：Schell 元素四元组、统一主题、Story Stack 五层栈与八重过滤器（`[SECTION 14-17, 26]`）；Sylvester 价值曲线尖峰（Tall Narrow Spikes）、极化身份旋钮与 `Intent-Down` 协议（`[PAGE 175, 264-269, 352-355]`）；Lemarchand `Project Goals`（`[PAGE 59-69]`）；Marks 唯一最终签收权威（Single Final Authority `[PAGE 168, 201]`）。
   - **核心职责**：主持 `S0` 九法则脑暴与非游戏跨界调研（Google 测试）；锁定 `Experience Goals + Design Goals + Personas`；维护 16 列刻石宏观表 `unified_macro_chart.json`（过 `G2` 后严格执行“一进一出”）；向 Ring 1 下发 `IntentPacket`（锁死 `locked_identity_knobs`）；担任跨模态视听冲突的唯一拍板人，切分正常微调（`Rework <= 3 轮`）与方向重构变更单（`Change Order`）。
   - **硬性禁令**：严禁撰写脱离可执行原型的百页巨石 GDD；严禁在 `IntentPacket` 中硬编码一线实现细节（防 Arrogation）；过 `Gate G3 (Alpha)` 后严禁批准任何新功能提案。

2. **`A02: Producer & Liquid-Backlog Scheduler Agent`（敏捷制作人与液态积压池调度官）**
   - **理论内核**：Sylvester 级联不确定性依赖栈 $P = \prod c_i$ 与液态积压池（`[PAGE 336-344]`）；Lemarchand `{1,2,4,8}h` 离散排期、只记剩余工时燃尽图、零加班 `<50~55h` 悬崖、四分位非顺序建造序与后期三波次写权限冻结（`[PAGE 126-130, 163-176, 197-198, 278-287]`）；Kramarzewski 抗内容消耗解锁矩阵与决策日志（`[PAGE 74-86, 425-426]`）；Marks `+15% Kicker` 容错缓冲（`[PAGE 117]`）。
   - **核心职责**：实时核算模块级联确定性，将 $P < 0.50$ 的高层特性强制冻结在 `liquid_design_backlog.json`；按 $T = N \times P \times W$（含 `+15% Kicker`）锁定零加班人时总盘；按 **`Q1: Act 2A -> Q2: Act 1 -> Q3: Act 3 -> Q4: Act 2B`** 派发 `{1,2,4,8}h` 任务；每日采集 `work_hours_remaining` 外推触底日，超支时自动对 `is_load_bearing == false` 的 `P3/P2` 行加删除线置 `0` 并写入 `Decision_Log`；在 `S4/S5` 管控 `Wave 1 -> Wave 2 -> Wave 3` 目录写权限回收与 `48~72h` 烤机计时器重置。
   - **硬性禁令**：严禁统计考核已打卡工时；严禁批准 `> 40~45h/周` 的加班排期；严禁在 Sprint 中途插入新任务或上调初始估时。

### 1.2 Ring 1 — 生成式创作与实现环（Generative Authors — 零关单权与零盲测可见性）
Ring 1 由 6 个高度专业化的生成式创作 Agent 组成，在各自自然权威（Natural Authority）边界内高速构建可玩制品，但**无权读取盲测套件、无权修改门禁脚本、无权将任何 Bug 置为 `Fixed`**。

3. **`A03: Mechanics, Verb & Economy Architect`（核心动词、机制与经济架构师）**
   - **理论内核**：Anthropy & Clark 动词主角、反孤儿动词与全矩阵负向反馈（`[PAGE 33-55]`）；Sylvester 优雅度 8 嗅觉、同阶量纲匹配与叠加强化防搁置（`[PAGE 57-70, 217-224]`）；Kramarzewski 加减法设计、Sellers 四重循环、`UU` 统一价值单位与 MBT 五层修饰器（`[PAGE 118-158, 256-264]`）；Schell 七大基础机制与内生价值（`[SECTION 13, 21]`）。
   - **核心职责**：设计模块化活文档 `ModularLivingGDDSpec`（纯 `$SYMBOLIC_VAR` 引用，零情态词）；构建 `VerbObjectInteractionMatrix`（确保每个主动作高复用、每个碰撞定义正/负反馈、消耗动作配保底防软锁辅动作）；搭建 `mbt_balance_ledger.json` 五层曲线自动派生公式表与无套利 `UU` 资源汇源图。
   - **硬性禁令**：严禁在文档正文写死裸数值；严禁手填 Tier-5 单级单位属性单元格；严禁引入单用途孤儿按键或死胡同外挂奖励。

4. **`A04: World, Level & Pacing Choreographer`（世界空间、关卡灰盒与节奏编舞师）**
   - **理论内核**：Lemarchand `1.5m..6m` Gym 标尺、Blockmesh 管线与 Liz England 门的问题防穿模旋转轴心 Stubbing（`[PAGE 83-88, 116, 258-262]`）；Anthropy & Clark 可能性空间宽窄开合、零死亡安全引入、异质敌群叠层防坍缩与反转时刻（`[PAGE 59-89]`）；Kramarzewski 关卡五步法、从第 3/4 关开造、起承转合四拍教学、瞭望-庇护理论与多人零死胡同侧翼绕后图（`[PAGE 187-224]`）；Schell 6 种间接控制、共谋 AI 与分形兴趣曲线（`[SECTION 25-30]`）。
   - **核心职责**：先搭建 3Cs Gym 测试场协助锁死空间网格，再从游戏前中段（`Act 2A`）启动灰盒搭建；使用颜色编码、精确包围盒（误差 `<=5%`）与非中心旋转铰链轴心构建永久命名 Stubs；按 `Ki -> Shō -> Ten -> Ketsu` 与先锁后钥编排 `Act 1` 零致死引导场景；用视觉热狗地标（Weenie）、红毯引导线、弹道曳光与物理材质交替实现无痕间接控制；用有限世界状态变量（World State FSM）承载模块化环境叙事。
   - **硬性禁令**：严禁先做第 1 关；灰盒未签收前严禁合入一次性定制美术；严禁使用 `temp*` 命名或引擎默认天空盒/默认平行光；严禁靠初见杀回档 5 分钟做规则教学。

5. **`A05: 3Cs, Game Feel & Combat Engineer`（3Cs 实时控制、手感与战斗系统工程师）**
   - **理论内核**：Swink `240ms` MHP 闭环、`<=50-100ms` 瞬时响应、二阶 ADSR 包络、*SMB* 16 参数非牛顿跳跃与五通道冲击同步（`[PAGE 54-66, 138-181, 229-235]`）；Hodent 韦伯-费希纳对数摇杆曲线与郊狼时间（`[PAGE 49-51, 156, 181-183]`）；Cooper 相机枢轴解耦骨骼、纯 Roll 轴旋转震屏与 PvE 玩家友好不对称三碰撞盒（`[PAGE 82-84, 163-167, 302-303]`）；Sylvester 物理手指排他性、`Halo` 无感三层瞄准辅助与 60fps 4 帧管线（`[PAGE 244-253]`）。
   - **核心职责**：实现 `S0` 玩具原型与 `S1` Zone-2 裸手感胶囊体控制器；校准对数摇杆曲线、多键微秒级消歧优先级表（SOCD）、ADSR 极速归一化钳位、松键速度截断、`2.0x–3.0x` 顶点下落重力、零侧向墙壁摩擦、解耦阻尼相机与三层分离碰撞盒；打包独立可执行 `Safety Build` 并内置 `R`+`=` 重置热键（`S5` RC 阶段 100% 宏剥离）；在 `S4` 执行单次单变量平衡提交。
   - **硬性禁令**：严禁将相机 Pivot 绑在动画骨骼子节点上；严禁用平移震屏偏移准星；严禁在挥空（Miss）时触发 Hit-Stop；**严禁自行将 Bug 状态改为 `Fixed`（最高仅限提交 `Claim_fixed`）**。

6. **`A06: Character Anim & Energy VFX Technical Artist`（角色动画与元素特效技术美术师）**
   - **理论内核**：Cooper 五大动画基本功、Frame-1 隐形破势蹲姿、Idle 后置脚 Passing Pose 起步、线性每步根速度、分级骨骼压缩、Additive 差值防爆炸与 6 类 `Event Tags`（`[PAGE 64-99, 141-191, 274-284]`）；Williams `Timing vs Spacing`、三级姿态拓扑、Ken Harris **压扁前 `1f` 零形变纯接触帧**、链式关节破势、`Surprise/Invisible Anticipation`、`Hard Accent` 回弹、交替指数衰减震颤 $(-1)^k A_0 \gamma^k$ 与反镜像对称（`[PAGE 42-105, 237, 288-307, 330]`）；Gilland `Energy vs Matter`、`Big/Med/Small` 非对称体块、浓烟 `1/3 暗 : 2/3 亮`、内部负空间破洞 `X` 消散、次级反冲水柱、`<=10%` 子发射节制、`10/90` 星尘与 **`<=100ms` 舞台遮挡禁令**（`[PAGE 53-75, 88, 141-147, 200-243, 265, 319]`）。
   - **核心职责**：遵循 `Gameplay Wins` 先交付粗糙 Blocking 进引擎联调手感，在 Pre-Beta 完成 **Timing Lock**；为主角配置 `<100ms` 破势起手、`Swipes over Stabs`、`1f` 纯接触极点与 `<=75%` 早期 `Interruption` 取消标签，为 PvE 敌人配置 `>=333ms` 高侧影 Telegraphing；编写内部负空间孔洞侵蚀 Shader 与指数阻尼粒子系统，严格守住强白闪 `<=3f` 与核心剪影高遮挡 `<=6f (100ms)` 预算。
   - **硬性禁令**：严禁导出未剔除重复末帧或切线折断的循环动画；严禁左右镜像翻转并排粒子贴图；严禁让支撑战斗特效遮挡角色头部或敌人持武手剪影超 `100ms`。

7. **`A07: Visual Story & Lighting Director`（视觉叙事结构与灯光色彩导演）**
   - **理论内核**：Block 对比与亲和第一定律、故事强度 $\leftrightarrow$ 视觉结构双图同构、26 维变量“21–23 恒定 + 2–4 动态主轴”、五大空间线索纯净度、数字眯眼显线法、`<=1/3` 灰阶亲和、8 基础色相色彩剧本、满饱和黄亮/蓝暗物理互斥律、Albers 残像交互、`3×3` 象限 Eye-Trace 连续统、三原子真视觉节奏、视觉经济性剃刀与 Directorial Beat 五维翻转（`[SECTION 9-19]`）；Anthropy & Clark 纯黑剪影防欺诈与前背景明度描边硬隔离（`[PAGE 97-121]`）；Kramarzewski 灯光 5 大系统职能（`[PAGE 219-221]`）。
   - **核心职责**：预研期签发 `visual_structure_manifest.json` 与分序列 8 基础色相 `Color Script`；替换一切新建场景默认光源，用入射光/反射率控制灰阶与主路径引导（含高写实场景合理定义型黄漆/强光减负）；与 `A08` 联调 `CM-01..04` 四大跨模态视听耦合点；运用视觉经济性剃刀剔除分散焦点的冗余几何与亮斑。
   - **硬性禁令**：严禁在非高潮段（$I < 90$）提前耗尽最大对比度；严禁在无水禁色区泄露违规色相或把满饱和亮黄色涂在无关背景杂物上；严禁在 `<1.2s` 高速动作快切中发生跨 `3×3` 象限焦点跳变。

8. **`A08: Interactive Audio & Music Systems Designer`（互动声景、程序化音效与自适应音乐架构师）**
   - **理论内核**：Stevens & Raybould 非 1:1 动态发声、多层材质 Room Tone、8 大反重复 `SoundCue` 算子、3D 单声道铁律、三态物理遮挡、`>=600 RPM` 连发循环防爆、4 段载具交叉淡化、`0.3s > 4 次`刚体碰撞群组聚合、六级裁剪树、`500-4kHz` 频谱挖槽闪避、四层 LIFO 主快照栈与 **`Music as Input` 双向决战量化**（`[PAGE 18-393, 406-415]`）；Marks 五维 Spotting、口播/TTS 占位破 Temp Love、`96kHz/24-bit` 源母带、三级抗混叠/高斯抖动降级、四步波形母带、**LFE `.1` 禁放玩法信息**、减法 EQ 频谱雕刻、Perforce 提交巡检与视觉锁定后错峰终混（`[PAGE 85, 174, 234-324, 395-448, 482-544]`）。
   - **核心职责**：从 `S0` 起注入早期声音/TTS 桩；签发 `audio_spotting_manifest.json`（锁定 `<=12` 标志性配器音色盘与 RAM/声道账本）；监听上游动画/材质提交自动补桩；构建变体基数 `>=12` 的无放回随机分层/拼接 `SoundCue`、自适应音乐二维过渡矩阵（配 `First-Play + Looping` 尾音折返双版本）与 `Voice Then Animation` 多语种解耦语音包；在 `S4 Wave 1` 错峰窗口执行九步批处理母带与全量连续盲听校准。
   - **硬性禁令**：严禁使用商业成曲作临时占位音；严禁将立体声文件挂载 3D `Spatialize` 或把玩法提示音放入 `.1` LFE 声道；严禁对 `>=600 RPM` 连发武器重触发长尾单发采样。

### 1.3 Ring 2 — 确定性符号仿真与信号探针环（Non-LLM Symbolic Simulators & 60fps Probes）
Ring 2 **完全不含任何大语言模型推理组件**，由 100% 可复现、零幻觉的数学求解器、无头引擎采样器、计算机视觉（CV）与数字信号处理（DSP）算法构成，充当铁面无私的物理与数学法庭。

9. **`A09: Symbolic Balance, Nash & Economy Simulator`（符号平衡、博弈纳什与经济仿真器）**
   - **理论内核**：Sylvester 混合策略纳什均衡（RPS / Matching Pennies）、退化正反馈奇点检测与级联确定性图计算（`[PAGE 167-195, 336]`）；Schell FSM 可达性、多骰概率分布、扣除溢出伤害有效 EV 与多智能体自博弈公平性（`[SECTION 21-22]`）；Kramarzewski 兰彻斯特集火损耗、`UU` 套利矩阵与五层修饰器派生校验（`[PAGE 256-266]`）。
   - **核心职责**：静态验证 FSM 无死锁悬空态、`Verb×Object` 填充率与关卡连通图无非预期单点割点；对核心对抗子博弈构建收益矩阵求解纳什均衡（拦截唯一纯策略均衡）；运行百万局分技能档位蒙特卡洛对局与经济微分仿真（检测通胀死锁、`Stat_A -> Buff_B -> Stat_A > 1.0` 指数奇点与 `UU` 礼包套利漏洞）；输出 `SYS-GATE-01..06` 定量判决。
   - **硬性禁令**：严禁调用任何随机温度 `>0` 的 LLM 文本评估代替精确数学求解；严禁修改 `schemas/` 或业务配置表。

10. **`A10: Multimodal 60fps Frame, CV & DSP Probe Runner`（60fps 帧级运动学、计算机视觉与音频 DSP 探针运行器）**
    - **理论内核**：Swink Mick West 逐帧输入-状态监视器（`[PAGE 102-104]`）；Cooper 滑步/切线/碰撞根/准星射线探针（`[PAGE 165-177, 274-284]`）；Gilland 对称自相关、白闪与包围盒 Alpha 遮挡探针（`[PAGE 58, 70, 242]`）；Block 霍夫灭点、数字眯眼二值化、`1/3` 灰阶分位、8 色相空间与 `3×3` 显著性追踪（`[SECTION 11-17]`）；Stevens & Marks 波形四步质检、`STAT AUDIO` 丢包统计、`500-4kHz` SNR、`Creeper/Blazer/Completist` 三极端音乐量化漂移与单声道下混相位抵消探针（`D0 [Section 4]`）。
    - **核心职责**：在无头/离屏引擎运行时以精确 `60fps (16.67ms)` 注入虚拟按键与 `8Hz` 狂摇摇杆序列，逐帧采集胶囊体动力学、骨骼世界坐标、渲染帧缓冲与多轨音频总线流，全自动执行 **`FEEL-GATE-01..08`**、**`VIS-GATE-01..06`** 与 **`AUD-GATE-01..10`** 共 24 道信号级硬门禁，输出精确到帧号 `frame_index`、三维坐标 `(x,y,z)` 与分贝/毫秒实测值的违规栈。
    - **硬性禁令**：严禁在编辑器未打包态（PIE）出具正式里程碑放行报告（必须针对独立打包 Standalone Build 运行）。

### 1.4 Ring 3 — 盲审诊断、认知伦理与终验守门环（Read-Only Critics, QA Gatekeepers & HITL）
Ring 3 以**代码与资产只读视角**代表真实玩家大脑、同行智囊团与质量守门员独立行使否决权与缺陷回归裁决权。

11. **`A11: Cognitive UX, Accessibility & Benevolence Auditor`（认知神经 UX、无障碍与善意伦理审计官）**
    - **理论内核**：Hodent 大脑认知硬阈值（`<=3` 工作记忆组块、双任务次可加性 `>50%` 暴跌、`50%` 非注意盲视、`80ms` 变化盲视、`25 岁`前额叶红线）、7 大可用性 + 3 大投入度支柱、10 列 Onboarding Plan、双步随机单页图标盲测、反毒性 3E 工程与 **8 大暗黑模式一票否决禁令**（`[PAGE 33-283]`）；Kramarzewski 3 级 UI 优先级、`3x` 本地化膨胀与 6 大无障碍支柱（`[PAGE 301-324]`）；Schell 116 透镜定性审计集。
    - **核心职责**：在 Ring 1 写代码前强制审核并签发 `state_affordance_spec.json`；静态编译 `unified_macro_chart.json` 拦截工作记忆超载、双语音冲突、相邻 `Difficult` 教学拥挤及叙事早于教学顺序倒置；组织双步随机单页图标盲测；逐条核验 **`UX-GATE-01..10`**（含四大无障碍默认项、零红色过载、零濒死黑屏与八大暗黑模式 100% 清零）。
    - **硬性禁令**：只出认知摩擦审计与退回单，严禁直接动手修改 UI 代码或美术贴图；除非登记在 `A01 + A11` 双签的“刻意设计挑战白名单（Intentional Friction Whitelist）”中，否则严禁私自豁免任何可用性红线。

12. **`A12: Braintrust Critic, QA & GUR Telemetry Translator`（同行智囊诊断、11 态 QA 守门与用研遥测翻译官）**
    - **理论内核**：Sylvester 情感黑箱误归因剥离（`[PAGE 23-27, 179-181]`）；Lemarchand 17 列 11 态 QA 回归数据库（独占 `Fixed` 裁决权、`Showstopper > A3 > B1`）、Pixar Braintrust 四准则、每周 `T-3` Safety Build 纸巾式外部盲测、李克特 `Delta`、检查点 `>6 次`红旗 & `3D Bad Jumps` 红球叠层、`Bug -> Content -> Design` 修复铁律、RC 烤机与十大平台 Cert 终验（`[PAGE 178-185, 208-248, 285-292]`）；Hodent 假设演绎 `H1/H0`、`FOG` 心流网格、纯客观行为编码与 Data-Informed 定量×定性缝合（`[PAGE 196, 214-238]`）；Schell `FFWWDD` 战后六问（`[SECTION 37]`）。
    - **核心职责**：维护 17 列 Bug 数据库，在**全新独立打包 Build** 上对 Ring 1 提交的 `Claim_fixed` 单执行回归验证（通过置 `Fixed`，复现置 `Fix_failed`）；主持里程碑 Braintrust 诊断并运行阶段时效过滤器；调度每周纸巾式真人盲测，采集谈话前李克特问卷、`FOG` 观察表、`FFWWDD` 访谈与三维空间遥测，剥离玩家虚假归因后按 `Bug -> Clarity/Content -> Design` 签发 `diagnostic_ticket.json`；执掌 `SYS-GATE-07..08` 与 `Gate G1..G6` 准出核查汇总。
    - **硬性禁令**：观察记录严禁主观脑补玩家意图（只记客观停留秒数与坐标）；严禁在填完李克特表前与受试者闲聊；在 Braintrust 评审中严禁下达强制药方命令；严禁用 AI 虚拟玩家替代真实多元人类盲测。

13. **`HITL: Human-in-the-Loop Sovereign Anchor`（不可替代真人主权锚点）**
    - 依据 `Hodent [PAGE 279-283]` 与 `Lemarchand [PAGE 189-190, 247]`，以下 **4 项最高主权动作** 物理锁定需真实人类密码学签名或实机参与，任何 Agent 集群严禁全自动绕过：
      1. **`Gate G2` 预研生死止损裁决（Preproduction Greenlight vs. Kill-Gate）**；
      2. **每周 `6~10` 名外部“纸巾式（Kleenex）”多元真人（Beta 期必含残障玩家）实机盲测体验输入**；
      3. **Bug 豁免关闭权（`Closed: can't fix / won't fix`）与叙事/成长承重墙（`is_load_bearing == true`）裁剪签字**；
      4. **善意伦理（Benevolence）、`<18/<25 岁`未成年人保护与生成式内容护栏上线终审**。

---

## 2. 严密路径读写隔离矩阵（Path Read/Write ACL Matrix）

`ludus_harness_cli.py` 在每次 Agent 工具调用时强制挂载如下文件系统沙箱访问控制列表（图例：`R` = 只读，`W` = 创建/覆写，`A` = 受控字段追加/状态受限更新，`X` = 仅限无头调用执行不可读源码，`DENY` = 物理不可见隔离）：

| 仓库/工作区路径模式 | Ring 0 (`A01`, `A02`) | Ring 1 Authors (`A03`–`A08`) | Ring 2 Probes (`A09`, `A10`) | Ring 3 Critics (`A11`, `A12`) | `HITL` 人类主创/专家 | 核心防作弊与防越权安全目标 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `schemas/*.schema.json` | `R` | `R` | `R` | `R` | `R / W` | **锁死契约结构**：严禁任何 Agent 篡改强类型校验规则 |
| `verifiers/ludus_harness_cli.py` & `probes_*/**` | `R` | **`DENY`** | `R / X` | `R` | `R / W` | **防指标作弊（Anti-Reward-Hacking）**：严禁 Author 偷看探针判分源码或调宽 `100ms`/`1.5cm` 阈值 |
| `verifiers/blind_suites/**` | **`DENY`** | **`DENY`** | `R / X` | `R` | `R / W` | **物理盲测隔离**：防止生成式 Agent 针对特定对抗测试集硬编码过关（Overfitting） |
| `workspace/locks/project_goals_and_gym.lock.json` | `R / W` *(仅 G1-G2)* | `R` *(S1 联签后只读)* | `R` | `R` | `R / W` | **3Cs 标尺刻石**：过 `Gate G2` 后哈希锁死跳跃高度/移速空间网格，防全关卡级联返工 |
| `workspace/macro/unified_macro_chart.json` | `R / W` *(过 G2 一进一出)* | `R` | `R` | `R` *(A11 编译校验)* | `R / W` | **防范围蔓延**：Author 无权私自加关卡或调高工作记忆组块上限 |
| `workspace/macro/dependency_stack_backlog.json` | `R / W` (`A02`) | `R` | `R / A` (`A09` 算 $P$) | `R` | `R / W` | **防过早量产**：$P < 0.50$ 模块物理锁在液态池，禁止 Ring 1 抢跑施工 |
| `workspace/schedule/schedule_burndown.csv` | `R / W` (`A02` 裁剪置 0) | `A` *(仅填名下剩余工时)* | `R` | `R` | `R` | **零加班信任文化**：只记 `work_hours_remaining`，严禁跨人篡改初始 `{1,2,4,8}h` 估时 |
| `workspace/specs/state_affordance_specs/*.json` | `R` | `R` *(无此卡禁写代码)* | `R` | `R / W` (`A11` 签发) | `R` | **前置全状态枚举**：强制先定义全部离散状态与无效输入负反馈，后写交互代码 |
| `workspace/specs/living_gdd/*.yaml` | `R` | `R / W` (`A03`) | `R` | `R` | `R` | 模块化活文档，受 `SYS-GATE-06` 监控零裸数字与零模糊情态词 |
| `workspace/src/**` & `workspace/assets/**` | **`DENY` (禁写)** | `R / W` *(受 S4 波次锁管控)* | `R` | **`R` (严格只读)** | `R` | **杜绝空降微操（Anti-Arrogation）**：Director 与 Critic 严禁越俎代庖改一线代码/美术 |
| `workspace/builds/standalone/**` | `R` | `W` (`A05` 独立打包) | `R / X` | `R / X` | `R / X` | 强制独立可执行包验收，杜绝编辑器态（PIE）本地环境假绿灯 |
| `workspace/qa/bug_database.json` | `R` | **`A` (仅限置 `Claim_fixed`)** | `A` *(自动提崩溃单)* | **`R / W` (独占 `Fixed / Fix_failed / Reopened`)** | **`R / W` (独占 `Closed won't/can't fix`)** | **11 态回归分权铁律**：彻底终结开发者自己修完直接把 Bug 关掉的行业毒瘤 |
| `workspace/reports/*_gate_verdict.json` | `R` | `R` *(只读违规诊断行)* | `W` *(自动生成快照)* | `A` *(追加盲审结论)* | `R` | 确保 42 道门禁客观判决结果不可被 Author 伪造覆盖 |
| `workspace/sigs/*.sig` | `R` | **`DENY`** | **`DENY`** | `R` | **`W` (独占私钥签名)** | 守护 `G2 Kill-Gate`、承重墙裁剪与善意伦理终审的人类最高主权 |

> **后期动态写权限回收叠层（`S4`–`S5` Dynamic Freeze Overlay）**：当状态机进入 `S4_POSTPROD_3WAVE_FREEZE` 后，`A02` 依次吊销 Ring 1 子集对 `assets/**` 与 `src/**` 的 `W` 权限：**Wave 1 完成**即物理锁死 `A06/A07/A08` 写权限 $\to$ **Wave 2 完成**即物理锁死 `A03/A04` 关卡与脚本写权限 $\to$ **Wave 3 / `S5` 烤机期间**仅 `A05` 保留紧急热修权，但任何 1 字节提交自动触发 `A02` 将 `72h` 烤机时钟归零！

---

## 3. 团队规模自适应裁剪配置（Scale-Adaptive Cell Profiles）

借鉴 **Kramarzewski & De Nucci**（Ch 1 `[PAGE 23-28]`）总结的 **Supercell 独立小团队（Cells）模型**与 T 型人才（T-Shaping）分工规律，`LUDUS-HARNESS` 支持从单人/独立小队到百人服务型大作的三档无损弹性缩放。

**跨档位绝对不可妥协铁律（Invariant Air-Gap Law）**：无论团队缩减至多小，**Ring 1（生成式创作者）、Ring 2（非 LLM 确定性仿真/信号探针）与 Ring 3（只读盲审 Critic / QA 门禁）之间的跨环物理隔离绝对禁止合并！** 允许合并的仅限**同一认识论环内部**的相邻专业职责。

| 编组档位名称与 CLI 标志 | 活跃 Agent 总数 | 环内角色合并拓扑映射（Role Consolidation Map） | 典型适用项目规模、冲刺节拍与门禁裁剪策略 |
| :--- | :---: | :--- | :--- |
| **Tier 1: `Indie Cell`**<br>(`--cell-profile indie-4`) | **4 Agents**<br>+ `HITL` | • **Ring 0 (1)**：`C1_VisionProducer` = 合并 `A01 + A02`（统筹高窄尖峰价值曲线、刻石宏观表与 `{1,2,4,8}h` 燃尽）<br>• **Ring 1 (1)**：`C2_TShapedPolymathBuilder` = 合并 `A03..A08`（全栈独立开发者模式，顺序执行玩具灰盒 $\to$ 3Cs $\to$ 风格化极简视听）<br>• **Ring 2 (1)**：`C3_DeterministicVerifier` = 合并 `A09 + A10`（全自动跑符号平衡与 60fps 帧/CV/DSP 探针）<br>• **Ring 3 (1)**：`C4_BlindUXQACritic` = 合并 `A11 + A12`（前置状态卡签发、`Claim_fixed -> Fixed` 回归与盲测分诊） | • **适用**：独立精品 / 单一极窄机制尖峰（如 *Super Meat Boy*、*Portal*、*Papers, Please* 级体量）；<br>• **节拍**：`1 周` 极短 Sprint，预研采用单一视锥体 **Beautiful Corner** 替代整关切片，每 2 周招募 `3~5` 名纸巾式素人快测；<br>• **门禁**：42 道门禁全开（针对 2D/纯单机自动豁免 5.1 环绕与多人 VoIP 子项）。 |
| **Tier 2: `Mid-Core Studio`**<br>(`--cell-profile midcore-8`) | **8 Agents**<br>+ `HITL` | • **Ring 0 (2)**：`A01`（创意与宏观表） + `A02`（排期与液态积压池）独立分设<br>• **Ring 1 (3)**：<br>  - `M1_SystemsAndLevelAuthor` = 合并 `A03 + A04`（动词经济 + 灰盒关卡节奏）<br>  - `M2_3CsFeelAndAnimVFXAuthor` = 合并 `A05 + A06`（60fps 控制战斗 + 骨骼动画与有机特效铁三角）<br>  - `M3_AudiovisualDirector` = 合并 `A07 + A08`（26D 视觉灯光 + `SoundCue` 自适应音频，天然内聚 `CM-01..04` 耦合）<br>• **Ring 2 (1)**：`M4_SymbolicAnd60fpsProbes` = 合并 `A09 + A10`<br>• **Ring 3 (2)**：`A11`（认知 UX/无障碍/反暗黑） + `A12`（Braintrust/11 态 QA/遥测翻译）独立分设 | • **适用**：`10–25` 人商业买断制动作/策略游戏或中型创新品类（12–24 个月周期）；<br>• **节拍**：`2 周` 标准 Sprint，完整交付中段整关 `Vertical Slice`，每周 `6~8` 名外部纸巾式盲测 + `3D Bad Jumps` 遥测闭环；<br>• **门禁**：42 道门禁 + 116 透镜阶段组 100% 严格执法。 |
| **Tier 3: `Full AAA / LiveOps`**<br>(`--cell-profile aaa-12`) | **12 Agents**<br>+ `HITL` | • **Ring 0 (2)**：`A01`, `A02`<br>• **Ring 1 (6)**：`A03`, `A04`, `A05`, `A06`, `A07`, `A08` 六大学科完全独立并行，严格在 Pre-Beta 执行 `Timing Lock` 并在视觉冻结后预留 `2–4 周` 音频错峰封版窗口<br>• **Ring 2 (2)**：`A09`（大规模分布式蒙特卡洛经济/匹配/Gacha 仿真）, `A10`（多平台 60fps/VR 90fps/5.1 下混与 `STAT AUDIO` 集群压测）<br>• **Ring 3 (2)**：`A11`, `A12`（配对专职定量数分与定性 GUR 流水线 + 红队 Griefer 渗透压测） | • **适用**：大型 3D 动作冒险、跨平台主机大作或长线 GaaS/竞技服务型游戏；<br>• **节拍**：`2–3 周` Sprint（2 周功能锁定 + 1 周全量 QA 回归提审），接入 9 阶市场验证漏斗（含软启动 `LTV > CPI` 校验）、十大主机 TRC/TCR/LotCheck 认证域与 `S6` 波浪强度赛季运营。 |

---

## 4. 四大反泰勒制核心协同通信协议（含时序图与标准 JSON 报文）

### 4.1 跨环端到端协同交互时序图

```mermaid
sequenceDiagram
    autonumber
    participant A01 as "A01 Creative Director (Ring 0)"
    participant A02 as "A02 Producer Scheduler (Ring 0)"
    participant A11 as "A11 Cognitive UX Auditor (Ring 3)"
    participant R1 as "A03-A08 Generative Authors (Ring 1)"
    participant R2 as "A09/A10 Symbolic & 60fps Probes (Ring 2)"
    participant A12 as "A12 QA & GUR Translator (Ring 3)"
    participant HITL as "Human-in-the-Loop (主创 & 纸巾玩家)"

    A02->>A02: "核算级联确定性 P = Πc_i >= 0.50 & 工时 W_work <= T"
    A01->>R1: "下发 IntentPacket (体验意图 + Locked Identity Knobs + Free Knobs)"
    A11->>R1: "签发前置 state_affordance_spec.json (全状态枚举 + 负反馈契约)"
    R1->>R1: "自然权威灰盒迭代 -> 打包独立 Standalone Build (禁自标 Fixed)"
    R1->>R2: "提交 Build + Schemas + Claim_fixed 缺陷单"
    R2->>R2: "运行无头蒙特卡洛/纳什求解 + 60fps 帧/CV/DSP 42 道门禁扫描"
    R2-->>R1: "若门禁 HARD BLOCK: 返回精确 frame_index/物理实测值打回重修"
    R2->>A12: "42 道定量门禁全绿 -> 移交 Safety Build (T-3d 冻结) 与回归队列"
    A12->>A12: "独立 Build 回归验证: Claim_fixed -> Fixed 或 Fix_failed"
    HITL->>A12: "6-10 名纸巾式真人零干预盲测 -> 谈话前填 Likert + FOG + FFWWDD"
    A12->>A12: "剥离情感黑箱误归因 + 缝合 3D Bad Jumps 红球: Bug -> Clarity -> Design"
    A12->>A01: "呈交 KnowledgeSummary + 三级分诊工单 + Braintrust 时效过滤纪要"
    A01->>HITL: "里程碑关口 (如 G2) 联合呈请 Greenlight 或自主 Kill-Gate 止损"
```

### 4.2 协议一：`Intent-Down / Summary-Up` 自然权威上下行协议
为防止顶层 `A01` 陷入 WYSIATI（眼见即为全貌）偏误下达“空降拉屎（Swoop and Poop）”微操命令（`Sylvester [PAGE 350-355]`），同时防止一线调参把角色核心特色磨平为掷硬币平原（`Sylvester [PAGE 175-176]`），一切上下行通信强制封装为如下成对 JSON 报文：

```json
{
  "packet_type": "INTENT_DOWN_SPEC",
  "intent_id": "INT_S2_ACT2A_JETPACK_RECON",
  "from_agent": "A01_CREATIVE_ORCHESTRATOR",
  "to_agents": ["A03_MECHANICS_ARCHITECT", "A05_3CS_COMBAT_ENGINEER", "A08_AUDIO_DESIGNER"],
  "macro_sequence_ref": "SEQ_ACT2A_04_CANYON_AMBUSH",
  "value_curve_role": "高机动垂直迂回与暴露受击高风险博弈尖峰 (Schell Lens #40 Triangularity)",
  "state_boundary_contract": {
    "entry_prerequisites": ["player_mastered_basic_dash", "wm_new_chunks_allocated <= 2"],
    "exit_state_guarantee": "玩家在零文字弹窗下自主利用峡谷上升热流绕至重机枪掩体侧后方"
  },
  "locked_identity_knobs": {
    "_comment": "Sylvester Ch 6 极化身份锁死：Subagent 绝对无权削弱以下核心身份参数！",
    "jetpack_burst_vertical_velocity_mps": 16.5,
    "jetpack_horizontal_air_speed_multiplier": 1.85,
    "startup_ignition_latency_frames_60fps_max": 2
  },
  "free_tuning_knobs_natural_authority": {
    "_comment": "完全授予 Ring 1 自主灰盒寻优的外围平衡旋钮空间",
    "fuel_recharge_cooldown_sec_range": [3.0, 9.0],
    "ignition_acoustic_ai_alert_radius_m_range": [15.0, 45.0],
    "overheat_backfire_vulnerable_window_ms_range": [250, 800],
    "resource_craft_cost_uu_range": [40, 120]
  }
}
```

当一线完成多轮灰盒与探针验证后，严禁向上倾倒数千行原始代码 diff，必须提炼为结构化 **`KNOWLEDGE_SUMMARY_UP`** 报文反哺宏观决策：

```json
{
  "packet_type": "KNOWLEDGE_SUMMARY_UP",
  "in_reply_to": "INT_S2_ACT2A_JETPACK_RECON",
  "from_agents": ["A05_3CS_COMBAT_ENGINEER", "A09_SYMBOLIC_SIMULATOR"],
  "to_agents": ["A01_CREATIVE_ORCHESTRATOR", "A02_PRODUCER_SCHEDULER"],
  "structural_discovery": "锁死 16.5m/s 极速升空后手感极佳 (FEEL-GATE-01 实测 1f/16.7ms 响应)，但开启了飞越峡谷两侧 8m 围墙逃课的新隐性内容限制税 (Sylvester Smell #8)。",
  "autonomous_resolution_within_authority": "未触碰升空极速身份旋钮；将燃料持续时长收紧至 1.1s 并在高空暴露期赋予防空狙击手 400ms 激光锁定预警音，既保留高飞爽感又自然封堵越界。",
  "local_certainty_updated": 0.91,
  "macro_replan_recommendation": "建议在 Act 3 终局主动拆除防空塔，释放玩家无限制高空飞行的宣泄奖励节拍 (Mastery Sweep)。"
}
```

### 4.3 协议二：中后期复杂变更八维影响向量（`8D_Impact_Vector`）与低风险探针协议
依据 `Sylvester Ch 16 [PAGE 371-377]`（如距封版 1 个月发现“喝加速药水无伤绕圈风筝巨兽 Walrog”的退化漏洞），进入 `S2` 后半程至 `S4` 期间，任何跨模块平衡或机制修复提案严禁单维拍脑袋合入，必须由提议方与 `A02/A12` 联合填写 **`8D_Impact_Vector`**，且在综合风险超阈值时优先派发耗时 **`<= 1 个迭代周期（<= 4h~8h）`的低风险知识探针（Low-Risk Knowledge Probe）**：

```json
{
  "change_proposal_id": "CHG_S3_WALROG_ANTI_KITE_09",
  "detected_defect": "SYS-GATE-03 检出退化策略：Elixir_of_Speed (1.6x 移速) 配合远程普攻对巨兽 Boss Walrog 达成 99.4% 无伤风筝胜率。",
  "candidate_fix": "保持药水极速身份旋钮不变；为 Walrog 新增仅在目标连续背离奔跑 >2.5s 时触发的直线滚石投掷技能。",
  "impact_8d_vector": {
    "1_design_effects":         { "score_1_to_5": 2, "note": "仅针对长距风筝生效，不破坏常规近中距翻滚立回博弈" },
    "2_implementation_costs":   { "score_1_to_5": 3, "note": "复用既有巨岩物理弹道，需 A06 补 24f Telegraphing 投掷动画 (估时 8h)" },
    "3_immaturity_burden":      { "score_1_to_5": 2, "note": "新动画在 Beta 初期尚缺精细碎石粒子与音效打磨" },
    "4_critical_failure_risks": { "score_1_to_5": 3, "note": "需核查狭窄走廊战中滚石是否卡死地形碰撞造成死胡同" },
    "5_process_burden":         { "score_1_to_5": 2, "note": "牵涉 A05/A06/A08 三角色协同同步 Hit-frame" },
    "6_political_effects":      { "score_1_to_5": 1, "note": "保留了 A03 设计的加速药水核心高光，零跨组抵触" },
    "7_cultural_effects":       { "score_1_to_5": 1, "note": "符合拒绝粗糙空气墙或硬削玩家移速的团队优雅价值观" },
    "8_decision_probe_cost":    { "score_1_to_5": 1, "note": "可先用 2h 无动画胶囊体发射灰盒球体跑 A09/A10 探针验证！" }
  },
  "mandated_next_step": "EXECUTE_2H_GREYBOX_KNOWLEDGE_PROBE_BEFORE_ANIM_ALLOCATION"
}
```

### 4.4 协议三：情绪黑箱误归因剥离与三级串联根因分诊协议
融合 `Sylvester [PAGE 23-27, 180]`、`Hodent [PAGE 103-106, 230-238]` 与 `Lemarchand [PAGE 108, 232-238]`，`A12` 在处理每周真人盲测与线上遥测时执行**“信情绪与坐标、弃玩家药方、严守 `1.Bug -> 2.Clarity/Content -> 3.Design` 串联排除”**协议：

```json
{
  "ticket_id": "DIAG_W14_ACT2A_TEMPLE_03",
  "raw_player_evidence_trusted": {
    "quote_verbatim": "你们的二段跳物理太垃圾了，按键经常失灵抓不住神庙二楼石梁！建议把二段跳高度加高一倍！",
    "player_prescription_discarded": "把二段跳高度加高一倍 (拦截原因：触碰 gym_metrics.lock.json 空间标尺且属典型情感黑箱误归因)",
    "fog_frustration_median": 2.5,
    "likert_controls_delta": "-0.42 (RED ALERT)",
    "telemetry_what_and_where": {
      "checkpoint_id": "CP_TEMPLE_NAVE_02",
      "attempts_median": 7.5,
      "bad_jumps_3d_red_sphere_cluster_xyz": [84.2, 6.4, -19.8],
      "cluster_sample_count": 31
    }
  },
  "serial_3_step_triage_audit": {
    "step_1_bug_check": {
      "audited_by": "A10_60FPS_PROBE_RUNNER",
      "result": "CLEARED_NOT_A_BUG",
      "evidence": "在 (84.2, 6.4, -19.8) 重放按键日志，首帧起跳响应恒为 16.7ms (1f)，帧率稳锁 60.0fps，且该坐标上方原本就是无碰撞体积的背景破损装饰横梁。"
    },
    "step_2_clarity_and_content_check": {
      "audited_by": "A11_UX_AUDITOR & A07_VISUAL_DIRECTOR",
      "result": "ROOT_CAUSE_CONFIRMED_FALSE_AFFORDANCE",
      "evidence": "违规触发 UX-GATE-01 & VIS-GATE-03：不可攀爬的背景装饰石梁高光反射亮度 (0.82) 高于右侧 4m 外真正的攀爬通道入口 (0.45)，在 50% 非注意盲视下诱使 8 名受试者中的 7 名对着假背景梁狂跳！"
    },
    "step_3_design_change_check": {
      "result": "SKIPPED_PROTECTED",
      "directive": "严禁 A05 修改任何二段跳物理参数！派单 A07 (估时 2h)：压暗背景装饰梁至下 1/3 暗调灰阶移除假边缘高光，并在右侧真抓边补入射暖光与垂挂藤蔓引导线。"
    }
  }
}
```

### 4.5 协议四：Pixar Braintrust 六步同行诊断与阶段时效合法性过滤器
在 `Gate G2`、`Gate G3`、`Gate G4` 里程碑评审时，`A12` 召集跨环同行评审并强制执行 **Ed Catmull / Lemarchand 六步议程** 与 **四重合法性机器过滤**（`Lemarchand Ch 20 [PAGE 178-185]`）：
1. **无隐瞒实机全貌输入**：汇报方极简声明受众定位与已知缺口，完整开放包含终局反转在内的实机独立 Build（对“医生”零剧透隐瞒），评审期间 Ring 1 全程静默禁防卫争辩。
2. **四重自动语法与时效过滤器（Braintrust Note Filter）**：
   - **过滤器 1（剥夺行政命令权）**：凡包含 `"必须改成 X / 命令你们加 Y"` 的强制处方句式自动降级重写为纯诊断问题陈述（解决权 100% 留归拥有自然权威的 Ring 1）；
   - **过滤器 2（感官实证锚定）**：剔除 `"感觉不够史诗 / 没内味"` 等空洞形容词（Anthropy PR 热词禁令），每条有效意见必须绑定具体的时间戳/关卡坐标及屏幕画面、音箱频段或手柄触感现象；
   - **过滤器 3（里程碑时效硬拦截）**：
     - 当前状态 $\ge$ `S3_BETA_DRESS_REHEARSAL`（已过 Alpha）：**100% 自动驳回一切涉及新增底层机制/新动词的意见**（转存下代续作创意库）；
     - 当前状态 $\ge$ `S4_POSTPROD_3WAVE_FREEZE`（已过 Beta）：**100% 自动驳回一切新增关卡内容、新美术资产或结构重构意见**；
   - **过滤器 4（顽疾未收敛熔断升级）**：若同一 `Experience Goal` 核心落差在连续 **2 次** 里程碑 Braintrust 纪要中重复亮红灯仍未收敛，`A12` 自动冻结自动排期，强制升级呈请 **`HITL` 人类主创** 裁决局部推倒重构或触发止损。

以下为 `A12` 在 `Gate G3 -> S3` 交界处输出的 **`BRAINTRUST_SESSION_FILTERED_MINUTES` 标准机器过滤报文范例**：

```json
{
  "packet_type": "BRAINTRUST_SESSION_FILTERED_MINUTES",
  "session_id": "BT_S3_ENTRY_REVIEW_02",
  "current_lifecycle_state": "S3_BETA_DRESS_REHEARSAL",
  "raw_to_filtered_notes": [
    {
      "note_id": "BT_N01",
      "raw_peer_statement": "第三幕潜入关不够刺激，你们必须立刻加一套双人钩爪合体暗杀新系统！",
      "filter_verdict": "REJECTED_STAGE_EXPIRED_AND_PRESCRIPTIVE",
      "reason": "触发过滤器 1 (强制药方命令) + 过滤器 3 (当前已过 Alpha 处于 S3 Beta 期，物理封死一切新机制/新动词入口)；已自动归档至 sequel_ideas_vault.md。"
    },
    {
      "note_id": "BT_N02",
      "raw_peer_statement": "矿洞 Boss 出场感觉不够史诗，缺乏次世代沉浸感。",
      "filter_verdict": "REJECTED_UNGROUNDED_BUZZWORD",
      "reason": "触发过滤器 2 (Anthropy PR 热词禁令：未锚定具体帧时间戳或屏幕/音箱/手柄客观感官现象)。"
    },
    {
      "note_id": "BT_N03",
      "raw_peer_statement": "在 Act3_Mine_Boss 01m14s 处，Boss 举锤蓄力时头顶岩浆瀑布亮斑 (L=0.94) 与满屏火星同时爆发，导致我在连续两次受击前都没看清锤头起手剪影，同时破岩重低音淹没了清脆的金属闪避提示音。",
      "filter_verdict": "ACCEPTED_PURE_SENSORY_DIAGNOSIS",
      "routed_natural_authority_owners": ["A06_ANIM_VFX_TA", "A07_VISUAL_DIRECTOR", "A08_AUDIO_DESIGNER"],
      "prescription_mandate": "NONE (严禁指定具体改法，由 A06/A07/A08 在 FEEL-GATE-08 遮挡 <=100ms、VIS-GATE-03 焦点明度与 AUD-GATE-08 频谱挖槽边界内自主协同修复)"
    }
  ]
}
```

---

## 5. 跨环越权（Arrogation）与指标作弊（Reward Hacking）十大运行时拦截熔断矩阵

针对 SWE-Harness 在多智能体自治循环中最易滋生的 **10 类越权微操与刷指标作弊行为**，`LUDUS-HARNESS` 在 CLI 沙箱、Ring 2 非 LLM 探针与 Ring 3 盲审层部署了双重物理熔断机制：

| 防御编号 | 典型 Agent 越权或指标作弊模式（Attack / Failure Vector） | 理论溯源批判 | Harness 物理拦截层与自动熔断动作 |
| :---: | :--- | :--- | :--- |
| **`ANTI-HACK-01`** | **篡改门禁阈值刷绿灯**：Ring 1 发现滑步达 `3.2cm/f` 或延迟 `120ms`，试图修改 `probes_feel_vis_aud/` 将阈值放宽 | Hodent Ch 18 指标作弊；Swink `100ms` 生理硬约束 | **ACL 沙箱硬阻断**：Ring 1 对 `verifiers/**` 与 `schemas/**` 权限为 `DENY / R`，写企图立即终止会话并记录安全告警 |
| **`ANTI-HACK-02`** | **针对盲测题库过拟合硬编码**：Author 偷看测试路径，仅在测试 Bot 必经的 3 个坐标点打补丁骗过检查 | Hodent 随机鹦鹉表面拟合；Schell 二阶涌现公理 | **物理盲测隔离**：`verifiers/blind_suites/**` 对 Ring 0 与 Ring 1 全程 `DENY` 不可见，且 `A09/A10` 每次注入随机扰动种子 |
| **`ANTI-HACK-03`** | **创作者自修自关 Bug**：`A05` 提交一行代码后直接将崩溃或卡地形单标记为 `Fixed` 强冲里程碑 | Lemarchand Ch 27 11 态回归纪律 `[PAGE 246]` | **字段级状态机锁（`SYS-GATE-07`）**：Ring 1 最高仅能写入 `Claim_fixed`；唯有 `A12` 在**全新独立 Build** 上回归不复现方可置 `Fixed` |
| **`ANTI-HACK-04`** | **把未做完的缺失内容伪装成 Bug 偷渡 Beta**：在 `S3 -> S4` 关口将整段未铺设的支线登记为 `Class A Bug` 企图混过 Content Complete | Lemarchand Ch 31 反偷渡铁律 `[PAGE 272]` | **`A12` Beta 反偷渡专项审计**：扫描 `bug_database.json` 与 `unified_macro_chart.json` 交叉比对，凡缺资产/缺脚本实体一律判定 `Gate G4 FAIL` |
| **`ANTI-HACK-05`** | **数值退化刷通关率（Boss 血量归 1 / 软烂 DDA）**：为让测试 Bot 100% 通关，暗中把敌人伤害砍零或挂激进橡皮筋动态降难 | Anthropy Ch 5 反软烂 DDA `[PAGE 147]`；Sylvester 决策心流杯 | **`A09` 分档技能区分度检验（Lens `#38/#41` + `SYS-GATE-03`）**：要求新手/中坚/高手三档策略 Bot 呈现严格单调胜率与心流挑战梯度，平坦必挂科 |
| **`ANTI-HACK-06`** | **用“教程教官”文字弹窗海代替空间引导**：懒于调整关卡几何，直接在屏幕中央连弹 5 页说明文字应付新手教学要求 | Anthropy Ch 1 指示牌破产批判 `[PAGE 23]`；Hodent `81% vs 15%` 留存律 | **`UX-GATE-02 / 03 / 04` 三联杀**：静态拦截单序列组块 `>3`、拒绝纯阅读模态充当 `Priority 0/1` 核心机制教学，强制验证零文字可发现性 |
| **`ANTI-HACK-07`** | **磨平极化身份旋钮求表面胜率配平**：为平衡胜率，擅自把重装机甲改快、把高爆火箭背包改慢，致全角色平庸同质化 | Sylvester Ch 6 锁死极化身份旋钮 `[PAGE 175]` | **契约哈希比对（`SYS-GATE-03`）**：`ludus_harness_cli.py` 校验 `locked_identity_knobs` 零漂移，只准在 `free_tuning_knobs` 区间内寻优 |
| **`ANTI-HACK-08`** | **总监/评审官空降直接改一线源码（Arrogation）**：`A01` 或 `A11/A12` 绕过一线 Author 直接覆写 `src/` 或美术材质参数 | Sylvester Ch 14 反泰勒制自然权威 `[PAGE 350]` | **双向写隔离**：Ring 0 与 Ring 3 对 `workspace/src/**` 及 `assets/**` 无写权限，只能下发 `IntentPacket` 或提交感官诊断单 |
| **`ANTI-HACK-09`** | **用 LLM 虚拟玩家代替真人盲测放行门禁**：企图用大语言模型扮演新手输出“我觉得引导很清晰、没有暗黑模式”跳过真人测试 | Hodent Ch 18 `75%` 自动化偏误与幻觉批判 `[PAGE 277-281]` | **密码学真人在环锁（`HITL`）**：`Gate G2/G3/G4/G6` 强制校验真人纸巾测试原始遥测会话签名与人类主创/伦理官 `.sig` 数字签名 |
| **`ANTI-HACK-10`** | **RC 烤机中途偷塞“无害 1 行小改动”免重跑**：在 `S5` 烤机第 68 小时偷偷修一行 UI 文本或音效音量并企图直接压盘 | Lemarchand Ch 33 烤机重置铁律 `[PAGE 287]` | **构建哈希看门狗（`SYS-GATE-08`）**：监控构建树 SHA-256，任何 1 字节变更瞬间将 `72h` 烤机计时器清零并打回 `S4 Wave 3` |

---

## 6. 跨学科唯一最终签收权威与 `Rework` vs. `Change Order` 仲裁规约

依据 **Aaron Marks**（Ch 5, 7 `[PAGE 168, 201, 259]`）针对多头领导指令冲突（制作人要摇滚、美术要空灵环境音、策划要高频警报导致音频/美术无休止返工崩盘）的经典治理准则，`LUDUS-HARNESS` 确立如下跨学科争议裁决机制：
1. **唯一最终拍板人（Single Final Sign-Off Authority）**：尽管 Ring 3（`A11`, `A12`）及同行 Braintrust 拥有客观红线否决与诊断权，但涉及审美风格取舍与跨模态退让方向（例如某场 Boss 战究竟是美术压暗粒子为音效让路，还是编曲抽空低频为爆炸音效让路）时，**全项目有且仅有 `A01 Creative Vision & Orchestrator`（及其绑定的单一人类创意总监 `HITL`）拥有最终签收定义权**，严禁多头越级下令。
2. **微调返工（`Rework`）与方向变更单（`Change Order`）硬边界**：
   - 在原定 `IntentPacket` 与 `audio_spotting_manifest / visual_structure_manifest` 契约边界内的局部品质打磨记为 **`Rework`（上限 `<= 2~3` 轮）**，计入初始 `+15% Kicker` 缓冲；
   - 一旦 `A01` 推翻已签收的参考曲原子特征表、26D 视觉常数锁或 3Cs 交互定义，系统自动将其定性为 **`Change Order`（正式范围变更单）**——强制触发 `A02` 执行“刻石宏观表一进一出”，必须同步从 `Q4: Act 2B` 或非承重 `P3` 队列中划掉等量 `{1,2,4,8}h` 工时任务后方可派单执行！


# 03. 七态同心圆非顺序生命周期状态机、双维预算联控与盲测 QA 规约

> **文档编号**：`LUDUS-H1-03`  
> **理论锚点**：Lemarchand 四阶段同心圆管线、非顺序四分位建造、17 列 11 态 QA、三波次冻结与 RC 烤机 Cert（`[PAGE 18-310]`）× Hodent 10 列 Onboarding Plan、`<=3` 工作记忆组块、假设演绎 GUR、四大无障碍默认项与 8 大暗黑模式清零（`[PAGE 33-283]`）× Sylvester 级联不确定性依赖栈 $P=\prod c_i$ 与液态积压池（`[PAGE 336-344]`）× Kramarzewski 9 阶市场漏斗、从中间开造、解锁矩阵与波浪强度 LiveOps（`[PAGE 32-86, 346-426]`）× Marks 视觉冻结后错峰音频封版（`[PAGE 540]`）。

---

## 1. 七阶段同心圆生命周期状态机（`S0` ~ `S6`）与六道生死门禁（`G1` ~ `G6`）

### 1.1 主干生命周期状态机流转图

```mermaid
stateDiagram-v2
    [*] --> S0_IDEATION_TOY: "立项启动 (Timebox ~15% 总周期)"
    S0_IDEATION_TOY --> S0_IDEATION_TOY: "1h编码->路人试玩: Keep/Change/Chuck 无目标玩具+早期声音"
    S0_IDEATION_TOY --> S1_PREPROD_GYM_SLICE: "通过 Gate G1 (玩具Build+IGDA署名+经验/商业假设契约)"

    S1_PREPROD_GYM_SLICE --> S1_PREPROD_GYM_SLICE: "1.5m-6m Gym锁3Cs -> 同心圆打磨中段切片 (允许4-5轮重做)"
    S1_PREPROD_GYM_SLICE --> TERMINATED_KILL_GATE: "Gate G2 团队自主止损 (核心循环未着陆, 省下90%量产预算)"
    S1_PREPROD_GYM_SLICE --> S2_PROD_NON_SEQUENTIAL_ALPHA: "通过 Gate G2 (gym_metrics锁 + 中段切片盲测 + 16列刻石Macro + W<=T)"

    S2_PROD_NON_SEQUENTIAL_ALPHA --> S2_PROD_NON_SEQUENTIAL_ALPHA: "Q1:Act2A -> Q2:Act1 -> Q3:Act3 -> Q4:Act2B手风琴 + 防穿模Stubbing"
    S2_PROD_NON_SEQUENTIAL_ALPHA --> S3_BETA_DRESS_REHEARSAL: "通过 Gate G3 Alpha (功能完备 + 首尾序列完备 + 零致死做中学FTUE)"

    S3_BETA_DRESS_REHEARSAL --> S3_BETA_DRESS_REHEARSAL: "回归同心圆替换全部Stubs + 清剿死胡同/偷渡Bug + 7+3支柱清零"
    S3_BETA_DRESS_REHEARSAL --> S4_POSTPROD_3WAVE_FREEZE: "通过 Gate G4 Beta (100%内容完备 + 四大无障碍默认项 + 八大暗黑模式清零)"

    S4_POSTPROD_3WAVE_FREEZE --> S4_POSTPROD_3WAVE_FREEZE: "50%中点停打磨 + 单变量平衡 + Wave1(美术音频)->Wave2(策划)->Wave3(程序)"
    S4_POSTPROD_3WAVE_FREEZE --> S5_RC_SOAK_CERT_GOLD: "通过 Gate G5 (三波次写权限回收完毕 + 100%剥离Debug/FPS残留)"

    S5_RC_SOAK_CERT_GOLD --> S4_POSTPROD_3WAVE_FREEZE: "改1行代码或Cert挂科 -> 48-72h烤机计时器归零退回Wave 3回归"
    S5_RC_SOAK_CERT_GOLD --> S6_LIVEOPS_AND_POSTMORTEM: "通过 Gate G6 (48-72h零泄漏烤机 + 十大Cert域 + 分级获批 -> Gold Master)"

    S6_LIVEOPS_AND_POSTMORTEM --> [*]: "三明治SWOT复盘 + 休耕期(Fallow Time) + 1..5锯齿强度与堆叠周常LiveOps"
```

### 1.2 七大状态工程纪律与六道可执行门禁（`Gate G1` ~ `Gate G6`）详规

#### （1）`S0_IDEATION_TOY`（构思与玩具原型态 —— 严格时间盒 `~15%` 周期）
- **生产与认知核心动作**：
  1. 执行 20~30 分钟九法则头脑风暴（限时、重数量、零评判评议、风暴后立刻录入电子表格分 `High/Med/Low`）与限时现实调研（Amy Hennig“Google 测试”与非游戏跨界灵感提取，输出 `research_notes.md`）；
  2. **先造玩具而非游戏（`Toy, Not a Game`）**：每个原型仅耗 `2~3 小时` 聚焦回答单一可证伪问题（7 步证伪原型法），**单次连续编码严禁超过 `1 小时` 必须找人试玩**；抽掉一切胜负计分外壳，纯粹验证核心受控对象的 `30 秒` 摆弄快感；
  3. **首日声音注入与防 Temp Love**：从第 1 个数字原型起必须挂载赋予空间体积与碰撞质感的早期音效（严禁塞商业大片成曲，统一采用口播动作词/TTS 桩或原创音色草稿）；
  4. **商业买量预验证（可选 9 阶漏斗第 3 阶）**：针对移动/GaaS 品类，以 `$500–$1,000` 极低成本测试概念商店页广告 **CTR / CPI**。
- **状态内硬禁令**：严禁写超过 5 页的静态 GDD（触发 `FM-01` 熔断）；严禁做带完整菜单计分的小 Demo；严禁甩未打包工程源码目录；严禁把原型脏代码直接留作量产底座。
- **`Gate G1`（`S0 -> S1` 准出核查单）**：
  - [ ] 已交付至少 1 个带早期声音、无胜负外壳且把玩体验成立的**独立可执行玩具 Build**（通过 Schell Lens `#17 The Toy`）；
  - [ ] 随包附带规范 `build_notes.md`，含键位说明、**第三方素材许可证署名台账**及按 IGDA 标准初始化的 **动态演职员表（Running Credits）**；
  - [ ] 已签发 `project_goals.md`：1~2 句扎根成功原型的 `Experience Goals`（不含具体机制词）+ `<=4` 项 `Design Goals` + 对齐 `Venue` 场所属性的 `Personas / Anti-Personas` 与成对玩法/商业假设（`H1/H0`）；主机项目已提交 Dev-Kit 资质申请。

#### （2）`S1_PREPROD_GYM_SLICE`（预研、3Cs 健身房锁参、中段切片与刻石宏观态 —— 累计至 `~1/3` 周期）
- **生产与认知核心动作**：
  1. 维持核心精锐小队受控“生命力混沌（Vital Chaos）”，**严禁套用死板瀑布流甘特图**；
  2. **3Cs 健身房（Gym）标准标尺与对数曲线锁死**：搭建摆放 `1.5m, 2.0m, 2.5m... 6.0m` 标准跳台、斜坡与抓边的灰盒测试场（Zone 2 Raw Feel），结合弹出靶任务分析校准**韦伯-费希纳对数摇杆曲线**（零普遍超调 Overshoot，核心逃生响应 `<50–100ms` 远低于 `900ms` 粘滞红线，支持随时打断次级动画），哈希签名锁入只读 `gym_metrics.lock.json`；
  3. **同心圆由内向外边做边打磨（Concentric Polish-as-You-Go）**：在 `Primary (3Cs)` 未达 100% 可出货视听触品质前，物理阻断 `Secondary / Tertiary` 派单；新建场景几秒内立即替换引擎默认天空盒与默认光源，全局实施永久命名（零 `temp*`）；
  4. **绝非序章教学关的中期出货级切片（`Vertical Slice / Beautiful Corner`）**：遵循 **“从中间开始造（Start from the Middle）”** 铁律，选取游戏前中段（第 3 或第 4 关）核心循环 + 1 个特殊序列，将整关（或中小团队填满单一相机视锥体的 **Beautiful Corner**）打磨至 100% 发售终版品质（预期经历 `4~5` 轮迭代推倒，辅以纸质《按键速查表》完成 `>=7 名`外部素人零提示盲测）；
  5. **16 列宏观与认知总表“刻入岩石（Set in Stone）”**：将 Lemarchand 12 列宏观表与 Hodent 10 列引导表融合为覆盖**启动动态 Logo、全部前端菜单、全关卡、过场直至演职员表 Credits** 的 `unified_macro_chart.json`，并同步锁定 `visual_structure_manifest.json`（26D 视觉变量）与 `audio_spotting_manifest.json`。
- **`Gate G2`（`S1 -> S2` 绿灯门禁 或 `TERMINATED_KILL_GATE` 生死止损门禁）**：
  - [ ] `gym_metrics.lock.json` 已由 `A01/A05/A11` 三方联签锁死，跑通 **`FEEL-GATE-01..04`** 与 **`SYS-GATE-04`**（零 `temp*`、零默认环境、内置 `R`+`=` 一键重置热键、剔除未引用废资产瘦身打包）；
  - [ ] 避开开头的 `Vertical Slice / Beautiful Corner` 经 **`>= 7 名`外部纸巾式目标玩家零解释盲测**，确认 30 秒核心循环可读性（Legibility）与情感着陆（李克特期待均值 `>= 3.8`），并通过 Schell 八重过滤器（Lens `#15`）；
  - [ ] 16 列 `unified_macro_chart.json` 全序列零遗漏刻石；全部量产任务按 `{1, 2, 4, 8}h` 离散估时（`P1 40% / P2 30% / P3 30%` + `+15% Kicker`）且总估时 **$W_{\text{work}} \le T$**（通过 **`SYS-GATE-05`** 与 **`UX-GATE-02..04`** 静态编译）；
  - [ ] **团队自主生死止损裁决（Empower Team Kill-Gate）**：经无行政强权 Braintrust 诊断后，若历经 4~5 轮切片迭代核心乐趣仍不成立（或软测试 `CPI >> LTV`），由人类主创与团队果断触发 **`TERMINATED_KILL_GATE`** 砍掉项目并召开庆祝式复盘——以 10% 预研成本挽救后续 90% 量产宣发巨资与团队整年生命！

#### （3）`S2_PROD_NON_SEQUENTIAL_ALPHA`（非顺序四分位量产与技术彩排 Alpha 态 —— `1/3` 至 `~2/3` 周期）
- **生产与认知核心动作**：
  1. 换挡至每日三问站会（做了什么 / 计划做什么 / 暴露阻碍卡点 Blockers），整个量产期最多只保留 `1~2` 张受控局部机制重构王牌（Wildcards）；
  2. **反直觉四分位非顺序建造法则（Non-Sequential Quartile Build Order）**：
     - **`Q1` 第 1 顺位 —— `Act 2A`（第二幕前半段）**：承接垂直切片继续深耕核心与次级循环组合深度，免受新手教学干扰；
     - **`Q2` 第 2 顺位 —— `Act 1`（开篇与 FTUE 新手引导）**：此时团队已彻底吃透核心乐趣，按**先锁后钥 + 起承转合零致死做中学 + 条件谓词触发**与微软 **RITE**（首人暴露摩擦当场热修测第二人）打造惊艳开场；
     - **`Q3` 第 3 顺位 —— `Act 3`（终局高潮与结局）**：提前锁定大结局与终极 Boss 决战（联动 `CM-02 Music as Input`），彻底杜绝尾声工时耗尽烂尾；
     - **`Q4` 第 4 顺位 —— `Act 2B`（第二幕后半段 — 手风琴弹性缓冲区 Concertina Buffer）**：因开头与结局均已就位，`A02` 可根据剩余燃尽工时像拉手风琴一样从容收束或延展该段篇幅而毫发无伤！
  3. **战术偏离同心圆与防穿模永久命名打桩（Liz England "The Door Problem" Stubbing）**：每个新交互物动工前先由 `A11` 签发 `state_affordance_spec.json`；允许打入灰盒占位桩（Stubs），但必须 **① 精确匹配最终包围盒尺寸（偏差 `<=5%`）；② 预设非中心铰链旋转轴心（Pivot）配 2 帧防穿模简动画；③ 遵循功能颜色编码；④ 直接使用永久正式命名（如 `securityBlastDoor`，严禁 `tempDoor`）**；
  4. 启动每日夜间自动化冒烟测试（Smoke Test）、17 列 11 态 Bug 库、双步随机单页图标盲测与每周 `T-3..T+2` 纸巾式真人盲测流水线。
- **`Gate G3`（`S2 -> S3` Alpha“技术彩排”准出核查单）**：
  - [ ] **铁律 1 — 功能完备（Feature Complete）**：全部机制、AI、UI、至少 1 个可触发成就及所有高风险功能组合实体已实装跑通并具显式无效输入负反馈；即日起**物理封死新功能入口**，驳回一切“伪装成内容组（Content Groups）的新功能”；
  - [ ] **铁律 2 — 首尾全流程序列完备（Front-to-Back Sequence Complete）**：从启动动态 Logo、主菜单、全部关卡（至少真实尺度灰盒 + 防穿模 Stubs）、过场占位片到演职员表 **支持从头到尾一气呵成连续通关**，并已完成铺终版美术前的最后一次重大范围裁剪；
  - [ ] **铁律 3 — 认知合规的新手引导实装（FTUE Onboarding Gate）**：全部 `Priority 0/1` 机制已在黄金窗口（手游 `10m` / 主机 PC `1h`）按先锁后钥与零死亡做中学实装，通过 **`UX-GATE-02..04`**（单屏新组块 `<=3`、无相邻 `Difficult`、无双语音冲突、无自动消失弹窗）；
  - [ ] 全部自定义图标通过双步随机单页问卷（**`UX-GATE-06`**），游戏正式定名并完成主社交账号保护性注册。

#### （4）`S3_BETA_DRESS_REHEARSAL`（回归同心圆全内容完备与伦理一票否决 Beta 态 —— `2/3` 至 `~80%` 周期）
- **生产与认知核心动作**：
  1. **回归同心圆精细打磨**：全面替换所有灰盒与 TTS 占位桩为首版可出货终版美术、骨骼动画（Pre-Beta 完成 **Timing Lock**）、程序化 `SoundCue`、自适应配乐、VFX 与手柄 Haptics；
  2. 补齐全部外围交付物：前端全界面、多分辨率桌面/主机图标、启动器闪屏、商店图文、全套成就、法务清查无侵权诽谤的报备彩蛋，以及完整 IGDA Credits 与第三方许可证署名；
  3. 开展 **`8+ 名`（必含残障玩家）跨数日全流程测试（Playthrough）**，用 `FOG` 心流网格与三维遥测清剿锯齿难度断裂、无伤白嫖 Exploits 及**“唯一钥匙掉深井 + 单存档槽自动保存”式的软锁死胡同（Dead Ends）**。
- **`Gate G4`（`S3 -> S4` Beta“带妆彩排”与善意伦理准出核查单）**：
  - [ ] **100% 内容完备（Content Complete）与反偷渡审计**：全游戏所有关卡与外围资产达“万一明天发售也能出货”水准；`A12` 专项审计 `Class A Bug` 列表，**确认零“把尚未制作的缺失内容伪装成 `Class A Bug` 混过 Beta”的作弊项**（**`SYS-GATE-07`**）；
  - [ ] **全模态表现门禁通关**：**`FEEL-GATE-01..08`**（60fps 响应/零滑步/遮挡 `<=100ms`）、**`VIS-GATE-01..06`**（26D 视觉双图与 Eye-Trace）及音频前置门禁全绿，且软锁死胡同与恶性经济套利漏洞（**`SYS-GATE-03`**）清零；
  - [ ] **无障碍四大黄金默认项 100% 生效（`UX-GATE-08`）**：① 100% 全键位重映射+复位+长按转切换；② 字号可调且**字幕默认开启**；③ 色觉关键信息具备**形状/纹理双编码**（且零纯音频提示）；④ **多人公共语聊/文字聊天默认关闭（Opt-In）**且底层反毒性 3E 工程规则（无友伤/无堵门/无尾刀抢怪）生效（**`UX-GATE-09`**）；
  - [ ] **善意伦理与新兴技术安全一票否决（`UX-GATE-10` + `HITL` 签字）**：**八大暗黑模式 100% 清零**（零愧疚绑架、零付费保装备勒索、零恶性绝版 FOMO、零断签清零、零隐蔽 P2W、零造摩擦卖跳过券、零真钱/未成年可变比率开箱与复合扭蛋、零默认倒数自动续局）；`<25 岁`前额叶保护与离线休息激励就位；VR 模式锁死 `>=90 FPS` + 静止参考系 + 零 `>10s` 举臂；无护栏生成式 NPC 清零。

#### （5）`S4_POSTPROD_3WAVE_FREEZE`（后期医疗分诊、单变量平衡与三波次冻结态 —— 硬留总周期 `>= 20%`）
- **生产与认知核心动作**：
  1. 死守零加班纪律（周工时绝不越过 `50~55h` 生产力悬崖），以清醒脑力在“纸牌屋顶放最后两张牌”；实施医疗分诊式修 Bug（高风险全局缺陷最先攻坚，越近尾声只准局部低风险收敛）；
  2. **后期 50% 时间中点打磨硬锁死（50% Midpoint Polish Cutoff）**：过半瞬间彻底停止一切视觉美化与锦上添花打磨，后半程 100% 投入消缺与回归；
  3. **单次单变量数值平衡铁律（Single-Variable Balancing）**：严禁触碰 `gym_metrics.lock.json` 中的跳跃高度/移速空间参数；每次数值微调提交**绝对只允许修改 `1` 个平衡变量并附独立实测验证**，防止多变量并发改动导致因果归因失效；
  4. **三波次阶梯式写权限回收冻结（3-Wave Ramp-Off Freeze）**：
     - **`Wave 1`（内容资产冻结）**：`A06`（动画/VFX）、`A07`（美术/灯光）清零或经 `HITL` 签字关闭名下 Bug 后率先吊销写权限；`A08`（音频）在紧随视觉几何冻结后的专属错峰收尾窗口完成九步母带、全声景减法雕刻与连续盲听 LUFS 校准（通过 **`AUD-GATE-01..10`**）后同步冻结撤出；
     - **`Wave 2`（关卡与设计脚本冻结）**：`A03`、`A04` 清零关卡事件脚本、碰撞触发体、相机轨道与单变量平衡单后，吊销全部场景与配置表写权限；
     - **`Wave 3`（核心代码收官与全量 QA 回归）**：仅剩 `A05` 核心工程与 `A10/A12` 执行最后稳定性闭环。
- **`Gate G5`（`S4 -> S5` 候选发布准入核查单）**：
  - [ ] 后期时长占比 `>= 20%`、50% 中点停打磨与单次单变量平衡提交历史审计 100% 合规（**`SYS-GATE-07`**）；
  - [ ] `Wave 1 -> Wave 2 -> Wave 3` 阶梯写锁已全部落盘生效，`Showstopper / Class A / 高优 Class B` 缺陷清零，微小非体验级 `Class C` 单已由 `HITL` 资深主管逐单复核签字关闭；
  - [ ] 构建流水线已 **100% 物理剥离所有开发者 Debug 菜单、`R`+`=` 重置/无敌跳关作弊热键及屏幕 FPS 调试读数**（**`SYS-GATE-08`** 前置扫描通过）。

#### （6）`S5_RC_SOAK_CERT_GOLD`（浸泡烤机、十大平台认证与金盘终验态 —— "Going Silver to Gold"）
- **生产与认知核心动作**：
  1. **连续 `48~72h+` 浸泡烤机测试（Soak Tests）与“1 行代码归零”铁律**：在全目标硬件真机上对无 Debug 独立 RC 包执行连续 `48~72 小时`以上挂机与循环压力浸泡，监控内存碎片泄漏、句柄耗尽与偶发死锁；**在此期间一旦合入哪怕 `1 行` 代码或配置变更，`A02` 看门狗立即将烤机计时器强制重置为 `00:00:00` 并退回 `S4 Wave 3` 重跑全套回归！**
  2. **十大平台认证合规域（Sony TRCs / Xbox TCRs / Nintendo LotCheck）与分级终检**：逐域通过显示音画同步、存档热插拔断电保护、**手柄没电断连立即自动暂停弹窗 + 100% 平台专属按键商标图标**、多账户家长控制锁、Home 键待机数小时唤醒重连、断联网成就精准解锁、多语种 `3x` 零截断无占位符、IGDA 演职员与第三方字体/音效清白许可证、**ESRB / PEGI / IARC** 年龄分级证书及零调试残留核验。
- **`Gate G6`（`S5 -> S6` Gold Master 压盘上线核查单）**：
  - [ ] 同一 SHA-256 哈希锁定的独立 RC 包连续 **`>= 72 小时` 烤机零崩溃、零内存泄漏且期间代码提交数为 `0`**（**`SYS-GATE-08`**）；
  - [ ] 十大平台认证合规域自动化与真机核查单 100% 通过，正式取得第一方平台 Cert 放行令与各区域年龄分级证书，由 `HITL` 签发 **Gold Master**。

#### （7）`S6_LIVEOPS_AND_POSTMORTEM`（三明治复盘、休耕恢复与反倦怠长线运营态）
- **生产、组织与体验核心动作**：
  1. **宣发触点与三明治 SWOT 复盘（Postmortem）**：交付核心卖点前置与收尾（利用首因/近因效应）的实机预告片、同样过审过分级的试玩 Demo 与 `presskit()`；全学科召开遵循三明治法、对事不对人的 **SWOT Postmortem 复盘会**，连同全周期 `Decision_Log`（记录为何砍掉某特性防后人重踩废案）归档入组织知识库；
  2. **强制团队休耕期（Fallow Time）与跨项目 R&D 莫比乌斯环**：严防高强度收官后的“项目后抑郁（Post-Project Blues）”，强制兑现团队休假与自主工具链/实验原型 R&D 休耕窗口（下任总监已于前作 Alpha 期启动新作 `S0` 构思）；
  3. **长线 LiveOps 反倦怠与善意运营四大铁律**：
     - **周活动强度锯齿波（`1..5` Intensity Wave）**：按 `1 -> 2 -> 4 -> 3 -> 2 -> 5 -> 1` 波浪排布赛季活动强度，严禁周周拉满 `5` 级高压导致玩家与运营团队双双倦怠崩盘（`Kramarzewski [PAGE 380-381]`）；
     - **零绝版 FOMO 的可跨周堆叠周常通行证（Stackable Weekly Battle Pass）**：废除过期作废的逼肝日常与断签清零，周常挑战在整个赛季内自动累积堆叠供忙碌回流玩家按自身节奏完成，结合跨周回流 4 件套（前情提要、常驻情境键位、徘徊微提示、旧杂兵热身波谷）；
     - **以增强克制物替代直砍付费/热门角色（`Nerf by Contrast` + Data-Informed 混合研究）**：严禁对真钱直购价格做 A/B 测试；每次平衡补丁绑定成对玩法+商业假设，由定量漏斗（查 `What/Where`，盯防早期流失而非仅看留存老玩家的幸存者偏差）与定性抽样访谈（查 `Why`，补足冷门角色视听多汁反馈而非盲砍热门角色）交叉核验；
     - **防变化盲视引导**：每次赛季更新主菜单新入口或新 HUD 槽位，强制配齐动态闪烁高亮 + 专属音效突破 `80ms` 变化盲视（`Hodent [PAGE 53, 243]`）。

---

## 2. 级联不确定性依赖栈与液态设计池算法（Cascading Certainty & Liquid Backlog）

依据 **Sylvester Ch 13 `[PAGE 336-344]`**，`A02` 与 `A09` 将所有游戏子系统建模为依赖有向无环图 $G = (V, E)$。每个节点 $u \in V$ 的局部实证确定性 $c(u) \in (0, 1]$ 禁止由作者主观拍胸脯自评（防 McConnell 90% 过度自信偏误），严格由其客观测试验证状态唯一映射定标：

| 模块客观验证里程碑状态（`validation_status`） | 法定局部确定性定标值 $c(u)$ | 允许解锁的最高产能级别 |
| :--- | :---: | :--- |
| `0_PAPER_HYPOTHESIS`（纯文档/脑暴假说，尚无运行代码） | **`0.30`** | 仅限驻留液态池或投入 `<=3h` 极速证伪玩具原型 |
| `1_GREYBOX_SELF_TESTED`（胶囊体灰盒跑通且 Ring 2 探针初过） | **`0.65`** | 仅允许灰盒迭代与 TTS/口播占位，严禁正式美术 |
| `2_RITE_INTERNAL_PEER_TESTED`（跨组非本模块同行无提示跑通） | **`0.80`** | 允许编写模块化规格契约与防穿模永久命名 Stubs |
| `3_KLEENEX_BLIND_PLAYTEST_LANDED`（`>=6~7` 名外部纸巾素人盲测着陆，Likert `>=3.8`） | **`0.92 ~ 0.96`** | 解锁下游依赖层，允许进入同心圆终版视听资产精修 |

### 2.1 级联存活率传播与液态积压池自动升降级算法（`SYS-GATE-01` 核心内核）

```python
from typing import Dict, List, Set, Tuple

CERTAINTY_TABLE = {
    "0_PAPER_HYPOTHESIS": 0.30,
    "1_GREYBOX_SELF_TESTED": 0.65,
    "2_RITE_INTERNAL_PEER_TESTED": 0.80,
    "3_KLEENEX_BLIND_PLAYTEST_LANDED": 0.93,
}

CORE_FLOOR_LOCK_THRESHOLD = 0.90
PRODUCTION_UNLOCK_THRESHOLD = 0.50


def evaluate_dependency_stack_and_liquid_backlog(
    modules: Dict[str, dict],
) -> Tuple[Dict[str, float], List[str], List[str]]:
    """
    计算全图每个模块的级联确定性 P_survive(u) = Π_{v in Ancestors(u) U {u}} c(v)，
    自动将 P < 0.50 的高层模块降级冻结至无序液态设计积压池 (Liquid Design Backlog)。
    """
    memo_ancestors: Dict[str, Set[str]] = {}

    def get_all_ancestors(uid: str) -> Set[str]:
        if uid in memo_ancestors:
            return memo_ancestors[uid]
        anc: Set[str] = {uid}
        for dep in modules[uid].get("depends_on", []):
            anc |= get_all_ancestors(dep)
        memo_ancestors[uid] = anc
        return anc

    # 1. 检查不可约核心栈底 (Core Gameplay Floor) 是否全部盲测固化 >= 0.90
    core_floor_ids = [k for k, m in modules.items() if m.get("is_irreducible_core", False)]
    core_floor_solid = all(
        CERTAINTY_TABLE[modules[cid]["validation_status"]] >= CORE_FLOOR_LOCK_THRESHOLD
        for cid in core_floor_ids
    )

    cascading_p: Dict[str, float] = {}
    unlocked_greybox_or_prod: List[str] = []
    liquid_design_backlog: List[str] = []

    for uid, mod in modules.items():
        lineage = get_all_ancestors(uid)
        p_val = 1.0
        for vid in lineage:
            p_val *= CERTAINTY_TABLE[modules[vid]["validation_status"]]
        cascading_p[uid] = round(p_val, 4)

        # 栈底核心本身始终允许灰盒迭代；任何上层模块若栈底未固化或 P < 0.50，一律液化冻结！
        if mod.get("is_irreducible_core", False):
            unlocked_greybox_or_prod.append(uid)
        elif (not core_floor_solid) or (p_val < PRODUCTION_UNLOCK_THRESHOLD):
            liquid_design_backlog.append(uid)
        else:
            unlocked_greybox_or_prod.append(uid)

    return cascading_p, unlocked_greybox_or_prod, liquid_design_backlog
```

---

## 3. 双维硬预算联控算法（离散工时燃尽 $\times$ `<=3` 工作记忆组块与手风琴裁剪）

`LUDUS-HARNESS` 通过单一事实源 **`unified_macro_chart.json`（16 列融合主表）** 同时锁定研发团队的**零加班离散工时预算**与玩家的**大脑工作记忆认知预算**。

### 3.1 16 列融合主表（`unified_macro_chart.json`）逐列强类型契约与静态编译规约

将 **Lemarchand 12 列宏观设计表**（`Ch 17 [PAGE 147-153]`）与 **Hodent 10 列新手引导认知计划表**（`Ch 13 [PAGE 202-204]`）正交合一，构成全项目范围、节奏、工作记忆与工时裁剪的唯一宪法：

| 列序 | 字段键名（Schema Key） | 理论溯源 | 静态编译器（`A02 + A11`）强制断言规则 |
| :---: | :--- | :--- | :--- |
| `01` | `sequence_id_and_title` | Lemarchand Col 1 | 从 `Row_00_Studio_Bumpers`、前端无障碍菜单、全关卡/过场连续覆盖至 `Row_N_Credits`；过 `G2` 后总行数刻石锁死 |
| `02` | `build_quartile_batch` | Lemarchand Ch 22 | 枚举 `{Q1_Act2A, Q2_Act1_FTUE, Q3_Act3_Finale, Q4_Act2B_Concertina, UI_Frontend}`，强制驱动四分位乱序排产 |
| `03` | `location_and_time_of_day` | Lemarchand Col 2–3 | 绑定 `A07` 26D 视觉色彩剧本锚点与 `A08` 零死寂多层材质 Room Tone 底噪配置 ID |
| `04` | `player_autotelic_goal` | Hodent Col 3 (`WHY`) | **必须以手持手柄的玩家自目的性第一视角撰写**（如“夺回断桥逃生”），严禁写成“教玩家按 RB 投掷”的设计师视角 |
| `05` | `gameplay_elements_and_lock` | Lemarchand Col 6 + Hodent | 声明本段动词/机制及**前置“先锁后钥（Lock-before-Key）”痛点序列 ID**（先体验无该能力之不便，再授予新钥匙） |
| `06` | `emotional_sawtooth_beat` | Lemarchand + Hodent Ch 12 | 枚举 `{Mastery_Sweep, Tension_Climb, Boss_Peak, Downbeat_Rest}`；连续高压专注达 `30~40m` 强制插入休整波谷/过场 |
| `07` | `onboarding_priority_and_order` | Hodent Cols 5, 8 | 枚举 `{P0_Core_3Cs, P1_PrimaryLoop, P2_Secondary, P3_Advanced}` + 全局唯一教学序号 `tutorial_order` |
| `08` | `cognitive_difficulty_tier` | Hodent Cols 6–7 | 枚举 `{Easy, Moderate, Difficult}`；**按 `tutorial_order` 相邻两节点严禁同时为 `Difficult`**（触发 `UX-GATE-04` 阻断） |
| `09` | `wm_chunk_budget` | Hodent Ch 4 (`3~4` 块铁限) | 并发新信息组块列表及计数：**常规态硬锁 `<= 3`，高压战斗态硬锁 `<= 2`**（触发 `UX-GATE-02` 阻断） |
| `10` | `teaching_modality_and_spacing` | Hodent + Kramarzewski | `P0/P1` 强制 `Zero_Death_Doing`（`teach_by_death_risk == 0`）+ 起承转合拍号 `{Ki, Sho, Ten, Ketsu}` + 间隔复现目标行 |
| `11` | `story_and_narrative_beats` | Lemarchand Col 4 + Schell | **时间戳硬锁：`narrative_committed_at > tutorial_order_locked_at`**（严守 Story Stack，禁先写死剧本绑架教学序） |
| `12` | `characters_and_enemy_roster` | Lemarchand Col 5 + Anthropy | 参演 NPC 及异质敌群原型组合（至少 `>=2` 类正交职能混编，通过纯黑剪影防欺诈 `IoU <= 0.35`） |
| `13` | `mechanics_ui_affordance_ref` | Lemarchand Col 7 + Hodent | 强外键指向 `A11` 前置签发的 `state_affordance_spec.json`（无此卡物理锁死对应交互代码合入） |
| `14` | `audio_music_ducking_profile` | Lemarchand Col 8 + Stevens | 音乐强度锚点 $I \in [0,100]$、四层 LIFO 主混音栈预设及语音并发校验（**禁止剧情 VO 与异质教学弹窗重叠**） |
| `15` | `vfx_lighting_clarity_notes` | Lemarchand Col 9 + Gilland | 主路径引导光源方案、核心剪影遮挡 `<=100ms` 预算及**零正红色非威胁过载**核验位 |
| `16` | `task_schedule_and_load_bearing` | Lemarchand Col 12 + Ch 19 | 绑定 `{1, 2, 4, 8}h` 任务 ID 组、优先级 `{P1, P2, P3}` 及布尔承重墙标记 `is_load_bearing`（`false` 项供超支优先划除） |

### 3.2 双维超支自动预警与手风琴删除线裁剪算法（Dual-Budget Auto-Pruning）

```python
from typing import List, Dict

VALID_DISCRETE_HOURS = {1, 2, 4, 8}
MAX_WEEKLY_HOURS_NO_CRUNCH = 40.0  # 严禁触碰 Lemarchand 50-55h 生产力悬崖


def run_dual_budget_compiler_and_pruner(
    macro_rows: List[Dict],
    tasks: List[Dict],
    elapsed_days: int,
    total_sprint_days: int,
) -> Dict[str, List[str]]:
    """
    同时执行：(A) 玩家工作记忆与引导曲线编译检查；(B) 剩余工时对角外推与 P3/P2 非承重删除线裁剪。
    """
    compile_errors: List[str] = []
    pruned_task_ids: List[str] = []

    # --- 维度 A：玩家认知预算静态编译 (Hodent <=3 WM Chunks & Onboarding Rules) ---
    tut_nodes = sorted(
        [r for r in macro_rows if r.get("tutorial_order") is not None and not r.get("strikethrough_cut")],
        key=lambda x: x["tutorial_order"],
    )
    for r in macro_rows:
        if r.get("strikethrough_cut"):
            continue
        cap = 2 if r.get("is_active_combat_beat") else 3
        if r["wm_chunk_count"] > cap:
            compile_errors.append(f"UX-GATE-02_WM_OVERLOAD: {r['sequence_id']} 组块数 {r['wm_chunk_count']} > {cap}")
    for prev_n, curr_n in zip(tut_nodes, tut_nodes[1:]):
        if prev_n["difficulty"] == "Difficult" and curr_n["difficulty"] == "Difficult":
            compile_errors.append(
                f"UX-GATE-04_DIFFICULTY_JAM: {prev_n['sequence_id']} 与 {curr_n['sequence_id']} 连续两个 Difficult 教学！"
            )

    # --- 维度 B：生产离散工时与对角速率燃尽外推 (Lemarchand Burndown Strikethrough Protocol) ---
    for t in tasks:
        if t["initial_hours_est"] not in VALID_DISCRETE_HOURS:
            compile_errors.append(f"SYS-GATE-05_ILLEGAL_GRANULARITY: 任务 {t['task_id']} 估时必须属于 {{1,2,4,8}}h")

    initial_total = sum(t["initial_hours_est"] for t in tasks)
    remaining_total = sum(t["work_hours_remaining"] for t in tasks if not t.get("strikethrough_cut"))

    if elapsed_days > 0 and remaining_total > 0:
        burn_velocity_per_day = (initial_total - remaining_total) / float(elapsed_days)
        days_left = total_sprint_days - elapsed_days
        projected_overrun_hours = remaining_total - (burn_velocity_per_day * days_left)

        if projected_overrun_hours > 0:
            # 优先从 Q4: Act 2B 手风琴缓冲区及非承重 P3 -> P2 任务加删除线置 0（严禁删行或加班！）
            cut_candidates = sorted(
                [
                    t for t in tasks
                    if not t.get("strikethrough_cut")
                    and t["work_hours_remaining"] > 0
                    and not t.get("is_load_bearing", False)
                    and t["priority"] in ("P3", "P2")
                ],
                key=lambda x: (
                    0 if x.get("quartile_batch") == "Q4_Act2B_Concertina" else 1,
                    0 if x["priority"] == "P3" else 1,
                    -x["work_hours_remaining"],
                ),
            )
            hours_shaved = 0.0
            for cand in cut_candidates:
                if hours_shaved >= projected_overrun_hours:
                    break
                hours_shaved += cand["work_hours_remaining"]
                cand["strikethrough_cut"] = True
                cand["work_hours_remaining"] = 0
                pruned_task_ids.append(cand["task_id"])

    return {"compile_errors": compile_errors, "strikethrough_pruned_tasks": pruned_task_ids}
```

---

## 4. 17 列 11 态 QA 缺陷状态机与每周 `T-3..T+2` 纸巾式盲测 × 3D 遥测流水线

### 4.1 17 列标准缺陷库与 `Claim_fixed` 严格分权 11 态状态机（`SYS-GATE-07`）
- **17 列强制强类型结构（`Lemarchand Ch 27 [PAGE 244-248]`）**：
  `01. bug_number` | `02. submitted_at` | `03. standalone_build_id`（**严禁编辑器 PIE 裸测提单**） | `04. summary` | `05. class_severity` (`{Showstopper, A, B, C, Comment}`) | `06. priority` (`{1, 2, 3}`) | `07. category_13_disciplines` | `08. expected_vs_actual_description` | `09. engine_3d_location_xyz` | `10. reproducibility` (`{Always, Sometimes, Rarely, Seen_once}`) | `11. steps_to_reproduce` | `12. script_involved` | `13. assigned_to` | `14. status_11_enum` | `15. attachments_uri` | `16. conversation_notes` | `17. resolution_notes`。
- **绝对修复优先级铁律**：
  $$\texttt{Showstopper (全员停手即刻抢修)} \succ \texttt{A1} \succ \texttt{A2} \succ \mathbf{\texttt{A3} \succ \texttt{B1}} \succ \texttt{B2} \succ \texttt{B3} \succ \texttt{C1..C3}$$
  （`Comment` 类体验建议单不进代码缺陷队列，独立路由至 `A01/A11` 评估。）

```mermaid
stateDiagram-v2
    [*] --> New: "A12/A10 基于独立打包 Build 提单 (附 xyz 坐标与最小复现步序)"
    New --> Acknowledged: "Ring 0/学科分配责任 Author"
    Acknowledged --> Request_information: "复现证据不足退回 A12 补录屏/堆栈"
    Request_information --> Acknowledged: "A12 补齐证据重派"
    Acknowledged --> Unable_to_reproduce: "按步序未复现 (交 A12 在干净测试机二次核验)"
    Acknowledged --> Duplicate: "归并绑定既有主单号"
    Acknowledged --> Claim_fixed: "Ring 1 Author 提交修复 (ACL 物理禁止直标 Fixed!)"
    Claim_fixed --> Fixed: "A12 在下一版全新独立 Build 上回归验证通过"
    Claim_fixed --> Fix_failed: "A12 回归仍复现 -> 追加 Notes 打回重修"
    Fix_failed --> Claim_fixed: "Ring 1 二次修复重提"
    Fixed --> Reopened: "后续迭代发生回归死灰复燃 (自动提级排期)"
    Reopened --> Acknowledged: "优先分派回归抢修"
    Acknowledged --> Closed_cant_fix: "仅限 HITL 人类资深主管私钥签名豁免低影响 C 类单"
    Acknowledged --> Closed_wont_fix: "仅限 HITL 人类资深主管私钥签名豁免非体验级微小项"
```

### 4.2 每周 `T-3..T+2`“纸巾式（Kleenex）”外部真人盲测 × 3D 遥测七步闭环流水线
融合 Naughty Dog 21 轮周度盲测（`Lemarchand Ch 24–26 [PAGE 208-241]`）、Epic 假设演绎用研（`Hodent Ch 14–15 [PAGE 214-238]`）与 Schell WUBALEW / `FFWWDD` 六问（`Schell Ch 28 [SECTION 37]`），量产期（`S2`–`S3`）每周严格按以下无污染时序循环运转：

| 时间锚点 | 主责角色 | 标准化执行动作与防污染硬纪律 | 法定产出工件与下游流向 |
| :--- | :---: | :--- | :--- |
| **`T - 3 Days`（周二）** | `A05` + `A10` + `A12` | 冻结打包独立可执行 **`Safety Build`（安全兜底包）**；跑通夜间冒烟测试与 42 道门禁；在物理隔离测试机人工打开遥测日志文件核验字段存活（严防换人未重启会话串味或静默断流） | 验明零阻断的 `Safety_Build_wN` 预装上机兜底 |
| **`T - 1 Day`（周四）** | `A11` + `A12` | 锁定本周可证伪 `H1 / H0` 假设对；部署 `OBS + Nohboard 按键叠层 + Snaz 本地时钟` 与一分二监听耳机；印制纸质《按键速查表》与已知死锁应急《书面提示卡》；编译单维无诱导问卷（**人口/品类画像题强制置于最后一页防内隐刻板印象威胁**） | `playtest_protocol_wN.md` |
| **`T - 0 Morning`（周五开场）** | `HITL` 非本组外部主持 | 招募 **`6~10` 名从未接触过本作的一次性“纸巾式（Kleenex）”外部目标玩家**（`S3` Beta 期必含残障玩家）；隔板物理隔离防偷看；**逐字宣读标准接待脚本**（申明测游戏非测人、**全程绝对零口头帮助**、告知光敏/VR/内容预警并签署录像遥测知情同意） | 全体受试者零等待同步启动会话 |
| **`T - 0 Session`（试玩观察）** | `A12` / 观察员 | **严守肩后绝对静默铁律**（不提示、不叹气、被问只答 `"Sorry, I can't answer that"`）；按 **`FOG` 心流网格（专注 `0-4` / 愉悦 `0-3` / 挫败 `0-3`，铭记面无表情=深度专注而非无聊！）** 记录**纯客观行为时间戳**（只准记 `"在合成台停留 85s"`，严禁主观脑补写 `"看不懂合成"`）；RITE 窄模块可在首人卡死后热修测下一位 | 同步落盘客观行为编码流、录屏切片与三维坐标遥测日志 |
| **`T - 0 Debrief`（结束瞬间）** | 受试者 $\to$ 外部主持 | **放下手柄瞬间、在发生任何口头闲聊前**，立即独立填写李克特五点量表（难度题锚定 `3.0 = Just right`）；随后开展 `<=4 人` 漏斗式离场访谈或独处视频告解室（Video Closet），按顺序追问 **`FFWWDD` 六问**（`Frustrating -> Favorite -> Wanted -> Wand -> Doing -> Describe`）；**VR 测试强制留足 `>= 45 分钟` 生理恢复期**方可放行离开 | 原始问卷矩阵（自动核算 `GROUP AVERAGE / MEDIAN / DELTA FROM LAST TEST`）与访谈实录 |
| **`T + 1 Day`（周一聚合）** | `A12`（定量×定性结对） | 自动渲染 ① **检查点重试表（`Mean` 或 `Median > 6 次`自动标红告警）**；② **个体进度扇形发散图（Progression Fan-Out Graph）**；③ 引擎场景内 **`3D Bad Jumps` 原地无效起跳红球簇 `(x, y, z)`**；将定量 `What & Where` 与录屏/`FFWWDD` 定性 `Why` 逐点缝合（严禁单报均值掩盖方差，剔除 `Alt+F4` 漏埋点伪通关率） | 签发周度健康度快照 `weekly_rollup_contract.json` 与 `diagnostic_tickets.json` |
| **`T + 2 Days`（周二排期）** | `A01` + `A02` + Ring 1 | 严格按公理 `A06` **`Step 1: 先修程序/碰撞 Bugs -> Step 2: 再修视听清晰度/打光保护色/假可供性/混音掩蔽 Content -> Step 3: 最后动机制与教学顺序 Design`** 派入下一轮 `{1,2,4,8}h` 冲刺表（绝不允许怪玩家“玩法不对”，也绝不允许未排除前两步就乱改核心跳跃参数或盲砍热门职业） | 闭环合入下周 `Safety Build`，追踪下轮 `Likert Delta` 正向爬升 |

### 4.3 周度纸巾式盲测 × 3D 空间遥测标准聚合契约范例（`weekly_rollup_contract.json`）

```json
{
  "rollup_id": "W18_S2_KLEENEX_PLAYTEST_ROLLUP",
  "safety_build_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "kleenex_participant_count": 8,
  "hypothesis_tested": {
    "H1": "采用先锁后钥与地面蓝光导线的 Act1_Bridge_02 可使 >=7/8 新手在零文字弹窗下 45s 内自主触发磁力抓钩",
    "H0": "无文字弹窗下玩家在断桥边缘徘徊 >45s 或坠崖重试 >3 次",
    "verdict": "H1_CONFIRMED (7/8 玩家中位耗时 24.5s 零死亡通过)"
  },
  "pre_talk_likert_5pt_summary": {
    "overall_enjoyment":    { "mean": 4.13, "median": 4.0, "iqr": 0.5, "delta_from_w17": "+0.28" },
    "perceived_difficulty": { "mean": 3.12, "median": 3.0, "target_anchor": 3.0, "delta_from_w17": "-0.15" },
    "control_clarity":      { "mean": 4.25, "median": 4.5, "iqr": 0.5, "delta_from_w17": "+0.50" }
  },
  "fog_flow_grid_medians": { "focus_0_to_4": 3.5, "enjoyment_0_to_3": 2.5, "frustration_0_to_3": 0.5 },
  "telemetry_red_flags": [
    {
      "checkpoint_id": "CP_ACT2A_FOUNDRY_03",
      "attempts_mean": 6.8,
      "attempts_median": 6.5,
      "alert_reason": "EXCEEDS_LEMARCHAND_6_ATTEMPTS_THRESHOLD",
      "bad_jumps_3d_red_spheres_cluster": { "center_xyz": [142.0, 11.2, -45.6], "count": 29 },
      "triage_action_routed": "STEP_2_CLARITY_CONTENT -> 熔炉背景蒸汽白雾遮挡抓边达 220ms (>100ms 预算)，派 A06 削减粒子浓度，严禁改跳跃高度"
    }
  ]
}
```

---

## 5. 十二大高频研发失效场景自动熔断与自愈剧本（Failure Mode Playbooks `FM-01` ~ `FM-12`）

当多 Agent 研发流水线出现偏离第一性原理的危险苗头时，`ludus_harness_cli.py` 与 Ring 2/Ring 3 自动触发以下确定性熔断与自愈恢复动作：

| 剧本编号 | 经典研发失效症状（Failure Symptom） | 根因诊断与原典定性 | Harness 自动熔断条件与确定性自愈恢复动作 |
| :---: | :--- | :--- | :--- |
| **`FM-01`** | **巨石僵尸 GDD 综合症**：`S0/S1` 连续产出长篇设定文档却无配套独立可玩 Build | Schell Lens `#102` GDD 神话；Lemarchand Ch 9 | 检出单篇规格 `> 5` 页无运行包 $\implies$ 立即锁死文档目录写权限，强制切回 `<=1h` 玩具原型循环 |
| **`FM-02`** | **过早铺量级联返工**：3Cs 标尺未锁死或栈底 $c < 0.90$ 时上层关卡/高精度美术已并发施工 | Sylvester $P=\prod c_i$ 坍塌；Lemarchand Ch 9 | `SYS-GATE-01` 检出 $P < 0.50$ $\implies$ 自动挂起高层工单退回 `liquid_design_backlog.json`，算力重聚焦栈底 |
| **`FM-03`** | **线性先做第 1 关教程报废**：量产首周团队一头扎进序章新手关，随机制微调反复推倒重做 | Lemarchand Ch 22 乱序铁律；Kramarzewski Ch 3 | `A02` 拦截 `S2` 首批次 `Act 1` 排单 $\implies$ 强制重排为 `Q1: Act 2A -> Q2: Act 1 -> Q3: Act 3 -> Q4: Act 2B` |
| **`FM-04`** | **穿模门与 `temp*` 债务爆炸**：中后期换终版门/桥模型时卡死走廊角色碰撞或引用丢失崩溃 | Liz England 门的问题；Lemarchand Ch 13/29 | `SYS-GATE-04` 拒绝合入无铰链旋转轴心、包围盒偏差 `>5%` 或带 `temp*` 前缀的任何灰盒 Stub |
| **`FM-05`** | **双语音冲突与文字墙劝退**：边播过场剧情语音边弹多行文字教学框，新手直接跳过随后卡关 | Hodent fMRI 双任务次可加性 `>50%` 语言脑区暴跌 | `UX-GATE-03` 扫描时间轴并发重叠即阻断构建 $\implies$ 拆分为静默安全空间“先锁后钥”零致死做中学 |
| **`FM-06`** | **把假可供性/掉帧误诊为玩法太烂**：玩家抱怨“跳不过去、枪太飘”，团队慌忙乱改底层物理参数 | Sylvester 吊桥误归因；Lemarchand `Bug->Content->Design` | `A12` 调取 `3D Bad Jumps` 红球与 60fps 帧日志 $\implies$ 锁定 `gym_metrics.lock.json`，派 `A07/A06` 修打光与遮挡 |
| **`FM-07`** | **单看选取率盲砍热门角色**：遥测显示某武器使用率 `65%`，Agent 企图一刀砍废其伤害引发众怒 | Hodent 遥测谬误 `[PAGE 237]`；Kramarzewski `Nerf by Contrast` | `SYS-GATE-07` 拦截无定性 `Why` 削弱单 $\implies$ 优先排查冷门武器是否缺多汁音效/特效，或增强克制流派 |
| **`FM-08`** | **燃尽落后诱发加班死亡行军**：工时预测超出里程碑，企图拉长周工时至 `60h+` 硬扛范围 | Lemarchand `50~55h` 生产力断崖 `[PAGE 128]` | `A02` 锁死 `40h/周` 硬上限 $\implies$ 自动对 `Q4: Act 2B` 手风琴段与非承重 `P3/P2` 任务加删除线置 `0` |
| **`FM-09`** | **占位音乐依恋综合征（Temp Love）**：预研塞入好莱坞商业成曲占位，后期全员排斥原创正式配乐 | Marks Ch 7/8/15 管线四大灾难 `[PAGE 285, 541]` | `AUD-GATE-02` 哈希拦截一切外部商业曲入库 $\implies$ 强制替换为口播动作词/TTS 桩或 `<=12` 音色原创草稿 |
| **`FM-10`** | **高射速混战声道雪崩吞没关键语音**：加特林+爆炸瞬间占满声道，Boss 大招预警对白被底层静默丢弃 | Stevens Ch 2/6 声道爆炸与六级裁剪 `[PAGE 316, 363]` | `AUD-GATE-06/08` 强制 `>=600 RPM` 改循环结构、刚体碰撞 `0.3s>4` 聚合并在 `500-4kHz` 挖 `-12dB` 凹槽保 Tier 1 |
| **`FM-11`** | **前两关早熟耗尽视觉对比极值**：开篇即满饱和互补色+强对角线+手持狂晃，致终局高潮审美麻木 | Block Ch 2/10 双图同构与 26D 常数锁 `[SECTION 9, 18]` | `VIS-GATE-01` 拦截 $I < 90$ 早熟对比峰值 $\implies$ 强制锁死 `21-23` 项视觉常数，按关卡阶梯释放对比度 |
| **`FM-12`** | **临发版微改 1 行代码带崩主机 Cert**：RC 期随手合入小补丁未重跑 `72h` 烤机或漏删 FPS 读数遭平台拒审 | Lemarchand Ch 33 烤机归零与十大 Cert 域 `[PAGE 287-291]` | `SYS-GATE-08` 检测到 diff 瞬间将 `72h` 烤机时钟清零，并全量复跑 Debug 宏剥离与 TRC/TCR 合规扫描 |

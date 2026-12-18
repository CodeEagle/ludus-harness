# LUDUS-HARNESS v2.0：从“被动底线合规”到“自驱爆款进化与商业级多模态美术工坊”
## (`05_AUTONOMOUS_HIT_EVOLUTION_AND_COMMERCIAL_ART_FOUNDRY.md`)

> **版本演进背景（v1.0 实战复盘教训）**：
> 在《苍穹折跃：天穹铁砧》首轮（`v1.0`）实战中，尽管系统 `100%` 通过了基于 13 本经典专著推导的 42 道符号与可读性门禁（`对比度 10.85:1`、`77.02s 正常通关`、`零报错`），但暴露出了所有一代 AI Game Harness 共有的**两大根本性结构缺陷**：
> 1. **“程序员几何 Demo 美术”与古德哈特指标作弊（Goodhart's Law on Art Gates）**：让 Coding LLM 用 `Canvas 2D moveTo/lineTo/ellipse` 手敲顶点画画，产出“深蓝纯色底 + 4 个半透椭圆云 + 5 个平涂棕色 V 字折线敌机 + 1px 网页圆角细线框 UI”。这套简陋画面居然完美通过了 Bruce Block 的 `明度亲和 <=1/3` 与 `对比度 >=4.5:1` 数学校验（实测 `flat_solid_rows = 69`、`luma_dr = 33.5/255`、`sobel_p90 = 4.76`）。
> 2. **“踢一步走一步”的被动最小合规（Minimum-Effort Satisficing vs Autonomous Genre Mastery）**：13 本教材只定义了跨品类的**防错底线（Floor）**，没有定义品类线上爆款的**爽感与内容天花板（Ceiling）**。当需求只写“吃到强化、躲避弹幕”时，Agent 仅用单一黄色胶囊直线弹应付，没有主动解构飞行射击爆款必修的**多流派武装拓扑进化**与**多运动学弹幕谱系**，更没有在内部自我推翻迭代，交出第一版灰盒就停步等待人类指正。

---

## 1. 核心架构升级总览（五大新增自驱与工业美术引擎）

```mermaid
flowchart TD
    Brief["用户原始简短需求 (e.g. 做一款竖屏飞机射击)"]
    R05["Ring 0.5 品类爆款自驱深挖环 (Agent 00: 自动锚定 Top-3 商业爆款 -> 强制扩写武装进化树 + 6 系弹幕谱系 + 反 Demo 必达清单)"]
    R3A["Ring 3A 多模态商业美术工坊 (禁绝代码手敲几何主美术! Golden Mockup -> Nano Banana/SD 生图 -> 自动抠图去边 -> 2D 法线与发光遮罩烘焙 -> 9-Slice 游戏 UI 徽章)"]
    R3B["Ring 3B WebGL2 五层光学合成栈 (高空斜向落影 + 2D 法线动态点光源 + Dual-Kawase HDR Bloom + 热浪折射 + 掉甲黑烟抛壳微粒子)"]
    R1["Ring 1 多流派弹道与部位破坏仿真核 (3 系主副武装拓扑质变 + 6 类运动学弹幕 + 局部断翼废武机制)"]
    R4B["Ring 4B 反平庸审美与内容丰度门禁 (CV 像素纹理熵/单精灵色阶审计 + 反网页框检测 + 锚定真实爆款截图的失忆 VLM 毒舌总监 >= 8.0/10)"]
    Ratchet{"自驱棘轮闭环 (严禁 Round 1 直出! 未达爆款线自动生成返修工单推翻重做)"}
    Ship["商业级成品交付人类"]

    Brief --> R05
    R05 --> R1
    R05 --> R3A
    R3A --> R3B
    R1 --> R3B
    R3B --> R4B
    R4B --> Ratchet
    Ratchet -->|"Score < 8.0 或 检出几何占位符/单调弹道 (自动自驱迭代 Round 2..N)"| R05
    Ratchet -->|"全部爆款特性勾齐 + CV 纹理熵达标 + VLM 审美 >= 8.0"| Ship
```

---

## 2. Upgrade 1：`Ring 0.5` 品类爆款自驱深挖协议（消灭“踢一步走一步”）

任何简短需求进入 Harness 后，**严禁直接下发编码**。新增 **`Agent 00: Autonomous Genre Hit Deconstructor（品类爆款解构与纵深扩写总监）`**，必须在零人工提示下自动执行 **`Benchmark -> Expand -> Self-Grill`** 三步协议：

### 2.1 自动锚定真实线上商业爆款标杆（Top-Grossing Benchmark Anchoring）
Agent 00 必须显式列出当前品类线上火爆的 3 款商业级标杆并拆解其核心卖点。例如竖屏街机射击自动锚定：
1. **《傲气雄鹰 Sky Force Reloaded》**：写实重工金属 PBR 质感、多层海岛峡谷地貌、500 米高空斜向云影/机身落影、重型物理抛壳与爆炸冲击波；
2. **《雷霆战机 / 1945 Air Force》**：强烈的“吃道具火力暴走视觉奇观”——从初期双发机炮一路进化为全屏折跃激光网 + 侧翼尾烟追踪导弹群 + 环绕浮游光刃；
3. **《怒首领蜂 / Danmaku Unlimited 3》**：高辨识度的复合几何弹幕谱系（快慢交错、封路与诱导并存）、高风险贴脸擦弹超载与首领部件逐块剥离破坏。

### 2.2 强制自动扩写《品类纵深内容矩阵（Mandatory Depth Matrix）》
无需用户在 Prompt 里提“子弹要多样化”，`DEPTH-V2-01 / 02` 门禁在 Schema 层硬性规定：
- **己方武装必须具备 `>= 3` 条异构物理流派 + `4` 阶拓扑质变（禁止“同款直线子弹加粗/加列”充数！）**：
  1. **动能速射散射系（Kinetic Gatling / Twin-Vulcan）**：高频锥形曳光弹流、机翼退壳微粒子、命中装甲爆出切向金属火星；
  2. **能量贯穿/链式折射系（Refraction Plasma Beam / Arc Tether）**：零飞行时间连续高能纤芯主束，或在敌机编队间自动弹跳的紫电折跃电弧，带持续熔毁焦痕；
  3. **重火曲率制导/浮游切割系（Curved Micro-Missile Swarm / Orbital Blades）**：从机身两侧先向外弹出再拉出弧形白烟尾迹追踪敌机弱点的微型飞弹群，以及环绕切碎贴身小型弹的浮游光刃。
- **敌方弹幕必须覆盖 `>= 6` 类正交运动学与视觉造型谱系（Danmaku Kinematic Taxonomy）**：
  1. `AIMED_HIGH_SPEED_NEEDLE`（自机狙高速锐角针弹：迫使玩家节奏性微移切返）；
  2. `DECEL_ACCEL_PETAL_RING`（二段变速花瓣/星环弹：初速极快展开后悬停慢漂，形成空间迷宫）；
  3. `SPLITTING_CLUSTER_ORB`（可击破/定时分裂子母能量球：大体积慢速母弹在中场炸裂为星形子弹，玩家可提前集火打爆清路）；
  4. `SINUSOIDAL_WHIP_STREAM`（正弦蛇行弹链/螺旋鞭：封锁横向逃逸走廊）；
  5. `CROSS_LATTICE_BOOMERANG`（斜向交叉晶格弹 / 延时折返镖：制造前后双向空间压迫）；
  6. `TELEGRAPHED_CORRIDOR_BEAM`（预瞄激光切割墙：强制大范围换区机动）。

---

## 3. Upgrade 2：`Ring 3A` 多模态商业美术工坊（彻底禁止代码手敲几何主美术）

### 3.1 介质分离铁律（The Anti-Polygon-Coding Mandate）
- **硬性禁令**：严禁任何工程 Agent 使用 `Canvas 2D` 的 `lineTo / arc / ellipse / fillRect` 直接拼凑主角战机、敌机编队、首领母舰、地貌环境或主标题框（仅允许用程序绘制动态激光束流、平滑尾迹带与物理粒子火花）。
- **标准资产生产流水线（Multimodal Asset Foundry Pipeline）**：
  1. **Step 1 — 视觉圣经与首屏黄金靶标（Style Bible & Golden Target PNG）**：
     先由 `Art Director Agent` 调用多模态生图工具（`image-generator` Nano Banana / Diffusion Pipeline）生成 1 张**真商业爆款精度的实机首屏靶标图**，锁死全局唯一主光源矢量（默认左上 `315°` 仰角 `55°`）与 32 色和谐 LUT。
  2. **Step 2 — 正交精灵与多层无缝地景生图烘焙（Sprite & Seamless Tile Synthesis）**：
     - 独立生成主角 4 阶形态、6 类敌机、巨型母舰本体与独立可破坏翼舱/炮塔的高精俯视原画（金属倒角、装甲刻线、座舱玻璃高光、散热口辉光）；
     - 生成 3 层无缝循环竖向视差地景（底层：深海珊瑚礁/海岸悬崖基地/工业峡谷水道；中层：跨海钢铁大桥/高架船闸/雷达阵列；上层：带体积明暗交界线的半透明积雨云层）。
  3. **Step 3 — 自动亚像素抠图、去白边与 2D 法线/发光图烘焙（Auto-Matting & PBR Map Derivation）**：
     - 自动移除背景并执行边缘色彩净化（Alpha Defringe，消除廉价抠图白边）；
     - 从明度与边缘结构自动推导 **2D 法线贴图（`_n.png`）** 与 **自发光高光遮罩（`_e.png`）**；
     - 自动计算紧致碰撞多边形与像素中心锚点，打包为高清 `SpriteAtlas`（若目标环境要求单文件离线 `.html`，则在构建期将压缩后的 WebP/PNG 图集内联进资源段，实现“单文件离线运行 + 真商业级美术资产”双赢！）。
  4. **Step 4 — 游戏化斜切装甲 UI 与主视觉徽章（Diegetic Game Chrome vs Web SaaS Box）**：
     - 封杀网页圆角细线框与系统默认字体直铺；生成带立体金属质感与能量流光的 **主视觉艺术字 Logo**、**9-Slice 机甲仪表盘边框**、**分段液态能量槽** 与 **高冲击力连击/勋章动态字效**。

---

## 4. Upgrade 3：`Ring 3B` WebGL2 五层商业 2D 光学合成栈

所有 2D 商业爆款的高级感均来自**层间光学交互**而非静态贴图堆叠。`Ring 3B` 提供标准化 WebGL2 渲染器内核：
1. **Layer 1 — 海拔偏移柔和落影（Altitude Drop-Shadows）**：根据飞行高度 `altitude` 将机体 Alpha 轮廓投射到地景与下层云面上（偏移 `(+20px, +26px)` + 高斯软化 `alpha=0.42`），瞬间剥离背景与战斗层，消除“贴纸感”；
2. **Layer 2 — 2D 法线动态点光源照明（Normal-Mapped Dynamic Point Lights）**：最多 32 个实时动态点光源（聚束激光口、大型等离子球、爆炸中心、炽热晶核），根据精灵法线贴图实时照亮邻近机翼折面与水面波纹；
3. **Layer 3 — Dual-Kawase 多级降采样真 HDR Bloom**：仅提取 `Emissive Mask` 与高能弹芯做 4 级 Mip 柔和溢光叠加，既让弹幕璀璨夺目，又保持暗部地景深邃干净；
4. **Layer 4 — 屏幕空间冲击波/热浪 UV 折射（Screen-Space Heat Distortion）**：首领蓄力环、技能棱镜场边缘与重机殉爆产生径向折射波纹；
5. **Layer 5 — 持久战损与微粒子物理层**：机炮金色抛壳、断翼黑烟火苗拖尾、水面激波与焦痕贴花。

---

## 5. Upgrade 4 & 5：反古德哈特审美门禁（`CV + Blind VLM`）与三轮自驱棘轮闭环

### 5.1 定量反 Demo 像素与深度门禁（`commercial_art_and_depth_gate.py`）
- **`ART-V2-01 [反平涂几何占位符]`**：全图死平纯色行 `flat_solid_rows <= 5`；全图明度动态范围 `luma_dr_p95_p05 >= 90.0`；高频微纹理边缘 P90 `sobel_p90 >= 12.0`；量化色彩簇丰富度 `color_clusters >= 24`。
- **`ART-V2-02 [反网页 SaaS 细线框 UI]`**：扫描首屏顶/底部横幅区域，若检出水平单像素纯色细线框占比过高且缺乏材质纹理梯度，直接判定 `WEB_SAAS_CARD_UI_DETECTED` 阻断！
- **`DEPTH-V2-01 / 02 [武装流派与弹幕谱系深度门禁]`**：强制校验玩家武装异构流派数 `>= 3`、每阶拓扑升级标记为真，敌弹运动学类别数 `>= 6`。
- **`VLM-TASTE-GATE [锚定商业爆款的失忆多模态毒舌评审]`**：将实机四帧与 3 张商业爆款基准图匿名并排送入独立 VLM 评审，凡检出“基础几何多边形飞机 / 网页框 UI / 无落影无辉光贴纸感 / 单一重复子弹”一律封顶 `3.0 / 10`；必须 `>= 8.0 / 10` 方可放行。

### 5.2 严禁首版直出的三轮自驱棘轮（`AUTONOMY-V2-01: No-First-Draft-Delivery`）
- **Round 1（灰盒机制验证版 `v0.1`）**：默认锁定 `INTERNAL_ONLY`，自动触发 `Self-Critique Director` 挑出至少 3 项审美短板与 3 项玩法深度短板；
- **Round 2（多模态资产替换 + 武装/弹幕生态扩充 `v0.2`）**：接入生图图集、WebGL2 五层光影与 3 系武装 / 6 系弹幕；
- **Round 3（微观打击感、音效混音与可读性终审 `v1.0`）**：通过全部 `CV + Depth + VLM >= 8.0` 门禁后，才正式呈交人类用户。

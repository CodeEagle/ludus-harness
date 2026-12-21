# AGENTS.md — LUDUS-HARNESS 研发与迭代宪法

所有参与本仓库（`ludus-harness`）开发、审计、门禁编写或基于本 Harness 制作游戏的 Agent，**必须严格遵守以下不可违背的工程铁律**。

---

## 铁律一：严禁为特例 / 特定游戏写优化（Zero Game-Specific Hacks）

1. **禁止特例补丁污染通用内核**
   - 凡涉及 `design_v2/runtime/`（通用运行时套件）、`design_v2/verifiers/`（通用门禁）、`design_v2/foundry/`（通用资产工具）及通用提示词规范的改动，**严禁针对某一款具体游戏写特判或硬编码补丁**。
   - **明确禁止的反模式**：
     - 禁止在通用门禁里靠 `if genre == "xxx"` 硬编码魔法阈值（应改用基于参考基准的**自校准公式**，例如由 `North-Star vs Empty Map` 实测相关性自动推导遮挡容差）。
     - 禁止用静态品类白名单决定是否审计通用能力（应改用**代码行为信号驱动**，确保任何未来新品类默认受审，不发生静默放行）。
     - 禁止用正则硬匹配某款 Demo 的特定函数名、变量名或特定分辨率像素坐标（如 `drawLimbCapsule`、`1175px`；应改用**与命名无关的结构特征**与**比例坐标**）。
     - 禁止将某单一品类的专属参数名（如格斗专属字段）泄漏到通用 `runtime/` API 默认行为中（应抽象为通用的 `cameraMode`、`impactRadius`、`vfxScale`、`surface` 等跨品类概念）。
2. **通用内核 vs. 可插拔卡带严格分层**
   - 跨品类共享的规则（美学纯度、打击感 9 层管线、双时钟顿帧、防重复音频、切图工具、确定性回放、盲审门禁）归入通用内核。
   - 品类特有玩法规则（如塔防路径经济、格斗帧数表与 RPS、音游判定窗）只能以声明式契约放入 `design_v2/genres/<genre>.json` 及对应品类探针，绝不侵入通用门禁核心逻辑。
3. **通用性自检问题（每次提 PR / Commit 前必答）**
   - *“如果明天换一个完全不同题材、不同视角、不同命名的全新游戏，这项改动不改一行代码也能直接生效并拦住同类问题吗？”* 若答案是否，**禁止合并，先抽象至第一性原理**。

---

## 铁律二：每次完成后必须执行「书籍 ↔ Harness ↔ 代码」三方对齐内省（Mandatory 3-Way Alignment）

每完成一款原型/实验游戏、一次版本迭代或一个模块升级，**严禁直接收工**，必须执行以下三方对照审计并落地优化：

1. **对齐书籍原典（Books → Code / Harness）**
   - 对照游戏设计、游戏手感、动画原理、视觉叙事、游戏音频与认知 UX 经典原则逐项核查：
     - **手感与动画**（*Swink / Cooper / Williams / Gilland*）：首帧响应延迟 `<= 50ms`、输入缓冲、纯接触帧与顿帧解耦（`simDt` vs `vfxDt` 严禁冻死特效）、受击微颤/挤压/两段闪白、材质分化方向火花、地面留痕与镜头标点；
     - **玩法与博弈**（*Schell / Sylvester / Anthropy & Clark*）：核心动词优雅度、风险收益三角性 / RPS 反制、健壮负向反馈（操作无效/被格挡/资源不足绝不死寂）、起承转合节奏；
     - **视觉与听觉**（*Bruce Block / Stevens & Raybould / Aaron Marks*）：60-30-10 色彩克制、单一媒介纯度（禁手绘底图配粗糙几何人偶或廉价 CSS 黑框）、轮廓投影、垂直 3 层打击音效与防重复变调/并发声道封顶/闪避混音；
     - **认知与无障碍**（*Hodent / Lemarchand*）：工作记忆 `<= 3–4` 块、零死亡安全情境引导、静音/暂停/减动效默认项。
   - 明确列出：**哪些原典原则仍只停留在文档里，尚未落进运行时套件、门禁或实机代码？**

2. **对齐 Harness（Code Defects → Harness Upgrades）**
   - 复盘本次实机代码或画面中发现的每一个真实缺陷，追问：**为什么现有 Harness 没能提前预防或自动拦住它？**
   - 核查是否存在：指标全绿但肉眼违和的假阳性漏洞、门禁静默跳过、契约文档缺失导致实现者靠猜、或每次都重复手写的工具代码。
   - 将根因转化为**通用的**运行时能力、工具链、契约字段或自动化门禁，并补齐对应的正/反例回归单元测试。

3. **对齐实机代码与画面（Harness → Live Play & Visual Audit）**
   - 严禁“只看代码正则”或“只看 CV 数值”宣布通过。
   - 必须通过无头浏览器实机运行（0 console/page error）或原生引擎实机渲染捕获（如 Godot Movie Maker 0 `ERROR:`/`SCRIPT ERROR:`）+ 真实截图肉眼对照 North-Star 概念图（或既定基线标杆）检查视觉统一性、坐标/判定框对齐、特效层级与 HUD 零重叠。
   - 重大 Harness 升级后，优先执行**隔离零基础盲复刻（Clean-Room Zero-to-One Replication）**（严禁读取旧标杆源码），用复刻结果与标杆的真实差值驱动下一轮 Harness 通用化硬化。

---

## 铁律三：提交前硬门禁与仓库卫生

1. **全量验证必过**：提交前必须运行并全数通过：
   - `design_v2/verifiers` 全量回归测试（`python3 -m unittest discover -s design_v2/verifiers -p "test_*.py" -v`）
   - `design/verifiers` 基线测试（`python3 -m unittest discover -s design/verifiers -p "test_*.py" -v`）
   - 所有 `design_v2/runtime/*.js` 与 `blackbox_playtest_runner.mjs` 的 `node --check` 及全部 `.py` 的 `compileall` / `py_compile`
2. **公开仓库卫生**：严禁提交版权书籍原文/提取脚本、个人本机绝对路径硬编码、密钥 Token 或内网 IP。
3. **新增门禁必须附带 Goodhart 造假反例测试（Anti-Goodhart Law）**：
   - 凡新增自动化门禁，必须同时编写至少一个**最便宜的作弊/造假反例测试**（如纯色矩形角色、24 帧重复空 JSON、无像素效果的关键字汤、随机噪点、或全糊背景），证明该门禁能够确定性将其拦截；做不到这一点的门禁禁止合并。

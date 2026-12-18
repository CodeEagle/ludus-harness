# LUDUS-HARNESS v3.2：无风格锁定多模态美术血统与 60fps 交互手感/动画/特效工程规范
## (`06_MULTIMODAL_PROVENANCE_AND_GAME_FEEL_HARNESS.md`)

> **v3.2 核心变更**：
> 1. **移除全局风格限定**：取消 `urban_cinematic_manhwa_25d` 强制预设与母图锁定，由 `art_gen` 轨道根据游戏题材与用户提示词自由选择最契合的多模态美术风格（像素、手绘、暗黑奇幻、科幻写实、二次元等均可）。
> 2. **移除 Nano Banana 3 → Live2D 动态立绘/口型管线**：取消 `LIVE2D-V3-01` 门禁、五元音 Viseme 差分板、2x 头部局部拆层及 `ludus_live2d_puppet_webgl2.js` 运行时绑定要求。
> 3. **正式合入 C 组四书实时手感工程规范（`FEEL-V3-01`）**：完整吸收 Steve Swink (*Game Feel*)、Jonathan Cooper (*Game Anim, 2nd Ed.*)、Richard Williams (*The Animator's Survival Kit*) 与 Joseph Gilland (*Elemental Magic, Vol. 1*) 的 60fps 操控、动画、特效与可读性硬门禁。

---

## 1. 铁律一：反自绘多模态美术血统门禁（`ART-V3-01` & `ART-V3-02`）

### 1.1 零容忍禁令与 Fail-Closed 落盘协议
- **全局禁令**：严禁在运行时或任何离线构建脚本（Python / Node / HTML Canvas / SVG / Pillow `ImageDraw`）中通过几何图元手绘任何角色、立绘、怪物、Boss、卡牌插画、地形或主视觉徽章。代码仅允许绘制实时粒子火花、物理激光束带、UI 排版文字与受控精灵变换。
- **自主落盘路由（失败即 `HARD_BLOCK`，绝不退回自绘）**：
  1. **Route A（多模态 API 直连 / 内置生图工具落盘）**：通过多模态生图通道原生落盘 2K PNG/WebP 至 `raw_art/` 并签发 SHA-256 血统清单 `baked_assets/multimodal_provenance.json`（`procedural_self_drawing_allowed: false`，可选记录 `art_direction`）。
  2. **Route B（Fail-Closed 硬阻断）**：若无可用多模态生图通道落盘真实像素，构建器必须立即抛出 `HARD_BLOCK: MULTIMODAL_ASSET_CHANNEL_UNAVAILABLE` 并中止打包。

### 1.2 两道反洗白硬门禁（`commercial_art_and_depth_gate.py`）
- **`ART-V3-01` [全仓离线自绘洗白扫描]**：扫描项目根目录下所有 `.py / .js / .mjs / .cjs / .html` 构建与烘焙脚本。凡检出离线 Canvas/SVG/PIL 几何绘人并导出 `data:image/(png|webp)` 或注入 PRNG 像素白噪点（`putImageData` + 随机噪声循环），直接 `HARD_BLOCK`。
- **`ART-V3-02` [单精灵 3×3 中值去噪结构平坦度 & 多模态血统取证]**：逐一审计 `baked_assets/` 下所有角色/敌人/首领精灵，强制要求 `3×3` 中值滤波去噪后的结构梯度平坦率 **`flat_piecewise_ratio <= 0.25`**，并校验 `multimodal_provenance.json` 中原始生图 SHA-256 摘要链（**不再校验或限定 `style_preset`**）。

---

## 2. 铁律二：60fps 交互手感、动画力学与物理特效工程标准（`FEEL-V3-01`）

以 **`60 fps = 16.67 ms/frame`** 为工业标准时间量子，解决「物理重量感与能量爆发」与「毫秒级操控主权与 360° 战场可读性」之间的两大核心矛盾。

### 2.1 核心矛盾消解模型一：敌我不对称帧预算 + 隐形破势帧 + 取消窗口
- **人类感知生理硬阈值（Swink）**：依据 Model Human Processor（感知 `100 ms` + 认知 `70 ms` + 运动 `70 ms` = **`240 ms` 闭环修正周期**），按键按下到屏幕/物理出现明确因果响应的延迟黄金区间为 **`<= 50 ms`（`<= 3 frames @60fps`）**，绝对硬红线为 **`<= 100 ms`（`<= 6 frames @60fps`）**。
- **主角零延迟响应策略（Williams Invisible/Surprise Anticipation + Cooper Frame-1 Broken Pose）**：
  - `Frame 0` 输入按下 -> `Frame 1 (16.7 ms)` 物理胶囊体立即赋予 `initial_impulse > 0` 或初速度 $V_{y0}$（`0 ms` 物理延迟），骨骼/精灵同步切入极度拧紧的**第 1 帧隐形破势姿态**并触发瞬态音效。
  - 动作收招挂载早期 `Interruption / Cancel Window`（Active 结束后 `3–5f` 开放连招或闪避取消）。
- **敌我不对称帧数据表（`@60fps`）**：
  - **主角跳跃/冲刺闪避**：Startup `0–1f` (`0–16.7 ms`)，支持 `100 ms` 输入缓冲（Jump Buffer）与 `83 ms` 土狼时间（Coyote Time）、松键截断 `Vy` 与顶点 `2.5x–3.0x` 下落重力、侧壁摩擦 `0.0`。
  - **主角快速轻攻击**：Startup `2–4f` (`33.3–66.7 ms`)，Active `2–3f`，Recovery `10–16f`，Active 后 `3–5f` 可取消。
  - **主角蓄力重攻击**：首帧蓄力反馈 `<= 2f`，挥出 `10–18f`，Recovery `24–42f`。
  - **PvE 敌方 / Boss 攻击**：Startup **`24–48f` (`400–800 ms`)**，采用夸张高举武器外轮廓剪影 **Telegraphing**（`>= 1.6×` 人类 `240 ms` 闭环周期），确保玩家看清并做出闪避/弹反决策。
- **ADSR 移动包络与漏洞防线**：
  - 使用二阶加速度积分（`FAST_OUT_CUBIC` 起音加速至稳态极速），**严禁斜向输入未归一化或高频连点导致 `speed > 1.01 * sustain_max_speed`**。
  - 碰撞盒采用 **PvE 玩家友好不对称设计**（世界地形碰撞保持恒定，玩家受击盒 `0.82×` / 空中 `0.70×`，玩家攻击盒 `1.12×`）。

### 2.2 核心矛盾消解模型二：受遮挡预算约束的多模态打击包络（Multimodal Impact Envelope）
一次命中事件（`Frame T_hit`）必须在 **5 大感官通道** 上精确锁相（时间对齐误差 **`<= 1 frame / 16.7 ms`**）：
1. **`T_hit + 0f`（Pure Contact Frame）**：武器与受击点零形变纯接触极点姿态；**0ms 同步触发**刚性撞击瞬态音（Attack Transient）与高频脉冲；**仅在实际命中时启动 Hit-Stop 顿帧（挥空 Miss 严禁触发 Hit-Stop）**。
2. **`T_hit + 1f .. +4f`（顿帧与旋转微震）**：轻击 `2f` / 重击 `4–6f` 顿帧；受击方执行 Williams 正负交替指数衰减震颤 $(-1)^k A_0 \gamma^k$；摄像机采用 **绕视线轴 Roll 轴旋转震屏**（`0.5°–2.5°`），**严禁大位移平移震屏偏移准星**。
3. **Gilland 有机特效与可读性硬预算**：
   - 遵循 `Energy vs Matter` 原则，采用 **Big (`~58%`) / Medium (`~30%`) / Small (`~12%`)** 非对称有机体块，**严禁左右镜像对称粒子**（镜像自相关系数 `< 0.65`），次级水花/碎屑生成率 `<= 10%`。
   - **强闪光门禁**：全白高对比爆闪严格 **`<= 3 frames (50 ms)`**，随后断崖指数减速。
   - **核心剪影遮挡门禁**：`T_hit + 6f (100 ms)` 后通过**内部负空间破洞侵蚀**将角色核心包围盒区域 Alpha 降至 `< 0.35`（高不透明遮挡 `Alpha > 0.75` 持续严禁超过 `6 frames`）。

### 2.3 自动化遥测探针矩阵（`game_feel_telemetry_verifier.py`）
`FEEL-V3-01` 校验器支持对 60fps 帧遥测日志执行量化探针并输出精确到帧号的修复工单：
- **Probe 1 (`Input-to-First-Motion Latency`)**：首帧因果响应 `<= 3f (50 ms)` 目标，硬红线 `<= 6f (100 ms)`。
- **Probe 2 (`ADSR Velocity & Exploit Sampler`)**：连点与斜向移动峰值严禁超过 `1.01 * Sustain_Max_Speed`。
- **Probe 3 (`Macro Input Ambiguity & Waggle Stress`)**：复合键在 `±1f` 抖动内确定性收敛，无单帧瞬移断裂。
- **Probe 4 (`Gameplay Garden Spatial Context`)**：下落耗时 `<= 0.65 × 上升耗时`，侧擦墙零卡顿。
- **Probe 5 (`Foot-Sliding & Cycle Seam`)**：支撑脚水平滑移 `<= 1.5 cm/frame`，循环切线突变 `< 1e-3`。
- **Probe 6 (`Enemy Telegraphing & Cancel Window`)**：主角前摇 `<= 6f` 且 `70%` 帧前可取消；PvE 敌重击前摇 `>= 18–24f`。
- **Probe 7 (`Multimodal Impact Sync & Reticle`)**：命中多通道对齐 `<= 1f`，挥空 `Hitstop == 0`，震屏准星射线偏移 `<= 0.05°`。
- **Probe 8 (`VFX Organic Entropy & Occlusion`)**：镜像对称系数 `< 0.65`，强闪光 `<= 3f`，核心遮挡 `<= 6f`。

### 2.4 五步流水线铁律（Harness Execution Runbook）
1. **Step 1 — 灰盒 Zone 2 裸手感先行**：先用纯几何碰撞体跑通 `< 50–100 ms` 响应与 ADSR/非牛顿跳跃包络。
2. **Step 2 — 关键帧阻塞与敌我不对称帧表锁定**：构建 Keys -> Pure Contact -> Passing Breakdowns 与敌方慢速 Telegraphing。
3. **Step 3 — 分层局部重叠与环境锚定**：依次破势、反镜像对称相位差（Anti-Twinning）与状态自适应混合。
4. **Step 4 — 能量耗散特效与五通道冲击锁相**：对齐 `1–3f` 强闪光、命中分支 Hit-Stop、Roll 轴震屏与 0ms 瞬态音效。
5. **Step 5 — 核心高频路径精修与全探针回归门禁**：聚焦高频核心操作路径，通过 `FEEL-V3-01` 零违规后封版。

---

## 3. 铁律三：多 Agent 专业分派（`ORCH-V3-01`）与 v3.1 沙箱安全/双视口门禁（`SEC-V3-01`, `VIEWPORT-V3-01`）

1. **`ORCH-V3-01` [严禁主 Agent 单干包办]**：主会话通过 `orchestrator/ludus_multi_agent_dispatcher.py` 自动分派给 4 个隔离专业子轨道并行实现（`tracks/art_gen`、`tracks/sim_core`、`tracks/audio_voice`、`tracks/integrator`），并签发 `orchestration_manifest.json`（`solo_monolith_allowed: false`）。
2. **`SEC-V3-01` [严格离线 CSP、零外链与密钥防泄露门禁]**：强制离线 `Content-Security-Policy`（`default-src 'none'; connect-src 'none'`），阻断内嵌密钥、危险标签与外部 URL。
3. **`VIEWPORT-V3-01` [桌面 1152×648 + 手机 390×844 / 844×390 双视口零横向溢出与触控门禁]**：校验 `<meta name="viewport">`、触控/指针事件与双视口零横向溢出（`<= 8px`）。

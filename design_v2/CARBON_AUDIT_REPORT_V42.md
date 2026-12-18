# LUDUS-HARNESS v4.2 独立代码、门禁与美术品味审核报告（Carbon Audit Report）

- **审计官角色**：Carbon Reviewer（独立盲审架构师与严苛代码/门禁审计官）
- **被审工程范围**：`./design_v2/`（LUDUS-HARNESS v4.2 全量新增/改造模块）
- **历史对照样本**：`./reference_audit/ludus_platformer_v4/`（《烬羽回廊》v4.1 假阳性通关样本与 5 张真机截图）
- **审计合规声明**：**0 业务代码修改**（全程严格只读逐行源码审查 + 亲自运行自动化回归套件 + 亲自运行 CLI/对抗红队实测探针 + 逐张读取真机截图肉眼盲审）

---

## 1. 总体结论：`NEEDS_FIX`

> **裁定结论：`NEEDS_FIX`（检出 4 项 `P0` 阻断性缺陷/漏洞、10 项 `P1` 重要缺陷/误杀风险/接口兼容与视觉漏检问题、6 项 `P2` 开源通用美术品味栈融合与架构增强处方）**
>
> **客观肯定（v4.2 已兑现的正向进展）**：
> 1. 在历史假阳性样本 `reference_audit/ludus_platformer_v4/` 上，实跑 `commercial_art_and_depth_gate.py` 已从 v4.1 的 `PASS (0 blocks)` 翻转为 `HARD_BLOCK (8 blocks)`，准确命中了缺失 `ART_BIBLE.json`（`ART-V42-01`）、大光球糊脸与顶部泛白雾带与 SaaS 胶囊 HUD/按钮与土黄单色前景（`ART-V42-02` / `VIS-V4-01`）、单张静态 `hero_run.png` 木偶（`ART-V42-03`）、本地 CV 品味低分 `4.42/10`（`VLM-TASTE-GATE`），以及 15 局 Bot 共 `299` 次命中但 `max_shake_roll_deg == 0.0` 的震屏空壳（`FEEL-V42-01`）。
> 2. `blackbox_playtest_runner.mjs` 的 `probeInputToPixelLatency()` 已彻底移除 `window.arcade.step()` 作弊调用；业务源码（`.py`/`.mjs`/`.json`）中的旧宿主机硬编码路径已清理完毕；`design_v2`（4 项测试）与 `design`（9 项测试）现有单元测试及 `node --check` 全部通过。
>
> **严苛否决依据（为何必须判 `NEEDS_FIX`）**：
> 1. **真实外部 CLI 链路 100% 崩溃（`P0-01`）**：`art_taste_and_bible_verifier.py`（`--enable-vlm-critic` 默认 `agy` 路径）与 `ludus_multi_agent_dispatcher.py`（`--backend agy-cli` 路径）均将带参选项 `--print` 置于 `--model` 之前，实测 `agy` 直接将 `"--model"` 当作 prompt 字符串吞入并以 `exit code 2` 立即报错退出；现有单测因使用 `--dry-run` 与自定义 `--vlm-critic-cmd` Mock 脚本完全掩盖了该阻断级崩溃。
> 2. **多模态 VLM 盲审“盲评/拒读”双重陷阱与多轨并发踩踏（`P0-02`、`P0-03`）**：`run_vlm_taste_critic` 在 `agy` 文本 prompt 中仅罗列 PNG 路径却**未指令模型调用 `read_file` 读图**、**未挂载 `--add-dir` 与 `--dangerously-skip-permissions`**（跨目录截图在非交互 `--print` 模式下无法授权读取），且未校验模型是否真实读图即可返回幻觉高分 JSON；`ludus_multi_agent_dispatcher.py --backend agy-cli --wave all` 在 `t=0` 用非阻塞 `subprocess.Popen` 同时裸启全部 5 条轨道（零 Wave 1 -> Wave 2 -> `wave2_carbon_audit` 依赖等待、零 Wave-1 门控校验、零 `Eligibility check failed` 重试保护、零子进程存活检查），且 `carbon_blind_review.json` 从未被总门禁读取。
> 3. **跨品类自相矛盾误杀与手感后门并存（`P0-04`、`P1-04`、`P1-05`）**：`ludus_v4_gate.py` 默认强制 `run_live_probe=True`，对无 `LudusSimCore` 的合规 `rhythm` / `ccg_strategy_avg` 直接误杀，而塞入 1 行空桩 `createSimulation:()=>({})` 却以 `probes_run=0, passed=true` 空壳放行；派发器对 `rhythm` 等非平台品类一边严禁 `coyote`/`shortHop` 跨品类标识符，一边在 `wave1_toy_mechanics/PROMPT.md` 强令实现 `F3..F6` 土狼时间与小跳截断；`ablation_report.json` 只要漏写或改用驼峰 `maxShakeRollDeg` 即可 100% 绕过零震屏拦截；`F8` 只读 `hitStopFrames` 数值而不校验物理帧冻结。
> 4. **CV 启发式严重过拟合 `ludus_platformer_v4` 且漏放 6 类肉眼低级品味缺陷（`P1-01..03`、`P1-06..10`）**：HSV 硬阈值直接误杀其自身点名的标杆《Hollow Knight》纯白高明度主角（`sat=0.02 < 0.35`）、户外黄昏天空（误判顶部白雾带）、暖色场景中小面积高饱和主角（被 `5%` 全屏面积桶过滤）及 `0px` 直角黑铁铭牌（无圆角检测却误判 SaaS 胶囊）；`"serif"` 子串命中 `"sans-serif"` 导致双端默认字体检测沦为死代码；同一静态图复制 4 份即可绕过 `ART-V42-03`；且历史截图中 **Boss 头顶 Canvas `fillRect` 裸橘色细条、半空悬空无端头贴图条、1D 墙纸式重复地砖、左侧黑边裁切缝、贴纸浮空无接触影（反画白圆片）、移动端大黑边与系统黑体虚拟键** 仍未被拦截。

### 审计发现全量索引表

| 严重度 | 编号 | 核心定位（文件 + 行号 / 函数） | 问题摘要 |
|---|---|---|---|
| **P0** | **P0-01** | `design_v2/verifiers/art_taste_and_bible_verifier.py:921-929`<br>`design_v2/orchestrator/ludus_multi_agent_dispatcher.py:340-355, 488-495` | `agy --print --model ...` 参数顺序错误导致 `"--model"` 被吞作 prompt，真实 VLM 盲审与 `agy-cli` 派发 **100% `rc=2` 崩溃**，且 `Popen` 静默吞掉秒死进程 |
| **P0** | **P0-02** | `design_v2/verifiers/art_taste_and_bible_verifier.py:876-951, 728-756` | `--enable-vlm-critic` 多图传入重大隐患：仅写文本路径未强制调用 `read_file`、缺 `--add-dir` 与 `--dangerously-skip-permissions` 跨目录读图权限、无 `stream-json` 真实读图核验、无 `--json-schema` 且 `_extract_json_object` 遇前文 `{...}` 解析失败 |
| **P0** | **P0-03** | `design_v2/orchestrator/ludus_multi_agent_dispatcher.py:179-190, 400-408, 454-495`<br>`design_v2/verifiers/commercial_art_and_depth_gate.py:497-544, 821-865` | `--backend agy-cli --wave all` 零依赖屏障（5 轨 `t=0` 并发踩踏）、零 `Eligibility check failed` 重试保护、漏挂 `--add-dir HARNESS_ROOT`，且 `audit/carbon_blind_review.json` 与总门禁完全脱节 |
| **P0** | **P0-04** | `design_v2/verifiers/commercial_art_and_depth_gate.py:604-616, 654-661`<br>`design_v2/verifiers/game_feel_live_probe.py:68-78, 186-188, 450-684`<br>`design_v2/orchestrator/ludus_multi_agent_dispatcher.py:219-257, 294` | 跨品类门禁与提示词崩塌：`ludus_v4_gate.py` 强跑 Node 探针误杀合规 `rhythm`/`ccg`，塞空桩却 `probes_run=0` 假通过；`shmup_survivors` 被强套横版近战 `F7/F8`；非平台品类 `PROMPT.md` 自相矛盾强令实现违禁平台跳跃机制并覆盖音游 `SPACE_TIME_LOCK.json` |
| **P1** | **P1-01** | `design_v2/verifiers/art_taste_and_bible_verifier.py:283-470`<br>`design_v2/verifiers/visual_cognitive_pacing_verifier.py:109-148` | `ART-V42-02` 严重过拟合 `ludus_platformer_v4`：误杀户外黄昏/晴空天际线、`0px` 直角哥特黑铁 HUD 铭牌、暖调场景 `<5%` 面积鲜艳主角，同时漏放高饱和单色紫/青 AI 泥浆 |
| **P1** | **P1-02** | `design_v2/verifiers/art_taste_and_bible_verifier.py:171, 190-227, 473-555` | HSV 饱和度硬门槛误杀《Hollow Knight》式高明度纯白主角；单圆均值色相在互补双色精灵上数学坍缩；`ART_BIBLE.json` 纸面色板与真实渲染资产零交叉校验 |
| **P1** | **P1-03** | `design_v2/verifiers/art_taste_and_bible_verifier.py:251-271, 608-725` | `ART-V42-03` 可被“同图复制 4 份 `hero_run_0..3.png`”100% 绕过（零帧间像素差分）；前缀正则与 `aspect >= 2.6` 误杀常规命名与 `2×2` 图集，且未核验实机运行态是否切换帧 |
| **P1** | **P1-04** | `design_v2/verifiers/game_feel_telemetry_verifier.py:229-276, 386-389, 449-471` | `FEEL-V42-01` 残留两大绕过后门：省略或驼峰命名 `max_shake_roll_deg` 直接逃逸零震屏检测；`frames:[{}]` 单帧静态遥测即可在非强制 live-probe 下绕过实机核验；且未核验渲染层 `ctx.rotate` 真实绑定 |
| **P1** | **P1-05** | `design_v2/verifiers/game_feel_live_probe.py:43-65, 80-126, 204-215, 335-674` | `F1..F8` 接口兼容性脆弱：深拷贝 `getSnapshot()`、像素/每帧速度单位、双参 `step(dt,input)`、ESM/含 `document` 单文件 HTML 全挂；二段跳主角在 `F5` 被误杀、在 `F6` 假放行；`F8` 不验物理冻结；`F1` 斜向归一化检测可被漏放 |
| **P1** | **P1-06** | `design_v2/verifiers/art_taste_and_bible_verifier.py:576-588`<br>`design_v2/verifiers/blackbox_playtest_runner.mjs:375-476, 1021-1030, 1109-1123` | `"serif"` 子串命中 `"sans-serif"` 致双端系统字体检测失效；白名单误杀科幻/音游自定义无衬线字体；误杀圆形徽章与内层 `.hp-bar-fill`；漏检移动端虚拟按键与 Boss 房阶段 UI；`ui_chrome_audit` 未接入黑盒 `report.ok` |
| **P1** | **P1-07** | `design_v2/verifiers/blackbox_playtest_runner.mjs:478-610` | `probeInputToPixelLatency` 残余假阳性/误判：忽略已算出的 `stateMoved === false`（背景粒子/火把动画即可触发第 1 帧假达标）、3 动作取 `Math.min` 掩盖跳跃/攻击失灵、多 `<canvas>` 抓错背景层 |
| **P1** | **P1-08** | `design_v2/genres/*.json`<br>`design_v2/verifiers/commercial_art_and_depth_gate.py:460-485, 559-561, 719-743`<br>`design_v2/foundry/land_raw_art.py:61-66, 226-258` | `genres/*.json` 新增 v4.2 阈值块全仓零读取（100% 死配置）；`ART-V2-03` 强搜 `"bloom"` 反向诱导廉价大光球；`land_raw_art.py` 扫全局 `/tmp/*.pptx` 串包风险且 `sign-provenance` 不拦截高平面率自绘图 |
| **P1** | **P1-09** | `design_v2/verifiers/test_ludus_v42_gates.py:745-758`<br>`design_v2/**/__pycache__/*.pyc` | 可移植性与测试卫生：7 个旧 `.pyc` 字节码（含已删源码的孤儿 `.pyc`）残留旧宿主机路径；`test_ludus_v42_gates.py:753` 扫描 `design_v2/*.md` 未豁免审计报告文件 |
| **P1** | **P1-10** | `reference_audit/ludus_platformer_v4/blackbox_01..04.png` & `blackbox_mobile_viewport.png` | 独立肉眼盲审检出 **6 类漏网低级品味缺陷**：① Boss 头顶 Canvas 裸橘色矩形血条；② 半空悬空无端头贴图条与双端头拼接跳台；③ 1D 墙纸式重复地砖；④ 贴纸浮空无 AO 影（脚底反画白圆片）；⑤ 左侧 `28px` 黑边裁切缝与移动端死黑边+巨型黑体虚拟键；⑥ 标题页直接裸放 Room 0 碰撞控件 |
| **P2** | **P2-01..06** | `design_v2/foundry/` + `design_v2/verifiers/` + `design_v2/runtime/` + `design_v2/genres/` | 开源通用美术品味栈无缝落地处方：**OKLCH 感知色域剥离**、**`lutgen-rs` / NumPy 3D Hald-LUT + AgX 高光滚降**、**`spritefusion-sprite-normals` / SDF+Scharr 2D 法线贴图烘焙**、**`taste-skill` 反 AI 趋同宪法 + 瓦片/边缘 CV 算子**、**`aesthetic-predictor-v2-5` / `imscore` Best-of-$N$ 筛图**、**`Q-Align` / `VisJudge` / `AesEval-Bench` BBox 区域级 VLM 毒舌盲审** |

---

## 2. P0（阻断性缺陷与致命漏洞）逐项详解

### `[P0-01]` `agy --print` 参数错位吞噬 `"--model"`，导致真实外部 VLM 盲审与 `--backend agy-cli` 派发 100% 当场崩溃

- **文件路径与行号/函数名**：
  1. `design_v2/verifiers/art_taste_and_bible_verifier.py` — `run_vlm_taste_critic()` 第 `921-929` 行
  2. `design_v2/orchestrator/ludus_multi_agent_dispatcher.py` — `_build_agy_cli_command()` 第 `340-355` 行、`main()` 第 `488-495` 行
- **缺陷机理**：
  两处代码虽均避免了无效的 `--mode auto` 警告，但错误地将带值字符串参数 `--print`（短参 `-p`，别名 `--prompt`，语义为 `--print <prompt>`）当作无参布尔开关放在了 `--model` 前面：
  ```python
  # art_taste_and_bible_verifier.py:921-929
  final_cmd = [
      agy_bin,
      "--print",      # <-- 错误：立即将下一个参数 "--model" 吞作 prompt！
      "--model",
      model,
      "--output-format",
      "text",
      prompt,
  ]

  # ludus_multi_agent_dispatcher.py:346-355
  return [
      str(agy_bin),
      "--print",      # <-- 同样错误：吞掉 "--model"！
      "--model",
      model,
      "--add-dir",
      str(project_root),
      "--dangerously-skip-permissions",
      f"Read and execute all instructions in {prompt_file} strictly.",
  ]
  ```
  在 `ludus_multi_agent_dispatcher.py:492-494` 中，由于使用非阻塞 `subprocess.Popen(..., stdout=lf, stderr=subprocess.STDOUT)` 且不检查子进程退出码，所有派发出的 `agy` 子进程在数毫秒内以 `rc=2` 暴毙写入 `agy_dispatch.log`，主进程却向终端打印 `"status": "LUDUS_V42_DISPATCHED"` 并返回 `0`！
- **实跑复现证据**：
  1. 终端直接实测 CLI 参数解析：
     ```text
     $ agy --print --model gemini-4-carbon-high --output-format text "ping"
     Error: --print took "--model" as its prompt, so the intended prompt was left as an argument and ignored.
     Attach the prompt to the flag (--print='your prompt') and move --model elsewhere on the command line.
     EXIT_CODE=2
     ```
  2. 直接调用 `art_taste_and_bible_verifier.run_vlm_taste_critic([s_clean], {}, critic_cmd=None)` 实测输出：
     ```json
     {
       "invoked": true,
       "model": "gemini-4-carbon-high",
       "passed": false,
       "overall_score": 0.0,
       "fatal_taste_defects": ["vlm_critic_non_json_output"],
       "raw_stdout": "",
       "raw_stderr": "Error: --print took \"--model\" as its prompt, so the intended prompt was left as an argument and ignored.\nAttach the prompt to the flag (--print='your prompt') and move --model elsewhere on the command line.\n"
     }
     ```
- **明确修复方案**：
  将 `--model`、`--add-dir`、`--output-format`、`--json-schema`、`--dangerously-skip-permissions` 等会话修饰项全部前置，**将 `"--print", prompt`（或 `f"--print={prompt}"`）严格固定在命令数组最末尾**；并在 `Popen` 启动后等待短暂存活窗口（如 `0.5s` `proc.poll()`）及最终阶段 `wait()` 校验返回码非 0 即刻阻断。

---

### `[P0-02]` `--enable-vlm-critic` 多图盲审存在“无 `read_file` 指令盲评幻觉 + 跨目录无权限拒读 + JSON 解析脆弱”三重漏洞

- **文件路径与行号/函数名**：
  `design_v2/verifiers/art_taste_and_bible_verifier.py` — `run_vlm_taste_critic()` 第 `876-951` 行、`_extract_json_object()` 第 `728-756` 行
- **缺陷机理与复现证据**：
  1. **仅传纯文本路径而未指示调用 `read_file`，模型可完全不看图直接脑补 JSON**：
     第 `877-887` 行仅把截图路径拼进文本字符串（`Inspect the gameplay screenshots below:\n- /path/to/blackbox_01.png`）并要求 `Return ONLY a single valid JSON object`。`agy --print` 的纯文本 prompt **不会自动把文本里的文件路径编码为多模态图像 token**，模型必须显式发起 `read_file` 工具调用才能看到 PNG 像素；若未强制要求逐张调用 `read_file` 并在宿主机侧校验工具调用轨迹，模型极易根据文件名与 `ART_BIBLE` 摘要直接输出高分幻觉 JSON。
  2. **缺失 `--add-dir` 与 `--dangerously-skip-permissions`（及 `--print-timeout`）导致跨目录截图被沙盒拒读或挂起超时**：
     当总门禁在 `design_v2/` 下对外部项目（如 `~/tasks/my_game_v42` 或 `/tmp/ludus_v42_gate/blackbox_shots`）运行 `--enable-vlm-critic` 时，第 `921-929` 行未传 `--add-dir <screenshot_dir>`，也未传 `--dangerously-skip-permissions`。非交互 `--print` 会话中调用 `read_file` 访问工作区外 PNG 会触发权限阻塞直到 `timeout_sec=120` 超时崩溃或读图被拒。
  3. **`_extract_json_object()` 贪婪首尾花括号截取存在解析 Bug（已实测复现）**：
     第 `747-752` 行使用 `start = raw.find("{"); end = raw.rfind("}")`。当模型在 JSON 前输出任何带花括号的说明文字（如 `Inspected {blackbox_01..04} against ART_BIBLE:\n{"composition_hierarchy": 8.5, ...}`）时，实测 `_extract_json_object(raw)` 直接返回 `None` 并误报 `vlm_critic_non_json_output`。同时未利用 `agy` 原生支持的 `--json-schema` 与 `--output-format stream-json`。
- **明确修复方案**：
  1. 为 `agy` 盲审构造标准命令（附带截图父目录 `--add-dir`、`--dangerously-skip-permissions`、`--output-format stream-json` 与 `--json-schema`）：
     ```python
     shot_dirs = sorted({str(p.parent) for p in valid_shots})
     final_cmd = [agy_bin, "--model", model]
     for d in shot_dirs:
         final_cmd.extend(["--add-dir", d])
     final_cmd.extend([
         "--dangerously-skip-permissions",
         "--disable-slash-commands",
         "--output-format", "stream-json",
         "--json-schema", VLM_TASTE_JSON_SCHEMA_STR,
         "--print", prompt,  # prompt 中明确要求：评分前必须对 valid_shots 中每个 PNG 路径调用 read_file 读取真实图像！
     ])
     ```
  2. 解析 `stream-json` NDJSON 事件流：**硬性核验 `read_file` 工具调用参数覆盖了 `100%` 的目标截图路径**（若 `images_actually_read < len(valid_shots)`，直接判 `vlm_critic_skipped_image_read` `HARD_BLOCK`，彻底杜绝无图盲评！）。
  3. 将 `_extract_json_object` 改为 `json.JSONDecoder().raw_decode(raw, idx)` 反向/逐位置扫描含 `VLM_RUBRIC_DIMENSIONS` 键的合法 JSON 字典。

---

### `[P0-03]` `ludus_multi_agent_dispatcher.py --backend agy-cli` 缺失波次依赖屏障、缺失 `Eligibility check failed` 重试保护，且 `carbon_blind_review.json` 未接入总门禁闭环

- **文件路径与行号/函数名**：
  1. `design_v2/orchestrator/ludus_multi_agent_dispatcher.py` — `get_v4_tracks()` 第 `179-190` 行、`_build_agy_cli_command()` 第 `340-355` 行、`main()` 第 `400-408` 行与第 `454-495` 行
  2. `design_v2/verifiers/commercial_art_and_depth_gate.py` — `audit_multi_agent_orchestration()` 第 `497-544` 行、`evaluate_ludus_gates()` 第 `821-865` 行
- **缺陷机理**：
  1. **Wave 1 -> Wave 2 -> Wave 2.5 (`wave2_carbon_audit`) 同心圆门控在 `--backend agy-cli --wave all` 下完全失效**：
     - 第 `181-189` 行将 `wave2_carbon_audit` 的 `"wave"` 设为 `2`（与 `wave2_art_foundry`、`wave2_stage_integrator` 同级）；
     - 第 `478-482` 行计算的 `dep_job_ids` 仅用于 `gemini-dispatch-queue` 的 `--depends-on`，在 `if backend == "agy-cli":` 分支（第 `486-495` 行）**完全被忽略**；
     - 第 `400` 行 `if args.verify_wave1 or args.wave == "2":` 在默认 `--wave all` 下根本不触发（反之若用户传 `--wave all --verify-wave1`，它竟在派发 Wave 1 **之前**检查 Wave 1 产物并立即以 `WAVE1_GATE_BLOCKED` `rc=2` 退出！）；
     - 结果：执行 Runbook 标准命令 `--backend agy-cli --wave all` 时，5 个子 Agent 在第 `0` 毫秒同时被 `Popen` 并发拉起——此时 `SPACE_TIME_LOCK.json`、`sim_core.js`、`ART_BIBLE.json`、`dist/index.html` 与 `audit/v4_gate_final_report.json` 全部不存在，单轮 `--print` 的 Wave 2 与 Carbon Reviewer 直接空转失败或写冲突！
  2. **零 `Eligibility check failed` / API `EOF` 指数退避重试保护**：
     `ludus_multi_agent_dispatcher.py` 与 `art_taste_and_bible_verifier.py` 全文没有任何针对 `agy` CLI 瞬时 `Eligibility check failed` / `loadCodeAssist: EOF` / `429` 的检测与退避重试逻辑。
  3. **`_build_agy_cli_command` 漏传 `--add-dir str(HARNESS_ROOT)`**：
     各轨 `PROMPT.md` 均要求子 Agent 读取 `HARNESS_ROOT / "08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md"`、`GENRES_DIR / f"{genre_id}.json"` 并调用 `VERIFIERS_DIR` 与 `FOUNDRY_SCRIPT`，但命令仅挂载了 `--add-dir str(project_root)`。
  4. **`audit/carbon_blind_review.json` 落盘契约悬空**：
     `wave2_carbon_audit` 被要求产出 `audit/carbon_blind_review.json`（第 `188, 314` 行），但 `commercial_art_and_depth_gate.py` 全文对该文件读取次数为 **`0`**——即便 Carbon 盲审签发 `"final_verdict": "REJECT"`，`ludus_v4_gate.py` 依然照常判 `PASS`！
- **明确修复方案**：
  1. 将 `wave2_carbon_audit` 独立为 `wave = 3`（或拓扑分层 DAG：`Stage 1 [wave1_* 并行]` $\to$ **宿主机强制执行 `verify_wave1_completion()` 校验屏障** $\to$ `Stage 2a [wave2_art_foundry]` $\to$ `Stage 2b [wave2_stage_integrator]` $\to$ `Stage 3 [wave2_carbon_audit]`），在 `agy-cli` 后端按拓扑层同步 `wait()` + 校验各轨 `ready_artifact` 落盘后才解锁下一层。
  2. 封装统一 `run_agy_with_retry(cmd, max_attempts=4, base_backoff_sec=3.0)`：检查 `rc != 0` 或日志命中 `Eligibility check failed|loadCodeAssist.*EOF|UNAVAILABLE|RESOURCE_EXHAUSTED` 时自动指数退避重试（同时用于派发器与 `run_vlm_taste_critic`）。
  3. 在 `_build_agy_cli_command` 增加 `"--add-dir", str(HARNESS_ROOT)`。
  4. 在 `commercial_art_and_depth_gate.py` 增加对 `audit/carbon_blind_review.json` 的闭环校验（当存在或开启 `--require-carbon-review` 时，`final_verdict != "APPROVE"` 或 `overall_score < 8.0` 直接记入 `VLM-TASTE-GATE` `HARD_BLOCK`）。

---

### `[P0-04]` 跨品类门禁与派发提示词严重自相矛盾：`ludus_v4_gate.py` 误杀合规 `rhythm` / `ccg_strategy_avg` 与 `shmup_survivors`，塞 1 行空桩却 `probes_run=0` 假通关

- **文件路径与行号/函数名**：
  1. `design_v2/verifiers/commercial_art_and_depth_gate.py` — `evaluate_ludus_gates()` 第 `604-616` 行、第 `654-661` 行
  2. `design_v2/verifiers/game_feel_live_probe.py` — 第 `67-78` 行、第 `186-188` 行、第 `450-684` 行
  3. `design_v2/orchestrator/ludus_multi_agent_dispatcher.py` — `build_v4_track_prompt()` 第 `219-257` 行、第 `294` 行
- **缺陷机理与实测复现证据**：
  1. **`ludus_v4_gate.py` 默认强制 `run_live_probe=True` 击穿品类路由，且存在 1 行空桩绕过后门**：
     `ludus_v4_gate.py` 以 `default_v4=True` 调用 `commercial_art_and_depth_gate.py`：第 `615` 行无视品类无条件设置 `require_live_feel_probe = True`，第 `660` 行传入 `run_live_probe=True`，直接覆盖了 `game_feel_telemetry_verifier.py:408` 的 `genre in ("platformer_action", "shmup_survivors")` 保护！
     - 若合规 `rhythm` 或 `ccg_strategy_avg` 游戏未暴露 `LudusSimCore.createSimulation`：在 `game_feel_live_probe.py:68-77` 直接报 `LIVE_PROBE_SIM_CORE_UNAVAILABLE` **误杀**；
     - 若 `rhythm` 或 `ccg_strategy_avg` 塞入一行空壳 `window.LudusSimCore = { createSimulation: () => ({}) }`：因 `isPlatformer` 与 `isActionLike` 均为 `false`（第 `186-187` 行），`F1..F8` 一个都不跑，第 `678-680` 行竟直接输出 `{"probed": true, "passed": true, "probes_run": 0}` **0 探针假通关**！（已在实测探针 `5B_VACUOUS_RHYTHM_0_PROBES` 100% 复现：`{"passed": true, "probes_run": 0}`）。
  2. **`shmup_survivors` 被强套横版近战 `halberdier` + 三连招打断探针 `F7/F8` 必然被误杀**：
     `game_feel_live_probe.py:187` 定义 `isActionLike = isPlatformer || genre === 'shmup_survivors'`，随后在 `F7`（第 `451-579` 行）与 `F8`（第 `582-674` 行）硬编码生成 `floorY: 18.0` 的横版地面房间与近战 `halberdier` 敌人（`x: player.x + 1.1`），强制要求 `attackPressed` 近战轻击 `startup <= 4f`、`combo1 -> combo2 / dash_cancel` 收招打断及敌方 `state === 'telegraph' >= 20f`。任何真实的弹幕射击 / 类幸存者自动射击或远程武器引擎在此处 **100% 误报失败**！
  3. **派发器 `wave1_toy_mechanics/PROMPT.md` 跨品类精神分裂 + 音游 `SPACE_TIME_LOCK.json` 踩踏覆盖**：
     实跑 `--genre rhythm --dry-run` 核验生成的 `tracks/wave1_toy_mechanics/PROMPT.md`：
     - 第 `17` 行严令音游 Agent：**严禁出现 `coyoteTimeSec`、`apexFallGravityMultiplier`、`shortHopFastFallGravityMps2`、`wallSideFriction`，否则 `GENRE-V4-02` 直接 `HARD_BLOCK`**；
     - 紧接着第 `24-31` 行却命令同一个音游 Agent **必须实现并通过 `F3_VARIABLE_JUMP_CUT`（小跳截断）、`F4_NON_NEWTONIAN_FALL`（快落重力）、`F5_COYOTE_TIME_LIVE`（高台土狼时间）、`F6_JUMP_BUFFER_LIVE`、单向踏板零撞头与禁单墙无限爬**！
     - 更严重的是：在 `rhythm` 品类中，`wave1_audio_clock` 先跑完并写入了含真实毫秒级 `onset_grid_ms` 的 `SPACE_TIME_LOCK.json`（第 `93-112, 225-228` 行），但 `wave1_toy_mechanics` 提示词第 `242` 行却命令下游玩法轨“**开场 2 分钟内立即计算并签发（覆盖）`SPACE_TIME_LOCK.json`**”！
- **明确修复方案**：
  1. 按品类拆分实机手感探针集（从 `genres/<genre>.json` 读取 `v42_live_feel_probe_thresholds`）：
     - `platformer_action`：运行完整 `F1..F8`；
     - `shmup_survivors`：运行 `F1_2D_VECTOR_ADSR_AND_DIAG_NORM`（满斜向 `{moveX:1, moveY:1}` 持续 30f 速度 `<= 1.015 * sustainMax`）、`F2_TURNAROUND_SNAP`、`F7_SHMUP_HURTBOX_AND_FIRE_LATENCY`（自机受击盒 `<= 0.82x` 视觉尺寸、首帧开火/自动索敌响应）、`F8_SHMUP_IMPACT_FLASH_AND_SHAKE`（命中闪白 `<=3f` + Roll 震屏 + 零空挥顿帧）；
     - `rhythm`：运行音游专属探针（`AudioContext` 硬件时钟相位同步、判定窗口 `Perfect <= 33ms`、`onset_grid_ms` 对齐率 `>= 0.85`、DOM 按键延迟 `<= 6f`）；
     - `ccg_strategy_avg`：验证出牌/结算状态机有限性、多策略蒙特卡洛非退化矩阵、DOM 交互响应 `<= 6f` 与重击结算震屏/顿帧；
     - **严禁 `probes_run == 0` 时返回 `passed: True`**！
  2. 在 `ludus_multi_agent_dispatcher.py:build_v4_track_prompt()` 中按 `genre_id` 生成专属 `wave1_toy_mechanics` 提示词；`rhythm` 的 `wave1_toy_mechanics` 必须**只读消费** `wave1_audio_clock` 产出的 `SPACE_TIME_LOCK.json`（或仅追加 `beatmap_note_times_ms` 而不覆盖 `onset_grid_ms`）。

---

## 3. P1（重要缺陷 / 误杀风险 / 接口兼容 / 实机审美漏检）逐项详解

### `[P1-01]` `ART-V42-02` 截图级 CV 算子严重过拟合 `ludus_platformer_v4`，对正常商业级黄昏/晴空、直角黑铁铭牌与暖调场景产生高频误杀，且漏放非土黄单色泥浆

- **文件路径与行号/函数名**：
  1. `design_v2/verifiers/art_taste_and_bible_verifier.py` — `detect_cheap_radial_glow_and_top_washout()` 第 `283-356` 行、`_detect_screenshot_monochrome_foreground()` 第 `359-405` 行、`_detect_screenshot_saas_pill_chrome()` 第 `408-470` 行
  2. `design_v2/verifiers/visual_cognitive_pacing_verifier.py` — `audit_block_visual_separation()` 第 `109-148` 行
- **复现证据与过拟合分析**：
  1. **户外晴空 / 暖阳黄昏 / 雪山天际线被 100% 误杀为 `TOP_WASHOUT_HAZE_BAND`（第 `320-342` 行）**：
     只要视口上 `13%` 是平滑明亮的户外天空（`luma > 170` 占比 `>= 14%`，平滑梯度 `< 12` 占比 `>= 65%`），而中景 `22%..72%` 是深色森林/城墙剪影（`top_nonhud_p75 - mid_median >= 115`），即刻触发 `HARD_BLOCK`。实测探针 `3A_SUNSET_LIGHTING_FP`：绘制正常暗紫城墙（`luma ~ 30`）+ 顶部暖金黄昏天空（`RGB(215,182,136)`），直接被误判 `"has_top_washout_band": true`！同理，第 `316-318` 行 `squint_hot_ratio >= 0.004` 在 `640×360` 战斗带仅对应 **680 像素（约 `26×26 px`）**，任何正常商业游戏中的夕阳圆盘、教堂高窗冷月或赛博霓虹灯牌只要局部平滑亮区超过 `26×26 px` 且模糊峰值 `>= 198` 即被误杀，且代码**根本未检测该亮区是否遮挡/糊掉了角色剪影**！
  2. **零圆角几何检测导致 `0px` 直角/切角哥特黑铁鎏金 HUD 铭牌被 100% 误杀为 `ANTI_WEB_PILL_CHROME_HUD`（第 `419-446` 行）**：
     `_detect_screenshot_saas_pill_chrome` **完全没有检测圆角曲率（`border-radius`）**！它仅在顶部 `8.5%` 扫描 `10 < luma < 50`、`chroma < 18`、`grad < 2.4` 的深色水平区间，只要出现 `>= 2` 段且总宽 `< 72%` 就判为“SaaS 胶囊药丸”。实测探针 `3B_CHAMFERED_PLAQUE_PILL_FP`：在顶部绘制两个纯直角切角多边形黑曜石金边铭牌（`polygon` 切角、`1px` 鎏金边框、零圆角），直接被误判 `"has_top_saas_hud_pills": true`！标题页 `has_title_saas_pill`（第 `450-463` 行）同理只数中心框平滑像素占比 `>= 0.11`，误杀任何深色石碑底板或金色纹章横幅。
  3. **暖调/烛光/沙漠关卡中的小体积高对比主角被 `5%` 全屏色相桶抹杀，而高饱和紫/青单色 AI 泥浆却 100% 漏放（第 `372-396` 行）**：
     - **误杀正常暖调商业图**：`distinct_bins = int(np.sum(frac >= 0.05))` 要求第二色相必须占全屏高光彩色像素的 **`>= 5%`**，且 `sat_p95` 取在全屏 `luma > 85` 像素上。在 1280×720 横版动作游戏中，主角精灵通常仅占画面的 `0.4%~1.8%`——即使主角身穿纯青色 `#00F0FF` 披风站在暖金黄昏大教堂里，因其像素占比 `< 5%` 且全屏 `95%` 像素是暖金石材（`sat_p95 < 0.56`），依然会被误杀为 `MONOCHROME_FOREGROUND_MUD`！
     - **漏放非土黄高饱和单色 AI 泥浆**：因第 `395` 行硬编码了 `and sat_p95 < 0.56`，实测探针 `4B_PURPLE_MONOCHROME_SLOP_FN` 输入一张 **100% 纯紫色单色画面 `RGB(160,50,220)`**（`dominant_30deg_hue_share = 1.0`, `distinct_hue_bins_ge5pct = 1`），因 `fg_sat_p95 = 0.7727 >= 0.56`，竟返回 `"monochrome_mud_detected": false` 全绿放行！
- **明确修复方案**：
  1. **`anti_cheap_radial_glow_washout`**：改为检测**以前景实体/光源为中心的大半径各向同性高斯径向衰减斑（径向梯度单调且缺乏高频内部纹理边缘）**，并结合前景角色位置/局部对比度崩塌（局部 `p95 > 235` 同时局部高频边缘密度 `< 0.03`）才判糊脸过曝，豁免有清晰边缘轮廓的月亮/花窗/霓虹灯牌。
  2. **`top_washout_band`**：区分“整幅横跨左右边界 `>85%` 宽度、垂直方向呈线性 alpha 雾化衰减且覆盖在建筑线条之上的泛白蒙版（水平方差极低 $\sigma_x < 6$）”与“有云层/建筑遮挡关系的自然户外天空”。
  3. **`anti_web_pill_chrome`（截图层）**：仅当未提供 DOM `ui_chrome_audit`（离线纯图模式）时启用截图兜底，且必须通过轮廓角点曲率检验（扫描连通域四角是否存在 `R >= 10px` 的对称圆弧内缩空白且边缘无高频金属雕花纹理），严禁仅凭深色底色误杀直角/切角黑铁铭牌。
  4. **前景单色泥浆检测**：去掉 `sat_p95 < 0.56` 后门（高饱和全紫/全青同样拦截），并将全局 `5%` 直方图改为 **局部显著性滑窗（如 `32×32` 网格 Top-K 高频前景块的 OKLCH 色差分布）**，使占屏 `0.5%~2%` 的高对比主角焦点色能被准确识别。

---

### `[P1-02]` `ART-V42-01` 与烘焙色板审计硬卡 HSV 饱和度，直接误杀《Hollow Knight》等高明度低饱和商业主角，且纸面 `ART_BIBLE.json` 与实际像素零绑定

- **文件路径与行号/函数名**：
  `design_v2/verifiers/art_taste_and_bible_verifier.py` — `audit_art_bible_contract()` 第 `171, 190-227` 行、`_audit_baked_palette_separation()` 第 `473-555` 行
- **复现证据与缺陷分析**：
  1. **自相矛盾误杀标杆作品《Hollow Knight》**：
     第 `171` 行报错文案亲自点名推荐 `Hollow Knight` 作为商业标杆，但第 `202` 行硬卡 `if s_hero < 0.35:`、第 `549` 行硬卡 `if h_stat["p90_sat"] < 0.30:`！《Hollow Knight》小骑士的核心视觉辨识度恰恰来自**极高明度象牙白面具（`#F2F4F8`，HSV `sat = 0.02`）与深蓝灰幽邃背景的强烈明度反差（Value Contrast `luma_delta > 180`）**。实测探针 `2_HOLLOW_KNIGHT_BIBLE` 输入《Hollow Knight》真实配色圣经，当场被报错拦截：`"ART_BIBLE weak hero focal accent saturation=0.02 (< 0.35)"`！
  2. **互补色精灵的圆均值色相坍缩 Bug（第 `507-508` 行）**：
     `mean_hue = rad2deg(arctan2(mean(sin(rad)), mean(cos(rad))))` 对整个精灵全部像素求单一角度均值。若主角身穿暖铜甲（`30°`）配亮青围巾（`210°`，标准互补色高级配色），正余弦向量相互抵消，均值坍缩到毫不相干的中间色相（如 `120°` 绿色，此时恰与森林地砖色相撞车被误杀！）。
  3. **纸面圣经与真实像素脱节**：
     `audit_art_taste_and_bible` 从未核验 `ART_BIBLE.json` 中声明的 `hero_focal_accent` / `enemy_threat` / `terrain_mid` 是否真的出现在 `baked_assets/hero_*.png` 与实机截图中——Agent 只需在 `ART_BIBLE.json` 填一组鲜艳假 Hex，实际贴图哪怕不按圣经上色，只要贴图间凑够 `26°` 色差即可混过 `ART-V42-01`。
- **明确修复方案**：
  1. 切换至 **OKLCH 感知色域**（详见 `P2-01`），将主角剥离判据升级为**色度剥离或明度剥离的析取契约**：当 $|\Delta L_{OK}| \ge 0.38$（如《Hollow Knight》《Limbo》《Ori》高明度纯白发光主角对暗景）时豁免高色度下限；否则要求主角主色或焦点辅色 $C_{OK} \ge 0.11$ 且与地形/敌群 $\Delta E_{OK} \ge 0.22$。
  2. 对每个精灵提取 **主色簇 + 高色度焦点辅色簇（2-medoids / Top-20% 显著簇）** 而非全像素单一圆均值，并强制校验 `baked_assets/hero_*` 的实测色簇与 `ART_BIBLE.json["palette_roles"]["hero_focal_accent"]` 的 $\Delta E_{OK} \le 0.18$。

---

### `[P1-03]` `ART-V42-03` 反单帧木偶门禁存在“同图复制 4 份 100% 绕过”漏洞，且文件命名/长宽比约束误杀 `2×2` 精灵图集、未校验实机帧切换

- **文件路径与行号/函数名**：
  `design_v2/verifiers/art_taste_and_bible_verifier.py` — `audit_multi_frame_animation_assets()` 第 `608-725` 行
- **复现证据与缺陷分析**：
  1. **零像素差分校验：把同一张静态 `hero_run.png` 复制 4 份即可 100% 绕过（已实测复现）**：
     第 `638-647` 行仅用 `len(run_slice_files)` 统计文件名匹配 `hero_run_\d+\.png` 的个数，**从未打开图片核验各帧之间是否存在真实姿态变化**！实测探针 `4A_IDENTICAL_4_FRAMES_BYPASS` 将同一张纯静态 PNG 复制为 `hero_run_0..3.png`，直接返回 `{"multi_frame_ok": true, "hero_run_frames_detected": 4, "issues": []}`！
  2. **图集几何与元数据误杀**：
     - 第 `663` 行在回退读取 `ART_BIBLE.json` 时查找键 `"animations" / "spritesheets" / "sheets"`，而第 `251` 行规范规定的键名却是 `"animation_frame_plan"`（自家左脚踩右脚，永远读不到！）；
     - 第 `671` 行硬卡 `aspect >= 2.6`，直接误杀标准 Power-of-Two `2×2` 或 `3×2` 网格精灵图集（如 `512×512` 4 帧方形 Atlas，`aspect = 1.0 < 2.6`）；
     - 第 `640` 行前缀仅匹配 `hero|heroine` + `run|walk|move`，若项目命名为 `player_run_0..3.png`、`knight_stride_0..3.png` 或 `avatar_fly_0..3.png`（`shmup_survivors` 战机推进帧！）则直接误杀。
  3. **未校验实机运行态是否真正播放了多帧**：
     磁盘躺着 4 张切片不代表渲染循环切换了帧（正如 `reference_audit` 5 张截图中主角姿态 100% 像素级雷同）。
- **明确修复方案**：
  1. 对 `run_slice_files`（或按图集 `rows × cols` 切出的子帧）强制计算**相邻帧归一化 Alpha 剪影 IoU / 像素 L1 差分**：要求至少 `>= 3` 对相邻帧满足 `mean_abs_diff >= 3.5`（或 Alpha 掩码异或占比 `>= 4%`），彻底封死同图复制与 `1px` 平移造假。
  2. 支持 `grid_cols × grid_rows` 图集元数据、兼容 `animation_frame_plan` 键名，并为 `shmup_survivors` 扩展 `player|ship|craft|avatar` + `fly|thrust|idle|move` 命名匹配；在 `blackbox_playtest_runner.mjs` 移动探针期间采样主角局部包围盒连续 6 帧图像哈希以确认实机动画在播放。

---

### `[P1-04]` `FEEL-V42-01` 仍残留“省略/驼峰 `max_shake_roll_deg` 绕过零震屏检测”与“单帧空遥测绕过”两大后门，且未校验渲染器旋转绑定

- **文件路径与行号/函数名**：
  `design_v2/verifiers/game_feel_telemetry_verifier.py` — `audit_ablation_summary_feel_metrics()` 第 `229-276` 行、`audit_game_feel_and_impact_readiness()` 第 `386-389, 449-471` 行
- **复现证据与缺陷分析**：
  1. **省略 `"max_shake_roll_deg"` 字段（或使用驼峰 `"maxShakeRollDeg"`）即可 100% 绕过零震屏拦截**：
     看第 `251-261` 行：
     ```python
     if "max_shake_roll_deg" in r and r["max_shake_roll_deg"] is not None:
         ...
         shake_values.append(abs(val))
     peak_shake = max(shake_values) if shake_values else None
     if total_hits > 0 and shake_values and peak_shake is not None and peak_shake < 0.10:
         violations.append(...)  # <-- 当 shake_values 为空列表 [] 时，条件直接为 False！
     ```
     只要 Agent 生成的 `ablation_report.json` 不写 `"max_shake_roll_deg"` 键（或写成 JS 常见驼峰 `"maxShakeRollDeg"` / 设为 `null`），`shake_values` 为空，`total_hits = 500` 也**零报错放行**！
  2. **1 帧静态空遥测 `frames: [{"x":0,"y":0,"vx":0,"vy":0}]` 即可置 `telemetry_checked = True` 绕过无实机探针拦截**：
     第 `386` 行仅判断 `if isinstance(frames, list) and len(frames) > 0: telemetry_checked = True`，而 `verify_track_c_interactive_presentation` 在 `press_frames == []` 时返回 `0` 个违例。实测探针 `6_FEEL_BACKDOOR_BYPASS` 传入 `hits_landed: 50`（无 `max_shake_roll_deg` 键）+ 1 帧静态 `frames`，在 `require_feel=True` 下直接返回 `{"feel_ok": true, "violations": 0}`！
  3. **`sim_core` 死字段欺骗（Renderer 未绑定 `ctx.rotate`）**：
     即便 `sim_core.js` 在命中时将 `state.cameraShakeRollDeg = 0.5` 设为非零数字通过了 `F8`，若 `dist/index.html` 的 Canvas2D/WebGL 渲染器根本没调用 `ctx.rotate(...)` 消费该字段，玩家肉眼看到的震屏依然是 **0**！
- **明确修复方案**：
  1. 在 `audit_ablation_summary_feel_metrics` 中兼容 `max_shake_roll_deg / maxShakeRollDeg / peak_shake_roll_deg`；当动作类 `total_hits > 0` 且 **`not shake_values`（字段缺失）或 `peak_shake < 0.15`**（与 `F8` 的 `0.15°` 阈值统一，消除 `0.10` vs `0.15` 阈值分裂）时一律触发 `PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT`。
  2. 要求有效 `telemetry_checked` 必须满足 `len(frames) >= 120` 且至少包含 `>= 1` 次 `input_just_pressed` 事件与非零位移；对于具备 `LudusSimCore` 的实时动作项目，`live_probe_passed` 应作为硬性必要条件（`AND` 而非 `OR`）。
  3. 在源码/黑盒渲染审计中核验 HTML 渲染函数确实将 `cameraShakeRollDeg`（或 `shakeRoll`）绑定到了 `ctx.rotate` / 相机投影矩阵旋转项。

---

### `[P1-05]` `game_feel_live_probe.py` 8 项物理探针强耦合内部测试桩约定，遇到深拷贝 `getSnapshot()`、二段跳主角、假顿帧计数器、像素单位或单文件 HTML 即误报或漏放

- **文件路径与行号/函数名**：
  `design_v2/verifiers/game_feel_live_probe.py` — `loadSim()` 第 `43-65` 行、`makeRoom()/createSim()/stepSim()` 第 `80-126` 行、`F1` 第 `204-215` 行、`F5` 第 `335-386` 行、`F6` 第 `389-448` 行、`F7/F8` 第 `451-674` 行（及 `genre_cartridge_verifier.py` 第 `168` 行同类 `vm` 沙盒）
- **复现证据与接口兼容漏洞清单**：
  1. **直接篡改 `s.getSnapshot()` 返回值，遇到规范深拷贝/不可变快照立刻失效（第 `101-104, 398-404, 462-467, 604-609` 行）**：
     `createSim`、`F6`、`F7`、`F8` 均假设 `s.getSnapshot()` 返回的是引擎内部可变状态的裸引用，直接对其执行 `sn.enemies.forEach(e => e.alive = false)`、`sn.player.y = 11.5`、`e0.x = before.player.x + 1.1`。一旦真实游戏遵循工程最佳实践在 `getSnapshot()` 中返回浅/深拷贝副本（`structuredClone` / `{...player}`），且初始化时将角色吸附地面或将敌人生成在默认 `x=10.5`，所有外部坐标篡改全部失效，`F6`（`landFrame=1 < 5`）与 `F7/F8`（砍空气 `hitConfirmed=false`）立即**假失败**！
  2. **二段跳（Double Jump）银河城主角在 `F5` 必被误杀、在 `F6` 零缓冲却假通过**：
     - `F5_COYOTE_TIME_LIVE`（第 `370-371` 行）：要求走离平台悬空第 `10f` 按跳必须失败（`c10.jumpedUp === false`）。但自带二段跳（`airJumpsLeft >= 1`）的银河城主角在悬空第 `10f` 按跳会合法触发**空中二段跳**（`vy < -1.0`），被 `F5` **100% 误杀**！
     - `F6_JUMP_BUFFER_LIVE`（第 `422-427` 行）：在落地前 `3f`（空中）按下 `jumpPressed: true`。若游戏自带二段跳但**完全没写跳跃输入缓冲（Jump Buffer = 0f）**，角色会在 `landFrame - 3` 当场触发空中二段跳向上飞起，导致在 `f == landFrame` 时满足 `vy < -1.0` 或 `f == landFrame + 1` 时满足 `!sn.player.grounded`，被 `F6` **100% 误判为具备跳跃缓冲假放行**！
  3. **`F8_IMPACT_ENVELOPE_LIVE` 假顿帧计数器绕过（已实测复现）**：
     `F8`（第 `629-656` 行）只检查 `readHitStop(sn)` 返回的数字在 `[2..10]` 之间，**完全不核验顿帧期间角色/敌人的位移积分与攻击帧是否真正冻结**！实测探针 `3_FAKE_HITSTOP_NO_FREEZE_F8` 将物理冻结 `return getSnapshot()` 整段删掉（仅保留 `hitStopFrames -= 1` 空跑计数器），`F8` 照样返回 `passed: True`！
  4. **硬编码米制/每秒速度量纲与单参 `s.step(normalized)`**：
     硬编码 `floorY: 18.0`、`player.h = 1.65`、`sustainMax > 0.5`、`vy < -1.0`、`e0.x = player.x + 1.1`。若真实游戏采用像素坐标（`1280×720`, `player.h = 48`）或每帧位移速度（如 `0.18 u/frame = 10.8 u/s < 0.5`），或采用 `step(dt, input)` / `step(1, input)`（如 `window.arcade.step(1, inp)` 的双参签名）或 ESM `export`，探针全线崩溃或误判。
  5. **单文件 `dist/index.html` 的 `vm.createContext` 缺浏览器全局对象静默失败（第 `52-63` 行）**：
     单文件 HTML 通常将 `LudusSimCore` 与渲染引导写在同一个 `<script>` 块中，脚本内一旦出现 `document`、`performance`、`requestAnimationFrame`、`localStorage`、`Float32Array` 或顶层 `const LudusSimCore = ...`（`vm` 中顶层 `const` 不会挂到 `sandbox` 属性上），`try { vm.runInContext(...) } catch (_) {}` 会静默吞掉 `ReferenceError` 并报 `LIVE_PROBE_SIM_CORE_UNAVAILABLE`！
  6. **`F1` 斜向归一化探针耦合了隔帧连点（第 `208` 行）**：
     `moveX: f % 2 === 0 ? 1 : 0, moveY: 1` 只在偶数帧按 X。对于加速度需要 4~6 帧爬升的俯视角游戏，隔帧松开 `moveX` 使 `vx` 仅爬升至 `~0.15 * vmax`，此时即便完全没写斜向向量归一化，$\sqrt{0.15^2 + 1^2} = 1.011 \le 1.015$ 也会漏检 `1.414x` 斜向超速漏洞！
- **明确修复方案**：
  1. 通过 `createSimulation({ rooms: [roomCfg] })` 构造初始 `spawn` 与 `enemies` 精确位置，**严禁在外部直接篡改 `getSnapshot()` 返回的对象属性**；支持 `s.step.length >= 2 && typeof firstArg === 'number'` 自适应探测或明确在 `SPEC_CONTRACT_V4.md` 锁死 `LudusSimCore` TypeScript/JSDoc 接口契约。
  2. `makeRoom` 从 `Sim.ROOM_CONFIGS[0]` 自动推断世界坐标尺度 `unitScale = player.h || 1.65`（所有偏移量如敌我间距 `1.3 * unitScale`、起跳速度阈值 `-0.5 * unitScale` 全部按 `unitScale` 归一化）。
  3. **修复二段跳悖论**：在 `F5` 与 `F6` 中，若角色存在二段跳属性（或探测到高空无土狼帧仍能起跳），在 `F5` 先验证“平地起跳落地前耗尽空中跳次数”或对比“走落悬崖（土狼起跳不消耗空中跳额度 vs 第 10f 按跳消耗空中跳额度 / 单跳模式下被拒）”；在 `F6` 必须校验 **`f == landFrame`（或 `landFrame - 1`）确实发生过 `grounded === true` 触地转换后才再次起跳**，杜绝空中二段跳伪装成落地缓冲！
  4. **修复 `F8` 真顿帧校验**：在 `hitStopFrames > 0` 的冻结帧内同时传入 `{ moveX: 1 }`，校验冻结帧内 `|Δplayer.x| < 1e-4`（或攻击帧计数暂停推进），确保顿帧是真实物理/动画冻结而非空壳变量。
  5. **修复 `F1`**：将“单轴高频连点探针”与“双轴持续按住 `{ moveX: 1, moveY: 1 }` 30 帧斜向速度上限探针”拆分为两次独立测量。
  6. 在 `vm` 沙盒补齐 `Float32Array, Uint8Array, performance, Date, setTimeout, requestAnimationFrame: () => 0` 与最小无头 `document` 桩，并在 `sim_core.js` 加载失败时回退支持 `import(pathToFileURL(simPath))` 动态加载 ESM。

---

### `[P1-06]` `"serif"` 子串匹配 `"sans-serif"` 致双端默认系统字体检测沦为死代码，且 `auditUiChromeTaste` 误杀科幻字体/圆形徽章/内层血条并漏检移动端与 Boss 房

- **文件路径与行号/函数名**：
  1. `design_v2/verifiers/art_taste_and_bible_verifier.py` — `_audit_source_saas_pill_chrome()` 第 `576-588` 行
  2. `design_v2/verifiers/blackbox_playtest_runner.mjs` — `auditUiChromeTaste()` 第 `375-476` 行、`run()` 第 `1021-1030, 1050-1055, 1065-1123` 行
- **复现证据与缺陷分析**：
  1. **经典正则乌龙：`serif` 命中 `sans-serif`（已实测 100% 复现）**：
     - Python 端第 `584` 行：`r"@font-face|Cinzel|...|serif"`
     - Node 端第 `378` 行：`const gameDisplayRe = /(cinzel|...|serif)/i;`
     因为字符串 `"sans-serif"` **原生包含子串 `"serif"`**，任何写有标准 CSS 回退栈 `font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif;` 的网页，都会命中 `serif` 并被判定为“使用了高级衬线展示字体”！实测探针 `1_SANS_SERIF_DEAD_CODE` 直接返回 `'has_system_sans_only': False`——双端默认系统无衬线字体检测在真实 CSS 上**几乎 100% 失效**！
  2. **修复 `sans-serif` 后立即暴露的第二重误杀：硬编码中世纪衬线字体白名单误杀科幻 / 赛博 / 音游 / 像素无衬线定制字体**：
     `genericSansRe` 把末尾兜底词 `sans-serif` 也算作违规，而 `gameDisplayRe` 仅硬编码了 15 个词（80% 是 `Cinzel`/`Cormorant`/`Georgia` 等中世纪衬线体）。一旦修复了 `(?<!sans-)serif`，所有使用 `@font-face` 引入 `Chakra Petch`、`Rajdhani`、`Exo 2`、`Bebas Neue`、`VT323`、`DotGothic16`、`ZCOOL` 等专业科幻/街机/像素字体的音游与弹幕游戏（CSS 末尾带 `, sans-serif` fallback）都会被误杀！
  3. **DOM 选择器误杀 `1:1` 圆形徽章与雕花框内的 `.hp-bar-fill` 内层填充条（第 `420, 440-444` 行）**：
     - `isPill = br >= 16 || (r.height >= 16 && br >= r.height * 0.42)` 未限制长宽比 `r.width > r.height * 1.35`，且 `hasImgOrSvg` 只认 `url(` 与子 `<svg>`（不认 `<canvas>` 或多层金属 `conic-gradient/radial-gradient`），导致正圆形哥特魂球/印章槽被误判为 SaaS 胶囊；
     - `[class*="hp-bar"]` 同时命中外层雕花容器与内层纯色血量填充条 `<div class="hp-bar-fill">`，内层填充条 `backgroundImage === 'none'` 且自身内部没有 `<svg>`（`<svg>` 在父级边框层），直接被误杀为 `flat_unornamented_solid_hp_or_boss_bar`！
  4. **采样时机盲区与 `report.ok` 断路**：
     - 第 `1021-1029` 行：先切到 `mobileVp` 截完 `blackbox_mobile_viewport.png`，切回 `desktopVp` 后才跑 `auditUiChromeTaste(page, 'gameplay')`——导致仅在移动端显示的 7 个巨型粗糙虚拟触控胶囊键（见 `blackbox_mobile_viewport.png`）完全逃过 DOM 审计；
     - 第 `1050-1055` 行：打到 Boss 房（Shot 4）时**未再调用 `auditUiChromeTaste(page, 'climax')`**，导致仅在 Boss 战出现的 DOM Boss 血条逃过审计；
     - 第 `1109-1123` 行：`uiChromeAudit.issues` 从未汇入 `report.issues`，单独运行 `blackbox_playtest_runner.mjs` 时即便满屏 SaaS 胶囊仍返回 `ok: true, exitCode: 0`。
- **明确修复方案**：
  1. 用正则 `(?<![a-zA-Z-])serif\b` 匹配独立 `serif` 族，并优先检测页面是否存在有效加载的 `@font-face` / `document.fonts` 自定义游戏字体族（计算样式首字体不属于 `-apple-system/BlinkMacSystemFont/system-ui/Segoe UI/Arial/Helvetica/PingFang SC/Microsoft YaHei` 即视为定制字体，兼容科幻/音游几何字体）。
  2. `isPill` 增加胶囊长宽比条件 `r.width >= r.height * 1.45`；血条检查若元素存在祖先元素（2 层以内）带有 `<svg>`、`border-image`、`clip-path` 或多层渐变边框饰框，则豁免其内层 `.fill` 子节点。
  3. 在 `mobileVp` 激活态与 Shot 4 Boss 战阶段均执行 `auditUiChromeTaste`，并将严重 UI 品味违规同步计入 `blackbox_playtest_runner.mjs` 的状态报告。

---

### `[P1-07]` `blackbox_playtest_runner.mjs` 的 `probeInputToPixelLatency` 忽略 `stateMoved === false`，常驻背景动画可致坏死键位假通过，且 `Math.min` 掩盖跳跃/攻击失灵

- **文件路径与行号/函数名**：
  `design_v2/verifiers/blackbox_playtest_runner.mjs` — `probeInputToPixelLatency()` 第 `478-610` 行
- **缺陷机理**：
  1. `probeSetup` 仅在空闲态采样 **1 对相邻帧**（`fA -> fB`，第 `507-515` 行）估算 `baselineDrift`，随后对 `move`、`jump`、`attack` 连续测量 8 帧相对 `base` 的累积亮度差 `mad > Math.max(0.18, baselineDrift * 1.28)`。只要画面中有火把闪烁、旋转圆锯、飘落灰烬或敌人巡逻（累积 2~3 帧的 `mad` 极易超过单帧 `baselineDrift * 1.28`），**即使键盘事件监听完全失效（第 `583` 行算出的 `stateMoved === false`！），第 `580` 行也完全不检查 `stateMoved`，直接判定 `firstResponseFrame = 1, withinSwink100ms6fLimit = true`**！
  2. 第 `596` 行对 `move`、`jump`、`attack` 三个动作取 **`Math.min(...observedFrames)`** 而非校验核心动作均响应：即便 `Space`（跳跃）和 `KeyJ`（攻击）完全失灵（`firstResponseFrame: null`）或延迟高达 `15f`，只要 `move` 过了就判 `PASS`！
  3. 第 `481` 行 `document.querySelector('canvas')` 固定抓取 DOM 第一个 `<canvas>`——若游戏采用双层 Canvas（底层静态背景 `<canvas id="bg">` + 上层动态角色 `<canvas id="fg">`），探针永远采样静态背景层并误报无响应。
- **明确修复方案**：
  1. 选择可见面积最大（或对所有可见 `<canvas>` 合成采样）的游戏主画布；在每次按键前重新采样连续 `4` 帧的最大帧间漂移作为局部 `baselineDrift`。
  2. 当 `window.arcade?.getState` 存在且 `stateMoved === false`（且攻击态/动画帧也未变化）时，禁止将背景环境漂移记为有效输入响应；要求 `move` 与至少一项主动作（`jump`/`attack`）均在 `<= 6f` 内响应（`worstActionResponseFrame <= 6`）。

---

### `[P1-08]` `genres/*.json` 新增 v4.2 阈值块 100% 悬空未读、旧 `ART-V2-03` 强搜 `"bloom"` 反向逼出大光球，且 `land_raw_art.py` 存在 `/tmp/*.pptx` 串包与自绘图签发漏洞

- **文件路径与行号/函数名**：
  1. `design_v2/genres/{platformer_action,shmup_survivors,rhythm,ccg_strategy_avg}.json` — `v42_art_taste_requirements` 与 `v42_live_feel_probe_thresholds`
  2. `design_v2/verifiers/commercial_art_and_depth_gate.py` — 第 `460-485` 行、`analyze_render_medium()` 第 `559-561` 行、第 `719-743` 行
  3. `design_v2/foundry/land_raw_art.py` — `run_preflight()` 第 `61-66` 行、`sign_provenance()` 第 `226-258` 行
- **缺陷机理**：
  1. **`genres/*.json` 配置与代码完全脱节（100% Dead Config）**：4 个品类 JSON 文件中精心编写的 `v42_art_taste_requirements` 与 `v42_live_feel_probe_thresholds` 在全仓 `.py`/`.mjs` 中读取次数为 **`0`**，校验器全部使用硬编码常量。
  2. **旧门禁 `ART-V2-03` 与新门禁 `ART-V42-02` 左右互搏**：`commercial_art_and_depth_gate.py:559-561, 738-743` 强制源码必须匹配正则 `kawase|bloomPass|emissiveMask|u_bloomThreshold|bokeh|bloom` 且截图 `luma_dr_p95_p05 >= 90` 否则 `ART-V2-03` `HARD_BLOCK`！在 Canvas2D 单文件游戏中，生成模型为了凑过 `ART-V2-03` 的 `"bloom"` 与高动态范围指标，最常见的做法就是写一个 `drawBloom()` 画超大 `radialGradient` 亮黄光球——随后又被 v4.2 的 `ART-V42-02` 拦下！
  3. **`land_raw_art.py` 血统与串包隐患**：
     - 第 `63` 行 `for d in (raw_dir, project_root, Path("/tmp"))` 扫描全局 `/tmp/*.pptx`：多项目并行跑在宿主机时极易把别的项目留在 `/tmp` 的 `.pptx` 误判为当前项目的原画通道；
     - 第 `237-245` 行 `sign_provenance()` 计算出了 `raw_art/*` 的 `flat_piecewise_ratio`，但**无论 `flat_piecewise_ratio` 高达 `0.85`（纯脚本几何色块伪造图）都照常签发 `multimodal_provenance.json`**，且 `commercial_art_and_depth_gate.py:466-482` 校验 provenance 时也只对 SHA-256 而不校验 `raw_art/bg_*.png` 的 `flat_piecewise_ratio <= 0.25`（精灵前景检了 `baked_assets/`，但脚本自绘的几何纯色 `raw_art/bg_*.png` 逃过了拦截！）。
- **明确修复方案**：
  1. 在 `art_taste_and_bible_verifier.py` 与 `game_feel_live_probe.py` 中统一调用 `load_genre_cartridge(genre)` 动态加载阈值，消灭硬编码。
  2. 将 `ART-V2-03` 升级为认可 **AgX 色调映射 / Hald-LUT / 法线边缘受光 / 克制定向光束 (`directionalRim` / `contactAO` / `agxTonemap`)**，不再倒逼 Canvas2D 滥用全屏假 Bloom 大光球。
  3. 从 `land_raw_art.py:run_preflight` 移除无命名空间隔离的全局 `Path("/tmp")` 扫描；在 `sign_provenance` 及 `commercial_art_and_depth_gate.py` 中对 `flat_piecewise_ratio > 0.30` 的疑似脚本自绘 `raw_art` 拒绝签发/放行。

---

### `[P1-09]` 字节码缓存残留旧宿主机路径 & `test_ludus_v42_gates.py` 路径泄漏扫描未豁免审计报告文档

- **文件路径与行号/函数名**：
  1. `design_v2/verifiers/__pycache__/*.pyc` 与 `design_v2/foundry/__pycache__/*.pyc`
  2. `design_v2/verifiers/test_ludus_v42_gates.py` — 第 `745-758` 行
- **实测证据**：
  1. 业务源码（`.py`/`.mjs`/`.json`）确已 100% 清零旧路径，但扫描二进制缓存发现 **7 个历史 `.pyc` 文件**（含源码已删除的孤儿字节码 `foundry/__pycache__/nano_banana_live2d_foundry.cpython-311.pyc` 以及 5 个旧 `cpython-311.pyc`）内部仍残留旧机器路径常量字符串。
  2. `test_ludus_v42_gates.py:753` 遍历 `design_v2/` 下全部 `.md` 文件检查旧路径字面量时，仅豁免了 `{"test_ludus_v42_gates.py", "08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md"}`，未豁免 `CARBON_AUDIT_REPORT*.md` 等审计报告文件（若报告原样引用被审计的旧路径字面量如 `/Users/lincoln` + `.law` 或 `/Volumes/` + `ORICO`，会误触发该单测失败）。
- **明确修复方案**：
  清理 `design_v2/**/__pycache__` 下陈旧的 `cpython-311.pyc` 与孤儿 `nano_banana_live2d_foundry.*.pyc`；在 `test_ludus_v42_gates.py:753` 仅扫描代码/配置/提示词模板或豁免 `*AUDIT_REPORT*.md`。

---

### `[P1-10]` 独立肉眼审美诊断：`reference_audit/ludus_platformer_v4/` 五张实机截图中仍被 v4.2 漏放的 6 类低级品味缺陷

亲自逐张审阅 `blackbox_01_title_entry.png`、`blackbox_02_stage_open.png`、`blackbox_03_mid_progression.png`、`blackbox_04_climax_progression.png` 与 `blackbox_mobile_viewport.png`，对照 v4.2 实跑拦截 JSON，除已被 v4.2 命中的大光球、顶雾带、顶部胶囊 HUD 与土黄同色问题外，**以下 6 类一眼廉价的低级美术品味缺陷在 v4.2 中既无 CV 算子拦截，提示词也未约束到位**：

1. **`blackbox_04_climax_progression.png`：Boss 头顶极其廉价的 Canvas `ctx.fillRect` 单色无框橘黄细长条血条（漏检！）**
   - **肉眼病灶**：画面右侧 Boss（时律钟卫）头顶悬浮着一条毫无边框、无底槽、无刻度、无铭牌的纯扁平单色 `#EAB348` 矩形色块（约 `115×7 px`），瞬间把哥特钟楼 Boss 战拉低到 Flash 小游戏质感。
   - **漏检根因**：该血条由 Canvas2D `fillRect` 直接绘制而非 DOM 节点，`auditUiChromeTaste` 的 DOM 选择器 `[class*="boss-hp"]` 完全看不见（且 `auditUiChromeTaste` 根本没在 Shot 4 执行）；截图级 `_detect_screenshot_saas_pill_chrome` 又只扫顶部 `8.5%` 区域。
   - **修复方案**：在截图战斗区检测 `width >= 50px, height in [3..14]px`、内部行方差 `== 0`（零纹理纯单色水平实心矩形条），并在 `wave2_stage_integrator/PROMPT.md` 明令禁止无框 `ctx.fillRect` 头顶血条（Boss 血条必须使用带雕花边框/分段刻度的屏幕固定铭牌框或带暗底边框的纹理血槽）。

2. **`blackbox_03_mid_progression.png` & `blackbox_04_climax_progression.png`：半空悬空无端头垂直贴图条与双端头硬拼跳台（漏检！）**
   - **肉眼病灶**：`blackbox_03` 左中上方（`x≈40%, y≈9%..45%`）凭空悬浮着一条上下均不接地的细长垂直金色花纹条（把地面/墙体贴图竖着重复平铺了 4 格，上下两端呈 90° 刀切裸露，无顶梁连接也无底托收口）；`blackbox_04` 中央与左右跳台把带左右金属包角的单块跳台贴图直接水平硬拼（`[===][===]` 中间出现双金属端头接缝）；`blackbox_03` 地表哥特尖拱砖在右侧高台被生硬垂直叠砌了 3 层当实心泥土用，且深渊断崖处呈一刀切直线。
   - **修复方案**：在 `wave2_art_foundry` 与 `wave2_stage_integrator` 规范中强制 **9-Slice / Left-Mid-Right 三段式跳台拼接** 与 **Surface Top vs. Deep Fill 内芯砖分离**，严禁无支撑悬空垂直碰撞条；新增 CV 连通域检测拦截悬空窄条高对比矩形切边。

3. **`blackbox_01..04.png`：1D 墙纸式机械周期平铺地砖与全屏 5 图完全定格的静态木偶（漏检！）**
   - **肉眼病灶**：底部地面将同一块 `72px` 宽的哥特尖拱砖连续水平复制了 **18 次**，无任何 A/B/C 破损变体、青苔裂纹或前景遮挡柱打破周期感；且从标题页 `01` 到终局 Boss 战 `04` 共 **5 张截图中主角姿势 100% 像素级一模一样**（斜举单剑半蹲定格滑行）。
   - **修复方案**：新增地面带 1D 归一化自相关（Normalized Autocorrelation）周期峰值算子（当周期滞后 `lag in [32..160]px` 处自相关系数 `> 0.92` 时告警/拦截单砖机械平铺，强制 `>= 3` 种变体砖混排 + 装饰贴花）；黑盒探针跨截图裁剪主角局部剪影验证姿态非恒等。

4. **`blackbox_02..04.png`：严重“剪纸贴画浮空感”（零环境光融合、敌人悬空、主角脚底反画成半透明白圆片！）（漏检！）**
   - **肉眼病灶**：所有前景角色、圆锯与 Boss 均呈高明度米黄色剪纸贴在深蓝黑背景上，完全没有吃进场景的冷蓝环境光；敌人与 Boss 脚底 **0 接触阴影**，甚至悬空浮在跳台金线之上；最荒谬的是 `blackbox_02` 与 `blackbox_04` 主角双脚之间画的不是深色 Contact AO 影，而是一团**半透明白色圆片伪影**！`blackbox_01/02` 左侧跳台上的挂钟支架更是直接钉在虚空背景空气上！
   - **修复方案**：落地 `P2-02`（Hald-LUT 统一环境调色）+ `P2-03`（2D 法线边缘受光）+ 脚底接触带暗度校验算子（校验角色脚底接地点下方 `4px` 邻域均值明度必须低于相邻地面基准明度，严禁脚底发白或浮空）。

5. **`blackbox_01..04.png` 左侧 `28px` 垂直黑边裁切缝 & `blackbox_mobile_viewport.png` 左右大死黑边与粗糙汉字触控键（漏检！）**
   - **肉眼病灶**：4 张桌面截图最左侧 `x = 0..28px` 均有一条明显的近全黑垂直断层缝（背景图未铺满视口/相机偏移露底），而 `commercial_art_and_depth_gate.py:233` 只算了 `flat_solid_rows`（水平行方差）完全没算 `flat_solid_cols`（垂直列方差）！移动端截图左右两侧各有大片纯黑死边，顶部 HUD 胶囊一半悬在画面外黑边上，右下角 4 个圆角黑框直接印着系统黑体“冲刺 / 弹反 / 斩击 / 跳跃”遮挡了 22% 地面视野。
   - **修复方案**：在 `run_visual_gate_metrics()` 中补齐 `flat_solid_cols`（拦截 `col_std < 1.2` 列数 `> 8` 的垂直裁切黑边/Pillarbox 露底），并要求移动端采用 `cover` 视差延展背景与游戏化图标虚拟键（剑/靴/盾纹章 SVG 而非纯汉字圆角框）。

6. **`blackbox_01_title_entry.png`：标题页直接裸放 Room 0 调试关卡导致跳台大钟与按键栏视觉撞车 + 纯系统黑体标题字（漏检！）**
   - **肉眼病灶**：标题页没有专属主视觉构图，直接把 Room 0（含左下角罚站主角、3 块浮空跳台、3 个刺眼大光球路灯）垫在后面，导致左侧跳台上的大铜钟正好顶在黑色胶囊说明栏左下角；主标题“烬羽回廊”更是毫无字形设计、金属质感或纹章衬底的默认系统无衬线粗体白字。
   - **修复方案**：在 `ART_BIBLE.json` 与 `wave2_art_foundry` 契约中强制要求生成专属 `title_key_art`（或标题态隐藏杂乱跳台/敌人碰撞物、切换主视觉景深构图 + 定制 SVG 纹章衬底标题徽标）。

---

## 4. P2（高价值增强：开源通用美术品味栈无缝融合工程处方）

针对审核任务书第 1.3 与第 6 节要求，以下给出将开源社区最有效的 6 大通用美术品味技术无缝落入 `design_v2/` 的精确工程处方（全部遵循 **“零重型外部强依赖即可离线确定性运行 + 宿主机装有开源 CLI/权重时自动无感加速桥接”** 的双模插件架构）：

### `[P2-01]` 用 **OKLCH 感知均匀色域算子** 全面替换粗糙 RGB/HSV 色差与均值色相
- **落点文件**：新建 `design_v2/verifiers/oklch_palette_engine.py`，接入 `art_taste_and_bible_verifier.py`（替换 `_rgb_to_hls_deg`、`_hsv_arrays`、`audit_art_bible_contract`、`_audit_baked_palette_separation`、`_detect_screenshot_monochrome_foreground`）。
- **核心算法（纯 NumPy ~40 行，零第三方依赖）**：
  1. 执行精确 sRGB 逆伽马变换转线性光 RGB，经 Björn Ottosson 标准 $M_1$ 矩阵转锥体响应 $LMS$，取立方根 $\sqrt[3]{LMS}$ 后经 $M_2$ 矩阵得 $(L, a, b)$，再转极坐标 $(L \in [0,1], C = \sqrt{a^2+b^2}, h^\circ = \operatorname{atan2}(b,a))$。
  2. **双簇（主色 + 高色度焦点辅色）提取**：对 `baked_assets/hero_*.png` 使用加权 K-Medoids ($K=3$) 提取面积主簇与最高 $C$ 焦点簇，彻底解决互补色圆均值抵消 Bug。
  3. **感知剥离铁律（兼容暗黑纯白主角与高彩主角）**：
     $$\Delta E_{OK}(\text{hero}, \text{env}) \ge 0.22 \;\land\; \Big(|\Delta L_{OK}| \ge 0.35 \;\lor\; \big(C_{\text{hero,focal}} \ge 0.11 \land |\Delta h^\circ| \ge 32^\circ\big)\Big)$$
     既让《Hollow Knight》式象牙白面具主角自然通关，又精准封杀土黄/全紫/全青单色泥浆，同时强制校验实机切片与 `ART_BIBLE.json` 声明色板的 $\Delta E_{OK} \le 0.18$。

### `[P2-02]` 内置 **3D Hald-LUT 统一环境调色 + AgX Filmic 高光滚降烘焙器**（含 `ozwaldorf/lutgen-rs` CLI 桥接）
- **落点文件**：新建 `design_v2/foundry/lut_and_agx_foundry.py` 与 `design_v2/runtime/agx_tonemap_canvas_webgl.js`，接入 `land_raw_art.py` 后处理流水线。
- **解决痛点**：一举根除 **① 多张原画拼贴时的“剪纸贴画色温割裂感”** 与 **② Canvas2D `radialGradient` 叠加导致的 RGB 硬削顶 `(255,255,255)` 亮黄糊脸大光球**。
- **精确落地设计**：
  1. **Hald-LUT 烘焙与 `lutgen-rs` 桥接**：根据 `ART_BIBLE.json` 的 `palette_roles` 生成 `512×512`（Level-8，$64^3$）标准 Hald CLUT PNG：
     - 若宿主机检测到 `shutil.which("lutgen")`（`ozwaldorf/lutgen-rs`），直接调用 `lutgen generate --level 8 -p <art_bible_hexes>` / `lutgen apply --hald-clut`（高斯 RBF / Shepard 调色）；
     - 若处于离线无 Rust 二进制环境，自动回退至内置纯 NumPy OKLab Shepard 反距离加权调色 + 暗部环境冷暖染色（Split-Toning）+ 三线性插值（Trilinear LUT Apply）：对背景 `100%` 应用，对前景角色精灵以 `35%~45%` 暗部权重融合场景环境底色（保留主角高纯度焦点色同时消除贴纸浮空感）。
  2. **AgX Filmic 高光滚降（Troy Sobotka AgX Log-Inset Matrix + Sigmoid Shoulder）**：在烘焙与运行时后处理中对线性高光施加 AgX 内缩矩阵与 S 曲线肩部压缩（将峰值亮度平滑滚降至 $L \le 0.94$ 并向高光自然退饱和，物理上杜绝任何发光体死白糊脸）。

### `[P2-03]` 内置 **2D SDF+Scharr 法线贴图烘焙器 `_n.png`**（含 `Hugo-Dz/spritefusion-sprite-normals` CLI 桥接 + WebGL2 边缘受光着色器）
- **落点文件**：新建 `design_v2/foundry/sprite_normal_baker.py` 与 `design_v2/runtime/sprite_normal_rim_shader.js`。
- **解决痛点**：生成 Agent 之所以爱画粗糙 `radialGradient` 大黄球，是因为纯 2D 漫反射贴图没有法线体积，不画光球就像死板纸片。有了 `_n.png` 法线贴图，点光源只在角色朝光面边缘产生细腻的 **Fresnel 轮廓受光（Rim Light）与金属高光**，角色面部与剪影内部依然清晰锐利！
- **精确落地设计**：
  1. **CLI 优先桥接**：若宿主机存在 `spritefusion-sprite-normals`（或本地 ONNX 法线模型），优先调用生成深度学习法线图；
  2. **零依赖确定性回退烘焙器**：利用 Alpha 掩码欧氏距离场（Signed Distance Field 圆角体积鼓包法线，赋予精灵 3D 边缘斜切体积感）叠加 OKLab 明度高频细节的 `3×3` Scharr 梯度法线，输出标准切线空间 `baked_assets/<sprite>_n.png`，并在 `runtime/` 提供 40 行开箱即用的 WebGL2 / 离屏 Canvas 定向边缘光渲染片段（自动对齐 `ART_BIBLE.json` 的 `key_light_direction_deg`）。

### `[P2-04]` 融合 **`Leonxlnx/taste-skill` 反 AI 趋同品味宪法（Anti-Slop Taste OS）** 与几何/瓦片品味算子
- **落点文件**：新建 `design_v2/genres/anti_slop_taste_constitution.json`，接入 `ludus_multi_agent_dispatcher.py` 提示词生成器与 `art_taste_and_bible_verifier.py`。
- **精确落地设计**：
  借鉴 `Leonxlnx/taste-skill` 将抽象“品味”编译为可执行 **Hard Negative Bans + Structural Recipes** 的范式，固化三大铁律并配套确定性 CV 算子：
  1. **UI 反 SaaS 趋同词典**：禁 `border-radius >= 12px` 胶囊按钮、禁 `backdrop-filter: blur()` 毛玻璃悬浮黑卡、禁系统默认无衬线直铺、禁 Canvas `fillRect` 单色无框头顶血条、禁移动端纯汉字黑框虚拟键；强制提供 3 套参数化 SVG 游戏化饰框模板（哥特铸铁、赛博切角装甲、东方卷轴碑刻）。
  2. **关卡构造反贴图平铺词典**：配套 CV 算子同时拦截 **① `flat_solid_cols` 视口边缘黑边裁切缝**、**② 地面带 1D 自相关 `> 0.92` 的墙纸式单砖平铺**、**③ 悬空无支撑窄条碰撞贴图**、**④ 脚底无暗部接触 AO 影（反白伪影）**。
  3. **标题页主视觉词典**：严禁直接把带杂乱跳台与罚站小人的 Room 0 垫在居中 Flex 按钮列下方。

### `[P2-05]` 可插拔 **`discus0434/aesthetic-predictor-v2-5` (SigLIP) / `RE-N-Y/imscore` (HPSv2+PickScore) Best-of-$N$ 原画优胜劣汰网关**
- **落点文件**：新建 `design_v2/foundry/aesthetic_best_of_n.py`，扩展 `land_raw_art.py select-best` 子命令。
- **精确落地设计**：
  将 `wave2_art_foundry` 从“单次盲抽 $N=1$ 直接入库”升级为 **“关键资产（主视觉/主角锚定板/Boss/背景）生成 $N=3\sim4$ 候选 $\to$ `select-best` 自动评分淘汰 $\to$ Top-1 落盘 `raw_art/` 并写入 `aesthetic_selection_ledger.json`”**：
  - **插件接口 1（本地权重激活态）**：自动探测本地 Python 环境是否安装 `aesthetic_predictor_v2_5`（`SigLIP-SO400M` 美学线性头，`score >= 6.2/10` 门限）或 `imscore`（`HPSv2.1` + `PickScore` 图文对齐与人类审美偏好联合分），支持 macOS Apple Silicon `mps` 加速；
  - **插件接口 2（零权重离线兜底态）**：使用 **OKLCH 色彩丰富度与圣经契合度 + 多尺度清晰度熵（DoG 锐度 vs 噪点比）+ 剪影完整度 + `#D8DCE2` 抠图纯净度** 构成确定性无参排序器，同样支持 `--aesthetic-scorer-cmd` 外部命令挂载。

### `[P2-06]` 升级 **`Q-Align` / `VisJudge` / `AesEval-Bench` 区域 BBox 定位级毒舌 VLM 盲审契约**
- **落点文件**：升级 `design_v2/verifiers/art_taste_and_bible_verifier.py` 中的 `run_vlm_taste_critic()` 与 `ludus_multi_agent_dispatcher.py` 的 `wave2_carbon_audit` 提示词。
- **精确落地设计**：
  根治通用大模型做审美评审时的“老好人通胀（Sycophantic 8.5/10）”通病：
  1. **先定位病灶坐标、后离散锚点给分（VisJudge + Q-Align 范式）**：通过 `--json-schema` 强制 VLM 先输出 `localized_defects[]`，每条缺陷必须给出 `{ "screenshot": "blackbox_04...", "bbox_norm_1000": [ymin, xmin, ymax, xmax], "taxonomy_id": "UNFRAMED_CANVAS_HP_BAR | SAAS_PILL_CHROME | RADIAL_GLOW_CLIPPING | WALLPAPER_TILE_REPEAT | CUTOUT_NO_CONTACT_AO | VIEWPORT_BLACK_SEAM | STATIC_PUPPET_POSE", "severity": "fatal | major | minor", "evidence": "..." }`；
  2. **离散文本等级锚定（Q-Align 5 档制映射）**：每一维度必须先选定严格绑定具体缺陷判据的离散等级（`excellent=9.5`, `good=8.2`, `fair=6.5`, `poor=4.5`, `bad=2.0`），彻底压缩模糊打分空间；
  3. **Python 侧硬一致性校验**：只要 `localized_defects` 中存在任何 `severity in {"fatal", "major"}` 的区域缺陷，或 `stream-json` 日志显示未对全部截图执行 `read_file`，Python 校验器直接强制覆写 `passed = False`（防止模型嘴上指出缺陷却手软给 `8.0` 放行）。

---

## 5. 测试与探针实跑证据汇总

审计期间在 `.` 下**零修改业务代码**，全部亲自实跑核验如下：

| 序号 | 亲自执行的验证命令 / 探针 | 退出码 | 实跑结果与核心证据摘要 |
|---|---|---|---|
| **1** | `python3 -m unittest discover -s ./design_v2/verifiers -p "test_*.py" -v` | `0` | `Ran 4 tests in 4.774s — OK`（验证了历史样本阻断、8 项物理探针沙盒注入、合成图品味门禁与 `--dry-run` 清单生成，但也确认单测因 Mock 与 `--dry-run` 未覆盖真实 `agy --print --model` 崩溃路径） |
| **2** | `python3 -m unittest discover -s ./design/verifiers -p "test_*.py" -v` | `0` | `Ran 9 tests in 1.353s — OK`（v1/design 基线 45 门禁回归全绿） |
| **3** | `node --check ./design_v2/verifiers/blackbox_playtest_runner.mjs` | `0` | ES Module 语法静态校验无报错通过 |
| **4** | `python3 design_v2/verifiers/commercial_art_and_depth_gate.py --project-root reference_audit/ludus_platformer_v4 --screenshots-dir reference_audit/ludus_platformer_v4 --historical-report reference_audit/ludus_platformer_v4/v4_gate_final_report.json --genre platformer_action --require-art-taste --require-visual-separation --require-feel --ablation-json reference_audit/ludus_platformer_v4/v4_gate_final_report.json --round 2` | `1` (`HARD_BLOCK`) | 输出 `harness_version: "4.2"`, `verdict: "HARD_BLOCK"`, `hard_block_count: 8`；准确拦截 `ART-V42-01`、`ART-V42-02`（14 项 CV 品味问题）、`ART-V42-03`（单张 `hero_run.png`）、`VLM-TASTE-GATE`（`overall_score=4.42`）、`VIS-V4-01`、`FEEL-V42-01`（15 局 `299` 次命中 `peak_shake_roll_deg=0.0` + 无实机探针） |
| **5** | `python3 design_v2/orchestrator/ludus_multi_agent_dispatcher.py --project-root /tmp/carbon_blind_dryrun_test --project-tag CarbonDryRun --genre platformer_action --backend agy-cli --executor-model gemini-4-neon-high --reviewer-model gemini-4-carbon-high --wave all --dry-run --game-prompt "..."` | `0` | 成功生成 `SPEC_CONTRACT_V4.md`、5 条轨道 `PROMPT.md`、`audit/art_channel_preflight.json` 与 `orchestration_manifest.json`（确认无旧机器硬编码路径，但 `dispatch_command` 暴露 `agy --print --model ...` 参数吞噬 Bug `P0-01`；换 `--genre rhythm --dry-run` 证实 `PROMPT.md` 跨品类指令自相矛盾 `P0-04`） |
| **6** | `agy --print --model gemini-4-carbon-high --output-format text "ping"` 及 `art_taste_and_bible_verifier.run_vlm_taste_critic(..., critic_cmd=None)` | `2` | 现场复现 `Error: --print took "--model" as its prompt, so the intended prompt was left as an argument and ignored.`（铁证确认 `P0-01`） |
| **7** | Carbon 独立红队对抗实测脚本（9 组正反例构造探针） | `0` | 100% 实证复现：①《Hollow Knight》纯白主角圣经被 `sat=0.02 < 0.35` 误杀（`P1-02`）；② 暖金黄昏晴空被误判 `has_top_washout_band=true`、直角切角黑铁铭牌被误判 `has_top_saas_hud_pills=true`（`P1-01`）；③ 4 张完全相同 PNG 复制绕过 `ART-V42-03`（`P1-03`）；④ 全紫高饱和单色图漏判 `monochrome_mud_detected=false`（`P1-01`）；⑤ `rhythm` 空桩 `probes_run=0` 假通过（`P0-04`）；⑥ 省略 `max_shake_roll_deg` + 1 帧静态遥测绕过 `FEEL-V42-01`（`P1-04`）；⑦ `"serif"` 命中 `"sans-serif"` 致 `has_system_sans_only=False`、前文带 `{...}` 致 `_extract_json_object=None`、无物理冻结假 `hitStopFrames` 骗过 `F8`（`P0-02`、`P1-05`、`P1-06`） |

---

## 6. Neon 下一轮修复验收门禁（Exit Criteria for v4.2.1 / v4.3）

Neon 必须在完成以下 6 项闭环自证后方可重新提请 Carbon 复审：
1. **CLI 实机连通自证**：修复 `agy` `--print` 参数顺序、补齐 `--add-dir` / `--dangerously-skip-permissions` / `--output-format stream-json` / `--json-schema` 与 `Eligibility check failed` 指数退避重试，实现非 `--dry-run` 拓扑分层波次调度器，并将 `audit/carbon_blind_review.json` + `stream-json` 100% `read_file` 读图校验接入 `commercial_art_and_depth_gate.py`。
2. **四品类全绿矩阵测试**：在 `test_ludus_v42_gates.py` 中新增 `platformer_action`、`shmup_survivors`、`rhythm`、`ccg_strategy_avg` 四品类端到端回归用例（验证 `genres/*.json` 阈值真实生效、非平台品类 `PROMPT.md` 零平台跳跃违禁指令、空桩 `probes_run == 0` 必被阻断）。
3. **手感后门与接口兼容封堵**：补齐深拷贝 `getSnapshot()` 兼容、尺度自适应归一化、二段跳 `F5/F6` 消歧、`F8` 顿帧期间真实零位移冻结断言、以及 `ablation_report.json` 缺省/驼峰 `maxShakeRollDeg` 零震屏必拦断言。
4. **反误杀商业风格回归集**：在测试集中加入 ①《Hollow Knight》式高明度白主角暗黑奇幻图、② 户外暖阳黄昏天空图、③ `0px` 直角哥特黑铁鎏金铭牌 UI、④ 科幻几何定制字体 UI、⑤ 同图复制 4 份假多帧与高饱和全紫单色泥浆图，确保前 4 类 `0` 误杀、后 2 类 `100%` 阻断。
5. **实机截图漏网缺陷补齐**：补齐 `flat_solid_cols` 黑边裁切检测、Canvas 单色裸矩形 Boss 血条检测、地面 1D 周期重复自相关检测、脚底接触 AO 暗度检测、以及移动端与 Boss 战阶段 DOM UI 品味审计。
6. **开源品味栈核心组件落地**：在 `design_v2/verifiers/` 与 `design_v2/foundry/` 落地 **OKLCH 感知色域引擎**、**3D Hald-LUT + AgX 高光滚降烘焙器（带 `lutgen-rs` 桥接）**、**2D 法线贴图烘焙器 `_n.png`（带 `spritefusion-sprite-normals` 桥接）**、**Best-of-$N$ 美学筛图插件接口（`aesthetic-predictor-v2-5` / `imscore`）** 与 **BBox 区域定位级 VLM 盲审 Schema**。

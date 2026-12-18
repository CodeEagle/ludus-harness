# LUDUS-HARNESS v4.3：电影摄影与游戏 Look-Dev 美学内核、开源游戏开发 Harness 与全量审核闭环架构
## (`09_LUDUS_HARNESS_V43_CINEMA_LOOKDEV_AND_OPEN_HARNESS.md`)

> **v4.3 演进定位**：
> 1. **100% 清零 Carbon 独立审核报告（`CARBON_AUDIT_REPORT_V42.md`）中的全部 4 项 `P0` 与 10 项 `P1` 缺陷**，并建立永久自动化回归单测覆盖（`test_ludus_v43_regression.py` + `test_ludus_v42_gates.py`）。
> 2. **美术品味重心战略校正**：确立 **“游戏 Look-Dev 与电影摄影美学占 90% 核心权重，UI 降为 10% 次要权重”** 的第一性原则——吸收《空洞骑士》《奥日》《渎神》《九日》、Bruce Block《视觉故事》（D1）、Williams《动画师生存手册》（C3）、Gilland《元素魔法》（C4）与皮克斯 Color Script / Notan 三值素描、AgX Filmic、Hue-Shifting、2D 法线贴图与 Contact AO。
> 3. **落地实战级开源游戏 Harness 工程原语**：融合 `HakonHesselberg/ai-game-template`（确定性回放 SHA-256 + 对抗 Fuzzer + Delta-Debug 最小复现缩减器）、`Game2Player`（Coding + Pure-Pixel 双轨验收）、`Tessera` / `VideoGameQA-Bench`（战斗命中瞬间 6 帧 Contact Filmstrip 连拍审计）、`ozwaldorf/lutgen-rs`（3D Hald-LUT 调色桥接）、`Hugo-Dz/spritefusion-sprite-normals`（2D 法线烘焙桥接）、`aesthetic-predictor-v2-5` / `imscore`（Best-of-$N$ 筛图）与 `ShotBench` + `Q-Align` + `VisJudge`（BBox 区域级 VLM 盲审）。

---

## 1. 电影/游戏 Look-Dev 美学栈（将 C3/C4/D1 十三本书落入可执行代码）

| 理论原典 & 开源范式 | v4.3 落盘组件 | 可执行工程机制 |
|---|---|---|
| **Bruce Block《视觉故事》(D1) + 皮克斯 Color Script + `distant-viewing/dvt`** | [`verifiers/oklch_palette_engine.py`](verifiers/oklch_palette_engine.py) | 精确 Björn Ottosson OKLab/OKLCH 感知色域；K-Medoids ($K=3$) 主色/焦点色簇（解决互补色圆均值坍缩）；支持《空洞骑士》式**明度剥离 (`|ΔL_OK| >= 0.35`) 豁免高色度**；Notan 三值素描结构分析；跨房间 Movie Barcode 色温/明度演进弧线审计 |
| **OpenColorIO / Troy Sobotka AgX + Hue-Shifting + `ozwaldorf/lutgen-rs`** | [`foundry/lut_and_agx_foundry.py`](foundry/lut_and_agx_foundry.py) + [`runtime/agx_tonemap_canvas_webgl.js`](runtime/agx_tonemap_canvas_webgl.js) | 生成 Level-8 (`512×512`, `64^3`) 3D Hald-LUT（探测到 `lutgen` CLI 自动桥接，离线零依赖纯 NumPy OKLab Shepard IDW + 暗部冷偏/亮部暖偏 Hue-Shifting + AgX Log-Inset S 曲线肩部滚降至 `L <= 0.94`）；背景 `100%` 压色、精灵 `35%~45%` 暗部融色，彻底根除贴纸浮空感与大黄球过曝死白 |
| **2D 法线边缘受光 + Contact AO + `Hugo-Dz/spritefusion-sprite-normals`** | [`foundry/sprite_normal_baker.py`](foundry/sprite_normal_baker.py) + [`runtime/sprite_normal_rim_shader.js`](runtime/sprite_normal_rim_shader.js) | 探测到 `spritefusion-sprite-normals` 自动桥接，离线使用纯 NumPy **2D Alpha-SDF 圆角体积高度场 + OKLab `3×3` Scharr 细节梯度** 烘焙 `_n.png` 切线空间法线图；配套 WebGL2/Canvas 定向 Fresnel Rim Light 与深色 Contact AO 脚底接触影（严禁白圆片！） |
| **`aesthetic-predictor-v2-5` (SigLIP) / `imscore` (HPSv2+PickScore)** | [`foundry/aesthetic_best_of_n.py`](foundry/aesthetic_best_of_n.py) + `land_raw_art.py select-best` | 关键原画 Best-of-$N$ 优胜劣汰网关：支持外部打分器、Apple Silicon `mps` 本地神经打分与离线 OKLCH+Notan+DoG+抠图纯净度确定性排序，输出 `audit/aesthetic_selection_ledger.json` |
| **`taste-skill` 反 AI 趋同宪法 + 6 类实机缺陷算子** | [`genres/anti_slop_taste_constitution.json`](genres/anti_slop_taste_constitution.json) + `art_taste_and_bible_verifier.py` | 固化 9-Slice 三段式跳台、Surface Top vs Deep Fill、专属 `title_key_art` 与 3 套参数化 SVG 饰框；CV 算子拦截垂直黑边缝（`flat_solid_cols` / `edge_black_seam_cols`）、Canvas 裸矩形 Boss 血条、地面 1D/2D 墙纸周期重复（自相关 `> 0.92`）、脚底反白圆片、高饱和全紫单色泥浆与同图复制 4 份假多帧 |
| **ShotBench + `Q-Align` 5 档锚点 + `VisJudge` BBox 盲审** | `art_taste_and_bible_verifier.py:run_vlm_taste_critic()` | 电影摄影与 Look-Dev 占 **90%** 权重（UI 占 **10%**）；强制 `agy` 使用 `--output-format stream-json` + `--json-schema` + `--add-dir` + `--dangerously-skip-permissions` + `--print` 置末，硬校验 `read_file` 100% 覆盖目标 PNG，任何 `fatal/major` `localized_defects[]` 强制判 FAIL |

---

## 2. 开源游戏开发 Harness 两大核心工程组件

1. **确定性回放 SHA-256 + 对抗 Fuzzer + Delta-Debug 最小复现缩减器（[`verifiers/deterministic_replay_fuzzer.py`](verifiers/deterministic_replay_fuzzer.py)）**：
   - 吸收 `HakonHesselberg/ai-game-template` Golden Replay Contract：对同一随机种子序列连跑两遍仿真核，比对每帧规范化 `state_sha256` 100% 比特级一致（拦截 `Math.random()` / `Date.now()` / 脏全局状态导致的非确定性 Bug）；
   - 执行多模式对抗 Fuzzer（狂按跳跃/冲刺/连斩/撞墙/坠崖组合），一旦触发 `NaN`、深渊死锁、坐标/速度爆炸或运行时异常，自动通过二分前缀裁剪 + `ddmin` 删块 + 键位剥离**缩减为 `< 20` 帧的最小复现 JSON** 并二次回放确认复现！
2. **战斗命中瞬间 6 帧 Contact Filmstrip 连拍（[`verifiers/blackbox_playtest_runner.mjs`](verifiers/blackbox_playtest_runner.mjs)）**：
   - 吸收 `Tessera` / `VideoGameQA-Bench` + Williams (C3) & Gilland (C4)：在实机黑盒战斗中触发攻击/命中瞬间连续截取 6 帧水平拼合为 `blackbox_impact_filmstrip.png`，自动校验高光白闪持续 `<= 3f` 与帧间动态变化，并直接提交 Carbon 盲审直观核验打击动作弧线与特效消散！

---

## 3. Carbon 审核 4 项 P0 与 10 项 P1 全量核销清单

- **`P0-01`**：`art_taste_and_bible_verifier.py` 与 `ludus_multi_agent_dispatcher.py` 所有 `agy` 命令全部将选项前置、`" --print", prompt` 固定最末；统一 `run_agy_cli_with_retry()` 指数退避重试瞬时错误（仅检测 `rc != 0` 或首部 `[:400]` 错误头）。
- **`P0-02`**：`run_vlm_taste_critic()` 挂载全部截图目录 `--add-dir`、`--dangerously-skip-permissions`、`--disable-slash-commands`、`--output-format stream-json`、`--json-schema`，解析 NDJSON 强制核验 `read_file` 覆盖率 100%；`_extract_json_object()` 重写为 `json.JSONDecoder().raw_decode()`。
- **`P0-03`**：`wave2_carbon_audit` 独立为 `wave = 3`；`--backend agy-cli --wave all` 严格按 `Stage 1 -> verify_wave1_completion() 门控屏障 -> Stage 2a -> Stage 2b -> Stage 3` 拓扑同步执行并校验 `rc == 0` 与 `ready_artifact`；挂载 `--add-dir HARNESS_ROOT`；`commercial_art_and_depth_gate.py` 强制接入 `audit/carbon_blind_review.json`。
- **`P0-04`**：四品类（`platformer_action` / `shmup_survivors` / `rhythm` / `ccg_strategy_avg`）完全独立探针路由且从 `genres/<genre>.json` 动态加载阈值；严格禁止 `probes_run == 0` 假通关；`rhythm` `PROMPT.md` 零平台跳跃词且只读消费/增量补充 `SPACE_TIME_LOCK.json`。
- **`P1-01..10`**：OKLCH 豁免《空洞骑士》纯白主角 & 校验 `ART_BIBLE` 实测 `ΔE_OK <= 0.22`；暖阳黄昏天空 / `0px` 直角黑铁鎏金铭牌 / 科幻无衬线定制字体 0 误杀；高饱和全紫泥浆 & 同图复制 4 份假多帧 100% 拦截；封堵缺省/驼峰 `maxShakeRollDeg`、1 帧空遥测、未绑定 `ctx.rotate`、深拷贝 `getSnapshot()`、二段跳 `F5/F6` 悖论、假顿帧计数器 `F8`、独立 30f 斜向归一化 `F1`、`serif` 误匹配 `sans-serif`、移动端与 Boss 房 UI 审计、`stateMoved` 漂移假响应、`/tmp` 串包与高平面率 `raw_art` 签发，清理全部旧 `.pyc` 并补齐 6 类实机 CV 算子。

---

## 4. 本机 `agy`（Neon 执行 / Carbon 审核）标准 CLI Runbook

### 4.1 拓扑三波次全自动派发（Neon 执行 Wave 1/2 -> Carbon 独立盲审 Wave 3）
```bash
python3 design_v2/orchestrator/ludus_multi_agent_dispatcher.py \
  --project-root ~/tasks/my_game_v43 \
  --project-tag GameV43 \
  --genre auto \
  --backend agy-cli \
  --executor-model gemini-4-neon-high \
  --reviewer-model gemini-4-carbon-high \
  --wave all \
  --game-prompt "横版暗黑奇幻动作游戏：空洞骑士级 Notan 层次与精准打击手感"
```

### 4.2 Wave-1 确定性回放 + Fuzzer + 实机手感探针
```bash
python3 design_v2/verifiers/game_feel_live_probe.py \
  --sim-js ~/tasks/my_game_v43/tracks/wave1_toy_mechanics/sim_core.js \
  --genre platformer_action

python3 design_v2/verifiers/deterministic_replay_fuzzer.py \
  --sim-js ~/tasks/my_game_v43/tracks/wave1_toy_mechanics/sim_core.js \
  --reproducer-out ~/tasks/my_game_v43/audit/minimal_reproducer.json
```

### 4.3 Wave-2 Best-of-N 筛图 + 3D Hald-LUT/AgX + 2D 法线烘焙
```bash
python3 design_v2/foundry/land_raw_art.py select-best \
  --project-root ~/tasks/my_game_v43 \
  --asset-id title_key_art \
  --candidates cand_1.png cand_2.png cand_3.png

python3 design_v2/foundry/lut_and_agx_foundry.py generate-lut \
  --art-bible ~/tasks/my_game_v43/tracks/wave2_art_foundry/ART_BIBLE.json \
  --out ~/tasks/my_game_v43/baked_assets/world_hald_lut.png

python3 design_v2/foundry/sprite_normal_baker.py \
  --input ~/tasks/my_game_v43/baked_assets
```

### 4.4 终极闭环总门禁（含 Carbon 盲审结果与 BBox VLM 门禁）
```bash
PYTHONPATH=design_v2/verifiers python3 design_v2/verifiers/ludus_v4_gate.py \
  --project-root ~/tasks/my_game_v43 \
  --html ~/tasks/my_game_v43/dist/index.html \
  --genre auto \
  --require-wave1-lock \
  --require-art-taste \
  --require-live-feel-probe \
  --require-carbon-review \
  --enable-vlm-critic \
  --vlm-model gemini-4-carbon-high \
  --inject-csp \
  --round 2 \
  --json-out ~/tasks/my_game_v43/audit/v43_gate_final_report.json
```

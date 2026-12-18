先说结论：10 轮都失败，是因为每一轮调的都是曝光、雾、饱和度这些参数。真正的问题出在三个地方：贴图采样方式、贴图本身、高光。harness 里没有任何一项检查能发现这三类问题，所以调多少轮都看不出变化。

---

## 1. 为什么 10 轮后地面石头仍然锯齿、闪烁、生硬

**元凶①：3D 地面用了 `TEXTURE_FILTER_NEAREST`，没有 Mipmap，也没有各向异性过滤（主因）**
- [hd2d_scene_helpers.gd#L122](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L122)：地面材质是 `mat.texture_filter = TEXTURE_FILTER_NEAREST`。
- [hd2d_scene_helpers.gd#L43](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L43)：所有 GLB（桥、屋顶、墙、洞壁）也被统一强制成 NEAREST。
- 估算一下（贴图密度是从参数推出来的，屏幕密度是按画面粗估的）：贴图 256px、重复 12 次。如果地面约 24m 宽，每米大约 128 个纹素。长焦、俯角 −20° 到 −30° 时，地面纵向投到屏幕上每米只有 40–90 个像素。也就是说，一个屏幕像素要覆盖 1.5–3 个纹素，而 NEAREST 每次只取其中一个。镜头每移动 1px，取到的纹素就跳一次，表现为闪烁、摩尔纹、黑缝断断续续。这是采样理论决定的，调曝光解决不了。
- [project.godot](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L88-L96) 里没有设置 `textures/default_filters/anisotropic_filtering_level`。而且就算设了，NEAREST 不是 `_ANISOTROPIC` 模式，也不会生效。
- 还需要确认 `px_stone_flag*.png.import` 里的 `mipmaps/generate`。这几张图是运行时用脚本挂到材质上的，编辑器的 "Detect 3D" 很可能没有触发，那么 mipmap 就是关的。这种情况下只改过滤模式也没用。

**元凶②：贴图本身就是锯齿发生器**
- [px_stone_flag.png](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/assets/textures/hd2d/px_stone_flag.png) 的问题：
  - 2–3px 的近黑色石缝配中灰石面，明度差大约 4:1，是最高频、最高对比的图案；
  - 一张 256 的图里混了大石板、碎卵石、人字砌和嵌套方框四种图案；
  - 每块石头都有 1px 亮边，最容易产生闪烁。
- [L76](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L76) 的 `uv_repeat = Vector3(12,12,1)` 是写死的，不管地面实际多大。结果嵌套方框的图案平铺 12×12 后，就成了战斗图里那种"迷宫/二维码"的观感。
- 纹素密度对不上：角色 `pixel_size=0.0155`（[L362](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L362)），也就是每米约 64 纹素；地面约 128 纹素/米，是角色的 2 倍。地面比角色更"碎"，主次就反了。

**元凶③：法线和高光造成逐纹素的白点闪烁（截图里那些盐粒一样的白点）**
- [L77](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L77)：`normal_scale = 1.45`，偏强。
- [L52](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L52)：`maxf(1.25, sm.normal_scale)` 是个 bug。它把所有 GLB 的法线强度"至少拉到 1.25"，美术原本设得再低也会被强行抬高。
- [L50](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L50) 和 [L103](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L103)：`metallic_specular = 0.42/0.48`，再叠加粗糙度贴图做"湿润反光"。
- 法线和粗糙度贴图同样是 NEAREST、没有 mip，每个纹素朝向都不同，一部分纹素正好接到灯笼的高光，就成了满地白点，镜头一动还会闪。这属于高光锯齿（specular aliasing）。

**元凶④：抗锯齿等于没有**
- [L91](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L91)：桌面是 `msaa_3d=2`。MSAA 只处理几何边缘，对贴图内部的锯齿没有作用。
- [L93-L94](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L93-L94)：Web 端用 `gl_compatibility`，`msaa_3d.web=0`。没有 TAA，没有 FXAA，也没有 SSAO（[L201](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L201) 在 Web 上被关掉了）。
- [L23-L25](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L23-L25)：窗口 1280×720 加 `canvas_items` 拉伸，3D 按窗口分辨率渲染（按 Godot 的拉伸规则推断，未实测），屏幕像素更少，缩小率又放大约 1.5 倍。

**元凶⑤：后处理继续拉高对比**
- [L197](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L197) 的 `adjustment_contrast=1.08`，加上 SSAO `intensity 1.15/1.35`、`power 1.35`，把黑缝压得更黑。

**元凶⑥：ludus-harness 自己的规则把错误做法写成了"正确答案"**
- [hd2d_godot_gate.py#L8-L9](file:///Users/lincoln/Develop/GitHub/ludus-harness/design_v2/verifiers/hd2d_godot_gate.py#L8-L9) 和 [L87-L95](file:///Users/lincoln/Develop/GitHub/ludus-harness/design_v2/verifiers/hd2d_godot_gate.py#L87-L95)：`HD2D_MAT_MISSING_NEAREST_FILTER` 是无条件的硬性 issue（不受 `--strict` 控制）。报错文案写的是"set `TEXTURE_FILTER_NEAREST` for crisp pixel art"，没有区分 2D 精灵和 3D 斜视地面。Agent 每轮读到这句，都不敢动 NEAREST。
- 它把 `default_texture_filter=0` 当成"已满足 nearest"。但这个设置只作用于 2D Canvas，跟 3D 地面没有任何关系，规则本身就混淆了概念。
- 讽刺的是，这条正则只检查子串，`TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC` 也能通过。所以改成正确做法不会让 gate 失败，真正误导人的是那句报错文案。
- 整个 gate 没有任何一项检查 mipmap、各向异性、AA、纹素密度、贴图对比度、帧间闪烁或高光强度。
- `HD2D-PBR-01` 只奖励"有 `_normal.png`"，不限制强度，等于鼓励把法线堆强。
- 所以每轮 Loop 只能去调曝光、雾、饱和度这些 gate 看得见的东西，锯齿问题在 gate 眼里根本不存在。

---

## 2. 为什么参考图柔和高级，你的生硬廉价（对照底部 2× 放大图）

| 局部 | 参考（八方旅人） | 你的版本 | 像素级差异 |
|---|---|---|---|
| 石板广场 | 石块屏幕尺寸约 6–10px，缝只比石面略暗，暖灰米色，能看到大面积受光渐变 | 石块约 2–4px，1px 纯黑缝，每块都有白色高光点，像椒盐噪点 | 高频小形 + 高对比 + 未过滤，盖住了光影渐变 |
| 石桥 | 少量大石板，靠曲面明暗表达体积 | 和地面同一套碎卵石贴图，桥面看不出形体，边缘有阶梯锯齿 | 贴图细节抢走了形体 |
| 屋顶 | 茅草和瓦片成行，每行 4–6px，向阳面暖、背阴面冷 | 1–2px 深灰细线密集排列，出现摩尔纹，接近黑色，像一块布 | 纹理周期接近像素尺寸，被欠采样 |
| 战斗地面 | 接近平坦的沙土色，低对比，Boss 投影和火光光池一眼可读 | 嵌套方框平铺成迷宫，黑缝铺满全屏，魔法阵和角色被淹没 | 重复图案太显眼，前景被背景压住 |
| 洞壁 | 真实几何的岩柱分层，用雾区分前后，细节小而柔 | 平面上贴放大的蓝色噪声，NEAREST 放大成方块，像 Minecraft | 同一个 NEAREST，这里是放大方向出的问题 |

一句话：八方旅人的"像素感"主要来自角色精灵和 UI。环境贴图其实是经过过滤的偏手绘质感，再加上 UE4 的 mip、TAA 和移轴景深，所以是"大形低对比、细节被柔化"。你的版本正好相反：背景比角色更碎、更硬、更亮，视觉主次倒过来了。

---

## 3. 最小根治修复清单（按优先级，一轮就能看出效果）

**P0-1　3D 环境改过滤模式（精灵不动）**

[hd2d_scene_helpers.gd L43 和 L122](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/scripts/core/hd2d_scene_helpers.gd#L122)：
```gdscript
mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC
# 近处仍是像素硬边，远处走 mip+各向异性，不再闪；还嫌硬就改用 LINEAR_WITH_MIPMAPS_ANISOTROPIC
```
`make_pixel_sprite3d`（L366）的 NEAREST 保留，精灵用 NEAREST 是对的。

[project.godot `[rendering]`](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L88-L96)，新增：
```ini
textures/default_filters/anisotropic_filtering_level=3
```

**P0-2　Import 打开 Mipmap（不做这一步，P0-1 无效）**

在 `px_stone_flag.png.import`、`_normal`、`_roughness`、`_ao`，以及 GLB 内嵌贴图的 import 里设置：
```ini
mipmaps/generate=true
compress/normal_map=1                                   ; 仅 _normal
roughness/mode=2                                        ; 仅 _roughness（Red 通道）
roughness/src_normal="res://assets/textures/hd2d/px_stone_flag_normal.png"  ; 粗糙度 mip 按法线变化加粗，压高光闪烁
```
改完删掉 `.godot/imported` 里对应的缓存，重新导入。

**P0-3　去掉高光白点**
- L77：`normal_scale` 从 `1.45` 改为 `0.4`
- L52：`maxf(1.25, sm.normal_scale)` 改为 `minf(sm.normal_scale, 0.5)`（修 bug）
- L50 和 L103：`metallic_specular` 从 `0.42/0.48` 改为 `0.15`
- Web 端可以直接 `normal_enabled=false`

**P0-4　纹素密度对齐角色（去掉写死的 12）**

L76 改为按尺寸计算，让地面纹素密度和精灵 1:1：
```gdscript
# repeat = 平面世界尺寸(m) / (贴图宽px * 0.0155)；256px 贴图 ≈ 每 3.97m 重复一次
var rep := plane_size_m / (tex.get_width() * 0.0155)
mat.uv1_scale = Vector3(rep.x, rep.y, 1)
```
以 24m 地面为例，重复次数从 12 降到约 6，石块在屏幕上大一倍，噪声减半。

**P1-5　重画或批量处理 `px_stone_flag.png`**
- 石缝从近黑色提亮到石面明度的 65–70%，缝和石面的明度差控制在 25% 以内；
- 去掉嵌套方框和混合图案，统一成一种大石板；
- 1px 亮边减弱 50%；
- 叠一层低频冷暖色斑（8–16 块大色块）打破平铺感；
- 屋顶贴图同理：瓦行加宽到至少 4 纹素，提高明度；
- 洞壁贴图提高分辨率或缩小平铺尺寸，避免 NEAREST 放大成方块。

**P1-6　AA 兜底（[project.godot](file:///Users/lincoln/Develop/GitHub/painted-skin-chronicles/godot_project/project.godot#L91-L94)）**
```ini
anti_aliasing/quality/use_taa=true          ; Forward+，最接近 UE4 的柔和效果
anti_aliasing/quality/screen_space_aa=1     ; FXAA
anti_aliasing/quality/msaa_3d.web=1         ; 原来是 0
```
Web/Compatibility 主要靠 P0-1 和 P0-2 的 mip 加各向异性解决，AA 只是补充。

**P2-7　后处理降对比**

L197 的 `adjustment_contrast` 改为 `1.0`；L204 和 L167 的 SSAO `intensity` 改为 `0.8`。

**P0-H　修 Harness 规则（不修的话，下一轮 Agent 还会被它带偏）**

[hd2d_godot_gate.py L87-L95](file:///Users/lincoln/Develop/GitHub/ludus-harness/design_v2/verifiers/hd2d_godot_gate.py#L87-L95) 拆成两条规则：
```python
# HD2D-MAT-01a：精灵/UI 允许 NEAREST（Sprite3D / canvas）
# HD2D-MAT-01b：3D 环境材质禁止无 mip 的 NEAREST
env_bare_nearest = re.findall(r"texture_filter\s*=\s*BaseMaterial3D\.TEXTURE_FILTER_NEAREST(?!_WITH)", env_material_src)
if env_bare_nearest:
    issues.append("HD2D_ENV_NEAREST_NO_MIPMAP: 3D ground/wall/roof must use *_WITH_MIPMAPS_ANISOTROPIC; bare NEAREST causes minification aliasing.")
```
同时：
- 报错文案改成"NEAREST 仅限精灵和 UI；`default_texture_filter=0` 只作用于 2D Canvas"；
- 新增 `HD2D-TEX-AA-01`，检查以下几项：
  - 环境贴图的 `.import` 必须有 `mipmaps/generate=true`；
  - `anisotropic_filtering_level >= 2`；
  - `normal_scale <= 0.6`，环境材质 `metallic_specular <= 0.25`；
  - 禁止 `maxf(<常量>, *.normal_scale)`；
- `HD2D-PBR-01` 增加法线强度上限；
- 视觉 gate 增加两项量化指标，代替"调曝光"式的验收：
  1. **帧间闪烁**：镜头平移 1px 前后各截一帧，在地面区域计算逐像素差异的能量，必须低于阈值；
  2. **高频能量比**：地面区域的拉普拉斯方差，你的版本除以参考图，必须 ≤ 1.3。

  （视觉 gate 的脚本这次没有读，以上是按本 gate 的缺口提出的建议。）

---

P0-1 到 P0-4 加 P0-H，一共只改 3 个文件和 4 个 `.import`，一轮就能看到效果：闪烁和白点消失，石块在屏幕上大一倍，黑缝不再像迷宫。P1 是让画面质感接近参考图的部分。以上都是根据截图和代码分析得出的，还没有重新渲染验证。另外，`.import` 文件和视觉 gate 脚本这次没有读，不确定 mipmap 当前是不是关着的，改之前需要先看一眼。

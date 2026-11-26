---
name: blender-closed-loop
description: >-
  Production-grade closed-loop AI + Blender 3D pipeline fusing Dream-Loop (ImageGen target +
  Image-to-3D assets + independent 0-10 Critic subagent + Stall architectural reset),
  Capybala BPY (Tier 1 headless modular scene_pkg + V3 quality floor + geometry QA probes),
  and Blender MCP / Poly Haven real PBR & HDRI asset sourcing. Use whenever building
  photorealistic or high-fidelity 3D scenes, hero sculptures, architecture, or animations in Blender.
---

# Blender Closed-Loop Production Skill (`blender-closed-loop`)

本技能将 GitHub 最强开源 3D 工作流（`achimala/dream-loop`、`capybala18/capybala-bpy-skill`、`arjun988/blender-skills`、`ahujasid/mcp-for-blender`）融合为一套**防塑料感、防积木拼接、可自动质检、可闭环迭代**的实战标准。

---

## 核心铁律（违背任一条即判定不合格）

1. **Asset-First（资产优先，严禁纯代码拼有机体）**：
   必须按以下四级顺序获取 3D 资产，**禁止因为省事或赶时间直接跳过前两级去手搓程序化几何体**：
   - **Level 1 · 真实资产库**：使用 `scripts/polyhaven_fetch.py`（免 Key 直连 Poly Haven 公共 API）或 Blender MCP（Poly Haven / Sketchfab / Poly Pizza / BlenderKit）下载真实 4K/2K PBR 材质、HDRI 环境贴图与模型资产。
   - **Level 2 · Image-to-3D 批量生成**：先用生图模型从目标图扣出**干净纯色/透明底单物件参考图**，再通过 `upstream/dream-loop/scripts/fal-batch.mjs`（需 `FAL_KEY`）调用 `tripo3d/h3.1/image-to-3d`（主角/人物/雕塑/建筑/大树）与 `fal-ai/trellis`（中小道具），或通过 Blender MCP 调 Hyper3D Rodin / 混元 3D，导出 `.glb` 并自动执行法线重算 + Auto Smooth 35° + 原点落地。
   - **Level 3 · Blender 模块化硬表面建模 + 生图贴图**：仅适用于建筑、机械、工业产品等硬表面；必须使用 CNC 倒角/布尔/细分修改器堆栈，贴图/法线/天空盒优先用真实 PBR 或生图贴图，**禁止用单一纯色或简单 Procedural Noise 冒充真实材质**。
   - **Level 4 · 程序化几何体（最后兜底）**：仅在以上全部不可用或确实最优时使用，且必须告知用户资产通道缺失的限制。

2. **Tier 1 无头脚本建模 + Tier 2 MCP 抓资产/体检 双轨分工**：
   - **建模与渲染装配**：默认走 **Tier 1（无头 CLI `blender --background --python` + 模块化 `scene_pkg`）**，保证每次构建可复现、无 `.001/.002` 命名污染、可局部精准修补。
   - **MCP（Tier 2）**：专门用于从 Sketchfab/Rodin/混元3D/Poly Haven 抓取资产、检查实时场景或调试现有 `.blend`。

3. **去塑料感材质与摄影级渲染底线（V3 Floor）**：
   - 严禁单一固定的 `Roughness` 滑块！必须接入 PBR Roughness Map 或 `Noise + ColorRamp` 打破均匀高光。
   - 硬表面严禁 90° 绝对锋利直角，必须加 `Bevel Modifier` + `Weighted Normal`。
   - 植被/叶片必须开启 `Translucent BSDF` 或微量 `Subsurface Scattering`，严禁用圆球/二十面体拼树充当近景写实树冠。
   - 渲染器强制使用 **Cycles GPU（OPTIX/CUDA）** + **OpenImageDenoise** + **AgX** 色彩管理（`Medium High Contrast` / `Punchy`）。
   - 环境光优先使用真实 4K HDRI 或物理 `Nishita Sky`，并用 `Light Path` 分离相机背景与暗部冷暖补光。

---

## 五阶段标准闭环流程

### Stage 1：锁死真实目标成片（Target Lock）
- 创建 `.dream-loop/target.png`（若用户已提供目标图则直接使用）。
- 生图提示词**禁止写 `concept art` / `illustration`**，必须要求生成**真实可交付的 3D 物理渲染成片（exact realistic target render）**。
- 识别场景中的所有 Hero 资产与自然资产，制定 `asset_manifest.json` 并标注每一项的获取级别（L1 PolyHaven / L2 Image-to-3D / L3 Hard-Surface `bpy`）。

### Stage 2：真实资产拉取与预清洗（Asset Sourcing & Prep）
1. 运行免 Key 工具拉取真实 PBR 与 HDRI：
   ```powershell
   python scripts/polyhaven_fetch.py search --type textures --query "granite stone"
   python scripts/polyhaven_fetch.py download --id <asset_id> --type textures --res 2k
   python scripts/polyhaven_fetch.py download --id <hdri_id> --type hdris --res 2k
   ```
2. 若已配置 `FAL_KEY`，按 `upstream/dream-loop/references/fal.md` 批量提交 Image-to-3D 任务（`tripo3d/h3.1/image-to-3d` / `fal-ai/trellis`），并下载 `.glb` 到 `assets/generated/`。
3. 导入资产时强制执行：`Ctrl+A` 应用缩放、外向法线重算、底部对齐 `Z=0`（防止悬空或插地）。

### Stage 3：Tier 1 模块化场景装配与多机位白模定锚
- 严守真实米制（`1 BU = 1 m`）。
- 将工程按职责拆分为：`config.py`（机位/焦段/曝光预设）、`assets_import.py`、`materials.py`、`lighting.py`、`main.py`。
- 先出多机位白模（Clay）确认空间透视、主体占比、前景尺度锚点无误后再全材质渲染。

### Stage 4：自动化几何与材质体检（Non-Visual QA Probe）
每轮渲染后必须运行自动探针：
```powershell
python scripts/run_closed_loop.py --script <your_scene_main.py> --round 1 --target .dream-loop/target.png
```
`scripts/geometry_qa_probe.py` 会自动扫描并输出：
- 物体未应用缩放（Non-unit Scale）警告
- 疑似悬空 / 离群物体（Z 轴与包围盒异常）
- 塑料材质嫌疑（`Roughness` 未连贴图/程序节点且值处于平滑区间）
- 渲染引擎、AgX 色彩管理、光源配置核验

### Stage 5：独立空上下文 0–10 分视觉裁判循环（Dream-Loop Critic）
每次迭代将 **最新渲染图 + 目标图 + 上一轮评审结果** 交给一个**全新空上下文的独立子代理（Judge）**，严格按以下量表评分（严禁手下留情）：

- **Composition (0–3)**：机位、焦段、构图裁剪、主体尺寸与空间位置是否精确对齐目标图。
- **Lighting (0–3)**：曝光、主次光比、冷暖色板、阴影软硬、反光、空气透视雾是否自然有电影感。
- **Materials (0–3)**：逐个检查表面纹理、粗糙度变化、湿润度、透光性；**严厉扣分任何 blocky（积木感）、plasticky（塑料感）、smooth（过平滑）、fake（假感）资产**。
- **Details (0–1)**：微细节、接缝、倒角、前景尺度锚点是否完整。

#### 退出与熔断规则（Exit & Stall Criteria）
- **总分 ≥ 8.0 / 10**：达标交付，展示最终多角度图/视频与工程文件。
- **停滞预警（Stall Approaching）**：若连续 2 轮总分提升 `< 1.0` 分，或裁判连续 2 轮指出同一个缺陷：
  **立即停止微调滑块！退后一步进行架构级推倒重来**（替换劣质程序化资产为真实扫描/Image-to-3D 资产、重写布光方案或更换 HDRI/构图）。
- **彻底停滞（Stalled）**：执行架构级重做后仍无明显涨分，主动向用户汇报卡点（如缺少外部 3D 资产 API Key）并请示下一步，绝不空耗 Token。

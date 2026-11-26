# AI Blender Studio — 开源 Blender Agent Skills 与写实闭环工作流仓库

> 专门沉淀 **AI × Blender 写实级 3D 自动化制作** 的开源 Agent Skills、MCP 桥接配置、免 Key 真实 PBR/HDRI 资产拉取工具、无头几何/材质体检探针与 Dream-Loop 独立视觉评审闭环。

## 为什么建这个仓库？

纯靠 LLM 写 `bpy` 基础几何体（`bmesh` 拼球体/方块 + 程序化噪波）几乎必然产出**塑料感、积木感**成品。本仓库将 GitHub 上最硬核的 5 个开源项目整合为一套可落地的 **Asset-First + 双轨控制 + 独立 Critic 闭环** 工程：

```mermaid
flowchart LR
    A["Stage 1: 目标成片锁定\n(.dream-loop/target.png)"] --> B["Stage 2: 真实资产获取\nPoly Haven 4K PBR/HDRI\n+ Tripo/Trellis/Rodin"]
    B --> C["Stage 3: Tier 1 无头装配\n模块化 scene_pkg\nCycles GPU + AgX"]
    C --> D["Stage 4: 自动 QA 探针\ngeometry_qa_probe.py\n悬空/缩放/塑料材质检测"]
    D --> E["Stage 5: 独立 0-10 分裁判\n全新上下文 Critic 子代理"]
    E -->|"总分 >= 8.0"| F["✅ 交付 1080p/4K 成片与工程"]
    E -->|"连续2轮涨幅 < 1.0"| G["🔄 Stall 熔断：架构级重做\n换资产源 / 重建布光"]
    G --> B
    E -->|"可修复缺陷"| C
```

---

## 收录的上游开源仓库（`upstream/` Git Submodules）

| 目录 | 上游仓库 | 核心价值 |
| :--- | :--- | :--- |
| `upstream/dream-loop` | [achimala/dream-loop](https://github.com/achimala/dream-loop) | 原版 Dream-Loop：目标图锁定 + `fal-batch.mjs`（Tripo H3.1 / Trellis Image-to-3D）+ 0-10 分独立 Judge 裁判 + Stall 推倒重来熔断 |
| `upstream/capybala-bpy-skill` | [capybala18/capybala-bpy-skill](https://github.com/capybala18/capybala-bpy-skill) | 1,334 行无头 `bpy` 实战 `SKILL.md`：Tier 1 vs Tier 2 路由、V3 七轴品质底线、CNC 机床式建模反制积木拼接、曝光校准与几何 QA |
| `upstream/arjun-blender-skills` | [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | 94 个细分专业 Blender Skills + `blender-director` 总控调度 + `reference-image-match` 照图还原 |
| `upstream/el4cteo-blender-skills` | [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) | 28 个现代 Blender 5.x 全流程技能包（PBR、雕刻、毛发、灯光、天气特效、资产 QA） |
| `upstream/mcp-for-blender` | [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | 社区主流 Blender MCP 桥接服务与 `addon.py`（内置 Poly Haven / Sketchfab / Poly Pizza / Hyper3D Rodin / Hunyuan3D） |

---

## 本仓库自研闭环套件

- **`skills/blender-closed-loop/SKILL.md`**：融合上述 5 个项目的统一主控 Skill（中英双语），直接安装到 Antigravity / Claude Code / Codex / Cursor 即可生效。
- **`scripts/polyhaven_fetch.py`**：**零 API Key** 直连 Poly Haven 公共 API，一键搜索并下载真实 CC0 2K/4K PBR 贴图（Diffuse / Normal / Roughness / Displacement）、HDRI 天空球与 glTF 3D 模型。
- **`scripts/geometry_qa_probe.py`**：无头 Blender 自动质检探针，自动扫描未应用缩放、疑似悬空物体、单一固定 `Roughness` 塑料材质风险、渲染器与 AgX 色彩管理配置。
- **`scripts/run_closed_loop.py`**：一键串联「无头构建 → 自动 QA 探针 → 生成全新上下文 Critic 评审包」。
- **`scripts/install_skills.ps1`**：Windows 一键同步安装脚本，将核心 Skills 安装到本地 Agent 全局目录。
- **`config/mcp_blender_template.json`**：Blender MCP 客户端配置模板（含 `BLENDER_MCP_SAFE_MODE=1`）。

---

## 快速上手

### 1. 克隆本仓库（含所有上游 Submodule）
```bash
git clone --recurse-submodules https://github.com/Qsir222/ai-blender-studio.git
cd ai-blender-studio
```

### 2. 一键安装 Skills 到本地 Agent（Antigravity / Claude Code / Codex）
```powershell
# 默认安装到 ~/.gemini/config/skills
.\scripts\install_skills.ps1

# 同时安装到 Antigravity + Claude Code + Codex
.\scripts\install_skills.ps1 -Targets "$env:USERPROFILE\.gemini\config\skills","$env:USERPROFILE\.claude\skills","$env:USERPROFILE\.codex\skills"
```

### 3. 测试免 Key 拉取真实 Poly Haven 4K/2K 资产
```powershell
python scripts/polyhaven_fetch.py search --type textures --query "granite"
python scripts/polyhaven_fetch.py download --id rock_wall_04 --type textures --res 2k
python scripts/polyhaven_fetch.py search --type hdris --query "sunset"
```

### 4. 配置 Image-to-3D 与 Blender MCP（解锁完全体）
1. 复制 `.env.example` 为 `.env`，填入 `FAL_KEY`（解锁 `upstream/dream-loop/scripts/fal-batch.mjs` 调用 Tripo H3.1 & Trellis）。
2. 将 `config/mcp_blender_template.json` 合并进你的 MCP 配置，并在 Blender 中安装 `upstream/mcp-for-blender/addon.py`（解锁 Poly Haven / Sketchfab / Rodin / Hunyuan3D 视口联动）。

### 5. 对任意 `.blend` 跑一次闭环体检与 Critic 评审包生成
```powershell
python scripts/run_closed_loop.py `
  --blend ..\juzizhou_statue\scene_final_photo_final.blend `
  --render ..\juzizhou_statue\renders\02_dreamloop\final_photo_CAM_01_Hero_River_Tele.png `
  --target ..\juzizhou_statue\refs\01_concept\01_master_scene_concept.jpg `
  --round 1
```

---
name: safety
description: Safety red lines and historical lessons learned
type: reference
tags: [safety, lessons, guardrails]
last_updated: 2026-07-25
source: initial-seed
---

# Safety & Lessons Learned

## 安全红线

### S1: 不删除用户创建的节点组
- 始终 `.copy()` 而非修改原始
- 删除只针对临时/测试产物
- 原始节点组的版本通过重命名（v1, v2）而非覆盖

### S2: 不修改正在运行的 Blender 中的 Library.blend
- 用户正在交互式编辑时，使用后台模式操作（单独进程）
- 修改完成后提示用户 `File → Revert` 重新加载

### S3: 修改前验证连接
- 每次操作前执行 `blender-mcp-connect` 检查
- 不要假设 MCP 连接持续可用

### S4: 保护源文件
- Zelda 源文件 (`26-1-23StylizedShader.blend`) 只读
- 不修改源文件，只从它追加/导入

### S5: Git 备份
- 重大修改前 `git add Library.blend && git commit`
- `.blend1` 自动备份是最后防线

## 历史踩坑

### 2026-07-25 — MCP 协议不匹配
- **问题**：配置 `uvx blender-mcp`（ahujasid 社区版）但 Blender 装的是官方 `lab_blender_org/mcp` addon
- **教训**：addon 和 server 必须来自同一个仓库，协议才能匹配
- **解决**：安装官方 `blender-mcp` 从 `projects.blender.org/lab/blender_mcp.git`

### 2026-07-25 — CompositorNodeTree 没有 inputs 属性
- **问题**：遍历所有 node_groups 时 CompositorNodeTree 抛出 AttributeError
- **教训**：始终过滤 `ng.type == 'SHADER'` 再访问 shader 接口
- **模式**：遍历前检查 `hasattr(ng, 'inputs')` 或检查 type

### 2026-07-25 — 后台模式修改与交互式实例冲突
- **问题**：用 `blender --background` 修改 Library.blend 后，用户正在编辑的同一个文件不会自动更新
- **教训**：后台修改后明确提示用户 `File → Revert`
- **备选**：通过 MCP 在交互式实例中直接操作（如果已连接）

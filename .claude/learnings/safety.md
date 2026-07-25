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

### S6: 单向时间线
- 每次后台操作前运行 `python .claude/scripts/pre_op_save.py`
- 如果 Blender 中有未保存的用户改动 → 先保存用户改动 → 再执行 agent 操作
- 操作完成后明确提示用户 `File → Revert` 加载结果
- 不与用户并发编辑同一个 .blend

### S7: 材质安全
- **永不**在已有材质上使用 `nodes.clear()`（会清除用户节点）
- 只在新建材质时清空默认节点
- 读取 `Skill(blender-node-reference)` 确保节点认知正确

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

### 2026-07-25 — 用户/Agent 并发编辑导致 mtime 冲突
- **问题**：auto-reload 脚本检测到 mtime 变化时，无法区分是用户改动还是 agent 改动，冲突面板要求手动二选一
- **根因**：两人同时编辑同一个文件，时间线双向，无法自动合并 .blend 文件
- **教训**：改为单向时间线 — agent 操作前先保存用户改动（`pre_op_save.py`），操作完成后用户 revert
- **原则**：S6 — agent 永远在用户版本的"下一步"操作，不与用户并发

### 2026-07-25 — Agent 在着色器面板中清除了已有节点
- **问题**：agent 在已有材质上使用 `nodes.clear()` 删除了用户搭建的节点网络
- **根因**：新建材质的代码模式（clear + build）被错误地用在已有材质上
- **教训**：`nodes.clear()` 只允许在新建材质上使用；修改已有材质必须增删指定节点
- **原则**：S7 + C6 — 永远不清理用户材质

### 2026-07-25 — Agent 连错线（socket 类型不匹配）
- **问题**：agent 尝试将 Vector 输出连到 Surface (Shader) 输入，连接失败或无效果
- **根因**：不了解 Blender 节点 socket 类型系统（Shader/Color/Vector/Float 互不兼容）
- **教训**：连线前必须读取 `Skill(blender-node-reference)` 了解 socket 兼容性
- **解决**：创建 `blender-node-reference` skill 作为 agent 的节点知识源

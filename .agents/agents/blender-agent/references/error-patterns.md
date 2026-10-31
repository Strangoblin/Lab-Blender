---
name: error-patterns
description: Common Blender MCP and bpy error patterns with diagnostic strategies
type: reference
tags: [blender, troubleshooting, error-patterns]
last_updated: 2026-10-06
source: initial-seed; agent-neutral migration
---

# Blender 错误诊断

## MCP 通信

| 错误/症状 | 核查方向 |
|---|---|
| Connection refused（错误码依操作系统不同） | Blender/addon 是否启动，host/port 是否正确 |
| Timeout 或无响应 | 主线程是否渲染/计算；写入可能已经执行 |
| JSONDecodeError / 截断响应 | 协议、UTF-8、NUL 分隔与连接提前关闭 |
| Unknown request type | 是否误用社区请求格式；本项目为 `{"type":"execute"}` |
| 监听端口正常但文件不符 | 对响应 `filepath` 做完整路径核验，避免错误实例 |

只读请求可在原因排除后有限重试。写入若超时或响应无法解析，先只读核对数据与磁盘结果；无法确认时报告不确定状态，不自动重复写入或直接切后台。

## bpy 与节点组

| 错误/症状 | 处理 |
|---|---|
| NoneType / 数据块不存在 | 用 `.get()` 并核对路径、名称、类型，缺失时明确失败 |
| `NodeTree` 无 `inputs` / `outputs` | Blender 4+ / 5.x 用 `interface.items_tree`；操作 shader 前检查 `ng.type == 'SHADER'` |
| StructRNA 引用失效 | 数据块可能释放；跨操作按名称重新查找，避免保留失效对象 |
| result 不可 JSON 序列化 | 返回 `str`、数字、布尔、`None`、list、dict，不返回 bpy 对象 |
| 追加后查不到 | 检查来源组名、实际加载对象和自动 `.001` 命名，不直接推定文件未保存 |
| 节点组同名冲突 | 操作前核对目标，明确复用或克隆/重命名策略 |
| Socket 连接失败 | 查类型、名称与实际 socket；Vector 不直接连 Surface |
| 修改后场景无变化 | 核对操作文件、内存/磁盘快照、材质分配和 active output；需要持久化时验证保存，再安全重载 |

## 工作模式

- Research：收集只读证据并解释未知项；在确实需要用户选择或执行有未授权影响时再暂停。
- Production：明确原因的代码问题可在任务范围内修复并复验；同一问题连续三次失败后报告证据，不重复相同操作。
- 节点组变更失败：先检查是否产生部分结果、名字变化或链接，再选择修复或回退；保存/通信不确定时先核查。
- 可复用经验归档到本角色相关参考或记忆；不依赖特定客户端通信工具，也不强制每次观察等待确认。

背景同步与回退约定见 [安全参考](safety.md)，socket 接口见 [节点参考](../../../skills/blender-node-reference/SKILL.md)。

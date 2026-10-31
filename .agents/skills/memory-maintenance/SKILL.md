---
name: memory-maintenance
description: Review, deduplicate, and consolidate shared role memory under .agents/agents/
---

# 记忆维护

规范记忆位于 `.agents/agents/<role>/memory/`。按任务选择 `blender-agent` 或 `maintainer-agent`，读取对应索引与待核对记录。

## 索引与事实

- 对照实际文件检查角色 `MEMORY.md` / `memory.md` 索引，新增、合并或迁移后更新相对链接。
- `last_updated` 超过 30 天仅作为复查提示；事实以文件、脚本和当前场景证据为准，不因日期直接删除。
- 同一活动事实只维护一处权威记录；其他位置链接到它。历史 dated memory 是当时快照，不改写成现在状态。
- 小文件只在主题和生命周期一致时合并；不强制条目数。删除或覆盖前检查调用方与回退方式。
- 活动记录按需保留 `name`、`description`、`type`、`tags`、`last_updated`、`source`；旧记录缺字段可逐步补齐，不编造来源或日期。

PowerShell 索引核对示例（从仓库根运行）：

```powershell
$memoryDir = '.agents/agents/blender-agent/memory'
$indexText = Get-Content -LiteralPath "$memoryDir/MEMORY.md" -Raw -Encoding utf8
Get-ChildItem -LiteralPath $memoryDir -File -Filter '*.md' | Where-Object Name -ne 'MEMORY.md' | ForEach-Object {
    if (-not $indexText.Contains($_.Name)) { "MISSING: $($_.Name)" }
}
```

由请求或会话中实际完成的任务触发维护。直接读取本文件并执行；记录改动、依据与尚未核实的项，Git 暂存和提交按任务授权执行。

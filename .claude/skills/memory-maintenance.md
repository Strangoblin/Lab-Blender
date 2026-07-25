---
name: memory-maintenance
description: Review, deduplicate, and consolidate memory files in .claude/memory/
author: system
version: 1.0.0
---

# memory-maintenance

审查 `.claude/memory/` 的状态并执行维护。

## 任务

### 1. 索引验证
确保 `MEMORY.md` 列出所有 `memory/` 中的文件：
```bash
ls .claude/memory/*.md | while read f; do
    name=$(basename "$f")
    grep -q "$name" .claude/MEMORY.md || echo "MISSING: $name"
done
```

### 2. 过期检查
检查 `last_updated` 日期：
```bash
grep -r "last_updated:" .claude/memory/*.md
```
标记超过 30 天未更新的文件。

### 3. 去重
- 读取所有 memory 文件
- 识别重复事实（同一事实出现在多个文件）
- 合并到最相关的文件，删除重复

### 4. 合并
- 相关的小文件合并为一个大文件
- 保持 `MEMORY.md` 条目数 < 15

### 5. 格式修复
确保每个文件有完整的 frontmatter：
- `name` — kebab-case slug
- `description` — 一句话
- `type` — context|reference|preferences|configuration|log|observation
- `tags` — [blender, ...]
- `last_updated` — YYYY-MM-DD
- `source` — 来源说明

## 使用
- 手动：`Skill(memory-maintenance)`
- 自动：会话结束时由 `memory-review-agent` 触发

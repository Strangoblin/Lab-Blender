# 任意 Agent 接入契约

客户端只需能读取文件：根 `AGENTS.md` → 共享角色 → 相关索引 → 具体资源。无法自动发现项目说明时，将根入口配置为客户端的项目说明。

Markdown 相对链接按文件目录解析；正文 `.agents/...` 命令从仓库根运行。脚本默认资产从自身位置定位，不依赖调用者 cwd。

| 客户端能力 | 接入方式 |
|---|---|
| 自动读取 AGENTS.md | 读取根入口 |
| 使用 CLAUDE.md | 根 `CLAUDE.md` → `.claude/CLAUDE.md` → 根入口 |
| 自动发现 skills | `.agents/skills/<name>/SKILL.md`；Claude 发现适配读取同一正文 |
| 没有 skill 或子 agent 功能 | 直接读取 `SKILL.md` / `AGENT.md`，当前 agent 执行 |
| 没有 MCP 连接器 | 使用共享 TCP 脚本或 Blender 后台模式 |

共享内容兼容不等于所有客户端自动发现同一文件名；本项目不安装全局配置。

## 工具配置

普通 Python 运行 CLI 外壳；`bpy` 脚本在 Blender Python 或 MCP 中运行，见 [脚本索引](../agents/blender-agent/scripts/README.md)。

- `BLENDER_EXE`：可执行文件，未配置时查本机安装或 PATH。
- `BLENDER_FILE`：CLI 默认 `.blend`，未配置为项目 `Library.blend`，显式参数优先。
- `BLENDER_HOST` / `BLENDER_PORT`：TCP 目标，默认 `127.0.0.1:9876`。

```powershell
$env:BLENDER_EXE = '安装目录/blender.exe'
python .agents/agents/blender-agent/scripts/read_scene.py --json
```

根 `.mcp.json` 保留 `uvx` stdio bridge 注册。其他客户端将 command、args、env 映射到自己的 MCP 配置。直接 TCP 是 null-byte 分隔 JSON，不能与 MCP stdio 混用。多实例通过 `bpy.data.filepath` 确认目标；端口变更同步 bridge 和直连脚本配置。

新客户端只添加短入口和平台配置，不复制角色或技能正文，不指定共享模型。运行 `python .agents/tests/verify_architecture.py` 检查文件契约；离线检查不代表已验证客户端自动发现、MCP 连通或场景效果。

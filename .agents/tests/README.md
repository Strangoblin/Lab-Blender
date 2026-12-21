# 离线验证

从仓库根运行结构检查：

```powershell
python .agents/tests/verify_architecture.py
```

其他目录使用脚本绝对路径，检查器不依赖当前工作目录。检查入口、Markdown 相对链接、技能格式、角色平台解耦、Python 语法与 JSON 配置，不连接 Blender 或修改资产。

脚本 I/O 回归使用 `python -m unittest discover -s .agents/tests -p 'test_*.py'`。测试 mock 网络与进程调用；通过离线检查不代表客户端自动发现或场景运行已经验证。

建筑 PCG 日常先按[变更验证](../skills/pcg-change-validation/SKILL.md)选择检查，避免默认 discover 历史 PCG 全集。归档工具变更运行 `python -X utf8 -m unittest discover -s .agents/tests -p 'test_pcg_archive.py'`；测试只操作临时目录。新 skill 用 skill-creator 的 `quick_validate.py` 分别检查；通用链接与 Python 语法沿用 `python .agents/tests/verify_architecture_v2.py`，其中 skill 数量仍是旧固定六项，不能作为新 skill 的发现证明。旧版整栋构建、注册表和交付测试依赖原 Data 布局，在隔离的恢复目录运行。恢复位置见 [PCG 部件归档](../../Data/261006-PCG/README.md)。

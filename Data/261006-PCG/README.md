# PCG 部件归档

**状态（2026-12-19）**　[建筑目录](buildings/README.md)以七类幻想建筑单文件为当前交付，欧式公寓保留网格与挂点研究记录。[植被目录](plants/README.md)已仿照建筑重建工作区并交付四案例统一模块化原型 [PCG-Plants-Prototype.blend](plants/output/PCG-Plants-Prototype.blend)（核心四组 + 可选独立 `Surface to Mesh` 表面补叶、23 个递归节点组、同步新版 `PCGL • UV Cycle` 树叶节点，原 `PartB` 已退场）。[纹理目录](textures/README.md)收录建筑材质和新版 Shader UV Cycle 树叶展示，新宿主试装仍需单独验收。

## 分部代表文件

各分部有交付记录的代表文件放在本目录，供直接打开查看。建筑直接在本目录交付，建筑 `output/` 只留文字说明。植被和纹理使用各自的独立输出目录。

| 分部 | 代表文件 | 交付内容 |
| --- | --- | --- |
| 建筑 | [PCG-Buildings.blend](PCG-Buildings.blend) | 2026-12-15，七类幻想建筑、17 个单体、44 个结构，预制件与节点已内置 |
| 植被 | [PCG-Plants.blend](PCG-Plants.blend) | 2026-10-29，三层植被、四个程序案例和手绘示例 |
| 纹理 | [PCG-Textures.blend](PCG-Textures.blend) | 2026-10-25 建筑纹理快照。当前入口为[建筑纹理](textures/output/PCG-Textures-Buildings.blend)和[树叶纹理](textures/output/PCG-Textures-Leaves.blend) |

## 分部目录

| 分部 | reference 参考 | workflow 工作流 | memory 记忆 | output 输出 |
| --- | --- | --- | --- | --- |
| 建筑 | [取样依据](buildings/reference/README.md) | [建筑部件](buildings/workflow/README.md) | [当前进度与历史](buildings/memory/README.md) | [验收状态](buildings/output/README.md) |
| [植被](plants/README.md) | [手工树枝](plants/reference/README.md) | [植被模块](plants/workflow/README.md) | [当前进度与历史](plants/memory/README.md) | [验收状态](plants/output/README.md) |
| [纹理](textures/README.md) | [对照场景](textures/reference/README.md) | [材质试装](textures/workflow/README.md) | [恢复与历史](textures/memory/README.md) | [源资产与配色遮罩](textures/output/README.md) |

分部资料以短文档保留可定位的案例、节点、操作步骤和证据。建筑从上表打开单文件，植被和纹理从分部输出进入，历史报告按记忆和输出页中的路径查询。

## 开发顺序

1. 从明确的制作需求和可信的人工样件中，选取一个可以独立制作、检查和替换的部件。
2. 先把一个默认形态做完，再定义生产需要的编辑点、输入、输出、单位或坐标约定，以及材质等依赖。只有实际使用场景需要变化时才增加参数。
3. 独立打开部件，在干净工程试装，检查默认外观、人工调整、接口边界和依赖。验收通过后按分部约定交付资产并在对应的 `output/` 记录用法和验证范围。
4. 组装只引用已通过验收的部件。组装检查连接、遮挡、比例和材质衔接，发现部件问题时回到独立样件修正。

`memory/` 合并记录各历史版本的方向、局限和可沿用的观察。更早的版本、实验文件、报告和预览保存在本地恢复区；已提交文件可用 `git ls-tree -r 4271348 -- Data` 定位。迁移前原件位于 `.tmp/pcg-reorg-20261201/recovery/`，同级清单记录了迁移前的相对路径与 SHA-256。

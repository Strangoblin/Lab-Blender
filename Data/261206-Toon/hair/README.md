# ToonHair · 程序化发型

**[打开 ToonHair-Editable.blend](output/ToonHair-Editable.blend)** · Blender 5.2 LTS · [编辑与重建](workflow/README.md) · [节点说明](memory/README.md) · [验收](output/README.md) · [参考研究](reference/README.md)

在 **Hair** 工作区比较两套由贝塞尔曲线驱动的发型。左列 A 使用基础扫掠，右列 B 提供逐束截面、合纵开缝、流向控制和分层避让。每个案例只有两个曲线物体。用 F12 查看正面，切换到 Geometry Nodes 查看修改器节点。

| 位置 | 案例 | B 前刘海 | B 长束 |
| --- | --- | ---: | ---: |
| 上排 | Pelica | 35 根 | 长发 47 根 |
| 下排 | Chen | 44 根 | 双马尾 28 根 |

数量不含主流线。场景保留 8 个曲线物体和 6 个可编辑截面。公开版未包含 REF、头模、普通头发、鬓底和耳羽，Chen 后脑等区域因此留空。发型与自备头模装配时应重新检查碰撞。

## 先试三处编辑

1. 默认选中 Chen 的 B 前刘海。按 Tab 编辑预选的五条合纵曲线。将活动点属性「分离」设为 0，观察五束如何共边，再撤销恢复开缝。
2. 选择一根独立束。移动贝塞尔点改变走向，用手柄间距和「束控色」R 调整宽度，G 控制扁平度，倾斜控制截面方向。
3. 在 B 前刘海的自定义属性中，依次把「显示层级」设为 1、2、3。每层都从正面和两侧检查已生成的表面。粗束先排路径，细束再用局部避让微调。

## 目录

| 位置 | 内容 |
| --- | --- |
| [workflow](workflow/README.md) | 公开版的重建、验证和视图脚本，另存早期实验代码 |
| [memory](memory/README.md) | 扫掠、共边、截面控制与分层避让 |
| [output](output/README.md) | 公开版文件、验证结果、[七视角研究数据](output/Rebuild/README.md)和[宽发梢测试](output/Fringe-Study/README.md) |
| [reference](reference/README.md) | 六个参考样本的观察、测量口径与来源说明 |

本地工作文件仍为 `Data/261206-Toon/ToonHair.blend`。本地研究场景、原型、历史备份和对照图片不随此版发布。下级文档中用代码样式标出的本地文件名供归档定位。

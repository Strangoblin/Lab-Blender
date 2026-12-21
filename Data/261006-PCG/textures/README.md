# PCG 纹理

需要直接使用贴图时，从[交付清单](output/README.md)下载四张 Tint 遮罩。需要调整叶片分布时，打开树叶源文件，保存后运行[导出脚本](workflow/export_leaf_tint.py)。

| 打开源资产 | 从哪里开始 | 文件内的依赖 |
| --- | --- | --- |
| [建筑纹理](output/PCG-Textures-Buildings.blend) | 在 `SDS_Texture_Template_v3_Preview` 选板材、灰砖、锈金属或拼花地板，再看 `SDS_Building_Case` 的铺贴比例 | 9 个着色器节点组，无外部库或图像贴图 |
| [树叶纹理](output/PCG-Textures-Leaves.blend) | 在 `PCGL • UV Cycle` 查看四张横排 Quad，选中材质调整方向、每簇片数、数量、尺寸、种子和配色 | 4 个材质，24 个着色器组，4 张内嵌图集，无外部库 |

上级 [PCG-Textures.blend](../PCG-Textures.blend) 与建筑纹理文件内容相同。树叶使用 Blender 5.2 Shader Repeat Zone 生成单张 0–1 UV 叶簇，四边保留透明带。蒙德、银杏、沉玉谷 B 叶根朝内，松针根部朝下。只保留四张展示面，文件内没有相机、灯光、枝卡或几何散布。

![四种树叶当前材质的 EEVEE 正视渲染](reference/UV-Cycle.png)

## 使用与维护

| 目的 | 入口 |
| --- | --- |
| 给叶片重新配色 | [四张灰度与 Alpha 遮罩](output/README.md) · [导出与接线](workflow/README.md#导出树叶配色遮罩) |
| 对照四种材质与叶片 | [参考与观察点](reference/README.md) |
| 试装、调整参数和检查边界 | [工作流](workflow/README.md) |
| 查材质接口、叶根分布和颜色合成 | [节点说明](knowledge/README.md) |
| 查历史实验与当前验证范围 | [阶段记录](memory/README.md) · [版本、校验与恢复](archive/README.md) |

建筑历史验证通过 154/154 项。2026-12-17 树叶新版在 Blender 5.2.0 LTS 独立重开，EEVEE 和 Cycles 均已实渲当前参数。高密度使用 EEVEE。

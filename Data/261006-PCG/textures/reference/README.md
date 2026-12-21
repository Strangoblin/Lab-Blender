# 纹理参考与观察点

## [建筑纹理](../output/PCG-Textures-Buildings.blend)

在 `SDS_Texture_Template_v3_Preview` 同光照比较四种材质。切到 `SDS_Building_Case` 后看门窗边缘、墙角和不同材质相邻处。案例网格 `SDS_Case_Georgian_Terrace` 保留 15 个材质槽，使用 13 个案例材质。

| 材质 | 对照重点 |
| --- | --- |
| `SDS_T3_BlanksInRow` | 横向板宽、错缝、倒角和细划痕在目标尺度下的清晰度 |
| `SDS_T3_GrayBrickWall` | 顺砖错缝、砂浆和单砖色差，对照主墙与深色砖 |
| `SDS_T3_RustMetalWall` | 在总览看锈斑、竖向锈痕、凹坑和金属度。案例使用清洁金属件与交错板岩屋顶 |
| `SDS_T3_WoodSquareFloor` | 人字拼花方向、板缝交点和木纹走向 |

旧对照库选用过 ambientCG 的 Plaster001、Metal063、Fabric085、Tiles141（CC0）和仅供外观研究的第三方 SDS 参考图。[来源及许可清单位置](../archive/README.md)与[建筑材质对应关系](../../../../.agents/agents/blender-agent/references/pcg-textures/sds-texture-library-final.md)可供追溯。

## [树叶纹理](../output/PCG-Textures-Leaves.blend)

[当前实渲](UV-Cycle.png)从左到右对应下表。各面使用完整的 0–1 UV。检查每簇叶根、叶尖和四周的透明间隔，边缘不应出现跨边残片。

| 材质 | 观察重点 |
| --- | --- |
| `PCGL_Mondstadt` | 较小的尖卵形叶，三叶共根，围绕中心展开 |
| `PCGL_Fontaine_Pine` | 小束叶根统一朝下，整体由下向上收尖，针尖间保留透空 |
| `PCGL_Ginkgo` | 窄叶柄、扇形上缘和中央缺口，三叶共根 |
| `PCGL_Chenyu_B` | 偏黄绿的尖叶，观察叶缘、簇间留空和重叠 |

对照原件为本机恢复区 `261018-PCG-Plants/candidates/reference-restoration-v1/RARA-Reference-v2.blend` 的四个 Foliage 材质。参照叶片遮罩和配色，按单张卡片组织，松针采用一支向上生长的主枝轮廓。四张底图各有四种图案，均为旧树叶图集派生。旧版的交叉卡片、枝条和参数对照场景见[归档](../archive/README.md)。

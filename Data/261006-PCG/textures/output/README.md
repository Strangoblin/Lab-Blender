# 纹理交付清单

## Blender 源文件

| 文件 | 用途 |
| --- | --- |
| [PCG-Textures-Leaves.blend](PCG-Textures-Leaves.blend) | Blender 5.2，四种 UV Cycle 材质，图集已内嵌。可调整分布、尺寸、数量与配色 |
| [PCG-Textures-Buildings.blend](PCG-Textures-Buildings.blend) | 四种程序化建筑材质及灰砖建筑案例，无外部纹理依赖 |

## 树叶配色遮罩

每种树叶只需一张 1024 × 1024 的 RGBA8 PNG。以 `Non-Color` 和 `Straight` 读取，取 R 作为 Shade 到 Light 的混合权重，Alpha 控制覆盖率。RGB 三通道相同。成品叶色、叶脉明暗和光照留给材质处理。

| 下载 | 对应材质 | 当前分布 |
| --- | --- | --- |
| [Mondstadt](leaf-tint/Mondstadt-Tint.png) | `PCGL_Mondstadt` | 72 片，向心 |
| [Fontaine Pine](leaf-tint/Fontaine_Pine-Tint.png) | `PCGL_Fontaine_Pine` | 10 束，叶根朝下 |
| [Ginkgo](leaf-tint/Ginkgo-Tint.png) | `PCGL_Ginkgo` | 30 片，向心 |
| [Chenyu B](leaf-tint/Chenyu_B-Tint.png) | `PCGL_Chenyu_B` | 69 片，向心 |

[查看成品预览](../reference/UV-Cycle.png) · [材质接线与重导](../workflow/README.md#导出树叶配色遮罩) · [节点与参数](../knowledge/README.md) · [文件校验](../archive/README.md)

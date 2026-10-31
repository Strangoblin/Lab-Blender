# 261018-PCG-Textures

Lab-B 的程序化纹理与 SDS 参考案例库。正式交付只保留一个 `.blend` 入口；历史版本放入 `archives/`，不再作为活动版本。所有 SDS 纹理生成器只使用 Blender Shader Node，不在运行时采样图像纹理。树叶正式版使用打包图集作为基本纹理，再由 Shader 做程序化分布，不属于 SDS 的无贴图生成链。

## 正式入口

- 纹理库：`Data/261018-PCG-Textures/SDS-Texture-Library/SDS-Texture-Library.blend`
- 说明：`SDS-Texture-Library/README.md`
- 纹理总览：`SDS-Texture-Library/previews/SDS-Texture-Library.png`
- 建筑案例主视角：`SDS-Texture-Library/previews/SDS-Building-Case.png`
- 建筑案例细节：`SDS-Texture-Library/previews/SDS-Building-Case-Detail.png`
- 清单：`SDS-Texture-Library/reports/library.json`
- 来源证据：`SDS-Texture-Library/reports/source-evidence.json`
- 独立验证：`SDS-Texture-Library/reports/verification.json`
- 恢复副本：`SDS-Texture-Library/recovery/SDS-Texture-Library.blend`
- 树叶：`PCG-Leaves-v1/PCG-Leaves-v1.blend`
- 树叶说明：`PCG-Leaves-v1/README.md`
- 树叶验证：`PCG-Leaves-v1/reports/validation-v1.json`

正式 `.blend` 为 419,608 bytes，SHA256 `030f4bd16480090ab272bdc24be3f95f7bb3e8487302a0a0d0cd29cc780c9a3b`。恢复副本哈希一致。独立 Blender 5.2 验证为 154/154 PASS。

## 目录

| 目录 | 用途 |
|---|---|
| `SDS-Texture-Library/` | 唯一正式版：四材质、九组、503 组内节点，含灰砖建筑案例 |
| `archives/` | v1/v2 历史基线与哈希，仅用于回滚和对照 |
| `SDS-Texture-Template-v3/` | 正式版的来源模板与回归基线，不是活动正式版 |
| `SDS-Procedural-v2/`、`SDS-Procedural-v1/` | 早期八材质程序化库，保留研究历史 |
| `SDS-Restoration-v1/` | 早期 SDS 外观还原实验 |
| `PCG-Leaves-v1/` | 树叶正式版：四家族、基本纹理 + 程序化分布、正八面体载体与松树特例 |
| `experiments/gn-bake-leaf-tile-v1/` | 几何节点散布 + 整张烘焙的树叶可行性验证（非正式版） |
| `261019-SD-Reference-Expansion/` | SDS / ambientCG 参考、来源清单与历史参考资产 |

## 正式版结构

- 四个原始材质保持 v2 公开名称：`SDS_T3_BlanksInRow`、`SDS_T3_RustMetalWall`、`SDS_T3_WoodSquareFloor`、`SDS_T3_GrayBrickWall`。
- 九个 SDS 节点组共 503 个组内节点；`SDS_IMG_Common` 为 63 节点 / 107 连线。
- 四个 `SDS_Gen_*` 各只实例化一次 `SDS_IMG_Common`，共享 BaseColor、Height、Roughness、Metallic、Normal、AO 后段。
- Common 的精确重复组为 0，可移除重复节点为 0；所有 SDS 组与材质均无 `ShaderNodeTexImage`。
- 两个场景：`SDS_Texture_Template_v3_Preview` 与 `SDS_Building_Case`。

## 建筑案例

案例来自 `Data/261006-PCG/261006-PCG.blend` 的 `PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]`。正式库中使用 evaluated 静态网格副本：

- 7,612 顶点 / 5,679 面，尺寸约 18.1 × 13.14 × 15.7 m。
- 15 个源材质槽映射到 13 个 `SDS_Case_*` 材质；保留原始 polygon material index 分布。
- UV 为世界空间 box projection，tile 1.8 m，外向面 U 方向翻转，避免镜像。
- 无修改器、无外部库依赖、无图像纹理；不修改源 PCG 文件。
- 屋顶按源材质的暗蓝灰非金属语义使用交错板岩瓦；金属件使用统一风格的清洁金属，不采用锈蚀版。
- 源文件 SHA256 仍为 `02aa7efb2576216c9f9521e3ee856e7c2b05ee02d5241aba2470751280af3acd`。

## 使用

1. 打开 `SDS-Texture-Library.blend`。
2. `SDS_Texture_Template_v3_Preview` 用于比较四种纹理。
3. `SDS_Building_Case` 用主相机或细节相机检查建筑尺度下的效果。
4. 新增纹理时，从 `SDS_Texture-Library.blend` 起步，新增 `SDS_Tex_<Name>` 与 `SDS_Gen_<Name>`，复用唯一的 `SDS_IMG_Common`；不要复制后段处理链。
5. 调整材质输入即可派生案例变体；不改动 Common 后段。

## 重建与验证

```powershell
$blender = 'C:\Programs\Blender\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/build_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/render_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/finalize_sds_texture_library.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/verify_sds_texture_library_final.py
```

验证会检查正式文件与 recovery 哈希、九个组结构、Common 去重、四材质接口、案例网格/材质索引/UV/场景、板岩屋顶与清洁金属角色、无图像纹理、归档基线和源建筑哈希。

## 效果与性能方向

当前版本适合建筑硬表面的可编辑程序化 PBR 源资产，尤其是砖墙、板材、拼花和锈金属。它不是通用有机或体积材质系统，也不覆盖多 UV、流线 UV、程序化贴花和高精度置换。

与 Substance Designer 的剩余差距主要来自邻域采样节点的近似：`Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 没有逐像素等价节点。木纹 BaseColor/Roughness、板材 Height 低端、灰砖破损和锈金属层间剥离仍是最值得继续打磨的方向。

固定 Common 已完成结构去重：从 79/124 节点/连线降到 63/107，总组内节点 519 降到 503；精确重复为 0。进一步性能优化应优先：

1. 审计 `SDS_Tex_WoodSquareFloor` 的重复噪声采样。
2. 移除 `SDS_Tex_RustMetalWall` 不需要的零接缝分支。
3. 评估把 Common 拆成高度/腔体、粗糙度、调色板和法线子组。
4. 实时项目优先烘焙 PBR atlas、材质实例和 LOD；程序化 `.blend` 保留为源资产。

## 归档

v1 与 v2 已移动到 `archives/`，文件与哈希未变：

- v1 SHA256 `98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375`
- v2 SHA256 `8c01ca4e21b5a4da76bdd07dccb37608ce7ab5547a31940c718c10a79a9777a3`

历史文件不应被当作活动入口或生产依赖。

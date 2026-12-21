# SDS Texture Library — 正式版

[当前建筑纹理](../../../../../Data/261006-PCG/textures/output/PCG-Textures-Buildings.blend)与 2026-10-25 正式版字节一致。以下为当时的交付记录，旧入口为 `Data/261018-PCG-Textures/SDS-Texture-Library/SDS-Texture-Library.blend`；v1/v2 已移入 `archives/`，模板 v3 只作为来源模板与回归基线。

## 事实

- 正式 `.blend`：419,608 bytes，SHA256 `030f4bd16480090ab272bdc24be3f95f7bb3e8487302a0a0d0cd29cc780c9a3b`。
- recovery 同哈希；Blender 5.2.0 LTS；独立验证 154/154 PASS。
- 四材质：`SDS_T3_BlanksInRow`、`SDS_T3_GrayBrickWall`、`SDS_T3_RustMetalWall`、`SDS_T3_WoodSquareFloor`。
- 九组：四个 `SDS_Gen_*`、四个 `SDS_Tex_*`、一个 `SDS_IMG_Common`；共 503 组内节点。
- Common：63 节点 / 107 连线，六通道输出；无精确重复组、无图像纹理。
- 四个 `SDS_Gen_*` 各只实例化一次 Common，公开接口与 v2 一致。
- 两个场景：`SDS_Texture_Template_v3_Preview`、`SDS_Building_Case`。

## 建筑案例

- 源：`Data/261006-PCG/261006-PCG.blend` 的 `PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]`。
- 静态 evaluated 网格：`SDS_Case_Georgian_Terrace`，7,612 顶点 / 5,679 面，18.1×13.14×15.7 m。
- 15 个材质槽映射到 13 个 `SDS_Case_*`；保留原 polygon material index 分布。
- UV：`SDS_BoxProjection`，世界空间 box projection，1.8 m tile，外向面 U 翻转。
- 无修改器、无外部库依赖、无 Image Texture；源 PCG 文件未修改。
- 屋顶：`SDS_Case_Roof_Slate`，案例专用交错板岩瓦；`Metallic = 0`。源 `B3.roof` 本身是暗蓝灰、非金属、粗糙表面，不应采用金属屋顶。
- 金属：`SDS_Case_Metal` / `SDS_Case_Metal_Light`，案例专用清洁金属；不引用 `SDS_T3_RustMetalWall`，不产生锈斑或褐色锈边。
- 库内仍保留 `SDS_T3_RustMetalWall` 作为独立正式材质与总览面板，不把案例风格选择误当成删除该材质。
- 相机：主视角 `SDS_Case_Camera`，细节 `SDS_Case_Detail_Camera`。

## 关键经验

- 清空网格材质槽会钳制 polygon material index；复制 evaluated 建筑时必须先保存索引，重挂材质后再恢复。
- 主相机需按建筑完整高度与场景宽高比重新取景；只移动相机而不检查相机对象会导致两张预览使用同一视角。
- 验证脚本要区分配方“组节点指向 `SDS_Gen_*`”与纹理内部组 `SDS_Tex_*`，并排除 recovery 副本，避免把正确结构误判为多正式版本。
- 建筑材质映射应先读取源材质的颜色、Metallic 和粗糙度语义，再选择 SDS 配方；不能因为屋顶可使用金属就不加判断地套用锈金属。

## 重建

```powershell
$blender = 'C:\Programs\Blender\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/build_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/render_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/finalize_sds_texture_library.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/verify_sds_texture_library_final.py
```

构建脚本读取 `archives/SDS-Texture-Library-v2/SDS-Texture-Library-v2.blend`。正式产物目录中的 `reports/` 含构建、渲染、案例、清单、来源证据、继承的 v1/v2 等价报告和最终验证。

## 边界

适合建筑硬表面、UV 平铺、可编辑 PBR 源资产。与 SDS 的差距仍来自 `Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 等邻域采样近似；木纹、砖破损、板材 Height 和锈金属剥落还需效果打磨。Common 已无精确重复，进一步优化要先审计 WoodSquareFloor 的重复噪声和 RustMetalWall 的零接缝分支，再考虑拆子组或烘焙 atlas。

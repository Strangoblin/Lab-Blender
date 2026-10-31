# Curve / Surface / Foliage 三层正式版实施记录

后续当前版见[随机与冠域修订](random-distribution-v2.md)。本页记录首轮 `b6e72c94…` 的准确交付与证据；根目录已由后续版本更新，首轮文件仍在本页所列工作件与恢复路径保留。

2026-10-25。三层正式版已发布到根目录，功能、来源及打包验证完成，发布后独立重开37／37项通过。验证不等同于用户对新树冠外观的美术批准。

## 文件身份与发布边界

通过验证的候选为 [PCG-Plants-Reference-Working-4.blend](../../../../../Data/261018-PCG-Plants/working/formal-integration/PCG-Plants-Reference-Working-4.blend)，构建身份见 [build4 receipt](../../../../../Data/261018-PCG-Plants/working/formal-integration/PCG-Plants-Reference-Working-4.build.json)。

```text
SHA256 b6e72c94de77da5b3abf4c1745caea8160c358033203e1cb58d4e23345c1c757
```

唯一正式入口为[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)，[恢复副本](../../../../../Data/261018-PCG-Plants/recovery/formal-integration-20261025/PCG-Plants.blend)与上述候选逐字节相同；[发布回执](../../../../../Data/261018-PCG-Plants/reports/formal-integration-20261025/release.json)及[正式重开37项](../../../../../Data/261018-PCG-Plants/reports/formal-integration-20261025/formal-readback.json)已确认相同SHA、六场景、五个资产集合、三层引用、四张原图和五个内嵌工具。重新保存会产生新文件身份，须重新绑定证据。旧 `experiments/`、`candidates/`、来源包和用户原文件保留。

木部以当前用户保存的 `27b781ce2342f47ec485d919bb941279dd8b008390c3150b8be53af64e908c07` 为基线，未从旧 Float Quality 源码重建并覆盖用户接口。冻结来源位于 `sources/formal-integration-20261025/`：

| 来源 | 用途 |
|---|---|
| `accepted-curves.blend` | 当前 Curve / Surface 图、121 条基准轴与个人 Smooth Normal |
| `accepted-crown-data.blend` | 四树轴归属、联动组及坐标转换配方 |
| `reference-foliage.blend` | RARA 原案例叶网格、全部 UV、原图和代理法线；源 SHA 为 `3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb` |

本轮按用户最新要求使用**原案例树叶资产**。自定义 `leaves-v1` r7 / r10 及专用叶片纹理生成器暂停，留在历史工作件与来源快照中，不作为当前活动叶层。

## 集合与真实节点阶段

正式内容包含 Mondstadt、Fontaine_Pine、Ginkgo、Chenyu_B 四个配方集合、一个 Handdrawn 示例，以及总览场景。每棵树的 Collection 包含一个多样条 Curve、独立 Surface Mesh 宿主、独立 Foliage Mesh 宿主及隐藏必要数据。两个 Mesh 修改器引用同一 Curve；整树复制、旋转和缩放使用 Collection Instance。

单个树集合独立 Append 到空文件后自足，手绘集合也覆盖同样的依赖检查。隐藏数据包括对应程序基准 Curve、叶锚点及原案例原型库；不会依赖历史研究场景恰好仍在文件内。

顶层调用真实节点组，而非仅用 Frame 包围旧节点：

| 层 | 阶段数 | 当前实际调用 |
|---|---:|---|
| Curve | 3 | `PCGP_MasterTargets` → 本族 `Hierarchy` → `PCGU_CurveOutputSampling` |
| Surface | 5 | `ReadCurveWorld` → `ResampleProfile` → `RadiusField` → `CircularSweep` → `OutputToHost` |
| Foliage | 9 | `Transforms`、`CurveRead`、`PrototypeLibrary`、`AnchorSample`、`CrownAssembly`、`BoundTransport`、`GenericAssembly`、`NormalsOutput`、`DebugOutput` |

四树共享 Master 数学、Surface 与 Foliage；各自的 Hierarchy 保留本族轴关系和随机身份。121 个单位矩阵基准物体是必要依赖，未同时压缩重做。个人 `PGR_Smooth_Normal_User` 保留原功能，叶层可选使用。编组改善可读性，不据此宣称运行速度提升。

## 原案例叶部与绑定

四树完整保留共 **11,379 顶点、7,268 面**，按原叶联动组装配：

| 配方 | 顶点 | 面 | 联动组 |
|---|---:|---:|---:|
| Mondstadt | 4,199 | 3,046 | 472 |
| Fontaine_Pine | 2,080 | 1,966 | 226 |
| Ginkgo | 2,457 | 1,053 | 702 |
| Chenyu_B | 2,643 | 1,203 | 498 |

每族用一个打包源 Mesh 保存原拓扑，顶点以所属原组 pivot 居中，`pcgp_prototype_index` 标识原组；原生 `Split to Instances` 和排序生成各组实例。Chenyu 的 222 对共享位置及 UV 边的组件仍属同一联动组，未焊接或拆成独立随机单位。稳定原顶点、原面、原 loop 索引分别保存在 POINT / FACE / CORNER 属性中，用于独立比对。

全部原 UV 层保留，材质显式读取 render UV `uv_0`，不能使用 Ginkgo 空的编辑 active UV。遮罩路径为 `UVMap uv_0 → 原 Image Color → Separate Color Blue → PCGP_LeafShader.Mask → Surface`；图像维持原 **sRGB**、B 像素及 packed 字节，不改为图片 Alpha 或自定义灰度 mask。叶色由统一 `Leaf Color` 属性输入共享 Shader。

源 POINT 属性“法线”和 `pcgp_source_normal` 保留原值及幅值；原向量并非全部单位长度。`pcgp_prototype_normal` 保存源到程序局部空间的逆转置结果，消费用 `pcgp_leaf_normal` 经切线运输与完整源／宿主矩阵转换后归一化，材质按 Object → World NORMAL 消费。Smooth Normal 是明确开关，关闭时使用原案例代理法线。

程序模式绑定每个原组到当前默认 Curve 的轴、样条及源参数，rest 位置、长度和**原生 Curve Tangent**与运行时查询采用同一语义。默认未随机时恢复原参考叶布局；随机时在源局部空间沿切线运输，再应用完整源矩阵及宿主逆矩阵各一次，覆盖父级剪切、非均匀与负缩放。

`pgx_source_u`、当前实际弧长 Factor 与旧参考域不是同一参数。Curve 改段数允许采样近似引起小幅几何变化，但不改叶组身份或重抽随机；Surface 的随机、段数及周向分段不参与叶分布。叶 Seed / Strength 独立于木部，Strength0 在部分 Density 下也对 Seed 不敏感；Density 只减少实际叶组，独立 Anchors 输出保留全部有效绑定槽。

## 参数、编辑与调试

Curve 保留 Trunk Seed / Strength、Branch Seed / Strength，以及 `Curve Segments per Unit`；Surface 保留自己的 Seed / Strength、`Curve Segments`、周向段数及现有表面设置。两层密度输入均按当前用户文件保留为 **Int，接口默认0、保存实例4**，当前 Surface 周向为8；两层独立，按世界单位长度决定段数。

原生 Radius 仍是“长度与渐细参考半径”的倍率。程序曲线重编码倍率以保留物理基础半径；冻结作者曲线保留其当前倍率，之后的长度与 Radius 编辑由共用 Surface 解码。

内嵌脚本无需注册面板或自动执行，选中本树 Curve / Surface / Foliage 后在 Text Editor 明确运行：

- `Apply_Editable_Curve.py`：同物体冻结当前程序输出及 Radius，保留可恢复程序副本；不设置段数、不另行重采样，并将叶绑定参数转换为当前弧长域。
- `Restore_Program_Curve.py`：Surface 与 Foliage 同步切回程序副本，作者编辑保留。
- `Export_Editable_Curve.py`：生成独立作者 Curve，并同步切换两个宿主。
- `Use_Active_Curve.py`：两个宿主共同接入所选作者 Curve；失败时回滚引用与噪声框架设置。
- `Rebind_Foliage.py`：明确切换为通用曲线分布，**不是重新寻找最近树枝并还原旧冠布局**。

作者曲线仅移动现有控制点、保持样条顺序时，可继续使用显式弧长绑定。新增、删除、重排或拆并样条后，应显式转通用分布；普通手绘输入可包含任意多条开放 POLY / Bezier / NURBS 样条。通用模式不声称复原原参考冠形或推断树干亲缘层级。

Foliage 独立 `Debug View`：0 成品、1 锚点、2 不透明载体、3 单个原型、4 白色遮罩、5 法线颜色。调试不改变 Anchors 分布及随机身份，可独立隐藏木部或叶部进行人工观察。

## 当前候选证据

以下报告均绑定本页开头的候选 SHA，不以旧版本通过记录替代：

- [完整独立验证 364/364](../../../../../Data/261018-PCG-Plants/reports/formal-integration-20261025/reference-full-validation-4.json)：当前木部等价、用户接口、三层结构、种子隔离、部分密度、实际材质法线消费、源／宿主完整仿射、内嵌 Apply / Restore / Use / Export / Rebind、失败回滚、多样条作者编辑，以及四树和手绘集合独立 Append 与实例变换。
- [原案例独立验证 176/176](../../../../../Data/261018-PCG-Plants/reports/formal-integration-20261025/reference-assets-validation-4.json)：直接读取冻结原 Mesh，重新推导边连通与 UV seam 联动组；逐原索引验证完整拓扑、面绕序、全部 UV、源法线幅值、默认输出位置、实际消费法线、原图 B 像素／packed hash／sRGB，以及来源文件未变化。该 reader 不导入产品提取器或构建器。
- [实际预览](../../../../../Data/261018-PCG-Plants/previews/formal-integration-20261025/reference-4/index.html)：18 张 EEVEE、8-bit、960×1080 图，含四树正侧、代表随机、五种叶层调试、Smooth 开关及手绘编辑前后；[manifest](../../../../../Data/261018-PCG-Plants/previews/formal-integration-20261025/reference-4/manifest.json) 记录候选身份、参数、几何统计与图像身份。

渲染与几何检查供人工观察和技术判断使用，不代替用户对最终风格、冠形疏密及原型美术质量的确认。

## OpenCode 分工与实现限制

三项有界实现草稿由 OpenCode Go `opencode-go/deepseek-v4.1-flash`（low）完成，委派记录位于 `working/formal-integration/opencode/`：

| 任务 | 草稿 | Session |
|---|---|---|
| 01 木部真阶段提取 | `modularize.py` | `ses_e8d710767ffeCaTpx64qWDoZdf` |
| 02 原生叶层装配 | `foliage.py` | `ses_e8d53027affe4BNHqRYO0Te6EY` |
| 03 原案例叶资产接入 | `reference_assets.py` | `ses_e8c633710ffepZ60yE7Ewg10cJ` |

协调端保留方案与发布责任，复核草稿后修正 Blender 类型／接口、源域与弧长绑定、稳定占用、FACE / CORNER 原索引、代理法线及矩阵运输、原生 rest 切线、调试与双宿主切换。最终候选由当前代码重新构建并使用独立 reader 验证，不能把 worker 的自报或早期候选结果当作正式通过。

木部仍为固定轴拓扑与独立封口扫掠，叉口未融合；本轮不增加新分枝拓扑、实际年数标定、风摆、LOD 或专用叶片纹理生成器。原案例叶组有限，通用分布按作者曲线生成候选，不包含最近枝布局重建。默认 Foliage 在明确边界 Realize；前置 Instances 仅为诊断输出，不代表最终仍保持实例，也没有性能提升承诺。

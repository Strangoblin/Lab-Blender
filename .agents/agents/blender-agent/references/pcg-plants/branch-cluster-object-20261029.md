# 枝根连接与独立叶簇物体

正式文件：[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)。独立叶簇物体和树叶层对象入口保留，程序树枝根连接已改善；原案例叶簇、手绘默认外观及现有叶簇分布逻辑保留。程序载体为纯色几何，案例资产仍使用各自原图集与材质。随后按用户要求，菜单精简为四种载体；其他方案仅在[结构评估](foliage-structure-review-20261029.md)中记录。

## 如何使用

1. 在案例产品集合中找到默认隐藏的 `PCGP_<案例>_Cluster`；它位于 `__Data` 或 `__ClusterData` 子集合。在大纲中显示后选择该对象，在 **PCG Cluster** 几何节点修改器中选择 `Cluster Type` 和 `Size`。`Material` 控制它的纯色材质。
2. 选择该案例的 `PCGP_<案例>_Foliage`，在树叶修改器的 **Cluster Object** 输入中指定上述 Cluster 物体。树叶会引用其求值几何；切换类型或尺寸会实时更新。
3. 同一输入也可直接选择自定义网格物体，或本案例数据集合里的 `PCGP_<案例>_CaseAsset_<来源案例>` 物体。四种案例资产分别携带对应的原材质、UV 和图集。自定义网格保留自己的材质槽及 UV，贴图所需 UV 应由其材质及资产自行提供。
4. 将 **Cluster Object** 清空为 `None` 可恢复原默认叶簇；若选中了没有几何的物体，结果是空叶簇，不会自动回退。不要选择依赖该 Foliage 的物体，以免产生循环依赖。

树叶层按源物体的**局部几何**读取叶簇，其场景位置、旋转和缩放不会传给实例；调整内置叶簇请改 `Size`，自定义资产应在局部几何中确定大小、方向与原点。自定义材质不一定读取 `pcgp_leaf_normal`，Smooth Normal 的视觉效果取决于该材质的法线节点。Cluster、案例源物体在各场景中默认隐藏但可供 Object Info 使用，单独 Append 产品集合时所需对象和依赖也会带入。

## 四种程序载体

| Cluster Type | 几何 |
|---|---|
| Quad | 单张正方形面片，4 点／4 边／1 面 |
| Cross 2 | 两张正交方片 |
| Cross 3 | 三张正交方片 |
| Diamond 3 | 三张正交菱形，6 点／12 边／3 面；与现有手绘载体同类 |

`Cross 2` 是 Cluster 修改器的默认选项；树叶层默认仍是 None，因此各案例与手绘默认结果保持原样。闭合八面体、Box、Folded Card 和 Folded Crossed 已从当前节点组和菜单移除；三菱形仍是三张相交面。这些纯色载体是结构调试对象，不是案例纹理或叶簇分布优化结果。[四种载体及四案例切换预览](../../../../../Data/261018-PCG-Plants/previews/cluster-quad-20261029/types/index.html)使用同一蒙德树的原分布，部分形状会显得很密。

## 枝根修复的范围

程序树依据父轴和曲线层实际段数，对过远枝根做受限位移并沿枝条平滑衰减；不更改手绘曲线的世界位置。四案例默认曲线和表面段数均为 4 时，中心线加半径的连接粗筛无超界；若干随机组合也已检查。[松树默认与随机正侧对照](../../../../../Data/261018-PCG-Plants/previews/sparse-curves-v6/branch-connect-density-v3/index.html)供观察。

**仍有缺口**：Surface 的 `Curve Segments` 再次降低至 0 或 1 时，表面层会独立重采样，可能重新拉开连接；沉玉 B 在种子 7、干枝强度 0.65、Surface 为 4 的一次实际网格检查中也存在约 0.0073 场景单位的枝根间距。曲线层粗筛不等于网格焊接；树干与树枝仍为独立管段，某些种子和设置仍可能出现缝隙。曾试验 Surface 后重连，但其破坏随机 Apply 后保形并增加开销，未合入正式版。

## 验证与恢复

本次精简的候选检查：四种类型、逐树实时更新、UV 与材质 **96/96**；案例及自定义来源接口等兼容性 **186/186**。正式文件新进程重开 **45/45**，四模式重开 **96/96**。相关结果见 [接口回归](../../../../../Data/261018-PCG-Plants/working/cluster-quad-v1/compatibility-qa.json)、[四模式](../../../../../Data/261018-PCG-Plants/reports/cluster-quad-20261029/modes-readback.json) 和 [正式重开](../../../../../Data/261018-PCG-Plants/reports/cluster-quad-20261029/readback.json)。此前枝根改动的检查和单机离屏烟测属于上一阶段；离屏时间不是帧率基准。

正式文件 SHA256 `649cb3573fe61c26a6cf492acab78a196a4a2f279bb9c338aca0bfafe19f3975`；[本次修改前独立恢复副本](../../../../../Data/261018-PCG-Plants/recovery/cluster-quad-20261029/before/PCG-Plants.blend)和修改后副本均保留。

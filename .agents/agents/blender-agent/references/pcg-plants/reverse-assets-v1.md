# 四树资产逆向生成器

2026-10-19。用户要求沿用建筑PCG的逆向路线，第一批对象为已确认的还原候选。本阶段从固定资产提取部件、层级、宿主和完整配方，再原生参数重建。先让产物接近资产，树龄仍留下一阶段。

当前候选：[PCG-Reverse-v2.blend](../../../../../Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-v2.blend)。[同机位总览](../../../../../Data/261018-PCG-Plants/previews/reverse-assets-v1/material-v2/overview.png)。总览每列依次为蒙德、枫丹松、银杏、沉玉谷B；每行依次为参考、默认生成、生成木部、非零变异。

## 使用

打开 `PCR_Mondstadt / PCR_Fontaine_Pine / PCR_Ginkgo / PCR_Chenyu_B`，选择同名对象，在 `Reverse Tree` 修改器调整参数。对应 `PCR_<key>_Reference` 为归一化的参考几何，保存相同灯光、边界和前／后／侧／顶相机；`PCR_Source_<key>` 保留导入还原场景供溯源。参考对象不参与生成器运行。

| 控制 | 作用 |
|---|---|
| Height Scale / Width Scale / Trunk Scale | 高、冠幅、木部截面尺度，默认1 |
| Source Profile | 0为圆截面，1为实测截面采样，默认1；不改变骨架或叶片 |
| Structure Variation / Structure Seed | 前者默认0，保持测量结构；调高后种子改变祖先一致的枝轴朝向，宿主跟随 |
| Foliage Variation / Foliage Seed | 前者默认0；调高后改变同组卡片绕共同pivot的旋转／大小，不改变木部 |
| Foliage Density / Foliage Scale | 稳定组占用筛选／围绕共同pivot缩放；沉玉UV缝两侧同生同灭 |
| Source Shape | 1保留实测卡片形变，0只用共享家族＋完整仿射，默认1 |
| Debug View | 独立叶部 Shaded／Flat Color／Silhouette／Normals／Carrier，不改变几何 |
| Leaf Color | 全树叶片统一底色；种子不改变叶色 |
| Smooth Normal / Normal Scale | 个人GeoTree原组原样克隆并可开关；默认关闭以保留参考代理法线 |
| Show Foliage | 隐藏叶部，直接观察生成木部 |

原生输出为 `Geometry / Skeleton Curves / Stems / Foliage / Hosts / Family Instances`。`Family Instances` 是逐组件仿射／残差形变之前的诊断，不能当成最终实例布局或性能证明。最终叶片在明确的Realize边界之后重建；无Python handler、相机朝向依赖或外部贴图依赖。

## 逆向内容

| 资产 | 木轴 | 骨架测点 | 叶部连通组件 | 共享UV／拓扑家族 | 联动组 |
|---|---:|---:|---:|---:|---:|
| Mondstadt | 15 | 90 | 472 | 25 | 472 |
| Fontaine_Pine | 48 | 242 | 226 | 65 | 226 |
| Ginkgo | 25 | 140 | 702 | 4 | 702 |
| Chenyu_B | 33 | 273 | 720 | 8 | 498 |

木部从根部开边界和表面边层次截面恢复中心线、半径、分叉与父轴弧长挂点，再以每截面12个角向样本生成新的环拓扑。保留截面的非圆和非平面偏移；共享分叉以独立loft近似，不复制原树干表面。原本断开的枝根保留测量偏移，不虚构连接管来填平它们。父子关系有实测连通分叉和依据邻近粗轴推断两类；推断不等同于真实植物亲缘。

叶部只保留小型共享模板，以每组件完整仿射列矩阵、顶点残差、UV和源法线重建。蒙德和枫丹有手工形变，不能声称25／65个完全不变的模板已经复现全部卡片；`Source Shape` 明确保留这部分测量数据。矩阵可能带剪切，不拆成Euler＋scale。沉玉222对共享几何及UV边形成498个联动组，运动和删减按组进行，源网格不焊接。

参考图集继续复用，轮廓读 **B通道**，叶片底色是统一参数。银杏空编辑UV `uv_1` 不参与渲染，显式读取实际 `uv_0`。法线经历组件源空间、枝轴／叶组旋转、全局逆尺度和Object→World转换；个人Smooth Normal作为独立可选路径保留。

这批是风格化资产配方，不能把资产名称或推断枝序直接视作真实物种鉴定。此前真实松／栎物种卡继续约束后续规律提炼。

## 证据与限制

- [木部提取v5](../../../../../Data/261018-PCG-Plants/reports/reverse-assets-v1/wood-recovery-v5.json)及[一致性检查](../../../../../Data/261018-PCG-Plants/reports/reverse-assets-v1/wood-recovery-v5.consistency.json)：848项；v1–v4混用未激活场景的matrix_world缓存，已被替代，不用于构建。
- [叶部提取v5](../../../../../Data/261018-PCG-Plants/reports/reverse-foliage-v1/components-v5.json)及[41项独立提取检查](../../../../../Data/261018-PCG-Plants/reports/reverse-foliage-v1/components-v5.validation.json)：完整覆盖11,379顶点、7,268面和21,804 UV loops。
- [生成器独立重开](../../../../../Data/261018-PCG-Plants/reports/reverse-assets-v1/generator-validation-v2.json)：263／263检查、152快照通过；覆盖尺寸、源形状开关、零变异种子隔离、非全局仿射的枝序／叶组变化、宿主偏移保持、密度稳定子集、UV缝组、调试和个人法线开关。直接从个人GeoTree重读原组，确认14节点／19连线功能图一致。
- [结构比较](../../../../../Data/261018-PCG-Plants/reports/reverse-assets-v1/structural-comparison-v2.json)：八方位＋俯视的同框透明轮廓、独立叶部位置／UV匹配、木部双向表面采样。全树和木部结果分开报告，准确叶冠不代替木部验收。

| 九视角平均IoU | Mondstadt | Fontaine_Pine | Ginkgo | Chenyu_B |
|---|---:|---:|---:|---:|
| 整株 | 99.64% | 99.80% | 99.73% | 99.54% |
| 仅木部 | 91.57% | 94.77% | 94.82% | 94.24% |
| 仅叶部 | 100% | 100% | 100% | 100% |

叶部顶点／三角数量相同，双向位置／UV corner匹配通过，最大位置差小于5e-7场景单位、UV差0。该检查不单独证明完整拓扑所有权，需连同组件索引和提取覆盖证据阅读。木部双向P95距离按全株高归一化分别为0.432／0.397%、0.113／0.053%、0.173／0.108%、0.129／0.076%；v1圆管的平均木部IoU为84.12%–89.96%，新增实测截面后明显改善。

已实际观察16张材质预览总览及蒙德／沉玉九方向叠图。树冠排列与参考接近，树根和主干比圆管版改善；蒙德主叉仍有局部偏差，最大有限样本距离为树高1.88%。数值比较不是美术批准。表面距离只采全部顶点与三角中心，不是连续曲面的Hausdorff最大距离；轮廓为固定384²和B>0.5条件，不是所有距离／遮罩过滤方式的保证。材质预览使用相同纯色及研究用树皮灰模，不承诺原作者4.1渲染或树皮贴图还原。

固定拓扑和有限部件容量仍是当前边界，新增分枝拓扑、物种规律泛化、树龄、风摆、LOD和游戏导出尚未实现。参考图集未在本阶段替换为程序图集；已有叶纹理生成器保留，待结构确认后再按实测缺口继续开发。

## 实现和复现

代码只在 `.agents/agents/blender-agent/scripts/pcg_plants/`：`reverse_wood.py / reverse_foliage.py` 提取；`reverse_native_wood.py / reverse_native_foliage.py` 组织实时GN；`build_reverse.py` 构建；`validate_reverse.py / compare_reverse.py / preview_reverse.py` 独立读取。

从仓库根运行，安装路径通过 `BLENDER_EXE` 配置。所有输出须是新路径，不覆盖当前候选：

```powershell
python .agents/agents/blender-agent/scripts/pre_op_save.py --target Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-next.blend
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/build_reverse.py -- --output Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-next.blend
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-next.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/validate_reverse.py -- --report Data/261018-PCG-Plants/reports/reverse-assets-v1/generator-next.json
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-next.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/compare_reverse.py -- --report Data/261018-PCG-Plants/reports/reverse-assets-v1/comparison-next.json --output-dir Data/261018-PCG-Plants/previews/reverse-assets-v1/structural-next
```

原还原候选、个人GeoTree、Trees-v2和PCG-Generators-v3继续保持原字节。新文件及独立恢复、build回执单独保存，不隐式提交。下一步先人工对照四树默认和变异结构，再将测量配方提炼为可增加部件的结构规则；通过后再加入年龄和程序叶纹理细化。

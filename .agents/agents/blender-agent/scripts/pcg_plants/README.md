# PCG Plants：旧版树类试点工具

新研发按[植被部件工作流](../../../../../Data/261006-PCG/plants/workflow/README.md)进行。下文的命令、正式交付及路径属于历史研究，复查时使用对应旧 Data 布局。

当前正式整合入口为[三层实施记录](../../references/pcg-plants/formal-three-layer-20261025.md)与[使用说明](../../../../../Data/261018-PCG-Plants/FORMAL.md)：`formal/build.py`装配当前Curve基线及原案例叶资产，`formal/bindings.py`提供双宿主改源工具，`formal/validate.py`与`formal/validate_reference.py`独立验证，`formal/preview.py`制作只读预览。


最新曲线合并实验见[unified_curves](experiments/unified_curves/README.md)：四树4个曲线随机输入、共用表面2个随机输入、单Curve手绘和可编辑往返。该入口独立于下文生产主线，旧实验代码不再作为新图可达依赖；成品与验证见[实施记录](../../references/pcg-plants/unified-curves-v1.md)。

独立木部形态实验工具在[experiments/](experiments/README.md)：四点三次贝塞尔数据拟合、独立控制点／低频半径随机、父挂点半径约束与圆扫掠，构建／只读预览／独立验证分开；[资产和证据](../../../../../Data/261018-PCG-Plants/experiments/bezier-cone-v1/README.md)在原实验v2原位延伸，不修改下述主线。

当前使用说明与限制见 [tree-pilot-v1](../../references/pcg-plants/tree-pilot-v1.md)。实现均在本目录；Data只保存资产、来源和证据。当前依赖项目既有 `blender_runtime`、`pcg.core.io / paths / rna`，不修改建筑流水线。

当前主线为[数据原型树干随机](../../references/pcg-plants/trunk-prototypes-v1.md)：`trunk_prototypes.py`将有来源的13点曲线／收分编译成原生GN的C1系数表，Auto按配方选原型并作整树相关变化；新`Trunk Prototype`菜单可固定原型，旧五种显式形态与Reference保留。`upgrade_trunk_prototypes.py`只读准确Modules-v1与冻结数据，写全新候选／独立恢复；`validate_trunk_prototypes.py`独立读取保存结果，对照旧文件验证零强度、旧形态、分层／成长／UV缝，`preview_trunk_forms.py --prototype-slots 1,2,3`提供固定原型×种子图板。来源提取与数据审计在`research/`，不由运行时加载。

`migrate_prototype_anchors.py`对已保存中间v1的共享Deform作局部原生子图迁移，保存fresh v2：端点保持、间距至少30%，捕获逐层真实挂点／前沿，恢复并显式保留四个PrototypeLab。最终614项读取检查对应v2准确字节；首次全局“无驱动”断言过宽的问题保留在旧报告中，最终检查生成器无驱动且既有灯光驱动完整保留。复制实验场景需`use_fake_user=True`并重开确认，不能把保存前bpy对象清单当作持久化证据。

节点仍按[模块化交接](../../references/pcg-plants/plant-modules-v1.md)的Controls／Sources／Deform／WoodSurface／CrownDistribution／FoliageSurface／Assembly组织真实组，木部与叶冠调用同一个形变组，顶层9节点。活动`build_growth.py`与两个upgrade工具共用`growth_modules.py`工厂；`validate_modules.py`的312快照只对应原模块化准确字节，不当成本轮非零随机的结果。本轮构建前六个模块源码冻结于`archives/modules-v1-pre-prototype-20261021/manifest.json`。

底层仍为[成长＋三层随机](../../references/pcg-plants/growth-v1.md)，在[四资产逆向生成器](../../references/pcg-plants/reverse-assets-v1.md)的准确成树基线上增加语义配方、独立树干／枝系／叶冠种子和容量内成长。此前通用树＋叶图能力保留；Growth为相对阶段，新增分枝拓扑仍在后续。表面诊断见[曲线成网与凸起](../../references/pcg-plants/wood-surface-diagnosis-v1.md)，资料扩展见[数据定制计划](../../references/pcg-plants/trunk-data-customization-plan.md)。

此前[形态族与主叉布局](../../references/pcg-plants/trunk-forms-v1.md)仍由`trunk_forms.py`提供；新Auto走数据原型，其余显式族沿用该版本。`growth_native_wood.py / build_growth.py`接入并保存六种子TrunkLab。`validate_trunk_forms.py / preview_trunk_forms.py`记录形态描述与同画幅观察图，不以几何变化单独宣称多样性质量。旧成长源码冻结于 `archives/growth-v2-20261019/manifest.json`，形态v2几何构建源码冻结于 `archives/trunk-forms-v2-20261020/manifest.json`，仅为历史身份，不是活动工具。

`build_growth.frame_trunk_lab()`按实际求值的六树与标签取景，显式使用水平正交尺寸；`migrate_trunk_lab_cameras.py`只读准确v2、保存全新v3和独立恢复，仅修四个比较相机并记录保留签名。`verify_camera_revision.py`独立打开两文件，检查节点、网格／属性、参数、贴图和文本不变，并实测六种子投影是否完整；只有这条证据成立才复用v2几何报告，不全量重跑无变化的生成器。

| 成长入口 | 环境与副作用 |
|---|---|
| `growth_recipe.py` | 主导延续路径、骨干／细枝角色、同轴语义冠团、稳定ID和父子出生时间线；不保存blend |
| `growth_native_wood.py` | 原生曲线截取／增粗、三维树干枝系随机、祖先裁除、累计宿主frame；不保存blend |
| `growth_native_foliage.py` | 冠团分布、有限梢端幼叶、出生淡入、完整UV缝卡片变换和源法线；不保存blend |
| `build_growth.py` | 只读来源，写新成长候选／独立恢复／代码身份回执，拒绝已有目标 |
| `validate_growth.py / preview_growth.py` | 独立读取并比较固定hash旧v2、分层／成长功能探针、同机位图板；只写新报告与图，不保存blend |

| 逆向入口 | 环境与副作用 |
|---|---|
| `reverse_wood.py / reverse_foliage.py` | 测量源几何，提取中心线层级／叶片UV拓扑家族和残差；报告显式标记坐标空间及来源 |
| `reverse_native_wood.py / reverse_native_foliage.py` | Blender数据与原生GN构造API，无保存；新截面环＋小叶片模板，不把完整参考树当运行时原型 |
| `build_reverse.py` | 只读Append已确认还原候选，构建四树实时GN、对照场景；只写新候选／恢复／回执 |
| `validate_reverse.py / compare_reverse.py` | 独立重开参数检查、九方向轮廓、叶部位置UV匹配和木部双向采样；只写新报告／比较图，不保存blend |
| `preview_reverse.py` | 相同机位／灯光渲染参考、生成、木部、变异；只写新PNG／总览和回执 |

| 新生成器入口 | 环境与副作用 |
|---|---|
| `generator_species.py` | 普通Python；QROB/PABI分级结构、稳定簇宿主与真实物种约束 |
| `leaf_texture_generator.py` | NumPy；参数叶几何→四格mask/局部normal；API无I/O，CLI只写新的generated-textures或candidates子目录 |
| `build_generators.py` | Blender后台；原生GN实时树与程序图集、独立调试菜单，只写全新候选／贴图／恢复／回执 |
| `validate_generators.py` | 独立只读重开，另调用叶图CLI探针；可复用身份完整的探针产物，写新报告，不保存blend |
| `preview_generators.py / preview_leaf_generator.py` | 只读树／叶图观察图和机位证据，只写新预览目录 |

`restore_reference.py`从审计记录指向的RARA源只读Append，写全新还原候选与独立恢复；`review_reference.py`独立打开、从外部源再次Append对照网格／UV／法线／贴图，并输出新报告及观察图，不保存blend。

`build_clusters.py / cluster_atlas.py / validate_clusters.py / preview_clusters.py`为此前C1/C2单夏栎末枝支线，当前不继续扩展。五种载体与独立Debug View已保存，不能将其数值验证当成整树接入、完整多视向美术验收或性能证明。

| 入口 | 环境与副作用 |
|---|---|
| `species.py` | 普通Python，无bpy；两物种固定骨架、源弧长挂接与语义ID |
| `build.py` | Blender后台；从个人版独立Append参考场景，建立原生GN树；仅保存全新candidates目标、独立恢复和build回执，拒绝已有路径 |
| `validate.py` | Blender后台独立打开候选；临时路由7输出检查真实结果，恢复内存参数；只写全新JSON，不保存blend |
| `preview.py` | Blender后台独立打开候选；内存摄影场景，输出新目录PNG／views.json，不保存blend；图像必须实际观察 |

命令从仓库根运行，`BLENDER_EXE`由本机环境设置。首次构建先用 `--scope PSYL` 完成保存与独立重开，再用 `both`。下列目标仅为新版本示例，已有路径不会覆盖。

```powershell
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/build.py -- --scope both --output Data/261018-PCG-Plants/candidates/tree-pilot-v1/Trees-next.blend
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/candidates/tree-pilot-v1/Trees-next.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/validate.py -- --report Data/261018-PCG-Plants/reports/tree-pilot-v1/trees-next.validation.json
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/candidates/tree-pilot-v1/Trees-next.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/preview.py -- --output-dir Data/261018-PCG-Plants/previews/tree-pilot-v1/trees-next --samples 32
```

构建前按项目安全规则确认目标与实例；当前新候选从只读个人来源构建。已在GUI编辑候选后，不运行builder覆盖，应另选新目标并同步实际变更。任意外源变化都须建立新的来源基线，不能绕过个人版SHA保护。

# 曲线、表面、树叶三层正式版整合计划

2026-10-25。状态：三层整合和本轮验证完成，正式交付见[实施记录](formal-three-layer-20261025.md)。最新用户指令明确本轮先使用原案例树叶资产；因此下文r7／自定义叶库内容仅保留为规划历史，不是正式版当前输入。正式版保留原案例网格、UV、B通道图集及代理法线，自定义叶片后续接入。

目标：以用户已认可的Curve版为木部基础，先整理、去重和真实节点编组，再加入独立叶层；在 `Data/261018-PCG-Plants/PCG-Plants.blend` 交付，每棵树以包含三层的Collection作为使用单位。旧实验及恢复文件完整保留。

## 1. 已核实的起点

### 木部

来源为[当前Curve文件](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/PCG-Unified-Curves.blend)。规划时磁盘SHA256为 `27b781ce2342f47ec485d919bb941279dd8b008390c3150b8be53af64e908c07`，已不同于上轮验收的 `70a8b9bc...`。实施前重新同步并快照当前文件，不用旧工作件覆盖用户的新保存。

当前有27场景、23集合、524物体、54节点组、5,318组内节点；四树曲线及共用表面的活动依赖只有10组、1,274节点。活动组间没有精确重复。四树已共用LeaderAxis、BranchAxis、BaseRadiusAndContract、TangentTransport和CurveOutputSampling。

| 当前活动根 | 节点／连线 | 整理方向 |
|---|---:|---|
| Mondstadt Curve | 126／265 | 抽共用Master计算，本族Hierarchy单独成组 |
| Fontaine Pine Curve | 217／609 | 同上，保留本族轴数、父关系及随机ID |
| Ginkgo Curve | 152／367 | 同上 |
| Chenyu B Curve | 179／457 | 同上 |
| 共用Surface | 111／138 | 将Frame内流程拆为真实阶段组 |

当前Surface已被用户改为 **Curve Segments，Int，接口默认0**；现有17个Surface实例的值仍为4，周向为8。实施时进一步核实，曲线层独立输入 **Curve Segments per Unit** 同样为 **Int，接口默认0、实例4**，先前盘点中的Float描述有误。两者沿用每世界单位段数计算；实施时保留当前接口、实例值与内部限幅，不从旧源码重建而恢复成Float Quality。四组曲线随机值及源引用未变。

证据：[节点盘点](../../../../../Data/261018-PCG-Plants/reports/formal-integration-plan-20261025/node-audit.json)、[当前引用与参数](../../../../../Data/261018-PCG-Plants/reports/formal-integration-plan-20261025/current-bindings.json)、[表面用户改动](../../../../../Data/261018-PCG-Plants/reports/formal-integration-plan-20261025/surface-user-changes.json)。旧106／47项只绑定旧字节，不能直接认证当前改动或下一轮重组。

### 叶部

优先复用[leaves-v1现有叶库候选](../../../../../Data/261018-PCG-Plants/experiments/leaves-v1/working/PCG-Leaves-v1-r7.blend)，规划时SHA为 `c3dab42407756e53d56e963e0a83a10c2eeabc6f632222e3bf151ba6fd49df75`：四树各4变体，共16共享Mesh、12张打包图像；每簇3张60°交叉轻折卡，27顶点／12四边面，局部根在底部中心。原创图集及低面载体已有，不另做叶图生成器。

该候选没有GN组或修改器；当前枝样叶簇是Python构建时静态放置，尚不能跟随Curve随机。未发现绑定r7的正式独立验收或人工接受记录，因此接入前先验载体、UV、遮罩、法线和单簇外观，不能预先标为正式资产。

[旧逆向叶部](reverse-assets-v1.md)作为布局对照与回退：四树分别有25／65／4／8个UV拓扑家族，472／226／702／720个组件；沉玉720组件属于498个联动组，不拆开UV缝组。成长版39／49／54／53个语义冠团及稳定ID可作分布依据，但不直接搬入旧Growth和木部形变。

两套遮罩合同分开：旧参考读取图集 **B通道**，新leaves-v1读取独立单通道灰度mask，不用图片Alpha统一替代。新库detail混合当前为0.34，正式默认设0以保持统一纯色；保留轮廓遮罩与必要法线。

## 2. 正式文件与集合

唯一正式入口拟为 `Data/261018-PCG-Plants/PCG-Plants.blend`，首批包括四个既有配方，另保留一个单Curve手绘／混合编辑示例。

```text
PCGP_<Preset>                       ← 一棵树的Collection／可Append资产
├─ Curve                            ← 一个多样条Curve，程序或作者数据
├─ Surface                          ← 一个Mesh宿主，引用本树Curve
├─ Foliage                          ← 一个Mesh宿主，引用同一个Curve
└─ __Data                           ← 隐藏的必要依赖
   ├─ Baseline Curves               ← 程序配方基准
   ├─ Foliage Anchors               ← 冠团／组件绑定数据
   └─ Foliage Prototypes            ← 小型叶簇及材质
```

三个主对象独立操作和显示，Foliage不接收木部最终Mesh作为分布源。集合登记唯一Curve及三层角色，不靠名称相似或全场景搜索配对。必要时可带装配Empty；它是变换辅助，不增加生成层级。整体变换优先使用Collection Instance，并验证直接编辑、整树移动和实例复制都只变换一次。

121个基准Curve是活动依赖，首轮保留其身份和单位矩阵，不同时进行“121物体压成4物体”的数据改造，不给内部基准重复施加装配变换。依赖可跨集合共享，但单个树Collection Append到空文件后必须自足。

正式文件只保留总览、编辑及必要手绘示例。旧Compare、SeedLab、历史模式、旧未采样root和研究场景留在实验文件；摄像机／灯光归展示集合。贴图打包，来源与配方manifest随文件保存。

## 3. 节点整理和去重

参照建筑PCG的阶段接口组织。阶段必须是真实被调用的节点组，Frame用于组内阅读。

| 层 | 顶层阶段 | 共享与保留边界 |
|---|---|---|
| Curve | Master Targets → Recipe Hierarchy → Output Sampling | Master数学共用；四树Hierarchy保留不同拓扑与数据；已有轴／半径／输运／采样组继续共用 |
| Surface | Read Curve World → Resample & Profile → Radius Field → Circular Sweep → Output to Host | 显式保留世界矩阵、Radius捕获与解码边界，保留现有四路输出 |
| Foliage | Read Curve World → Anchors & Frames → Crown Random → Prototype Assembly → Material & Normal → Debug & Output | 共用曲线读取、局部frame与随机工具；配方锚点和叶簇库作为数据 |

Curve顶层只保留输入、Master、Hierarchy、Sampling和输出几个阶段。四点参考、树高、Tree ID等是内部配方输入，不重新暴露修改器旋钮。Hierarchy内部保留父先子后和递归半径cap，不能只把整个旧大图包一层当作全部整理。

去重核对类型、操作、接口、默认值、连线、引用数据及材质语义；仅名称不同且功能完全相同才合并。同构但基准物体／稳定ID不同的配方不强行合并。图像按字节、色彩空间和通道用途核对，同图不同用途不盲目合并。

新正式文件从必要Collection递归依赖装配，不在旧文件全局purge。个人 `PGR_Smooth_Normal_User` 保留来源和功能，接入叶层独立可选路径，不能因目前不在木部活动图而删除。节点整理不自动代表运行加速。

## 4. 叶层跟随与随机

```mermaid
flowchart LR
    P[四参数程序曲线] --> C[Curve 多样条]
    E[原位应用 / 手绘编辑] --> C
    C --> S[Surface 独立随机及段数]
    C --> A[叶锚点与局部方向框架]
    D[冠团绑定数据] --> A
    A --> R[叶层 Seed / Strength]
    L[叶簇资产库] --> F[Foliage 装配 / 材质 / 法线 / 调试]
    R --> F
```

### 程序配方：参考布局绑定

每冠团保存稳定ID、所属轴、参考锚点、归一化参数、局部frame及偏移；组件保留联动组、原型与局部变换。首次把参考布局绑定到当前认可的曲线基准，再用新曲线frame输运冠团。旧轴参数、原65点参考参数、重采样后的世界弧长u分别记录与换算，不能直接互换。

叶层读取用户看到的Curve输出，与实际木部共用中心线。改变Curve密度允许曲线近似带来锚点位置／切线小幅变化，但不重抽种子、不重新寻找最近枝、不改冠团身份；Surface段数和周向细分完全不参与叶锚点或随机。

先验证参考叶布局的新frame适配，再接leaves-v1低面簇候选。换新簇后比较冠形、空隙与簇朝向，不承诺卡片顶点等同旧资产。完整仿射、源法线和残差只在参考还原路径需要时保留；新簇读取归零局部Mesh，不带入库中排版TRS。

叶随机只改冠团局部偏移、朝向、尺寸及稳定占用。树干／枝系变化时叶冠随动，其局部随机抽取保持；叶种子不改木部，表面种子不改叶布局。ID取冠团／联动组，不取采样点Index。不重复旧全树Deform或Height／Width缩放。

### 手绘与混合编辑

- **保布局编辑**：Apply原位冻结，额外保存叶锚点到样条的映射。仅移动现有控制点或改Radius、样条顺序不变时实时跟随。新增／删除／重排／拆分／合并样条后提供一次显式Rebind，不把旧程序ID当永久有效。
- **通用曲线分布**：没有可信映射的普通手绘，按曲线末段、长度和实际半径选候选区，再用源参考空间确定场分布叶簇。不要求层级命名，不暗中猜亲缘关系；任意多样条仍可用，但不承诺还原参考冠形。

当前CurveIO原生POLY只写位置和Radius；轴／父域仅存有限JSON诊断，不能作为手绘后的持久ID。Legacy Curve没有已验证的永久样条ID，不能承诺可靠检测所有同型样条重排。绑定失效时明确显示状态，使用Rebind或通用分布。

## 5. 面板、调试及改源工具

木部常用参数保持：Curve的Trunk／Branch各Seed＋Strength，Surface的Seed＋Strength；两层段数独立。

Foliage常用随机先只保留 **Foliage Seed／Strength**。Curve来源、资产库、统一Leaf Color属于基础设置；密度／尺寸覆盖放折叠设置，默认读配方，不暴露每冠团或控制点参数。个人Smooth Normal独立开关保留。

叶层有独立Debug切换：成品、锚点／冠团、载体面片、单簇原型、纯色／遮罩、法线。可分别隐藏Surface或Foliage；调试不改分布或随机身份。尽量保留实例，必要Realize边界明确；不把Realize前诊断当最终性能模式。

Export／Use Curve／Restore现只服务Surface，须改为**同一树集合的共同改源操作**：先验证Surface、Foliage和新Curve，全部成功后同步更新，任一步失败都回滚。Apply继续保同Object引用，脚本不设段数、不额外重采样。

三层增加角色／契约标签与树集合身份，工具按标签和Object引用识别；兼容当前 `pcgu_stage / pcgu_recipe / pgx_curve_manifest`。不把Foliage伪装成Surface。恢复只改本树，保留作者曲线及手工编辑。

## 6. 实施顺序与验收

| 阶段 | 交付 | 验证后继续 |
|---|---|---|
| A 当前状态冻结 | 木部及叶库快照、哈希、参数、依赖清单 | 用户状态同步，独立来源可恢复 |
| B 木部整理 | 共用Master、四族Hierarchy、阶段化Surface和干净集合 | 以27b7当前文件为基线，四树默认／代表非零随机的曲线、Radius、Surface四路输出及材质等价 |
| C 三层绑定工具 | Foliage空宿主、集合角色、共同Export／Use／Restore | 两宿主同步改源及失败回滚；Apply不改当前几何或引用 |
| D 叶资产和分布 | 参考布局适配、叶库候选、叶随机与Debug | 四树默认与固定多种子，冠形／朝向、遮罩／纯色／法线及木叶隔离 |
| E 作者工作流 | 保布局编辑、Rebind及普通手绘分布 | 移点／Radius即时跟随；拓扑边界明确；恢复保留编辑 |
| F 正式打包 | 根目录PCG-Plants.blend、Collection资产、说明、记录、恢复 | 新进程重开；单树Append空文件；实例移动／缩放／复制；依赖齐全 |

木部整理优先同设置精确比较；求值顺序导致浮点差异时沿用已有位置／半径容差独立检查，不放宽标准。当前用户接口变化须先取得新基线，不能直接复用70a8旧网格指纹。

叶部验证Surface随机／段数／周向不改叶锚点，Curve采样不重抽叶随机，Branch不改主干，叶种子只改叶层。完整世界矩阵覆盖非均匀／负缩放与父级剪切，检查frame／法线翻转和重复缩放。

预览保留四树正／侧视、裸木／整树、固定种子、单簇／Debug及手绘编辑前后。参考布局适配和新叶库替换分别判断，不用木部等价替代树冠外观确认。仅验证本轮变更及依赖，不累加或重跑全部历史矩阵。

根目录只发布一个正式blend；工作件、报告、预览、恢复入专门目录，旧experiments／candidates保留。首轮不加入树龄、叶图生成器重写、风摆、LOD、新枝拓扑或叉口融合。

# 固定分枝挂点、直立根部与曲线冠域分布

> 历史修订：当前正式入口已升级为[叶簇与半径v3](foliage-profile-v3.md)。本页SHA、原叶网格等价检查与图像仍只对应本页旧候选。

2026-10-26。已在三层正式版上完成本轮修订并发布到[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)。曲线、表面、叶片仍为独立宿主，继续使用原案例树叶资产。此前三层集成的结构与来源依据见[前版记录](formal-three-layer-20261025.md)，其旧几何通过率不作为本轮修改后曲线的等价证据。

## 文件身份与证据

本轮构建候选为[PCG-Random-Working-3.blend](../../../../../Data/261018-PCG-Plants/working/random-distribution-v2/PCG-Random-Working-3.blend)，[构建回执](../../../../../Data/261018-PCG-Plants/working/random-distribution-v2/PCG-Random-Working-3.build.json)记录代码与输入身份。

```text
SHA256 f13aa485f8383e9975598c034da7f38d3aa2711fc680ec895e94354498752cd7
```

根目录文件与[恢复副本](../../../../../Data/261018-PCG-Plants/recovery/random-distribution-v2/PCG-Plants.blend)逐字节相同，[发布回执](../../../../../Data/261018-PCG-Plants/reports/random-distribution-v2/release.json)及[37项正式重开](../../../../../Data/261018-PCG-Plants/reports/random-distribution-v2/formal-readback.json)通过。前版保留在 `recovery/random-distribution-v2/before/`；本轮只在确认无编辑器冲突后更新正式入口，来源、旧实验及其他用户内容保留。

| 验证 | 本轮结果与范围 |
|---|---|
| [独立增量验证](../../../../../Data/261018-PCG-Plants/reports/random-distribution-v2/validation-3.json) | 596／596；固定挂点、两路根方向、半径、冠域覆盖与朝向、种子隔离、作者编辑、非零随机Apply、回滚、单集合Append及实例变换 |
| [原案例叶资产独立核对](../../../../../Data/261018-PCG-Plants/reports/random-distribution-v2/reference-validation-3.json) | 176／176；默认叶部原索引、面绕序、全部UV、原B图集、sRGB、原代理法线及源文件身份 |
| [木部补丁局部冒烟](../../../../../Data/261018-PCG-Plants/working/random-distribution-v2/wood-constraints-smoke.json) | 181／181；补丁独立测试，作为补充，不替代596项最终候选检查 |
| [本轮预览](../../../../../Data/261018-PCG-Plants/previews/random-distribution-v2/final-3/index.html) | 12张；手绘默认／两种子正侧、锚点、Density0.55、程序冠域随机及裸木根部两档曲线密度 |

报告与预览均绑定本页候选SHA。数值与有限图像观察不等同于用户对最终疏密、冠形和风格的美术批准。

## 木部随机的两个约束

### 分枝根部不再随Branch随机改变分布参数

原流程通过 first-branch remap 改动一级枝的 `Attachment Source U`。本轮在各族Hierarchy中取消这条随机映射，Axis与Finalize都使用其 `Original Parent U`，保留当前参考分布；不新增挂点范围参数。Branch Seed／Strength继续改变枝条的伸展、朝向和形状。

固定的是父级曲线上的参数，不是脱离父枝的世界坐标锁定。Trunk设置固定时，一级枝根世界位置保持；深层子枝可随父枝形变移动，其父级归一化挂点仍保持。只清理新克隆Hierarchy中不再可达的映射节点，不对历史数据全局purge。

### 程序树干根部沿自身+Z

仅限制随机主曲线的起始手柄仍不足够，因为最终Leader包含旧基准残差，而默认基准本身也可能斜。本轮同时处理三处：

1. 随机Master的起始手柄位于起点上方的局部+Z。
2. 根Leader在固定65点参考域进行平滑起始横向校正，根点保持，第一段沿+Z；校正在Source Cut处及其导数归零，保留后续尾段。子Leader不套用根约束。
3. 稀采样输出的根样条至少保留3点，在新的世界弦长与Radius重编码之前作局部根部校正。其他样条仍沿用原最低点数；两层世界单位段数控制继续独立。

因此 `Reference Curves` 与实际 `Curves` 输出都覆盖本地+Z根首段检查，并验证父级剪切、负缩放及整体实例变换。这里的+Z是生成器自身坐标，整树旋转仍正常生效；手绘作者曲线不会被强行拉直。

**表面层仍会按自己的段数再次采样。** 如果Surface段数极低，较长的表面弦可能再次使根部网格朝向偏离曲线首段；本轮保证的是两路曲线根方向，不能据此声称所有Surface低面设置下首环也严格沿+Z。观察网格时应同时检查Surface段数。

原生Radius继续作为长度／渐细参考半径的倍率。根部校正插入在物理采样半径捕获后、当前弦长归一化前，重新编码倍率，避免形态改变后继续使用旧长度。原父半径限制及Surface随机的有界幅度继续保留。

## 无案例布局的手绘叶簇分布

原手绘示例只取末端少量候选，使用固定小缩放，无法形成可判断的冠层。本轮采用沿每条开放曲线中段到末端的连续体积冠域，来源是用户“曲线头部球体内散点”方案，改为分层覆盖与朝向约束。

### 原叶资产的通用朝向与有效尺寸

原案例各叶组自身方向不同，不能直接把全部资产的局部Z当作生长方向。通用分布增加独立的canonical实例视图：按每组位置PCA主轴与原代理法线建立局部框架，主方向统一到+Z、正面方向到+Y。原打包Mesh的坐标、UV、原始法线与原布局路径继续保留。

自动覆盖预算同时考虑几何跨度与原B遮罩覆盖率，以几何跨度乘遮罩覆盖率平方根估计有效Span，避免大片透明载体被当作实叶面积。蒙德默认有效Span约0.36048；该内部来源参数隐藏在面板中，不需要用户逐叶组设置。

### 冠域、采样、间距与朝向

默认 `Crown Start=0.45`，沿当前实际弧长的0.45到1分布，`Crown Width=0.24`使横向半径参考每条曲线长度。冠域具有随纵向位置变化的截面包络，点位落在体积内部，而不是只贴在中心线或球壳外表。

每条曲线按冠域尺度及有效叶组Span计算候选预算，系数0.7，限制为每条12到240个候选；纵向按槽分层，叠加有限随机偏移，横向采用螺旋相位及面积均衡的径向采样。随后以 `0.45×有效Span` 合并过近候选，抑制不同冠域相交处的堆叠。该操作是间距抑制，不宣称形成严格Poisson距离保证。

实例朝向综合向外径向、曲线切线与轻微向上偏向，`Direction Bias=0.3`调节沿枝方向的权重，再添加本地roll。朝向字段、Euler及实际法线使用同一变换语义，避免旧Euler公式的水平符号错误或混用Geometry字段上下文。

候选ID来自源局部曲线根部／中点坐标和分层槽，随机不使用全局求值Index。Strength0时改变Seed结果保持，包括部分Density；新增远离原冠域的样条不重抽既有候选。间距合并会使不同种子的保留点数变化，不把Legacy Curve的样条序号当作永久身份。

Density在间距抑制后筛选占用，独立Anchors输出保留全部有效候选。Density0不输出叶网格；改变Surface随机、段数或周向不改叶分布。零长与循环样条逐条拒绝，不使其他有效样条失效。

### 已记录的手绘覆盖

下表是同一7样条作者示例，叶资产均来自原案例；不是普适的植物密度标定。

| 设置 | 候选锚点 | 实际叶面 |
|---|---:|---:|
| Strength0，Seed7，Density1 | 259 | 1,646 |
| Strength1，Seed7，Density1 | 210 | 1,402 |
| Strength1，Seed53，Density1 | 216 | 1,418 |
| Strength1，Seed53，Density0.55 | 216 | 682 |

默认锚点到采样中心的径向中位数约0.341，最近邻中位数约0.257；种子53对应约0.368与0.224。技术检查确认覆盖从中段延伸到末端、存在横向体积、点不重合、实例主方向遵循冠域方向。主线程实际观察了手绘默认、种子53侧面、程序冠域随机及裸木根部代表图；其他图保留供人工比较，不宣称12张逐张美术验收。

## 程序版与混合编辑

程序版Foliage Strength0继续恢复原案例叶布局，176项直接源核对通过。强度增加时，叶组逐渐从原绑定弧长转向中段到末端的分层目标弧长，并进入相应体积冠域，改变朝向与大小；不再仅在原分布点附近微抖。原联动组仍一起变化和删减，保留原案例组的容量，不虚构新增分枝。

基础绑定弧长 `pcgp_binding_arc` 与实际放置弧长分开记录。Apply转换的是基础绑定域，避免已随机的放置弧长在冻结后被再次随机。本轮实际测试在木部与叶部都非零随机时运行内嵌Apply／Restore，几何保持；继续保留原来的同步Surface／Foliage改源、导出、恢复与失败回滚。

常用叶随机仍为Seed／Strength。高级分布面板新增 `Crown Start`、`Crown Width`、`Direction Bias`；Density与Scale沿用原控件，原案例资产、统一Leaf Color、B通道遮罩及个人Smooth Normal继续保留。`Rebind_Foliage.py`仍明确切到通用曲线分布，不是重新寻找最近枝并还原旧冠形。

## 实现分工与边界

实现位于 `formal/wood_constraints.py`、`formal/distribution.py`、`formal/foliage.py`、`formal/reference_assets.py`及绑定工具；独立增量reader为 `formal/validate_random_distribution.py`，来源核对继续使用 `formal/validate_reference.py`，均不保存产品文件。

OpenCode Go `opencode-go/deepseek-v4.1-flash`（low）提供了有界distribution草稿，Session为 `ses_e8c39fc87ffeFPOEb9EvvKVlYD`，日志保留在 `working/random-distribution-v2/opencode/`。worker后续smoke工具被拒绝，因此没有把worker自报当作通过；协调端修正Blender5.2接口、字段上下文、稳定整数身份、canonical朝向及方向传递，并自行完成构建、渲染与最终独立验证。未更换模型。

本轮没有接入自定义叶纹理或自定义叶簇库，也没有增加树龄、新木部拓扑、叉口融合、风摆或LOD。无案例冠域是通用几何规则，不能仅因技术检查通过就解释成真实树种的统计分布；后续仍需用户观察不同手绘结构的疏密与方向。

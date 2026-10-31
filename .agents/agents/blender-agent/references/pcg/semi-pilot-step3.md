# 第3步交接：英伦双拼原生节点流

日期：2026-10-13。试点为第二批英伦双拼，稳定 `recipe_id=2`、原第二批 `source_id=3`。本步建立真实阶段边界，并保持已接受的建筑；主文件、两份References、Library和冻结源码仍保持原始字节。其余11配方及统一分类发布尚未迁移。

## 当前成果与证据

- [最终候选](../../../../../Data/261006-PCG/candidates/refactor-step3/PCG-Semi-v1-flow.blend)：`PCG_Recipe_BR_Semi_v1`，六个间隔摆放的实时对象，三中层×两表层种子；打开后可用 Home 框选全场景。
- [独立恢复](../../../../../Data/261006-PCG/backups/refactor-step3/PCG-Semi-v1-flow.initial.blend)：与最终候选准确同字节。最终SHA-256为 `5269862ae41364a83c2c4bc6d16b484a2cf0aee376776589790b88aa37da2c74`。
- [独立验收](../../../../../Data/261006-PCG/reports/refactor-step3/semi-pilot-validation-v1.json)：6,955项通过，36组参数×8输出，共288组几何／材质／旧命名空间精确比对；覆盖三态、尺寸边界、两层隔离、稳定地址、真实闭合外向构造、门廊支承、低凸窗屋盖、烟囱、参数修复和九角色材质替换。
- [实际观察对照](../../../../../Data/261006-PCG/reports/refactor-step3/semi-preview-v1-images/source-candidate-comparison.png)：三态×Surface Seed 7/41，六对固定视角RGB逐像素一致。双山墙、高／低凸窗、平前墙与深门廊、双烟囱、窗框和配色保持；12张渲染及组合图由[预览凭据](../../../../../Data/261006-PCG/reports/refactor-step3/semi-preview-v1.receipt.json)绑定。
- [独立性能记录](../../../../../Data/261006-PCG/reports/refactor-step3/semi-performance-v1.json)：两轮交换来源／候选顺序，三态每侧2次新宿主首次求值、10次真实表层种子切换；记录原始样本、中位数、p95及无其它Blender进程的开始／结束快照。
- [离线证据入口](../../../../tests/verify_pcg_step3.py)：绑定准确来源、源码、候选、恢复和报告；同时复核第2步证据，拒绝将旧报告用于新字节。运行路径从仓库根为 `.agents/tests/verify_pcg_step3.py`。

连续参数仅采用有限边界／组合样本；固定视角不覆盖全部背面／种子，性能测量不代表进程冷启动或交互视口延迟。完整原生控制及准确证据清单见 `Data/261006-PCG/reports/refactor-step3/step3-evidence.json`。

## 原生职责与真正的数据流

```mermaid
flowchart LR
    UI[基本参数与两种子] --> R[Resolve 有效规格与State]
    R --> L[Layout 确定性安装网格]
    L --> B[Boundary 闭合主体]
    L --> E[Essential 屋面与支承]
    L --> H[Hosts 安装域与稳定地址]
    H --> S[Surface 兼容表层]
    B --> M[Material 明确材质角色]
    E --> M
    S --> M
    M --> A[Assembly Join与公开投影]
    R --> A
    H --> A
```

顶层仅10节点：8个阶段调用＋输入／输出，166条连线。`PCG_Semi_*_v1`按阅读方向排列，组内按立面、完整状态、屋面／支承和契约分框。分框只是阅读辅助；业务解耦由真实组接口和单向依赖成立。递归唯一节点从7,255增至8,215，包含新增地址、角色处理和165个Frame，不能称总节点减少。

| 阶段 | 当前独立责任 |
|---|---|
| Resolve | 原算式和有效范围、两户固定规格、完整中层抽样、请求／实际值、原State与新State。发布一次有效及不变派生规格，后续作为常量传递 |
| Layout | 仅Math／Combine XYZ／Mesh Line和描述域发布；没有Object Info、建筑网格、材质或随机。366条来源网格按完全相同RNA／默认值／表达式归并为30种干净域 |
| Boundary | 开口墙片、门凹面、共边和封口；明确Cap Material输入；保持低凸窗20mm隐藏搭接、10μm坐标处理、Exact Union和最后焊接的位置／顺序 |
| Essential | 已接受屋顶、门廊屋盖／立柱／落台／踏步和烟囱体等必要构造，不读取Surface Seed |
| Hosts | 读取Layout真实安装网格，按44个来源立面声明发布本地语义地址与兼容Hosts，同时将安装域和有效常量提供给Surface |
| Surface | 在实际安装网格上生成原窗框、门套、英伦窗型、山墙木饰、烟囱帽／陶管、屋脊和落水管；只此阶段使用表层随机 |
| Material | 保留三路几何成员归属，发布FACE材质角色并使用明确角色Material sockets。空角色跳过Set Material，以免增加无用槽位 |
| Assembly | 原Essential＋Surface、Body＋Details的Join顺序与八输出投影；没有Boolean、焊接或主体修补 |

安装域采用POINT上的私有 `pcg_semi_domain_v1` 标记，消费者先Separate、再删除运输属性、随后在自己的原域中求值Index。只运输无旧属性的干净Mesh Line；混合不同schema会泄漏属性，已用负例证明。表层种子影响的细分网格仍留在Surface，未在Layout提前抽样。归并只比较表达式结构，没有代数简化或改写浮点计算顺序。

保留原八输出与成员归属；主体包含密封玻璃／门凹面，Essential和Surface未重新分配。原结构随机ID 8103、表层通道433／3200／3202、候选顺序、Realize和Boolean位置均保持。

## 契约、材料与当前边界

新Host使用POINT上的 `recipe/wing/facade/unit/floor/semantic_slot/role`，在每个立面的局部安装格点、立面Transform和最终Join之前写入。`wing=0`明确表示这一栋固定双拼框架；左右两户为unit0/1，facade按语义跨态固定。楼层和bay由实际局部网格坐标与声明的楼层基数解析，不从旧最终Index猜地址。旧 `pcg2_host_id` 继续保留兼容投影。

态2四个隐藏接触宿主明确为role0、family=-1、floor0：左／右主墙为facade2/7、slot100；左／右低凸窗后接触为facade14/15、slot0。它们不提供可装饰部件族。其余窗与入口族为1/2；原朝向／名义尺寸逐值映射。存活安装域跨态地址已独立核对。

State是一点POINT，记录schema／rule／assets版本、recipe2、完整中层、valid／error／fallback及六项请求／实际参数。Units原本忽略，现在仍固定两户，同时保留请求并报告修复。有效尺寸使用原链路的最终Clamp及宽深耦合结果，没有用通用Clamp替代。

Cap Material、各早期材料常量和最后角色映射均为明确依赖，来源模板必须符合已登记九角色表；不会在运行树中扫描Object Info推断盖面材质。试点的Material依赖socket在modifier中隐藏，不向日常用户新增高级部位开关。源／替换指针均可识别，未知角色记录-1并保留原材质，不默认重涂墙。

当前调色角色指针要求非空；替换指针须与其他角色的来源／输入指针不同，两个角色交叉复用或共享Material无法凭指针辨别语义，尚未支持。后续在构造原语上提前发布FACE角色后再扩大调色能力，必须单独检查Boolean传播和精确回归。九种独立替换、完整建筑三态及含unknown的独立角色试件已通过。

本试点的Layout是专用安装网格契约，还没有将全部屋面、支承、净空和保留域泛化为跨配方的 `Roof Domain/Support Slots/Reservations` schema。公共Host必需字段已认证，未凭空补缺失的支承／屋面／开口引用或净空值。类型研究和12配方注册表仍是冻结草案；本步使用准确已接受原生图作为可重建输入，未宣称注册表已经驱动正式发布。

## 开发入口与下一步

当前统一入口为 [develop.py](../../scripts/pcg/pipeline/develop.py)，支持新建试点、独立验收和固定预览，并兼容第2步三个已实现命令。旧 `pcg.py`及第2步源码／报告保持准确原字节。Blender位置通过 `BLENDER_EXE` 或 `--blender-exe`提供；从仓库根运行：

```powershell
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop.py validate-semi --report Data/261006-PCG/reports/refactor-step3/new-validation.json
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop.py preview-semi --report Data/261006-PCG/reports/refactor-step3/new-preview.json --output-dir Data/261006-PCG/reports/refactor-step3/new-images
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop.py build-semi --target Data/261006-PCG/candidates/refactor-step3/New-Semi.blend --report-prefix Data/261006-PCG/reports/refactor-step3/new-build
```

构建先协调准确目标的用户状态，再生成新的raw试点，24项三态八输出精确试跑通过才保存，保留恢复；随后以单独阅读布局步骤输出新的final候选和恢复。现有候选／报告／恢复不覆盖。生成器只依赖当前工具／原生编译器，独立QA和预览不导入生成器。构建约数分钟，当前优化重点是正确边界与可审查交接，尚未优化复制大源树的编译耗时。

同机独立测量的三态热中位数分别为源36.58／24.04／130.12ms，候选25.85／17.25／112.21ms，比例0.707／0.718／0.862。这是10次真实变化的本地样本，不据此保证其它机器、尺寸或发布场景性能。

下一步按既定第4步：先以第一批联排验证跨批窗／门／Host接口，再以第二批L公寓验证通廊、阳台及外梯，随后高楼验证层重复和顶部宿主。共用原语仅在多个配方验证后合并；稳定ID／种子兼容和来源证据保持，第一批、第二批和主文件在全套迁移及发布验收前继续使用已接受版本。

# 四类真实解耦试点交接

日期：2026-10-14。重构方案第3／4步的四个真实建筑试点已全部完成：英伦双拼、第一批英伦联排、东亚L形公寓、英伦现代板塔。它们验证跨批、住宅／公寓／高楼的原生阶段边界；正式12配方的迁移与生产文件替换属于后续阶段。

## 候选与证据

| 试点 | 配方／来源ID | 候选 | 干净安装域 | 保存后验收 |
|---|---|---|---:|---|
| 英伦双拼 | 2／3 | [Semi](../../../../../Data/261006-PCG/candidates/refactor-step3/PCG-Semi-v1-flow.blend) | 30 | 36组、6,955项；六对固定视图 |
| 第一批英伦联排 | 0／0 | [Terrace](../../../../../Data/261006-PCG/candidates/refactor-step4/PCG-Terrace-v2.blend) | 37 | 61组、22,026项；四对固定视图 |
| 东亚L形公寓 | 7／4 | [Dogleg](../../../../../Data/261006-PCG/candidates/refactor-step4b/PCG-Dogleg-v2.blend) | 21 | 69组、43,351项；十二对前后视图 |
| 英伦现代板塔 | 9／5 | [Slab](../../../../../Data/261006-PCG/candidates/refactor-step4c/PCG-Slab-v1.blend) | 43 | 78组、53,750项；十二对前后视图 |

双拼与联排的已接受交接分别见[第3步](semi-pilot-step3.md)、[第4步首项](terrace-step4.md)。新增两项以[公寓凭据](../../../../../Data/261006-PCG/reports/refactor-step4b/dogleg-evidence.json)、[板塔凭据](../../../../../Data/261006-PCG/reports/refactor-step4c/slab-evidence.json)绑定准确源码、候选、恢复、独立重开QA及实际视图。两项新增97,101项检查；四项共244组参数、1,952路输出等价、126,082项检查及34对固定图。每项保持自己的准确字节与认证范围，不把计数合并当作更广参数范围证明。开发试跑和被替代候选不构成当前认证。

## 已落地的阶段边界

每个根组只有输入／输出和八个阶段调用：Resolve → Layout → Boundary／Essential／Hosts → Surface → Material → Assembly。分组发生在原生GN中；既有建筑生成器不作为运行时子组，也不由新脚本导入来生成整栋建筑。

Layout用同一份有效规格发布干净安装域；消费组先按域标签分离、删除传输标签，再计算本地域Index。Boundary保持原闭合、凹面和帽面；Essential保持必要屋面、平台、楼梯与栏杆；Surface保留原随机盐和资产顺序；Material使用显式Material依赖及登记角色；Assembly保持原Join顺序和八路成员归属。表层和结构种子各自只在相应阶段抽样。

公共实现复用RNA精确复制、显式frontier、常量／Object／Material sockets及域传输。构造仍由专用配方决定，未把连续联排、L形外廊或三层分组阳台强行合并为一种框架。新试点读取已接受源图与精确审计地址；后续修改某个阶段可以按其输入／输出重建和验收。

## 跨配方宿主约定

- 地址使用七个独立整数，原Index仅保留在旧命名空间。L形入口侧与服务窗反向对应户号；板塔在最后一次楼层重复展开后发布地址，前立面开口引用为实际floor×bay-count＋unit，避免多分支Index重启造成碰撞。
- 规范角色按配方映射：L形原3／4分别映射roof_service6／stair_domain9；板塔原5映射plant_domain8。必要屋面、楼梯和设备没有可选表层资产族，family为-1。
- `anchor_kind=0`为开口名义中心，联排的1为下沿／基座，板塔设备的2为屋面承托基点。转换原点是安装器的显式步骤，旧Host坐标保持原样。
- 新两项对非住户分支保留`unit=-1`，严格v1 `address_valid=false`；另用recipe作用域语义有效标记和unit适用标记表达稳定身份。未知支承或净空保留无效标记，不允许通用安装器直接使用。
- 公寓的Opening／Roof／Access输出为真实Host子集，屋面点不是完整FACE屋面。板塔额外Roof Domains为实际封口面，Support Domains为实际阳台／通廊支承组件；它们使用独立domain-kind，不冒充通用Host角色或可互换的点插槽。设备Reservations为实际基点及名义尺寸，未认证通用净空体积。

这些结果固定了阶段和兼容投影，但尚未完成所有配方通用的屋面、支承、净空schema或跨风格部件安装器。复用时须检查实际能力及原点，不只比较字段名。

## 验收与继承债务

新增两项覆盖全部冻结用例、三种完整中层、楼层／户数格点、尺寸上下界及耦合、四个表层种子、确定性、全部八路几何／材质／旧属性，以及新Core字段、拓扑、支承和空域探针。原源组没有Details／Variation开关，验收不虚构开关用例。每项固定图覆盖三态×两表层×前后视角，共十二对；实际观察以各自visual-review记录为准。

L形公寓的同向重复端柱债务保持原几何，全口径／同向口径分别对照来源与候选，不当作合法支承。具体默认三态全口径300／324／84、同向228／228／84见[来源专项审计](../../../../../Data/261006-PCG/reports/refactor-step4/dogleg-source-audit.json)。修复端柱是单独的几何变更，不能和本次等价抽组混为一项。板塔为保留原Host Join身份与顺序增加了显式展开节点；未宣称节点总量减少或性能加速。

## 当前研发入口与后续

[develop_v3.py](../../scripts/pcg/pipeline/develop_v3.py)统一提供build／validate／preview-dogleg与-slab，并转发双拼、联排和第2步命令。Blender通过`--blender-exe`或`BLENDER_EXE`配置。构建只写新候选，先检查准确目标并保留按文件名派生的独立恢复副本；独立验证和预览不保存blend。

```powershell
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop_v3.py validate-dogleg --report Data/261006-PCG/reports/refactor-step4b/new-qa.json
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop_v3.py build-slab --target Data/261006-PCG/candidates/refactor-step4c/New-Slab.blend --report Data/261006-PCG/reports/refactor-step4c/new-build.json
python .agents/tests/verify_pcg_remaining_pilots.py --pilot dogleg
python .agents/tests/verify_pcg_remaining_pilots.py --pilot slab
```

[历史校验v2](../../../../tests/verify_pcg_history_v2.py)分别以原第3步提交和联排提交核对历史凭据；旧报告不扩充当前模块全集。新两项按当前依赖审计及各自准确凭据校验。随后进入余下配方迁移、注册驱动的三文件装配、全活动配方回归与准确发布切换；当前正式主文件和两批References仍为原发布字节。

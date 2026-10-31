# 第4步首项：第一批联排与跨批契约

日期：2026-10-13—14。本项将第一批英伦联排 `recipe_id=0/source_id=0` 真正拆为八个原生阶段，并用它检验第二批双拼试点的数据边界。原生产文件和已接受来源只读；L公寓、板塔本轮先完成来源与构造审计，尚未生成其重构候选。

## 交付与验证

[联排候选](../../../../../Data/261006-PCG/candidates/refactor-step4/PCG-Terrace-v2.blend)保存四个实时样例：平前立面／完整倾斜凸窗各两种表层。Root为 `PCG_Recipe_BR_Terrace_v1`，日常八输入（六基本尺寸／户数＋Surface/Structure Seed）与原八输出；其余旧锁、开关及资产依赖用于隐藏测试面板。[独立恢复](../../../../../Data/261006-PCG/backups/refactor-step4/PCG-Terrace-v2.initial.blend)同字节，准确哈希见本项验收清单。构建恢复路径按候选文件名派生，已有候选与恢复副本均拒绝覆盖。

[构建凭据](../../../../../Data/261006-PCG/reports/refactor-step4/terrace-build-v2.json)记录保存前40项八输出精确试跑；[独立验收](../../../../../Data/261006-PCG/reports/refactor-step4/terrace-validation-v2.json)另行重开准确候选，22,026项检查全部通过，覆盖61个案例：8个冻结用例、两态楼层／户数格点、尺寸边界与耦合、四个表层种子、可选开关、非法锁和冻结结构；比较几何、材质及全部旧属性，新Core契约分别核验。[固定视角](../../../../../Data/261006-PCG/reports/refactor-step4/terrace-preview-v2.json)读取两态×表层7/41，共八张图，四对RGB逐像素相同；[实际观察记录](../../../../../Data/261006-PCG/reports/refactor-step4/terrace-visual-review-v2.json)覆盖全部四张候选图，确认完整凸窗、平墙、连续山墙屋面、窗门与四根党墙烟囱。

## 窗门与Host兼容的实际边界

Source为 `PCGS_Profile_00_VictorianTerrace`，3,711节点，无子组。91条干净MeshLine按精确节点属性／表达式共享为37安装域。新公共 [native_stages_v2.py](../../scripts/pcg/gn/native_stages_v2.py)处理显式frontier、资产依赖、干净域发布／分离／清理和常量传递；沿用已有原生RNA复制编译器，不导入历史生成器作为helper。

流程仍是 Resolve→Layout→Boundary／Essential／Hosts→Surface→Material→Assembly。原配色随机channel8在Surface发布选择，Material只应用原palette与明确角色；空Required流、Details开关和invalid拒绝顺序保留。第一批换Surface Seed会改变主体／必要结构的材质与原palette属性，因此隔离检验比较它们的非材质几何；Hosts及地址仍完全隔离。

旧36条Host流已在自己的本地重复域发布unit/floor/facade/slot，直接映射成Core七字段地址，wing明确为0，不从最终Index猜地址。窗／门／烟囱为role1/2/6，family1/2/105仍为配方内编号，不能把它们与双拼同数字族强行合并。党墙烟囱unit为0..Units，最后一根的unit=Units是边界语义。平墙Host数 `(5F+1)U+1`，凸窗为 `(6F+1)U+1`。

第一批资产以开口下沿中心／烟囱基座Z=0安装；双拼窗口则使用名义中心。本候选明确新增 `pcg_core_anchor_kind=1`，保留公开Host点、朝向和旧position；中心式安装器须先做明确的局部半高度转换。位置字段相同并不意味着部件原点相同，跨批共享安装器必须消费这个约定。

opening_slot沿原encoded opening_id，独立 `Opening Slots`输出从实际窗／门Host中分离；roof0表示本配方连续山墙屋面。support=-1及原各向同性clearance直接映射并声明边界，没有伪造通用支承域或净空体积。完整屋面／支承／保留空间的公共schema仍在后续配方中验证。

## 下一项来源审计

[L公寓分析](../../../../../Data/261006-PCG/reports/refactor-step4/dogleg-cut-analysis.json)确认1,706节点、84条干净线／21域、三态及八个立面。其入口侧主／返翼unit必须反向编号，服务窗使用同unit加slot1，屋面／外梯单独注册。三态旧附件的全口径重复面分别300／324／84；旧检查先排除反向闭合组件接触，同向剩余228／228／84。债务明确来自重复整根栏杆端柱：南阳台96、东阳台48、通廊48、外梯36（默认前三态中的前两态；第三态仅后两项）。详见[构造审计](../../../../../Data/261006-PCG/reports/refactor-step4/dogleg-source-audit.json)；后续保持准确行为，清除端柱债务另立修复验收，不能改称全部合法搭接。

[板塔域审计](../../../../../Data/261006-PCG/reports/refactor-step4/slab-domain-audit.json)确认2,840节点、143条干净线／43域，并以18个真实源例核对三态、尺寸及三层分组余数。前立面单层原型被多个楼层域重复使用，地址必须在六个最终Host Realize之后、总Join之前发布。两设备位于实际屋面，旧Hosts没有阳台／栏杆成员，新增安装描述须独立发布并保持旧八输出。两份审计仅为下一项实施输入，不是候选解耦或新视觉认证。

## 入口与历史完整性

当前开发入口 [develop_v2.py](../../scripts/pcg/pipeline/develop_v2.py)新增build／validate／preview-terrace并转发原双拼及第2步命令；所有写入只允许新候选，先协调准确目标并保留恢复，无正式提升命令。Blender通过 `BLENDER_EXE`或 `--blender-exe`配置。

```powershell
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop_v2.py validate-terrace --report Data/261006-PCG/reports/refactor-step4/new-validation.json
python .agents/agents/blender-agent/scripts/pcg/pipeline/develop_v2.py build-terrace --target Data/261006-PCG/candidates/refactor-step4/New-Terrace.blend --report Data/261006-PCG/reports/refactor-step4/new-build.json
```

[历史校验](../../../../tests/verify_pcg_history.py)固定第3步完整Git提交核对146个历史byte bindings、44个冻结业务脚本。当前六个活动索引／流程／记忆可演进，历史报告及源码永远对应原提交，新增模块不回写旧全集。22项历史正反控制和新的依赖AST边界分别验证来源完整性与独立reader隔离；准确本项证据以[验收清单](../../../../../Data/261006-PCG/reports/refactor-step4/step4-terrace-evidence.json)为入口，由[离线校验器](../../../../tests/verify_pcg_step4_terrace.py)核对当前字节。早期v1构建／验收／视图为开发记录，不作为最终v2候选的认证依据。

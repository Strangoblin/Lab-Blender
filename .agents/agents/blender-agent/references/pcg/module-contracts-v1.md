# PCG 模块与新旧数据契约 v1

机器定义为 [contracts.v1.json](../../scripts/pcg/registry/contracts.v1.json)，来源登记为 [recipes.v1.json](../../scripts/pcg/registry/recipes.v1.json)。本步定义交接边界并用独立小型 GN 实验验证数据传递；12 套生产配方、既有 `.blend`、随机规则和冻结源码均未迁移。完整 Layout、状态解析与构造关系仍需后续配方试点验证，不能由小型实验代替。

## 节点流与职责

| 阶段 | 输入与输出 | 职责及边界 |
|---|---|---|
| Resolve | 基本常量、两种种子、规则 → 有效常量、结构态、State | 保留原 Clamp、容量、候选顺序、权重和随机 ID；区分请求与实际值 |
| Layout | 有效常量与结构态 → Facade Cells / Opening Slots / Roof Domain / Support Slots / Reservations | 只描述翼、实际开口、屋面、连接、支承和保留空域；三路构造读取同一布局 |
| Boundary | 布局、显式 Cap Material → Body Shell | 在本阶段闭合主体，处理接缝和共墙；实际门窗凹面须密封 |
| Essential | 布局 → Essential Structure、补充 Hosts | 必要楼面、屋面、楼梯和防护支承；不依赖可选装饰开关 |
| Hosts | 布局、补充宿主 → Hosts | 发布安装点、稳定地址、名义尺寸和兼容能力；不从最终 Index 推断语义 |
| Surface | Hosts、Surface Seed、显式部件族 → Required / Optional Surface | 只在实际存在且兼容的宿主安装部件；Required 不随可选装饰消失 |
| Material | 三路构造、Required / Optional、角色材质 → 相应材质流 | 使用显式 Material sockets，包括 Cap Material；不扫描树或猜材质槽 |
| Assembly | 四路成品、Hosts、State → 原有 8 输出 | 只保持归属与 Join 顺序；不承担闭合修复、抽样或地址重写 |

8 输出保持 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。`Shell = Body Shell`，`Surface = Required + Optional`，`Details = Essential + Surface`，`Geometry = Body + Details`。初次抽组保持原有成员归属；Required/Optional 的重新分类单独交付。Assembly 不对全部附件执行统一 Merge 或 Boolean。

## 常量、描述域与 State

建筑尺寸、楼层、户数、两种种子为类型明确的 Int/Float 常量 sockets，输入设置 `force_non_field`。随机节点的建筑级语义 ID 也显式为常量。JSON 与 Python 记录用于构图和 QA 配置；运行时交接只有原生 GN sockets 与 named attributes。

可变长度描述域通过 Geometry sockets 交接。Facade Cells、Opening Slots、Support Slots、Reservations 暂定 POINT；Roof Domain 暂定 FACE。完整描述域属于后续配方试点设计，尚未在 12 套建筑上验证。整数身份在源域存储或 Capture 后再重复；必须检查 Instance、Realize、Join 后的值，不依赖 POINT/FACE 插值恢复身份。

当前小型实验采用独立 `experimental-layout-point-cube/v1`：Body Domain、Facade Cells、Roof Domain、Support Slots、Attachment Domain 都是 POINT，按点安装闭合单位立方体。实验 Roof 是安装屋顶立方体的点描述，不是上述待验证的 FACE 屋面域。实验不实现真实门窗洞口、凹面、共墙或院落帽面；不能以此认证生产 Boundary。

新命名空间为 `pcg_core_*`；每个包记录 `pcg_core_schema_version = 1`。State 是保留在建筑原点的单点 Geometry，至少规划以下字段：

- `rule_version / assets_version / recipe_id / structure_state` 为 INT。
- `valid` 为 BOOLEAN；`error_code / fallback` 为 INT，fallback 为 0 无、1 参数限幅、2 合法态回退。
- `requested_* / effective_*` 分别记录 Width、Depth、Floors、Floor Height、Roof Height、Units 的请求与最终实际值。请求保留真实 typed RNA 值，包括 float32；实际值经过原核心和配方的全部规则。

无效时建筑输出为空，State 仍保留诊断。跨域读取 State 使用显式 `Sample Index`：源为 State，domain POINT、index 0、数据类型匹配。Named Attribute 先在源 Geometry 上求值；不能直接放在 Body/Hosts 域读取 State 字段。

小型实验仅验证 State 的传递、限幅与显式采样，不实现各建筑的楼层/户数解析。实验的 requested/effective Height 如被使用，属于实验扩展字段，不代表生产 Roof Height 或整栋高度契约。

实验 recipe_id 为 1000，独立于 0–11 生产配方。实验状态通过 `FLOORED_MODULO(Structure Seed + Structure Salt, 3)` 选取，error_code 的 2 仅表示实验 Enabled 关闭；保留的两种种子/盐字段是实验扩展。它验证节点数据流，不证明生产加权抽样或原种子的等价性。

## Hosts 与稳定地址

Hosts 为每个语义宿主一个点的 Geometry。稳定地址为七个独立 INT：

`pcg_core_recipe_id / wing / facade / unit / floor / semantic_slot / role`

已知值必须 >= 0，整个元组在宿主集合内唯一。缺失字段显式为 -1，并设置 `pcg_core_address_valid = false`；不能填 0 伪装已知。0 必须由来源或布局明确提供。重排 Join 或增删无关附件不应改变存活宿主地址。暂不压缩成单一随机 ID；后续编码必须声明有界范围并检测碰撞。

安装位置采用最终域内建 Position；`pcg_core_rotation` 为弧度 FLOAT_VECTOR，`nominal_size` 为米 FLOAT_VECTOR。完整能力另需 `support_slot / opening_slot / roof_slot`（INT 引用）、`clearance`（局部三轴米 FLOAT_VECTOR）、`family_id`（配方作用域兼容族 INT）。引用 -1 表示明确不适用；字段缺失仍需布局补齐。点传递实验不会证明完整引用、支承、净空或部件族的正确性。

`family_id = -1` 明确表示该宿主没有表层部件族，例如必要设备或平台宿主；其地址可有效，但 Surface 必须跳过，不能把 -1 当作可安装族。缺失 family 字段仍需补齐，适配器不自动填 -1。实验中 role=1 的窗宿主显式 family=1；role=8/10 必要附件显式 family=-1，单域的 wing/facade/unit/floor=0 是实验布局声明，不能用来填充旧建筑未知信息。

角色 v1 在机器定义中固定；旧数字按配方作用域映射。例如第一批 4 为 balcony_rail、6 为 roof_service，而第二批 L 公寓 4 映射 stair_domain，第二批裙房 6 映射 terrace_attachment。不能以数字相等视为相同角色。配方批次仅为研究来源，宿主身份使用稳定 recipe_id。

## 旧契约适配

[adapters/legacy.py](../../scripts/pcg/adapters/legacy.py) 只使用标准库，提供离线参数映射、随机 ID 校验、宿主属性计划和唯一地址检查；不导入 `bpy`、旧构图入口或历史验证脚本。

| 来源 | 已有信息 | 明确补齐规则 |
|---|---|---|
| 第一批 `pcg` | 未加前缀的 unit_id、floor_id、facade_id、semantic_slot、orientation、nominal_size，以及支承/洞口/屋面/族字段 | wing 必须由布局显式提供；旧 scalar clearance 显式广播到三个局部轴；原 role 按配方声明映射 |
| 第二批 `pcg2` | pcg2_host_role/id、nominal_size、orientation、最终 position | wing、facade、unit、floor、semantic_slot 必须来自布局；完整能力还需显式支承/洞口/屋面/净空/族字段 |

第二批 `finish()` 写出的最终 Index 仅保留为 `pcg2_host_id` 兼容证据，不能解码成稳定语义地址。离线适配默认拒绝缺失地址；检查模式可标记 unknown，安装前仍须拒绝。来源值与布局冲突时拒绝覆盖。参数映射只改名称和源类型 ID，不执行新 Clamp 或重置尺寸。

每个适配记录原样保留所有来源属性；新 core 字段另存。旧未加前缀宿主/状态字段，以及 pcg、pcgs、pcgv、pcg2 表现字段，都在各自投影中比对。新增 core 字段独立验收，不能要求含新增字段的总哈希等于旧哈希，也不能排除旧字段以掩盖变化。

随机保持原 `source_id`，第一批结构 ID 为 `200000 + source_id*1000 + 17`，表层为 `10000 + source_id*1000 + channel*37`；第二批结构为 `8100 + source_id`，表层使用原登记的字面 ID。适配器对照冻结注册草案中的真实随机节点拒绝未登记 ID，不把分类 recipe_id 代入旧公式。候选、权重、随机节点类型和范围保持原样。

## 验证边界与保留债务

离线检查运行 `python .agents/tests/test_pcg_contracts.py`，覆盖原输出归属、schema、12 配方作用域、旧随机 ID、请求参数保留、缺失信息拒绝、旧投影、最终 Index 与稳定地址分离，以及类型/地址碰撞拒绝。原生 socket、field、属性传播、材质传递和小型装配须由独立 GN 实验报告核验；本文件不把定义状态写成生产迁移完成。

实验 Material 的显式 Cap Material 应用于整条 Essential 流，包括闭合的屋顶立方体；验证的是材质 socket 类型与传播，不是墙环封口时的特定帽面材质分配。实验 FACE material_role 的 10/20/30 仅分别表示实验 Body/Essential/Surface。实验表层只有窗立方体的单一路 Surface，不认证生产 Required/Optional 分流或完整风格族选择。

保留两个既有质量债务：近郊日式住宅强制隐藏 grammar 8 引用空材质槽；L 公寓 Essential 的 duplicate_faces=228 是每组 `len(faces)-1` 累计，未认证为合法接触。第一批已有 13 项 Surface 对照会改变 Body/Essential 继承的表现元数据；几何保持而元数据变化是已接受基线，首次抽组不清洗这些属性。后续修复或契约改义分别进行行为、质量和视觉验收。

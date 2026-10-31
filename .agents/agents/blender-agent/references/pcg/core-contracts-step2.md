# PCG 第2步：公共工具与原生节点契约实验

日期：2026-10-12。第2步已完成独立公共工具、模块与新旧数据契约，以及小型原生 GN 实验的构建和独立重开验收。生产配方的真实模块抽取从第3步开始；本步保持第一批、第二批和最终建筑文件的原字节。

研发默认使用[统一命令入口](../../scripts/pcg/pipeline/pcg.py)，模块交接以[契约说明](module-contracts-v1.md)和[机器定义](../../scripts/pcg/registry/contracts.v1.json)为准。第1步的[行为与性能基线](baseline-step1.md)、冻结注册草案、历史观察和源码绑定继续保留，未替换历史报告。

## 已建立的公共层

| 位置 | 当前职责 |
|---|---|
| [core/paths.py](../../scripts/pcg/core/paths.py)、[io.py](../../scripts/pcg/core/io.py) | 从共享源码定位项目根；规范相对路径；检查输出目录、扩展名和源文件冲突；新报告独占创建，绑定实际文件 SHA |
| [core/rna.py](../../scripts/pcg/core/rna.py) | 原生接口盘点、Blender 5.2 typed modifier 输入与旧版兼容；保留实际 float32 值，明确常量和字段模式 |
| [core/mesh.py](../../scripts/pcg/core/mesh.py)、[signatures.py](../../scripts/pcg/core/signatures.py) | 独立临时求值宿主、8输出读取、精确几何与旧语义投影、新 core 属性单独记录、数据块签名 |
| [core/scene.py](../../scripts/pcg/core/scene.py) | 包围盒与相机朝向辅助；不承诺本步新增建筑视觉结论 |
| [adapters/legacy.py](../../scripts/pcg/adapters/legacy.py) | 离线参数、角色与地址计划；原随机 ID 登记校验；拒绝未知地址和碰撞，不从最终 Index 恢复语义 |
| [gn/graph.py](../../scripts/pcg/gn/graph.py)、[lab.py](../../scripts/pcg/gn/lab.py)、[contract_probe.py](../../scripts/pcg/gn/contract_probe.py) | 新建原生 GN 模块、显式字段上下文探针和独立实验场景；不替换已有数据块 |
| [pipeline/runtime.py](../../scripts/pcg/pipeline/runtime.py)、[pcg.py](../../scripts/pcg/pipeline/pcg.py) | 普通 Python 启动独立 factory-startup Blender worker，提供三个已实现动作 |

当前公共工具、构建入口和验收入口不导入旧业务生成／验收脚本获得 helper。历史冻结脚本保持原位及证据身份。公共网格指纹只判定行为等价；闭合、支承等质量结论由独立 QA 检查，不能由哈希替代。

## 独立 GN 实验

新实验为 [PCG-Contracts-v1.blend](../../../../../Data/261006-PCG/candidates/refactor-step2/PCG-Contracts-v1.blend)，默认场景 `PCG_Contract_Lab`、主组 `PCG_Contract_Lab_v1`。根树由八个真实子组构成：

`Resolve → Layout → Boundary / Essential / Hosts → Surface → Material → Assembly`

Resolve 接收明确 Float／Int／Bool／Vector 常量，发布有效参数与单点 State。Layout 发布 Body、立面、屋顶、支承及附件的点描述域；Boundary 和 Essential 安装闭合立方体，Hosts 发布七整数稳定地址，Surface 只安装兼容窗宿主。Material 使用显式 Body／Cap／Surface 材质输入；Assembly 只连接既有八输出。`Shell = Body`，`Details = Essential + Surface`，`Geometry = Body + Details`。

实验 recipe_id 为 1000，不占用生产 0–11。三种中层为基本屋顶、完整平台与立柱支承、完整屋顶设备与支承台；表层种子改变窗块表现。独立检查覆盖主体闭合、必要组件与支承接触、稳定地址、安装位姿、两层隔离、非零 Origin、限幅与关闭诊断、显式材质替换以及保存样例绑定。

字段探针对比正确的 `Sample Index(State, POINT, 0)` 与两个预期失败：目标域直接读取不存在的 State 属性，和从单点 State 的 FACE 域采样。后两者返回零并记录缺失状态，不当作有效参数。另有原生 modifier 字段输入、常量模式拒绝和 Instance／Realize 前后属性传递检查。具体覆盖、通过数量和结论取实际[实验验收报告](../../../../../Data/261006-PCG/reports/refactor-step2/contract-validation.json)，本说明不固定会随补充核查变化的计数。

## 使用与证据

从项目根运行；Blender 安装位置使用 `BLENDER_EXE` 或全局 `--blender-exe`。构建凭据拒绝覆盖；两个验证动作会更新指定的本步报告。复测保留证据时，为 `--report` 指定新路径；旧总凭据仍只对应原报告字节。

```powershell
$env:BLENDER_EXE = '<本机 Blender 可执行文件路径>'
python .agents/agents/blender-agent/scripts/pcg/pipeline/pcg.py validate-flow
python .agents/agents/blender-agent/scripts/pcg/pipeline/pcg.py build-contract-lab
python .agents/agents/blender-agent/scripts/pcg/pipeline/pcg.py validate-contract-lab
python .agents/tests/verify_pcg_step2.py
```

`validate-flow` 只读当前成品，核对第1步全部140个行为 fixture 的实际参数、8输出、宿主和状态，并清理临时求值数据；结果为[当前流程回归](../../../../../Data/261006-PCG/reports/refactor-step2/current-flow.json)。它保留既有元数据差异与已知债务，不把旧质量问题改写为合格。

`build-contract-lab` 只创建上述尚不存在的实验目标；保存后生成[独立恢复副本](../../../../../Data/261006-PCG/backups/refactor-step2/PCG-Contracts-v1.initial.blend)及[构建凭据](../../../../../Data/261006-PCG/reports/refactor-step2/contract-build.json)。现有目标、恢复或凭据存在时拒绝覆盖。构建绑定公共实现与契约的源码字节，并核对三份建筑及 `Library.blend` 的前后 SHA。

`validate-contract-lab` 在另一个后台进程打开准确候选，核对源码／恢复绑定并独立求值。离线 `verify_pcg_step2.py` 校验[步骤总凭据](../../../../../Data/261006-PCG/reports/refactor-step2/step2-evidence.json)、实际报告与其依赖；总凭据是本步证据入口，不能用旧报告认证变更后的源码或 `.blend`。离线工具与契约检查位于 [.agents/tests](../../../../tests/)，数量和范围由对应报告记录。

## 本步的验证边界

| 已实现实验 | 尚未由本步认证 |
|---|---|
| 所有描述域为 POINT，按点安装闭合立方体 | 生产 Roof 的 FACE 域、真实门窗凹面、共墙、院落及帽面边界 |
| State 的 Width／Depth／实验 Height、限幅、关闭及显式采样 | 各建筑 Floors／Floor Height／Roof Height／Units 的完整有效参数与容量解析 |
| 独立 `modulo(seed + salt, 3)` 中层选择 | 生产加权抽样、候选／权重顺序及原随机种子兼容；原算法和盐保持冻结 |
| 显式 Cap Material 沿整条 Essential 流传递 | Boundary 特定帽面的角色材质分配 |
| 单一路窗块 Surface 与实际宿主筛选 | 生产 Required／Optional 分流、完整风格部件族和能力映射 |
| 小型管线的八输出、地址与属性传播 | 12套生产配方已模块解耦、跨批配方迁移或性能优化完成 |

本步没有新增建筑视觉批准；既有观察证据仍只对应其原始文件与版本。第3步以第二批英伦双拼作为行为保持试点，逐态验证真实开口、构造／支承与旧随机规则，再确认实际视觉。

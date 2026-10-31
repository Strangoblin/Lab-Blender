# 第6步：来源冻结、正式交付与研发归档

2026-10-17。12套八阶段配方进入三份正式文件；主文件精简为四个场景，两份研究文件保留原型。Library不变。日常研发只从[工作流](../../workflows/building-pcg-development.md)、模块契约和相关配方进入。

## 当前入口

| 位置 | 职责 |
|---|---|
| [current.py](../../scripts/pcg/pipeline/current.py) | freeze／build／slim／validate／profile／preflight／promote／confirm，无旧命令转发 |
| [registry v3](../../scripts/pcg/registry/recipes.v3.json) | 12套原生实现与不可变来源包绑定；v1／v2原始字节保留 |
| [来源包](../../../../../Data/261006-PCG/sources/legacy-v1/manifest.json) | 三份旧正式文件的准确副本，供旧叶组编译及研究原型重建；正式路径仅为历史标识 |
| [tool_inventory.py](../../scripts/pcg/qa/tool_inventory.py) | 显式入口、动态子进程入口及本地导入闭包；检查读取器无法导入构建器 |

新增或修改配方按[变更验证](../../../../skills/pcg-change-validation/SKILL.md)和[几何优先验收](../../../../skills/pcg-geometry-review/SKILL.md)选择检查；当前工具不会因新增历史资料扩大扫描范围。来源包和有效恢复继续保留，不作为垃圾清除。

## 三份交付

| 正式路径 | 接受候选 | 内容 |
|---|---|---|
| Data/261006-PCG/261006-PCG.blend | PCG-Release-Final-v1.blend | 总览、民房、公寓、高楼四场景；24个米制展示样例和递归依赖 |
| references/261006-PCG-References.blend | PCG-Study-Batch1-Modular-v2.blend | 第一批六套实时样例及原研究场景 |
| references/261011-PCG-References.blend | PCG-Study-Batch2-Modular-v2.blend | 第二批六套实时样例及原研究场景 |

主节点为PCG_Building_Modular_v2，11个公开输入、8个输出、表层／中层两个种子，分类直接指向完整配方。Resolve→Layout→Boundary／Essential／Hosts→Surface→Material→Assembly保持。主文件从原9,453,515字节降至8,239,322字节，约减少12.8%；相对第5步8,482,491字节的候选再减少约2.9%。两份研究文件因增加原生配方而增大，未以删原型换取体积。

精简写入由Blender原生ID依赖展开保留对象、集合、材质和递归节点；保存默认总览及可用视图，再生成独立恢复。只从最终结果的递归依赖取部件，不全局清空或孤立清理用户资产。

## 验收与恢复

证据统一在[第6步目录](../../../../../Data/261006-PCG/reports/refactor-step6/)，正式字节、恢复、验证范围与限制见[最终凭据](../../../../../Data/261006-PCG/reports/refactor-step6/step6-evidence.json)。

- release-validation-v2.json：新主候选独立重开152例、1,216路输出，对比第5步已接受指纹。旧来源不重复求值；全部旧属性、core属性及材质着色器依赖逐项核对，零失败。
- final-preview-v1.json／final-visual-review-v1.json：四个最终场景实际观察。原型／风格认证复用已有等价结果，不重复检查所有中间预览。
- promotion-v1.json：三份正式文件替换前分别建立Before-Modular恢复，并暂存准确候选；每次原子替换写入日志。正式字节与接受候选一致。
- formal-confirmation-v1.json：三份正式文件各用新进程重开12默认×8输出，完整候选矩阵按原字节复用。来源包仍可解析，Library保持。
- frozen-rebuild-v1.json／rebuild-confirmation-v1.json：在正式路径已替换、旧工具已归档后，验证冻结输入与全部编译依赖，再复用已接受的12配方原生包重新装配，保存后独立核对默认96路。

首次新验收器回放强制语法时发现JSON中的Object／Material不能直接赋给RNA插槽；已按准确ID名／类型解码并提前核对全部引用，随后完成152例验收。没有更改建筑来迎合验收，也没有跳过隐藏参数。

从零全量建图的试运行完成前两套后仍耗时较长，改用显式`build --reuse-accepted`完成本轮装配验证。复用要求三份来源字节、配方绑定、递归编译源码、Blender版本／build及已接受包SHA全部一致；不满足即拒绝。整包从已接受文件载入，保持本地资产依赖，并在新目标保存后重开验证。完整编译仍可用；这次试运行未宣称完成全量重编译，执行源码可从Git dfa4afb追溯。

已知近郊住宅强制语法的空材质、折线公寓重复端柱与接触债务保持；未知安装／净空／支承能力保持无效。数值等价证明没有扩大已有行为，不表示全部碰撞、动画／驱动或任意参数已获认证。

## 实测性能

performance-v1.json记录同机、同Blender5.2的AB／BA两轮、四个串行独立进程。每轮12默认，并分别真实改变Surface Seed、Structure Seed、Width、Depth、Floors。哈希、材质检查、渲染和保存不进入求值计时。

| 指标中位数 | 旧引擎 | 新版 | 本次耗时下降 |
|---|---:|---:|---:|
| 文件打开 | 892毫秒 | 784毫秒 | 12.2% |
| 逐配方首次求值 | 175毫秒 | 139毫秒 | 20.2% |
| 改参求值 | 67毫秒 | 63毫秒 | 6.7% |

仅每进程第一个配方是进程首次求值，其余可复用共享缓存；操作系统磁盘缓存未清空。两轮是描述性样本，不是稳定加速保证。递归定义节点39,227→45,563、组28→109，Realize980→942、Boolean6→6；定义数量不等于实际执行内核。进程峰值工作集中位数略降，但打开后的当前内存增大，不笼统声称节省内存。未额外改写既有拓扑、Realize／Boolean语义来追求数字。

## 归档边界

[归档说明](../../../../../Data/261006-PCG/archives/README.md)区分两批档案：历史预览／报告717件；源码依赖包243件。源码包保留Git434be04原目录和字节，完整恢复并在独立目录成功导入旧入口后，移出60个无活动消费者的旧工具。当前注册表绑定、文档直链及其导入依赖原位保留。

新交付凭据只绑定本轮有限输入和结果，不递归冻结以后可演进的工作流、记忆或检查器。旧凭据不改写，历史验证器在对应锚点和恢复树执行。恢复文件、旧外部来源和当前编译输入仍有维护用途；本轮关闭这次重构，不将有效资产按日期删除。

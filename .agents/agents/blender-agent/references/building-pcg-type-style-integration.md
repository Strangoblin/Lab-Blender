# 建筑 PCG：类型、风格与完整户型整合

2026-10-11，用户接受第二批固定框架与明显中层方案，授权将其整合到 `Data/261006-PCG/261006-PCG.blend`，并将原六类型平铺入口调整为类型与风格分类。本轮复用两批已接受的完整生成规则，分类只选择配方；不重新组合两批几何，也不恢复框架随机。

## 分类与扩展方法

采用 `Building Type → Style → Typology`：类型为民房、公寓、高楼，风格为英伦、东亚，户型编号属于当前类型与风格。类型与风格使用原生Menu输入，户型使用显式整数。保留稳定 `recipe_id`，新增配方时追加新ID和家族末尾户型编号，不重新分配已有身份。

这让新增英伦公寓或东亚高楼只需扩充对应家族。不能将不同屋面的墙、窗、支承等任意混合；每个末级配方仍由自己的中层组合和宿主契约控制表层。类型与风格是分类，户型是完整框架选择，随机仍只有表层与中层。

| recipe_id | 类型 | 风格 | Typology | 完整配方 | 来源组 / source_id |
|---:|---|---|---:|---|---|
| 0 | 民房 | 英伦 | 0 | 维多利亚联排 | TwoLayers / 0 |
| 1 | 民房 | 英伦 | 1 | 科茨沃尔德石屋 | TwoLayers / 1 |
| 2 | 民房 | 英伦 | 2 | 双拼民房 | Batch2 / 3 |
| 3 | 民房 | 东亚 | 0 | 京都町屋 | TwoLayers / 2 |
| 4 | 民房 | 东亚 | 1 | 日本近郊独栋 | TwoLayers / 3 |
| 5 | 民房 | 东亚 | 2 | 高低L庭院宅 | Batch2 / 0 |
| 6 | 公寓 | 英伦 | 0 | 四翼院落公寓 | Batch2 / 1 |
| 7 | 公寓 | 东亚 | 0 | L廊公寓 | Batch2 / 4 |
| 8 | 高楼 | 英伦 | 0 | 普通混凝土板楼 | TwoLayers / 4 |
| 9 | 高楼 | 英伦 | 1 | 现代板塔 | Batch2 / 5 |
| 10 | 高楼 | 东亚 | 0 | 规则幕墙高楼 | TwoLayers / 5 |
| 11 | 高楼 | 东亚 | 1 | 裙房单塔 | Batch2 / 2 |

每种风格各有3种民房、1种公寓、2种高楼。联排与町屋不为凑齐分类数量而强行归入公寓。超出家族范围的Typology取最近合法编号；请求值、实际值及fallback写入状态载体，避免静默丢失诊断。

## 接口与使用

主组 `PCG_Building_Typologies` 共11输入：`Building Type / Style / Typology / Width / Depth / Floors / Floor Height / Roof Height / Units / Surface Seed / Structure Seed`。八输出沿用 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。没有独立Frame Seed或构件开关。

改变分类不会自动改尺寸。应从 `PCG_Typology_Houses / Apartments / Towers` 复制对应米制样例，再修改基本参数与两种子。默认 `PCG_Typology_Overview` 为12配方展示总览，不宜直接用总览对象的展示缩放生成资产。Width/Depth沿用配方主域意义，檐、后翼、附件可能超出；第二批只映射到其Footprint Width/Depth，不对第一批按完整包围盒反推尺寸。

原 `PCG_Building_TwoLayers` 和新增Append的 `PCG_Building_Batch2` 均作为内部引擎保留。六个原日常样例、42个第二批Live/随机对照对象迁移到统一入口；新增12个类别样例与12个总览样例，共72个统一入口对象、20个场景。原54个手动结构对照仍使用原规则，保持参数与变换。

Hosts与原状态保留 `pcg_*` / `pcg2_*` 来源命名空间，不能假定两批字段已统一。分类字段仅在Resolved State新增 `pcg_catalog_type / style / requested_typology / typology / recipe_id / fallback / valid`；下游先读取recipe或来源schema，再解释原宿主契约。

## 实施与验收策略

[注册表与原生路由](../scripts/pcg_type_style.py)建立家族和主组；[整合](../scripts/integrate_pcg_type_style.py)只写新审核文件；[默认视图整理](../scripts/polish_pcg_type_style.py)另存r2。[独立验收](../scripts/validate_pcg_type_style.py)在保存后新进程比较分类输出与两个保留引擎，逐输出核对精确几何、材质和原语义，覆盖12默认、隔离种子、有限尺寸响应、户型越界、实际保存参数及资产签名。临时探针只存在内存，不保存。

初轮6,941项中36项失败：35项来自BMesh组件遍历编号/顺序与浮点体积累加次序，精确几何指纹一致；比较时去除仅表示遍历身份的组件ID，按实际指标排序，仅对体积采用1e-9相对/绝对容差。第二批原检查器还使用乱序集合与单精度中心累加，等价比较另以稳定顺序和双精度计算组件体积，原检查器体积仍用于已接受门槛的正体积判定。离散拓扑指标、几何指纹及材质/语义仍精确比较。另一项是已接受第二批L公寓独立附件的228组跨组件重复坐标面触发第一批的Coordinate duplicate faces策略。因此有效性分别沿用各批已接受的拓扑门槛，主体仍要求一个闭合正体积外壳；第二批独立附件逐组件检验闭合、绕序、正体积和非退化，保留接触诊断，不将其称为不存在。精确源输出比较保证路由没有增加接触或修改几何。本轮没有为消除验收策略差异而改动已接受的模型。

[渲染](../scripts/render_pcg_type_style.py)覆盖三个类别和总览的材质/灰模8图，实际观察记录绑定最终r2字节与图像哈希。[提升](../scripts/promote_pcg_type_style.py)重新同步编辑器状态，核对原状态/独立恢复、候选、保护文件、动态和视觉证据及冻结源码后复制准确字节；[正式确认](../scripts/confirm_pcg_type_style.py)另开进程只读确认正式字节、接口、保存参数、资产签名及启动视图。

第一批保护签名覆盖10场景、859个不受迁移影响对象、51组、713材质；第二批保护签名覆盖357个依赖对象、7组、155材质。第一、第二批References及Library保持原磁盘字节。整合前独立恢复为 `Data/261006-PCG/backups/261006-PCG_before-type-style_29028bfa.blend`。

## 交付记录

已正式更新 [261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend)，准确SHA-256为 `5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d`，与最终r2候选逐字节一致。整合前主文件SHA-256为 `29028bfa4b201561e5a93cdc89668daa0dab62ad631502421c8d4d14cc074b10`，保存在[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-type-style_29028bfa.blend)。

| 证据 | 实际结果与范围 |
|---|---|
| [r2目录](../../../../Data/261006-PCG/catalogs/261006-PCG-type-style-r2.catalog.json)与[冻结源码](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json) | 12配方、11输入8输出、72实时对象、20场景；7个整合脚本、同步助手及递归本地依赖共44脚本准确哈希 |
| [保存后动态验收](../../../../Data/261006-PCG/reports/261006-PCG.type-style.validation-r2.json) | 6,945／6,945通过、0失败；12默认、8输出精确源等价、两层有限种子及隔离、第二批18中层状态、尺寸、家族越界回退、迁移参数／变换、图和依赖、保护签名、Layout总览视口 |
| [8图清单](../../../../Data/261006-PCG/previews/type-style-r2/views.json)与[实际观察](../../../../Data/261006-PCG/previews/type-style-r2/visual-review.json) | 三个类别与总览×材质／灰模，审查者重新逐图实际观察最终r2，根agent补看总览材质与高楼灰模；准确图像SHA绑定，无裁切或展示遮挡 |
| [最新同步](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.preflight-final.json)与[交付凭据](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.delivery.json) | 编辑器预检通过，原状态／恢复、候选、参考／Library、源码及动态／实际观察证据核对后复制准确候选字节 |
| [独立正式重开](../../../../Data/261006-PCG/reports/261006-PCG.type-style.formal-confirmation.json) | 115／115通过、0失败，只读；准确字节、恢复、11输入8Geometry输出、72实际保存参数、原／导入签名、默认场景和活动样例、保存视口、保护及交付证据 |
| [活动目录](../../../../Data/261006-PCG/catalogs/261006-PCG.type-style.catalog.json)与[生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json) | 统一分类两层为主文件活动入口，两层恢复目录转历史来源；第二批References继续作为独立活动参考 |

正式重开没有重复准确同字节候选已通过的6,945项动态求值。旧r1失败报告及候选保留为诊断记录，本轮不删除历史资料。

2026-10-12文档收尾后离线结构检查通过：51个必需入口、96份Markdown、606条本地链接、125份Python文件，0错误。正式／恢复字节、保护文件、交付证据、44脚本冻结哈希及生命周期活动入口另行读回核对通过。

本轮验证分类和整合等价，沿用两批已有中层/表层认证；不重新认证所有历史高级模式或任意连续参数。8幅默认前斜视图只覆盖分类展示，不能替代此前随机对照24图，也不声明背侧、庭院内、全部碰撞或工程交通已经逐一观察。

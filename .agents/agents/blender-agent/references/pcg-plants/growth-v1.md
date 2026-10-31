# 四树：成长阶段与三层随机

2026-10-19。用户认可四树逆向结构后，已按[分层方案](age-randomization-plan.md)实现第一版：界面三层种子，内部主干／骨干枝／细枝／叶冠团块分层，成长在原生GN中实时求值。

2026-10-20更新：用户反馈主干随机同质化，当前升级见[主干形态族](trunk-forms-v1.md)，新增形态族与主要挂点／比例变化。本文的成长候选和证据继续作为此前准确基线，活动脚本已升级，旧源码按SHA归档。

当前候选：[PCG-Growth-v2.blend](../../../../../Data/261018-PCG-Plants/candidates/growth-v1/PCG-Growth-v2.blend)。[成长序列](../../../../../Data/261018-PCG-Plants/previews/age-randomization-v1/growth-v2/growth.png)、[分层随机与调试](../../../../../Data/261018-PCG-Plants/previews/age-randomization-v1/growth-v2/random.png)。两图四列均依次为蒙德、枫丹松、银杏、沉玉谷B；成长图四行为Growth 0.20／0.45／0.70／1.00，使用同一机位，未把幼树另行放大。

## 使用

打开 `PG_Mondstadt / PG_Fontaine_Pine / PG_Ginkgo / PG_Chenyu_B`，选择同名对象，在 `Growth Tree` 修改器调节。默认 `Growth=1`、三层 `Variation=0`，复现已确认的参考阶段。先把某层Variation调到0.3–0.6，再换该层Seed观察差异。

| 参数 | 实际行为 |
|---|---|
| Growth | 0–1相对成长阶段；0无几何，1为参考成树，不是实际年份 |
| Trunk Seed / Trunk Variation | 主导轴连续弯曲及截面粗细差异，根部固定，枝叶跟随 |
| Branch Seed / Branch Variation | 三维开角、枝长、粗细、父枝弧长挂点微移；主干决定保持 |
| Branch Density | 对固定测量枝轴容量稳定筛选，后代与叶冠一并裁除；小于1时换Branch Seed可换存活枝组合 |
| Foliage Seed / Foliage Variation | 同枝叶冠团块沿弧长重分布、团块尺度／朝向和内部轻微变化；木部保持 |
| Foliage Density / Foliage Scale | 整个语义冠团稳定删减／缩放，不拆散完整卡片或UV缝 |
| Structure View | All／Trunk／Boughs／Twigs／Foliage／Crown Groups；最后一项按冠团着色，仅供调试 |
| Show Trunk / Boughs / Twigs / Foliage | 独立隐藏各层，观察内部结构 |
| Debug View | 原独立叶部Shaded／Flat Color／Silhouette／Normals／Carrier保留 |
| Leaf Color / Smooth Normal | 默认统一叶片底色；个人GeoTree原Smooth Normal克隆保留，可开关 |

原尺寸、Source Profile和Source Shape控制继续保留。常规显示中的种子和Growth不随机改变叶色，Crown Groups的彩色仅是观察模式。

输出为 `Geometry / Skeleton Curves / Stems / Foliage / Hosts / Trunk / Boughs / Twigs / Crown Hosts / Family Instances`。Crown Hosts每冠团保留一个持久代表点；Family Instances仍为组件仿射形变前诊断，最终卡片在明确Realize边界后重建，不能用该诊断冒称最终实例性能。

## 语义配方与成长

| 配方 | 主导路径（测量轴ID） | 主干／骨干／细枝轴数 | 叶冠团块 |
|---|---|---:|---:|
| Mondstadt | 0→3 | 2／8／5 | 39 |
| Fontaine_Pine | 0 | 1／11／36 | 49 |
| Ginkgo | 0→3 | 2／12／11 | 54 |
| Chenyu_B | 0→21 | 2／11／20 | 53 |

主导路径按该资产的挂接和上升延续作解释；骨干／细枝使用测量尺寸阈值区分，均在recipe记录依据。特别是蒙德原axis0跨过主叉后还向侧方延续，轴级标签有近似，不假称为植物学真值。冠团依据同轴所有权、弧长区间、空间邻接和径向方向构建，原UV seam group始终不可拆分。见[语义图板](../../../../../Data/261018-PCG-Plants/previews/age-randomization-v1/semantic-overview.png)。

枝轴有固定的birth/end时间线。父轴到达挂点后子轴出生；按源曲线弧长截取并连续推进末端、增粗和启用后续容量，不把成树整体同比缩小。持久部件ID和各层种子决定个体差异，Growth与筛选后的Index不进入随机抽样。

叶冠在已有枝梢上逐步形成，随其生长迁移至成熟测量挂点；卡片自身在较短阶段内长成，冠团展开与整树高度分开控制。低龄另有4组明确标记的临时主梢卡片，小规模复用一个完整源卡组，Growth约0.02–0.14渐生、0.36–0.58渐退，成树阶段完全不存在。它们不参与默认参考还原，也不复制整树或完整树冠。

## 验证与观察

[独立重开报告](../../../../../Data/261018-PCG-Plants/reports/age-randomization-v1/growth-validation-v2.json)：**562／562检查通过，280快照**。成熟阶段木部、叶部和骨架与准确旧PCG-Reverse-v2比较，最大位置偏差小于1e-6场景单位；叶片UV corner、packed图集B轮廓身份及个人Smooth Normal功能图一致。

检查包含三层种子确定性和隔离、超出整体仿射的相对变化、四个成长阶段、父子出生／实际生长前沿、密度稳定性、临时幼叶退场、语义观察口和调试。沉玉UV缝在成长中最大间距约2.92e-7场景单位，无单侧删除。新验证不借用旧263项结果作为成长功能的证明。

已实际查看40张前视渲染组成的成长／随机图板和沉玉随机木部近看。v1曾出现幼冠过晚及沉玉约4.89mm接缝，v2已提前叶冠形成并修正完整卡片的统一缩放。中间版和失败证据保留供追溯，不作为当前交付。

当前是**测量容量内成长**：生长和密度改变已有轴／冠团的可用数量，不会插入新的枝条拓扑。成长参数是风格化阶段，幼冠布局仍以成熟资产推导，尤其银杏早期冠形还需要更多幼树参考校准；不承诺真实年份或可信的老树衰败。风摆、LOD、目标引擎导出与性能尚未验证。参考成树的木部分叉近似和树皮灰模限制继续存在。

## 实现与后续

新增 `growth_recipe.py / growth_native_wood.py / growth_native_foliage.py / build_growth.py`，读取器 `validate_growth.py / preview_growth.py`；既有逆向脚本和候选不回写。资产内的PGR_Registry.json保存语义、成长时间线、来源身份、默认参数及容量边界。候选的独立恢复在同目录 `recovery/`，最终身份核对见[交付证据](../../../../../Data/261018-PCG-Plants/reports/age-randomization-v1/growth-delivery-v2.json)。

下一阶段才根据人工观察补幼树结构参考，并由局部枝型及插入规则扩展分枝容量／拓扑；沿用本版持久ID和出生时序，不以整棵成品替换充当拓扑生成。

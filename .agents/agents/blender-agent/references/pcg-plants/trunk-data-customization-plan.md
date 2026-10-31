# 树干数据与物种定制随机

**当前状态（2026-10-23）：原型数据与生成接入已实现，v2完成独立重开614／614项检查和有限图像观察。** 已取得并拟合6个真实数据原型，连同3个资产骨干对照形成9条库；数据完整性检查115／115通过。实际轮廓比旧Auto收敛，赤松三个直立干原型差异仍小，不把接入成功等同于同质化已解决。观感、生成器回归与交付证据由[树干原型随机 v1](trunk-prototypes-v1.md)汇总。下方资料研究与初版计划保留为历史，不代表当前仍停留在“未拟合／未接入”的状态。

## 2026-10-20／21初始资料研究（历史记录）

2026-10-21（10月20日启动，资料目录沿用启动日期）。针对“随机功能成立，但树干缺乏观感”的反馈。本轮完成数据入口与提取方案研究；没有把外部点云、QSM或统计值写入生成器。当前[主干形态族](trunk-forms-v1.md)仍是对游戏资产测量轴作形变，形态差异扩大并不等于已得到真实物种的结构分布。

下一步应将随机改为“物种／情境 → 原型骨架 → 原型内相关变化”。先还原少量有来源的裸木，选出有观感的固定原型，再测量可变范围。普通S波、统一放大根部和任意移动主叉不应成为所有物种共用的默认审美。

## 已核实的数据入口

来源清单与实际获取状态见 [sources.json](../../../../../Data/261018-PCG-Plants/reports/trunk-data-20261020/sources.json)。已保存小型元数据与赤松说明书；下表的完整几何包均未下载。随后通过HTTP Range单独取得赤松Site1／Plot1／Tree1的[原始树干小样](../../../../../Data/261018-PCG-Plants/sources/field-trunk-sample-v1/README.md)，159,683点、约7.35MB，[获取收据](../../../../../Data/261018-PCG-Plants/reports/trunk-data-20261020/minimal-sample-receipt.json)包含许可、物种／单位证据、CRC与SHA。该小样未清洗、拟合、还原或校准随机，不代表完整原型库已入库。

| 来源 | 实际内容与许可核实 | 用途与限制 |
|---|---|---|
| [Saarinen 等：赤松干形，Zenodo 3701271](https://zenodo.org/records/3701271) | 芬兰27样地的树干TLS点，TXT列为x、y、h、treeID；3个站点ZIP约3.5／4.1／3.6 GB。API明确CC BY 4.0 | 优先校准欧洲赤松的中心线、收分与基部。已经分离树干，不含完整分叉拓扑；不同疏伐条件分组，不能直接充当开阔地老松库 |
| [Calders 等：Wytham Woods，Zenodo 7307956](https://zenodo.org/records/7307956) | 876个叶落期单树，PLY包约1.5 GB，TreeQSM v2 MAT包约39.5 GB；API明确CC BY 4.0 | 用于夏栎等阔叶骨干。先由inventory映射学名与tree_id，再选QSM和对应点云；仅按“oak”或文件编号猜物种不可接受 |
| [TreeML-Data 集合](https://springernature.figshare.com/collections/TreeML-Data_a_multidisciplinary_and_multilayer_urban_tree_dataset/6788358/1)与[结构汇总CSV项目](https://springernature.figshare.com/articles/dataset/TreeML_Data_QSM/23943072) | 集合说明含慕尼黑3,755个叶落期单树的点云、QSM、图与统计；汇总CSV项目页面明确CC0，大小24.53 MB | 适合原型筛选与城市树对照。汇总CSV不是每棵树的圆柱拓扑；全量QSM／Graph要另取对应项目并逐项确认许可。修剪与城市竞争不可与自然林样本混作一个总体 |
| [BioDiv-3DTrees 数据论文](https://www.nature.com/articles/s41597-025-06421-7)，[GROdata入口](https://doi.org/10.25625/8PB1IF) | 4,952棵、19种的TLS／ULS；3,386个阔叶QSM／图。论文已核实，数据落地页本轮访问失败，数据许可待独立核实 | 后续森林情境候选。针叶树只有点云，没有提供同等QSM；不能声称可直接取赤松QSM。应筛validQSM等标志并复核点云 |
| [CGFEL，Zenodo 17491805](https://zenodo.org/records/17491805) | 54棵橡树，QSM约647.6 MB、TLS约4.3 GB；另有圆柱CSV，API明确CC BY 4.0 | 比Wytham小的储备入口；学名须逐树核实，不能将“oak”自动写为Quercus robur |
| [HuashuTrees，Zenodo 19621699](https://zenodo.org/records/19621699) | 159棵、7种、双季318个LAS／LAZ；样例包57.9 MB，yx叶落单树包444.2 MB。本轮API未给数据许可 | 银杏方向的储备线索；yx缩写尚不能代替已核实学名。论文[页面](https://www.nature.com/articles/s41597-026-08199-8)是CC BY-NC-ND，不能拿论文许可代替数据许可或默认可改编发布；暂不进入可分发原型库 |

TreeQSM是从点云拟合层级圆柱的[工具](https://github.com/InverseTampere/TreeQSM)，并非现成的游戏网格或天然干形真值。点云遮挡、圆柱半径过估计、错误父子连接、扫描邻树与修复连线都要排除。QSM圆柱先恢复骨架、再拟合平滑连续曲线，不能直接把圆柱拼接的阶梯与凸起当树皮复制。BioDiv论文明确记录了连接修复及半径校正，因此筛选时仍需对照原点云。

## 第一批主干原型卡

先做PSYL与QROB，每个物种先选3个候选固定骨架，按林分／开阔情境分别标记；这是开发取样数量，不足以估计整个物种的概率分布。银杏等拿到许可、学名与合格裸木后补入。原有Mondstadt、Fontaine_Pine、Chenyu配方保留游戏资产身份，不能因采用某条实树曲线就直接改名为精确物种。

| 卡 | 应保留的结构 | 优先测量／限制随机的变量 |
|---|---|---|
| PSYL-Stand：欧洲赤松、林分成树 | 单主导干，冠基以上再组织主要枝轮；下部残枝另记状态 | 中心线侧向漂移随高的协方差、收分、活冠起点、枝轮高差；固定主导性，避免默认低位等势双干 |
| PSYL-Open：欧洲赤松、开阔成树 | 冠部展开，与林分直干单独成组 | 主要转折位置、冠部续接、粗侧枝角度与长度相关；现有芬兰林分数据不足以填满此卡，先补有来源多视角裸木 |
| QROB-Stand：夏栎、林分／管理树 | 长裸干与上部骨干，保留管理情境 | 主叉高度、主干长径比、续干占优比例；不与开阔橡树自由互抽 |
| QROB-Open：夏栎、开阔健康成树 | 竞争优势骨干、向上后向外展开的宽冠 | 主叉位置与子干半径比、骨干数、展开方向和冠幅联合取样；损伤／修剪另设状态，不作无缘由的折线 |
| GBIL-Standard：银杏、非柱形品种 | 主导干、长枝／短枝分工，品种分组 | 主导延续、分枝层级与主枝上升角；无数据时先沿固定原型作小幅变化，不放开泛阔叶低叉菜单 |

上表是PCG设计分组；自然样本可以有例外。赤松幼树与成树冠形不同见[OSU](https://landscapeplants.oregonstate.edu/plants/pinus-sylvestris)；夏栎开阔生长的弱顶端优势与林业整形背景见[Forest Research](https://www.forestresearch.gov.uk/tools-and-resources/tree-species-database/131559-pedunculate-oak-pok-2/)；银杏通常主导干明显但品种差别大见[OSU](https://landscapeplants.oregonstate.edu/plants/ginkgo-biloba)。这里没有给出未经测量的物种角度、频率或概率数值。

每卡至少记录：来源／授权、样本ID、学名与品种、地区、树高H、DBH、冠基、环境／修剪／损伤已知状态、点云覆盖置信度、根位置与统一朝向、正／侧／顶裸木图。几何描述包括：

- 基部半径曲线、椭圆度与基部膨大长度；树根几何与扫描地面残点分开。
- 归一化中心线C(s/H)、半径r(s)/DBH，低／中／冠内的曲率段、转折位置及连续切线。自然弯曲按实测弧长相关性提取，禁止先指定统一周期再称作物种频率。
- 第一主要分叉h/H、父子轴ID、分支级别、连续主导干、子干半径／父干半径、插入角与主枝回升／下垂曲线。
- 主干续接与侧枝的相关性；较粗／较长骨干影响冠形，不能独立抽取所有角度和粗细后才强行套冠。

## 提取与生成契约

1. 先取说明书、inventory／labels与小样；建立逐文件SHA、许可和学名映射。对于大ZIP，只有服务端支持Range并确认目标成员后才做单成员提取；不假设Zenodo预览可直接下载单树。否则只取一个必要分包，不重复取TXT和PLY。
2. QSM恢复有根无环图，检查父子距离、末梢／半径突变、方向与点云支持。以DBH／H归一化、保留根与主导路径，标记缺测段；手工修订与原测量分开留档。
3. 树干点云按高切片稳健拟合截面，沿弧长拟合带半径曲线；滤除扫描噪声但保留真实偏心／主转折。只有干点时不编造完整枝序。
4. 在相同物种／情境／拓扑原型内成组变动。首轮从最近原型抽样小范围残差；后续样本足够时才估计经验分位数、协方差或条件分布。少量样本不能支撑“物种全分布”。
5. 随机分层保留：树干Seed选Prototype ID、整体朝向及主骨干联动参数；枝系Seed在该骨干约束内调整次级枝；叶冠Seed只负责其挂点上的冠团。每层单独稳定ID，不逐点重抽整树形态。
6. 输出骨架与表面分离：有语义的曲线／半径／父子属性为数据层，曲线到网格为表面层，接头和根部处理为独立层。叶簇挂点跟骨架；表面细分不应改变随机身份、分叉高度和叶冠附着。

建议紧接下一轮交付为“6个固定裸木还原＋各自6种子受限变化”的独立TreeLab：同画幅正／侧／顶、木部灰材质、去叶、根／主叉／续干标签，与点云或有许可参考并列。先评价轮廓节奏、负空间、主叉过渡和基部重量感，再扩大随机；不以几何变化范围或检查项数量代替人工观感。

资料研究及小样获取没有修改.blend；没有声称真实干形已校准、照片已打包、QSM已清洗、数据已用于生成或六个固定原型已完成。同期[节点模块化](plant-modules-v1.md)单独交付，保留原造型，为后续数据与表面改造提供边界。

## 2026-10-21实际原型库与接入

数据入口为[library.json](../../../../../Data/261018-PCG-Plants/generated-trunk-data/prototypes-v1/library.json)，最终SHA256：`70984c769a5c6cf792194d7452e980b8a59afc13a5fdfb368b073e65786d42ff`。逐项来源、署名与单位契约见[原型库说明](../../../../../Data/261018-PCG-Plants/generated-trunk-data/prototypes-v1/README.md)，原始文件与HTTP证据见[获取及拟合报告](../../../../../Data/261018-PCG-Plants/reports/trunk-prototypes-v1/README.md)。所有外部几何均以精确HTTP 206 Range取目标ZIP成员，校验展开长度、CRC32与SHA256；包含重复／中断partial的新下载量为35,067,866字节，没有下载整GB级ZIP。

| 原型ID | 实际来源与身份 | 自动选择池 |
|---|---|---|
| PSYL-S1P1-T01 | Saarinen等，Zenodo 3701271，Site1/Plot1/Tree1树干TLS；Pinus sylvestris，CC BY 4.0 | Fontaine_Pine |
| PSYL-S1P1-T02 | 同数据集，Tree2树干TLS；Pinus sylvestris，CC BY 4.0 | Fontaine_Pine |
| PSYL-S1P1-T03 | 同数据集，Tree3树干TLS；Pinus sylvestris，CC BY 4.0 | Fontaine_Pine |
| OAK-CGFEL-B3 | Svazek, Philip，Zenodo 17491805，B3_cylinder.csv圆柱QSM；仅核实oak，CC BY 4.0 | Mondstadt、Chenyu_B |
| OAK-CGFEL-B4 | 同数据集，B4_cylinder.csv圆柱QSM；仅核实oak，CC BY 4.0 | Mondstadt、Chenyu_B |
| OAK-CGFEL-B5 | 同数据集，B5_cylinder.csv圆柱QSM；仅核实oak，CC BY 4.0 | Mondstadt、Chenyu_B |
| ASSET-Mondstadt | 用户参考资产既有逆向测量，asset_derived；不声称真实树种或外部开放数据许可 | 资产对照，默认不抽取 |
| ASSET-Ginkgo | 用户参考资产既有逆向测量，asset_derived；不是实测银杏物种校准 | Ginkgo |
| ASSET-Chenyu_B | 用户参考资产既有逆向测量，asset_derived；不声称真实树种或外部开放数据许可 | 资产对照，默认不抽取 |

因此实际自动池为**松类3个赤松、Mondstadt／Chenyu各3个橡树、银杏1个原资产主导干**。`automatic_keys`控制自动取样；`compatible_keys`只记录结构移植兼容信息，不能据此让银杏自动混入橡树。游戏配方继续保留原资产名称，不因借用真实骨干数据改名为特定植物学种。

赤松三棵来自同一林分Plot的前3个树号，未按美观挑选，也不足以估计物种总体分布。每0.25m切片稳健圆拟合，局部二次光顺，半径作非增收分；保留小幅真实漂移，不放大点云噪声成固定S波。拟合覆盖垂直跨度分别15.75／16.75／14.75m，**不是已核实整树树高**，根原点是拟合树干片段起点。树干点不含完整枝序，因此冠基、主叉、主枝角度和根几何保持未知，相关fork指标为null。

橡树只有源记录的oak身份，不能自动写为Quercus robur，也不能把初版QROB卡当作已填满。CSV给出端点、半径和order，却没有显式parentID；后段还存在孤立order=1细冠片段。本版从初始连续基部order=1段恢复有根向上路径，通过先前端点近邻推断连接，允许桥距上限为`max(0.75m, 1.5*(parentR+childR))`。B3／B4／B5实际最大桥距约0.470／0.311／0.064m。库内`quality.leader_bridges`保留原始桥端点、距离与阈值，来源对照须显示推断桥，不能把光顺结果称作实测连通木部或独立TLS真值。

显著主枝从order=2连续圆柱链恢复，同时要求长度≥拟合主导干10%、根半径≥父半径20%、到主干距离≤`max(0.15m,parentR+childR)`。这些是本轮提取规则，不是物种概率分布。`first_fork_u`为该主枝附着到平滑主干的**累计弧长投影位置**，不是高度比；B3／B4／B5分别约0.517／0.314／0.568。`opening`为根方向对主干切线的中位夹角（弧度），`bough_balance`为显著主枝总弧长／主导干弧长。原始圆柱ID、附着距离、半径和曲线均有依据留档；未知修剪、竞争情境、精确种名和独立TLS误差仍保持未知。

每项运行时取13个等累计弧长样本，并保留33点拟合曲线。`u`为弧长参数；`position_divisor_m`显式说明归一化坐标除数，`leader_arc_length_m`另存主导干物理弧长。若以单位主导干弧长映射现有配方，应使用`position * position_divisor_m / leader_arc_length_m`，不能再按高度插值或重复缩放。半径相对拟合基部半径归一化。骨架测量、派生光顺、连接推断与现有配方容量的受限迁移保持可追溯区分。

[独立数据验证](../../../../../Data/261018-PCG-Plants/reports/trunk-prototypes-v1/library-validation.json)115／115通过，覆盖源SHA／CRC、许可、采样域、物理尺度、正半径与单调收分、自动池和直接回查原始CSV的桥端点。该检查不替代视觉验收，也不证明QSM分叉是真值。本轮完整生成器、裸木／整树对照与最终交付状态以[树干原型随机 v1](trunk-prototypes-v1.md)为准；初版计划中的完整野外原型拓扑、物种协方差和开阔老树样本库尚未完成。

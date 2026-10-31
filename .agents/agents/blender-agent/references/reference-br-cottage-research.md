---
name: reference-br-cottage-research
description: Arlington Row 外观依据、外部模型候选审查与原创 Cotswold 特征原型
last_updated: 2026-10-07
prototype_id: BR_COTSWOLD_COTTAGE
status: original-feature-reconstruction
---

# Cotswold 石屋参考原型

## 依据与范围

本原型依据真实建筑资料建立外观特征研究模型。它不是 Arlington Row 某一门牌的逐尺寸复刻：9.0m 面宽、5.5m 主体深度、3.25m 檐高、6.18m 屋脊、后附翼尺寸均为制作估算；背面附翼的位置和大小是设计推论。无室内房间和内部楼板。

2026-10-06 已打开并阅读 [Historic England：Arlington Row，1155677](https://historicengland.org.uk/listing/the-list/list-entry/1155677)。从正式记录提炼：石灰石墙与石板屋顶；早期部分低檐、一层加阁楼；尺寸不一的檐口山墙；内凹 casement 窗与部分 hoodmould；木板门与过梁；屋脊烟囱；后方山墙附屋。

已打开 [National Trust：1 Arlington Row](https://www.nationaltrust.org.uk/holidays/cotswolds-gloucestershire/1-arlington-row)，并实际下载、查看该页的[排屋外观照片](https://nt.global.ssl.fastly.net/binaries/content/gallery/website/holidays/library/cotswolds-gloucestershire/1-arlington-row/1-arlington-row---other-houses-on-the-row.jpg)。照片用于确认短石板檐、粗石墙面、较重的窗边与石压顶，以及山墙和烟囱在长屋面中的节奏。图片只在临时目录用于观察，未嵌入资产、未作为贴图复制。

## 外部模型候选的质量审查边界

| 候选 | 实际检查层级 | 结果 |
|---|---|---|
| [el_cerilla：Cotswolds cottage rural collection kit](https://sketchfab.com/3d-models/cotswolds-cottage-rural-collection-kit-717d82aacbdf455593e106139eb493a7) | 搜索结果的模型标题、商店标记；直接页面请求返回 403 | 搜索结果显示付费模型；未购买，未取得网格，无拓扑或尺寸质量结论 |
| [Tom Pauwaert：English Cottage Diorama](https://sketchfab.com/3d-models/1ggp03-tom-pauwaert-english-cottage-diorama-36d26d2446be49e28e3ecabe7d9a690e) | 搜索结果标注 Download Free；直接页面请求返回 403 | 未能取得可直接审查的二进制，也未确认当前下载条件；不宣称其网格适合 PCG |

没有获得可供本轮实际检查且可以直接采用的外部网格，因此按用户授权创建原创特征模型。没有登录、付款或接受下载条款；模型未复制第三方网格。

## 建模实现与后续提炼

[reference_br_cottage.py](../scripts/reference_br_cottage.py) 提供 `build(collection, materials, origin)`，只创建数据，不加载或保存 `.blend`。

| 结构 | 本原型的表达 | PCG 候选 |
|---|---|---|
| 主体 | 长面宽、低檐、陡坡阁楼；主体、两个大小不一的檐口山墙及后附翼先合成单一封闭外壳 | 面宽／檐高／屋脊关系、附翼宿主 |
| 屋顶 | 主屋面边界在檐口山墙和后附翼的位置重新生成；屋面未留在突出结构后面；石板分层从檐口向屋脊变小 | 檐口山墙替换面片、交屋顶谷线、石板分层规则 |
| 窗门 | 小 casement 凹窗、石窗台和 hoodmould、少量铅条分格；偏置木板入口与石台阶 | 宿主窗框／窗边组合、入口配方 |
| 烟囱 | 两个尺寸不同的石烟囱沿屋脊组织；冠部封闭，以暗色表示开口 | 屋脊烟囱与单元关系 |
| 砌石 | 正面采用浅层不规则石块概括；不是原建筑逐石复制 | 灰模可读的粗砌石表达，可在统一精细度阶段改用材质 |
| 排水 | 短檐沟在檐口山墙处中断，落水管放在角部 | 屋面边界和禁放区关系 |

几何组件分别标记 `prototype_id`、`ref_part` 与 `geometry_role`。主体是 `shell`，屋面、窗框、面对石和设备是独立闭合 `attachment`；附件与宿主有意嵌接，不能将这一原型中的全部组件直接焊成一个网格。门窗先切浅凹槽并保留封闭底面，玻璃或门板置于凹槽内，不通向室内。

## 验证证据与限制

独立 Blender 5.2 factory-background 创建测试已通过。13 个网格逐对象检查：非流形边 0、面积退化面 0、体积为正。已渲染并观察正面和背面，确认不等大的檐口山墙、短檐、石窗边、屋脊烟囱和后翼谷线均可见；修正了初版石板边缘叠片，以及后翼处多实体布尔导致的屋面丢失，最终屋面使用解析边界生成。

2026-10-07 重新打开最终 `Data/261006-PCG/references/261006-PCG-References.blend`，四原型独立验证 **368/368 项通过**，包含本原型的 13 个网格。逐连通实体体积为正，主体只有一个连通外壳，主体位置重复面 0。附件中有 **62 对坐标重合面**，来自石板/石块分片和屋脊两坡等闭合实体的内部接触面；已在验证 JSON 中报告，不作为主体表面重复。当前参考模型允许这些实体接触，后续变成 PCG 构件时需合成连续实体或明确保留接触接口，不能宣称全模型零重合面。

已实际查看最终的 [材质正视预览](../../../../Data/261006-PCG/previews/references/BR_COTSWOLD_COTTAGE_material.png)、[灰模预览](../../../../Data/261006-PCG/previews/references/BR_COTSWOLD_COTTAGE_gray.png) 和背面预览；低檐长体量、不等宽山墙、石窗边、屋脊烟囱、后翼谷线均可读。全体量相机主要用于观察比例；背面灰模的细窗框对比较弱，不影响屋顶/附翼结构读取。

这些检查证明模型可作为外观与部位提炼原型，不证明它是测绘复原，也不证明这些特征代表全部英伦乡间住宅。它还没有加入现有 PCG 参数接口；未来需重新建立可变宽、高与接口边界，并把重复面检查、连接关系和风格保留作为参数化验收项。

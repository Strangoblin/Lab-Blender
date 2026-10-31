# 第二批公寓参考与原创原型

日期：2026-10-11。用于 `261011-PCG-References`；实现见 [reference_batch2_apartments.py](../scripts/reference_batch2_apartments.py)。本批先固定完整构图与通达关系，后续再提炼专属配方。尺寸均为原创米制估算；没有下载或复制第三方模型，没有声称复刻具体建筑的完整测绘形态。

## 英伦街区院落公寓

类型 ID：`BR_COURTYARD_APARTMENT`；函数：`build_courtyard(collection, materials, origin)`。

| 来源 | 已确认依据 | 采用内容及边界 |
|---|---|---|
| [Historic England：Westminster Palace Gardens，1292286](https://historicengland.org.uk/listing/the-list/list-entry/1292286) | 官方条目记载红砖公寓、中央院落、中央车行拱连接院落、石材与陶土饰面、板岩屋面 | 街面—贯通穿堂—院落的空间关系；不移植其八层高度、三开间两层拱与文艺复兴装饰立面 |
| [London Picture Archive：Westminster Palace Gardens 院落，记录 125735](https://www.londonpicturearchive.org.uk/view-item?i=127963) | 图档说明确认从 Artillery Row 入口向东看入院落；图像下载访问失败，本轮只核对文字与目录信息 | 支持真实贯通入口关系；不作为已经观察的完整院面照片 |
| [Historic England：Glamis Place Peabody 西栋，1246619](https://historicengland.org.uk/listing/the-list/list-entry/1246619) | 官方条目记载四栋围矩形院落、重复窗列、木框竖滑窗、腰线、四坡板岩顶、砖烟囱与原后楼梯空间 | 提炼普通住居开间、屋顶与烟囱关系；四栋分离围合不能直接证明连续回字主体，连续主体由 Westminster Palace Gardens 关系支持 |
| [Peabody：Clerkenwell](https://www.peabodygroup.org.uk/about-us/our-history/our-estate-history/clerkenwell/) | 官方历史说明八栋围中央院落；已下载并观察官网正面历史照片 | 照片能看到竖向重复窗列、横向腰线、入口层与中央强调；照片没有提供完整背面或尺寸 |
| [Peabody：Rosendale Road](https://www.peabodygroup.org.uk/about-us/our-history/our-estate-history/rosendale-road/) | 官方历史文字确认普通公寓栋使用红砖；官网旧照实际展示小屋街，不据此推断公寓几何 | 仅补充红砖的类型依据；旧照不列入活动公寓图源 |

本轮实际观察的英伦源图：`Data/261006-PCG/sources/batch2-apartments/peabody-clerkenwell.jpg`，来源为 [Peabody 官网图片](https://www.peabodygroup.org.uk/media/pgtoedrw/clerkenwell.jpg?height=280&rmode=max&width=498)。历史照片只支持可见特征；连续四翼、院面服务窗、首层单跨拱和栽植位置均为原创适配。

固定原型主体 28 × 24 m、四层、层高 3.15 m、主体高 12.8 m；院洞 14 × 10 m；贯通穿堂净宽 3.4 m、起拱高 2.35 m、拱顶 3.5 m；屋脊 15.1 m、烟囱顶约 16.938 m。完整几何包围盒约 `[-14.38,-12.38,0]` 至 `[14.38,12.38,16.938]`。前面朝 `-Y`。

主体以占据域的联合边界建立一个连续院落壳，四翼交接处不保留内接面。穿堂由缺失的首层占据域留下真实空隙，另建拱上墙与拱券；玻璃或黑色门片不跨过通道。四翼屋顶是一个连续闭合环状屋面，中间保留院洞，避免四个互相穿插的独立坡屋顶。

街面保留长列竖滑窗、浅石窗边与砖/石腰线；院面开口更小，入口及楼梯宿主以竖向窗列和成对砖墩表达。烟囱跟随翼部屋脊，雨水管落在宿主立面。院内铺装、少量花台和入口轴构成完整外观，没有室内楼板或家具。

未来适配约束：

- 单独增加院落公寓 Building Type；种子不将直板楼变为回字楼。
- 先确定院宽、翼厚、层高/层数及入口轴，再分派街面、院面、转角和核心宿主。
- 入口通道须先占用三维净空，所有窗、柱、腰线、装饰与屋面规则之后生成。
- 屋顶环、转角檐线和烟囱宿主作为整栋约束；部件变化不能破坏连续边界。
- 宽深与开间的后续区间仍需视觉推敲；本批固定尺寸不代表已验证的随机上下界。

## 日本开放走廊折线板式公寓

类型 ID：`EA_JP_DOGLEG_APARTMENT`；函数：`build_dogleg(collection, materials, origin)`。

| 来源 | 已确认依据 | 采用内容及边界 |
|---|---|---|
| [UR：60 年住居建设，调查研究期报 162，2016](https://www.ur-net.go.jp/lab/kiho162/162-06.pdf) | 机构研究资料讨论重复住户、片廊下型及住栋形式 | 普通住宅的入口廊道/居住阳台角色划分；没有把其他复杂住栋类型当作本模型的测绘平面 |
| [UR まちとくらしのミュージアム：Lab 41](https://akabanemuseum.ur-net.go.jp/museumguide/) | 官网明确其为普通五层板状楼梯室型，并说明南向住栋和南侧阳台；已观察官方外观照 | 重复阳台、实体端部、简洁墙色和水平楼层节奏；Lab 41 是楼梯室型，不能宣称它本身是片廊下或 L 形楼 |
| [Key Operation：Fudomae Voids，2020](https://www.keyoperation.com/en/archives/projects/fudomae-voids/) | 建筑师说明两栋之间的开放廊道和楼梯连接各层；已观察官方轴测、首层通道和中央空隙照片 | 提炼实际室外通道、入口设施、开放竖向空隙的关系；不用六个切角、狭深特殊场地、猫居住设计或原建筑外形 |

本轮实际观察并保留的源图：

- `Data/261006-PCG/sources/batch2-apartments/ur-lab41-exterior.jpg`：来自 [UR 官方 Lab 41 外观照](https://akabanemuseum.ur-net.go.jp/img/museumguide/mg_cornerphoto01_pc.jpg)，可见凸出的重复阳台、栏杆、竖向留白及平顶檐线。
- `Data/261006-PCG/sources/batch2-apartments/fudomae-ground-passage.jpg`：来自 [建筑师官网首层通道照](https://www.keyoperation.com/wp/wp-content/uploads/2020/09/8_Z711245-1.jpg)，可见真实通道净空、入口侧的信箱/对讲、通道对外通达。
- `Data/261006-PCG/sources/batch2-apartments/fudomae-central-void.jpg`：来自 [建筑师官网中央空隙照](https://www.keyoperation.com/wp/wp-content/uploads/2020/09/14_Z711379-1.jpg)，可见垂直开口、分层入口与管线；这是空隙照片，不是楼梯照片。
- `Data/261006-PCG/sources/batch2-apartments/fudomae-axonometric.jpg`：来自 [建筑师官方轴测](https://www.keyoperation.com/wp/wp-content/uploads/2020/09/axonometrichigh-1.jpg)，可观察体量、首层室外路径及开放连接关系；没有复制其室内平面。

固定原型为 26 × 18 m 的 L 形主体：主翼深 6 m、端翼深 6 m、端部回转延长 12 m；四层、层高 3.1 m、主体高 12.6 m、女儿墙顶 13.41 m。开放廊道宽 1.4 m，阳台外挑 1.35 m；完整附件包围盒约 `[-13.12,-8.3875,0]` 至 `[14.3875,11.12,13.41]`。L 平面、所有尺寸、背面服务开口、内角连接、楼梯位置与浅色材料组合是原创适配；所列来源没有提供这个 L 形模型的原始完整平面。

廊道沿内角连续转弯，居住阳台分别转至南面和东面；入口门/高位服务窗沿共用廊道，滑门/分户隔板沿居住阳台，端墙和内角核心保留实体区。外楼梯各平台与廊道楼面同标高，楼梯入口打断外侧栏杆而不封闭通行线。每层 18 个踏步对应层高 3.1 m，踏步高约 0.1722 m、踏面 0.28 m；没有将楼梯独立悬挂在无宿主门的墙上。平屋面与女儿墙只沿暴露的 L 边界延续。

未来适配约束：

- 增加独立折线板式公寓类型，先固定翼向、开间与内角核心，再作同语法内变化。
- 起点采用当前四层固定构图；随机范围建立在多个可比普通板式/折线实例的后续检查上。
- 将廊道、楼梯、入口、护栏缺口一起解算；只改变长宽高或临时拼接两翼不足以保证可达。
- 阳台隔板和设备只进入住户宿主，绝不进入廊道净线；端墙/核心的留白不能被均匀铺窗抹除。
- 表层同族变化应晚于楼层、翼向、入口和阳台关系确定；不得由一个 seed 跨成回字或裙房塔。

## 已执行的局部几何检查

后台使用 factory 新场景，仅构建此模块，不打开或保存用户 `.blend`。两类均为 10 个部件、一个主体 shell；BR 主体 207 个封闭开口、EA 主体 108 个封闭开口。主体边界检查均为 0 边界边/非流形边；BR 环状屋面及拱上墙也闭合。全体部件合并 BVH 的 11 条通道、院洞、阳台门/平台与主体探针全部符合预期。

整合首轮检查发现拱券装饰的 32 个棱柱面朝向反转；现仅反转该附件面的序列。独立重建后该附件 36 个组件全部具有正有向体积（最小约 0.010775 m³）。该修复不改变通道或外形。后续视觉审查补齐日式外楼梯每层中间平台两侧约 0.9 m 的护栏，后缘和侧缘均有保护，正面的两个梯口保持开放。最终保存后验证、预览观察和批次整体报告由主集成脚本负责；这些局部机械检查不能替代建筑视觉验收。

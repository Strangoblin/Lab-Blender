# 第二批高楼完整外观原型研究

日期：2026-10-11。配套实现：[reference_batch2_towers.py](../scripts/reference_batch2_towers.py)。这里只建立固定的原创外观原型，供第二批 `261011-PCG-References` 实验使用；不修改已有 PCG，也不建立新的随机拓扑规则。

## 参考选择与实际观察

参考按可重复的开间、主体与服务核心关系、完整基座、可提炼屋面设备域筛选。著名建筑的身份不等同于不可程序化；使用的是跨实例出现的建筑语法，独特悬挑机房、独立桥塔和雕塑性塔冠均不移植。

| 类型 | 来源与阅读状态 | 可采用依据 | 不迁移的内容 |
|---|---|---|---|
| 东亚现代裙房单塔 | [IMA：Toranomon Hills Business Tower](https://imae.co.jp/en/works/toranomon-hills-business-tower)，已读设计师说明并实际观察官方全景照片 | 水平深檐、清楚的低层商业基座、塔身与基座尺度区别 | 精确36层规模、原建筑完整开发区组织、相邻Mori Tower造型 |
| 东亚现代裙房单塔 | [KKAA：NonoAoyama](https://kkaa.co.jp/en/project/kita-aoyama-3-chome-district-town-development-project/)，已读设计师说明并实际观察官方照片 | 单塔与人尺度低层组织、裙房木格栅、上部有序开间 | 原裙房的折面倾斜屋顶与绿化场地；不把其完整造型用于本办公原型 |
| 英伦近现代板式高楼 | [Historic England：Glenkerry House，1427917](https://historicengland.org.uk/listing/the-list/list-entry/1427917?section=official-list-entry)，已读正式列名正文；[住宅协会官方图库](https://www.glenkerry.org.uk/gallery/glenkerry-house)已实际观察外观照片 | 薄板楼、附着于端部的直角服务核心、成组深窗、浅阳台、混凝土水平带 | 原建筑精确尺寸、内部跃层组织、顶部悬挑锅炉房 |
| 英伦近现代板式高楼 | [Historic England：Balfron Tower，1334931](https://historicengland.org.uk/listing/the-list/list-entry/1334931?section=official-list-entry)，已读正式列名正文，本轮未单独观察该建筑照片 | 重复开间与每三层组织的立面节奏，仅为同族语法交叉参考 | 原独立服务塔、连接桥和标志性塔冠 |

### 已下载并通过 view_image 实际观察的图片

这些图片只用于本地研究，未转为建筑贴图、未嵌入模型，也未据此声明图片再分发授权。存放目录为 `Data/261006-PCG/sources/batch2-towers/`。

| 本地文件 | 原始地址 | SHA256 |
|---|---|---|
| `ima-toranomon-business-tower.jpg` | [IMA官方全景](https://imae.co.jp/wp-content/uploads/2020/01/w_toranomon-btower-1-scaled.jpg) | `3aef85fc3610e84e26da90c4cebba7658147f418b11d1bf0aaaf1b0365b32681` |
| `kkaa-nonoaoyama.jpg` | [KKAA官方照片](https://kkaa.co.jp/img/2026/02/ebe23f7b557f1f81e4fc405ae0013aaa.jpg) | `b9dec0f655d6f9fb3d0fc6dfc3c377d828db2740c4778968634bbc135c82d597` |
| `glenkerry-association-homepage.jpg` | [住宅协会首页图片](https://images.squarespace-cdn.com/content/v1/5eac20050ccbc56fb1cbba4b/1588694034953-RADO1A5DBTF4OIRAF3QD/homepage1.jpg) | `38ba50292970997df41e732f0cf4bcea1d80735be76a303ba69172e2783e1950` |
| `glenkerry-gallery-20170925.jpg` | [住宅协会图库照片](https://images.squarespace-cdn.com/content/v1/5eac20050ccbc56fb1cbba4b/1588700672514-EK83J4QKWTWKYOD809A1/20170925_133033.jpg) | `f4b03a8abcafd63b9962d2c9d721806c248d84759bf7a7c0755f15cf572b1aaf` |

实际观察可读出 IMA 高楼水平檐线与多级低层体量；NonoAoyama 的窄塔、规则阳台与低层格栅；Glenkerry 图库中的板楼、端部服务核心和连续水平带。原型取其共同组织关系，不把照片里的独特屋顶、邻楼或场地视作通用部件。Historic England 图片直接下载受站点访问限制，未存入假图片，改用住宅协会官方图片。

## EA_PODIUM_SINGLE_TOWER：东亚现代裙房单塔

入口函数 `build_podium_tower(collection, materials, origin=(0, 0, 0))`。这是吸收上述来源共同组织关系的原创办公型原型，并非 NonoAoyama 住宅或虎之门测绘复刻。

| 部分 | 本轮估算尺寸与组织 |
|---|---|
| 裙房 | 32 × 24 m，2个宽开间层，主体至8.4 m |
| 塔身 | 19 × 13 m，14个3.2 m标准层，主体至53.2 m |
| 塔身位置 | 塔前缘Y=-4 m，裙房前缘Y=-12 m；前方形成8 m退台。左右均完全位于裙房内 |
| 后部服务脊 | 4.2 × 1.4 m，与塔身直接相连，控制设备和屋面通道 |
| 屋面通道 | 6.2 × 5.2 m屋顶房，最高55.55 m，实际凹入入口 |
| 檐线 | 标准层标高统一，四侧转角连续的深水平檐线，局部成对竖向立柱 |
| 裙房地面入口 | 实际凹槽门、宽雨棚、与开间边界对齐的落地支承柱 |
| 屋面 | 裙房退台有护栏、花池与座凳；塔顶设备分为两区，设备屏留出通道 |

来源特征是水平檐线、人尺度商业裙房和单塔主体关系。上述全部尺寸、办公开间、正交屋面、背面、服务脊、设备屏、花池、支承和维护路径均为本轮原创推断，并不代表源建筑实测构造。

提炼时先固定「裙房支承单塔—塔身完全后退—裙房宽开间—塔身细开间—水平檐—克制屏冠」配方。底层可在这套组织内改变裙房/塔占比、退台方向与塔身位置，不能在相同类型内切换为多塔、L形、回字形。中层的檐线、成对竖向分节、塔冠和裙房雨棚需成组兼容。表层才选择窗框、格栅材质或设备样式。

## BR_MODERNIST_SLAB_TOWER：英伦近现代板式高楼

入口函数 `build_slab_tower(collection, materials, origin=(0, 0, 0))`。主参考为 Glenkerry 的普通板楼配方，同族 Balfron 只帮助判断节奏；不会生成其独立桥塔或悬挑锅炉房。

| 部分 | 本轮估算尺寸与组织 |
|---|---|
| 主板楼 | 30 × 10.5 m，共16层：首层3.8 m，15个住宅层各3 m；主屋顶48.8 m |
| 主要核心 | 4.5 × 4.25 m，直角附着于主板楼右后端，自地面完整升至52.4 m |
| 次梯核心 | 左后端窄幅完整附着核心，区分主核心与次要竖向通道 |
| 主要立面 | 8个成对住宅开间，交替浅阳台与深窗，横向混凝土檐带与分组竖向墙线 |
| 端面/核心 | 窄竖窗节奏，避免套用宽住宅窗；服务核心入口实际凹入 |
| 后立面 | 每三个标准层有一次连续低浅的廊带，与支承斜撑对应 |
| 屋面 | 主板楼女儿墙、低设备组、屋面通道和较高服务核心共同构成平顶轮廓 |

来源依据是薄板体量、端部直角核心、成组窗、浅阳台和三层分组。精确层数、各尺寸、首层入口、背面部件、阳台分格、设备和支承构造是原创估算。后立面廊带表达外观节奏，闭合外壳后方不生成真实走廊或跃层房间。

提炼时将「薄板楼—全高附着核心—成对居住开间—交替浅阳台—三层后廊节奏」保为完整配方。阳台门、阳台板、侧挡、栏板共用同一楼层标高和宿主。核心窗另有窄窗族，不参与住宅开间随机。新L形高楼或裙房塔应另开类型，不在本类型内强行变形。若楼层数量不为三的倍数，需要事先定义顶部余层配方。

## 几何实施与本地检查

两函数返回 `{root, objects, metadata}`；metadata 含来源、估算尺寸、关系、部位、适配限制、scope 和 root 局部米制 `geometry_probes`。材质键为 `wall/roof/trim/wood/metal/glass/door/base/secondarywall`，复用现有 `Study`、`MeshBuilder` 和凹槽外壳工具，无导入第三方网格。

主体由相交轴向体量合并后的暴露边界构成，交接面不重复发面，门窗用真实凹槽闭合玻璃/门片替换墙面。屋面通道并入同一占据域；其余部件是独立封闭体组合，允许部件与宿主合理嵌合，不将所有附件强行布尔合并。不生成室内、满体积网格、内部楼板或房间。

独立 factory 后台构造的本地结果：东亚6个网格、英伦7个网格全部非流形边0、退化面0，全部网格有正体积；两类各5个BVH探针检查通过。东亚探针检查退台上方净空、塔身侧面、裙房屋面支承、屋顶通道和设备落地面；英伦检查板楼、附着全高核心、主要入口、设备屋面支承和板楼外侧净空。

检查曾发现英伦后立面一个窗越过次梯核心交接面，已在生成规则中限定整个窗宽必须落入暴露宿主后重测闭合。首层踢脚线已避开入口门宽。机械检查只证明几何与局部宿主条件，不等同于视觉构图或未来PCG随机验收；整体展示由批次场景组装、独立保存重开和材质/灰模渲染另行完成。

# 英格兰维多利亚联排住宅参考研究

研究日期：2026-10-06。结果为原创的建筑特征研究灰模，`BR_VICTORIAN_TERRACE`；未导入第三方几何，不宣称是某地址的测绘复刻。三个连排单元由一个连续外壳组成，凸窗属于真实外轮廓；窗、门以凹入封口面替换墙面。

## 现实参考与证据

- [Historic England：Bawdale Road 17号前方的晚期维多利亚联排住宅](https://historicengland.org.uk/images-books/photos/item/EFC01/01/05/032/24894)，档案 `EFC01/01/05/032/24894`，地点 East Dulwich，拍摄者 Gillian Darley。官方题名明确说明两层凸窗与联排类型；归档照片日期为1980–2010。页面可读取，图片 URL 可由网页检索打开，但本地下载受到网站请求限制，**未将该照片声称为本地已完成目测的尺寸依据**。
- [London Picture Archive：34–36 Bromar Road，East Dulwich](https://www.londonpicturearchive.org.uk/view-item?i=56614)。检索记录描述上下两层凸窗、门头与窗周石饰、小前庭、低墙和铁栏。正文直接访问返回403，因此仅作为有明确出处的辅助文字参考，不声称完整查看照片。
- [Brent Council：Queen’s Park Conservation Area Design Guide](https://democracy.brent.gov.uk/documents/s14308/Queens%20Park%20Design%20Guide%20-%20Appendix2.pdf)。32页官方 PDF 的文字可以读取：建筑群常见二至三层；原始木窗包括平开与推拉窗，开口应保持凹入深度；原始门廊／入口凹槽、屋顶与烟囱及前庭边界共同形成街区特征。此来源用于组合关系，不把不同街道当作同一栋建筑。

原型采用两层窄单元、叠置三面斜角凸窗、偏置入口与门上亮窗、纵向推拉窗、沿街连续石板屋脊、单元边界烟囱、凸窗／檐口线脚、低墙前庭和铁栏。宽5m、深9m、檐高6.35m、屋脊8.32m、凸窗伸出0.85m全部是研究估算，**没有测绘依据**。清楚表达类型特征优先于精确尺度。

## 已搜索模型的质量与获取检查

| 候选 | 实际检查范围 | 判断 |
|---|---|---|
| [Low poly Victorian terrace](https://downloadfree3d.com/3d-models/architecture/house/low-poly-victorian-terrace/)，作者 njakeman | 网页列为 Brighton 1880–1900、`.blend`、830KB；存在可直接获取的 ZIP 链接。镜像页面未列出明确许可证 | 几何未经本研究模块验证；交由主任务下载审查。未作为原型几何来源 |
| [Marathon OS：Willesden Lane terrace](https://marathon-os.com/library/3d-model-of-victorian-terraced-houses-on-6980db2da96c6aa4270c14aa) | 页面自报 STEP、10,752面、14,424点、0实体、36.03×13×17.83m，提供免费原生格式按钮；未找到无需登录的公开文件链接或明确复用许可证 | 页面元数据不足以证明模型质量；0实体也不能单独判坏，需实际导入审查。未下载，未入库 |
| [Sketchfab：Victorian house，massive-graphisme](https://sketchfab.com/3d-models/victorian-house-dbb02bf8f5ed4851b05dd97a1784a1fb) | 搜索结果列为可下载；直接页面返回403 | 仅发现候选，不声称验证几何／授权 |
| [BlendSwap：Victorian Style House](https://blendswap.com/blend/12687) | 搜索结果的作者说明称 CC0；页面读取超时 | 尚未确认几何是否适合英格兰联排，未下载 |

因此新建可解释的原创参考原型。现有候选并未被断言为不存在或质量差，只是当前未获得足够可验证的几何／来源条件。

## 排除了一项看似适合的参考

[Vorbild：1388 Roof terrace W11](https://vorbild.co.uk/project/1388-roof-terrace-w11/)的正文称两层红砖凸窗住宅。本地获取并实际查看其 `001.avif` 照片后，看到的是多层奶油色灰泥豪华联排、上部栏杆与复杂古典构件，和正文不一致。这项来源被排除为本原型的几何参考。可见网页文案也需要与照片核对。

## 提炼方向

| 构件／关系 | 后续PCG规则 |
|---|---|
| 窄单元与偏置入口 | 重复单元时保留凸窗／入口的左右关系，允许明确的镜像配方 |
| 两层凸窗 | 主体外轮廓必须伸出，窗位按三面分别取样；不能把凸窗浮贴在完整墙面上 |
| 烟囱 | 绑定单元边界与屋脊接触，不在屋面随机撒点 |
| 推拉窗 | 纵向比例、凹入开口、水平中梃、石窗台与门窗线脚形成一组配方 |
| 前庭 | 先保留门到庭院门的路径，再生成低墙、门柱和铁栏 |
| 连续檐线 | 屋顶、檐口与凸窗帽顶按同一联排系统组织 |

模型为结构研究，不新增房间、内墙、家具或细碎材质雕刻。主要形体与开口在灰模中可读。未把规则接入现有 PCG 主网格；原型验证后再进行提炼与参数范围设计。

## 本地几何与灰模检查

`reference_br_terrace.build()` 已在 Blender 5.2.0 LTS 的独立 factory-background 进程执行。连续外壳为860顶点、800面，39处凹入封口开口（33窗、3门、3门上亮窗），3个真实轮廓凸窗。8个语义网格对象均为闭合组件：无非流形边、无退化面，体积为正；附件允许多个独立闭合组件接触／相交，不作跨部件全局焊接。

另行渲染了统一灰材质斜前视图并实际查看：叠置凸窗、偏置门、连续檐口与屋顶、四组烟囱、前庭低墙和铁栏无需色彩即可辨认。该检查验证新建模型的结构与可读性；不代表已经验证下载候选，也不代表与某地址的精确尺寸吻合。最终保存后的独立读取检查由主任务统一执行。

# ToonHair · 程序化发型

[正式文件 ToonHair.blend](../ToonHair.blend) · [编辑](workflow/README.md) · [节点](memory/README.md) · [验证](output/README.md) · [参考来源](reference/README.md)

后续直接更新 ToonHair.blend。原 A/B 场景已升为正式文件。上排 Pelica，下排 Chen，每行依次为 REF 原资产、A 基础扫掠、B 独立束与合纵束。每组仍由两个曲线物体与独立原网格组成。

B 列按原资产重新生成两套发型。Chen 有 44 根刘海和 28 根双马尾引导线，Pelica 有 35 根刘海和 47 根长发引导线，另保留各区主流线。每套仍只用两个曲线物体。后续继续按[内、中、外层逐步铺设曲线](workflow/README.md#layering)。

![侧面近景，左为原资产，中为上版 B，右为当前 B](output/Rebuild/Side.png)

[反侧](output/Rebuild/Reverse.png) · [正面](output/Rebuild/Front.png) · [整头](output/Rebuild/ToonHair-AB.png) · [分层](output/Rebuild/ToonHair-AB-Layers.png) · [发区](output/Rebuild/ToonHair-AB-Regions.png) · [七视角验收与局限](output/Rebuild/README.md)

打开后按 Tab，预选 Chen 右列前刘海的第 3 组。五条曲线共用发根，点属性「分离」控制四条缝。第 4 组为三束。[查看开缝](output/Rebuild/ToonHair-Joins.png)

## 历史文件

[重建前](reference/ToonHair-BeforeRebuild.blend) · [重排前](reference/ToonHair-BeforeAvoidance.blend) · [分层避让记录](output/README.md)

[合纵迁移前](reference/ToonHair-AB-BeforeJoin.blend) · [合并曲线物体前](reference/ToonHair-AB-BeforeCompact.blend) · [初版单束原型](reference/ToonHair-Prototype.blend)

## 单束实验与初版整头

[打开初版原型](reference/ToonHair-Prototype.blend) · [编辑与复查](workflow/README.md) · [节点设计](memory/README.md) · [参考来源](reference/README.md) · [验证记录](output/README.md)

![刘海、鬓发、后发与独立发束](output/ToonHair-Views.png)

打开后进入 **Hair**，默认选中 **ToonHair · 刘海**。按 Tab 编辑引导线。切到 **Geometry Nodes** 可查看共用的 `ToonHair · 曲线发型`，在节点编辑器按 Home 看全图。F12 输出[造型预览](output/ToonHair-Preview.png)。

| 想调整的内容 | 操作 |
| --- | --- |
| 先试一束 | 展开集合 02，打开 `单束 · S 弯` 的眼睛，选中并按小键盘 . 聚焦 |
| 走向与粗细 | 移动贝塞尔控制点和手柄。左右手柄端点越远，基础宽度越大。倾斜可转动截面 |
| 只改变宽度倍率或扁平度 | 编辑点域颜色 `束控色`。R 为宽度倍率的输入，0.5 为原宽。G 越大越扁 |
| 更换截面 | 展开集合 03，显示 `截面 · 偏脊叶形`。进入编辑模式，从顶视图调整 XY 闭合边环 |
| 比较局部融合 | 在刘海修改器切换 **局部并集**。默认前两束 B 为 1，交叠处融合，分开的梢端保留 |
| 查看内层 | 隐藏 `内层 · 发根衬底` 或集合 04 的静态头模 |

发型按刘海、鬓发、后发、游丝分成四个曲线对象，合计 34 根引导线。独立样件和发型共用截面，修改截面会同时影响两者。需要单独试形时，复制截面并在样件修改器里指定副本。

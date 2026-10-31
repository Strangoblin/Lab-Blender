# 三层世界空间手绘曲线

2026-10-24。用户要求树干、树杈、树枝三个层级各对应一个Curve物体，每物体内可自由新增多条曲线。现有 `PCG-Handdrawn-Curves.blend` 原位升级；随机实验v2未改。核心节点由OpenCode制作，主agent修正API与查询逻辑并完成组装、迁移和验收。

三个源端口为 `Trunk Curve / Scaffold Curve / Branch Curve`，样条数量由源几何实时决定。原先8槽、模板复制、挂点U和展开角仅在旧快照保留。Bezier、POLY和原生可重采样的NURBS使用同一链路，逐条过滤闭合与零长度样条，过滤前保存源索引。轴ID按各层原始样条数动态前缀分配，增删前层样条可改变后层ID，不承诺跨拓扑编辑永久ID。

## 世界空间

`Object Info ORIGINAL`提供源局部曲线和完整世界矩阵。先捕获原生Radius倍率，再用完整矩阵转换曲线及手柄，在世界空间重采样。父枝距离、归一弧长和表面扫掠均在世界空间计算；输出前使用生成器完整世界矩阵的逆矩阵转回局部。保留父级产生的剪切，不分解TRS重建。宿主不可逆时三个输出为空。

点与手柄编辑、源物体及其父级变换直接反映到树形。宿主变换不会搬走源曲线确定的世界树形；整体移动时一起移动三个源物体或共同父级。每层可单独为空，后续层独立保留。

## 父半径

子样条实际首点查询上一层最终中心线mesh的最近EDGE，按端点投影插值该离散父线段的半径和u。`Parent Search Distance=.15`世界单位内才关联；空父或超距时parent=-1，保留请求半径。关联只统一缩小子轴半径，不改变位置与方向。

原生Radius在世界变换前捕获，世界RootRadius和全局Scale仅应用一次。树枝读取已完成约束的树杈半径，父约束后没有正数下限回填。SourceWorld、ParentRadius、WorldSurface和最终World→Host构成独立阶段，顶层有三个源组、两个半径组和一个表面组。

## 交付

旧7条求值轴迁移为1／4／2条POLY，455个源点世界坐标误差0。此为采样中心线迁移，用户可在层级物体内新增Bezier。原模板曲线、旧节点组和文本保存在Legacy集合、升级前快照中。

独立检查60／60、37个probe，最终路径读回20／20。覆盖多样条增删、即时Bezier编辑、世界弧长、离散父线段半径、极小半径不回填、不同采样、源及宿主非均匀TRS／父级剪切／负缩放、实际世界圆环和一次全局缩放。改变宿主后，本次夹具最大世界位置误差约1.34e-6。六格正侧图已由主agent实际查看。

[文件与用法](../../../../../Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/README.md)、[预览](../../../../../Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/previews/world-levels-v1/index.html)、[本轮证据](../../../../../Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/reports/world-levels-v1/README.md)。最终身份 `6e01a940c2d40eccf3918f64c9c1ff92a79584b40527cf3031ebe1cd43e77029`，after-world-levels恢复同字节。旧708838af快照和52项模板版证据、随机版及外部原型保留。个人Smooth Normal仍为原参考，接枝未融合，无叶片或树龄。
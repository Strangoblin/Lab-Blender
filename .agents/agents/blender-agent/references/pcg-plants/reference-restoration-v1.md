# 参考植被资产还原与观察

2026-10-18。**本还原结果已由用户确认可用，随后授权树结构＋叶片纹理生成器，当前开发见[生成器首版](generators-v1.md)。**本文件保留参考还原阶段的操作与显示限制；现有RARA资源足够，该阶段没有额外下载。

当前候选：[RARA-Reference-v2.blend](../../../../../Data/261018-PCG-Plants/candidates/reference-restoration-v1/RARA-Reference-v2.blend)。默认场景 `PCGR_Mondstadt`，另有 `PCGR_Fontaine_Pine / PCGR_Ginkgo / PCGR_Chenyu_B`。完整源场景 `PCGR_Source_Original` 仍保留。

## 如何观察

1. 打开上述候选，选择当前场景的 `PCGR_<名称>_Foliage`。
2. 在 `Reference Foliage Debug` 修改器独立切换叶部调试。用材质预览的场景灯光／世界，或渲染模式；Solid视图不计算透明贴图。
3. 每个观察场景保存 Front / Back / Side / Top 四台相机，也可以自由绕视。修改器不会重新生成载体或改变原树的挂接布局。

| Foliage Debug | 用途 |
|---|---|
| Asset（默认） | 原网格、UV和原图B轮廓；统一叶色、现有冠簇法线及兼容漫反射显示 |
| Original Shader | 保留作者原着色路径，供检查4.1→5.2迁移差异 |
| Flat Color | 无光照的统一叶色，观察簇布局、遮挡、负空间与透明轮廓 |
| Silhouette | 叶部黑色剪影 |
| Normals | 几何或来源冠簇法线可视化，用Proxy Normal切换 |
| Carrier | 关闭叶部轮廓遮罩，灰色显示真实折片／交叉片 |

调试只影响叶部，树干保留来源材质。`Leaf Color`控制Asset与Flat Color；Original Shader保留作者调色。`Show Foliage`只隐藏叶对象，木质不变。没有重新分布或扩张叶簇。

## 还原范围

四组原始叶部和木质网格直接复用完整来源数据；位置、旋转、尺度、UV、已有向量法线与packed贴图均保留。来源图读取B为轮廓，A通道全1的格式没有被误作透明依据。源材质与节点组没有回写；新增显示与调试材质先复制，采用物体级材质槽，不修改共享原网格的材质列表。

原文件来自 `C:/Users/29121/Downloads/RARA的终极仿原神植物/20240501 Blender仿原神卡渲树.blend`，SHA256为 `9913811ccea08cb641630564d8d8443bce4057963fb29db89ef10cf26ff6680a`。身份由已有[来源审计](rara-local-audit-20261018.md)解析，不把外部路径当作成品运行依赖；候选所需图像已packed。

5.2下已观察到原材质部分偏蓝、银杏出现半透明载体边缘；这些与配套4.1效果图不一致。**Asset提供兼容结构显示，尚不声称像素级复现原4.1着色。**原材质保留在Original Shader，便于以后针对实际差异修复。纯色符合本项目的统一叶片底色要求，但本轮不开发新纹理生产工具。

这些是参考作者现成资产。蒙德／沉玉谷等场景标签不是新的真实物种鉴定；后续仍以松树、橡树等真实物种决定PCG骨架。资产仅供本地研究，未形成新的分发许可判断。

## 生成与验证

实现：[restore_reference.py](../../scripts/pcg_plants/restore_reference.py)。独立检查与观察图：[review_reference.py](../../scripts/pcg_plants/review_reference.py)。只写新候选／新报告／新预览，已有目标拒绝覆盖。

当前证据：[rara-v2.review.json](../../../../../Data/261018-PCG-Plants/reports/reference-restoration-v1/rara-v2.review.json)。数值检查从外部源独立Append，检查网格、UV、法线属性、变换与贴图字节，并遍历调试模式确认几何不变；原材质签名、隐藏开关、候选和源文件字节亦在范围内。预览位于[rara-v2](../../../../../Data/261018-PCG-Plants/previews/reference-restoration-v1/rara-v2/)。实际观察记录与限制见该报告目录的README。

已有独立恢复副本与build回执。Trees-v2、个人GeoTree和RARA外部源均不回写。GUI在操作前的未保存状态另存 `cluster-lab-v1/recovery/GUI-Trees-v2-before-clusters.blend`，功能数据与接受基线的[比较证据](../../../../../Data/261018-PCG-Plants/reports/cluster-lab-v1/gui-source-compare-v1.json)相同。

## 下一步边界

人工确认已完成；用户授权先制作类似资产的PCG树与叶片纹理，再尝试树龄参数。新的树／叶图工具按[生成器交接](generators-v1.md)继续；本还原候选与来源保持不回写。

此前[单夏栎末枝实验](../../../../../Data/261018-PCG-Plants/candidates/cluster-lab-v1/Oak-Cluster-v2.blend)及其[数值检查](../../../../../Data/261018-PCG-Plants/reports/cluster-lab-v1/oak-cluster-v2.validation-r2.json)保留为支线：详细／双交／三交／八面体／盒壳共五种表示，独立Debug View；342项数值检查与53快照通过，完整多视向美术验收未完成，未接入整树，也无性能结论。未来是否沿用其代码由参考资产确认结果决定。

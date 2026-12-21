# 纹理阶段记录

## 2026-12-21 · 纹理归档

[交付清单](../output/README.md)统一列出两份源资产和四张配色遮罩。当前脚本、使用说明与成品预览随资产提交。旧版从[版本索引](../archive/README.md)查询。下文的 `.tmp/` 路径均为当时工作机的历史记录。

## 2026-12-17 · 树叶配色遮罩

当前只导出[四张 Tint 遮罩](../output/leaf-tint/)。RGB 存 Shade 到 Light 的混合权重，Alpha 存覆盖率。原案例另用 R 底色权重、G 透光、B 覆盖率的贴图约定，当前导出不使用该格式。源文件保持模块化版本，松针实例 10 束。

Blender 5.2.0 LTS 下，四张图均为 1024² RGBA8。分别对照原材质 Alpha 和去掉叶脉调制、两端指定黑白的配色结果，逐像素差异为零。各图 RGB 三通道一致，四边 20 像素内 Alpha 为零。重导方式见[工作流](../workflow/README.md#导出树叶配色遮罩)。

## 2026-12-17 · UV Cycle 模块化

四个总组统一为[五个功能模块](../knowledge/README.md)，仅保留模块、组输入输出及循环起止节点。文件共 24 个着色器组。松针实例保留当前的 10 束，组默认值为 24。[当前预览](../reference/UV-Cycle.png)按材质实例渲染。

在 Blender 5.2.0 LTS 中以用户存档为基准，对比前后 EEVEE 和 Cycles 两张 8 位总览，以及 EEVEE 扩展 UV 的 10 张 16 位 RGBA 图，12 张图片逐像素一致。交付文件独立重开核对接口、材质参数、图集字节、对象 UV、工作区和模块引用。恢复副本见[归档](../archive/README.md)，验证脚本和图像位于本机 `.tmp/uvcycle-modules-20261217/`。

## 2026-12-17 · 向心叶簇与 UV 边界

[树叶文件](../output/PCG-Textures-Leaves.blend)按原件的叶形、叶根与配色调整，保留四张内嵌图集和四张 Quad。默认三种阔叶向心，松针根部朝下。分布改为单张 0–1 UV，旧版平铺文件见[恢复记录](../archive/README.md)。该阶段的 EEVEE 正视渲染为本机 `.tmp/uvcycle-modules-20261217/original-preview.png`。

Blender 5.2.0 LTS 独立重开确认 4 材质、7 着色器组、4 张打包图集，无链接库。EEVEE 和 Cycles 实渲默认值。EEVEE 把 UV 扩至 −0.25～1.25，按每面有效区域 240 × 240 像素测试默认、空、单叶、末簇不足、高密、最大数量与尺寸、单片、双片、反转方向、最小尺寸。40 组开关末端边界遮罩的 8-bit Alpha 对照均无差异，空组全透明。高循环数 Cycles 仍有 SVM 栈限制，未做新宿主试装。

本机 `.tmp/uvcycle-20261217/` 留有调整脚本 `upgrade.py`、独立读取与渲染 `check.py`、边界对照 `qa.py` 和像素检查 `measure.py`。参考文件 SHA-256 在检查前后均为 `3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb`。

## 2026-12-15 · Shader UV Cycle

重建[树叶文件](../output/PCG-Textures-Leaves.blend)，使用单一场景、四个 Quad、四个材质、六个着色器组和四张打包图集。旧版归档路径见[历史文件定位](../archive/README.md)。不再附带旧版枝卡、交叉面或展示标本。

Blender 5.2.0 LTS 从交付路径独立重开。EEVEE 和 Cycles 默认 32 次循环实渲成功。EEVEE 另测 0 次全透明、140 次高密度和半周期偏移。按每面 200 × 200 像素对齐比对，四面 Alpha 平均绝对误差为 0.0022–0.0027，16 万像素中 4 个差异超过 0.25。检查时临时添加相机，未写入文件。

## 2026-12-15 · 恢复两份历史交付

上级 `PCG-Textures.blend` 与 SDS 正式版一致。树叶从清理前恢复区的 `PCG-Leaves-v1/PCG-Leaves-v1.blend` 取回，另存的 `withdrawn-PCG-Leaves-v1.blend` 与正式版哈希相同。两份交付只改目录和文件名，未修改场景、节点或贴图。原件、报告与完整哈希见[追溯索引](../archive/README.md)。

本次直接解析压缩文件至结束块，建筑有 2 个场景和 9 个节点组，树叶有 4 个场景和 20 个节点组。两份文件都未发现链接库。旧树叶目录的 29 张 PNG 中，25 张是打包纹理，4 张 `*-board.png` 是对照图板。此次恢复未重跑历史渲染或新宿主试装。

## 建筑

- 早期 SDS 外观还原与参考扩展记录了真实尺寸、通道和许可。程序库 v1/v2 扩展材料类型，Template v3 收敛到四材质与共享后段。
- 2026-10-25 交付加入灰砖建筑案例。Common 从 79 节点、124 连线降到 63 节点、107 连线。历史对比中 BaseColor、Roughness、Metallic 逐位一致，Height、Normal、AO 最大误差为 `1.49e-6`。详见[去重记录](../../../../.agents/agents/blender-agent/references/pcg-textures/sds-texture-library-v2.md)和[正式交付](../../../../.agents/agents/blender-agent/references/pcg-textures/sds-texture-library-final.md)。

## 树叶

- 2026-10-26 从植被实验迁至纹理分部。早期 r10 将枝与叶混在一张卡片，导致枝条过密。r12 拆开单叶与短枝，保留各自的独立遮罩。该阶段的 v11 图集有归一化错误，复查 r12 时对应 v16 图集。
- 2026-10-29 正式版 1.2.0 将单叶采样和程序分布拆开，四家族各有 A–D 四种变体。宽叶采用三层抖动网格，松针用 Pivot 锁定根点。密度和大小可在材质中调整。松树正面偏柱状，密集铺满时仍可能出现格子痕迹。
- 后续[几何节点烘焙实验](../../../../.agents/agents/blender-agent/references/pcg-textures/gn-bake-leaf-tile-v1.md)先固定随机属性，再复制九份跨界散布，用正交相机烘焙整张图。历史 1024 像素试验中，位移半张再对齐后，Alpha 差异超过 0.25 的像素占 0.04%。此路线调密度或大小后要重新烘焙，未并入历史 1.2.0 或当前 UV Cycle 材质。

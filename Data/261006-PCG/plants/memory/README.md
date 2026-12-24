# 植被当前进度

**2026-12-24（合入灌木 `PCG_Bush` 与生产级植株 `PCG_Flower` 分支至 `PCG-Plants.blend`）**　为植被分部新增灌木与植株两大分支并合入外层唯一正式文件 [PCG-Plants.blend](../../PCG-Plants.blend)（升级为 **9 场景、42 个无 Frame 递归几何节点组、0 重复组/贴图**，`output/` 仅留交付记录）。
- **灌木分支（`PCG_Bush`）**：复用树木的表面/体积布点、叶簇载体、`叶簇 · 实例化与逐域平滑法线` 与 `PCGL • UV Cycle` 材质，支持任意网格体积与 `Surface`（Poisson Disk 表面均布）/ `Volume`（三维抖动点阵均匀填充）双模式，合入 `05_Bush_Overview` 与 `06_Bush_Mode_Compare` 两场景。
- **植株分支（`PCG_Flower`）**：先从历史 `PCGFlower.blend` 无损重构验证，再按生产需求简化为**树木曲线架构变体**——茎沿用 `Curve to Mesh`（1:1 手柄半径 + 编辑态 `折线度`，仅开放 `Segments`），叶/花/蕊全部预制件化，由 `Leaf Curves` / `Petal Curves` 通过共用 `Curve to Prefab` 驱动弯曲与缩放，花蕊通过 `Endpoint to Prefab` 直接实例化于茎顶梢，合入 `07_Flower_Default` 与 `08_Flower_Variants` 两场景，并将灌木与植株实例同步收入 `00_Overview` 全植被总览。构建与合入脚本沉淀至 `workflow/bush/`、`workflow/flower/` 与 `workflow/merge_plants.py`。

**2026-12-24（正式升格为外层 `PCG-Plants.blend` 并整理分部目录）**　将原 `output/PCG-Plants-Prototype.blend`（5 场景、23 节点组）直接更新为外层唯一正式文件 [PCG-Plants.blend](../../PCG-Plants.blend)，与建筑分部保持一致（`output/` 仅留交付记录）。原 2026-10-29 旧版 `PCG-Plants.blend` 与根级 `PCG-Plants.blend1` 分别归档至 `archive/legacy/` 与 `archive/backups/`，构建脚本路径已同步。

**2026-12-19（独立 `Surface to Mesh` 表面补叶节点组、松树尖顶与骨架解耦）**　移除了此前为修补松树秃顶而添加的假尖顶枝，保持 `Fontaine_Pine_Part_Branches` 为 100% 纯粹原始骨架；新增可选独立节点组 **`Surface to Mesh`**（内置 `表面 · 法线与坡向切线`、`表面 · 均匀布点`、`表面 · 坡向对齐与缩放` 并跨组复用 `叶簇 · 实例化与逐域平滑法线`），通过圆锥辅助表面 `Fontaine_Pine_Tip_Surface` 直接导出最速下降坡向切线与 Poisson Disk 均匀布点，无缝补全松树针叶尖顶（3,470 面，103.3 ms）。结合无翻转 3D 枝切线对齐与 $R^2$ 收缩壳层散点，四树求值均稳定在 **60–114 ms**；全部 23 个几何节点组（0 Frame）已按曲线+体积+表面管线整理，打组规范写入 `Lab-B/.agents/rules/node-grouping.md`。

**2026-12-18（参数收敛 + 基础素材定型 + 分布域法向内缩）**　在四案例原型（现已升格为外层 [PCG-Plants.blend](../../PCG-Plants.blend)）完成四节点组原型收敛：顶层仅暴露 **9 个高价值参数**（木部仅 `Radial Segments`，粗细 1:1 归手柄长度、`折线度` 归曲线编辑态属性；`Mesh to Volume` 仅 `Crown Start`/`Crown End`/`Smooth Iterations`；`Volume to Mesh` 仅 `Volume Shrink`/`Density`/`Align to Normal`/`Align to Tangent`/`Smooth Normal`，实例缩放固定 `1.0` 直接继承原物体尺寸与缩放）。新增 **`Volume Shrink` 安全法向内缩**，在散点前将每个叶簇域沿法向内缩（限幅于质心法向深度 65% 以防细枝翻转或秃枝），消除散点体积与实例外包络体积不一致导致的蓬胀感。基础叶簇素材收敛为两类：`01_Mondstadt`、`03_Ginkgo` 采用 **6 顶点八面体十字插片 `Diamond3`**（1,068 / 1,690 面），`02_Fontaine_Pine`、`04_Chenyu_B` 保持弧面（`Pine_ArchFrond`、`Chenyu_CloudPad`）。详见 [原型说明](../workflow/prototype/README.md)。

**2026-12-17（全弯折曲线、手作载体、整树体积与工作区重建）**　完成 `plants/` 六区工作区重建、销毁旧 `PartB`、同步纹理分部最新 24 组 `PCGL • UV Cycle`、落地 Blender 5.2 `CURVES` 编辑态 `折线度` 与四种手作载体，并沉淀 [手作与程序化分界线](../knowledge/species-and-pitfalls.md#3-手作与程序化的分界线核心设计准则)。

**2026-12-01 — 2026-10-18**　Codex 重整确立部件先行路线；早期整树逆向实验脉络见 [早期实验记录](early-pcg.md)。

## 四节点组模块状态

| 序号 / 节点组 | 职责 | 当前状态 | 入口 |
| --- | --- | --- | --- |
| `1–2. Curve to Mesh` | 主干与树枝成网（全弯折 `CURVES` + 纯手柄线性半径 + 编辑态 `折线度` + `uvWS`） | **四案例裸木对齐已验证** | [曲线树干方法](../knowledge/trunk-curve-methods.md) |
| `3. Mesh to Volume` | 整树体积按 Curve-Voronoi + SDF Grid 切分为包围各自树枝的 $K$ 个独立叶簇域实例 | **四案例 14/47/23/32 域彩色切分验收通过** | [体积切分方法](../knowledge/foliage-volume-methods.md) |
| `4. Volume to Mesh` | `For Each Instance` 逐域散点、双对齐、逐枝独立作用域 `Smooth Normal` + 四种手作载体 | **四案例实渲验收通过** | [四节点组原型说明](../workflow/prototype/README.md) |

[早期实验脉络与 Codex 复盘](early-pcg.md) · [历史归档与恢复区定位](../archive/README.md)

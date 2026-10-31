# 外部建筑参考模型质量检查

检查日期：2026-10-06；Blender 5.2.0 LTS。两个模型包已实际下载、解包并读取几何，区别于仅搜索到网页的候选。各文件在独立 factory-background 进程中检查；外部 `.blend` 使用 `--disable-autoexec`，检查器没有保存任何源模型。四次检查记录的源文件 SHA-256 前后相同。

结论：维多利亚模型可辅助理解两层凸窗联排的形体，但授权不明、主体拓扑和纹理路径不符合当前PCG外壳要求，保留为检查资料。Kenney模型包来源与CC0许可证明确，适合观察风格化体量和屋顶变化；它不是英格兰或日本建筑专项参考，不能代替地域原型。这一轮使用有来源说明的原创模型建立地域特征。

## 已获取的来源与授权

| 模型包 | 获取与许可证证据 | 当前用途 |
|---|---|---|
| [Low poly Victorian terrace](https://downloadfree3d.com/3d-models/architecture/house/low-poly-victorian-terrace/)，页面标注作者 njakeman、Brighton UK 1880–1900 | 实际 ZIP 849,808字节；包含 `.blend` 与 `tiles.png`，没有许可证文件。镜像正文也没有明确复用授权。来源与归属仅按网页记录，未核实作者的原始发布页 | `inspection_only_license_unspecified`；不导入原创参考场景，不进入PCG构件库 |
| [Kenney City Kit Suburban 2.0](https://kenney.nl/assets/city-kit-suburban) | 从作者站点获取 ZIP 3,038,740字节；包内 `License.txt` 明示 Creative Commons Zero (CC0)，标注 Kenney 与版本2.0 | 当前仅作通用风格化建筑比较参考；虽可按CC0复用，尚未接入PCG |

获取记录及归档 SHA-256 在 `Data/261006-PCG/sources/{victorian_terrace_candidate,kenney_suburban}/acquisition.json`。原始ZIP和解包文件保留，检查不重写其材质、纹理或拓扑。

## 实测几何

Kenney挑选 `building-type-a`、`building-type-e`、`building-type-m` 三个代表体量。下表均为实际导入后的一个网格对象，不是网页宣称数值。退化面阈值为原生坐标面积≤`1e-10`；重复面指相同顶点索引组成的面，各候选此计数均为0。

| 文件 | 顶点 | 面／三角形 | 原始非流形边 | 原始边界边 | 退化面 | 松散点 |
|---|---:|---:|---:|---:|---:|---:|
| Victorian `HOuse` | 2,038 | 1,518／3,875 | 181 | 163 | 2 | 1 |
| Kenney type-a | 1,870 | 1,174／1,174 | 1,848 | 1,848 | 7 | 0 |
| Kenney type-e | 2,777 | 1,731／1,731 | 2,749 | 2,749 | 13 | 0 |
| Kenney type-m | 1,842 | 1,112／1,112 | 1,820 | 1,820 | 4 | 0 |

glTF可以因法线、UV缝拆开同位置顶点，原始边界计数不能直接等同于可见破洞。检查器额外在**临时BMesh**中以原生坐标`1e-6`容差合并重合点作诊断；没有写回源网格。这也可能把本来独立接触的部件连接起来，因此下列结果是诊断，不是完成修复或证明完整体积的结论。

| 文件 | 临时合并后顶点 | 临时合并后非流形／边界边 | 连通组件数 | 闭合组件数 |
|---|---:|---:|---:|---:|
| Victorian | 2,033 | 174／157 | 24 | 19 |
| Kenney type-a | 616 | 106／76 | 10 | 2 |
| Kenney type-e | 940 | 149／131 | 22 | 6 |
| Kenney type-m | 613 | 108／100 | 13 | 3 |

维多利亚模型的最大组件在原始和临时合并后的拓扑中均未闭合。Kenney的大量原始边界确实与重合顶点拆分有关，临时合并后的主要组件仍有开放／非流形部分。它们可以用于游戏画面表现；若作为本项目的闭合外壳或需替换墙面的构件，仍需按本项目几何角色另行重建、校准和检查。

## 坐标、材质和纹理

| 文件 | 原生世界坐标包围盒尺寸 X×Y×Z | 材质／UV／纹理 |
|---|---|---|
| Victorian | 13.229×31.112×27.158 | 9个材质，`UVMap`；`tiles.png`和`angmap24.jpg`都未打包，原记录路径无法解析，加载尺寸为0×0 |
| Kenney type-a | 1.300×1.028×0.834 | 1个`colormap`材质，`UVMap`，512×512 colormap 实际加载且打包，外部配套文件也存在 |
| Kenney type-e | 1.300×1.028×1.138 | 同上 |
| Kenney type-m | 1.428×1.428×0.737 | 同上 |

这些数值是源资产原生坐标，**不是已校准的建筑米制尺寸**。维多利亚源场景的单位系统为`NONE`、scale约0.01；不能直接以其包围盒当作现实测绘尺寸。Kenney同样属于游戏资产坐标，接入前需按门窗、层高等设计尺寸统一比例。

维多利亚源文件中的Roof材质实际连接`tiles.png`图像节点，原作者电脑路径失效；解包中虽有同名图片，检查保留原路径以显示问题。材质渲染可见粉紫色屋面，与缺失纹理一致。另一个图像`angmap24.jpg`没有出现在归档中；不把没有尺寸的`Render Result`算作资产缺失贴图。Kenney的colormap使用Principled节点，检查预览中正常呈现颜色和表面信息。

## 实际查看的预览与地域相关性

下列八张900×900 PNG均已通过图像查看工具实际打开；不是只确认文件存在。Eevee的灰材质override在本环境生效，统一灰图中原色彩／纹理消失。相机为统一斜前视、按包围盒自动取景；没有检查所有背面和底面，因此视觉结论限于所示视角，开放拓扑判断以几何诊断为依据。

| 预览文件前缀 | 可见特征 | 对本任务的作用 |
|---|---|---|
| `victorian_candidate_{material,gray}.png` | 两层叠置斜角凸窗、偏侧凹入口、短烟囱和后方附翼，主体较窄；材质图屋面粉紫色，灰图显示主体形体 | 对英格兰联排有相关性，但装饰层级简化、联排单元关系没有充分展开；不适合作为已验证成品直接接入 |
| `kenney_suburban_a_{material,gray}.png` | 中部抬高体量与两侧低坡顶、夸张厚窗框、圆钝的檐角 | 可观察不同主次体量与坡屋顶组织；不具有可认定的英伦／日本地方结构依据 |
| `kenney_suburban_e_{material,gray}.png` | 两层矩形体量、连续坡顶、水平立面带、后部局部凸出和双排气端部 | 通用低精度建筑配方比较；烟囱或带状饰条本身不能证明英伦来源 |
| `kenney_suburban_m_{material,gray}.png` | L形相交坡顶、矮主体、后部局部坡顶和排气端部；部分侧立面信息在灰图中明显减弱 | 适合作屋顶交接与轮廓变体参考；不能把类似坡顶直接标为东亚模板 |

预览目录：`Data/261006-PCG/previews/references/candidates/`。英文联排模型的辨识依据与新建原型研究对应，但其文件授权状态限制几何复用。Kenney包的价值是统一精细度与体量变化参考，地域规则仍须来自真实英格兰、日本建筑的屋面、开口、入口、附翼及街道关系。

## 可重复执行的检查

实现：[inspect_architecture_reference.py](../scripts/inspect_architecture_reference.py)。输入外部 `.blend` 时由 Blender CLI加载并禁用自动执行；输入GLB时使用`--import-glb`在factory场景导入。检查源文件Hash、求值几何、原始及位置合并诊断、材质／图像清单，并输出材质和灰模预览；脚本没有`save_as_mainfile`或源资产修复操作。

实际 JSON：

- `Data/261006-PCG/sources/victorian_terrace_candidate/mesh-audit.json`
- `Data/261006-PCG/sources/kenney_suburban/mesh-audit-a.json`
- `Data/261006-PCG/sources/kenney_suburban/mesh-audit-e.json`
- `Data/261006-PCG/sources/kenney_suburban/mesh-audit-m.json`

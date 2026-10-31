# 树结构与叶片纹理生成器：首版

2026-10-18。用户已确认参考资产还原可用，本阶段授权制作**接近参考资产的PCG产物**，树龄留到下一阶段。

2026-10-19更新：用户要求以还原候选四树为第一批，沿建筑PCG的逆向路线提高结构接近度。当前主线见[四树逆向生成器](reverse-assets-v1.md)；本文的通用树骨架和程序叶图作为此前能力保留，原候选不覆盖。

当前文件：[PCG-Generators-v3.blend](../../../../../Data/261018-PCG-Plants/candidates/generators-v1/PCG-Generators-v3.blend)。[树木总览](../../../../../Data/261018-PCG-Plants/previews/generators-v1/generators-v3/overview.png)、[生成叶图](../../../../../Data/261018-PCG-Plants/previews/generators-v1/leaf-atlases-v3/generated-atlases.png)。这是程序生成的骨架、枝叶模块与纹理，不是把完整参考树换名保存。

## 树生成器

打开 `PCGP_Trees` 场景，选择 `PCGP_QROB / PCGP_PABI`，使用 `PCG Tree Generator` 修改器。树在原生GN内实时求值，不依赖Python handler、相机朝向或外部图片文件。

| 预设 | 结构依据 | 当前容量与默认几何 |
|---|---|---|
| QROB · 夏栎 *Quercus robur* | 不等优势骨干、上升再扩展侧枝、偏心冠团；参考蒙德树的冠簇组织 | 103轴／192簇；默认8,540三角 |
| PABI · 挪威云杉 *Picea abies* | 主导干、分组主枝、悬垂侧枝、方向性单针枝；参考枫丹松的针枝卡片组织 | 153轴／622簇；默认15,380三角 |

PABI采用云杉而非把欧洲赤松套成圆锥：OSU记载其圆锥冠、下垂二阶枝及绕枝单生针叶。旧PSYL赤松基线保留。来源与艺术简化见[物种卡](species-reference-cards.md)及配方metadata；分枝数量、角度和黄金角roll均为美术构造，不是植物测量结论。

| 控制 | 行为 |
|---|---|
| Height / Crown Width / Trunk Radius | 木质骨架尺寸与粗细；叶簇按尺寸比例缩放，最终叶缘可超出木质包络 |
| Structure Seed | 改变祖先一致的曲线朝向／伸展，枝根和宿主持续挂接 |
| Branch Density | 稳定裁掉整轴及后代，不留下脱离父枝的子枝；0保留主干，云杉主梢针叶仍是合法主干宿主 |
| Cluster Seed | 改变四个图案的选择、roll和簇尺度，保持木质与宿主位置 |
| Cluster Density / Cluster Scale | 对固定候选宿主稳定筛选／缩放；占用率不等同冠层覆盖比例 |
| Foliage Mode | Folded：单张鼓起开放片4三角；Crossed：两张绕生长轴交叉，8三角 |
| Debug View | 独立切换Shaded／Flat Color／Silhouette／Normals／Carrier，不串改载体选择 |
| Leaf Color | 所有叶片共享一个底色；细枝通过独立wood ID使用棕色，种子不随机调绿 |
| Smooth Normal / Normal Scale | 原样保留个人Smooth Normal；开关改变受光法线，不改变几何 |
| Show Foliage | 隐藏叶簇，直接观察真实木质分级骨架 |

所有轴0–3阶保留低面数木质。每个host长出一个额外foliar短枝，图内细枝不声称替代原轴；因此没有把同一原轴同时算作烘焙替换与真实木质。顶梢针叶、枝端簇与低冠补簇都以真实轴弧长定位，没有在冠体内任意撒点。

输出：`Geometry / Skeleton Curves / Stems / Foliage / Hosts / Foliage Instances`。最终叶部在有限数量卡片上Realize后调用个人14节点／19连线原组；原生实例另留输出。上述三角数仅为Blender默认几何，不是GPU性能测量。

## 叶片纹理生成器

实现：[leaf_texture_generator.py](../../scripts/pcg_plants/leaf_texture_generator.py)。它从参数建立叶片轮廓、细枝与几何母版，正交栅格化为每类**2×2四个变体**。当前图集512²；`PCGP_Leaf_Generator` 场景可查看生成结果，原始母版／参数／轮廓信息在metadata。

阔叶支持叶长、叶宽、叶数、展开角、裂片数／深度、曲率和叶面起伏；云杉支持针长／宽、针叶数量、侧枝数量和展开角。相同代码、环境、种子和参数可重现；种子变化及叶宽变化已独立验证改变结果。

- `mask.png`：RGB为wood ID（叶0／枝1），**A为Opacity**。没有烘入叶色或受光颜色。普通图片查看器中的黑色叶区域不代表缺叶，轮廓以A为准。
- `normal.png`：几何母版局部XYZ编码，A与mask一致。四格均有4像素透明安全边。
- 材质显式经过每张交叉片基向量、实例逆尺度、实例旋转、Object→World变换；没有把局部法线直接当世界法线或悄悄宣称切线空间。

树参数是实时GN；**叶图参数是离线生成**，修改后生成新的图集或候选。当前没有假装能实时重烘纹理的修改器按钮。

系统普通Python未安装NumPy；本机Blender自带Python可独立运行，不启动Blender窗口。下面目标为新路径示例，已有目录拒绝覆盖：

```powershell
& 'C:/Programs/Blender/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe' .agents/agents/blender-agent/scripts/pcg_plants/leaf_texture_generator.py --kind oak --seed 13 --leaf-width 0.11 --leaf-length 0.25 --leaves-per-shoot 7 --spread 62 --output Data/261018-PCG-Plants/generated-textures/oak-next
```

更多参数通过 `--parameters` 传UTF-8 JSON对象。要把新参数接入整树，用以下形状的配置，并传给builder：

```json
{"oak":{"leaf_width":0.11,"leaves_per_shoot":7},"spruce":{"leaf_width":0.022,"side_shoots":12}}
```

```powershell
& $env:BLENDER_EXE --background --factory-startup --disable-autoexec --threads 8 --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/build_generators.py -- --output Data/261018-PCG-Plants/candidates/generators-v1/PCG-Generators-next.blend --texture-seed 13 --texture-config path/to/leaf-config.json
```

builder只写全新候选／贴图／回执／独立恢复，拒绝已有目标。GUI有编辑时遵守项目同步规则，不能用builder覆盖用户当前文件。生成器实现归 `.agents/`，Data保存参数、资产与证据。

## 验证与观察

[独立reader](../../scripts/pcg_plants/validate_generators.py)不导入builder、不开启源脚本、不保存blend。[v3报告](../../../../../Data/261018-PCG-Plants/reports/generators-v1/generators-v3.validation.json)：346/346检查、64快照。覆盖活参数、源弧长挂接、祖先裁枝、密度稳定性、统一底色、PNG packed身份、Smooth原组及实例矩阵的逆转置法线。两个叶种各base／repeat／seed／narrow-width共8个CLI结果有明确身份，v3复核并复用v2的叶图证据。

[17张观察图与机位记录](../../../../../Data/261018-PCG-Plants/previews/generators-v1/generators-v3/views.json)覆盖正背面、裸枝、载体、纯色、法线、冠部和Smooth关闭对照。实际观察记录、来源保护和限制见[报告入口](../../../../../Data/261018-PCG-Plants/reports/generators-v1/README.md)。

本轮仍是有固定分枝容量的两套物种生成器，不是无限递归生长系统。冠形还可继续美术调参：橡树顶部有局部条带；云杉轮层留白与水平片感仍较参考明显，细针叶在小画面有采样噪声。没有声明所有种子均已美术验收，也未加入树龄、季节、风摆、LOD或引擎导出。下一阶段再设计年龄如何影响骨架、冠形和枝条保留，而非只缩放整树。

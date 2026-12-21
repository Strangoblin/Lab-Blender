# ToonHair · 编辑与复查

[可编辑版](../output/ToonHair-Editable.blend) · [节点说明](../memory/README.md) · [验收记录](../output/README.md)

## 公开版快速复查

在仓库根目录使用 PowerShell，将 `BLENDER_EXE` 指向 Blender 5.2。以下命令可独立验证、生成正侧背视图、从参数按原节点重建 B 列，再验证新文件。重建和渲染使用尚不存在的输出文件，重跑时换一个目录。

```powershell
$h = (Resolve-Path 'Data/261206-Toon/hair').Path
$src = "$h/output/ToonHair-Editable.blend"
$out = Join-Path $env:TEMP ("ToonHair-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec $src --python-exit-code 1 -P "$h/workflow/rebuild_verify.py"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec $src --python-exit-code 1 -P "$h/workflow/ab_views.py" -- "$out/Views"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec $src --python-exit-code 1 -P "$h/workflow/rebuild.py" -- "$out/Rebuilt.blend"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$out/Rebuilt.blend" --python-exit-code 1 -P "$h/workflow/rebuild_verify.py"
```

[rebuild.py](rebuild.py) 读取 [rebuild_guides.json](rebuild_guides.json)，沿用场景内现有主流线、截面、材质和几何节点，替换副本中的 B 引导线。控制点依次保存局部 XYZ 毫米、全宽毫米、倾斜弧度、扁平度、拱高和分离值。先另存自己的编辑，重建不会自动采集手改参数。

[rebuild_verify.py](rebuild_verify.py) 对照 [editable_baseline.json](editable_baseline.json) 的几何签名，试改层级、开缝和流向，退出时丢弃试改。基准针对此版本的默认参数。公开场景没有脸模和参考列，跳过穿脸与参考轮廓检测。

<a id="p0"></a>
<a id="layering"></a>
## 铺设曲线时就分层

1. **内层**。先关闭修改器的「分层避让」。只画合纵宽片和承担体积的固定束，指定「避让层」1。检查根部嵌入、共边开缝、眉眼留白和脸模。如果另行装配了头模和非曲线发域，保持它们可见并检查衔接。
2. **中层**。以上一步的求值网格为参照，分小批加入独立粗束，设为 2。侧视确认中心路径始终在预期一侧，再调手柄、扁平度和厚轴朝向。若中心线穿过主片，先重排控制点。手作和脚本都应在这一步停下检查，再铺下一层。
3. **外层**。设为 3，沿已成形的中层放置细束。需要固定的发根将点权重设为 0，过渡点逐渐加到 1。不要将全头曲线一次铺完后靠开关补救。
4. 每层都在正面、左右斜视和侧视比较开关前后。保留有意的投影叠压，重点处理露在表面的交线、穿脸和断开的发根。同层冲突优先错开根位或局部收窄。检查合纵组开缝和游丝后再锁定本层。

在曲线编辑模式下选中要调整的整根或局部点，激活相应属性，用 F3 搜索 Set Attribute。新画曲线需显式设置层与权重。不要通过修改「显示层级」代替指定避让顺序。

| 控制 | 用法 |
| --- | --- |
| 避让层 · 曲线整数 | 0 跳过，1 固定，2 避让内层，3 避让内层和已修正的中层。合纵组有成员启用时整组作为固定内层 |
| 避让权重 · 点浮点 | 0 锁定，1 全量。示例中已稳定的区域部分设为 0 |
| 避让方向 · 曲线向量 | 局部坐标。零向量按截面自动定向。方向错误时指定希望移动的方向 |
| 分层避让 · B 修改器 | 两个前刘海开，双马尾和长发束关。只处理本发区 |
| 最小间距、最大位移、压缩上限 | 前刘海分别为 0.7 mm、4.5 mm、17%。最大位移限制环中心。压缩上限设为 0 可只平移截面 |

三阶段对照 `../output/Avoidance/Stages.png` · 避让层配色 `../output/Avoidance/Clearance.png` · 重排前备份 `../reference/ToonHair-BeforeAvoidance.blend`

## 调整 B 前刘海

先把「显示层级」设为 1，按 正面 `../output/Rebuild/Front.png` 和 斜侧 `../output/Rebuild/Oblique.png` 对齐主片的发根走向、眉眼留白与梢端落点。设为 2 检查辅束能否沿主片边缘露出，最后设为 3 复查游丝和侧边。Chen 重点看偏分宽片与五束合纵组的衔接。Pelica 重点看中间平梢及两侧窄片的间距。

移动控制点时让两侧手柄一起移动。只想改宽度时先改「束控色」R，避免拉长手柄连带改变曲率。用 G 调扁平度，配合倾斜和拱高处理外翻发片。改变宽度或层次后需要重新检查穿插，分层避让不能保证完全无交线。

## 用 Chen 的五束刘海试开缝

1. 默认物体为 `Chen · B | 前刘海`。首次 Tab 进入编辑模式时会选中第 3 组的五根曲线，活动点属性为「分离」。用小键盘 / 隔离当前发区。
2. 在曲线数据属性中确认选中了「分离」。用 F3 搜索 Set Attribute，给选中的五束设 0，得到完整共边发片。撤销一次可恢复演示值。
3. 取消全选，在其中一根曲线上选靠近发梢的几个控制点。先让前段保持 0，过渡点设 0.2–0.5，末端设 1。该束与**束序中的下一束**从零值区结束处开缝。每根线的分离值只管理一条边界，最后一根不管理额外边界。
4. 位置控制各自走向，手柄间距及束控色 R 控制各自宽度，G 改变厚轴压缩。可分别制作平梢、尖梢或不同长度。分离改变拓扑，动画前应检查顶点数变化。

## 新建一组合纵束

在同一 B 曲线物体内复制普通引导线，沿截面局部 −X 到 +X 依次摆放。箭头从根指向梢，保持相近的横向、流向和相同层级。选整根曲线后设置曲线域属性。不要复制带「控制线」标记的主流线。

| 属性 | 域 | 用法 |
| --- | --- | --- |
| 合纵组 | 曲线 · 整数 | 0 为独立束。给相邻成员相同的正整数，组号只在本物体内有效 |
| 束序 | 曲线 · 整数 | 从 1 开始按横向排列，组内不重复。组号和束序无需连续 |
| 分离 | 点 · 浮点 | 0 共享顶点，增加至 1 后逐步拉开内缘。发根应保留一段零值 |
| 束控色 | 点 · 颜色 | R 宽度，G 扁平度。蓝色布尔标记仅给独立闭合束 |
| 截型、采样数 | 曲线 | 独立束使用。0 自定义、1 扁楔、2 偏脊、3 薄带、5 弧片、6 发丝。A 仅闭合束。原 4 号已退役 |
| 脊偏、拱高 | 点 | B 的截面脊线位置及弧度 |
| 层级 | 曲线 | 1 主形、2 辅束、3 游丝。若只隐藏部分成员，剩余成员会重新相邻 |
| 流向编号、随动 | 曲线 | 按本物体「流向顺序」从 0 编号，随动控制响应强度 |

合纵束统一使用集合 04 中的开放「合纵弧带」，每束 32 环、每环 5 点。编辑截面要保留单条开放路径与左右方向。合纵不经过布尔，不自动处理不同组之间的碰撞。将合纵组改回 0 即恢复该束的独立截型。

Chen 前刘海组 3、4 分别为五束和三束，双马尾全是独立束。Pelica 前刘海组 1 为三束，长发束组 1 是后片，组 2、3 是左右冠顶。曲线域「来源块」记录参考连通块，补片沿用相邻主片编号。「束号」是发区内重建时的顺序，复制后可能重复。各人物 B 前刘海的自定义属性「显示层级」和「流向跟随」统一驱动两个发区。内嵌主流线按「控制线」标记分离，保留相对顺序和原位点及手柄属性。普通头发或鬓底与耳羽只在本地研究版中保留。

## 本地研究版与历史脚本

以下步骤使用本地存档。公开版按本页首节操作即可。

| 阶段 | 代码 | 本地输入 |
| --- | --- | --- |
| 从本地研究版导出 | [export_editable.py](export_editable.py) | 用本地正式版作输入，`--` 后给一个未占用的 .blend 路径 |
| 参考拟合与三列对照 | [fringe_review.py](fringe_review.py)、[rebuild_views.py](rebuild_views.py)、[join_plate.py](join_plate.py) | 参考列、头模、重建前存档或网格研究文件 |
| 分层避让与合纵迁移 | [layer_avoidance.py](layer_avoidance.py)、[join.py](join.py) | BeforeAvoidance、BeforeJoin 等阶段备份 |
| A/B 早期实验 | [ab_build.py](ab_build.py)、[ab_compact.py](ab_compact.py)、[ab_verify.py](ab_verify.py) | 初版与合并前参考场景 |

### 本地版复查

在仓库根目录使用 Blender 5.2。查看[七视角对照与验证范围](../output/Rebuild/README.md)。重建使用备份和已验收的 [引导线参数](rebuild_guides.json)，不覆盖已有目标，也不包含交付之后的手工改动。每个点依次存局部 XYZ 毫米、全宽毫米、倾斜弧度、扁平度、拱高、分离值。

```powershell
$d = (Resolve-Path 'Data/261206-Toon').Path
$h = "$d/hair"
$old = "$h/reference/ToonHair-BeforeRebuild.blend"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$d/ToonHair.blend" --python-exit-code 1 -P "$h/workflow/rebuild_verify.py"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$d/ToonHair.blend" --python-exit-code 1 -P "$h/workflow/fringe_review.py"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec $old --python-exit-code 1 -P "$h/workflow/rebuild_views.py" -- "$d/ToonHair.blend" "$h/output/Test-Compare"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$d/ToonHair.blend" --python-exit-code 1 -P "$h/workflow/ab_views.py" -- "$h/output/Test-Views"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec $old --python-exit-code 1 -P "$h/workflow/rebuild.py" -- "$h/output/Test-Rebuild.blend"
```

[rebuild_verify.py](rebuild_verify.py) 核对本次交付数据，仅在后台进程试改并退出。历史版的 join_verify.py 和 avoidance_verify.py 按重建前组数和交线统计验收，请在 BeforeRebuild 备份上运行。

## 附录 · 初版原型

## 在单束上试形

1. 打开 `../reference/ToonHair-Prototype.blend`。在集合 02 显示并选中 `单束 · S 弯`，用小键盘 . 聚焦。Tab 进入编辑模式。
2. 移动控制点确定弧线。沿切线拉开左右手柄，观察基础宽度和曲率的联动。用倾斜操作旋转截面。
3. 在曲线数据属性中激活点域浮点颜色 `束控色`，选择控制点，按 F3 搜索 **Set Attribute**（设置属性）。该操作写入整个 RGBA，保留其余通道原值。下面的数字是线性值，A 用 1。
4. 在集合 03 显示截面，选中后聚焦，小键盘 7 顶视，再按 Tab。保持单个无分叉闭环、局部 Z 为 0、原点居中。X 是宽轴，Y 是厚轴。节点读取原始局部坐标，物体模式移动和缩放只改变编辑时的摆放。
5. 复制现有曲线可继承手柄、颜色、倾斜和横向。若用新对象，指定同一节点组、截面网格和材质，并检查属性。

| 线性 RGBA | 效果 |
| --- | --- |
| (0.5, 0, 0, 1) | 保留默认宽度和截面厚度 |
| (0.5, 1, 0, 1) | 宽度相同，厚度保留 14% |
| (1, 0.5, 0, 1) | 宽度变为 1.5 倍，厚轴按放大后的 57% 计算 |
| (0.5, 0.5, 1, 1) | 标记参与并集，同时设定原宽和中等扁平度 |

## 拼合发束

在同一曲线对象内，为要融合的整束控制点设置 B。均值大于 0.5 即入选。开启修改器的 **局部并集**，确保这些发束有体积重叠。可以通过移动发梢只让根部重叠。该功能不会跨对象合并，也不会自动补齐间隙。操作较慢时先关并集，减少每束采样，确认造型再开启。

## 复查初版

在仓库根目录的 PowerShell 中使用 Blender 5.2。以下命令分别验证、生成多视图、重建候选。后两条需要新文件名，脚本不会覆盖已有输出。重建按初版参数生成，不会带入之后手工修改的曲线。

```powershell
$d = (Resolve-Path 'Data/261206-Toon').Path
$h = "$d/hair"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$h/reference/ToonHair-Prototype.blend" --python-exit-code 1 -P "$h/workflow/verify.py"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$h/reference/ToonHair-Prototype.blend" --python-exit-code 1 -P "$h/workflow/views.py" -- "$h/output/Views-Test.png"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "$d/ToonBody.blend" --python-exit-code 1 -P "$h/workflow/build.py" -- "$h/output/Candidate.blend"
```

[verify.py](verify.py) 在独立进程内修改测试数据，退出时不保存。它检查初版的曲线数量、截面顺序与指定参数，手工改型后需要同步调整预期值。

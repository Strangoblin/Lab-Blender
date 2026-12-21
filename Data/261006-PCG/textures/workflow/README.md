# 纹理试装与检查

先在干净工程中用 Append 追加材质或带 UV 的载体副本。保留一份默认样件作对照，派生材质后再改参数。编辑共享组前，先按[接口与影响范围](../knowledge/README.md)复制需要独立修改的组。

## 灰砖上墙

1. 从[建筑文件](../output/PCG-Textures-Buildings.blend)追加 `Material/SDS_T3_GrayBrickWall`。需要对照原建筑时，追加 `Object/SDS_Case_Georgian_Terrace`，查看主墙的 `SDS_Case_Brick_Main`。
2. 在有 UV 的平面先检查错缝、砂浆宽度和重复周期，再贴到墙角和门洞两侧。按宿主尺寸设置平铺，对照案例时采用 1.8 m 周期，检查转角是否镜像。
3. 调整灰砖专用组时看正面色差和斜光下的凹凸方向。修改 Common 后，回到四材质总览，逐项检查六个输出，尤其注意金属度与粗糙度。

## 使用树叶纹理

1. 在[树叶文件](../output/PCG-Textures-Leaves.blend)的材质预览里正视四张 Quad。若选择轮廓不可见，可从大纲视图选择对象。选中后在着色器编辑器调整 `UV Cycle` 组。
2. 向其他工程追加 `Material/PCGL_Ginkgo` 等材质，使用完整 0–1 UV。检查边界时，把四角暂时扩到 −0.25～1.25。叶簇应留在中央 0–1 区域，四周透明。
3. 开启 `Roots Down` 让所有根部朝向 −V。关闭时按向心叶簇排列，可用 `Leaves per Sprig` 选择每簇 1–3 片。固定 Seed，先调 Leaf Count 再调 Leaf Size。
4. 材质输出见[节点说明](../knowledge/README.md)。若要渲染独立 RGBA，在副本中添加正交相机，与目标面的 X 对齐，从负 Y 朝正 Y 看，Z 对齐为 0。原 Quad 边长和相机正交缩放均为 2，使用正方形分辨率与透明背景。源文件仅保存展示面。

Blender 5.2.0 的 EEVEE 和 Cycles 均已验证四种当前材质实例。Cycles 在循环次数较多时可能耗尽 SVM 栈并显示黑面。增加片数、降低每簇片数或切到同向模式都会增加循环次数，建议此时用 EEVEE。

## 导出树叶配色遮罩

从[交付清单](../output/README.md)选择对应材质的 Tint 遮罩。仅调整 Shade 和 Light 时可直接复用。

1. 在 Image Texture 将色彩空间设为 `Non-Color`，Alpha 模式用 `Straight`，Extension 用 `Clip`。
2. 用 Separate Color 取 R 通道接 Mix Color 的 Factor，A 端接 Shade，B 端接 Light。RGB 三个通道相同，0 取暗色，1 取亮色。不要再乘一次 Alpha。
3. 将 Image Texture 的 Alpha 接透明混合系数。0 完全透明，1 完全覆盖。遮罩不含叶脉、根部明暗、成品颜色或光照，重新配色只需调整两端颜色。

修改叶片分布或种子后，先保存树叶文件，再从仓库根目录运行以下 PowerShell 命令。`$blender` 指向 Blender 5.2 的可执行文件。`--replace` 只更新四张同名遮罩，首次试跑可把 `--replace` 换成 `--out .tmp/leaf-tint-check`，保留现有遮罩。

```powershell
$textures = 'Data/261006-PCG/textures'
& $blender -b --factory-startup --disable-autoexec "$textures/output/PCG-Textures-Leaves.blend" --python-exit-code 1 -P "$textures/workflow/export_leaf_tint.py" -- --replace
```

[导出脚本](export_leaf_tint.py)在后台复制材质和节点组，把单叶配色的 Factor 接到单叶 RGB，复用逐层合成、去预乘和 UV 边界处理。EEVEE 用 Raw 视图导出线性数值，默认 64 个采样。可用 `--size 2048` 调整分辨率。脚本不保存场景。

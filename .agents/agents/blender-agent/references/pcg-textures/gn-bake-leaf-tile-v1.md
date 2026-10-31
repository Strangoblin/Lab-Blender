# 程序化树叶：几何节点散布 + 整张烘焙（gn-bake-leaf-tile-v1）

## 结论

可行，且比 UV 格子法更省事。叶片用几何节点真实散布，正交相机直接渲成一张 1024 平铺贴图：单帧 0.58 s，半张 tile 位移与滚回比对只剩 0.04% 的叶缘抗锯齿差异，2×2 拼接无可见接缝。

代价是 `Leaf Density` / `Leaf Size` 从运行时参数变成生成参数，改参数必须重烤。

## 为什么放弃 UV 格子

- 每个像素只解析一个 sprite，密度只能靠叠层，每层各自带接缝；
- sprite 必须装进格子 → 抖动和旋转被卡死，格子之间必然存在纹理差异。

这两条是结构性的，调参调不好。

## 方法要点

1. `Distribute Points on Faces` 散布在 1×1 平面上（140 叶/m²）。
2. **先在点上存随机属性，再复制**：`rot` / `scl` / `var` / `z` 用 `Store Named Attribute` 写在散布点上，之后 `Duplicate Elements ×9` 的副本才共享同一组随机值。
3. 环绕：复制序号拆成 `(ix, iy) ∈ {0,1,2}²`，位移 `(ix-1, iy-1)`；相机只看 `[0,1]²`，边缘自然连续。没有这层环绕，贴图边缘必然断裂。
4. 变体：`Collection Info`（Separate Children）+ `Instance on Points`（Pick Instance）在 4 个图集象限间取。
5. 材质 `Mix(Transparent, Emission)` + `film_transparent`，`Dithered` 渲染方式才出真 alpha。

## 必须记住的三个坑

- **卡片尺寸要归一化**：1 m 卡片会把整张图铺满，覆盖率直接 1.0。
- **必须给随机厚度（0–0.02）**：所有卡片共面时深度并列，重叠区颜色不确定，位移比对会出现 12% 的 RGB 差异；加厚度后降到 0.7%。
- **`*-leaves-detail.png` 是灰度**，颜色来自家族基色相乘，烘焙时要自己乘上去。

## 与 v1 着色器版的关系

`PCG-Leaves-v1`（1.2.0）仍是当前正式文件，着色器分布保持不变。本实验只证明替代路线可行，尚未产出新正式版。

## 下一步

- 法线 / AO / 高度通道（世界法线转切线空间）；
- alpha 膨胀 8–16 px 防 mip 黑边；
- 每叶随机色调与明度；
- 松树逐针 pivot 缩放在散布阶段完成（烘焙后 Pivot 图失效）；
- 分辨率与密度档位的画质/耗时对比。

详见 `Data/261018-PCG-Textures/experiments/gn-bake-leaf-tile-v1/README.md`。

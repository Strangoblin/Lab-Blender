# SDS-Texture-Template-v3

2026-10-24 交付。活动文件为 `Data/261018-PCG-Textures/SDS-Texture-Template-v3/SDS-Texture-Template-v3.blend`，构建入口为 `scripts/pcg_textures/build_sds_texture_template_v3.py`。

## 结构

- 保留唯一的 `SDS_T3_BlanksInRow`，旧的 `_A/_B` 种子变体已移除。
- 新增原创 `SDS_T3_RustMetalWall`：氧化斑块、剥落锈皮边缘、竖向锈痕和细坑；使用连续多尺度随机，避免离散色块。
- 四个生成器 `SDS_Gen_BlanksInRow`、`SDS_Gen_RustMetalWall`、`SDS_Gen_WoodSquareFloor`、`SDS_Gen_GrayBrickWall` 都只实例化一次 `SDS_IMG_Common`。
- 共九个 SDS 节点组、四个材质、四面预览面板；所有生成器不采样图像纹理。

## 验证

- `verify_sds_texture_template_v3.py`：103/103 PASS，包含重开哈希、组契约、唯一 BlanksInRow、旧变体缺席、无图像纹理、路径和预览可见性。
- `.blend` SHA256：`98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375`。
- 预览 SHA256：`c8148ddaf38639013c2814af193ce6a549d89c85e9f02979c71c0dcba6e4a295`。
- 预览已实际查看：四块面板完整，锈蚀金属为连续锈层而非网格色块。
- A/B 通道渲染与比较脚本已改用唯一 BlanksInRow；Blanks 与 Wood 的历史距离保持。

## 限制

- `SDS_IMG_Common` 仍以生成层预构造的平滑结构与腔体近似 SDS 的邻域采样，不是逐像素还原。
- `SDS_T3_RustMetalWall` 是 Lab-B 原创，不存在 SDS 源图，因此不做参考图像素等价判断。
- 锈蚀金属没有真实拼板缝，`Seam Mask`/`Seam Soft` 输出为零，`Edge Distance` 与 `Face Mask` 为一。

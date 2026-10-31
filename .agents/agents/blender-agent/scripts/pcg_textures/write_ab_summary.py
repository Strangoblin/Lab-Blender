import json
from pathlib import Path

out = Path(r"C:\Programs\Blender\Blender Project\Lab-B\Data\261018-PCG-Textures\SDS-Procedural-v2")
report = json.loads((out / "reports" / "ab_compare.json").read_text(encoding="utf-8"))

def mean(stats):
    if isinstance(stats, list):
        return sum(item["mean"] for item in stats) / len(stats)
    return stats["mean"]

lines = [
    "# SDS-Procedural-v2 A/B 摘要",
    "",
    "参考图为 `C:\\Programs\\Adobe\\SDS` 的导出通道；程序侧按材质参数渲染同一通道。BaseColor 参考图按 sRGB 解码为线性值后比较。",
    "",
    "| 材质 | 通道 | 参考均值 | 程序均值 | 直方图距离 |",
    "|---|---|---:|---:|---:|",
]
for key, channels in report.items():
    for channel, entry in channels.items():
        lines.append(
            f"| {key} | {channel} | {mean(entry['ref']):.4f} | {mean(entry['proc']):.4f} | {entry['hist_dist']:.4f} |"
        )

lines += [
    "",
    "## 说明",
    "",
    "- 砖、木板、空白面板和皮毛比较六通道；三只鸟只比较 BaseColor，因为 Bird 图提供的是颜色结果。",
    "- 直方图距离是 32 桶分布的总变差，0 表示分布一致，1 表示完全不重叠。",
    "- 剩余差异主要来自 SDS 的 HBAO、Curvature、Slope Blur 等多点邻域节点；Blender 侧用边距、腔体遮罩和 Bump 复现输出语义。",
    "- 羽毛的均值略高，红通道中位数已接近参考；SDS 图在亮部包含超出调色板极值的白色高光。",
]
(out / "reports" / "ab_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

readme = out / "README.md"
text = readme.read_text(encoding="utf-8")
old = "- `reports/palette.json`：从 SDS 导出图提取的线性色板。\n"
new = old + "- `reports/ab_compare.json`：逐材质、逐通道的 A/B 统计。\n- `reports/ab_summary.md`：A/B 结果摘要。\n"
if old in text and "ab_summary.md" not in text:
    text = text.replace(old, new)
    readme.write_text(text, encoding="utf-8")
print("SUMMARY", out / "reports" / "ab_summary.md")

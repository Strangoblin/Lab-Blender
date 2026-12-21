# 裸模重建与验证流程

工作文件 [ToonBody.blend](../../ToonBody.blend) 内置全部网格、形态键、15 组衣物区顶点组、参照骨架、材质与打包贴图，直接使用无需运行脚本。重建仅依赖本目录的 3 个自包含脚本、本地 `body/reference/HM08/` 与项目同级 [ToonFace.blend](../../ToonFace.blend)：

1. [nude_sculpt_v2.py](nude_sculpt_v2.py)：读取 CC0 HM08 原始四边面网格（9,264 点 / 9,242 四边面 / 42 边颈口），使用 C2 自然三次样条、圆润球面水滴胸廓/平直胸肌板与保体积 Taubin 光顺生成连续 `(体型 × 体态)` 裸模网格与 15 组标准顶点组。
2. [build_toonbody.py](build_toonbody.py)：在空启动进程中以 `体型=0.50 / 体态=0.50` 为 `Basis`，构建双面板（`全局控制` / `细节控制`）几何节点控制器、连续 `体型` 与连续 `体态` 相对形态键、7 项通用细节滑杆、22 关键点联动参照骨架及可拆 `ToonFace` 副本。
3. [verify.py](verify.py)：独立进程只读回归校验（双面板与禁用项断言、18 组 LOD×体态、5 档连续 `体型`、腿长头颈联动、42 边颈口、UV 绕序、15 组顶点组及全角点极端滑杆零自交）；加 `--render` 输出 `ToonBody-Cycles.png`、`ToonBody-Forms.png` 与 `ToonBody-Presets.png`。

从 Lab-B 根目录运行（`$env:BLENDER_EXE` 指向 Blender 5.2）：

```powershell
$d = 'Data/261206-Toon'
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$d/body/workflow/build_toonbody.py" -- ".tmp/ToonBody-Candidate.blend"
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec ".tmp/ToonBody-Candidate.blend" --python-exit-code 1 -P "$d/body/workflow/verify.py"
```

仅验证现有正式文件：

```powershell
& $env:BLENDER_EXE -b --factory-startup --disable-autoexec "Data/261206-Toon/ToonBody.blend" --python-exit-code 1 -P "Data/261206-Toon/body/workflow/verify.py"
```

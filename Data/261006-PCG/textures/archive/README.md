# 纹理版本与校验

## 当前交付

[交付清单](../output/README.md)列出两份源文件和四张配色遮罩。上级 `PCG-Textures.blend` 与建筑源文件共用同一份内容。

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| [PCG-Textures-Buildings.blend](../output/PCG-Textures-Buildings.blend) | 419608 | `030f4bd16480090ab272bdc24be3f95f7bb3e8487302a0a0d0cd29cc780c9a3b` |
| [PCG-Textures-Leaves.blend](../output/PCG-Textures-Leaves.blend) | 1578112 | `66db1402dbc6b4ec68daa4499d2bf6482b4bcb0ac7a51393f9b18c88ae84afcd` |
| [Chenyu_B-Tint.png](../output/leaf-tint/Chenyu_B-Tint.png) | 189417 | `60dbe962196d53e65e2d4af85ca6455fd7a92dc431c3b23cc653904ac84c0389` |
| [Fontaine_Pine-Tint.png](../output/leaf-tint/Fontaine_Pine-Tint.png) | 357389 | `12bbd49ca4cf89a6420ee00cae4e6331db522f47b763a694448b9ab03afc0dab` |
| [Ginkgo-Tint.png](../output/leaf-tint/Ginkgo-Tint.png) | 140111 | `8609bf4bf8b6e431c08070b061aa8863b45ab4529704502b24ed28e6f2e2af65` |
| [Mondstadt-Tint.png](../output/leaf-tint/Mondstadt-Tint.png) | 183159 | `808d36e49a3ca46bb756f05814c1e49f993fd018e5634ca78120c26ebf1273a5` |

PNG 校验值对应本次提交的文件。跨设备重导时，应比较解码后的 RGB 权重和 Alpha，PNG 元数据可能不同。

## 旧版查询

原目录 `Data/261018-PCG-Textures/` 已归入本分部。旧版 SDS、树叶 1.2.0 和历史试验的已提交文件可从 Git 版本 `4271348` 查询。以下命令在仓库根目录执行，不修改工作区。

```powershell
git ls-tree -rl 4271348 -- Data/261018-PCG-Textures
git show 4271348:Data/261018-PCG-Textures/PCG-Leaves-v1/README.md
git show 4271348:Data/261018-PCG-Textures/SDS-Texture-Library/README.md
```

原始参考、临时测试和恢复副本不随交付分发。旧许可清单在原工作机恢复区 `.tmp/pcg-reorg-20261201/recovery/261018-PCG-Textures/261019-SD-Reference-Expansion/references/sources.json`。旧版开发记录见[阶段记录](../memory/README.md)。

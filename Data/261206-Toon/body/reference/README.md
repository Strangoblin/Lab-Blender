# 素体来源与校形依据

## 1. 身体源网格（CC0 · MakeHuman HM08）

身体拓扑完全使用 [MakeHuman HM08](https://github.com/makehumancommunity/makehuman/tree/master/makehuman/data) 的 `body` 四边面组（去除颈环以上供体头部，保留 9,264 点 / 9,242 全四边面 / 42 边颈口 / 原始 `UVMap`）及两份青年成人形态目标。三份源文件头部均标明以 CC0 释放，仅在重建时需要保存在本机 `body/reference/HM08/`（不纳入 git）。

| 本地文件与上游 | SHA-256 |
| --- | --- |
| [hm08.obj](https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj) | `8E761E6624B8F54536409135D1636DA63B32486A90D4897F84E121D144F6FB4C` |
| [asian-female-young.target](https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/targets/macrodetails/asian-female-young.target) | `095FE79694FA19E1FE98D93009EC116199BD524E081C640351A10ECCF2CCA1EB` |
| [asian-male-young.target](https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/targets/macrodetails/asian-male-young.target) | `ED2E8C191CB6B87B4A2D97C80486ACB2604FA549316C7AA2A738A5D5A14334DC` |

## 2. 本地只读比例参考（不纳入 git，不复制网格）

本目录下的 PMX 参考包（`洛茜.pmx`、`庄方宜.pmx`、`庄方宜-FrancisSwimsuit.pmx`、`男管理员_Unmasked.pmx`，以及同级 `Samples/陈千语/陈千语.pmx`）仅作本地只读解剖与比例标定依据：
- 女性 `体型`（`0.00 / 0.50 / 1.00`）赤足净高标定为 142.5 / 165.6 / 173.5 cm，男性对应为 147.0 / 170.5 / 178.5 cm；
- 女性丰腴 `体态 = 1.00` 的腰椎 S 曲线、胸腰臀比例与平滑过渡参考 `庄方宜-FrancisSwimsuit.pmx` 标定；
- 交付物网格 100% 源自 CC0 HM08，未复制或提取任何 PMX 几何或 UV。

**使用范围**　上述 CC0 许可仅覆盖身体源数据。工作文件内置既有 `ToonFace` 副本（许可见[面部参考](../../face/reference/README.md)）。本地参考包限个人非商业研究，禁止二次配布或拆件用于其他模型。

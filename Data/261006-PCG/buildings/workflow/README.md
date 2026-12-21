# 建筑工作流

## 幻想房屋

编辑当前七类节点用[结构搭建与规划](../knowledge/structured.md)，修改后用[结构回归](types/validate_structured.py)核对七类内置基准。

从[六类建筑开发流程](types/README.md)开始。包含选样、预制体制作与验收、组装、回归和重绘方法。

[小礼拜堂与行会会馆](../knowledge/chapel-guildhall.md)从类型菜单选择。关闭装饰检查窗墙，调节开间、塔身、翼宽和阶宽验证组合。

[旅店与货仓](../knowledge/inn-warehouse.md)从类型菜单选择。改变客房数检查窗列与廊柱，改变仓宽检查门轴，降低屋脊检查吊梁。

首批类型试制见[民房与面包铺](../knowledge/street-houses.md)。用同一组参数切换用途，检查首层开口、侧门和两栋上部结构。

1. **搭建与调参**　打开[操作与检查](house-layer-builder.md)，进入对应方案和单体。规则的端口和坐标见[节点规范](../knowledge/house-rules.md)。
2. **逆向拆件**　对照[母版](../reference/README.md)，按[逆向流程](fantasy-medieval-reconstruction.md)先拆装饰，再拆部件，最后提取数据、结构和条件。
3. **试装与复核**　用[切割样件](grid-cuts/README.md)确认占位，再对照[三栋回装记录](../knowledge/reassembly.md)。先独立检查新件的原点、包围盒和规格，随后接入对应部件库，核对相邻件和整栋。
4. **交付**　独立重开[输出文件](../output/README.md)并核对依赖。更新受影响的规则正文、示例预览与[阶段记录](../memory/README.md)。

## 欧式公寓

[公寓网格工作流](apartment/apartment-grid.md) · [早期原型](apartment/PCG-Buildings-Apartment-Ordinary-Prototype.blend)

公寓沿用米制网格和外露面挂点。此前的固定样本、米制试装及整格屋面见[历史归档](../archive/README.md)。

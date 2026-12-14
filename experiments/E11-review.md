# FilmLab 视觉审查 · 仅限本地

按顺序打开，先看整体再以图像像素 100% 看局部。请分别判断颜色、颗粒质感与强度。两张照片都使用参考 06，来源与许可尚未核实，请勿外传。

1. [颜色](01-color-transfer-overview.png)　E08 的 coffee、chair 两行。比较 RGB-HM、RGB-IDT 和 SW-LUT 的冷暖、暗部和块面，α=0.7。三者均待选。
2. [六种颗粒](02-grain-methods-overview.png)　固定 coffee 的 IDT。E09 的 G00 无颗粒、G01 白噪声、G02 残差规定化、G03 亮度条件规定化，加上 E11 的 G04-A 相关高斯和 G04-B 相关规定化。G01、G04-A 供对照，G00 也可以保留。G02/03 用工作尺度重拟合。
3. [原尺寸裁切](03-grain-crops-1to1.png)　从上到下看暗框、墙面、桌面、杯缘。横向对比 G01 与 A、G02 与 B，留意暗部亮点和边缘。每块 112×112，坐标见 run.json。
4. [强度](04-grain-strength.png)　G04-B 的 β=0、1、2。下排是原尺寸局部。留意翻倍后的噪点、裁剪与暗部细节。
5. [完整效果](05-final-filter-comparison.png)　沿用 E10 联合展示思路，以 E08 的 IDT 配 E11 同尺度 G02 或 G04-B。比较两行照片在正常尺寸下是否值得加颗粒。
6. [均匀灰](06-synthetic-grain-comparison.png)　固定 RGB 128，观察逐点映射与相关场的纹理差异。
7. [统计](07-grain-statistics.png)　比较相同 RMS 下的概率密度、水平与垂直相关、径向谱。参考为 800 长边下三个 ROI。留意二阶负相关和低频差距。统计接近不能确定自然度。

种子 42，β=1 的附加 RMS 1.40038 L*，分离 σ=1.5 px，相关 σ={{sigma}} px。保留哪套颜色、是否加颗粒、强度和尺度尚待审查。没有改动 Web。

[历史入口](../grain-research-20261213-01/README.md) · [coffee 原尺寸与 G00](../grain-research-20261213-01/E08/coffee/ref06/idt.png) · [chair 原尺寸与 G00](../grain-research-20261213-01/E08/chair/ref06/idt.png) · [复用 G01](../grain-research-20261213-01/E09/coffee/G01.png) · [其余原尺寸 PNG 与诊断](E11/) · [尺度](E11/scale.json) · [指标](E11/metrics.json) · [运行记录](run.json) · [报告](../../experiments/E11-report.md)

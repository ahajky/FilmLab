# 核心对照图目录（20张）

图像均为本地展示用途；F01仅根据旧记录制图，其余19张逐字节复制已有PNG。没有重跑算法、缩放原图或美化单个结果。原有对照图内缩略/裁切沿用当时设置。精确输入/参考身份、SHA、参数上下文见[机器清单](manifest.json)与原目录run.json；跨阶段图回链各阶段运行记录。

## F01 灰度HM数值验证

[打开图像](F01-e01-numeric.png) · 原产物：[outputs/e01-20261213-01/run.json](../../../outputs/e01-20261213-01/run.json)

实验：e01；输入/参考：人工数组[0,0,64,128]；目标[10,20,20,200]。

主要参数：256 bins；α1；整数下分位数。

选择理由与研究问题：从已保存CDF与输出画图，说明离散映射和灰度合并。局限：无照片与审美结论。

## F02 合成RGB强度验证

[打开图像](F02-comparison.png) · 原产物：[outputs/e02-synthetic-20261213-01/results/comparison.png](../../../outputs/e02-synthetic-20261213-01/results/comparison.png)

实验：e02；输入/参考：自建合成渐变；具体生成/目标见E02-synthetic-run.json。

主要参数：RGB-HM；α0/.25/.5/.75/1。

选择理由与研究问题：显示接口与α真实生效。局限：合成图不能证明自然照片效果。

## F03 RGB配黑白目标的失败

[打开图像](F03-comparison.png) · 原产物：[outputs/e02-nailong-20261213-01/ref-01/comparison.png](../../../outputs/e02-nailong-20261213-01/ref-01/comparison.png)

实验：e02；输入/参考：奶龙；黑白参考01，身份见同目录run.json。

主要参数：RGB-HM；α0/.25/.5/.75/1；无掩膜。

选择理由与研究问题：相同目标通道边缘仍产生彩边。局限：单卡通输入；素材许可缺口。

## F04 改灰度路线后的局部成功与剩余失败

[打开图像](F04-comparison.png) · 原产物：[outputs/e02-monochrome-20261213-01/ref-01/comparison.png](../../../outputs/e02-monochrome-20261213-01/ref-01/comparison.png)

实验：e02；输入/参考：同奶龙与黑白参考01。

主要参数：灰度HM；α0/.25/.5/.75/1。

选择理由与研究问题：彩边消失但压暗/灰块仍在。局限：局部机制修复，不是整体风格成功。

## F05 固定黑白算法换照片

[打开图像](F05-comparison.png) · 原产物：[outputs/e02-photo-monochrome-20261213-01/ref-04/comparison.png](../../../outputs/e02-photo-monochrome-20261213-01/ref-04/comparison.png)

实验：e02；输入/参考：photo_2024-07-14_08-20-37.jpg；黑白参考04。

主要参数：灰度HM；α0/.25/.5/.75/1。

选择理由与研究问题：自然照片层次较可读，显示素材影响。局限：改变输入涉及多个因素，无背景因果消融。

## F06 不同彩色参考和强度

[打开图像](F06-overview.png) · 原产物：[outputs/e02-color-diagnosis-20261213-01/overview.png](../../../outputs/e02-color-diagnosis-20261213-01/overview.png)

实验：e02；输入/参考：河道；四旧彩色参考，身份见同批run.json。

主要参数：RGB-HM；α0/.35/.7/1。

选择理由与研究问题：参考依赖与强度取舍。局限：青紫暖偏本身不定义错误。

## F07 CLAHE及转换控制

[打开图像](F07-overview.png) · 原产物：[outputs/e02-clahe-hm-20261213-01/overview.png](../../../outputs/e02-clahe-hm-20261213-01/overview.png)

实验：e02；输入/参考：河道；四旧彩色参考。

主要参数：直接HM / Lab往返+HM / Lab-L CLAHE+HM；α.7；8×8块；clip2。

选择理由与研究问题：区分转换影响与局部对比增强。局限：不同于局部HM；纹理变强不等于更复古。

## F08 局部HM纹理失败

[打开图像](F08-overview.png) · 原产物：[outputs/e02-local-hm-20261213-01/marina/overview.png](../../../outputs/e02-local-hm-20261213-01/marina/overview.png)

实验：e02；输入/参考：Marina暖窗人像；KIRINOMA1/4/10。

主要参数：4×4块；β0/.25/1；α.7；右下角排除。

选择理由与研究问题：强局部放大暗墙颗粒；低β较克制。局限：该输入本已有强调色。

## F09 当前窗景强度变化

[打开图像](F09-comparison.png) · 原产物：[outputs/e02-window-kirinoma-20261213-01/coffee/ref-04/comparison.png](../../../outputs/e02-window-kirinoma-20261213-01/coffee/ref-04/comparison.png)

实验：e02；输入/参考：coffee 40108253；KIRINOMA04。

主要参数：RGB-HM；α0/.35/.7/1；右下角排除。

选择理由与研究问题：观察同图同参考强度；参考含橙色沙发。局限：沙发影响尚无排除对照；虚化来自原图。

## F10 低阶颜色迁移横向比较

[打开图像](F10-comparison.png) · 原产物：[outputs/e03-20261213-02/coffee/ref-04/comparison.png](../../../outputs/e03-20261213-02/coffee/ref-04/comparison.png)

实验：e03；输入/参考：coffee；KIRINOMA04。

主要参数：RGB/Lab-HM、L-only/ab-only、Reinhard、MKL；α.7。

选择理由与研究问题：坐标选择与跨通道统计的影响。局限：不是风格排名；相同掩膜/800px。

## F11 自然场景的低阶统计迁移

[打开图像](F11-comparison.png) · 原产物：[outputs/e03-20261213-02/river/ref-04/comparison.png](../../../outputs/e03-20261213-02/river/ref-04/comparison.png)

实验：e03；输入/参考：river；KIRINOMA04。

主要参数：同F10，α.7。

选择理由与研究问题：植被颜色变化与参考内容混合。局限：暖化不是自动错误，不能断言复古成功。

## F12 跨阶段核心方法对照

[打开图像](F12-overview-ref04.png) · 原产物：[outputs/color-research-review-20261213-01/overview-ref04.png](../../../outputs/color-research-review-20261213-01/overview-ref04.png)

实验：cross；输入/参考：coffee/chair/river；固定KIRINOMA04。

主要参数：RGB-HM、MKL、RGB-IDT50、EMD、SW-LUT及双正则；α.7。

选择理由与研究问题：同参考展示方法差异。局限：展示选择非统计优胜筛选；无新处理。

## F13 IDT迭代全图

[打开图像](F13-comparison.png) · 原产物：[outputs/e04-20261213-01/coffee/ref-01/comparison.png](../../../outputs/e04-20261213-01/coffee/ref-01/comparison.png)

实验：e04；输入/参考：coffee；KIRINOMA01。

主要参数：RGB/Lab-IDT 1/5/10/20/50；η1；seed42；α.7。

选择理由与研究问题：对比迭代/空间及RGB-HM基线。局限：拟合各≤4096色；非全量精确PDF迁移。

## F14 IDT暗部颗粒

[打开图像](F14-crops.png) · 原产物：[outputs/e04-20261213-01/coffee/ref-04/crops.png](../../../outputs/e04-20261213-01/coffee/ref-04/crops.png)

实验：e04；输入/参考：coffee中心原尺寸裁切；KIRINOMA04。

主要参数：同F13，参考换04。

选择理由与研究问题：Lab-IDT红黑颗粒未随50次消失。局限：裁切只代表该区域；颜色偏移非唯一问题。

## F15 IDT另一场景的结构保持

[打开图像](F15-crops.png) · 原产物：[outputs/e04-20261213-01/chair/ref-10/crops.png](../../../outputs/e04-20261213-01/chair/ref-10/crops.png)

实验：e04；输入/参考：chair 20432040窗外裁切；KIRINOMA10。

主要参数：同F13，α.7。

选择理由与研究问题：窗格可辨认，迭代改变植被颜色。局限：保留结构不等于审美成功。

## F16 OT离散计划与插值结果

[打开图像](F16-comparison.png) · 原产物：[outputs/e05-20261213-01/coffee/ref-04/comparison.png](../../../outputs/e05-20261213-01/coffee/ref-04/comparison.png)

实验：e05；输入/参考：coffee；KIRINOMA04。

主要参数：EMD/Sinkhorn RGB/Lab；K256；ε.02；4近邻位移；α.7。

选择理由与研究问题：EMD块面与Sinkhorn平滑取舍。局限：计划残差小不等于全图分布精确。

## F17 SW-LUT窗面伪影

[打开图像](F17-comparison.png) · 原产物：[outputs/e06-20261213-01/coffee/ref-04/comparison.png](../../../outputs/e06-20261213-01/coffee/ref-04/comparison.png)

实验：e06；输入/参考：coffee；KIRINOMA04。

主要参数：仿射/9³LUT；1024色；32方向；100步；lr.01；α.7。

选择理由与研究问题：LUT红环与块面失败。局限：固定预算，不代表所有LUT必然失败。

## F18 SW-LUT墙砖与边缘伪影

[打开图像](F18-comparison.png) · 原产物：[outputs/e06-20261213-01/chair/ref-04/comparison.png](../../../outputs/e06-20261213-01/chair/ref-04/comparison.png)

实验：e06；输入/参考：chair；KIRINOMA04。

主要参数：同F17。

选择理由与研究问题：另一场景的红青边缘与纹理。局限：不把色彩本身判为错误，关注局部等级。

## F19 正则化消融

[打开图像](F19-comparison.png) · 原产物：[outputs/e07-20261213-01/coffee/ref-04/comparison.png](../../../outputs/e07-20261213-01/coffee/ref-04/comparison.png)

实验：e07；输入/参考：coffee；KIRINOMA04。

主要参数：LUT；(λid,λsm)=(0,0)/(.1,0)/(0,.1)/(.1,.1)；其余同F17。

选择理由与研究问题：平滑减红环，identity限制变化。局限：仍有偏移，不能声称伪影全消除。

## F20 固定映射跨图复用

[打开图像](F20-heldout-ref04.png) · 原产物：[outputs/color-research-review-20261213-01/heldout-ref04.png](../../../outputs/color-research-review-20261213-01/heldout-ref04.png)

实验：cross；输入/参考：coffee→chair / chair→river / river→coffee；KIRINOMA04。

主要参数：四种E07固定LUT；不重拟合；α.7；含新图自适应RGB-HM控制。

选择理由与研究问题：结构局部保留与红墙/红树失败同列。局限：证明可应用，不证明跨场景风格成功。

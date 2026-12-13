# E02 更换照片输入：固定黑白算法对照

2026-12-13。用户要求明确算法并使用新下载 photo_ 开头的图片重试。输入为 data/photo_2024-07-14_08-20-37.jpg，SHA-256 ee5282267cb8fd0815a3abfe8604c80abc43f5307771076c34dc2849b9ad687b，工作尺寸 [599, 800]。原始页面/作者和许可未提供，按 local_asset 如实记录，仅本地预览，不臆造来源。本轮未改代码、未改图片文件。

## 算法与控制

全局灰度直方图规定化：规范化sRGB、EXIF和尺寸后，按0.299R+0.587G+0.114B转8bit编码灰度；固定256 bins，使用目标CDF首次达到或超过输入CDF的下分位数LUT，累计计数用整数交叉乘积比较。灰度原图与映射结果按α混合，再裁剪及半偶量化导出。α=0是灰度基线，α=1完整匹配。没有学习模型、分割、局部增强或颗粒。

保持六张参考、α=0/.25/.5/.75/1、长边上限800和LANCZOS不变，不放大。无随机过程。核对六组run.json确认source_sha256、config和reference原图SHA与上一轮奶龙黑白实验相同；只更换输入。全部30张结果已保存，新目录 outputs/e02-photo-monochrome-20261213-01，各组含完整LUT/CDF、来源、环境及代码散列；摘要 E02-photo-monochrome-run.json。

## 实际观察

固定190×260单元总览已查看。新输入的人物、衣服、天空和旗帜结构可读，未见奶龙实验那样的轮廓杂块或整个人物成为剪影。不同模板的明暗变化清楚：参考1使画面压暗，参考4和6显著提亮；高强度下天空与脸部的部分细节看起来偏淡。该观察未完成原尺寸局部审查，不能把“看起来偏淡”直接认定为裁切过曝。

α=1与参考的CDF最大差按六组依次为0.0127、0.0166、0.0242、0.0267、0.0217、0.0262（四位小数）。说明分布近似匹配，不能代替自然度或复古感评价。所有30张实际PNG逐像素R=G=B；所有α=0均与grayscale.png一致。

白底比例以外，场景、颜色与结构都随换图改变，因此不能从此次换输入就独立证明奶龙失败完全由白底造成。本轮是单张照片的Agent观察，无人群偏好结论，未选最佳默认或进入彩色。等待用户审查。

## 复现

在项目根用原 CLI：

```bash
PYTHONPATH=src .venv/bin/python -m filmlab e02 --input data/photo_2024-07-14_08-20-37.jpg --reference data/retro-monochrome-portrait.jpg --provenance outputs/e02-photo-monochrome-20261213-01/provenance-06.json --output outputs/e02-photo-bw-new --mode monochrome --alphas 0 .25 .5 .75 1 --max-edge 800
```

输出目录必须不存在。全批次脚本在本机任务 evidence/photo_monochrome_batch.py。

# FilmLab — 直方图规定化复古滤镜

图像处理与内容分析课程项目。依据第六讲第 45 页选题，以参考图的 RGB 通道累积分布生成色调模板，通过直方图规定化和强度混合迁移色调。

E01 数值实现、RGB/黑白处理与本地交互网页已完成；已开展有限照片对照、CLAHE 与局部 RGB-HM 扩展实验，E11 离线研究完成，89 项测试通过。请从[视觉审查包](outputs/final-visual-review-20261214-01/README.md)查看七图，另有[单图审阅](outputs/rio-ref01-review-20261214-01/index.html)对照参考 01 下的咖啡与 RIO。

## 开始

需要 Python 3.11 或更新版本；本机已创建 `.venv`（Python 3.14.6），可直接激活。重新创建时请确认所选解释器版本：

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[imaging,test]'
filmlab --help
python -m filmlab --version
```

仅标准库即可检查入口：`PYTHONPATH=src .venv/bin/python -m filmlab --help`。

## 范围

首版：图片输入、固定 RGB CDF 模板、分通道规定化、α 强度混合、PNG 导出和诊断图。核心验证完成后再做简单交互界面。目标为复古色调迁移；不承诺胶片物理仿真或所有照片通用。

## 导航

- [当前状态](STATUS.md)：阶段与下一步入口。
- [实验规范](docs/experiments.md)：配置、来源、指标和视觉观察要求。
- [首个实验](experiments/E01.md)：灰度规定化的数值验证，已完成；结果见 [E01 报告](experiments/E01-report.md)。
- [输入登记](data/README.md)：来源和许可记录。
- `src/filmlab/`：Python 包和 CLI。
- `tests/`：算子及 CLI 配置、复跑和覆盖保护测试。
- `configs/`、`templates/`：验证后的实验参数与色调模板。
- `outputs/`：本地实验输出，不入库。

设计草案与协作交接位于本地 `.agent/`，入口为 `AGENTS.md`。项目与 Monet / Monet-v2 独立，不复制旧项目的算法和素材。

## E01 数值实验（仅需标准库）

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=src .venv/bin/python -m filmlab e01 --config configs/e01.json --output outputs/e01-new
```

输出目录必须不存在，保存完整计数、CDF、LUT、混合与量化结果。输入约定为非空扁平 8 bit 整数序列，固定 256 bins；本命令仅处理合成数组；二维图片使用 E02 入口。

## E02 RGB 图片对照

安装 imaging 依赖后按 [E02 任务](experiments/E02.md) 登记图片来源并运行 `filmlab e02`。默认输出五档 α、PNG 对照图、参考模板及完整通道诊断；参见 [实现验证记录](experiments/E02-implementation.md)。

黑白预览可用 `filmlab e02 ... --mode monochrome`；α=0是灰度基线，强度只控制灰度规定化。六参考首轮见 [黑白效果记录](experiments/E02-monochrome-report.md)。

## 本地网页演示

```bash
PYTHONPATH=src .venv/bin/python -m filmlab serve --port 8765
```

打开 http://127.0.0.1:8765 。支持输入/参考上传、现有示例、黑白/彩色模式、α滑块、前后预览和PNG下载。使用原有Python算子，长边最多800像素，黑白0%为灰度基线。详见 [使用说明](docs/web-demo.md)。

## 最新窗景输入对照

网页使用用户选定的雨窗咖啡与窗边椅子，旧人物输入已归档。[实验报告](experiments/E02-window-inputs-report.md)记录全局强度扫描、局部HM比较与实际限制；原图、参考及完整结果只留本地，源码仓库不附带第三方素材。

## 多维颜色迁移研究（离线）

```bash
python -m pip install -e '.[imaging,test,research]'
PYTHONPATH=src python -m unittest discover -s tests -v
MPLCONFIGDIR=/tmp/filmlab-mpl PYTHONPATH=src python experiments/color_compare.py outputs/e03-new e03
```

阶段参数支持 `e03` 至 `e07`，应按顺序验证并运行。入口默认使用已登记的本地窗景、河道和KIRINOMA参考1/4/10；缺失素材需按原登记定位，不下载替代。输出目录必须不存在。统一默认参数见 `configs/color-research.json`，实际参数保存在运行记录及每种模型JSON；数学依据、采样约定和工程变体见 [研究方案](experiments/E03-E07-design.md)。网页仍使用原全局HM。

`filmlab.color_transfer.fit/apply/save_map/load_map` 提供浮点Lab-HM、Reinhard、MKL、IDT及历史RGB-HM适配。`transport.fit_ot` 提供带权代表色EMD/Sinkhorn，`sw_optimize.fit_sw` 提供显式仿射/LUT的SW优化；后两者返回的映射同样通过 `apply` 应用，强度按编码sRGB混合。所有拟合入口支持参考掩膜，随机方法显式使用种子。低阶与迭代映射也可导出，但复用到另一照片不会重新适应该照片的源统计，不保证风格泛化。

可选研究依赖不影响历史标准库/Pillow路径。NumPy解析梯度已实现SW优化，无需安装PyTorch。第三方原图及完整实验产物继续仅留本地。

本轮实际结果见 [E03–E07总报告](experiments/color-research-report.md)：576张强度对照与36张跨图映射已完成，分布匹配改善伴随视觉/结构取舍，尚无跨场景稳定优胜算法。

## 阶段成果整理

[E01–E07阶段成果索引](reports/phase1-color-transfer/README.md)整理研究过程、数学依据、课程联系、20张核心对照图、五类量化图和下一阶段颗粒动机；仅提取已有证据，第三方图片留本地。

## E08–E10 参考驱动颗粒（离线）

新增独立Lab-L颗粒模型与18张颜色对照、8张颗粒对照、6张联合展示（复用基线）。[E09研究报告](experiments/E09-report.md)记录规定化、条件统计、视觉观察与限制；[E08](experiments/E08-report.md)/[E10](experiments/E10-report.md)记录固定颜色和联合效果。本地汇报入口 `outputs/grain-research-20261213-01/presentation/README.md`。87项测试通过；分布匹配有效，审美优势未确认，空间相关尚未复现。Web与默认滤镜保持原实现。复跑参见[任务](experiments/E08.md)。

## E11 空间相关颗粒

[实验与复跑](experiments/E11.md) · [研究报告](experiments/E11-report.md)。G04-B 保留了残差幅度匹配并改善一阶空间相关，低频能量仍偏高。未调整 Web 默认值。审查包仅在本地生成。

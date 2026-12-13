# FilmLab — 直方图规定化复古滤镜

图像处理与内容分析课程项目。依据第六讲第 45 页选题，以参考图的 RGB 通道累积分布生成色调模板，通过直方图规定化和强度混合迁移色调。

E01 数值实现、RGB/黑白处理与本地交互网页已完成；已开展有限照片对照、CLAHE 与局部 RGB-HM 扩展实验，最近一次全套 58 项测试通过。当前视觉效果尚未达到用户预期，研究与评价继续进行。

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

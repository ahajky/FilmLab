# E02：替换窗景输入后的强度与局部HM对照

2026-12-13。按用户选择，以Pexels雨窗咖啡杯（40108253）和自然光窗边椅子（20432040）替换两张人物输入；未采用夜景候选。旧照片字节不变，归档到data/archive/20261213-cafe-inputs，cafe-inputs-20261213.json增加原路径及新路径。历史实验记录与输出不改；历史记录中的旧图片路径按此登记定位。新来源、许可核查日期、尺寸和SHA-256见data/window-inputs-20261213.json。

## 本轮控制

先固定算法只换输入：RGB通道独立全局HM，18张原KIRINOMA参考，α=0/.35/.7/1，编码sRGB，长边800，右下角(.70,.92,1,1)统计排除。参考原图和水印不修改。36个α0均与规范化输入逐像素相等；全部参考散列和算法参数与历史批次一致。

随后固定新输入做局部对照：参考1/4/10，α=.7，4×4输入分块，每块朝同一参考全局CDF映射，β=0/.25/1，空间双线性插值。没有加入CLAHE。六个全局控制与本轮强度扫描α=.7逐像素相同。局部算法解释见E02-local-hm-report.md。

## 结果与个人观察

已查看两输入全部18参考的α=.7总览、咖啡1/4/10强度图，以及两输入1/4/10局部对照。不是盲评，没有用户满意度验收。

- 雨窗咖啡：适合展示色调迁移。原图已经有玻璃柔化、灰青窗景与暖棕窗框；暖色参考1/4使窗框和杯垫更暖，参考10带来明显青调。部分参考的差异仍较轻微。柔化/雨滴本身来自原图，不能归功于HM。
- 窗边椅子：冷暖与亮暗迁移可见，参考10使墙面更青；墙砖、窗格、椅子和窗外绿植仍然清晰，没有自然变成参考图那种柔和虚化。这说明题材相近也不能保证氛围等价。
- 强局部：咖啡窗上斑点/纹理更突出，椅子墙面纹理及局部色差更强，原有光照关系受到更多干预。β=.25接近全局；β=1未显示稳定优势。暂保留全局HM为网页主线，局部为离线实验。

参考4的汇总比较图是预先固定展示参考的例子，不是从18组中按效果最优筛选。上述观察限于本轮观看尺度，不推广为人群评价或完整质量结论。

## 运行与复现

```sh
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python experiments/e02_cafe_sweep.py outputs/e02-window-kirinoma-new data/window-inputs-20261213.json
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python experiments/e02_local_hm_compare.py outputs/e02-window-local-new data/window-inputs-20261213.json outputs/e02-window-kirinoma-new
```

脚本保留原有默认输入以复现旧实验，新增可选登记路径，case取登记中的字段。原有全局扫描仍检查outputs/e02-kirinoma-20261213-01历史控制的参考散列/参数；局部批次以指定扫描目录为逐像素控制。源素材与历史控制需在本地，未随Git分发；不能把仅克隆代码声称为已具备全部真实照片实验数据。

完整产物：
- outputs/e02-window-kirinoma-20261213-01：逐组run.json、CDF/LUT、强度输出、来源、各图散列及全部参考总览。
- outputs/e02-window-local-hm-20261213-01：逐块诊断、总览、comparison-ref04.png、run.json。
- 本报告的紧凑运行索引：E02-window-inputs-run.json。

## 网页与验证

网页示例已替换为“雨窗咖啡杯 · Manolya”和“自然光窗边椅子 · Adil”，绿植对照保留；旧两人物不再出现在API示例中。服务已重启在http://127.0.0.1:8765。通过实际HTTP接口核对新示例字节等于登记原图，并分别验证参考4/α=.7/遮罩开启的网页输出与离线结果逐像素相同。未进行本轮浏览器布局审查。

全套58项测试通过，JavaScript语法检查通过；初次在受限沙箱执行时HTTP测试受本地端口绑定权限阻止，随后在获准环境完整通过。两批产物散列核对通过。测试与数值差不作为艺术质量证据。

## 素材与提交范围

雨窗照片作者Manolya İzgi Gezgin，原页面：https://www.pexels.com/photo/cozy-coffee-cup-on-table-by-rainy-window-40108253/ 。椅子照片作者Adil Ahnaf，原页面：https://www.pexels.com/photo/a-chair-sits-in-front-of-a-window-in-a-room-20432040/ 。2026-12-13查看两图页面并核对Pexels License：https://www.pexels.com/license/ 。原图下载字节不修改、不入Git。KIRINOMA身份/逐图原始页面及许可仍未独立核实，仅本地课程实验，参考与含参考的产物不提交。

本轮整理为FilmLab首个Git检查点，涵盖此前尚未提交的原型、测试、正式实验记录和本轮输入替换。AGENTS.md/.agent/、虚拟环境、第三方原图和大型实验产物均排除。未配置远程，提交仅保存于本地。

当前结论：新咖啡图更适合讲解色调变化，仍不能据此宣称已完成令人满意的胶片风生成。后续先由用户评价具体组，再决定目标是调色、柔化还是局部光感，避免继续无目标地堆算子。

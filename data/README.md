# 图像来源登记

素材已到位，详见文末登记。优先使用自拍或许可明确的素材；不直接继承 Monet 的第三方图片。

后续逐图记录：本地文件名、角色（输入/参考）、原始页面、作者、许可及核查日期、允许的使用范围、SHA-256、裁切或缩放。参考图生成的模板也应关联来源，是否可公开单独核查。

原图位于 inputs/，参考图位于 references/，默认均不提交。

## E02 选图待办

用户自行在 Unsplash / Pexels 选图，素材现已收到，见下方登记。建议 3 输入×2 参考，保留各图原始页面。运行需提供逐对 provenance JSON，字段见 ../experiments/E02.md；记录字段存在不等于自动核实了许可，执行真实实验前仍须核查链接。合成验证图片为项目自建渐变，留在 outputs/，不混入真实照片集。

## 用户选图登记（2026-12-13）

收到 data 根目录 6 张参考图：5 张保留 Pexels 下载名；README.jpg 已按内容改名 retro-monochrome-portrait.jpg，图像字节未改，原始页面/作者未知，不臆造 Pexels 文件编号。

用户指定黄色奶龙为输入：从 ../BM3D/images/character_yellow.jpg 原样复制至 inputs/character_yellow.jpg，原件未改。BM3D 文档未记录原始作者、页面和许可，当前不能声称已核实素材许可。

逐文件散列与来源状态见 [assets-20261213.json](assets-20261213.json)。本轮仅整理素材，未执行强度实验。Pexels 文件名仅提供来源线索，尚需核对逐图页面；不以虚构的作者/许可信息满足程序字段。图片均留本地并忽略提交。

## 新输入（2026-12-13）

用户指定 data/photo_2024-07-14_08-20-37.jpg 作为新输入，原始页面/作者/许可未提供，按local_asset如实记录并仅作本地预览。原文件保留，散列见 ../experiments/E02-photo-monochrome-run.json。奶龙历史实验完整保留。

## 黑白参考归档（2026-12-13）

六张黑白参考已移动至 archive/20261213-monochrome-references/，manifest.json 保留原路径与散列。历史实验记录和输出不改，复现时按清单定位。黄色角色图片保留作历史输入，但不进入网页示例。当前仅保留photo_照片为网页输入示例，参考图请上传新选图片。

## KIRINOMA新参考（2026-12-13）

用户整理目录：inputs/输入图片示例.jpg、日系复古/（此前四参考）、KIRINOMA/（18参考）。KIRINOMA归属来自用户说明，逐图页面/作者身份/许可未独立核实；保留水印，仅本地使用。现支持以二值遮罩排除右下角统计区域而不更改原图，范围及散列见../experiments/E02-kirinoma-run.json。

## 已选咖啡馆输入（2026-12-13）

用户选定此前候选前两张：Pexels 29457534（Marcus Queiroga Silva）、34802321（Marina Grechko）；后两张不加入。已从原始下载链接保存到inputs，原图字节未修改。原始页面、下载URL、作者、Pexels License核查日期、尺寸与SHA-256见cafe-inputs-20261213.json。第一张有玻璃反射及冷暖光线，第二张原图已有强暖黄/暗绿调色，不能作为未处理RAW。原绿植图保留作对照。

## 当前窗景输入（2026-12-13）

用户用Pexels 40108253（Manolya İzgi Gezgin）和20432040（Adil Ahnaf）替换两人物示例，新登记window-inputs-20261213.json。旧图移动到archive/20261213-cafe-inputs，cafe-inputs-20261213.json保留original_file和当前file，散列不变；历史输出不改。第三方原图均不入Git。

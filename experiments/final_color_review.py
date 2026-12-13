"""Build an additional cross-stage review; raw experiment directories stay intact."""
import sys,json,csv,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

def main(destination):
    dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
    roots={phase:Path(f'outputs/{phase}-20261213-'+('02' if phase=='e03' else '01')) for phase in ['e03','e04','e05','e06','e07']}
    methods=[('e03','rgb-hm-rgb'),('e03','mkl-rgb'),('e04','idt-rgb-iterations50'),('e05','emd-rgb-k256'),('e05','sinkhorn-rgb-k256'),('e06','sw-affine-rgb'),('e06','sw-lut-rgb'),('e07','sw-lut-rgb-identity0.1-smooth0.1')]
    allrows={k:list(csv.DictReader((root/'metrics.csv').open())) for k,root in roots.items()}
    lines=['# 多维颜色迁移研究：E03–E07', '', '三输入、三固定参考、800px、seed42、α .7/1，576张强度对照（含重复基线），另36张跨图映射输出。素材、配置、源码散列与环境见各阶段run.json。所有图像留在本地，不更换Web默认。', '', '## 核心方法指标（α=.7，九对等权平均）', '', '| 方法 | RGB SW2² | Lab SW2² | ΔE00 | L SSIM | 越界率 |', '|---|---:|---:|---:|---:|---:|']
    for phase,method in methods:
        rows=[r for r in allrows[phase] if r['method']==method and float(r['alpha'])==.7]
        keys=['rgb_sw2_squared','lab_sw2_squared','deltaE00_mean','source_luminance_ssim','out_of_gamut_pixels']
        vals=[np.mean([float(r.get(k) or 0) for r in rows]) if k in rows[0] else 0 for k in keys]
        lines.append('| '+method+' | '+' | '.join(f'{v:.5g}' for v in vals)+' |')
    lines+=['', '越界率是映射RGB裁剪前、α混合前的像素比例，不是最终饱和率。全量方法、α1与逐对指标见各阶段CSV，不能以跨图均值掩盖失败案例。SW为固定评价方向的采样近似，不能将其当作审美评分。', '', '## 复现与证据', '', '- 设计及工程变体：[方案](E03-E07-design.md)。', '- 阶段报告：'+', '.join(f'[{p.upper()}]({p.upper()}-report.md)' for p in roots), f'- 独立审查图目录：`{dest}`；overview-ref04.png固定α.7，采用相同场景与观看尺寸。', '- 原始研究依赖使用Python3.14验证通过；数学测试和历史回归不代表艺术效果合格。运行时间包括拟合诊断开销，尤其IDT轨迹评价，不能当作纯内核速度排名。', '', '## 可复用滤镜的范围', '', '所有新增方法均导出JSON映射，可直接应用其他规范化RGB输入。Reinhard/MKL仿射结构简单；LUT结构固定且可用平滑约束，较适合明确的滤镜参数化。IDT为多级曲线组合、OT为离散代表色位移插值，更依赖源色域覆盖。保存映射并不能消除源/参考场景内容对拟合结果的影响，跨图表现仍须实际查看。']
    Path('experiments/color-research-report.md').write_text('\n'.join(lines)+'\n')
    chosen=[('Original',None,None),('Reference',None,None)]+[(method,phase,method) for phase,method in methods if method not in ['sinkhorn-rgb-k256','sw-affine-rgb']]
    w,h=230,210;sheet=Image.new('RGB',(len(chosen)*w,3*h),'white');draw=ImageDraw.Draw(sheet)
    for row,case in enumerate(['coffee','chair','river']):
        for col,(name,phase,method) in enumerate(chosen):
            path=roots['e03']/case/'source.png' if name=='Original' else roots['e03']/case/'ref-04/reference.png' if name=='Reference' else roots[phase]/case/'ref-04'/method/'alpha-0.7.png'
            im=Image.open(path).convert('RGB');im.thumbnail((w-8,h-40));x,y=col*w,row*h;sheet.paste(im,(x,y+35));draw.text((x+2,y+2),name[:32],fill='black');draw.text((x+2,y+17),case,fill='black')
    sheet.save(dest/'overview-ref04.png')
    variants=['sw-lut-rgb-identity0-smooth0','sw-lut-rgb-identity0.1-smooth0','sw-lut-rgb-identity0-smooth0.1','sw-lut-rgb-identity0.1-smooth0.1']
    held=Image.new('RGB',(6*w,3*h),'white');hd=ImageDraw.Draw(held)
    for row,(fitcase,testcase) in enumerate([('coffee','chair'),('chair','river'),('river','coffee')]):
        base=roots['e07']/fitcase/'ref-04'
        paths=[('Unfitted input',base/variants[0]/'heldout-source.png'),('Fresh RGB-HM',roots['e03']/testcase/'ref-04/rgb-hm-rgb/alpha-0.7.png')]+[(v,base/v/'heldout.png') for v in variants]
        for col,(name,path) in enumerate(paths):
            im=Image.open(path).convert('RGB');im.thumbnail((w-8,h-40));x,y=col*w,row*h;held.paste(im,(x,y+35));hd.text((x+2,y+2),name[:32],fill='black');hd.text((x+2,y+17),f'{fitcase} fit -> {testcase}',fill='black')
    held.save(dest/'heldout-ref04.png')
    # Verify every recorded raw artifact hash, not just that files exist.
    verified=0
    for phase,root in roots.items():
        run=json.loads((root/'run.json').read_text())
        for path,expected in run['artifacts'].items():
            assert hashlib.sha256((root/path).read_bytes()).hexdigest()==expected,(phase,path)
            verified+=1
    (dest/'verification.json').write_text(json.dumps({'raw_artifacts_verified':verified,'expected_outputs':576,'actual_outputs':sum(len(v) for v in allrows.values()),'roots':{k:str(v) for k,v in roots.items()}},indent=2))
    print('Verified',verified,'raw artifacts',flush=True)
if __name__=='__main__': main(*sys.argv[1:])

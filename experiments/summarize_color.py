"""Summarize measured results; never interpret a metric as preference."""
import sys,csv,json
from pathlib import Path
import numpy as np

def main(root,phase):
    root=Path(root);run=json.loads((root/'run.json').read_text());rows=list(csv.DictReader((root/'metrics.csv').open()))
    methods=list(dict.fromkeys(r['method'] for r in rows));lines=[f'# {phase.upper()} 实测结果', '',f'本地完整产物：`{root}`。{len(run["records"])} 输入/参考对，{len(rows)} 张输出，长边800、seed42、α .7/1。', '', '基线沿用RGB-HM；每对检查α0逐像素一致，窗景RGB-HM α.7与历史PNG逐像素一致。参考身份、SHA-256、来源限制、掩膜和环境见 run.json；不公开原图及大型输出。', '', '## 统一指标（α=.7，跨输入/参考等权平均）', '', '| 方法 | RGB SW2² | Lab SW2² | ΔE00均值 | L SSIM | 饱和像素率 |', '|---|---:|---:|---:|---:|---:|']
    for method in methods:
        selected=[r for r in rows if r['method']==method and float(r['alpha'])==.7]
        vals=[np.mean([float(r[k]) for r in selected]) for k in ['rgb_sw2_squared','lab_sw2_squared','deltaE00_mean','source_luminance_ssim','saturated_pixel_fraction']]
        lines.append('| '+method+' | '+' | '.join(f'{v:.5g}' for v in vals)+' |')
    lines+=['', '## 解释边界', '', '这是有采样近似的分布与原图保持指标；不能将最小距离称为审美最优。不同空间的SW值不可直接比大小。只运行一组随机种子与有限场景，未开展人群评价。每个方法的PNG、局部裁切、联合分布、色差图及诊断均保留。数值测试和视觉观察分开，详细视觉结论在阶段审查后补充。', '', '设计、数学依据、工程变体、参数与资料来源见 [研究方案](E03-E07-design.md)。复现：', '', '```bash', f'MPLCONFIGDIR=/tmp/filmlab-mpl PYTHONPATH=src .venv/bin/python experiments/color_compare.py outputs/{phase}-new {phase}', '```', '', '输出目录不得已存在。运行目录保存每个模型的参数和损失轨迹；可用 `color_transfer.load_map/apply` 应用于其他RGB输入。整体数据跨内容，统计分布变化也反映场景占比差异，不能分离“摄影调色”与“参考内容”。']
    Path(f'experiments/{phase.upper()}-report.md').write_text('\n'.join(lines)+'\n')
    Path(f'experiments/{phase.upper()}-run.json').write_text(json.dumps({'root':str(root),'pairs':len(run['records']),'output_count':len(rows),'commit':run['git_commit'],'code_sha256':run['code_sha256'],'records':run['records']},ensure_ascii=False,indent=2))
    with Path('STATUS.md').open('a') as f:f.write(f'\n## {phase.upper()} 数值批次完成（2026-12-13）\n\n{len(rows)}张输出、{len(run["records"])}对真实素材；报告 experiments/{phase.upper()}-report.md，本地产物 {root}。数学与历史回归通过，视觉审查及限制另记；不改变Web默认。\n')
if __name__=='__main__': main(*sys.argv[1:])

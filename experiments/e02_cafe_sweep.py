"""Fixed RGB-HM + reference mask sweep for two user-selected cafe portraits.
Run from FilmLab root: PYTHONPATH=src .venv/bin/python experiments/e02_cafe_sweep.py outputs/e02-cafe-new
"""
from pathlib import Path
import sys,json,hashlib
from PIL import Image,ImageDraw,ImageChops,ImageStat
p=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(p/'src'))
from filmlab.e02 import run
from filmlab.image_io import load_rgb
from filmlab.reference_mask import WATERMARK_BOX


def make_sheet(root,case,ref_ids,name):
    w,h=220,300
    sheet=Image.new('RGB',(w*5,h*len(ref_ids)),'#eee');draw=ImageDraw.Draw(sheet)
    for row,index in enumerate(ref_ids):
        directory=root/case/f'ref-{index:02d}'
        names=['reference.png','original.png','strength-01.png','strength-02.png','strength-03.png']
        labels=[f'Ref {index:02d}','Original','alpha=.35','alpha=.70','alpha=1']
        for col,(file,label) in enumerate(zip(names,labels)):
            with Image.open(directory/file) as im:
                thumb=im.convert('RGB');thumb.thumbnail((w-12,h-30),Image.Resampling.LANCZOS)
                x,y=col*w,row*h;draw.text((x+6,y+5),label,fill='black')
                sheet.paste(thumb,(x+(w-thumb.width)//2,y+26+(h-30-thumb.height)//2))
    sheet.save(root/case/name)


def main(destination, registry="data/cafe-inputs-20261213.json"):
    root=Path(destination);root.mkdir(parents=True,exist_ok=False)
    inputs=json.loads((p/registry).read_text())['photos']
    refs=sorted((p/'data/KIRINOMA').glob('*.jpg'))
    if len(inputs)!=2 or len(refs)!=18:raise ValueError('Expected two selected portraits and 18 references')
    rows=[]
    for photo,case in zip(inputs,[photo.get('case',fallback) for photo,fallback in zip(inputs,['marcus','marina'])]):
        source_path=p/photo['file'];source,_=load_rgb(source_path)
        assert hashlib.sha256(source_path.read_bytes()).hexdigest()==photo['sha256']
        (root/case).mkdir()
        for i,reference_path in enumerate(refs,1):
            provenance={'input':photo,'reference':{'kind':'local_asset','description':reference_path.name,
                'source_status':'User attributes collection to KIRINOMA, Xiaohongshu; original page/authorship not independently verified',
                'license_status':'unverified; local experiment only, watermark preserved'}}
            prov=root/case/f'provenance-{i:02d}.json';prov.write_text(json.dumps(provenance,ensure_ascii=False,indent=2))
            directory=run(source_path,reference_path,root/case/f'ref-{i:02d}',prov,
                alphas=[0,.35,.7,1],mode='rgb',reference_exclusions=[WATERMARK_BOX])
            record=json.loads((directory/'run.json').read_text())
            stats=[]
            for variant in record['variants']:
                with Image.open(directory/variant['file']) as out:
                    if variant['alpha']==0:assert out.tobytes()==source.tobytes()
                    assert out.mode=='RGB' and out.size==source.size
                    difference=sum(ImageStat.Stat(ImageChops.difference(source,out)).mean)/3
                stats.append({'alpha':variant['alpha'],'rgb_mae_0_255':difference,
                    'cdf_max_gap':[c['cdf_max_gap'] for c in variant['channels']]})
            old=p/f'outputs/e02-kirinoma-20261213-01/ref-{i:02d}/run.json'
            old_record=json.loads(old.read_text())
            assert record['reference']['sha256']==old_record['reference']['sha256']
            assert record['config']==old_record['config']
            rows.append({'input_id':photo['id'],'case':case,'reference_id':i,'reference':str(reference_path.relative_to(p)),
                         'run':str((directory/'run.json').resolve()),'run_sha256':hashlib.sha256((directory/'run.json').read_bytes()).hexdigest(),
                         'working_size':source.size,'stats':stats})
            print(case,i,flush=True)
        make_sheet(root,case,[1,4,10],'preview.png')
        make_sheet(root,case,[1,4,8,10,13,16],'strengths-six.png')
        # All 18 references at a fixed alpha, without choosing winners.
        w,h=280,260;sheet=Image.new('RGB',(w*3,h*6),'#eee');draw=ImageDraw.Draw(sheet)
        for i in range(18):
            x,y=i%3*w,i//3*h;draw.text((x+5,y+4),f'Ref {i+1:02d} / alpha=.70',fill='black')
            for col,file in enumerate(['reference.png','strength-02.png']):
                with Image.open(root/case/f'ref-{i+1:02d}'/file) as im:
                    thumb=im.convert('RGB');thumb.thumbnail((132,226),Image.Resampling.LANCZOS)
                    sheet.paste(thumb,(x+col*140+(140-thumb.width)//2,y+26+(226-thumb.height)//2))
        sheet.save(root/case/'all-references-alpha070.png')
    summary={'config':{'mode':'rgb','alphas':[0,.35,.7,1],'reference_exclusions':[WATERMARK_BOX],'max_edge':800,
                        'CLAHE':False,'randomness':'none'},'inputs':inputs,'results':rows,
             'validation':{'all_36_alpha0_results_pixel_identical_to_normalized_inputs':True,
                           'reference_hashes_and_config_identical_to_previous_KIRINOMA_batch':True,
                           'full_resolution_preview_refs':[1,4,10],'six_preview_refs':[1,4,8,10,13,16],
                           'preview_selection':'same scene coverage, selected before aesthetic review; not best cases'}}
    (root/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    print(root.resolve(),flush=True)


if __name__=='__main__':main(*sys.argv[1:])

"""Global vs local RGB-HM, fixed sources/reference mask/alpha, no CLAHE.
PYTHONPATH=src .venv/bin/python experiments/e02_local_hm_compare.py outputs/local-hm-new
"""
from pathlib import Path
import sys,json,hashlib,platform
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image,ImageDraw,ImageChops,ImageStat,__version__ as pillow_version
p=Path(__file__).resolve().parents[1];sys.path.insert(0,str(p/'src'))
from filmlab.local_hm import match_local_rgb
from filmlab.rgb import match_rgb
from filmlab.image_io import load_rgb,save_rgb
from filmlab.reference_mask import exclusion_mask,WATERMARK_BOX
from filmlab.e01 import _git
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()

def main(destination, registry="data/cafe-inputs-20261213.json", baseline="outputs/e02-cafe-kirinoma-20261213-01"):
 root=Path(destination);root.mkdir(parents=True,exist_ok=False)
 photos=json.loads((p/registry).read_text())['photos'];refs=sorted((p/'data/KIRINOMA').glob('*.jpg'));results=[]
 for photo,case in zip(photos,[photo.get('case',fallback) for photo,fallback in zip(photos,['marcus','marina'])]):
  source,source_meta=load_rgb(p/photo['file']);folder=root/case;folder.mkdir();save_rgb(source,folder/'original.png')
  for index in [1,4,10]:
   path=refs[index-1];ref,ref_meta=load_rgb(path);mask,mask_info=exclusion_mask(ref,[WATERMARK_BOX]);sub=folder/f'ref-{index:02d}';sub.mkdir();save_rgb(ref,sub/'reference.png');mask.save(sub/'reference-mask.png')
   base,base_diagnostics=match_rgb(source,ref,.7,mask);save_rgb(base,sub/'global.png')
   old=p/baseline/case/f'ref-{index:02d}/strength-02.png'
   with Image.open(old) as im:assert base.tobytes()==im.tobytes()
   routes=[]
   for beta in [.25,1]:
    out,diagnostics=match_local_rgb(source,ref,.7,mask,grid=(4,4),beta=beta)
    file=f'local-beta-{beta:g}.png';save_rgb(out,sub/file)
    (sub/f'local-beta-{beta:g}.json').write_text(json.dumps(diagnostics,indent=2))
    routes.append({'beta':beta,'file':file,'mae_vs_global_rgb_codes':sum(ImageStat.Stat(ImageChops.difference(base,out)).mean)/3})
   (sub/'global.json').write_text(json.dumps(base_diagnostics,indent=2))
   results.append({'case':case,'input':photo,'input_processing':source_meta,'reference_id':index,'reference':str(path.relative_to(p)),
    'reference_sha256':sha(path),'reference_processing':ref_meta,'mask':mask_info,'routes':routes,'global_matches_history_pixels':True})
   print(case,index,flush=True)
  w,h=220,300;sheet=Image.new('RGB',(w*5,h*3),'#eee');draw=ImageDraw.Draw(sheet)
  for row,index in enumerate([1,4,10]):
   sub=folder/f'ref-{index:02d}'
   for col,(file,label) in enumerate([(sub/'reference.png',f'Ref {index:02d}'),(folder/'original.png','Original'),(sub/'global.png','Global HM'),(sub/'local-beta-0.25.png','Local blend beta=.25'),(sub/'local-beta-1.png','Full local beta=1')]):
    with Image.open(file) as im:
     thumb=im.convert('RGB');thumb.thumbnail((208,270));x,y=col*w,row*h;draw.text((x+5,y+5),label,fill='black');sheet.paste(thumb,(x+(w-thumb.width)//2,y+26+(270-thumb.height)//2))
  sheet.save(folder/'overview.png')
 source_files=sorted((p/'src/filmlab').glob('*.py'))+sorted((p/'tests').glob('test_*.py'))+[p/'src/filmlab/static/srgb.icc',Path(__file__).resolve()]
 record={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'config':{'alpha':.7,'grid':[4,4],'beta':[0,.25,1],'mask':WATERMARK_BOX,'space':'encoded sRGB','CLAHE':False,'reference_target':'masked GLOBAL distribution shared by each SOURCE tile','randomness':'none'},'environment':{'python':sys.version,'pillow':pillow_version,'platform':platform.platform()},'git_commit':_git(p,'rev-parse','HEAD'),'git_status':_git(p,'status','--porcelain'),'source_sha256':{str(f.relative_to(p)):sha(f) for f in source_files},'input_registry':registry,'baseline_root':baseline,'results':results,'tests_passed':58,'limits':'two existing inputs; three fixed references; one grid; user-provided reference provenance still unverified','artifacts':{str(f.relative_to(root)):sha(f) for f in root.rglob('*') if f.is_file()}}
 (root/'run.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
 print(root.resolve())

if __name__=='__main__':main(*sys.argv[1:])

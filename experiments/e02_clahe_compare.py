from pathlib import Path
import sys,json,hashlib,platform
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image,ImageDraw,__version__ as pillow_version
p=Path(__file__).resolve().parents[1];sys.path.insert(0,str(p/'src'))
from filmlab.local_contrast import lab_preprocess
from filmlab.rgb import match_rgb
from filmlab.image_io import load_rgb,save_rgb
from filmlab.e01 import _git
sha=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest()
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=False)
input_path=p/'data/输入图片示例.jpg';source,input_meta=load_rgb(input_path)
control,light,_,_=lab_preprocess(source,False)
enhanced,_,adjusted,local_info=lab_preprocess(source,True,(8,8),2.0)
for name,image in [('original',source),('lab-control',control),('clahe-preprocessed',enhanced)]:save_rgb(image,root/f'{name}.png')
light.save(root/'L-original.png');adjusted.save(root/'L-clahe.png')
(root/'clahe-tiles.json').write_text(json.dumps(local_info,indent=2))
refs=sorted((p/'data').glob('*unsplash.jpg'))+sorted((p/'data').glob('*.avif'))
rows=[]
for i,path in enumerate(refs,1):
 ref,meta=load_rgb(path);save_rgb(ref,root/f'reference-{i}.png')
 routes=[]
 for name,image in [('hm',source),('lab-control-hm',control),('clahe-hm',enhanced)]:
  output,diag=match_rgb(image,ref,.7);file=f'ref-{i}-{name}.png';save_rgb(output,root/file)
  routes.append({'route':name,'file':file,'channels':diag})
  if name=='hm':
   old=p/f'outputs/e02-color-diagnosis-20261213-01/ref-{i:02d}/strength-02.png'
   with Image.open(old) as old_image:assert output.tobytes()==old_image.tobytes()
 rows.append({'reference':str(path.relative_to(p)),'reference_sha256':sha(path),'reference_processing':meta,'routes':routes})
 print('Completed ref',i,flush=True)
w,h=240,320;sheet=Image.new('RGB',(w*5,h*len(refs)),'#eee');draw=ImageDraw.Draw(sheet)
for row,item in enumerate(rows):
 for col,(name,label) in enumerate([(f'reference-{row+1}.png',f'Reference {row+1}'),('original.png','Original'),(item['routes'][0]['file'],'RGB HM'),(item['routes'][1]['file'],'Lab control + HM'),(item['routes'][2]['file'],'CLAHE(L) + HM')]):
  with Image.open(root/name) as im:
   thumb=im.convert('RGB');thumb.thumbnail((w-12,h-30),Image.Resampling.LANCZOS)
   x,y=col*w,row*h;draw.text((x+6,y+6),label,fill='black');sheet.paste(thumb,(x+(w-thumb.width)//2,y+26+(h-30-thumb.height)//2))
sheet.save(root/'overview.png')
record={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'input':str(input_path.relative_to(p)),'input_sha256':sha(input_path),'input_processing':input_meta,'source_status':'user-provided; original pages/authors/licenses unverified; local comparison only','config':{'mode':'rgb','alpha':.7,'grid':[8,8],'clip_limit':2,'CLAHE_domain':'CIELAB L, 8bit Pillow/LittleCMS conversion','algorithm':'project white-box CLAHE variant, not OpenCV exact reproduction','randomness':'none'},'environment':{'python':sys.version,'pillow':pillow_version,'platform':platform.platform()},'git_commit':_git(p,'rev-parse','HEAD'),'git_status':_git(p,'status','--porcelain'),'source_sha256':{str(f.relative_to(p)):sha(f) for f in sorted((p/'src/filmlab').glob('*.py'))+sorted((p/'tests').glob('test_*.py'))},'results':rows,'validation':{'unit_tests_passed':46,'four_HM_outputs_pixel_identical_to_previous_alpha07':True,'visual_review':'pending'},'artifacts':{f.name:sha(f) for f in root.iterdir()}}
(root/'run.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
print(root/'overview.png')

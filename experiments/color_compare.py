"""Controlled E03/E04 batch. Run from repository root; never overwrites."""
import sys,json,time,hashlib,subprocess,platform,csv
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from filmlab.image_io import load_rgb,save_rgb
from filmlab.reference_mask import exclusion_mask,WATERMARK_BOX
from filmlab.rgb import match_rgb
from filmlab.color_transfer import fit,apply,save_map,samples
from filmlab.color_metrics import evaluate


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def sheet(paths,dest,crop=False):
    w,h=210,190; out=Image.new('RGB',(w*4,h*((len(paths)+3)//4)),'white'); d=ImageDraw.Draw(out)
    for i,(name,p) in enumerate(paths):
        im=Image.open(p).convert('RGB')
        if crop:
            x,y=im.width//3,im.height//3; im=im.crop((x,y,min(x+190,im.width),min(y+155,im.height)))
        im.thumbnail((205,160)); x,y=(i%4)*w,(i//4)*h
        out.paste(im,(x,y+25)); d.text((x+2,y+3),name,fill='black')
    out.save(dest)


def plots(source,reference,mask,output,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from skimage.color import rgb2lab,deltaE_ciede2000
    s,o,r=samples(source),samples(output),samples(reference,mask)
    fig,axes=plt.subplots(2,4,figsize=(12,6))
    for row,space in enumerate(['rgb','lab']):
        a,b=(o,r) if space=='rgb' else (rgb2lab(o),rgb2lab(r))
        for j in range(3):
            axes[row,j].hist(a[:,j],bins=64,density=True,histtype='step',label='Output')
            axes[row,j].hist(b[:,j],bins=64,density=True,histtype='step',label='Masked ref')
            axes[row,j].set_title(f'{space} {j}')
        axes[row,3].scatter(a[::100,1],a[::100,2],s=1,alpha=.25)
        axes[row,3].scatter(b[::100,1],b[::100,2],s=1,alpha=.25)
        axes[row,3].set_title(f'{space} joint channels 1/2')
    axes[0,0].legend();fig.tight_layout();fig.savefig(path/'distributions.png');plt.close(fig)
    delta=deltaE_ciede2000(rgb2lab(s),rgb2lab(o)).reshape(source.height,source.width)
    plt.imsave(path/'deltaE00.png',delta,cmap='magma',vmin=0,vmax=50)


def main(destination,phase='e03'):
    root=Path(destination);root.mkdir(parents=True,exist_ok=False)
    start_hashes={str(p):sha(p) for base in ['src','tests','experiments'] for p in Path(base).rglob('*.py')}
    photos=json.loads(Path('data/window-inputs-20261213.json').read_text())['photos']
    extra=Path('data/inputs/输入图片示例.jpg')
    if extra.exists(): photos.append({'case':'river','file':str(extra),'source':'data/README.md; user supplied; license unverified'})
    refs=sorted(Path('data/KIRINOMA').glob('*.jpg'))
    registry=json.loads(Path('experiments/E02-kirinoma-run.json').read_text())
    for index in [1,4,10]:
        expected=next(r for r in registry['results'] if r['id']==index)
        assert sha(refs[index-1])==expected['sha256'], 'Reference identity changed'
    routes=[('rgb-hm','rgb',{})]
    if phase=='e03':
        routes += [('lab-hm','lab',{}),('lab-hm','lab',{'chroma':0}),('lab-hm','lab',{'luma':0}),('reinhard','lalphabeta',{}),('reinhard','lab',{}),('mkl','rgb',{}),('mkl','lab',{})]
    elif phase=='e04': routes += [('idt',space,{'iterations':n}) for space in ['rgb','lab'] for n in [1,5,10,20,50]]
    if phase=='e05': routes += [(method,space,{'k':256}) for method in ['emd','sinkhorn'] for space in ['rgb','lab']]
    if phase=='e06': routes += [(method,'rgb',{}) for method in ['sw-affine','sw-lut']]
    if phase=='e07': routes += [('sw-lut','rgb',{'identity':a,'smooth':b}) for a,b in [(0,0),(.1,0),(0,.1),(.1,.1)]]
    rows=[]; records=[]
    for photo in photos:
        source,smeta=load_rgb(photo['file']);folder=root/photo['case'];folder.mkdir();save_rgb(source,folder/'source.png')
        for index in [1,4,10]:
            ref,rmeta=load_rgb(refs[index-1]);mask,maskinfo=exclusion_mask(ref,[WATERMARK_BOX])
            sub=folder/f'ref-{index:02d}';sub.mkdir();save_rgb(ref,sub/'reference.png');mask.save(sub/'mask.png')
            overview=[('Source',folder/'source.png'),('Reference',sub/'reference.png')]
            for method,space,params in routes:
                label=f'{method}-{space}'+''.join(f'-{k}{v}' for k,v in params.items());route=sub/label;route.mkdir()
                start=time.perf_counter()
                if method in ['emd','sinkhorn']:
                    from filmlab.transport import fit_ot
                    model=fit_ot(source,ref,method,space,reference_mask=mask,**params)
                elif method.startswith('sw-'):
                    from filmlab.sw_optimize import fit_sw
                    model=fit_sw(source,ref,method,reference_mask=mask,**params)
                else: model=None if method=='rgb-hm' else fit(source,ref,method,space,reference_mask=mask,**params)
                if model: save_map(model,route/'map.json')
                fit_time=time.perf_counter()-start
                if model and 'trace' in model:
                    import matplotlib.pyplot as plt
                    trace=model['trace']
                    for key in (['sw2_squared','update_rms','source_rms'] if method=='idt' else ['style','identity','smooth','total']): plt.plot([t.get('iteration',t.get('step')) for t in trace],[t[key] for t in trace],label=key)
                    plt.legend();plt.xlabel('Iteration');plt.ylabel(f'{space} diagnostic (separate scales)');plt.savefig(route/'convergence.png');plt.close()
                for alpha in [.7,1.]:
                    start=time.perf_counter()
                    output,diag=match_rgb(source,ref,alpha,mask) if model is None else apply(source,model,alpha)
                    elapsed=time.perf_counter()-start;file=route/f'alpha-{alpha:g}.png';save_rgb(output,file)
                    metrics=evaluate(source,output,ref,mask)
                    row=dict(case=photo['case'],reference=index,method=label,alpha=alpha,fit_seconds=fit_time,apply_seconds=elapsed,**metrics)
                    if model: row.update(diag)
                    rows.append(row)
                    (route/f'diagnostics-{alpha:g}.json').write_text(json.dumps(diag,allow_nan=False))
                    if alpha==.7:
                        overview.append((label,file));plots(source,ref,mask,output,route)
                zero=match_rgb(source,ref,0,mask)[0] if model is None else apply(source,model,0)[0]
                assert zero.tobytes()==source.tobytes()
                if model is None and photo['case'] in ['coffee','chair']:
                    old=Path('outputs/e02-window-kirinoma-20261213-01')/photo['case']/f'ref-{index:02d}'/'strength-02.png'
                    assert old.exists()
                    assert Image.open(old).tobytes()==Image.open(route/'alpha-0.7.png').tobytes()
                if model and phase=='e07':
                    other=photos[(photos.index(photo)+1)%len(photos)]
                    held,_=load_rgb(other['file']);heldout,held_diag=apply(held,model,.7)
                    save_rgb(heldout,route/'heldout.png');save_rgb(held,route/'heldout-source.png')
                    (route/'heldout.json').write_text(json.dumps({'input':other,'sha256':sha(other['file']),'diagnostics':held_diag,'metrics':evaluate(held,heldout,ref,mask)}))
            sheet(overview,sub/'comparison.png');sheet(overview,sub/'crops.png',True)
            records.append({'photo':photo,'input_sha256':sha(photo['file']),'source_processing':smeta,'reference_index':index,'reference':str(refs[index-1]),'reference_sha256':sha(refs[index-1]),'reference_processing':rmeta,'mask':maskinfo})
            print(photo['case'],index,flush=True)
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with (root/'metrics.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(rows)
    record={'code_at_start':start_hashes,'phase':phase,'seed':42,'alpha':[.7,1],'max_edge':800,'records':records,'python':sys.version,'platform':platform.platform(),
            'git_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
            'git_status':subprocess.check_output(['git','status','--short'],text=True),
            'code_sha256':{str(p):sha(p) for base in ['src','tests','experiments'] for p in Path(base).rglob('*.py')},
            'dependencies':subprocess.check_output([sys.executable,'-m','pip','freeze'],text=True),
            'evaluation':'SW2 squared: 32 independent seed10043 directions, 512 quantiles, deterministic <=4096 points. Full pixels for W1/CDF/moments. No reliable peak memory measurement.',
            'limits':'Local only. KIRINOMA provenance/permission not independently verified. No human preference evaluation.',
            'artifacts':{str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}}
    (root/'run.json').write_text(json.dumps(record,indent=2,ensure_ascii=False))

if __name__=='__main__': main(*sys.argv[1:])

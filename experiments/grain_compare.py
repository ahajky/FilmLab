"""E08 -> E09 -> E10 controlled local study. Fresh destination required."""
import sys,json,csv,subprocess,platform
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy.stats import wasserstein_distance
from filmlab.image_io import load_rgb,save_rgb
from filmlab.color_transfer import fit,apply,save_map
from filmlab.sw_optimize import fit_sw
from filmlab.reference_mask import exclusion_mask
from filmlab.color_metrics import evaluate
from filmlab.grain import fit_grain,apply_grain,residual,save_grain
from color_compare import sha
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def dump(path,x): path.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False))
def rgb(im): return np.asarray(im,dtype=float)/255

def save(x,path): save_rgb(Image.fromarray(np.rint(np.clip(x,0,1)*255).astype('uint8')),path)
def stats(x):
    return dict(mean=float(x.mean()),std=float(x.std()),rms=float(np.sqrt(np.mean(x*x))),quantiles=np.quantile(x,[0,.01,.1,.5,.9,.99,1]).tolist())
def sheet(items,path,crop=None):
    # Crop panels are exactly 1:1 pixels; full image overview is navigation only.
    w,h=(256,256) if crop else (260,360)
    out=Image.new('RGB',(w*len(items),h+24),'white');d=ImageDraw.Draw(out)
    for i,(label,im) in enumerate(items):
        im=im.copy()
        if crop: im=im.crop(crop)
        else: im.thumbnail((w,h))
        out.paste(im,(i*w,24));d.text((i*w,3),label,fill='black')
    save_rgb(out,path)

def spectrum(x):
    x=x-x.mean(); win=np.outer(np.hanning(x.shape[0]),np.hanning(x.shape[1]));p=np.abs(np.fft.fft2(x*win))**2/(win**2).sum()
    fy=np.fft.fftfreq(x.shape[0]);fx=np.fft.fftfreq(x.shape[1]);radius=np.hypot(fy[:,None],fx[None,:]);bins=np.linspace(0,.5,33)
    return (bins[:-1]+bins[1:])/2,np.array([p[(radius>=a)&(radius<b)].mean() for a,b in zip(bins[:-1],bins[1:])])

def main(destination):
    root=Path(destination);root.mkdir(parents=True,exist_ok=False)
    cfg=json.loads(Path('configs/grain-research.json').read_text()); dump(root/'config.json',cfg)
    refs=sorted(Path('data/casper_jade').glob('*.jpg')); assert len(refs)==10
    photos=json.loads(Path('data/window-inputs-20261213.json').read_text())['photos']
    provenance=[]; rows=[]; colors={}; inputs={}
    for photo in photos:
        source,sm=load_rgb(photo['file'],cfg['max_edge']);inputs[photo['case']]=source
        for index in cfg['reference_indices']:
            ref,rm=load_rgb(refs[index-1],cfg['max_edge']); mask,mi=exclusion_mask(ref,[cfg['reference_exclusion']])
            folder=root/'E08'/photo['case']/f'ref{index:02d}';folder.mkdir(parents=True)
            save_rgb(source,folder/'original.png');save_rgb(ref,folder/'reference.png');mask.save(folder/'mask.png')
            panels=[('source',source),('reference',ref)]
            for method in ['rgb-hm','idt','sw-lut']:
                model=fit_sw(source,ref,method,reference_mask=mask,seed=cfg['seed'],identity=0,smooth=.1) if method=='sw-lut' else fit(source,ref,method,'rgb',reference_mask=mask,seed=cfg['seed'],iterations=20)
                save_map(model,folder/f'{method}.json');output,diag=apply(source,model,cfg['alpha']);save_rgb(output,folder/f'{method}.png')
                colors[photo['case'],index,method]=output;panels.append((method,output))
                rows.append(dict(case=photo['case'],reference=index,method=method,**evaluate(source,output,ref,mask)))
            sheet(panels,folder/'comparison.png');sheet(panels,folder/'crops.png',(100,100,356,356))
            provenance.append(dict(input=photo,input_sha256=sha(photo['file']),reference=str(refs[index-1]),reference_sha256=sha(refs[index-1]),source_processing=sm,reference_processing=rm,mask=mi))
            print('E08',photo['case'],index,flush=True)
    dump(root/'E08'/'metrics.json',rows)
    # Fixed, declared representative bases: two RGB-IDT results against reference 6.
    ref,rmeta=load_rgb(refs[5],1232);model=fit_grain(rgb(ref),cfg['rois'],config=cfg);e9=root/'E09';e9.mkdir()
    save_grain(model,e9/'model.json');base,dr=residual(rgb(ref),cfg['sigma']);mask=np.zeros(base.shape,bool)
    preview=ref.copy();d=ImageDraw.Draw(preview)
    for box in cfg['rois']:
        x,y,u,v=box;mask[y:v,x:u]=True;d.rectangle(box,outline='red',width=3)
    save_rgb(preview,e9/'roi-preview.png');target=dr[mask]; target=target-target.mean();dump(e9/'target-stats.json',stats(target))
    np.savez_compressed(e9/'reference-residual.npz',base=base,residual=dr,mask=mask)
    rms=min(model['std'],cfg['rms_cap_L']);metrics=[]; spatial=[]; hist=[]; output_rows=[]
    for photo in photos:
        case=photo['case'];color=colors[case,6,'idt'];x=rgb(color);folder=e9/case;folder.mkdir(); save_rgb(color,folder/'fixed-color.png')
        before_base,before=residual(x);crop=(100,100,356,356);panels=[];fields={}
        # Measure input texture/noise, not pure noise; report alongside added RMS.
        dump(folder/'input-residual.json',stats(residual(rgb(inputs[case]))[1]))
        for name,method in [('G00',None),('G01','gaussian'),('G02','histogram'),('G03','conditional')]:
            if method is None: output=color.copy();g=np.zeros(x.shape[:2]);diag={'gamut_fraction':0.}
            else:
                out,diag=apply_grain(x,model,seed=42,method=method,target_rms=rms,return_diagnostics=True)
                output=Image.fromarray(np.rint(out*255).astype('uint8'));g=diag['field']
                np.savez_compressed(folder/f'{name}-field.npz',field=g,raw_gaussian=diag['raw_gaussian'])
            save_rgb(output,folder/f'{name}.png');panels.append((name,output));fields[name]=g
            _,actual=residual(rgb(output)); conditional=[]
            for i in range(3):
                chosen=np.digitize(before_base,cfg['edges'])==i
                conditional.append(dict(bin=i,count=int(chosen.sum()),generated_std=float(g[chosen].std()) if chosen.any() else None,observed_std=float(actual[chosen].std()) if chosen.any() else None))
            metrics.append(dict(case=case,method=name,generated=stats(g),observed=stats(actual),w1_generated=float(wasserstein_distance(target,g.ravel())),w1_observed=float(wasserstein_distance(target,actual.ravel())),gamut_fraction=diag['gamut_fraction'],conditional=conditional))
            # Uniform 128x128 patch size, Hann window, cycles/pixel; scene structure remains in observed data.
            patch=g[100:228,100:228];freq,power=spectrum(patch);spatial.append((case+' '+name,freq,power))
            observed=actual[100:228,100:228];output_rows.append((case+' '+name,observed.ravel()))
            if name!='G00': hist.append((case+' '+name,g.ravel()))
        assert (folder/'G00.png').read_bytes()==(folder/'fixed-color.png').read_bytes()
        sheet(panels,folder/'comparison.png');sheet(panels,folder/'crops-1to1.png',crop)
        # Extra dark-area crop at a fixed relative coordinate, never resize.
        xx=min(x.shape[1]-256,x.shape[1]//2);yy=x.shape[0]-256
        sheet(panels,folder/'dark-crops-1to1.png',(xx,yy,xx+256,yy+256))
    dump(e9/'metrics.json',metrics)
    fig,ax=plt.subplots(1,3,figsize=(13,4));ax[0].hist(target,bins=100,density=True,histtype='step',label='reference ROI')
    for label,g in hist: ax[0].hist(g,bins=100,density=True,histtype='step',label=label)
    ax[0].set_xlabel('Lab L residual');ax[0].legend(fontsize=6)
    for label,f,p in spatial: ax[1].semilogy(f,p+1e-12,label=label)
    # reference patch remains entirely inside sky ROI
    f,p=spectrum(dr[40:168,620:748]);ax[1].semilogy(f,p,label='reference sky');ax[1].set_xlabel('cycles/pixel');ax[1].legend(fontsize=6)
    ax[2].plot(model['quantiles'],model['pooled'],label='pooled')
    for i,t in enumerate(model['conditional']): ax[2].plot(model['quantiles'],t,label=f'bin{i} n={model["counts"][i]}')
    ax[2].set_xlabel('probability');ax[2].set_ylabel('signed Lab L quantile');ax[2].legend(fontsize=6)
    fig.tight_layout();fig.savefig(e9/'distributions-psd-quantiles.png');plt.close(fig)
    fig,ax=plt.subplots();ax.plot(model['centers'],[np.std(dr[mask][np.digitize(base[mask],cfg['edges'])==i]) if model['counts'][i] else 0 for i in range(3)],'o-',label='reference ROI')
    for m in metrics:
        if m['case']=='coffee': ax.plot(model['centers'],[z['generated_std'] for z in m['conditional']],'o-',label=m['method'])
    ax.set(xlabel='base Lab L centroid',ylabel='residual std (L units)');ax.legend();fig.savefig(e9/'brightness-strength.png');plt.close(fig)
    fig,ax=plt.subplots();ax.hist(target,bins=100,density=True,histtype='step',label='reference ROI')
    for label,v in output_rows: ax.hist(v,bins=100,density=True,histtype='step',label=label)
    ax.legend(fontsize=6);ax.set_xlabel('observed residual in fixed 128x128 crop (scene included)');fig.savefig(e9/'observed-residual.png');plt.close(fig)
    # Small four-case demonstrations, no physical claims.
    syn=e9/'synthetic';syn.mkdir();h,w=128,384
    rng=np.random.default_rng(7)
    fixtures={'uniform':np.full((h,w),.5),'gradient':np.tile(np.linspace(.05,.95,w),(h,1)),'zones':np.tile(np.repeat([.1,.5,.9],w//3),(h,1)),'weak-noise':np.clip(.5+rng.normal(0,.002,(h,w)),0,1)}
    for name,v in fixtures.items():
        a=np.repeat(v[...,None],3,axis=2);out=apply_grain(a,model,target_rms=rms);save(a,syn/f'{name}-before.png');save(out,syn/f'{name}-after.png')
        assert np.array_equal(apply_grain(a,model,strength=0),a)
    e10=root/'E10';e10.mkdir();panels=[]
    for method in ['rgb-hm','idt','sw-lut']:
        color=colors['coffee',6,method];save_rgb(color,e10/f'{method}-color.png')
        out=apply_grain(rgb(color),model,method='histogram',target_rms=rms);save(out,e10/f'{method}-grain.png')
        panels.extend([(method+' color',color),(method+' + G02',Image.open(e10/f'{method}-grain.png'))])
    sheet(panels,e10/'comparison.png');sheet(panels,e10/'crops-1to1.png',(100,100,356,356))
    dump(root/'run.json',dict(config=cfg,records=provenance,grain_reference_processing=rmeta,grain_rms=rms,fixed_colors=['coffee/ref06/idt','chair/ref06/idt'],E10_candidate='G02 provisional statistical candidate, no aesthetic winner claimed',python=sys.version,platform=platform.platform(),dependencies=subprocess.check_output([sys.executable,'-m','pip','freeze'],text=True),git_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),git_status=subprocess.check_output(['git','status','--short'],text=True),code_sha256={str(p):sha(p) for base in ['src','tests','experiments','configs'] for p in Path(base).rglob('*') if p.is_file() and p.suffix in ['.py','.json']},artifacts={str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()},limits='User supplied reference provenance/license unverified; no upload. Native reference noise scale applied at 800px output; empirical scale assumption, not physical calibration.'))
    print('E08/E09/E10 completed',root,flush=True)

if __name__=='__main__':main(sys.argv[1])

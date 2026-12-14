"""Empirical signed Lab-L residual synthesis; not a physical film model.

RGB arrays are floating encoded sRGB [0,1]. ROI coordinates are integer,
exclusive (x0,y0,x1,y1) in the supplied reference pixel grid.
"""
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.special import ndtr
from skimage.color import rgb2lab
from filmlab.color_transfer import from_space


def _rgb(image):
    x = np.asarray(image, dtype=float)
    if x.ndim != 3 or x.shape[2] != 3 or min(x.shape[:2]) < 1 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError('Expected finite HxWx3 sRGB in [0,1]')
    return x


def residual(image, sigma=1.5):
    if not np.isfinite(sigma) or sigma <= 0: raise ValueError('Positive sigma required')
    light = rgb2lab(_rgb(image))[...,0]
    base = gaussian_filter(light, sigma, mode='reflect')
    return base, light-base


SPATIAL = ('spatial_gaussian', 'spatial_histogram')


def _scale(value):
    if not np.isfinite(value) or value <= 0:
        raise ValueError('Positive spatial sigma required')
    return float(value)


def fit_grain(reference, rois, method='histogram', config=None):
    cfg = dict(config or {})
    if method not in ('gaussian','histogram','conditional',*SPATIAL): raise ValueError('Unknown method')
    sigma = cfg.get('sigma',1.5)
    edges = np.asarray(cfg.get('edges',[25.,60.]),dtype=float)
    minimum = cfg.get('min_samples',256)
    if edges.shape!=(2,) or not np.isfinite(edges).all() or not 0<edges[0]<edges[1]<100 or not isinstance(minimum,int) or minimum<2:
        raise ValueError('Invalid conditional bins or minimum samples')
    base,d = residual(reference,sigma)
    mask = np.zeros(base.shape,bool)
    for box in rois:
        if len(box)!=4 or any(isinstance(v,bool) or not isinstance(v,int) for v in box): raise ValueError('Integer ROI required')
        x,y,u,v = box
        if not 0<=x<u<=base.shape[1] or not 0<=y<v<=base.shape[0]: raise ValueError('ROI outside reference')
        mask[y:v,x:u]=True
    if mask.sum()<minimum: raise ValueError('Insufficient ROI samples')
    values=d[mask]; values=values-values.mean(); light=base[mask]
    p=np.linspace(0,1,2049)
    tables=[]; counts=[]; centers=[]
    labels=np.digitize(light,edges)
    for i in range(3):
        z=values[labels==i]; counts.append(len(z))
        if len(z)>=minimum:
            tables.append(np.quantile(z-z.mean(),p).tolist()); centers.append(float(light[labels==i].mean()))
        else: tables.append(None); centers.append(None)
    valid=[i for i in range(3) if tables[i] is not None]
    # Missing bins inherit nearest available conditional distribution, explicitly logged.
    fallback={}
    for i in range(3):
        if tables[i] is None:
            j=min(valid,key=lambda j:abs(i-j)) if valid else None
            tables[i]=tables[j] if j is not None else np.quantile(values,p).tolist()
            fallback[str(i)]=j if j is not None else 'pooled'
    nominal=[edges[0]/2,float(edges.mean()),(edges[1]+100)/2]
    centers=[centers[i] if centers[i] is not None else nominal[i] for i in range(3)]
    model = dict(schema=1,method=method,sigma=sigma,rois=rois,edges=edges.tolist(),
                quantiles=p.tolist(),pooled=np.quantile(values,p).tolist(),std=float(values.std()),
                conditional=tables,centers=centers,counts=counts,fallback=fallback,
                reference_size=list(base.shape),samples=int(mask.sum()),
                interpretation='Empirical digital residual; scene texture/compression may remain')

    if method in SPATIAL or 'spatial_sigma' in cfg:
        model['spatial_sigma'] = _scale(cfg.get('spatial_sigma', np.nan))
    return model


def generate_grain(light, model, seed=42, method=None, target_rms=None):
    """Return applied field AND common raw Gaussian. Global RMS matching is explicit.

    Conditional quantile functions are blended at base-lightness centroids;
    each table is centered and final field is globally centered.
    """
    light=np.asarray(light,float)
    if light.ndim!=2 or not light.size or not np.isfinite(light).all(): raise ValueError('Invalid lightness')
    method=method or model['method']
    z=np.random.default_rng(seed).normal(size=light.shape)
    field = z
    if method in SPATIAL:
        sigma = _scale(model.get('spatial_sigma', np.nan))
        field = gaussian_filter(z, sigma, mode='reflect')
        field -= field.mean()
        if field.std() > 0:
            field /= field.std()
        method = method.removeprefix('spatial_')
    u = ndtr(field)
    p=model['quantiles']
    if method=='gaussian': g=field*model['std']
    elif method=='histogram': g=np.interp(u,p,model['pooled'])
    elif method=='conditional':
        tables=np.asarray(model['conditional']); tables=tables-np.trapezoid(tables,np.asarray(p),axis=1)[:,None]
        fields=np.array([np.interp(u,p,t) for t in tables]); c=model['centers']
        w0=np.clip((light-c[0])/(c[1]-c[0]),0,1);w1=np.clip((light-c[1])/(c[2]-c[1]),0,1)
        g=np.where(light<=c[1],fields[0]*(1-w0)+fields[1]*w0,fields[1]*(1-w1)+fields[2]*w1)
    else: raise ValueError('Unknown method')
    g-=g.mean()
    if target_rms is not None:
        if not np.isfinite(target_rms) or target_rms<0: raise ValueError('Invalid RMS')
        sd=np.sqrt(np.mean(g*g))
        if sd==0 and target_rms>0: raise ValueError('Cannot scale constant field')
        if sd>0: g*=target_rms/sd
    return g,z


def apply_grain(color_image, grain_model, strength=1., seed=42, method=None, target_rms=None, return_diagnostics=False):
    x=_rgb(color_image)
    if not np.isfinite(strength) or strength<0: raise ValueError('Invalid strength')
    if strength==0:
        return (x.copy(),{'field':np.zeros(x.shape[:2]),'gamut_fraction':0.}) if return_diagnostics else x.copy()
    lab=rgb2lab(x); base=gaussian_filter(lab[...,0],grain_model['sigma'],mode='reflect')
    g,z=generate_grain(base,grain_model,seed,method,target_rms)
    lab[...,0]+=strength*g
    raw=from_space(lab,'lab'); out=np.clip(raw,0,1)
    diag={'field':strength*g,'raw_gaussian':z,'gamut_fraction':float(np.mean(np.any((raw<0)|(raw>1),axis=-1)))}
    return (out,diag) if return_diagnostics else out


def save_grain(model,path):
    Path(path).write_text(json.dumps(model,indent=2,allow_nan=False))


def load_grain(path):
    model=json.loads(Path(path).read_text())
    if model.get('schema')!=1: raise ValueError('Unknown grain schema')
    return model

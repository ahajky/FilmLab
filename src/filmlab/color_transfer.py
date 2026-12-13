"""Explicit floating point colour maps. RGB means encoded sRGB in [0,1]."""
import json
from pathlib import Path
import numpy as np
from skimage.color import rgb2lab
from skimage.color.colorconv import xyz_from_rgb
from PIL import Image
from filmlab.reference_mask import validate_mask

LMS = np.array([[.3811,.5783,.0402],[.1967,.7244,.0782],[.0241,.1288,.8444]])
OPP = np.diag([1/np.sqrt(3),1/np.sqrt(6),1/np.sqrt(2)]) @ np.array([[1,1,1],[1,1,-2],[1,-1,0]])
XYZ = xyz_from_rgb


def finite(x):
    x = np.asarray(x, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError('Nonfinite colour values')
    return x


def to_space(rgb, space):
    rgb = finite(rgb)
    if space == 'rgb': return rgb.copy()
    if space == 'lab': return rgb2lab(rgb)
    if space == 'lalphabeta': return np.log10(np.maximum(rgb @ LMS.T, 1e-8)) @ OPP.T
    raise ValueError('Unknown space')


def from_space(x, space):
    x = finite(x)
    if space == 'rgb': return x.copy()
    if space == 'lalphabeta': return finite((10 ** (x @ np.linalg.inv(OPP).T)) @ np.linalg.inv(LMS).T)
    if space != 'lab': raise ValueError('Unknown space')
    # Unclipped D65 Lab inverse: needed to measure gamut excursions before export.
    fy = (x[...,0]+16)/116
    f = np.stack([fy+x[...,1]/500, fy, fy-x[...,2]/200], axis=-1)
    xyz = np.where(f > 6/29, f**3, 3*(6/29)**2*(f-4/29)) * [.95047,1,1.08883]
    linear = xyz @ np.linalg.inv(XYZ).T
    return finite(np.where(linear <= .0031308, 12.92*linear, 1.055*np.maximum(linear,0)**(1/2.4)-.055))


def samples(image, mask=None):
    if image.mode != 'RGB' or min(image.size) < 1: raise ValueError('Expected nonempty RGB')
    validate_mask(image, mask)
    x = np.asarray(image, dtype=float).reshape(-1,3)/255
    return x if mask is None else x[np.asarray(mask).ravel() == 255]


def quantile_map(x, target):
    """Continuous ECDF knots; ties stay tied; endpoint extension is constant.

    Mid-ranks and linearly interpolated target quantiles are an engineering
    convention, distinct from the historical discrete lower-quantile RGB LUT.
    """
    knots, counts = np.unique(np.round(x,12), return_counts=True)
    p = (np.cumsum(counts)-counts/2)/len(x)
    return {'x':knots.tolist(), 'y':np.quantile(target,p).tolist()}


def apply_tables(x, tables):
    return np.column_stack([np.interp(np.round(x[:,i],12),t['x'],t['y']) for i,t in enumerate(tables)])


def covariance(x):
    z = x-x.mean(0)
    return z.T @ z/len(x)


def matrix_power(x, power, floor=1e-8):
    vals, vecs = np.linalg.eigh((x+x.T)/2)
    return (vecs * np.maximum(vals,floor)**power) @ vecs.T


def rotation(rng):
    q,r = np.linalg.qr(rng.normal(size=(3,3)))
    q = q @ np.diag(np.where(np.diag(r)<0,-1,1))
    if np.linalg.det(q)<0: q[:,0]*=-1
    return q


def fit(source, reference, method='mkl', space='lab', reference_mask=None,
        seed=42, iterations=10, step=1., luma=1., chroma=1., epsilon=1e-8):
    s, r = samples(source), samples(reference,reference_mask)
    x,y = to_space(s,space),to_space(r,space)
    if not all(np.isfinite(v) and 0<=v<=1 for v in [step,luma,chroma]): raise ValueError('Strength outside [0,1]')
    if not np.isfinite(epsilon) or epsilon<=0: raise ValueError('epsilon must be positive')
    model={'schema':1,'method':method,'space':space,'epsilon':epsilon,'seed':seed}
    if method == 'rgb-hm':
        from filmlab.rgb import match_rgb
        _,diag=match_rgb(source,reference,1.,reference_mask)
        model.update(luts=[d['matched_lut'] for d in diag])
    elif method == 'lab-hm':
        if space!='lab': raise ValueError('Lab-HM needs Lab')
        model.update(tables=[quantile_map(x[:,i],y[:,i]) for i in range(3)],strength=[luma,chroma,chroma])
    elif method in ('reinhard','mkl'):
        if method=='reinhard':
            std=x.std(0); a=np.diag(np.divide(y.std(0),std,out=np.zeros(3),where=std>epsilon))
        else:
            c,d=covariance(x)+epsilon*np.eye(3),covariance(y)+epsilon*np.eye(3)
            root=matrix_power(c,.5,epsilon); inv=matrix_power(c,-.5,epsilon)
            a=inv @ matrix_power(root @ d @ root,.5,epsilon**2) @ inv
        model.update(matrix=a.tolist(),offset=(y.mean(0)-a@x.mean(0)).tolist())
    elif method=='idt':
        if isinstance(iterations,bool) or not isinstance(iterations,int) or iterations<1: raise ValueError('Positive iteration count required')
        from filmlab.color_metrics import sliced_wasserstein
        rng=np.random.default_rng(seed)
        x=x[rng.choice(len(x),min(len(x),4096),replace=False)]
        y=y[rng.choice(len(y),min(len(y),4096),replace=False)]
        z=x.copy(); stages=[]; trace=[]
        model['fit_sampling']='seeded <=4096 source/target colours; full image applies saved continuous maps'
        for k in range(iterations):
            q=rotation(rng); u,v=z@q,y@q
            tables=[quantile_map(u[:,i],v[:,i]) for i in range(3)]
            new=((1-step)*u+step*apply_tables(u,tables))@q.T
            stages.append({'rotation':q.tolist(),'tables':tables})
            trace.append({'iteration':k+1,'sw2_squared':sliced_wasserstein(new,y,seed=seed+10001),
                          'update_rms':float(np.sqrt(np.mean((new-z)**2))),
                          'source_rms':float(np.sqrt(np.mean((new-x)**2)))})
            z=new
        model.update(stages=stages,step=step,trace=trace)
    else: raise ValueError('Unknown method')
    return model


def transform(x,model):
    x=finite(x)
    method=model['method']
    if method=='lab-hm': return x+(apply_tables(x,model['tables'])-x)*model['strength']
    if method in ('mkl','reinhard'): return x@np.array(model['matrix']).T+model['offset']
    if method=='idt':
        for stage in model['stages']:
            q=np.array(stage['rotation']); u=x@q
            x=((1-model['step'])*u+model['step']*apply_tables(u,stage['tables']))@q.T
        return x
    if method=='ot':
        from filmlab.transport import extend
        return extend(x,model)
    if method in ('sw-affine','sw-lut'):
        from filmlab.sw_optimize import predict
        return predict(x,model)
    raise ValueError('Unknown map')


def apply(source, model, alpha=1.):
    if not np.isfinite(alpha) or not 0<=alpha<=1: raise ValueError('Invalid alpha')
    if alpha==0:
        samples(source)
        return source.copy(),{'out_of_gamut_pixels':None,'finite':True,'blend_space':'encoded sRGB; alpha0 bypass'}
    if model['method']=='rgb-hm':
        from filmlab.histogram import blend,quantize_u8
        channels=[c.point(quantize_u8(blend(range(256),lut,alpha))) for c,lut in zip(source.split(),model['luts'])]
        return Image.merge('RGB',channels),{'out_of_gamut_pixels':0.,'finite':True,'blend_space':'historical encoded sRGB'}
    s=samples(source)
    rgb=finite(from_space(transform(to_space(s,model['space']),model),model['space']))
    diagnostics={'out_of_gamut_pixels':float(np.mean(np.any((rgb<0)|(rgb>1),axis=1))),
                 'finite':True,'blend_space':'encoded sRGB; gamut clip before alpha'}
    out=np.rint((s*(1-alpha)+np.clip(rgb,0,1)*alpha)*255).astype('uint8').reshape(source.height,source.width,3)
    return Image.fromarray(out),diagnostics


def save_map(model,path):
    Path(path).write_text(json.dumps(model,allow_nan=False),encoding='utf-8')


def load_map(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

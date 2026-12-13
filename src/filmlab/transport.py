"""Weighted representative-colour OT; no pixel-by-pixel transport matrix."""
import time
import numpy as np
import ot
from scipy.cluster.vq import kmeans2
from scipy.spatial.distance import cdist
from filmlab.color_transfer import samples,to_space,finite


def cluster(x,k=256,seed=42):
    unique,counts=np.unique(x,axis=0,return_counts=True)
    k=min(k,len(unique))
    if k<1: raise ValueError('Positive cluster count required')
    if len(unique)<=k: return unique,counts/counts.sum()
    rng=np.random.default_rng(seed)
    # Weighted random training pixels, labels/weights computed on full population.
    train=x[rng.choice(len(x),min(len(x),16384),replace=False)]
    centers,_=kmeans2(train,k,iter=30,minit='++',seed=seed)
    labels=np.concatenate([cdist(a,centers).argmin(1) for a in np.array_split(x,max(1,len(x)//2048))])
    weights=np.bincount(labels,minlength=len(centers));valid=weights>0
    centers=np.array([x[labels==i].mean(0) for i in np.flatnonzero(valid)])
    return centers,weights[valid]/len(x)


def fit_ot(source,reference,method='emd',space='rgb',reference_mask=None,k=256,seed=42,regularization=.02):
    if isinstance(k,bool) or not isinstance(k,int) or k<1: raise ValueError('Positive integer cluster count required')
    if not np.isfinite(regularization) or regularization<=0: raise ValueError('Positive finite regularization required')
    start=time.perf_counter();x=to_space(samples(source),space);y=to_space(samples(reference,reference_mask),space)
    c,a=cluster(x,k,seed);d,b=cluster(y,k,seed+1)
    cost=cdist(c,d,'sqeuclidean');scale=max(float(cost.max()),1e-12);cost/=scale
    if method=='emd': plan=ot.emd(a,b,cost,numItermax=100000)
    elif method=='sinkhorn':
        if regularization<=0: raise ValueError('Positive entropy regularization required')
        plan=ot.bregman.sinkhorn_log(a,b,cost,regularization,numItermax=5000,stopThr=1e-10)
    else: raise ValueError('Unknown OT solver')
    finite(plan);error=max(np.abs(plan.sum(1)-a).max(),np.abs(plan.sum(0)-b).max())
    if error>1e-6: raise RuntimeError(f'OT marginal residual {error}')
    mapped=(plan@d)/a[:,None]
    return {'schema':1,'method':'ot','space':space,'centers':c.tolist(),'displacements':(mapped-c).tolist(),
            'cost_matrix':cost.tolist(),'plan':plan.tolist(),'source_weights':a.tolist(),'reference_weights':b.tolist(),'reference_centers':d.tolist(),
            'solver':method,'k':k,'seed':seed,'regularization':regularization,'cost_scale':scale,
            'marginal_error':float(error),'fit_seconds':time.perf_counter()-start,
            'extension':'4 nearest inverse squared distance displacement interpolation; exact at centers'}


def extend(x,model):
    c=np.array(model['centers']);v=np.array(model['displacements']);outputs=[]
    for a in np.array_split(x,max(1,len(x)//2048)):
        d=cdist(a,c,'sqeuclidean');idx=np.argsort(d,axis=1)[:,:min(4,len(c))]
        dist=np.take_along_axis(d,idx,axis=1);w=1/np.maximum(dist,1e-12);w/=w.sum(1,keepdims=True)
        displacement=(v[idx]*w[...,None]).sum(1)
        exact=dist[:,0]<1e-20;displacement[exact]=v[idx[exact,0]]
        outputs.append(a+displacement)
    return np.concatenate(outputs)

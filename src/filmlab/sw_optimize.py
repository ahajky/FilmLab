"""SW optimization of explicit RGB affine/LUT maps, analytic gradients, NumPy Adam.
No learned network. Fixed fit samples/directions; independent evaluation seed.
"""
import numpy as np
from filmlab.color_transfer import samples


def lut_weights(x,size):
    z=np.clip(x,0,1)*(size-1);lo=np.minimum(np.floor(z).astype(int),size-2);f=z-lo
    indices=[];weights=[]
    for i in [0,1]:
        for j in [0,1]:
            for k in [0,1]:
                b=np.array([i,j,k]);idx=lo+b
                indices.append((idx[:,0]*size+idx[:,1])*size+idx[:,2])
                weights.append(np.prod(np.where(b,f,1-f),axis=1))
    return np.array(indices).T,np.array(weights).T


def predict(x,model):
    p=np.array(model['parameters'])
    if model['method']=='sw-affine': return x@p[:3]+p[3]
    idx,w=lut_weights(x,model['grid']);return (p[idx]*w[...,None]).sum(1)


def style_gradient(z,target,directions):
    a=z@directions;b=np.sort(target@directions,axis=0)
    order=np.argsort(a,axis=0);sorted_a=np.take_along_axis(a,order,axis=0)
    delta=sorted_a-b;loss=float(np.mean(delta**2))
    grad=np.empty_like(delta);np.put_along_axis(grad,order,2*delta/delta.size,axis=0)
    return loss,grad@directions.T


def smooth_gradient(p,size):
    cube=p.reshape(size,size,size,3);g=np.zeros_like(cube);loss=0.
    for axis in range(3):
        diff=np.diff(cube,axis=axis);loss+=np.mean(diff**2)/3
        a=[slice(None)]*4;b=a.copy();a[axis]=slice(0,-1);b[axis]=slice(1,None)
        grad=2*diff/(3*diff.size);g[tuple(a)]-=grad;g[tuple(b)]+=grad
    return float(loss),g.reshape(-1,3)


def fit_sw(source,reference,method='sw-affine',reference_mask=None,seed=42,grid=9,n=1024,directions=32,steps=100,lr=.01,identity=0.,smooth=0.):
    if any(isinstance(v,bool) or not isinstance(v,int) for v in [grid,n,directions,steps]): raise ValueError('Integer dimensions required')
    if not np.isfinite([lr,identity,smooth]).all() or lr<=0: raise ValueError('Invalid optimizer scalar')
    if method not in ['sw-affine','sw-lut'] or grid<2 or min(n,directions,steps)<1 or min(identity,smooth)<0: raise ValueError('Invalid optimization parameters')
    if method=='sw-affine' and smooth!=0: raise ValueError('Grid smoothness is supported only for sw-lut')
    rng=np.random.default_rng(seed);s,r=samples(source),samples(reference,reference_mask)
    x=s[rng.choice(len(s),n,replace=len(s)<n)];y=r[rng.choice(len(r),n,replace=len(r)<n)]
    d=rng.normal(size=(3,directions));d/=np.linalg.norm(d,axis=0)
    if method=='sw-affine': p=np.vstack([np.eye(3),np.zeros(3)]);design=np.column_stack([x,np.ones(n)])
    else:
        p=np.stack(np.meshgrid(*([np.linspace(0,1,grid)]*3),indexing='ij'),axis=-1).reshape(-1,3)
        idx,w=lut_weights(x,grid)
    model={'schema':1,'method':method,'space':'rgb','grid':grid};m=np.zeros_like(p);v=m.copy();trace=[]
    for iteration in range(steps):
        z=design@p if method=='sw-affine' else (p[idx]*w[...,None]).sum(1)
        style,g=style_gradient(z,y,d);ident=float(np.mean((z-x)**2));g+=identity*2*(z-x)/z.size
        if method=='sw-affine': grad=design.T@g;sm=0.
        else:
            grad=np.zeros_like(p)
            for corner in range(8): np.add.at(grad,idx[:,corner],g*w[:,corner,None])
            sm,sg=smooth_gradient(p,grid);grad+=smooth*sg
        trace.append({'step':iteration,'style':style,'identity':ident,'smooth':sm,'total':style+identity*ident+smooth*sm})
        m=.9*m+.1*grad;v=.999*v+.001*grad**2
        p-=lr*(m/(1-.9**(iteration+1)))/(np.sqrt(v/(1-.999**(iteration+1)))+1e-8)
    model.update(parameters=p.tolist(),seed=seed,samples=n,directions=directions,steps=steps,lr=lr,identity=identity,smooth=smooth,trace=trace,
                 variant='NumPy analytic SW2 squared gradients; Adam; RGB domain LUT with trilinear interpolation and boundary clamp; no intermediate output clipping')
    return model

"""Distribution quality and source preservation, never a preference score."""
import numpy as np
from scipy.stats import wasserstein_distance, ks_2samp
from skimage.color import rgb2lab, deltaE_ciede2000
from skimage.metrics import structural_similarity
from filmlab.color_transfer import covariance, samples


def sliced_wasserstein(x,y,seed=10043,directions=32,quantiles=512):
    rng=np.random.default_rng(seed)
    d=rng.normal(size=(3,directions)); d/=np.linalg.norm(d,axis=0)
    p=(np.arange(quantiles)+.5)/quantiles
    # Fixed deterministic subsampling bounds diagnostic cost.
    x=x[np.linspace(0,len(x)-1,min(len(x),4096),dtype=int)]
    y=y[np.linspace(0,len(y)-1,min(len(y),4096),dtype=int)]
    return float(np.mean((np.quantile(x@d,p,axis=0)-np.quantile(y@d,p,axis=0))**2))


def evaluate(source,output,reference,mask=None):
    s,o,r=samples(source),samples(output),samples(reference,mask)
    result={}
    for name,a,b in [('rgb',o,r),('lab',rgb2lab(o),rgb2lab(r))]:
        result.update({f'{name}_w1_{i}':float(wasserstein_distance(a[:,i],b[:,i])) for i in range(3)})
        result.update({f'{name}_cdf_max_{i}':float(ks_2samp(a[:,i],b[:,i]).statistic) for i in range(3)})
        result[f'{name}_sw2_squared']=sliced_wasserstein(a,b)
        result[f'{name}_mean_difference']=float(np.linalg.norm(a.mean(0)-b.mean(0)))
        result[f'{name}_cov_difference']=float(np.linalg.norm(covariance(a)-covariance(b)))
    sl,ol=rgb2lab(s),rgb2lab(o); delta=deltaE_ciede2000(sl,ol)
    result.update(deltaE00_mean=float(delta.mean()),deltaE00_median=float(np.median(delta)),deltaE00_p95=float(np.quantile(delta,.95)))
    shape=(source.height,source.width)
    a,b=sl[:,0].reshape(shape),ol[:,0].reshape(shape)
    result['source_luminance_ssim']=float(structural_similarity(a,b,data_range=100))
    result['luminance_gradient_change']=float(np.mean([np.mean(np.abs(u-v)) for u,v in zip(np.gradient(a),np.gradient(b))]))
    result['saturated_pixel_fraction']=float(np.mean(np.any((o<=0)|(o>=1),axis=1)))
    return result

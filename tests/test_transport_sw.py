import unittest
try:
    import numpy as np
    import scipy, skimage, ot
except ImportError as exc:
    raise unittest.SkipTest('Install research extras for colour research tests') from exc
from PIL import Image
from filmlab.transport import fit_ot,extend
from filmlab.sw_optimize import *
from filmlab.color_transfer import apply

class TransportTests(unittest.TestCase):
    def test_transport(self):
        s=Image.fromarray(np.array([[[0,0,0],[255,255,255]]],dtype='uint8'))
        r=Image.fromarray(np.array([[[50,50,50],[100,100,100],[100,100,100]]],dtype='uint8'))
        for solver in ['emd','sinkhorn']:
            m=fit_ot(s,r,solver,k=256)
            self.assertLess(m['marginal_error'],1e-6)
            np.testing.assert_allclose(extend(np.array(m['centers']),m),np.array(m['centers'])+m['displacements'])
            self.assertEqual(apply(s,m,0)[0].tobytes(),s.tobytes())

    def test_lut_identity(self):
        x=np.random.default_rng(4).random((100,3));grid=4
        p=np.stack(np.meshgrid(*([np.linspace(0,1,grid)]*3),indexing='ij'),axis=-1).reshape(-1,3)
        np.testing.assert_allclose(predict(x,{'method':'sw-lut','grid':grid,'parameters':p}),x,atol=1e-14)

    def test_gradients(self):
        rng=np.random.default_rng(4);x=rng.random((20,3));y=rng.random((20,3));d=rng.normal(size=(3,7));d/=np.linalg.norm(d,axis=0)
        loss,g=style_gradient(x,y,d);eps=1e-6
        for i,j in [(0,1),(5,2)]:
            a=x.copy();b=x.copy();a[i,j]+=eps;b[i,j]-=eps
            numeric=(style_gradient(a,y,d)[0]-style_gradient(b,y,d)[0])/(2*eps)
            self.assertAlmostEqual(numeric,g[i,j],places=7)
        p=rng.random((27,3));loss,g=smooth_gradient(p,3);a=p.copy();b=p.copy();a[4,1]+=eps;b[4,1]-=eps
        self.assertAlmostEqual((smooth_gradient(a,3)[0]-smooth_gradient(b,3)[0])/(2*eps),g[4,1],places=7)

    def test_optimizer(self):
        rng=np.random.default_rng(3);s=Image.fromarray(rng.integers(30,160,(8,8,3),dtype='uint8'));r=Image.fromarray(rng.integers(70,200,(7,9,3),dtype='uint8'))
        for method in ['sw-affine','sw-lut']:
            args=dict(method=method,n=64,directions=8,steps=20,grid=4,identity=.01,smooth=.01 if method=='sw-lut' else 0.)
            m=fit_sw(s,r,**args)
            self.assertLess(m['trace'][-1]['total'],m['trace'][0]['total'])
            self.assertEqual(m,fit_sw(s,r,**args))
            self.assertEqual(apply(s,m,0)[0].tobytes(),s.tobytes())

    def test_weighted_clustering(self):
        from filmlab.transport import cluster
        x=np.random.default_rng(11).random((1000,3))
        a,w=cluster(x,16,42);b,v=cluster(x,16,42)
        np.testing.assert_allclose(a,b);np.testing.assert_allclose(w,v)
        self.assertAlmostEqual(w.sum(),1)
        self.assertTrue(np.all(w>0))
        np.testing.assert_allclose(w@a,x.mean(0),atol=1e-12)

    def test_affine_rejects_grid_smoothing(self):
        im=Image.new('RGB',(8,8),(120,80,50))
        with self.assertRaises(ValueError): fit_sw(im,im,'sw-affine',smooth=.1)

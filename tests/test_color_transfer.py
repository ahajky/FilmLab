import unittest
import tempfile
from pathlib import Path
try:
    import numpy as np
    import scipy, skimage, ot
except ImportError as exc:
    raise unittest.SkipTest('Install research extras for colour research tests') from exc
from PIL import Image
from filmlab.color_transfer import *
from filmlab.color_metrics import sliced_wasserstein
from filmlab.rgb import match_rgb

class ColourTests(unittest.TestCase):
    def setUp(self):
        self.rng=np.random.default_rng(9)
        self.s=Image.fromarray(self.rng.integers(20,220,(8,9,3),dtype='uint8'))
        self.r=Image.fromarray(self.rng.integers(30,230,(6,7,3),dtype='uint8'))

    def test_roundtrip(self):
        x=samples(self.s)
        for space,tol in [('rgb',0),('lab',2e-6),('lalphabeta',1e-12)]:
            np.testing.assert_allclose(from_space(to_space(x,space),space),x,atol=tol)
        np.testing.assert_allclose(to_space(np.ones((1,3)),'lab'),[[100,0,0]],atol=.005)

    def test_rotation(self):
        q=rotation(self.rng)
        np.testing.assert_allclose(q@q.T,np.eye(3),atol=1e-14)
        x=samples(self.s); np.testing.assert_allclose((x@q)@q.T,x,atol=1e-14)
        self.assertAlmostEqual(np.linalg.det(q),1)

    def test_mkl_moments(self):
        m=fit(self.s,self.r,'mkl','rgb',epsilon=1e-12)
        x=transform(samples(self.s),m); y=samples(self.r)
        np.testing.assert_allclose(x.mean(0),y.mean(0),atol=1e-12)
        np.testing.assert_allclose(covariance(x),covariance(y),atol=1e-10)
        np.testing.assert_allclose(m['matrix'],np.array(m['matrix']).T,atol=1e-12)

    def test_reinhard_formula(self):
        x,y=samples(self.s),samples(self.r)
        actual=transform(x,fit(self.s,self.r,'reinhard','rgb'))
        np.testing.assert_allclose(actual,(x-x.mean(0))*y.std(0)/x.std(0)+y.mean(0))

    def test_constants_singular(self):
        s=Image.new('RGB',(3,5),(50,50,50))
        for method in ['mkl','reinhard','lab-hm','idt']:
            m=fit(s,self.r,method,'lab',iterations=2)
            out,d=apply(s,m); self.assertTrue(d['finite'])
            self.assertEqual(len(np.unique(np.asarray(out).reshape(-1,3),axis=0)),1)

    def test_mask(self):
        r=Image.new('RGB',(4,3),(255,0,0)); r.paste((0,0,255),(2,0,4,3))
        mask=Image.new('L',r.size,0); mask.paste(255,(0,0,2,3))
        for method in ['mkl','reinhard','lab-hm','idt']:
            m=fit(self.s,r,method,'lab',reference_mask=mask,iterations=2)
            q=fit(self.s,Image.new('RGB',(2,3),(255,0,0)),method,'lab',iterations=2)
            self.assertEqual(m,q)

    def test_endpoints_and_export(self):
        for method,space in [('lab-hm','lab'),('reinhard','lalphabeta'),('reinhard','lab'),('mkl','rgb'),('idt','rgb')]:
            m=fit(self.s,self.r,method,space,iterations=2)
            self.assertEqual(apply(self.s,m,0)[0].tobytes(),self.s.tobytes())
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/'map.json';save_map(m,path)
                self.assertEqual(apply(self.s,m)[0].tobytes(),apply(self.s,load_map(path))[0].tobytes())

    def test_luma_chroma(self):
        x=to_space(samples(self.s),'lab')
        m=fit(self.s,self.r,'lab-hm','lab',luma=0)
        np.testing.assert_array_equal(transform(x,m)[:,0],x[:,0])
        m=fit(self.s,self.r,'lab-hm','lab',chroma=0)
        np.testing.assert_array_equal(transform(x,m)[:,1:],x[:,1:])

    def test_seed(self):
        m=fit(self.s,self.r,'idt','rgb',iterations=3)
        self.assertEqual(m,fit(self.s,self.r,'idt','rgb',iterations=3))
        self.assertNotEqual(m['stages'],fit(self.s,self.r,'idt','rgb',iterations=3,seed=43)['stages'])

    def test_joint_distribution(self):
        x=np.tile([[0.,0.,0.],[1.,1.,0.]],(128,1))
        y=np.tile([[0.,1.,0.],[1.,0.,0.]],(128,1))
        self.assertGreater(sliced_wasserstein(x,y),.01)
        self.assertEqual(sliced_wasserstein(x,x),0)

    def test_nonfinite(self):
        with self.assertRaises(ValueError): to_space([[np.nan,0,0]],'lab')
        with self.assertRaises(ValueError): fit(self.s,self.r,epsilon=0)
        with self.assertRaises(ValueError): apply(self.s,fit(self.s,self.r),np.nan)

    def test_historical_adapter(self):
        mask=Image.new('L',self.r.size,255);mask.putpixel((0,0),0)
        m=fit(self.s,self.r,'rgb-hm','rgb',reference_mask=mask)
        for alpha in [0,.35,.7,1]:
            self.assertEqual(apply(self.s,m,alpha)[0].tobytes(),match_rgb(self.s,self.r,alpha,mask)[0].tobytes())

    def test_idt_zero_step(self):
        m=fit(self.s,self.r,'idt','rgb',iterations=3,step=0)
        np.testing.assert_allclose(transform(samples(self.s),m),samples(self.s),atol=1e-12)

    def test_invalid_mask(self):
        with self.assertRaises(ValueError): fit(self.s,self.r,reference_mask=Image.new('L',self.r.size,0))
        with self.assertRaises(ValueError): fit(self.s,self.r,reference_mask=Image.new('L',(1,1),255))

    def test_idt_joint_improvement(self):
        rng=np.random.default_rng(12)
        z=rng.uniform(.2,.8,(20,20,3));z[:,:,1]=.8*z[:,:,0]+.2*z[:,:,1]
        y=z.copy();y[:,:,1]=1-z[:,:,1]
        s=Image.fromarray(np.rint(z*255).astype('uint8'));r=Image.fromarray(np.rint(y*255).astype('uint8'))
        m=fit(s,r,'idt','rgb',iterations=10)
        before=sliced_wasserstein(samples(s),samples(r))
        after=sliced_wasserstein(transform(samples(s),m),samples(r))
        self.assertLess(after,before)

    def test_continuous_quantile_rule(self):
        table=quantile_map(np.array([0.,0.,1.,1.]),np.array([0.,10.]))
        np.testing.assert_allclose(table['x'],[0,1]);np.testing.assert_allclose(table['y'],[2.5,7.5])
        constant=quantile_map(np.ones(5),np.array([0.,10.]))
        self.assertEqual(constant['y'],[5.])
        # Values are continuous and allowed outside the encoded RGB range.
        rotated=quantile_map(np.array([-2.,2.]),np.array([-10.,10.]))
        np.testing.assert_allclose(rotated['y'],[-5.,5.])

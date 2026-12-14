import unittest
import tempfile
from pathlib import Path
import numpy as np
from scipy.special import ndtri
from scipy.stats import wasserstein_distance
from filmlab.grain import fit_grain,apply_grain,generate_grain,residual,save_grain,load_grain


class GrainTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(9)
        self.ref=np.clip(.5+rng.laplace(0,.02,(64,96,3)),0,1)
        self.model=fit_grain(self.ref,[[0,0,96,64]],config={'min_samples':30})

    def test_zero_seed_and_sizes(self):
        for shape in [(32,48,3),(61,29,3)]:
            x=np.full(shape,.5)
            np.testing.assert_array_equal(x,apply_grain(x,self.model,strength=0))
            a=apply_grain(x,self.model,seed=3);b=apply_grain(x,self.model,seed=3)
            np.testing.assert_array_equal(a,b)
            self.assertGreater(a.std(),0)
            self.assertFalse(np.array_equal(a,apply_grain(x,self.model,seed=4)))
            self.assertTrue(np.isfinite(a).all());self.assertTrue(((a>=0)&(a<=1)).all())

    def test_signed_residual_and_offset(self):
        _,d=residual(self.ref)
        self.assertLess(d.min(),0);self.assertGreater(d.max(),0)
        for method in ['gaussian','histogram','conditional']:
            g,_=generate_grain(np.full((100,200),50.),self.model,method=method,target_rms=1.25)
            self.assertAlmostEqual(float(g.mean()),0,places=12)
            self.assertAlmostEqual(float(np.sqrt(np.mean(g*g))),1.25,places=12)

    def test_empirical_quantile_distribution(self):
        # Known skew target gives a clear independent non-Gaussian test.
        model=dict(self.model);p=np.linspace(0,1,2049)
        model['quantiles']=p.tolist();model['pooled']=(p**3-.25).tolist()
        g,z=generate_grain(np.full((500,400),50),model)
        target=np.linspace(0,1,200000)**3-.25
        self.assertLess(wasserstein_distance(g.ravel(),target),.003)
        gaussian=z/z.std()*target.std()
        self.assertGreater(wasserstein_distance(gaussian.ravel(),target),.04)

    def test_continuous_conditional_transition(self):
        model=dict(self.model);model['centers']=[10,50,90]
        p=np.array(model['quantiles']);q=ndtri(np.clip(p,.0001,.9999))
        model['conditional']=[(q*k).tolist() for k in [1,2,4]]
        # Same random samples either side of knots: interpolation must approach continuously.
        for knot in [10,50,90]:
            a,_=generate_grain(np.full((40,40),knot-1e-6),model,method='conditional')
            b,_=generate_grain(np.full((40,40),knot+1e-6),model,method='conditional')
            self.assertLess(np.max(np.abs(a-b)),1e-5)

    def test_missing_bins_serialization(self):
        self.assertTrue(self.model['fallback'])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'model.json';save_grain(self.model,path)
            self.assertEqual(load_grain(path),self.model)

    def test_constant_color_map_cannot_create_texture(self):
        from PIL import Image
        from filmlab.color_transfer import fit,apply
        image=Image.fromarray(np.full((32,32,3),128,dtype='uint8'))
        reference=Image.fromarray(np.rint(self.ref*255).astype('uint8'))
        output,_=apply(image,fit(image,reference,'rgb-hm','rgb'),.7)
        self.assertEqual(len(np.unique(np.asarray(output).reshape(-1,3),axis=0)),1)
        result=apply_grain(np.asarray(output)/255,self.model)
        self.assertGreater(float(result[...,0].std()),0)

    def test_invalid_inputs(self):
        for rois in [[],[[-1,0,4,4]],[[0,0,100,100]],[[0.,0,5,5]]]:
            with self.assertRaises(ValueError):fit_grain(self.ref,rois)
        for v in [-1,float('nan')]:
            with self.assertRaises(ValueError):apply_grain(self.ref,self.model,strength=v)
        with self.assertRaises(ValueError):residual(self.ref,0)
        with self.assertRaises(ValueError):apply_grain(np.full((3,3,3),np.nan),self.model)

    def test_spatial_on_uniform_image(self):
        x = np.full((256, 256, 3), .5)
        model = dict(self.model, spatial_sigma=.6)
        for method in ('spatial_gaussian', 'spatial_histogram'):
            args = dict(method=method, seed=18, target_rms=1.4)
            out, diag = apply_grain(x, model, return_diagnostics=True, **args)
            np.testing.assert_array_equal(out, apply_grain(x, model, **args))
            np.testing.assert_array_equal(x, apply_grain(x, model, strength=0, **args))
            self.assertTrue(np.isfinite(out).all())
            self.assertGreater(out[..., 0].std(), 0)
            g = diag['field']
            self.assertAlmostEqual(g.std(), 1.4)
            for a in (g, g.T):
                self.assertGreater(np.mean(a[1:] * a[:-1]) / g.var(), .2)

    def test_spatial_quantiles_and_model(self):
        model = fit_grain(self.ref, [[0,0,96,64]], 'spatial_histogram',
                          {'spatial_sigma': .55})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'model.json'
            save_grain(model, path)
            model = load_grain(path)
        self.assertEqual(model['spatial_sigma'], .55)
        model['pooled'] = (np.linspace(0, 1, 2049)**3 - .25).tolist()
        light = np.full((400, 400), 50)
        g, z = generate_grain(light, model)
        target = np.linspace(0, 1, g.size)**3 - .25
        self.assertLess(wasserstein_distance(g.ravel(), target), .004)
        _, raw = generate_grain(light, self.model)
        np.testing.assert_array_equal(z, raw)
        for scale in (0, -1, np.nan, np.inf):
            with self.assertRaises(ValueError):
                generate_grain(light, dict(model, spatial_sigma=scale))

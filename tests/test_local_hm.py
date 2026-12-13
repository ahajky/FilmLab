import unittest
from PIL import Image
from filmlab.local_hm import match_local_rgb
from filmlab.rgb import match_rgb
from filmlab.reference_mask import exclusion_mask


class LocalHMTests(unittest.TestCase):
    def setUp(self):
        self.source=Image.new('RGB',(4,2));self.source.putdata([(0,10,20),(64,80,100),(128,150,180),(255,220,240)]*2)
        self.reference=Image.new('RGB',(4,1));self.reference.putdata([(10,20,30),(20,40,60),(20,40,60),(200,180,160)])

    def test_zero_locality_and_single_tile_exact_global(self):
        expected=match_rgb(self.source,self.reference,.7)[0].tobytes()
        for grid,beta in [((2,2),0),((1,1),1)]:
            self.assertEqual(match_local_rgb(self.source,self.reference,.7,grid=grid,beta=beta)[0].tobytes(),expected)

    def test_alpha_zero_identity(self):
        self.assertEqual(match_local_rgb(self.source,self.reference,0,grid=(2,2))[0].tobytes(),self.source.tobytes())

    def test_two_tile_exact_interpolated_values(self):
        # One-channel ranks computed independently: left tile [0,64] maps
        # [0->20,64->200]; right maps [128->20,255->200].
        # At x=1, the right tile has no values <=64, so its LUT gives
        # the minimum occupied target 10: .75*200+.25*10=152.5 ->152.
        source=Image.new('RGB',(4,1));source.putdata([(x,x,x) for x in [0,64,128,255]])
        target=Image.new('RGB',(4,1));target.putdata([(x,x,x) for x in [10,20,20,200]])
        out,_=match_local_rgb(source,target,1,grid=(2,1),beta=1)
        self.assertEqual(list(out.split()[0].tobytes()),[20,152,65,200])

    def test_masked_target_and_input_immutable(self):
        before=self.source.tobytes();reference=Image.new('RGB',(2,2),(90,100,110));reference.putpixel((1,1),(255,255,255))
        mask,_=exclusion_mask(reference,[(.5,.5,1,1)])
        out,info=match_local_rgb(self.source,reference,1,mask,grid=(2,2),beta=1)
        self.assertEqual(set(out.get_flattened_data()),{(90,100,110)})
        self.assertEqual(self.source.tobytes(),before)
        self.assertEqual(sum(info['channels'][0]['target_counts']),3)

    def test_tile_coverage_and_monotone_luts(self):
        out,info=match_local_rgb(self.source,self.reference,.7,grid=(3,2),beta=.25)
        for channel in info['channels']:
            self.assertEqual(sum(sum(t['source_counts']) for t in channel['tiles']),8)
            for t in channel['tiles']:
                self.assertTrue(all(a<=b for a,b in zip(t['local_lut'],t['local_lut'][1:])))
        self.assertEqual(out.size,self.source.size)
        self.assertEqual(out.tobytes(),match_local_rgb(self.source,self.reference,.7,grid=(3,2),beta=.25)[0].tobytes())

    def test_channel_independence(self):
        r,g,b=self.reference.split();changed=Image.merge('RGB',(Image.new('L',r.size,90),g,b))
        a,_=match_local_rgb(self.source,self.reference,grid=(2,2))
        b,_=match_local_rgb(self.source,changed,grid=(2,2))
        for index in [1,2]:self.assertEqual(a.split()[index].tobytes(),b.split()[index].tobytes())

    def test_invalid_parameters(self):
        for kwargs in [{'beta':-1},{'beta':float('nan')},{'alpha':2},{'grid':(5,1)},{'grid':(True,1)}]:
            with self.assertRaises(ValueError):match_local_rgb(self.source,self.reference,**kwargs)

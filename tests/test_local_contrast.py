import unittest
from PIL import Image
from filmlab.local_contrast import clipped_histogram, clahe_gray, interpolation_weights, lab_preprocess


class LocalContrastTests(unittest.TestCase):
    def test_count_conservation_and_clipping(self):
        counts=[0]*256;counts[80]=1024
        adjusted,limit=clipped_histogram(counts,2)
        self.assertEqual(limit,8)
        self.assertEqual(sum(adjusted),1024)
        self.assertTrue(all(n>=0 for n in adjusted))
        self.assertLess(max(adjusted),1024)

    def test_single_tile_hand_calculation(self):
        image=Image.frombytes('L',(2,2),bytes([0,0,64,128]))
        result,info=clahe_gray(image,(1,1),256)
        self.assertEqual(list(result.tobytes()),[128,128,191,255])
        self.assertEqual(info['tiles'][0]['counts'][0],2)
        self.assertEqual(info['tiles'][0]['redistributed_counts'],info['tiles'][0]['counts'])

    def test_bilinear_center_weights(self):
        self.assertEqual(interpolation_weights([0,4],2),(0,1,.5))
        self.assertEqual(interpolation_weights([0,4],-1),(0,0,0))
        self.assertEqual(interpolation_weights([0,4],5),(1,1,0))

    def test_uneven_tiles_cover_once_and_luts_monotone(self):
        im=Image.frombytes('L',(7,5),bytes(range(35)))
        out,info=clahe_gray(im,(3,2),2)
        self.assertEqual(out.size,im.size)
        self.assertEqual(sum(sum(t['counts']) for t in info['tiles']),35)
        for tile in info['tiles']:
            self.assertEqual(sum(tile['counts']),sum(tile['redistributed_counts']))
            self.assertTrue(all(a<=b for a,b in zip(tile['lut'],tile['lut'][1:])))
        self.assertEqual(out.tobytes(),clahe_gray(im,(3,2),2)[0].tobytes())

    def test_constant_image_no_tile_seams(self):
        im=Image.new('L',(16,16),80)
        out,_=clahe_gray(im,(4,4),2)
        self.assertEqual(len(set(out.tobytes())),1)

    def test_validation(self):
        for limit in [0,-1,float('nan'),True]:
            with self.assertRaises(ValueError):clipped_histogram([1]*256,limit)
        for grid in [(0,1),(3,1),(1,True)]:
            with self.assertRaises(ValueError):clahe_gray(Image.new('L',(2,2)),grid)

    def test_lab_control_and_l_only_changes(self):
        source=Image.new('RGB',(16,16),(90,150,110));before=source.tobytes()
        control,light,unchanged,info=lab_preprocess(source,False)
        self.assertEqual(light.tobytes(),unchanged.tobytes())
        enhanced,l,adjusted,info=lab_preprocess(source,True,(2,2),2)
        self.assertNotEqual(l.tobytes(),adjusted.tobytes())
        self.assertEqual(enhanced.mode,'RGB')
        self.assertEqual(source.tobytes(),before)

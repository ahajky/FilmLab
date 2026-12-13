import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image
from filmlab.histogram import match_grayscale
from filmlab.monochrome import to_gray, match_monochrome


class MonochromeTests(unittest.TestCase):
    def setUp(self):
        self.source = Image.new('RGB', (2, 2))
        self.source.putdata([(255,0,0),(0,255,0),(0,0,255),(255,255,255)])
        self.target = Image.new('RGB', (3,1))
        self.target.putdata([(20,20,20),(100,100,100),(220,220,220)])

    def test_gray_weights(self):
        self.assertEqual(list(to_gray(self.source).tobytes()), [76,150,29,255])

    def test_e01_equivalence_and_no_color(self):
        source, target = to_gray(self.source), to_gray(self.target)
        before = self.source.tobytes()
        for alpha in [0,.25,.5,.75,1]:
            out, info = match_monochrome(self.source,self.target,alpha)
            expected = match_grayscale(source.tobytes(),target.tobytes(),alpha)
            self.assertEqual(out.split()[0].tobytes(),bytes(expected['output']))
            r,g,b=out.split()
            self.assertEqual(r.tobytes(),g.tobytes())
            self.assertEqual(g.tobytes(),b.tobytes())
            self.assertEqual(info[0]['matched_lut'],expected['lut'])
            self.assertEqual(out.size,self.source.size)
        self.assertEqual(before,self.source.tobytes())

    def test_alpha_zero_gray_and_self_identity(self):
        baseline=to_gray(self.source).convert('RGB').tobytes()
        self.assertEqual(match_monochrome(self.source,self.target,0)[0].tobytes(),baseline)
        self.assertEqual(match_monochrome(self.source,self.source,1)[0].tobytes(),baseline)

    def test_invalid_mode_and_alpha(self):
        with self.assertRaises(ValueError):
            match_monochrome(self.source.convert('L'),self.target)
        for alpha in [-1,2,float('nan')]:
            with self.assertRaises(ValueError):
                match_monochrome(self.source,self.target,alpha)

    def test_cli_mode_and_reproducible_exports(self):
        from filmlab.e02 import run
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            self.source.save(root/'s.png');self.target.save(root/'t.png')
            prov=root/'p.json'
            prov.write_text(json.dumps({role:{'kind':'synthetic','description':'unit test arrays'} for role in ['input','reference']}))
            args=[sys.executable,'-m','filmlab','e02','--input',str(root/'s.png'),'--reference',str(root/'t.png'),
                  '--provenance',str(prov),'--output',str(root/'a'),'--mode','monochrome','--alphas','0','.2','1']
            env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1]/'src')}
            result=subprocess.run(args,env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            run(root/'s.png',root/'t.png',root/'b',prov,alphas=[0,.2,1],mode='monochrome')
            a,b=[json.loads((root/name/'run.json').read_text()) for name in ['a','b']]
            self.assertEqual(a['variants'],b['variants'])
            self.assertEqual(a['artifacts_sha256'],b['artifacts_sha256'])
            self.assertEqual(a['config']['mode'],'monochrome')
            self.assertEqual(len(a['variants'][0]['channels']),1)
            with Image.open(root/'a/strength-01.png') as im:
                self.assertEqual(im.tobytes(),match_monochrome(self.source,self.target,.2)[0].tobytes())
            self.assertEqual(subprocess.run(args,env=env,capture_output=True).returncode,2)

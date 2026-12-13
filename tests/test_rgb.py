import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from filmlab.histogram import match_grayscale
from filmlab.rgb import match_rgb
from filmlab.image_io import load_rgb, save_rgb, srgb_profile
from filmlab.e02 import run


class RGBTests(unittest.TestCase):
    def setUp(self):
        self.source = Image.new('RGB', (2, 2))
        self.source.putdata([(0, 10, 255), (0, 100, 128), (64, 10, 64), (128, 255, 0)])
        self.reference = Image.new('RGB', (4, 1))
        self.reference.putdata([(10, 20, 0), (20, 30, 50), (20, 30, 100), (200, 40, 250)])

    def test_independent_channels_and_strength(self):
        original = self.source.tobytes()
        for alpha in [0, .25, .5, .75, 1]:
            output, diagnostics = match_rgb(self.source, self.reference, alpha)
            for index, (source, reference, result) in enumerate(zip(self.source.split(), self.reference.split(), output.split())):
                expected = match_grayscale(list(source.tobytes()), list(reference.tobytes()), alpha)
                self.assertEqual(list(result.tobytes()), list(expected['output']))
                self.assertEqual(diagnostics[index]['matched_lut'], expected['lut'])
            self.assertEqual(output.size, self.source.size)
        self.assertEqual(self.source.tobytes(), original)
        self.assertEqual(match_rgb(self.source, self.reference, 0)[0].tobytes(), original)

    def test_reference_channel_isolation(self):
        r, g, b = self.reference.split()
        modified = Image.merge('RGB', (Image.new('L', r.size, 200), g, b))
        a, _ = match_rgb(self.source, self.reference)
        b, _ = match_rgb(self.source, modified)
        self.assertEqual(a.split()[1].tobytes(), b.split()[1].tobytes())
        self.assertEqual(a.split()[2].tobytes(), b.split()[2].tobytes())
        self.assertNotEqual(a.split()[0].tobytes(), b.split()[0].tobytes())

    def test_self_match(self):
        self.assertEqual(match_rgb(self.source, self.source)[0].tobytes(), self.source.tobytes())

    def test_invalid_mode_alpha(self):
        with self.assertRaises(ValueError):
            match_rgb(self.source.convert('L'), self.reference)
        for alpha in [-1, 2, float('nan')]:
            with self.assertRaises(ValueError):
                match_rgb(self.source, self.reference, alpha)

    def test_roundtrip_profile_resize_and_grayscale(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.png'
            save_rgb(self.source, path)
            image, meta = load_rgb(path)
            self.assertEqual(image.tobytes(), self.source.tobytes())
            self.assertEqual(meta['color_policy'], 'embedded ICC converted to sRGB')
            Image.new('L', (12, 6), 80).save(path)
            image, meta = load_rgb(path, 6)
            self.assertEqual(image.size, (6, 3))
            self.assertEqual(image.mode, 'RGB')
            self.assertEqual(meta['color_policy'], 'no ICC; assumed sRGB')

    def test_orientation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.jpg'
            exif = Image.Exif()
            exif[274] = 6
            Image.new('RGB', (12, 6), 'red').save(path, exif=exif)
            image, meta = load_rgb(path)
            self.assertEqual(image.size, (6, 12))
            self.assertEqual(meta['exif_orientation'], 6)

    def test_reject_unsupported_or_invalid_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.png'
            Image.new('RGBA', (2, 2)).save(path)
            with self.assertRaises(ValueError):
                load_rgb(path)
            self.source.save(path, icc_profile=b'invalid')
            with self.assertRaises(OSError):
                load_rgb(path)
            self.source.save(path)
            with self.assertRaises(ValueError):
                load_rgb(path, 0)

    def test_experiment_roundtrip_reproducibility_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, reference, provenance = root / 's.png', root / 'r.png', root / 'provenance.json'
            self.source.save(source)
            self.reference.save(reference)
            provenance.write_text(json.dumps({key: {'kind': 'synthetic', 'description': 'test-created RGB arrays'} for key in ['input', 'reference']}))
            a, b = root / 'a', root / 'b'
            run(source, reference, a, provenance, alphas=[0, .2, 1], max_edge=800)
            result = subprocess.run([sys.executable, '-m', 'filmlab', 'e02', '--input', str(source),
                '--reference', str(reference), '--output', str(b), '--provenance', str(provenance),
                '--alphas', '0', '.2', '1', '--max-edge', '800'],
                env={**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')},
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            first, second = [json.loads((d / 'run.json').read_text()) for d in [a, b]]
            self.assertEqual(first['variants'], second['variants'])
            self.assertEqual(first['artifacts_sha256'], second['artifacts_sha256'])
            self.assertEqual(first['config']['alphas'], [0, .2, 1])
            self.assertEqual(first['input']['working_size'], [2, 2])
            self.assertEqual(first['variants'][0]['channels'][0]['output_counts'], self.source.split()[0].histogram())
            with Image.open(a / 'strength-01.png') as result:
                self.assertEqual(result.tobytes(), match_rgb(self.source, self.reference, .2)[0].tobytes())
                self.assertTrue(result.info['icc_profile'])
            before = (a / 'run.json').read_bytes()
            with self.assertRaises(FileExistsError):
                run(source, reference, a, provenance)
            self.assertEqual(before, (a / 'run.json').read_bytes())
            with self.assertRaises(ValueError):
                run(source, reference, root / 'invalid', provenance, alphas=[2])
            self.assertFalse((root / 'invalid').exists())

    def test_missing_provenance_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'p.json'
            path.write_text(json.dumps({'input': {'kind': 'photo'}, 'reference': {'kind': 'photo'}}))
            with self.assertRaises(ValueError):
                run('unused', 'unused', root / 'output', path)
            self.assertFalse((root / 'output').exists())


class LocalAssetProvenanceTests(unittest.TestCase):
    def test_explicit_unverified_local_asset(self):
        from filmlab.e02 import _provenance
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'provenance.json'
            record = {role: {'kind': 'local_asset', 'description': 'User-selected local preview',
                'source_status': 'original page unknown', 'license_status': 'unverified; local preview only'}
                for role in ['input', 'reference']}
            path.write_text(json.dumps(record))
            self.assertEqual(_provenance(path), record)
            del record['input']['license_status']
            path.write_text(json.dumps(record))
            with self.assertRaises(ValueError):
                _provenance(path)

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class E01Tests(unittest.TestCase):
    def invoke(self, config, output):
        return subprocess.run(
            [sys.executable, '-m', 'filmlab', 'e01', '--config', str(config), '--output', str(output)],
            cwd=ROOT, env={**os.environ, 'PYTHONPATH': str(ROOT / 'src')}, capture_output=True, text=True,
        )

    def test_cli_reproducibility_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a', Path(directory) / 'b'
            for output in [a, b]:
                result = self.invoke(ROOT / 'configs/e01.json', output)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((a / 'diagnostics.csv').read_bytes(), (b / 'diagnostics.csv').read_bytes())
            first, second = [json.loads((d / 'run.json').read_text()) for d in [a, b]]
            self.assertEqual(first['results'], second['results'])
            self.assertEqual(len(first['results']), 5)
            self.assertEqual(len(first['results'][0]['variants']), 5)
            self.assertTrue(first['source_sha256'])
            before = (a / 'run.json').read_bytes()
            self.assertEqual(self.invoke(ROOT / 'configs/e01.json', a).returncode, 2)
            self.assertEqual((a / 'run.json').read_bytes(), before)

    def test_config_parameters_reach_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            config.write_text(json.dumps({'schema_version': 1, 'alphas': [.2], 'cases': [
                {'name': 'custom', 'source': [0, 100], 'reference': [20, 200], 'expected_matched': [20, 200]}
            ]}))
            output = Path(directory) / 'result'
            result = self.invoke(config, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads((output / 'run.json').read_text())
            self.assertEqual(record['results'][0]['variants'][0]['output'], [4, 120])
            self.assertEqual(record['config']['alphas'], [.2])

    def test_invalid_alpha_creates_no_output(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            value = json.loads((ROOT / 'configs/e01.json').read_text())
            value['alphas'] = [2]
            config.write_text(json.dumps(value))
            output = Path(directory) / 'result'
            self.assertEqual(self.invoke(config, output).returncode, 2)
            self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()

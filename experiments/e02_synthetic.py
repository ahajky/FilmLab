"""Self-authored gradients for pipeline diagnostics, not aesthetic evaluation.

Run from project root: PYTHONPATH=src .venv/bin/python experiments/e02_synthetic.py outputs/e02-synthetic-new
"""
import json
from pathlib import Path
import sys
from PIL import Image
from filmlab.e02 import run


def main(destination):
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=False)
    source = Image.new('RGB', (128, 96))
    source.putdata([(round(255*x/127), round(255*y/95), round(255*(x+y)/222))
                    for y in range(96) for x in range(128)])
    reference = Image.new('RGB', (96, 64))
    reference.putdata([(round(35+210*x/95), round(25+185*y/63), round(20+150*(x+y)/158))
                       for y in range(64) for x in range(96)])
    source.save(root / 'source.png')
    reference.save(root / 'reference.png')
    (root / 'provenance.json').write_text(json.dumps({role: {'kind': 'synthetic',
        'description': 'Project-authored deterministic RGB gradient; generator experiments/e02_synthetic.py; no third-party images'}
        for role in ['input', 'reference']}, indent=2))
    run(root / 'source.png', root / 'reference.png', root / 'results', root / 'provenance.json')
    print(root / 'results')


if __name__ == '__main__':
    main(sys.argv[1])

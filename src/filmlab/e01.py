"""Reproducible synthetic E01 experiment; JSON/CSV output, no third-party images."""

import csv
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from filmlab.histogram import cdf, histogram, match_grayscale


def _git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def run(config_path, output):
    config_path, output = Path(config_path), Path(output)
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    if config.get("schema_version") != 1 or not config.get("cases") or not config.get("alphas"):
        raise ValueError("Expected E01 schema 1, cases and alphas")
    results = []
    # Validate and calculate before creating the output directory.
    for case in config["cases"]:
        variants = []
        for alpha in config["alphas"]:
            result = match_grayscale(case["source"], case["reference"], alpha)
            if list(result["matched"]) != case["expected_matched"]:
                raise ValueError(f"Hand expectation failed: {case['name']}")
            out_cdf = cdf(histogram(result["output"]))
            variants.append({"alpha": alpha, **result,
                             "output_counts": histogram(result["output"]), "output_cdf": out_cdf,
                             "cdf_max_gap": max(abs(a-b) for a,b in zip(out_cdf, result["target_cdf"]))})
        results.append({**case, "variants": variants})
    root = Path(__file__).resolve().parents[2]
    sources = sorted(set(root.glob("src/filmlab/*.py")) | set(root.glob("tests/test_*.py")))
    record = {
        "schema_version": 1, "created_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "config": config, "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
        "python": sys.version, "platform": platform.platform(),
        "git_commit": _git(root, "rev-parse", "HEAD"), "git_branch": _git(root, "branch", "--show-current"),
        "git_status": _git(root, "status", "--porcelain"),
        "source_sha256": {str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sources},
        "input_origin": "Project-authored synthetic arrays in the recorded config; no third-party material",
        "randomness": "None; deterministic", "levels": 256,
        "quantile": "First target cumulative count reaching source probability; exact integer cross-products",
        "zero_probability": "Lowest occupied target level", "rounding": "clip then round half to even",
        "processing_domain": "Encoded grayscale values, not linear-light energy",
        "results": results,
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    with (output / "diagnostics.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["case", "alpha", "level", "source_count", "target_count", "output_count", "source_cdf", "target_cdf", "output_cdf", "lut"])
        for case in results:
            for result in case["variants"]:
                for i in range(256):
                    writer.writerow([case["name"], result["alpha"], i, *[result[k][i] for k in
                        ["source_counts", "target_counts", "output_counts", "source_cdf", "target_cdf", "output_cdf", "lut"]]])
    return output

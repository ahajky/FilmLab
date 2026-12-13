"""One source/reference pair, controlled RGB strength sweep with provenance."""
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import platform
import sys
from PIL import Image, ImageDraw, __version__ as pillow_version
from filmlab.e01 import _git
from filmlab.reference_mask import exclusion_mask
from filmlab.histogram import cdf
from filmlab.image_io import load_rgb, save_rgb
from filmlab.rgb import channel_diagnostics, match_rgb
from filmlab.monochrome import match_monochrome, to_gray


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _provenance(path):
    record = json.loads(Path(path).read_text())
    for role in ("input", "reference"):
        item = record[role]
        if item.get("kind") == "synthetic":
            required = ("description",)
        elif item.get("kind") == "local_asset":
            required = ("description", "source_status", "license_status")
        elif item.get("kind") == "photo":
            required = ("source_url", "author", "license", "checked_on")
        else:
            raise ValueError("Each provenance entry needs kind photo, synthetic or local_asset")
        if any(not isinstance(item.get(k), str) or not item[k].strip() for k in required):
            raise ValueError(f"Incomplete provenance: {role}")
    return record


def run(input_path, reference_path, output, provenance_path, alphas=(0, .25, .5, .75, 1), max_edge=800, mode="rgb", reference_exclusions=()):
    if mode not in ("rgb", "monochrome"):
        raise ValueError("mode must be rgb or monochrome")
    alphas = tuple(alphas)
    if not alphas or len(set(alphas)) != len(alphas) or any(
        isinstance(a, bool) or not isinstance(a, (int, float)) or not math.isfinite(a) or not 0 <= a <= 1 for a in alphas
    ):
        raise ValueError("alphas must be unique finite values in [0,1]")
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    provenance = _provenance(provenance_path)
    source, source_meta = load_rgb(input_path, max_edge)
    reference, reference_meta = load_rgb(reference_path, max_edge)
    mask, mask_info = exclusion_mask(reference, reference_exclusions)
    output.mkdir(parents=True, exist_ok=False)
    if reference_exclusions:
        mask.save(output / "reference-mask.png")
    save_rgb(source, output / "original.png")
    save_rgb(reference, output / "reference.png")
    variants, previews = [], [("Original", source), ("Reference", reference)]
    matcher = match_rgb if mode == "rgb" else match_monochrome
    if mode == "monochrome":
        baseline = to_gray(source).convert("RGB")
        save_rgb(baseline, output / "grayscale.png")
        previews.append(("Grayscale baseline", baseline))
    for index, alpha in enumerate(alphas):
        image, channels = matcher(source, reference, alpha, reference_mask=mask)
        name = f"strength-{index:02d}.png"
        save_rgb(image, output / name)
        for c in channels:
            c["cdf_max_gap"] = max(abs(a-b) for a,b in zip(c["output_cdf"], c["target_cdf"]))
        variants.append({"alpha": alpha, "file": name, "channels": channels})
        previews.append((f"alpha={alpha:g}", image))
    # Only presentation is resized; all saved per-variant PNGs keep working resolution.
    cell_w, cell_h, columns = 280, 240, 3
    sheet = Image.new("RGB", (cell_w * columns, cell_h * math.ceil(len(previews) / columns)), "#eeeeee")
    draw = ImageDraw.Draw(sheet)
    for i, (label, image) in enumerate(previews):
        x, y = (i % columns) * cell_w, (i // columns) * cell_h
        draw.text((x + 10, y + 6), label, fill="black")
        thumb = image.copy()
        thumb.thumbnail((cell_w - 20, cell_h - 35), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x + (cell_w - thumb.width)//2, y + 28 + (cell_h - 35 - thumb.height)//2))
    save_rgb(sheet, output / "comparison.png")
    template = {"schema_version": 1, "space": "encoded sRGB", "levels": 256,
                "reference_sha256": _sha(reference_path), "reference_processing": reference_meta,
                "provenance": provenance["reference"], "channels": channel_diagnostics(reference, mask) if mode == "rgb" else [{
                    "counts": to_gray(reference).histogram(mask=mask),
                    "cdf": cdf(to_gray(reference).histogram(mask=mask))}],
                "mode": mode, "reference_sampling": mask_info}
    (output / "template.json").write_text(json.dumps(template, indent=2, ensure_ascii=False) + "\n")
    root = Path(__file__).resolve().parents[2]
    files = sorted(root.glob("src/filmlab/*.py")) + sorted(root.glob("tests/test_*.py")) + sorted(root.glob("experiments/*.py"))
    record = {"schema_version": 1, "created_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
              "config": {"reference_sampling": mask_info, "mode": mode, "grayscale_conversion": "encoded RGB: 0.299R + 0.587G + 0.114B; quantized by Pillow" if mode == "monochrome" else None, "alphas": alphas, "max_edge": max_edge, "space": "encoded sRGB", "levels": 256,
                         "quantile": "E01 exact lower quantile", "rounding": "clip then half-even", "randomness": "none"},
              "provenance": provenance, "provenance_sha256": _sha(provenance_path),
              "input": {"path": str(Path(input_path).resolve()), "sha256": _sha(input_path), **source_meta},
              "reference": {"path": str(Path(reference_path).resolve()), "sha256": _sha(reference_path), **reference_meta},
              "environment": {"python": sys.version, "pillow": pillow_version, "platform": platform.platform()},
              "git_commit": _git(root, "rev-parse", "HEAD"), "git_branch": _git(root, "branch", "--show-current"),
              "git_status": _git(root, "status", "--porcelain"),
              "source_sha256": {str(f.relative_to(root)): _sha(f) for f in files},
              "variants": variants,
              "artifacts_sha256": {f.name: _sha(f) for f in sorted(output.iterdir())},
              "limitations": ["RGB marginals do not preserve joint colors or semantic regions",
                              "CDF distance is not aesthetic quality", "Deterministic LUT cannot split equal input values"]}
    (output / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return output

"""E11. Run from project root with PYTHONPATH=src and a fresh destination."""

import json, sys, platform, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.stats import wasserstein_distance
from skimage.color import rgb2lab
from grain_compare import sha, dump, rgb, stats, plt, matplotlib
from filmlab.grain import residual, fit_grain, generate_grain, apply_grain, save_grain
from filmlab.image_io import load_rgb

METHODS = {
    "G01": "gaussian",
    "G02": "histogram",
    "G03": "conditional",
    "G04-A": "spatial_gaussian",
    "G04-B": "spatial_histogram",
}
LABELS = {
    "G00": "Color only",
    "G01": "Gaussian",
    "G02": "Residual HM",
    "G03": "Lightness-adaptive HM",
    "G04-A": "Spatial Gaussian",
    "G04-B": "Spatial residual HM",
}


def read(p):
    return json.loads(Path(p).read_text())


def acf(x):
    a = x - x.mean()
    return [
        [float(np.mean(b[:, i:] * b[:, :-i]) / a.var()) for i in range(1, 6)]
        for b in (a, a.T)
    ]


def spatial(patches, folder, name):
    # Same shapes in each pair. Normalize within each ROI before averaging.
    curves = []
    data = {}
    bands = []
    for i, x in enumerate(patches):
        h, w = x.shape
        window = np.outer(np.hanning(h), np.hanning(w))
        power = abs(np.fft.fft2((x - x.mean()) * window)) ** 2
        power /= power.mean()
        data[f"roi{i + 1}"] = np.fft.fftshift(power)
        radius = np.hypot(np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w))
        curves.append(
            [
                power[(radius >= j / 40) & (radius < (j + 1) / 40)].mean()
                for j in range(20)
            ]
        )
        bands.append(
            [
                power[radius < 0.1].sum() / power.size,
                power[radius >= 0.35].sum() / power.size,
            ]
        )
    np.savez_compressed(folder / f"{name}-psd.npz", **data)
    return dict(
        roi=[
            dict(**stats(x), acf=acf(x), radial=c.tolist(), low_high=b)
            for x, c, b in zip(patches, np.array(curves), bands)
        ],
        radial=np.mean(curves, axis=0).tolist(),
        low_high=np.mean(bands, axis=0).tolist(),
        acf=np.mean([acf(x) for x in patches], axis=0).tolist(),
    )


def parts(a, boxes):
    return [a[y:v, x:u] for x, y, u, v in boxes]


def calibrate(folder, cfg, old, ref, native, rms):
    boxes = (
        np.rint(np.array(old["rois"]) * np.tile(np.divide(ref.size, native.size), 2))
        .astype(int)
        .tolist()
    )
    result = {}
    for key, im, regions in [("native", native, old["rois"]), ("work", ref, boxes)]:
        patches = parts(residual(rgb(im), old["sigma"])[1], regions)
        target = np.concatenate([a.ravel() for a in patches])
        target -= target.mean()
        result[key] = dict(
            size=im.size,
            boxes=regions,
            pooled=stats(target),
            **spatial(patches, folder, key),
        )
    target *= rms / target.std()
    goal = np.array(result["work"]["acf"])[:, 0]
    trials = []
    light = np.zeros((cfg["trial_size"],) * 2)
    model = fit_grain(rgb(ref), boxes, config=old)
    for s in cfg["candidates"]:
        model["spatial_sigma"] = s
        row = {"sigma": s}
        for k in ["G04-A", "G04-B"]:
            g, _ = generate_grain(light, model, old["seed"], METHODS[k], rms)
            row[k] = acf(g)
        row["error"] = float(np.mean(abs(np.array(row["G04-B"])[:, 0] - goal)))
        trials.append(row)
    model.update(
        method=METHODS["G04-B"],
        spatial_sigma=min(trials, key=lambda t: t["error"])["sigma"],
    )
    result.update(
        trials=trials, selected=model["spatial_sigma"], normalized=stats(target)
    )
    dump(folder / "scale.json", result)
    save_grain(model, folder / "model.json")
    np.save(folder / "target.npy", target)
    return model, target, result["work"]


def png(x):
    return Image.fromarray(np.rint(x * 255).astype("uint8"))


def measure(x, out, g, fraction, cfg):
    base, before = residual(x)
    _, after = residual(out)
    delta = rgb2lab(out)[..., 0] - rgb2lab(x)[..., 0]
    grad = lambda a: np.hypot(*np.gradient(a))
    edges = grad(rgb2lab(x)[..., 0])
    mask = edges >= np.quantile(edges, 0.95)
    dark = base < 25
    n = cfg["crop_size"]
    return dict(
        applied=stats(g),
        png_delta=stats(delta),
        observed=stats(after),
        clip_pixel_fraction=fraction,
        edge_mean=float(grad(rgb2lab(out)[..., 0])[mask].mean()),
        dark_abs_delta_p99=float(np.quantile(abs(delta[dark]), 0.99))
        if dark.any()
        else None,
        local_std={
            k: float(after[y : y + n, x : x + n].std())
            for k, (x, y) in cfg["crops"].items()
        },
    )


def render(folder, base, model, target, reference, cfg, seed, rms, previous):
    metrics = {}
    spectra = {"Reference": reference}
    fields = {"Reference": target}
    for case, images in base.items():
        main = case == "coffee"
        x = rgb(images["idt"])
        images["G00"] = images["idt"]
        rows = metrics[case] = {
            "G00": measure(
                x, x, np.zeros(x.shape[:2]), 0, cfg if main else dict(cfg, crops={})
            )
        }
        common = None
        for name in [*METHODS, "G04-B-x2"] if main else ["G02", "G04-B"]:
            key = name.split("-x")[0]
            beta = 2 if name != key else 1
            out, d = apply_grain(x, model, beta, seed, METHODS[key], rms, True)
            if common is None:
                common = d["raw_gaussian"]
            np.testing.assert_array_equal(common, d["raw_gaussian"])
            im = images[name] = png(out)
            if name == "G01":
                assert (
                    im.tobytes()
                    == Image.open(previous / "E09" / case / "G01.png").tobytes()
                )
            else:
                im.save(folder / f"{case}-{name}.png")
            g = d["field"]
            rows[name] = measure(
                x, rgb(im), g, d["gamut_fraction"], cfg if main else dict(cfg, crops={})
            )
            np.savez_compressed(
                folder / f"{case}-{name}.npz",
                generated=g / beta,
                applied=g,
                delta=rgb2lab(rgb(im))[..., 0] - rgb2lab(x)[..., 0],
                observed=residual(rgb(im))[1],
            )
            if main and beta == 1:
                fields[name] = g.ravel()
                # Fixed spatial windows on output grid, independent of scene content for stationary fields.
                spectra[name] = spatial(
                    parts(
                        g,
                        [
                            (a, min(b, g.shape[0] - (v - b)), c, min(g.shape[0], v))
                            for a, b, c, v in reference["boxes"]
                        ],
                    ),
                    folder,
                    name,
                )
                rows[name].update(
                    w1=float(wasserstein_distance(target, g.ravel())), acf=acf(g)
                )
    dump(folder / "metrics.json", metrics)
    dump(folder / "spectra.json", spectra)
    plot(folder.parent, fields, spectra, metrics["coffee"])


def plot(root, fields, spectra, rows):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    for (name, x), color, style in zip(
        [(k, fields[k]) for k in ("Reference", "G01", "G02", "G04-A", "G04-B")],
        ["#202838", "#8894a2", "#1b83be", "#b55920", "#008574"],
        ["-", ":", "--", "-.", "-"],
    ):
        kw = dict(color=color, linestyle=style, lw=2)
        hist, bins = np.histogram(x, bins=np.linspace(-6, 6, 121))
        axes[0, 0].plot(
            (bins[:-1] + bins[1:]) / 2, hist / x.size * 10, label=name, **kw
        )
        for i in range(2):
            curve = spectra[name]["acf"] if name == "Reference" else rows[name]["acf"]
            axes[1, i].plot(range(6), [1] + curve[i], marker=".", **kw)
        axes[0, 1].plot((np.arange(20) + 0.5) / 40, spectra[name]["radial"], **kw)
    for ax, title, label in zip(
        axes.flat,
        [
            "Amplitude density  /  equal RMS",
            "Radial PSD  /  unit mean 2D power",
            "Horizontal correlation",
            "Vertical correlation",
        ],
        ["Lab L*", "cycles / pixel", "lag (px)", "lag (px)"],
    ):
        ax.set_title(title, loc="left", weight="bold")
        ax.set_xlabel(label)
        ax.grid(alpha=0.2)
    axes[0, 0].legend()
    fig.savefig(root / "07-grain-statistics.png", dpi=150)
    plt.close(fig)


def board(path, title, rows, w, h, exact=False):
    fontpath = Path(matplotlib.get_data_path()) / "fonts/ttf"
    font = ImageFont.truetype(str(fontpath / "DejaVuSans.ttf"), 16)
    bold = ImageFont.truetype(str(fontpath / "DejaVuSans-Bold.ttf"), 21)
    canvas = Image.new(
        "RGB", (32 + len(rows[0]) * (w + 16), 76 + len(rows) * (h + 54)), "#f3f2ee"
    )
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 20), title, font=bold, fill="#172836")
    for i, row in enumerate(rows):
        for j, (label, im) in enumerate(row):
            tile = im.copy()
            if not exact:
                tile.thumbnail((w, h), Image.Resampling.LANCZOS)
            x, y = 24 + j * (w + 16), 64 + i * (h + 54)
            canvas.paste(tile, (x + (w - tile.width) // 2, y + (h - tile.height) // 2))
            draw.text(
                (x + w // 2, y + h + 10), label, font=font, anchor="mt", fill="#172836"
            )
    canvas.save(path)


def boards(root, base, cfg, model, rms, seed):
    def row(images, keys):
        return [
            (
                k + "   " + LABELS[k]
                if k in LABELS
                else {
                    "original": "Original",
                    "reference": "Reference 06",
                    "idt": "RGB-IDT",
                    "rgb-hm": "RGB-HM",
                    "sw-lut": "SW-LUT",
                }[k],
                images[k],
            )
            for k in keys
        ]

    for filename, title, keys in [
        (
            "01-color-transfer-overview",
            "01    Color transfer    /    alpha 0.70",
            ["original", "reference", "rgb-hm", "idt", "sw-lut"],
        ),
        (
            "05-final-filter-comparison",
            "05    Complete filter    /    RGB-IDT + grain",
            ["original", "reference", "idt", "G02", "G04-B"],
        ),
    ]:
        board(
            root / (filename + ".png"),
            title,
            [row(images, keys) for images in base.values()],
            368,
            300,
        )
    images = base["coffee"]
    keys = list(LABELS)
    board(
        root / "02-grain-methods-overview.png",
        "02    Coffee    /    fixed RGB-IDT    /    added RMS 1.40 L* except G00",
        [row(images, keys[:3]), row(images, keys[3:])],
        540,
        360,
    )
    n = cfg["crop_size"]

    def crop(k, x, y, size):
        assert x + size <= images[k].width and y + size <= images[k].height
        return images[k].crop((x, y, x + size, y + size))

    rows = [[(k, crop(k, x, y, n)) for k in keys] for x, y in cfg["crops"].values()]
    board(
        root / "03-grain-crops-1to1.png",
        "03    1:1    /    Shadow, wall, table, cup    (top to bottom)",
        rows,
        n,
        n,
        True,
    )
    levels = ["G00", "G04-B", "G04-B-x2"]
    board(
        root / "04-grain-strength.png",
        "04    G04-B    /    full view + 1:1 crop",
        [
            [(f"beta = {i}", images[k]) for i, k in enumerate(levels)],
            [(f"beta = {i}", crop(k, 330, 0, 440)) for i, k in enumerate(levels)],
        ],
        660,
        440,
    )
    gray = np.full((245, 260, 3), 128 / 255)
    synthetic = {"G00": png(gray)}
    for key in ["G01", "G02", "G04-A", "G04-B"]:
        synthetic[key] = png(apply_grain(gray, model, 1, seed, METHODS[key], rms))
    board(
        root / "06-synthetic-grain-comparison.png",
        "06    Uniform gray    /    1:1    /    seed 42    /    equal added RMS except G00",
        [row(synthetic, synthetic)],
        260,
        245,
        True,
    )


def main(root):
    cfg = read("configs/spatial-grain.json")
    previous = Path(cfg["previous"])
    history = read(previous / "run.json")
    old = history["config"]
    rms = history["grain_rms"]
    files = [
        previous / "run.json",
        Path("configs/spatial-grain.json"),
        Path("data/grain-assets-20261213.json"),
        Path("data/window-inputs-20261213.json"),
    ]
    base = {}
    for case in ["coffee", "chair"]:
        images = base[case] = {}
        for k in ["original", "reference", "rgb-hm", "idt", "sw-lut"]:
            p = previous / "E08" / case / "ref06" / (k + ".png")
            assert sha(p) == history["artifacts"][str(p.relative_to(previous))]
            files.append(p)
            images[k] = Image.open(p).convert("RGB")
    asset = read(files[2])["assets"][5]
    assert asset["index"] == 6 and sha(asset["file"]) == asset["sha256"]
    files.extend([Path(asset["file"]), previous / "E09/coffee/G01.png"])
    native, _ = load_rgb(asset["file"], 1232)
    ref = base["coffee"]["reference"]
    assert ref.tobytes() == load_rgb(asset["file"], 800)[0].tobytes()
    root.mkdir(parents=True, exist_ok=False)
    folder = root / "E11"
    folder.mkdir()
    model, target, reference = calibrate(folder, cfg, old, ref, native, rms)
    print("Selected", model["spatial_sigma"], flush=True)
    render(folder, base, model, target, reference, cfg, old["seed"], rms, previous)
    boards(root, base, cfg, model, rms, old["seed"])
    template = Path("experiments/E11-review.md")
    files.append(template)
    (root / "README.md").write_text(
        template.read_text().replace("{{sigma}}", str(model["spatial_sigma"]))
    )
    files.extend(
        p for d in ["src", "experiments", "tests"] for p in Path(d).rglob("*.py")
    )
    dump(
        root / "run.json",
        dict(
            config=cfg,
            inherited=old,
            rms=rms,
            python=sys.version,
            platform=platform.platform(),
            packages=subprocess.check_output(
                [sys.executable, "-m", "pip", "freeze"], text=True
            ),
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            status=subprocess.check_output(["git", "status", "--short"], text=True),
            inputs_code={str(p): sha(p) for p in files},
            artifacts={
                str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()
            },
            license="Local review only. See input manifests. Reference rights unverified.",
            failures=[],
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))

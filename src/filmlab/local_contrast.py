"""White-box CLAHE variant for an optional Lab-L preprocessing comparison.

Integer tile boundaries, clipped counts, uniform excess redistribution, CDF LUT,
bilinear interpolation between tile centers. Not local reference matching and
not claimed bit-identical to OpenCV (padding/redistribution/rounding differ).
"""
from bisect import bisect_right
from itertools import accumulate
from math import isfinite
from numbers import Real
from PIL import Image, ImageCms
from filmlab.histogram import _counts


def clipped_histogram(counts, clip_limit):
    counts = _counts(counts)
    if isinstance(clip_limit, bool) or not isinstance(clip_limit, Real) or not isfinite(clip_limit) or clip_limit <= 0:
        raise ValueError("clip_limit must be finite and positive")
    threshold = max(1, int(clip_limit * sum(counts) / 256))
    clipped = [min(n, threshold) for n in counts]
    excess = sum(counts) - sum(clipped)
    uniform, remainder = divmod(excess, 256)
    redistributed = [n + uniform for n in clipped]
    # Spread residual counts deterministically over the full range.
    if remainder:
        for i in range(remainder):
            redistributed[i * 256 // remainder] += 1
    return redistributed, threshold


def interpolation_weights(centers, position):
    if position <= centers[0]:
        return 0, 0, 0.0
    if position >= centers[-1]:
        return len(centers)-1, len(centers)-1, 0.0
    right = bisect_right(centers, position)
    left = right - 1
    return left, right, (position-centers[left])/(centers[right]-centers[left])


def clahe_gray(image, grid=(8, 8), clip_limit=2.0):
    if image.mode != "L" or image.width < 1 or image.height < 1:
        raise ValueError("Expected a nonempty 8-bit grayscale image")
    if len(grid) != 2 or any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in grid):
        raise ValueError("grid must contain two positive integers (columns, rows)")
    cols, rows = grid
    if cols > image.width or rows > image.height:
        raise ValueError("Grid cannot exceed image dimensions")
    xb = [i*image.width//cols for i in range(cols+1)]
    yb = [i*image.height//rows for i in range(rows+1)]
    xc = [(a+b-1)/2 for a,b in zip(xb,xb[1:])]
    yc = [(a+b-1)/2 for a,b in zip(yb,yb[1:])]
    tiles, luts = [], []
    for j in range(rows):
        line = []
        for i in range(cols):
            box = (xb[i], yb[j], xb[i+1], yb[j+1])
            counts = image.crop(box).histogram()
            adjusted, threshold = clipped_histogram(counts, clip_limit)
            total = sum(adjusted)
            lut = tuple(round(255*n/total) for n in accumulate(adjusted))
            tiles.append({"box": box, "counts": counts, "threshold": threshold,
                          "redistributed_counts": adjusted, "lut": lut})
            line.append(lut)
        luts.append(line)
    xweights = [interpolation_weights(xc, x) for x in range(image.width)]
    yweights = [interpolation_weights(yc, y) for y in range(image.height)]
    src = image.tobytes(); output = bytearray(len(src))
    for y, (top, bottom, wy) in enumerate(yweights):
        for x, (left, right, wx) in enumerate(xweights):
            v = src[y*image.width+x]
            upper = (1-wx)*luts[top][left][v] + wx*luts[top][right][v]
            lower = (1-wx)*luts[bottom][left][v] + wx*luts[bottom][right][v]
            output[y*image.width+x] = round((1-wy)*upper + wy*lower)
    return Image.frombytes("L", image.size, bytes(output)), {
        "grid": grid, "clip_limit": clip_limit, "tiles": tiles,
        "policy": "one-pass uniform redistribution can exceed initial clip threshold; half-even quantization; no padding",
        "x_centers": xc, "y_centers": yc,
    }


def lab_preprocess(source, use_clahe=True, grid=(8,8), clip_limit=2.0):
    if source.mode != "RGB":
        raise ValueError("Expected normalized RGB input")
    srgb, lab = ImageCms.createProfile("sRGB"), ImageCms.createProfile("LAB")
    converted = ImageCms.profileToProfile(source, srgb, lab, outputMode="LAB")
    lightness, a, b = converted.split()
    adjusted, diagnostics = clahe_gray(lightness, grid, clip_limit) if use_clahe else (lightness.copy(), {"control": "Lab roundtrip only"})
    output = ImageCms.profileToProfile(Image.merge("LAB", (adjusted,a,b)), lab, srgb, outputMode="RGB")
    return output, lightness, adjusted, diagnostics

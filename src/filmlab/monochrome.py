"""Monochrome specification: shared encoded-luma conversion, one histogram/LUT."""
from PIL import Image
from filmlab.reference_mask import validate_mask
from filmlab.histogram import blend, cdf, quantize_u8, specification_lut

GRAY_MATRIX = (0.299, 0.587, 0.114, 0)


def to_gray(image):
    if image.mode != "RGB" or image.width == 0 or image.height == 0:
        raise ValueError("Expected a nonempty normalized RGB image")
    return image.convert("L", GRAY_MATRIX)


def match_monochrome(source, reference, alpha=1.0, reference_mask=None):
    """alpha=0 is grayscale source; alpha=1 is full grayscale specification.

RGB PNG output repeats the same grayscale in R/G/B to retain the existing sRGB
export policy. Desaturation is separate from the histogram strength parameter.
"""
    gray, target = to_gray(source), to_gray(reference)
    validate_mask(reference, reference_mask)
    source_counts, target_counts = gray.histogram(), target.histogram(mask=reference_mask)
    lut = specification_lut(source_counts, target_counts)
    mixed = blend(range(256), lut, alpha)
    output_lut = quantize_u8(mixed)
    out = gray.point(output_lut)
    counts = out.histogram()
    return Image.merge("RGB", (out, out, out)), [{
        "channel": "Yprime", "source_counts": source_counts, "target_counts": target_counts,
        "source_cdf": cdf(source_counts), "target_cdf": cdf(target_counts),
        "matched_lut": lut, "mixed_float_lut": mixed, "output_lut": output_lut,
        "output_counts": counts, "output_cdf": cdf(counts),
    }]

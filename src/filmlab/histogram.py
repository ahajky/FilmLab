"""Deterministic 8-bit grayscale operators on flat pixel sequences.

No spatial processing or image decoding. LUT quantiles are compared using
integer cross-products, so equality does not depend on floating-point CDFs.
"""

from bisect import bisect_left
from itertools import accumulate
from math import isfinite
from numbers import Integral, Real

LEVELS = 256


def _integers(values, *, size=None, maximum=None):
    values = tuple(values)
    if not values or (size is not None and len(values) != size):
        raise ValueError("Expected a nonempty sequence of the required size")
    if any(isinstance(v, bool) or not isinstance(v, Integral) or v < 0
           or (maximum is not None and v > maximum) for v in values):
        raise ValueError("Expected nonnegative integers in range")
    return tuple(int(v) for v in values)


def histogram(pixels):
    """Return 256 integer counts; reject empty, fractional or out-of-range input."""
    pixels = _integers(pixels, maximum=255)
    counts = [0] * LEVELS
    for value in pixels:
        counts[value] += 1
    return tuple(counts)


def _counts(counts):
    counts = _integers(counts, size=LEVELS)
    if sum(counts) == 0:
        raise ValueError("Histogram must have positive mass")
    return counts


def cdf(counts):
    """Normalized cumulative probabilities; final value is exactly 1.0."""
    counts = _counts(counts)
    total = sum(counts)
    return tuple(value / total for value in accumulate(counts))


def specification_lut(source_counts, target_counts):
    """Lower quantile LUT: first target cumulative mass >= source probability.

For zero source probability, use the lowest occupied target level. Unoccupied
source levels inherit their cumulative probability; they have no image effect.
A deterministic LUT never splits equal-valued input pixels.
"""
    source_counts, target_counts = _counts(source_counts), _counts(target_counts)
    source_total, target_total = sum(source_counts), sum(target_counts)
    target_cumulative = tuple(accumulate(target_counts))
    scaled_target = tuple(n * source_total for n in target_cumulative)
    first_occupied = next(i for i, n in enumerate(target_counts) if n)
    return tuple(
        first_occupied if n == 0 else bisect_left(scaled_target, n * target_total)
        for n in accumulate(source_counts)
    )


def apply_lut(pixels, lut):
    pixels = _integers(pixels, maximum=255)
    lut = _integers(lut, size=LEVELS, maximum=255)
    return tuple(lut[value] for value in pixels)


def blend(source, matched, alpha):
    """Float mixture in encoded grayscale units [0,255]; no intermediate rounding."""
    source, matched = _integers(source, maximum=255), _integers(matched, maximum=255)
    if len(source) != len(matched):
        raise ValueError("Pixel counts must match")
    if isinstance(alpha, bool) or not isinstance(alpha, Real) or not isfinite(alpha) or not 0 <= alpha <= 1:
        raise ValueError("alpha must be finite and in [0,1]")
    return tuple((1 - alpha) * x + alpha * y for x, y in zip(source, matched))


def quantize_u8(values):
    """Clip to [0,255], then round half to even (Python round), once at export."""
    values = tuple(values)
    if not values or any(isinstance(v, bool) or not isinstance(v, Real) or not isfinite(v) for v in values):
        raise ValueError("Expected nonempty finite real values")
    return tuple(round(min(255, max(0, value))) for value in values)


def match_grayscale(source, reference, alpha=1.0):
    """End-to-end numeric pipeline; preserve intermediates for verification."""
    source, reference = tuple(source), tuple(reference)
    source_counts, target_counts = histogram(source), histogram(reference)
    lut = specification_lut(source_counts, target_counts)
    matched = apply_lut(source, lut)
    mixed = blend(source, matched, alpha)
    return {
        "source_counts": source_counts, "target_counts": target_counts,
        "source_cdf": cdf(source_counts), "target_cdf": cdf(target_counts),
        "lut": lut, "matched": matched, "mixed_float": mixed,
        "output": quantize_u8(mixed),
    }

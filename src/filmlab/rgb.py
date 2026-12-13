"""RGB channel-independent specification using the E01 exact quantile rule."""
from PIL import Image
from filmlab.reference_mask import validate_mask
from filmlab.histogram import blend, cdf, quantize_u8, specification_lut


def channel_diagnostics(image, mask=None):
    if image.mode != "RGB" or image.width == 0 or image.height == 0:
        raise ValueError("Expected a nonempty RGB image")
    validate_mask(image, mask)
    return [{"counts": channel.histogram(mask=mask), "cdf": cdf(channel.histogram(mask=mask))}
            for channel in image.split()]


def match_rgb(source, reference, alpha=1.0, reference_mask=None):
    """Return RGB result and explicit per-channel mappings; never mutate inputs.

Mixture is evaluated as a 256-value LUT per channel. This is exactly the E01
pixelwise float blend followed by one half-even quantization, without allocating
large Python pixel sequences. Operates on encoded sRGB, not linear light.
"""
    source_info, target_info = channel_diagnostics(source), channel_diagnostics(reference, reference_mask)
    outputs, diagnostics = [], []
    for name, channel, s, t in zip("RGB", source.split(), source_info, target_info):
        lut = specification_lut(s["counts"], t["counts"])
        mixed_float = blend(range(256), lut, alpha)
        mixed_lut = quantize_u8(mixed_float)
        out = channel.point(mixed_lut)
        outputs.append(out)
        output_counts = out.histogram()
        diagnostics.append({"channel": name, "source_counts": s["counts"], "target_counts": t["counts"],
                            "source_cdf": s["cdf"], "target_cdf": t["cdf"], "matched_lut": lut,
                            "mixed_float_lut": mixed_float, "output_lut": mixed_lut,
                            "output_counts": output_counts, "output_cdf": cdf(output_counts)})
    return Image.merge("RGB", outputs), diagnostics

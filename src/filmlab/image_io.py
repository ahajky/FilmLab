"""Explicit image orientation, color profile and resizing policy."""
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageCms, ImageOps


def srgb_profile():
    return (Path(__file__).with_name("static") / "srgb.icc").read_bytes()


def load_rgb(path, max_edge=800):
    if isinstance(max_edge, bool) or not isinstance(max_edge, int) or max_edge < 1:
        raise ValueError("max_edge must be a positive integer")
    with Image.open(path) as raw:
        if getattr(raw, "n_frames", 1) != 1:
            raise ValueError("Animated/multi-frame images are unsupported")
        if raw.mode not in ("RGB", "L", "P", "CMYK") or "transparency" in raw.info:
            raise ValueError("Use opaque 8-bit RGB/grayscale images; alpha/HDR are unsupported")
        metadata = {"original_size": list(raw.size), "original_mode": raw.mode,
                    "exif_orientation": raw.getexif().get(274), "max_edge": max_edge}
        profile = raw.info.get("icc_profile")
        oriented = ImageOps.exif_transpose(raw)
        if profile:
            # Profile conversion is explicit; malformed profiles fail rather than silently changing colors.
            working = oriented.convert("RGB") if oriented.mode == "P" else oriented
            image = ImageCms.profileToProfile(working, ImageCms.ImageCmsProfile(BytesIO(profile)),
                                             ImageCms.createProfile("sRGB"), outputMode="RGB")
            metadata["color_policy"] = "embedded ICC converted to sRGB"
        else:
            if raw.mode == "CMYK":
                raise ValueError("CMYK requires an embedded ICC profile")
            image = oriented.convert("RGB")
            metadata["color_policy"] = "no ICC; assumed sRGB"
        metadata["oriented_size"] = list(image.size)
        image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        image.load()
        metadata["working_size"] = list(image.size)
        metadata["resampling"] = "LANCZOS; preserve aspect ratio; no upscaling"
        return image, metadata


def save_rgb(image, path):
    image.save(path, format="PNG", icc_profile=srgb_profile())

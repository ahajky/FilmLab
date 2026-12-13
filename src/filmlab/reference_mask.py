"""Explicit exclusion regions for reference statistics; never edits the reference."""
from math import ceil, floor, isfinite
from numbers import Real
from PIL import Image, ImageDraw

WATERMARK_BOX = (.70, .92, 1.0, 1.0)


def exclusion_mask(image, boxes=()):
    mask = Image.new("L", image.size, 255)
    rectangles = []
    for box in boxes:
        if len(box) != 4 or any(isinstance(v,bool) or not isinstance(v,Real) or not isfinite(v) or not 0<=v<=1 for v in box):
            raise ValueError("Exclusions need finite normalized (left,top,right,bottom) coordinates")
        left,top,right,bottom = box
        if left>=right or top>=bottom:
            raise ValueError("Exclusion rectangle must have positive area")
        bounds = (floor(left*image.width),floor(top*image.height),ceil(right*image.width),ceil(bottom*image.height))
        x0,y0,x1,y1 = bounds
        ImageDraw.Draw(mask).rectangle((x0,y0,x1-1,y1-1),fill=0)
        rectangles.append(bounds)
    validate_mask(image,mask)
    included = mask.histogram()[255]
    return mask, {"normalized_boxes": list(boxes), "pixel_boxes_exclusive_end": rectangles,
                  "included_pixels": included, "excluded_pixels": image.width*image.height-included,
                  "excluded_fraction": 1-included/(image.width*image.height),
                  "policy": "binary 255 included/0 excluded; normalized working image after resize; no pixel replacement"}


def validate_mask(image,mask):
    if mask is None:
        return
    if mask.mode!="L" or mask.size!=image.size or not set(mask.tobytes()) <= {0,255}:
        raise ValueError("Reference mask must be binary L, matching reference dimensions")
    if mask.histogram()[255]==0:
        raise ValueError("Reference mask must retain some pixels")

"""Experimental local RGB histogram matching, independent of CLAHE.

Each source tile matches the SAME masked global reference distribution. Tile
LUTs are interpolated between centers. A separate beta mixes local and global
LUTs; alpha remains the mixture with the original pixel. No semantic alignment.
"""
from math import isfinite
from numbers import Real
from PIL import Image
from filmlab.histogram import cdf, specification_lut
from filmlab.rgb import channel_diagnostics, match_rgb
from filmlab.local_contrast import interpolation_weights


def _unit(value, name):
    if isinstance(value,bool) or not isinstance(value,Real) or not isfinite(value) or not 0<=value<=1:
        raise ValueError(f"{name} must be finite in [0,1]")


def match_local_rgb(source, reference, alpha=.7, reference_mask=None, grid=(4,4), beta=1.0):
    _unit(alpha,"alpha");_unit(beta,"beta")
    source_info=channel_diagnostics(source)
    target_info=channel_diagnostics(reference,reference_mask)
    if len(grid)!=2 or any(isinstance(v,bool) or not isinstance(v,int) or v<1 for v in grid):
        raise ValueError("grid needs positive integer columns and rows")
    cols,rows=grid
    if cols>source.width or rows>source.height:
        raise ValueError("Grid exceeds source dimensions")
    if beta==0 or grid==(1,1) or tuple(grid)==(1,1):
        out,channels=match_rgb(source,reference,alpha,reference_mask)
        return out,{"grid":grid,"beta":beta,"alpha":alpha,"bypassed_to_global":True,"global_channels":channels}
    xb=[i*source.width//cols for i in range(cols+1)]
    yb=[i*source.height//rows for i in range(rows+1)]
    xc=[(a+b-1)/2 for a,b in zip(xb,xb[1:])];yc=[(a+b-1)/2 for a,b in zip(yb,yb[1:])]
    xw=[interpolation_weights(xc,x) for x in range(source.width)]
    yw=[interpolation_weights(yc,y) for y in range(source.height)]
    outputs=[];diagnostics=[]
    for channel_name,channel,source_stats,target_stats in zip('RGB',source.split(),source_info,target_info):
        global_lut=specification_lut(source_stats['counts'],target_stats['counts'])
        luts=[];tiles=[]
        for j in range(rows):
            line=[]
            for i in range(cols):
                box=(xb[i],yb[j],xb[i+1],yb[j+1]);counts=channel.crop(box).histogram()
                local_lut=specification_lut(counts,target_stats['counts'])
                blended=tuple((1-beta)*g+beta*l for g,l in zip(global_lut,local_lut))
                line.append(blended)
                tiles.append({"box":box,"source_counts":counts,"source_cdf":cdf(counts),
                              "local_lut":local_lut,"global_local_blended_lut":blended})
            luts.append(line)
        data=channel.tobytes();result=bytearray(len(data))
        for y,(top,bottom,wy) in enumerate(yw):
            for x,(left,right,wx) in enumerate(xw):
                value=data[y*source.width+x]
                upper=(1-wx)*luts[top][left][value]+wx*luts[top][right][value]
                lower=(1-wx)*luts[bottom][left][value]+wx*luts[bottom][right][value]
                mapped=(1-wy)*upper+wy*lower
                mixed=(1-alpha)*value+alpha*mapped
                result[y*source.width+x]=round(min(255,max(0,mixed)))
        out_channel=Image.frombytes('L',source.size,bytes(result));outputs.append(out_channel)
        diagnostics.append({"channel":channel_name,"global_source_counts":source_stats['counts'],
                            "target_counts":target_stats['counts'],"target_cdf":target_stats['cdf'],
                            "global_lut":global_lut,"tiles":tiles,"output_counts":out_channel.histogram()})
    return Image.merge('RGB',outputs),{"grid":grid,"beta":beta,"alpha":alpha,"channels":diagnostics,
        "x_centers":xc,"y_centers":yc,"target_policy":"masked global reference shared by all source tiles",
        "interpolation":"bilinear between source tile centers; clamped edges; one output quantization",
        "limitations":"not semantic matching; neighboring tiles can map the same RGB differently; global self-identity not guaranteed"}

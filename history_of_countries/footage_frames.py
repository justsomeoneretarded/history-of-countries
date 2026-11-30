"""Sample the actual local file, preserving its full frame and source timestamps."""
import math
from pathlib import Path
from PIL import Image,ImageDraw
from .core import ffmpeg

def contact_sheet(source,target,times,source_offset=0):
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    width,height=480,270;columns=min(3,len(times));rows=math.ceil(len(times)/columns)
    canvas=Image.new("RGB",(columns*width,rows*(height+24)),(15,20,24));draw=ImageDraw.Draw(canvas)
    temporary=[]
    try:
        for index,second in enumerate(times):
            frame=target.with_name(target.stem+"-frame-"+str(index)+".jpg");temporary.append(frame)
            ffmpeg("-ss",str(max(0,float(second))),"-i",source,"-frames:v","1",
                   "-vf",f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x0f1418",
                   "-q:v","3",frame,timeout=60)
            with Image.open(frame) as picture:canvas.paste(picture.convert("RGB"),((index%columns)*width,(index//columns)*(height+24)+24))
            draw.text(((index%columns)*width+8,(index//columns)*(height+24)+5),
                      f"source {source_offset+float(second):.2f}s",fill=(245,245,245))
        canvas.save(target,quality=88)
        return target
    finally:
        for frame in temporary:frame.unlink(missing_ok=True)

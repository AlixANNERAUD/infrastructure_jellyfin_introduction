"""Generate antialiased title mattes at twice their display resolution."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import struct
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/H'
OUT.mkdir(exist_ok=True,parents=True)
def plate(filename, family, text, size, spacing, axes=None):
    f=ImageFont.truetype(ROOT/'fonts'/(family+'.ttf'),size*4)
    if axes: f.set_variation_by_axes(axes)
    out=Image.new('L',(4000,800))
    draw=ImageDraw.Draw(out)
    x=32
    for j,ch in enumerate(text):
        # Measurement includes the original face's kerning adjustment.
        if j: x+=f.getlength(text[j-1:j+1])-f.getlength(ch)+spacing*4
        draw.text((x,600), ch, fill=255, font=f, anchor='ls')
    bbox=out.getbbox()
    out=out.crop(bbox)
    out=out.resize((round(out.width/2),round(out.height/2)),Image.Resampling.LANCZOS)
    with (OUT/filename).open('wb') as h:
        h.write(struct.pack('<II',out.width,out.height))
        h.write(out.tobytes())
        print(text,out.width/2,out.height/2,'px')
plate('titre.mask','Newsreader','Anneraud',147,1.55,[409,56])
plate('devise.mask','JetBrainsMono','CINÉMA SOUVERAIN',40,10,[407])

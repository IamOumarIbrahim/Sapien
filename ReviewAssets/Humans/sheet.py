import sys,os
from PIL import Image,ImageDraw
out,views,*dirs=sys.argv[1:]; views=views.split(',')
cols=6 if len(views)==3 else 3*len(views)
cells=[(d,v) for d in dirs for v in views]
W,H=300,525; s=Image.new('RGB',(W*cols,H*((len(cells)+cols-1)//cols)),(40,40,40)); dr=ImageDraw.Draw(s)
for i,(d,v) in enumerate(cells):
    x,y=i%cols*W,i//cols*H; f=f'{d}/{v}.png'
    if os.path.exists(f): im=Image.open(f).convert('RGB'); im.thumbnail((W,H)); s.paste(im,(x,y))
    dr.text((x+6,y+6),os.path.basename(d),fill='white')
s.save(out)

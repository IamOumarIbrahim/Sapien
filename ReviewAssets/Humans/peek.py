import sys
from PIL import Image
files=sys.argv[2:]; H=900
ims=[]
for f in files:
    i=Image.open(f).convert("RGBA"); bg=Image.new("RGBA",i.size,(120,120,125,255)); bg.alpha_composite(i)
    ims.append(bg.convert("RGB").resize((int(i.width*H/i.height),H)))
s=Image.new("RGB",(sum(i.width for i in ims),H)); x=0
for i in ims: s.paste(i,(x,0)); x+=i.width
s.save(sys.argv[1])

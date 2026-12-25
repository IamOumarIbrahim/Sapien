import sys,glob,os; from PIL import Image,ImageDraw
mode=sys.argv[1]; fs=sorted(glob.glob(f'*/{mode}.png'))
s=Image.new('RGB',(1280,360*((len(fs)+1)//2)))
for i,f in enumerate(fs):
    s.paste(Image.open(f).resize((640,360)),((i%2)*640,(i//2)*360)); ImageDraw.Draw(s).text((i%2*640+10,i//2*360+8),os.path.dirname(f),fill='white')
s.save(f'{mode}_sheet.png')

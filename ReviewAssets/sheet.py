import sys; from PIL import Image
d,p=sys.argv[1:3]; s=Image.new('RGB',(1800,1400))
for i,n in enumerate(['front','back','aerial','close']): s.paste(Image.open(f'{d}/{p}_{n}.png'),((i%2)*900,(i//2)*700))
s.save(f'{d}/{p}_sheet.png')

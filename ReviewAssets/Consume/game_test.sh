set -e
cd ~/Sapien
rm -f Prehistoric/Binaries/Linux/libUnrealEditor-Sapien-*.so
~/UnrealEngine/Engine/Build/BatchFiles/Linux/Build.sh SapienEditor Linux Development ~/Sapien/Prehistoric/Sapien.uproject -waitmutex > /tmp/sapien_build.log 2>&1 || { grep error /tmp/sapien_build.log; exit 1; }
rm -f Prehistoric/Saved/Screenshots/*/consume_*
timeout 500 ~/UnrealEngine/Engine/Binaries/Linux/UnrealEditor ~/Sapien/Prehistoric/Sapien.uproject -game -RenderOffscreen -ResX=1600 -ResY=900 -nosound -unattended -nop4 -ConsumeTest -SapienTime=225 -SapienWeather=0 -log -stdout > /tmp/consume_game.log 2>&1
grep -E "ConsumeTest|Consume:|Fatal" /tmp/consume_game.log | cut -c30-200
cd Prehistoric/Saved/Screenshots/LinuxEditor
python3 -c "
from PIL import Image,ImageDraw
n=['carcass','eat_hold','eat_bite','eat_tear','eat_chew','water','drink_reach','drink_scoop','drink_lift','drink_sip']
s=Image.new('RGB',(1600,2250));d=ImageDraw.Draw(s)
for i,x in enumerate(n):
    p=((i%2)*800,(i//2)*450);s.paste(Image.open(f'consume_{x}.png').convert('RGB').resize((800,450)),p);d.text((p[0]+8,p[1]+8),x,fill=(255,255,0))
s.save('/tmp/game_sheet.png')"

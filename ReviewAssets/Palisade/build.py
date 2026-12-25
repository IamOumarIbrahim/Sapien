import sys, os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from lib import *
V=Vector
# 2 m tileable section: 9 logs at 0.222 m pitch, x in [-1,1]
rails=(0.55,1.45)
for i in range(9):
    x=-1+2/9*(i+0.5); r=random.uniform(0.095,0.108); h=random.uniform(2.05,2.4)
    stake(f"{i}", V((x,0,-0.3)), V((x+random.uniform(-.025,.025), random.uniform(-.025,.025), h)), r, random.uniform(0.26,0.36))
for j,z in enumerate(rails):
    limb(f"Pole_Rail{j}", [V((-1+2*k/30, 0.15+0.012*math.sin(math.pi*k/15), z)) for k in range(31)], [0.055]*31)
    for i in range(9):
        x=-1+2/9*(i+0.5)
        for s in (-1,1):   # crossed lashing around log and rail
            pts=[]
            for k in range(73):
                t=k/72*2*math.pi*2; dz=s*0.05*math.cos(t/2)
                pts.append(V((x+0.11*math.sin(t)*0.55+s*0.012*math.cos(t), 0.075+0.14*math.cos(t), z+dz*math.sin(t)+0.012*s)))
            tube(f"Rope_{i}_{j}_{s}", pts, [0.009]*73, 6)
finish(HERE,"Palisade",0.8)

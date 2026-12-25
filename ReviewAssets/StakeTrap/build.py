import sys, os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from lib import *
V=Vector
# anti-beast stake bed: ground beam, angled stakes facing -Y, pegged and lashed
limb("Pole_Beam", [V((-1.1+2.2*k/30, 0, 0.11+0.006*noise.noise(V((k*.4,0,0))))) for k in range(31)], [0.095]*31, 18)
for i in range(8):
    x=-0.92+1.84*i/7; e=math.radians(random.uniform(34,44)); d=V((random.uniform(-.08,.08), -math.cos(e), math.sin(e)))
    c=V((x,0,0.17)); stake(f"{i}", c-d*0.3, c+d*random.uniform(0.85,1.05), 0.048, 0.26)
    coil(f"a{i}", V((x,0,0.11)), V((1,0,0)), 0.108, 0.1, 6)
limb("Pole_Rear", [V((-1.05+2.1*k/20, 0.24, 0.045)) for k in range(21)], [0.05]*21)
for i,x in enumerate((-1.0,-0.33,0.33,1.0)):
    stake(f"Peg{i}", V((x,0.33,0.34)), V((x,0.27,-0.14)), 0.032, 0.14)
finish(HERE,"StakeTrap",0.55)

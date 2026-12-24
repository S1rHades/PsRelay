# Coil: a power supply's coil, copper wound on a dark ring, with the current running round it.
from common import *

black = mat("black", (.008, .009, .012), .32, coat=.4)
rim = mat("rim", (.8, .85, .9), .4, emit=PALE, es=1.3)
mesh("floor", [(-40, -10, 0), (40, -10, 0), (40, 60, 0), (-40, 60, 0)], [(0, 1, 2, 3)], mat("board", (.004, .004, .006), .5))
cu = mat("cu", (.95, .45, .22), .2, 1); R1, r1, NT = 1.08, .36, 46; Zc = .46; W3 = []
lathe("core", [(R1+.29*math.cos(a), Zc+.29*math.sin(a)) for a in np.linspace(0, 2*math.pi, 40)], mat("fer", (.012, .014, .02), .4, coat=.3))
for i in range(NT*36+1):
    a = 2*math.pi*i/(NT*36)*.93+.25; q = 2*math.pi*i/36; rr = R1+r1*math.cos(q); W3.append((rr*math.cos(a), rr*math.sin(a), Zc+r1*math.sin(q)))
tubes("wire", [W3], .05, cu); f0, f1 = W3[0], W3[-1]
tubes("legs", [[f0, (f0[0]+.25, f0[1]-.02, .3), (f0[0]+.6, f0[1], .06), (6, f0[1]+.1, .06)], [f1, (f1[0]+.25, f1[1]-.02, .3), (f1[0]+.6, f1[1]-.1, .06), (6, f1[1]-.2, .06)]], .05, cu)
lathe("pad", [(.62, .0), (.62, .03), (.58, .04), (0, .04)], black); lathe("padr", [(.5, .042), (.5, .055), (.46, .055), (.46, .042)], mat("pr", emit=LIGHT, es=7)); lathe("post", [(.13, .04), (.13, .5), (.1, .54), (0, .54)], black); lathe("bulb", [(.16*math.sin(a), .68-.16*math.cos(a)) for a in np.linspace(0, math.pi, 24)], mat("bulb", emit=[.5*x+.5*y for x, y in zip(LIGHT, PALE)], es=11)); lathe("out", [(1.72, .004), (1.72, .014), (1.68, .014), (1.68, .004)], rim)
for k in range(3): lathe(f"o{k}", [(1.95+k*.3, .002), (1.95+k*.3, .008), (1.94+k*.3, .008), (1.94+k*.3, .002)], mat(f"ol{k}", emit=ACC, es=2.5/(k+1)))
core = [(W3[i], i/36/NT) for i in range(9, NT*36, 36)]   # the top of every turn
for l in ((0, 0, .75), .3, LIGHT, 34), ((-3.5, 3, 3), 1.6, ACC, 160), ((3, -3.5, 3), 1.2, lin("ffd0a0"), 80), ((-1, -4.5, 2), 1.2, DEEP, 80):
    area(*l, target=(0, 0, .5)); S.collection.objects[-1].visible_glossy = True   # the copper needs something to mirror
shoot(32, 20, -3, 7.5, 60, .69, .50, .35, .30)
save("coil", {"mid": scr((0, 0, .68)), "turns": [[*scr(p), round(f, 3)] for p, f in core]})   # turns: [x, y, size, how far along the wire]

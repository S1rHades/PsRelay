# Joystick: the controller's stick, close up. Soft rubber, a lit ring, and a shell of tiny dots that answers it.
from common import *

black = mat("black", (.008, .009, .012), .32, coat=.4)
shell = mat("shell", (.03, .033, .045), .6); rub = mat("rub", (.05, .052, .06), .5, coat=.1)
lathe("plate", [(1.12, -.02), (1.16, .0), (1.24, .03), (1.6, .03), (30, -1.2)], shell); lathe("well", [(1.12, -.02), (1.1, -.35), (.0, -.6)], black); lathe("ring", [(1.115, -.03), (1.15, .012), (1.19, .035), (1.2, .02), (1.13, -.05)], mat("rg", emit=[.6*x+.4*y for x, y in zip(ACC, LIGHT)], es=6))
lathe("dome", [(.95, -.34), (.86, -.12), (.66, .08), (.4, .2), (.3, .24), (.27, .5)], rub); Z = .82
lathe("cap", [(.27, .48), (.7, .56), (.86, .62), (.9, .68), (.9, .78), (.86, Z), (.8, Z+.012), (.74, Z), (.7, Z-.03), (.45, Z-.075), (0, Z-.095)], rub)
tubes("knurl", [[(.905*math.cos(a), .905*math.sin(a), z) for z in (.665, .795)] for a in np.linspace(0, 2*math.pi, 111)[:-1]], .009, rub); lathe("capring", [(.705, Z-.026), (.72, Z-.012), (.735, Z-.002)], mat("cr", emit=LIGHT, es=2.2))
pos = []; core = []
for i in range(38):
    R = 1.36+i*.085; k = int(2*math.pi*R/.085)
    for j in range(k):
        a = 2*math.pi*(j+.5*(i % 2))/k; x, y = R*math.cos(a), R*math.sin(a); z = .03-max(0, R-1.6)*1.23/28.4; pos.append((x, y, z))
        if y > -2.6 and rnd.random() < .22: core.append(((x, y, z+.012), R, rnd.choice([0, 0, 0, 1, 1, 2])))
balls("dots", pos, .0135, mat("dt", tuple(.06+.2*x for x in ACC), .3, emit=ACC, es=.55), .6)
RING = [(1.165*math.cos(a), 1.165*math.sin(a), .03) for a in np.linspace(0, 2*math.pi, 121)]
LID = [(.91*math.cos(a), .91*math.sin(a), .74) for a in np.linspace(0, 2*math.pi, 49)[:-1]]
area((-1.5, 3.2, 2.6), 1.4, LIGHT, 190, (0, 0, .5)); area((3.2, 1.8, 2), 1.2, MAG, 80, (0, 0, .5)); area((.5, -3.5, 3.2), 1.5, PALE, 90, (0, 0, .5)); area((-3.5, -2, 3), 2, ACC, 70, (0, 0, .5)); area((0, 0, -.1), .8, ACC, 10, (0, 0, 2))
shoot(38, -20, 4, 7.0, 60, .70, .50, .3, .26)
# dots: [x, y, size, distance from the stick, tone]
save("joystick", {"ring": [scr(p) for p in RING], "dots": [[*scr(p), round(R, 2), t] for p, R, t in core if scr(p) and -.05 < scr(p)[0] < 1.05 and -.05 < scr(p)[1] < 1.05], "lid": [scr(p)[:2] for p in LID]})

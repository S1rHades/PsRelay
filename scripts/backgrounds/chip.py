# Chip: a processor on its board, with the tracks its light runs along.
from common import *

# ---- the board: near black, glossy enough to mirror its lights
bm_ = mat("board", (.0035, .005, .012), .3, coat=.35); nt = bm_.node_tree
no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 90; bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = .05
nt.links.new(no.outputs[0], bu.inputs["Height"]); nt.links.new(bu.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])
mesh("floor", [(-30, -8, 0), (30, -8, 0), (30, 40, 0), (-30, 40, 0)], [(0, 1, 2, 3)], bm_)

# ---- tracks: buses of parallel lanes with 45 degree jogs, fanning out from each side
turn = lambda s, a, b: [(a, b), (-b, a), (-a, -b), (b, -a)][s]     # 0 right 1 back 2 left 3 front
paths = {n: [] for n, *_ in TONES}; beads = {n: [] for n, *_ in TONES}; rb = {n: [] for n, *_ in TONES}; pins = []; rp = []; tracks = []
PITCH = .043
for s in range(4):
    lat = -.86
    while lat < .84:
        k = rnd.choice([2, 3, 4, 4, 5, 6])
        if lat + (k-1)*PITCH > .88: break
        mid = lat+(k-1)*PITCH/2; o = mid/.86
        tone = rnd.choices([t[0] for t in TONES], WEIGHT)[0]; tone2 = rnd.choices([t[0] for t in TONES], WEIGHT)[0]
        fan = [(1.18+.5*(1-abs(o))+rnd.random()*.06, o*.62), (2.1+.7*(1-abs(o))+rnd.random()*.3, o*.95+rnd.choice([-.12, 0, .12])), (3.7+rnd.random()*.9, o*1.2+rnd.choice([-.3, 0, .3]))]
        end = rnd.choice([1.9, 2.6, 3.4, 4.6, 6, 8, 11]) if s != 3 else rnd.choice([1.8, 2.3, 3, 3.8])
        for i in range(k):
            l0 = lat+i*PITCH; P = [(1.0, l0)]; l = l0; e = end+rnd.random()*.35*(1 if k < 4 else .5)
            for a, d in fan:
                sg = 1 if d > 0 else -1; a0 = a-sg*(i-(k-1)/2)*PITCH*.414
                if a0 < P[-1][0]+.02: continue
                if a0+abs(d) > e: break
                if abs(d) > .02: P += [(a0, l), (a0+abs(d), l+d)]; l += d
            P.append((max(e, P[-1][0]+.08), l))
            z = .008; Q = [(*turn(s, a, b), z) for a, b in P]
            style = rnd.random(); t = tone if i % 3 else tone2
            if style < .72: paths[t].append(Q)
            else: paths[t].append(Q[:1]+[tuple(np.array(Q[0])*.6+np.array(Q[1])*.4)])
            if style > .5: # a string of beads
                L = [math.dist(a, b) for a, b in zip(Q, Q[1:])]; d = .08; tot = sum(L); a = rnd.random()*.4*tot; b = min(tot, a+rnd.uniform(.5, 2.6))
                while d < tot:
                    if style > .72 or a < d < b:
                        r = d; j = 0
                        while r > L[j]: r -= L[j]; j += 1
                        q = np.array(Q[j])+(np.array(Q[j+1])-np.array(Q[j]))*r/L[j]; beads[t].append((q[0], q[1], .012)); rb[t].append(.0105)
                    d += .036
            for a in [P[-1]]+([P[1]] if rnd.random() < .35 else []): pins.append((*turn(s, *a), .022)); rp.append(rnd.uniform(.016, .026))
            tracks.append((Q, [n for n, *_ in TONES].index(t)))
        lat += k*PITCH+rnd.choice([.03, .045, .08])
# more of the board, away from the package: buses that run from part to part
for _ in range(70):
    x, y = rnd.uniform(-8, 8), rnd.uniform(-2.5, 12)
    if abs(x) < 2.6 and abs(y) < 2.6: continue
    k = rnd.randint(2, 7); t = rnd.choices([q[0] for q in TONES], WEIGHT)[0]; s = rnd.randrange(4); a = 0; l = 0; J = []
    for _ in range(rnd.randint(1, 3)): a += rnd.uniform(.5, 1.4); d = rnd.choice([-.5, -.3, .3, .5]); J.append((a, d)); a += abs(d)
    end = a+rnd.uniform(.4, 1.6); dot = rnd.random() < .6
    for i in range(k):
        l = i*PITCH*1.1; P = [(rnd.random()*.2, l)]
        for a0, d in J: a1 = a0-(1 if d > 0 else -1)*i*PITCH*.455; P += [(a1, l), (a1+abs(d), l+d)]; l += d
        P.append((end+rnd.random()*.25, l)); Q = [(x+u, y+v, .006) for u, v in (turn(s, *p) for p in P)]
        if any(abs(q[0]) < 1.25 and abs(q[1]) < 1.25 for q in Q): continue
        paths[t].append(Q); pins += [(Q[0][0], Q[0][1], .02), (Q[-1][0], Q[-1][1], .02)]; rp += [.017, .017]
        if dot and i % 2 == 0:
            for a, b in zip(Q, Q[1:]):
                for q in np.arange(0, math.dist(a, b), .05): f = q/math.dist(a, b); beads[t].append(tuple(np.array(a)*(1-f)+np.array(b)*f)); rb[t].append(.0105)
for n, *_ in TONES:
    if paths[n]: tubes("t"+n, paths[n], .0052, line[n])
    balls("b"+n, beads[n], rb[n], bead[n], .7)
balls("pins", pins, rp, mat("pin", (.8, .85, .9), .3, emit=PALE, es=1.7), .8)

# ---- parts around it
dark = mat("dark", (.012, .014, .02), .35, coat=.3); metal = mat("metal", (.55, .56, .6), .25, 1); D = []; M = []; dots = {n: [] for n, *_ in TONES}
for _ in range(68):
    x, y = rnd.uniform(-7, 7), rnd.uniform(-1, 13)
    if abs(x) < 1.9 and abs(y) < 2.1: continue
    big = rnd.random() < .4; hx, hy = (rnd.uniform(.16, .42), rnd.uniform(.12, .34)) if big else (.05, .09)
    h = rnd.uniform(.08, .2)*(1+.56*(rnd.random()**2 if y > 1.5 else .1)); D.append((x, y, 0, hx, hy, h))
    if big:
        t = rnd.choices([q[0] for q in TONES], WEIGHT)[0]
        for i in range(int(hx*2/.09)):
            for j in range(int(hy*2/.075)):
                dots[t].append((x-hx+.06+i*.09, y-hy+.05+j*.075, h+.006))
    else: M += [(x, y-hy, 0, hx*1.05, .02, h*1.03), (x, y+hy, 0, hx*1.05, .02, h*1.03)]
boxes("dark", D, dark); boxes("metal", M, metal, .004)
for n, *_ in TONES: balls("d"+n, dots[n], .0115, bead[n], .5)

# ---- the package
top = mat("top", tuple(x*.2+.004 for x in ACC), .36, coat=.3)
slab("base", .985, .985, .215, .01, .06, mat("under", (.01, .012, .02), .4))
slab("rim", 1, 1, .22, .05, .185, mat("rim", (.8, .85, .9), .4, emit=PALE, es=1.3), .02)
slab("body", 1, 1, .22, .18, .215, top, .014); Z = .215
slab("step", .56, .56, .11, Z-.004, Z+.03, mat("step", tuple(x*.1 for x in ACC), .25, coat=.5), .01)
slab("steplit", .566, .566, .113, Z-.002, Z+.01, mat("sl", emit=PALE, es=5))
slab("frame", .43, .43, .115, Z+.03, Z+.12, mat("frame", (.9, .93, 1), .4, emit=PALE, es=1.512), .014, hole=(.335, .335, .05))
slab("well", .34, .34, .05, Z+.028, Z+.05, mat("well", (.004, .005, .01), .2, coat=.6))
core = []; R = 11
for i in range(8):
    x = (i-3.5)*.081
    for j in range(R):
        y = (j-(R-1)/2)*.057; core.append((x, y, Z+.062))
for j in range(R):
    k = j/(R-1); c = tuple(a*(1-k)**.7+b*k for a, b in zip(GOLD, MAG))
    balls(f"core{j}", [core[i*R+j] for i in range(8)], .0165, mat(f"c{j}", emit=c, es=3.4))
text("PSRelay", .15, (.84, -.84, Z+.002), mat("name", (.8, .85, .9), .4, emit=PALE, es=.7))


area((0, .1, .95), .7, ACC, 26); area((3.5, 5, 3.2), 3, ACC, 75); area((-4, 3, 3), 3, DEEP, 60); area((2.6, -4, 3), 2, LIGHT, 22)
shoot(39, 9, -3, 7.4, 60, .70, .50, .12, .252)
save("chip", {"tracks": [[t, way(Q)] for Q, t in tracks if len(way(Q)) > 1], "core": [scr(p) for p in core], "lid": [scr((x, y, Z))[:2] for x, y in rrect(1, 1, .22, 5)]})

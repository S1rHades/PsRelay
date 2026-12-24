# What the rendered backgrounds share: colours, materials, shapes, camera and output (pip install bpy).
# Every scene runs as: python SCENE.py WIDTH SAMPLES OUT_PREFIX [accent hex] [light hex] [deep hex]
# and writes OUT.png and OUT.js (where its lights are, as fractions of the picture, for ambient.js).
import bpy, math, os, sys, json, random
import numpy as np
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view as w2c
W, SPP, OUT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
hexs = (sys.argv[4:7] + ["1670d6", "6ea8f2", "423cc8"][len(sys.argv[4:7]):])
lin = lambda h: tuple((c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4) for c in (int(h.lstrip("#")[i:i+2], 16)/255 for i in (0, 2, 4)))
ACC, LIGHT, DEEP = map(lin, hexs)
MAG, AMB, GOLD, PALE = lin("ee2f9a"), lin("ff7a2a"), lin("ffc07a"), lin("eaf2ff")
rnd = random.Random(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
def mat(name, col=(0, 0, 0), rough=.4, metal=0, emit=None, es=0, coat=0, trans=0, ior=1.45):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    for k, v in {"Base Color": (*col, 1), "Roughness": rough, "Metallic": metal, "Coat Weight": coat, "Transmission Weight": trans, "IOR": ior}.items(): b.inputs[k].default_value = v
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m
def mesh(name, V, F, m, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update()
    if smooth: me.shade_smooth()
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); me.materials.append(m); return o
def rrect(hx, hy, r, n=14):
    P = []
    for cx, cy, a0 in ((hx-r, hy-r, 0), (-hx+r, hy-r, 90), (-hx+r, -hy+r, 180), (hx-r, -hy+r, 270)):
        for a in np.linspace(a0, a0+90, n): P.append((cx+r*math.cos(math.radians(a)), cy+r*math.sin(math.radians(a))))
    return P
def slab(name, hx, hy, r, z0, z1, m, bevel=.0, hole=None):
    P = rrect(hx, hy, r); n = len(P)
    if hole:
        Q = rrect(*hole); V = [(x, y, z) for z in (z0, z1) for L in (P, Q) for x, y in L]; F = []
        for i in range(n):
            j = (i+1) % n; a, b, c, d = 0, n, 2*n, 3*n
            F += [(a+i, a+j, c+j, c+i), (b+j, b+i, d+i, d+j), (c+i, c+j, d+j, d+i), (a+j, a+i, b+i, b+j)]
    else:
        V = [(x, y, z0) for x, y in P] + [(x, y, z1) for x, y in P]
        F = [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2*n))]
    o = mesh(name, V, F, m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 5; b.limit_method = "ANGLE"; o.data.shade_smooth()
        b.harden_normals = True
    return o
def tubes(name, paths, r, m):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
    for P in paths:
        s = cu.splines.new("POLY"); s.points.add(len(P)-1)
        for q, p in zip(s.points, P): q.co = (*p, 1)
    o = bpy.data.objects.new(name, cu); S.collection.objects.link(o); cu.materials.append(m); return o
SPH = None
def balls(name, pts, r, m, squash=1.0):
    global SPH
    if not pts: return
    if SPH is None:
        import bmesh; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); bm.verts.index_update()
        SPH = (np.array([v.co[:] for v in bm.verts]), [tuple(v.index for v in f.verts) for f in bm.faces])
    sv, sf = SPH; V = []; F = []
    rs = r if isinstance(r, list) else [r]*len(pts)
    for k, (p, q) in enumerate(zip(pts, rs)):
        V += (sv*np.array([q, q, q*squash])+np.array(p)).tolist(); o = k*len(sv); F += [tuple(i+o for i in f) for f in sf]
    mesh(name, V, F, m, True)
def boxes(name, L, m, bevel=.01):
    V = []; F = []
    for x, y, z, hx, hy, h in L:
        o = len(V); V += [(x+a*hx, y+b*hy, z+c*h) for c in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        F += [tuple(o+i for i in f) for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
    if L:
        b = mesh(name, V, F, m).modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 2

# ---- lights by colour
TONES = [("acc", ACC, 11), ("light", LIGHT, 4.5), ("deep", DEEP, 12), ("mag", MAG, 5), ("amb", AMB, 5), ("gold", GOLD, 4)]
WEIGHT = [5, 3, 3, 2.2, 2, 1.6]
line = {n: mat("l"+n, c, emit=c, es=e*.13) for n, c, e in TONES}
bead = {n: mat("b"+n, c, emit=tuple(x*.88+.12*y for x, y in zip(c, PALE)), es=e*.62) for n, c, e in TONES}
white = mat("white", emit=PALE, es=9)

def area(loc, size, col, e, target=(0, 0, .1)):
    l = bpy.data.lights.new("a", "AREA"); l.energy = e; l.size = size; l.color = tuple(x/max(col) for x in col); o = bpy.data.objects.new("a", l); S.collection.objects.link(o); o.location = loc; o.visible_glossy = False
    o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
def text(body, size, loc, m, align="RIGHT"):
    tc = bpy.data.curves.new("name", "FONT"); tc.body = body; tc.size = size; tc.extrude = .001; tc.align_x = align
    tc.font = bpy.data.fonts.load(os.path.abspath("Inter.ttf"))   # colors.sh makes it from the app's own font
    to = bpy.data.objects.new("name", tc); S.collection.objects.link(to); to.location = loc; tc.materials.append(m)
def lathe(name, prof, m, n=128):   # a turned body, from (radius, height) points
    V = [(r*math.cos(2*math.pi*i/n), r*math.sin(2*math.pi*i/n), z) for r, z in prof for i in range(n)]
    F = [(k*n+i, k*n+(i+1) % n, (k+1)*n+(i+1) % n, (k+1)*n+i) for k in range(len(prof)-1) for i in range(n)]
    mesh(name, V, F, m, True).data.set_sharp_from_angle(angle=.6)
def shoot(ELEV, AZIM, ROLL, DIST, LENS, CX, CY, TZ, FSTOP):   # CX, CY: where the middle of the scene sits on screen
    wd = bpy.data.worlds.new("w"); S.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (*[x*.014+.0008 for x in ACC], 1)
    cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); S.collection.objects.link(cam); S.camera = cam
    el, az = math.radians(ELEV), math.radians(AZIM); T = Vector((0, 0, TZ)); d = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
    cam.location = T+d*DIST; cam.rotation_euler = ((-d).to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(math.radians(ROLL), 3, "Z")).to_euler()
    cd.lens = LENS*.78; cd.shift_x = .5-CX; cd.shift_y = -(.5-CY)*9/16
    cd.dof.use_dof = True; cd.dof.focus_distance = DIST-.55; cd.dof.aperture_fstop = FSTOP
    r = S.render; r.engine = "CYCLES"; r.resolution_x = W; r.resolution_y = round(W*9/16); S.cycles.samples = SPP; S.cycles.use_denoising = True; S.cycles.max_bounces = 4
    S.cycles.sample_clamp_indirect = 4; S.cycles.use_adaptive_sampling = True
    S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"
    r.image_settings.file_format = "PNG"; r.filepath = OUT+".png"
    bpy.context.view_layer.update()
def scr(p): q = w2c(S, S.camera, Vector(p)); return [round(q.x, 4), round(1-q.y, 4), round(1/q.z*7, 2)] if q.z > .6 else None
def way(Q):
    P = []
    for p in map(scr, Q):
        if p: P.append(p)
        if p and not (-.1 < p[0] < 1.1 and -.1 < p[1] < 1.1): break
    return P
def save(name, D):
    with open(OUT+".js", "w") as f: f.write(f"// Made by scripts/backgrounds: where the lights of {name}-*.webp are. See {name}() in ambient.js.\nwindow.{name.upper()} = {json.dumps(D, separators=(',', ':'))};\n")
    if SPP: bpy.ops.render.render(write_still=True)   # 0 samples: only the .js

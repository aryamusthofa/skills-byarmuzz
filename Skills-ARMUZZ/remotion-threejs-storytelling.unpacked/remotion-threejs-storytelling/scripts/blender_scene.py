# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""[Salin ke <project>/blender/ agar path ../src dan ../public benar] Menara Galata 30 detik untuk Blender 4.x (juga mencoba 3.6 dan 5.x).
Membaca ../src/timeline.json dan ../public/sfx/*.wav (sumber yang sama dengan Remotion).

GUI : tab Scripting > Open > Run Script, lalu File > Save As > galata.blend
CLI : blender -b -P galata_blender.py -- --save
      blender -b -P galata_blender.py -- --render --quality draft --engine eevee
Opsi: --quality draft|final   --engine eevee|cycles   --save   --render
Catatan: karakter foto TIDAK ada di versi Blender (karakter ada di Remotion)."""
import bpy, json, math, os, sys, random
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
QUALITY, ENGINE = opt('--quality', 'draft'), opt('--engine', 'eevee')
RENDER = '--render' in argv
SAVE = '--save' in argv or RENDER
try:
    ROOT = os.path.dirname(os.path.abspath(__file__))
except NameError:
    ROOT = os.path.join(bpy.path.abspath('//'), 'blender')
PROJ = os.path.abspath(os.path.join(ROOT, '..'))
TL = json.load(open(os.path.join(PROJ, 'src', 'timeline.json')))
FPS, DUR, S, TR, CUES = TL['fps'], TL['duration'], TL['shots'], TL['trans'], TL['cues']

ease = lambda t: t * t * (3 - 2 * t)
lerp = lambda a, b, t: a + (b - a) * t
lv = lambda a, b, t: [lerp(x, y, t) for x, y in zip(a, b)]
clamp = lambda x, a=0, b=1: min(b, max(a, x))
Hh = lambda x, z: min(9, max(0, (z + 14) * .3))
Y0 = Hh(0, 0)
B = lambda x, y, z: Vector((x, -z, y))          # koordinat three.js -> Blender

def lin(h):
    return tuple(((h >> s & 255) / 255) ** 2.2 for s in (16, 8, 0))

# ---------- bersihkan scene ----------
for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
    for x in list(coll):
        coll.remove(x)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 0, DUR - 1
sc.render.fps = FPS
RNG = random.Random(7)

# ---------- helper material ----------
def pm(name, rgb=(.8, .8, .8), rough=.85):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    return m, b

def emi(b, rgb, s):
    for k in ('Emission Color', 'Emission'):
        if k in b.inputs:
            b.inputs[k].default_value = (*rgb, 1); break
    b.inputs['Emission Strength'].default_value = s

def objcol(name, rough=.85):
    m, b = pm(name, rough=rough); nt = m.node_tree
    oi = nt.nodes.new('ShaderNodeObjectInfo'); nt.links.new(oi.outputs['Color'], b.inputs['Base Color'])
    return m

def facade():
    m, b = pm('facade', rough=.9); nt = m.node_tree; n = nt.nodes
    tc, mp, oi = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping'), n.new('ShaderNodeObjectInfo')
    mp.inputs['Scale'].default_value = (4, 4, 6)
    c1, c2 = n.new('ShaderNodeTexChecker'), n.new('ShaderNodeTexChecker')
    c1.inputs['Color2'].default_value = (.03, .05, .09, 1)
    c2.inputs['Color1'].default_value = (0, 0, 0, 1); c2.inputs['Color2'].default_value = (1, .62, .25, 1)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    for c in (c1, c2):
        nt.links.new(mp.outputs['Vector'], c.inputs['Vector'])
    nt.links.new(oi.outputs['Color'], c1.inputs['Color1']); nt.links.new(c1.outputs['Color'], b.inputs['Base Color'])
    for k in ('Emission Color', 'Emission'):
        if k in b.inputs:
            nt.links.new(c2.outputs['Color'], b.inputs[k]); break
    return m, b

# ---------- helper mesh ----------
def mkobj(name, verts, faces, mat=None, uvs=None, smooth=False, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if uvs:
        uv = me.uv_layers.new()
        for p in me.polygons:
            for li, vi in zip(p.loop_indices, p.vertices):
                uv.data[li].uv = uvs[vi]
    for p in me.polygons:
        p.use_smooth = smooth
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc
    return o

def lathe(name, prof, mat, z0=0.0, seg=64, loc=None):
    v, f, uv = [], [], []
    ymax = max(p[1] for p in prof) or 1
    for j in range(seg + 1):
        a = j / seg * math.tau
        for r, y in prof:
            v.append((r * math.sin(a), -r * math.cos(a), y)); uv.append((j / seg, y / ymax))
    P = len(prof)
    for j in range(seg):
        for i in range(P - 1):
            a = j * P + i
            f.append((a, a + P, a + P + 1, a + 1))
    return mkobj(name, v, f, mat, uv, True, loc or (0, 0, z0))

CUBE = None; PYR = None
def shared_meshes():
    global CUBE, PYR
    CUBE = bpy.data.meshes.new('cube'); CUBE.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (-.5, -.5, 1), (.5, -.5, 1), (.5, .5, 1), (-.5, .5, 1)], [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    PYR = bpy.data.meshes.new('pyr'); PYR.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (0, 0, 1)], [], [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
shared_meshes()

MCACHE = {}
def inst(name, mesh, mat, loc, scale, color=None, rot=0.0):
    key = (mesh.name, mat.name)                      # satu salinan mesh per material (data mesh dibagi, material tidak tertukar)
    if key not in MCACHE:
        m2 = mesh.copy(); m2.materials.append(mat); MCACHE[key] = m2
    o = bpy.data.objects.new(name, MCACHE[key])
    o.location = loc; o.scale = scale; o.rotation_euler.z = rot
    if color: o.color = (*color, 1)
    sc.collection.objects.link(o); return o

# ---------- air & daratan ----------
wm, wb = pm('water', (.05, .2, .35), .05); nt = wm.node_tree; n = nt.nodes
tc, mp, nz, bp = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping'), n.new('ShaderNodeTexNoise'), n.new('ShaderNodeBump')
mp.inputs['Scale'].default_value = (.5, .5, .5); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 4; bp.inputs['Strength'].default_value = .25
nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], wb.inputs['Normal'])
for f, w in ((0, 0.0), (DUR, 8.0)):
    nz.inputs['W'].default_value = w; nz.inputs['W'].keyframe_insert('default_value', frame=f)
mkobj('water', [(-250, -250, .3), (250, -250, .3), (250, 250, .3), (-250, 250, .3)], [(0, 1, 2, 3)], wm)

lm, lb = pm('land', (.45, .36, .22), .95); nt = lm.node_tree
nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 30
cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (.35, .28, .16, 1); cr.color_ramp.elements[1].color = (.55, .45, .28, 1)
nt.links.new(nz2.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], lb.inputs['Base Color'])
N = 48; tv, tf = [], []
for i in range(N + 1):
    for j in range(N + 1):
        x, z = -80 + 160 * i / N, -80 + 160 * j / N
        tv.append(tuple(B(x, Hh(x, z), z)))
for i in range(N):
    for j in range(N):
        a = i * (N + 1) + j; tf.append((a, a + 1, a + N + 2, a + N + 1))
mkobj('land', tv, tf, lm, smooth=True)

# ---------- menara ----------
stone, sb = pm('stone', (.7, .6, .45), .9); nt = stone.node_tree; n = nt.nodes
tcs, mps, brk = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeMapping'), n.new('ShaderNodeTexBrick')
mps.inputs['Scale'].default_value = (24, 22, 1)
brk.inputs['Color1'].default_value = (.62, .5, .36, 1); brk.inputs['Color2'].default_value = (.5, .4, .28, 1); brk.inputs['Mortar'].default_value = (.25, .2, .14, 1)
nt.links.new(tcs.outputs['UV'], mps.inputs['Vector']); nt.links.new(mps.outputs['Vector'], brk.inputs['Vector']); nt.links.new(brk.outputs['Color'], sb.inputs['Base Color'])
prof = [(3.8, 0), (3.35, 1.5), (3, 3), (2.95, 14), (3.1, 14.5), (3.95, 15.1), (4, 15.7), (3.35, 15.75), (3.3, 16.2), (3.3, 19.2), (3.7, 19.5), (3.75, 19.9), (0.01, 19.9)]
TZ = Y0 - .3
lathe('tower', prof, stone, loc=(0, 0, TZ))
slate, _ = pm('slate', lin(0x6f7c8c), .6)
lathe('roof', [(4.35, 0), (0.01, 7)], slate, loc=(0, 0, TZ + 19.9))
lathe('lantern', [(.55, 0), (.65, 1.4), (.01, 1.4)], stone, loc=(0, 0, TZ + 26.9))
lathe('lantern_cap', [(.8, 0), (.01, 1.4)], slate, loc=(0, 0, TZ + 28.3))
lathe('rail', [(3.88, 16.3), (4.02, 16.3), (4.02, 16.45), (3.88, 16.45), (3.88, 16.3)], stone, loc=(0, 0, TZ))
tw, twb = pm('tower_windows', (.02, .015, .01), .5); emi(twb, (1, .75, .38), 0)
for (y, cnt, r, w, h) in ((17.7, 12, 3.33, .95, 1.6), (8, 8, 2.97, .55, 1.2), (11.5, 8, 2.97, .55, 1.2), (5, 6, 3.2, .55, 1.1)):
    for i in range(cnt):
        a = i / cnt * math.tau + (.39 if y == 11.5 else 0)
        inst('tw', CUBE, tw, (math.sin(a) * r, -math.cos(a) * r, TZ + y - h / 2), (w, .14, h), rot=a)

# ---------- kota ----------
fm, fb = facade(); emi(fb, (1, .62, .25), 0)
rm = objcol('roofs', .7)
walls = [0xe8d8b8, 0xd9c7a3, 0xc9b793, 0xe3cfc0, 0xbfae96, 0xd8d2c4]; roofs = [0xd9622b, 0xc9542a, 0xe07a3c]
count = 0
for x in [-62 + 4.2 * i for i in range(30)]:
    for z in [-13 + 4.2 * j for j in range(17)]:
        px, pz = x + (RNG.random() - .5) * 1.5, z + (RNG.random() - .5) * 1.5
        if RNG.random() < .15 or math.hypot(px, pz) < 10: continue
        w, d, h = 2.4 + RNG.random() * 1.2, 2.4 + RNG.random() * 1.2, 2 + RNG.random() * 4.5
        g = Hh(px, pz) - .3
        inst('b', CUBE, fm, (px, -pz, g), (w, d, h), lin(RNG.choice(walls)))
        inst('r', PYR, rm, (px, -pz, g + h), (w * 1.1, d * 1.1, 1.3), lin(RNG.choice(roofs))); count += 1
print('bangunan:', count)

# ---------- tepi seberang + masjid + perahu ----------
fm2 = objcol('far', 1.0)
for x in [-100 + 3.5 * i for i in range(58)]:
    h = 3 + RNG.random() * 5
    inst('far', CUBE, fm2, (x, 90 + RNG.random() * 8, .3), (3, 3, h), lin(0xc8c0b4))
dome = [(6 * math.sin(t), 6 + 6 * math.cos(t)) for t in [math.pi / 2 * (1 - k / 12) for k in range(13)]]
dm, _ = pm('dome', lin(0x8f98a6), .5); mm, _ = pm('mosque', lin(0xd6cdbd), .8)
lathe('dome', [(max(r, .01), y - 6) for r, y in dome], dm, loc=(-22, 92, 6)); lathe('mosque_base', [(6.5, 0), (6, 6), (.01, 6)], mm, loc=(-22, 92, 0))
for dx in (-9, 9):
    lathe('minaret', [(.7, 0), (.5, 21), (.8, 21.2), (.8, 21.8), (.01, 25)], mm, loc=(-22 + dx, 92, 0), seg=24)
boatm = objcol('boat', .6); boats = []
for k in range(5):
    hull = inst('boat', CUBE, boatm, (0, 22 + k * 9, .6), (4, 1.5, .9), lin(0xf2efe8))
    cab = inst('cabin', CUBE, boatm, (.3, 0, .9), (1.6, 1.2, 1), lin(0xd9622b if k % 2 else 0x3a5f8a)); cab.parent = hull
    cab.location = (.3 / 4, 0, 1.0); cab.scale = (1.6 / 4, 1.2 / 1.5, 1 / .9)
    boats.append(hull)
for k, hb in enumerate(boats):
    for f in range(0, DUR + 1, 6):
        hb.location = (((f * (.35 + k * .1) + k * 40) % 160) - 80, hb.location[1], hb.location[2]); hb.keyframe_insert('location', index=0, frame=f)

# ---------- langit, matahari (waktu hari) ----------
K, EL = [0, 300, 600, 760, 900], [6, 28, 50, 5, -3]
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
sky = nt.nodes.new('ShaderNodeTexSky')
for attr, val in (('sky_type', 'NISHITA'), ('sun_disc', False)):
    try: setattr(sky, attr, val)
    except Exception: pass
bg, wo = nt.nodes.new('ShaderNodeBackground'), nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(sky.outputs[0], bg.inputs['Color']); nt.links.new(bg.outputs[0], wo.inputs[0])
ld = bpy.data.lights.new('Sun', 'SUN'); sun = bpy.data.objects.new('Sun', ld); sc.collection.objects.link(sun)
t0 = bpy.data.objects.new('target', None); t0.location = (0, 0, Y0 + 8); sc.collection.objects.link(t0)
tcon = sun.constraints.new('TRACK_TO'); tcon.target = t0; tcon.track_axis = 'TRACK_NEGATIVE_Z'; tcon.up_axis = 'UP_Y'
SC = [0xffc99a, 0xfff0d8, 0xffffff, 0xff9a55, 0x6b7fc0]; SI = [3, 4, 5, 3, .2]
dx, dz = 45 / math.hypot(45, 55), 55 / math.hypot(45, 55)
for k, f in enumerate(K):
    e = math.radians(EL[k])
    try:
        sky.sun_elevation = e; sky.keyframe_insert('sun_elevation', frame=f)
    except Exception as ex: print('sky key:', ex)
    sun.location = B(dx * 80 * math.cos(e), 80 * math.sin(e), dz * 80 * math.cos(e)); sun.keyframe_insert('location', frame=f)
    ld.color = lin(SC[k]); ld.keyframe_insert('color', frame=f); ld.energy = SI[k]; ld.keyframe_insert('energy', frame=f)
# jendela menyala menjelang senja
for f, s in ((690, 0), (790, 4)):
    fb.inputs['Emission Strength'].default_value = s; fb.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
    twb.inputs['Emission Strength'].default_value = s * 1.5; twb.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)

# ---------- kamera (port 1:1 dari shots di scene.ts) ----------
def shot(f):
    i = 0
    while i < 5 and f >= S[i + 1]: i += 1
    t = clamp((f - S[i]) / (S[i + 1] - S[i])); t = t if i == 3 else ease(t)
    if i == 0: p, l, fov = lv([-34, 5, -52], [-10, 10, -28], t), [0, Y0 + 11, 0], 45
    elif i == 1:
        a, r = lerp(1.2, 3, t), lerp(27, 23, t); p, l, fov = [math.sin(a) * r, lerp(18, 15, t), math.cos(a) * r], [0, Y0 + 13, 0], 40
    elif i == 2: p, l, fov = lv([3, Y0 + 2.5, 8], [5, Y0 + 27, 16], t), lv([0, Y0 + 7, 0], [0, Y0 + 27, 0], t), 55
    elif i == 3: p, l, fov = lv([-48, 20, 42], [48, 19, 24], t), lv([-12, 9, 12], [12, Y0 + 12, 0], t), 62
    elif i == 4: p, l, fov = lv([30, 3, -40], [-10, 4.5, -22], t), lv([4, Y0 + 14, 0], [-4, Y0 + 16, 0], t), 38
    else: p, l, fov = lv([0, 24, 24], [0, 52, 84], t), lv([0, Y0 + 10, -6], [0, 5, -30], t), 42
    p[1] = max(p[1], Hh(p[0], p[2]) + 2)
    return p, l, fov

cd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
tg = bpy.data.objects.new('look', None); sc.collection.objects.link(tg)
cc = cam.constraints.new('TRACK_TO'); cc.target = tg; cc.track_axis = 'TRACK_NEGATIVE_Z'; cc.up_axis = 'UP_Y'
cd.sensor_width = 36

# ---------- overlay transisi (1 plane menempel di kamera) ----------
om = bpy.data.materials.new('overlay'); om.use_nodes = True; nt = om.node_tree; nt.nodes.clear(); n = nt.nodes
for attr, val in (('blend_method', 'BLEND'), ('surface_render_method', 'BLENDED')):
    try: setattr(om, attr, val)
    except Exception: pass
tcn, sep = n.new('ShaderNodeTexCoord'), n.new('ShaderNodeSeparateXYZ')
vfade, vw1, vw2, vir = (n.new('ShaderNodeValue') for _ in range(4)); rgb = n.new('ShaderNodeRGB')
M = lambda op: (lambda nd: (setattr(nd, 'operation', op), nd)[1])(n.new('ShaderNodeMath'))
lt, gt, wipe, mx1, mx2 = M('LESS_THAN'), M('GREATER_THAN'), M('MULTIPLY'), M('MAXIMUM'), M('MAXIMUM')
vd = n.new('ShaderNodeVectorMath'); vd.operation = 'DISTANCE'; vd.inputs[1].default_value = (.5, .5, 0)
irisf = M('GREATER_THAN'); trn, ems, mix, out = n.new('ShaderNodeBsdfTransparent'), n.new('ShaderNodeEmission'), n.new('ShaderNodeMixShader'), n.new('ShaderNodeOutputMaterial')
L = nt.links.new
L(tcn.outputs['UV'], sep.inputs['Vector']); L(sep.outputs['X'], lt.inputs[0]); L(vw1.outputs[0], lt.inputs[1]); L(sep.outputs['X'], gt.inputs[0]); L(vw2.outputs[0], gt.inputs[1])
L(lt.outputs[0], wipe.inputs[0]); L(gt.outputs[0], wipe.inputs[1]); L(tcn.outputs['UV'], vd.inputs[0]); L(vd.outputs['Value'], irisf.inputs[0]); L(vir.outputs[0], irisf.inputs[1])
L(vfade.outputs[0], mx1.inputs[0]); L(wipe.outputs[0], mx1.inputs[1]); L(mx1.outputs[0], mx2.inputs[0]); L(irisf.outputs[0], mx2.inputs[1])
L(rgb.outputs[0], ems.inputs['Color']); ems.inputs['Strength'].default_value = 3
L(mx2.outputs[0], mix.inputs['Fac']); L(trn.outputs[0], mix.inputs[1]); L(ems.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs['Surface'])
vw1.outputs[0].default_value = 0; vw2.outputs[0].default_value = 0; vir.outputs[0].default_value = .8; vfade.outputs[0].default_value = 0
pl = mkobj('overlay', [(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [(0, 1, 2, 3)], om, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
pl.parent = cam; pl.location = (0, 0, -1)
for a in ('visible_shadow', 'visible_glossy', 'visible_diffuse', 'visible_transmission', 'visible_volume_scatter'):
    try: setattr(pl, a, False)
    except Exception: pass
COL = {'black': (0, 0, 0), 'white': (1, 1, 1), 'dusk': lin(0x0b1530), 'wipe': lin(0x0b1530), 'iris': (0, 0, 0)}
def key(sock, f, v):
    sock.default_value = v; sock.keyframe_insert('default_value', frame=f)
key(rgb.outputs[0], 0, (0, 0, 0, 1))
key(vfade.outputs[0], 0, 1.0); key(vfade.outputs[0], 8, 0.0)           # fade-in awal
for T in TR:
    f, wd, ty = T['f'], T['w'], T['type']
    key(rgb.outputs[0], f - wd - 1, (*COL[ty], 1)); key(rgb.outputs[0], f - wd, (*COL[ty], 1))
    if ty in ('black', 'white', 'dusk'):
        key(vfade.outputs[0], f - wd, 0.0); key(vfade.outputs[0], f, 1.0); key(vfade.outputs[0], f + wd, 0.0)
    elif ty == 'wipe':
        key(vw1.outputs[0], f - wd, 0.0); key(vw1.outputs[0], f, 1.001); key(vw2.outputs[0], f, 0.0); key(vw2.outputs[0], f + wd, 1.001)
    else:
        key(vir.outputs[0], f - wd, .8); key(vir.outputs[0], f, 0.0); key(vir.outputs[0], f + wd, .8)

# ---------- keyframe kamera tiap frame (tepat, tanpa interpolasi) ----------
for f in range(DUR):
    p, l, fov = shot(f)
    cam.location = B(*p); tg.location = B(*l)
    hf = 2 * math.atan(math.tan(math.radians(fov) / 2) * 16 / 9); cd.lens = 18 / math.tan(hf / 2)
    wd = 36 / cd.lens * 1.02; pl.scale = (wd, wd * 9 / 16, 1)
    cam.keyframe_insert('location', frame=f); tg.keyframe_insert('location', frame=f); cd.keyframe_insert('lens', frame=f); pl.keyframe_insert('scale', frame=f)

def fcs(idb):
    ad = getattr(idb, 'animation_data', None)
    if not ad or not ad.action: return []
    a = ad.action
    if hasattr(a, 'fcurves'): return list(a.fcurves)
    out = []
    for ly in a.layers:
        for st in ly.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out
for ob in [cam, tg, pl, cd] + boats:
    for fc in fcs(ob):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
for fc in fcs(om.node_tree):
    if '["RGB"]' in fc.data_path:                    # warna overlay berganti mendadak per transisi
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'

# ---------- audio dari cue sheet ----------
se = sc.sequence_editor_create(); strips = getattr(se, 'strips', None) or se.sequences
types = sorted({c['t'] for c in CUES})
for i, c in enumerate(CUES):
    st = strips.new_sound(f"{c['t']}_{i}", os.path.join(PROJ, 'public', 'sfx', c['t'] + '.wav'), 1 + types.index(c['t']), c['f'])
    st.volume = c['v']

# ---------- render ----------
items = [i.identifier for i in sc.render.bl_rna.properties['engine'].enum_items]
if ENGINE == 'cycles': sc.render.engine = 'CYCLES'
else: sc.render.engine = next((e for e in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE') if e in items), items[0])
fin = QUALITY == 'final'
sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if fin else (1280, 720); sc.render.resolution_percentage = 100
try:
    if sc.render.engine == 'CYCLES':
        sc.cycles.samples = 192 if fin else 32; sc.cycles.use_denoising = True
        pr = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try: pr.compute_device_type = t
            except TypeError: continue
            pr.get_devices()
            if any(d.type != 'CPU' for d in pr.devices):
                for d in pr.devices: d.use = d.type != 'CPU'
                sc.cycles.device = 'GPU'; print('GPU:', t); break
    else:
        sc.eevee.taa_render_samples = 64 if fin else 16
except Exception as ex: print('render opts:', ex)
for vt in ('AgX', 'Filmic'):
    try: sc.view_settings.view_transform = vt; break
    except Exception: pass
r = sc.render; r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.constant_rate_factor = 'HIGH' if fin else 'MEDIUM'
r.ffmpeg.audio_codec = 'AAC'; r.ffmpeg.audio_bitrate = 192; r.ffmpeg.audio_channels = 'STEREO'
os.makedirs(os.path.join(PROJ, 'out'), exist_ok=True); r.filepath = os.path.join(PROJ, 'out', 'galata_blender.mp4')
if SAVE:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'galata.blend')); print('tersimpan:', os.path.join(ROOT, 'galata.blend'))
if RENDER:
    bpy.ops.render.render(animation=True)

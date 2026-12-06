# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Renderer preview MP4 tanpa browser/GPU/Blender: poligon 3D flat-shaded (numpy+OpenCV), karakter PNG, teks kinetik, transisi.
Dipakai saat Chromium/Remotion tidak ada (mis. sandbox) atau untuk draft cepat (~60 dtk untuk 900 frame 720p).
Ini CONTOH untuk scene Galata. Untuk cerita baru ganti: build_static() (geometri), shot() (kamera), palet K/SKY/SUN, teks di character_and_text().
Pakai : PROJ=<folder project> python preview_renderer.py sheet 40,120,230,380 sheet.jpg      # contact sheet cek visual
        PROJ=<folder project> python preview_renderer.py seg 0 450 seg0.mp4                  # render segmen (bagi 2-3 bagian per panggilan <300 dtk)
        ffmpeg -f concat -safe 0 -i list.txt -i master_audio.wav -c:v copy -c:a aac -b:a 192k -shortest out.mp4
Batasan: bukan tampilan Three.js/Remotion (tanpa tekstur, urutan gambar painter's algorithm)."""
import cv2, numpy as np, math, sys, os, glob, subprocess, json
from PIL import Image, ImageDraw, ImageFont
W, H, FPS, DUR = 1280, 720, 30, 900
PROJ = os.environ.get('PROJ', os.getcwd())   # folder project (berisi src/timeline.json, public/man.png)
TL = json.load(open(PROJ + '/src/timeline.json')); S, TR, CUES, HERO = TL['shots'], TL['trans'], TL['cues'], TL['hero']
clamp = lambda x, a=0, b=1: min(b, max(a, x)); ease = lambda t: t * t * (3 - 2 * t); lerp = lambda a, b, t: a + (b - a) * t
Hh = lambda x, z: min(9, max(0, (z + 14) * .3)); Y0 = Hh(0, 0)
hexc = lambda h: np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], np.float32) / 255   # RGB 0..1
rng = np.random.default_rng(7)

# ================= geometri =================
class G:
    def __init__(s): s.V = []; s.C = []; s.N = []; s.P = []; s.E = []; s.T = []; s.B = []
    def add(s, verts, col, nrm=None, par=-1, emi=-1., two=False, base=False):
        v = np.array(verts, np.float32)
        if len(v) < 5: v = np.vstack([v, np.repeat(v[-1:], 5 - len(v), 0)])
        if nrm is None:
            n = np.cross(v[1] - v[0], v[2] - v[0]); nrm = n / (np.linalg.norm(n) + 1e-9)
        s.V.append(v); s.C.append(col); s.N.append(np.array(nrm, np.float32)); s.P.append(par); s.E.append(emi); s.T.append(two); s.B.append(base)
        return len(s.V) - 1
    def pack(s):
        if not s.V: return None
        return (np.array(s.V), np.array(s.C, np.float32), np.array(s.N), np.array(s.P), np.array(s.E, np.float32), np.array(s.T), np.array(s.B))
def lathe(g, prof, y0, seg, cx, cz, colfn):
    for i in range(len(prof) - 1):
        (r0, a0), (r1, a1) = prof[i], prof[i + 1]; dr, dy = r1 - r0, a1 - a0; L = math.hypot(dr, dy) or 1
        for j in range(seg):
            t0, t1 = j / seg * 2 * math.pi, (j + 1) / seg * 2 * math.pi; tm = (t0 + t1) / 2
            P = [(cx + r0 * math.sin(t0), y0 + a0, cz + r0 * math.cos(t0)), (cx + r0 * math.sin(t1), y0 + a0, cz + r0 * math.cos(t1)),
                 (cx + r1 * math.sin(t1), y0 + a1, cz + r1 * math.cos(t1)), (cx + r1 * math.sin(t0), y0 + a1, cz + r1 * math.cos(t0))]
            g.add(P, colfn(i, j), nrm=(dy / L * math.sin(tm), -dr / L, dy / L * math.cos(tm)))
def box(g, cx, by, cz, sx, sy, sz, col, top=True):
    x0, x1, z0, z1, y1 = cx - sx / 2, cx + sx / 2, cz - sz / 2, cz + sz / 2, by + sy
    g.add([(x1, by, z0), (x1, by, z1), (x1, y1, z1), (x1, y1, z0)], col, nrm=(1, 0, 0)); g.add([(x0, by, z1), (x0, by, z0), (x0, y1, z0), (x0, y1, z1)], col, nrm=(-1, 0, 0))
    g.add([(x1, by, z1), (x0, by, z1), (x0, y1, z1), (x1, y1, z1)], col, nrm=(0, 0, 1)); g.add([(x0, by, z0), (x1, by, z0), (x1, y1, z0), (x0, y1, z0)], col, nrm=(0, 0, -1))
    if top: g.add([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], col, nrm=(0, 1, 0))

def build_static():
    g = G(); TZ = Y0 - .3
    # terrain (hanya yang di atas air)
    N = 48
    for i in range(N):
        for j in range(N):
            xs = [-80 + 160 * i / N, -80 + 160 * (i + 1) / N]; zs = [-80 + 160 * j / N, -80 + 160 * (j + 1) / N]
            q = [(xs[0], Hh(xs[0], zs[0]), zs[0]), (xs[1], Hh(xs[1], zs[0]), zs[0]), (xs[1], Hh(xs[1], zs[1]), zs[1]), (xs[0], Hh(xs[0], zs[1]), zs[1])]
            if max(p[1] for p in q) <= .31: continue
            c = hexc(0xb9a37e) * (1 + rng.uniform(-.07, .07)); n = np.cross(np.subtract(q[1], q[0]), np.subtract(q[3], q[0]))
            if n[1] < 0: n = -n
            g.add(q, c, nrm=n / np.linalg.norm(n), base=True)
    # menara
    prof = [(3.8, 0), (3.35, 1.5), (3, 3), (2.95, 14), (3.1, 14.5), (3.95, 15.1), (4, 15.7), (3.35, 15.75), (3.3, 16.2), (3.3, 19.2), (3.7, 19.5), (3.75, 19.9)]
    stone = hexc(0xb59b78)
    lathe(g, prof, TZ, 36, 0, 0, lambda i, j: stone * (1 + .07 * (((i + j) % 2) * 2 - 1)))
    lathe(g, [(4.35, 19.9), (0.01, 26.9)], TZ, 36, 0, 0, lambda i, j: hexc(0x6f7c8c) * (1 + .05 * ((j % 2) * 2 - 1)))
    lathe(g, [(.6, 26.9), (.6, 28.3)], TZ, 12, 0, 0, lambda i, j: stone); lathe(g, [(.85, 28.3), (.01, 29.8)], TZ, 12, 0, 0, lambda i, j: hexc(0x6f7c8c))
    for (y, n, r, w, h, off) in ((17.7, 12, 3.33, .95, 1.6, 0), (8, 8, 2.97, .55, 1.2, 0), (11.5, 8, 2.97, .55, 1.2, .39), (5, 6, 3.2, .55, 1.1, 0)):
        for i in range(n):
            a = i / n * 2 * math.pi + off; tg = np.array([math.cos(a), 0, -math.sin(a)]); rd = np.array([math.sin(a), 0, math.cos(a)]); c0 = rd * (r + .04) + np.array([0, TZ + y, 0])
            loc = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h * .15), (0, h / 2), (-w / 2, h * .15)]
            g.add([c0 + tg * u + np.array([0, v, 0]) for u, v in loc], np.zeros(3, np.float32), nrm=rd, emi=0.)
    # kota
    walls = [0xe8d8b8, 0xd9c7a3, 0xc9b793, 0xe3cfc0, 0xbfae96, 0xd8d2c4]; roofs = [0xd9622b, 0xc9542a, 0xe07a3c]
    for x in [-62 + 4.2 * i for i in range(30)]:
        for z in [-13 + 4.2 * j for j in range(17)]:
            px, pz = x + (rng.random() - .5) * 1.5, z + (rng.random() - .5) * 1.5
            if rng.random() < .15 or math.hypot(px, pz) < 10: continue
            w, d, h = 2.4 + rng.random() * 1.2, 2.4 + rng.random() * 1.2, 2 + rng.random() * 4.5; by = Hh(px, pz) - .3
            wc = hexc(walls[rng.integers(6)]) * (1 + rng.uniform(-.05, .05)); box(g, px, by, pz, w, h, d, wc, top=False)
            ap = (px, by + h + 1.3, pz); e = [(px - w * .55, by + h, pz - d * .55), (px + w * .55, by + h, pz - d * .55), (px + w * .55, by + h, pz + d * .55), (px - w * .55, by + h, pz + d * .55)]
            rc = hexc(roofs[rng.integers(3)])
            for k in range(4):
                a, b = e[k], e[(k + 1) % 4]; n = np.cross(np.subtract(b, a), np.subtract(ap, a)); n /= np.linalg.norm(n)
                if n[1] < 0: n = -n
                g.add([a, b, ap], rc, nrm=n)
            # jendela 2x2 di tiap sisi
            for (ox, oz, nx, nz, ux, uz, fw) in ((w / 2, 0, 1, 0, 0, 1, d), (-w / 2, 0, -1, 0, 0, -1, d), (0, d / 2, 0, 1, -1, 0, w), (0, -d / 2, 0, -1, 1, 0, w)):
                for uu in (-.22, .22):
                    for vv in (.3, .7):
                        cxw, cyw, czw = px + ox + nx * .04 + ux * uu * fw, by + vv * h, pz + oz + nz * .04 + uz * uu * fw
                        ww, hw = .28 * fw, .26 * h
                        g.add([(cxw - ux * ww / 2, cyw - hw / 2, czw - uz * ww / 2), (cxw + ux * ww / 2, cyw - hw / 2, czw + uz * ww / 2), (cxw + ux * ww / 2, cyw + hw / 2, czw + uz * ww / 2), (cxw - ux * ww / 2, cyw + hw / 2, czw - uz * ww / 2)],
                              np.zeros(3, np.float32), nrm=(nx, 0, nz), emi=float(rng.uniform(0, .85)))
    # tepi seberang + masjid
    for x in [-100 + 3.5 * i for i in range(58)]:
        hh = 3 + rng.random() * 5; box(g, x, .3, -90 - rng.random() * 8, 3, hh, 3, hexc(0xc8c0b4) * (1 + rng.uniform(-.06, .06)))
    dome = [(6 * math.cos(p), 6 * math.sin(p)) for p in np.linspace(0, math.pi / 2, 7)]
    lathe(g, dome, 6, 20, -22, -92, lambda i, j: hexc(0x8f98a6)); lathe(g, [(6.5, 0), (6, 6)], 0, 20, -22, -92, lambda i, j: hexc(0xd6cdbd))
    for dx in (-9, 9):
        lathe(g, [(.7, 0), (.5, 22)], 0, 10, -22 + dx, -92, lambda i, j: hexc(0xe0d9cc)); lathe(g, [(.8, 22), (.01, 25)], 0, 10, -22 + dx, -92, lambda i, j: hexc(0x7d8794))
    return g.pack()
STATIC = build_static()
print('poligon statis:', len(STATIC[0]), flush=True)

# ================= palet waktu =================
K = [0, 300, 600, 760, 900]
SKY = [hexc(c) for c in (0xf3cdb0, 0xbcd9f2, 0xa6cdf2, 0xf2a06b, 0x1c2a4a)]; SUN = [hexc(c) for c in (0xffc99a, 0xfff0d8, 0xffffff, 0xff9a55, 0x6b7fc0)]
SI, SY, HI = [.9, 1.1, 1.25, .95, .3], [8, 28, 48, 7, 12], [.7, .85, .9, .6, .5]
def seg(f):
    i = 0
    while i < 3 and f >= K[i + 1]: i += 1
    return i, ease(clamp((f - K[i]) / (K[i + 1] - K[i])))
def kf(a, f): i, t = seg(f); return a[i] * (1 - t) + a[i + 1] * t if isinstance(a[0], np.ndarray) else lerp(a[i], a[i + 1], t)

def shot(f):
    i = 0
    while i < 5 and f >= S[i + 1]: i += 1
    t = clamp((f - S[i]) / (S[i + 1] - S[i])); t = t if i == 3 else ease(t)
    lv = lambda a, b: [lerp(x, y, t) for x, y in zip(a, b)]
    if i == 0: p, l, fov = lv([-34, 5, -52], [-10, 10, -28]), [0, Y0 + 11, 0], 45
    elif i == 1: a, r = lerp(1.2, 3, t), lerp(27, 23, t); p, l, fov = [math.sin(a) * r, lerp(18, 15, t), math.cos(a) * r], [0, Y0 + 13, 0], 40
    elif i == 2: p, l, fov = lv([3, Y0 + 2.5, 8], [5, Y0 + 27, 16]), lv([0, Y0 + 7, 0], [0, Y0 + 27, 0]), 55
    elif i == 3: p, l, fov = lv([-48, 20, 42], [48, 19, 24]), lv([-12, 9, 12], [12, Y0 + 12, 0]), 62
    elif i == 4: p, l, fov = lv([30, 3, -40], [-10, 4.5, -22]), lv([4, Y0 + 14, 0], [-4, Y0 + 16, 0]), 38
    else: p, l, fov = lv([0, 24, 24], [0, 52, 84]), lv([0, Y0 + 10, -6], [0, 5, -30]), 42
    p[1] = max(p[1], Hh(p[0], p[2]) + 2); return np.array(p, np.float32), np.array(l, np.float32), fov

def dynamic(f):
    g = G(); white = hexc(0xf2efe8)
    for k in range(5):
        bx = ((f * (.35 + k * .1) + k * 40) % 160) - 80; by = .5 + math.sin(f * .08 + k) * .08; cz = -22 - k * 9
        box(g, bx, by, cz, 4, .9, 1.5, white); box(g, bx + .3, by + .9, cz, 1.6, 1, 1.2, hexc(0xd9622b if k % 2 else 0x3a5f8a))
    for k in range(8):
        a = f * .012 * (1 if k % 2 else -1) + k; r = 14 + k * 2; cx, cy, cz = math.sin(a) * r, Y0 + 24 + math.sin(f * .03 + k) * 2, math.cos(a) * r
        w = math.sin(f * .55 + k) * .6; dirv = np.array([math.cos(a), 0, -math.sin(a)]) * (1 if k % 2 else -1)
        for sgn in (1, -1):
            tip = np.array([cx, cy, cz]) + dirv * sgn * 1.6 * math.cos(w) + np.array([0, 1.6 * math.sin(w), 0]); fw = np.array([math.sin(a), 0, math.cos(a)]) * .22
            g.add([np.array([cx, cy, cz]) - fw, np.array([cx, cy, cz]) + fw, tip + fw, tip - fw], np.ones(3, np.float32), nrm=(0, 1, 0), two=True)
    return g.pack()

# ================= render adegan =================
def scene(f):
    pos, look, fov = shot(f); d = look - pos; d /= np.linalg.norm(d); r = np.cross(d, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, d)
    fl = (H / 2) / math.tan(math.radians(fov) / 2); cx, cy = W / 2, H / 2
    skyc = kf(SKY, f); sunc = kf(SUN, f); si = kf(SI, f); hi = kf(HI, f); sy = kf(SY, f)
    img = np.zeros((H, W, 3), np.float32)
    # latar: langit + air
    hz = np.array([d[0], 0, d[2]]); hz = hz / (np.linalg.norm(hz) + 1e-9); yh = cy - fl * (hz @ u) / max(hz @ d, 1e-3); yh = clamp(yh, -2000, 3000)
    rows = np.arange(H, dtype=np.float32)[:, None]; fogc = skyc
    tsky = np.clip(rows / max(yh, 1), 0, 1); top = skyc * .78; sky = top * (1 - tsky) + fogc * tsky
    wat = (hexc(0x4a86b8) * .7 + skyc * .3) * (.35 + .5 * clamp(hi * .8)); tw = np.clip((rows - yh) / max(H - yh, 1), 0, 1) ** .6; water = fogc * (1 - tw) + wat * tw
    img[:] = np.where(rows < yh, sky, water)[:, None, :] if False else np.where((rows < yh)[:, :, None], sky[:, None, :], water[:, None, :])
    out = (img[:, :, ::-1] * 255).astype(np.uint8).copy()
    rr = np.random.default_rng(f // 2)
    for _ in range(140 if yh + 8 < H else 0):
        yy = rr.uniform(max(yh + 8, 0), H); xx = rr.uniform(0, W); ln = (yy - yh) * .12 + 3
        cv2.line(out, (int(xx), int(yy)), (int(xx + ln), int(yy)), tuple(int(255 * c) for c in (skyc[::-1] * .5 + .5)), 1, cv2.LINE_AA)
    # poligon
    dv = dynamic(f); SV, SC, SN, SP, SE, ST, SB = STATIC
    V = np.concatenate([SV, dv[0]]); C = np.concatenate([SC, dv[1]]); Nn = np.concatenate([SN, dv[2]]); Par = np.concatenate([SP, dv[3]]); E = np.concatenate([SE, dv[4]]); T = np.concatenate([ST, dv[5]]); Bs = np.concatenate([SB, dv[6]])
    rel = V - pos; xc, yc, zc = rel @ r, rel @ u, rel @ d; cen = V.mean(1); crel = cen - pos; dist = np.linalg.norm(crel, axis=1); zcen = zc.mean(1)
    sx = cx + fl * xc / np.maximum(zc, .05); sy_ = cy - fl * yc / np.maximum(zc, .05)
    vis = (zc.min(1) > .6) & ((np.einsum('ij,ij->i', Nn, crel) < 0) | T)
    vis &= ~((sx.max(1) < -40) | (sx.min(1) > W + 40) | (sy_.max(1) < -40) | (sy_.min(1) > H + 40))
    win = E >= 0; vis &= ~(win & (dist > 60))
    ln = f - 690; litf = ease(clamp(ln / 100))
    L = np.array([45, sy, 55], np.float32); L /= np.linalg.norm(L); ndl = np.clip(Nn @ L, 0, 1)
    hemi = skyc[None] * (.5 + .5 * Nn[:, 1:2]) + hexc(0x8a7a62)[None] * (.5 - .5 * Nn[:, 1:2])
    lit = .82 * hi * hemi + .5 * si * sunc[None] * ndl[:, None]; col = np.clip(C * lit, 0, 1)
    wc = np.clip((litf - E) * 5, 0, 1)[:, None]; dark = hexc(0x2b3a4d)[None] * (.5 + .5 * clamp(hi)); warm = hexc(0xffc062)[None]
    col = np.where(win[:, None], dark * (1 - wc) + warm * wc, col)
    ff = np.clip((dist - 70) / 120, 0, 1)[:, None]; col = col * (1 - ff) + skyc[None] * ff
    key = zcen.copy(); has = Par >= 0; key[has] = zcen[Par[has]] - .01
    pts = (np.stack([sx, sy_], -1) * 16).astype(np.int32); colb = (col[:, ::-1] * 255).astype(np.uint8).tolist()
    for grp in (np.where(vis & Bs)[0], np.where(vis & ~Bs)[0]):
        for i in grp[np.argsort(-key[grp])]:
            cv2.fillConvexPoly(out, pts[i], colb[i], cv2.LINE_AA, 4)
    return out

# ================= karakter, teks, transisi =================
FONT = next((p for p in glob.glob('/usr/share/fonts/truetype/google-fonts/Anton*.ttf') + glob.glob('/usr/share/fonts/truetype/google-fonts/*/anton/*.ttf') + ['/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if os.path.exists(p)), None)
spr = lambda l, k=150, m=.8, c=9: 0 if l < 0 else (lambda t, w0, z: 1 - math.exp(-z * w0 * t) * (math.cos(w0 * math.sqrt(1 - z * z) * t) + z * w0 / (w0 * math.sqrt(1 - z * z)) * math.sin(w0 * math.sqrt(1 - z * z) * t)))(l / 30, math.sqrt(k / m), c / (2 * math.sqrt(k * m)))
def make_sprite():
    c = cv2.imread(PROJ + '/public/man.png', cv2.IMREAD_UNCHANGED); BH = 700; bw = round(c.shape[1] * BH / c.shape[0]); c = cv2.resize(c, (bw, BH), interpolation=cv2.INTER_AREA)
    pad = 28; cp = cv2.copyMakeBorder(c, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)).astype(np.float32) / 255; ap = cp[..., 3]; rgb = cp[..., :3]
    dil = cv2.dilate(ap, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))); sh = cv2.GaussianBlur(np.roll(dil, 12, 0), (0, 0), 9) * .5
    A2 = dil + sh * (1 - dil); P2 = dil[..., None] * 1.0; A3 = ap + A2 * (1 - ap); P3 = rgb * ap[..., None] + P2 * (1 - ap[..., None])
    return np.dstack([P3, A3]).astype(np.float32), pad + bw / 2, pad + BH
SPR, SAX, SAY = make_sprite()
_tc = {}
def textlayer(text, size, fill, bg=None):
    key = (text, int(size), fill, bg)
    if key in _tc: return _tc[key]
    sw = max(2, int(size * .09)); font = ImageFont.truetype(FONT, int(size)) if FONT else ImageFont.load_default(int(size))
    bb = font.getbbox(text, stroke_width=0 if bg else sw); tw, th = bb[2] - bb[0], bb[3] - bb[1]; pad = int(size * .3) if bg else sw + 8
    im = Image.new('RGBA', (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    if bg: dr.rectangle([0, 0, im.width, im.height], fill=bg + (255,)); dr.text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill + (255,))
    else: dr.text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill + (255,), stroke_width=sw, stroke_fill=(11, 21, 48, 255))
    a = np.asarray(im).astype(np.float32) / 255; lay = np.dstack([a[..., :3][..., ::-1] * a[..., 3:4], a[..., 3]]).copy(); _tc[key] = (lay, pad, im.height / 2); return _tc[key]
def over(fr, lay, M, op=1.):
    wp = cv2.warpAffine(lay, M, (W, H), flags=cv2.INTER_LINEAR); a = wp[..., 3:4] * op; fr[:] = fr * (1 - a) + wp[..., :3] * 255 * op
def word(fr, f, t0, t1, x, y, size, text, color, left=False):
    if f < t0 or f > t1: return
    sp = spr(f - t0, 170, .7, 8); out = clamp((f - (t1 - 8)) / 8); sc = lerp(2.4, 1, sp) * (1 - out * .3); rot = lerp(-5, 0, sp)
    tx = (lerp(-400, 0, sp) - out * 500) if left else 0; lay, ax, ay = textlayer(text, size, color)
    M = cv2.getRotationMatrix2D((ax, ay), -rot, sc); M[:, 2] += (x + tx - ax, y + size * .57 - ay); over(fr, lay, M, 1 - out)
def character_and_text(fr, f):
    for m in HERO:
        if f < m['f0'] or f > m['f1']: continue
        l = f - m['f0']; sp = spr(l); out = 0 if m['id'] == 'outro' else clamp((f - (m['f1'] - 10)) / 10); h = min(m['h'] * H, 1.16 * W); tx = ty = rot = 0; sc = 1
        if m['enter'] == 'pop': sc = lerp(.35, 1, sp); ty = lerp(h * .25, 0, sp); rot = lerp(-10, 0, sp)
        if m['enter'] == 'rise': ty = lerp(h, 0, sp)
        if m['enter'] == 'fly':
            u = l / (m['f1'] - m['f0']); tx = lerp(W * .75, -W * .75, u); rot = lerp(-12, 0, u * 2) if u < .5 else lerp(0, 12, (u - .5) * 2); sc = lerp(.8, 1.15, u * 2) if u < .5 else lerp(1.15, .8, (u - .5) * 2)
        ty += math.sin(f / 6) * h * .008 + out * h * .4; rot += math.sin(f / 9) * 1.5; sc *= 1 - out * .25
        M = cv2.getRotationMatrix2D((SAX, SAY), -rot, h / 700 * sc); M[:, 2] += (m['x'] * W + tx - SAX, H + ty - SAY); over(fr, SPR, M, 1 - out)
    t0, t1 = HERO[0]['f0'], HERO[0]['f1']
    word(fr, f, t0, t1 - 4, W * .05, H * .14, H * .26, 'SIAP?', (255, 210, 63))
    for i, w in enumerate(['30 DETIK', 'KELILING', 'GALATA']): word(fr, f, t0 + 10 + i * 8, t1 - 4, W * .05, H * (.46 + i * .13), H * .1, w, (255, 255, 255), True)
    lt = clamp((f - 168) / 14) * (1 - clamp((f - 236) / 14))
    if lt > 0:
        lay, ax, ay = textlayer('MENARA GALATA · ISTANBUL', H * .05, (255, 255, 255), (217, 98, 43)); M = np.float32([[1, 0, -lay.shape[1] * (1 - lt) - 0], [0, 1, H * .88 - lay.shape[0]]]); over(fr, lay, M, 1)
    word(fr, f, 782, 896, W * .04, H * .3, H * .15, 'SAMPAI JUMPA!', (255, 210, 63))
def transitions(fr, f):
    def blend(color, op): fr[:] = fr * (1 - op) + np.array(color[::-1], np.float32) * op
    if f >= 21 and f < 27: blend((255, 255, 255), .6 * (1 - (f - 21) / 6))
    if f < 8: blend((0, 0, 0), 1 - f / 8)
    for T in TR:
        d = abs(f - T['f'])
        if d >= T['w']: continue
        u = ease(1 - d / T['w']); ty = T['type']
        if ty in ('black', 'white', 'dusk'): blend({'black': (0, 0, 0), 'white': (255, 255, 255), 'dusk': (11, 21, 48)}[ty], u)
        elif ty == 'wipe':
            if f < T['f']: x = int(W * (f - (T['f'] - T['w'])) / T['w']); fr[:, :x] = np.array((48, 21, 11), np.float32)
            else: x = int(W * (f - T['f']) / T['w']); fr[:, x:] = np.array((48, 21, 11), np.float32)
        else:
            R = int(math.hypot(W, H) / 2 * (d / T['w'])); m = np.zeros((H, W), np.uint8); cv2.circle(m, (W // 2, H // 2), R, 255, -1, cv2.LINE_AA); a = (m.astype(np.float32) / 255)[..., None]; fr[:] = fr * a
def render(f):
    fr = scene(f).astype(np.float32)
    character_and_text(fr, f)
    last = max([c['f'] for c in CUES if c['t'] == 'boom' and c['f'] <= f], default=None)
    pu = 1 if last is None else 1 + .07 * math.exp(-(f - last) / 6)
    if pu > 1.003: fr = cv2.warpAffine(fr, cv2.getRotationMatrix2D((W / 2, H / 2), 0, pu), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    transitions(fr, f); return np.clip(fr, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'sheet':
        fs = [int(x) for x in sys.argv[2].split(',')]; ims = [cv2.resize(render(f), (640, 360)) for f in fs]
        for im, f in zip(ims, fs): cv2.putText(im, 'f%d' % f, (8, 22), 0, .6, (255, 255, 255), 2)
        rows = [np.hstack(ims[i:i + 2]) for i in range(0, len(ims), 2)]; cv2.imwrite(sys.argv[3], np.vstack(rows)); print('ok')
    else:
        a, b, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'fast', '-crf', '17', '-pix_fmt', 'yuv420p', outp], stdin=subprocess.PIPE)
        import time; t0 = time.time()
        for f in range(a, b):
            p.stdin.write(render(f).tobytes())
            if (f - a) % 50 == 0: print(f, round(time.time() - t0, 1), 's', flush=True)
        p.stdin.close(); p.wait(); print('selesai', outp, round(time.time() - t0, 1), 's')

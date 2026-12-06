#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Sumber tunggal timeline -> cue sheet, SFX, master audio, naskah suara.
Pakai : python make_audio.py story.json --out <folder project>
Hasil : <out>/src/timeline.json  (dibaca Remotion, Blender, renderer preview)
        <out>/public/sfx/*.wav   (pustaka SFX sintesis)
        <out>/master_audio.wav   (mix 30 detik = acuan timing)
        <out>/naskah_suara.md    (sound script yang bisa dibaca manusia)
story.json: fps, duration, shots, trans[{f,type,w,a:[[sfx,offset,vol]]}], cues[{f,t,v}],
            hero[...], vo[{f,text,file?,v?}], duck, beats[{name,f0,f1,note}]
SFX bawaan: whoosh boom riser chime gull horn amb.  Nama lain -> taruh <out>/public/sfx/<nama>.wav
VO: taruh rekaman di <out>/public/<file> (mis. vo/01.wav). Tanpa file, baris VO hanya masuk naskah."""
import json, os, sys, argparse, math
import numpy as np
from math import gcd
from scipy import signal
from scipy.io import wavfile
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('story'); ap.add_argument('--out', default='.'); ap.add_argument('--seed', type=int, default=7); A = ap.parse_args()
STORY = json.load(open(A.story)); OUT = os.path.abspath(A.out); FPS = STORY.get('fps', 30); DUR = STORY['duration']; SR = 44100
for d in ('src', 'public/sfx'): os.makedirs(os.path.join(OUT, d), exist_ok=True)
rng=np.random.default_rng(A.seed)
N=lambda d:rng.uniform(-1,1,int(SR*d)); T_=lambda d:np.arange(int(SR*d))/SR
env=lambda t,pts:np.interp(t,*zip(*pts))
def norm(y,pk=.9): return y/np.max(np.abs(y))*pk
def sweep(x,fc,q=1.2,blk=256):
    out=np.zeros_like(x);zi=np.zeros(4)
    for i in range(0,len(x),blk):
        c=fc[i];b,a=signal.butter(2,[max(30,c*.6),min(c*1.5,SR*.45)],btype='band',fs=SR);y,zi=signal.lfilter(b,a,x[i:i+blk],zi=zi);out[i:i+blk]=y
    return out
def lp(x,f): return signal.sosfilt(signal.butter(2,f,btype='low',fs=SR,output='sos'),x)
def whoosh():
    d=1.4;t=T_(d);h=d*.5;fc=np.where(t<h,250*(3500/250)**(t/h),3500*(400/3500)**((t-h)/h))
    return norm(sweep(N(d),fc)*env(t,[(0,0),(h,1),(d,0)]))
def boom():
    d=1.8;t=T_(d);f=110*(32/110)**(np.minimum(t,.6*d)/(.6*d));y=np.sin(2*np.pi*np.cumsum(f)/SR)*env(t,[(0,0),(.01,1),(d,0)])
    n=lp(N(d),500)*env(t,[(0,.8),(.35,0),(d,0)]);return norm(y+n)
def riser():
    d=1.5;t=T_(d);return norm(sweep(N(d),200*25**(t/d),q=2)*env(t,[(0,0),(.95*d,1),(d,0)]))
def chime():
    d=3.2;t=T_(d);y=sum(a*np.exp(-t*k)*np.sin(2*np.pi*f*t) for f,a,k in [(523,1,1.8),(1319,.5,2.5),(2217,.3,3.5),(3100,.15,4.5)]);return norm(y*np.minimum(1,t/.005))
def gull():
    d=1.3;t=T_(d);y=np.zeros_like(t)
    for s in (0,.6):
        tl=t-s;m=(tl>=0)&(tl<.5);f=np.interp(tl,[0,.12,.5],[1500,2100,1300])+60*np.sin(2*np.pi*30*tl)
        y+=np.where(m,np.sin(2*np.pi*np.cumsum(f)/SR)*env(tl,[(0,0),(.05,.5),(.5,0)]),0)
    return norm(y)
def horn():
    d=2.2;t=T_(d);y=sum(signal.sawtooth(2*np.pi*f*t) for f in (98,147));return norm(lp(y,600)*env(t,[(0,0),(.15,.6),(1.6,.6),(d,0)]))
def amb():
    d=30;t=T_(d);y=lp(N(d),450)*(.45+.2*np.sin(2*np.pi*.12*t))
    y=y/np.max(np.abs(y))*.5
    for f,a in [(110,.05),(164.8,.035),(220,.03)]: y=y+a*np.sin(2*np.pi*f*t)*env(t,[(0,0),(d*.3,1),(d*.8,1),(d,0)])
    return norm(y,.6)
FX=dict(whoosh=whoosh,boom=boom,riser=riser,chime=chime,gull=gull,horn=horn,amb=amb)

bufs = {k: fn() for k, fn in FX.items()}
i16 = lambda y: (np.clip(y, -1, 1) * 32767).astype(np.int16)
for k, y in bufs.items(): wavfile.write(os.path.join(OUT, 'public', 'sfx', k + '.wav'), SR, i16(y))
def load_wav(path):
    sr, y = wavfile.read(path)
    y = y / 32768.0 if y.dtype == np.int16 else y / 2147483648.0 if y.dtype == np.int32 else (y.astype(np.float32) - 128) / 128 if y.dtype == np.uint8 else y
    y = y.astype(np.float32)
    if y.ndim > 1: y = y.mean(1)
    if sr != SR: g = gcd(sr, SR); y = signal.resample_poly(y, SR // g, sr // g).astype(np.float32)
    return y

cues = [dict(f=c['f'], t=c['t'], v=c.get('v', .6)) for c in STORY.get('cues', [])]
for T in STORY.get('trans', []):
    for t, o, v in T['a']: cues.append(dict(f=T['f'] + o, t=t, v=v))
vo, vo_audio = [], []
for v in STORY.get('vo', []):
    item = dict(f=v['f'], text=v.get('text', ''), v=v.get('v', 1.0)); fp = v.get('file')
    if fp and os.path.exists(os.path.join(OUT, 'public', fp)):
        y = load_wav(os.path.join(OUT, 'public', fp)); item['file'] = fp; item['f1'] = v['f'] + math.ceil(len(y) / SR * FPS); vo_audio.append((item, y))
        cues.append(dict(f=item['f'], t='vo', file=fp, v=item['v']))
    elif fp: print('PERINGATAN: file VO belum ada, dilewati (teks tetap masuk naskah):', fp)
    vo.append(item)
for c in cues:
    if c['f'] < 0: sys.exit(f"ERROR: cue '{c['t']}' di frame {c['f']} negatif. Geser SFX/transisinya (frame >= 0).")
    if c['t'] not in FX and c['t'] != 'vo':
        p = os.path.join(OUT, 'public', 'sfx', c['t'] + '.wav')
        if not os.path.exists(p): sys.exit(f"ERROR: SFX '{c['t']}' tidak dikenal dan {p} tidak ada.")
        bufs[c['t']] = load_wav(p)
cues.sort(key=lambda c: (c['f'], c['t']))
N_ = int(DUR / FPS * SR); M = np.zeros(N_); Vv = np.zeros(N_)
for c in cues:
    if c['t'] == 'vo': continue
    s = int(c['f'] / FPS * SR); y = bufs[c['t']] * c['v']; e = min(N_, s + len(y))
    if e > s: M[s:e] += y[:e - s]
duck = STORY.get('duck', .5); env = np.ones(N_)
for item, y in vo_audio:
    s = int(item['f'] / FPS * SR); e = min(N_, s + len(y))
    if e > s: Vv[s:e] += y[:e - s] * item['v']
    env[max(0, s - int(.1 * SR)):min(N_, e + int(.3 * SR))] = duck
k = int(.12 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
master = M * env + Vv; pk = float(np.max(np.abs(master)) or 1)
if pk > .89: master *= .89 / pk
wavfile.write(os.path.join(OUT, 'master_audio.wav'), SR, i16(master))
json.dump(dict(title=STORY.get('title', ''), fps=FPS, duration=DUR, shots=STORY.get('shots', [0, DUR]),
               trans=[dict(f=T['f'], type=T['type'], w=T['w']) for T in STORY.get('trans', [])], cues=cues, vo=vo, duck=duck, hero=STORY.get('hero', [])),
          open(os.path.join(OUT, 'src', 'timeline.json'), 'w'), indent=1, ensure_ascii=False)
ts = lambda f: f'{int(f / FPS // 60)}:{f / FPS % 60:04.1f}'
L = [f"# Naskah suara: {STORY.get('title', '')}", '', f'{FPS} fps, {DUR} frame = {DUR / FPS:.1f} detik. Dibuat otomatis oleh make_audio.py; edit story.json, bukan file ini.', '']
if STORY.get('beats'):
    L += ['## Alur (beat)', '', '| Waktu | Frame | Beat | Catatan |', '|---|---|---|---|'] + [f"| {ts(b['f0'])}-{ts(b['f1'])} | {b['f0']}-{b['f1']} | {b['name']} | {b.get('note', '')} |" for b in STORY['beats']] + ['']
if vo: L += ['## Narasi / voice-over', '', '| Waktu | Frame | Teks | File |', '|---|---|---|---|'] + [f"| {ts(v['f'])} | {v['f']} | {v['text']} | {v.get('file', '(belum direkam)')} |" for v in vo] + ['']
L += ['## Cue SFX', '', '| Waktu | Frame | Suara | Volume |', '|---|---|---|---|'] + [f"| {ts(c['f'])} | {c['f']} | {c['t']} | {c['v']} |" for c in cues if c['t'] != 'vo']
open(os.path.join(OUT, 'naskah_suara.md'), 'w').write('\n'.join(L) + '\n')
print(f'OK: {len(cues)} cue, {len(vo)} baris VO, peak master {min(pk, .89):.3f}, durasi {N_ / SR:.1f}s -> {OUT}')

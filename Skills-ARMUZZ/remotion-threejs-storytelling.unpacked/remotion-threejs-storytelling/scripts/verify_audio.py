#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Uji master audio: durasi, clipping, dan apakah tiap cue benar-benar ada suara di frame-nya.
Pakai: python verify_audio.py <folder project>   (exit 1 jika ada masalah)"""
import json, os, sys, numpy as np
from scipy.io import wavfile
P = sys.argv[1] if len(sys.argv) > 1 else '.'
tl = json.load(open(os.path.join(P, 'src', 'timeline.json'))); sr, y = wavfile.read(os.path.join(P, 'master_audio.wav')); y = y / 32768.0
FPS = tl['fps']; bad = 0
print(f'durasi {len(y) / sr:.2f}s (target {tl["duration"] / FPS:.2f}s) | puncak {np.max(np.abs(y)):.3f} | sampel clipping {int((np.abs(y) >= .999).sum())}')
if abs(len(y) / sr - tl['duration'] / FPS) > .05: print('  ! durasi tidak cocok'); bad += 1
if (np.abs(y) >= .999).sum(): print('  ! ada clipping'); bad += 1
for c in tl['cues']:
    s = int(c['f'] / FPS * sr); seg = y[s:s + int(.5 * sr)]; r = float(np.sqrt((seg ** 2).mean())) if len(seg) else 0
    flag = '' if r > .003 else '  <-- SENYAP'; bad += bool(flag); print(f"  f={c['f']:>4} {c['f'] / FPS:6.2f}s {c['t']:<7} rms0.5s={r:.3f}{flag}")
print('MASALAH:', bad); sys.exit(1 if bad else 0)

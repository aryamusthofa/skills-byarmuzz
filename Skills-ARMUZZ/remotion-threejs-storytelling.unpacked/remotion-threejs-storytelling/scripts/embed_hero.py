#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Sisipkan PNG karakter (data URI) ke halaman browser template. Pakai: python embed_hero.py halaman.html karakter.png [--height 1100]"""
import sys, re, base64, cv2
html, png = sys.argv[1], sys.argv[2]; h = int(sys.argv[sys.argv.index('--height') + 1]) if '--height' in sys.argv else 1100
c = cv2.imread(png, cv2.IMREAD_UNCHANGED); w = round(c.shape[1] * h / c.shape[0]); c = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA)
b64 = base64.b64encode(cv2.imencode('.png', c, [cv2.IMWRITE_PNG_COMPRESSION, 9])[1]).decode(); s = open(html).read()
s, n = re.subn(r'const HERO_SRC="[^"]*";const HERO_RATIO=[0-9.]+;', f'const HERO_SRC="data:image/png;base64,{b64}";const HERO_RATIO={w / h:.4f};', s, count=1)
if not n: sys.exit('ERROR: baris HERO_SRC/HERO_RATIO tidak ditemukan')
open(html, 'w').write(s); print(f'OK: {w}x{h}, {len(b64) / 1e6:.2f} MB base64 (batas halaman 16 MB)')

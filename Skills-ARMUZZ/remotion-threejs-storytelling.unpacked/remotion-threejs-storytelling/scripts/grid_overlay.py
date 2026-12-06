#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Lihat foto dengan grid koordinat piksel asli, untuk menentukan poligon siluet / kotak pembersih.
Pakai: python grid_overlay.py foto.jpg out.jpg [--box x0 x1 y0 y1] [--step 100] [--width 1200]"""
import sys, cv2, numpy as np
im = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED)
if im.ndim == 3 and im.shape[2] == 4: a = im[..., 3:4] / 255.0; bg = np.zeros_like(im[..., :3]); bg[:] = (200, 0, 200); im = (im[..., :3] * a + bg * (1 - a)).astype(np.uint8)
g = lambda k, d: type('', (), {})() if False else (int(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d)
x0, x1, y0, y1 = (map(int, sys.argv[sys.argv.index('--box') + 1:sys.argv.index('--box') + 5]) if '--box' in sys.argv else (0, im.shape[1], 0, im.shape[0]))
step = g('--step', 100); width = g('--width', 1200); crop = im[y0:y1, x0:x1].copy(); s = width / crop.shape[1]; crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
for gx in range((x0 // step + 1) * step, x1, step): X = int((gx - x0) * s); cv2.line(crop, (X, 0), (X, crop.shape[0]), (255, 255, 255), 1); cv2.putText(crop, str(gx), (X + 3, 14), 0, .5, (0, 255, 255), 1)
for gy in range((y0 // step + 1) * step, y1, step): Y = int((gy - y0) * s); cv2.line(crop, (0, Y), (crop.shape[1], Y), (255, 255, 255), 1); cv2.putText(crop, str(gy), (3, Y - 3), 0, .5, (0, 255, 255), 1)
cv2.imwrite(sys.argv[2], crop); print('OK ->', sys.argv[2], crop.shape[:2])

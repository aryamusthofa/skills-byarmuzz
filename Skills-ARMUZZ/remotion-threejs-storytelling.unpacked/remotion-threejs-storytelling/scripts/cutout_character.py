#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Potong sosok orang dari foto jadi PNG transparan (tanpa model AI, murni GrabCut + petunjuk manual).
Pakai: python cutout_character.py foto.jpg --poly siluet.json --out karakter.png [--rules aturan.json] [--preview prev.jpg]
siluet.json : [[x,y],...] poligon kasar sosok yang DIPOTONG, koordinat piksel asli (gunakan grid_overlay.py).
aturan.json : [{"box":[x0,x1,y0,y1],"mode":"clear"},                       hapus semua di kotak
               {"box":[...],"mode":"keep_hue","hue":[70,105],"smin":70},    hapus yang BUKAN warna ini (mis. pertahankan jas)
               {"box":[...],"mode":"remove_hue","hue":[15,40],"smin":110}]  hapus warna ini (mis. sisa bantal kuning)
Hue skala OpenCV 0-180. Hasil terbaik: poligon rapat + 2-3 putaran cek visual. Kalau ada akses internet, rembg/remove.bg lebih rapi."""
import cv2, numpy as np, json, sys, argparse
ap = argparse.ArgumentParser(); ap.add_argument('img'); ap.add_argument('--poly', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--rules'); ap.add_argument('--preview'); ap.add_argument('--scale', type=float, default=.5); a = ap.parse_args()
im = cv2.imread(a.img); H, W = im.shape[:2]; sc = a.scale; sm = cv2.resize(im, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
E = lambda m, r: cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r))); D = lambda m, r: cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
def biggest(m):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m); return np.where(lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA]), 255, 0).astype(np.uint8)
def grab(mask_in, iters):
    bgd = np.zeros((1, 65)); fgd = np.zeros((1, 65)); cv2.grabCut(sm, mask_in, None, bgd, fgd, iters, cv2.GC_INIT_WITH_MASK)
    return biggest(np.where((mask_in == cv2.GC_FGD) | (mask_in == cv2.GC_PR_FGD), 255, 0).astype(np.uint8))
roi = np.zeros((h, w), np.uint8); cv2.fillPoly(roi, [(np.array(json.load(open(a.poly)), np.float32) * sc).astype(np.int32)], 255)
mk = np.full((h, w), cv2.GC_BGD, np.uint8); mk[D(roi, 61) > 0] = cv2.GC_PR_BGD; mk[roi > 0] = cv2.GC_PR_FGD; mk[E(roi, 41) > 0] = cv2.GC_FGD
m1 = grab(mk, 8)
mk = np.full((h, w), cv2.GC_BGD, np.uint8); mk[D(m1, 13) > 0] = cv2.GC_PR_BGD; mk[m1 > 0] = cv2.GC_PR_FGD; mk[E(m1, 45) > 0] = cv2.GC_FGD
m2 = grab(mk, 10); m2 = biggest(cv2.morphologyEx(m2, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))))
full = cv2.resize(m2, (W, H), interpolation=cv2.INTER_LINEAR); full = cv2.GaussianBlur(full, (0, 0), 2.0)
al = np.clip((full.astype(np.float32) - 128) * 2.4 + 128, 0, 255).astype(np.uint8); al = cv2.erode(al, np.ones((3, 3), np.uint8))
hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
if a.rules:
    for r in json.load(open(a.rules)):
        x0, x1, y0, y1 = r['box']; box = np.zeros((H, W), bool); box[y0:y1, x0:x1] = True; hh, ss = hsv[..., 0], hsv[..., 1]
        if r['mode'] == 'clear': al[box] = 0
        elif r['mode'] == 'keep_hue': al[box & ~((hh >= r['hue'][0]) & (hh <= r['hue'][1]) & (ss > r.get('smin', 60)))] = 0
        elif r['mode'] == 'remove_hue': al[box & ((hh >= r['hue'][0]) & (hh <= r['hue'][1]) & (ss > r.get('smin', 60)))] = 0
m = biggest(cv2.morphologyEx((al > 128).astype(np.uint8) * 255, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))))
m = cv2.GaussianBlur(D(m, 3), (0, 0), 1.1); al = np.minimum(m, al)
out = np.dstack([im, al]); ys, xs = np.where(al > 10); out = out[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; cv2.imwrite(a.out, out)
if a.preview:
    bg = np.zeros_like(out[..., :3]); bg[:] = (60, 60, 60); k = out[..., 3:4] / 255.0; cv2.imwrite(a.preview, cv2.resize((out[..., :3] * k + bg * (1 - k)).astype(np.uint8), None, fx=.5, fy=.5))
print('OK ->', a.out, out.shape, f'rasio w/h={out.shape[1] / out.shape[0]:.4f}')

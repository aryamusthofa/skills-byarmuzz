#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Ubah halaman three.js browser (template ini) jadi src/scene.ts untuk Remotion.
Pakai: python port_scene.py halaman.html project/src/scene.ts
Syarat halaman: pertahankan penanda komentar & baris berikut (ada di assets/browser-template):
  '// ================= SCENE', "const ov=document.getElementById('ov')", 'function renderFrame(f){',
  '// ================= KARAKTER' atau '// ================= PEMUTAR'; serta baris canvas/renderer/PR/camera apa adanya."""
import re, sys
src = open(sys.argv[1]).read()
def idx(m, start=0):
    i = src.find(m, start)
    if i < 0: sys.exit(f'ERROR: penanda tidak ditemukan: {m!r}')
    return i
a = idx('// ================= SCENE'); b = idx("const ov=document.getElementById('ov')"); sc = src[a:b]
rs = idx('function renderFrame(f){'); re_ = min(i for i in (src.find('// ================= KARAKTER'), src.find('// ================= PEMUTAR')) if i > rs); rf = src[rs:re_]
def must(s, old, new):
    if old not in s: sys.exit(f'ERROR: baris yang diharapkan tidak ada: {old[:60]!r}')
    return s.replace(old, new, 1)
sc = must(sc, "const canvas=document.getElementById('c');\n", '')
sc = must(sc, "antialias:true,powerPreference:'high-performance'", 'antialias:true,preserveDrawingBuffer:true')
sc = must(sc, 'let PR=Math.min(devicePixelRatio||1,2);const CAP=PR;', 'renderer.setPixelRatio(1);renderer.setSize(w,h,false);')
sc = must(sc, 'new THREE.PerspectiveCamera(45,1,.5,400)', 'new THREE.PerspectiveCamera(45,w/h,.5,400)')
rf = re.sub(r'(heroFrame\(f\);)?overlay\(f\);renderer\.render\(scene,cam\);', 'renderer.render(scene,cam);', rf)
rf = re.sub(r'\n hud\.textContent=.*?;\n', '\n', rf)
head = """// @ts-nocheck
// Dihasilkan oleh port_scene.py dari halaman browser. Pakai three@0.128.0 agar identik dengan preview.
import * as THREE from 'three';
import tl from './timeline.json';
const FPS=tl.fps,DUR=tl.duration,S=tl.shots;
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),ease=t=>t*t*(3-2*t),lerp=(a,b,t)=>a+(b-a)*t,lv=(a,b,t)=>a.map((v,i)=>lerp(v,b[i],t));
export function createScene(canvas,w,h){
"""
open(sys.argv[2], 'w').write(head + sc + rf + 'return {renderFrame,dispose(){renderer.dispose();}};\n}\n'); print('OK ->', sys.argv[2])

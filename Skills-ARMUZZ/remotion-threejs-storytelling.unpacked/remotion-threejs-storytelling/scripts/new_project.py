#!/usr/bin/env python3
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
"""Buat folder proyek baru dari template + jalankan make_audio.py.
Pakai: python new_project.py <folder baru> [--story story.json]   (default: assets/example/story.galata.json)"""
import os, sys, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); SK = os.path.dirname(HERE)
dst = sys.argv[1]; story = sys.argv[sys.argv.index('--story') + 1] if '--story' in sys.argv else os.path.join(SK, 'assets', 'example', 'story.galata.json')
if os.path.exists(dst) and os.listdir(dst): sys.exit('ERROR: folder tujuan tidak kosong')
shutil.copytree(os.path.join(SK, 'assets', 'remotion-template'), dst, dirs_exist_ok=True)
shutil.copy(story, os.path.join(dst, 'story.json')); shutil.copytree(os.path.join(SK, 'scripts'), os.path.join(dst, 'scripts'), dirs_exist_ok=True)
os.makedirs(os.path.join(dst, 'blender'), exist_ok=True); shutil.copy(os.path.join(HERE, 'blender_scene.py'), os.path.join(dst, 'blender', 'galata_blender.py'))
subprocess.check_call([sys.executable, os.path.join(dst, 'scripts', 'make_audio.py'), os.path.join(dst, 'story.json'), '--out', dst])
print('Proyek siap:', dst, '| lanjut: edit story.json/config.ts, ganti public/man.png, npm install, npm run dev')

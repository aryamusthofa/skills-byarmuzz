#!/usr/bin/env bash
# Author: Arya Musthofa Roja (ARMUZZ), Indonesia
# Cek apa yang BISA dijalankan di lingkungan ini sebelum menjanjikan hasil ke user.
for c in node npm ffmpeg chromium chromium-browser google-chrome blender python3; do printf "%-18s" "$c"; command -v $c || echo "- (tidak ada)"; done
python3 - <<'PY'
import importlib
for m in ['numpy','scipy','cv2','PIL','bpy']:
    try: importlib.import_module(m); print(f'py:{m:<14}OK')
    except Exception: print(f'py:{m:<14}- (tidak ada)')
PY
printf "npm registry      "; (timeout 5 npm view remotion version 2>/dev/null | tail -1) || true; echo
echo "Aturan: tanpa Chromium+npm => JANGAN klaim render Remotion. Pakai scripts/preview_renderer.py untuk MP4 preview (ffmpeg + numpy + cv2 cukup)."

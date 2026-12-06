# Proyek Remotion + Three.js (template)
1. `python scripts/make_audio.py story.json --out .` (dari skill) -> src/timeline.json, public/sfx, master_audio.wav, naskah_suara.md
2. Ganti public/man.png (cutout karakter) dan teks di src/config.ts. Rekaman narasi taruh di public/vo/*.wav.
3. Node.js LTS -> `npm install` -> `npm run dev` (preview) | `npm run render:draft` | `npm run render` | `npm run render:soft` (tanpa GPU)
Error "version mismatch": `npx remotion upgrade`. Hasil: out/main.mp4 (atau nama yang lu tentukan).

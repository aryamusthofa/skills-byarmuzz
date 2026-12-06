# Blender
`scripts/blender_scene.py` (salin ke `<project>/blender/`) membangun scene dari `../src/timeline.json` dan `../public/sfx/*.wav`: menara/kota/air, langit Nishita + matahari berwaktu, kamera (keyframe tiap frame dari shot()), overlay transisi 1 plane, strip suara VSE, ekspor H.264+AAC.
- GUI: Scripting > Open > Run Script > File > Save As `galata.blend`.
- CLI: `blender -b -P blender/galata_blender.py -- --save` | `-- --render --quality draft --engine eevee`.
- EEVEE = detik/frame; Cycles (`--engine cycles --quality final`) bisa berjam-jam di laptop.
- Karakter foto tidak ikut (ada di Remotion). Layout kota beda tipis (RNG Python vs mulberry).
- Nama enum engine berubah antar versi; skrip memilih otomatis. Di Blender 5.x `action.fcurves` hilang; skrip punya fallback.
- Skrip lolos dry-run dengan bpy tiruan, belum pernah dijalankan di Blender asli. Minta user menempel error bila ada.
Untuk cerita baru: ganti pembangun geometri, `shot()`, palet; jangan ubah pembacaan timeline.json.

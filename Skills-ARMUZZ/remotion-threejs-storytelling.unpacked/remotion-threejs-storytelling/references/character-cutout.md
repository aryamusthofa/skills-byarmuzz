# Karakter dari foto (cutout)

## Etika & privasi
Pakai hanya foto yang user unggah sendiri / punya izin. Jangan menebak atau menyebut identitas dari wajah; label teks hanya dari apa yang user berikan.
Jangan menaruh foto orang di dalam skill/template yang dibagikan (template memakai siluet placeholder).

## Alur (maks 3 putaran)
1. Lihat foto bergrid: `python scripts/grid_overlay.py foto.jpg grid.jpg --step 100`. Tentukan poligon kasar siluet target (dan buang orang lain di luar poligon).
2. `siluet.json` = `[[x,y],...]` (piksel asli). Jalankan:
   `python scripts/cutout_character.py foto.jpg --poly siluet.json --out public/man.png --preview prev.jpg`
3. Lihat `prev.jpg` (latar abu gelap). Catat sisa latar (bercak gelap di sela lengan, bantal, tepi panggung).
4. Zoom area bermasalah dengan `grid_overlay.py --box x0 x1 y0 y1 --step 50 --width 1000` pada PNG hasil, lalu tulis `aturan.json` (clear / keep_hue / remove_hue). Ulangi dengan `--rules aturan.json`.
5. Perhatikan rasio w/h yang dicetak, masukkan ke `HERO_ASPECT` di `src/config.ts` dan `HERO_RATIO` di halaman browser (`embed_hero.py` mengisinya otomatis).
Jangan pernah menyapu per-baris/kolom tanpa batas: pernah menghapus buku dan tangan; batasi aturan pada kotak sempit di luar objek.

## Tampilan
Outline putih 4-8 px + bayangan jatuh (sticker look) menyamarkan serpihan kecil. Masuk dengan spring (pop: skala 0.35->1 + rotasi -10°->0; rise: naik dari bawah; fly: melintas dengan rotasi ±12°). Ayun halus `sin(f/6)` pada y dan `sin(f/9)` pada rotasi agar terlihat hidup.
Potret tinggi di layar landscape: tempel di bawah frame, tinggi 55-95% layar; di layar portrait batasi lebar <= 62% layar.

## Batas jujur
GrabCut bukan model AI; rambut halus/tepi mirip latar bisa kasar. Jika ada internet, `rembg`/remove.bg lebih rapi; terima PNG user dan timpa `public/man.png`.

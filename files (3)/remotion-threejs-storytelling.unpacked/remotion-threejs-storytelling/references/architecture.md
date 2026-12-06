# Arsitektur: satu timeline, banyak konsumen

## Aliran data
```
story.json (ditulis manusia: shot, transisi, cue, narasi, momen karakter)
   └─ scripts/make_audio.py ──► src/timeline.json   ◄── dibaca: scene.ts, Overlay, Hero, Captions, Main (Remotion)
                              ├─ public/sfx/*.wav        dibaca: Blender (blender_scene.py), preview_renderer.py, halaman browser
                              ├─ master_audio.wav        acuan timing + dimuxing ke MP4 preview
                              └─ naskah_suara.md         sound script untuk manusia/talent
```
Kenapa satu sumber: visual, transisi, dan suara yang masing-masing menyimpan angka frame-nya sendiri pasti melenceng
begitu ada revisi. Kalau semuanya membaca `timeline.json`, mengubah satu frame di `story.json` menggeser gambar dan suara bersamaan.

## timeline.json
| Kunci | Isi |
|---|---|
| fps, duration | 30 fps; durasi dalam frame (900 = 30 dtk) |
| shots | batas frame antar shot: `[0,150,300,...,900]` (shot i = shots[i]..shots[i+1]) |
| trans | `{f, type: black/white/dusk/wipe/iris, w}`: f = frame potong (puncak), w = setengah lebar |
| cues | `{f, t, v, file?}`: t = nama SFX; `t:'vo'` memakai `file` |
| vo | `{f, f1?, text, file?, v}`; f1 dihitung dari durasi rekaman; text jadi caption |
| hero | momen karakter `{id, f0, f1, x, h, enter: pop/rise/fly}` |
| duck | faktor volume SFX saat narasi (0.5) |

## Aturan determinisme (wajib, karena Remotion me-render frame satu per satu)
- Semua posisi/kamera/cahaya = fungsi murni dari `frame`. Dilarang `Date.now()`, `performance.now()`, `requestAnimationFrame`, `useFrame` (R3F) untuk animasi.
- Acak harus ber-seed (mulberry32 di template). `Math.random()` membuat tiap frame berbeda saat render ulang.
- Pakai `<Img>` (bukan `<img>`) dan `staticFile()` supaya Remotion menunggu aset termuat; aset async lain bungkus `delayRender()/continueRender()`.
- Transisi, teks, karakter = lapisan DOM/`AbsoluteFill` di atas canvas, dihitung dari frame yang sama.
- Zoom-punch: skala seluruh lapisan dengan `1 + 0.07*exp(-(frame - frameBoom)/6)`, frameBoom diambil dari cue `boom`.

## Versi three.js
Kunci `three@0.128.0`. Alasannya: scene dibuat dulu di browser (CDN r128) dan harus tampil identik di Remotion.
Versi lebih baru mengubah API (`outputEncoding` -> `outputColorSpace`, intensitas cahaya fisik r155+), jadi tampilan bergeser.
Halaman published hanya boleh memuat script dari cdnjs/jsdelivr dengan versi pin eksak (UMD build), bukan unpkg/esm.sh.

## Memindah scene browser -> Remotion
1. Tulis scene di `assets/browser-template/scene.template.html`; jaga penanda komentar & baris yang diminta `port_scene.py`.
2. `python scripts/port_scene.py halaman.html <project>/src/scene.ts` menghasilkan `createScene(canvas,w,h)` -> `{renderFrame(f), dispose()}`.
3. `Main.tsx` memanggil `renderFrame(frame)` di `useLayoutEffect`. `scene.ts` memakai `// @ts-nocheck` (kode port, bukan kode yang diketik ketat).
4. Pakai `preserveDrawingBuffer:true` (sudah diatur port) agar frame tidak kosong saat ditangkap.

## Render Remotion
- `npm run render:draft` (skala 0.5) dulu, baru `npm run render`.
- WebGL: `--gl=angle` (default di config). Tanpa GPU/error WebGL: `--gl=swangle --concurrency=1`.
- "Version mismatch" antar paket remotion: `npx remotion upgrade`.
- Komponen `<Audio>`: di Remotion 4 dari paket `remotion`; versi baru memindahkannya ke `@remotion/media`. Cocokkan dengan docs versi yang terpasang.

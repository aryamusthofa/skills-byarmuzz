---
name: remotion-threejs-storytelling
description: Pipeline produksi video animasi berbasis kode, kombinasi Remotion (React) + Three.js (scene 3D prosedural) + Python (sintesis SFX, mix audio, cutout karakter dari foto, renderer preview, skrip Blender), lengkap dengan sound script / voice-over, hook, transisi bersuara, dan karakter utama. Pakai skill ini setiap kali user ingin membuat video storytelling dari kode, minta "code to video", render MP4 dari Remotion/Three.js, scene 3D yang disinkronkan dengan suara/SFX, memasukkan foto sebagai karakter, naskah suara/narasi untuk video animasi, atau file Blender dari scene yang sama. Pakai juga saat user bertanya kenapa suara hilang/melenceng saat memindahkan Three.js ke Remotion, atau butuh preview MP4 di lingkungan tanpa browser.
---

# Remotion + Three.js + Python untuk storytelling

Author: Arya Musthofa Roja (ARMUZZ), Indonesia | Copyright (c) 2026 ARMUZZ

Skill ini mengemas satu pola yang sudah terbukti: **satu timeline (`story.json`) -> visual, transisi, karakter, dan suara sama-sama membacanya**.
Visual dikerjakan dulu di halaman browser Three.js (cepat dilihat bersama user), lalu dipindah ke Remotion untuk render MP4 asli.
Python mengerjakan sisanya: suara, cutout foto, preview MP4 tanpa browser, dan skrip Blender.

Kalau user belum punya konsep/cerita, jalankan dulu skill `motion-director-5-fase` (diskusi 5 fase). Skill ini dipakai di Fase 5, atau langsung bila user sudah punya rancangan.

## Langkah kerja

1. **Cek lingkungan** (sebelum menjanjikan apa pun): `bash scripts/env_check.sh`. Hasilnya menentukan jalur render (lihat `references/environment-limits.md`).
2. **Tulis `story.json`** dari rancangan cerita: shot, transisi (+ SFX tiap transisi), cue tambahan, momen karakter, baris narasi, beats.
   Mulai dari `assets/example/story.galata.json`. Skema dan rumus penempatan SFX: `references/audio-and-sfx.md`, kerangka cerita: `references/storytelling.md`.
3. **Buat proyek**: `python scripts/new_project.py <folder> --story story.json`. Ini menyalin template Remotion, menjalankan `make_audio.py`,
   dan menghasilkan `src/timeline.json`, `public/sfx/*.wav`, `master_audio.wav`, `naskah_suara.md`.
4. **Scene 3D di browser dulu**: salin `assets/browser-template/scene.template.html`, ubah geometri/kamera/palet, publish sebagai halaman agar user bisa menonton dan memberi revisi.
   Tulis scene sebagai fungsi murni dari `frame` (aturan di `references/architecture.md`). Jangan ubah penanda komentar yang dibutuhkan `port_scene.py`.
5. **Karakter dari foto (opsional)**: `references/character-cutout.md` (grid_overlay -> cutout_character -> cek visual, maks 3 putaran). Hanya foto milik/izin user; jangan menyebut identitas.
6. **Pindah ke Remotion**: `python scripts/port_scene.py halaman.html <proyek>/src/scene.ts`; ganti `public/man.png`, teks di `src/config.ts`, rekaman narasi di `public/vo/`.
7. **Render**
   - Ada Node + Chromium: `npm install`, `npm run render:draft`, lalu `npm run render`.
   - Tidak ada: `PROJ=<proyek> python scripts/preview_renderer.py seg 0 450 s0.mp4` (dan 450 900), `ffmpeg concat`, mux `master_audio.wav`. Label sebagai preview.
   - Blender (opsional): `references/blender.md`.
8. **Verifikasi sebelum melapor**: `python scripts/verify_audio.py <proyek>`, `node scripts/check_ts.mjs <proyek>/src`,
   contact sheet 6-12 frame dari preview_renderer (lihat dengan `view`), `ffprobe` hasil akhir (durasi, fps, jumlah frame, codec audio).
9. **Serahkan**: zip proyek (tanpa `node_modules`), MP4/preview, `naskah_suara.md`, dan potongan karakter bila ada. Sertakan cara menjalankan di Windows/warnet (`RUN_ME.bat`).

## Aturan emas (alasannya penting)

- **Satu sumber waktu.** Jangan menaruh angka frame di komponen. Revisi timing = edit `story.json` lalu jalankan ulang `make_audio.py`; semua ikut bergeser.
- **Scene = fungsi dari frame.** Remotion me-render frame satu per satu; `Date.now`, `Math.random` tanpa seed, `requestAnimationFrame`, `useFrame` membuat hasil kacau.
- **Suara dipindah sebagai jadwal, bukan sebagai kode.** Web Audio tidak tertangkap Remotion; sintesis jadi `.wav`, lalu `<Sequence><Audio/></Sequence>` per cue.
- **Sinkron berarti puncaknya di frame potong.** whoosh offset -21 frame, riser -45, boom 0 (tabel di `audio-and-sfx.md`).
- **Kunci `three@0.128.0`** supaya browser dan Remotion tampil identik.
- **Hook di 3 detik pertama**: suara + gambar berubah di frame yang sama (pop-in + teks slam + boom + flash + zoom-punch).
- **Jujur soal bukti.** Bedakan "sudah diuji" (audio, sintaks, frame contoh, ffprobe) dari "belum ditonton/didengar" dan jangan menyebut preview Python sebagai render Remotion.
- **Tanya dulu bila konsep belum jelas**; revisi kecil lewat `story.json`/`config.ts`, bukan menulis ulang file.

## Struktur proyek yang dihasilkan
```
<proyek>/
  story.json            sumber tunggal (edit ini)
  src/timeline.json     dihasilkan make_audio.py
  src/{Main,Hero,Overlay,Captions,Root,index,config}.tsx|ts, scene.ts
  public/{man.png, sfx/, vo/}
  master_audio.wav, naskah_suara.md, blender/galata_blender.py, scripts/
```

## Jebakan yang sering terjadi
| Gejala | Penyebab | Solusi |
|---|---|---|
| Suara hilang setelah pindah ke Remotion | suara dibuat dengan Web Audio | sintesis ke wav + cue sheet |
| Suara terlambat/terlalu awal dari gambar | offset puncak tidak dihitung | `offset = -round(puncak_detik*fps)` |
| Frame kosong/hitam saat render | `preserveDrawingBuffer` tidak aktif / WebGL gagal | pakai port_scene.py; `--gl=swangle` |
| Kamera tembus bangunan | jalur tidak dicek tinggi | clamp `y >= H(x,z)+2` dan uji 900 frame |
| Cutout menghapus bagian tubuh | aturan pembersih terlalu lebar | aturan hanya pada kotak sempit di luar objek |
| `npm install` protes versi | paket remotion tidak sama | `npx remotion upgrade` |
| Render shell mati di tengah | batas ~300 dtk | render per segmen lalu concat |

## Peta file
- `scripts/`: make_audio.py, verify_audio.py, check_ts.mjs, port_scene.py, embed_hero.py, grid_overlay.py, cutout_character.py, preview_renderer.py, blender_scene.py, env_check.sh, new_project.py
- `assets/`: `remotion-template/` (proyek siap pakai), `browser-template/scene.template.html`, `example/story.galata.json`
- `references/`: architecture, audio-and-sfx, storytelling, character-cutout, environment-limits, blender (baca sesuai kebutuhan)

# Apa yang bisa dibuktikan di mana

Jalankan `bash scripts/env_check.sh` DULU. Banyak sandbox: ada node/ffmpeg/numpy/cv2, tetapi tanpa Chromium, Blender, dan npm.

| Hasil | Butuh | Di sandbox tanpa itu |
|---|---|---|
| MP4 Remotion asli | Node + npm install + Chromium (WebGL) | Tidak bisa. Berikan proyek siap jalan + `RUN_ME.bat` |
| `.blend` / render Blender | Blender | Tidak bisa. Berikan skrip pembangun (lolos dry-run dengan bpy tiruan) |
| Preview MP4 | ffmpeg + numpy + cv2 | `preview_renderer.py` (flat-shaded, ~60 dtk / 900 frame, bagi per segmen < 300 dtk) |
| Halaman interaktif Three.js | artifact/HTML | Bisa dipublish; layar dilihat user, bukan Claude |
| Audio | numpy + scipy | Bisa penuh, dan terverifikasi dengan verify_audio.py |
| Sintaks TS | node (+ typescript) | `check_ts.mjs` |

## Kalimat jujur (pakai bahasa user)
- Sudah dibuktikan: "durasi 30,00 dtk, 900 frame, 19 cue punya suara di frame-nya, TSX lolos cek sintaks".
- Belum dibuktikan: "belum ada yang menonton/mendengar hasilnya; tata letak teks dan rasa timing baru bisa dinilai saat diputar."
- Bukan klaim: jangan menyebut preview Python sebagai "render Remotion" atau "render Three.js". Sebut: "preview dengan renderer sederhana, tampilan lebih polos."

## Render panjang
Satu panggilan shell dibatasi ~300 dtk dan proses background mati begitu panggilan selesai. Bagi render jadi segmen (mis. 0-450, 450-900), satukan dengan ffmpeg concat, mux audio di akhir.

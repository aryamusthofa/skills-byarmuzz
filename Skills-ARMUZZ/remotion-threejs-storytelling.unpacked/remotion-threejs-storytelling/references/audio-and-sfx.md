# Audio, SFX, dan narasi (sound script)

## Prinsip
Suara tidak "dipindah"; **jadwalnya yang dipindah**. Susunan suara hidup sebagai cue sheet (frame, nama, volume) di `story.json`.
Browser memainkannya lewat Web Audio, Remotion lewat `<Sequence from={f}><Audio/></Sequence>`, preview Python lewat mixdown `master_audio.wav`.
Web Audio real-time TIDAK ikut tertangkap saat render Remotion, jadi sintesis harus jadi file `.wav` (make_audio.py melakukannya).

## SFX bawaan (sintesis numpy, 44.1 kHz)
| Nama | Durasi | Puncak | Penempatan |
|---|---|---|---|
| whoosh | 1.4 s | 0.7 s (21 frame) | offset **-21** dari frame potong, supaya puncaknya jatuh tepat di potongan |
| riser | 1.5 s | akhir (45 frame) | offset **-45**, berakhir tepat di benturan/transisi |
| boom | 1.8 s | awal | offset 0, di frame yang sama dengan pop-in/teks slam; juga memicu zoom-punch |
| chime | 3.2 s | awal | momen "lampu menyala", penutup |
| gull | 1.3 s | 0.1 s | atmosfer, bukan sinkron ketat |
| horn | 2.2 s | 0.15 s | klakson kapal, aksen lokasi |
| amb | 30 s | n/a | bed ambience, volume 0.5-0.6, mulai frame 0 |
Rumus offset untuk SFX baru: `offset_frame = -round(waktu_puncak_detik * fps)`.
SFX kustom: taruh `public/sfx/<nama>.wav` lalu pakai `<nama>` di cue; make_audio.py ikut mencampurnya.

## Narasi (voice-over)
- `story.json > vo: [{f, text, file}]`. File rekaman di `public/<file>` (mis. `vo/01.wav`); tanpa file, baris tetap masuk `naskah_suara.md` dan jadi caption 3 detik.
- Lingkungan tanpa internet/TTS: **jangan mengarang rekaman**. Berikan naskah + frame yang harus diisi, minta user merekam atau memberi TTS sendiri.
- Panjang baris: sekitar 2,5-3 kata/detik. `frame_dibutuhkan ≈ kata / 2.7 * fps`. Jadwalkan baris berikutnya setelah `f1` baris sebelumnya.
- Ducking otomatis: saat narasi bunyi, SFX/ambience turun ke `duck` (0.5) dengan ramp halus (master dan `Main.tsx` memakai aturan yang sama).

## Verifikasi (wajib sebelum bilang "sinkron")
`python scripts/verify_audio.py <project>` memeriksa: durasi = durasi video, tanpa clipping, dan tiap cue punya energi RMS dalam 0,5 dtk sejak frame-nya.
Itu membuktikan "ada suara di frame itu", BUKAN bahwa terdengar bagus. Selalu katakan bagian mana yang belum didengar manusia.

## Kesalahan umum
- Frame negatif (`f + offset < 0`): make_audio.py berhenti dengan pesan; geser awal shot atau mulai SFX di frame 0.
- Dua loop ambience menumpuk -> clipping; satu `amb` saja.
- Sample rate rekaman beda: otomatis di-resample ke 44.1 kHz.
- `<Audio>` per cue dengan `volume` sebagai fungsi (frame lokal) -> tambahkan `c.f` bila memakai ducking global.

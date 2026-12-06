# Storytelling untuk video kode (30-60 detik)

## Kerangka retensi
| Segmen | Waktu | Tugas | Alat |
|---|---|---|---|
| Hook | 0-3 s | Pattern interrupt: suara + visual berubah di frame yang sama | pop-in karakter, teks slam 1-3 kata, boom, flash putih 4-6 frame, zoom-punch |
| Janji | 3-6 s | Jawab "kenapa tetap nonton" | baris kedua teks (3 kata), kamera mulai bergerak |
| Isi | tiap 3-5 s | Perubahan baru (shot, sudut, warna, cameo) agar tidak datar | transisi bertipe berbeda + SFX khas |
| Puncak | ~60-70% | Momen paling indah/spesifik | kamera crane/fly-by + whoosh, perubahan palet |
| Penutup | 3-5 s | Rasa selesai + ajakan | pull-back, lampu menyala, chime, teks CTA |
Aturan: jangan ulangi tipe transisi berturut-turut; satu ide per shot; teks <= 3 kata per baris; karakter muncul di momen yang diberi suara.

## Bahasa kamera -> rasa
Dolly-in = ajakan masuk; orbit = pamer objek; crane naik = kekaguman/puncak; fly-by cepat = energi; rendah di atas air = tenang/lanskap; pull-back tinggi = penutup/ringkasan.
Arc cahaya: subuh (harapan) -> pagi (jernih) -> siang (energi) -> senja (hangat, emosional) -> malam (lampu menyala, kesan selesai).

## Beat sheet (isi di story.json > beats, lalu make_audio.py menulis naskah_suara.md)
| Beat | Frame | Visual/kamera | Teks layar | Narasi | SFX | Karakter |
|---|---|---|---|---|---|---|
Contoh nyata: `assets/example/story.galata.json` (6 shot, 6 transisi, 5 momen karakter, 2 baris narasi).

## Menulis narasi
Satu kalimat = satu gambar. Kata konkret > sifat abstrak. Hindari klaim fakta yang tidak diverifikasi (tanggal, angka) kecuali user memberi sumbernya.
Baris hook dibacakan sambil boom (mulai +3 frame setelah boom agar tidak menutupi benturan).

## Sound script (naskah suara) = deliverable
`naskah_suara.md` memuat alur beat, narasi + waktunya, dan seluruh cue SFX. Serahkan ke user/talent sebagai panduan rekaman.

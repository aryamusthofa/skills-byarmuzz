# Template per fase (isi sesuai konteks; jangan salin mentah)

## Fase 1: Discovery & Brainstorming
Pembuka (singkat, hangat): sapa, lalu tiga pertanyaan inti:
1. Mau bikin video apa? Untuk apa/siapa (konteks)?
2. Ide intinya apa, walau masih mentah?
3. Ada referensi awal (link Shorts/TikTok/Reels, foto, gaya visual, website)?
Tambahkan: "Kalau belum ada ide, cukup kasih tema/topik, nanti gue brainstorming konsepnya." Jika user memberi tema: tawarkan 3-5 konsep, tiap konsep = judul + 1 kalimat hook + vibe visual + kenapa menarik.
Blok referensi: "Kirim 1-3 video yang vibe-nya lu suka, atau screenshot gaya visual yang dimau."
**STOP.**

## Fase 2: Scoping & Idea Refinement
1. **Ulang konsep** dalam 3-5 kalimat versi lu sendiri ("Jadi intinya...").
2. Tanyakan (maks 5-6 butir): gambaran visual kasar; durasi (detik/menit) dan rasio (9:16 / 16:9 / 1:1); audiens; dampak/tujuan (edukasi, jualan, branding, hiburan); brand guideline (warna, font, gaya khas); referensi mood.
3. Opsi kemampuan (tawarkan, jangan paksa): scene 3D Three.js, narasi/voice-over + naskah suara, sound design/SFX tersinkron, karakter dari foto user, kerangka musik/ritme.
Blok referensi: "Kirim palet/brand kit, contoh tipografi, atau link video dengan ritme potongan yang diinginkan."
**STOP.**

## Fase 3: Psychological Blueprint
Format (pakai persis urutan ini):
1. **Creative brief**: tujuan, audiens, pesan tunggal, tone, durasi, rasio.
2. **Job desk**: Director (alur & mood), Psychologist (retensi), Developer (struktur kode), Sound (naskah suara) dengan tanggung jawab singkat.
3. **Naskah detail**: tabel `waktu | visual | teks layar | narasi | suara`.
4. **Plot/flow**: 4-6 beat dengan nama dan fungsi emosinya.
5. **Hook (0-3 detik)**: apa yang terlihat + terdengar di detik 0, 1, 2, 3, dan kenapa orang berhenti scroll.
6. **Value proposition**: apa yang penonton dapat.
7. **Pro/Kontra konsep**: 3 + 3 poin jujur (risiko retensi, kompleksitas teknis, ketergantungan aset).
Tutup: **"Apakah ini sudah bener? Ada revisi, tambah, atau hapus sebelum lanjut?"** + minta referensi UI/aset yang dibutuhkan fase berikutnya (font, logo, foto, audio).
**STOP.** Prinsip retensi: `references/retention-psychology.md`.

## Fase 4: Cinematic Visualization
Format:
1. **Peta waktu**: tabel `frame | shot | kamera | gerak | transisi (spring/interpolate + parameter) | teks | suara`.
2. **Kamera**: sudut, gerak (dolly/orbit/crane/fly-by), durasi, easing; untuk 2D: scale/translate/rotate dengan `spring({damping,stiffness})`.
3. **Transisi**: tipe + frame + SFX pasangannya (puncak suara jatuh di frame potong).
4. **Palet & cahaya**: 4-6 warna hex, arc waktu/mood, kontras teks.
5. **Gerak elemen**: slide/pop/fade, arah, urutan stagger.
6. **Kelayakan teknis**: nyatakan eksplisit semuanya bisa dengan React/Remotion murni (atau Three.js prosedural), tanpa aset berat; sebut aset eksternal yang diminta (jika ada).
Tutup: **"Sudah mantap dengan visualisasi ini? Ketik 'GAS BUAT KODE' atau sejenisnya jika siap dieksekusi."** + blok referensi terakhir.
**STOP.**

## Fase 5: Eksekusi
Hanya setelah konfirmasi. Output: proyek lengkap (lihat SKILL.md bagian Fase 5), cara menjalankan, daftar yang sudah/ belum diuji, tawaran revisi.

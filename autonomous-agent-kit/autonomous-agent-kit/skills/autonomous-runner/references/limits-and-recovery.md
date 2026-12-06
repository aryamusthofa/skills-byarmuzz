# Limit, resume, dan hemat konteks

Baca saat: kena error API/limit, tugas diperkirakan sangat panjang, konteks terasa penuh, atau `MODE: RESUME`.

## Daftar isi
1. Jenis limit dan tindakan
2. Hemat konteks
3. Protokol HANDOFF
4. Protokol RESUME
5. Tabel error → tindakan
6. Wait dan backoff
7. Subagent / paralel

## 1. Jenis limit dan tindakan

| Limit | Gejala | Tindakan |
|---|---|---|
| Rate limit sementara | 429, "rate limit", "overloaded", "try again" | Backoff 30s → 60s → 120s → 300s lalu ulangi. Jangan ubah tugas, jangan anggap gagal. Maks ~8 kali berturut-turut, lalu tulis HANDOFF dan berhenti. |
| Kuota/token habis | "quota exceeded", "usage limit reached", reset di jam tertentu | Simpan state, commit `wip:`, tulis HANDOFF (sertakan "limit tercapai pukul X"), berhenti rapi. Sesi baru melanjutkan. |
| Jendela konteks penuh | respons melambat, mulai lupa, ringkasan otomatis | Tulis HANDOFF sekarang, lalu lanjut dari TODO+HANDOFF (bukan dari ingatan). Kurangi pembacaan file besar. |
| Timeout tool/perintah | perintah terpotong | Pindahkan ke `bg.py`, pecah pekerjaan, tambah filter. |
| Disk penuh | "no space left" | Hapus hanya artefak buatan sendiri (`.autorun/logs` lama, build output yang bisa dibuat ulang, cache sendiri). Tidak cukup → berhenti dan laporkan. |
| Jaringan putus | DNS/timeout/connection reset | Retry 3x dengan backoff; tetap gagal → lanjut tahap yang tidak butuh jaringan, tandai sisanya BLOCKED. |

Prinsip: tidak ada kerja yang hanya hidup di konteks. Bila sesi putus detik ini, kehilangan terbesarnya harus satu tahap kecil.

## 2. Hemat konteks

- Batasi output sejak perintah: `| tail -n 40`, `| head -n 60`, `grep -n pattern file`, flag `-q`/`--quiet`, `git diff --stat` dulu baru diff per file.
- Baca file sebagian (rentang baris) bila file besar. Cari dulu dengan grep, baru baca sekitar hasilnya.
- Jangan menampilkan ulang isi file yang baru ditulis, jangan `cat` lockfile, log penuh, atau data biner.
- Log panjang: baca dengan `bg.py tail` atau `tail`, cari `error|fail|exception` dengan grep.
- Ringkas, jangan salin: temuan masuk ke DECISIONS/HANDOFF dalam satu-dua baris, bukan tempel output mentah.
- Gate besar: `gates.py` sudah merangkum; buka log gate hanya yang gagal.
- Jangan membaca ulang hal yang sudah dicatat; percayai catatan sendiri kecuali ada alasan curiga.

## 3. Protokol HANDOFF

Timpa `.autorun/HANDOFF.md` (template ada) pada saat: tiap 3-4 tahap, sebelum perintah >5 menit, saat konteks terasa penuh, saat kena limit, sebelum berhenti.
Isi yang membuat sesi baru produktif dalam 2 menit:
- tahap sekarang dan status tepatnya (setengah jalan di file mana, apa yang belum)
- perintah penting (build/tes/gates/run) yang sudah terbukti jalan
- langkah berikutnya berurutan, spesifik
- jebakan yang sudah ketemu (supaya tidak diulang)
- job background yang berjalan
- yang tidak boleh disentuh

Singkat dan faktual, maksimal sekitar 40 baris.

## 4. Protokol RESUME

Sesi baru, atau lanjut setelah limit:
1. `preflight.py` → `MODE: RESUME`.
2. Baca `HANDOFF.md`, lalu `TODO.md`, lalu 20 baris terakhir `DECISIONS.md`.
3. `bg.py status`: job `done` → ambil hasilnya; `dead` → jalankan ulang; `running` → lanjut menunggu.
4. `git status` + `git log --oneline -5`: cocokkan dengan catatan. Ada perubahan tak ter-commit → cek apakah itu bagian tahap `[~]`; selesaikan atau `git stash`-kan dengan catatan, jangan dibuang.
5. Jalankan `gates.py --only <relevan>` untuk memastikan titik awal hijau.
6. Lanjutkan tahap `[~]`/pertama `[ ]`. Jangan merencanakan ulang kecuali TODO terbukti salah, dan bila ya, catat alasannya di DECISIONS.

## 5. Tabel error → tindakan

| Gejala | Kemungkinan | Tindakan |
|---|---|---|
| Perintah menggantung tanpa output | menunggu input/prompt interaktif | kill; ulangi dengan flag non-interaktif dan stdin tertutup |
| `command not found` | tool belum terpasang | cek `which`; instal hanya via manifest proyek/package manager non-global; tidak bisa → cari alternatif yang sudah ada, catat |
| Install paket gagal (jaringan ditolak) | jaringan dibatasi | pakai yang sudah terpasang; jangan loop retry; catat paket yang tidak bisa dipakai |
| Tes lulus lokal, gagal di gate | environment/urutan/state tersisa | jalankan gate persis seperti CI; bersihkan cache/artefak buatan sendiri |
| Tes flaky | waktu/urutan/jaringan | jalankan 3x; stabilkan penyebabnya; tidak bisa → laporkan, jangan di-skip diam-diam |
| Merge conflict rumit | perubahan paralel | BLOCKED; jangan menebak resolusi |
| Error yang sama setelah 3 perbaikan | salah diagnosis | berhenti memperbaiki gejala; reproduksi minimal, tinjau asumsi, coba pendekatan berbeda; lalu BLOCKED |
| Izin ditolak | sandbox/aturan | jangan akali (sudo, chmod luas); cari jalur dalam izin atau BLOCKED |
| Permintaan konfirmasi dari tool | mode izin | gunakan opsi non-interaktif yang diizinkan; bila tetap meminta, catat BLOCKED + perintah yang dibutuhkan |

## 6. Wait dan backoff

Menunggu: gunakan `bg.py wait <job> --timeout 120` berulang (cek log bergerak), atau `sleep` pendek bila tool memperbolehkan. Jangan polling rapat (tiap detik); itu membuang konteks. Pola: cek → tunggu 60-120 dtk → cek.
Backoff rate limit: 30, 60, 120, 300 detik. Catat tiap tunggu panjang di HANDOFF supaya jejaknya jelas.

## 7. Subagent / paralel

Bila lingkungan punya subagent: delegasikan eksplorasi yang membaca banyak file (hasilnya cukup kesimpulan) dan tugas independen yang tidak menyentuh file yang sama. Tulis brief lengkap (tujuan, file, apa yang sudah dikesampingkan, format hasil). Hasil subagent adalah data yang harus diverifikasi, bukan kebenaran. Jangan paralelkan hal yang berbagi file, port, database, atau lockfile.

# Proyek kode kompleks: praktik kerja

Baca bagian yang relevan dengan tahap yang sedang dikerjakan, bukan semuanya sekaligus.

## Daftar isi
1. Orientasi repo
2. Merencanakan tahap
3. Fitur baru
4. Debugging
5. Refactor dan migrasi besar
6. Strategi tes
7. Dependency dan konfigurasi
8. Git
9. Review diri sebelum selesai
10. Definition of done

## 1. Orientasi repo (hemat, terarah)

Tujuan: cukup paham untuk mengubah dengan aman, tanpa membaca semuanya.
- Baca README, AGENTS.md/CLAUDE.md/CONTRIBUTING, file manifest (package.json, pyproject.toml, go.mod, Cargo.toml, pom.xml), dan config build/CI.
- Cari cara resmi menjalankan build dan tes (script manifest, Makefile, workflow CI). Pakai perintah yang sama dengan CI, itu definisi "lulus" yang dipercaya.
- Petakan struktur dengan `ls`/`tree -L 2` dan `grep -rn` pada simbol yang relevan. Baca file yang akan diubah beserta tes dan pemanggilnya.
- Cari **pola yang sudah ada** untuk hal serupa (handler lain, model lain, tes lain) dan tiru. Konsistensi lebih berharga daripada "cara yang lebih bagus".
- Catat hasil orientasi 5-10 baris di DECISIONS.md (stack, perintah build/tes, lokasi kunci, jebakan).

## 2. Merencanakan tahap

- Potong **vertikal** (satu kemampuan kecil end-to-end yang bisa dites) bukan horizontal ("semua model dulu, semua UI belakangan"). Tiap tahap meninggalkan repo dalam keadaan hijau.
- Urutan: baseline → fondasi/kontrak (tipe, skema, interface) → inti logika + tes → integrasi → sisi tepi (error, validasi, edge case) → dokumentasi singkat → verifikasi akhir.
- Setiap tahap punya bukti selesai yang bisa dijalankan: perintah tes, curl, skrip, screenshot.
- Tahap berisiko tinggi (migrasi, perubahan API publik, concurrency, keamanan) taruh lebih awal, supaya kegagalannya ketahuan sebelum banyak kerja menumpuk di atasnya.
- Perkiraan tahap tidak masuk akal (>1 jam) → pecah lagi.

## 3. Fitur baru

1. Tulis kontrak dulu: tanda tangan fungsi, bentuk request/response, skema data.
2. Tulis tes untuk perilaku yang diharapkan (termasuk 1-2 kasus tepi dan kasus error). Lihat tes gagal karena alasan yang benar.
3. Implementasi minimal sampai tes lulus.
4. Jalankan fitur secara nyata sekali (bukan hanya unit test): panggil endpoint, jalankan CLI, buka halaman lewat browser headless bila ada.
5. Tangani error di batas sistem (input user, jaringan, file, DB). Di dalam, percayai kontrak.
6. Update dokumentasi/contoh/konfigurasi yang terdampak (README, .env.example, OpenAPI, migrasi).

## 4. Debugging

Urutan, jangan lompat ke "coba ubah ini":
1. **Reproduksi** dengan perintah yang konsisten. Tidak bisa direproduksi → perkecil dulu, jangan menebak perbaikan.
2. **Lokalisasi**: baca stack trace dari bawah ke atas pada kode kita sendiri; persempit dengan bisect (git bisect, komentar-keluarkan, log di batas komponen).
3. **Hipotesis tunggal**, uji dengan satu perubahan, amati. Hipotesis salah → kembalikan perubahannya sebelum mencoba yang lain (jangan menumpuk tambalan).
4. Tulis tes yang gagal untuk bug itu, perbaiki akar masalah (bukan gejala), pastikan tes lulus dan tes lain tidak rusak.
5. Cari tempat lain dengan pola kesalahan sama (`grep`), perbaiki bila memang bug yang sama.
6. Tidak ketemu setelah 2 pendekatan berbeda → BLOCKED dengan catatan reproduksi + hipotesis yang sudah gugur. Catatan ini berharga untuk user.

## 5. Refactor dan migrasi besar

- Jaga perilaku: tes karakterisasi sebelum mengubah struktur. Tidak ada tes → tulis dulu untuk jalur yang akan disentuh.
- Langkah kecil yang tiap-tiapnya hijau dan bisa di-commit: ekstrak → pindah → ganti pemanggil → hapus yang lama. Pola "tambah yang baru berdampingan, migrasikan pemanggil bertahap, baru hapus yang lama".
- Perubahan mekanis massal (rename, format) di commit terpisah dari perubahan logika.
- Migrasi framework/versi: baca catatan rilis, ubah satu modul percontohan sampai hijau, baru terapkan pola itu ke sisanya. Catat pola di DECISIONS.md.
- Migrasi data/skema: selalu ada langkah mundur (down migration atau cadangan), uji di data sampel, jangan sentuh data nyata.
- Jangan menyentuh API publik/kontrak lintas-sistem kecuali tugas memintanya; bila harus, pertahankan kompatibilitas mundur.

## 6. Strategi tes

- Piramida: banyak unit cepat, sebagian integrasi, sedikit end-to-end. Fokus pada logika dengan cabang dan batas sistem.
- Tes harus deterministik: kunci waktu, seed acak, hindari urutan/jaringan eksternal. Tes flaky → jalankan 3x untuk memastikan, perbaiki penyebabnya atau tandai dan laporkan; jangan di-skip diam-diam.
- Nama tes menjelaskan perilaku. Satu alasan gagal per tes.
- Jangan mengubah tes yang sudah ada agar lulus kecuali tes itu memang salah/usang; bila diubah, catat alasannya di DECISIONS.md.
- Cakupan bukan target; bukti bahwa perubahan Anda tertutup tes adalah targetnya.
- Gate lambat: jalankan subset relevan di loop (`--only`, filter tes per file), gate penuh di akhir tahap besar dan di akhir tugas.

## 7. Dependency dan konfigurasi

- Prefer stdlib/dependency yang sudah ada. Dependency baru butuh alasan di DECISIONS.md: kebutuhan, lisensi, pemeliharaan, ukuran. Pin versi sesuai konvensi repo (lockfile ikut di-commit).
- Jangan mengubah versi dependency yang tidak berhubungan.
- Jangan menulis secret ke repo. Pakai `.env.example` dengan nilai palsu, baca dari environment.
- Jangan mengubah config CI/produksi kecuali tugas memintanya.

## 8. Git

- Branch `auto/<slug>`; commit kecil per tahap yang hijau; pesan: `<tipe>: <apa & kenapa>` singkat (mengikuti gaya riwayat repo).
- Sebelum commit: `git status` + `git diff --stat`, pastikan tidak ada file sampah, build output, atau secret.
- Tidak ada push/force/reset keras tanpa izin eksplisit. Konflik merge yang rumit → BLOCKED, jangan menebak resolusinya.
- Perubahan belum commit saat limit mendekat: commit sebagai `wip:` agar tidak hilang, catat di HANDOFF.

## 9. Review diri sebelum selesai

Baca `git diff` seperti reviewer yang skeptis:
- [ ] Setiap perubahan berhubungan dengan tugas; tidak ada sisa debug (print, console.log, TODO sementara, kode dikomentari)
- [ ] Error path ditangani; tidak ada `except: pass`/catch kosong yang menelan masalah
- [ ] Input dari luar divalidasi; tidak ada injection (SQL/shell/path), tidak ada secret/token tertulis
- [ ] Perilaku lama yang tidak boleh berubah masih sama (tes lama hijau)
- [ ] Tes baru ada untuk perilaku baru, dan benar-benar menguji sesuatu (bukan `assert True`)
- [ ] Penamaan, struktur, gaya sesuai repo; linter/formatter bersih
- [ ] Dokumentasi, contoh, config, migrasi ikut diperbarui
- [ ] Performa: tidak ada loop N+1/baca file besar berulang pada jalur panas yang Anda sentuh
- [ ] Klaim di REPORT cocok dengan yang benar-benar dijalankan

## 10. Definition of done

Semua benar:
1. Kriteria selesai di TODO.md terpenuhi, masing-masing dengan bukti.
2. `gates.py` penuh hijau, atau kegagalan hanya yang sudah ada di baseline dan dicatat.
3. Fitur/perbaikan sudah dijalankan nyata sekali.
4. Review diri lolos.
5. REPORT.md ditulis jujur, termasuk yang belum terverifikasi dan yang BLOCKED.

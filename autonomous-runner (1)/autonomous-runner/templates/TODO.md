# TODO - <nama tugas>

> Sumber kebenaran progres. Jangan tandai [x] manual: pakai `autorun.py done` (script yang memverifikasi).
> Format tahap (SATU baris): `- [ ] S1 | judul tahap | verify: perintah yang exit 0 bila benar`
> verify = bukti objektif yang dijalankan otomatis (mis. `pytest tests/test_x.py -q`, `npm test -- orders`, `curl -fsS localhost:3000/health`).
> Status: `[ ]` belum | `[~]` dikerjakan | `[x]` selesai terverifikasi | `[!]` BLOCKED (alasan ikut tercatat)
> Cek rencana: `python .autorun/autorun.py plan-check`

## Tujuan
<1-3 kalimat: hasil akhir yang diinginkan>

## Kriteria selesai
- [ ] <terukur, mis. semua gate hijau: lint, typecheck, test, build>
- [ ] <terukur, mis. POST /api/orders mengembalikan 201 dan tersimpan di DB lokal; ada tes>

## Batasan
- <folder/file terlarang, dependency yang tidak boleh ditambah, API publik yang tidak boleh berubah>

## Tahap
> 15-60 menit per tahap, vertikal (tiap tahap meninggalkan repo hijau), yang berisiko taruh di awal.
> Tahap "baseline" dan "verifikasi akhir/REPORT" TIDAK perlu ditulis: ditangani `baseline` dan `finish`.
- [ ] S1 | <tahap kecil pertama> | verify: <perintah>
- [ ] S2 | <tahap kedua> | verify: <perintah>

## Catatan resume
<diisi otomatis lewat HANDOFF.md; tidak perlu diisi di sini>

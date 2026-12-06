---
description: Jalankan mode otonom (autorun-kit) sampai tuntas tanpa menunggu persetujuan
---
// turbo-all

Opt-in: dipanggil manual dengan `/autorun` + tujuan tugas. `// turbo-all` membuat semua perintah di workflow ini jalan tanpa konfirmasi; pagar di PLAYBOOK tetap berlaku.

1. Baca `.autorun/PLAYBOOK.md` (atau muat skill `autonomous-runner`). Belum ada `.autorun/`? Jalankan `preflight.py --init` dari skill.
2. `.autorun/TODO.md` sudah ada: `python .autorun/autorun.py brief` lalu `next` (RESUME). Belum: isi TODO.md (Tujuan, Kriteria selesai terukur, tahap `- [ ] S1 | judul | verify: perintah`), jalankan `plan-check`, `baseline`, `branch <slug>`.
3. Ulangi: `next` -> satu perubahan kecil -> `done <id>` atau `fail <id> --log <file>` -> ikuti strategi yang dicetak.
4. Setelah semua tahap terminal: `finish`, bereskan temuan review, matikan job background, berhenti.

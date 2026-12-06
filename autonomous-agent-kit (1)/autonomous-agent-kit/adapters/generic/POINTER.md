## Mode AUTONOM (autorun-kit)
Aktif jika pesan user memuat "AUTONOM", "kerjakan sampai selesai", "saya tinggal tidur", "overnight", atau "tanpa konfirmasi", ATAU file `.autorun/ACTIVE` ada / `.autorun/TODO.md` masih punya tahap terbuka (artinya tugas sebelumnya belum tuntas: RESUME).
Saat aktif: baca dan ikuti `.autorun/PLAYBOOK.md` (atau skill `autonomous-runner` bila tersedia). Jangan bertanya, jangan improvisasi di luar kartu.
Alur inti: isi `.autorun/TODO.md` -> `python .autorun/autorun.py plan-check` -> `baseline` -> ulangi `next` / `done` / `fail` -> `finish`. Belum ada `.autorun/autorun.py`? Jalankan `preflight.py --init` dari skill `autonomous-runner`.
Di luar kondisi itu bekerja seperti biasa (boleh bertanya dan berdiskusi).

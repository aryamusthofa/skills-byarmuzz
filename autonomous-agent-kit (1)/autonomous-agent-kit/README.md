# Autonomous Agent Kit (netral-agent)

Author: Arya Musthofa Roja (ARMUZZ), Indonesia

Bikin AI agent apa pun (Claude Code, Antigravity, opencode, Codex, Gemini CLI, Cursor, Cline, Copilot, Aider, dll.) mengerjakan tugas panjang sampai tuntas saat kamu tidur: kualitas terbukti, tahan limit dan sesi putus, model kecil tetap rapi.

Syarat satu-satunya: agent bisa menjalankan perintah shell dan Python 3.8+ ada. Semua script stdlib, tanpa install paket.

## Pasang (1 perintah)

```
python install.py --project <folder-proyek>
```
Auto-detect agent yang dipakai di proyek itu (kalau tidak ada yang terdeteksi: pasang pointer universal `AGENTS.md`). Pilih manual: `--agents claude,cursor` atau `--agents all`; lihat daftar: `--list`.

| Dipasang | Untuk |
|---|---|
| `.autorun/` (script, template, `PLAYBOOK.md`) | semua agent. Inti kit ada di sini |
| blok pointer pendek di `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` / `.github/copilot-instructions.md` / `CONVENTIONS.md` / `.clinerules`, atau `.cursor/rules/autorun.mdc` | agent yang bersangkutan. Isi file milikmu tidak disentuh (blok bertanda, bisa diperbarui/dicabut) |
| skill `autonomous-runner` di `.claude/skills/`, `.agent/skills/`, `.opencode/skills/` | Claude Code, Antigravity, opencode |
| workflow `/autorun` di `.agent/workflows/` | Antigravity |
| `--claude-hook` | Stop hook Claude Code: tidak berhenti selagi TODO terbuka |
| `--claude-deny` | daftar deny perintah berbahaya Claude Code (best-effort) |
| `--global-skill` | salin skill ke folder skill global agent (claude, antigravity, opencode) |

Aman dicoba: `--dry-run` menampilkan rencana tanpa menulis. Batalkan semua: `--uninstall`. Jalankan ulang kapan saja untuk memperbarui. Setelah install, commit hasilnya dulu (`git add -A && git commit -m "chore: autorun-kit"`) supaya diff tugas agent bersih.

Tanpa installer: tempel isi `adapters/generic/POINTER.md` ke file aturan agent-mu dan jalankan `skills/autonomous-runner/scripts/preflight.py --init` di proyek. Atau tidak install apa pun dan pakai Prompt B di `PROMPT_TEMPLATE.md` (mandiri, tanpa script).
Pakai di Claude (claude.ai): paket `autonomous-runner.skill` terpisah berisi skill saja.

## Pakai

Tempel Prompt A0 (atau A) dari `PROMPT_TEMPLATE.md`, isi TUJUAN dan KRITERIA SELESAI yang terukur, tinggalkan. Pagi hari baca `.autorun/REPORT.md`, lalu `.autorun/TODO.md` (`[!]` = BLOCKED, butuh kamu), lalu `git log` di branch `auto/*`.
Berhenti dari jauh: buat file kosong `.autorun/STOP`. Kena limit atau sesi mati: sesi baru, tulis "lanjutkan"; agent membaca `HANDOFF.md` + `TODO.md` dan melanjutkan.

## Kenapa model kecil/low-thinking tetap menghasilkan kualitas bagus

Disiplin dipindah dari "diharapkan dari model" ke script (`autorun.py`). Model cukup mengulang `next → kerjakan → done/fail`:

- **plan-check**: rencana sampah ditolak sebelum mulai (tujuan kosong, placeholder, id `SN`, tahap ganda, >30 tahap).
- **`verify:` per tahap**: tiap tahap punya perintah bukti (`... | verify: pytest tests/x.py -q`) yang dijalankan otomatis oleh `done`. Bukti objektif, bukan klaim.
- **`done` menolak**: gate regresi, verify gagal, bukti kosong, tes dihapus/di-skip/assertion berkurang. Gate yang sudah gagal dari awal dicatat sebagai baseline, bukan regresi.
- **`fail` mendiagnosa** log (kategori, baris kunci, file:baris) lalu memberi tangga fallback: FIX → pendekatan BEDA → rollback otomatis (`git stash`, bisa dipulihkan) + pecah tahap → BLOCKED otomatis lalu lanjut. Error identik dua kali = loop, langsung naik tingkat.
- **Fallback tool otomatis**: gate memakai `pnpm`/`yarn`/`bun`/`pytest`/`ruff` yang tidak terpasang → otomatis pindah ke `npm`/`python -m ...`.
- **Pengingat tujuan** di tiap kartu dan `brief` untuk orientasi ulang setelah konteks reset; `HANDOFF.md` ditulis otomatis tiap langkah.
- **`finish`**: gate penuh vs baseline, review diff otomatis (sisa debug, `TODO`, tes di-skip/dihapus), `REPORT.md` tersusun otomatis.

## Overnight lintas limit dan crash: `supervisor.py`

Pengawas di luar agent (jalan di terminal biasa) untuk agent yang punya mode CLI non-interaktif:
```
python .autorun/supervisor.py --root . --prompt-file PROMPT.md --models "utama,cadangan" --cmd '<template>'
```
- Kuota habis / auth gagal → pindah model cadangan; model utama dipakai lagi otomatis saat pulih.
- Rate limit → backoff 30/60/120/300 dtk, baru pindah.
- Crash, konteks penuh, log diam 30 menit → bunuh dan ulang; state di `.autorun/` membuatnya lanjut persis.
- 3 run tanpa kemajuan → ganti model; semua model macet → berhenti supaya kuota tidak terbakar. Log: `.autorun/logs/supervisor.log`.

Template `--cmd` per agent (dengan status verifikasi flag): `adapters/supervisor-presets.md`.
Agent berbasis GUI (mis. Antigravity IDE) tidak bisa disupervisi dari luar; ganti model manual lewat model picker, sisanya (state, resume, kartu) tetap bekerja.

## Claude Code: tambahan

- `--claude-hook`: Stop hook membuat Claude lanjut selagi tahap masih terbuka. Aktif hanya jika `.autorun/ACTIVE` segar (<2 jam), tidak ada `STOP`, dan ada tahap terbuka. Pengaman anti-loop: lepas setelah 6 blokir tanpa kemajuan. Ditulis di `.claude/settings.local.json` (pribadi, tidak ikut ter-commit).
- `--claude-deny`: deny `git push`, `git reset --hard`, `git clean`, `rm -rf`, `sudo`, baca `.env`. Sifatnya best-effort: bentuk perintah yang tak cocok pola (mis. `git -C . push`) bisa lolos. Pagar sungguhan = VM/container terisolasi + git bersih.
- Skill dan `CLAUDE.md` pointer ikut terpasang otomatis.

## Checklist sebelum tidur

- [ ] **Izin non-interaktif** (penyebab utama agent berhenti tengah malam):
  - Antigravity: Settings → Agent: Terminal Command Auto Execution = Always Proceed (atau Turbo), Review Policy = Always Proceed; mulai sesi baru setelah mengubah. Ada laporan bug auto-run kadang tetap menampilkan dialog (Windows paling sering): tes 5 menit dengan `git status` sebelum ditinggal.
  - opencode: `adapters/opencode/opencode.json.example` (`question` dan `external_directory` sengaja `deny` supaya gagal-lanjut, bukan menunggu jawabanmu; `rm -rf *` dan `git push *` diblokir).
  - Claude Code: atur mode izin yang kamu nyaman (allow rules untuk perintah build/tes), atau mode lewati-izin hanya di VM/container terisolasi.
  - Lainnya: aktifkan auto-approve/yolo agent-mu.
- [ ] Laptop: charger, sleep/hibernate mati, aplikasi jangan ditutup, internet stabil.
- [ ] Git bersih dan sudah commit; tes jalan sekali manual; tanpa secret produksi di folder kerja.

## Batasan (jujur)

- Limit penyedia model tidak bisa dihapus. Kit ini membuat kerja tersimpan terus dan bisa dilanjut, bukan menaikkan kuota.
- Pagar keamanan berbasis instruksi + script, bukan sandbox keras (kecuali kamu menjalankan di VM/container). Mode auto-run/lewati-izin mengurangi pagar bawaan agent.
- Path file aturan Cursor/Cline/Copilot/Aider mengikuti konvensi umum dan belum diuji per versi; bila agent-mu tidak membacanya, tempel `adapters/generic/POINTER.md` manual. Flag CLI yang belum terverifikasi ditandai `?` di `adapters/supervisor-presets.md`.
- Proyek tanpa tes/lint hanya mendapat secret-scan dan `verify:`/bukti per tahap: tulis `verify:` yang bisa dijalankan (curl, skrip).
- Gate custom bila auto-detect meleset: `.autorun/gates.json` → `{"gates":[{"name":"test","cmd":"make test","timeout":1200}]}`.
- Diuji di Linux (Python 3.13). Jalur Windows/macOS ditulis eksplisit tetapi belum dites di sini; kirim pesan error bila ada yang aneh.

## Struktur

```
install.py                      installer (idempotent, --uninstall)
PROMPT_TEMPLATE.md              prompt A0/A/B + contoh pengisian
skills/autonomous-runner/       skill (SKILL.md, scripts/, templates/, references/)
adapters/generic/POINTER.md     pointer universal
adapters/claude-code/           stop_hook.py, settings.example.json
adapters/antigravity/workflows/ autorun.md
adapters/opencode/              opencode.json.example
adapters/supervisor-presets.md  template --cmd per agent
```

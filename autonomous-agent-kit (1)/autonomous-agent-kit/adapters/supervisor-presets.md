# Template `--cmd` untuk supervisor.py (agent apa pun yang punya mode CLI non-interaktif)

`supervisor.py` hanya butuh satu hal dari agent-mu: sebuah perintah shell yang menerima prompt, bekerja tanpa input manusia, lalu keluar.
Placeholder: `{model}` (nama model), `{prompt}` (teks prompt, sudah di-quote), `{prompt_file}` (path file prompt, sudah di-quote).

Status verifikasi: **V** = flag dicocokkan dengan dokumentasi resmi saat kit ini dibuat; **?** = belum terverifikasi, cek `<agent> --help` di versimu.

| Agent | Contoh `--cmd` | Status |
|---|---|---|
| Claude Code | `claude -p {prompt} --model {model} --dangerously-skip-permissions` | V: `-p`, `--model` (alias `sonnet`/`opus`/`haiku`/`fable` atau nama penuh), `--dangerously-skip-permissions`, `--max-turns` (print mode), `-c` lanjut sesi terakhir |
| Gemini CLI | `gemini -p {prompt} -m {model} --approval-mode yolo` | V: `-p/--prompt`, `-m/--model` (`auto`,`pro`,`flash`,`flash-lite`), `--approval-mode` (`default`,`auto_edit`,`yolo`,`plan`) |
| Codex CLI | `codex exec {prompt}` (+ flag model/sandbox versimu) | ?: subperintah `codex exec` ada untuk mode non-interaktif; flag model dan persetujuan belum diverifikasi |
| opencode | `opencode run -m {model} {prompt}` | ?: `opencode run "<prompt>"` terdokumentasi; `-m` belum terverifikasi |
| Aider | `aider --message {prompt} --yes-always --model {model}` | ?: dari pengetahuan umum, belum diverifikasi |
| Lainnya | apa pun yang menerima prompt via argumen/file dan keluar sendiri | |

Tanpa `--models`, `{model}` kosong; hapus bagian `--model {model}` dari template.
Catatan izin: mode "lewati semua izin" hanya masuk akal di VM/container terisolasi atau folder yang sudah di-commit bersih. Claude Code tetap menghormati daftar deny di settings untuk perintah yang cocok (best-effort: bentuk perintah yang tidak cocok polanya, mis. `git -C . push`, bisa lolos). Pagar sungguhan = lingkungan terisolasi + git bersih.

Contoh lengkap (macOS/Linux):
```
python .autorun/supervisor.py --root . --prompt-file PROMPT.md \
  --models "sonnet,opus" \
  --cmd 'claude -p {prompt} --model {model} --dangerously-skip-permissions'
```
Windows CMD: ganti `\` dengan `^` dan pakai tanda kutip ganda di sekeliling `--cmd`.

Mengapa agent baru (fresh) tiap run, bukan `-c`/resume sesi: state ada di `.autorun/`, jadi sesi baru melanjutkan persis tanpa membawa konteks yang sudah penuh atau korup.

#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
diagnose.py - ubah log error panjang jadi diagnosa ringkas: kategori, baris kunci,
file:baris, petunjuk, alternatif pendekatan, dan SIGNATURE (untuk deteksi error berulang).
Membuat model kecil/low-thinking tidak perlu membaca log panjang atau menebak akar masalah.

  diagnose.py <logfile|-> [--note "teks tambahan"]      (- = baca stdin)
Dipakai otomatis oleh autorun.py fail/done.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

# (kategori, regex, petunjuk, alternatif pendekatan) - urutan = prioritas
RULES = [
    ("interactive", r"\[y/n\]|\(y/n\)|\[Y/n\]|Do you want to continue|Press any key|Enter passphrase|Are you sure|Password:",
     "Perintah menunggu input. Ulangi dengan flag non-interaktif dan stdin tertutup.",
     ["tambahkan -y/--yes/--no-input/--force-yes", "CI=1 GIT_TERMINAL_PROMPT=0", "jalankan via bg.py (stdin sudah tertutup)"]),
    ("rate_limit", r"\b429\b|rate.?limit|overloaded|too many requests|RESOURCE_EXHAUSTED",
     "Dibatasi layanan. Bukan salah kode. Tunggu backoff 30/60/120/300 dtk lalu ulangi.",
     ["tunggu lalu ulangi perintah yang sama", "kerjakan tahap lain yang tidak butuh layanan itu"]),
    ("disk_full", r"ENOSPC|No space left|disk quota exceeded",
     "Disk penuh. Hapus hanya artefak buatan sendiri (.autorun/logs lama, build output, cache sendiri).",
     ["hapus build output yang bisa dibuat ulang", "jika tetap penuh: berhenti dan laporkan"]),
    ("out_of_memory", r"heap out of memory|MemoryError|OutOfMemory|\bKilled\b|Cannot allocate memory|oom",
     "Kehabisan memori. Kurangi paralelisme/ukuran data.",
     ["jalankan subset tes saja", "NODE_OPTIONS=--max-old-space-size=4096 / kurangi worker (-j1, --runInBand)"]),
    ("port_in_use", r"EADDRINUSE|Address already in use|port .* (is )?already",
     "Port dipakai proses lain (mungkin server sisa tahap sebelumnya).",
     ["bg.py list lalu kill job lama", "pakai port lain lewat env/flag"]),
    ("permission", r"EACCES|EPERM|Permission denied|Operation not permitted|Access is denied",
     "Izin ditolak. Jangan akali dengan sudo/chmod luas.",
     ["tulis ke folder di dalam root proyek", "cek apakah file dikunci proses lain (bg.py list)"]),
    ("network", r"ECONNREFUSED|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|getaddrinfo|Could not resolve|Temporary failure in name|Network is unreachable|Connection (reset|refused|timed out)|\b407\b|proxy",
     "Jaringan gagal/dibatasi. Retry 3x dengan backoff; jangan loop tanpa batas.",
     ["pakai paket/cache yang sudah ada", "lanjut tahap yang tidak butuh jaringan, tandai sisanya BLOCKED"]),
    ("command_not_found", r"command not found|is not recognized as|ENOENT.*spawn|No such file or directory.*(bin|exec)|not found in PATH",
     "Tool tidak ada. Cek `which`/`where`, pakai alternatif yang sudah terpasang.",
     ["pnpm/yarn -> npm run / npx", "python -> python3 / py -3", "pytest -> python -m pytest -> python -m unittest",
      "make -> jalankan perintah target-nya langsung"]),
    ("missing_module", r"ModuleNotFoundError|No module named|Cannot find module|Module not found|ImportError|cannot find package|unresolved import|could not find .* crate",
     "Import/dependency tidak ketemu. Cek nama + manifest, jangan menulis ulang import ngawur.",
     ["cek typo path/nama paket dengan grep", "dependency ada di manifest? (package.json/pyproject/go.mod) jika belum, tambah lewat manifest",
      "pakai pustaka yang sudah ada di repo untuk hal yang sama"]),
    ("dependency_conflict", r"ERESOLVE|conflicting dependencies|version solving failed|ResolutionImpossible|peer dep",
     "Konflik versi dependency.",
     ["jangan --force; samakan versi dengan yang sudah di lockfile", "tambah dependency lebih sedikit / versi yang kompatibel"]),
    ("git_conflict", r"CONFLICT \(|Automatic merge failed|<<<<<<<|merge conflict",
     "Konflik git. Jangan menebak resolusi untuk konflik rumit.",
     ["git merge --abort lalu BLOCKED", "pilih sisi tunggal hanya jika konflik trivial"]),
    ("syntax_error", r"SyntaxError|Unexpected token|Parse error|parsing error|unterminated|IndentationError|expected '.*' (but|,) found|invalid syntax",
     "Sintaks salah. Buka file:baris di bawah, perbaiki di situ saja. Jangan ubah bagian lain.",
     ["lihat 5 baris sekitar file:baris", "cek kurung/kutip/indentasi yang tidak seimbang"]),
    ("type_error", r"\bTS\d{4}\b|mypy|error: Incompatible|Type '.*' is not assignable|is not assignable to|TypeError|AttributeError|has no attribute|undefined is not|cannot read propert",
     "Salah tipe/atribut. Samakan dengan definisi sebenarnya (baca tipe/fungsi yang dipanggil), jangan di-cast/ignore.",
     ["baca definisi tipe/fungsi yang dipanggil", "perbaiki pemanggil, bukan menambah @ts-ignore / type: ignore"]),
    ("compile_error", r"error\[E\d+\]|cannot find symbol|undefined reference|compilation (failed|error)|error CS\d+|error: could not compile|undefined: \w+",
     "Gagal kompilasi. Perbaiki error PERTAMA dulu; yang lain biasanya turunan.",
     ["perbaiki hanya error pertama lalu build ulang", "cek import/nama yang baru diganti"]),
    ("test_failure", r"AssertionError|FAILED|\bFAIL\b|expected .* (to|but)|Expected:|Received:|\d+ failing|tests? failed|assert ",
     "Tes gagal. Baca tes yang gagal: apakah harapan tes atau kode yang salah? Perbaiki KODE (kecuali tes memang usang).",
     ["jalankan hanya tes yang gagal dengan output penuh", "bandingkan expected vs actual, telusuri nilai dari input",
      "DILARANG menghapus/melemahkan tes agar lulus"]),
    ("lint_error", r"eslint|ruff|flake8|pylint|clippy|prettier|✖ \d+ problem|lint",
     "Lint gagal. Auto-fix dulu bila ada (--fix), sisanya perbaiki manual.",
     ["jalankan linter dengan --fix lalu cek diff", "jangan menonaktifkan aturan lint secara global"]),
    ("timeout", r"timed? ?out|TIMEOUT|deadline exceeded|ETIME",
     "Waktu habis. Mungkin hang (menunggu input/port/jaringan) atau memang lambat.",
     ["jalankan via bg.py dan pantau log", "jalankan subset kecil dulu untuk memisahkan hang vs lambat"]),
]
GENERIC = ("unknown", "Tidak dikenali. Baca baris kunci, reproduksi minimal, ubah satu hal per percobaan.",
           ["reproduksi dengan perintah sekecil mungkin", "bisect: kembalikan perubahan terakhir lalu terapkan bertahap"])

ERR_LINE = re.compile(r"(?i)\b(error|errors|fail(?:ed|ure|ing)?|exception|traceback|cannot|can't|unable|not found|denied|refused|fatal|panic|assert\w*|unexpected)\b")
FILE_PATTERNS = [
    re.compile(r'File "([^"]+)", line (\d+)'),
    re.compile(r"([\w./\\:-]+\.(?:py|js|jsx|mjs|cjs|ts|tsx|go|rs|java|kt|cs|rb|php|c|cc|cpp|h|hpp|vue|svelte)):(\d+)"),
    re.compile(r"([\w./\\:-]+\.(?:ts|tsx|js|jsx))\((\d+),\d+\)"),
]
NOISE = ("node_modules", "site-packages", "/usr/lib", "<frozen", "internal/", "\\dist-packages")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def clean(text):
    return ANSI.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))


def signature(cat, key):
    base = (key[0] if key else "").lower()
    base = re.sub(r"(/[\w.@-]+)+|[a-f0-9]{7,}|\d+", "#", base)
    return hashlib.md5(f"{cat}|{base[:160]}".encode()).hexdigest()[:8]


def diagnose(text, note=""):
    text = clean(text + ("\n" + note if note else ""))
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]
    hay = "\n".join(lines[-400:])
    cat, hint, alts = GENERIC
    for c, rx, h, a in RULES:
        if re.search(rx, hay, re.I):
            cat, hint, alts = c, h, a
            break
    key = []
    for i, ln in enumerate(lines[-400:]):
        if ERR_LINE.search(ln) and ln.strip() not in key:
            key.append(ln.strip()[:180])
    # untuk traceback python: baris exception terakhir lebih informatif
    tb = [ln.strip() for ln in lines if re.match(r"^\w*(Error|Exception)\b.*:", ln.strip())]
    if tb:
        key = [tb[-1][:180]] + [k for k in key if k != tb[-1][:180]]
    key = key[:6] or [ln[:180] for ln in lines[-4:]]
    files = []
    for ln in lines[-400:]:
        for rx in FILE_PATTERNS:
            for m in rx.finditer(ln):
                f, n = m.group(1), m.group(2)
                if any(x in f for x in NOISE):
                    continue
                ref = f"{f}:{n}"
                if ref not in files:
                    files.append(ref)
    return {"category": cat, "key": key, "files": files[:5], "hint": hint, "alts": alts,
            "signature": signature(cat, key), "tail": [ln[:180] for ln in lines[-5:]]}


def render(d):
    out = [f"DIAGNOSA: {d['category']}  (signature {d['signature']})"]
    out += [f"  > {k}" for k in d["key"]]
    if d["files"]:
        out.append("  LOKASI: " + ", ".join(d["files"]))
    out.append(f"  PETUNJUK: {d['hint']}")
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    note = ""
    if "--note" in args:
        i = args.index("--note")
        note = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    if not args and not note:
        print(__doc__)
        return 2
    text = ""
    if args:
        text = sys.stdin.read() if args[0] == "-" else Path(args[0]).read_text(encoding="utf-8", errors="replace")
    print(render(diagnose(text, note)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

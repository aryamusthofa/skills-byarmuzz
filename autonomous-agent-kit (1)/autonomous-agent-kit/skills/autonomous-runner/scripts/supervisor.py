#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
supervisor.py - pengawas LUAR untuk agent CLI non-interaktif: menjalankan ulang sampai TODO selesai,
auto-fallback model saat limit/kuota/auth/macet, balik ke model utama saat sudah pulih.

  supervisor.py --root PROYEK --cmd "<template>" --models "utama,cadangan1,cadangan2" --prompt-file PROMPT.md

Template --cmd: {model} {prompt} (teks ter-quote) {prompt_file} (path). Contoh (CEK flag di versi kamu:
`opencode run --help`):   --cmd "opencode run -m {model} {prompt}"
Logika:
  kuota habis / auth gagal -> model itu didinginkan lama, langsung pindah ke model berikut
  rate limit/429/overloaded -> tunggu backoff (30,60,120,300 dtk) di model yang sama, lalu pindah + cooldown
  konteks penuh / crash    -> mulai ulang (state di .autorun/ membuat lanjut persis)
  tidak ada kemajuan N run -> ganti model; semua model macet 2 putaran -> berhenti (jangan membakar kuota)
  log tidak bergerak X menit (hang) -> bunuh dan ulang
  selesai = semua tahap TODO [x]/[!] + REPORT.md ada. Hentikan manual: buat file .autorun/STOP
Kode keluar: 0 selesai | 3 semua model tak bisa dipakai | 4 tanpa kemajuan | 5 STOP/batas waktu/run
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = os.name == "nt"
STEP = re.compile(r"^- \[([ ~x!])\] S[\w.-]+\s*\|", re.M)
PATTERNS = {
    "quota": r"quota|usage limit|limit (reached|exceeded)|hit your .*limit|insufficient_quota|out of credits|credit balance|billing|exceeded your (current )?(quota|plan)|resets? (at|in)",
    "auth": r"\b401\b|\b403\b|invalid api key|unauthorized|authentication (failed|error)|permission_denied|api key (not|missing)",
    "rate": r"\b429\b|rate.?limit|overloaded|too many requests|RESOURCE_EXHAUSTED|temporarily unavailable|\b503\b|\b529\b|capacity|try again",
    "context": r"context (length|window)|maximum context|too many tokens|prompt is too long|context_length_exceeded",
}


def log(fh, msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    fh.write(line + "\n")
    fh.flush()


def q(s):
    return subprocess.list2cmdline([s]) if IS_WIN else shlex.quote(s)


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def progress(root):
    t = read(root / ".autorun" / "TODO.md")
    marks = STEP.findall(t)
    return sum(1 for m in marks if m in "x!"), len(marks), sum(1 for m in marks if m in " ~")


def complete(root):
    done, total, open_ = progress(root)
    rep = read(root / ".autorun" / "REPORT.md") + read(root / ".autorun" / "REPORT.auto.md")
    # ACTIVE dilepas oleh `autorun.py finish` yang sukses; bila masih ada berarti finish belum lulus
    return (total > 0 and open_ == 0 and bool(rep.strip()) and "<nama tugas>" not in read(root / ".autorun" / "REPORT.md")
            and not (root / ".autorun" / "ACTIVE").exists())


def classify(tail):
    for kind in ("quota", "auth", "rate", "context"):
        if re.search(PATTERNS[kind], tail, re.I):
            return kind
    return "none"


def kill_tree(p):
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGTERM)
            time.sleep(3)
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--cmd", required=True)
    ap.add_argument("--models", default="")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--prompt-file")
    ap.add_argument("--max-hours", type=float, default=10)
    ap.add_argument("--max-runs", type=int, default=60)
    ap.add_argument("--idle-min", type=float, default=30)
    ap.add_argument("--stall", type=int, default=3)
    ap.add_argument("--backoff", default="30,60,120,300")
    ap.add_argument("--cooldown-quota", type=int, default=3600)
    ap.add_argument("--cooldown-rate", type=int, default=600)
    ap.add_argument("--min-run-sec", type=int, default=20)
    a = ap.parse_args()

    root = Path(a.root).resolve()
    ar = root / ".autorun"
    (ar / "logs").mkdir(parents=True, exist_ok=True)
    slog = open(ar / "logs" / "supervisor.log", "a", encoding="utf-8")
    models = [m.strip() for m in a.models.split(",") if m.strip()] or [""]
    backoff = [int(x) for x in a.backoff.split(",") if x.strip()]
    prompt0 = read(Path(a.prompt_file)) if a.prompt_file else a.prompt
    resume = ("AUTONOM. RESUME. Jangan bertanya. Baca .autorun/PLAYBOOK.md dan .autorun/HANDOFF.md, lalu jalankan "
              "`python .autorun/autorun.py brief` dan `python .autorun/autorun.py next`, ikuti kartunya sampai `finish` lulus. "
              "Jika .autorun belum ada, jalankan preflight.py --init dari skill autonomous-runner lalu mulai dari tugas awal.")
    cool = {m: 0.0 for m in models}
    rate_n = {m: 0 for m in models}
    t0 = time.time()
    last_prog = progress(root)[0]
    stall = fast = no_progress_cycles = 0
    run = 0
    log(slog, f"supervisor mulai | models={models} | root={root}")

    while True:
        if (ar / "STOP").exists():
            log(slog, "STOP ditemukan. Berhenti.")
            return 5
        if complete(root):
            log(slog, "SELESAI: semua tahap terminal + REPORT ada.")
            return 0
        if time.time() - t0 > a.max_hours * 3600 or run >= a.max_runs:
            log(slog, "batas waktu/jumlah run tercapai. Berhenti.")
            return 5
        now = time.time()
        avail = [m for m in models if cool[m] <= now]
        if not avail:
            wake = min(cool.values())
            wait = max(5, min(60, wake - now))
            if int(now) % 600 < 60:
                log(slog, f"semua model cooldown; tunggu ~{int(wake - now)} dtk")
            time.sleep(wait)
            continue
        model = avail[0]  # prioritas urutan: model utama otomatis dipakai lagi saat pulih
        run += 1
        first = not (ar / "TODO.md").exists()
        prompt = prompt0 if (first and prompt0) else (resume + ("\n\nTUGAS AWAL:\n" + prompt0 if first else ""))
        pf = ar / "logs" / f"prompt-{run}.md"
        pf.write_text(prompt, encoding="utf-8")
        cmd = a.cmd.format(model=model, prompt=q(prompt), prompt_file=q(str(pf)))
        out = ar / "logs" / f"agent-{run}.log"
        log(slog, f"run {run} | model={model or '(default)'} | progres={progress(root)[0]}/{progress(root)[1]}")
        kw = {"creationflags": 0x00000200} if IS_WIN else {"start_new_session": True}
        start = time.time()
        with open(out, "wb") as fh:
            p = subprocess.Popen(cmd, shell=True, cwd=root, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT, **kw)
            last_size, last_move = 0, time.time()
            while p.poll() is None:
                time.sleep(5)
                sz = out.stat().st_size
                if sz != last_size:
                    last_size, last_move = sz, time.time()
                if time.time() - last_move > a.idle_min * 60:
                    log(slog, f"HANG: log diam {a.idle_min} menit -> bunuh & ulang")
                    kill_tree(p)
                    break
                if (ar / "STOP").exists() and time.time() - start > 120:
                    kill_tree(p)
                    break
                if time.time() - t0 > a.max_hours * 3600:
                    kill_tree(p)
                    break
        dur = time.time() - start
        tail = read(out)[-6000:]
        kind = classify(tail)
        rc = p.returncode
        log(slog, f"run {run} selesai rc={rc} {int(dur)}s kelas={kind}")

        if complete(root):
            continue
        if kind == "quota" or kind == "auth":
            cool[model] = time.time() + (a.cooldown_quota if kind == "quota" else 6 * 3600)
            log(slog, f"{kind.upper()}: {model or 'model'} dinonaktifkan sementara -> fallback")
        elif kind == "rate":
            rate_n[model] += 1
            if rate_n[model] <= len(backoff):
                w = backoff[rate_n[model] - 1]
                log(slog, f"RATE LIMIT: tunggu {w}s lalu ulang model sama ({rate_n[model]}/{len(backoff)})")
                end = time.time() + w
                while time.time() < end and not (ar / "STOP").exists():
                    time.sleep(2)
            else:
                rate_n[model] = 0
                cool[model] = time.time() + a.cooldown_rate
                log(slog, f"RATE LIMIT berulang: {model or 'model'} cooldown {a.cooldown_rate}s -> fallback")
        else:
            rate_n[model] = 0
            if dur < a.min_run_sec:
                fast += 1
                log(slog, f"run terlalu cepat ({int(dur)}s), kemungkinan error perintah ({fast}/5)")
                if fast >= 5:
                    log(slog, "5 run cepat berturut-turut gagal: cek --cmd. Berhenti.")
                    return 4
                time.sleep(30)
            else:
                fast = 0

        cur = progress(root)[0]
        if cur > last_prog:
            stall, no_progress_cycles, last_prog = 0, 0, cur
        else:
            stall += 1
            if stall >= a.stall:
                stall = 0
                if len(models) > 1:
                    cool[model] = time.time() + 900
                    no_progress_cycles += 1
                    log(slog, f"MACET {a.stall} run tanpa kemajuan -> ganti model (siklus {no_progress_cycles})")
                else:
                    no_progress_cycles += 2
                if no_progress_cycles >= 2 * len(models):
                    log(slog, "semua model macet tanpa kemajuan. Berhenti supaya kuota tidak terbakar. Lihat HANDOFF.md + logs/.")
                    return 4
        if all(cool[m] > time.time() + 5 * 3600 for m in models):
            log(slog, "semua model tidak bisa dipakai (auth/kuota panjang). Berhenti.")
            return 3


if __name__ == "__main__":
    raise SystemExit(main())

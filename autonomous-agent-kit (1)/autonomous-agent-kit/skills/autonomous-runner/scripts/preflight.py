#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
preflight.py - cek lingkungan dan (opsional) siapkan state .autorun/ untuk mode otonom.

  python preflight.py [--init] [--tools git node ...] [--min-free-gb 1] [--dir PROYEK]

--init  buat .autorun/{logs,jobs}, salin templates + bg.py + gates.py (tidak menimpa state yang
        sudah ada), dan exclude .autorun/ dari git secara lokal (.git/info/exclude).
Keluaran: baris "KEY: nilai". Perhatikan MODE (NEW|RESUME), BG_CMD, GATES_CMD, STOP_FLAG.
Kode keluar: 0 ok | 3 disk bebas < --min-free-gb
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent


def out(key, val):
    print(f"{key}: {val}")


def run(cmd, timeout=20, cwd=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as e:  # noqa: BLE001
        return 127, str(e)


def quote(p):
    s = str(p)
    return f'"{s}"' if " " in s else s


def tool_version(tool):
    path = shutil.which(tool)
    if not path:
        return None, None
    for flag in ("--version", "-version", "-V"):
        rc, txt = run([path, flag])
        if rc == 0 and txt:
            return path, txt.splitlines()[0][:100]
    return path, "(versi tidak terbaca)"


def git_info(root):
    if not shutil.which("git"):
        return "git tidak terpasang"
    rc, txt = run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root)
    if rc != 0 or txt != "true":
        return "bukan repo git"
    rc, branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root)
    if rc != 0:
        branch = "(belum ada commit)"
    _, status = run(["git", "status", "--porcelain"], cwd=root)
    dirty = len([ln for ln in status.splitlines() if ln.strip()])
    return f"repo branch={branch} perubahan_belum_commit={dirty}"


def init(root):
    ar = root / ".autorun"
    (ar / "logs").mkdir(parents=True, exist_ok=True)
    (ar / "jobs").mkdir(parents=True, exist_ok=True)
    created = []
    for t in sorted((SKILL / "templates").glob("*.md")):
        dst = ar / t.name
        if not dst.exists() or t.name == "PLAYBOOK.md":  # PLAYBOOK dikelola tool: selalu disegarkan
            if not dst.exists():
                created.append(t.name)
            shutil.copy2(t, dst)
    for script in ("bg.py", "gates.py", "autorun.py", "diagnose.py", "supervisor.py"):
        src, dst = HERE / script, ar / script
        if src.exists() and not (dst.exists() and dst.samefile(src)):
            shutil.copy2(src, dst)
    gitdir = root / ".git"
    if gitdir.is_dir():
        ex = gitdir / "info" / "exclude"
        ex.parent.mkdir(exist_ok=True)
        txt = ex.read_text(encoding="utf-8") if ex.exists() else ""
        if ".autorun/" not in txt.splitlines():
            with open(ex, "a", encoding="utf-8") as f:
                if txt and not txt.endswith("\n"):
                    f.write("\n")
                f.write(".autorun/\n")
    return created


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--tools", nargs="*", default=[])
    ap.add_argument("--min-free-gb", type=float, default=1.0)
    ap.add_argument("--dir", default=None)
    a = ap.parse_args()
    root = Path(a.dir).resolve() if a.dir else Path.cwd().resolve()
    ar = root / ".autorun"

    todo = ar / "TODO.md"
    todo_txt = todo.read_text(encoding="utf-8", errors="replace") if todo.exists() else ""
    mode = "RESUME" if (ar / "state.json").exists() or (todo_txt and "<nama tugas>" not in todo_txt) else "NEW"

    print("=== PREFLIGHT ===")
    out("OS", platform.platform())
    out("SHELL", os.environ.get("SHELL") or os.environ.get("COMSPEC") or "tidak diketahui")
    out("PYTHON", f"{sys.executable} {platform.python_version()}")
    out("ROOT", root)
    try:
        with tempfile.NamedTemporaryFile(dir=root):
            out("WRITABLE", "yes")
    except OSError as e:
        out("WRITABLE", f"NO ({e})")
    free_gb = shutil.disk_usage(root).free / 1e9
    out("DISK_FREE_GB", f"{free_gb:.1f}")
    out("GIT", git_info(root))
    for t in a.tools:
        path, ver = tool_version(t)
        out(f"TOOL {t}", f"OK {path} | {ver}" if path else "MISSING")

    created = init(root) if a.init else []
    bg = ar / "bg.py" if (ar / "bg.py").exists() else HERE / "bg.py"
    gates = ar / "gates.py" if (ar / "gates.py").exists() else HERE / "gates.py"
    out("MODE", mode)
    out("STOP_FLAG", f"{ar / 'STOP'} ({'ADA - user minta berhenti' if (ar / 'STOP').exists() else 'tidak ada'})")
    out("BG_CMD", f"{quote(sys.executable)} {quote(bg)}")
    out("GATES_CMD", f"{quote(sys.executable)} {quote(gates)} --root {quote(root)}")
    auto = ar / "autorun.py" if (ar / "autorun.py").exists() else HERE / "autorun.py"
    out("AUTORUN_CMD", f"{quote(sys.executable)} {quote(auto)} --root {quote(root)}   (alur: plan-check -> baseline -> next -> done/fail -> finish)")
    if a.init:
        out("INIT", "dibuat: " + (", ".join(created) if created else "tidak ada file baru (state sudah ada)"))
    if gates.exists():
        rc, txt = run([sys.executable, str(gates), "--root", str(root), "--list"], timeout=60)
        out("GATES_DETECTED", "")
        print(txt if txt else "  (tidak ada)")
    if free_gb < a.min_free_gb:
        print(f"WARN: disk bebas {free_gb:.1f} GB < {a.min_free_gb} GB")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

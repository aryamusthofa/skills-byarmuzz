#!/usr/bin/env python3
"""Stop hook Claude Code untuk autorun-kit: jangan berhenti selagi tugas autorun masih terbuka.

Aktif hanya jika SEMUA benar: .autorun/ACTIVE ada dan "segar" (< 2 jam; autorun.py menyentuhnya tiap perintah),
tidak ada .autorun/STOP, dan masih ada tahap terbuka atau `finish` belum lulus. Sesi biasa tidak terpengaruh.
Pengaman anti-loop: setelah 6 blokir berturut-turut tanpa kemajuan, hook membiarkan Claude berhenti.
(Claude Code sendiri membatasi 8 lanjutan beruntun; hitungan reset tiap Claude memanggil tool.)
Pasang lewat `python install.py --claude-hook`, atau tambahkan manual ke .claude/settings.json (lihat settings.example.json).
"""
import json
import os
import re
import sys
import time
from pathlib import Path

STEP = re.compile(r"^- \[([ ~x!])\] (S[\w.-]+)\s*\|", re.M)
MAX_NO_PROGRESS = 6
FRESH_SECONDS = 2 * 3600


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        data = {}
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    ar = root / ".autorun"
    active = ar / "ACTIVE"
    try:
        if not active.exists() or (ar / "STOP").exists() or time.time() - active.stat().st_mtime > FRESH_SECONDS:
            return 0
        steps = STEP.findall((ar / "TODO.md").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return 0
    if not steps:
        return 0
    open_ids = [sid for st, sid in steps if st in " ~"]
    terminal = sum(1 for st, _ in steps if st in "x!")

    hk = ar / "hook.json"
    try:
        h = json.loads(hk.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        h = {"terminal": -1, "stuck": 0}
    if terminal > h.get("terminal", -1):
        h = {"terminal": terminal, "stuck": 0}
    else:
        h["stuck"] = h.get("stuck", 0) + 1
    try:
        hk.write_text(json.dumps(h), encoding="utf-8")
    except OSError:
        pass
    if h["stuck"] > MAX_NO_PROGRESS:
        return 0  # tidak ada kemajuan: lepaskan supaya tidak berputar selamanya

    ar_cmd = "python .autorun/autorun.py"
    if open_ids:
        reason = (f"AUTORUN masih berjalan: tahap terbuka {', '.join(open_ids[:6])} (selesai {terminal}/{len(steps)}). "
                  f"JANGAN berhenti. Jalankan `{ar_cmd} next` dan ikuti kartunya. "
                  f"Berhenti hanya setelah `{ar_cmd} finish` lulus atau file .autorun/STOP ada.")
    else:
        reason = (f"Semua tahap sudah selesai/BLOCKED tetapi `{ar_cmd} finish` belum lulus. "
                  f"Jalankan `{ar_cmd} finish`, bereskan temuannya, lalu berhenti.")
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

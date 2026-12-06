#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
autorun.py - mesin state untuk mode otonom, netral-agent (agent apa pun yang bisa menjalankan shell).
Model cukup mengulang: next -> kerjakan -> done/fail. Disiplin ditegakkan script, bukan diharapkan dari model:
  - plan-check menolak rencana sampah SEBELUM mulai (tujuan kosong, placeholder, id SN, dst.)
  - done menjalankan `verify:` tahap + gate; menolak regresi, bukti kosong, tes dilemahkan/dihapus
  - fail mendiagnosa log dan memberi tangga fallback (fix -> beda -> rollback+pecah -> BLOCKED)
  - HANDOFF.md ditulis otomatis tiap langkah (aman dari limit/sesi mati); finish menyusun REPORT.md

Format tahap di .autorun/TODO.md (satu baris per tahap):
  - [ ] S1 | judul tahap | verify: perintah yang exit 0 bila benar

  autorun.py plan-check                    validasi rencana (juga dijalankan otomatis oleh next pertama)
  autorun.py baseline [--force]            rekam kondisi awal gate (WAJIB sebelum next pertama)
  autorun.py branch <slug>                 buat branch auto/<slug> (jika repo git)
  autorun.py next                          kartu tugas berikutnya (resume otomatis)
  autorun.py brief                         orientasi ulang singkat (tujuan, kriteria, posisi, keputusan terakhir)
  autorun.py done <id> [--evidence "..."] [--gates a,b] [--strict] [--allow-test-change "alasan"] [--no-commit]
  autorun.py fail <id> [--log FILE] [--note "..."]
  autorun.py split <id> "sub 1" "sub 2 :: verify cmd" ...
  autorun.py block <id> --why "..."
  autorun.py rollback [id]                 git stash (bisa dipulihkan: git stash list/pop)
  autorun.py status | handoff | review | finish
Kode keluar: 0 ok | 1 ditolak/gagal | 4 prasyarat belum (plan/baseline) | 5 STOP | 6 semua selesai
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diagnose as dg  # noqa: E402

try:
    import gates as gt  # noqa: E402
except Exception:  # noqa: BLE001
    gt = None

IS_WIN = os.name == "nt"
STEP_RE = re.compile(r"^- \[([ ~x!])\] (S[\w.-]+)\s*\|\s*(.*)$")
TS_RE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d$")
PLACEHOLDER = re.compile(r"<[^<>\n]{1,80}>")
BAD_ID = re.compile(r"^SN(-\d+)?$")
BIG_WORDS = re.compile(r"(?i)\b(everything|whole project|entire|keseluruhan|selesaikan proyek|finish the project|do it all)\b")
SKIP_RE = re.compile(r"(\.skip\(|\bxit\(|\bxdescribe\(|\bfit\(|\bfdescribe\(|\.only\(|@pytest\.mark\.(skip|xfail)|@unittest\.skip|pytest\.skip\(|t\.Skip\(|#\[ignore\]|@Ignore|@Disabled|\bxtest\()")
DEBUG_RE = re.compile(r"(console\.log\(|\bdebugger\b|pdb\.set_trace|\bbreakpoint\(\)|\bTODO\b(?!\.md)|\bFIXME\b|\bXXX\b|@ts-ignore|# type: ignore|eslint-disable|dbg!\(|fmt\.Print(ln)?\(\"DEBUG)")
ASSERT_RE = re.compile(r"(\bassert\b|\bexpect\(|\bassert\w*\(|\.should\b|t\.(Error|Fatal)f?\()")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|[._-](test|spec)\.|(^|/)(test|spec)\.[A-Za-z]+$|(^|/)test_[^/]*$")
LADDER = {
    1: "FIX: perbaiki AKAR penyebab sesuai diagnosa. Ubah sesedikit mungkin, lalu `done` lagi.",
    2: "BEDA: cara sebelumnya gagal. Pakai pendekatan BERBEDA (algoritma/API/pola lain yang sudah ada di repo). Kalau perubahan makin berantakan, `rollback` dulu.",
    3: "KECIL: working tree sudah di-rollback ke checkpoint. Pecah tugas: `{cmd} split {id} \"sub 1\" \"sub 2\"`, kerjakan sub-step TERMUDAH dulu.",
    4: "BLOCKED otomatis. Lanjut ke tahap berikutnya dengan `next`.",
}


# ---------- util ----------
def now():
    return time.strftime("%Y-%m-%d %H:%M")


def sh(cmd, cwd, timeout=120):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:  # noqa: BLE001
        return 127, str(e)


def is_kit_path(rel):
    """File milik kit/installer (bukan hasil kerja tugas): diabaikan oleh review dan ringkasan diff."""
    r = rel.replace("\\", "/")
    return (r.startswith(".autorun/") or "/autonomous-runner/" in r or r.endswith(("rules/autorun.mdc", "workflows/autorun.md"))
            or r.endswith("settings.local.json"))


def strip_prefix(s, p):
    return s[len(p):] if s.startswith(p) else s


def read(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def die(msg, code=1):
    print(f"ERROR: {msg}")
    raise SystemExit(code)


class Ctx:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.ar = self.root / ".autorun"
        self.todo = self.ar / "TODO.md"
        self.state_f = self.ar / "state.json"
        self.state = {"attempts": {}, "sigs": {}, "checkpoint": {}, "baseline": False, "start_head": None,
                      "plan_ok": False, "base_sigs": {}}
        if self.state_f.exists():
            try:
                self.state.update(json.loads(self.state_f.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
        self.git = sh(["git", "rev-parse", "--is-inside-work-tree"], self.root)[1] == "true"

    @property
    def cmd(self):
        try:
            rel = os.path.relpath(Path(__file__).resolve(), self.root)
        except ValueError:
            rel = str(Path(__file__).resolve())
        return "python " + rel.replace("\\", "/")

    def save(self):
        self.ar.mkdir(exist_ok=True)
        self.state_f.write_text(json.dumps(self.state, indent=1), encoding="utf-8")
        (self.ar / "ACTIVE").write_text(now(), encoding="utf-8")  # heartbeat: dipakai Stop hook / supervisor

    def lines(self):
        if not self.todo.exists():
            die("`.autorun/TODO.md` tidak ada. Jalankan preflight.py --init (atau install.py) lalu isi TODO.md.")
        return self.todo.read_text(encoding="utf-8").split("\n")

    def steps(self):
        out = []
        for i, ln in enumerate(self.lines()):
            m = STEP_RE.match(ln)
            if m:
                out.append({"i": i, "st": m.group(1), "id": m.group(2), "rest": m.group(3)})
        return out

    def set_step(self, sid, st, rest):
        ls = self.lines()
        for s in self.steps():
            if s["id"] == sid:
                ls[s["i"]] = f"- [{st}] {sid} | {rest}"
                self.todo.write_text("\n".join(ls), encoding="utf-8")
                return
        die(f"step {sid} tidak ada di TODO.md")

    def get(self, sid):
        for s in self.steps():
            if s["id"] == sid:
                return s
        die(f"step {sid} tidak ada di TODO.md")

    def head(self):
        return sh(["git", "rev-parse", "HEAD"], self.root)[1] if self.git else None

    def branch(self):
        return sh(["git", "rev-parse", "--abbrev-ref", "HEAD"], self.root)[1] if self.git else ""

    def note(self, text):
        with open(self.ar / "DECISIONS.md", "a", encoding="utf-8") as fh:
            fh.write(f"{now()} | auto | {text}\n")


def fields(rest):
    return [p.strip() for p in rest.split(" | ")]


def title_of(rest):
    for p in fields(rest):
        if TS_RE.match(p) or p.startswith(("verify:", "bukti:", "BLOCKED:")):
            continue
        return p
    return ""


def verify_of(rest):
    for p in fields(rest):
        if p.startswith("verify:"):
            return p[len("verify:"):].strip()
    return ""


def counts(c):
    st = c.steps()
    return (sum(1 for s in st if s["st"] == "x"), sum(1 for s in st if s["st"] == "!"), len(st))


def section(c, name):
    out, on = [], False
    for ln in c.lines():
        if re.match(r"^##\s+", ln):
            if on:
                break
            on = bool(re.match(rf"^##\s+{name}\b", ln, re.I))
            continue
        if on:
            out.append(ln)
    return out


def goal_of(c):
    parts = [x.strip() for x in section(c, "Tujuan") if x.strip() and not x.strip().startswith(">")
             and not PLACEHOLDER.fullmatch(x.strip())]
    return " ".join(parts)[:300]


def criteria_of(c):
    out = []
    for x in section(c, "Kriteria"):
        m = re.match(r"^- \[[ x]\] (.+)$", x.strip())
        if m:
            out.append(m.group(1).strip())
    return out


def stop_flag(c):
    if (c.ar / "STOP").exists():
        print("STOP: file .autorun/STOP ada. Simpan state, tulis REPORT (finish bila bisa), berhenti.")
        return True
    return False


# ---------- plan-check ----------
def plan_check(c):
    err, warn = [], []
    txt = read(c.todo)
    if not txt.strip():
        return ["TODO.md tidak ada/kosong."], []
    if "<nama tugas>" in txt:
        err.append("Judul `# TODO - <nama tugas>` belum diganti.")
    if not goal_of(c):
        err.append("Bagian `## Tujuan` kosong/masih placeholder: tulis 1-3 kalimat hasil akhir.")
    if not [x for x in criteria_of(c) if not PLACEHOLDER.search(x)]:
        err.append("`## Kriteria selesai` belum terisi: minimal 1 butir terukur tanpa <placeholder>.")
    steps = c.steps()
    if not steps:
        err.append("Tidak ada tahap. Format: `- [ ] S1 | judul tahap | verify: perintah exit-0`.")
    seen, nov = set(), []
    for s in steps:
        t, v = title_of(s["rest"]), verify_of(s["rest"])
        if s["id"] in seen:
            err.append(f"id ganda: {s['id']}")
        seen.add(s["id"])
        if BAD_ID.match(s["id"]):
            err.append(f"{s['id']}: ganti dengan nomor sebenarnya (S1, S2, ...).")
        if not t or PLACEHOLDER.search(t):
            err.append(f"{s['id']}: judul kosong/masih placeholder.")
        elif len(t.split()) < 2:
            warn.append(f"{s['id']}: judul terlalu singkat/samar ('{t}').")
        elif BIG_WORDS.search(t) and not v:
            warn.append(f"{s['id']}: kedengarannya terlalu besar; pecah jadi tahap 15-60 menit.")
        if v and PLACEHOLDER.search(v):
            err.append(f"{s['id']}: verify masih placeholder.")
        if s["st"] in " ~" and not v:
            nov.append(s["id"])
    if len(steps) == 1:
        warn.append("Hanya 1 tahap: pecah bila tugasnya lebih dari kecil.")
    if len(steps) > 30:
        err.append(f"{len(steps)} tahap terlalu banyak: kelompokkan jadi tahap lebih besar yang tetap bisa diverifikasi.")
    if nov:
        warn.append(f"{len(nov)}/{len(steps)} tahap tanpa `verify:` (bukti hanya klaim): {', '.join(nov[:8])}"
                    + (" ..." if len(nov) > 8 else ""))
    return err, warn


def cmd_plan_check(c, a):
    err, warn = plan_check(c)
    for e in err:
        print(f"  ERROR : {e}")
    for w in warn:
        print(f"  PERINGATAN: {w}")
    print("RENCANA " + ("DITOLAK" if err else "OK"))
    return 1 if err else 0


# ---------- gates & verify ----------
def run_gates(c, only=None, baseline=False):
    cmd = [sys.executable, str(HERE / "gates.py"), "--root", str(c.root)]
    if only:
        cmd += ["--only", only]
    if baseline:
        cmd.append("--baseline")
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def gate_verdict(c):
    """-> (regresi, pre-existing). Pre-existing = gagal di baseline DENGAN signature yang sama."""
    try:
        cur = json.loads(read(c.ar / "logs" / "gates.json"))["gates"]
    except Exception:  # noqa: BLE001
        return [], []
    try:
        base = {g["name"]: g["status"] for g in json.loads(read(c.ar / "logs" / "gates-baseline.json"))["gates"]}
    except Exception:  # noqa: BLE001
        base = {}
    reg, pre = [], []
    for g in cur:
        if g["status"] == "PASS":
            continue
        same = False
        if g["name"] in base and base[g["name"]] != "PASS":
            try:
                sig = dg.diagnose(read(g["log"]))["signature"]
                same = sig == c.state.get("base_sigs", {}).get(g["name"], sig)
            except Exception:  # noqa: BLE001
                same = True
        (pre if same else reg).append(g)
    return reg, pre


def run_verify(c, sid, cmd, timeout):
    log = c.ar / "logs" / f"verify-{sid}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CI="1", PAGER="cat", GIT_TERMINAL_PROMPT="0", NO_COLOR="1", DEBIAN_FRONTEND="noninteractive")
    if gt is not None:
        return gt.run_cmd(cmd, c.root, log, timeout, env), log
    with open(log, "wb") as f:
        p = subprocess.run(cmd, shell=True, cwd=c.root, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env=env)
    return p.returncode, log


# ---------- git diff ----------
def diff_added_removed(c, ref):
    rc, out = sh(["git", "diff", "-U0", ref] if ref else ["git", "diff", "-U0"], c.root, 60)
    files, cur = {}, None
    for ln in out.split("\n"):
        if ln.startswith("+++ "):
            cur = None if ln == "+++ /dev/null" else strip_prefix(ln[4:], "b/")
            if cur:
                files.setdefault(cur, {"add": [], "rem": []})
        elif ln.startswith("--- "):
            p = None if ln == "--- /dev/null" else strip_prefix(ln[4:], "a/")
            if p:
                files.setdefault(p, {"add": [], "rem": []})
                cur = cur or p
        elif ln.startswith("+") and not ln.startswith("+++") and cur:
            files[cur]["add"].append(ln[1:])
        elif ln.startswith("-") and not ln.startswith("---") and cur:
            files[cur]["rem"].append(ln[1:])
    return files


def deleted_tests(c, ref):
    rc, out = sh(["git", "diff", "--name-status", "--diff-filter=D", ref] if ref else ["git", "diff", "--name-status", "--diff-filter=D"], c.root)
    return [ln.split("\t")[-1] for ln in out.split("\n") if ln.startswith("D") and TEST_PATH.search(ln.split("\t")[-1].replace("\\", "/"))]


def test_guard(c):
    """Cegah 'lulus' dengan menghapus/melemahkan tes. Memeriksa perubahan belum-commit."""
    if not c.git:
        return []
    problems = [f"file tes dihapus: {f}" for f in deleted_tests(c, "HEAD")]
    for f, d in diff_added_removed(c, "HEAD").items():
        if not TEST_PATH.search(f.replace("\\", "/")):
            continue
        problems += [f"{f}: tes di-skip/only -> `{x.strip()[:80]}`" for x in d["add"] if SKIP_RE.search(x)]
        ra = sum(1 for x in d["rem"] if ASSERT_RE.search(x))
        aa = sum(1 for x in d["add"] if ASSERT_RE.search(x))
        if ra > aa:
            problems.append(f"{f}: assertion berkurang ({ra} dihapus, {aa} ditambah)")
    return problems


# ---------- handoff ----------
A_START, A_END = "<!-- AUTO:START -->", "<!-- AUTO:END -->"


def write_handoff(c):
    st = c.steps()
    done, blk, tot = counts(c)
    cur = next((s for s in st if s["st"] == "~"), None) or next((s for s in st if s["st"] == " "), None)
    nxt = [s for s in st if s["st"] == " "][:3]
    L = [A_START, "# HANDOFF (otomatis; jangan edit di dalam blok ini)", "", f"- Waktu: {now()}", f"- Root: {c.root}"]
    try:
        g = goal_of(c)
        if g:
            L.append(f"- Tujuan: {g[:160]}")
    except SystemExit:
        pass
    L += [f"- Progres: {done}/{tot} selesai, {blk} BLOCKED",
          f"- Tahap sekarang: {cur['id'] + ' - ' + title_of(cur['rest']) if cur else '(tidak ada)'}"]
    if nxt:
        L.append("- Berikutnya: " + "; ".join(f"{s['id']} {title_of(s['rest'])[:50]}" for s in nxt))
    for s in st:
        if s["st"] == "!":
            L.append(f"- BLOCKED {s['id']}: {s['rest'][-140:]}")
    for sid, sigs in c.state["sigs"].items():
        if sigs and c.state["attempts"].get(sid):
            L.append(f"- Gagal {sid}: {c.state['attempts'][sid]}x, signature terakhir {sigs[-1]}")
    if c.git:
        _, dirty = sh(["git", "status", "--porcelain"], c.root)
        L.append(f"- Git: branch={c.branch()} HEAD={(c.head() or '')[:8]} belum-commit={len([x for x in dirty.splitlines() if x.strip()])}")
        _, stash = sh(["git", "stash", "list"], c.root)
        if stash:
            L.append(f"- Stash rollback: {stash.splitlines()[0][:100]} (total {len(stash.splitlines())})")
    bgp = HERE / "bg.py"
    if bgp.exists():
        r = subprocess.run([sys.executable, str(bgp), "list"], capture_output=True, text=True,
                           env=dict(os.environ, AUTORUN_JOBS_DIR=str(c.ar / "jobs")))
        if r.stdout.strip() and "belum ada job" not in r.stdout:
            L.append("- Job background:")
            L += [f"    {x[:140]}" for x in r.stdout.strip().splitlines()[:5]]
    L += ["", f"CARA LANJUT: `{c.cmd} brief` lalu `{c.cmd} next` (di folder {c.root})", A_END]
    f = c.ar / "HANDOFF.md"
    keep = "## Catatan agent (bebas diisi; tidak ditimpa otomatis)\n- jebakan/keputusan penting yang perlu diingat sesi berikutnya\n"
    txt = read(f)
    if A_END in txt:
        keep = txt.split(A_END, 1)[1].lstrip("\n") or keep
    f.write_text("\n".join(L) + "\n\n" + keep, encoding="utf-8")


# ---------- perintah ----------
def cmd_baseline(c, a):
    if c.state.get("baseline") and not a.force:
        print("Baseline SUDAH ada (tidak ditimpa, supaya patokan tetap kondisi awal). Pakai --force hanya bila sengaja.")
        return 0
    c.ar.mkdir(exist_ok=True)
    if c.git:
        dirty = [x for x in sh(["git", "status", "--porcelain"], c.root)[1].splitlines() if x.strip()]
        if dirty:
            print(f"PERINGATAN: {len(dirty)} perubahan belum di-commit sebelum baseline (mis. hasil install). "
                  "Commit dulu agar diff tugas bersih; ini tidak menghentikan proses.")
    if not c.state.get("start_head") or a.force:
        c.state["start_head"] = c.head()
    rc, out = run_gates(c, baseline=True)
    c.state["baseline"] = True
    c.state["base_sigs"] = {}
    try:
        for g in json.loads(read(c.ar / "logs" / "gates-baseline.json"))["gates"]:
            if g["status"] != "PASS" and Path(g["log"]).exists():
                c.state["base_sigs"][g["name"]] = dg.diagnose(read(g["log"]))["signature"]
    except Exception:  # noqa: BLE001
        pass
    c.save()
    print(out[-1500:])
    print(f"BASELINE tersimpan. Gagal di sini = 'sudah gagal dari awal' (bukan regresi). Lanjut: {c.cmd} next")
    return 0


def cmd_branch(c, a):
    if not c.git:
        print("Bukan repo git: lewati. (Cadangkan folder yang akan diubah bila perlu.)")
        return 0
    if c.branch().startswith("auto/"):
        print(f"Sudah di {c.branch()}")
        return 0
    rc, out = sh(["git", "checkout", "-b", f"auto/{a.slug}"], c.root)
    print(out if rc else f"Branch auto/{a.slug} dibuat.")
    if rc:
        print("(Repo belum punya commit? Commit awal dulu, atau lanjut tanpa branch.)")
    return 0


def card(c, s):
    done, blk, tot = counts(c)
    att = c.state["attempts"].get(s["id"], 0)
    cp = c.state["checkpoint"].get(s["id"], {})
    v = verify_of(s["rest"])
    print(f"STEP {s['id']}  (percobaan ke-{att + 1})   [{done}/{tot} selesai | {blk} blocked]")
    g = goal_of(c)
    if g:
        print(f"TUJUAN: {g[:160]}")
    print(f"TUGAS : {title_of(s['rest'])}")
    print(f"VERIFY: {v}   (dijalankan otomatis oleh done)" if v else
          "VERIFY: (tidak ada) -> done wajib --evidence berisi hasil NYATA yang kamu jalankan")
    print(f"LAKUKAN: SATU perubahan kecil -> jalankan/verifikasi -> `{c.cmd} done {s['id']}" + ("" if v else " --evidence \"<bukti nyata>\"") + "`")
    print(f"GAGAL? : `{c.cmd} fail {s['id']} --log <file-log>` atau --note \"...\"  (jangan improvisasi ulang)")
    print(f"BESAR? : `{c.cmd} split {s['id']} \"sub 1\" \"sub 2\"`   | batas wajar 15-60 menit")
    if att:
        print(f"CATATAN: sudah gagal {att}x. Strategi sekarang: {LADDER[min(att, 3)].format(id=s['id'], cmd=c.cmd)}")
    if cp:
        print(f"CHECKPOINT: HEAD {cp.get('head', '')[:8]} (kembali dengan `rollback`)")


def cmd_next(c, a):
    if stop_flag(c):
        write_handoff(c)
        return 5
    if not c.state.get("plan_ok"):
        err, warn = plan_check(c)
        if err:
            print("RENCANA DITOLAK. Perbaiki .autorun/TODO.md lalu jalankan `next` lagi:")
            for e in err:
                print(f"  - {e}")
            return 4
        c.state["plan_ok"] = True
        c.save()
        for w in warn:
            print(f"PERINGATAN rencana: {w}")
    if not c.state.get("baseline"):
        print(f"PRASYARAT: jalankan dulu `{c.cmd} baseline` (rekam kondisi awal gate), lalu `next` lagi.")
        return 4
    st = c.steps()
    s = next((x for x in st if x["st"] == "~"), None) or next((x for x in st if x["st"] == " "), None)
    if not s:
        print(f"SEMUA TAHAP SELESAI/BLOCKED. Jalankan: {c.cmd} finish")
        return 6
    if s["st"] == " ":
        c.set_step(s["id"], "~", s["rest"])
        c.state["checkpoint"][s["id"]] = {"head": c.head() or "", "t": now()}
    c.save()
    write_handoff(c)
    card(c, s)
    return 0


def cmd_brief(c, a):
    done, blk, tot = counts(c)
    st = c.steps()
    cur = next((s for s in st if s["st"] == "~"), None) or next((s for s in st if s["st"] == " "), None)
    print(f"TUJUAN : {goal_of(c) or '(kosong)'}")
    crit = criteria_of(c)
    print("KRITERIA: " + ("; ".join(crit[:5]) if crit else "(kosong)"))
    print(f"POSISI : {done}/{tot} selesai, {blk} blocked | sekarang: {cur['id'] + ' ' + title_of(cur['rest']) if cur else '-'}")
    dec = [x for x in read(c.ar / "DECISIONS.md").split("\n") if re.match(r"^\d{4}-\d\d-\d\d", x)][-5:]
    if dec:
        print("KEPUTUSAN TERAKHIR:")
        print("\n".join(f"  {x[:150]}" for x in dec))
    print(f"LANJUT : `{c.cmd} next`  | berhenti hanya setelah `{c.cmd} finish` atau file .autorun/STOP")
    return 0


def cmd_done(c, a):
    s = c.get(a.id)
    if s["st"] in ("x", "!"):
        die(f"{a.id} sudah berstatus {'selesai' if s['st'] == 'x' else 'BLOCKED'}.")
    v = verify_of(s["rest"])
    ev = (a.evidence or "").strip()
    if not v and len(ev) < 8:
        die("tahap tanpa `verify:` wajib --evidence (min 8 karakter) berisi bukti NYATA, mis. 'pytest tests/test_x.py: 4 passed; curl /health -> 200'.")
    probs = [] if a.allow_test_change else test_guard(c)
    if probs:
        print("DITOLAK: perubahan tes mencurigakan (jangan melemahkan tes agar lulus):")
        for p in probs[:6]:
            print(f"  - {p}")
        print("Perbaiki KODE, bukan tes. Bila tes memang usang/salah: ulangi dengan --allow-test-change \"alasan jelas\".")
        return 1
    if a.allow_test_change:
        c.note(f"{a.id}: perubahan tes diizinkan: {a.allow_test_change}")
    if v:
        rcv, vlog = run_verify(c, a.id, v, a.verify_timeout)
        if rcv != 0:
            print(f"DITOLAK: verify gagal ({'timeout' if rcv is None else 'exit ' + str(rcv)}): {v}")
            return fail_logic(c, a.id, read(vlog), f"verify {'timeout' if rcv is None else 'gagal exit ' + str(rcv)}: {v}")
        ev = (ev + " ; " if ev else "") + f"verify ok ({v[:60]})"
    rc, out = run_gates(c, only=a.gates)
    reg, pre = gate_verdict(c)
    if rc == 2:
        print("(gate: tidak ada yang terdeteksi; verifikasi mengandalkan verify/evidence)")
    if reg:
        print(f"DITOLAK: gate regresi: {', '.join(g['name'] for g in reg)}")
        c.save()
        return fail_logic(c, a.id, read(reg[0].get("log", "")) or out, "")
    if a.strict and pre:
        print(f"DITOLAK (--strict): gate masih gagal sejak baseline: {', '.join(g['name'] for g in pre)}. Tahap ini harus membuatnya hijau.")
        return fail_logic(c, a.id, read(pre[0].get("log", "")) or out, "")
    title = title_of(s["rest"])
    c.set_step(a.id, "x", f"{now()} | {title}" + (f" | verify: {v}" if v else "") + f" | bukti: {ev}")
    c.state["attempts"].pop(a.id, None)
    msg = ""
    if c.git and not a.no_commit and c.branch().startswith("auto/"):
        sh(["git", "add", "-A"], c.root)
        if not sh(["git", "status", "--porcelain"], c.root)[1].strip():
            msg = " | tidak ada perubahan untuk di-commit"
        else:
            m = f"auto({a.id}): {title[:70]}"
            rc2, o2 = sh(["git", "commit", "-q", "-m", m], c.root)
            if rc2:
                rc2, o2 = sh(["git", "-c", "user.name=autorun", "-c", "user.email=autorun@local", "commit", "-q", "-m", m], c.root)
            msg = " | commit ok" if not rc2 else f" | commit dilewati ({o2[:60]})"
    elif c.git and not c.branch().startswith("auto/"):
        msg = f" | tidak commit (bukan branch auto/*; `{c.cmd} branch <slug>` dulu bila ingin checkpoint)"
    c.save()
    write_handoff(c)
    d, b, t = counts(c)
    print(f"OK {a.id} selesai [{d}/{t}]{msg}" + (f" | PERINGATAN gate masih gagal sejak baseline: {', '.join(g['name'] for g in pre)} (pakai --strict bila tahap ini harus menghijaukannya)" if pre else ""))
    print(f"Lanjut: {c.cmd} next")
    return 0


def rollback_core(c, sid):
    if not c.git:
        return "(bukan repo git: rollback otomatis tidak tersedia; kembalikan manual dari cadangan)"
    if not sh(["git", "status", "--porcelain"], c.root)[1].strip():
        return "(working tree sudah bersih)"
    rc, out = sh(["git", "stash", "push", "-u", "-m", f"autorun-rollback-{sid}-{int(time.time())}"], c.root)
    return "perubahan DISIMPAN ke git stash (pulihkan: git stash list / git stash pop)" if rc == 0 else f"rollback gagal: {out[:100]}"


def fail_logic(c, sid, text, note):
    s = c.get(sid)
    d = dg.diagnose(text, note)
    sigs = c.state["sigs"].setdefault(sid, [])
    repeat = bool(sigs) and sigs[-1] == d["signature"]
    sigs.append(d["signature"])
    att = c.state["attempts"].get(sid, 0) + 1
    c.state["attempts"][sid] = att
    rung = min(att + (1 if repeat else 0), 4)
    print(dg.render(d))
    if repeat:
        print("LOOP: error IDENTIK dengan percobaan sebelumnya. DILARANG mengulang perbaikan yang sama.")
    if d["category"] == "rate_limit":
        print("BUKAN salah kode: tunggu backoff 30/60/120/300 dtk lalu ulangi. Percobaan tidak dihitung.")
        c.state["attempts"][sid] = att - 1
        c.save()
        return 1
    print(f"STRATEGI (rung {rung}/4): {LADDER[rung].format(id=sid, cmd=c.cmd)}")
    if rung == 2 and d["alts"]:
        print("  ALTERNATIF: " + " | ".join(d["alts"][:3]))
    if rung >= 3:
        print(f"  ROLLBACK otomatis: {rollback_core(c, sid)}")
    if rung >= 4:
        why = f"{d['category']}: {d['key'][0][:100] if d['key'] else ''} (sig {d['signature']}, {att}x gagal)"
        c.set_step(sid, "!", f"{title_of(s['rest'])} | BLOCKED: {why}")
        c.note(f"{sid} BLOCKED otomatis: {why}")
        print(f"{sid} ditandai BLOCKED. Lanjut: {c.cmd} next")
    c.save()
    write_handoff(c)
    return 1


def cmd_fail(c, a):
    text = read(a.log)[-60000:] if a.log else ""
    if not text and not a.note:
        die("beri --log <file> atau --note \"pesan error\" supaya bisa didiagnosa.")
    return fail_logic(c, a.id, text, a.note or "")


def cmd_split(c, a):
    s = c.get(a.id)
    if len(a.subs) < 2:
        die("beri minimal 2 sub-step.")
    ls = c.lines()
    new = []
    for i, t in enumerate(a.subs):
        title, _, ver = t.partition(" :: ")
        new.append(f"- [ ] {a.id}{chr(97 + i)} | {title.strip()}" + (f" | verify: {ver.strip()}" if ver.strip() else ""))
    ls[s["i"]] = f"- [x] {a.id} | {now()} | {title_of(s['rest'])} | bukti: dipecah menjadi {a.id}a..{a.id}{chr(96 + len(a.subs))}"
    ls[s["i"] + 1:s["i"] + 1] = new
    c.todo.write_text("\n".join(ls), encoding="utf-8")
    c.state["attempts"].pop(a.id, None)
    c.state["sigs"].pop(a.id, None)
    c.save()
    write_handoff(c)
    print(f"{a.id} dipecah: {', '.join(f'{a.id}{chr(97 + i)}' for i in range(len(a.subs)))}. Lanjut: {c.cmd} next")
    return 0


def cmd_block(c, a):
    s = c.get(a.id)
    c.set_step(a.id, "!", f"{title_of(s['rest'])} | BLOCKED: {a.why}")
    c.note(f"{a.id} BLOCKED: {a.why}")
    c.save()
    write_handoff(c)
    print(f"{a.id} BLOCKED. Lanjut: {c.cmd} next")
    return 0


def cmd_rollback(c, a):
    print(rollback_core(c, a.id or "manual"))
    return 0


def cmd_status(c, a):
    d, b, t = counts(c)
    st = c.steps()
    cur = next((s for s in st if s["st"] == "~"), None) or next((s for s in st if s["st"] == " "), None)
    print(f"progres={d}/{t} blocked={b} sekarang={cur['id'] if cur else '-'} plan={'ok' if c.state.get('plan_ok') else 'BELUM'} "
          f"baseline={'ya' if c.state.get('baseline') else 'BELUM'} stop={'ADA' if (c.ar / 'STOP').exists() else 'tidak'} branch={c.branch() or '-'}")
    return 0


def cmd_handoff(c, a):
    write_handoff(c)
    print("HANDOFF.md diperbarui.")
    return 0


def review(c):
    if not c.git:
        return ["(bukan repo git: review otomatis dilewati)"]
    ref = c.state.get("start_head")
    found = []
    for f, d in diff_added_removed(c, ref).items():
        if is_kit_path(f):
            continue
        for ln in d["add"]:
            if DEBUG_RE.search(ln):
                found.append(f"{f}: sisa debug/penanda -> `{ln.strip()[:80]}`")
            if SKIP_RE.search(ln) and TEST_PATH.search(f.replace("\\", "/")):
                found.append(f"{f}: tes di-skip/only -> `{ln.strip()[:80]}`")
    found += [f"file tes dihapus: {f}" for f in deleted_tests(c, ref)]
    return found[:30]


def cmd_review(c, a):
    found = review(c)
    print("REVIEW OTOMATIS (diff vs titik awal):")
    print("\n".join(f"  - {x}" for x in found) if found else "  bersih (tidak ada sisa debug / tes di-skip)")
    return 0


def cmd_finish(c, a):
    st = c.steps()
    open_ = [s for s in st if s["st"] in (" ", "~")]
    if open_:
        print("BELUM BISA: masih ada tahap terbuka: " + ", ".join(s["id"] for s in open_) + f". Jalankan `{c.cmd} next`.")
        return 1
    rc, out = run_gates(c)
    reg, pre = gate_verdict(c)
    found = review(c)
    try:
        gj = json.loads(read(c.ar / "logs" / "gates.json"))["gates"]
    except Exception:  # noqa: BLE001
        gj = []
    blocked = [s for s in st if s["st"] == "!"]
    status = "SELESAI" if not (reg or blocked) else ("BLOCKED" if len(blocked) == len(st) else "SEBAGIAN")
    R = ["# REPORT (dibuat otomatis dari TODO.md + gate)", "", f"## Status: {status}", ""]
    g = goal_of(c)
    if g:
        R += [f"**Tujuan:** {g}", ""]
    R += ["## Hasil", "| Tahap | Status | Bukti |", "|---|---|---|"]
    for s in st:
        parts = [p for p in fields(s["rest"]) if not TS_RE.match(p)]
        ev = " ; ".join(p for p in parts if p.startswith(("verify:", "bukti:", "BLOCKED:")))
        R.append(f"| {s['id']} {title_of(s['rest'])[:60]} | {'selesai' if s['st'] == 'x' else 'BLOCKED'} | {ev[:160]} |")
    R += ["", "## Gate (akhir)", "| Gate | Hasil |", "|---|---|"]
    R += [f"| {x['name']} | {x['status']}{' (fallback: ' + x['fallback'] + ')' if x.get('fallback') else ''} |" for x in gj] or ["| - | tidak ada gate terdeteksi |"]
    R += ["", "## Perlu keputusan / dicek user"]
    R += [f"- {s['id']}: {s['rest']}" for s in blocked]
    R += [f"- gate regresi: {x['name']}" for x in reg]
    R += [f"- gate gagal sejak baseline (bukan dari perubahan ini): {x['name']}" for x in pre]
    R += [f"- review otomatis: {x}" for x in found[:10]]
    if not (blocked or reg or pre or found):
        R.append("- (tidak ada)")
    R += ["", "## Perubahan"]
    if c.git and c.state.get("start_head"):
        R.append("```\n" + sh(["git", "diff", "--stat", c.state["start_head"], "--", ".", ":(exclude,glob)**/autonomous-runner/**",
                                 ":(exclude).autorun", ":(exclude).claude/settings.local.json"], c.root)[1][-1500:] + "\n```")
    R += ["", "## Cara verifikasi cepat",
          f"`python .autorun/gates.py --root .`  |  baca `.autorun/TODO.md` dan `git log --oneline` di branch {c.branch() or '-'}"]
    rep = c.ar / "REPORT.md"
    target = rep if (not rep.exists() or "<nama tugas>" in read(rep)) else c.ar / "REPORT.auto.md"
    target.write_text("\n".join(R) + "\n", encoding="utf-8")
    write_handoff(c)
    print(out[-900:])
    print(f"\nREPORT ditulis: {target.name} | status={status}")
    if found:
        print("REVIEW OTOMATIS menemukan hal yang perlu dibereskan SEBELUM berhenti:")
        print("\n".join(f"  - {x}" for x in found[:10]))
    if reg:
        print("Gate regresi: perbaiki dulu (atau `block` tahap penyebabnya) lalu `finish` lagi.")
        return 1
    try:
        (c.ar / "ACTIVE").unlink()
    except OSError:
        pass
    print("Tambahkan 1-2 baris catatan di REPORT bila perlu, pastikan job background mati (bg.py list), lalu BERHENTI.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.environ.get("AUTORUN_ROOT") or (str(HERE.parent) if HERE.name == ".autorun" else "."))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan-check").set_defaults(f=cmd_plan_check)
    p = sub.add_parser("baseline"); p.add_argument("--force", action="store_true"); p.set_defaults(f=cmd_baseline)
    p = sub.add_parser("branch"); p.add_argument("slug"); p.set_defaults(f=cmd_branch)
    sub.add_parser("next").set_defaults(f=cmd_next)
    sub.add_parser("brief").set_defaults(f=cmd_brief)
    p = sub.add_parser("done"); p.add_argument("id"); p.add_argument("--evidence", default="")
    p.add_argument("--gates"); p.add_argument("--allow-test-change"); p.add_argument("--no-commit", action="store_true")
    p.add_argument("--strict", action="store_true"); p.add_argument("--verify-timeout", type=int, default=900); p.set_defaults(f=cmd_done)
    p = sub.add_parser("fail"); p.add_argument("id"); p.add_argument("--log"); p.add_argument("--note"); p.set_defaults(f=cmd_fail)
    p = sub.add_parser("split"); p.add_argument("id"); p.add_argument("subs", nargs="+"); p.set_defaults(f=cmd_split)
    p = sub.add_parser("block"); p.add_argument("id"); p.add_argument("--why", required=True); p.set_defaults(f=cmd_block)
    p = sub.add_parser("rollback"); p.add_argument("id", nargs="?"); p.set_defaults(f=cmd_rollback)
    sub.add_parser("status").set_defaults(f=cmd_status)
    sub.add_parser("handoff").set_defaults(f=cmd_handoff)
    sub.add_parser("review").set_defaults(f=cmd_review)
    sub.add_parser("finish").set_defaults(f=cmd_finish)
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass
    return a.f(Ctx(a.root), a)


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
gates.py - jalankan quality gate proyek kode (lint/typecheck/test/build/secret-scan)
dan ringkas hasilnya dalam format hemat konteks. Auto-detect stack; bisa di-override.

  gates.py [--root DIR] [--only a,b] [--skip a,b] [--timeout DETIK] [--list] [--baseline]

Override (opsional) di <root>/.autorun/gates.json:
  {"gates": [{"name": "test", "cmd": "npm test", "timeout": 900}, ...]}
Hasil : <root>/.autorun/logs/gates.json + gate-<nama>.log
        --baseline menyimpan ke gates-baseline.json (jalankan SEBELUM mengubah kode).
Kode keluar: 0 semua lulus | 1 ada yang gagal | 2 tidak ada gate terdeteksi.
Gate yang bisa > 60 dtk: jalankan lewat bg.py -> bg.py start gates -- python gates.py
Allowlist secret-scan: baris di .autorun/secrets-allow.txt (potongan path yang diabaikan).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = os.name == "nt"
SKIP_DIRS = {".git", "node_modules", ".autorun", "dist", "build", "target", "__pycache__",
             ".venv", "venv", ".tox", ".mypy_cache", ".next", "vendor"}
SECRET_PATTERNS = [
    ("aws-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("api-key-sk", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("slack-token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("generic-secret", re.compile(
        r"""(?i)\b(?:api[_-]?key|secret|token|passwd|password)\b\s*[:=]\s*['"][A-Za-z0-9_\-+/=]{16,}['"]""")),
]


def q(path):
    return subprocess.list2cmdline([str(path)]) if IS_WIN else shlex.quote(str(path))


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def tail(path, n):
    try:
        return read(path).replace("\r", "\n").splitlines()[-n:]
    except Exception:  # noqa: BLE001
        return []


def has_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:  # noqa: BLE001
        return False


def tool_ok(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=30).returncode == 0
    except Exception:  # noqa: BLE001
        return False


def walk_files(root, limit=3000):
    n = 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            yield Path(dp) / fn
            n += 1
            if n >= limit:
                return


# ---------- deteksi stack ----------

def node_gates(root):
    pj = root / "package.json"
    if not pj.exists():
        return []
    try:
        scripts = json.loads(read(pj)).get("scripts", {}) or {}
    except Exception:  # noqa: BLE001
        return []
    if (root / "pnpm-lock.yaml").exists():
        run, test = "pnpm run", "pnpm test"
    elif (root / "yarn.lock").exists():
        run, test = "yarn run", "yarn test"
    elif (root / "bun.lockb").exists() or (root / "bun.lock").exists():
        run, test = "bun run", "bun test"
    else:
        run, test = "npm run", "npm test"
    g = []
    if "lint" in scripts:
        g.append({"name": "lint", "cmd": f"{run} lint"})
    tc = next((k for k in ("typecheck", "type-check", "tsc") if k in scripts), None)
    if tc:
        g.append({"name": "typecheck", "cmd": f"{run} {tc}"})
    elif (root / "tsconfig.json").exists():
        g.append({"name": "typecheck", "cmd": "npx --no-install tsc --noEmit"})
    t = scripts.get("test", "")
    if t and "no test specified" not in t:
        g.append({"name": "test", "cmd": test})
    if "build" in scripts:
        g.append({"name": "build", "cmd": f"{run} build"})
    return g


def py_gates(root):
    markers = ["pyproject.toml", "setup.cfg", "setup.py", "requirements.txt", "pytest.ini", "tox.ini"]
    if not any((root / m).exists() for m in markers) and not any(root.glob("*.py")):
        return []
    py = q(sys.executable)
    pyproj = read(root / "pyproject.toml")
    g = []
    if "[tool.ruff" in pyproj or (root / "ruff.toml").exists() or (root / ".ruff.toml").exists():
        g.append({"name": "lint", "cmd": "ruff check ." if shutil.which("ruff") else f"{py} -m ruff check ."})
    if "[tool.mypy" in pyproj or (root / "mypy.ini").exists():
        g.append({"name": "typecheck", "cmd": "mypy ." if shutil.which("mypy") else f"{py} -m mypy ."})
    has_tests = False
    for f in walk_files(root, 2000):
        if f.suffix == ".py" and (f.name.startswith("test_") or f.name.endswith("_test.py")
                                  or f.parent.name in ("tests", "test")):
            has_tests = True
            break
    if has_tests:
        if shutil.which("pytest") or has_module("pytest"):
            g.append({"name": "test", "cmd": "pytest -q" if shutil.which("pytest") else f"{py} -m pytest -q"})
        else:
            g.append({"name": "test", "cmd": f"{py} -m unittest discover"})
    return g


def go_gates(root):
    if not (root / "go.mod").exists() or not shutil.which("go"):
        return []
    return [{"name": "vet", "cmd": "go vet ./..."}, {"name": "test", "cmd": "go test ./..."},
            {"name": "build", "cmd": "go build ./..."}]


def rust_gates(root):
    if not (root / "Cargo.toml").exists() or not shutil.which("cargo"):
        return []
    g = [{"name": "check", "cmd": "cargo check --all-targets"}]
    if tool_ok(["cargo", "clippy", "--version"]):
        g.append({"name": "lint", "cmd": "cargo clippy --all-targets"})
    g.append({"name": "test", "cmd": "cargo test"})
    return g


def jvm_gates(root):
    if (root / "pom.xml").exists() and shutil.which("mvn"):
        return [{"name": "test", "cmd": "mvn -q -B test"}]
    if any((root / n).exists() for n in ("build.gradle", "build.gradle.kts")):
        if (root / "gradlew").exists():
            return [{"name": "test", "cmd": "./gradlew test --console=plain"}]
        if shutil.which("gradle"):
            return [{"name": "test", "cmd": "gradle test --console=plain"}]
    return []


def dotnet_gates(root):
    if not shutil.which("dotnet"):
        return []
    if any(root.glob("*.sln")) or any(root.glob("*.csproj")):
        return [{"name": "build", "cmd": "dotnet build --nologo"}, {"name": "test", "cmd": "dotnet test --nologo"}]
    return []


def make_gates(root):
    mk = read(root / "Makefile")
    return [{"name": t, "cmd": f"make {t}"} for t in ("lint", "check", "test") if re.search(rf"^{t}\s*:", mk, re.M)]


def detect(root):
    cfg = root / ".autorun" / "gates.json"
    if cfg.exists():
        try:
            gates = json.loads(read(cfg)).get("gates", [])
            if gates:
                return gates
        except Exception as e:  # noqa: BLE001
            print(f"WARN: gates.json tidak valid ({e}); pakai auto-detect")
    gates = []
    for fn in (node_gates, py_gates, go_gates, rust_gates, jvm_gates, dotnet_gates):
        gates += fn(root)
    if not gates:
        gates = make_gates(root)
    gates.append({"name": "secrets", "builtin": "secrets"})
    return gates


# ---------- secret scan ----------

def changed_files(root):
    try:
        ok = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root,
                            capture_output=True, text=True, timeout=15)
        if ok.returncode != 0:
            return None
        a = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=root, capture_output=True, text=True, timeout=30)
        b = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=root,
                           capture_output=True, text=True, timeout=30)
        names = set((a.stdout + "\n" + b.stdout).split("\n")) - {""}
        return [root / n for n in sorted(names)]
    except Exception:  # noqa: BLE001
        return None


def scan_secrets(root):
    allow = [ln.strip() for ln in read(root / ".autorun" / "secrets-allow.txt").splitlines() if ln.strip()]
    files = changed_files(root)
    if files is None:
        files = list(walk_files(root, 2000))
    findings = []
    for f in files:
        rel = str(f.relative_to(root)) if f.is_relative_to(root) else str(f)
        if ".autorun" in f.parts or any(a in rel for a in allow):
            continue
        try:
            if not f.is_file() or f.stat().st_size > 1_000_000:
                continue
            data = f.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4096]:
            continue
        for no, ln in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            for kind, rx in SECRET_PATTERNS:
                if rx.search(ln):
                    findings.append((rel, no, kind))
    return findings


# ---------- eksekusi ----------

def kill_tree(p):
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001
        pass


def run_cmd(cmd, cwd, logfile, timeout, env):
    kw = {"creationflags": 0x00000200} if IS_WIN else {"start_new_session": True}
    with open(logfile, "wb") as f:
        p = subprocess.Popen(cmd, shell=True, cwd=cwd, stdin=subprocess.DEVNULL,
                             stdout=f, stderr=subprocess.STDOUT, env=env, **kw)
        try:
            return p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_tree(p)
            return None


def missing_tool(logfile, rc):
    if rc == 127:
        return True
    return bool(re.search(r"command not found|is not recognized as|not found in PATH|ENOENT.*spawn", read(logfile)[-3000:], re.I))


def alt_cmd(cmd):
    """Padanan perintah bila tool utama tidak ada. None bila tidak ada padanan."""
    py = q(sys.executable)
    m = re.match(r"^(pnpm|yarn|bun)\s+(?:run\s+)?(\S+)(.*)$", cmd)
    if m:
        s, rest = m.group(2), m.group(3)
        return f"npm test{rest}" if s == "test" else f"npm run {s}{rest}"
    for pat, rep in ((r"^pytest\b", f"{py} -m pytest"), (r"^ruff\b", f"{py} -m ruff"), (r"^mypy\b", f"{py} -m mypy"),
                     (r"^python3?\b", py), (r"^npx --no-install tsc\b", "npx tsc")):
        if re.match(pat, cmd):
            alt = re.sub(pat, rep, cmd, count=1)
            return alt if alt != cmd else None
    return None


def run_gate(g, root, logdir, default_timeout):
    name = g["name"]
    log = logdir / f"gate-{name}.log"
    t0 = time.time()
    fallback = ""
    if g.get("builtin") == "secrets":
        found = scan_secrets(root)
        log.write_text("\n".join(f"{f}:{n} [{k}]" for f, n, k in found) or "bersih", encoding="utf-8")
        status = "FAIL" if found else "PASS"
        rc = 1 if found else 0
    else:
        env = dict(os.environ, CI="1", PAGER="cat", GIT_TERMINAL_PROMPT="0",
                   DEBIAN_FRONTEND="noninteractive", NO_COLOR="1")
        rc = run_cmd(g["cmd"], root, log, g.get("timeout", default_timeout), env)
        if rc not in (0, None) and missing_tool(log, rc):
            alt = alt_cmd(g["cmd"])  # fallback otomatis: tool tidak ada -> padanan yang umum terpasang
            if alt:
                rc2 = run_cmd(alt, root, log, g.get("timeout", default_timeout), env)
                if rc2 is not None:
                    rc, fallback = rc2, alt
        if rc is None:
            status, rc = "TIMEOUT", 124
        else:
            status = "PASS" if rc == 0 else "FAIL"
    res = {"name": name, "status": status, "rc": rc, "secs": round(time.time() - t0, 1),
           "cmd": g.get("cmd", "(builtin)"), "log": str(log)}
    if fallback:
        res["fallback"] = fallback
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--baseline", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    gates = detect(root)
    only = {x for x in a.only.split(",") if x}
    skip = {x for x in a.skip.split(",") if x}
    gates = [g for g in gates if (not only or g["name"] in only) and g["name"] not in skip]
    if a.list:
        for g in gates:
            print(f"  {g['name']:<10} {g.get('cmd', '(builtin)')}")
        return 0
    if not gates:
        print("GATES: tidak ada gate terdeteksi. Buat .autorun/gates.json atau tulis tes dulu.")
        return 2
    logdir = root / ".autorun" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    base_file = logdir / "gates-baseline.json"
    base = {}
    if not a.baseline and base_file.exists():
        try:
            base = {x["name"]: x["status"] for x in json.loads(read(base_file))["gates"]}
        except Exception:  # noqa: BLE001
            base = {}
    results = [run_gate(g, root, logdir, a.timeout) for g in gates]
    out = logdir / ("gates-baseline.json" if a.baseline else "gates.json")
    out.write_text(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "gates": results}, indent=1),
                   encoding="utf-8")
    print(f"GATES root={root} mode={'baseline' if a.baseline else 'normal'}")
    failed = []
    for r in results:
        note = ""
        if r["status"] != "PASS":
            failed.append(r)
            if base:
                b = base.get(r["name"])
                note = ("  <- REGRESI (lulus di baseline)" if b == "PASS"
                        else "  <- sudah gagal di baseline" if b else "  <- gate baru")
        if r.get("fallback"):
            note += f"  (fallback otomatis: {r['fallback']})"
        print(f"  {r['status']:<8} {r['name']:<10} {r['secs']:>7}s{note}")
    print(f"RESULT: {'FAIL' if failed else 'PASS'} ({len(failed)}/{len(results)} gagal)  detail: {out}")
    for r in failed[:3]:
        print(f"--- tail {Path(r['log']).name} ---")
        for ln in tail(Path(r["log"]), 15):
            print(ln[:200])
    return 1 if failed and not a.baseline else 0


if __name__ == "__main__":
    raise SystemExit(main())

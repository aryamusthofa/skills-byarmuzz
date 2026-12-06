#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia
bg.py - jalankan perintah panjang di background (Windows/macOS/Linux),
lengkap dengan log, PID, dan exit code. Hanya butuh Python 3.8+ (stdlib).

  bg.py start <nama> [--cwd DIR] [--shell] -- <perintah ...>
  bg.py status [<nama>]                    satu baris key=value per job
  bg.py wait   <nama> [--timeout DETIK]    (default 120)
  bg.py tail   <nama> [-n BARIS]           (default 20)
  bg.py kill   <nama>
  bg.py list

Data job: <folder .autorun>/jobs/<nama>/ (meta.json, log.txt, exitcode, ...).
state : starting | running | done | failed | killed | dead | missing
        dead = proses hilang tanpa exit code (mesin mati / dibunuh dari luar) -> jalankan ulang.
Kode keluar `wait`: 0 selesai OK | 1 selesai gagal | 124 timeout (masih jalan)
                    3 mati/dibunuh tanpa hasil | 2 job tidak ada
Gunakan --shell bila perintah memakai pipe, &&, redirect, atau variabel shell.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = os.name == "nt"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def die(msg, code=2):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def jobs_root():
    env = os.environ.get("AUTORUN_JOBS_DIR")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve().parent
    if here.name == ".autorun":
        return here / "jobs"
    return Path.cwd() / ".autorun" / "jobs"


def job_dir(name):
    if not NAME_RE.match(name):
        die("nama job tidak valid (huruf/angka/. _ - ; maks 64 karakter)")
    return jobs_root() / name


def read_text(p, default=""):
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return default


def read_int(p):
    try:
        return int(read_text(p))
    except ValueError:
        return None


def read_float(p, default):
    try:
        return float(read_text(p))
    except ValueError:
        return default


def pid_alive(pid):
    if not pid or pid <= 0:
        return False
    if IS_WIN:
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                capture_output=True, text=True, timeout=15,
            ).stdout
        except Exception:
            return False
        return f'"{pid}"' in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    stat = Path(f"/proc/{pid}/stat")
    if stat.exists():
        try:
            if stat.read_text().rsplit(")", 1)[1].split()[0] == "Z":
                return False  # zombie
        except Exception:
            pass
    return True


def fmt_hms(sec):
    sec = max(0, int(sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def tail_text(path, n=20, max_bytes=262144):
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            f.seek(max(0, size - max_bytes))
            data = f.read()
    except OSError:
        return []
    text = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln for ln in text.split("\n") if ln.strip()]
    return lines[-n:]


def info(name):
    d = job_dir(name)
    if not d.is_dir():
        return {"name": name, "state": "missing"}
    try:
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    except Exception:
        meta = {}
    now = time.time()
    started = float(meta.get("started", d.stat().st_mtime))
    rc = None
    end = now
    if (d / "exitcode").exists():
        try:
            rc = int(read_text(d / "exitcode"))
        except ValueError:
            rc = -1
        state = "done" if rc == 0 else "failed"
        end = read_float(d / "finished", now)
    elif (d / "killed").exists():
        state = "killed"
        end = read_float(d / "killed", now)
    else:
        rpid = read_int(d / "runner.pid")
        if rpid and pid_alive(rpid):
            state = "running"
        elif not rpid and now - started < 8:
            state = "starting"
        else:
            state = "dead"
    log = d / "log.txt"
    try:
        st = log.stat()
        idle, size_kb = now - st.st_mtime, st.st_size // 1024
    except OSError:
        idle, size_kb = now - started, 0
    last = tail_text(log, 1)
    return {
        "name": name, "state": state, "rc": rc, "elapsed": end - started,
        "idle": idle, "size_kb": size_kb, "log": str(log),
        "last": last[0] if last else "",
    }


def line(i):
    if i["state"] == "missing":
        return f"name={i['name']} state=missing"
    last = i["last"].replace('"', "'")[:160]
    rc = "" if i["rc"] is None else i["rc"]
    return (
        f"name={i['name']} state={i['state']} elapsed={fmt_hms(i['elapsed'])} "
        f"idle_s={int(i['idle'])} exit={rc} log_kb={i['size_kb']} "
        f"log=\"{i['log']}\" last=\"{last}\""
    )


def kill_tree(pid):
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    for _ in range(30):
        if not pid_alive(pid):
            return
        time.sleep(0.1)
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def cmd_start(a):
    if not a.cmd:
        die("perintah kosong. Pakai: start <nama> -- <perintah ...>")
    d = job_dir(a.name)
    if d.is_dir():
        i = info(a.name)
        if i["state"] in ("running", "starting"):
            die(f"job '{a.name}' masih {i['state']}. kill dulu atau pakai nama lain")
        old = d / "log.txt"
        if old.exists():
            try:
                old.replace(d / "log.prev.txt")
            except OSError:
                pass
        for f in ("exitcode", "finished", "killed", "runner.pid", "child.pid"):
            try:
                (d / f).unlink()
            except OSError:
                pass
    d.mkdir(parents=True, exist_ok=True)
    cwd = str(Path(a.cwd).resolve()) if a.cwd else os.getcwd()
    meta = {"name": a.name, "cmd": a.cmd, "shell": bool(a.shell), "cwd": cwd, "started": time.time()}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    runner = [sys.executable, str(Path(__file__).resolve()), "_run", a.name, "--cwd", cwd]
    if a.shell:
        runner.append("--shell")
    runner += ["--"] + a.cmd
    kw = {
        "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL, "close_fds": True,
    }
    if IS_WIN:
        kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen(runner, **kw)
    for _ in range(50):
        if read_int(d / "runner.pid"):
            break
        time.sleep(0.1)
    print(line(info(a.name)))
    return 0


def cmd_run(a):
    d = job_dir(a.name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "runner.pid").write_text(str(os.getpid()))
    rc = 1
    with open(d / "log.txt", "ab", buffering=0) as log:
        try:
            kw = {"cwd": a.cwd, "stdin": subprocess.DEVNULL, "stdout": log, "stderr": subprocess.STDOUT}
            if IS_WIN:
                kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
            if a.shell:
                p = subprocess.Popen(" ".join(a.cmd), shell=True, **kw)
            else:
                p = subprocess.Popen(a.cmd, **kw)
            (d / "child.pid").write_text(str(p.pid))
            rc = p.wait()
        except FileNotFoundError as e:
            log.write(f"[bg.py] perintah tidak ditemukan: {e}\n".encode())
            rc = 127
        except Exception as e:  # noqa: BLE001
            log.write(f"[bg.py] gagal menjalankan: {e}\n".encode())
            rc = 126
    (d / "finished").write_text(str(time.time()))
    (d / "exitcode").write_text(str(rc))
    return 0


def cmd_status(a):
    if a.name:
        print(line(info(a.name)))
        return 0
    return cmd_list(a)


def cmd_list(_a):
    root = jobs_root()
    if not root.is_dir() or not any(p.is_dir() for p in root.iterdir()):
        print("(belum ada job)")
        return 0
    for p in sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime):
        print(line(info(p.name)))
    return 0


def cmd_wait(a):
    deadline = time.time() + a.timeout
    while True:
        i = info(a.name)
        if i["state"] == "missing":
            print(line(i))
            return 2
        if i["state"] not in ("running", "starting"):
            break
        if time.time() >= deadline:
            print(line(i))
            return 124
        time.sleep(2)
    print(line(i))
    return {"done": 0, "failed": 1}.get(i["state"], 3)


def cmd_tail(a):
    d = job_dir(a.name)
    if not d.is_dir():
        die(f"job '{a.name}' tidak ada")
    for ln in tail_text(d / "log.txt", a.n):
        print(ln)
    return 0


def cmd_kill(a):
    d = job_dir(a.name)
    if not d.is_dir():
        die(f"job '{a.name}' tidak ada")
    i = info(a.name)
    if i["state"] in ("running", "starting"):
        rpid = read_int(d / "runner.pid")
        if rpid:
            kill_tree(rpid)
        cpid = read_int(d / "child.pid")
        if cpid and pid_alive(cpid):
            kill_tree(cpid)
        if not (d / "exitcode").exists():
            (d / "killed").write_text(str(time.time()))
    print(line(info(a.name)))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="bg.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="sub", required=True)
    s = sub.add_parser("start")
    s.add_argument("name")
    s.add_argument("--cwd")
    s.add_argument("--shell", action="store_true")
    s.set_defaults(func=cmd_start)
    s = sub.add_parser("_run")
    s.add_argument("name")
    s.add_argument("--cwd", required=True)
    s.add_argument("--shell", action="store_true")
    s.set_defaults(func=cmd_run)
    s = sub.add_parser("status")
    s.add_argument("name", nargs="?")
    s.set_defaults(func=cmd_status)
    s = sub.add_parser("list")
    s.set_defaults(func=cmd_list)
    s = sub.add_parser("wait")
    s.add_argument("name")
    s.add_argument("--timeout", type=int, default=120)
    s.set_defaults(func=cmd_wait)
    s = sub.add_parser("tail")
    s.add_argument("name")
    s.add_argument("-n", type=int, default=20)
    s.set_defaults(func=cmd_tail)
    s = sub.add_parser("kill")
    s.add_argument("name")
    s.set_defaults(func=cmd_kill)
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        cmd, argv = argv[i + 1:], argv[:i]
    args = build_parser().parse_args(argv)
    args.cmd = cmd
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

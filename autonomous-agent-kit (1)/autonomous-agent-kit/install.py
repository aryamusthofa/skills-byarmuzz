#!/usr/bin/env python3
"""Author: Arya Musthofa Roja (ARMUZZ), Indonesia

install.py - pasang autorun-kit ke sebuah proyek untuk agent apa pun. Idempotent dan bisa dibatalkan.

  python install.py [--project DIR] [--agents auto|all|claude,cursor,...] [--claude-hook] [--claude-deny]
                    [--global-skill] [--dry-run] [--uninstall] [--list]

Yang dipasang:
  1. .autorun/  : script (autorun, gates, bg, diagnose, supervisor), template, PLAYBOOK.md  (selalu; netral-agent)
  2. pointer pendek ke PLAYBOOK di file aturan tiap agent (blok terkelola; isi file milikmu tidak disentuh)
  3. skill `autonomous-runner` untuk agent yang mendukung skill (claude, antigravity, opencode)
  4. opsional --claude-hook : Stop hook Claude Code (tidak berhenti selagi TODO terbuka), di .claude/settings.local.json
     opsional --claude-deny : daftar deny perintah berbahaya (best-effort) di .claude/settings.local.json
Agent tak dikenal: tempel isi adapters/generic/POINTER.md ke file aturannya, atau pakai prompt di PROMPT_TEMPLATE.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
SKILL = KIT / "skills" / "autonomous-runner"
POINTER = KIT / "adapters" / "generic" / "POINTER.md"
HOOK_SRC = KIT / "adapters" / "claude-code" / "stop_hook.py"
WORKFLOW_SRC = KIT / "adapters" / "antigravity" / "workflows" / "autorun.md"
BEGIN, END = "<!-- autorun-kit:begin -->", "<!-- autorun-kit:end -->"

AGENTS = {
    "generic": dict(detect=["AGENTS.md"], pointer="AGENTS.md",
                    note="AGENTS.md dibaca banyak agent (Codex, opencode, Cursor, Antigravity, Copilot agent, dll.)"),
    "claude": dict(detect=[".claude", "CLAUDE.md"], pointer="CLAUDE.md", skill=".claude/skills"),
    "antigravity": dict(detect=[".agent", ".agents"], pointer="AGENTS.md", skill=".agent/skills", workflow=".agent/workflows/autorun.md"),
    "opencode": dict(detect=[".opencode", "opencode.json", "opencode.jsonc"], pointer="AGENTS.md", skill=".opencode/skills",
                     note="izin semalaman: lihat adapters/opencode/opencode.json.example"),
    "codex": dict(detect=[".codex"], pointer="AGENTS.md"),
    "gemini": dict(detect=[".gemini", "GEMINI.md"], pointer="GEMINI.md"),
    "cursor": dict(detect=[".cursor", ".cursorrules"], pointer=".cursor/rules/autorun.mdc", mdc=True),
    "cline": dict(detect=[".clinerules"], pointer=".clinerules"),
    "copilot": dict(detect=[".github/copilot-instructions.md"], pointer=".github/copilot-instructions.md"),
    "aider": dict(detect=[".aider.conf.yml", ".aiderignore", "CONVENTIONS.md"], pointer="CONVENTIONS.md",
                  note="tambahkan `read: CONVENTIONS.md` di .aider.conf.yml (atau jalankan aider --read CONVENTIONS.md)"),
}
GLOBAL_SKILL = {"claude": "~/.claude/skills", "antigravity": "~/.gemini/antigravity/skills", "opencode": "~/.config/opencode/skills"}
DENY = ["Bash(git push*)", "Bash(git reset --hard*)", "Bash(git clean*)", "Bash(rm -rf*)", "Bash(rm -fr*)",
        "Bash(sudo *)", "Bash(chmod -R*)", "Read(./.env)", "Read(./.env.*)"]
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


class Inst:
    def __init__(self, project, dry):
        self.p = project
        self.dry = dry
        self.mf_path = project / ".autorun" / "install-manifest.json"
        self.mf = {"files": [], "blocks": [], "dirs": [], "gdirs": [], "json": []}
        if self.mf_path.exists():
            try:
                self.mf.update(json.loads(self.mf_path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass

    def say(self, msg):
        print(("[dry-run] " if self.dry else "") + msg)

    def remember(self, key, val):
        if val not in self.mf[key]:
            self.mf[key].append(val)

    def save(self):
        if self.dry:
            return
        self.mf_path.parent.mkdir(parents=True, exist_ok=True)
        self.mf_path.write_text(json.dumps(self.mf, indent=1), encoding="utf-8")

    # --- file milik kit (dibuat/ditimpa penuh)
    def own_file(self, rel, text):
        path = self.p / rel
        existed = path.exists()
        self.say(f"{'perbarui' if existed else 'buat'} {rel}")
        if not self.dry:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        if not existed:
            self.remember("files", rel)

    # --- blok terkelola di file milik user
    def block(self, rel, body):
        path = self.p / rel
        blk = f"{BEGIN}\n{body.rstrip()}\n{END}\n"
        if path.exists():
            txt = path.read_text(encoding="utf-8", errors="replace")
            if BEGIN in txt and END in txt:
                new = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", lambda m: blk, txt, flags=re.S)
                self.say(f"perbarui blok di {rel}")
            else:
                new = txt.rstrip("\n") + ("\n\n" if txt.strip() else "") + blk
                self.say(f"tambah blok di {rel} (isi lama tidak diubah)")
        else:
            new = blk
            self.say(f"buat {rel}")
            self.remember("files", rel)
        if not self.dry:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new, encoding="utf-8")
        self.remember("blocks", rel)

    def skill_dir(self, dest_root, key, label):
        dest = dest_root / "autonomous-runner"
        existed = dest.exists()
        self.say(f"{'perbarui' if existed else 'salin'} skill -> {label}")
        if not self.dry:
            shutil.copytree(SKILL, dest, dirs_exist_ok=True, ignore=IGNORE)
        if not existed:
            self.remember(key, str(dest) if key == "gdirs" else dest.relative_to(self.p).as_posix())


def merge_settings(inst, hook, deny):
    rel = ".claude/settings.local.json"
    path = inst.p / rel
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8") or "{}")
        except Exception:  # noqa: BLE001
            print(f"  ! {rel} bukan JSON valid: TIDAK diubah. Tambahkan manual dari adapters/claude-code/settings.example.json")
            return
    added = {"file": rel, "hook": None, "deny": []}
    if hook:
        cmd = f'"{sys.executable}" "${{CLAUDE_PROJECT_DIR}}/.autorun/stop_hook.py"'
        stops = data.setdefault("hooks", {}).setdefault("Stop", [])
        if not any("stop_hook.py" in h.get("command", "") for e in stops for h in e.get("hooks", [])):
            stops.append({"hooks": [{"type": "command", "command": cmd}]})
            added["hook"] = cmd
    if deny:
        cur = data.setdefault("permissions", {}).setdefault("deny", [])
        for d in DENY:
            if d not in cur:
                cur.append(d)
                added["deny"].append(d)
    inst.say(f"update {rel}: hook={'ya' if added['hook'] else 'sudah ada/tidak diminta'}, deny +{len(added['deny'])}")
    if not inst.dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        if added["hook"] or added["deny"]:
            inst.mf["json"].append(added)


def detect(project):
    found = [k for k, v in AGENTS.items() if any((project / d).exists() for d in v["detect"])]
    return found or ["generic"]


def uninstall(inst):
    mf = inst.mf
    for rel in mf["blocks"]:
        path = inst.p / rel
        if path.exists():
            txt = path.read_text(encoding="utf-8", errors="replace")
            new = re.sub(r"\n*" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", "\n", txt, flags=re.S).strip("\n")
            inst.say(f"hapus blok dari {rel}")
            if not inst.dry:
                if new.strip() or rel not in mf["files"]:
                    path.write_text(new + ("\n" if new else ""), encoding="utf-8")
                else:
                    path.unlink()
    for rel in mf["files"]:
        path = inst.p / rel
        if path.exists() and rel not in mf["blocks"]:
            inst.say(f"hapus {rel}")
            if not inst.dry:
                path.unlink()
    for rel in mf["dirs"]:
        inst.say(f"hapus folder {rel}")
        if not inst.dry:
            shutil.rmtree(inst.p / rel, ignore_errors=True)
    if not inst.dry:
        for rel in mf["dirs"]:
            for par in ((inst.p / rel).parent, (inst.p / rel).parent.parent):
                try:
                    par.rmdir()
                except OSError:
                    break
    for g in mf["gdirs"]:
        inst.say(f"hapus folder global {g}")
        if not inst.dry:
            shutil.rmtree(g, ignore_errors=True)
    for e in mf["json"]:
        path = inst.p / e["file"]
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if e.get("hook"):
            stops = data.get("hooks", {}).get("Stop", [])
            data["hooks"]["Stop"] = [s for s in stops if not any(h.get("command") == e["hook"] for h in s.get("hooks", []))]
            if not data["hooks"]["Stop"]:
                data["hooks"].pop("Stop")
            if not data["hooks"]:
                data.pop("hooks")
        for d in e.get("deny", []):
            lst = data.get("permissions", {}).get("deny", [])
            if d in lst:
                lst.remove(d)
        for k in ("permissions",):
            if k in data and not data[k].get("deny", True):
                data[k].pop("deny", None)
            if k in data and not data[k]:
                data.pop(k)
        inst.say(f"kembalikan {e['file']}")
        if not inst.dry:
            if data:
                path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            else:
                path.unlink()
    if not inst.dry:
        for parent in sorted({(inst.p / r).parent for r in mf["files"]}, key=lambda x: -len(x.parts)):
            try:
                parent.rmdir()
            except OSError:
                pass
        try:
            inst.mf_path.unlink()
        except OSError:
            pass
    print("Selesai. Folder .autorun/ (state/log/script) sengaja TIDAK dihapus; hapus manual bila sudah tidak perlu.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".")
    ap.add_argument("--agents", default="auto")
    ap.add_argument("--claude-hook", action="store_true")
    ap.add_argument("--claude-deny", action="store_true")
    ap.add_argument("--global-skill", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for k, v in AGENTS.items():
            print(f"  {k:<12} pointer={v['pointer']:<40} skill={v.get('skill', '-')}")
        return 0
    project = Path(a.project).resolve()
    if not project.is_dir():
        print(f"ERROR: folder proyek tidak ada: {project}")
        return 1
    inst = Inst(project, a.dry_run)
    if a.uninstall:
        uninstall(inst)
        return 0
    if not (SKILL / "SKILL.md").exists():
        print("ERROR: skills/autonomous-runner tidak ditemukan di sebelah install.py")
        return 1

    if a.agents == "auto":
        sel = detect(project)
    elif a.agents == "all":
        sel = list(AGENTS)
    else:
        sel = [x.strip() for x in a.agents.split(",") if x.strip()]
        bad = [x for x in sel if x not in AGENTS]
        if bad:
            print(f"ERROR: agent tidak dikenal: {', '.join(bad)}. Pilihan: {', '.join(AGENTS)}")
            return 1
    if "claude" in sel and (a.claude_hook or a.claude_deny):
        pass
    print(f"Proyek: {project}\nAgent  : {', '.join(sel)}" + (" (auto-detect)" if a.agents == "auto" else ""))

    # 1) .autorun/ + PLAYBOOK
    if a.dry_run:
        inst.say("siapkan .autorun/ (script, template, PLAYBOOK.md)")
    else:
        sys.path.insert(0, str(SKILL / "scripts"))
        import preflight  # noqa: WPS433
        created = preflight.init(project)
        print(f"  .autorun/ siap (file baru: {', '.join(created) if created else 'tidak ada'})")

    # 2) pointer + 3) skill + workflow
    pointer = POINTER.read_text(encoding="utf-8")
    done_ptr, notes = set(), []
    for k in sel:
        spec = AGENTS[k]
        rel = spec["pointer"]
        if rel not in done_ptr:
            done_ptr.add(rel)
            if spec.get("mdc"):
                inst.own_file(rel, f"---\ndescription: Mode AUTONOM (autorun-kit)\nalwaysApply: true\n---\n{pointer}")
            elif rel == ".clinerules" and (project / rel).is_dir():
                inst.own_file(".clinerules/autorun.md", pointer)
            else:
                inst.block(rel, pointer)
        if spec.get("skill"):
            inst.skill_dir(project / spec["skill"], "dirs", spec["skill"])
        if spec.get("workflow") and WORKFLOW_SRC.exists():
            inst.own_file(spec["workflow"], WORKFLOW_SRC.read_text(encoding="utf-8"))
        if a.global_skill and k in GLOBAL_SKILL:
            inst.skill_dir(Path(os.path.expanduser(GLOBAL_SKILL[k])), "gdirs", GLOBAL_SKILL[k])
        if spec.get("note"):
            notes.append(f"{k}: {spec['note']}")

    # 4) Claude Code hook / deny
    if a.claude_hook or a.claude_deny:
        if a.claude_hook:
            inst.own_file(".autorun/stop_hook.py", HOOK_SRC.read_text(encoding="utf-8"))
        merge_settings(inst, a.claude_hook, a.claude_deny)
    inst.save()

    print("\nSelesai. Langkah berikut:")
    print("  1) Tempel Prompt A0/A dari PROMPT_TEMPLATE.md ke agent-mu (isi TUJUAN + KRITERIA SELESAI terukur).")
    print("  2) Overnight lintas limit/crash: lihat supervisor.py + adapters/supervisor-presets.md.")
    for n in notes:
        print(f"  catatan {n}")
    if not (a.claude_hook or a.claude_deny) and "claude" in sel:
        print("  catatan claude: tambahkan --claude-hook agar Claude tidak berhenti selagi TODO terbuka; --claude-deny untuk daftar deny.")
    print("  Commit hasil install dulu (git add -A && git commit -m 'chore: autorun-kit') supaya diff tugas agent bersih.")
    print("  Batalkan semua: python install.py --uninstall --project <folder>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

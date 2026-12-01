"""Acceptance check for a downloaded copy of the repository, run through the public entry."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
SCRATCH = ROOT / ".scratch" / "delivery-tests"
GIT = shutil.which("git")
PUBLIC = [ROOT / "README.md", ROOT / "项目初始化.cmd", SOURCE, ROOT / "docs"]
WORKSTATION_PATH = re.compile(r"[A-Za-z]:[/\\]+(?:Users|AI_Workstation|AI_Cache)[/\\]+", re.IGNORECASE)


class DeliveryTests(unittest.TestCase):
    maxDiff = 4000

    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="case-", dir=SCRATCH)
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.home = self.base / "home"
        self.profile = self.home / ".claude"
        self.profile.mkdir(parents=True)
        temp = self.base / "tmp"
        temp.mkdir()
        allowed = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "PROCESSOR_ARCHITECTURE"}
        self.env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        system32 = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32"
        paths = [str(Path(sys.executable).parent), str(system32)]
        if GIT:
            paths.insert(0, str(Path(GIT).parent))
        self.env.update(
            PATH=os.pathsep.join(paths), HOME=str(self.home), USERPROFILE=str(self.home),
            APPDATA=str(self.home / "AppData/Roaming"), LOCALAPPDATA=str(self.home / "AppData/Local"),
            TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp), CLAUDE_CONFIG_DIR=str(self.profile),
            PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
            GCM_INTERACTIVE="Never", HTTP_PROXY="http://127.0.0.1:9",
            HTTPS_PROXY="http://127.0.0.1:9", ALL_PROXY="http://127.0.0.1:9", NO_PROXY="",
        )

    def run_cli(self, script, *args, cwd=None):
        result = subprocess.run(
            [sys.executable, "-B", str(script), *map(str, args)], cwd=cwd or self.base,
            env=self.env, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        return result.stdout

    def snapshot(self):
        result = {}
        for path in self.base.rglob("*"):
            key = path.relative_to(self.base).as_posix()
            result[key] = ("directory",) if path.is_dir() else (
                "file", hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns,
            )
        return result

    def test_public_files_contain_no_workstation_paths(self):
        files = []
        for item in PUBLIC:
            files += [p for p in item.rglob("*") if p.is_file() and "__pycache__" not in p.parts] if item.is_dir() else [item]
        self.assertTrue(files)
        for path in files:
            text = path.read_bytes().decode("utf-8", errors="replace")
            self.assertIsNone(WORKSTATION_PATH.search(text),
                              "Public file contains a workstation-specific path: " + str(path.relative_to(ROOT)))

    def test_stable_hook_from_a_downloaded_copy_survives_removing_the_download(self):
        self.assertIsNotNone(GIT, "Git is required for the isolated delivery lifecycle check")
        download = self.base / "different-location" / "project-init-main"
        shutil.copytree(SOURCE, download / "source", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        project = self.base / "project"
        project.mkdir()
        initialized = subprocess.run(
            [GIT, "init", "--quiet", "--template=", str(project)], env=self.env,
            capture_output=True, text=True, encoding="utf-8", timeout=15,
        )
        self.assertEqual(initialized.returncode, 0, initialized.stderr)
        entry = download / "source" / "projectinit.py"
        preview = json.loads(self.run_cli(entry, "prepare", "--project", project))
        self.run_cli(entry, "prepare", "--project", project, "--apply", "--plan-id", preview["plan_id"])
        status = json.loads(self.run_cli(entry, "status", "--project", project))
        Path(status["work_memory"]).write_bytes(b"# Paused delivery task\n\nDELIVERED_STABLE_CONTEXT\n")
        args = (
            "enroll", "--project", project, "--client", "claude", "--profile", self.profile,
            "--runtime-dir", self.base / "stable",
        )
        preview = json.loads(self.run_cli(entry, *args))
        self.run_cli(entry, *args, "--apply", "--plan-id", preview["plan_id"])
        config = json.loads((project / ".claude/settings.local.json").read_text(encoding="utf-8"))
        handler = config["hooks"]["SessionStart"][0]["hooks"][0]
        download.rename(download.with_name("download-removed"))
        self.assertFalse(download.exists())
        before = self.snapshot()
        result = subprocess.run(
            [handler["command"], *handler["args"]], cwd=project, env=self.env,
            input=json.dumps({"hook_event_name": "SessionStart", "cwd": str(project)}),
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("DELIVERED_STABLE_CONTEXT", context)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()

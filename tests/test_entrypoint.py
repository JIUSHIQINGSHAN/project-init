"""Exercise the public launcher using isolated projects and client profiles."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".scratch"
        scratch.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="entrypoint-", dir=scratch)
        self.root = Path(self.temporary.name)
        self.home = self.root / "home"
        self.home.mkdir()
        allowed = {"path", "systemroot", "windir", "comspec", "pathext", "systemdrive"}
        self.env = {k: v for k, v in os.environ.items() if k.lower() in allowed}
        self.env.update(
            HOME=str(self.home), USERPROFILE=str(self.home),
            LOCALAPPDATA=str(self.home / "Local"), APPDATA=str(self.home / "Roaming"),
            TEMP=str(self.root), TMP=str(self.root), PYTHONDONTWRITEBYTECODE="1",
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0", PYTHONUTF8="1",
        )
        self.project = self.root / "project"
        self.project.mkdir()
        result = subprocess.run(
            ["git", "init", "--quiet", "--template=", str(self.project)],
            env=self.env, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def tearDown(self):
        self.temporary.cleanup()

    def run_cli(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, "-B", str(SOURCE / "projectinit.py"), *map(str, args)],
            cwd=self.project, env=self.env, input=input_text,
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*") if path.is_file()
        }

    def test_menu_prepare_declined_leaves_project_and_profiles_unchanged(self):
        before = self.snapshot()
        result = self.run_cli(input_text=f"3\n{self.project}\nn\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertIn('"status": "preview"', result.stdout)
        self.assertIn("取消", result.stdout)

    def test_cli_exposes_selected_profile_and_drift_guard(self):
        before = self.snapshot()
        for action, required in (
            ("prepare", ("--review", "--plan-id")),
            ("enroll", ("--profile", "--runtime-dir", "--portable-reference", "--plan-id")),
            ("disable", ("--client", "--profile", "--plan-id")),
        ):
            with self.subTest(action=action):
                result = self.run_cli(action, "--help")
                self.assertEqual(result.returncode, 0, result.stderr)
                for option in required:
                    self.assertIn(option, result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_menu_enroll_declined_uses_explicit_profile_and_changes_nothing(self):
        before = self.snapshot()
        profile = self.home / "claude"
        runtime = self.root / "runtime"
        result = self.run_cli(input_text=f"4\n{self.project}\n1\n{profile}\n{runtime}\nn\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"status": "preview"', result.stdout)
        self.assertIn("取消", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_menu_prepare_confirmed_applies_the_displayed_plan(self):
        result = self.run_cli(input_text=f"3\n{self.project}\ny\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"status": "preview"', result.stdout)
        self.assertIn('"status": "prepared"', result.stdout)
        self.assertTrue((self.project / "docs/project/OVERVIEW.md").is_file())
        self.assertFalse((self.project / ".claude").exists())

    def test_failed_project_preview_never_requests_confirmation(self):
        initialized = subprocess.run(
            ["git", "init", "--bare", "--quiet", "--template=", str(self.home)],
            env=self.env, capture_output=True, timeout=10,
        )
        self.assertEqual(initialized.returncode, 0, initialized.stderr)
        before = self.snapshot()
        result = self.run_cli(input_text=f"3\n{self.home}\n\n")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertNotIn("确认写入以上范围", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_menu_disable_declined_then_confirmed_only_changes_selected_enrollment(self):
        profiles = {name: self.home / name for name in ("claude", "codex")}
        for client, profile in profiles.items():
            args = ("enroll", "--project", self.project, "--client", client,
                    "--profile", profile, "--runtime-dir", self.root / "runtime")
            preview = self.run_cli(*args)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            applied = self.run_cli(*args, "--apply", "--plan-id", json.loads(preview.stdout)["plan_id"])
            self.assertEqual(applied.returncode, 0, applied.stderr)
        before = self.snapshot()
        result = self.run_cli(input_text=f"5\n{self.project}\n2\n{profiles['codex']}\nn\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)
        result = self.run_cli(input_text=f"5\n{self.project}\n2\n{profiles['codex']}\ny\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        status = self.run_cli("status", "--project", self.project)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(json.loads(status.stdout)["clients"], ["claude"])

    def test_menu_cancel_followed_by_end_of_input_exits_cleanly(self):
        before = self.snapshot()
        result = self.run_cli(input_text=f"3\n{self.project}\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(os.name == "nt", "Windows CMD launcher")
    def test_cmd_launcher_success_does_not_display_failure(self):
        before = self.snapshot()
        env = dict(self.env)
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        result = subprocess.run(
            [env.get("COMSPEC", "cmd.exe"), "/d", "/c", "call", str(ROOT / "项目初始化.cmd")],
            cwd=self.project, env=env, input="0\n\n", capture_output=True,
            text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("项目初始化", result.stdout)
        self.assertNotIn("操作没有完成", result.stdout + result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_empty_tasks_are_read_only_and_do_not_resume_anything(self):
        before = self.snapshot()
        result = self.run_cli("tasks", "--project", self.project)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["tasks"], [])
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()

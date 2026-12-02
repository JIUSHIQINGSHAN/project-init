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

    def test_prepare_offers_deployment_handoff_without_executing_scripts(self):
        script = self.project / "deploy.py"
        script.write_text("from pathlib import Path\nPath('DEPLOYMENT_RAN').touch()\n", encoding="utf-8")
        before = self.snapshot()
        preview = self.run_cli("prepare", "--project", self.project)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        plan = json.loads(preview.stdout)
        deployment = self.project / "docs/project/DEPLOYMENT.md"
        self.assertIn(str(deployment), plan["would_create"])
        self.assertEqual(self.snapshot(), before)
        applied = self.run_cli("prepare", "--project", self.project, "--apply", "--plan-id", plan["plan_id"])
        self.assertEqual(applied.returncode, 0, applied.stderr)
        text = deployment.read_text(encoding="utf-8")
        overview = (self.project / "docs/project/OVERVIEW.md").read_text(encoding="utf-8")
        self.assertIn("[`docs/project/DEVELOPMENT.md`](DEVELOPMENT.md)", overview)
        for heading in ("脚本入口与用途", "前置条件", "部署步骤与影响", "验证方法", "回滚方法", "证据与未确认事项"):
            self.assertIn(heading, text)
        self.assertIn("待补充", text)
        self.assertIn("docs/project/DEPLOYMENT.md", (self.project / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertEqual(script.read_text(encoding="utf-8"),
                         "from pathlib import Path\nPath('DEPLOYMENT_RAN').touch()\n")
        self.assertFalse((self.project / "DEPLOYMENT_RAN").exists())
        before_context = self.snapshot()
        context = self.run_cli("context", "--project", self.project)
        self.assertEqual(context.returncode, 0, context.stderr)
        self.assertIn("docs/project/DEPLOYMENT.md", json.loads(context.stdout)["context"])
        self.assertEqual(self.snapshot(), before_context)

    def test_fresh_clone_reads_committed_deployment_guide_without_private_memory(self):
        preview = self.run_cli("prepare", "--project", self.project)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        applied = self.run_cli("prepare", "--project", self.project, "--apply",
                               "--plan-id", json.loads(preview.stdout)["plan_id"])
        self.assertEqual(applied.returncode, 0, applied.stderr)
        status = self.run_cli("status", "--project", self.project)
        self.assertEqual(status.returncode, 0, status.stderr)
        Path(json.loads(status.stdout)["work_memory"]).write_text("PRIVATE_WORKTREE_ONLY\n", encoding="utf-8")
        commands = (
            ["git", "add", "AGENTS.md", "docs/project"],
            ["git", "-c", "user.name=Entrypoint Test", "-c", "user.email=test@example.invalid",
             "-c", f"core.hooksPath={self.root / 'disabled-hooks'}", "commit", "--quiet", "-m", "Project handoff docs"],
            ["git", "clone", "--quiet", "--no-local", "--template=", str(self.project), str(self.root / "fresh-clone")],
        )
        for command in commands:
            result = subprocess.run(command, cwd=self.project, env=self.env, capture_output=True,
                                    text=True, encoding="utf-8", timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
        clone = self.root / "fresh-clone"
        self.assertTrue((clone / "docs/project/DEPLOYMENT.md").is_file())
        before_context = self.snapshot()
        context = self.run_cli("context", "--project", clone)
        self.assertEqual(context.returncode, 0, context.stderr)
        self.assertIn("docs/project/DEPLOYMENT.md", json.loads(context.stdout)["context"])
        self.assertNotIn("PRIVATE_WORKTREE_ONLY", context.stdout)
        clone_status = self.run_cli("status", "--project", clone)
        self.assertEqual(clone_status.returncode, 0, clone_status.stderr)
        record = json.loads(clone_status.stdout)
        self.assertFalse(record["memory_exists"])
        self.assertEqual(record["documentation"]["roles"]["deployment"], ["docs/project/DEPLOYMENT.md"])
        self.assertEqual(record["documentation"]["file_states"]["docs/project/DEPLOYMENT.md"], "skeleton")
        self.assertFalse(record["context_verified"])
        self.assertEqual(self.snapshot(), before_context)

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

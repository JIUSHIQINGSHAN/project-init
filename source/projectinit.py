#!/usr/bin/env python3
"""Memorable command-line entry point for project initialization (split from dev-suite b3d31a4)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PROJECT_TOOL = HERE / "project-memory.py"
CLIENTS = ("claude", "codex", "pi", "hermes")
CLIENT_SIDE = "https://github.com/JIUSHIQINGSHAN/dev-suite"


def project_path(value: str | None) -> str:
    return str(Path(value or Path.cwd()).expanduser().resolve())


def run_tool(script: Path, args: list[str]) -> int:
    return subprocess.run([sys.executable, "-B", str(script), *args], cwd=HERE).returncode


def preview_then_apply(script: Path, args: list[str]) -> int:
    result = subprocess.run(
        [sys.executable, "-B", str(script), *args], cwd=HERE,
        capture_output=True, text=True, encoding="utf-8",
    )
    if result.stdout:
        print(result.stdout, end="", flush=True)
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr, flush=True)
    if result.returncode:
        return result.returncode
    try:
        plan_id = json.loads(result.stdout)["plan_id"]
    except (ValueError, KeyError, TypeError):
        print("预览没有有效的变更指纹，已停止写入。", file=sys.stderr)
        return 2
    if not isinstance(plan_id, str) or not plan_id:
        print("预览没有有效的变更指纹，已停止写入。", file=sys.stderr)
        return 2
    try:
        confirmed = input("\n请核对预览。确认写入以上范围？输入 y 确认：").strip().lower() == "y"
    except EOFError:
        confirmed = False
    if not confirmed:
        print("已取消，未执行写入。")
        return 0
    return run_tool(script, [*args, "--plan-id", plan_id, "--apply"])


def add_lifecycle_options(command: argparse.ArgumentParser) -> None:
    mode = command.add_mutually_exclusive_group()
    mode.add_argument("--runtime-dir", help="持久运行文件的稳定安装目录；放在 project-init 文件夹外面")
    mode.add_argument("--portable-reference", action="store_true", help="明确引用当前文件夹；移动或删除后会失效")


def lifecycle_args(args) -> list[str]:
    if args.runtime_dir:
        return ["--runtime-dir", project_path(args.runtime_dir)]
    return ["--portable-reference"] if args.portable_reference else []


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="projectinit", description="项目初始化总入口。")
    commands = cli.add_subparsers(dest="action")
    for name in ("status", "context", "prepare", "tasks", "evidence"):
        command = commands.add_parser(name, help={"status": "查看项目状态", "context": "输出项目摘要", "prepare": "补齐项目资料（含部署交接）",
                                                  "tasks": "只读列出任务，不自动接续", "evidence": "只读查看验证历史及适用条件"}[name])
        command.add_argument("--project", help="项目目录；省略时使用当前目录")
        if name == "prepare":
            command.add_argument("--apply", action="store_true", help="确认后写入")
            command.add_argument("--review", help="有来源的资料映射和候选补丁 JSON")
            command.add_argument("--plan-id", help="预览返回的变更指纹")
    for name in ("enroll", "disable"):
        command = commands.add_parser(name, help="登记客户端项目入口" if name == "enroll" else "仅停用选定客户端配置与项目的接入")
        command.add_argument("--project", help="项目目录；省略时使用当前目录")
        command.add_argument("--client", choices=CLIENTS, required=True)
        command.add_argument("--profile", required=True, help="明确选择的客户端配置目录")
        command.add_argument("--apply", action="store_true", help="确认后写入")
        command.add_argument("--plan-id", help="预览返回的变更指纹")
        if name == "enroll":
            add_lifecycle_options(command)
            command.add_argument("--migrate-legacy", action="store_true", help="明确核对并迁移所选旧登记")
    hermes = commands.add_parser("launch-hermes", help="只读项目资料并启动一个 Hermes 子进程")
    hermes.add_argument("--project", help="项目目录；省略时使用当前目录")
    hermes.add_argument("--profile", required=True, help="明确选择的 Hermes 配置目录")
    hermes.add_argument("--prepare-only", action="store_true", help="兼容旧参数：只显示读取结果，不创建资料或启动")
    for name in ("task-update", "verify"):
        command = commands.add_parser(name, help="预览或更新指定任务" if name == "task-update" else "校验本地运行文件与钩子，另行保存证据")
        command.add_argument("--project", help="项目目录；省略时使用当前目录")
        command.add_argument("--apply", action="store_true", help="确认后写入选定记录")
        command.add_argument("--plan-id", help="预览返回的变更指纹")
        if name == "task-update":
            command.add_argument("--record", required=True, help="包含任务身份、期望版本和本次更新的 JSON")
        else:
            command.add_argument("--client", choices=CLIENTS, required=True)
            command.add_argument("--profile", required=True, help="明确选择的客户端配置目录")
    commands.add_parser("about", help="说明项目初始化的用途")
    return cli


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    args = parser().parse_args()
    if not args.action:
        return menu()
    if args.action == "about":
        print("项目初始化：项目说明、开发约定、任务清单、部署交接、工作记忆，以及 Claude Code、Codex、Pi、Hermes 的项目入口。")
        print("高频入口：projectinit status、projectinit context、projectinit prepare；Windows 可双击 项目初始化.cmd。")
        print("先预览；确认写入时携带 --apply 和预览返回的 --plan-id。")
        print("客户端组件盘点和基础技能在 dev-suite：" + CLIENT_SIDE)
        return 0
    forwarded = [args.action, "--project", project_path(args.project)]
    if args.action in {"prepare", "enroll", "disable", "task-update", "verify"}:
        if args.apply:
            forwarded.append("--apply")
        if args.plan_id:
            forwarded += ["--plan-id", args.plan_id]
    if args.action == "prepare" and args.review:
        forwarded += ["--review", project_path(args.review)]
    if args.action in {"enroll", "disable", "verify"}:
        forwarded += ["--client", args.client, "--profile", project_path(args.profile)]
    if args.action == "enroll":
        forwarded += lifecycle_args(args)
        if args.migrate_legacy:
            forwarded.append("--migrate-legacy")
    if args.action == "launch-hermes":
        forwarded += ["--profile", project_path(args.profile)]
    if args.action == "launch-hermes" and args.prepare_only:
        forwarded.append("--prepare-only")
    if args.action == "task-update":
        forwarded += ["--record", project_path(args.record)]
    return run_tool(PROJECT_TOOL, forwarded)


def choose_client() -> str | None:
    labels = {"claude": "Claude Code", "codex": "Codex", "pi": "Pi", "hermes": "Hermes"}
    print("\n" + "\n".join(f"{index}. {labels[client]}" for index, client in enumerate(CLIENTS, 1)))
    selected = input("选择客户端：").strip()
    return next((client for index, client in enumerate(CLIENTS, 1) if str(index) == selected), None)


def choose_profile() -> list[str] | None:
    value = input("本次客户端配置目录（须明确选择；回车取消）：").strip()
    if not value:
        print("已取消，未选择客户端配置。")
        return None
    return ["--profile", project_path(value)]


def choose_runtime() -> list[str] | None:
    value = input("稳定运行目录（放在 project-init 文件夹外面；输入 portable 直接引用本文件夹；回车取消）：").strip()
    if not value:
        print("已取消，未选择运行文件位置。")
        return None
    if value.lower() == "portable":
        print("已选择直接引用本文件夹；移动或删除本文件夹后接入会失效。")
        return ["--portable-reference"]
    return ["--runtime-dir", project_path(value)]


def pause_menu() -> None:
    try:
        input("\n操作结束。按回车关闭窗口……")
    except EOFError:
        pass


def menu() -> int:
    print("\n=== 项目初始化 ===")
    print("不用记命令，按数字选择：\n")
    print("1. 查看这个项目的进度")
    print("2. 读取项目记忆摘要")
    print("3. 给项目补齐项目资料（含部署交接）")
    print("4. 接入一个 AI 客户端")
    print("5. 停用一个客户端配置的项目接入")
    print("0. 退出")
    choice = input("\n请输入数字：").strip()
    if choice == "0":
        return 0
    if choice not in {"1", "2", "3", "4", "5"}:
        print("没有识别这个选择。")
        return 1
    project = input("项目目录（直接回车使用当前目录）：").strip() or str(Path.cwd())
    if choice == "1":
        code = run_tool(PROJECT_TOOL, ["status", "--project", project_path(project)])
    elif choice == "2":
        code = run_tool(PROJECT_TOOL, ["context", "--project", project_path(project)])
    elif choice == "3":
        code = preview_then_apply(PROJECT_TOOL, ["prepare", "--project", project_path(project)])
    else:
        client = choose_client()
        if not client:
            print("没有识别这个选择。")
            return 1
        profile = choose_profile()
        if profile is None:
            return 0
        action = "enroll" if choice == "4" else "disable"
        forwarded = [action, "--project", project_path(project), "--client", client, *profile]
        if choice == "4":
            runtime = choose_runtime()
            if runtime is None:
                return 0
            forwarded += runtime
        code = preview_then_apply(PROJECT_TOOL, forwarded)
    pause_menu()
    return code


if __name__ == "__main__":
    raise SystemExit(main())

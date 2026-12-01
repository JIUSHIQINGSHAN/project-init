"""Client profile locations and instance identities used by the project tool.

Copied verbatim from dev-suite source/client_adapters.py at b3d31a4
(Adapter, ADAPTERS, default_profile, profile_paths, instance_id).
dev-suite keeps the same rules for component inventory. Neither repository's
tests can see the other copy, so change both files together; a mismatch makes
project enrollments and dev-suite inventory disagree about the same profile.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path


@dataclass(frozen=True)
class Adapter:
    config_name: str | None
    kind: str | None
    key: str | None
    skills: bool
    project_config: str | None = None
    component_write: bool = False


ADAPTERS = {
    "claude": Adapter(".claude.json", "json", "mcpServers", True, ".mcp.json", True),
    "codex": Adapter("config.toml", "toml", "mcp_servers", True, ".codex/config.toml", True),
    "hermes": Adapter("config.yaml", "yaml", "mcp_servers", True, None, True),
    "pi": Adapter("mcp.json", "json", "mcpServers", True, None, True),
    "dsh": Adapter(None, None, None, True),
    "workbuddy": Adapter(None, None, None, False),
    "zcode": Adapter(None, None, None, False),
}


def default_profile(client: str) -> Path:
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    options = {
        "claude": ("CLAUDE_CONFIG_DIR", home / ".claude"),
        "codex": ("CODEX_HOME", home / ".codex"),
        "hermes": ("HERMES_HOME", Path(os.environ["LOCALAPPDATA"]) / "hermes"
                   if os.name == "nt" and "LOCALAPPDATA" in os.environ else home / ".hermes"),
        "pi": ("PI_CODING_AGENT_DIR", home / ".pi" / "agent"),
        "dsh": ("DSH_HOME", home / ".dsh"),
        "workbuddy": ("WORKBUDDY_PROFILE_DIR", home / ".workbuddy"),
        "zcode": ("ZCODE_PROFILE_DIR", home / ".zcode"),
    }
    variable, fallback = options[client]
    return Path(os.environ.get(variable) or fallback).expanduser().resolve()


def profile_paths(client: str, profile: Path) -> dict:
    adapter = ADAPTERS[client]
    profile = profile.expanduser().resolve()
    config = profile / adapter.config_name if adapter.config_name else None
    # Claude's default user MCP file sits beside its default settings directory.
    home = Path(os.environ.get("USERPROFILE") or Path.home()).resolve()
    if client == "claude" and profile == home / ".claude":
        config = home / ".claude.json"
    skills = profile / "skills" if adapter.skills else None
    if client == "codex":
        skills = home / ".agents" / "skills"
    return {"config": config, "skills": skills,
            "kind": adapter.kind, "key": adapter.key}


def instance_id(client: str, profile: Path) -> str:
    normalized = os.path.normcase(str(profile.expanduser().resolve()))
    return client + ":" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]

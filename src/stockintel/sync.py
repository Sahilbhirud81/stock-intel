"""Two-way sync through Git: commit local changes, pull the other machine's, push ours.

Refuses to push while the remote repository is publicly readable, because the repo holds
personal portfolio data.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git_exe() -> str:
    found = shutil.which("git")
    if found:
        return found
    fallback = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd" / "git.exe"
    if fallback.exists():
        return str(fallback)
    raise RuntimeError("Git is not installed or not found.")


def git(*args: str, check: bool = True, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env_extra or {})}
    return subprocess.run([git_exe(), "-C", str(ROOT), *args], capture_output=True, text=True,
                          check=check, env=env)


def remote_is_public() -> bool:
    """True when the remote can be read with no credentials at all."""
    url = git("remote", "get-url", "origin").stdout.strip()
    probe = git("-c", "credential.helper=", "ls-remote", url, check=False,
                env_extra={"GCM_INTERACTIVE": "never"})
    return probe.returncode == 0


def sync(message: str = "Sync") -> str:
    if remote_is_public():
        return ("REFUSED: the GitHub repository is public. Make it private first "
                "(repo Settings > General > Danger Zone > Change visibility), then run sync again.")
    steps = []
    git("add", "-A")
    if git("status", "--porcelain").stdout.strip():
        git("commit", "-q", "-m", message)
        steps.append("committed local changes")
    pull = git("pull", "--rebase", "origin", "main", check=False)
    if pull.returncode != 0:
        git("rebase", "--abort", check=False)
        return ("CONFLICT: both machines changed the same data. Nothing was overwritten.\n"
                + pull.stdout + pull.stderr)
    steps.append("pulled")
    push = git("push", "origin", "main", check=False)
    if push.returncode != 0:
        return "PUSH FAILED:\n" + push.stderr
    steps.append("pushed")
    return "OK: " + ", ".join(steps)

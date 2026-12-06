"""Last-resort local CLI fallbacks after Codex: Antigravity (agy) and Claude Haiku."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

AGY_SCRIPT = Path.home() / ".claude" / "skills" / "delegate-implementation" / "scripts" / "agy-headless.ps1"
_QUOTA_EXIT = 3  # agy-headless.ps1: 3 = out of quota
_disabled: dict[str, str] = {}


def _flag(name: str) -> bool:
    return os.environ.get(name, "1").strip().lower() not in ("0", "false", "off", "no", "")


def is_disabled(kind: str) -> bool:
    return kind in _disabled


def disabled_reason(kind: str) -> str:
    return _disabled.get(kind, "")


def reset_disabled() -> None:
    _disabled.clear()


def agy_enabled() -> bool:
    return _flag("NEWSVAULT_AGY_FALLBACK") and "agy" not in _disabled


def haiku_enabled() -> bool:
    return _flag("NEWSVAULT_HAIKU_FALLBACK") and "haiku" not in _disabled


def haiku_model() -> str:
    return os.environ.get("HAIKU_MODEL", "claude-haiku-5-5")


def agy_usable() -> bool:
    return agy_enabled() and AGY_SCRIPT.is_file() and shutil.which("powershell") is not None


def haiku_usable() -> bool:
    return haiku_enabled() and shutil.which("claude") is not None


def agy_fallback(prompt: str, timeout: int = 300) -> str | None:
    """Run agy headless (sandboxed) and return its output text, or None on failure."""
    if not agy_usable():
        return None
    prompt_path = out_path = None
    try:
        fd, name = tempfile.mkstemp(prefix="newsvault-agy-in-", suffix=".md")
        os.close(fd)
        prompt_path = Path(name)
        prompt_path.write_text(prompt, encoding="utf-8")
        fd, name = tempfile.mkstemp(prefix="newsvault-agy-out-", suffix=".txt")
        os.close(fd)
        out_path = Path(name)
        out_path.unlink(missing_ok=True)
        repo_root = Path(__file__).resolve().parents[1]
        command = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(AGY_SCRIPT),
            "-PromptFile", str(prompt_path), "-Cd", str(repo_root), "-OutFile", str(out_path),
            "-TimeoutSec", str(timeout), "-Sandbox",
        ]
        try:
            completed = subprocess.run(command, capture_output=True, timeout=timeout + 60)
        except (subprocess.TimeoutExpired, OSError) as exc:
            logger.warning("[agy-fallback] cannot run agy: %s", exc)
            return None
        if completed.returncode == _QUOTA_EXIT:
            _disabled["agy"] = "agy out of quota"
            logger.warning("[agy-fallback] quota exhausted; disabled for this process")
            return None
        if completed.returncode != 0:
            tail = completed.stderr.decode("utf-8", errors="replace").strip()[-400:]
            logger.warning("[agy-fallback] agy exit %s: %s", completed.returncode, tail)
            return None
        if not out_path.is_file():
            logger.warning("[agy-fallback] agy produced no output file")
            return None
        text = out_path.read_text(encoding="utf-8", errors="replace").strip()
        return text or None
    except OSError as exc:
        logger.warning("[agy-fallback] io error: %s", exc)
        return None
    finally:
        for p in (prompt_path, out_path):
            if p:
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass


def haiku_fallback(prompt: str, timeout: int = 300) -> str | None:
    """Run Claude Haiku via `claude -p` with tools off; return text or None."""
    if not haiku_usable():
        return None
    command = [shutil.which("claude") or "claude", "-p", "--model", haiku_model(),
               "--output-format", "text", "--tools", ""]
    try:
        completed = subprocess.run(
            command, input=prompt.encode("utf-8"), capture_output=True, timeout=timeout,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        logger.warning("[haiku-fallback] cannot run claude: %s", exc)
        return None
    if completed.returncode != 0:
        combined = (completed.stderr + completed.stdout).decode("utf-8", errors="replace")
        logger.warning("[haiku-fallback] exit %s: %s", completed.returncode, combined.strip()[-400:])
        if "limit" in combined.lower():
            _disabled["haiku"] = "haiku usage limit"
            logger.warning("[haiku-fallback] usage limit; disabled for this process")
        return None
    text = completed.stdout.decode("utf-8", errors="replace").strip()
    return text or None

"""
Standalone CLO Tracked-File Security & Forbidden Artifact Scanner.

Inspects Git-tracked files (`git ls-files -z`) for forbidden environment/key
files, generated artifacts, and high-confidence real credential patterns.

Limitations:
- Pattern-based static scanner; cannot detect arbitrary high-entropy secrets,
  obfuscated/encrypted credentials, or secrets in Git commit history.
- Inspects tracked files only (untracked local files remain excluded by design).
- Does not verify live service authentication or external integration security.
- Never prints matched secret values to stdout/stderr (reports file path,
  line number, and pattern category only).
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
from typing import Iterable, List, Optional, Sequence, Tuple

FORBIDDEN_DIR_SEGMENTS = {
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    ".git",
}

FORBIDDEN_SUFFIXES = {".pem", ".key", ".token", ".cred"}

BINARY_SUFFIXES = {".png", ".svg", ".ico", ".jpg", ".jpeg", ".gif", ".webp", ".woff", ".woff2"}

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}(?![A-Z0-9])")),
    ("github_classic_token", re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{30,}")),
    ("github_fine_grained_pat", re.compile(r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,}")),
    ("google_api_key", re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])")),
    ("slack_token", re.compile(r"(?<![A-Za-z0-9-])xox[baprs]-[0-9A-Za-z-]{10,}")),
    ("openai_or_stripe_key", re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9]{24,}")),
    ("embedded_url_credentials", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@[^/\s]+")),
)

# Narrow, explicitly approved documentation placeholders for embedded URL syntax
ALLOWED_URL_CREDENTIAL_PLACEHOLDERS = (
    "user:pass@",
    "<user>:<pass>@",
    "username:password@",
)


def is_forbidden_path(rel_path: str) -> Optional[str]:
    """Returns a reason string if the tracked relative path is forbidden, else None."""
    normalized = rel_path.replace("\\", "/")
    parts = pathlib.PurePosixPath(normalized).parts
    if not parts:
        return None

    for seg in parts[:-1]:
        if seg in FORBIDDEN_DIR_SEGMENTS:
            return f"forbidden directory segment '{seg}'"

    name = parts[-1]
    if name in FORBIDDEN_DIR_SEGMENTS:
        return f"forbidden path '{name}'"

    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return f"forbidden environment file '{name}'"

    suffix = pathlib.PurePosixPath(name).suffix.lower()
    if suffix in FORBIDDEN_SUFFIXES:
        return f"forbidden key/credential extension '{suffix}'"

    return None


def scan_text_lines(rel_path: str, text: str) -> List[str]:
    """Scans file text line by line; never includes matched secret values in output."""
    findings: List[str] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            if label == "embedded_url_credentials":
                matched_text = match.group(0).lower()
                if any(ph in matched_text for ph in ALLOWED_URL_CREDENTIAL_PLACEHOLDERS):
                    continue
            findings.append(f"SECRET [{label}] detected in {rel_path}:{line_no}")
    return findings


def get_tracked_files(repo_root: pathlib.Path) -> List[str]:
    """Lists tracked repository files via `git ls-files -z`; fails loudly on error."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git ls-files failed (exit {proc.returncode}): {err}")
    raw = proc.stdout.decode("utf-8", errors="strict")
    return [p for p in raw.split("\0") if p]


def scan_paths(repo_root: pathlib.Path, rel_paths: Iterable[str]) -> List[str]:
    """Scans the given relative paths under repo_root and returns all findings."""
    findings: List[str] = []
    for rel_path in rel_paths:
        path_reason = is_forbidden_path(rel_path)
        if path_reason:
            findings.append(f"FORBIDDEN_PATH ({path_reason}): {rel_path}")
            continue

        full_path = repo_root / rel_path
        if not full_path.is_file():
            continue

        if full_path.suffix.lower() in BINARY_SUFFIXES:
            continue

        text = full_path.read_text(encoding="utf-8", errors="ignore")
        findings.extend(scan_text_lines(rel_path, text))
    return findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan Git-tracked files for forbidden artifacts and secrets.")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path("."), help="Repository root path")
    args = parser.parse_args(argv)

    repo_root = args.root.resolve()
    try:
        tracked = get_tracked_files(repo_root)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if not tracked:
        print("ERROR: git ls-files returned 0 tracked files.", file=sys.stderr)
        return 2

    findings = scan_paths(repo_root, tracked)
    if findings:
        print(f"Security scan FAILED with {len(findings)} finding(s):", file=sys.stderr)
        for item in findings:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"Security scan PASSED ({len(tracked)} tracked files checked, 0 issues).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

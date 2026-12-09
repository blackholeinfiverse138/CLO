"""Positive and negative unit tests for scripts/security_scan.py."""

from __future__ import annotations

import pathlib

from scripts.security_scan import is_forbidden_path, scan_paths, scan_text_lines


def test_allows_env_example_and_normal_files() -> None:
    assert is_forbidden_path(".env.example") is None
    assert is_forbidden_path("clo/config.py") is None
    assert is_forbidden_path("clo/runtime/api.py") is None
    assert is_forbidden_path("docs/clo/LEGAL_CORPUS_MANIFEST.md") is None


def test_blocks_forbidden_env_and_key_paths() -> None:
    blocked = [
        ".env",
        "app/.env",
        ".env.local",
        "app/.env.production",
        "certs/server.pem",
        "secrets/id_rsa.key",
        "auth/service.token",
        "auth/service.cred",
        "app/node_modules/pkg/index.js",
        "app/dist/index.html",
        "clo/__pycache__/api.cpython-312.pyc",
        ".pytest_cache/README.md",
        "sub/.git/config",
    ]
    for path in blocked:
        assert is_forbidden_path(path) is not None, f"Expected forbidden path to be flagged: {path}"


def test_detects_real_credential_patterns_without_printing_values() -> None:
    samples = [
        ("private_key", "-----BEGIN RSA" + " PRIVATE KEY-----\nMIIEowIBAAK"),
        ("aws_access_key", "aws_id = 'AKIA" + "IOSFODNN7EXAMPLE'"),
        ("github_classic_token", "tok = 'ghp_" + "A" * 36 + "'"),
        ("github_fine_grained_pat", "pat = 'github_pat_" + "11ABCDEFG_" + "x" * 20 + "'"),
        ("google_api_key", "gkey = 'AIza" + "SyB1234567890abcdefGHIJKLMN01234567'"),
        ("slack_token", "slack = 'xoxb-" + "1234567890-abcdef123456'"),
        ("openai_or_stripe_key", "key = 'sk-" + "aB3dE6gH9jK2mN5pQ8rS1tU4vW7'"),
        ("embedded_url_credentials", "url = 'https://admin" + ":s3cr3tPass@" + "db.example.com/app'"),
    ]
    for expected_label, secret_sample in samples:
        findings = scan_text_lines("synthetic.txt", secret_sample)
        assert len(findings) == 1, f"Expected 1 finding for {expected_label}, got {findings}"
        assert f"SECRET [{expected_label}]" in findings[0]
        # Verify the actual secret value is NEVER leaked in the finding output
        assert secret_sample.splitlines()[0] not in findings[0]
        assert "s3cr3tPass" not in findings[0]


def test_allows_safe_urls_and_documented_placeholders() -> None:
    safe_text = "\n".join(
        [
            "MASTERDB=http://163.128.209.18:30308",
            "MDU=https://parakosha.blackholeinfiverse.com",
            "example_doc=https://user:pass@example.com/resource",
        ]
    )
    assert scan_text_lines("docs/example.md", safe_text) == []


def test_scan_paths_flags_tmp_fixture_and_passes_clean_fixture(tmp_path: pathlib.Path) -> None:
    clean_file = tmp_path / "clean.txt"
    clean_file.write_text("VITE_MASTERDB_BASE_URL=http://163.128.209.18:30308\n", encoding="utf-8")
    assert scan_paths(tmp_path, ["clean.txt"]) == []

    bad_env = tmp_path / ".env.staging"
    bad_env.write_text("FOO=bar\n", encoding="utf-8")
    bad_secret = tmp_path / "leak.py"
    bad_secret.write_text("TOKEN = 'github_pat_" + "z" * 30 + "'\n", encoding="utf-8")

    findings = scan_paths(tmp_path, [".env.staging", "leak.py"])
    assert len(findings) == 2
    assert any("FORBIDDEN_PATH" in f and ".env.staging" in f for f in findings)
    assert any("SECRET [github_fine_grained_pat]" in f and "leak.py:1" in f for f in findings)

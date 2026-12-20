#!/usr/bin/env python3
"""
tests/cloud/scan_secrets.py — Pemindai Kredensial Arsip & Riwayat Git (T-SEC-04, Tabel F.2)

Memeriksa baik berkas kerja saat ini maupun seluruh riwayat commit (`git log -p`)
terhadap pola kata sandi, token, kunci privat, dan berkas sertifikat/kunci lokal.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

FORBIDDEN_FILENAMES = {
    ".env",
    "passwd",
}
FORBIDDEN_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".crt"}

PATTERNS = [
    ("private_key_header", re.compile(r"BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY")),
    (
        "hardcoded_secret",
        re.compile(
            r"(?i)(?:password|passwd|api_key|secret_key|access_token|auth_token)\s*[:=]\s*['\"](?!<|placeholder|contoh|dummy|your_)[^'\"]{6,}['\"]"
        ),
    ),
    ("github_pat", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

IGNORE_DIRS = {".git", "__pycache__", "target", ".venv", "venv", "node_modules"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".zip", ".db", ".bin", ".pyc", ".elf"}


def scan_text(source: str, text: str) -> list[str]:
    findings = []
    for name, pat in PATTERNS:
        for m in pat.finditer(text):
            line_preview = m.group(0)[:40]
            findings.append(f"[{name}] {source}: {line_preview}...")
    return findings


def scan_working_tree(root: Path) -> list[str]:
    findings = []
    for fp in root.rglob("*"):
        if not fp.is_file():
            continue
        if any(part in IGNORE_DIRS for part in fp.parts):
            continue
        rel = fp.relative_to(root).as_posix()
        if fp.name in FORBIDDEN_FILENAMES:
            findings.append(f"[forbidden_file] {rel}")
            continue
        if fp.suffix.lower() in FORBIDDEN_SUFFIXES:
            findings.append(f"[forbidden_ext] {rel}")
            continue
        if fp.suffix.lower() in BINARY_SUFFIXES:
            continue
        text = fp.read_text(encoding="utf-8", errors="ignore")
        findings.extend(scan_text(rel, text))
    return findings


def scan_git_history(root: Path) -> list[str]:
    findings = []
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "--all", "-p", "--no-color", "--no-textconv"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            check=True,
        )
    except Exception as exc:
        return [f"[git_log_error] gagal membaca riwayat commit: {exc}"]

    current_commit = "unknown"
    for line in proc.stdout.splitlines():
        if line.startswith("commit "):
            current_commit = line.split()[1][:12]
        elif line.startswith("+") and not line.startswith("+++"):
            content = line[1:]
            for name, pat in PATTERNS:
                if pat.search(content):
                    findings.append(f"[{name}] commit {current_commit}: baris terdeteksi")
    return findings


def main():
    p = argparse.ArgumentParser(description="Pemindai kredensial file & riwayat commit (T-SEC-04)")
    p.add_argument("--skip-history", action="store_true", help="Hanya pindai berkas kerja saat ini")
    args = p.parse_args()

    tree_hits = scan_working_tree(ROOT)
    hist_hits = [] if args.skip_history else scan_git_history(ROOT)
    all_hits = tree_hits + hist_hits

    if all_hits:
        print(f"[GAGAL] Ditemukan {len(all_hits)} indikasi kredensial/berkas sensitif:")
        for h in all_hits:
            print("  -", h)
        sys.exit(1)

    scope = "berkas kerja" if args.skip_history else "berkas kerja dan seluruh riwayat commit git"
    print(f"[LULUS] T-SEC-04: Tidak ditemukan pola kredensial atau berkas sensitif pada {scope}.")


if __name__ == "__main__":
    main()

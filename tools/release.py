"""Publish a new game version: push main, then tag it so GitHub Actions builds and releases the installers.

    python tools/release.py 0.3.0            # tag v0.3.0 and push (Windows + macOS installers appear in Releases)
    python tools/release.py 0.3.0 --dry-run  # only check and show what would run

Commit your work first: the release is built from the last pushed commit on main.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/dwifauzan/Tandur-Grafika-Computer-"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def fail(message: str) -> None:
    sys.exit(f"release: {message}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tag and push a new Tandur version.")
    parser.add_argument("version", help="new version, e.g. 0.3.0")
    parser.add_argument("--dry-run", action="store_true", help="check everything but push nothing")
    args = parser.parse_args()

    version = args.version.removeprefix("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"version must look like 0.3.0, got {args.version!r}")
    tag = f"v{version}"

    if git("branch", "--show-current") != "main":
        fail("switch to the main branch first")
    if git("status", "--porcelain"):
        fail("you have uncommitted changes; commit or stash them first")
    git("fetch", "--tags", "origin")
    if tag in git("tag", "--list").split():
        fail(f"{tag} already exists; pick a newer version (latest: {latest_tag()})")
    if git("rev-list", "--count", "main..origin/main") != "0":
        fail("origin/main has commits you don't have; run `git pull` first")

    print(f"Releasing {tag} (previous: {latest_tag()}) from {git('log', '-1', '--format=%h %s')}")
    commands = [["git", "push", "origin", "main"],
                ["git", "tag", "-a", tag, "-m", f"Tandur {tag}"],
                ["git", "push", "origin", tag]]
    for command in commands:
        print("  $", " ".join(command))
        if not args.dry_run:
            subprocess.run(command, cwd=ROOT, check=True)
    if args.dry_run:
        print("Dry run: nothing was pushed.")
    else:
        print(f"Done. GitHub is building the installers (about 10 minutes):\n  {REPO}/actions\n  {REPO}/releases/tag/{tag}")


def latest_tag() -> str:
    tags = git("tag", "--list", "v*", "--sort=-v:refname").split()
    return tags[0] if tags else "none"


if __name__ == "__main__":
    main()

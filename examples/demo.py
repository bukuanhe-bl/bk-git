"""Produce a repeatable review exercise using an isolated, disposable repository."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def demo(output: Path) -> None:
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)

        def git(*args):
            subprocess.run(["git", *args], cwd=repo, check=True, env=env)

        def put(path: str, value: str) -> None:
            file = repo / path
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(value.encode())

        git("init", "-q", "-b", "main")
        git("config", "core.autocrlf", "false")
        put("src/shipping.py", "def shipping(total):\n    return 0 if total > 50 else 5\n")
        put("tests/test_shipping.py", "from src.shipping import shipping\n\n"
            "def test_fee():\n    assert shipping(49) == 5\n    assert shipping(51) == 0\n")
        git("add", "-f", ".")
        git("-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit",
            "-qm", "Example base", "--no-gpg-sign")
        put("src/shipping.py", "def shipping(total):\n    return 0 if total >= 50 else 5\n")
        put("docs/运费.md", "Orders of 50 or more ship free.\n")
        put(".env.local", "SAMPLE=offline\n")
        put("assets/banner.bin", "\x00example")
        put("notes.txt", "A long note that would crowd out the change.\n" * 40)
        git("add", "-f", ".")
        put("src/shipping.py", "unstaged text should never appear\n")
        command = [sys.executable, "-m", "bk_git", "--repo", str(repo),
                   "--focus", "src/*", "--max-bytes", "1600"]
        packet = str(output / "review.md")
        subprocess.run([*command, "-o", packet, "--html", str(output / "review.html"),
                        "--report", str(output / "review.json")], check=True, cwd=PROJECT, env=env)
        subprocess.run([*command, "--check", packet], check=True, cwd=PROJECT, env=env)
    print("Open", output / "review.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    demo(args.output_dir or Path(tempfile.mkdtemp(prefix="bk-git-demo-")))

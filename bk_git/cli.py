"""Command line interface. Markdown goes to stdout unless a file is requested."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .pack import Packet, build, summary
from .repository import Repository, ReviewError


def arguments() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="bk-git", description="Build a local Git review packet with a hard UTF-8 byte limit.",
        epilog="Default: HEAD to index. --base alone: that commit to HEAD. "
               "Use --staged to compare a custom base to the index.",
        allow_abbrev=False,
    )
    cli.add_argument("--version", action="version", version="%(prog)s " + __version__)
    cli.add_argument("--repo", type=Path, default=Path("."), help="local Git directory")
    cli.add_argument("--base", metavar="REF", help="left commit, default HEAD")
    target = cli.add_mutually_exclusive_group()
    target.add_argument("--head", metavar="REF", help="right commit, e.g. a branch or tag")
    target.add_argument("--staged", action="store_true", help="read right side from the index")
    cli.add_argument("--max-bytes", type=int, default=24000, help="Markdown cap (default 24000)")
    cli.add_argument("--focus", action="append", default=[], metavar="GLOB",
                     help="prioritize matching changes, repeatable")
    cli.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                     help="withhold matching paths and content, repeatable")
    cli.add_argument("--no-tests", action="store_true", help="disable companion tests")
    cli.add_argument("--fail-on-skip", action="store_true",
                     help="exit 3 if a changed file was left out")
    output = cli.add_mutually_exclusive_group()
    output.add_argument("-o", "--output", type=Path, metavar="FILE", help="save Markdown")
    output.add_argument("--check", type=Path, metavar="FILE",
                        help="compare an existing packet to a fresh build, no writes")
    cli.add_argument("--report", type=Path, metavar="FILE", help="save decision JSON")
    cli.add_argument("--html", type=Path, metavar="FILE", help="save standalone local preview")
    return cli


def preview(packet: Packet) -> bytes:
    layout = Path(__file__).with_name("preview.html").read_text(encoding="utf-8")
    data = packet.report()
    data["text"] = packet.markdown.decode("utf-8")
    payload = json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")
    return layout.replace("/*PACKET*/null", payload).encode()


def write_new(outputs: dict[Path, bytes]) -> None:
    # Exclusive creation avoids clobbering a source file or following a leaf symlink.
    for path in outputs:
        if path.exists() or path.is_symlink() or not path.parent.is_dir():
            raise ReviewError("Choose new output paths in existing directories.")
    for path, content in outputs.items():
        with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
            stream.write(content)


def main(argv: list[str] | None = None) -> int:
    cli = arguments()
    args = cli.parse_args(argv)
    if args.check and (args.html or args.report):
        cli.error("--check cannot write reports or previews")
    try:
        paths = [p.resolve() for p in (args.output, args.report, args.html) if p]
        if len(set(paths)) != len(paths):
            raise ReviewError("Each output requires a distinct path.")
        repo = Repository(args.repo)
        base = repo.tree(args.base) if args.base is not None else repo.default_base()
        use_index = args.staged or (args.head is None and args.base is None)
        target = repo.index() if use_index else repo.tree(args.head or "HEAD")
        packet = build(repo, base, target, budget=args.max_bytes,
                       focus=tuple(args.focus), exclude=tuple(args.exclude),
                       tests=not args.no_tests)
        print(summary(packet), file=sys.stderr)
        if args.check:
            with args.check.open("rb") as stream:
                if stream.read(len(packet.markdown) + 1) != packet.markdown:
                    print("Packet differs. Check the inputs, settings or saved bytes.", file=sys.stderr)
                    return 1
            print("Packet matches.", file=sys.stderr)
        else:
            files = {}
            if args.output:
                files[args.output] = packet.markdown
            if args.report:
                files[args.report] = (json.dumps(packet.report(), indent=2) + "\n").encode()
            if args.html:
                files[args.html] = preview(packet)
            write_new(files)
            if not args.output and not args.html:
                sys.stdout.buffer.write(packet.markdown)
        return 3 if args.fail_on_skip and packet.skipped else 0
    except ReviewError as exc:
        print(f"bk-git: {exc}", file=sys.stderr)
        return 2
    except (OSError, RuntimeError) as exc:
        print(f"bk-git: I/O error ({type(exc).__name__}). Check paths and access.", file=sys.stderr)
        return 2

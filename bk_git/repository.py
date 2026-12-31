"""Read immutable Git blobs. No worktree reads, checkout, or temporary commits."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class ReviewError(Exception):
    """An actionable diagnostic that may safely be printed on stderr."""


@dataclass(frozen=True)
class Entry:
    mode: str
    oid: str


Tree = dict[bytes, Entry]


class Repository:
    def __init__(self, directory: Path):
        self.directory = directory
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
                        GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
        self.git = ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false"]
        self.run("rev-parse", "--git-dir")

    def _invoke(self, *args: str, data: bytes = b"") -> subprocess.CompletedProcess:
        try:
            result = subprocess.run(
                [*self.git, *args], cwd=self.directory, input=data,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=self.env, timeout=60, check=False,
            )
        except FileNotFoundError as exc:
            raise ReviewError("Check the repository directory and Git installation.") from exc
        except subprocess.TimeoutExpired as exc:
            raise ReviewError(f"Git {args[0]} timed out.") from exc
        return result

    def run(self, *args: str, data: bytes = b"") -> bytes:
        result = self._invoke(*args, data=data)
        if result.returncode:
            raise ReviewError(f"Git {args[0]} failed. Check the local repository and refs.")
        return result.stdout

    def default_base(self) -> Tree:
        head = self._invoke("symbolic-ref", "-q", "HEAD")
        if head.returncode == 0:
            branch = os.fsdecode(head.stdout.rstrip(b"\n"))
            if self._invoke("show-ref", "--verify", "--quiet", branch).returncode == 1:
                return {}  # First commit on an unborn branch.
        return self.tree("HEAD")

    def tree(self, ref: str) -> Tree:
        oid = self.run("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        raw = self.run("ls-tree", "-rz", "--full-tree", oid.strip().decode("ascii"))
        return self._entries(raw, index=False)

    def index(self) -> Tree:
        raw = self.run("ls-files", "--stage", "-z", "--full-name", "--", ":/")
        return self._entries(raw, index=True)

    @staticmethod
    def _entries(raw: bytes, *, index: bool) -> Tree:
        result = {}
        for record in raw.split(b"\0"):
            if not record:
                continue
            meta, path = record.split(b"\t", 1)
            mode, middle, last = meta.decode("ascii").split()
            if index and last != "0":
                raise ReviewError("Resolve all index conflicts before packing.")
            result[path] = Entry(mode, middle if index else last)
        return result

    def blobs(self, ids: list[str], limit: int) -> dict[str, bytes | None]:
        """Query sizes first so even one very large binary can be skipped cheaply."""
        ids = sorted(set(ids))
        if not ids:
            return {}
        request = ("\n".join(ids) + "\n").encode()
        sizes = self.run("cat-file", "--batch-check", data=request).splitlines()
        if len(sizes) != len(ids):
            raise ReviewError("Incomplete Git object inventory.")
        result: dict[str, bytes | None] = {}
        small = []
        for oid, line in zip(ids, sizes):
            fields = line.split()
            if len(fields) != 3 or fields[:2] != [oid.encode(), b"blob"]:
                raise ReviewError("Missing Git blob. Fetch the complete history locally.")
            if int(fields[2]) > limit:
                result[oid] = None
            else:
                small.append(oid)
        if small:
            raw = self.run("cat-file", "--batch", data=("\n".join(small) + "\n").encode())
            pos = 0
            for oid in small:
                end = raw.find(b"\n", pos)
                header = raw[pos:end].split()
                if end < 0 or len(header) != 3 or header[:2] != [oid.encode(), b"blob"]:
                    raise ReviewError("Unexpected Git blob response.")
                start = end + 1
                pos = start + int(header[2])
                if raw[pos:pos + 1] != b"\n":
                    raise ReviewError("Truncated Git blob.")
                result[oid] = raw[start:pos]
                pos += 1
        return result

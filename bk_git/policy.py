"""Conservative filters for sharing review text. These are heuristics."""

from __future__ import annotations

import fnmatch
import re
import unicodedata
from pathlib import PurePosixPath

SENSITIVE_NAMES = {
    ".netrc", ".npmrc", ".pypirc", ".git-credentials", ".dockerconfigjson",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials", "kubeconfig",
    ".aws", ".ssh", ".gnupg", ".kube", ".config", ".envrc",
}
SENSITIVE_EXTENSIONS = {".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx", ".keystore"}
GENERATED = {"node_modules", ".venv", "venv", "vendor", "dist", "build", "__pycache__"}
LOCKS = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock",
         "cargo.lock", "uv.lock", "go.sum", "composer.lock", "pipfile.lock"}

SIGNALS = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|xox[baprs]-)[A-Za-z0-9_-]{12,}"
    r"|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bBearer[ \t]+[A-Za-z0-9._~+/=-]{8,}"
    r"|://[^\s/:@]+:[^\s/@]+@"
    r"""|(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|authorization)"""
    r"""['"]?[ \t]*[:=][ \t]*['"]?[^\s'";,]{4,}""",
    re.IGNORECASE,
)


def unsafe(text: str) -> bool:
    return any(ch not in "\r\n\t" and unicodedata.category(ch) in ("Cc", "Cf", "Cs")
               for ch in text)


def matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, p) for p in patterns)


def classify(raw: bytes, exclusions: tuple[str, ...]) -> tuple[str | None, str | None]:
    """Return (display path, reason). Never print protected or ambiguous paths."""
    try:
        path = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, "unsafe-path"
    if unsafe(path) or any(c in path for c in "\n\r\t\\") or len(raw) > 1024:
        return None, "unsafe-path"
    if matches(path, exclusions):
        return None, "excluded"
    parts = PurePosixPath(path.casefold()).parts
    if SIGNALS.search(path) or any(
        name in SENSITIVE_NAMES or name == ".env" or name.startswith(".env.")
        or name.startswith(("credentials.", "secrets.", "service-account."))
        or PurePosixPath(name).suffix in SENSITIVE_EXTENSIONS for name in parts
    ):
        return None, "protected-path"
    if set(parts) & GENERATED or parts[-1] in LOCKS or parts[-1].endswith((".min.js", ".min.css", ".map")):
        return path, "generated"
    return path, None


def decode(blob: bytes | None) -> tuple[str, str | None]:
    if blob is None:
        return "", "large"
    try:
        text = blob.decode("utf-8")
    except UnicodeDecodeError:
        return "", "binary"
    if "\x00" in text or unsafe(text):
        return "", "binary"
    if SIGNALS.search(text):
        return "", "suspected-secret"
    if text.count("\n") > 6000:
        return "", "large"
    return text, None

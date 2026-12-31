"""End-to-end tests use real local Git objects and no network services."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bk_git import policy
from bk_git.pack import BLOB_LIMIT, build, patch, source_key
from bk_git.repository import Entry, Repository, ReviewError


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")
        self.repo = Repository(self.root)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

    def put(self, path, value, stage=True):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(value if isinstance(value, bytes) else value.encode())
        if stage:
            self.git("add", "-f", "--", path)
        return p

    def commit(self):
        self.git("commit", "-qm", "fixture")

    def pack(self, **options):
        return build(self.repo, self.repo.default_base(), self.repo.index(), **options)

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-m", "bk_git", "--repo", str(self.root), *args],
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def test_first_commit_and_index_only(self):
        self.put("a.py", "staged only\n")
        self.put("a.py", "dirty version", stage=False)
        self.put("unknown", "untracked version", stage=False)
        text = self.cli().stdout
        self.assertIn(b"+staged only", text)
        self.assertNotIn(b"version", text)
        self.assertFalse((self.root / ".git/refs/heads/main").exists())

    def test_subfolder_and_repeated_runs(self):
        self.put("nested/a", "one")
        self.put("other", "two")
        self.commit()
        self.put("other", "three")
        p = self.pack()
        self.assertEqual(p.markdown, self.cli("--repo", self.root / "nested").stdout)
        self.assertEqual(p.report(), self.pack().report())

    def test_range_ignores_index(self):
        self.put("a", "first\n")
        self.commit()
        self.put("a", "second\n")
        self.commit()
        self.put("a", "third\n")
        result = self.cli("--base", "HEAD~1").stdout
        self.assertEqual(result, self.cli("--base", "HEAD~1", "--head", "main").stdout)
        self.assertIn(b"+second", result)
        self.assertNotIn(b"third", result)
        self.assertIn(b"+third", self.cli("--base", "HEAD~1", "--staged").stdout)

    def test_empty_and_bad_ref(self):
        self.cli(code=2)
        self.put("a", "one")
        self.commit()
        self.cli("--base=--version", code=2)
        self.cli("--base", "unknown-ref", code=2)
        self.cli(code=2)

    def test_rename_and_mode_change(self):
        self.put("before", "same")
        self.put("mode", "same")
        self.commit()
        self.git("mv", "before", "after")
        self.git("update-index", "--chmod=+x", "mode")
        packet = self.pack()
        self.assertEqual([row.item.action for row in packet.rows], ["add", "delete", "modify"])
        self.assertIn(b"100644 -> 100755", packet.markdown)
        self.assertIn(b"No newline", packet.markdown)

    def test_whole_file_budget_with_focus_and_fallback(self):
        self.put("a", "A" * 1200)
        self.put("b", "B" * 1200)
        self.put("c", "small")
        packet = self.pack(budget=1950, focus=("b",))
        self.assertEqual([r.status for r in packet.rows], ["included", "budget", "included"])
        self.assertIn(b"B" * 1200, packet.markdown)
        self.assertIn(b"+small", packet.markdown)
        self.assertNotIn(b"A" * 20, packet.markdown)
        self.assertEqual(packet.skipped, 1)
        self.assertLessEqual(len(packet.markdown), 1950)

    def test_multibyte_boundary(self):
        self.put("中文 路径.py", "变量 = '🌿'\n")
        size = len(self.pack().markdown)
        self.assertEqual(self.pack(budget=size).skipped, 0)
        self.assertEqual(self.pack(budget=size-1).skipped, 1)
        self.assertLessEqual(len(self.pack(budget=size-1).markdown), size-1)
        with self.assertRaises(ReviewError):
            self.pack(budget=3)

    def test_companion_precedence_and_switch(self):
        self.put("tests/test_water.py", "assert flow == 3")
        self.put("tests/test_air.py", "unrelated")
        self.commit()
        self.put("src/water.py", "flow = 3")
        p = self.pack()
        self.assertEqual([r.item.action for r in p.rows], ["add", "test"])
        self.assertIn(b"assert flow", p.markdown)
        self.assertNotIn(b"unrelated", p.markdown)
        self.assertNotIn(b"assert flow", self.cli("--no-tests").stdout)
        self.assertEqual(self.pack(budget=len(p.markdown)-1).skipped, 0)

    def test_conflict(self):
        self.put("a", "base")
        self.commit()
        self.git("checkout", "-qb", "other")
        self.put("a", "other")
        self.commit()
        self.git("checkout", "-q", "main")
        self.put("a", "main")
        self.commit()
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("merge", "other")
        self.assertIn(b"conflicts", self.cli(code=2).stderr)

    def test_secret_on_old_side_stays_out_of_all_formats(self):
        marker = "SYNTHETIC_NOT_A_REAL_VALUE"
        self.put("prior.txt", "pass" + "word = '" + marker + "'\n")
        self.commit()
        self.put("prior.txt", "clean")
        self.put("ok.txt", "regular")
        report, html = self.root / "log.json", self.root / "preview.html"
        result = self.cli("--html", html, "--report", report, "--fail-on-skip", code=3)
        self.assertEqual(result.stdout, b"")
        for data in (report.read_bytes(), html.read_bytes(), result.stderr, self.pack().markdown):
            self.assertNotIn(marker.encode(), data)
            self.assertNotIn(b"prior.txt", data)
        self.assertEqual(json.loads(report.read_bytes())["omitted_changes"], 1)

    def test_protected_and_excluded_paths_are_not_read(self):
        self.put(".env.local", "sensitive")
        self.put("private/notes", "internal")
        self.put("dist/app.js", "generated example")
        p = self.pack(exclude=("private/*",))
        self.assertEqual({r.status for r in p.rows}, {"protected-path", "generated", "excluded"})
        for name in ("private", ".env.local", "sensitive", "internal"):
            self.assertNotIn(name, json.dumps(p.report()) + p.markdown.decode())

    def test_skip_reasons_and_summary_exit(self):
        self.put("a", b"\x00abc")
        self.put("b", b"\xff")
        self.put("c", "w" * (BLOB_LIMIT + 1))
        self.put("d", "hi\n" * 6001)
        p = self.pack()
        self.assertEqual([r.status for r in p.rows], ["binary", "binary", "large", "large"])
        self.assertEqual(self.cli("--fail-on-skip", code=3).stdout, p.markdown)

    def test_non_regular_entries_without_blob_lookup(self):
        tree = {b"link": Entry("120000", "missing"), b"module": Entry("160000", "missing")}
        p = build(self.repo, {}, tree)
        self.assertEqual([r.status for r in p.rows], ["non-regular"] * 2)

    def test_markdown_fences_and_html_escaping(self):
        fence = chr(96) * 5
        self.put("x.md", fence + "\n</script><img src=x>\n")
        dest = self.root / "page.html"
        self.cli("--html", dest)
        data = dest.read_text(encoding="utf-8")
        self.assertNotIn("<img src=x>", data)
        self.assertEqual(data.count("</script>"), 1)
        embedded = json.JSONDecoder().raw_decode(data.split("const pack = ", 1)[1])[0]
        self.assertEqual(self.pack().markdown, embedded["text"].encode())
        self.assertIn(fence + chr(96) + "diff", embedded["text"])

    def test_check_notices_change_in_omitted_file(self):
        self.put(".env", "first")
        dest = self.root / "packet.md"
        self.cli("-o", dest)
        self.cli("--check", dest)
        self.put(".env", "second")
        self.cli("--check", dest, code=1)
        self.cli("--check", dest, "--html", self.root / "p.html", code=2)

    def test_outputs_cannot_overwrite_sources(self):
        path = self.put("only", "safe")
        self.cli("-o", path, code=2)
        self.assertEqual(path.read_bytes(), b"safe")
        target = self.root / "out"
        self.cli("-o", target, "--report", target, code=2)
        self.cli("-o", target, "--html", path, code=2)
        self.assertFalse(target.exists())

    def test_batch_and_manifest(self):
        for i in range(26):
            self.put(f"{i}.txt", str(i))
        path = self.root / "report.json"
        data = self.cli("--report", path).stdout
        report = json.loads(path.read_bytes())
        self.assertEqual(len(report["files"]), 26)
        self.assertEqual(report["used_bytes"], len(data))
        self.assertEqual(report["markdown_sha256"], hashlib.sha256(data).hexdigest())

    def test_unknown_focus(self):
        self.put("visible.txt", "text")
        self.cli("--focus", "nope*", code=2)

    @unittest.skipIf(os.name == "nt", "Windows filenames do not allow tab characters")
    def test_unusual_path(self):
        self.put("tab\there", "X")
        self.assertEqual(self.pack().rows[0].status, "unsafe-path")


class Heuristics(unittest.TestCase):
    def test_crlf_preserved(self):
        self.assertIn("-a\r\n+a\n", patch("a\r\n", "a\n"))

    def test_test_patterns(self):
        for name in ["test_user.py", "user_test.go", "user.spec.ts", "UserTest.java",
                     "user.test.js", "UserTests.cs", "user_spec.rb"]:
            self.assertTrue(source_key(name)[1], name)
        self.assertFalse(source_key("contest.py")[1])

    def test_examples(self):
        for suspect in ["-----BEGIN " + "RSA PRIVATE KEY-----", "ghp_" + "X"*30,
                        "https://a:" + "value@host", "api_" + 'key": "example"',
                        "Bearer " + "X"*10, "AWS_SECRET_" + "ACCESS_" + "KEY=example"]:
            self.assertEqual(policy.decode(suspect.encode())[1], "suspected-secret")

    def test_ambiguous_or_hidden_paths(self):
        for name in [b"\xff", b"folder\nx", b"aws/.env", b"file.key", b".ssh/id_rsa",
                     b"secretS.json", b".npmrc", b"kubeconfig", b"abc\\def"]:
            self.assertIsNone(policy.classify(name, ())[0])

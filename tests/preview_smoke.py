"""Optional offline browser assertions. Requires Playwright and Chromium."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright


def smoke() -> None:
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
        dest = Path(directory)
        subprocess.run([sys.executable, "examples/demo.py", "--output-dir", directory], check=True)
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            for width, locale in [(1280, "en-US"), (375, "zh-CN")]:
                page = browser.new_page(viewport={"width": width, "height": 850},
                                        locale=locale, offline=True)
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto((dest / "review.html").as_uri())
                assert page.locator("#skips").inner_text() == "3"
                assert page.locator(".file").count() == 6
                assert page.locator("body").bounding_box()["width"] == width
                assert page.evaluate("document.documentElement.scrollWidth") <= width
                assert "unstaged text" not in page.locator("#paper").inner_text()
                page.locator("#skipped").click()
                assert page.locator(".file").count() == 3
                page.locator("#included").click()
                page.locator("#search").fill("test_shipping")
                page.locator(".file").click()
                assert "assert shipping(49)" in page.locator("#paper").inner_text()
                assert "def shipping(total)" not in page.locator("#paper").inner_text()
                page.locator("#full").click()
                assert "def shipping(total)" in page.locator("#paper").inner_text()
                before = page.locator("#heading").inner_text()
                page.locator("#lang").click()
                assert page.locator("#heading").inner_text() != before
                with page.expect_download(timeout=5000) as data:
                    page.locator("#download").click()
                assert data.value.path().read_bytes() == (dest / "review.md").read_bytes()
                assert not errors, errors
                page.close()
        finally:
            browser.close()


if __name__ == "__main__":
    smoke()

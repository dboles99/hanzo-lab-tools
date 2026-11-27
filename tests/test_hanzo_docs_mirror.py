import importlib.util
import unittest
from pathlib import Path

_p = Path(__file__).resolve().parent.parent / "scripts" / "hanzo_docs_mirror.py"
_spec = importlib.util.spec_from_file_location("hanzo_docs_mirror", _p)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

DUMP = """# Authentication

URL: https://docs.hanzo.ai/docs/api-keys

> How a request proves who it is.

Body one.
---
# Billing balance

URL: https://docs.hanzo.ai/docs/openapi/billing/get-balance

> Read the balance.

## Not a page start
URL: https://example.com/not-docs
"""


class MirrorTests(unittest.TestCase):
    def test_parse_splits_pages_on_title_and_url(self):
        pages = list(m.parse(DUMP))
        self.assertEqual([p[0] for p in pages], ["https://docs.hanzo.ai/docs/api-keys",
                                                 "https://docs.hanzo.ai/docs/openapi/billing/get-balance"])
        self.assertEqual(pages[0][1], "Authentication")
        self.assertEqual(pages[0][2], "How a request proves who it is.")
        self.assertIn("## Not a page start", pages[1][3])

    def test_page_path(self):
        self.assertEqual(m.page_path("https://docs.hanzo.ai/").as_posix(), "pages/index.md")
        self.assertEqual(m.page_path("https://docs.hanzo.ai/docs/cli/keys").as_posix(), "pages/docs/cli/keys.md")
        self.assertEqual(m.page_path("https://docs.hanzo.ai/docs/a b?x").as_posix(), "pages/docs/a_b_x.md")
        # Never an auto-loaded agent-instruction file name (case-insensitive on Windows).
        self.assertEqual(m.page_path("https://docs.hanzo.ai/docs/agents").as_posix(), "pages/docs/agents.page.md")
        self.assertEqual(m.page_path("https://docs.hanzo.ai/docs/Claude").as_posix(), "pages/docs/Claude.page.md")

    def test_mask_key_shapes(self):
        fake = "-".join(["sk", "abcdefghijklmnop0123"])  # built at runtime: no key-shaped literal in this file
        out, n = m.mask(f"use {fake} here; task-runner-abcdefghijklmnop stays")
        self.assertEqual(n, 1)
        self.assertNotIn(fake, out)
        self.assertIn("sk-<masked>", out)
        self.assertIn("task-runner-abcdefghijklmnop", out)


_s = Path(__file__).resolve().parent.parent / "scripts" / "hanzo_sites_mirror.py"
_sspec = importlib.util.spec_from_file_location("hanzo_sites_mirror", _s)
sm = importlib.util.module_from_spec(_sspec)
_sspec.loader.exec_module(sm)


class SitesTests(unittest.TestCase):
    def test_to_text_keeps_headings_drops_scripts(self):
        page = ("<html><head><title>T</title></head><body><nav>menu</nav><h1>Kai</h1>"
                "<p>Calibrated &amp; discrete.</p><script>var x=1;</script><p>Second</p></body></html>")
        out = sm.to_text(page)
        self.assertIn("# Kai", out)
        self.assertIn("Calibrated & discrete.", out)
        self.assertNotIn("var x", out)
        self.assertNotIn("menu", out)
        self.assertEqual(sm.title_of(page), "T")

    def test_to_text_keeps_link_targets(self):
        out = sm.to_text('<p><a href="https://github.com/x/y.lean">Source</a> <a href="#top">up</a></p>')
        self.assertIn("Source <https://github.com/x/y.lean>", out)
        self.assertNotIn("#top", out)


if __name__ == "__main__":
    unittest.main()

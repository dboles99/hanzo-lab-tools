import contextlib, io, os, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scan_key_shapes as scan
import hanzo_key_audit as audit

# Built at runtime so this file holds no key-shaped literal of its own.
FAKE_SK = "sk" + "-" + "testfixture" * 3
FAKE_PK = "pk" + "-" + "examplefixture" * 2
LIVE = "sk" + "-" + "livevalueforthetest" * 2


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class ScanKeyShapesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q")
        (self.repo / "evidence").mkdir()
        (self.repo / "evidence" / "pr.json").write_text(f'{{"body": "{FAKE_SK} {FAKE_PK}"}}')
        (self.repo / "app.py").write_text(f'KEY = "{FAKE_SK}"  # test fixture\n')
        (self.repo / ".env.example").write_text(f"HANZO_API_KEY={FAKE_SK}\n")
        (self.repo / "clean.txt").write_text("nothing here, sk-short\n")
        git(self.repo, "add", "-A")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *argv, env_key=None):
        out = io.StringIO()
        old = os.environ.pop("HANZO_API_KEY", None)
        try:
            if env_key:
                os.environ["HANZO_API_KEY"] = env_key
            with contextlib.redirect_stdout(out):
                code = scan.main([str(self.repo), *argv])
        finally:
            os.environ.pop("HANZO_API_KEY", None)
            if old is not None:
                os.environ["HANZO_API_KEY"] = old
        return code, out.getvalue()

    def test_buckets_expected_and_unexpected_and_skips_env(self):
        res = scan.scan(self.repo, expected=["evidence/"])
        self.assertEqual(res["env_skipped"], 1)
        self.assertEqual(dict(res["unexpected"]), {("app.py", "sk-"): 1})
        self.assertEqual(dict(res["expected"]), {("evidence/pr.json", "sk-"): 1, ("evidence/pr.json", "pk-"): 1})

    def test_output_never_contains_a_value(self):
        code, out = self.run_main("--expected", "evidence/", "--describe", env_key=LIVE)
        self.assertEqual(code, 1)
        for value in (FAKE_SK, FAKE_PK, LIVE, "testfixture", "livevalue"):
            self.assertNotIn(value, out)
        self.assertIn("app.py | sk- | 1", out)
        self.assertIn("fixture words ['test', 'fixture']", out)

    def test_live_key_counted_in_files_and_history(self):
        (self.repo / "leak.txt").write_text(LIVE)
        git(self.repo, "add", "leak.txt")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "leak")
        git(self.repo, "rm", "-q", "leak.txt")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "unleak")
        code, out = self.run_main("--expected", "evidence/", env_key=LIVE)
        self.assertIn("exact live-key matches in tracked files: files 0 | matches 0", out)
        self.assertIn("exact live-key matches in git history (all refs): 2", out)  # added + removed lines
        self.assertEqual(code, 1)
        self.assertNotIn(LIVE, out)

    def test_clean_repo_exits_zero(self):
        (self.repo / "app.py").write_text("KEY = None\n")
        git(self.repo, "add", "-A")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "clean")
        code, _ = self.run_main("--expected", "evidence/")
        self.assertEqual(code, 0)


class HanzoKeyAuditTest(unittest.TestCase):
    def test_raw_allows_read_only_subcommands(self):
        for args in (["usage", "summary"], ["billing", "ledger"], ["account", "keys", "list"], ["billing", "--help"],
                     ["billing", "credits"], ["billing", "tier"], ["usage", "rollup"]):
            self.assertTrue(audit.raw_allowed(args), args)

    def test_raw_refuses_writes_and_verbless_calls(self):
        for args in (["account", "keys", "revoke", "x"], ["account", "keys", "create"], ["billing", "topup"],
                     ["agent", "run", "x"], ["keys", "list", "--then", "delete"], ["billing"], [],
                     ["billing", "credits", "apply"], ["billing", "plans", "set", "pro"]):
            self.assertFalse(audit.raw_allowed(args), args)

    def test_raw_refusal_runs_nothing(self):
        called = []
        orig, audit.run = audit.run, lambda a: called.append(a)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(["raw", "account", "keys", "revoke", "k"]), 2)
        finally:
            audit.run = orig
        self.assertEqual(called, [])

    def test_redact_hides_key_shapes(self):
        self.assertEqual(audit.redact(f"key {FAKE_SK} end"), "key sk-[REDACTED] end")
        self.assertNotIn("examplefixture", audit.redact(FAKE_PK))


if __name__ == "__main__":
    unittest.main()

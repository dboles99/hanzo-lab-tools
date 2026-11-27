import contextlib, io, json, sys, types, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hanzo_key_update as update


def key_row(name, kid, status="active"):
    return {"name": name, "id": kid, "status": status, "budget": {"month": 100}}


def fake_run(rows):
    calls = []

    def run(args):
        calls.append(list(args))
        return types.SimpleNamespace(returncode=0, stdout=json.dumps(rows), stderr="")

    return run, calls


class HanzoKeyUpdateTest(unittest.TestCase):
    def run_main(self, *argv, rows=()):
        run, calls = fake_run(rows)
        orig = update.run
        update.run = run
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = update.main(list(argv))
        finally:
            update.run = orig
        return code, out.getvalue(), calls

    def test_refuses_option_outside_allowed(self):
        code, out, calls = self.run_main("lab-dev", "--revoke-everything")
        self.assertEqual(code, 2)
        self.assertIn("refused", out)
        self.assertEqual(calls, [])

    def test_refuses_name_with_no_options(self):
        code, out, calls = self.run_main("lab-dev")
        self.assertEqual(code, 2)
        self.assertIn("refused", out)
        self.assertEqual(calls, [])

    def test_dry_run_with_one_active_key_never_updates(self):
        rows = [key_row("lab-dev", "id-1"), key_row("other", "id-2", status="revoked")]
        code, out, calls = self.run_main("lab-dev", "--rate", "30", rows=rows)
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertTrue(calls, "expected the key list to be read")
        for args in calls:
            self.assertNotIn("update", args)

    def test_refuses_when_two_active_keys_share_name(self):
        rows = [key_row("lab-dev", "id-1"), key_row("lab-dev", "id-2")]
        code, out, calls = self.run_main("lab-dev", "--rate", "30", rows=rows)
        self.assertEqual(code, 2)
        self.assertIn("2 active keys", out)
        for args in calls:
            self.assertNotIn("update", args)


if __name__ == "__main__":
    unittest.main()

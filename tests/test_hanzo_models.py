import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

_p = Path(__file__).resolve().parent.parent / "scripts" / "hanzo_models.py"
_spec = importlib.util.spec_from_file_location("hanzo_models", _p)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

MODELS = {"data": [{"id": "a"}, {"id": "b"}]}


class CapturedResponse:
    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class HanzoModelsTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        self._stdout = sys.stdout
        sys.stdout = open(os.devnull, "w")

    def tearDown(self):
        sys.stdout.close()
        sys.stdout = self._stdout
        self.tmpdir.cleanup()

    def test_bytes_saved_unchanged_and_name_format(self):
        data = json.dumps(MODELS).encode("utf-8")
        with patch.object(m, "urllib") as mock_urllib:
            mock_urllib.request.urlopen.return_value = CapturedResponse(data)
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 0)
        files = list(self.tmp.iterdir())
        self.assertEqual(len(files), 1)
        name = files[0].name
        self.assertTrue(name.startswith("models-"), name)
        self.assertTrue(name.endswith(".json"), name)
        stamp = name[len("models-"):-len(".json")]
        self.assertEqual(len(stamp), 19)
        self.assertEqual(stamp[8], "T")
        self.assertEqual(stamp[-1], "Z")
        self.assertEqual(files[0].read_bytes(), data)

    def test_request_url_user_agent_timeout_no_authorization(self):
        data = json.dumps(MODELS).encode("utf-8")
        captured = {}

        def fake_open(req, timeout=None):
            captured["url"] = req.full_url
            captured["ua"] = req.header_items()
            captured["req"] = req
            captured["timeout"] = timeout
            return CapturedResponse(data)

        with patch.object(m.urllib.request, "urlopen", side_effect=fake_open):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 0)
        self.assertEqual(captured["url"], "https://api.hanzo.ai/v1/models")
        headers = dict(captured["ua"])
        self.assertEqual(headers.get("User-agent"), "hanzo-lab-tools-models/1.0")
        self.assertNotIn("Authorization", headers)
        self.assertEqual(captured["timeout"], 45)

    def test_not_json_writes_no_file(self):
        with patch.object(m.urllib.request, "urlopen", return_value=CapturedResponse(b"not json")):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_json_list_writes_no_file(self):
        with patch.object(m.urllib.request, "urlopen", return_value=CapturedResponse(b"[1,2,3]")):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_missing_data_key_writes_no_file(self):
        with patch.object(m.urllib.request, "urlopen", return_value=CapturedResponse(b'{"other": 1}')):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_empty_data_list_writes_no_file(self):
        with patch.object(m.urllib.request, "urlopen", return_value=CapturedResponse(b'{"data": []}')):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_network_error_exit_one_and_error_line(self):
        with patch.object(m.urllib.request, "urlopen", side_effect=OSError("boom")):
            rc = m.main(out_dir=self.tmp)
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.tmp.iterdir()), [])


if __name__ == "__main__":
    unittest.main()

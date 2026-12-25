"""Save Hanzo's public model catalog as a standard-library Python script.

  python -I scripts/hanzo_models.py

api.hanzo.ai accepts only TLS 1.3. Windows 10's built-in TLS does not support
TLS 1.3, so web commands fail in Windows PowerShell 5.1 and PowerShell 7 on
Windows; PowerShell on Linux works. This is Python instead of PowerShell. It
fetches the public model catalog (no key, no Authorization header) and saves
the response bytes unchanged to evidence/hanzo-catalog/models-<UTC stamp>.json.
"""
import datetime as dt
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evidence" / "hanzo-catalog"
URL = "https://api.hanzo.ai/v1/models"
UA = "hanzo-lab-tools-models/1.0"
TIMEOUT = 45


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def save(data, out_dir=OUT):
    try:
        body = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(body, dict) or not isinstance(body.get("data"), list) or not body["data"]:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f")[:-3] + "Z"
    path = out_dir / f"models-{stamp}.json"
    path.write_bytes(data)
    return path


def main(argv=None, out_dir=None):
    if out_dir is None:
        out_dir = OUT
    else:
        out_dir = Path(out_dir)
    try:
        data = fetch()
    except (urllib.error.URLError, TimeoutError, OSError):
        print("error: failed to fetch model catalog", file=sys.stderr)
        return 1
    path = save(data, out_dir)
    if path is None:
        print("error: invalid model catalog response", file=sys.stderr)
        return 1
    count = len(json.loads(data.decode("utf-8"))["data"])
    print(f"{count} models saved to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

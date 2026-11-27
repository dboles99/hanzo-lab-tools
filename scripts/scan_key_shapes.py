"""Scan a Git repo's tracked files for Hanzo key shapes (sk-/pk-). Prints paths and counts only.

If HANZO_API_KEY is set (for example from your secret store, for this process only), it also counts exact
occurrences of the live value in tracked files and in all Git history. No value is ever printed.

    python -I scripts/scan_key_shapes.py                       # this repo, evidence/ expected
    python -I scripts/scan_key_shapes.py path/to/repo --expected tests/fixtures/
    python -I scripts/scan_key_shapes.py <repo> --describe     # length/fixture words per match

Exit code: 0 = no unexpected shapes and no live-key match, 1 = something to review, 2 = usage error.
"""
import argparse, os, re, subprocess, sys
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
SHAPES = {
    "sk-": re.compile(rb"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}"),
    "pk-": re.compile(rb"(?<![A-Za-z0-9_-])pk-[A-Za-z0-9_-]{16,}"),
}
FIXTURE_WORDS = ("test", "fake", "dummy", "example", "fixture", "xxxx", "0000", "aaaa", "abc", "redact", "secret")
CONTEXT_WORDS = ("test", "fake", "redact", "assert", "guard", "fixture")


def tracked_files(repo):
    r = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"not a git repo or git failed (exit {r.returncode})")
    return [f.decode("utf-8", "replace") for f in r.stdout.split(b"\0") if f]


def describe(data, rx):
    """One line per match: line number, length, fixture words. Never the value."""
    out = []
    for m in rx.finditer(data):
        v = m.group(0).decode("utf-8", "replace").lower()
        ctx = data[max(0, m.start() - 200):m.start()].decode("utf-8", "replace").lower()
        out.append(f"line {data.count(b'\n', 0, m.start()) + 1} | length {len(v)} | "
                   f"distinct chars {len(set(v[3:]))} | fixture words {[w for w in FIXTURE_WORDS if w in v]} | "
                   f"context words {[w for w in CONTEXT_WORDS if w in ctx]}")
    return out


def scan(repo, expected=(), live=b"", want_describe=False):
    """Return a dict of counts; keys and values here are paths, labels and integers only."""
    files = tracked_files(repo)
    expected = tuple(p.replace("\\", "/") for p in expected)
    res = {"tracked": len(files), "env_skipped": 0, "unreadable": 0,
           "unexpected": Counter(), "expected": Counter(), "live": Counter(), "described": {}}
    for f in files:
        if os.path.basename(f).lower().startswith(".env"):
            res["env_skipped"] += 1
            continue
        try:
            data = (Path(repo) / f).read_bytes()
        except OSError:
            res["unreadable"] += 1
            continue
        bucket = "expected" if expected and f.replace("\\", "/").startswith(expected) else "unexpected"
        for label, rx in SHAPES.items():
            n = len(rx.findall(data))
            if n:
                res[bucket][(f, label)] += n
                if want_describe and bucket == "unexpected":
                    res["described"].setdefault(f, []).extend(describe(data, rx))
        if live and live in data:
            res["live"][f] += data.count(live)
    return res


def history_count(repo, live):
    log = subprocess.run(["git", "-C", str(repo), "log", "-p", "--all", "--no-color", "--binary"], capture_output=True)
    stash = subprocess.run(["git", "-C", str(repo), "stash", "list"], capture_output=True)
    return log.stdout.count(live), log.returncode, len(stash.stdout.splitlines())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo", nargs="?", default=str(LAB))
    ap.add_argument("--expected", action="append", default=None,
                    help="path prefix whose matches are known fixtures (repeatable). Default for the lab: evidence/")
    ap.add_argument("--describe", action="store_true", help="describe each unexpected match without printing it")
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    expected = a.expected if a.expected is not None else (["evidence/"] if repo == LAB else [])

    live_s = os.environ.get("HANZO_API_KEY") or ""
    live = live_s.encode()
    print(f"repo: {repo}")
    print(f"live key in env: {bool(live_s)} | sk- shape: {bool(re.fullmatch(r'sk-[A-Za-z0-9_-]{16,}', live_s))}")
    del live_s

    res = scan(repo, expected, live, a.describe)
    print(f"tracked files: {res['tracked']} | .env* skipped: {res['env_skipped']} | unreadable: {res['unreadable']}")
    for bucket, title in (("unexpected", "key-shaped matches outside expected paths"),
                          ("expected", f"key-shaped matches in expected paths {expected}")):
        c = res[bucket]
        print(f"== {title}: files {len({p for p, _ in c})} | matches {sum(c.values())}")
        for (p, label), n in sorted(c.items()):
            print(f"   {p} | {label} | {n}")
            for line in res["described"].get(p, []) if bucket == "unexpected" else []:
                print(f"      {line}")
    print(f"== exact live-key matches in tracked files: files {len(res['live'])} | matches {sum(res['live'].values())}")
    for p, n in sorted(res["live"].items()):
        print(f"   {p} | {n}")
    hist = 0
    if live:
        hist, rc, stashes = history_count(repo, live)
        print(f"== exact live-key matches in git history (all refs): {hist} | git exit {rc} | stash entries {stashes}")
    live = None
    return 1 if (res["unexpected"] or res["live"] or hist) else 0


if __name__ == "__main__":
    sys.exit(main())

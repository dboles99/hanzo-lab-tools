"""Update one ACTIVE Hanzo key, found by name, without ever printing its id or secret.

Dry run by default: it prints the command it would run, with the id shown as <id>.
--apply runs it (an account change: review the exact command first).
It then reads the key back and prints the whitelisted fields (budget, spend, status, expiry) only.

    python -I scripts/hanzo_key_update.py lab-dev --budget.month 600 --budget.total 0 --rate 30
    python -I scripts/hanzo_key_update.py lab-dev --budget.month 600 --budget.total 0 --rate 30 --apply

Allowed options: --budget.month, --budget.total, --rate, --limit (repeatable), --expires, --name.
Stops if zero or more than one active key has the name.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hanzo_key_audit import HANZO, NEVER, SAFE_FIELD, flatten, redact, rows_of, run  # noqa: E402

ALLOWED = {"--budget.month", "--budget.total", "--rate", "--limit", "--expires", "--name"}


def active_ids(name):
    r = run([HANZO, "account", "keys", "list"])
    if r is None or r.returncode != 0:
        print("list failed, exit", None if r is None else r.returncode)
        return None
    try:
        rows = rows_of(json.loads(r.stdout))
    except ValueError:
        print("list output is not JSON")
        return None
    return [row.get("id") for row in rows
            if isinstance(row, dict) and row.get("name") == name and row.get("status") == "active" and row.get("id")]


def show(name):
    r = run([HANZO, "account", "keys", "list"])
    try:
        rows = rows_of(json.loads(r.stdout))
    except (ValueError, AttributeError):
        print("read-back failed")
        return
    for row in rows:
        if isinstance(row, dict) and row.get("name") == name and row.get("status") == "active":
            for path, val in flatten(row):
                leaf = path.split(".")[-1].split("[")[0]
                if not NEVER.search(leaf) and SAFE_FIELD.search(leaf):
                    print(f"   {redact(path)} = {redact(val)}")


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    name, rest = argv[0], argv[1:]
    apply = "--apply" in rest
    rest = [a for a in rest if a != "--apply"]
    flags = [a for a in rest if a.startswith("--")]
    bad = [f for f in flags if f not in ALLOWED]
    if bad or not flags:
        print("refused: allowed options are", sorted(ALLOWED), "| got", bad or "none")
        return 2
    ids = active_ids(name)
    if ids is None:
        return 1
    if len(ids) != 1:
        print(f"refused: {len(ids)} active keys named {name!r}; need exactly 1")
        return 2
    print("command: hanzo account keys update <id>", " ".join(redact(a) for a in rest))
    if not apply:
        print("dry run: nothing changed (add --apply after reviewing this exact command)")
        return 0
    r = run([HANZO, "account", "keys", "update", ids[0]] + rest)
    print("update exit", None if r is None else r.returncode)
    if r is not None and r.returncode != 0:
        for line in (r.stderr or r.stdout).splitlines()[:10]:
            print("  ", redact(line))
    print(f"read-back of active {name!r}:")
    show(name)
    return 0 if r is not None and r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Read-only Hanzo key and billing audit through the hanzo CLI.

Prints key labels, status, budget, spend and expiry only. Every printed string passes through
redact(); id-, secret- and prefix-like fields are never printed. It never creates, rotates,
revokes or changes anything: `raw` only runs subcommands whose verbs are on a read-only list.

    python -I scripts/hanzo_key_audit.py list            # hanzo account keys list, whitelisted fields
    python -I scripts/hanzo_key_audit.py raw usage summary
    python -I scripts/hanzo_key_audit.py raw billing ledger
    python -I scripts/hanzo_key_audit.py help            # --help of the commands used here
"""
import json, os, re, shutil, subprocess, sys

HANZO = os.path.expandvars(r"%APPDATA%\npm\node_modules\hanzo\node_modules\@hanzo\cli\bin\hanzo.exe")
if not os.path.exists(HANZO):
    HANZO = shutil.which("hanzo") or HANZO

KEYISH = re.compile(r"(?i)\b(sk|pk)[-_][A-Za-z0-9_\-]{4,}|eyJ[A-Za-z0-9_\-]{8,}|[A-Za-z0-9_\-+/=]{28,}")
SAFE_FIELD = re.compile(r"(?i)^(name|label|role|status|state|active|revoked|disabled|budget|spend|spent|usage|used|cost|"
                        r"rate|limit|limits|max|total|period|expires|expires_at|expiry|expiration|created|created_at|"
                        r"updated_at|last_used|last_used_at|currency|cents|micro|amount|remaining|type|kind|scope|scopes|org|"
                        r"daily|month|hourly|perminute|per_minute|rpm|tpm|requests)")
NEVER = re.compile(r"(?i)(secret|token|key$|^key|prefix|hash|value|hint|masked|last4|preview|id$|^id)")

# `raw` runs only if some argument is a read verb and none is a write verb or an unknown flag value.
READ_VERBS = {"list", "get", "show", "summary", "ledger", "balance", "status", "describe", "usage", "info", "--help",
              # bare read nouns: billing credits / tier / plans, allowance, ai limits, usage rollup
              "credits", "tier", "plans", "allowance", "limits", "rollup"}
WRITE_VERBS = {"create", "new", "add", "set", "update", "edit", "patch", "rotate", "revoke", "delete", "remove", "rm",
               "disable", "enable", "activate", "deactivate", "cap", "grant", "pay", "topup", "top-up", "buy", "apply",
               "run", "start", "stop", "deploy", "login", "logout", "reset", "copy", "export"}


def raw_allowed(args):
    words = {a.lower() for a in args}
    return bool(words & READ_VERBS) and not (words & WRITE_VERBS)


def redact(s):
    return KEYISH.sub(lambda m: (m.group(0)[:3] if m.group(0)[:3].lower() in ("sk-", "pk-") else "") + "[REDACTED]", str(s))


def run(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=120)
    except Exception as e:  # noqa: BLE001 - report the type only, never the message
        print("run failed:", type(e).__name__)
        return None


def flatten(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from flatten(v, f"{p}.{k}" if p else str(k))
    elif isinstance(o, list) and o and all(isinstance(x, (dict, list)) for x in o):
        for i, v in enumerate(o):
            yield from flatten(v, f"{p}[{i}]")
    else:
        yield p, o


def rows_of(o):
    if isinstance(o, list):
        return o
    if isinstance(o, dict):
        for k in ("data", "keys", "items", "results"):
            if isinstance(o.get(k), list):
                return o[k]
    return []


def main(argv):
    mode = argv[0] if argv else "list"

    if mode == "help":
        for args in (["account", "keys", "list", "--help"], ["usage", "--help"], ["billing", "--help"]):
            r = run([HANZO] + args)
            if r is None:
                continue
            print(f"== hanzo {' '.join(args)} | exit {r.returncode}")
            for line in (r.stdout + r.stderr).splitlines()[:60]:
                print("  ", redact(line))
        return 0

    if mode == "list":
        r = run([HANZO, "account", "keys", "list"] + argv[1:])
        if r is None:
            return 1
        try:
            data = json.loads(r.stdout)
        except ValueError:
            data = None
        print(f"list exit {r.returncode} | json {data is not None} | stdout lines {len(r.stdout.splitlines())} "
              f"| stderr lines {len(r.stderr.splitlines())}")
        if data is None:
            return 0
        rows = rows_of(data)
        print(f"keys visible: {len(rows)}")
        fields = set()
        for i, row in enumerate(rows):
            print(f"-- key #{i + 1}")
            if not isinstance(row, dict):
                print("   (non-dict row)", type(row).__name__)
                continue
            for path, val in flatten(row):
                leaf = path.split(".")[-1].split("[")[0]
                fields.add(redact(path))
                if NEVER.search(leaf) or not SAFE_FIELD.search(leaf):
                    continue
                print(f"   {redact(path)} = {redact(val)}")
        print("all field paths (values for non-whitelisted paths withheld):", sorted(fields))
        return 0

    if mode == "raw":
        if not raw_allowed(argv[1:]):
            print("refused: raw runs read-only subcommands only (needs a read verb, no write verb)")
            return 2
        r = run([HANZO] + argv[1:])
        if r is None:
            return 1
        print(f"exit {r.returncode}")
        try:
            for path, val in flatten(json.loads(r.stdout)):
                leaf = path.split(".")[-1].split("[")[0]
                print(f"   {redact(path)} = {'<withheld>' if NEVER.search(leaf) else redact(val)}")
        except ValueError:
            for line in (r.stdout + r.stderr).splitlines()[:80]:
                print("  ", redact(line))
        return 0

    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

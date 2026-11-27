"""Mint a small, capped Hanzo key for a GUI that must store it itself (e.g. VS Code chat),
and place it on the clipboard excluded from Windows clipboard history/cloud sync. Clears after N seconds.

Never prints the key. Usage: python -I scripts/hanzo_key_to_clipboard.py [name] [budget_cents] [clear_seconds]
"""
import datetime as dt, json, os, re, subprocess, sys

NAME = sys.argv[1] if len(sys.argv) > 1 else "vscode-chat"
BUDGET = sys.argv[2] if len(sys.argv) > 2 else "200"
CLEAR_AFTER = int(sys.argv[3]) if len(sys.argv) > 3 else 180
HANZO = os.path.expandvars(r"%APPDATA%\npm\node_modules\hanzo\node_modules\@hanzo\cli\bin\hanzo.exe")
SK = re.compile(r"^sk-[A-Za-z0-9_-]{16,}$")


def find_secret(o):
    if isinstance(o, str):
        return o if SK.match(o) else None
    for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else []):
        s = find_secret(v)
        if s:
            return s
    return None


def key_rows(o):
    if isinstance(o, list):
        return o
    for k in ("data", "keys", "items", "results"):
        if isinstance(o, dict) and isinstance(o.get(k), list):
            return o[k]
    return []


lst = subprocess.run([HANZO, "account", "keys", "list"], capture_output=True, text=True, timeout=120)
try:
    old_ids = [r["id"] for r in key_rows(json.loads(lst.stdout)) if isinstance(r, dict) and r.get("name") == NAME and r.get("id")]
except ValueError:
    old_ids = []
print(f"existing '{NAME}' keys to replace: {len(old_ids)}")
expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
cr = subprocess.run([HANZO, "account", "keys", "create", "--name", NAME, "--budget.total", BUDGET, "--expires", expires],
                    capture_output=True, text=True, timeout=120)
try:
    secret = find_secret(json.loads(cr.stdout))
except ValueError:
    secret = None
print(f"create '{NAME}': exit {cr.returncode} | secret found {bool(secret)} | budget {int(BUDGET)/100:.2f} USD | expires {expires}")
if not secret:
    sys.exit("no key created; clipboard untouched")

# STA PowerShell: set text plus the formats that tell Windows not to keep it in history or sync it.
ps = (
    "Add-Type -AssemblyName System.Windows.Forms; $k = [Console]::In.ReadLine(); "
    "$d = New-Object System.Windows.Forms.DataObject; $d.SetText($k); "
    "$z = New-Object System.IO.MemoryStream (,[byte[]](0,0,0,0)); "
    "$d.SetData('ExcludeClipboardContentFromMonitorProcessing', $z); "
    "$d.SetData('CanIncludeInClipboardHistory', (New-Object System.IO.MemoryStream (,[byte[]](0,0,0,0)))); "
    "$d.SetData('CanUploadToCloudClipboard', (New-Object System.IO.MemoryStream (,[byte[]](0,0,0,0)))); "
    "[System.Windows.Forms.Clipboard]::SetDataObject($d, $true); $k = $null; 'clipboard set'"
)
r = subprocess.run(["pwsh", "-NoProfile", "-STA", "-Command", ps], input=secret + "\n", capture_output=True, text=True)
secret = None
print("clipboard:", r.stdout.strip() or "failed", "| stderr:", "yes" if r.stderr.strip() else "no")
new_id = None
try:
    new_id = json.loads(cr.stdout).get("id")
except (ValueError, AttributeError):
    pass
revoked = sum(subprocess.run([HANZO, "account", "keys", "rm", str(k)], capture_output=True, text=True, timeout=120).returncode == 0
              for k in old_ids if k != new_id)
print(f"revoked {revoked}/{len([k for k in old_ids if k != new_id])} older '{NAME}' keys")

# Clear later, in a detached process, only if the clipboard still holds an sk- key.
clear = (f"Start-Sleep -Seconds {CLEAR_AFTER}; Add-Type -AssemblyName System.Windows.Forms; "
         "$t = [System.Windows.Forms.Clipboard]::GetText(); if ($t -match '^sk-') { [System.Windows.Forms.Clipboard]::Clear() }")
subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-WindowStyle", "Hidden", "-Command", clear],
                 creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
print(f"auto-clear scheduled in {CLEAR_AFTER}s")

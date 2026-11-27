"""Mirror docs.hanzo.ai into a local, searchable copy.

  python -I scripts/hanzo_docs_mirror.py fetch    # raw snapshot -> evidence/hanzo-docs/<date>/
  python -I scripts/hanzo_docs_mirror.py split    # newest snapshot -> data/hanzo-docs/ (pages + index)
  python -I scripts/hanzo_docs_mirror.py refresh  # fetch, then split
  python -I scripts/hanzo_docs_mirror.py diff     # pages added/removed/changed vs the previous snapshot

The raw snapshot is kept unmodified. The derived pages
mask key-shaped strings (docs examples such as sk-...), so searching them cannot print a
credential-shaped value into a transcript. Search data/hanzo-docs/, never the raw file.
Prints counts and paths only. Standard library only.
"""
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "evidence" / "hanzo-docs"
OUT = ROOT / "data" / "hanzo-docs"
BASE = "https://docs.hanzo.ai/"
FILES = ("llms.txt", "llms-full.txt", "sitemap.xml", "robots.txt")
UA = "hanzo-lab-tools-docs-mirror/1.0"

MASKS = [
    re.compile(r"(?<![A-Za-z0-9_-])(sk|pk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"),
]


def mask(text):
    n = 0
    for rx in MASKS:
        text, k = rx.subn(lambda m: m.group(0)[:3] + "<masked>", text)
        n += k
    return text, n


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch():
    day = RAW / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
    day.mkdir(parents=True, exist_ok=True)
    manifest = {"fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(), "base": BASE, "files": {}}
    for name in FILES:
        req = urllib.request.Request(BASE + name, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = r.read()
        (day / name).write_bytes(data)
        manifest["files"][name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        print(f"fetched {name}: {len(data)} bytes")
    (day / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"snapshot: {day.relative_to(ROOT)}")
    return day


def snapshots():
    return sorted(p for p in RAW.glob("2*") if (p / "llms-full.txt").exists())


def parse(full_text):
    """Yield (url, title, summary, body) per page. A page starts '# Title', blank, 'URL: ...'."""
    lines = full_text.splitlines()
    starts = [i for i in range(len(lines) - 2)
              if lines[i].startswith("# ") and lines[i + 2].startswith("URL: " + BASE)]
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(lines)
        block = lines[s:e]
        url = block[2][5:].strip()
        summary = next((l[2:].strip() for l in block[3:8] if l.startswith("> ")), "")
        yield url, block[0][2:].strip(), summary, "\n".join(block).rstrip() + "\n"


# Names that Claude Code, Codex and other agents auto-load as instructions when a file in the folder is
# read (case-insensitive on Windows). A mirrored page must never be saved under one of them.
INSTRUCTION_NAMES = {"agents.md", "agent.md", "claude.md", "claude.local.md", "gemini.md", "llm.md",
                     "llms.md", "copilot-instructions.md", ".cursorrules.md", "codex.md"}


def safe_name(filename):
    return filename[:-3] + ".page.md" if filename.lower() in INSTRUCTION_NAMES else filename


def page_path(url):
    rel = url[len(BASE):].strip("/") or "index"
    rel = re.sub(r"[^A-Za-z0-9/._-]", "_", rel)
    p = Path("pages") / (rel + ".md")
    return p.with_name(safe_name(p.name))


def split(day=None):
    day = day or snapshots()[-1]
    text = (day / "llms-full.txt").read_text(encoding="utf-8", errors="replace")
    pages_dir = OUT / "pages"
    if pages_dir.exists():
        for f in sorted(pages_dir.rglob("*.md"), reverse=True):
            f.unlink()
    index, masked, seen = [], 0, set()
    for url, title, summary, body in parse(text):
        rel = page_path(url)
        if rel in seen:  # duplicate URL in the dump: keep the first
            continue
        seen.add(rel)
        body, n = mask(body)
        masked += n
        f = OUT / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding="utf-8")
        title, _ = mask(title)
        summary, _ = mask(summary)
        index.append({"url": url, "title": title, "summary": summary, "file": rel.as_posix(),
                      "bytes": len(body.encode("utf-8")), "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()})
    with (OUT / "index.tsv").open("w", encoding="utf-8") as fh:
        fh.write("url\ttitle\tfile\tsummary\n")
        for r in index:
            fh.write("\t".join(r[k].replace("\t", " ") for k in ("url", "title", "file", "summary")) + "\n")
    sections = {}
    for r in index:
        top = r["url"][len(BASE):].split("/")[:2]
        key = "/".join(top) or "(root)"
        sections[key] = sections.get(key, 0) + 1
    meta = {"snapshot": day.relative_to(ROOT).as_posix(), "source_sha256": sha256(day / "llms-full.txt"),
            "pages": len(index), "masked_tokens": masked, "sections": dict(sorted(sections.items()))}
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (OUT / "pages.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(f"pages: {len(index)} | masked key-shaped tokens: {masked} | sections: {len(sections)}")
    print(f"index: {(OUT / 'index.tsv').relative_to(ROOT)}")


def diff():
    snaps = snapshots()
    if len(snaps) < 2:
        print("diff: need two snapshots")
        return
    def load(day):
        return {u: hashlib.sha256(b.encode("utf-8")).hexdigest()
                for u, _, _, b in parse((day / "llms-full.txt").read_text(encoding="utf-8", errors="replace"))}
    a, b = load(snaps[-2]), load(snaps[-1])
    added = sorted(set(b) - set(a)); removed = sorted(set(a) - set(b))
    changed = sorted(u for u in set(a) & set(b) if a[u] != b[u])
    print(f"{snaps[-2].name} -> {snaps[-1].name}: added {len(added)}, removed {len(removed)}, changed {len(changed)}")
    for tag, lst in (("+", added), ("-", removed), ("~", changed)):
        for u in lst[:200]:
            print(tag, u)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        fetch()
    elif cmd == "split":
        split()
    elif cmd == "refresh":
        split(fetch())
    elif cmd == "diff":
        diff()
    else:
        sys.exit(__doc__)

"""Mirror papers.hanzo.ai, proofs.hanzo.network and the github.com/hanzoai org into a local, searchable copy.

  python -I scripts/hanzo_sites_mirror.py papers   # paper pages (HTML -> text); PDFs linked, not fetched
  python -I scripts/hanzo_sites_mirror.py proofs   # the proofs index page (sources: hanzoai/proofs)
  python -I scripts/hanzo_sites_mirror.py github   # org repo metadata + each non-archived repo's README (gh, read-only)
  python -I scripts/hanzo_sites_mirror.py all

Raw responses go to evidence/hanzo-docs/<date>/{papers,proofs,github}/ unmodified. Derived text goes
to data/hanzo-docs/{papers,proofs,github}/ with key shapes masked (same masks as hanzo_docs_mirror.py),
plus data/hanzo-docs/index-<source>.tsv. Prints counts only. Standard library plus the gh CLI.
"""
import concurrent.futures as cf
import datetime as dt
import html
import json
import re
import subprocess
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hanzo_docs_mirror import OUT, RAW, ROOT, UA, mask, safe_name  # noqa: E402

# Upstream agent-instruction files: never checked out (an agent reading a nearby file would auto-load them).
SPARSE_EXCLUDE = ["!*.pdf", "!*.png", "!*.jpg", "!AGENTS.md", "!CLAUDE.md", "!CLAUDE.local.md", "!GEMINI.md",
                  "!LLM.md", "!LLMS.md", "!llm.md", "!agents.md", "!claude.md", "!.cursorrules",
                  "!copilot-instructions.md"]

DAY = RAW / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
ORG = "hanzoai"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


class Text(HTMLParser):
    """HTML to plain text: drops script/style/nav, keeps headings and paragraphs on their own lines."""
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "head"}
    BLOCK = {"p", "div", "section", "article", "li", "tr", "br", "pre", "table", "ul", "ol", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.hrefs = [], 0, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.hrefs.append(href if href.startswith(("http", "/")) and not href.startswith("/_next") else "")
        if tag in self.SKIP:
            self.skip += 1
        elif not self.skip and re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif not self.skip and tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag == "a" and self.hrefs:
            href = self.hrefs.pop()
            if href and not self.skip:  # keep link targets (e.g. proof "Source" links to .lean files)
                self.out.append(f" <{href}>")
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif not self.skip and (tag in self.BLOCK or re.fullmatch(r"h[1-6]", tag)):
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def to_text(page):
    p = Text()
    p.feed(page)
    t = "".join(p.out)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", t)
    return "\n".join(l.strip() for l in t.splitlines()).strip() + "\n"


def title_of(page):
    m = re.search(r"<title>(.*?)</title>", page, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def write_index(name, rows):
    with (OUT / f"index-{name}.tsv").open("w", encoding="utf-8") as fh:
        fh.write("url\ttitle\tfile\tsummary\n")
        for r in rows:
            fh.write("\t".join(mask(str(r[k]).replace("\t", " ").replace("\n", " "))[0]
                               for k in ("url", "title", "file", "summary")) + "\n")


def save(kind, name, raw, text, ext=".html"):
    rdir, ddir = DAY / kind, OUT / kind
    rdir.mkdir(parents=True, exist_ok=True)
    ddir.mkdir(parents=True, exist_ok=True)
    (rdir / safe_name(name + ext)).write_text(raw, encoding="utf-8")
    body, n = mask(text)
    out = safe_name(name + ".md")
    (ddir / out).write_text(body, encoding="utf-8")
    return f"{kind}/{out}", n


def papers():
    base = "https://papers.hanzo.ai/"
    home = get(base)
    slugs = sorted(set(re.findall(r'href="/([a-z0-9][a-z0-9-]*)/"', home)))
    rows, masked = [], 0
    f, n = save("papers", "index", home, to_text(home))
    rows.append({"url": base, "title": title_of(home), "file": f, "summary": "papers.hanzo.ai home: list of papers"})
    masked += n
    for s in slugs:
        url = base + s + "/"
        page = get(url)
        text = to_text(page)
        f, n = save("papers", s, page, f"URL: {url}\nPDF: {base}pdfs/{s}.pdf\n\n" + text)
        masked += n
        first = next((l for l in text.splitlines() if len(l) > 80), "")
        rows.append({"url": url, "title": title_of(page), "file": f, "summary": first[:240]})
    write_index("papers", rows)
    print(f"papers: {len(slugs)} pages + home | masked {masked}")


def proofs():
    url = "https://proofs.hanzo.network/"
    page = get(url)
    f, n = save("proofs", "index", page, f"URL: {url}\nSource: https://github.com/{ORG}/proofs\n\n" + to_text(page))
    write_index("proofs", [{"url": url, "title": title_of(page), "file": f,
                            "summary": "Formal proofs index (Lean 4 / Coq); sources in github.com/hanzoai/proofs"}])
    print(f"proofs: 1 page | masked {n}")


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    return r.returncode, r.stdout


def github():
    code, out = gh("api", "--paginate", f"orgs/{ORG}/repos?per_page=100&type=public",
                   "--jq", ".[] | {name, description, archived, fork, language, topics, pushed_at,"
                           " stargazers_count, default_branch, html_url, homepage}")
    if code:
        sys.exit("github: repo listing failed")
    repos = [json.loads(l) for l in out.splitlines() if l.strip()]
    rdir = DAY / "github"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "repos.json").write_text(json.dumps(repos, indent=1), encoding="utf-8")
    live = [r for r in repos if not r["archived"]]

    def readme(r):
        c, body = gh("api", "-H", "Accept: application/vnd.github.raw", f"repos/{ORG}/{r['name']}/readme")
        return r, (body if c == 0 else "")

    rows, masked, missing = [], 0, 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r, body in ex.map(readme, live):
            head = (f"# {r['name']}\n\nURL: {r['html_url']}\nDescription: {r['description'] or ''}\n"
                    f"Language: {r['language'] or ''} | Topics: {', '.join(r['topics'] or [])} | "
                    f"Stars: {r['stargazers_count']} | Pushed: {r['pushed_at']} | Fork: {r['fork']}\n"
                    f"Homepage: {r['homepage'] or ''}\n\n---\n\n")
            if not body:
                missing += 1
            f, n = save("github", r["name"], body, head + (body or "(no README)\n"), ext=".md")
            masked += n
            rows.append({"url": r["html_url"], "title": r["name"], "file": f,
                         "summary": (r["description"] or "")[:240]})
    archived = [r for r in repos if r["archived"]]
    rows += [{"url": r["html_url"], "title": r["name"] + " (archived)", "file": "",
              "summary": (r["description"] or "")[:240]} for r in archived]
    write_index("github", sorted(rows, key=lambda x: x["title"].lower()))
    print(f"github: {len(repos)} repos ({len(archived)} archived) | READMEs {len(live) - missing}, "
          f"missing {missing} | masked {masked}")


SOURCE_REPOS = ("papers", "proofs")  # full LaTeX / Lean / Coq sources behind the two sites
REPOS = RAW / "repos"


def sources():
    """Shallow, blobless, sparse clones without PDFs. Read-only: nothing is built or executed."""
    REPOS.mkdir(parents=True, exist_ok=True)
    info = {}
    for name in SOURCE_REPOS:
        dest = REPOS / name
        git = ["git", "-c", "core.hooksPath=NUL", "-C", str(dest)]
        if not (dest / ".git").exists():
            subprocess.run(["git", "-c", "core.hooksPath=NUL", "clone", "--quiet", "--depth", "1",
                            "--filter=blob:none", "--no-checkout", f"https://github.com/{ORG}/{name}.git",
                            str(dest)], check=True, timeout=600)
            subprocess.run(git + ["sparse-checkout", "set", "--no-cone", "/*", *SPARSE_EXCLUDE], check=True)
            subprocess.run(git + ["checkout", "--quiet"], check=True, timeout=600)
        else:
            subprocess.run(git + ["sparse-checkout", "set", "--no-cone", "/*", *SPARSE_EXCLUDE], check=True)
            subprocess.run(git + ["pull", "--quiet", "--depth", "1", "--ff-only"], check=True, timeout=600)
        sha = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        files = [p for p in dest.rglob("*") if p.is_file() and ".git" not in p.parts]
        info[name] = {"sha": sha, "files": len(files), "bytes": sum(p.stat().st_size for p in files)}
        print(f"source {name}: {sha[:10]} | files {len(files)}")
    (REPOS / "sources.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


if __name__ == "__main__":
    cmds = {"papers": [papers], "proofs": [proofs], "github": [github], "sources": [sources],
            "all": [papers, proofs, github, sources]}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    for fn in cmds[sys.argv[1]]:
        fn()
    print(f"raw: {DAY.relative_to(ROOT)} | derived: {OUT.relative_to(ROOT)}")

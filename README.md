# hanzo-lab-tools

Small, standard-library tools for working with [Hanzo AI](https://hanzo.ai) from the command line
without leaking credentials into terminals, logs or AI-assistant transcripts.

Every script prints names, counts, lengths and whitelisted fields only. None of them prints an API
key, key id or secret value.

## Scripts

| Script | What it does |
|---|---|
| `scripts/hanzo_key_audit.py` | Read-only audit through the `hanzo` CLI. `list` shows each key's name, status, budget, spend and expiry. `raw <subcommand>` runs only read verbs (list, get, balance, usage, credits, tier, ...) and refuses any write verb. |
| `scripts/hanzo_key_update.py` | Updates one active key found by **name** (budget, rate, model limit, expiry). Dry run by default; `--apply` runs it and reads the key back. Never prints the id. |
| `scripts/hanzo_key_to_clipboard.py` | Mints a small capped key for a GUI that stores it itself. Puts it on the Windows clipboard, excluded from clipboard history and cloud sync, and clears it after N seconds. |
| `scripts/scan_key_shapes.py` | Scans a Git repo's tracked files for `sk-`/`pk-` key shapes, and, if `HANZO_API_KEY` is set, for the live value in files and all history. Prints paths and counts only. |
| `scripts/hanzo_docs_mirror.py` | Mirrors docs.hanzo.ai (`llms-full.txt`) into per-page Markdown with an index, masking key-shaped examples. `diff` lists pages added, removed and changed between snapshots. |
| `scripts/hanzo_sites_mirror.py` | Mirrors papers.hanzo.ai, proofs.hanzo.network and the public hanzoai GitHub READMEs the same way. It uses sparse clones that never check out agent-instruction files. |
| `scripts/hanzo_models.py` | Saves the public model catalog (no key needed). Python because api.hanzo.ai requires TLS 1.3, which Windows 10's built-in TLS does not support (so Windows PowerShell web commands fail there too; PowerShell on Linux works). |
| `scripts/Test-HanzoApi.ps1` | Lists models and makes one tiny chat call with `HANZO_API_KEY`, printing status and token usage only. |

`integrations/hanzo-mcp.example.json` is an inactive MCP server example. `templates/` holds a task
template and an env example. `docs/HANZO_INTEGRATION.md` is a review of the Hanzo documentation set.

## Requirements

- Python 3.10+ (standard library only). Run scripts with `python -I`.
- The `hanzo` CLI for the key and billing scripts. The `gh` CLI for the GitHub mirror.
- Windows and PowerShell 7 for the clipboard and `.ps1` scripts.

## Tests

```powershell
python -I -m unittest discover -s tests
```

## Notes

- `hanzo_key_update.py --apply` and `hanzo_key_to_clipboard.py` change your account. Read the dry-run
  output first.
- Masking and redaction are pattern-based. They reduce the risk of printing a secret; they do not
  guarantee it.
- Not affiliated with Hanzo AI.

## License

MIT. See [LICENSE](LICENSE).

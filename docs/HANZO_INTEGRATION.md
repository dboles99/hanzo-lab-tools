# Hanzo documentation and optional integration

Reviewed 2026-11-15 from the twelve user-provided official documentation links.
These are provider descriptions, not proof of deployment in hanzo-go/lz4.
The local task lab works without Hanzo, Node, Rust, an API key, or a wallet.

| Official page | Relevance to this workspace | Integration decision |
|---|---|---|
| [Agents](https://docs.hanzo.ai/docs/agents/) | Documents agent onboarding, API access and Kai tools including kai_injection_screen and kai_command_guard | Treat as optional external screening. No agent or wallet is provisioned. |
| [Docs](https://docs.hanzo.ai/docs/) | Platform entry point and service overview | Use as navigation; verify operational details against specific references. |
| [Guides](https://docs.hanzo.ai/docs/guides/) | Shows tasks through CLI, SDK, HTTP and MCP | Prefer simple read-only HTTP discovery first. |
| [Models](https://docs.hanzo.ai/docs/models/) | Describes Enso routing, Kai decisions, Zen generation and Guard oversight | Discover live model IDs rather than hardcode example names. |
| [API](https://docs.hanzo.ai/docs/openapi/) | Capability catalog and bearer authentication | Future adapters should use the exact current schema. |
| [SDK index](https://docs.hanzo.ai/docs/sdks/) | Current generated-client coordinates | Lists hanzoai for Python and hanzo-client for Rust; reconcile with individual SDK pages before choosing a version. |
| [CLI](https://docs.hanzo.ai/docs/cli/) | Generated capability commands | Do not embed the page's shell-pipe installer in the Windows setup. |
| [MCP](https://docs.hanzo.ai/docs/mcp/) | Editor-side server, local execution tools and cloud connectors | Example JSON is provided, inactive; enabling it adds tool capabilities and is a separate action. |
| [Python](https://docs.hanzo.ai/docs/sdks/python/) | Distinguishes hanzo AI/agents and hanzoai Cloud | Natural fit for notebook experiments, but the page's Hanzo client examples differ from the generated-client presentation in the SDK index. No unverified Python client call is shipped as working code. |
| [Rust](https://docs.hanzo.ai/docs/sdks/rust/) | Describes an async client and a git dependency | Page says hanzo is not published, while the index lists hanzo-client. Coordinate/API drift requires verification before adding Rust. |
| [App](https://docs.hanzo.ai/docs/sdks/app/) | @hanzo/app React host components for a future UI | Optional later UI, not a replacement for SQLite/Jupyter. No frontend is installed in this lab. |
| [AST](https://docs.hanzo.ai/docs/sdks/ast/) | @hanzo/ast records interactions, feedback and outputs for training/evaluation | This means AI Structured Training, not abstract syntax tree analysis or an AI-authorship detector. Keep collection disabled; local evidence has no automatic telemetry upload. |

## What this changes about the security finding

The agents page explicitly documents `kai_injection_screen`; the models page
also describes Guard safety/oversight and an adversarial testing space. Hanzo
therefore documents injection-screening capabilities. Public lz4 workflow and PR
evidence still show only an attempted Copilot review, stopped by quota. Do not
infer that Hanzo's documented Kai/Guard features are wired into this repository.

AST's browser auto-init is documented as capturing navigation, clicks and form
events with redaction controls. That is data collection, not proof of prompt
injection or source-code inspection. It is not loaded by this package or its
notebook HTML. Any later AST integration should collect only explicitly selected,
redacted task events and feedback; never credentials or private model reasoning.

## Version and source verification limits

The SDK index and individual Python/Rust pages present different client names,
examples and maturity claims. This could reflect release generations or stale
documentation; it is not evidence of deception. Attempts to read pyproject.toml
and README.md in `hanzo-py/sdk` returned no readable file through the connector;
Cargo.toml and README.md in `hanzo-rs/sdk` returned 404. These specific source reads
were not verified. Do not interpret that as proof the projects do not exist.
No SDK was installed or authenticated API functionality tested in this task.

## Optional next integration

1. Use `scripts/Hanzo-Models.ps1` to save a read-only live model catalog when you
   choose to inspect the service. It sends no task evidence and no credential.
2. Inspect the inactive MCP example under integrations/. It follows the documented
   `npx -y hanzo mcp` shape. Verify/pin a package release before use; do not copy
   credentials into a tracked configuration file.
3. If enabling Kai later, fetch the actual MCP tool schema before calling
   kai_injection_screen. No guessed input contract or fake score is included.
4. Store any later model judgment as an attributed observation with model/version,
   input hash and timestamp. Keep deterministic policy and human decisions separate.

The current package uses deterministic local text indicators and manual review.
No account linking, AI inference, telemetry, paid calls, or MCP activation occurs
during installation.


# Security policy

## Report privately

For a suspected vulnerability, use **Security → Report a vulnerability** on the [repository security page](https://github.com/ivesacigegov85-prog/evalspindle/security) if available. If private vulnerability reporting is unavailable, use a private channel you already share with a maintainer or ask for a reporting channel without disclosing the vulnerability. Do not post real credentials, private datasets or detailed vulnerability information in a public issue.

Include the affected version and OS, a minimal synthetic reproduction, affected boundaries, observed impact and any safe workaround. Only the current candidate and main development branch are under active review. No security response SLA or independent audit is claimed.

## Operating boundary

**Local and single user.** The server has no login, role model or tenant isolation. Loopback binding, accepted Host values, same-origin write checks and restrictive response headers reduce accidental exposure. Other software running as the local user can still reach the API. Do not expose it directly to a LAN or the public internet. Use a dedicated OS account and a separate database for each trust boundary.

**Treat executable integrations as code.** Importing a task definition never installs a plugin. Trusted CLI plans can execute arbitrary argv, Python targets and installed extensions. A fresh worker directory and a reduced environment are useful hygiene. They are not a security sandbox. In-process plugins can read the environment, block cancellation, access files or make network calls. Review them and use external isolation where necessary. Never give unreviewed code a credentialed runner.

**Keep sensitive data out of tasks.** Store keys only in private environment variables or an appropriate secret manager. Do not embed them in prompts, paths, configuration URLs, identifiers, benchmark inputs or logs. The engine filters known credential fields, common token patterns, selected environment values and private reasoning fields. Direct transports select public content. Local argv is omitted from reports. Redaction is best effort and cannot reliably recognize arbitrary transformed or unknown secrets.

**Control evidence access.** Prompts, examples, file changes, tool calls, outputs and optional snapshots are persisted in plaintext by default. Protect storage and backups. Review all six export formats before sharing. Deleting an HTML report does not remove its database record or backup. Use synthetic inputs whenever possible.

**Prefer a decision brief for review.** The [analysis workflow](docs/analysis.md) can omit raw replies and event payloads while preserving measurements, task identifiers and failed check kinds. Review identifiers and plugin names for sensitive text. An archive with a redacted task can no longer prove that task's original fingerprint. Use a fresh synthetic fixture for any shared baseline. The [archive verifier](docs/reports.md) checks internal consistency and cannot authenticate the person who supplied an export.

**Review billing separately.** A matching plan code records a reviewed configuration. It is repeatable and offers no authentication or provider-side spending guarantee. Inspect [billing semantics](docs/pricing.md), restrict provider accounts and retain unresolved reservations. Local proxies and plugins can make chargeable requests outside the built-in budget controls.

## Safe operation

- Install from a reviewed revision or verify the release checksums. Use locked dependencies, pinned CI actions and an isolated environment.
- Review task scope, tools, assertions and cost caps before running any external model. The optional judge receives reference answers.
- Keep hidden reasoning, session cookies, tokens and customer data out of traces. If a secret appears, revoke or rotate it, restrict the affected database and artifacts, then investigate with redacted samples.
- Back up the database before changing versions. Test restoration against an isolated copy. The candidate creates new tables on startup and has no automatic destructive schema migration.
- Run CI on synthetic data without provider secrets. Review workflow changes before enabling them on a privileged runner.

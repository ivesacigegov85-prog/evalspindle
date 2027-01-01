# Install and deploy

EvalSpindle is a single-user workspace. The CLI and API share a database, and the server can serve a prebuilt Studio. Keep the HTTP port private. No account provider or user management is included.

## Option 1 · Core only

Install Python 3.11 or newer in an isolated virtual environment, then install from a checkout.

```sh
python -m pip install .
evalspindle --db :memory: run starter
```

Use `python -m pip install ".[agents]"` for the optional OpenAI Agents SDK or `python -m pip install ".[postgres]"` for PostgreSQL. Use `python -m pip install ".[web,postgres,agents]"` for all optional integrations. The Python package does not require Node. A raw source checkout has no compiled frontend until you build it.

## Option 2 · Docker Compose

Install a current [Docker Compose](https://docs.docker.com/compose/intro/compose-application-model/) environment with Linux containers. From the repository root, run the following.

```sh
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail 50 studio
```

Wait for [the health endpoint](http://127.0.0.1:8765/api/health), then visit [Studio](http://127.0.0.1:8765). A first build fetches pinned multi-architecture base images, pnpm, uv and locked dependencies. The runtime executes as UID/GID 10001 with dropped Linux capabilities, read-only root, a temporary directory and a named volume at `/data`. No Docker socket or host working tree is mounted. The Compose port is published only on 127.0.0.1.

Set `EVALSPINDLE_PORT` in the launching shell to select another local port. Set `EVALSPINDLE_DEMO=0` for a blank new workspace. The default value 1 runs the walkthrough only when there are no prior runs. Compose sets `EVALSPINDLE_ALLOW_MODELS=0`. Its runtime includes the web and PostgreSQL extras. Use the trusted host CLI with the agents extra for SDK experiments.

```sh
python scripts/smoke_api.py
docker compose down
docker compose up -d --no-build
```

Wait until ready and run `python scripts/smoke_api.py --existing RUN_ID` with the printed ID. This checks the original report, tool observation, six attachments and stored counters. Add `--port PORT` for a non-default port. Ordinary `down` preserves volumes. The `--volumes` flag permanently removes project data. Never use it on a workspace you intend to retain.

### Optional PostgreSQL service

Use a fresh, unique URL-safe password without delimiter characters. In bash or zsh, set it for the current shell with `export EVALSPINDLE_PG_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"`. In PowerShell use `$env:EVALSPINDLE_PG_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(32))"`. Persist the same value securely for subsequent starts. Neither example prints it to the console.

```sh
docker compose -f compose.yaml -f compose.postgres.yaml config --quiet
docker compose -f compose.yaml -f compose.postgres.yaml up --build -d
```

The override provisions PostgreSQL 18 with its own volume, waits for readiness and passes a DSN inside the Compose network. There is no published database port. The SQLite and PostgreSQL databases are independent. Switching configuration does not migrate history. Avoid sharing the expanded Compose configuration or environment variables. Stop with the same pair of `-f` options followed by `down`.

## Option 3 · Build Studio from source

Use Node 24, pnpm 11.25.0, uv 0.14.0 and Python 3.12 for the reference toolchain. Install pnpm in an isolated development toolchain if not already available. From the repository root, run the following.

```sh
uv sync --frozen --extra web --extra postgres --python 3.12
pnpm --dir web install --frozen-lockfile
pnpm --dir web build
uv run --no-sync evalspindle studio --demo
```

Vite writes to `evalspindle/static`. A wheel built after that step embeds the assets. To install a bundled wheel, run `python -m pip install "./dist/evalspindle-1.0.0rc3-py3-none-any.whl[web]"` from the directory containing `dist`. Start `evalspindle studio --demo`. No frontend toolchain is required on the receiving machine.

**macOS compatibility.** The commands above omit the optional OpenAI Agents SDK. The locked SDK depends indirectly on `cryptography` 51.0.1. [Upstream dropped Intel macOS support in version 49](https://cryptography.io/en/latest/changelog/). On an Intel Mac use the core package, Studio and direct HTTP adapters, including OpenAI Responses. For the SDK choose a supported architecture and add `--extra agents`. The [verification record](verification.md) describes the platform checks performed.

During frontend development keep the API on port 8765 and run `pnpm --dir web dev` in a second terminal. The dev server proxies `/api` on 127.0.0.1. If the root returns a JSON setup message, the installed package lacks the UI assets. Rebuild and reinstall, or start the editable checkout.

## Data operations

- SQLite defaults to `.evalspindle/studio.sqlite3`. Use `--db PATH` or `EVALSPINDLE_DB` to select another workspace. `:memory:` lasts only for that connection.
- PostgreSQL accepts `postgresql://` or `postgresql+psycopg://` DSNs. Supply them through a private environment configuration. The application creates its own tables. Choose an empty, dedicated schema and a role scoped to this workspace.
- Stop writers before copying SQLite. Include WAL and shared-memory files when present or use SQLite's backup API. Use standard PostgreSQL backup tooling for that backend. Restore to a separate workspace and compare a known run ID before switching over.
- Use one Uvicorn process per workspace. Network and budget policies are application controls. They do not authenticate clients. Never expose this service directly to an untrusted network. See [security](../SECURITY.md).

### Verify an SQLite backup

Stop active writers first. In the directory containing `.evalspindle`, use the [Python backup API](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup) below. This example opens the source read-only, refuses to overwrite an existing backup and runs an integrity check.

```python
from contextlib import closing
from pathlib import Path
import sqlite3

source = Path(".evalspindle/studio.sqlite3").resolve(strict=True)
dest = Path("studio-backup.sqlite3")
dest.touch(mode=0o600, exist_ok=False)
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
    with closing(sqlite3.connect(dest)) as backup:
        original.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("Backup did not pass the SQLite integrity check")
print(dest)
```

Keep the backup private. Copy it to an isolated test directory and run `evalspindle --db studio-backup.sqlite3 history` there. Pick a known completed ID, export it and compare the JSON with the original. Never restore over the only live copy. For a named Docker volume, run the backup on a trusted host with read access to the volume data and adjust the source path accordingly.

### Rehearse PostgreSQL recovery

Use [pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html) and [pg_restore](https://www.postgresql.org/docs/18/app-pgrestore.html) with a trusted backup and authorized local role. Never restore an untrusted archive on a privileged service. Stop writers and save a known report and run ID first. Make a private, empty directory for the backup. Use the PostgreSQL 18 tools in the database container or on a host with an approved connection. The example assumes local connections to an isolated test server, the default Compose database and role names, and an unused database name `rc2_restore`. The role needs permission to create that database. Stop on **any** error.

```sh
pg_dump -U evalspindle -d evalspindle -Fc -f rc2-review.backup
createdb -U evalspindle -T template0 rc2_restore
pg_restore --exit-on-error -U evalspindle -d rc2_restore rc2-review.backup
psql -v ON_ERROR_STOP=1 -U evalspindle -d evalspindle -Atc "SELECT 'runs',count(*) FROM runs UNION ALL SELECT 'cells',count(*) FROM cells"
psql -v ON_ERROR_STOP=1 -U evalspindle -d rc2_restore -Atc "SELECT 'runs',count(*) FROM runs UNION ALL SELECT 'cells',count(*) FROM cells"
```

Copy the archive to protected storage outside the container before removing the container. Matching counts alone are insufficient. Connect an isolated copy of the application to the restored database. Compare a known run, all six exports and a replay with the original. Check outstanding reservations and saved definitions before switching over. If verification fails, retain both copies, keep writers stopped and investigate. For rollback, use the previous application with a verified pre-upgrade copy. Never point two writers at the original workspace during recovery.

[Dockerfile reference](https://docs.docker.com/reference/dockerfile/), [Compose services](https://docs.docker.com/reference/compose-file/services/), [uv Docker integration](https://docs.astral.sh/uv/guides/integration/docker/) and [pnpm Docker guidance](https://pnpm.io/docker) inform this build.

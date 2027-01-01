# Preparing a release candidate

A release requires a maintainer decision. None of the local checks below publishes packages, modifies repository visibility or creates a Git tag. Work in a clean, reviewed checkout. Keep credentials and local configuration out of the build context.

## 1. Freeze the candidate

- Select one Python-compatible version. Update `pyproject.toml`, `evalspindle/__init__.py`, `web/package.json`, lockfiles, the README files and [the change log](../CHANGELOG.md). The web version must normalize to the same version under Python packaging rules.
- Review breaking changes, the storage migration path, current model documentation, effective pricing dates, third-party notices, action revisions and base image digests.
- Run the [contributor checks](../CONTRIBUTING.md), the [offline gate example](ci.md) and `python scripts/check_docs.py --exercise`. Confirm all required platforms and dependencies in [verification](verification.md). Record any missing evidence.
- Inspect actual UI screenshots and regenerated schemas. Keep reports free of personal data. Verify the Git tree contains no credentials, model weights, browser build outputs, databases or traces.

## 2. Build both artifacts

Use an isolated checkout. The source manifest lists top-level documents explicitly. Reports under `artifacts/` stay out of the source distribution. When Git metadata is present, the release checker rejects any untracked source member except generated Studio assets and package metadata. Inspect the generated assets and compare a second build before upload.

With uv, Node and pnpm installed, run these commands from the checkout root. Use a clean output directory for every version.

```sh
uv sync --frozen --all-extras --python 3.12
pnpm --dir web install --frozen-lockfile
pnpm --dir web check
pnpm --dir web build
uv run --no-sync python -m build --no-isolation
uv run --no-sync python scripts/check_release.py --tag v1.0.0rc3
```

Use the actual candidate tag for the last argument. The build creates a source archive and then builds its wheel from that archive. The verification script checks versions, file integrity, the Python typing marker, Studio assets, task packs, development materials and exclusions. The script writes `dist/SHA256SUMS`. The Docker build also checks for `py.typed` and a nonempty Studio entry point inside the installed package. Recompute digests after any rebuild. Compare the downloaded files with a trusted copy of the checksums.

For a reproducibility check, build a second independent copy of the same Git tree on the same toolchain. Use the same locked dependencies and retain the tracked line endings. Compare both entries in `SHA256SUMS`. If a digest differs, compare the archive members and their byte contents before distributing either copy. Local timing profiles go in `artifacts`. Do not regenerate checked-in observations while assembling a release.

## 3. Test a clean installation

Leave the checkout or change to a new directory. Create a fresh virtual environment and use the absolute path to the wheel. The following uses a representative POSIX path.

```sh
python -m venv isolated
isolated/bin/python -m pip install /path/to/dist/evalspindle-1.0.0rc3-py3-none-any.whl
isolated/bin/evalspindle --db :memory: run core --quiet --min-success 1
isolated/bin/python -m pip install "/path/to/dist/evalspindle-1.0.0rc3-py3-none-any.whl[web]"
isolated/bin/evalspindle studio
```

On Windows replace `isolated/bin/` with `isolated\Scripts\`. Run `python scripts/smoke_api.py` from another terminal in the checkout. Save its run ID, restart the same service in the same directory and pass `--existing RUN_ID` to verify persistence. For a core-only installation, run the new environment's Python with `-I scripts/smoke_install.py --core-only` from the checkout. This checks the installed CLI in a new directory, all six exports, the GitHub summary and a deliberate regression. Repeat the core install in a second environment with the source archive. Verify the [Compose deployment](deployment.md), database backup path and an upgrade from the previous candidate.

### Compare a bundled wheel with the runtime image

Build the wheel above and run `docker compose build` from the same revision. Save the following as a temporary Python file and run it from the checkout root with exactly one EvalSpindle wheel in `dist`. This passes the wheel through standard input to a read-only container without network access or host directory mounts. Compare only files under the installed `evalspindle/` directory. Bytecode caches, packaging metadata outside that directory and dependencies are excluded.

```python
from pathlib import Path
import subprocess

wheel, = Path("dist").glob("evalspindle-*-py3-none-any.whl")
verify = """
import io, sys, sysconfig, zipfile
from pathlib import Path

base = Path(sysconfig.get_path("purelib"))
installed = {
    p.relative_to(base).as_posix()
    for p in (base / "evalspindle").rglob("*")
    if p.is_file() and "__pycache__" not in p.parts
}
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as package:
    expected = {
        p for p in package.namelist()
        if p.startswith("evalspindle/") and not p.endswith("/")
    }
    changed = {
        p for p in expected & installed if (base / p).read_bytes() != package.read(p)
    }
    if not expected or installed != expected or changed:
        raise SystemExit(f"Package differs: {sorted((installed ^ expected) | changed)}")
    print(f"Verified {len(installed)} installed files against the wheel")
"""
subprocess.run(
    ["docker", "run", "--rm", "-i", "--pull=never", "--network=none", "--read-only",
     "evalspindle:local", "python", "-I", "-B", "-c", verify],
    input=wheel.read_bytes(),
    check=True,
)
```

Compare frontend toolchains and build inputs if a bundled asset differs. Check the build context and package file lists when a runtime file is missing.

Also run `python -I scripts/check_controls.py` with the installed interpreter. It should accept 36 references, reject 36 non-answers and 36 near misses, and reject all 12 correct outputs submitted without required tools. The installed CLI smoke test verifies project initialization, collision handling, an intentionally failing agent, the fix, in-memory archive review and enforced decisions. Check that a reviewed copy of the SDK, CLI and Studio can open the same saved evidence.

## 4. Review the draft

The [tag workflow](../.github/workflows/release.yml) selects stable `vX.Y.Z` tags with [GitHub's tag filters](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet). It calls the verification matrix, checks the package version, builds artifacts, verifies an isolated install and creates a **draft** GitHub release. Only the draft job requests write permission. An authorized maintainer controls tag creation, hosted runner costs, repository visibility and any subsequent publication. No PyPI, npm or container registry publication step is configured.

For a locally validated candidate such as `v1.0.0rc3`, pin the reviewed commit and mark the GitHub release **pre-release**. The tag filter excludes these candidates. Attach the wheel, source distribution and `SHA256SUMS` from the verified build. State which platforms were tested. Check the tag target and download the public assets to verify the hashes again. The separate verification workflow still runs on normal pushes to main and pull requests.

Compare checksums and test reports, inspect generated release notes, mark candidates as prereleases and identify known limitations. If any gate fails, keep the draft unpublished. Fix the source and use a fresh version for a changed distributed artifact. Do not move published tags. For rollback, preserve database backups, revert to a reviewed prior package and retest without writing newer schemas to the only copy of stored evidence.

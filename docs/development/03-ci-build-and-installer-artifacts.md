# ECUBE CI Build and Installer Artifact Contract

| Field | Value |
|---|---|
| Title | CI Build and Installer Artifact Contract |
| Purpose | Defines the contract between GitHub Actions build workflows and the native installer, including expected artifacts and naming conventions. |
| Updated on | 12/20/26 |
| Audience | Developers, release engineers. |

## Purpose

This document defines the contract between GitHub Actions build workflows and the native installer (`install.sh`).

CI and local artifact packaging are intentionally aligned through a single external entrypoint: `scripts/package-local.sh`.

Use this as the source of truth when changing:

- GitHub Actions packaging workflows
- release artifact names or contents
- installer package extraction/copy logic

---

## Workflows That Build Installer Artifacts

### 0) Tag-and-draft-release workflow

File: `.github/workflows/tag-release.yml`

Trigger:

- `workflow_dispatch`
- `push` to `main` when `pyproject.toml` changes

Output:

- Reads `[project].version` from `pyproject.toml`
- Derives the release tag as `v<version>`
- Creates a GitHub Release in **draft** state if that tag does not already exist
- Skips safely if the matching tag already exists

### 1) Build artifact workflow (CI/internal artifact)

File: `.github/workflows/build-artifact.yml`

Trigger:

- `workflow_dispatch`
- `push` to `main`

Output:

- Uploads build artifacts to GitHub Actions artifact storage (not GitHub Release assets)
- Artifact base name: `ecube-package-<short_sha>`
- Files produced:
  - `ecube-package-<short_sha>.tar.gz`
  - `ecube-package-<short_sha>.sha256`
- Stamps `pyproject.toml` in the CI workspace with a development build version of the form `<base>.dev+<short_sha>` before packaging; this change is included in the artifact only and is not committed back to the repository

### 2) Public release asset publication

Handled by: `.github/workflows/tag-release.yml`

Output:

- Uploads assets directly to the draft GitHub Release it creates
- Artifact base name: `ecube-package-<release_tag>`
- Files produced:
  - `ecube-package-<release_tag>.tar.gz`
  - `ecube-package-<release_tag>.sha256`

---

## How to Publish a Release

This repository publishes installer assets when a GitHub Release is **published**. Release tags are created automatically from the version declared in `pyproject.toml`.

### Prerequisites

1. Changes are merged to `main`.
2. CI is green on `main`.
3. `pyproject.toml` contains the intended release version under `[project].version` (example: `0.3.0`).

### Recommended release flow

1. Update `[project].version` in `pyproject.toml` on a branch and merge it to `main`.
2. Wait for `.github/workflows/tag-release.yml` to run.
3. Open GitHub: **Releases** and review the newly created draft release for tag `vX.Y.Z`.
4. Edit the title or release notes if needed.
5. Click **Publish release**.

### Manual recovery / on-demand run

If the automatic run was skipped or needs to be re-run, you can start `.github/workflows/tag-release.yml` manually from the GitHub Actions UI.

1. Open GitHub: **Actions** → **Tag and Draft Release on Version Bump**.
2. Click **Run workflow** and choose the branch/ref to run against.
3. Ensure `pyproject.toml` on that ref contains the intended release version.
4. Let the workflow create the draft release if the matching `v<version>` tag does not already exist.

Result:

- `.github/workflows/tag-release.yml` has already created the draft release and its `vX.Y.Z` tag.
- It uploads:
  - `ecube-package-<tag>.tar.gz`
  - `ecube-package-<tag>.sha256`

Important:

- Pushing a tag alone does **not** build or upload installer assets.
- Assets are generated when the Release is created (including drafts).
- The canonical release version source is `pyproject.toml`; avoid creating release tags manually unless you are recovering from automation failure.

### Post-publish verification checklist

After publishing, verify all of the following on the release page:

1. Assets exist with exact names:
   - `ecube-package-vX.Y.Z.tar.gz`
   - `ecube-package-vX.Y.Z.sha256`
2. `tag-release.yml` workflow run completed successfully.
3. Optional smoke check:

```bash
curl -LO https://github.com/t3knoid/ecube/releases/download/vX.Y.Z/ecube-package-vX.Y.Z.tar.gz
curl -LO https://github.com/t3knoid/ecube/releases/download/vX.Y.Z/ecube-package-vX.Y.Z.sha256
sha256sum -c ecube-package-vX.Y.Z.sha256
```

4. Optional installer contract check:

```bash
sudo ./install.sh --version vX.Y.Z --yes \
  --pg-superuser-name <pg-superuser> \
  --pg-superuser-pass <pg-superuser-password>
```

Use a non-production host for installer smoke tests.

---

## Package Build Steps (Shared Pattern)

Both workflows invoke the same external script:

- `scripts/package-local.sh`

In CI, workflows call:

- `bash scripts/package-local.sh --artifact-name <artifact_name>`

This script performs the package-generation sequence:

1. Set up Node.js (`actions/setup-node@v4`) with npm cache enabled.
2. Build frontend bundle:
  - `npm ci`
  - `npm run build:help:check`
  - `npm run build`
3. Create `tar.gz` package with a top-level folder transform.
4. Generate SHA-256 checksum file for the tarball.

Generated help is intentionally not rebuilt during packaging. Contributors must regenerate [frontend/public/help/manual.html](../../frontend/public/help/manual.html) before packaging, and the shared packaging path fails if the checked-in help asset is stale.

Local parity command examples:

```bash
# CI-equivalent naming using current git short SHA
bash scripts/package-local.sh --sha "$(git rev-parse --short=8 HEAD)"

# Explicit artifact name (same flag used by CI workflows)
bash scripts/package-local.sh --artifact-name "ecube-package-localtest"
```

Included payload paths in the tarball:

- `install.sh`
- `app/`
- `alembic/`
- `pyproject.toml`
- `alembic.ini`
- `frontend/dist/`
- `README.md`
- `LICENSE`

### Python dependencies are not vendored

The tarball contains ECUBE source only. It carries no wheels or vendored Python packages. Python dependencies are resolved from `pyproject.toml` when `install.sh` runs `pip install -e "${INSTALL_DIR}"` on the target host.

This includes the shared [ecube-copy-engine](https://github.com/t3knoid/ecube-copy-engine) library, which ECUBE pins as a direct git reference (`ecube-copy-engine @ git+https://github.com/t3knoid/ecube-copy-engine@<tag>`). Consequences:

- Packaging itself does not need the library or network access to it.
- Every host or image that installs the package needs `git` and outbound HTTPS to `github.com` at install time.
- CI jobs that run `pip install -e "."` or `pip install -e ".[dev]"` fetch the library the same way. GitHub-hosted runners provide `git`.
- The pinned tag must already exist in `ecube-copy-engine` before a release that references it is built or installed.

See [Build and Deployment § 13.5.1](../design/13-build-and-deployment.md#1351-shared-copy-engine-dependency) for the deployment model and [Copy Engine Implementation § 20.2](../design/20-copy-engine-implementation.md#202-shared-copy-engine-library) for the code boundary.

## Test Host Source Push Helper

For test-host refreshes from a working source checkout, use the Ansible helper in [deploy/ansible/README.md](../../deploy/ansible/README.md).

This helper is intended only for updating an existing native install on a designated test host without producing a tarball first. It pushes the same core payload paths used by the local package flow, refreshes the editable install in the existing virtual environment, updates the served frontend bundle, and restarts `ecube.service`.

Pass the target host through the normal `ansible-playbook` inventory or `-l` options. Keep release-like or production-style deployments on the package artifact flow described in this document.

---

## Installer Contract: What `install.sh` Expects

### A) Release download naming (`--version` mode)

`install.sh --version <tag>` expects GitHub Release assets named exactly:

- `ecube-package-<tag>.tar.gz`
- `ecube-package-<tag>.sha256`

It downloads both from:

- `https://github.com/t3knoid/ecube/releases/download/<tag>/...`

If release naming changes, `--version` installs will fail.

### B) Package content required by installer

When preparing/copying package content into `INSTALL_DIR`, installer logic relies on these paths existing in the extracted package:

- `app`
- `alembic`
- `alembic.ini`
- `pyproject.toml`
- `README.md`
- `LICENSE`
- `frontend/dist`

If any of these are removed or renamed in CI packaging, installs can fail or result in partial deployments.

### C) Frontend-only mode dependency

`--frontend-only` mode requires a pre-built frontend bundle and searches:

1. `${INSTALL_DIR}/frontend/dist`
2. `$(pwd)/frontend/dist`
3. `$(pwd)/dist`

CI packages must continue to provide `frontend/dist` so frontend deployment works without a local frontend build step.

---

## Change Safety Checklist

When editing packaging workflows or installer copy logic, verify all items below:

0. CI workflows continue to call `scripts/package-local.sh` (do not re-introduce duplicated inline tar/checksum logic).

1. Release assets keep the `ecube-package-<tag>.tar.gz` + `.sha256` naming scheme.
2. Tarball still includes all installer-required paths listed above.
3. `frontend/dist` is present in the package.
4. Checksum file format remains compatible with `sha256sum -c`.
5. `docs/operations/01-installation.md` remains accurate for operator-facing install steps.
6. Help-sync verification still runs before frontend packaging, and packaging does not silently rewrite generated help assets in CI.
7. If the `ecube-copy-engine` pin in `pyproject.toml` changed, the referenced tag exists and is pushed in the library repository, and an install from the new package succeeds on a clean host.

---

## Related Documents

- `docs/operations/01-installation.md`
- `docs/testing/01-automated-test-requirements.md`
- `.github/workflows/tag-release.yml`
- `.github/workflows/build-artifact.yml`
- `install.sh`

## References

- [docs/development/00-development-guide.md](00-development-guide.md)
- [docs/operations/01-installation.md](../operations/01-installation.md)

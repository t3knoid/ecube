# ECUBE Installation Guide

| Field | Value |
|---|---|
| Title | ECUBE Installation Guide |
| Purpose | Guides administrators through deploying ECUBE using the automated installer or Docker, including prerequisites and environment validation. |
| Updated on | 12/20/26 |
| Audience | Systems administrators, IT staff. |

## Table of Contents

1. [Deployment Options](#deployment-options)
2. [Deployment Topologies](#deployment-topologies)
3. [Prerequisites](#prerequisites)
4. [Quick Start (native)](#quick-start-native)
5. [CLI Flags Reference](#cli-flags-reference)
6. [Install Modes](#install-modes)
7. [Prepare PostgreSQL](#prepare-postgresql)
8. [Database Configuration](#database-configuration)
9. [TLS Certificates](#tls-certificates)
10. [Post-Install: Setup Wizard](#post-install-setup-wizard)
11. [Upgrade Procedure](#upgrade-procedure)
12. [Uninstall Procedure](#uninstall-procedure)

---

## Deployment Options

| Method | When to use |
|--------|-------------|
| **Automated Installer (`install.sh`)** | Recommended for most deployments on a dedicated Linux host or VM. |
| **Manual installation** | Advanced administrators who want full control of the installation and host provisioning steps instead of using the automated installer. See [02-manual-installation.md](02-manual-installation.md). |
| **Docker Compose** | Dev/lab environments or container-native ops. See [03-docker-deployment.md](03-docker-deployment.md). |

---

## Deployment Topologies

### Topology A: Single Host (recommended for small/medium installs)

One host runs:

- PostgreSQL
- ECUBE backend + frontend (`ecube.service`)

Behavior:

- Uvicorn terminates TLS and serves both the API and the SPA frontend
- Single process, single port (default `8443`)
- Frontend sends API calls to `/api/...`; the application middleware strips the prefix before routing

### Topology B: Enterprise Split Host

Two dedicated hosts:

- DB host: PostgreSQL only
- Backend host: ECUBE backend + frontend (`ecube.service`)

Behavior:

- Backend host serves frontend and API on a single port
- DB host is isolated from client networks

For detailed manual deployment steps for each topology, see [02-manual-installation.md](02-manual-installation.md).

---

## Prerequisites

### Hardware Requirements

**Recommended Minimum:**

- CPU: Quad-core 2.0 GHz x86-64
- RAM: 8 GB
- Storage: 256 GB SSD (for system, database, logs) — installer requires ≥ 2 GiB free
- USB: USB 3.1 hub with ≥4 ports
- Network: 1Gbps Ethernet

**Connectivity:**

- HTTPS network access to identity provider (LDAP, OIDC provider, or local authentication)
- NFS/SMB mount access to evidence source shares
- PostgreSQL 14+ database over network or localhost (the installer does **not** install PostgreSQL)

### Software Requirements

**Operating System:** Ubuntu 20.04 LTS, 22.04 LTS, or later. Debian 11 (Bullseye) and 12 (Bookworm) are also supported. On Debian, the installer sources Python 3.11 entirely from official Debian repositories: Debian 12 ships it in `main`; on Debian 11 the installer enables `bullseye-backports` (the official Debian backports mirror) and installs from there. No third-party script is downloaded or executed.

The installer will:

- Verify Debian/Ubuntu and bail out on unsupported OS.
- Offer to install `python3.11` if it is absent:
  - **Ubuntu:** adds the `deadsnakes/ppa` Ubuntu PPA (`ppa:deadsnakes/ppa`) via `add-apt-repository`.
  - **Debian 12:** installs `python3.11` directly from `main` (no extra source needed).
  - **Debian 11:** adds `bullseye-backports` (official Debian mirror, already trusted by `debian-archive-keyring`) and installs from there.

**ECUBE runtime packages for native/manual hosts:**

The ECUBE service depends on several non-standard OS packages for USB formatting, USB discovery, and NFS/SMB evidence mounts. On Debian/Ubuntu native installs, `install.sh` installs the full required native runtime package set below. Operators preparing a bare-metal or minimal VM host for a manual service install should ensure the same package set is present themselves.

| Package | Purpose |
|---|---|
| `exfatprogs` | Provides `mkfs.exfat` for formatting evidence drives as exFAT. |
| `nfs-common` | NFS client utilities for mounting evidence shares. |
| `cifs-utils` | SMB/CIFS client utilities for mounting evidence shares. |
| `smbclient` | SMB share-discovery support for the Add Mount browse dialog. |
| `usbutils` | Provides `lsusb` and USB enumeration support. |
| `util-linux` | Provides core block and session utilities such as `lsblk`, `blkid`, and `runuser`. |
| `passwd` | Provides `chage` for per-account password aging inspection and enforcement. |
| `libpam-pwquality` | Provides PAM password-complexity enforcement for local accounts and admin resets. |

On minimal Ubuntu installs, ECUBE now attempts to install `linux-modules-extra-$(uname -r)` when that package is available so the native exFAT kernel module is present at runtime.

Troubleshooting note: this package check happens only at install time for the then-current kernel. After a later kernel upgrade, exFAT formatting can still succeed because `exfatprogs` provides `mkfs.exfat`, while exFAT mount attempts can start failing if the matching current-kernel runtime support is no longer present. When that happens, verify the documented `exfatprogs` and `linux-modules-extra-$(uname -r)` prerequisites again for the running kernel.

```bash
sudo apt-get update
sudo apt-get install -y \
  python3.11 python3.11-venv \
  postgresql postgresql-contrib \
  curl openssl git \
  exfatprogs nfs-common cifs-utils smbclient usbutils util-linux \
  passwd libpam-pwquality \
  "linux-modules-extra-$(uname -r)"
```

For NFS share browsing, ensure the host `showmount` command is available. On Debian and Ubuntu hosts this is typically provided by `nfs-common`.

**Required commands (must be present before running `install.sh`):**

- `curl`
- `openssl`
- `systemctl`
- `git`: needed by pip to fetch the `ecube-copy-engine` library (see below). The installer does not install it.

**Network access during install:**

The release package contains ECUBE source only. When the installer builds the Python virtual environment, pip downloads ECUBE's Python dependencies, so the host needs outbound HTTPS access for the duration of the install to:

- `pypi.org` and `files.pythonhosted.org`, for ECUBE's PyPI dependencies.
- `github.com`, for the [ecube-copy-engine](https://github.com/t3knoid/ecube-copy-engine) library. This library provides ECUBE's file copy and SHA-256 hashing engine and is shared with Enclave. It is published on GitHub only, so pip clones it with `git` at the version tag pinned by the ECUBE release.

After installation, ECUBE does not contact these hosts at runtime. Hosts without this access, including fully air-gapped hosts, cannot complete the Python dependency step. For the design rationale, see [Build and Deployment § 13.5.1](../design/13-build-and-deployment.md#1351-shared-copy-engine-dependency).

---

## Quick Start (native)

Download a release package from [GitHub Releases](https://github.com/t3knoid/ecube/releases), extract it, and run the installer as root:

For how CI generates release packages and the installer artifact contract (required package names and contents), see [CI Build and Installer Artifact Contract](../development/03-ci-build-and-installer-artifacts.md).

```bash
tar -xzf ecube-package-<version>.tar.gz
cd ecube-package-<version>
sudo ./install.sh
```

The installer will:

1. Run pre-flight checks (OS, disk space, ports, Python 3.11).
2. Install required host runtime packages for USB formatting, USB discovery, NFS/SMB mount support, and PAM password-policy enforcement (`exfatprogs`, `nfs-common`, `cifs-utils`, `smbclient`, `usbutils`, `util-linux`, `passwd`, and `libpam-pwquality`) on supported Debian/Ubuntu systems, and on Ubuntu also install the current-kernel `linux-modules-extra-*` package when apt provides it.
3. Create the `ecube` system user and add it to required host groups (`plugdev`, `dialout`, and `shadow` when present).
4. Prepare the managed mount roots used by ECUBE (the configured network mount base path, default `/mnt/ecube-network`, and the configured USB mount base path, default `/mnt/ecube`) with service-account ownership and runtime-safe permissions. On first install, set `NETWORK_MOUNT_BASE_PATH` and/or `USB_MOUNT_BASE_PATH` in the installer environment if you need non-default managed mount roots so the generated `.env` and prepared directories stay aligned. Keep the network root as a separate absolute path that does not overlap the USB root.
5. Install the root-owned helper `/usr/local/bin/ecube-write-pwquality-conf` used for atomic updates to `/etc/security/pwquality.conf`.
6. Install `/etc/sudoers.d/ecube-user-mgmt` with narrowly scoped `NOPASSWD` rules for setup OS user/group management, `chage`, password-policy helper writes, mount/unmount operations, selected drive filesystem commands, and explicit admin-triggered runtime repair commands such as `modprobe`.
7. Install `/etc/pam.d/ecube` PAM configuration for local and domain user authentication (detects SSSD at install time and installs an SSSD-enabled or local-only variant accordingly).
8. Ensure the host `/etc/pam.d/common-password` stack includes `pam_pwquality.so local_users_only` and `pam_pwhistory.so remember=12 use_authtok enforce_for_root`, replacing any `pam_cracklib.so` entry, so `chpasswd` enforces ECUBE password policy for locally managed accounts.
9. Seed missing defaults in `/etc/security/pwquality.conf` while preserving any existing administrator-managed values; `enforce_for_root = 1` is always enforced.
10. Set up a Python virtual environment in `<install-dir>/venv` and install ECUBE and its Python dependencies into it, including the `ecube-copy-engine` library cloned from GitHub at the release's pinned tag.
11. Generate a self-signed TLS certificate (skipped with `--no-tls`).
12. Write `<install-dir>/.env` with a random `SECRET_KEY`, empty `SETUP_DEFAULT_ADMIN_USERNAME` (populated later by the superuser creation step), and runtime defaults. `DATABASE_URL` is left empty and configured later via the setup wizard.
13. Write and start the `ecube.service` systemd unit.
14. Deploy the pre-built frontend to `<install-dir>/www` so FastAPI serves the SPA directly (no separate web server required).
15. Optionally configure `ufw` firewall rules.

If you run the installer with `--demo`, place `demo-metadata.json` next to `install.sh` before starting the install. The installer uses that file as trusted bootstrap input for demo accounts, login guidance, shared password behavior, and password-change policy, writes the resulting `DEMO_*` runtime values into `.env`, and then runs the demo bootstrap automatically after migrations complete. If `demo_config.shared_password` is blank, the installer generates a strong shared password, writes it into the installed metadata, prints it in the completion summary, and writes it into `.env` so the login flow can prefill demo sign-in.

At the end it prints a summary with the UI URL, API URL, and service management commands.

ECUBE supports domain-backed user login through the host PAM stack when SSSD is installed and configured on the host. In that case, the installer writes an SSSD-enabled PAM configuration so both local accounts and domain accounts can authenticate to ECUBE.

When PostgreSQL is available locally, the installer also creates (or updates) a PostgreSQL superuser for setup-wizard database provisioning. By default it uses the same credentials as Docker Compose (`POSTGRES_USER`/`POSTGRES_PASSWORD`, falling back to `ecube`/`ecube`). Override with `--pg-superuser-name` and `--pg-superuser-pass`.

**Immediate next step:** open the ECUBE web UI and complete setup:

- HTTPS (default): `https://<hostname>:<api-port>/setup`
- HTTP (`--no-tls`): `http://<hostname>:<api-port>/setup`

---

## CLI Flags Reference

| Flag | Default | Description |
| ------ | --------- | ------------- |
| `--install-dir DIR` | `/opt/ecube` | Root installation directory |
| `--api-port PORT` | `8443` | Port for the service (default: `8443`, or `80` with `--no-tls`) |
| `--no-tls` | — | Disable TLS entirely (plain HTTP, default port 80). Suitable for lab/testing only. |
| `--pg-superuser-name NAME` | `POSTGRES_USER` or `ecube` | Name for the PostgreSQL superuser created during installation. |
| `--pg-superuser-pass PASS` | `POSTGRES_PASSWORD` or `ecube` | Password for the PostgreSQL superuser. |
| `--hostname HOST` | `$(hostname -f)` | Hostname/IP for TLS cert CN |
| `--cert-validity DAYS` | `730` | Self-signed cert validity |
| `--yes`, `-y` | off | Non-interactive / unattended mode. Firewall rules are skipped unless `--firewall-cidr` is provided. |
| `--firewall-cidr CIDR` | *(skip)* | Source CIDR to allow through ufw for the API port (e.g. `192.168.1.0/24`). In `--yes` mode, if omitted the firewall rule is **skipped** (safe default). Use `any` to explicitly open to all sources. |
| `--version TAG` | *(current package)* | Download and install a specific GitHub release tag. Must be exact format: v<major>.<minor>.<patch> (e.g. v0.2.0). Pre-releases, build metadata, and tags without a leading v are not supported. |
| `--demo` | — | Enable demo mode, require a colocated `demo-metadata.json`, and run the demo bootstrap automatically after install-time database setup. |
| `--uninstall` | — | Remove ECUBE from this host |
| `--drop-database` | — | With --uninstall, also drop the configured application database, deregister users from managed `ecube-*` role groups, and remove those managed role groups. Uninstall now fails closed if the drop target cannot be determined safely or the drop fails. |
| `--dry-run` | — | Print all actions without executing them |
| `-h`, `--help` | — | Show this help message |

### Demo Install (`--demo`)

```bash
sudo ./install.sh --demo
```

This mode enables `DEMO_MODE=true`, writes the runtime `DEMO_*` values derived from `demo-metadata.json` into `.env`, ensures the application database is ready, and seeds demo accounts from `demo-metadata.json` located beside `install.sh`. After the appliance setup wizard completes, ECUBE also reruns runtime demo account seeding so newly initialized systems do not need a restart before demo role assignments are present. When the setup wizard itself authenticates with the configured demo admin account, that post-setup reconciliation still creates the remaining demo users but skips an immediate redundant password reset for the just-configured setup account so PAM password-history or unchanged-password rules do not block setup completion. On later service starts, runtime startup reconciliation keeps those demo OS users, DB roles, and shared-password state aligned with the installed `DEMO_*` settings. If `demo_config.shared_password` is blank, the installer generates and prints a strong demo password, stores it in the installed metadata, and writes it into `.env` so demo sign-in can be prefilled and managed through the public auth payload. It does not generate demo metadata, discover USB devices, stage sample content, or create a separate `demo-data` directory.

---

## Install Modes

### Default Install (HTTPS)

```bash
sudo ./install.sh
```

Installs the backend service, deploys the pre-built frontend, and starts `ecube.service`. Uvicorn terminates TLS itself and binds to `0.0.0.0` on port `8443` (configurable with `--api-port`). FastAPI serves both the API and the SPA frontend from a single process — no separate web server is required.

### Plain HTTP Install (`--no-tls`)

```bash
sudo ./install.sh --no-tls
```

Same as the default install but skips TLS certificate generation. Uvicorn listens on port `80` (configurable with `--api-port`). When the service port is below 1024, the systemd unit is configured with `AmbientCapabilities=CAP_NET_BIND_SERVICE` so the unprivileged `ecube` user can bind to it.

Use `--no-tls` only for lab/testing or when TLS termination is handled by an external load balancer.

### Reverse Proxy Install

```bash
sudo ./install.sh --no-tls --api-port 8000
```

Use this mode when nginx, HAProxy, Caddy, or another trusted reverse proxy terminates TLS in front of ECUBE. The installer still deploys the backend service and the pre-built frontend, but uvicorn listens on a private plain-HTTP port intended to be reachable only from the reverse proxy.

Recommended flow:

1. Run `install.sh` with `--no-tls` and a non-public backend port such as `8000`.
2. Configure the reverse proxy to forward `Host`, `X-Forwarded-For`, and `X-Forwarded-Proto` headers.
3. Complete the setup wizard through the reverse proxy URL (for example `https://<proxy-host>/setup`). During rollout, you can instead use `http://<backend-host>:8000/setup` over a trusted network path before the proxy is in place.
4. In the setup wizard, enable trusted reverse-proxy client IP headers for deployments behind a trusted proxy.

Notes:

- This mode is appropriate only when the reverse proxy and ECUBE communicate over localhost or another trusted private network segment.
- If the reverse proxy simply forwards all requests to ECUBE, leave the installer-managed frontend in place.
- If nginx serves the SPA itself and proxies only `/api/` to ECUBE, leave `SERVE_FRONTEND_PATH` empty and set `API_ROOT_PATH=/api` after installation. See the nginx example in [docs/operations/02-manual-installation.md](02-manual-installation.md#81-example-nginx-serving-the-ui-and-proxying-api).

---

## Prepare PostgreSQL

Before running the setup wizard, ensure PostgreSQL is installed, running, and
reachable from the ECUBE host.

In current installer flow, `install.sh` creates (or updates) a PostgreSQL
superuser for setup-wizard provisioning. By default this uses `POSTGRES_USER`/`POSTGRES_PASSWORD` (falling back to `ecube`/`ecube`) — the same defaulting cascade as Docker Compose. The credentials are written to `.env` so the setup wizard can auto-fill them. The setup wizard then uses those admin credentials to:

1. Create/update the ECUBE application role.
2. Create the ECUBE application database.
3. Run Alembic migrations.

You can override the defaults with CLI flags:

```bash
sudo ./install.sh \
  --pg-superuser-name myadmin \
  --pg-superuser-pass '<strong-password>' \
  --firewall-cidr 192.168.1.0/24
```

For fully unattended installs, add `--yes`.  Without `--firewall-cidr`, the firewall step is safely skipped in `--yes` mode:

```bash
sudo ./install.sh --yes \
  --firewall-cidr 10.0.0.0/8
```

If local PostgreSQL access via `sudo -u postgres psql` is not available,
create a PostgreSQL superuser (or a role with `CREATEDB` privilege) manually
and enter those credentials in the setup wizard's database provisioning screen.

---

## Database Configuration

Database configuration is performed in the web setup wizard, not by `install.sh`.

During installation:

1. `.env` is created (or preserved) with `DATABASE_URL` left untouched by the installer.
2. `ecube.service` starts without installer-managed database credential prompts and exports `ECUBE_ENV_FILE=<install-dir>/.env` so runtime writes and reads target the same environment file.
3. The setup wizard (`/setup`) is the required next step to configure database
  connection/provisioning and apply schema migrations.

Notes:

1. On first install, open `https://<hostname>:<api-port>/setup` (or `http://` for `--no-tls`) and complete the database provisioning/configuration step.
2. On upgrades/re-runs, the installer preserves existing `.env`; it does not
  rotate or overwrite `DATABASE_URL`.
3. On upgrades/re-runs, installer-managed standalone normalization no longer rewrites an existing `TRUST_PROXY_HEADERS` value; operator or setup-selected values are preserved.
4. During normal install flow, only `--pg-superuser-name` and `--pg-superuser-pass` configure
  database-related installer behavior.

---

## TLS Certificates

The installer generates a self-signed RSA-2048 certificate if `<install-dir>/certs/cert.pem` does not already exist:

```bash
openssl req -x509 -nodes -days <cert-validity> -newkey rsa:2048 \
  -keyout <install-dir>/certs/key.pem \
  -out   <install-dir>/certs/cert.pem \
  -subj  "/CN=<hostname-or-ip>" \
  -addext "subjectAltName=<computed-san-list>"
```

`<computed-san-list>` is built conditionally by the installer:

- If `--hostname` (or detected host) is a **DNS name**: `DNS:<hostname>,IP:<host-ip>`
- If `--hostname` is an **IP literal** (IPv4 or IPv6): `IP:<hostname-ip>`
- If `--hostname` is an IP literal and differs from detected `<host-ip>`: `IP:<hostname-ip>,IP:<host-ip>`

Notes:

- IPv6 passed in bracketed form (for example `[2001:db8::10]`) is normalized to the bare address (`2001:db8::10`) for CN/SAN generation.
- The installer does not emit `DNS:` SAN entries for IP literals (especially important for IPv6), because values containing `:` are not valid DNS SAN names.

**Bring your own certificate:** Place your `cert.pem` and `key.pem` in `<install-dir>/certs/` before running the installer. The installer skips certificate generation if those files already exist. Certificate files are owned by `ecube:ecube` (`600` for key, `644` for cert) since uvicorn terminates TLS directly.

When certificate generation is attempted, OpenSSL stderr is appended to the installer log (`/var/log/ecube-install.log`, or the configured fallback), so generation failures are diagnosable.

---

## Post-Install: Setup Wizard

After installation, open the setup wizard in a browser (this is the required next step before normal use):

```text
https://<hostname>:<api-port>/setup
```

For `--no-tls` installs, use `http://` instead.

The wizard will:

1. Connect to PostgreSQL with admin credentials.
2. Provision the ECUBE role/database and run migrations.
3. Optionally enable trusted reverse-proxy client IP headers (`TRUST_PROXY_HEADERS`) for deployments behind a trusted proxy.
4. Create the initial admin user.

> **Troubleshooting (admin step skipped):** If setup appears to skip admin creation or briefly flashes an error, verify OS account state and setup state:
>
> ```bash
> getent passwd <admin-username> || echo "OS user missing"
> sudo -u postgres psql -d postgres -c "SELECT username, role FROM user_roles WHERE role='admin';"
> sudo -u postgres psql -d postgres -c "SELECT * FROM system_initialization;"
> ```
>
> Current ECUBE builds auto-recover this mismatch: if an admin role exists in the DB but the OS account is missing, setup remains available and recreates the OS admin account on the next `/setup/initialize` run.

> **Idempotent re-run behavior:** If setup is already initialized, `POST /setup/initialize` returns `200` with `status="already_initialized"` and does not perform setup side-effects.

> **UI behavior on initialized systems:** When an operator opens `/setup` after initialization is complete, ECUBE redirects them to the login screen and shows an informational banner instead of presenting the state as a setup error.

> **Note:** `DATABASE_URL` and `TRUST_PROXY_HEADERS` in `<install-dir>/.env` are configured by the setup wizard during first-run setup (not by `install.sh`). After initialization, change runtime settings through authenticated admin workflows (or by editing `.env` and restarting `ecube.service`).

---

## Upgrade Procedure

1. Download the new release package.
2. Extract it and run the installer:

   ```bash
   tar -xzf ecube-package-<new-version>.tar.gz
   cd ecube-package-<new-version>
   sudo ./install.sh
   ```

   The installer automatically stops `ecube.service` before running pre-flight checks, so re-running on an active host does not produce a "port already in use" error. The service is restarted at the end of the run.

3. Application files (`app/`, `alembic/`, etc.) are **overwritten where present** — the installer copies a fixed list of items from the new release onto the existing installation. Files or directories that existed in the previous release but are no longer shipped are **not removed**; stale content may remain under `INSTALL_DIR` until manually cleaned up or a full uninstall/reinstall is performed. `.env` is **never overwritten** — existing operator secrets are preserved.
4. Python dependencies are reinstalled from the new release's `pyproject.toml`. If the release pins a different `ecube-copy-engine` tag, pip fetches it from GitHub, so the [network and `git` requirements](#software-requirements) apply to upgrades as well as first installs.
5. The service is always restarted after an upgrade.
6. Complete setup after upgrade using the setup wizard (`/setup`) so migrations are applied.

---

## Uninstall Procedure

```bash
sudo /opt/ecube/install.sh --uninstall
```

Optional database cleanup during uninstall:

```bash
sudo /opt/ecube/install.sh --uninstall --drop-database
```

When `--drop-database` is used, uninstall is fail-closed:

- If `DATABASE_URL` is missing/invalid, points to a maintenance DB, or the database drop fails, uninstall exits non-zero and reports an explicit error.
- This prevents silent continuation that could leave stale persisted drive/project rows across reinstall.
- ECUBE also deletes local users whose primary group is one of the managed `ecube-*` role groups, then removes those managed role groups after deregistering any remaining supplementary members.

Note: when `--drop-database` targets a remote PostgreSQL instance, superuser-role cleanup may require credentials for `SETUP_DEFAULT_ADMIN_USERNAME` via `.pgpass` or `PGPASSWORD`.

If ECUBE was installed with a custom `--install-dir`, run the installer from that location instead (for example, `sudo /srv/ecube/install.sh --uninstall`).

> **Warning:** Database drop is destructive and irreversible.
> Before using `--drop-database`, create and verify a backup (for example,
> a `pg_dump` backup that has been tested with a restore run).

This will:

1. Stop and disable `ecube*.service` units discovered on the host.
2. Remove `<install-dir>` and `/var/lib/ecube`.
3. Remove the `ecube` system user/group (and the legacy `ecube-www` group if present).
4. Remove `/etc/sudoers.d/ecube-user-mgmt`.
5. Remove `/etc/pam.d/ecube` PAM configuration.
6. Remove ECUBE-related ufw rules and installer log (if present).
7. Remove the deadsnakes PPA entry if detected.
8. Remove any legacy nginx ecube site configuration (if present from a previous version).
9. When `--drop-database` is provided, attempt to terminate active sessions and drop the configured application database (best-effort), then delete any remaining local users whose primary group is a managed `ecube-*` role group, deregister any remaining supplementary members, and remove those groups.

Use `--yes` to auto-accept the initial uninstall confirmation prompt.

## References

- [docs/operations/02-manual-installation.md](02-manual-installation.md)
- [docs/operations/03-docker-deployment.md](03-docker-deployment.md)
- [docs/operations/04-configuration-reference.md](04-configuration-reference.md)

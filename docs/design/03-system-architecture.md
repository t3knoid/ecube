# 3. System Architecture — Design

| Field | Value |
|---|---|
| Title | System Architecture |
| Purpose | Describes the ECUBE component model, trust boundaries, runtime software stack, and interaction patterns between the UI, system layer, and database. |
| Updated on | 12/20/26 |
| Audience | Engineers, systems architects, implementers, maintainers, and technical reviewers. |

## Component View

- **UI Layer (untrusted):** Displays status, submits requests, never talks directly to DB/hardware.
- **System Layer (trusted):** Enforces policy, executes mounts/copies, writes audit logs.
- **PostgreSQL 14+ (private):** Stores source-of-truth state for jobs, drives, assignments, and logs.

## Runtime Software Stack

The table below lists the software components required at runtime, where they execute, and how they are used by ECUBE.

| Runtime Component | Where Used | How It Is Used |
|-------------------|------------|----------------|
| Linux (Debian/Ubuntu) | Application host (system layer) | Base operating system for ECUBE service execution, USB hardware access, mount operations, and service management. |
| Python 3.11+ | System layer process | Runtime for the ECUBE application code, API endpoints, domain services, and infrastructure adapters. |
| FastAPI + Uvicorn | System layer API service (`ecube.service`) | Serves HTTPS/HTTP API endpoints and the SPA frontend, enforces authz and project isolation, and coordinates copy/export workflows. |
| `ecube-copy-engine` | System layer copy workers (`app/services/copy_engine.py`) | Shared library, also used by Enclave, that provides the per-file chunked copy, inline SHA-256 hashing, separate-hashing thread and checksum-only primitives. ECUBE wraps it to apply its own settings and source-path policy. It is installed from GitHub at install time. See [20-copy-engine-implementation.md](20-copy-engine-implementation.md#202-shared-copy-engine-library). |
| SQLAlchemy ORM | System layer data access layer | Maps application models to database tables and executes transactional reads/writes through repositories/services. |
| Alembic | System layer setup/provisioning paths | Applies schema migrations (`upgrade head`) during provisioning/setup to create and evolve DB schema. |
| PostgreSQL 14+ | Private database host/segment | Source-of-truth datastore for drives, jobs, mounts, user roles, and audit logs. |
| Vue SPA static assets (`frontend/dist`) | Browser + FastAPI static hosting | Runtime user interface rendered in the browser; calls backend API over HTTPS and never accesses DB/hardware directly. FastAPI serves the pre-built SPA in standalone mode. |
| PAM (`python-pam`) | System layer local auth provider | Validates local OS credentials when `ROLE_RESOLVER=local` authentication flow is enabled. |
| Systemd | Linux host service manager | Manages ECUBE process lifecycle (start/stop/restart, boot enablement, service logs via journald). |

## Interaction Pattern

1. UI calls authenticated API endpoint.
2. System layer validates authorization and project isolation.
3. System layer performs operation and persists transaction.
4. Response includes normalized state for UI rendering.

## Platform Abstraction Layer

All OS-specific operations are isolated behind abstract interfaces in `app/infrastructure/`.  Each interface defines a contract (using `typing.Protocol` or `abc.ABC`) that the service layer depends on; a concrete implementation satisfies the contract for a specific operating system.  This separation provides:

- **Cross-platform extensibility:** A new platform (e.g. macOS, Windows) only requires new concrete implementations — no service-layer changes.
- **Testability:** Tests inject lightweight fakes or mocks that satisfy the same interface, with no real hardware or OS dependency.
- **Dependency injection:** The active implementation is selected at startup (via settings or auto-detection) and injected into services, not imported directly.

### Interface Contracts

| Interface | Responsibility | Linux Reference Implementation |
|-----------|---------------|-------------------------------|
| `DriveDiscoveryBackend` | Enumerate USB hubs, ports, and drives | Reads `/sys/bus/usb/devices` (sysfs) |
| `FilesystemDetector` | Probe a block device for filesystem type | `blkid`, fallback `lsblk --json` |
| `DriveFormatter` | Format a block device with a specified filesystem | `mkfs.ext4`, `mkfs.exfat` |
| `DriveMountProvider` | Mount a USB block device to a local directory | `mount(8)` with partition auto-detection via sysfs |
| `MountManager` | Mount/unmount network shares and block devices | `mount`, `umount`, `/proc/mounts` |
| `DriveEjectBackend` | Flush writes and unmount all partitions of a device | `sync(1)`, `umount`, `/proc/mounts`, sysfs `/sys/block/*/slaves/` |
| `PamAuthenticator` | Validate local credentials | PAM via `python-pam` |
| `OSUserManager` | Create/delete OS users and groups | `useradd`, `userdel`, `groupadd` via sudo |

Concrete implementations live alongside the interface in `app/infrastructure/` (e.g. `linux_discovery.py`, `linux_formatter.py`). Settings expose configurable binary paths and filesystem paths so even the Linux implementation is not hardcoded to default locations. Mount-table readers and mount/unmount providers use the configured Linux procfs and system utility paths directly so runtime behavior stays aligned with the runtime's active mount table.

### Selection Strategy

The active platform backend is determined by `settings.platform` (default: `"linux"`) at application startup.  A factory function in `app/infrastructure/__init__.py` returns the appropriate concrete implementations.  Tests override these via FastAPI `dependency_overrides` or by supplying fakes to service functions directly.

## Startup Behavior

The FastAPI lifespan context manager executes the following steps during application startup, before the server begins accepting requests:

1. **Session backend initialization** — connects to Redis (if configured) for session storage.
2. **Audit log cleanup** — purges expired audit records per `AUDIT_LOG_RETENTION_DAYS`.
3. **Startup state reconciliation** — acquires a cross-process lock (`reconciliation_lock` single-row guard table), then corrects stale mounts, fails interrupted jobs, and re-runs USB discovery.  In multi-worker deployments only the first worker runs reconciliation; the others skip it.  See [§ 4.11 Startup State Reconciliation](04-functional-design.md#411-startup-state-reconciliation) for full specification.
4. **Config-selected USB discovery runtime mode** — background task runs either timed polling (`USB_DISCOVERY_INTERVAL > 0`) or event-driven udev monitoring (`USB_DISCOVERY_INTERVAL = 0`). Polling and udev monitoring are mutually exclusive runtime modes.

Reconciliation runs in fixed order (mounts → jobs → drives) with per-pass error isolation, so a failure in one pass does not block the others.  The lock is released in a `finally` block regardless of success or failure.

The startup and steady-state architecture must support operational readiness objectives by providing clear liveness/readiness signaling, dependency-aware startup behavior, and observable recovery semantics for mounts, jobs, and USB discovery.

## Security Design

- DB reachable only from system-layer network segment.
- Hardware access scoped to system-layer process user/group.
- API endpoints validate project ownership and allowed transitions.
- Authentication and access control are enforced at the system-layer API boundary so role-gated authorization decisions are centralized and consistently auditable.

## References

- [docs/requirements/01-purpose-and-scope.md](../requirements/01-purpose-and-scope.md)
- [docs/design/04-functional-design.md](04-functional-design.md)

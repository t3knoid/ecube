# ECUBE Administration Automation Guide

| Field | Value |
|---|---|
| Title | Administration Automation Guide |
| Purpose | Provides step-by-step administrative workflows for ECUBE system setup, user management, and operational automation. |
| Updated on | 12/20/26 |
| Audience | Systems administrators, operators, IT staff. |

## Table of Contents

1. [System Overview](#system-overview)
2. [First-Time Setup](#first-time-setup)
3. [User Management](#user-management)
4. [Drive Management](#drive-management)
5. [Job Management](#job-management)
6. [Share Management](#share-management)
7. [Auditing](#auditing)
8. [Monitoring and Logs](#monitoring-and-logs)
9. [Troubleshooting](#troubleshooting)
10. [Backup and Recovery](#backup-and-recovery)
11. [Maintenance](#maintenance)

---

## System Overview

### Architecture

ECUBE consists of three components:

```text
┌─────────────────────────────────────────────────────────────┐
│ UI Layer (Web Browser)                                      │
│ - Displays job status, drive inventory, audit logs          │
│ - Makes authenticated API calls via HTTPS                   │
└────────────────────┬────────────────────────────────────────┘
                     │ HTTPS (REST API)
┌────────────────────▼────────────────────────────────────────┐
│ System Layer (FastAPI Service)                              │
│ - Validates tokens and authorizations                       │
│ - Manages mounts, drives, copy jobs                         │
│ - Writes audit logs to database                             │
│ - Executes copy operations                                  │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────┐
│ Data & Hardware                                             │
│ - PostgreSQL database (job state, audit logs, drive state)  │
│ - USB drives, NFS/SMB mounts, Linux /dev interfaces         │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow

1. Operator logs in via UI with username/password or SSO token
2. UI authenticates against ECUBE API (`POST /auth/token` → JWT bearer token)
3. API validates credentials via PAM (or OIDC/LDAP)
4. Roles resolved using a **DB-first hybrid model**:
   - Check `user_roles` table for explicit role assignments → use if found
   - Fall back to OS group memberships + `LOCAL_GROUP_ROLE_MAP` → use if found
   - No roles from either source → 403 Forbidden
5. JWT issued with resolved roles
6. Each subsequent API call validates roles from JWT claims
7. Role checked against operation (e.g., "processor" can start jobs, "auditor" can only read)
8. Operation executed (e.g., mount network share, initialize drive, start copy)
9. All actions logged to audit table with timestamp, user, action, result

### Key Characteristics

- Secure, single-purpose controlled-export appliance
- Centralized audit logging of all operations
- Hardware-aware USB drive and mount management
- Role-based access control (admin, manager, processor, auditor)
- REST API for integration with external systems

---

## First-Time Setup

Before ECUBE can be used, the system must be initialized. This is a one-time
process that creates the required OS groups, the initial admin user (as a
real Linux account on the host or container), and seeds the database with the
admin role assignment.

### Prerequisites

- The ECUBE service must be running and the database must be provisioned with
  migrations applied. See [02-manual-installation.md](02-manual-installation.md)or [03-docker-deployment.md](03-docker-deployment.md) for deployment steps.

### Database Provisioning

Before the system can be initialized, the PostgreSQL database must be
reachable and properly provisioned. ECUBE provides API endpoints for testing
connectivity, provisioning the database, and checking migration status.

#### Test Database Connection

```bash
# Unauthenticated (before first admin exists) or requires admin role
curl -k -X POST https://localhost:8443/setup/database/test-connection
```

Returns connection status. Use this to verify PostgreSQL is reachable before
provisioning.

#### Provision Database

Creates the application user, database, and runs Alembic migrations:

```bash
# Unauthenticated (before first admin exists) or requires admin role
curl -k -X POST https://localhost:8443/setup/database/provision
```

> **Note:** This is safe to re-run — Alembic migrations are idempotent.
> After initial setup, this endpoint requires admin authentication.
>
> **Migration 0008 — Unique port system_path:** This migration adds a unique
> constraint to `usb_ports.system_path`. Before applying the constraint it
> automatically de-duplicates any existing rows: the lowest-id row for each
> `system_path` is kept, non-null attribute values (`friendly_label`,
> `enabled`, `vendor_id`, `product_id`, `speed`) are coalesced from
> duplicates into the survivor, drives are re-pointed, and duplicate rows
> are deleted. No manual intervention is required.

#### Check Database Status

```bash
# Requires admin role
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/setup/database/status
```

Returns database connection health and current migration revision.

#### Update Database Settings

```bash
# Requires admin role
curl -k -X PUT https://localhost:8443/setup/database/settings \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"database_url": "postgresql://ecube:newpass@db-host:5432/ecube"}'
```

Updates the database connection string and reinitializes the connection pool.

### Check Initialization Status

```bash
# Native (HTTPS on port 8443)
curl -k https://localhost:8443/setup/status

# Docker (HTTP on port 8000)
curl http://localhost:8000/setup/status
```

Response when not yet initialized:

```json
{"initialized": false}
```

### Initialize the System

#### Option A: API-based (recommended)

The `username` and `password` you provide will be used to create a **real Linux operating system account** on the host machine (or inside the Docker container). The username must follow Linux naming rules (lowercase
alphanumeric, hyphens, underscores — no spaces or uppercase). The password becomes the OS account password and is also used to authenticate via `POST /auth/token` after setup.

```bash
# Native
curl -k -X POST https://localhost:8443/setup/initialize \
  -H "Content-Type: application/json" \
  -d '{"username": "ecube-admin", "password": "s3cret"}'
```

```bash
# Docker
curl -X POST http://localhost:8000/setup/initialize \
  -H "Content-Type: application/json" \
  -d '{"username": "ecube-admin", "password": "s3cret"}'
```

```powershell
# Powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/setup/initialize \
  -ContentType "application/json" \
  -Body '{"username": "ecube-admin", "password": "s3cret"}'
```

#### Option B: CLI setup script

```bash
# Native
sudo /opt/ecube/venv/bin/ecube-setup

# Docker
docker exec -it <container-name> ecube-setup
```

### What Initialization Does

The initialization endpoint performs the following steps in order:

1. **Acquires a lock** — inserts a row into the `system_initialization` table
   to prevent concurrent initialization attempts.
2. **Creates OS groups** — `ecube-admins`, `ecube-managers`,
   `ecube-processors`, `ecube-auditors`.
3. **Creates the admin OS user** — the username you provide becomes an actual
   Linux user account (via `useradd`) on the host system or inside the
   container. The user is added to the `ecube-admins` group with the
   specified password.
4. **Seeds the database** — inserts a `user_roles` record assigning the
   `admin` role to the new user.
5. **Records an audit event** — logs `SYSTEM_INITIALIZED` with a timestamp
   and the admin username.

> **Important:** The username must be a valid Linux username (lowercase
> alphanumeric, hyphens, underscores). It does not need to be a
> pre-existing account — the endpoint creates it. If a user with that name
> already exists, the endpoint adds it to `ecube-admins` and resets its
> password to the value provided.

### Security Notes

- The endpoint is **unauthenticated** (no token needed) but **can only
  succeed once**. Subsequent calls return `409 Conflict`.
- Choose a strong password — this account has unrestricted admin access.
- After initialization, authenticate with the new admin account to obtain
  a JWT token, then use it to create additional users and assign roles.

### After Initialization

```bash
# 1. Log in with the admin account
curl -k -X POST https://localhost:8443/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "ecube-admin", "password": "s3cret"}'

# 2. Use the returned token for all subsequent operations
export TOKEN="<access_token from response>"

# 3. Verify access
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/version
```

From here, proceed to [User Management](#user-management) to create additional users, or [Common Operational Tasks](#common-operational-tasks) to begin using ECUBE.

---

## User Management

### Authentication Methods

#### Local Identity (Default — PAM Authentication)

ECUBE authenticates users via PAM on the host OS. Users log in by calling `POST /auth/token` with their OS username and password. The system validates credentials through PAM, then resolves roles using a **DB-first hybrid model**:
explicit role assignments in the `user_roles` table take priority, with OS group memberships serving as a fallback. A signed JWT is returned containing the resolved roles. See [Assigning Roles](#assigning-roles) for the full resolution
flow.

**Login example:**

```bash
# Authenticate and receive a token
curl -k -X POST https://localhost:8443/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "frank", "password": "mypassword"}'

# Response:
# {"access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer"}

# Use the token for subsequent API calls
export TOKEN="eyJhbGciOiJIUzI1NiIs..."
curl -k -H "Authorization: Bearer $TOKEN" https://localhost:8443/drives
```

**Requirements:**

- The ECUBE service account must have PAM access (typically membership in
  the `shadow` group or equivalent).
- No external user database is required — PAM delegates credential validation
  to whatever backend the host is configured for (`/etc/shadow`, SSSD,
  Kerberos, etc.). Role assignments are stored in the ECUBE database
  (`user_roles` table), with OS group memberships as a fallback.
- Passwords are never logged or stored by ECUBE.

#### LDAP Integration

Configure LDAP server and group-to-role mapping:

```bash
ROLE_RESOLVER=ldap
LDAP_SERVER=ldap://ad.example.com
LDAP_BIND_DN=cn=svc-account,cn=Users,dc=example,dc=com
LDAP_BIND_PASSWORD=secret
LDAP_BASE_DN=dc=example,dc=com
LDAP_GROUP_ROLE_MAP='{"CN=EvidenceAdmins,OU=Groups,DC=example,DC=com": ["admin"]}'
```

#### OIDC Integration

For cloud identity providers (Okta, Auth0, Azure AD, Google Cloud Identity, etc.):

```bash
ROLE_RESOLVER=oidc
OIDC_DISCOVERY_URL=https://auth.example.com/.well-known/openid-configuration
OIDC_CLIENT_ID=your-client-id
OIDC_CLIENT_SECRET=your-client-secret  # Not used for token validation; for provider integration only
OIDC_AUDIENCE=your-client-id            # Optional; validates 'aud' claim in token
OIDC_GROUP_CLAIM_NAME=groups            # Which JWT claim contains group memberships
OIDC_GROUP_ROLE_MAP='{"admin-group": ["admin"], "ops-group": ["processor"]}'
```

**Network Requirements:**

- HTTPS outbound access to OIDC provider's discovery URL
- HTTPS outbound access to provider's JWKS endpoint (cached for process lifetime)
- Recommend 10-second timeout for initial discovery URL fetch

##### OIDC Provider Examples

**Okta**

```bash
ROLE_RESOLVER=oidc
OIDC_DISCOVERY_URL=https://<YOUR_OKTA_DOMAIN>/oauth2/default/.well-known/openid-configuration
OIDC_CLIENT_ID=<YOUR_CLIENT_ID>
OIDC_CLIENT_SECRET=<YOUR_CLIENT_SECRET>
OIDC_GROUP_CLAIM_NAME=groups
OIDC_GROUP_ROLE_MAP='{"EvidenceAdmins": ["admin"], "EvidenceTeam": ["processor"]}'
```

**Auth0**

```bash
ROLE_RESOLVER=oidc
OIDC_DISCOVERY_URL=https://<YOUR_AUTH0_DOMAIN>/.well-known/openid-configuration
OIDC_CLIENT_ID=<YOUR_CLIENT_ID>
OIDC_CLIENT_SECRET=<YOUR_CLIENT_SECRET>
OIDC_GROUP_CLAIM_NAME=org_groups
OIDC_GROUP_ROLE_MAP='{"evidence-admins": ["admin"], "evidence-team": ["processor", "auditor"]}'
```

**Azure AD (OIDC mode)**

```bash
ROLE_RESOLVER=oidc
OIDC_DISCOVERY_URL=https://login.microsoftonline.com/<TENANT_ID>/v2.0/.well-known/openid-configuration
OIDC_CLIENT_ID=<YOUR_CLIENT_ID>
OIDC_CLIENT_SECRET=<YOUR_CLIENT_SECRET>
OIDC_AUDIENCE=<YOUR_CLIENT_ID>
OIDC_GROUP_CLAIM_NAME=groups
OIDC_GROUP_ROLE_MAP='{"<ObjectId_of_AdminGroup>": ["admin"]}'
```

**Google Cloud Identity**

```bash
ROLE_RESOLVER=oidc
OIDC_DISCOVERY_URL=https://accounts.google.com/.well-known/openid-configuration
OIDC_CLIENT_ID=<YOUR_CLIENT_ID>
OIDC_CLIENT_SECRET=<YOUR_CLIENT_SECRET>
OIDC_AUDIENCE=<YOUR_CLIENT_ID>
OIDC_GROUP_CLAIM_NAME=groups
OIDC_GROUP_ROLE_MAP='{"evidence-admins@example.com": ["admin"]}'
```

##### Troubleshooting OIDC

| Issue | Cause | Resolution |
| ------- | ------- | ----------- |
| `401 OIDC is enabled but 'oidc_discovery_url' is not configured` | Missing env var | Set `OIDC_DISCOVERY_URL` |
| `401 OIDC token has expired` | Token past expiration time | Ensure client refreshes tokens before expiry |
| `401 OIDC token audience mismatch` | `aud` claim doesn't match `OIDC_AUDIENCE` | Verify `OIDC_AUDIENCE` matches your provider's client ID |
| `403` on all requests | Groups present but none mapped | Add user's groups to `OIDC_GROUP_ROLE_MAP` |
| `401 Failed to obtain signing key` | JWKS endpoint unreachable | Check network access from ECUBE host to provider's JWKS endpoint |
| Tokens always rejected even when valid | Discovery document fetch timeout | Increase network timeout; check OIDC_DISCOVERY_URL is correct |

### ECUBE Roles

| Role | Permissions |
| ------ | ------------- |
| **admin** | Unrestricted access to all operations |
| **manager** | Drive lifecycle, mount management, job oversight |
| **processor** | Create, start, pause, and resume jobs; view status |
| **auditor** | Read-only access to audit logs, file metadata |

### Assigning Roles

ECUBE uses a **DB-first hybrid model** to resolve roles at login time:

1. User calls `POST /auth/token` with username and password
2. PAM validates credentials against the host OS (or LDAP/Kerberos via PAM)
3. Check the `user_roles` database table for explicit role assignments → use if found
4. Fall back to OS group memberships + `LOCAL_GROUP_ROLE_MAP` (or `LDAP_GROUP_ROLE_MAP`) → use if found
5. No roles from either source → 403 Forbidden
6. A signed JWT is issued containing the resolved roles
7. Each subsequent API call validates roles from the JWT claims

**Example Flow:**

```text
User "griffin" calls POST /auth/token
    → PAM validates password
    → DB lookup: user_roles("griffin") → ["admin"]    # found → use these
    → JWT issued with roles=["admin"]
    → All endpoints accessible until token expires

User "alba" calls POST /auth/token
    → PAM validates password
    → DB lookup: user_roles("alba") → []              # empty → fall back
    → OS groups: ["ecube-processors", "users"]
    → LOCAL_GROUP_ROLE_MAP: "ecube-processors" → ["processor"]
    → JWT issued with roles=["processor"]
```

#### Two Operational Modes

| Stage | Role Source | Managed By |
|---|---|---|
| Initial setup / fallback | OS groups + `LOCAL_GROUP_ROLE_MAP` | Setup script / `.env` |
| Day-to-day operations | `user_roles` table (DB) | Admin via API |

The OS group fallback ensures that a freshly deployed system works immediately
after first-run setup — the admin user is a member of `ecube-admins`
**and** has an explicit DB role. As the deployment matures, admins can manage
all role assignments through the API and the DB takes precedence.

**Note:** If a user's role assignments or group memberships change, they must
re-authenticate (obtain a new token) for the updated roles to take effect.
The old token retains the previous roles until it expires.

### Admin Role Management API

Administrators can manage user role assignments through the following
endpoints. All require the `admin` role.

#### List all users with roles

```bash
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/users
```

Response:

```json
{
  "users": [
    {"username": "griffin", "roles": ["admin"]},
    {"username": "alba", "roles": ["processor"]}
  ]
}
```

#### Get roles for a specific user

```bash
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/users/griffin/roles
```

Response:

```json
{"username": "griffin", "roles": ["admin"]}
```

#### Set roles for a user (replaces all existing assignments)

```bash
curl -k -X PUT -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"roles": ["manager", "processor"]}' \
  https://localhost:8443/users/alba/roles
```

Response:

```json
{"username": "alba", "roles": ["manager", "processor"]}
```

#### Remove all roles for a user

```bash
curl -k -X DELETE -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/users/alba/roles
```

Response:

```json
{"username": "alba", "roles": []}
```

> **Note:** Removing all DB roles does not lock out a user if they still
> have OS group memberships that map to ECUBE roles — the fallback will
> apply on their next login.

### OS User & Group Management API

Administrators can create and manage OS-level user accounts and groups
directly through the API. All endpoints require the `admin` role.

#### List OS users

```bash
# List all ECUBE-managed OS users (reserved accounts such as www-data are excluded)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/admin/os-users

# Filter by username (case-insensitive substring match)
curl -k -H "Authorization: Bearer $TOKEN" \
  'https://localhost:8443/admin/os-users?search=frank'
```

#### Create an OS user

```bash
curl -k -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"username": "frank", "password": "s3cret", "groups": ["ecube-processors"]}' \
  https://localhost:8443/admin/os-users
```

#### Reset a user's password

```bash
curl -k -X PUT -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"password": "newpassword"}' \
  https://localhost:8443/admin/os-users/frank/password
```

#### Delete an OS user

```bash
curl -k -X DELETE -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/admin/os-users/frank
```

#### Set a user's group memberships (replaces all ECUBE groups)

```bash
curl -k -X PUT -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"groups": ["ecube-processors", "ecube-auditors"]}' \
  https://localhost:8443/admin/os-users/frank/groups
```

#### Add a user to additional groups

```bash
curl -k -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"groups": ["ecube-managers"]}' \
  https://localhost:8443/admin/os-users/frank/groups
```

#### List OS groups / Create / Delete a group

```bash
# List
curl -k -H "Authorization: Bearer $TOKEN" https://localhost:8443/admin/os-groups

# Create
curl -k -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "ecube-reviewers"}' \
  https://localhost:8443/admin/os-groups

# Delete
curl -k -X DELETE -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/admin/os-groups/ecube-reviewers
```

> **Security:** Reserved system usernames (root, daemon, bin, etc.) are
> rejected by all mutation endpoints. All operations are recorded in
> `audit_logs`.

---

## Drive Management

USB drives follow a strict lifecycle managed through the API. This section
covers every drive operation from discovery through ejection.

### Drive Lifecycle

Every USB drive passes through four states:

```text
  ┌────────────────┐  discovery  ┌──────────────┐   initialize   ┌──────────┐
  │    EMPTY     │ ──────────► │  AVAILABLE   │ ─────────────► │  IN_USE  │
  └────────────────┘               └──────────────┘                └──────────┘
        ▲                           ╭─╮ ▲                            │
        │        drive removed      │ │ │       prepare-eject        │
        └───────────────────────────┘ │ └◄───────────────────────────┘
                               format ╯                              │
```

| State | Meaning |
|-------|----------|
| `DISCONNECTED` | Drive known to the database but not physically present |
| `DISABLED` | Drive physically present but blocked by a disabled port |
| `AVAILABLE` | Drive is present and ready to be formatted (if needed) and assigned to a project |
| `IN_USE` | Drive is bound to a project and actively receiving evidence |

Key behaviors:

- **Discovery sync** detects newly inserted drives and transitions them to `AVAILABLE` only when the drive's USB port is **enabled**. Drives that are physically present on disabled ports remain in `DISABLED` state until the port is enabled and a subsequent discovery sync runs. If a port is disabled while a drive is already `AVAILABLE`, the next sync demotes the drive to `DISABLED`. Drives with no associated port (`port_id = NULL`) are treated as disabled while present and remain `DISABLED`. Drives in `IN_USE` state are never affected by port enablement — project isolation takes priority.
- **Format** writes a filesystem to the drive (stays `AVAILABLE`) and **clears any existing project binding** (`current_project_id → null`). Required before a drive can be assigned to a new project. A drive with no recognized filesystem cannot be initialized.
- **Initialize** binds a drive to a project (`AVAILABLE → IN_USE`). See the Initialize Drive section below for state-aware guard rules.
- **Eject** flushes writes, unmounts, and returns the drive to `AVAILABLE` (`IN_USE → AVAILABLE`). The project binding and filesystem type are **preserved** so the same drive can be re-initialized for the same project without reformatting.
- **Physical removal** of an `AVAILABLE` drive transitions it back to `DISCONNECTED` on the next discovery sync. An `IN_USE` drive remains `IN_USE` even when physically absent — the project binding is intentionally preserved (project isolation must not be broken by hardware events). The drive resumes normal operation without operator intervention when re-inserted.
- **Chain-of-custody handoff** records legal transfer details and refreshes the stored CoC snapshot for the related job. It does not introduce a separate archived drive lifecycle state.

### List Drives

Returns all known USB drives with their current state, device path, serial
number, and project assignment. By default, physically present non-disconnected drives (`DISABLED`, `AVAILABLE`, `IN_USE`) are returned while disconnected (`DISCONNECTED`) drives are excluded. Add `include_disconnected=true` to include them. If one or more `state` filters are provided, those explicit states are used.

```bash
# Requires any authenticated role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/drives

# Include disconnected (DISCONNECTED) drives
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  'https://localhost:8443/drives?include_disconnected=true'

# Filter by explicit state server-side (repeat state to request multiple)
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  'https://localhost:8443/drives?state=IN_USE&state=AVAILABLE'
```

Example response:

```json
[
  {
    "id": 1,
    "port_id": 3,
    "port_system_path": "2-1",
    "device_identifier": "usb|vid=0781|pid=5583|serial=4C530000220226223012|bus=2-1",
    "serial_number": "4C530000220226223012",
    "filesystem_path": "/dev/sdg",
    "capacity_bytes": 15376000000,
    "available_bytes": 9437184000,
    "filesystem_type": "ext4",
    "current_state": "IN_USE",
    "current_project_id": "PROJECT-42"
  },
  {
    "id": 2,
    "port_id": 4,
    "port_system_path": "2-2",
    "device_identifier": "usb|vid=0951|pid=1666|serial=A1B2C3D4E5F60001|bus=2-2",
    "serial_number": "A1B2C3D4E5F60001",
    "filesystem_path": "/dev/sdh",
    "capacity_bytes": 64023257088,
    "available_bytes": null,
    "filesystem_type": "exfat",
    "current_state": "AVAILABLE",
    "current_project_id": null
  }
]
```

The UI treats `port_system_path` as the canonical `Device` label. `device_identifier` remains the stable hardware identifier and is now emitted as a composite value built from available USB metadata. `serial_number` exposes the extracted USB serial separately when available.

You can still do additional client-side filtering with `jq`:

```bash
# List only drives that are IN_USE
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/drives | jq '[.[] | select(.current_state == "IN_USE")]'

# List only AVAILABLE drives
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/drives | jq '[.[] | select(.current_state == "AVAILABLE")]'
```

```powershell
# PowerShell: list only IN_USE drives
(Invoke-RestMethod -Uri http://localhost:8000/drives `
  -Headers @{ Authorization = "Bearer $TOKEN" }) |
  Where-Object { $_.current_state -eq "IN_USE" }
```

### Refresh / Discovery Sync

Triggers a manual scan of USB hubs, ports, and drives from system sources
(`/sys/bus/usb/devices`). Upserts the hardware topology into the database
and recomputes drive states according to the finite-state machine rules.
The operation is idempotent. Each port is uniquely identified by its
`system_path`; concurrent discovery requests are safe — duplicate inserts
are caught and retried as updates.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/drives/refresh \
  -H "Authorization: Bearer $JWT_TOKEN"
```

> **Note:** Discovery also runs automatically when the service starts.
> Use this endpoint to pick up drives that were inserted after startup
> without restarting the service.

### Port Management

USB ports default to **disabled** when first discovered. Drives on disabled
ports remain in `DISCONNECTED` state and cannot transition to `AVAILABLE` until the
port is explicitly enabled by an admin or manager. This allows operators to
control which physical ports are active for controlled export.

#### List Ports

Returns all known USB ports with their current enablement state.

```bash
# Requires admin or manager role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/admin/ports
```

Example response:

```json
[
  {
    "id": 1,
    "hub_id": 1,
    "port_number": 1,
    "system_path": "1-1",
    "friendly_label": null,
    "enabled": false,
    "vendor_id": "0781",
    "product_id": "5583",
    "speed": "480"
  },
  {
    "id": 2,
    "hub_id": 1,
    "port_number": 2,
    "system_path": "1-2",
    "friendly_label": null,
    "enabled": true,
    "vendor_id": null,
    "product_id": null,
    "speed": null
  }
]
```

#### Enable or Disable a Port

Toggles the enablement state of a USB port. The change takes effect on the
next discovery sync.

```bash
# Requires admin or manager role

# Enable a port
curl -k -X PATCH https://localhost:8443/admin/ports/1 \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"enabled": true}'

# Disable a port
curl -k -X PATCH https://localhost:8443/admin/ports/1 \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'
```

Response: returns the updated port object.

> **Note:** Disabling a port does **not** affect drives already in `IN_USE`
> state — project isolation takes priority. To make drives on a newly
> enabled port available, run a discovery refresh (`POST /drives/refresh`)
> after enabling the port.

### Hub Management

USB hubs are automatically discovered during the discovery sync.  Each hub
record includes hardware metadata (`vendor_id`, `product_id`) read from
sysfs, and an optional admin-assigned `location_hint` label for physical
identification.

#### List Hubs

Returns all known USB hubs with their hardware metadata and labels.

```bash
# Requires admin or manager role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/admin/hubs
```

Example response:

```json
[
  {
    "id": 1,
    "name": "usb1",
    "system_identifier": "usb1",
    "location_hint": "back-left rack",
    "vendor_id": "1d6b",
    "product_id": "0002"
  }
]
```

#### Set Hub Location Hint

Assigns or updates the `location_hint` label on a hub. This label is
preserved across discovery resync cycles.

```bash
# Requires admin or manager role
curl -k -X PATCH https://localhost:8443/admin/hubs/1 \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"location_hint": "back-left rack"}'
```

Response: returns the updated hub object.

### Port Labeling

Each port can be given a human-readable `friendly_label` for easier physical
identification. Labels are preserved across discovery resync cycles.

#### Set Port Label

```bash
# Requires admin or manager role
curl -k -X PATCH https://localhost:8443/admin/ports/1/label \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"friendly_label": "Bay 3 - Top Left"}'
```

Response: returns the updated port object including `vendor_id`, `product_id`,
and `speed` fields populated during discovery.

> **Note:** The `vendor_id`, `product_id`, and `speed` fields on ports are
> automatically populated from sysfs during USB discovery. They are visible in
> port listing responses (`GET /admin/ports`) and cannot be set through the API.

### Format Drive

Formats a drive with the specified filesystem. Supported types: `ext4`
(Linux-native, recommended for large evidence sets) and `exfat`
(cross-platform, readable on Windows/macOS).

```bash
# Requires admin or manager role
# Format with ext4
curl -k -X POST https://localhost:8443/drives/1/format \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"filesystem_type": "ext4"}'

# Format with exFAT
curl -k -X POST https://localhost:8443/drives/1/format \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"filesystem_type": "exfat"}'
```

Response: returns the updated drive object with `filesystem_type` set to the
new value and `current_state` unchanged (`AVAILABLE`).

> **Note:** The drive must be in `AVAILABLE` state and not currently mounted.
> Formatting erases all data on the drive and **clears the project binding** (`current_project_id` is set to `null`). This is required when reassigning a used drive to a new project. Replace `1` with the actual drive ID from `GET /drives`.

### Initialize Drive

Binds a drive to a project for isolation enforcement. This transitions the
drive from `AVAILABLE` to `IN_USE` and sets `current_project_id`. Once
bound, the drive will only accept copy jobs for its designated project.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/drives/1/initialize \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_id": "PROJECT-42"}'
```

Response: returns the updated drive object with `current_state: "IN_USE"`
and `current_project_id` set to the provided project ID.

> **Note:** The drive must have a recognized filesystem, and the requested project must already have at least one assigned network share in the `MOUNTED` state. In the UI, this appears as a project dropdown populated only from eligible mounted shares.
>
> Initialize enforces the following state-aware guards:
>
> | Condition | Result |
> |-----------|--------|
> | No mounted share is assigned to the requested `project_id` | 409 — mount and assign a share for that project first |
> | Drive is `DISCONNECTED` (not physically present) | 409 — not accessible; insert drive first |
> | Drive is `DISABLED` (present but port disabled / not ready) | 409 — not accessible; enable the port first |
> | Drive is `IN_USE` and `project_id` differs from binding | 403 — project isolation violation |
> | Drive is `AVAILABLE` and `project_id` differs from binding | 409 — format required before reassigning to a new project |
> | Drive is `AVAILABLE` and `project_id` matches binding (or drive has no prior binding) | Allowed — transitions to `IN_USE` |
> | Drive is `IN_USE` and `project_id` matches binding | Allowed — idempotent re-bind |
>
> All denials are recorded in the audit log with the actor, drive, requested project, and reason.

### Eject Drive

Prepares a drive for safe physical removal. This flushes pending writes
to disk, unmounts the device, and transitions the drive back to `AVAILABLE`.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/drives/1/prepare-eject \
  -H "Authorization: Bearer $JWT_TOKEN"
```

Response: returns the updated drive object with `current_state: "AVAILABLE"`.
The `current_project_id` field remains set.

> **Note:** The drive must be in `IN_USE` state. After a successful response
> the drive can be safely physically removed. The project binding
> (`current_project_id`) and filesystem type are preserved after eject.
> If the drive is reinserted, discovery brings it back to `AVAILABLE` (not
> directly to `IN_USE`). Because the project binding is intact, the operator
> can re-initialize it for the same project without reformatting. To assign
> the drive to a **different** project, format it first (which clears the
> binding), then initialize with the new project ID.

### Chain-of-Custody Handoff

Confirms the legal transfer of a drive to a recipient and refreshes the stored
job-scoped CoC snapshot. The drive keeps its current operational state and
remains governed by the normal format, initialize, and prepare-eject rules.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/jobs/42/chain-of-custody/handoff \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "drive_id": 1,
    "project_id": "PROJECT-42",
    "possessor": "Officer Jane Doe",
    "delivery_time": "2026-04-13T14:30:00Z",
    "received_by": "Evidence Custody Unit",
    "receipt_ref": "RCP-2026-042"
  }'
```

All fields except `drive_id`, `possessor`, and `delivery_time` are optional.
`delivery_time` must be a UTC ISO 8601 timestamp (`Z` or `+00:00` offset accepted;
the backend rejects non-UTC values with 422 and always stores and returns the value
in `Z` form).

The call is **idempotent**: submitting the same `(drive_id, possessor, delivery_time, receipt_ref)` combination twice returns the same `event_id` without creating a duplicate audit entry. Idempotency is scoped to the current project lifecycle — the effective `project_id` (resolved from the request payload or the drive's binding) is included in the match, so a prior-project handoff record on the same drive does not satisfy the idempotency check for a new project.

Response: returns the recorded handoff event including `event_id`, `event_type`, `recorded_at`, and all submitted fields.

To refresh and retrieve the job-scoped chain-of-custody snapshot:

```bash
# Refresh and store the latest snapshot (admin/manager only)
curl -k -X POST -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/jobs/42/chain-of-custody/refresh"

# Retrieve the stored snapshot (admin/manager/processor/auditor)
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/jobs/42/chain-of-custody"
```

The returned CoC snapshot reports `drive_sn` as the parsed hardware serial number when the drive identity includes one. When the trusted drive identity has no serial component, `drive_sn` is an empty string.

> **Note:** Archived jobs continue returning their last stored snapshot through `GET /jobs/{job_id}/chain-of-custody`, but `POST /jobs/{job_id}/chain-of-custody/refresh` returns `409 Conflict` once the job is archived.
> Full audit history for the drive remains visible via `GET /audit`.

---

## Job Management

Export jobs copy evidence data from a network mount (or local path) to an
assigned USB drive. This section covers the full job lifecycle from creation
through verification and manifest generation.

### Job Lifecycle

Every export job passes through a defined set of states:

```text
    ┌──────────┐    start     ┌────────────┐            ┌──────────┐                ┌─────────────┐
    │ PENDING  │ ────────────►│ PREPARING  │───────────►│ RUNNING  │──────────────► │  COMPLETED  │
    └──────────┘              └────────────┘            └──────────┘   success      └─────────────┘
      │                           │                       │                             ▲
      │                           │ failure               │ failure    ┌──────────┐     │ pass
      │                           └──────────────────────►│──────────► │  FAILED  │     │
      │                                                   │            └──────────┘     │
      │                                                   │                             │
      │                    ┌────────────┐    verify       │                             │
      │                    │ VERIFYING  │──────────────────────────────────────────────►│
      │                    └────────────┘         ▲                                     │
      │                                           │                                     │
      └───────────────────────────────────────────┴─────────────────────────────────────┘
            (after RUNNING completes)                                fail ──► FAILED
```

| State | Meaning |
|-------|----------|
| `PENDING` | Job created but not yet started |
| `PREPARING` | Startup preparation is in progress before copy threads begin or resume |
| `RUNNING` | Copy is actively in progress (background task) |
| `VERIFYING` | Hash verification of copied files in progress |
| `COMPLETED` | All files copied and (optionally) verified successfully |
| `FAILED` | Copy or verification encountered an unrecoverable error |

Key behaviors:

- **Create** registers the job with source path, project ID, and evidence number. The job starts in `PENDING`.
- **Start** launches the background copy process (`PENDING → PREPARING → RUNNING`). Progress is tracked via `copied_bytes` and per-file status. Immediately after start, ECUBE can legitimately return `PREPARING` with `total_bytes=0`, `copied_bytes=0`, and `file_count=0` while startup analysis is still scanning the source and calculating totals.
- **Verify** (optional) compares checksums of copied files against source (`RUNNING/completed → VERIFYING → COMPLETED` or `FAILED`).
- **Manifest** generates a JSON document on the USB drive listing all copied files with their checksums, sizes, and metadata.
- Failed files are automatically retried up to `max_file_retries` times. During the configured retry delay, ECUBE requeues the failed file and leaves worker capacity available for healthy pending files.

### Create Export Job

Registers a new export job. The job's `project_id` must match the target
drive's `current_project_id` — project isolation is enforced at copy time.

```bash
# Requires admin, manager, or processor role
curl -k -X POST https://localhost:8443/jobs \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "PROJECT-42",
    "evidence_number": "EV-2026-001",
    "source_path": "/mnt/evidence/case-001",
    "drive_id": 1,
    "thread_count": 4
  }'
```

Optional parameters:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `drive_id` | `null` | Pre-assign a specific USB drive (omit for auto-assignment) |
| `thread_count` | `4` | Parallel copy threads (1–8) |
| `max_file_retries` | `3` | Maximum retry attempts per failed file |
| `retry_delay_seconds` | `1` | Delay before a failed file becomes eligible for another retry attempt |
| `target_mount_path` | `null` | Alternative target mount path instead of the assigned drive mount path |
| `callback_url` | `null` | HTTPS URL that receives a job-status callback when the job reaches `COMPLETED` or `FAILED` |
| `created_by` | `null` | Optional username attribution override for audit/job metadata |

> **Thread count guidance:** `thread_count` controls parallel copy workers, not a guaranteed throughput multiplier. Copy work is I/O-bound, and the best value depends mostly on the source data shape plus the source and destination media. CPU count is a secondary factor.
>
> Typical starting points:
>
> - Mostly small files (many files, small per-file size): start higher, for example `12`. Per-file overhead dominates and parallel workers help keep the source and destination busy.
> - Mostly large files (few files, large per-file size): start lower, for example `4`. Each file already streams continuously, so additional threads add little throughput.
> - Mixed workloads: start at `4` to `8` and adjust from there.
>
> More copy threads are not always better. If copy speed plateaus, other services slow down, or the UI becomes sluggish, reduce `thread_count`.

> **Webhook callback details:** For callback payload format, retry behavior, delivery failure handling, and receiver examples, see [12-third-party-integration.md](12-third-party-integration.md#7-webhook-callbacks).

#### callback_url integration note

Use `callback_url` when an external orchestration or case-management system should receive asynchronous completion signals instead of polling `GET /jobs/{job_id}` continuously.

- `callback_url` must be `https://`.
- Callbacks are sent when the job reaches a terminal state (`COMPLETED` or `FAILED`).
- Callback payloads include file outcome counters plus `completion_result` so downstream systems can distinguish clean success from partial-success completion.
- Delivery outcomes are recorded in audit logs (`CALLBACK_SENT`, `CALLBACK_DELIVERY_FAILED`, `CALLBACK_DELIVERY_DROPPED`).

#### Automatic Drive Assignment

When `drive_id` is omitted from the request, ECUBE automatically selects a
drive using strict disambiguation rules:

1. **Single project-bound drive** — If exactly one `AVAILABLE` drive is already
   bound to the job's `project_id`, it is selected automatically. If the drive
   is temporarily unavailable (e.g. locked by a concurrent operation or its
   state changed), the request fails with HTTP 409 — the caller should retry
   after a short delay.
2. **Unbound fallback** — If no project-bound drives are available, the system
   picks the first `AVAILABLE` drive with no project binding and assigns the
   project to it.
3. **Multiple project-bound drives (409)** — If more than one `AVAILABLE` drive
   is bound to the project, the request fails with HTTP 409. The caller must
   specify `drive_id` to disambiguate.
4. **No usable drive (409)** — If no `AVAILABLE` drive is bound to the project
   and no unbound `AVAILABLE` drive can be acquired, the request fails with
   HTTP 409. The caller should retry, as drives may be temporarily held by
   concurrent operations.

When `drive_id` is provided explicitly, the system validates project isolation
and requires the drive to be in `AVAILABLE` state (drives in `DISCONNECTED`, `IN_USE`,
or any other state are rejected with HTTP 409). If the drive is currently
unbound (`current_project_id` is null), the system binds it to the requested
project before committing, consistent with auto-assignment behaviour.

> **Drive Capacity Warning**
>
> ECUBE does **not** validate free space on the target drive before or during
> copy operations. The system now exposes `available_bytes` as the last known
> available space reading for mounted USB drives and continues to track
> `capacity_bytes` (total drive size from sysfs), but it does not compare
> source data size against available drive space before or during copy.
> If the drive fills up during a copy, individual files will fail with write
> errors.
>
> It is the **caller's responsibility** to ensure the target drive has
> sufficient space for the data being copied. This is especially critical for
> automated or third-party integrations where the operator may not be
> monitoring drive usage in real time.
>
> When a project has multiple drives, choosing the correct drive (by specifying
> `drive_id`) also serves as an implicit capacity decision — the caller selects
> the drive they know has room.

Response:

```json
{
  "id": 1,
  "project_id": "PROJECT-42",
  "evidence_number": "EV-2026-001",
  "source_path": "/mnt/evidence/case-001",
  "target_mount_path": null,
  "status": "PENDING",
  "total_bytes": 0,
  "copied_bytes": 0,
  "file_count": 0,
  "thread_count": 4,
  "max_file_retries": 3,
  "retry_delay_seconds": 1,
  "created_by": "ecube-admin"
}
```

> **Note:** The `source_path` must be accessible from the ECUBE service
> (e.g., a mounted NFS/SMB share). Use the [Add Share](#add-share)
> task to configure shares before creating jobs.

### View Job Status

Returns the current state, progress counters, and metadata for an export job.

```bash
# Requires any authenticated role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/jobs/1
```

Key fields in the response:

| Field | Description |
|-------|-------------|
| `status` | Current job state (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `VERIFYING`) |
| `total_bytes` | Total bytes to copy |
| `copied_bytes` | Bytes copied so far (use for progress calculation) |
| `file_count` | Total number of files in the job |
| `startup_analysis_status` | Startup-analysis lifecycle (`NOT_ANALYZED`, `ANALYZING`, `READY`, `STALE`, `FAILED`) |
| `startup_analysis_ready` | Whether a persisted startup-analysis result is currently ready for Start to reuse |
| `startup_analysis_last_analyzed_at` | Most recent successful startup-analysis completion time |
| `startup_analysis_failure_reason` | Sanitized job-level startup-analysis failure summary, when present |
| `startup_analysis_file_count` | Discovered file count from the persisted startup-analysis summary |
| `startup_analysis_total_bytes` | Estimated total bytes from the persisted startup-analysis summary |

Immediately after a job starts, polling clients can see `status: "RUNNING"` together with `total_bytes: 0`, `copied_bytes: 0`, and `file_count: 0`. Treat that as the normal startup-analysis phase rather than as a stalled or completed copy.

Manual `POST /jobs/{job_id}/analyze` keeps the job in `PENDING` while `startup_analysis_status` moves through `ANALYZING` and then into `READY`, `STALE`, or `FAILED`. While startup analysis is actively running, lifecycle mutations such as edit, start, complete, delete, re-analyze, and startup-analysis cache clear can return HTTP 409 and should be retried only after the analyze run has finished.

Example response (job in progress):

```json
{
  "id": 1,
  "project_id": "PROJECT-42",
  "evidence_number": "EV-2026-001",
  "source_path": "/mnt/evidence/case-001",
  "status": "RUNNING",
  "total_bytes": 5368709120,
  "copied_bytes": 2147483648,
  "file_count": 342,
  "thread_count": 4
}
```

### Start Copy Job

Launches the background copy process. The job transitions from `PENDING` to
`PREPARING`, then to `RUNNING`, and files begin copying using the configured thread count.

```bash
# Requires admin, manager, or processor role
curl -k -X POST https://localhost:8443/jobs/1/start \
  -H "Authorization: Bearer $JWT_TOKEN"
```

To override the thread count at start time:

```bash
curl -k -X POST https://localhost:8443/jobs/1/start \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"thread_count": 2}'
```

Response: returns the job object with `status: "RUNNING"`.

On the first response after start, totals can still be zero while the background task scans the source tree and calculates file and byte totals. Integrations should continue polling `GET /jobs/{job_id}` until totals become available or the job reaches a terminal state.

> **Note:** The copy runs as a background task. Poll `GET /jobs/{job_id}` to
> monitor progress. Per-file status (`PENDING`, `COPYING`, `DONE`, `ERROR`,
> `RETRYING`) is tracked in the `export_files` table.

To monitor elapsed copy time, use `active_duration_seconds` as the persisted cumulative active runtime across earlier run and resume cycles. For a currently active job, combine that stored value with the current run segment since `started_at` to derive live duration. Paused time is excluded from the cumulative total.

Copy rate is derived from the job detail response rather than returned as a dedicated field. A simple operator-facing calculation is `copied_bytes / effective_active_duration_seconds`, where `effective_active_duration_seconds` is the stored `active_duration_seconds` plus the current live segment for active jobs.

```bash
# Derive live duration and copy rate from GET /jobs/{job_id}
curl -sk -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/jobs/$JOB_ID" \
| jq '
  . as $job
  | ($job.active_duration_seconds // 0) as $stored
  | (if ($job.status == "RUNNING" or $job.status == "PAUSING") and ($job.started_at != null)
     then $stored + ((now - ($job.started_at | fromdateiso8601)) | floor)
     else $stored
     end) as $effective_seconds
  | {
      status: $job.status,
      copied_bytes: ($job.copied_bytes // 0),
      total_bytes: ($job.total_bytes // 0),
      active_duration_seconds: $effective_seconds,
      copy_rate_bytes_per_second:
        (if $effective_seconds > 0
         then (($job.copied_bytes // 0) / $effective_seconds)
         else 0
         end)
    }'
```

For terminal jobs, `active_duration_seconds` is already the final cumulative active runtime and no additional live segment needs to be added.

### Verify Copied Data

After the copy completes, verify file integrity by comparing checksums
between source and destination.

```bash
# Requires admin, manager, or processor role
curl -k -X POST https://localhost:8443/jobs/1/verify \
  -H "Authorization: Bearer $JWT_TOKEN"
```

> **Note:** Verification runs as a background task (`VERIFYING` state).
> On success the job transitions to `COMPLETED`; on failure it transitions
> to `FAILED`. Poll `GET /jobs/{job_id}` for the final result.

### Download Manifest

ECUBE automatically creates a JSON manifest file on the assigned USB drive when
a job reaches a clean `COMPLETED` state with no failed or timed-out files. The
manifest lists copied files with their checksums, sizes, and job metadata for
chain-of-custody documentation and compliance audits.

```bash
# Requires admin, manager, or processor role
curl -k https://localhost:8443/jobs/1/manifest/download \
  -H "Authorization: Bearer $JWT_TOKEN"
```

> **Note:** The manifest is written to the target USB drive as a plain JSON
> file when the job completes cleanly. The download endpoint returns that
> generated `manifest.json` file for operator retrieval.

### Get File Hashes

Retrieve the MD5 and SHA-256 hashes for a single export file. Useful for
individual file auditing.

```bash
# Requires admin or auditor role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/files/42/hashes
```

Example response:

```json
{
  "file_id": 42,
  "relative_path": "docs/report.pdf",
  "md5": "d41d8cd98f00b204e9800998ecf8427e",
  "sha256": "e3b0c44298fc1c149afbf4c8996fb924...f0",
  "size_bytes": 1048576
}
```

### Compare File Hashes

Compare the hashes of two individual files to verify they are identical.
Useful for spot-checking specific files across source and destination.

```bash
# Requires admin or auditor role
curl -k -X POST https://localhost:8443/files/compare \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"file_id_a": 42, "file_id_b": 108}'
```

Example response:

```json
{
  "match": true,
  "hash_match": true,
  "size_match": true,
  "path_match": true,
  "file_a": {
    "file_id": 42,
    "relative_path": "docs/report.pdf",
    "sha256": "a1b2c3...f0",
    "size_bytes": 1048576
  },
  "file_b": {
    "file_id": 108,
    "relative_path": "docs/report.pdf",
    "sha256": "a1b2c3...f0",
    "size_bytes": 1048576
  }
}
```

### Typical Job Workflow

A complete controlled export follows this sequence:

1. **Mount source** — add a network mount pointing to the evidence share
2. **Enable ports** — enable the USB ports you want to use (`PATCH /admin/ports/{port_id}`)
3. **Prepare drive** — discover, format, and initialize a USB drive for the project
4. **Create job** — `POST /jobs` with project ID, evidence number, source path, and drive ID
5. **Optional manual analyze** — `POST /jobs/{job_id}/analyze` to scan the source and persist startup-analysis results before copy starts
6. **Start copy** — `POST /jobs/{job_id}/start`
7. **Monitor progress** — poll `GET /jobs/{job_id}` until `status` is `COMPLETED` or `FAILED`, and derive cumulative active duration or copy rate from `active_duration_seconds`, `started_at`, and `copied_bytes` when needed
8. **Verify** — `POST /jobs/{job_id}/verify` to confirm data integrity
9. **Download manifest** — `GET /jobs/{job_id}/manifest/download` after clean completion auto-generates it for chain-of-custody records
10. **Eject drive** — `POST /drives/{drive_id}/prepare-eject` for safe removal

---

## Share Management

Network shares provide access to evidence data stored on NFS or SMB servers.
Shares must be registered before they can be used as source paths in export
jobs.

### Share States

| State | Meaning |
|-------|----------|
| `MOUNTED` | Share is active and accessible |
| `UNMOUNTED` | Share is registered but not currently active |
| `ERROR` | Share failed to connect — check credentials or network |

### List Shares

Returns all registered network shares and their current connectivity status.
Credentials are not included in the response.

```bash
# Requires any authenticated role
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/shares
```

Example response:

```json
[
  {
    "id": 1,
    "type": "NFS",
    "remote_path": "nfs.example.com:/evidence",
    "local_mount_point": "/mnt/evidence",
    "status": "MOUNTED",
    "last_checked_at": "2026-03-18T14:30:00Z"
  },
  {
    "id": 2,
    "type": "SMB",
    "remote_path": "//fileserver/cases",
    "local_mount_point": "/mnt/cases",
    "status": "ERROR",
    "last_checked_at": "2026-03-18T14:30:00Z"
  }
]
```

### Add Share

Registers a new network share, assigns it to a project, and attempts to connect immediately. The resulting status reflects whether the share succeeded.

ECUBE rejects exact duplicate remote sources for all projects and rejects overlapping parent or child remote paths when the project assignment differs. Nested paths for the same project remain allowed. If another operator is updating share configuration at the same time, ECUBE may return a transient `409 Conflict` instead of creating a duplicate entry.

```bash
# Requires admin or manager role
# NFS mount (no credentials needed)
curl -k -X POST https://localhost:8443/shares \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "NFS",
    "remote_path": "nfs.example.com:/evidence",
    "project_id": "PROJECT-42"
  }'

# SMB mount with credentials
curl -k -X POST https://localhost:8443/shares \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "SMB",
    "remote_path": "//fileserver/cases",
    "project_id": "PROJECT-42",
    "username": "svc-ecube",
    "password": "s3cret"
  }'
```

Response: returns the share object with `status` reflecting the connection result (`MOUNTED` or `ERROR`). Conflicting remote-path requests return `409 Conflict` with a validation message.

> **Note:** As an alternative to inline credentials, use `credentials_file` to reference a file on the host containing credentials.

### Test Candidate Share Connectivity

Validates an Add Share or Edit Share configuration without persisting a share row. This endpoint powers the dialog-level `Test` action and returns the candidate share payload used to enable `Create` or `Save` after a successful validation.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/shares/test \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "NFS",
    "remote_path": "192.168.20.240:/volume1/demo-case-002",
    "project_id": "PROJECT-42",
    "nfs_client_version": "4.1"
  }'
```

Response: returns the candidate share object with `status` reflecting the validation result and can include `validation_warning` when the validation succeeds but the server exposes an operator-relevant advisory. For example, ECUBE can report that the effective `NFS 4.1` validation path validated slowly while a validation-only `NFS 3` probe against the same server completed much faster. When validation cannot complete successfully but ECUBE still has that advisory to surface, the endpoint can instead return `409 Conflict` with `code="MOUNT_VALIDATION_ADVISORY"` plus the same operator-safe guidance in the response message. The same warning behavior applies when the request relies on the default `4.1` setting instead of explicitly sending `"nfs_client_version": "4.1"`.

### Discover Available Shares

Discovers SMB shares or NFS exports before creating a share. This endpoint is intended for the Add Share browse dialog and reuses the server seed plus optional credentials entered by the operator.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/shares/discover \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "SMB",
    "remote_path": "//fileserver",
    "username": "svc-ecube",
    "password": "s3cret"
  }'
```

Response: returns a `shares` array of sanitized remote paths and display names suitable for the Add Share dialog, including when demo mode is enabled. If required host discovery tooling is missing it returns a `500` detail telling the operator which package to install before retrying.

### Remove Share

Deletes a share configuration. Any in-progress jobs using this share as a
source path may fail. If the local mount point is still active, ECUBE attempts
to unmount it before deleting the share record. If the host reports that the
target is already unmounted, the delete still succeeds.

```bash
# Requires admin or manager role
curl -k -X DELETE https://localhost:8443/shares/1 \
  -H "Authorization: Bearer $JWT_TOKEN"
```

Returns `204 No Content` on success.

### Validate Share

Tests connectivity for a specific share by attempting to reconnect with
stored credentials. Updates the share's `status` and `last_checked_at`.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/shares/1/validate \
  -H "Authorization: Bearer $JWT_TOKEN"
```

Response: returns the updated share object.

### Validate All Shares

Tests connectivity for every registered share in one call. Useful as a
pre-flight check before starting a batch of export jobs.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/shares/validate \
  -H "Authorization: Bearer $JWT_TOKEN"
```

Response: returns an array of all share objects with updated statuses.

### Manual Managed-Mount Reconciliation

Runs a live-safe reconciliation pass for managed mounts without restarting the service. This pass only reconciles managed network mounts and managed USB mount slots. It intentionally excludes startup-only identity, job, and drive-discovery reconciliation.

```bash
# Requires admin or manager role
curl -k -X POST https://localhost:8443/introspection/reconcile-managed-mounts \
  -H "Authorization: Bearer $JWT_TOKEN"
```

Example response:

```json
{
  "status": "ok",
  "scope": "managed_mounts_only",
  "network_mounts_checked": 2,
  "network_mounts_corrected": 1,
  "usb_mounts_checked": 1,
  "usb_mounts_corrected": 1,
  "failure_count": 0
}
```

Operational notes:

- `status` is `ok` when no corrective-operation failures are recorded, and `partial` when one or more corrective operations fail.
- If a manual run is already in progress, the endpoint returns `409 Conflict` with code `MANUAL_RECONCILIATION_IN_PROGRESS`.
- The endpoint is intended for operators investigating mount drift and is safe to run during normal service operation.

---

## Auditing

ECUBE maintains an append-only audit log that records every security-relevant
event in the system. Audit entries are structured JSON records stored in the
`audit_logs` database table. They cannot be modified or deleted through the
API — only queried and (optionally) purged by retention policy.

### What Gets Audited

Every audit entry contains:

| Field | Description |
|-------|-------------|
| `id` | Unique entry ID |
| `timestamp` | ISO 8601 timestamp (server time, UTC) |
| `user` | Username of the actor (null for system events) |
| `action` | Machine-readable action code |
| `job_id` | Related export job ID (if applicable) |
| `details` | Structured JSON metadata specific to the action |
| `client_ip` | Client IP address of the request originator (null for background/system events) |

### Audit Actions Reference

#### Authentication & Authorization

| Action | Trigger |
|--------|---------|
| `AUTH_FAILURE` | Failed login attempt |
| `AUTHORIZATION_DENIED` | User lacks required role for endpoint |

#### System Setup

| Action | Trigger |
|--------|---------|
| `SYSTEM_INITIALIZED` | First-time system initialization completed |
| `DATABASE_CONNECTION_TEST` | Database connectivity test executed |
| `DATABASE_PROVISIONED` | Database schema provisioned |
| `DATABASE_SETTINGS_UPDATED` | Application settings changed via API |

#### Drive Management

| Action | Trigger |
|--------|---------|
| `DRIVE_DISCOVERED` | New drive inserted and recorded during discovery sync |
| `DRIVE_INITIALIZED` | Drive bound to a project |
| `DRIVE_FORMATTED` | Drive filesystem formatted, with best-effort post-format filesystem and free-space details |
| `DRIVE_FORMAT_FAILED` | Drive format operation failed |
| `DRIVE_FORMAT_DB_UPDATE_FAILED` | Format succeeded but DB update failed |
| `DRIVE_EJECT_PREPARED` | Drive flushed and unmounted for removal |
| `DRIVE_EJECT_FAILED` | Eject operation failed |
| `DRIVE_REMOVED` | Drive no longer detected during discovery sync |
| `INIT_REJECTED_FILESYSTEM` | Drive init rejected due to unsupported filesystem |
| `PROJECT_ISOLATION_VIOLATION` | Attempt to use drive bound to a different project |
| `USB_DISCOVERY_SYNC` | USB discovery scan completed |
| `PORT_ENABLED` | USB port enabled for ECUBE use |
| `PORT_DISABLED` | USB port disabled |

#### Job Lifecycle

| Action | Trigger |
|--------|---------|
| `JOB_CREATED` | New export job registered |
| `JOB_STARTED` | Copy process launched |
| `JOB_START_REJECTED_CAPACITY` | Initial start rejected because startup-analysis estimated bytes exceed the assigned drive's last known available space |
| `JOB_VERIFY_STARTED` | Hash verification started |
| `JOB_TIMEOUT` | Copy job exceeded time limit |
| `JOB_STATUS_PERSIST_FAILED` | Failed to save job status to database |
| `JOB_RECONCILED` | In-progress job (RUNNING/VERIFYING) failed during startup reconciliation |
| `JOB_STARTUP_ANALYSIS_RECONCILED` | Stale startup-analysis state (`ANALYZING`) recovered during startup reconciliation |
| `MANIFEST_CREATED` | Manifest file generated on drive |

#### File Operations

| Action | Trigger |
|--------|---------|
| `FILE_COPY_START` | Individual file copy began |
| `FILE_COPY_SUCCESS` | File copied and checksummed successfully |
| `FILE_COPY_FAILURE` | File copy failed after all retries; details are stored as safe classified values such as `error_code` and `error_detail` instead of raw provider text |
| `FILE_COPY_RETRY` | File copy retried after transient failure |
| `FILE_HASHES_RETRIEVED` | File hash lookup performed |
| `FILE_COMPARE` | Two files compared by hash |

#### Share Management

| Action | Trigger |
|--------|---------|
| `MOUNT_ADDED` | Network mount registered and attempted |
| `MOUNT_ADD_REJECTED_CONFLICT` | Duplicate or cross-project overlapping remote mount request rejected |
| `MOUNT_REMOVED` | Network mount deleted |
| `MOUNT_VALIDATED` | Mount connectivity re-tested |
| `MOUNT_RECONCILED` | Mount state corrected during startup reconciliation (MOUNTED → UNMOUNTED/ERROR) |
| `MANUAL_MOUNT_RECONCILIATION` | Manual managed-mount reconciliation run executed via API |

#### Webhook Callbacks

| Action | Trigger |
|--------|---------|
| `CALLBACK_SENT` | Callback delivered successfully (HTTP 2xx) |
| `CALLBACK_DELIVERY_FAILED` | All retries exhausted, SSRF blocked, redirect received, or permanent failure |
| `CALLBACK_DELIVERY_DROPPED` | Delivery dropped due to backpressure (queue full) |

#### Administrative

| Action | Trigger |
|--------|---------|
| `LOG_FILES_LISTED` | Log file listing accessed |
| `LOG_FILES_LIST_DENIED` | Non-admin denied access to log file listing |
| `LOG_FILE_DOWNLOADED` | Log file downloaded |
| `LOG_FILE_DOWNLOAD_DENIED` | Non-admin denied access to log file download |

### Querying Audit Logs

The audit API supports filtering by user, action, job, time range, and
pagination.

```bash
# Requires admin, manager, or auditor role

# All recent entries (default limit: 100)
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/audit

# Filter by user and action
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?user=griffin&action=JOB_STARTED&limit=50"

# Filter by job ID
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?job_id=42"

# Filter by time range (ISO 8601)
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?since=2026-03-01T00:00:00Z&until=2026-03-18T23:59:59Z"

# Pagination
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?limit=50&offset=100"
```

Supported query parameters:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `user` | string | — | Filter by username |
| `action` | string | — | Filter by action code |
| `job_id` | int | — | Filter by related job ID |
| `since` | datetime | — | Entries at or after this timestamp |
| `until` | datetime | — | Entries at or before this timestamp |
| `limit` | int | 100 | Maximum results (1–1000) |
| `offset` | int | 0 | Number of results to skip |

Example response:

```json
[
  {
    "id": 847,
    "timestamp": "2026-03-18T14:30:00Z",
    "user": "griffin",
    "action": "JOB_STARTED",
    "job_id": 42,
    "details": {
      "thread_count": 4
    }
  },
  {
    "id": 846,
    "timestamp": "2026-03-18T14:29:55Z",
    "user": "griffin",
    "action": "JOB_CREATED",
    "job_id": 42,
    "details": {
      "project_id": "PROJ-001",
      "evidence_number": "EV-2026-0042",
      "source_path": "/mnt/evidence/case42",
      "drive_id": 3
    }
  }
]
```

### Common Audit Queries

```bash
# Failed login attempts
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?action=AUTH_FAILURE&limit=100"

# All project isolation violations
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?action=PROJECT_ISOLATION_VIOLATION"

# Activity for a specific user
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?user=alba"

# Full timeline for a specific job
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?job_id=42"

# All drive events in a date range
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?action=DRIVE_INITIALIZED&since=2026-03-01T00:00:00Z"
```

### Retention and Cleanup

Audit logs are retained for a configurable period (default: **365 days**).
Expired logs are automatically purged at application startup.

After audit cleanup, **startup state reconciliation** runs automatically to
correct any stale state left by an unclean shutdown or reboot.  In
multi-worker deployments a cross-process `reconciliation_lock` guard table
ensures only one worker runs reconciliation — the others skip it:

1. **Mount reconciliation** — verifies all `MOUNTED` mounts against the OS
   and transitions stale entries to `UNMOUNTED` (or `ERROR` if the OS check
   fails). Emits `MOUNT_RECONCILED` audit events.
2. **Job reconciliation** — marks any `RUNNING` or `VERIFYING` jobs as
  `FAILED` (no worker process survives a restart). The same pass also
  recovers jobs left in `startup_analysis_status=ANALYZING`: if the persisted
  startup-analysis snapshot is still current, ECUBE restores `READY`; if not,
  it clears the stale snapshot and resets the job to `NOT_ANALYZED`. Emits
  `JOB_RECONCILED` and `JOB_STARTUP_ANALYSIS_RECONCILED` audit events.
3. **Drive reconciliation** — re-runs USB discovery to sync physical device
   presence with the database (same as a periodic discovery cycle).

Reconciliation is fully idempotent and each pass is error-isolated — a
failure in one pass does not block the others. Observability side-effects
(mount `last_checked_at` timestamps and `USB_DISCOVERY_SYNC` audit entries)
are written on every run but do not represent domain state changes. The lock
is released automatically after reconciliation completes (success or failure).
A stale lock (> 5 minutes, indicating a crashed worker) is reclaimed
automatically by the next startup. No manual recovery steps are required
after a service restart.

The jobs pass emits a deterministic startup log line immediately after `Startup reconciliation: checking jobs`: `Startup reconciliation: jobs result`. On success, the structured fields include `status: ok`, `jobs_checked`, `jobs_corrected`, `startup_analysis_checked`, and `startup_analysis_corrected`; on failure, the fields include `status: failed` and `reason: job_reconciliation_failed`. This log signature is operator-safe and can be used for startup observability alerts.

| Setting | Default | Description |
|---------|---------|-------------|
| `AUDIT_LOG_RETENTION_DAYS` | `365` | Days to retain audit entries (0 = no auto-purge) |
| `AUDIT_LOG_DEFAULT_LIMIT` | `100` | Default page size for queries |
| `AUDIT_LOG_MAX_LIMIT` | `1000` | Maximum allowed page size |

To manually purge old entries via PostgreSQL:

```bash
psql -U ecube -d ecube << 'EOF'
DELETE FROM audit_logs
WHERE timestamp < NOW() - INTERVAL '1 year';
VACUUM ANALYZE audit_logs;
EOF
```

> **Note:** The audit log is append-only by design. There is no API endpoint
> to delete or modify audit entries. Manual purge should only be performed
> by a database administrator in accordance with your retention policy.

---

## Monitoring and Logs

### Service Logs

#### Systemd

```bash
# View recent logs
sudo journalctl -u ecube -n 100

# Follow logs in real-time
sudo journalctl -u ecube -f

# Filter by log level
sudo journalctl -u ecube -p err

# View logs for last 24 hours
sudo journalctl -u ecube --since "24 hours ago"
```

#### Docker Compose

```bash
# View logs
docker compose -f docker-compose.ecube.yml logs ecube-host

# Follow logs
docker compose -f docker-compose.ecube.yml logs -f ecube-host

# View specific number of lines
docker compose -f docker-compose.ecube.yml logs -n 100 ecube-host
```

### Database Logs

Monitor database performance and slow queries:

```bash
# Connect to PostgreSQL
psql -U ecube -d ecube -h localhost

# View recent activity
SELECT * FROM pg_stat_statements ORDER BY total_time DESC LIMIT 10;

# View audit logs
SELECT timestamp, user, action, job_id FROM audit_logs ORDER BY timestamp DESC LIMIT 50;
```

### System Metrics

Monitor CPU, memory, disk, and network:

```bash
# Overall system stats
top

# Disk usage
df -h /opt/ecube

# Network connections (port 8443)
sudo netstat -tlnp | grep 8443

# USB device enumeration
lsusb -v

# Process resource usage
ps aux | grep uvicorn
```

### Health Checks

```bash
# Basic health check (no auth required)
curl -k https://localhost:8443/health
# Response: {"status": "ok"}

# API version endpoint (no auth required)
curl -k https://localhost:8443/introspection/version

# System health — host metrics plus ECUBE process diagnostics (requires auth)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/system-health

# Drive inventory (requires auth)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/drives

# Mount status (requires auth)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/mounts

# USB topology — raw hub/port/device tree from sysfs (requires auth)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/usb/topology

# Block devices — all devices detected by the kernel (requires auth)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/introspection/block-devices
```

### Application Logs API

ECUBE exposes log files through the API for remote access without SSH.

```bash
# List available log files with size and timestamps (admin only)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/admin/logs

# Download a specific log file (admin only)
curl -k -H "Authorization: Bearer $TOKEN" \
  https://localhost:8443/admin/logs/ecube.log -o ecube.log
```

> **Note:** Path traversal is blocked server-side — only files within the
> configured log directory can be accessed.

---

## Troubleshooting

### Jobs Marked FAILED After Restart

**Symptom:** Jobs that were `RUNNING` or `VERIFYING` now show `FAILED` after
a service restart.

**Explanation:** This is expected behavior. Startup reconciliation
automatically fails any in-progress jobs because worker processes do not
survive a restart. Check the audit log for `JOB_RECONCILED` entries to
confirm:

```bash
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?action=JOB_RECONCILED"
```

Each entry includes the `old_status` and `reason: "interrupted by restart"`.
Use `POST /jobs/{job_id}/start` on the same failed job when the destination remains valid for continuation. This restart path preserves file rows already marked `DONE` and re-queues non-`DONE` rows during `PREPARING`, so recovery behavior matches the failed-job workflow shown in Job Detail.

### Mounts Showing UNMOUNTED or ERROR After Restart

**Symptom:** Network mounts that were `MOUNTED` now show `UNMOUNTED` or
`ERROR` after a restart.

**Explanation:** Startup reconciliation verifies each `MOUNTED` mount against
the OS. Mounts that are no longer active (e.g. the NFS/SMB server was
unreachable during shutdown) are corrected. Check audit log for
`MOUNT_RECONCILED` entries:

```bash
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  "https://localhost:8443/audit?action=MOUNT_RECONCILED"
```

Verify current status with `POST /shares/{share_id}/validate`, then re-create the share via `POST /shares` if it needs to be re-established.

### Service Won't Start

**Symptom:** `systemctl start ecube` fails or service immediately stops.

**Debugging:**

```bash
# Check logs
sudo journalctl -u ecube -n 50

# Verify configuration file
cat /opt/ecube/.env

# Test Python import
sudo -u ecube /opt/ecube/venv/bin/python3 -c "import app.main" 2>&1

# Test database connection
sudo -u ecube /opt/ecube/venv/bin/python3 -c "import os; from sqlalchemy import create_engine, text; engine = create_engine(os.getenv('DATABASE_URL')); conn = engine.connect(); print(conn.execute(text('SELECT 1')).scalar()); conn.close()"
```

**Solutions:**

- Verify `.env` file exists and is readable: `sudo -u ecube cat /opt/ecube/.env`
- Check database connectivity: `psql -U ecube -d ecube -h localhost -c "SELECT 1"`
- Verify TLS certificate files exist: `ls -la /opt/ecube/certs/`
- Check disk space: `df -h /opt/ecube`

### High Memory Usage

**Symptom:** ECUBE process consuming >4GB RAM.

**Debugging:**

```bash
# Check process memory
ps aux | grep uvicorn
top -p $(pgrep -f uvicorn)

# Database connection pool status
psql -U ecube -d ecube -c "SELECT count(*) FROM pg_stat_activity WHERE datname='ecube';"
```

**Solutions:**

- Reduce uvicorn worker count in systemd service
- Add limit to `.env`: `MAX_POOL_SIZE=10`
- Check for long-running copy jobs: `curl -H "Authorization: Bearer $TOKEN" https://localhost:8443/jobs?status=running`

### API Returns 401 (Unauthorized)

**Symptom:** All API calls return `{"detail": "Missing authentication token"}`

**Debugging:**

```bash
# Check token format
echo $JWT_TOKEN | base64 -d | head -c 200

# Verify secret key matches
echo $SECRET_KEY
```

**Solutions:**

- Ensure `SECRET_KEY` environment variable matches token issuer
- Verify token is not expired: `python3 -c "import jwt; print(jwt.decode('$JWT_TOKEN', options={'verify_signature': False}))"`
- Check Authorization header format: `Authorization: Bearer <token>`

### API Returns 403 (Forbidden)

**Symptom:** Token valid but returns `{"detail": "Insufficient role"}`

**Debugging:**

```bash
# Decode token to see roles
python3 << 'EOF'
import jwt
token = "$JWT_TOKEN"
print(jwt.decode(token, options={"verify_signature": False}))
EOF

# Check group-to-role mapping
cat /opt/ecube/.env | grep ROLE_MAP
```

**Solutions:**

- Verify user's group is in `LOCAL_GROUP_ROLE_MAP` or LDAP mapping
- Check that mapped role is correct for requested action
- Verify `ROLE_RESOLVER` setting matches identity provider

### Copy Job Hangs or Times Out

**Symptom:** Job stuck in `RUNNING` state for hours.

**Debugging:**

```bash
# View job details
curl -H "Authorization: Bearer $TOKEN" \
  "https://localhost:8443/jobs/$JOB_ID"

# Check system resource usage
top
df -h

# Verify network mount is still responsive
df /mnt/evidence
ls /mnt/evidence/case-001
```

**Solutions:**

- Check network connectivity to source/destination
- Verify mount point is still accessible: `mount | grep evidence`
- Check available disk space: `df -h /dev/sdX` (target USB)
- Increase per-file timeout in `.env`: `COPY_JOB_TIMEOUT=7200`
- Kill stuck job (if safe): Cancel via API, restart drive

### USB Drive Not Detected

**Symptom:** Drive not appearing in `GET /drives` API response.

**Debugging:**

```bash
# List USB devices
lsusb -v

# Check sysfs
ls -la /sys/bus/usb/devices/

# Verify udev rules
cat /etc/udev/rules.d/99-ecube-usb.rules

# Manual udev trigger
sudo udevadm trigger
```

**Solutions:**

- Check USB cable connection
- Try different USB port
- Verify USB hub power supply
- Reload udev rules: `sudo udevadm control --reload && sudo udevadm trigger`
- Check for kernel device errors: `dmesg | tail -20`

### Setup Initialization Fails or Gets Stuck

The `POST /setup/initialize` endpoint performs a multi-step process:

1. Inserts a lock row into `system_initialization` (cross-process guard)
2. Creates OS groups (`ecube-admins`, `ecube-auditors`, `ecube-managers`, `ecube-processors`)
3. Creates the admin OS user and sets the password
4. Seeds the admin role in the `user_roles` database table
5. Writes an audit log entry

If any step after the lock row insertion fails, the endpoint attempts to
delete the lock row so that setup can be retried. However, if the lock
row cannot be deleted (e.g., database connectivity lost), subsequent calls
will return `409 Conflict` indefinitely.

#### Symptom: `409 Conflict` but system is not initialized

**Cause:** A previous initialization attempt failed partway through and the
lock row in `system_initialization` was not cleaned up.

**Diagnosis:**

```bash
# Check if the lock row exists
psql -U ecube -d ecube -c "SELECT * FROM system_initialization;"

# Check if the admin role was actually seeded
psql -U ecube -d ecube -c "SELECT * FROM user_roles WHERE role = 'admin';"

# Check ECUBE service logs for CRITICAL-level messages about the lock
sudo journalctl -u ecube --priority=crit --since="1 hour ago"
```

**Resolution:**

```bash
# Remove the stuck lock row
psql -U ecube -d ecube -c "DELETE FROM system_initialization WHERE id = 1;"

# If partial OS state exists, clean it up:
# Check if groups were created
getent group ecube-admins ecube-auditors ecube-managers ecube-processors

# Check if the admin user was created
id <admin-username>

# Retry initialization
curl -k -X POST https://localhost:8443/setup/initialize \
  -H "Content-Type: application/json" \
  -d '{"username": "ecube-admin", "password": "s3cret"}'
```

> **Note:** Retrying `POST /setup/initialize` is safe even if the OS user
> already exists from a prior partial attempt. The endpoint detects the
> existing user, adds it to the `ecube-admins` group, and resets its
> password to the value provided in the request.

#### Symptom: `500 Internal Server Error` during initialization

**Possible causes and states:**

| Error message | What succeeded | What failed | Partial state |
|---|---|---|---|
| "Failed to create OS groups: ..." | Lock acquired | Group creation | Lock released; no OS changes |
| "Failed to create admin user: ..." | Lock acquired, groups exist | User creation | Lock released; groups exist (harmless) |
| "An unexpected error occurred..." | Lock acquired, possibly groups/user | Unknown step | Lock released if possible; check OS state |
| "OS setup completed successfully... but writing the admin role..." | Lock acquired, groups, user | DB role seeding | Lock released; OS user exists without DB role |
| Any message ending with "...the initialization lock could not be released..." | Varies | Lock cleanup also failed | Lock row is stuck; manual `DELETE` required |

**Resolution for each case:**

1. **Lock released:** Simply retry `POST /setup/initialize`. The endpoint
   handles pre-existing OS groups and users gracefully.

2. **Lock stuck (message mentions manual intervention):**
   ```bash
   psql -U ecube -d ecube -c "DELETE FROM system_initialization WHERE id = 1;"
   ```
   Then retry `POST /setup/initialize`.

3. **OS user exists without DB role (after "OS setup completed" error):**
   The retry will detect the existing user, add it to `ecube-admins`, reset
   its password, and re-attempt the DB role seeding.

---

## Backup and Recovery

### Database Backup

#### Automated Daily Backup (Systemd Timer)

```bash
# Create backup script
sudo tee /usr/local/bin/ecube-backup.sh > /dev/null << 'EOF'
#!/bin/bash
set -e

BACKUP_DIR="/mnt/backup/ecube"
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
DB_NAME="ecube"
DB_USER="ecube"

mkdir -p "$BACKUP_DIR"

# Dump database
pg_dump -U "$DB_USER" -d "$DB_NAME" | gzip > "$BACKUP_DIR/ecube_${BACKUP_DATE}.sql.gz"

# Keep only last 30 days
find "$BACKUP_DIR" -name "ecube_*.sql.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_DIR/ecube_${BACKUP_DATE}.sql.gz"
EOF

sudo chmod +x /usr/local/bin/ecube-backup.sh
```

Create systemd service and timer:

```bash
# Backup service
sudo tee /etc/systemd/system/ecube-backup.service > /dev/null << 'EOF'
[Unit]
Description=ECUBE Database Backup
After=network.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/ecube-backup.sh
User=postgres
EOF

# Daily timer (2 AM)
sudo tee /etc/systemd/system/ecube-backup.timer > /dev/null << 'EOF'
[Unit]
Description=Daily ECUBE Backup
Requires=ecube-backup.service

[Timer]
OnCalendar=daily
OnCalendar=*-*-* 02:00:00
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable ecube-backup.timer
sudo systemctl start ecube-backup.timer
```

#### Manual Database Backup

```bash
# Full database dump
pg_dump -U ecube -d ecube > ecube_backup_$(date +%Y%m%d).sql

# Compressed dump
pg_dump -U ecube -d ecube | gzip > ecube_backup_$(date +%Y%m%d).sql.gz

# Specific table (audit logs)
pg_dump -U ecube -d ecube -t audit_logs > audit_logs_backup.sql
```

### Database Recovery

```bash
# Stop ECUBE service
sudo systemctl stop ecube

# Restore from backup
dropdb -U ecube ecube
createdb -U ecube ecube
psql -U ecube -d ecube < ecube_backup_20260306.sql

# Or from compressed backup
zcat ecube_backup_20260306.sql.gz | psql -U ecube -d ecube

# Restart service
sudo systemctl start ecube
```

### Configuration and Secrets Backup

```bash
# Backup .env file (CAREFUL: contains secrets)
sudo cp /opt/ecube/.env /mnt/backup/ecube/.env.backup
sudo chmod 600 /mnt/backup/ecube/.env.backup

# Backup TLS certificates
sudo cp -r /opt/ecube/certs /mnt/backup/ecube/certs.backup

# Backup application code (optional)
sudo cp -r /opt/ecube /mnt/backup/ecube/app.backup_$(date +%Y%m%d)
```

### OS Users and Groups Backup

ECUBE manages OS-level users and groups for authentication. These should be
backed up alongside the database and configuration.

### Minimum Backup Set for Local Accounts

If `ROLE_RESOLVER=local` (PAM/local account mode), a database-only backup is not sufficient to restore operator access. At minimum, back up all of the following together for the same recovery point:

- PostgreSQL database backup (`ecube`), including `user_roles` and `audit_logs`.
- ECUBE configuration file (`/opt/ecube/.env`), especially `ROLE_RESOLVER` and `LOCAL_GROUP_ROLE_MAP`.
- OS identity files: `/etc/passwd`, `/etc/group`, `/etc/shadow`.
- Recommended companion file: `/etc/gshadow` (group password/admin metadata).
- ECUBE runtime authorization artifacts if present on your deployment: PAM/sudoers policy files and service unit overrides.

Without the OS identity files, local users may exist in the ECUBE database but be unable to authenticate via PAM after recovery.

#### Via the API (ECUBE-Managed Only)

Export the ECUBE-managed users and their group memberships as JSON. This is
sufficient to recreate them through the API on a fresh system.

```bash
# Back up ECUBE OS users
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/admin/os-users > ecube_os_users.json

# Back up ECUBE OS groups
curl -k -H "Authorization: Bearer $JWT_TOKEN" \
  https://localhost:8443/admin/os-groups > ecube_os_groups.json
```

#### Via OS-Level Files (All System Users)

Back up the underlying system files directly. This captures all OS users
(not just ECUBE-managed ones) and preserves password hashes.

```bash
sudo cp /etc/passwd /mnt/backup/ecube/passwd.backup
sudo cp /etc/group  /mnt/backup/ecube/group.backup
sudo cp /etc/shadow /mnt/backup/ecube/shadow.backup
sudo cp /etc/gshadow /mnt/backup/ecube/gshadow.backup
sudo chmod 600 /mnt/backup/ecube/shadow.backup
sudo chmod 600 /mnt/backup/ecube/gshadow.backup
```

> **Tip:** Include OS user/group backup in the automated daily backup script
> to ensure user accounts are recoverable alongside the database.

### OS Users and Groups Recovery (Local Account Mode)

Use one of the following recovery methods when `ROLE_RESOLVER=local`.

#### Method A: Recreate from ECUBE API Exports (Preferred for Cross-Host Recovery)

Use this method when rebuilding onto a fresh host where you do not want to overwrite system identity files.

1. Restore database and `/opt/ecube/.env`.
2. Ensure `ROLE_RESOLVER=local` and `LOCAL_GROUP_ROLE_MAP` match the original deployment.
3. Recreate `ecube-*` groups first from `ecube_os_groups.json`.
4. Recreate ECUBE-managed users and their group memberships from `ecube_os_users.json`.
5. Reset user passwords as part of post-restore credential rotation.
6. Validate login using `POST /auth/token` for at least one account per role.

#### Method B: Restore OS Identity Files (Same-Host or Like-for-Like Image Recovery)

Use this method only when restoring onto the same host or an equivalent system image.

```bash
# Stop ECUBE before restoring identity files
sudo systemctl stop ecube

# Restore identity databases
sudo cp /mnt/backup/ecube/passwd.backup /etc/passwd
sudo cp /mnt/backup/ecube/group.backup  /etc/group
sudo cp /mnt/backup/ecube/shadow.backup /etc/shadow
sudo cp /mnt/backup/ecube/gshadow.backup /etc/gshadow

# Enforce secure permissions
sudo chmod 644 /etc/passwd /etc/group
sudo chmod 600 /etc/shadow /etc/gshadow

# Restart ECUBE
sudo systemctl start ecube
```

Post-restore validation checklist:

- Confirm required groups exist: `getent group ecube-admins ecube-managers ecube-processors ecube-auditors`.
- Confirm representative users resolve correctly: `id <username>`.
- Confirm API authentication succeeds for restored users (`POST /auth/token`).
- Confirm role resolution matches expectation (`/users/{username}/roles` for DB roles and fallback behavior).
- Record a recovery validation audit entry by performing a benign admin action.

---

## Maintenance

### Log Rotation

Set up logrotate to prevent log files from consuming disk space:

```bash
sudo tee /etc/logrotate.d/ecube > /dev/null << 'EOF'
/var/log/ecube*.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    create 0640 ecube ecube
    sharedscripts
    postrotate
        systemctl reload ecube > /dev/null 2>&1 || true
    endscript
}
EOF
```

### Certificate Renewal

For Let's Encrypt certificates, set up auto-renewal:

```bash
# If using Certbot
sudo certbot renew --quiet

# For self-signed certificates (before expiration)
sudo -u ecube openssl req -new -x509 -key /opt/ecube/certs/key.pem \
  -out /opt/ecube/certs/cert.pem -days 365 \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=ecube.example.com"

# Restart service to load new certificate
sudo systemctl restart ecube
```

### Database Maintenance

```bash
# Update PostgreSQL statistics
psql -U ecube -d ecube -c "ANALYZE;"

# Reindex tables (if needed for performance)
psql -U ecube -d ecube -c "REINDEX DATABASE ecube;"

# Check table sizes
psql -U ecube -d ecube << 'EOF'
SELECT schemaname, tablename, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) 
FROM pg_tables 
WHERE schemaname !~ '^pg_' 
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
EOF
```

### Software Updates

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Update Python dependencies (in ECUBE venv). This also installs the
# ecube-copy-engine tag pinned in pyproject.toml from github.com, so git and
# outbound HTTPS to GitHub and PyPI are required.
sudo -u ecube /opt/ecube/venv/bin/pip install --upgrade -e /opt/ecube/

# Apply any new database migrations
sudo -u ecube /opt/ecube/venv/bin/alembic upgrade head

# Restart service
sudo systemctl restart ecube
```

## References

- [docs/operations/00-operational-guide.md](00-operational-guide.md)
- [docs/operations/04-configuration-reference.md](04-configuration-reference.md)

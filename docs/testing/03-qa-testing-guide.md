# ECUBE — QA Testing Guide

| Field | Value |
|---|---|
| Title | QA Testing Guide |
| Purpose | Guides QA personnel through manual hands-on ECUBE UI and functional testing in a Linux-based test environment. |
| Updated on | 12/20/26 |
| Audience | QA personnel. |

## Table of Contents

1. [Machine Setup](#1-machine-setup)
2. [Install System Packages](#2-install-system-packages)
3. [Install and Configure PostgreSQL](#3-install-and-configure-postgresql)
4. [Install ECUBE](#4-install-ecube)
5. [Create QA Test Users and Groups](#5-create-qa-test-users-and-groups)
6. [Configure the Environment (Optional)](#6-configure-the-environment-optional)
7. [Generate TLS Certificates](#7-generate-tls-certificates)
8. [Initialize the Database](#8-initialize-the-database)
9. [Start the Service](#9-start-the-service)
10. [Authenticate and Obtain Tokens](#10-authenticate-and-obtain-tokens)
11. [API Test Scenarios](#11-api-test-scenarios)
12. [QA Test Cases](#12-qa-test-cases)
13. [Environment Reset Between Test Runs](#13-environment-reset-between-test-runs)
14. [Service Management](#14-service-management)
15. [Troubleshooting](#15-troubleshooting)
16. [Version Compatibility](#16-version-compatibility)

This guide covers manual QA execution driven by UI behavior and functional test cases. Automated test execution is documented separately and is out of scope here.

## Manual Verification Additions for Audit Filtering and Pagination

Add the following manual checks when a release includes Audit page pagination, distinct filter options, and free-text search.

| Scenario | Steps | Expected |
|---|---|---|
| Distinct filter options load from the backend | Sign in as `admin`, `manager`, or `auditor` and open `Audit` | User, action, and job filters populate with stored distinct values instead of requiring free-text entry |
| Audit filters apply across the full result set | Choose a user, action, or job filter that is known to match records beyond the first page, then click `Apply` | Matching rows are returned from the server and pagination reflects the filtered total rather than a fixed client-side subset |
| Free-text search matches visible audit content | Enter a known project ID, action fragment, or detail substring in the Audit search field and click `Apply` | The table narrows to matching audit rows and no unrelated rows remain visible |
| Pagination requests later result pages | Apply filters that produce more than one page of results and move to a later page | The table updates to the requested page, row order remains newest-first, and the total count remains stable for the same filter set |
| Pagination window shortcuts adapt to screen size | Open `Audit` on a wider screen and verify the numbered page window, then repeat on a smaller screen width | Wider screens expose shortcuts for the current 10-page window with jump controls for the next or previous 10 pages; smaller screens reduce the shortcut window to 5 pages |
| CSV export includes the full filtered result set | Apply a filter that spans multiple pages and click `Export Audit CSV` | The downloaded CSV includes rows from all matching pages, not only the rows visible on the current page |

## Manual Verification Additions for Shares Navigation and Mount Table Fallback

Add the following manual checks when a release includes routing, role-visibility, or host mount-table updates.

| Scenario | Steps | Expected |
|---|---|---|
| Auditor and processor can open Shares from direct navigation | Sign in as `auditor`, then browse directly to `/shares`; repeat as `processor` | The Shares page loads successfully for both roles without redirecting to Dashboard or showing a forbidden state |
| Shares navigation remains consistent after refresh | Sign in as `auditor` or `processor`, open `/shares`, then refresh the browser tab | The SPA route resolves back to Shares and the page remains functional after reload |
| Share detail navigation remains consistent after refresh | Sign in as `admin`, `manager`, or `processor`, open a specific Share Detail route such as `/shares/123`, then refresh the browser tab | The SPA route resolves back to Share Detail, the page remains functional after reload, and same-origin routing does not fall through to a backend API error |
| Mount table parsing reads the configured Linux proc mounts path | Run the backend mount-info test file and inspect the configured mount-path assertions | Tests verify the default path `/proc/mounts` and any configured override path so mount-table parsing stays aligned with Linux procfs semantics |
| Docker Compose USB mount, unmount, and reconciliation use the documented container profile | Start the stack with `docker compose -f docker-compose.ecube.yml up -d --build`, connect a test USB drive to the host, open `Drives` in the ECUBE UI, mount the drive into its managed ECUBE slot, confirm browse access, then unmount it from ECUBE and trigger or wait for the next reconciliation refresh | The `ecube-app` container detects the drive through the documented USB, udev, and sysfs mounts, ECUBE mounts the drive successfully, browse remains available only while the managed mount is active, unmount succeeds cleanly, and reconciliation returns the drive to the correct post-unmount state without depending on any extra host procfs bind mount |

## Manual Verification Additions for Job Source Share Validation

Add the following manual checks when a release includes source-share selection or share-backed job create validation changes.

| Scenario | Steps | Expected |
|---|---|---|
| Job create surfaces share terminology for source-share validation failures | Open `Jobs`, start the create dialog, select a source share that is unavailable to the chosen project or no longer mounted, then attempt to save | The job is not created, and the validation message refers to the selected `share` consistently rather than `mount`, matching the current Shares workflow language |

## Manual Verification Additions for Explicit Drive Binding in Jobs

Add the following manual checks when a release includes explicit destination-drive validation changes in the Jobs create or edit workflow.

| Scenario | Steps | Expected |
|---|---|---|
| Create job rejects an explicitly selected unassigned primary drive | Leave one mounted drive uninitialized or otherwise unassigned, open `Jobs`, start the create dialog, select the matching project and source, then try to save with the unassigned drive selected | The job is not created, and the dialog shows a tailored message instructing the operator to initialize and bind the drive before selecting it |
| Create job rejects an explicitly selected unassigned overflow drive | Open the create dialog for a project that already has one eligible primary drive, add an unassigned mounted drive as overflow, and submit | The job is not created, and the dialog shows the same initialize-and-bind instruction instead of silently rebinding the overflow drive |
| Edit job rejects an explicitly selected unassigned drive | Open a pending job in Job Detail, enter `Edit`, switch the primary or overflow selection to an unassigned mounted drive, and save | The edit is rejected, the existing job definition stays unchanged, and the dialog instructs the operator to initialize and bind the drive before selecting it |

## Manual Verification Additions for Drive Browse Eligibility

Add the following manual checks when a release includes drive browse gating or USB discovery mount-state reconciliation changes.

| Scenario | Steps | Expected |
|---|---|---|
| Disabled drive with stale host mount does not expose browse in Drives list | Leave a USB drive host-mounted outside the ECUBE managed USB root, keep its port disabled, open `Drives`, and refresh discovery | The device label remains plain text, no browse panel opens from the list, and the row stays in `DISABLED` |
| Disabled drive with stale host mount does not expose browse in Drive Detail | Open the same disabled drive in Drive Detail | `Browse` is not shown, and the page still offers `Enable Drive` when the hardware is physically present on a known port |
| Re-enabled drive does not recover an unmanaged host mount path | Start with the same pre-existing host mount outside the managed ECUBE USB root, enable the port, and refresh discovery | The drive becomes `AVAILABLE` without a browse affordance tied to that unmanaged host mount, and the operator must use the normal ECUBE mount workflow before browsing |
| Project-bound rediscovered drive keeps ownership without trusting an unmanaged host mount | Initialize a drive to a project, leave it host-mounted outside the managed ECUBE USB root, restart or refresh discovery, then open `Drives` and Drive Detail | The drive keeps its project-bound state, but no browse entry point is restored from the unmanaged host mount and operator workflows that require a managed mounted drive remain unavailable until ECUBE mounts the drive into its managed slot |
| Re-enabled drive regains browse after mounting into its managed ECUBE slot | With the same drive enabled, use ECUBE `Mount`, return to `Drives`, and open Drive Detail | The drive shows the browse entry point from the visible device label in the list and the `Browse` button in Drive Detail because the mount path is now the managed ECUBE slot |

## Manual Verification Additions for Archived Jobs

Add the following manual checks when a release includes the archived-job workflow on the Jobs page and Job Detail page.

| Scenario | Steps | Expected |
|---|---|---|
| Jobs list hides archived jobs by default | Create or seed one `COMPLETED` job and one `ARCHIVED` job, then open `Jobs` with default filters | The completed job appears in the list, and the archived job does not appear until the archived toggle is enabled |
| Jobs list shows archived jobs on demand | On `Jobs`, enable `Show Archived Jobs` and optionally choose the `Archived` status filter | Archived jobs appear without requiring a page reload outside the normal list refresh, and the `Archived` status label is available in the filter control |
| Prepare Eject before Archive is enforced | Sign in as `manager` or `admin`, open a `COMPLETED` or `FAILED` job whose related drive is still in active use | The Archive action stays unavailable and the page instructs the operator to use `Prepare Eject` first so the media can move into chain of custody |
| Archive confirmation flow is role-gated | After `Prepare Eject` has been completed for the related drive, open the same `COMPLETED` or `FAILED` job, click `Archive`, then confirm | The confirmation dialog explains that archiving sunsets the job and allows recreation of the same work definition, and the job transitions to `ARCHIVED` |
| Archived Job Detail is read-only for lifecycle actions | Open an archived job in Job Detail | The job remains viewable, Edit is not shown, Analyze stays visible but disabled, the lifecycle toggle is hidden, and no Archive action is shown |
| Archived jobs leave drive/share related-job context and dashboard follow-up | Archive a job with incomplete custody or a recorded handoff while its destination drive is still mounted, then open `Drives`, `Drive Detail`, `Shares`, `Share Detail`, and `Dashboard` | Drives and shares show `No related job` for the archived work, and `Dashboard` does not keep the archived job in `Needs Attention` |
| Processor cannot archive jobs | Sign in as `processor`, open a completed job in Job Detail | No Archive action is shown in the UI, and direct API use should return `403` |

## Manual Verification Additions for Preparing State and Copy Tuning

Add the following manual checks when a release includes the `PREPARING` job state, copy-engine tuning controls, or updated retry semantics.

| Scenario | Steps | Expected |
|---|---|---|
| Start enters preparing before copy threads run | Sign in as `manager` or `processor`, create a job or open a pending job, then click `Start` | The job transitions to `PREPARING`, the Jobs list can show `Preparing...`, and the lifecycle action stays visible as a disabled `Pause` until the job becomes `RUNNING` |
| Retry failed files re-enters preparing | Seed or create a partial-success `COMPLETED` job with at least one failed or timed-out file, open Job Detail, and click `Retry Failed Files` | Only failed terminal files are re-queued, the job returns to `PREPARING` first, and then moves to `RUNNING` after preparation finishes |
| Restarting a failed job preserves successful copies | Open a `FAILED` job with mixed per-file outcomes, note `Files failed` and `Files timed out`, then click `Start` | The same job returns to `PREPARING` and then `RUNNING`; file rows already in `DONE` stay preserved, non-`DONE` rows are re-queued, and this is distinct from `Retry Failed Files` on partial-success `COMPLETED` jobs |
| Prepare Eject is blocked while a job is preparing | Start or retry a job and navigate to the related drive before copy threads begin | `Prepare Eject` stays blocked while the related job status is `PREPARING`, with the same active-job guidance used for other in-progress states |
| Configuration tabs switch between manager setting groups | Sign in as `manager`, open `Configuration`, and use the tab strip with click or arrow-key navigation | The page opens on `Troubleshooting`, switches between the five manager setting groups without leaving the form, and keeps the save/cancel action row available throughout |
| Admin tabs switch between admin setting groups | Sign in as `admin`, open `Admin`, and use the tab strip with click or arrow-key navigation | The page opens on `Logging Infrastructure`, switches between the six admin setting groups without leaving the form, and keeps the save/cancel action row available throughout |
| Configuration exposes the global copy tuning defaults | Sign in as `manager` or `admin`, open `Configuration`, and inspect `Copy and Job Workflow` | The page shows `Startup Analysis Small-File Max Bytes`, `Startup Analysis Large-File Min Bytes`, `Copy Chunk Size`, `Progress Flush Threshold`, `Default Copy Worker Count`, `Force per-file disk sync`, and `Enable separate hashing thread` as the persisted defaults and copy-engine controls exposed on the Configuration page |
| Configuration rejects inverted startup-analysis thresholds | Sign in as `manager` or `admin`, open `Configuration`, set `Startup Analysis Small-File Max Bytes` to a value greater than or equal to `Startup Analysis Large-File Min Bytes`, then save | The save is rejected, the existing values remain unchanged, and the validation error explains that the small-file threshold must stay below the large-file threshold |
| Configuration validates a single startup-analysis threshold edit against the saved peer value | Sign in as `manager` or `admin`, open `Configuration`, change only one of the startup-analysis threshold fields while the other field is already saved to a non-default value, then save | The save is validated against the current saved peer threshold, not the fresh-install default or a process-local override, and the validation result matches the saved pair shown on the page |
| Create dialog exposes startup-analysis auto-apply control | Sign in as `manager` or `processor`, open `Jobs`, click `Create Job`, and switch to `Workflow` | The dialog shows `Auto-apply startup analysis profile` as a per-job checkbox and keeps it disabled until a project is selected |
| Create and edit dialogs can save per-job copy tuning overrides | Open `Jobs` or `Job Detail`, switch to the `Workflow` tab, set `Thread count`, `Copy Chunk Size`, `Progress Flush Threshold`, or `Force per-file disk sync` to a non-default value, save, then reopen the same job | The save succeeds, the chosen overrides persist on the job, and Job Detail shows the effective values together with whether each setting comes from the job override or the configuration default |
| Effective progress flush threshold matches runtime normalization | Create or edit a job with `Copy Chunk Size` larger than `Progress Flush Threshold`, save it, open Job Detail, and start the job | Job Detail shows the effective progress flush threshold clamped to at least the chosen chunk size, and the runtime behavior matches that displayed effective value |
| Job Detail shows startup-analysis recommendation and distribution | Open a job with completed startup analysis in Job Detail | `Source Information` includes `Recommended workload profile` and file-size distribution percentages for small, medium, and large files |
| Job Detail filters file rows by status | Open Job Detail, expand `Files`, select a file status filter such as `Error` or `Done`, then switch between filters | The file list refreshes to only rows with the selected file status, pagination restarts at the first page for the new filter, and clearing the filter returns to the full file list |
| Apply recommended profile updates per-job tuning | Open a non-active job with a startup-analysis recommendation in Job Detail, click `Apply Recommended Profile`, then reopen `Edit` > `Workflow` | The action succeeds, per-job copy tuning fields match the recommended profile preset, and the profile can be applied without changing source or destination definition |
| Auto-apply recommendation remains job-scoped and does not override explicit per-job tuning | Create a job with explicit per-job copy tuning overrides and also enable `Auto-apply startup analysis profile` in the same create dialog, run startup analysis, then inspect Job Detail | The recommendation is still shown, but existing per-job override values remain unchanged until an operator explicitly selects `Apply Recommended Profile` |
| Auto-apply recommendation runs when the job still uses the configured defaults | Create a job with the Workflow tab left at the configured defaults, enable `Auto-apply startup analysis profile`, run startup analysis, then inspect Job Detail | ECUBE applies the recommended workload profile after startup analysis completes and updates the stored per-job tuning values |
| Auto-apply recommendation uses the saved startup-analysis threshold buckets | Save non-default startup-analysis threshold values in `Configuration`, create a job that enables `Auto-apply startup analysis profile`, run startup analysis on files that cross the saved thresholds, then inspect Job Detail | The recommended profile and any auto-applied copy tuning match the saved threshold buckets from `Configuration`, even when the runtime process was started with different threshold environment values |

## Manual Verification Additions for Started-Job Edit Restrictions

Add the following manual checks when a release includes the restricted started-job edit workflow on Job Detail.

| Scenario | Steps | Expected |
|---|---|---|
| Pending job still supports full edit flow | Open a `PENDING` job in Job Detail and click `Edit` | The dialog opens on the `Details` tab, shows the same pre-start source and destination fields as create, and also exposes a `Workflow` tab for thread count, copy tuning, and reserved overflow selections |
| Create dialog seeds copy tuning fields from the live configuration defaults | Open `Configuration`, switch to `Copy and Job Workflow`, note the current values, then open the create dialog and switch to `Workflow` | `Thread count`, `Copy Chunk Size`, `Progress Flush Threshold`, and `Force per-file disk sync` are pre-selected to the values currently shown on the `Configuration` page `Copy and Job Workflow` tab (matching settings such as `COPY_DEFAULT_THREAD_COUNT`, `COPY_CHUNK_SIZE_BYTES`, `COPY_PROGRESS_FLUSH_BYTES`, and `COPY_FILE_FSYNC_ENABLED`) |
| Create dialog tracks updated configuration defaults | Change one or more copy-tuning values on the `Configuration` page `Copy and Job Workflow` tab (or update the matching `.env` value and restart), then reopen the create dialog and switch to `Workflow` | The pre-selected values on the create dialog match the new configuration values without manual refresh of the Jobs page; jobs that were already created keep their original snapshotted values and do not pick up the new defaults retroactively |
| Create dialog can override the configured copy-tuning defaults | Open the create dialog, switch to `Workflow`, change `Thread count`, `Copy Chunk Size`, `Progress Flush Threshold`, or `Force per-file disk sync` to a non-default value, save the job, and open Job Detail | The job is created successfully and Job Detail shows the explicit per-job override with source marked as the job |
| Saving the create dialog snapshots the configuration defaults onto the job | Note the current values on the `Configuration` page `Copy and Job Workflow` tab, open the create dialog, switch to `Workflow` without changing anything, save the job, then open Job Detail | All four copy-tuning fields on Job Detail show the configuration values that were live at create time, and the source for those values is reported as the job |
| Existing jobs do not retroactively follow new configuration defaults | After creating the job in the previous scenario, change at least one copy-tuning value on the `Configuration` page `Copy and Job Workflow` tab (or update the matching `.env` value and restart), then reopen Job Detail for that job | The previously-created job still shows the snapshotted values from create time, the new global default applies only to subsequently created jobs, and re-saving the existing job through `Edit` re-snapshots whatever values are currently shown on its `Workflow` tab |
| Copy-tuning defaults endpoint is restricted | Sign in as `auditor` and either call `GET /jobs/copy-tuning-defaults` directly or open the Job Editor through the UI | The API call returns `403 Forbidden`, no copy-tuning values are exposed, and the auditor session has no Job Editor entry point that surfaces the values |
| Started job opens restricted edit mode | Open a `RUNNING`, `PAUSED`, or `FAILED` job in Job Detail and click `Edit` | The dialog opens on `Workflow`, only copy tuning overrides and reserved overflow-drive selection remain editable, and the tab explains that project, source, primary destination, notes, and callback details stay fixed after the job starts |
| Started job can change copy tuning overrides only | Open a started job, change one or more copy tuning overrides, save, and refresh Job Detail | The save succeeds, the updated effective values are shown on the job, and no immutable job-definition fields change |
| Started-job tuning changes apply at safe runtime boundaries | Open a `RUNNING` job, change `Thread count`, `Copy Chunk Size`, `Progress Flush Threshold`, or `Force per-file disk sync`, save, and observe active copy behavior and progress continuity | The save succeeds immediately, currently in-flight file work is allowed to finish, and subsequent dispatched file work uses the updated tuning values without forcing a pause, cancellation, or job restart |
| Target-full continuation stops new dispatch before the next batch | Run a job with at least one reserved overflow drive, force a `target_full` failure, and keep Job Detail open while the active worker finishes | ECUBE finishes the in-flight file work, does not dispatch a new batch to the full destination, and then continues to the next eligible assigned drive or transitions to `FAILED` with the safe destination-capacity reason |
| Started job runtime tuning edit does not require an inferred source mount | Open a started job whose source path is no longer under a currently mounted project share, click `Edit`, change a copy tuning override, save, and refresh Job Detail | The save succeeds without reopening source selection, the runtime tuning change persists, and the restricted edit flow continues to treat source and mount identity as immutable job-definition fields |
| Started job can add or remove reserved overflow drives | Open a started job with at least one eligible additional drive, change the overflow-drive selection, save, and refresh Job Detail | The save succeeds, the reserved overflow assignment list matches the new selection, and removed reserved drives are no longer shown on the job |
| Started job cannot redefine immutable fields | Attempt to change the project, source path, or primary destination for a started job through the UI or direct API call | The UI does not expose those edits in started-job mode, and any direct API attempt is rejected with a conflict response rather than mutating the job definition |
| Job editor tabs remain keyboard operable | Open Create Job or Edit Job, use `Tab` to reach the tab strip, then use `ArrowLeft`, `ArrowRight`, `Home`, and `End` on the tab buttons | The active tab changes without leaving the dialog, the footer remains pinned, and the fields shown in the panel match the selected tab on desktop and smaller screens |

## Manual Verification Additions for System Thread Timeline

Add the following manual checks when a release includes the System Health job-grouped copy-thread timeline.

| Scenario | Steps | Expected |
|---|---|---|
| Timeline lanes follow configured worker count per job | Start a job with `Thread count` set to a value greater than 1, open `System` > `Health`, and inspect the timeline for that job | The timeline groups rows by job ID and project, and lane count matches the configured worker count even if only some lanes are actively copying at that moment |
| Timeline states distinguish active and waiting samples | While a job transitions through `PREPARING` into `RUNNING`, keep the `Health` tab open and observe segment colors for the job lanes | Preparing samples render as waiting, active copy samples render as active, and lanes without active work render as inactive |
| Timeline refreshes without manual page reload | Leave the `Health` tab open during active copy activity and watch for updates for at least one polling interval | New timeline samples appear automatically in place on the same screen and the scale advances toward `Now` without requiring manual browser refresh |


---

## 1. Machine Setup

### Hardware Requirements

| Component | Minimum |
|-----------|---------|
| OS | Ubuntu 22.04 LTS (or Debian 12) |
| CPU | Quad-core 2.0 GHz x86-64 |
| RAM | 8 GB |
| Disk | 256 GB SSD |
| USB | USB 3.x hub with 4+ ports |
| Network | 1 Gbps Ethernet |

Install a fresh Ubuntu 22.04 LTS on the machine and make sure you have `sudo` access.

For releases that include PAM password-policy management or expired-password recovery, complete the password-policy package steps in section 2 before executing the authentication and admin-password test cases below.

If a prior QA step disabled or manually edited the host password-quality PAM stack, restore the distro-managed baseline before continuing with setup, expired-password recovery, or admin password reset coverage:

```bash
sudo pam-auth-update
```

---

## 2. Install System Packages

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y \
  python3.11 \
  python3.11-venv \
  python3.11-dev \
  python3-pip \
  postgresql \
  postgresql-contrib \
  passwd \
  libpam-pwquality \
  nfs-common \
  cifs-utils \
  smbclient \
  usbutils \
  udev \
  curl \
  git \
  jq
```

`git` is required in [section 4](#4-install-ecube): pip uses it to fetch the shared `ecube-copy-engine` library from GitHub.

---

## 3. Install and Configure PostgreSQL

```bash
# Start PostgreSQL
sudo systemctl enable postgresql
sudo systemctl start postgresql

# Create the ecube database and user
sudo -u postgres psql -c "CREATE USER ecube WITH PASSWORD 'ecube123';"
sudo -u postgres psql -c "CREATE DATABASE ecube OWNER ecube;"

# Verify connectivity
psql -U ecube -d ecube -h localhost -c "SELECT 1;"
```

> If the `psql` connection fails with a peer authentication error, edit
> `/etc/postgresql/*/main/pg_hba.conf` and change the `local` line for user
> `ecube` to `md5`, then restart PostgreSQL:
> ```bash
> sudo systemctl restart postgresql
> ```

---

## 4. Install ECUBE

```bash
# Create service account
sudo useradd --system --create-home --shell /bin/bash ecube
sudo mkdir -p /opt/ecube
sudo chown -R ecube:ecube /opt/ecube

# Download the latest release package
cd /tmp
export GITHUB_OWNER="t3knoid"
export GITHUB_REPO="ecube"

LATEST_TAG=$(curl -fsSL \
  -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/${GITHUB_OWNER}/${GITHUB_REPO}/releases/latest" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['tag_name'])")

echo "Installing ECUBE ${LATEST_TAG}"

curl -fsSL -O \
  "https://github.com/${GITHUB_OWNER}/${GITHUB_REPO}/releases/download/${LATEST_TAG}/ecube-package-${LATEST_TAG}.tar.gz"

curl -fsSL -O \
  "https://github.com/${GITHUB_OWNER}/${GITHUB_REPO}/releases/download/${LATEST_TAG}/ecube-package-${LATEST_TAG}.sha256"

# Verify checksum and extract
sha256sum -c "ecube-package-${LATEST_TAG}.sha256"

# Ensure /opt/ecube exists and is owned by the ecube user
sudo mkdir -p /opt/ecube
sudo chown -R ecube:ecube /opt/ecube

# Extract package as ecube user to avoid root-owned files
sudo -u ecube tar -xzf "ecube-package-${LATEST_TAG}.tar.gz" -C /opt/ecube/

# Set up Python virtual environment and install
# (pip also clones the ecube-copy-engine library from github.com at the tag
# pinned in pyproject.toml, so git and outbound HTTPS to GitHub are required)
sudo -u ecube python3.11 -m venv /opt/ecube/venv
sudo -u ecube /opt/ecube/venv/bin/pip install --upgrade pip setuptools wheel
sudo -u ecube /opt/ecube/venv/bin/pip install -e "/opt/ecube/[dev]"
```

---

## 5. Create QA Test Users and Groups

ECUBE authenticates users via PAM on the host OS. Create OS users and groups
that map to ECUBE roles so QA can log in via the `POST /auth/token` endpoint.

```bash
# Create groups that will map to ECUBE roles
sudo groupadd qa-admins
sudo groupadd qa-managers
sudo groupadd qa-processors
sudo groupadd qa-auditors

# Create QA user accounts with passwords
for ROLE in admin manager processor auditor; do
  sudo useradd -m "qa-${ROLE}" -G "qa-${ROLE}s"
  echo "qa-${ROLE}:QaPass-${ROLE}!" | sudo chpasswd
done
```

> **PAM access:** The ECUBE service account must be able to call PAM
> for authentication. On Ubuntu/Debian this typically requires membership
> in the `shadow` group:
> ```bash
> sudo usermod -aG shadow ecube
> ```

Verify the users and groups were created:

```bash
for ROLE in admin manager processor auditor; do
  echo "qa-${ROLE}: $(id qa-${ROLE})"
done
```

---

## 6. Configure the Environment (Optional)

The `.env` file is **optional**. All settings have built-in defaults (see `.env.example` in the
release package for the full list with descriptions). You only need to create a `.env` file if
you want to override one or more defaults.

The most common reason to create one is if your PostgreSQL credentials differ from the defaults
(`ecube:ecube@localhost/ecube`).

```bash
# Copy the example file as a starting point
sudo -u ecube cp /opt/ecube/.env.example /opt/ecube/.env

# Edit only the settings you need to change
sudo -u ecube nano /opt/ecube/.env
```

For example, if your database password is `ecube123` instead of the default `ecube`:

```bash
# Only override what differs from defaults
sudo -u ecube tee /opt/ecube/.env > /dev/null << 'EOF'
DATABASE_URL=postgresql://ecube:ecube123@localhost:5432/ecube

# Map the QA groups created in step 5 to ECUBE roles
LOCAL_GROUP_ROLE_MAP={"qa-admins": ["admin"], "qa-managers": ["manager"], "qa-processors": ["processor"], "qa-auditors": ["auditor"]}

# Token lifetime (default: 60 minutes; increase for long QA sessions)
TOKEN_EXPIRE_MINUTES=480
EOF
```

> **Note:** Inside a heredoc, do not wrap the JSON value in extra quotes.
> The `KEY=value` format passes the raw value directly to the application.

> **Tip:** See `.env.example` for every available setting and its default value.

---

## 7. Generate TLS Certificates

For QA testing, self-signed certificates are fine:

```bash
sudo mkdir -p /opt/ecube/certs
sudo chown -R ecube:ecube /opt/ecube/certs

sudo -u ecube openssl genrsa -out /opt/ecube/certs/key.pem 2048
sudo -u ecube openssl req -new -x509 -key /opt/ecube/certs/key.pem \
  -out /opt/ecube/certs/cert.pem -days 365 \
  -subj "/C=US/ST=QA/L=Lab/O=ECUBE-QA/CN=ecube-qa.local"

sudo chmod 600 /opt/ecube/certs/key.pem
sudo chmod 644 /opt/ecube/certs/cert.pem
```

---

## 8. Initialize the Database

There are two ways to create the application database and run migrations.
Choose **one**:

### Option A — CLI (Alembic directly)

Run migrations from the command line. This requires that the database, user,
and `.env` `DATABASE_URL` have already been configured manually (see step 6).

```bash
cd /opt/ecube
sudo -u ecube /opt/ecube/venv/bin/alembic upgrade head
```

Proceed to **step 9** to start the service.

### Option B — API-based provisioning

Use the `/setup/database/provision` endpoint to create the database user,
database, and run migrations in one step. This path requires the service to
be running first, so **skip ahead to step 9**, start the service, then return
here.

Once the service is listening, follow the curl examples in
[section 11.10 — Database Provisioning API](#1110-database-provisioning-api)
to test connectivity and provision the database. The endpoint is
unauthenticated during initial setup (before any admin user exists), so no
token is needed for the first provision.

> **Note:** After provisioning writes `DATABASE_URL` to `.env`, it
> reconfigures the running engine in-place — no service restart is required.

---

## 9. Start the Service

### Option A — Run directly (foreground, good for initial testing)

```bash
cd /opt/ecube
sudo -u ecube /opt/ecube/venv/bin/uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8443 \
  --ssl-keyfile /opt/ecube/certs/key.pem \
  --ssl-certfile /opt/ecube/certs/cert.pem
```

Leave this terminal open. Open a second terminal for testing.

### Option B — Install as systemd service (background, persistent)

```bash
sudo tee /etc/systemd/system/ecube.service > /dev/null << 'EOF'
[Unit]
Description=ECUBE Controlled Export Service
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=simple
User=ecube
Group=ecube
WorkingDirectory=/opt/ecube
EnvironmentFile=-/opt/ecube/.env

ExecStart=/opt/ecube/venv/bin/uvicorn \
  --host 0.0.0.0 \
  --port 8443 \
  --ssl-keyfile=/opt/ecube/certs/key.pem \
  --ssl-certfile=/opt/ecube/certs/cert.pem \
  app.main:app

Restart=on-failure
RestartSec=10
PrivateTmp=no
# Required for setup endpoints that invoke tightly scoped sudoers commands.
NoNewPrivileges=false

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable ecube
sudo systemctl start ecube
sudo systemctl status ecube
```

### Verify the service is running

```bash
curl -k https://localhost:8443/health
# Expected: {"status": "ok"}
```

---

## 10. Authenticate and Obtain Tokens

All endpoints except the public routes (`/health`, `/health/live`, `/health/ready`, `/auth/token`, `/setup/status`, `/setup/initialize`, `/introspection/version`, `/setup/database/system-info`) require a JWT bearer token. During initial setup, `/setup/database/test-connection`, `/setup/database/provision`, and `/setup/database/provision-status` are also accessible without a token; after setup, they require an `admin` token.
Log in via `POST /auth/token` using the OS accounts created in step 5.

### Log in as admin

```bash
TOKEN=$(curl -sk -X POST https://localhost:8443/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "qa-admin", "password": "QaPass-admin!"}' \
  | jq -r '.access_token')

echo "Admin token: $TOKEN"
```

### Tokens for other roles

```bash
for ROLE in admin manager processor auditor; do
  TOK=$(curl -sk -X POST https://localhost:8443/auth/token \
    -H "Content-Type: application/json" \
    -d "{\"username\": \"qa-${ROLE}\", \"password\": \"QaPass-${ROLE}!\"}" \
    | jq -r '.access_token')
  echo "${ROLE^^}_TOKEN=${TOK}"
done
```

Save the admin token for the examples below:

```bash
export TOKEN="<paste admin token here>"
```

> **Fallback — manual token generation:** If PAM authentication is not
> available (e.g. running tests on a machine where the QA users haven't
> been created), you can still generate tokens directly with the signing
> key:
>
> ```bash
> TOKEN=$(/opt/ecube/venv/bin/python3 -c "
> import jwt, time
> token = jwt.encode({
>     'sub': 'qa-admin-001',
>     'username': 'qa-admin',
>     'groups': ['qa-admins'],
>     'roles': ['admin'],
>     'exp': int(time.time()) + 86400
> }, 'change-me-in-production-please-rotate-32b', algorithm='HS256')
> print(token)
> ")
> ```

---

## 11. API Test Scenarios

> **Note:** Because the service runs with TLS, all `curl` commands use `-k` (skip certificate verification for self-signed certs) and port `8443`.

Open the interactive **Swagger UI** at: `https://localhost:8443/docs`

### 11.1 Health & Introspection

```bash
# Health (no auth)
curl -sk https://localhost:8443/health | jq

# Liveness (no auth)
curl -sk https://localhost:8443/health/live | jq

# Readiness (no auth)
curl -sk https://localhost:8443/health/ready | jq

# Public version metadata (no auth)
curl -sk https://localhost:8443/introspection/version | jq

# System health (CPU, memory, DB status)
curl -sk https://localhost:8443/introspection/system-health \
  -H "Authorization: Bearer $TOKEN" | jq

# USB topology — should show real hubs/ports on the QA test host
curl -sk https://localhost:8443/introspection/usb/topology \
  -H "Authorization: Bearer $TOKEN" | jq

# Block devices
curl -sk https://localhost:8443/introspection/block-devices \
  -H "Authorization: Bearer $TOKEN" | jq

# Active mounts
curl -sk https://localhost:8443/introspection/mounts \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.2 Share Management

```bash
# Add an NFS share
SHARE_JSON=$(curl -sk -X POST https://localhost:8443/shares \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "NFS",
    "remote_path": "10.0.0.5:/evidence"
  }')

# Capture the local mount point returned by ECUBE
SHARE_MOUNT_POINT=$(echo "$SHARE_JSON" | jq -r '.local_mount_point')
echo "Mount point: $SHARE_MOUNT_POINT"
echo "$SHARE_JSON" | jq

# List all shares
curl -sk https://localhost:8443/shares \
  -H "Authorization: Bearer $TOKEN" | jq

# Validate a specific share (replace {share_id})
curl -sk -X POST https://localhost:8443/shares/{share_id}/validate \
  -H "Authorization: Bearer $TOKEN" | jq

# Validate all shares
curl -sk -X POST https://localhost:8443/shares/validate \
  -H "Authorization: Bearer $TOKEN" | jq

# Remove a share (replace {share_id})
curl -sk -X DELETE https://localhost:8443/shares/{share_id} \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.3 Drive Management

Plug a USB drive into the machine and wait ~30 seconds for automatic discovery.

```bash
# List drives — should include the plugged-in drive
curl -sk https://localhost:8443/drives \
  -H "Authorization: Bearer $TOKEN" | jq

# Check the filesystem_type field — unformatted drives need formatting first
curl -sk https://localhost:8443/drives \
  -H "Authorization: Bearer $TOKEN" | jq '.[].filesystem_type'

# Format a drive (replace {drive_id}) — required before initialization if unformatted
curl -sk -X POST https://localhost:8443/drives/{drive_id}/format \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"filesystem_type": "ext4"}' | jq

# Initialize a drive for a project (replace {drive_id})
curl -sk -X POST https://localhost:8443/drives/{drive_id}/initialize \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_id": "PROJ-QA-001"}' | jq

# Mount the initialized drive so it can be used as a managed export destination
curl -sk -X POST https://localhost:8443/drives/{drive_id}/mount \
  -H "Authorization: Bearer $TOKEN" | jq

# Prepare drive for safe physical removal
curl -sk -X POST https://localhost:8443/drives/{drive_id}/prepare-eject \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.3a Port Management

USB ports default to disabled. For drives on disabled ports, the backend/API state
remains `DISCONNECTED` until the port is enabled and a discovery refresh runs.

```bash
# List all USB ports with enablement state (admin or manager)
curl -sk https://localhost:8443/admin/ports \
  -H "Authorization: Bearer $TOKEN" | jq

# Enable a port (replace {port_id})
curl -sk -X PATCH https://localhost:8443/admin/ports/{port_id} \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"enabled": true}' | jq

# Disable a port
curl -sk -X PATCH https://localhost:8443/admin/ports/{port_id} \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}' | jq

# After enabling, run a discovery refresh so drives become AVAILABLE
curl -sk -X POST https://localhost:8443/drives/refresh \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.3b Startup Mount Reconciliation

Use this scenario to verify restart-time recovery of managed mounts and startup audit logging.

1. Create and mount a network share through ECUBE so it has a persisted `MOUNTED` row.
2. Initialize and mount a USB drive through ECUBE so it has a managed mount assignment under `/mnt/ecube/<drive_id>`.
3. Create one stale ECUBE-managed mount artifact that should not survive restart, such as an orphan `/mnt/ecube-network/*` mount point with no matching DB row.
4. Restart the ECUBE service.
5. Verify the expected USB drive is again mounted at its managed ECUBE slot, verify the stale managed network mount is gone, and verify `GET /audit` shows `MOUNT_RECONCILED` and/or `DRIVE_MOUNT_RECONCILED` entries with sanitized details rather than raw host paths.

### 11.3c Hub & Port Identification Enrichment

USB hubs and ports are enriched with hardware metadata (`vendor_id`,
`product_id`, `speed`) during discovery. Admins and managers can also assign
human-readable labels (`location_hint` on hubs, `friendly_label` on ports).

```bash
# List all USB hubs with hardware metadata (admin or manager)
curl -sk https://localhost:8443/admin/hubs \
  -H "Authorization: Bearer $TOKEN" | jq

# Set a location hint on a hub (replace {hub_id})
curl -sk -X PATCH https://localhost:8443/admin/hubs/{hub_id} \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"location_hint": "back-left rack"}' | jq

# Set a friendly label on a port (replace {port_id})
curl -sk -X PATCH https://localhost:8443/admin/ports/{port_id}/label \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"friendly_label": "Bay 3 - Top Left"}' | jq

# Verify enriched fields appear in port listing
curl -sk https://localhost:8443/admin/ports \
  -H "Authorization: Bearer $TOKEN" | jq '.[0] | {vendor_id, product_id, speed, friendly_label}'

# Verify labels survive a discovery refresh
curl -sk -X POST https://localhost:8443/drives/refresh \
  -H "Authorization: Bearer $TOKEN" | jq
curl -sk https://localhost:8443/admin/hubs \
  -H "Authorization: Bearer $TOKEN" | jq '.[0].location_hint'
```

**Key Testing Points:**
- `vendor_id`, `product_id` are populated from sysfs during discovery
- `speed` on ports shows the negotiated link speed in Mbps
- Admin-assigned labels (`location_hint`, `friendly_label`) survive discovery resync
- Processor and auditor roles receive `403` for hub/port management endpoints
- Non-existent hub/port IDs return `404`
- Audit logs record `HUB_LABEL_UPDATED` and `PORT_LABEL_UPDATED` events

### 11.4 Job Management

```bash
# Create a copy job targeting the mounted USB drive (replace {drive_id})
# target_mount_path is optional; when omitted, ECUBE derives it from the drive's managed mount point
# If the assigned drive is not mounted, expect 409 CONFLICT
curl -sk -X POST https://localhost:8443/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "PROJ-QA-001",
    "evidence_number": "EV-001",
    "source_path": "'"$MOUNT_POINT""'/case-001",
    "drive_id": "{drive_id}",
    "thread_count": 4
  }' | jq

# Start the job (replace {job_id})
curl -sk -X POST https://localhost:8443/jobs/{job_id}/start \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}' | jq

# Poll job status
curl -sk https://localhost:8443/jobs/{job_id} \
  -H "Authorization: Bearer $TOKEN" | jq

# List file-level status rows (operator-safe)
curl -sk https://localhost:8443/jobs/{job_id}/files \
  -H "Authorization: Bearer $TOKEN" | jq

# Verify checksums after completion
curl -sk -X POST https://localhost:8443/jobs/{job_id}/verify \
  -H "Authorization: Bearer $TOKEN" | jq

# Download manifest
curl -sk https://localhost:8443/jobs/{job_id}/manifest/download \
  -H "Authorization: Bearer $TOKEN" | jq

# Clear persisted startup-analysis cache after explicit confirmation
curl -sk -X POST https://localhost:8443/jobs/{job_id}/startup-analysis/clear \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"confirm": true}' | jq

# Create a job with an HTTPS callback sink
curl -sk -X POST https://localhost:8443/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "PROJ-QA-CB-001",
    "evidence_number": "EV-CB-001",
    "source_path": "'"$MOUNT_POINT""'/case-001",
    "drive_id": "{drive_id}",
    "thread_count": 4,
    "callback_url": "https://example.com/webhook"
  }' | jq
```

#### 11.4a Startup Analysis Progress Checks

Use a large enough source tree that ECUBE needs noticeable startup analysis time before copy totals are available.

- Start a job and confirm the first `RUNNING` response can still report `total_bytes: 0`, `copied_bytes: 0`, and `file_count: 0`.
- While the job is in that startup phase, verify the Jobs list shows `Preparing...` instead of a misleading percentage.
- Open Job Detail and verify it shows `Preparing copy...` together with the explanation that ECUBE is scanning source files and calculating totals.
- In the same pending or preparing state, verify `Source Information` shows `Discovered files` and `Estimated total bytes` as `N/A` until trusted totals are available.
- If the dashboard preparing-state change is present in the build under test, verify the Active Jobs panel also shows `Preparing...` for the same job.
- Continue polling until totals become non-zero, then verify the UI switches from the preparing label to percentage-based progress.
- After totals become available, verify `Source Information` updates `Discovered files` and `Estimated total bytes` to the trusted values.
- If the job is paused or fails after startup analysis completed, verify `GET /jobs/{job_id}` can report `startup_analysis_cached: true` before the next restart.
- Restart the same job without changing the source tree and verify ECUBE resumes without forcing a fresh long preparing phase.
- Add or remove a source file, restart the job, and verify ECUBE refreshes the startup-analysis snapshot before continuing copy work.

#### 11.4b Jobs Page UI Workflow Checks

For the current Jobs page UI, verify the grouped `Create Job` dialog behaves as follows:

- When the dialog opens, only the `Project` field is active.
- When the dialog opens, keyboard focus moves to the `Project` field, `Tab` stays trapped inside the modal, and closing a pristine dialog with `Escape` returns focus to the `Create Job` button.
- If the operator has entered values, `Escape`, `Cancel`, and click-away open a discard-confirmation dialog. Canceling that confirmation preserves the draft, and confirming discard closes the dialog and returns focus to the `Create Job` button.
- Required fields use the shared inline required-marker icon, and the footer includes a `Required field` legend using the same marker.
- After selecting a project, the `Source` and `Destination` sections unlock and show only mounted project-matching sources and eligible mounted USB drives.
- If no matching project, mount, or drive exists, the dialog shows the corresponding helper message instead of an empty or generic failure state.
- After selecting a project, the visible `Source path` field is read-only and can be changed only through the trusted `Browse folders` workflow.
- After selecting a mounted source, `Browse folders` opens an inline folder browser for that mount only, shows directories without mixing in files, updates the existing `Source path` field as the operator traverses folders, and shows a `..` row whenever the operator can move to the parent folder.
- When the dialog body overflows, the header and footer remain pinned while only the body content scrolls.
- If `Run job immediately` is checked, the created job transitions directly into the start flow after successful creation.
- If the selected drive or mount becomes unavailable, the operator sees a specific conflict or availability message instead of a generic validation error.
- The visible `Job ID` value navigates to Job Detail, and desktop row actions expose one stateful lifecycle toggle that shows `Start` for startable or resumable jobs, `Pause` for pausable jobs, and a disabled `Pause` while a pause request is still draining in-flight work.
- A newly started job can show `Preparing...` in the Jobs list before a numeric percentage is available.
- Opening Job Detail during that startup phase shows `Preparing copy...` together with explanatory text that ECUBE is still scanning the source files and calculating totals.
- If a manual analyze run finishes while the Jobs page stays open, verify the page shows a completion banner identifying the job and final startup-analysis state.
- Pressing the lifecycle toggle while it shows `Pause` on a running job opens a `Pause in progress` dialog while the system waits for in-flight copy threads to finish.
- With multiple copy workers active and queued work remaining, trigger `Pause` just after one file finishes. ECUBE does not dispatch an additional queued file after the pause request, and the remaining pause delay comes only from the files that were already in flight.
- During `PAUSING`, the lifecycle toggle remains visible as a disabled `Pause` button and returns to `Start` once the job reaches `PAUSED`.
- If the service restarts while the job is still in `PAUSING`, the next startup reconciliation restores unfinished work to `PAUSED` and returns any stale `COPYING` or `RETRYING` file rows to `PENDING`. If the copy run had already reached a terminal result before restart, the job stays terminal instead of reopening as paused work.
- While a running job still has at least one in-flight file, trigger `Pause`, then resume the same job immediately from another session or browser tab before the older worker finishes unwinding. The resumed run remains authoritative, the job returns to or stays in `RUNNING`, and in-flight file rows are not reset back to `PENDING` by the older worker.
- After a pause and resume cycle, the final duration and copy-rate summary remain additive across the full run rather than resetting to only the most recent segment.
- For a failed or paused job with cached startup analysis, `admin` and `manager` see `Clear startup analysis cache`, processor-only users do not, and the confirmation dialog explains that the next restart will rescan the source.
- After confirming cleanup, the success message appears, the cleanup action disappears, and later restart behavior performs a fresh startup analysis.
- For a `COMPLETED` job with partial-success results, `admin`, `manager`, and `processor` see `Retry Failed Files` only when `files_failed` or `files_timed_out` is non-zero; `auditor` does not.
- For that same partial-success `COMPLETED` job, the completion summary panel switches to the red failure styling instead of the normal success styling so the operator can visually distinguish the failed-copy result state.
- Clicking `Retry Failed Files` moves the job back to `RUNNING`, preserves `DONE` file rows, and re-queues only the failed or timed-out file rows.
- Verify `Verify` and `Download Manifest` remain unavailable on that partial-success completion until the retried files finish cleanly and no failed or timed-out files remain.

#### 11.4c Manual Startup Analysis Checks

Use a pending job with a mounted source and eligible destination drive.

- Run `Analyze` from Job Detail and verify the job remains `PENDING` while startup-analysis state changes to `ANALYZING`.
- Verify Job Detail shows `Startup analysis started.` and later replaces it with `Startup analysis completed.` when the persisted summary is ready.
- Confirm `Job Information` shows `Job details`, `Source Information`, and `Destination Information` panels, with `Job details` first and populated from the job-creation values.
- Confirm `Source Information` includes the final lifecycle state plus discovered file count and estimated total bytes, and that failed runs show only a sanitized failure reason.
- Confirm `Destination Information` shows the selected drive serial number, vendor ID, and product ID when hardware discovery provides them, and that overflow assignments surface the same fields when present while still showing `None` when no overflow assignments are present.
- With a job whose `startup_analysis_total_bytes` is larger than the assigned drive's last known available space, verify `Start` returns an operator-safe shortfall message instead of entering `RUNNING`, and the message tells the operator to choose another drive or use the follow-on overflow workflow.
- With a running job that hits a `target_full` copy failure and no other assigned drive, verify the job transitions to `FAILED`, shows only a sanitized destination-capacity reason, and records the failed file plus the job-level decision.
- With a running job that hits a `target_full` copy failure and already has another assigned overflow drive, verify ECUBE resumes automatically only when the next assigned drive stays project-compatible and passes the backend free-space probe; otherwise the job must stay `FAILED` until the operator chooses `Continue on Another Drive`.
- While the job is `ANALYZING`, verify `Analyze`, `Edit`, `Start`, `Complete`, `Delete`, and `Clear startup analysis cache` are unavailable in the UI according to role and state.
- During the same window, verify direct API attempts to edit, start, retry failed files, complete, delete, re-analyze, or clear startup-analysis cache return `409 Conflict` when otherwise applicable.
- After analysis reaches `READY` or `STALE`, verify the blocked actions become available again according to the normal role and job-state rules.
- Start and complete the job after a successful analyze run, then verify the startup-analysis summary remains visible in Job Detail even though the reusable startup-analysis entry snapshot has been cleared.

- On the Drives page, verify the `Drive ID` value navigates to Drive Detail, verify the related `Job ID` still navigates to Job Detail when present, verify mounted rows use the visible `Device` identifier to open browsing, verify the browse panel title uses that same visible device identifier, verify the browser starts at the USB root, and verify the breadcrumb does not expose the mounted host path.
- On the Shares page, verify the share ID value navigates to Share Detail, verify mounted rows use the `Project` value to open browsing directly for `admin`, `manager`, and `processor`, verify the browse panel title uses `Browse share <project> contents`, verify the mounted-share browser starts at `/`, verify the breadcrumb does not expose the share name or begin with `//`, verify the related `Job ID` navigates to Job Detail when present, and verify the list does not show a separate `Browse` action. For `auditor`, verify the same mounted row renders the project as read-only text and does not open browse.

#### 11.4d Responsive Mobile Workflow Checks

At a narrow viewport (for example `<= 768px` wide), verify the responsive operator workflows behave as follows:

- The shell sidebar is hidden by default, opens from the header navigation toggle, and closes again when the operator taps the backdrop or chooses a navigation link.
- Drives, Shares, and Jobs hide lower-priority columns on smaller screens and keep the most important identifiers visible. Where list actions remain necessary, Shares and Jobs move them into an overflow menu instead of forcing horizontal page expansion.
- On mobile Drives rows, the visible `Drive ID` remains the path into Drive Detail, and mounted rows still use the visible `Device` identifier rather than any overflow action to open browse.
- On mobile Shares rows, the visible share ID remains the path into Share Detail, while the visible `Project` value opens browse directly for mounted shares without requiring any overflow action.
- On mobile Dashboard, the summary cards stack vertically, `Needs Attention` and `Active Jobs` keep `Job ID` as the visible navigation column, both tables hide the `Project` column to avoid horizontal overflow, compact status icons still expose accessible labels or tooltips, Active Jobs shows the progress percentage without the wider-screen live-transfer block, and `Next Step` guidance remains visible.
- Mobile Jobs, Drives, and Shares rows render compact status indicators that still expose accessible labels or tooltips for the underlying state.
- Job Detail keeps the highest-priority lifecycle actions visible on mobile and moves the remaining actions into an overflow menu without changing role-based availability.
- In the Job Detail Files panel, selecting a file path opens the hash viewer popup, the compare workflow is available inside the same popup, and mobile pagination uses a shorter page-number window than desktop.
- On the System page, the USB Topology and Mounts tabs reduce visible columns on mobile and expose the remaining details through per-row overflow menus for `admin`, `manager`, and `processor`. Verify `auditor` sees only the `Health` tab and never sees the topology or mounts tabs on mobile or desktop.
- On the System page, verify authenticated roles see only the supported tabs, and verify the `Logs` tab is visible to `admin` and `manager` users only.
- On the System page, verify the shared tab strip supports click and arrow-key navigation between `Health`, `USB Topology`, `Block Devices`, `Mounts`, and `Logs`, and verify the `Reconcile managed mounts` action is available from inside the `Mounts` tab for `admin` and `manager` only.
- Attach a non-storage USB device such as a keyboard, allow USB discovery to complete, and verify it does not appear in the Drives screen or in the `observed_drives` entries recorded by the latest `USB_DISCOVERY_SYNC` audit log.
- On the System page `Health` tab, verify `admin` users see any backend-provided runtime repair action buttons inside the `Runtime Warnings` panel, while `manager`, `processor`, and `auditor` do not see those action buttons even if the warning itself is visible.
- Verify the API contract matches the UI gating: `GET /introspection/system-health` returns warning `actions` metadata for `admin` callers only, and the same warning is returned with an empty or omitted `actions` array for `manager`, `processor`, and `auditor` callers.
- For a warning that exposes a runtime repair action, verify clicking the action opens a confirmation dialog, confirming the dialog calls the repair endpoint, and the page refreshes the health payload afterward instead of mutating state through the main `Refresh` button.
- For a host where the warning is active but the backend cannot provide a runtime-repair adapter, verify the `Runtime Warnings` panel still loads, the warning remains visible, and no repair-action button is rendered for that warning.
- For a warning whose repair action returns successfully but does not clear the degraded condition, verify the warning remains visible after refresh and the UI shows the explicit conflict message instead of a false success state.
- For a runtime repair action whose audit write fails, verify the API returns the audit-failure conflict response and the UI does not show a success banner for that action.
- On the Reconciliation Results page, the Current USB Drives and Current Shared Mounts tables follow the same compact mobile treatment as the main Drives and Shares pages.

For the current System page Logs tab UI, verify the authorized log workflow behaves as follows:

- The `Logs` tab is visible to `admin` and `manager` users.
- The `Source` selector lists `app.log` and any eligible rotated files such as `app.log.1`.
- Uvicorn request traces such as `GET /jobs/1 200 OK` do not appear as `INFO` entries in the application log stream; operational `INFO` lines remain focused on ECUBE application and service events.
- Changing the selected source loads that file automatically without a second action.
- Pressing `Download` exports the currently selected source file for `admin` users.
- Scrolling to the bottom of the log viewer loads older lines for the selected source, and scrolling back to the top loads newer lines when available.
- If no eligible log files exist at the configured backend log path, the UI shows the explicit `No application log files are currently available...` empty state instead of a generic load failure.
- If a selected rotated file is missing, unreadable, or rejected, the UI shows a non-generic error state instead of stale content.

For the current Audit page UI, verify the server-backed result-state messaging behaves as follows:

- When no audit rows exist and no filters are active, the page shows the default `No audit log entries are currently available.` empty state.
- When the backend returns matching rows, the page shows the `Showing X audit entries on this page out of Y total.` summary above the table.
- When the active filters or search return no rows, the page shows the explicit filtered empty state instead of the default empty-table message.
- Clearing or relaxing the active filters restores the default empty state when the audit store is still empty, or restores both the table rows and the results summary when matching data exists.

For the `/admin/logs/view` API, verify the explicit rollover-source safeguards behave as follows:

- `source=app.log.1` returns the selected rollover file when it exists and is a regular file in the configured family.
- `source=../app.log` returns `400` with the traversal-protection message.
- A symlinked `app.log.1` returns `404` instead of exposing the symlink target.
- A permission failure on `app.log.1` returns `503` with the permission-specific message.

### 11.5 Audit Logs

```bash
# View recent audit logs
curl -sk https://localhost:8443/audit \
  -H "Authorization: Bearer $TOKEN" | jq

# Filter by action
curl -sk "https://localhost:8443/audit?action=DRIVE_INITIALIZED" \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.6 File Operations

```bash
# Get file hashes (replace {file_id})
curl -sk https://localhost:8443/files/{file_id}/hashes \
  -H "Authorization: Bearer $TOKEN" | jq

# Compare files
curl -sk -X POST https://localhost:8443/files/compare \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"file_id_a": 1, "file_id_b": 2}' | jq
```

### 11.7 User Role Management (Admin Only)

These endpoints manage DB-backed role assignments. They require the `admin` role.

```bash
# List all users with role assignments
curl -sk https://localhost:8443/users \
  -H "Authorization: Bearer $TOKEN" | jq

# Get roles for a specific user
curl -sk https://localhost:8443/users/qa-processor/roles \
  -H "Authorization: Bearer $TOKEN" | jq

# Assign roles to a user (replaces all existing assignments)
curl -sk -X PUT https://localhost:8443/users/qa-processor/roles \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"roles": ["processor", "auditor"]}' | jq

# Remove all role assignments for a user (reverts to OS group fallback)
curl -sk -X DELETE https://localhost:8443/users/qa-processor/roles \
  -H "Authorization: Bearer $TOKEN" | jq
```

> **Note:** These endpoints manage authorization only — they do not create or
> delete OS user accounts. To manage OS-level accounts through the API, use
> the `/admin/os-users` and `/admin/os-groups` endpoints (requires `admin`
> role). Alternatively, the admin can use OS/LDAP tools directly.

### 11.8 OS User & Group Management (Admin Only, Local Mode)

These endpoints manage OS-level user and group accounts. They require the `admin` role and are only available when `role_resolver = "local"` (returns `404` otherwise). Group names must start with the `ecube-` prefix. Creating a user requires at least one role that maps to an `ecube-*` group, and mutative user operations require the target user to be ECUBE-managed. ECUBE-managed application accounts keep the configured non-interactive shell during create and reconciliation flows.

```bash
# Create an OS group
curl -sk -X POST https://localhost:8443/admin/os-groups \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "ecube-testers"}' | jq

# List OS groups (filtered to ecube-* prefix)
curl -sk https://localhost:8443/admin/os-groups \
  -H "Authorization: Bearer $TOKEN" | jq

# Create an OS user with password, groups, and DB roles
curl -sk -X POST https://localhost:8443/admin/os-users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "qa-testuser",
    "password": "TestPass-123!",
    "groups": ["ecube-testers"],
    "roles": ["processor"]
  }' | jq

# Existing-user decision flow (no password): request confirmation
curl -sk -X POST https://localhost:8443/admin/os-users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "qa-existing",
    "roles": ["processor"]
  }' | jq

# Confirm linking an existing OS/directory user into ECUBE roles
curl -sk -X POST https://localhost:8443/admin/os-users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "qa-existing",
    "roles": ["processor"],
    "confirm_existing_os_user": true
  }' | jq

# Cancel the existing-user create request (records cancellation audit event)
curl -sk -X POST https://localhost:8443/admin/os-users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "qa-existing",
    "roles": ["processor"],
    "confirm_existing_os_user": false
  }' | jq

# Verify the account keeps the configured non-interactive shell
getent passwd qa-testuser | cut -d: -f7

# List OS users relevant to ECUBE user management
# Includes users in ecube-* groups and users with DB role assignments.
# Reserved accounts are excluded.
curl -sk https://localhost:8443/admin/os-users \
  -H "Authorization: Bearer $TOKEN" | jq

# List OS users with optional username search (case-insensitive substring)
curl -sk 'https://localhost:8443/admin/os-users?search=qa-testuser' \
  -H "Authorization: Bearer $TOKEN" | jq

# Reset a user's password
curl -sk -X PUT https://localhost:8443/admin/os-users/qa-testuser/password \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"password": "NewPass-456!"}' | jq

# Replace a user's group memberships
curl -sk -X PUT https://localhost:8443/admin/os-users/qa-testuser/groups \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"groups": ["ecube-processors", "ecube-auditors"]}' | jq

# Append groups without removing existing ones
curl -sk -X POST https://localhost:8443/admin/os-users/qa-testuser/groups \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"groups": ["ecube-managers"]}' | jq

# Delete an OS user
curl -sk -X DELETE https://localhost:8443/admin/os-users/qa-testuser \
  -H "Authorization: Bearer $TOKEN" | jq

# Delete an OS group
curl -sk -X DELETE https://localhost:8443/admin/os-groups/ecube-testers \
  -H "Authorization: Bearer $TOKEN" | jq
```

### 11.9 First-Run Setup

These endpoints are **unauthenticated** and only succeed once (guarded by a cross-process lock).

```bash
# Check initialization status (no auth required)
curl -sk https://localhost:8443/setup/status | jq
# Expected: {"initialized": false} on a fresh database

# Initialize the system — creates ecube-* groups, admin user, seeds DB role
curl -sk -X POST https://localhost:8443/setup/initialize \
  -H "Content-Type: application/json" \
  -d '{"username": "ecube-admin", "password": "AdminPass-789!"}' | jq
# Expected: 200 with message, username, groups_created

# Verify setup-created admin uses the configured non-interactive shell
getent passwd ecube-admin | cut -d: -f7

# Verify status changed
curl -sk https://localhost:8443/setup/status | jq
# Expected: {"initialized": true}

# Attempt re-initialization
curl -sk -X POST https://localhost:8443/setup/initialize \
  -H "Content-Type: application/json" \
  -d '{"username": "another-admin", "password": "Pass-000!"}' | jq
# Expected: 409 Conflict
```

### 11.10 Database Provisioning API

> **Prerequisite:** The service must be running (step 9). If you chose
> step 8 Option B (API-based provisioning), you should already be here.

These endpoints support API-based PostgreSQL database setup.  During initial setup (before any admin exists), `test-connection` and `provision` are unauthenticated.  After setup, they require the `admin` role.

```bash
# Runtime hints for setup wizard (always public)
curl -sk https://localhost:8443/setup/database/system-info | jq
# Expected: 200, {"in_docker": false, "suggested_db_host": "localhost"}

# Check whether database is already provisioned (public before setup, admin-only after)
curl -sk https://localhost:8443/setup/database/provision-status | jq
# Expected during initial setup with no DATABASE_URL yet: 200, {"provisioned": false, "configured": false, "schema_incomplete": false, "resources_missing": false, "warning_message": null}
# Expected during recovery with DATABASE_URL set but schema still incomplete: 200, {"provisioned": false, "configured": true, "schema_incomplete": true, "resources_missing": false, "warning_message": "...Alembic migrations complete successfully."}
# Expected when DATABASE_URL still points at a missing DB or role: 200, {"provisioned": false, "configured": true, "schema_incomplete": false, "resources_missing": true, "warning_message": "...Complete database provisioning before continuing."}

# Test PostgreSQL connectivity (unauthenticated during initial setup)
curl -sk -X POST https://localhost:8443/setup/database/test-connection \
  -H "Content-Type: application/json" \
  -d '{"host": "localhost", "port": 5432, "admin_username": "postgres", "admin_password": "YourPostgresPass"}' | jq
# Expected: 200, {"status": "ok", "server_version": "16.x"}

# Provision database (creates user, database, runs migrations)
curl -sk -X POST https://localhost:8443/setup/database/provision \
  -H "Content-Type: application/json" \
  -d '{"host": "localhost", "port": 5432, "admin_username": "postgres", "admin_password": "YourPostgresPass", "app_database": "ecube", "app_username": "ecube", "app_password": "ecube123"}' | jq
# Expected: 200, {"status": "provisioned", "database": "ecube", "user": "ecube", "migrations_applied": 4}

# Re-provision attempt (blocked if already provisioned)
curl -sk -X POST https://localhost:8443/setup/database/provision \
  -H "Content-Type: application/json" \
  -d '{"host": "localhost", "port": 5432, "admin_username": "postgres", "admin_password": "YourPostgresPass", "app_database": "ecube", "app_username": "ecube", "app_password": "ecube123"}' | jq
# Expected: 409, {"message": "Database is already provisioned. Set 'force' to true to re-provision."}

# Force re-provision (admin only, use with caution)
curl -sk -X POST https://localhost:8443/setup/database/provision \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"host": "localhost", "port": 5432, "admin_username": "postgres", "admin_password": "YourPostgresPass", "app_database": "ecube", "app_username": "ecube", "app_password": "ecube123", "force": true}' | jq
# Expected: 200, {"status": "provisioned", ...}

# Check database status (requires admin token)
curl -sk https://localhost:8443/setup/database/status \
  -H "Authorization: Bearer $TOKEN" | jq
# Expected: 200, {"connected": true, "database": "ecube", ...}

# Update database settings (requires admin token, partial update)
curl -sk -X PUT https://localhost:8443/setup/database/settings \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"pool_size": 10, "pool_max_overflow": 20}' | jq
# Expected: 200, {"status": "updated", "host": "localhost", ...}

# Test connection after setup — requires admin token
curl -sk -X POST https://localhost:8443/setup/database/test-connection \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"host": "localhost", "port": 5432, "admin_username": "postgres", "admin_password": "YourPostgresPass"}' | jq
# Expected: 200, {"status": "ok", ...}

# SSRF-safe host validation
curl -sk -X POST https://localhost:8443/setup/database/test-connection \
  -H "Content-Type: application/json" \
  -d '{"host": "http://evil.com", "port": 5432, "admin_username": "postgres", "admin_password": "x"}' | jq
# Expected: 422, host must be a hostname or IP address
```

### 11.11 Runtime Configuration & Service Restart

These endpoints are admin-only and support runtime tuning plus explicit service restart requests.

```bash
# View current runtime configuration
curl -sk https://localhost:8443/admin/configuration \
  -H "Authorization: Bearer $TOKEN" | jq

# Update a runtime-only setting
curl -sk -X PUT https://localhost:8443/admin/configuration \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"log_level": "DEBUG"}' | jq

# Update a setting that requires restart metadata
curl -sk -X PUT https://localhost:8443/admin/configuration \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"db_pool_recycle_seconds": 120}' | jq

# Request a restart with explicit confirmation
curl -sk -X POST https://localhost:8443/admin/configuration/restart \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"confirm": true}' | jq
```

---

## 12. QA Test Cases

### Password Expiration and Recovery

If an earlier test temporarily disabled password-quality enforcement, run `sudo pam-auth-update` before this section so `POST /auth/change-password` is evaluated against the current host PAM stack rather than a manually bypassed configuration.

| Scenario | Steps | Expected |
|---|---|---|
| Login returns forced password-change flow for expired local password | Expire a QA local user password with `sudo chage -d 0 qa-processor`, open `Login`, and sign in with the old password | The login page opens the non-dismissible `Password Change Required` dialog instead of routing to the dashboard or showing a generic invalid-credentials banner |
| Forced change requires matching confirmation | In the expired-password dialog, enter different values for `New Password` and `Confirm Password` | The confirm action stays disabled and the mismatch message remains visible until the values match |
| Forced change accepts policy-compliant password and logs the user in | In the same dialog, submit a new password that satisfies the current policy | The dialog closes, the user is logged in, and the dashboard loads |
| Forced change surfaces PAM policy rejection inline | Submit a password that violates the active host policy, such as a short dictionary word | The dialog remains open and shows the backend rejection message returned from `POST /auth/change-password` |
| Dashboard warning banner reflects warning-window login | Set a QA user's warning window with `sudo chage -W 14 qa-processor` and expiration date inside that window, then log in successfully | The dashboard shows the password-expiry warning banner with the remaining day count, and dismissing it hides it only for the current browser session |

### Admin Password Policy

| Scenario | Steps | Expected |
|---|---|---|
| Admin can load current password policy | Sign in as `admin` and open `Configuration` | A `Password Policy` panel is visible and populated with the current values from `/admin/password-policy` |
| Non-admins cannot manage password policy | Sign in as `manager`, `processor`, or `auditor` | The `Configuration` navigation item is absent and direct API calls to `/admin/password-policy` return `403` |
| Admin can save allowlisted password policy values | Change one or more fields in the `Password Policy` panel and click `Save` | The values persist, a success toast appears, and a `PASSWORD_POLICY_UPDATED` audit entry is created |
| Empty `DEMO_SHARED_PASSWORD` follows the active password policy | Enable demo mode with `DEMO_SHARED_PASSWORD` unset, sign in to a demo account, tighten the Password Policy, refresh the login page, then restart ECUBE | The refreshed login page still prefills the demo password field from the generated value that matches the updated policy, and after restart that effective password continues to work for demo account sign-in |
| `enforce_for_root` cannot be disabled | Attempt to set `enforce_for_root` to `0` through direct API use | The API returns `422` and leaves the persisted policy unchanged |
| Admin password reset respects the active host policy | As `admin`, reset a user's password to a value that violates the active policy | The UI or API returns `422` with the PAM rejection reason instead of a generic server error |

> **Tracking spreadsheet:** A trackable version of these test cases with columns for Status, Tester, Date, and Notes is available in [`ecube-qa-test-cases.xlsx`](ecube-qa-test-cases.xlsx) in this directory.

### 12.1 Login Endpoint (`POST /auth/token`)

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Valid login | `POST /auth/token` with valid OS username/password | 200, response contains `access_token` and `token_type: "bearer"` |
| 2 | Invalid password | `POST /auth/token` with wrong password | 401, `Invalid credentials` |
| 3 | Unknown user | `POST /auth/token` with non-existent username | 401, `Invalid credentials` |
| 4 | Missing username | `POST /auth/token` with `{"password": "x"}` | 422 |
| 5 | Missing password | `POST /auth/token` with `{"username": "x"}` | 422 |
| 6 | Empty username | `POST /auth/token` with `{"username": "", "password": "x"}` | 422 |
| 7 | Token contains correct roles | Decode JWT from login response | `roles` matches DB `user_roles` entry if present, otherwise matches group mapping in `LOCAL_GROUP_ROLE_MAP` |
| 8 | Token contains groups | Decode JWT from login response | `groups` lists the user's OS groups |
| 9 | Token is usable | Use returned token to call `GET /drives` | 200 |
| 10 | Login audit log | `GET /audit?action=AUTH_SUCCESS` after successful login | `AUTH_SUCCESS` entry with username |
| 11 | Failed login audit log | `GET /audit?action=AUTH_FAILURE` after failed login | `AUTH_FAILURE` entry with username |
| 12 | No auth required for login | `POST /auth/token` without `Authorization` header | 200 (not 401) |

### 12.2 Authorization

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | No token | `curl -sk https://localhost:8443/drives` | 401, `UNAUTHORIZED` |
| 2 | Garbage token | Add header `Authorization: Bearer not.a.real.token` | 401, `UNAUTHORIZED` |
| 3 | Expired token | Generate token with `'exp': int(time.time()) - 60` | 401, `UNAUTHORIZED` |
| 4 | Processor adds share | `POST /shares` with processor token | 403, `FORBIDDEN` |
| 5 | Processor initializes drive | `POST /drives/{drive_id}/initialize` with processor token | 403, `FORBIDDEN` |
| 6 | Processor mounts drive | `POST /drives/{drive_id}/mount` with processor token | 403, `FORBIDDEN` |
| 7 | Auditor mounts drive | `POST /drives/{drive_id}/mount` with auditor token | 403, `FORBIDDEN` |
| 8 | Processor formats drive | `POST /drives/{drive_id}/format` with processor token | 403, `FORBIDDEN` |
| 9 | Processor reads audit | `GET /audit` with processor token | 200 |
| 10 | Auditor reads audit | `GET /audit` with auditor token | 200 |
| 11 | Processor reads job chain-of-custody snapshot | `GET /jobs/{job_id}/chain-of-custody` with processor token for a job without a stored snapshot | 404 with guidance to ask an admin or manager to refresh the report, proving the read reached business rules instead of RBAC denial |
| 12 | Processor reads drive/project chain-of-custody report | `GET /audit/chain-of-custody?project_id=PROJ-001` with processor token | 200, selector processed without `403` |
| 13 | Processor creates job | `POST /jobs` with processor token | 200 |
| 14 | All four roles read job files | `GET /jobs/{job_id}/files` with admin/manager/processor/auditor tokens | 200 for each role |
| 15 | All error responses have `trace_id` | Inspect any 4xx/5xx JSON body | `trace_id` field present |

### 12.2.1 Session Lifecycle and Token Expiry

Validate authenticated-session behavior from the UI shell and API access patterns.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Authenticated shell shows current identity | Log in through the UI as `qa-admin` or another QA role | Current username, role badge, and remaining session indicator are visible in the shell |
| 2 | Token works until expiry | Log in, then call an authenticated endpoint such as `GET /drives` with the issued token | 200 until token expiry or explicit logout |
| 3 | Expired token is rejected | Generate a deliberately expired token or wait for expiry, then call `GET /drives` | 401, `UNAUTHORIZED`; UI should redirect or prompt for re-authentication |
| 4 | Invalid token does not grant shell access | Replace a valid token with a malformed token in browser/session state or API call | Protected endpoints return 401 and the UI does not continue as authenticated |
| 5 | Logout ends the active session | Use the UI `Log Out` action, then revisit a protected page | User is returned to the login screen and protected pages no longer load without re-authentication |

### 12.3 Project Isolation

| # | Test | Expected |
|---|------|----------|
| 1 | Initialize an AVAILABLE drive with request project ` proj-a ` while a mounted share is assigned to `PROJ-A` | 200, state → `IN_USE`, stored `current_project_id` is normalized to `PROJ-A` |
| 2 | Re-initialize same drive with `PROJ-B` (drive still `IN_USE`) | 403, `FORBIDDEN` — isolation violation |
| 3 | Check audit log for row 2 | `PROJECT_ISOLATION_VIOLATION` record present with `requested_project_id: PROJ-B` |
| 4 | Prepare-eject the drive from step 1 (state → `AVAILABLE`), then initialize with `PROJ-B` | 409, `CONFLICT` — drive is bound to `PROJ-A`; format required before reassigning to a different project |
| 5 | Check audit log for row 4 | `INIT_REJECTED_PROJECT_MISMATCH` record present with `requested_project_id: PROJ-B` |
| 6 | Attempt initialize when no `MOUNTED` share is assigned to the requested project | 409, `CONFLICT`; audit includes `INIT_REJECTED_NO_PROJECT_SOURCE` |
| 7 | Retry initialize while the same project's share is being modified concurrently | 409, `CONFLICT`; audit includes `INIT_REJECTED_PROJECT_SOURCE_BUSY` |

### 12.4 Drive State Machine

| # | Test | Expected |
|---|------|----------|
| 1 | Initialize an `AVAILABLE`, mounted drive with a recognized filesystem | 200, state → `IN_USE` |
| 2 | Initialize a drive with `filesystem_type=NULL` | 409, `CONFLICT` — must have recognized filesystem |
| 3 | Initialize a drive with `filesystem_type=unformatted` | 409, `CONFLICT` — must have recognized filesystem |
| 4 | Initialize a drive with `filesystem_type=unknown` | 409, `CONFLICT` — must have recognized filesystem |
| 5 | Initialize a `DISCONNECTED` drive (not present) | 409, `CONFLICT`; audit `INIT_REJECTED_NOT_AVAILABLE` recorded; note: `GET /drives` excludes disconnected drives by default — use `include_disconnected=true` to see them |
| 5a | Initialize a `DISABLED` drive (present but disabled / not ready) | 409, `CONFLICT`; audit `INIT_REJECTED_NOT_AVAILABLE` recorded with `current_state=DISABLED` |
| 6 | Initialize an `AVAILABLE` drive that is not mounted even though the project share is `MOUNTED` | 409, `CONFLICT`; audit `INIT_REJECTED_NOT_MOUNTED` recorded |
| 7 | Mount an `AVAILABLE` or `IN_USE` drive with a recognized filesystem | 200, `mount_path` is populated |
| 7a | Mount an eligible drive whose persisted `available_bytes` is missing or stale | 200 from `POST /drives/{drive_id}/mount`; the drive remains mounted and its `available_bytes` value updates shortly after mount as the available-space refresh completes |
| 8 | Mount a drive with `filesystem_type=unknown`, `unformatted`, or `NULL` | 409, `CONFLICT` — must have recognized filesystem |
| 8a | Mount a drive when the host lacks filesystem runtime support for that filesystem | 500 with a safe remediation message telling the operator to install the required filesystem runtime and retry; response must not expose device paths |
| 8b | Mount a drive when the managed mount root is not writable by the ECUBE service account | 500 with a safe remediation message telling the operator to fix host permissions and retry; response must not expose mount paths |
| 9 | Prepare-eject an `IN_USE` drive | 200, state → `AVAILABLE`, `mount_path` cleared |
| 10 | Prepare-eject with an assigned job in `PREPARING`, `RUNNING`, `PAUSING`, `PAUSED`, or `VERIFYING` | 409, `CONFLICT`; drive remains `IN_USE`; provider eject is not called |
| 11 | Prepare-eject with incomplete active-assignment files (first attempt) | 409, `CONFLICT` with confirmation-required detail; drive remains `IN_USE` |
| 12 | Confirmed prepare-eject with incomplete active-assignment files | Retry with `confirm_incomplete=true`; 200, state → `AVAILABLE`, `mount_path` cleared |
| 13 | Audit events for incomplete-file prepare-eject flow | Execute rows 11 and 12, then query audit log | Audit includes `DRIVE_EJECT_CONFIRM_REQUIRED` for blocked first attempt and `DRIVE_EJECT_WITH_INCOMPLETE_FILES` for confirmed proceed attempt |
| 14 | Prepare-eject an `AVAILABLE` drive | 409, `CONFLICT` |
| 15 | Format-then-mount-initialize workflow: discover unformatted → format ext4 → mount → initialize | Each step succeeds; `mount_path` is populated before initialization and the drive transitions to `IN_USE` |
| 16 | Attempt to format an `IN_USE` drive | 409, `CONFLICT` — must be `AVAILABLE` |
| 17 | Open the Initialize dialog when no eligible mounted project exists | UI shows a helper message, disables the project selector, and blocks submission |
| 18 | Open Initialize for an AVAILABLE, mounted drive that already has a project binding, then click Cancel | The dialog shows the mounted destination context and any valid prior project selection; after cancel, the drive state, project binding, and Initialize availability remain unchanged |
| 19 | View drive detail after initialization | Drive Detail shows the safe device label, total capacity, last known available space, latest stored write-throughput fields when available, and `Browse` when the drive is mounted; it does not display a `Filesystem Path` row and does not expose raw internal identifiers or host mount paths |
| 19a | Run mounted-drive throughput test from Drive Detail | Open Drive Detail for a mounted managed USB drive as `admin` or `manager`, click `Test Throughput`, then refresh the page | The action completes without exposing raw mount paths, `Latest Write Speed` and `Last Throughput Test` update, and the same stored values remain visible after refresh; `processor` and `auditor` do not see the action |
| 20 | View the shares list actions and browse controls | Raw remote and local mount paths are redacted in the table; the list uses `Share ID` for detail navigation, uses the mounted row `Project` value to open browse directly, titles the panel as `Browse share <project> contents`, starts mounted-share browsing at `/`, avoids a leading `//` breadcrumb, and does not expose `Edit`, `Remove`, or a separate `Browse` row action |
| 20a | View share detail and manage the share from that page | Open Share Detail from the Shares list | Share Detail shows Type, Project, NFS Client version, Last Checked, Latest Read Speed, Last Throughput Test, Job ID, Job Status, and share Status for all permitted viewers; when a related job exists the `Job ID` stays actionable and `Job Status` comes from trusted backend job data, while shares with no related job show `No related job` and shares with unavailable authoritative status show `Status unavailable`. Raw Remote Path and Local Mount Point values remain visible only to admin and manager users, while read-only roles see those path fields redacted. `Browse` is available for mounted shares, and `Edit`/`Remove` remain available only for admin and manager users |
| 20c | Run mounted-share throughput test from Share Detail | Open Share Detail for a mounted share as `admin` or `manager`, click `Test Throughput`, then refresh the page | The action completes without exposing raw share paths, `Latest Read Speed` and `Last Throughput Test` update, and the same stored values remain visible after refresh; `processor` and `auditor` do not see the action |
| 20b | Shares list and Share Detail keep related job context aligned | Open a share row that shows a related `Job ID`, note the visible job ID, then open Share Detail for that same share | The Shares row and Share Detail show the same related `Job ID`, the Share Detail `Job Status` describes that same related job, and archived jobs do not remain in either surface as the current related job after archive |
| 21 | Operate the Initialize and Add Share dialogs with keyboard only | Focus enters the dialog, Tab stays trapped within it, Escape closes it, and focus returns to the triggering control |
| 22 | Use `Browse` in the Add Share dialog with many discovered shares | The share picker opens, supports vertical scrolling, and selecting a share fills the `Remote path` field |
| 23 | Open Add Share while demo mode is enabled | The share-discovery `Browse` control remains available and opens the share picker normally |
| 23a | Validate a slow effective `NFS 4.1` candidate mount from Add Share | Open Add Share as `admin` or `manager`, choose `NFS`, leave the dialog on `Use default (4.1)` or explicitly select `4.1`, enter a server/export that validates slowly on `4.1` but quickly on `3`, then click `Test` | The dialog shows the normal test-success banner, keeps `Create` enabled, and also shows a warning banner explaining that the effective `NFS 4.1` validation path is slow on the current server and that `NFS 3` validated much faster |
| 24 | Trigger share browsing on a host missing `smbclient` or `showmount` | The dialog shows an actionable message telling the operator which host tool to install before retrying |

### 12.4.1 Filesystem Detection

| # | Test | Expected |
|---|------|----------|
| 1 | Hot-plug a formatted drive, wait for discovery | `GET /drives` shows drive with `filesystem_type` set (e.g. `ext4`) |
| 2 | Hot-plug an unformatted drive | `GET /drives` shows `filesystem_type: "unformatted"` |
| 3 | Trigger manual refresh | `POST /drives/refresh`, then `GET /drives` — `filesystem_type` updated |
| 4 | Reformat drive externally (`mkfs.exfat /dev/sdX`), then `POST /drives/refresh` | `filesystem_type` updates to `exfat` on next refresh |
| 5 | Drive discovered without block device path (hub-only) | `filesystem_type` is `null` in `GET /drives` |

### 12.4.2 Drive Formatting

| # | Test | Expected |
|---|------|----------|
| 1 | Format `AVAILABLE` drive as `ext4` | 200, `filesystem_type` → `ext4`, `DRIVE_FORMATTED` audit log |
| 2 | Format `AVAILABLE` drive as `exfat` | 200, `filesystem_type` → `exfat` |
| 3 | Format with unsupported type (`ntfs`) | 422, validation error |
| 4 | Format a drive in `IN_USE` state | 409, `CONFLICT` |
| 5 | Format a mounted drive | 409, `CONFLICT` — must unmount first |
| 6 | Processor attempts format | 403, `FORBIDDEN` |
| 7 | Auditor attempts format | 403, `FORBIDDEN` |
| 8 | Admin formats drive | 200, success |
| 9 | Manager formats drive | 200, success |
| 10 | Format drive with no device path (`filesystem_path` is null) | 400, `BAD_REQUEST` — no filesystem_path |
| 11 | Format, then verify via `blkid /dev/sdX` on host | Host `blkid` output matches `filesystem_type` in API response |
| 12 | Re-format: format ext4, then format exfat on same `AVAILABLE` drive | 200 both times; final `filesystem_type` is `exfat` |
| 13 | `DRIVE_FORMAT_FAILED` audit log when hardware error occurs | `GET /audit?action=DRIVE_FORMAT_FAILED` shows entry with `drive_id` and `error` |

### 12.4.3 Port Enablement

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | List ports — admin | `GET /admin/ports` with admin token | 200, array of port objects with `enabled` field |
| 2 | List ports — manager | `GET /admin/ports` with manager token | 200 |
| 3 | List ports — processor denied | `GET /admin/ports` with processor token | 403, `FORBIDDEN` |
| 4 | List ports — unauthenticated | `GET /admin/ports` without token | 401, `UNAUTHORIZED` |
| 5 | Enable a port | `PATCH /admin/ports/{port_id}` with `{"enabled": true}` | 200, port returned with `enabled: true` |
| 6 | Disable a port | `PATCH /admin/ports/{port_id}` with `{"enabled": false}` | 200, port returned with `enabled: false` |
| 7 | Enable port — manager | `PATCH /admin/ports/{port_id}` with manager token | 200 |
| 8 | Enable port — processor denied | `PATCH /admin/ports/{port_id}` with processor token | 403, `FORBIDDEN` |
| 9 | Enable non-existent port | `PATCH /admin/ports/99999` with `{"enabled": true}` | 404, `NOT_FOUND` |
| 10 | Ports default to disabled | Discover a new port, then `GET /admin/ports` | New port has `enabled: false` |
| 11 | Drive on disabled port stays DISABLED | Plug in drive on disabled port, run `POST /drives/refresh` | `GET /drives` shows drive in `DISABLED` state |
| 12 | Drive on enabled port becomes AVAILABLE | Enable port, run `POST /drives/refresh` | `GET /drives` shows drive in `AVAILABLE` state |
| 13 | Disable port — IN_USE drive unaffected | Disable a port with an `IN_USE` drive, run `POST /drives/refresh` | Drive remains `IN_USE` (project isolation priority) |
| 14 | Disable port — AVAILABLE drive demoted | Enable port, confirm drive is `AVAILABLE`, disable port, run `POST /drives/refresh` | Drive transitions to `DISABLED`; `GET /drives` still returns it by default |
| 15 | Orphan drive stays DISABLED | Discover a drive with no matching port (`port_id = NULL`), run `POST /drives/refresh` | Drive remains in `DISABLED` state (unknown port treated as disabled) |
| 16 | PORT_ENABLED audit log | `GET /audit?action=PORT_ENABLED` after enabling a port | Audit entry with `port_id`, `system_path`, `hub_id`, `enabled`, `path` |
| 17 | PORT_DISABLED audit log | `GET /audit?action=PORT_DISABLED` after disabling a port | Audit entry with `port_id`, `system_path`, `hub_id`, `enabled`, `path` |
| 18 | Enable Drive hidden for absent disconnected drive | Open the drive detail view for a historical `DISCONNECTED` drive with no detected device path | The operator does not see an actionable Enable Drive control |
| 19 | Enable Drive available for physically detected disabled drive | Insert a drive on a disabled but known port, refresh, then open drive detail as admin or manager | The Enable Drive action is available for the `DISABLED` drive; after enable plus refresh the drive becomes `AVAILABLE` or remains `IN_USE` if already mounted |

### 12.4.4 Hub & Port Identification Enrichment

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | List hubs — admin | `GET /admin/hubs` with admin token | 200, array of hub objects with `vendor_id`, `product_id`, `location_hint` |
| 2 | List hubs — manager | `GET /admin/hubs` with manager token | 200 |
| 3 | List hubs — processor denied | `GET /admin/hubs` with processor token | 403, `FORBIDDEN` |
| 4 | List hubs — unauthenticated | `GET /admin/hubs` without token | 401, `UNAUTHORIZED` |
| 5 | Set hub location hint | `PATCH /admin/hubs/{hub_id}` with `{"location_hint": "back-left rack"}` | 200, hub returned with `location_hint: "back-left rack"` |
| 6 | Set hub location hint — manager | `PATCH /admin/hubs/{hub_id}` with manager token | 200 |
| 7 | Set hub location hint — processor denied | `PATCH /admin/hubs/{hub_id}` with processor token | 403, `FORBIDDEN` |
| 8 | Set hub location hint — not found | `PATCH /admin/hubs/99999` | 404, `NOT_FOUND` |
| 9 | HUB_LABEL_UPDATED audit log | `GET /audit?action=HUB_LABEL_UPDATED` after setting a hub label | Audit entry with `hub_id`, `system_identifier`, `field`, `old_value`, `new_value`, `path` |
| 10 | Set port friendly label | `PATCH /admin/ports/{port_id}/label` with `{"friendly_label": "Bay 3"}` | 200, port returned with `friendly_label: "Bay 3"` |
| 11 | Set port friendly label — manager | `PATCH /admin/ports/{port_id}/label` with manager token | 200 |
| 12 | Set port friendly label — processor denied | `PATCH /admin/ports/{port_id}/label` with processor token | 403, `FORBIDDEN` |
| 13 | Set port friendly label — not found | `PATCH /admin/ports/{port_id}/label` for non-existent port | 404, `NOT_FOUND` |
| 14 | PORT_LABEL_UPDATED audit log | `GET /audit?action=PORT_LABEL_UPDATED` after setting a port label | Audit entry with `port_id`, `system_path`, `field`, `old_value`, `new_value`, `path` |
| 15 | Port listing includes enriched fields | `GET /admin/ports` after discovery | Port objects include `vendor_id`, `product_id`, `speed` fields |
| 16 | Labels survive discovery resync | Set hub `location_hint` and port `friendly_label`, then `POST /drives/refresh` | Labels remain unchanged after resync |
| 17 | Discovery populates vendor/product IDs | Run `POST /drives/refresh` with USB hardware connected | Hub and port records show `vendor_id` and `product_id` from sysfs |

### 12.4.5 Mount Validation and Connectivity

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Validate mounted NFS share | Create an NFS share, then `POST /shares/{share_id}/validate` | 200, share remains `MOUNTED`, `last_checked_at` advances |
| 2 | Validate mounted SMB share | Create an SMB share, then `POST /shares/{share_id}/validate` | 200, share remains `MOUNTED` |
| 3 | Validate disconnected share | Break connectivity or unmount externally, then `POST /shares/{share_id}/validate` | 200, share status becomes `UNMOUNTED` or `ERROR` with a descriptive error |
| 4 | Validate all shares reports mixed states | Register one reachable share and one broken share, then `POST /shares/validate` | 200, response includes updated status for each share |
| 5 | Validate missing share | `POST /shares/9999/validate` | 404, `NOT_FOUND` |
| 6 | Processor cannot validate shares | `POST /shares/{share_id}/validate` with processor token | 403, `FORBIDDEN` |
| 7 | Share validation audit trail | Validate a share, then query `GET /audit?action=MOUNT_VALIDATED` | Audit entry records actor, share id, and resulting status |
| 8 | Reject exact duplicate remote path | Create a share, then submit the same `remote_path` again for the same project | 409, `CONFLICT`, operator-readable message indicating the source is already configured |
| 9 | Reject nested overlap across projects | Create a parent source for project A, then add a child path for project B | 409, `CONFLICT`, overlap message returned and request is not applied |
| 10 | Allow nested path for same project | Create a parent source for project A, then add a child path for the same project | 200, second share is accepted |
| 11 | Edit an active NFS share with a new per-share client version | Update the share through `PATCH /shares/{share_id}` or the Share Detail `Edit` dialog while the share is `MOUNTED` | 200, the share remains `MOUNTED`, the returned `nfs_client_version` matches the edited override, and the live share is remounted with the new option |
| 11 | Normalize SMB path variants before duplicate check | Create an SMB share with slash-separated path, then submit the same source with backslash separators | 409, `CONFLICT`, duplicate source rejected |
| 12 | Reject concurrent duplicate submit | Submit two near-simultaneous add-share requests for the same remote source from separate sessions | Only one share is created; the competing request returns a safe conflict instead of producing duplicates |
| 13 | Preserve stored credentials on edit when fields are left blank | Edit an existing SMB share in the UI, change only remote path or project ID, and save without entering credential values | Update succeeds and the existing stored credentials remain in effect |
| 14 | Explicitly clear stored credentials during edit | Edit an existing SMB share in the UI, click `Clear saved credentials`, and save | Update request clears stored username/password/credentials file and no replacement credential values are required |
| 15 | Returned share error keeps edit dialog open | Edit a share so the backend returns an updated share object with `status: ERROR` | The dialog remains open and shows the returned failure state instead of showing a success-only close path |
| 16 | Shares list shows related Job ID for the mounted project | Seed or create a job for the same project as a listed share, then open Shares | The row shows `Project` and `Job ID`, selecting `Job ID` opens the matching Job Detail page, and rows without a valid related job keep the `Job ID` cell non-actionable |

### 12.5 USB Hardware Validation

These tests exercise real hardware paths that must be validated during manual QA on systems with attached USB hardware.

| # | Test | Steps | Expected |
|---|------|-------|----------|
| 1 | Hot-plug detection | Plug in a USB drive, wait 30 seconds | `GET /drives` shows the new drive in `DISABLED` state if its port is disabled, or `AVAILABLE` if its port is enabled |
| 2 | USB topology | Sign in as `admin`, `manager`, or `processor`, call `GET /introspection/usb/topology`, and open the System `USB Topology` tab | Shows real device values, serial numbers when available, negotiated USB speed when available, sorted `Device` order, and no rows with entirely empty USB metadata |
| 3 | Physical eject | Initialize drive → prepare-eject → physically remove | After the next discovery cycle, `GET /drives?include_disconnected=true` lists the drive with `current_state=DISCONNECTED`; audit shows `DRIVE_EJECT_PREPARED` |
| 4 | Re-plug same drive | Remove and re-insert the same drive | Drive reappears as `AVAILABLE` with the same `port_system_path`/Device value and the same stable `device_identifier` (after discovery cycle) |
| 5 | Multiple drives | Plug in 2+ drives simultaneously | All drives appear in `/drives`; each can be initialized to different projects |
| 6 | Drives list hides disconnected rows by default | Keep one historical `DISCONNECTED` drive and one connected drive, then open the Drives page without changing filters | The page defaults to `All`, shows `DISABLED`, `AVAILABLE`, and `IN_USE` drives only, and requires `Show Disconnected drives` before absent hardware appears |
| 7 | Project and Job ID reflect the assigned job | Initialize or seed two drives so they share a project but have different assigned jobs and evidence numbers, then open Drives | Each row shows `Project` and `Job ID`, the Filesystem, Evidence, and Size columns are absent, the project value matches the selected drive's assigned job, and selecting the job ID opens the matching Job Detail for that drive's assignment rather than another drive on the same project |
| 8 | Drive Detail job metadata follows the selected drive assignment | From the scenario above, open Drive Detail for each drive | The `Evidence` and `Job ID` values match the selected drive's assigned job, even when another drive on the same project has a different evidence number |
| 8a | Project-bound drives without assignment show no job context | Initialize two drives to the same project, assign only one drive to a job, then open Drive Detail for the unassigned drive | Drive Detail keeps the shared `Project` value but shows `Evidence` and `Job ID` as `-`, `Custody Status` as `No related job`, and no job link for the unassigned drive |
| 8b | Explicit overflow assignments inherit the related job context | Initialize three drives to the same project, assign one as the primary destination, reserve or continue overflow onto one additional drive, then open Drive Detail for all three drives | The primary and explicitly assigned overflow drive each show the same related `Evidence` and `Job ID`, while the spare project-bound drive still shows no related job context |
| 9 | Formatted drives clear stale drive-job UI state | Format one of the drives from the scenario above, then stay on Drive Detail and return to Drives | Once formatting clears the project binding, Drive Detail shows `Evidence` and `Job ID` as `-`, the Drives row does not show the prior job ID value, and stale job links are not shown for that drive |
| 10 | Sync + unmount | Initialize drive, create/start a job, then prepare-eject | Filesystem flushed and unmounted before eject (verify via `mount` command — no partitions from that drive should be listed) |
| 11 | Disabled port blocks AVAILABLE | Disable a port, plug in a drive to that port, run discovery | Drive appears in `DISABLED` state; enable port + refresh → drive transitions to `AVAILABLE` |
| 12 | Device labels stay aligned across UI | Open Drives, Jobs, and Create/Edit Job for the same connected drive | Drives shows the same `Device` value used by the Jobs list and the destination selector, and Create/Edit Job keeps the destination control labeled `Select device` |
| 13 | Mounted drive surfaces capacity, available space, speed, throughput, and Browse entry | Open Drive Detail for a mounted managed USB drive | The Drives list does not show a Size column, Drive Detail shows total capacity, negotiated USB speed when available or `-` when it is unavailable, the latest stored write-throughput values when a prior test exists, plus the last known available space value or `-` when no reading is available yet, and the mounted drive exposes `Browse` plus manager/admin `Test Throughput` without exposing a raw mount-path link |

### 12.6 End-to-End Copy Workflow

#### 12.6.1 Job Progress and Source Guardrails

| # | Test | Steps | Expected |
|---|------|-------|----------|
| 1 | Active job progress stays conservative | Start a multi-file job and observe the Dashboard, Jobs list, and Job Detail view while bytes advance faster than completed file rows | All three views stay below 100% until the finished-file counts indicate completion; no view reports 100% while status remains RUNNING or VERIFYING |
| 1a | Dashboard active job ID opens Job Detail | Start or seed an active job, open Dashboard, and select the `Job ID` value in the Active Jobs table | The `Job ID` cell is actionable for a valid active job and routes to the matching Job Detail page |
| 1b | Dashboard invalid job ID stays non-actionable | Simulate or seed an active-jobs row with a missing or invalid `id` value, then open Dashboard | The row shows a plain-text fallback instead of a broken button or link, and selecting the row does not attempt navigation |
| 1c | Dashboard shares summary reflects operator decision buckets | Seed shares with no related job, a not-yet-started related job (`PENDING`), active jobs (`RUNNING`, `PAUSING`, or `VERIFYING`), blocked jobs (`PAUSED` or `FAILED`), completed jobs whose custody is both pending and recorded, and shares whose related-job context is unavailable, then open Dashboard as an operational user | The Dashboard shows a `Shares Summary` card alongside `Drive Summary`, with `Unassigned`, `Assigned`, `Active`, `Blocked`, `Custody Pending`, `Completed`, and `Unavailable` counts that match the authoritative related-job and custody data returned by the backend; `Assigned` only counts not-yet-started jobs, `Active` counts in-flight work, `Blocked` counts paused or failed work, completed jobs stay `Custody Pending` until custody handoff is recorded, and unavailable related-job context is counted explicitly instead of being omitted |
| 1d | Auditor dashboard hides operational dashboard sections | Sign in as an `auditor` user and open Dashboard | The Dashboard still shows the system-health summary, but it does not render the `Shares Summary`, `Drive Summary`, `Needs Attention`, or active-jobs panels |
| 1e | Mixed related-job failure degrades only the affected share | Seed two completed shares in the same response, then make one related job return an unavailable custody classification while the other still has valid custody data | The affected share contributes to the Dashboard `Unavailable` count, while unrelated shares keep their correct `Completed` or `Active` classification; the whole shares response does not collapse to unknown custody state |
| 1f | Dashboard auto-refresh updates the full operational snapshot | Open Dashboard with at least one active job, then let job, drive, share, or needs-attention state change without using the manual refresh button | Within about 10 seconds, the Dashboard refreshes system health, drive summary, share summary, needs-attention content, and active-jobs content together so the cards and tables reflect the latest backend state |
| 1g | Dashboard summary drill-down preserves operational context | Open Dashboard as an operational user and activate a `Drive Summary` or `Shares Summary` entry with mouse or keyboard | ECUBE routes to the matching Drives or Shares page, and the destination filter control shows the corresponding drive state or share workflow bucket selected |
| 1ga | Shares workflow filter supports custody-pending drill-down | Open Dashboard with at least one completed share whose custody status is `PENDING_HANDOFF`, activate the `Custody Pending` summary entry, and inspect the Shares page | ECUBE routes to Shares with the `Custody Pending` workflow bucket preselected and only rows in that authoritative bucket remain visible |
| 1h | Dashboard needs-attention section highlights follow-up work | Seed failed, paused, and pending jobs plus completed jobs whose trusted custody state is both `PENDING_HANDOFF` and `HANDOFF_RECORDED` while the related drive remains mounted or `IN_USE`, then open Dashboard as a processor or manager | The Dashboard shows a `Needs Attention` section with rows labeled `Blocked`, `Waiting to Start`, `Waiting on Custody Closeout`, and `Ready to Eject`, and each `Job ID` value routes safely into the matching Job Detail page |
| 1i | Dashboard job rows show derived next-step guidance | Seed pending jobs that are both ready and still analyzing, running or pausing jobs, failed or paused jobs, a completed job with pending custody handoff, and a completed job with recorded custody handoff whose drive remains mounted or `IN_USE`, then open Dashboard as a processor or manager | The `Needs Attention` and active-jobs tables show a read-only `Next Step` column with guidance such as start, wait for analysis, monitor progress, review failed files, resume, review verification and handoff, or prepare eject based only on trusted job, custody, and drive mount state; running and pausing jobs stay visible with monitor guidance until the backend reaches a blocked or terminal state, and unknown or unsupported states fall back to opening Job Detail |
| 1j | Dashboard job rows surface trusted operational context | Seed an active job with a related mounted share, a destination drive assignment, and live transfer timing plus a blocked job with failed and timed-out file counts, then open Dashboard as a processor or manager | The Dashboard row metadata shows the trusted source path, destination drive label, failure counters for blocked work, and live-copy rate, time remaining, and estimated completion values when the backend fields are available; missing drive context falls back to `N/A` instead of inventing values, and the source-share label is visible only to `admin` and `manager` while `processor` sees the same redacted value used on Share Detail. At a mobile-width viewport, the Dashboard hides the `Project` column in `Needs Attention` and `Active Jobs`, keeps `Job ID` as the visible navigation control, preserves `Next Step` guidance, and reduces active-job progress to the percentage label with compact status icons. |
| 1k | Live copy rate excludes preparing time | Start or seed a job that remains in `PREPARING` for a measurable interval before entering `RUNNING`, then compare Job Detail and Dashboard after copy begins | `Duration` still reflects the full active lifecycle, while live `Copy rate`, `Time remaining`, and `Estimated completion` are calculated from the copy phase only and do not drop because of time spent in `PREPARING` |
| 2 | Completion summary reflects clean vs partial-success state | Let one job finish cleanly and let a second job finish `COMPLETED` with at least one failed or timed-out file, then open each detail page | Both detail screens show start time, copy threads, files copied, files failed, files timed out, total copied, elapsed time, and copy rate; the clean completion keeps normal success styling while the partial-success completion uses the red failure styling |
| 3 | Mount-root source selection works | In Create Job, choose a mounted share and enter / as the source path | The job is created successfully and the selected mount root is used as the source |
| 3a | Folder browser updates source path during traversal | In Create Job, choose a mounted share, click `Browse folders`, navigate into a child directory, confirm the `Source path` field updates immediately, then use `..` to return toward the parent folder | The `Source path` field always matches the currently browsed root-relative folder, the `..` row only appears away from mount root, and the selected path remains inside the chosen mount |
| 4 | Path traversal outside selected mount is blocked | In Create Job, choose a mounted share and enter a traversal path such as ../../etc | The UI/API rejects the request, no job is created, and the operator sees a validation-style error rather than a host path leak |
| 5 | Destination selector uses device label | Open Create Job or edit an eligible job after selecting a project | The destination control is labeled `Select device`, each option uses the port-based `Device` value, and the Jobs list shows the same value in its `Device` column |
| 6 | Per-file timeout failure is visible | Configure or simulate a timed-out file copy attempt, then open Job Detail after the job reaches `COMPLETED` with at least one timed-out file | The failure context includes a per-file timeout message such as `File copy timed out after 3600s` instead of a whole-job timeout summary, the summary `files timed out` counter increases, and the job can still be terminally `COMPLETED` |
| 7 | Startup-analysis cache persists across a partial-success run | Start a job, let startup analysis finish, then force one or more files into `ERROR` or `TIMEOUT` while the job still reaches terminal completion | `GET /jobs/{job_id}` reports `startup_analysis_cached: true` until the cache is cleared, the job is manually completed, or a later clean completion finishes with no failed or timed-out files |
| 8 | Restart can reuse a current startup-analysis snapshot | Resume a failed or paused job without changing the source tree | The job proceeds without a repeated long startup-analysis phase and still reaches correct totals |
| 9 | Restart refreshes stale startup-analysis data | Add or remove a file in the source tree after a failed run, then resume | ECUBE refreshes the startup-analysis snapshot before continuing and the new totals reflect the changed source tree |
| 10 | Partial-success completion keeps safe failure text | Trigger one file failure such as disk-full or permission-denied while other files complete, then open Job Detail | The job reaches `COMPLETED`, `files failed` increases, and the displayed message uses a safe classified string such as `Target storage is full` or `Permission or authentication failure` rather than raw provider text or mount paths |
| 11 | File-copy audit details stay sanitized | Trigger a `FILE_COPY_FAILURE`, then inspect the corresponding audit entry | The audit details expose a classified `error_code` plus safe `error_detail`, and no raw provider text or absolute host path appears |
| 12 | Clean completion clears startup-analysis cache | Let startup analysis complete, run the job to a clean `COMPLETED` result with no failed or timed-out files, then query the job | `startup_analysis_cached` is cleared automatically after the clean completion, while summary startup-analysis fields remain available for review |

#### 12.6.2 Job Detail Lifecycle Controls

| # | Test | Steps | Expected |
|---|------|-------|----------|
| 1 | Edit a pending job | Open a `PENDING` job, click `Edit`, change evidence number, notes, and source path through `Browse folders`, then save | Updated values persist on the detail page, the job remains bound to the same project, and the edit dialog keeps the source path field read-only outside the browse workflow |
| 1a | Edit remains available after startup analysis completes | Run `Analyze` for a `PENDING` job, wait until startup analysis reaches `READY`, then click `Edit` | Edit remains available because the job is still pending, and the grouped edit dialog opens with the existing values pre-populated |
| 1b | Edit dialog reuses the tabbed job shell | Open an editable pending job, click `Edit`, and compare the layout with `Create Job` | The edit dialog uses the same required-field marker, tab strip, footer legend, pinned header/footer scrolling behavior, and grouped content panels as `Create Job`, while `Run job immediately` remains create-only |
| 1c | Started jobs expose restricted Edit only | Open one `PAUSED` job, one `FAILED` job, one `RUNNING` job, and one `ARCHIVED` job in Job Detail | `RUNNING`, `PAUSED`, and `FAILED` jobs still show `Edit` and open on the `Workflow` tab for runtime tuning and reserved overflow-drive changes only. `ARCHIVED` jobs do not show `Edit`, while the remaining state-appropriate actions stay visible or disabled according to their own eligibility rules |
| 1d | Job Information panels present current user-entered and computed fields | Open Job Detail for a job created with notes, callback URL, explicit thread count, and at least one overflow assignment | `Job Information` shows `Job details`, `Source Information`, and `Destination Information` panels. `Job details` appears first and shows `Thread count`, `Callback URL`, and notes from job creation, while `Destination Information` shows the primary and overflow-drive audit fields, including serial number, vendor ID, and product ID when the trusted hardware metadata is available |
| 1e | Source totals show `N/A` before trusted counts are known | Open Job Detail for a pending job that has not completed startup analysis | `Source Information` shows `Discovered files` and `Estimated total bytes` as `N/A` until the backend supplies those values |
| 1f | Source totals update after analysis or active work determines them | Run `Analyze` for a pending job or open the same job after the backend has produced trusted source totals | `Source Information` updates `Discovered files` and `Estimated total bytes` to the trusted values without moving those fields to another panel |
| 2 | Complete action is status-aware | Open one `PENDING` or `PAUSED` job and one `RUNNING` job | `Complete` is available only for the non-active job; the running job does not allow manual completion |
| 3 | Delete pending job requires confirmation | Open a `PENDING` job, click `Delete`, confirm the dialog | The job is removed, the UI returns to the Jobs list, and the drive assignment is released |
| 4 | Verify and Manifest are gated by real completion | Open a job that is still copying and watch the action bar, then open the same job after it reaches `COMPLETED` with 100% progress and no failed or timed-out files | `Verify` and `Download Manifest` stay disabled until the job is truly complete, then become available |
| 4a | Verify and Manifest stay blocked for partial-success completion | Open a `COMPLETED` job that still has one or more failed or timed-out files | `Verify` and `Download Manifest` remain disabled, and direct API calls to `/jobs/{job_id}/verify` or `/jobs/{job_id}/manifest` return `409 Conflict` |
| 4b | Prepare Eject appears only for mounted project-compatible related drives | Open a `COMPLETED` or `ARCHIVED` job as `admin` or `manager` where the related drive is mounted and bound to the same project, then repeat with the drive unmounted, assigned to a different project, and as a processor-only user. For the eligible case, exercise a drive that returns `EJECT_CONFIRM_REQUIRED` once before success. | Eligible jobs show `Prepare Eject`, confirmation uses the same ejection flow as Drive Detail, `EJECT_CONFIRM_REQUIRED` opens the incomplete-files confirmation prompt, confirm retries with override, and ineligible role or drive-state combinations hide the action |
| 5 | Pause-in-progress feedback appears on Job Detail | Use the lifecycle toggle while it shows `Pause` on a running job from the detail page | A `Pause in progress` dialog appears until the job transitions to `PAUSED`, and the lifecycle toggle stays visible as a disabled `Pause` during `PAUSING` before returning to `Start` |
| 6 | Source versus destination compare is clear | Click `View Hashes` for a file, then run the compare action from Job Detail | Results show `Source`, `Destination`, and match details for path, size, and checksum; missing sides produce a sanitized conflict message |
| 7 | Manifest download uses the stable file path | Let a job finish cleanly, then click `Download Manifest` from Job Detail | The browser starts a `manifest.json` download and the UI shows the stable destination path on the assigned drive |
| 8 | Persisted failure reason outranks file summary | Open a failed job that has both a persisted job-level failure reason and file error rows | Job Detail shows the persisted failure reason first and does not replace it with the derived `error_summary` |
| 9 | Unexpected copy failures redact absolute paths | Trigger a failed copy tied to a known file, then open Job Detail | The failure summary uses `Unexpected copy failure` with optional `source:` and `destination:` relative hints, and no absolute `/mnt/...` or `/mnt/ecube-network/...` path appears in the UI |
| 10 | Startup-analysis cleanup control is role-gated | Open the same failed cached job as `manager` and as processor-only | `manager` sees `Clear startup analysis cache`; processor-only does not |
| 11 | Startup-analysis cleanup requires confirmation | Open a failed cached job, click `Clear startup analysis cache`, then cancel and repeat with confirmation | Cancel leaves the cache in place; confirm clears it and removes the action from Job Detail |
| 12 | Manual completion clears cached startup analysis | Open a `FAILED` or `PAUSED` job that still has cached startup analysis, then click `Complete` | The job moves to `COMPLETED` and a follow-up `GET /jobs/{job_id}` reports `startup_analysis_cached: false` |
| 13 | Cache cleanup audit trail is recorded | Run manual cleanup, manual completion, and a successful rerun, then query `GET /audit?action=JOB_STARTUP_ANALYSIS_CACHE_CLEARED` | Audit records exist for `manual_cleanup`, `job_completed_manually`, and `job_completed` without leaking raw paths |
| 14 | Completed jobs can retain file-failure counters | Open a `COMPLETED` job with one or more `ERROR` or `TIMEOUT` file rows | Job Detail still shows the nonzero `files failed` or `files timed out` counters together with the sanitized failure context |
| 15 | Files panel uses collapsed paged review flow | Open Job Detail for a job with more files than the configured page size | The Files panel starts collapsed, expands with `Show files`, shows `First` and `Last` shortcuts plus a numbered 10-page shortcut window, and preserves the current page when collapsed and reopened |
| 15a | Errored file status opens file detail dialog | Open Job Detail for a job whose current file page contains at least one row with a safe file-level `error_message`, then click the row's `ERROR` or `FAILED` status badge/icon | The errored row is visually emphasized, the status control is clickable only for errored rows, and the `File Error Details` dialog shows the file ID, relative path, status, and sanitized error text |
| 16 | Files table shows size beside the path without checksum listing | Expand the Files panel for a completed job and inspect the table headers and row actions | The table shows `Path`, `Size`, `Destination drive`, and `Status`; `Size` values use ECUBE byte formatting; the table does not show a `Checksum` column; and authorized users still have per-file hash inspection on the file path |
| 17 | Admin can tune Job Detail files per page | Open `Configuration` as `admin`, update `Job Detail Files Per Page`, save, then reopen a large Job Detail files panel | The configuration field accepts values between 20 and 100, persists after save, and the Files panel uses the updated page size on the next load |
| 17a | Admin can tune exFAT format cluster size | Open `Configuration` as `admin`, change `exFAT Cluster Size`, save, then reopen `Configuration` | The selected cluster size persists after save and appears again on the next load so future exFAT formatting uses the updated value |
| 17b | Admin can tune drive format timeout | Open `Configuration` as `admin`, change `Drive Format Timeout (seconds)`, save, then reopen `Configuration` | The timeout persists after save and appears again on the next load so future drive format operations use the updated value |
| 17c | Admin can tune drive mount timeout | Open `Configuration` as `admin`, change `Drive Mount Timeout (seconds)`, save, then reopen `Configuration` | The timeout persists after save and appears again on the next load so future drive mount operations use the updated value |
| 17d | Admin can tune network mount timeout | Open `Configuration` as `admin`, change `Network Mount Timeout (seconds)`, save, then reopen `Configuration`; then validate or update a network mount | The timeout persists after save and appears again on the next load so future network mount, unmount, and mount-state verification workflows use the updated value |
| 17e | Admin can tune mount share discovery timeout | Open `Configuration` as `admin`, change `Mount Share Discovery Timeout (seconds)`, save, then reopen `Configuration`; then use `Browse` from the Add Share dialog | The timeout persists after save and appears again on the next load so future SMB share and NFS export discovery requests use the updated value |
| 17ea | Admin or manager can switch USB discovery runtime mode | Open `Configuration` as `admin` or `manager`, set `Auto USB Discovery Interval (seconds)` to `0`, save, verify udev event-driven updates, then set it to a positive value and verify timed polling behavior | The field persists after save, `0` selects event-driven udev monitoring mode, and positive values select timed polling mode without requiring a service restart |
| 17eb | VM passthrough hotplug stays live across USB discovery mode changes | In a VM with an actual USB passthrough device, open `Configuration` as `admin` or `manager`, set `Auto USB Discovery Interval (seconds)` to `0`, save, remove and reinsert the passthrough USB drive, then confirm the drive appears or refreshes on the Drives page without a manual rescan. Next set the interval to a positive value, save, remove and reinsert the same device again, and verify the drive state updates after the configured polling interval elapses | Event-driven mode reacts to the live passthrough hotplug without a manual rescan, polling mode reflects the same hardware change after the configured interval, and toggling between the two settings does not require a service restart or leave the drive list stale |
| 17f | Large-drive format stays in Drive Detail background flow | Start formatting a large exFAT-capable USB drive from Drive Detail and keep the page open longer than 30 seconds | The confirmation dialog closes promptly after submission, Drive Detail shows a formatting-in-progress message with conflicting drive actions disabled, and the page keeps refreshing until the drive either reports completion or shows a sanitized backend failure instead of a generic browser timeout |
| 17g | Drive Detail replaces a transient poll error with the final format failure | Start formatting a drive from Drive Detail, interrupt browser access to the API long enough for one refresh attempt to fail, then restore connectivity after the backend marks the format as failed | Drive Detail can show a transient network error during the outage, but once connectivity resumes and the failed drive state is fetched, the page replaces the generic network banner with the sanitized backend format failure |
| 17h | Format submission failure does not leave the drive stuck pending | In a test or fault-injection environment where background task scheduling is forced to fail, submit drive format from Drive Detail and then refresh the same drive | The request fails immediately with an ECUBE error, and a subsequent refresh shows no persistent formatting-in-progress state or disabled actions on the drive |
| 17i | Pending format blocks conflicting actions | Start formatting a drive from Drive Detail, then while the drive still reports `format_status = PENDING` attempt `Mount`, `Initialize`, `Prepare Eject`, and `Test Throughput` from the UI or direct API calls | Drive Detail keeps those actions disabled while formatting is pending, and any direct request that bypasses the UI guard returns `409` with a message telling the operator to wait for formatting to complete |
| 17j | Restart recovery clears orphaned pending format state | Start formatting a drive, restart the ECUBE backend before the background format task completes, then refresh Drive Detail after the service returns | The drive does not remain stuck in `PENDING`; after restart, Drive Detail shows a sanitized format failure that tells the operator the format was interrupted during restart and can be retried |
| 17k | Second worker startup does not fail an active format owned by another worker | In a multi-worker or rolling-restart environment, start formatting a drive, then bring up an additional ECUBE worker while the original worker is still running the background format task | The second worker skips the locked startup reconciliation pass instead of changing the active drive format to `FAILED`, and the original worker can still complete or fail the format based on the actual mkfs outcome |
| 18 | Job Detail summary shows related drive available space | Open Job Detail for a job with an assigned drive that has a persisted `available_bytes` value, then repeat with a job whose drive has no reading yet | The top summary shows destination, source path, callback URL, and the related drive available space; when no reading exists, the available-space field shows `-` rather than blocking the page |
| 18a | Job Detail shows notes and overflow assignment states | Open a job that was created with operator notes and one or more reserved or active overflow drives, then repeat while the job is `RUNNING` | Job Detail shows the saved notes when present, lists each overflow drive with its current `Reserved`, `Active`, or `Released` state, and the live copy summary shows the current run `Started at` timestamp |
| 18b | Job Detail completion summary keeps total duration separate from copy rate | Complete a job that spent measurable time in `PREPARING` before entering `RUNNING`, then open Job Detail | The completion summary `Duration` includes the full active lifecycle, and `Copy rate` reflects only the copy phase after `RUNNING` began |

Walk through the complete data export lifecycle:

1. **Set up a test file share.** Create a local directory with known sample files and checksums:
   ```bash
   sudo mkdir -p /mnt/test-evidence/case-001

   # Create sample files with known content
   echo "Evidence document alpha" | sudo tee /mnt/test-evidence/case-001/doc-alpha.txt
   echo "Evidence document bravo" | sudo tee /mnt/test-evidence/case-001/doc-bravo.txt
   dd if=/dev/urandom bs=1M count=10 2>/dev/null | sudo tee /mnt/test-evidence/case-001/binary-10mb.bin > /dev/null

   # Record checksums for later verification
   sudo sha256sum /mnt/test-evidence/case-001/* | sudo tee /mnt/test-evidence/case-001.sha256
   ```

   **For NFS testing:** If you have an NFS server, mount it instead:
   ```bash
   sudo mkdir -p /mnt/nfs-evidence
   sudo mount -t nfs 10.0.0.5:/evidence /mnt/nfs-evidence
   # Verify the mount is accessible
   ls -la /mnt/nfs-evidence/
   ```

   **For SMB/CIFS testing:**
   ```bash
   sudo mkdir -p /mnt/smb-evidence
   sudo mount -t cifs //10.0.0.5/evidence /mnt/smb-evidence \
     -o username=evidence_user,password=evidence_pass,vers=3.0
   ls -la /mnt/smb-evidence/
   ```

2. **Add the share** via `POST /shares` and record the returned `local_mount_point`.

3. **Plug in a USB drive** and wait for auto-discovery.

3b. **Enable the port** — `GET /admin/ports` to find the port ID, then
    `PATCH /admin/ports/{port_id}` with `{"enabled": true}`.
    Run `POST /drives/refresh` so the drive transitions to `AVAILABLE`.

4. **List drives** — `GET /drives` — and note the drive ID and `filesystem_type`.

4b. **Format the drive (if needed)** — If `filesystem_type` is `unformatted`, `unknown`, or `null`:
  `POST /drives/{drive_id}/format` with `{"filesystem_type": "ext4"}`.
    Confirm `filesystem_type` → `ext4` in the response.

5. **Initialize the drive** — `POST /drives/{drive_id}/initialize` with `project_id: "PROJ-E2E"`.

6. **Create a job** — `POST /jobs` with the selected `mount_id` from step 2 and a `source_path` that stays inside that mounted share. Use `/` to target the share root or a relative subfolder path for a narrower source.

7. **Start the job** — `POST /jobs/{job_id}/start`.

8. **Poll status** — `GET /jobs/{job_id}` — until `status` becomes `COMPLETED`.

9. **Verify checksums** — `POST /jobs/{job_id}/verify` — confirm all files pass.

10. **Download manifest** — `GET /jobs/{job_id}/manifest/download` after the clean completion auto-generates `manifest.json`.

11. **Prepare eject** — `POST /drives/{drive_id}/prepare-eject` — drive returns to `AVAILABLE`.

12. **Physically remove the drive** and verify data on another computer.
    Compare file checksums against the values recorded in step 1:
    ```bash
    # On the verification computer
    sha256sum /media/usb/case-001/* | diff - case-001.sha256
    ```

13. **Check audit trail** — `GET /audit` — confirm the complete chain:
    `MOUNT_ADDED → PORT_ENABLED → DRIVE_FORMATTED → DRIVE_INITIALIZED → JOB_CREATED → JOB_STARTED → JOB_COMPLETED → DRIVE_EJECT_PREPARED`

### 12.6.3 Job Callback URL Notifications

Use a controlled HTTPS webhook sink when validating callback behavior.

Recommended QA sink: https://webhook.site/

1. Open https://webhook.site/ in a browser and let it generate a unique HTTPS callback URL for the current test session.
2. Copy that generated URL into the ECUBE job-level `Webhook callback URL` field or the admin `Default Callback URL` field, depending on the case being tested.
3. Keep the `webhook.site` request view open while you run the job so you can inspect the exact inbound request headers and body.
4. For signature-validation coverage, use the `Raw Content` or equivalent raw-body view in `webhook.site` when comparing the body against the `X-ECUBE-Signature` value. Do not reformat or reserialize the JSON before calculating the expected HMAC.
5. Start a fresh `webhook.site` session or clear prior requests between test cases so each QA step has an isolated request history.

| # | Test | How | Expected |
|---|------|-----|----------|
| 0 | Private callback toggle persists from Admin UI | Open Admin, enable `Allow Private Callback IPs`, save, then reload Admin | Save succeeds and the checkbox reloads as enabled |
| 0 | System-wide callback default can be set from Admin UI | Open `https://webhook.site/`, copy the generated HTTPS URL, enter it in Default Callback URL, save, then reload Admin | Configuration saves successfully and the field reloads with the saved value |
| 0a | HTTP system-wide callback default requires explicit confirmation | Enter `http://example.com/default-webhook` in Default Callback URL and try to save before selecting the insecure callback checkbox, then select the checkbox and save again | The first save is rejected with the testing-only confirmation message. After the checkbox is selected, save succeeds and the field reloads with the saved HTTP value |
| 0aa | Outbound callback proxy URL can be set from Admin UI | Open Admin, enter a valid HTTP or HTTPS URL in Outbound Callback Proxy URL, save, then reload Admin | Configuration saves successfully and the proxy URL reloads with the saved value |
| 0ab | Callback signing secret can be rotated from Admin UI without being displayed | Open Admin, confirm the signing secret status, enter a new Webhook Signing Secret, save, then refresh the page | Save succeeds, the secret input reloads empty, and the status indicates that a secret is configured |
| 0ac | Stored callback signing secret can be cleared from Admin UI | Open Admin with a configured signing secret, check Clear the stored signing secret, save, then refresh the page | Save succeeds, the secret input remains empty, and the status indicates that no signing secret is configured |
| 0 | Callback URL can be set from Jobs UI | Open `https://webhook.site/`, copy the generated HTTPS URL, create a job, enter it in Webhook callback URL, submit, then open Job Detail | Job creates successfully and Job Detail shows the saved callback URL |
| 0c | HTTP job callback requires explicit confirmation | Create or edit a job, enter `http://example.com/webhook` in Webhook callback URL, save before selecting the insecure callback checkbox, then select the checkbox and save again | The first save is rejected with the testing-only confirmation message. After the checkbox is selected, save succeeds and Job Detail shows the saved HTTP callback URL |
| 0a | Callback URL can be cleared from Job Detail UI | Open a job with an existing `webhook.site` callback URL, choose Edit, clear Webhook callback URL, save, and refresh Job Detail | Job saves successfully and Job Detail shows no callback URL |
| 0b | Job callback overrides system-wide default | Create two separate `webhook.site` sessions, set one as the system-wide Default Callback URL, then create a job with the second session URL and complete the job | Callback is delivered to the job-specific `webhook.site` URL instead of the system-wide default |
| 1 | HTTPS callback URL accepted on job create | `POST /jobs` with `"callback_url": "https://example.com/webhook"` | 200, job response echoes `callback_url` |
| 2 | HTTP callback URL rejected without confirmation | `POST /jobs` with `"callback_url": "http://example.com/webhook"` and no confirmation flag | 422, validation error mentions HTTPS or the insecure callback confirmation flag |
| 2a | HTTP callback URL accepted with confirmation | `POST /jobs` with `"callback_url": "http://example.com/webhook"` and `"allow_insecure_callback_url": true` | 200, job response echoes `callback_url` |
| 2b | Private callback target blocked when admin toggle is off | Configure a job or system callback to `http://callback.lab.local/hook` or `https://callback.lab.local/hook` while `Allow Private Callback IPs` is disabled, then trigger delivery | Callback delivery fails with the SSRF protection reason and no request reaches the private target |
| 2c | Private callback target allowed only when admin toggle is on | Enable `Allow Private Callback IPs`, configure a private lab callback target, then trigger delivery | Callback delivery reaches the private lab target after the admin toggle is enabled |
| 3 | Callback URL with embedded credentials rejected | `POST /jobs` with `"callback_url": "https://user:pass@example.com/hook"` | 422, validation error rejects URL credentials |
| 4 | Callback URL with no hostname rejected | `POST /jobs` with malformed HTTPS URL such as `"https:///path-only"` | 422 |
| 5 | Terminal-state callback delivered | Create a job with a `webhook.site` HTTPS URL, run job to completion, then inspect the received request in `webhook.site` | `webhook.site` receives the terminal-state payload and the job completes normally |
| 5d | Lifecycle callbacks are emitted for job create, start, and pause | Create a job with a `webhook.site` HTTPS URL, inspect the first request, start the job, inspect the next request, then pause the job and inspect the next request | `webhook.site` receives `JOB_CREATED`, `JOB_STARTED`, and `JOB_PAUSE_REQUESTED` in order, each with `event_at` and the persisted job status |
| 5e | Job detail actions emit lifecycle callbacks | Use a `webhook.site` HTTPS URL, verify a clean completed job, manually complete a paused job, generate a manifest, refresh chain of custody, confirm custody handoff, and archive the job | `webhook.site` receives `JOB_VERIFY_STARTED`, `JOB_COMPLETED_MANUALLY`, `MANIFEST_CREATED`, `COC_SNAPSHOT_STORED`, `COC_HANDOFF_CONFIRMED`, and `JOB_ARCHIVED` callbacks as each action persists |
| 5ea | Prepare Eject emits the attached-drive callback | Create a job with a `webhook.site` HTTPS URL, complete or fail the job while its drive assignment remains unreleased, open the related drive, click `Prepare Eject`, then inspect the next request and the audit row | `webhook.site` receives `DRIVE_EJECT_PREPARED` with `drive_id`, `flush_ok`, and `unmount_ok` in `event_details`, and the corresponding eject audit row is linked to the same job |
| 5f | Restart reconciliation emits a callback | Start a job with a `webhook.site` HTTPS URL, stop ECUBE before the job finishes, restart ECUBE, and inspect the next webhook request | The restarted system reconciles the job to `FAILED` and `webhook.site` receives a `JOB_RECONCILED` callback with reconciliation details |
| 5b | Signed callback includes HMAC header when configured | Configure a webhook signing secret, complete a job against a `webhook.site` URL, then inspect the raw request in `webhook.site` | `webhook.site` shows `X-ECUBE-Signature: sha256=...` and the value validates against the raw JSON request body |
| 5c | Callback delivery honors configured outbound proxy | Configure an outbound callback proxy that records requests, complete a job against a `webhook.site` URL, and inspect proxy logs plus the `webhook.site` request | Proxy observes the outbound callback attempt and `webhook.site` still receives the callback |
| 5a | Partial-success callback is distinguishable | Create a job with a `webhook.site` HTTPS URL, finish with one or more failed or timed-out files, then inspect the received request | `webhook.site` shows `event: JOB_COMPLETED` together with `completion_result: partial_success` and nonzero `files_failed` or `files_timed_out` |
| 6 | Callback delivery audit trail | After terminal-state delivery, query `GET /audit?action=CALLBACK_SENT` | Audit entry records delivery result without leaking secret material |

### 12.7 Error Handling

| # | Test | Expected |
|---|------|----------|
| 1 | `GET /jobs/99999` | 404, `NOT_FOUND` |
| 2 | `GET /jobs/99999/files` | 404, `NOT_FOUND` |
| 3 | `DELETE /shares/99999` | 404, `NOT_FOUND` |
| 3b | Delete a share whose DB status is stale but whose OS mount is still active | Mark a share `UNMOUNTED` in the DB while leaving the real mount active, then `DELETE /shares/{share_id}` | 204, the share record is removed, and the host mount is no longer present |
| 3c | Delete a share when the live mount-state probe is indeterminate | Force the mount check to time out or error while the host mount is still active, then `DELETE /shares/{share_id}` | 204, ECUBE still attempts OS unmount, and the host mount is no longer present unless the unmount itself fails |
| 3a | Legacy share-management endpoint path is rejected | `POST /mounts` or `DELETE /mounts/99999` | 404 `NOT_FOUND` or 405 `Method Not Allowed`, and no share data is created, deleted, or modified |
| 4 | Start an already-running job | 409, `CONFLICT` |
| 5 | Pause a running job | 200, job status transitions to `PAUSING` |
| 6 | Start a job while it is `PAUSING` | 409, `CONFLICT` |
| 7 | All error responses | JSON body includes `code`, `message`, and `trace_id` |
| 6 | `POST /drives/999/format` with `{"filesystem_type": "ext4"}` | 404, `NOT_FOUND` |
| 7 | `POST /drives/{drive_id}/format` with `{"filesystem_type": "ntfs"}` | 422, validation error |
| 8 | `POST /drives/{drive_id}/format` with empty body | 422 |

### 12.8 User Role Management

All user role management endpoints require the `admin` role.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | List users (empty) | `GET /users` with admin token (no roles assigned yet) | 200, `{"users": []}` |
| 2 | Assign roles | `PUT /users/qa-processor/roles` with `{"roles": ["processor", "auditor"]}` | 200, returns username and sorted roles |
| 3 | Get roles | `GET /users/qa-processor/roles` after assignment | 200, `{"username": "qa-processor", "roles": ["auditor", "processor"]}` |
| 4 | List users after assignment | `GET /users` after assigning roles | 200, user appears in list with correct roles |
| 5 | Replace roles | `PUT /users/qa-processor/roles` with `{"roles": ["manager"]}` | 200, only `["manager"]` returned; old roles removed |
| 6 | Deduplicate roles | `PUT /users/qa-processor/roles` with `{"roles": ["admin", "admin", "processor"]}` | 200, deduplicated to `["admin", "processor"]` |
| 7 | Invalid role name | `PUT /users/qa-processor/roles` with `{"roles": ["superuser"]}` | 422, error message mentions `superuser` |
| 8 | Empty role list | `PUT /users/qa-processor/roles` with `{"roles": []}` | 422, at least one role required |
| 9 | Remove roles | `DELETE /users/qa-processor/roles` | 200, `{"username": "qa-processor", "roles": []}` |
| 10 | Get roles after removal | `GET /users/qa-processor/roles` after DELETE | 200, `{"roles": []}` |
| 11 | Get roles for unknown user | `GET /users/nonexistent/roles` | 200, `{"username": "nonexistent", "roles": []}` |
| 12 | Processor cannot list users | `GET /users` with processor token | 403, `FORBIDDEN` |
| 13 | Processor cannot set roles | `PUT /users/x/roles` with processor token | 403, `FORBIDDEN` |
| 14 | Processor cannot delete roles | `DELETE /users/x/roles` with processor token | 403, `FORBIDDEN` |
| 15 | Unauthenticated access | `GET /users` without Authorization header | 401, `UNAUTHORIZED` |
| 16 | ROLE_ASSIGNED audit log | `GET /audit?action=ROLE_ASSIGNED` after assigning roles | Audit entry with actor, target user, and roles |
| 17 | ROLE_REMOVED audit log | `GET /audit?action=ROLE_REMOVED` after removing roles | Audit entry with actor and target user |
| 18 | DB roles override groups | Assign `["manager"]` to `qa-processor` via `PUT`, then login as `qa-processor` | JWT `roles` is `["manager"]`, not `["processor"]` from OS groups |
| 19 | Fallback to group roles | `DELETE /users/qa-processor/roles`, then login as `qa-processor` | JWT `roles` falls back to OS group mapping (`["processor"]`) |

### 12.9 OS User & Group Management

All OS user and group management endpoints require the `admin` role and are only available when `role_resolver = "local"`.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Create group | `POST /admin/os-groups` with `{"name": "ecube-testers"}` | 201, returns name, gid, members |
| 2 | Create group without prefix | `POST /admin/os-groups` with `{"name": "testers"}` | 422, group name must start with `ecube-` |
| 3 | List groups | `GET /admin/os-groups` | 200, only `ecube-*` groups listed |
| 4 | Delete group | `DELETE /admin/os-groups/ecube-testers` | 200 |
| 5 | Delete group without prefix | `DELETE /admin/os-groups/somegroup` | 422, group name must start with `ecube-` |
| 6 | Create new user | `POST /admin/os-users` with username, password, roles | 201, returns username, uid, gid, home, shell, groups |
| 7 | Create user — existing ECUBE mapping | `POST /admin/os-users` with username that already has DB roles | 409, Conflict |
| 8 | Create user — existing OS/directory account (step 1) | `POST /admin/os-users` with username+roles and no `confirm_existing_os_user` | 200, `status: "confirmation_required"` |
| 9 | Create user — existing OS/directory account (confirm) | `POST /admin/os-users` with `confirm_existing_os_user: true` | 200, `status: "synced_existing_user"` |
| 10 | Create user — existing OS/directory account (cancel) | `POST /admin/os-users` with `confirm_existing_os_user: false` | 200, `status: "canceled"` |
| 11 | Create user — reserved name | `POST /admin/os-users` with `{"username": "root", ...}` | 422, reserved username |
| 12 | Create user — empty password (new user path) | `POST /admin/os-users` with `{"password": "", ...}` | 422 |
| 13 | Create user — password with newline | `POST /admin/os-users` with password containing `\n` | 422, unsafe characters |
| 14 | Create user — password with colon | `POST /admin/os-users` with password containing `:` | 422, unsafe characters |
| 15 | Create user — invalid group | `POST /admin/os-users` with non-existent group in groups list | 422, group does not exist |
| 16 | Create user — no roles | `POST /admin/os-users` with empty/omitted roles | 422, at least one role required |
| 17 | List users | `GET /admin/os-users` | 200, includes users in `ecube-*` groups and users with DB role assignments |
| 18 | List users — directory-backed role-only account | Assign DB roles for a directory user that is not in OS enumeration, then `GET /admin/os-users` | 200, user appears with placeholder host fields (`uid=-1`, `gid=-1`) |
| 19 | Reset password | `PUT /admin/os-users/{username}/password` with `{"password": "NewPass!"}` | 200 |
| 20 | Reset password — non-ECUBE user | `PUT /admin/os-users/postgres/password` | 422, user is not ECUBE-managed |
| 21 | Replace groups | `PUT /admin/os-users/{username}/groups` with `{"groups": ["ecube-admins"]}` | 200, updated group list; non-`ecube-*` groups preserved |
| 22 | Replace groups — empty list | `PUT /admin/os-users/{username}/groups` with `{"groups": []}` | 422, at least one `ecube-*` group required |
| 23 | Replace groups — non-ecube name | `PUT /admin/os-users/{username}/groups` with `{"groups": ["docker"]}` | 422, group does not start with `ecube-` |
| 24 | Append groups | `POST /admin/os-users/{username}/groups` with `{"groups": ["ecube-managers"]}` | 200, updated group list |
| 25 | Modify groups — non-ECUBE user | `PUT /admin/os-users/www-data/groups` | 422, user is not ECUBE-managed |
| 26 | Delete user | `DELETE /admin/os-users/{username}` | 200, user and DB roles removed |
| 27 | Delete user — non-ECUBE user | `DELETE /admin/os-users/daemon` | 422, user is not ECUBE-managed |
| 28 | Delete user — not found | `DELETE /admin/os-users/nonexistent` | 404 |
| 29 | Processor cannot access OS endpoints | `GET /admin/os-users` with processor token | 403, FORBIDDEN |
| 30 | Non-local mode returns 404 | All `/admin/os-*` endpoints when `role_resolver != "local"` | 404, Not Found |
| 31 | OS_USER_CREATED audit log | `GET /audit?action=OS_USER_CREATED` after creating user | Audit entry with actor and username |
| 32 | OS_USER_CREATE_CONFIRMATION_REQUIRED audit log | `GET /audit?action=OS_USER_CREATE_CONFIRMATION_REQUIRED` after existing-user step 1 | Audit entry with actor and target username |
| 33 | OS_USER_CREATE_CANCELED audit log | `GET /audit?action=OS_USER_CREATE_CANCELED` after cancel path | Audit entry with actor and target username |
| 34 | OS_USER_SYNCED_EXISTING audit log | `GET /audit?action=OS_USER_SYNCED_EXISTING` after confirm path | Audit entry with actor and target username |
| 35 | OS_USER_DELETED audit log | `GET /audit?action=OS_USER_DELETED` after deleting user | Audit entry with actor and username |
| 36 | OS_PASSWORD_RESET audit log | `GET /audit?action=OS_PASSWORD_RESET` after resetting password | Audit entry (no password in details) |
| 37 | OS_GROUP_CREATED audit log | `GET /audit?action=OS_GROUP_CREATED` after creating group | Audit entry with group name |
| 38 | OS_GROUP_DELETED audit log | `GET /audit?action=OS_GROUP_DELETED` after deleting group | Audit entry with group name |

### 12.9.1 UI Validation Checklist — Create User Modal Flow

Use this checklist to validate frontend behavior in the `Users` page for manual QA runs.

| # | UI Check | Steps | Expected |
|---|----------|-------|----------|
| 1 | Existing user shows confirmation prompt | In `Users` -> `Create User`, enter username that exists in OS/directory, select roles, click `Create` | Create dialog closes and existing-user confirmation dialog appears |
| 2 | Existing user confirm path | From confirmation dialog click confirm (`Add to ECUBE`) | Confirmation dialog closes, user is linked to ECUBE roles, no password dialog appears |
| 3 | Existing user cancel path | From confirmation dialog click `Cancel` | Dialog closes, returns to Users page (no create dialog reopened) |
| 4 | New user opens password dialog | In `Create User`, enter brand-new username + roles and click `Create` | Password dialog appears (with password + confirm-password fields) |
| 5 | Password mismatch validation | In password dialog enter different values in password and confirm fields | Inline mismatch message appears and submit remains disabled |
| 6 | Show/hide password toggle | In password dialog click show/hide control | Password field visibility toggles between masked and plain text |
| 7 | New user completion | Enter matching password/confirm values and submit | Dialog closes and newly created user appears in Users list with expected roles |
| 8 | Directory-backed visibility | Link a directory-backed user with DB roles and refresh Users page | User is visible in list even if host-level fields are placeholders |

### 12.9.2 Demo Mode Rollout Validation Checklist

Use this checklist after running `install.sh --demo` on a normal installation.

| # | Demo Check | Steps | Expected |
|---|------------|-------|----------|
| 1 | Public login guidance is shown without password disclosure | Run `install.sh --demo`, then open the login page | The login screen displays the public-safe message plus username, label, and description fields. |
| 2 | Shared demo password supports managed self-serve access | Inspect the login panel and browser network response for the public auth config | The public payload includes the shared demo password, and the login form prefills the password input for demo sign-in; per-account passwords, internal paths, and private bootstrap-only fields remain hidden |
| 3 | Demo password changes are blocked in UI | Sign in as admin and open the Users page for a shared demo account | Reset password action is hidden or unavailable for the demo account |
| 4 | Direct API reset is blocked | Attempt password reset for a configured demo account through the admin API | 403 response with sanitized message; no internal details leaked |
| 5 | Demo seed is repeatable | Run the seed command twice against the same metadata file | Demo users and role mappings return to the same known-good state without duplicate role assignments or seeded jobs |
| 6 | Demo reset removes only seeded state | Run the reset command against the seeded metadata file | Demo-seeded role assignments and seeded jobs are removed, but the metadata file itself is left in place |
| 7 | Installer uses colocated metadata and generates a password when blank | Place `demo-metadata.json` beside `install.sh` with `demo_config.shared_password` blank, run `install.sh --demo`, then inspect the install root and installer summary | The install writes `DEMO_MODE=true`, generates and prints a strong demo password, stores it in the installed metadata, seeds from that metadata file, and does not create a separate `demo-data` directory or generated sample content |
| 8 | Runtime default demo password follows Password Policy when unset | Enable demo mode with `DEMO_SHARED_PASSWORD` unset, verify demo sign-in works, change Password Policy settings, restart ECUBE, then retry demo sign-in using the updated effective password from demo configuration | The restarted service accepts a password that matches the updated policy for the demo accounts, and the login page continues to prefill the password field without displaying the raw value |
| 9 | Demo setup succeeds when the setup account is already the demo admin | Enable demo mode, complete setup through the wizard using the configured demo admin account, then inspect `/etc/passwd`, `/etc/group`, and the login page | Setup completes without the generic demo-seeding failure banner, the remaining configured demo users are created, and the login page continues to show demo guidance with managed password prefill behavior without requiring a restart or retry |
| 10 | Audit trail exists | Query audit logs for demo bootstrap and denied password actions | Audit entries exist for seed, reset, and authorization denial events |
| 11 | No sample content is staged automatically | Review the install root and demo metadata after `install.sh --demo` | Demo bootstrap affects demo accounts, login guidance, and role state only; it does not stage sample projects, files, USB state, or network mounts |

### 12.10 Admin Log Viewing API

Log viewing and log listing require the `admin` or `manager` role. Raw log download remains `admin` only.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | View logs — unauthenticated | `GET /admin/logs/view` without token | 401, `UNAUTHORIZED` |
| 2 | View logs — manager allowed | `GET /admin/logs/view` with manager token | 200, redacted log payload returned |
| 2a | View logs — processor/auditor denied | `GET /admin/logs/view` with processor/auditor token | 403, `FORBIDDEN`; denied audit event recorded |
| 3 | View logs — unknown source | `GET /admin/logs/view?source=unknown` with admin token | 404, unknown log source |
| 4 | View logs — baseline response shape | `GET /admin/logs/view?source=app&limit=5&offset=0` | 200 with object fields: `source`, `fetched_at`, `file_modified_at`, `offset`, `limit`, `returned`, `has_more`, `lines` |
| 5 | View logs — source path redaction | Inspect `source.path` in successful response | Basename only (for example `app.log`), no absolute filesystem path |
| 6 | View logs — offset pagination | Create known numbered lines, call `GET /admin/logs/view?limit=5&offset=2` | Returns correct window from tail semantics, `returned <= limit` |
| 7 | View logs — reverse ordering | Compare `reverse=false` vs `reverse=true` on same query | Same selected window; line order is inverted when `reverse=true` |
| 8 | View logs — search filtering | `GET /admin/logs/view?search=error` | Only matching lines are returned (case-insensitive contains) |
| 9 | View logs — sensitive value redaction | Include tokens/passwords in source log lines, call view endpoint | Sensitive values replaced with redacted markers in `lines[].content` |
| 10 | View logs — success audit | `GET /audit?action=LOG_LINES_VIEWED` after successful view | Audit entry includes `source`, `limit`, `offset`, `returned`, `has_more`, and basename `log_file` |
| 11 | List logs — unauthenticated | `GET /admin/logs` without token | 401, `UNAUTHORIZED` |
| 12 | List logs — manager allowed | `GET /admin/logs` with manager token | 200, log file metadata returned |
| 12a | List logs — processor/auditor denied | `GET /admin/logs` with processor/auditor token | 403, `FORBIDDEN`; denied audit event recorded |
| 13 | List logs — response envelope | `GET /admin/logs` with admin token and file logging configured | 200 object with `log_files` array and `total_size`; no `log_directory` field in response |
| 14 | Download log — non-admin denied | `GET /admin/logs/app.log` with non-admin token | 403, `FORBIDDEN`; denied audit event recorded |
| 15 | Download log — path traversal blocked | `GET /admin/logs/../../../etc/passwd` | Rejected (400/404/422), no file disclosure |
| 16 | Download log — success audit | Download valid file as admin, then query audit | `LOG_FILE_DOWNLOADED` entry includes requested filename |

### 12.10.1 Runtime Configuration

Runtime configuration endpoints are admin-only.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Get configuration — admin | `GET /admin/configuration` with admin token | 200, response includes editable settings such as `log_level` and DB pool fields |
| 2 | Get configuration — non-admin denied | `GET /admin/configuration` with manager/processor/auditor token | 403, `FORBIDDEN` |
| 3 | Update runtime-only setting | `PUT /admin/configuration` with `{"log_level": "DEBUG"}` | 200, `status: "updated"`, `changed_settings` includes `log_level`, `restart_required` is `false` |
| 4 | Update restart-required setting | `PUT /admin/configuration` with `{"db_pool_recycle_seconds": 120}` | 200, `restart_required` is `true` and the response lists the restart-required setting |
| 5 | Reject empty update payload | `PUT /admin/configuration` with `{}` | 422 |
| 6 | Reject unwritable log file path | `PUT /admin/configuration` with `{"log_file": "/var/log/ecube/denied.log"}` when path is not writable | 422, message indicates the log file cannot be written |
| 7 | Configuration update audit trail | Update configuration, then query `GET /audit?action=CONFIGURATION_UPDATED` | Audit entry lists changed settings without leaking sensitive paths or secrets |
| 8 | Restart requires confirmation | `POST /admin/configuration/restart` with `{"confirm": false}` | 400 |
| 9 | Restart request accepted when confirmed | `POST /admin/configuration/restart` with `{"confirm": true}` | 200, `status: "restart_requested"`, `service: "ecube"` |
| 10 | Accept callback payload allowlist and mapping | `PUT /admin/configuration` with `{"callback_payload_fields": ["event", "project_id"], "callback_payload_field_map": {"type": "event", "project": "project_id"}}` | 200, changed settings include both callback payload fields |
| 11 | Reject invalid callback payload mapping | `PUT /admin/configuration` with `{"callback_payload_field_map": {"summary": "${unknown_field}"}}` | 422, validation error identifies the invalid mapping source field |

### 12.10.2 Help System

Run these checks when the tested build includes the in-app Help feature.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Help trigger is visible in authenticated shell | Sign in to the application and inspect the shell/header | A Help trigger is visible without navigating away from the current page |
| 2 | Help opens in-app | Activate the Help trigger from any primary page | Help opens in a modal or equivalent in-app panel |
| 3 | Help does not break current workflow context | Open Help while on Drives, Shares, Jobs, or Audit, then close it | Closing Help returns to the same page and preserved workflow context |
| 4 | Help content is curated and user-facing | Review Help content in the modal | Content is derived from the user manual and excludes installer-only or operator-only internals |
| 5 | Open full help document works | Use the Help modal action to open the full document if present | Full help content opens successfully and remains consistent with the in-app content |
| 6 | Missing help asset fails gracefully | Test a build with the Help asset intentionally missing or inaccessible | UI shows a non-fatal fallback state with retry or operator guidance instead of breaking the app shell |

### 12.11 First-Run Setup

Setup endpoints are unauthenticated during first-run.

If password-quality coverage was disabled earlier on the test machine, run `sudo pam-auth-update` before executing the initialize scenarios below so setup exercises the managed host PAM policy instead of a locally bypassed `common-password` stack.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Status — not initialized | `GET /setup/status` on fresh database | 200, `{"initialized": false}` |
| 2 | Initialize | Complete the setup wizard with matching admin password and confirmation values | 200, returns message, username, groups_created |
| 3 | Status — initialized | `GET /setup/status` after initialization | 200, `{"initialized": true}` |
| 4 | Re-initialize informational | `POST /setup/initialize` again | 200, status=`already_initialized` |
| 5 | Invalid username | `POST /setup/initialize` with uppercase or special chars | 422 |
| 6 | Empty password | `POST /setup/initialize` with `{"password": ""}` | 422 |
| 7 | Unsafe password chars | `POST /setup/initialize` with password containing newline or colon | 422, unsafe characters |
| 8 | Login as initialized admin | `POST /auth/token` with the admin credentials from step 2 | 200, JWT contains `admin` role |
| 9 | SYSTEM_INITIALIZED audit log | `GET /audit?action=SYSTEM_INITIALIZED` | Audit entry with actor |
| 10 | Initialize default proxy trust | `POST /setup/initialize` without `trust_proxy_headers` | 200, runtime `TRUST_PROXY_HEADERS=false` persisted |
| 11 | Initialize explicit proxy trust | `POST /setup/initialize` with `"trust_proxy_headers": true` | 200, runtime `TRUST_PROXY_HEADERS=true` persisted |
| 12 | Re-initialize does not mutate runtime flags | Call `POST /setup/initialize` after setup with a different `trust_proxy_headers` value | 200, status=`already_initialized`, runtime `TRUST_PROXY_HEADERS` remains unchanged |
| 13 | Runtime env target consistency | Validate running service env file target and setup persistence target are the same (`ECUBE_ENV_FILE`) | Runtime env file is updated, not a workspace-relative `.env` |
| 14 | Uninstall drop fails closed on invalid target | Run `install.sh --uninstall --drop-database` with missing/invalid/maintenance `DATABASE_URL` | Installer exits non-zero with explicit drop-target error; uninstall does not silently continue |
| 15 | Setup-required API redirect | While using a normal UI screen, trigger a backend response with status `503`, code `HTTP_503`, and message `Database is not configured yet. Complete setup first.` | The browser redirects to `/setup` and the operator is not left only with the generic server-error toast |
| 16 | Setup password confirmation mismatch | In the final setup wizard step, enter different values in the admin password and confirmation fields | The wizard shows a password-mismatch validation message and does not submit setup until the two values match |
| 17 | Docker Compose setup uses container PAM policy | Start `docker compose -f docker-compose.ecube.yml up -d --build`, open `/setup`, create a local admin password that satisfies the configured policy, and confirm the setup succeeds | Setup completes successfully, and `docker compose exec ecube-app grep -F 'password	requisite	pam_pwquality.so local_users_only' /etc/pam.d/common-password` shows the container-enforced password-quality stack |
| 18 | Docker Compose local password reset follows container policy | In a Compose deployment with demo mode or a local managed account enabled, trigger a password reset or demo-account reconciliation, then inspect `docker compose logs ecube-app` | The password operation succeeds without Cracklib dictionary-load errors, and logs do not show repeated `pam_chauthtok()` password-policy failures for policy-compliant values |

### 12.12 Chain-of-Custody Handoff

Chain-of-Custody (CoC) handoff ensures legal custody transfer of evidence is properly recorded and the job-scoped stored snapshot is refreshed after transfer.

#### 12.12.1 CoC Report Retrieval

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Retrieve stored CoC snapshot — archived job | `GET /jobs/{job_id}/chain-of-custody` for an archived job that already has a stored snapshot | 200, response contains the stored snapshot and snapshot metadata |
| 2 | Retrieve stored CoC snapshot — active job | `GET /jobs/{job_id}/chain-of-custody` for a non-archived job that already has a stored snapshot | 200, response contains the stored snapshot and does not regenerate it |
| 3 | CoC read — missing stored snapshot | `GET /jobs/{job_id}/chain-of-custody` for a non-archived job with no stored snapshot yet | 404, message explains that the report must be refreshed first |
| 4 | CoC read — processor allowed | `GET /jobs/{job_id}/chain-of-custody` with processor token | 200 when a stored snapshot exists; otherwise 404 with refresh guidance |
| 5 | CoC read — unauthenticated denied | `GET /jobs/{job_id}/chain-of-custody` without token | 401, `UNAUTHORIZED` |
| 6 | CoC snapshot fields | Inspect any stored-snapshot response | `snapshot_stored_at`, `snapshot_updated_at`, `snapshot_stored_by`, `reports[]`, and manifest/custody fields are present; `drive_sn` shows the parsed hardware serial when available and is blank when unavailable |
| 7 | CoC events include lifecycle | Inspect `chain_of_custody_events` in a stored report for a completed job | Events include `DRIVE_INITIALIZED`, `JOB_CREATED`, `JOB_STARTED`, `JOB_COMPLETED`, `DRIVE_EJECT_PREPARED`, and `COC_HANDOFF_CONFIRMED` when applicable |
| 8 | CoC manifest summary | Inspect `manifest_summary` in the stored report | Array of objects with `job_id`, `evidence_number`, `processor_notes`, `total_files`, `total_bytes`, and `manifest_count` |
| 9 | CoC — delivery_time absence (no handoff) | Complete a job and store a snapshot before handoff | `chain_of_custody_events` do not contain `COC_HANDOFF_CONFIRMED`; `custody_complete` is `false` |
| 10 | CoC refresh — valid | `POST /jobs/{job_id}/chain-of-custody/refresh` with admin or manager token for a non-archived job with assignments | 200, response contains the refreshed stored snapshot and updated snapshot metadata |
| 11 | CoC refresh — auditor denied | `POST /jobs/{job_id}/chain-of-custody/refresh` with auditor token | 403, `FORBIDDEN` |
| 12 | CoC refresh — archived job denied | `POST /jobs/{job_id}/chain-of-custody/refresh` for an archived job | 409, archived jobs can only return the last stored snapshot |

#### 12.12.2 CoC Handoff Confirmation

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Confirm handoff — valid | `POST /jobs/{job_id}/chain-of-custody/handoff` with drive_id, possessor, delivery_time (UTC ISO), received_by, receipt_ref | 200, response includes all submitted fields + server-generated `event_id`, and the snapshot is refreshed afterward |
| 2 | Confirm handoff — possessor required | `POST /jobs/{job_id}/chain-of-custody/handoff` with missing `possessor` | 422, validation error |
| 3 | Confirm handoff — delivery_time required | `POST /jobs/{job_id}/chain-of-custody/handoff` with missing `delivery_time` | 422, validation error |
| 4 | Confirm handoff — UTC only | `POST /jobs/{job_id}/chain-of-custody/handoff` with `delivery_time: "2026-04-12T14:00:00+05:00"` (non-UTC) | 422, must be UTC timezone |
| 5 | Confirm handoff — drive_id required | `POST /jobs/{job_id}/chain-of-custody/handoff` with missing `drive_id` | 422, validation error |
| 6 | Confirm handoff — idempotent | Submit same handoff twice with identical (drive_id, possessor, delivery_time, receipt_ref, project_id) | Both return 200 with same `event_id`; only one `COC_HANDOFF_CONFIRMED` audit entry. Idempotency is scoped to the resolved `project_id` — a prior-project handoff on the same drive does not match. |
| 7 | Confirm handoff — project_id mismatch | `POST /jobs/{job_id}/chain-of-custody/handoff` with `project_id` that differs from the job project | 409, `CONFLICT` |
| 8 | Confirm handoff — drive not assigned | `POST /jobs/{job_id}/chain-of-custody/handoff` for a drive that is not assigned to the job | 409, `CONFLICT` |
| 9 | Confirm handoff — processor denied | `POST /jobs/{job_id}/chain-of-custody/handoff` with processor token | 403, `FORBIDDEN` |
| 10 | Confirm handoff — auditor denied | `POST /jobs/{job_id}/chain-of-custody/handoff` with auditor token | 403, `FORBIDDEN` |
| 11 | Audit trail — COC_HANDOFF_CONFIRMED | Query `GET /audit?action=COC_HANDOFF_CONFIRMED` after handoff | Entry includes drive_id, project_id, possessor, delivery_time (ISO), received_by, receipt_ref, actor |
| 12 | UI — delivery time local-to-UTC conversion | In the Confirm Custody Handoff panel, enter a delivery time (browser local timezone); submit the handoff | Submitted `delivery_time` in the API request body is in UTC ISO 8601; stored audit event reflects the UTC equivalent of the local time entered |
| 13 | Handoff refresh leaves `drive_sn` blank when serial is unavailable | Confirm handoff for a drive whose trusted identity has no serial component, then inspect the refreshed job CoC snapshot and the `COC_HANDOFF_CONFIRMED` audit details | Both the stored snapshot and the audit event show `drive_sn: ""` |

#### 12.12.3 Drive Availability and Stored Snapshot Behavior After Handoff

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Drive state post-handoff after prepare-eject | Initialize drive (state → IN_USE), run prepare-eject (state → AVAILABLE), confirm handoff | Drive remains `current_state: AVAILABLE` |
| 2 | Drive state post-handoff without prepare-eject | Initialize drive (state → IN_USE), confirm handoff directly | Drive remains `current_state: IN_USE` |
| 3 | Drive remains reportable by drive ID | Confirm handoff, then load CoC filtered by `drive_id` | 200, report still returns that drive |
| 4 | Drive remains reportable by serial number | Confirm handoff, then load CoC filtered by `drive_sn` | 200, report still returns that drive |
| 5 | Drive remains included in project selector results | Confirm handoff, then load CoC filtered by `project_id` | Report still includes the handed-off drive |
| 6 | Archived job retains stored CoC snapshot | Archive a job after storing a snapshot, then call `GET /jobs/{job_id}/chain-of-custody` | 200, last stored snapshot remains available for review |
| 7 | Archived job cannot refresh CoC snapshot | Call `POST /jobs/{job_id}/chain-of-custody/refresh` after job archival | 409, archived jobs can only return the last stored snapshot |
| 8 | Archived snapshot remains exportable | Open the archived job CoC dialog and use print or export | Stored snapshot remains printable and downloadable |
| 9 | Handoff idempotency preserves drive state | Call handoff endpoint twice with same contract (drive_id, possessor, delivery_time, receipt_ref) | Both succeed; drive state is unchanged and no duplicate operations occur |

#### 12.12.4 UI: Job Detail CoC Workflow

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | CoC dialog accessible after job completion | Complete a job, open Job Detail, click `Chain of Custody` | CoC dialog opens from Job Detail |
| 2 | Missing snapshot state is clear | Open CoC for a non-archived job with no stored snapshot yet | Dialog shows no stored snapshot message and a refresh hint for admin/manager users |
| 3 | Snapshot status is visible | Open CoC after a snapshot has been stored | Dialog shows a `Generated At` timestamp sourced from the stored snapshot metadata |
| 4 | Refresh stores a new snapshot while custody is pending | Open CoC as admin or manager for a non-archived job whose loaded report still has `custody_complete = false`, then click `Refresh` | Dialog reloads with the refreshed snapshot and a success message |
| 5 | Completed custody hides refresh | Open CoC as admin or manager for a non-archived job whose loaded report shows `custody_complete = true` for all reports | The `Refresh` control is not shown |
| 6 | CoC export actions use stored snapshot | Open CoC and inspect the toolbar | `Print CoC`, `Export CoC CSV`, and `Export JSON` operate on the loaded stored snapshot |
| 7 | CoC CSV export contains custody-event rows | Load a stored snapshot and click `Export CoC CSV` | Download filename matches `chain-of-custody-job-*.csv`; rows include drive serial, manufacturer, model, timestamp, actor, action, event type, and JSON details, and drives without a parsed serial export an empty serial field |
| 8 | CoC print layout isolates the report | Load a stored snapshot, trigger print preview, and inspect the rendered page | Print view shows only the formatted CoC report cards from the dialog |
| 9 | CoC prefill handoff form | Click `Prefill Handoff` on a CoC report as admin or manager | Handoff form populates with drive_id, project_id, and evidence value from the report/job |
| 10 | Handoff confirmation warning modal appears | After filling handoff form and clicking `Confirm Handoff` | Modal appears with text explaining the handoff will be recorded in ECUBE and the stored CoC snapshot will be refreshed |
| 11 | Handoff warning shows confirmation buttons | Inspect warning modal | Two buttons: `Record custody handoff` and `Cancel` |
| 12 | Cancel handoff from modal | Click `Cancel` in warning modal | Modal closes, form state preserved, no handoff submitted |
| 13 | Confirm handoff from modal | Click `Record custody handoff` in warning modal | Modal closes, handoff submits, status message appears, and the stored snapshot reloads |
| 14 | Auditor sees read-only CoC actions | Open CoC as auditor | Print/export actions are visible; refresh and handoff controls are hidden |
| 15 | Handoff form validation | Submit handoff form with missing possessor or delivery_time | Inline validation error shown (form not submitted) |
| 16 | Archived job CoC stays readable | Open an archived job in Job Detail and click `Chain of Custody` | Stored snapshot opens in read-only mode and remains exportable |
| 17 | Manual handoff result | After successful prepare-eject + handoff, query drive state via API | Drive state remains `AVAILABLE` |

#### 12.12.5 Manual Test Data Setup (SQL)

This section provides SQL scripts to populate the database with realistic chain-of-custody test data, enabling manual QA testing of the CoC workflows without requiring a full copy sequence.

**Prerequisites:**
- Initialized ECUBE system with at least one admin user (`ecube_admin` in examples below)
- PostgreSQL database connection via `psql` or equivalent admin tool
- Audit log entries will be created by the SQL inserts directly (not via API)

**Scenario Summary:**
The following setup creates two projects with three USB drives each:
- Project `CASE-2026-001`: Two completed jobs (one with a recorded CoC handoff, one still active for additional handoff testing)
- Project `CASE-2026-002`: One completed job with no handoff recorded yet
- All drives in `IN_USE` state (already initialized), with job lifecycle and manifest records
- Full audit trail showing `DRIVE_INITIALIZED`, `JOB_CREATED`, `JOB_STARTED`, `JOB_COMPLETED`, and (for one drive) `COC_HANDOFF_CONFIRMED`

**Setup Script (PostgreSQL):**

```sql
-- ============================================================================
-- ECUBE Chain-of-Custody Test Data Setup
-- ============================================================================
-- This script populates test data for manual CoC testing.
-- Adjust project IDs, drive serial numbers, and timestamps as needed.
-- ============================================================================

BEGIN; -- Start transaction; ROLLBACK if errors encountered

-- ============================================================================
-- 1. Hub and Port Setup
-- ============================================================================

INSERT INTO usb_hubs (name, system_identifier, location_hint, vendor_id, product_id)
VALUES
  ('Test Hub 1', 'test-hub-001', 'Back rack left', '0x1234', '0x5678'),
  ('Test Hub 2', 'test-hub-002', 'Back rack right', '0xabcd', '0xef00')
ON CONFLICT (system_identifier) DO NOTHING;

-- Retrieve hub IDs for port insertion
WITH hub_mapping AS (
  SELECT id, system_identifier FROM usb_hubs WHERE system_identifier IN ('test-hub-001', 'test-hub-002')
)
INSERT INTO usb_ports (hub_id, port_number, system_path, friendly_label, enabled, vendor_id, product_id, speed)
SELECT h.id, port_num, sys_path, label, true, vendor, product, '480'
FROM (VALUES
  ('test-hub-001', 1, '1-1', 'Port 1A', '0xd000', '0x0001'),
  ('test-hub-001', 2, '1-2', 'Port 1B', '0xd000', '0x0002'),
  ('test-hub-001', 3, '1-3', 'Port 1C', '0xd000', '0x0003'),
  ('test-hub-002', 1, '4-1', 'Port 2A', '0xd001', '0x0004'),
  ('test-hub-002', 2, '4-2', 'Port 2B', '0xd001', '0x0005'),
  ('test-hub-002', 3, '4-3', 'Port 2C', '0xd001', '0x0006')
) AS v (hub_sys, port_num, sys_path, label, vendor, product)
JOIN hub_mapping h ON h.system_identifier = v.hub_sys
ON CONFLICT (system_path) DO NOTHING;

-- ============================================================================
-- 2. USB Drives Setup (3 per project, IN_USE state)
-- ============================================================================

WITH port_mapping AS (
  SELECT id, hub_id FROM usb_ports WHERE system_path IN ('1-1', '1-2', '1-3', '4-1', '4-2', '4-3')
)
INSERT INTO usb_drives (port_id, device_identifier, filesystem_path, capacity_bytes, encryption_status, filesystem_type, current_state, current_project_id, last_seen_at)
SELECT 
  (SELECT id FROM usb_ports WHERE system_path = sys_p ORDER BY id LIMIT 1),
  dev_id, fs_path, 16000000000, 'encrypted', 'exfat', 'IN_USE', proj_id, NOW()
FROM (VALUES
  ('1-1', 'coC-test-drive-001', '/dev/sdb', 'CASE-2026-001'),
  ('1-2', 'coC-test-drive-002', '/dev/sdc', 'CASE-2026-001'),
  ('1-3', 'coC-test-drive-003', '/dev/sdd', 'CASE-2026-001'),
  ('4-1', 'coC-test-drive-004', '/dev/sde', 'CASE-2026-002'),
  ('4-2', 'coC-test-drive-005', '/dev/sdf', 'CASE-2026-002'),
  ('4-3', 'coC-test-drive-006', '/dev/sdg', 'CASE-2026-002')
) AS v (sys_p, dev_id, fs_path, proj_id)
ON CONFLICT (device_identifier) DO NOTHING;

-- Note: these `device_identifier` values are synthetic fixture keys for repeatable QA setup.
-- Real discovered rows now store composite identifiers built from USB metadata.

-- ============================================================================
-- 3. Network Mount Setup (one test mount per project)
-- ============================================================================

INSERT INTO network_mounts (type, remote_path, local_mount_point, status, last_checked_at)
VALUES
  ('NFS', '192.168.1.10:/evidence/case-001', '/mnt/evidence-001', 'MOUNTED', NOW()),
  ('NFS', '192.168.1.10:/evidence/case-002', '/mnt/evidence-002', 'MOUNTED', NOW())
ON CONFLICT (local_mount_point) DO NOTHING;

-- ============================================================================
-- 4. Export Jobs Setup (2 per project, COMPLETED state)
-- ============================================================================

-- Note: retrieve drive IDs via SELECT * FROM usb_drives WHERE current_project_id = 'CASE-2026-001';
-- Then use those IDs in subsequent inserts.

INSERT INTO export_jobs (
  project_id, evidence_number, source_path, target_mount_path, status,
  total_bytes, copied_bytes, file_count, thread_count, max_file_retries,
  retry_delay_seconds, started_at, completed_at, created_by, started_by, client_ip, created_at
)
VALUES
  ('CASE-2026-001', 'EV-2026-001-A', '/mnt/evidence-001/data-batch-1', '/mnt/external-001/batch-1',
   'COMPLETED', 5000000000, 5000000000, 2500, 4, 3, 1, NOW() - INTERVAL '2 days 5 hours', NOW() - INTERVAL '2 days 3 hours',
   'ecube_admin', 'ecube_admin', '192.168.1.50', NOW() - INTERVAL '2 days 6 hours'),
  
  ('CASE-2026-001', 'EV-2026-001-B', '/mnt/evidence-001/data-batch-2', '/mnt/external-002/batch-2',
   'COMPLETED', 3500000000, 3500000000, 1800, 4, 3, 1, NOW() - INTERVAL '1 day 8 hours', NOW() - INTERVAL '1 day 6 hours',
   'ecube_admin', 'ecube_admin', '192.168.1.50', NOW() - INTERVAL '1 day 9 hours'),
  
  ('CASE-2026-002', 'EV-2026-002-A', '/mnt/evidence-002/data-batch-3', '/mnt/external-003/batch-3',
   'COMPLETED', 4200000000, 4200000000, 2100, 4, 3, 1, NOW() - INTERVAL '12 hours', NOW() - INTERVAL '10 hours',
   'ecube_admin', 'ecube_admin', '192.168.1.50', NOW() - INTERVAL '13 hours')
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 5. Export Files Setup (sample files per job)
-- ============================================================================

-- Get job IDs: SELECT id, project_id, evidence_number FROM export_jobs;
-- Then use in the following (example with assumed IDs 1, 2, 3):

INSERT INTO export_files (job_id, relative_path, size_bytes, checksum, status, error_message, retry_attempts)
SELECT j.id, f_path, f_size, f_hash, 'COMPLETED', NULL, 0
FROM export_jobs j
JOIN (VALUES
  (1, 'file-001.pdf', 105000000, 'sha256:aabbccdd11223344556677889900aabbccddee00112233445566778899'),
  (1, 'file-002.xlsx', 52000000, 'sha256:1122334455667788990011223344556677889900aabbccddee00112233'),
  (1, 'file-003.docx', 8500000, 'sha256:99887766554433221100aabbccddee00112233445566778899aabbccdd'),
  (2, 'batch2-file-001.zip', 75000000, 'sha256:11223344556677889900aabbccddee00112233445566778899aabbcc'),
  (2, 'batch2-file-002.jpg', 45000000, 'sha256:aabbccddee00112233445566778899aabbccddee0011223344556677'),
  (3, 'case2-001.tar.gz', 200000000, 'sha256:5566778899aabbccddee00112233445566778899aabbccddee0011'),
  (3, 'case2-002.iso', 150000000, 'sha256:ddee00112233445566778899aabbccddee00112233445566778899')
) AS v (job_id, f_path, f_size, f_hash) ON v.job_id = j.id
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 6. Manifests Setup (one per job)
-- ============================================================================

INSERT INTO manifests (job_id, manifest_path, format, created_at)
SELECT id, CONCAT('/manifests/job-', id, '-manifest.json'), 'JSON', NOW()
FROM export_jobs
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 7. Drive Assignments Setup (link drives to jobs)
-- ============================================================================

-- Assign the first drive from each project to its first job, second drive to second job
INSERT INTO drive_assignments (drive_id, job_id, assigned_at, released_at)
SELECT d.id, j.id, NOW() - INTERVAL '2 days', NOW() - INTERVAL '2 days'
FROM export_jobs j
JOIN usb_drives d ON j.project_id = d.current_project_id
WHERE j.project_id = 'CASE-2026-001'
LIMIT 2
ON CONFLICT DO NOTHING;

-- Assign third job's drive
INSERT INTO drive_assignments (drive_id, job_id, assigned_at, released_at)
SELECT d.id, j.id, NOW() - INTERVAL '12 hours', NOW() - INTERVAL '12 hours'
FROM export_jobs j
JOIN usb_drives d ON j.project_id = d.current_project_id
WHERE j.project_id = 'CASE-2026-002'
LIMIT 1
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 8. Audit Logs Setup (lifecycle events for CoC visibility)
-- ============================================================================

-- A single-row CTE resolves all drive/job IDs from their known unique
-- identifiers so that audit_logs.drive_id, audit_logs.job_id, and every
-- occurrence of those IDs inside the details JSONB are always consistent,
-- regardless of what other rows already exist in the database.
WITH ids AS (
  SELECT
    (SELECT id FROM usb_drives  WHERE device_identifier = 'coC-test-drive-001') AS d001,
    (SELECT id FROM usb_drives  WHERE device_identifier = 'coC-test-drive-002') AS d002,
    (SELECT id FROM usb_drives  WHERE device_identifier = 'coC-test-drive-004') AS d004,
    (SELECT id FROM export_jobs WHERE evidence_number   = 'EV-2026-001-A')      AS j001a,
    (SELECT id FROM export_jobs WHERE evidence_number   = 'EV-2026-001-B')      AS j001b,
    (SELECT id FROM export_jobs WHERE evidence_number   = 'EV-2026-002-A')      AS j002a
)
INSERT INTO audit_logs (timestamp, user, action, project_id, drive_id, job_id, details, client_ip)
SELECT evt_ts, 'ecube_admin', evt_action, proj_id, drive_id_col, job_id_col, evt_details, '192.168.1.50'
FROM ids
CROSS JOIN LATERAL (VALUES
  -- CASE-2026-001, Job 1 lifecycle (drive-001 / EV-2026-001-A)
  (NOW() - INTERVAL '2 days 6 hours', 'CASE-2026-001', 'DRIVE_INITIALIZED',
   ids.d001, NULL::INT,
   jsonb_build_object('drive_id', ids.d001, 'project_id', 'CASE-2026-001', 'state_before', 'AVAILABLE', 'state_after', 'IN_USE')),
  (NOW() - INTERVAL '2 days 6 hours', 'CASE-2026-001', 'JOB_CREATED',
   NULL::INT, ids.j001a,
   jsonb_build_object('job_id', ids.j001a, 'evidence_number', 'EV-2026-001-A', 'source_path', '/mnt/evidence-001/data-batch-1')),
  (NOW() - INTERVAL '2 days 5 hours', 'CASE-2026-001', 'JOB_STARTED',
   NULL::INT, ids.j001a,
   jsonb_build_object('job_id', ids.j001a, 'evidence_number', 'EV-2026-001-A', 'thread_count', 4)),
  (NOW() - INTERVAL '2 days 3 hours', 'CASE-2026-001', 'JOB_COMPLETED',
   NULL::INT, ids.j001a,
   jsonb_build_object('job_id', ids.j001a, 'evidence_number', 'EV-2026-001-A', 'total_bytes', 5000000000, 'file_count', 2500, 'duration_seconds', 7200)),

  -- CASE-2026-001, Job 2 lifecycle (drive-002 / EV-2026-001-B)
  (NOW() - INTERVAL '1 day 9 hours', 'CASE-2026-001', 'DRIVE_INITIALIZED',
   ids.d002, NULL::INT,
   jsonb_build_object('drive_id', ids.d002, 'project_id', 'CASE-2026-001', 'state_before', 'AVAILABLE', 'state_after', 'IN_USE')),
  (NOW() - INTERVAL '1 day 9 hours', 'CASE-2026-001', 'JOB_CREATED',
   NULL::INT, ids.j001b,
   jsonb_build_object('job_id', ids.j001b, 'evidence_number', 'EV-2026-001-B', 'source_path', '/mnt/evidence-001/data-batch-2')),
  (NOW() - INTERVAL '1 day 8 hours', 'CASE-2026-001', 'JOB_STARTED',
   NULL::INT, ids.j001b,
   jsonb_build_object('job_id', ids.j001b, 'evidence_number', 'EV-2026-001-B', 'thread_count', 4)),
  (NOW() - INTERVAL '1 day 6 hours', 'CASE-2026-001', 'JOB_COMPLETED',
   NULL::INT, ids.j001b,
   jsonb_build_object('job_id', ids.j001b, 'evidence_number', 'EV-2026-001-B', 'total_bytes', 3500000000, 'file_count', 1800, 'duration_seconds', 7200)),

  -- CASE-2026-001, CoC handoff recorded for drive-001
  (NOW() - INTERVAL '1 day', 'CASE-2026-001', 'COC_HANDOFF_CONFIRMED',
   ids.d001, NULL::INT,
   jsonb_build_object('drive_id', ids.d001, 'project_id', 'CASE-2026-001', 'possessor', 'Officer Smith',
                      'delivery_time', '2026-04-11T14:30:00Z', 'received_by', 'Evidence Custody', 'receipt_ref', 'RCP-2026-001')),

  -- CASE-2026-002, Job 3 lifecycle (drive-004 / EV-2026-002-A)
  (NOW() - INTERVAL '13 hours', 'CASE-2026-002', 'DRIVE_INITIALIZED',
   ids.d004, NULL::INT,
   jsonb_build_object('drive_id', ids.d004, 'project_id', 'CASE-2026-002', 'state_before', 'AVAILABLE', 'state_after', 'IN_USE')),
  (NOW() - INTERVAL '13 hours', 'CASE-2026-002', 'JOB_CREATED',
   NULL::INT, ids.j002a,
   jsonb_build_object('job_id', ids.j002a, 'evidence_number', 'EV-2026-002-A', 'source_path', '/mnt/evidence-002/data-batch-3')),
  (NOW() - INTERVAL '12 hours', 'CASE-2026-002', 'JOB_STARTED',
   NULL::INT, ids.j002a,
   jsonb_build_object('job_id', ids.j002a, 'evidence_number', 'EV-2026-002-A', 'thread_count', 4)),
  (NOW() - INTERVAL '10 hours', 'CASE-2026-002', 'JOB_COMPLETED',
   NULL::INT, ids.j002a,
   jsonb_build_object('job_id', ids.j002a, 'evidence_number', 'EV-2026-002-A', 'total_bytes', 4200000000, 'file_count', 2100, 'duration_seconds', 7200))
) AS v (evt_ts, proj_id, evt_action, drive_id_col, job_id_col, evt_details)
ON CONFLICT DO NOTHING;

-- ============================================================================
-- 9. Verify Setup
-- ============================================================================

SELECT 'Hubs created:' AS check_point;
SELECT COUNT(*) AS hub_count FROM usb_hubs WHERE system_identifier LIKE 'test-hub-%';

SELECT 'Ports created:' AS check_point;
SELECT COUNT(*) AS port_count FROM usb_ports WHERE system_path IN ('1-1', '1-2', '1-3', '4-1', '4-2', '4-3');

SELECT 'Drives with project bindings:' AS check_point;
SELECT current_project_id, current_state, COUNT(*) AS count FROM usb_drives WHERE current_project_id IN ('CASE-2026-001', 'CASE-2026-002') GROUP BY current_project_id, current_state;

SELECT 'Jobs COMPLETED:' AS check_point;
SELECT project_id, COUNT(*) AS job_count FROM export_jobs WHERE status = 'COMPLETED' GROUP BY project_id;

SELECT 'Audit entries by action:' AS check_point;
SELECT action, COUNT(*) AS count FROM audit_logs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002') GROUP BY action;

COMMIT;
```

#### Cleanup Script (PostgreSQL)

```sql
-- ============================================================================
-- ECUBE Test Data Cleanup
-- ============================================================================
-- Remove all test data in reverse dependency order (respecting FKs).
-- This script is idempotent and safe to run multiple times.
-- ============================================================================

BEGIN; -- Wrap in transaction for safety

-- Delete audit logs first (no dependents, but clears history)
DELETE FROM audit_logs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002');

-- Delete stored chain-of-custody snapshots (FK to jobs)
DELETE FROM job_chain_of_custody_snapshots WHERE job_id IN (
  SELECT id FROM export_jobs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002')
);

-- Delete drive assignments (FK to drives and jobs)
DELETE FROM drive_assignments WHERE job_id IN (
  SELECT id FROM export_jobs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002')
);

-- Delete manifests (FK to jobs)
DELETE FROM manifests WHERE job_id IN (
  SELECT id FROM export_jobs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002')
);

-- Delete export files (FK to jobs)
DELETE FROM export_files WHERE job_id IN (
  SELECT id FROM export_jobs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002')
);

-- Delete export jobs (FK to nothing, but cascades above)
DELETE FROM export_jobs WHERE project_id IN ('CASE-2026-001', 'CASE-2026-002');

-- Delete network mounts
DELETE FROM network_mounts WHERE local_mount_point LIKE '/mnt/evidence-%';

-- Delete USB drives (FK to ports)
DELETE FROM usb_drives WHERE current_project_id IN ('CASE-2026-001', 'CASE-2026-002');

-- Delete USB ports (FK to hubs)
DELETE FROM usb_ports WHERE system_path IN ('1-1', '1-2', '1-3', '4-1', '4-2', '4-3');

-- Delete USB hubs
DELETE FROM usb_hubs WHERE system_identifier LIKE 'test-hub-%';

-- Verify cleanup
SELECT 'Cleanup verification:' AS status;
SELECT 'Remaining CASE-2026 drives:', COUNT(*) FROM usb_drives WHERE current_project_id LIKE 'CASE-2026%';
SELECT 'Remaining test hubs:', COUNT(*) FROM usb_hubs WHERE system_identifier LIKE 'test-hub%';
SELECT 'Remaining test jobs:', COUNT(*) FROM export_jobs WHERE project_id LIKE 'CASE-2026%';

COMMIT;
```

**Manual Testing Workflow:**

1. **Run setup script:**
   ```bash
   psql -h localhost -U ecube_admin -d ecube < setup-coc-testdata.sql
   ```

2. **Verify population via API:**
  - `POST /jobs/{job_id}/chain-of-custody/refresh` — should return 200 and create the stored snapshot for an active job
  - `GET /jobs/{archived_job_id}/chain-of-custody` — should return 200 for an archived job that already has a stored snapshot
  - Inspect lifecycle events and snapshot metadata in the response

3. **Test CoC UI:**
   - Navigate to Audit view
  - Filter by project `CASE-2026-001` — verify the handoff-recorded drive remains visible
   - Filter by project `CASE-2026-002` — verify active drive is shown
  - Attempt handoff on active drive; verify modal appears and the handoff is recorded successfully

4. **Run cleanup script before next test run:**
   ```bash
   psql -h localhost -U ecube_admin -d ecube < cleanup-coc-testdata.sql
   ```

**Notes:**
- Adjust timestamps (`NOW() - INTERVAL`) to reflect your test timing preferences.
- Replace `192.168.1.50` with your actual QA machine IP if needed.
- The `ON CONFLICT DO NOTHING` clauses make the script idempotent; safe to re-run.
- For SQLite-based test suites, use equivalent SQL syntax or rely on the Python test fixtures in `tests/conftest.py`.



- The target database does not exist yet (PostgreSQL SQLSTATE `3D000`).
- The application role does not exist yet (PostgreSQL SQLSTATE `28000`).
- The database is reachable but the schema has not been migrated (e.g. `user_roles` table missing).

Only a truly unreachable server (connection refused, timeout, network failure) triggers the fail-closed 503.  Transient query errors (e.g. permission denied on the `user_roles` table) on a reachable database also fail closed — they are **not** treated as initial setup.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | System info — Linux host defaults | `GET /setup/database/system-info` before setup | 200, `{"in_docker": false, "suggested_db_host": "localhost"}` |
| 2 | Provision status — pre-init public | `GET /setup/database/provision-status` before any admin exists | 200, `{"provisioned": false, "configured": false, "schema_incomplete": false, "resources_missing": false, "warning_message": null}` |
| 3 | Provision status — post-init requires admin | `GET /setup/database/provision-status` without token after setup | 401 |
| 4 | Provision status — state unknown | Stop PostgreSQL, `GET /setup/database/provision-status` during initial setup | 503, cannot determine provisioning state |
| 5 | Test connection — success | `POST /setup/database/test-connection` with valid PostgreSQL credentials | 200, `{"status": "ok", "server_version": "..."}` |
| 6 | Test connection — bad host | `POST /setup/database/test-connection` with unreachable host | 400, connection error |
| 7 | Test connection — SSRF host | `POST /setup/database/test-connection` with `"host": "http://evil.com"` | 422, invalid host |
| 8 | Test connection — port out of range | `POST /setup/database/test-connection` with `"port": 99999` | 422 |
| 9 | Provision — success | `POST /setup/database/provision` with valid credentials | 200, returns database, user, migrations_applied |
| 10 | Provision — bad admin credentials | `POST /setup/database/provision` with wrong admin password | 400, connection error |
| 11 | Provision — invalid database name | `POST /setup/database/provision` with `"app_database": "drop;--"` | 422, invalid identifier |
| 12 | Status — connected | `GET /setup/database/status` with admin token | 200, `connected: true`, migration info |
| 13 | Status — requires auth | `GET /setup/database/status` without token | 401 |
| 14 | Status — requires admin | `GET /setup/database/status` with processor token | 403 |
| 15 | Settings update — success | `PUT /setup/database/settings` with valid partial update | 200, `{"status": "updated", ...}` |
| 16 | Settings update — bad connection | `PUT /setup/database/settings` with unreachable host | 400, connection test failed |
| 17 | Settings update — empty body | `PUT /setup/database/settings` with `{}` | 422, at least one field required |
| 18 | Settings update — requires admin | `PUT /setup/database/settings` with processor token | 403 |
| 19 | Auth after setup — test-connection | `POST /setup/database/test-connection` without token (after admin exists) | 401 |
| 20 | Auth after setup — provision | `POST /setup/database/provision` without token (after admin exists) | 401 |
| 21 | Password redaction | `POST /setup/database/provision` and check response | No password in response body |
| 22 | Re-provision blocked | `POST /setup/database/provision` after successful provisioning (no `force`) | 409, already provisioned |
| 23 | Force re-provision (admin) | `POST /setup/database/provision` with `"force": true` and admin token after successful provisioning | 200, returns database, user, migrations_applied |
| 24 | Force rejected unauthenticated | `POST /setup/database/provision` with `"force": true` during initial setup (no admin exists) | 403, force requires admin |
| 25 | Fail-closed — DB unreachable, no JWT | Stop PostgreSQL, `POST /setup/database/test-connection` without token | 503, database unavailable message |
| 26 | Fail-closed — DB unreachable, admin JWT | Stop PostgreSQL, `POST /setup/database/test-connection` with valid admin token | Request proceeds (not blocked by 503) |
| 27 | Fail-closed — provision state unknown | Stop PostgreSQL, `POST /setup/database/provision` without `"force": true` | 503, cannot determine provisioning state |
| 28 | Force bypasses state check | Stop PostgreSQL, `POST /setup/database/provision` with `"force": true` and admin token | Proceeds to provisioning (no 503 from state check) |
| 29 | Unmigrated DB treated as initial setup | Drop `user_roles` table (or use a fresh empty database), `POST /setup/database/test-connection` without token | 200, request allowed (not 503) |
| 30 | Fresh install — DB/role missing | With PostgreSQL running but the application database or role not yet created, `POST /setup/database/provision` without `force` | 200, provisioning proceeds (not 503) |
| 31 | Fail-closed — OperationalError on reachable DB | Revoke SELECT on `user_roles` (or simulate permission denied), `POST /setup/database/test-connection` without token | 503, does NOT grant unauthenticated access |
| 32 | Fail-closed — unexpected error | Trigger an unexpected exception from admin-check (e.g. coding bug), `POST /setup/database/test-connection` without token | 503, does NOT grant unauthenticated access |
| 33 | Provision — migration failure | `POST /setup/database/provision` with valid credentials but a broken Alembic migration (e.g. conflicting schema) | 500, "migration failed" message; `.env` not updated, engine not swapped |
| 34 | Provision — .env write failure | `POST /setup/database/provision` after making `.env` read-only (or disk full) | 500, "failed to persist" message; engine not swapped |
| 35 | Provision — engine reinit failure | `POST /setup/database/provision` while another reinit is in progress (lock contention) | 500, "engine could not be switched" message; `.env` already written |
| 36 | Setup wizard warning — configured incomplete schema | Start ECUBE with `DATABASE_URL` pointing at a database that exists but has no `alembic_version` row (or an incomplete schema), open `/setup`, and advance to the provisioning step | The wizard shows a dedicated warning explaining that the current schema is incomplete and may cause application errors until Alembic migrations complete successfully |
| 37 | Setup wizard warning — configured database resources missing | Start ECUBE with `DATABASE_URL` pointing at an application database or role that does not exist yet, open `/setup`, and advance to the provisioning step | The wizard shows a dedicated warning explaining that database provisioning is incomplete and must be completed before continuing |
| 38 | Login route blocked before setup completion | Start ECUBE with setup incomplete, then open `/login?expired=1` in the browser with demo mode enabled or disabled | The browser is redirected to `/setup` and the login screen does not render until setup is complete |

### 12.14 Startup State Reconciliation

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Running job failed after restart | Create a job, start it, restart the service while RUNNING | Job status is `FAILED`, `completed_at` is set, audit log contains `JOB_RECONCILED` with `reason: "interrupted by restart"` |
| 2 | Verifying job failed after restart | Start a job, let it reach VERIFYING, restart the service | Job status is `FAILED`, audit log contains `JOB_RECONCILED` with `old_status: "VERIFYING"` |
| 3 | Pending job not affected | Create a job (PENDING), restart the service | Job remains `PENDING`, no `JOB_RECONCILED` audit entry for this job |
| 4 | Completed job not affected | Complete a job, restart the service | Job remains `COMPLETED`, no `JOB_RECONCILED` audit entry |
| 5 | Stale mount corrected | Add and mount a network share, unmount it at OS level (`sudo umount`), restart the service | Mount status is `UNMOUNTED`, audit log contains `MOUNT_RECONCILED` |
| 6 | Active mount preserved | Add and mount a network share (leave it mounted), restart the service | Mount status remains `MOUNTED`, no `MOUNT_RECONCILED` audit entry |
| 7 | USB drives re-discovered | Insert USB drives, restart the service | Drives re-appear with correct state (`AVAILABLE` on enabled ports), `USB_DISCOVERY_SYNC` audit entry present |
| 8 | Idempotency | Restart the service twice without any state changes between restarts | Second restart produces no additional `MOUNT_RECONCILED` or `JOB_RECONCILED` audit entries |
| 9 | Partial failure isolation | Disconnect the NFS server (to cause mount check failure), have a RUNNING job, restart the service | Job is still reconciled to `FAILED` even though mount reconciliation may error; check logs for error message |
| 10 | Cross-process lock — only one worker reconciles | Start Uvicorn with `--workers 4`, have a RUNNING job and a MOUNTED (but stale) mount | Exactly one `JOB_RECONCILED` and one `MOUNT_RECONCILED` audit entry; remaining workers log "skipping reconciliation" at INFO level |
| 11 | Stale lock reclaim | Insert a stale lock row (`locked_at` > 5 minutes ago) via SQL, restart the service | Service reclaims the stale lock, reconciliation runs normally |
| 12 | Lock released after failure | Disconnect NFS, restart the service, reconnect NFS, restart again | Second restart acquires lock and runs reconciliation; lock table is empty after startup completes |
| 13 | Jobs pass emits immediate startup result log | Create at least one `RUNNING` job, restart service, then inspect application logs around startup reconciliation | Logs include `Startup reconciliation: checking jobs` followed by an immediate `Startup reconciliation: jobs result` line with safe counts (`jobs_checked`, `jobs_corrected`) or safe failure classification |
| 14 | Reconciled job persists restart-interruption failure reason | Create a `RUNNING` or `VERIFYING` job, restart service, then open Job Detail for that job | Job status is `FAILED` and Job Detail shows a stable restart interruption reason (not the generic `This job failed...` fallback) |
| 15 | Reconciled failed job shows correlated failure entry from audit fallback | Restart with a `RUNNING` job, then inspect Job Detail when no matching file-log failure line is present | Job Detail still shows a related failure entry sourced from reconciliation evidence (`JOB_RECONCILED`) and the entry remains sanitized |
| 16 | Failed job API uses reconciliation audit fallback when file-log correlation is unavailable | In a test environment, disable file-log correlation (`log_file` unset), then request `GET /jobs/{job_id}` for a restart-reconciled failed job | Response remains `200` and includes the stable restart failure reason plus a sanitized `failure_log_entry` derived from audit evidence (`JOB_RECONCILED`) |
| 17 | Jobs pass failure path emits safe startup result classification | In a controlled test environment, force a jobs-pass reconciliation exception, then restart service and inspect startup logs | Logs still include `Startup reconciliation: jobs result` with `status=failed` and `reason=job_reconciliation_failed`, without raw provider errors or host paths |
| 18 | Restart clears stale in-progress startup analysis when no valid cache remains | Trigger manual Analyze for a `PENDING` job, restart ECUBE before the scan completes, then reopen Job Detail | Job does not remain stuck in `ANALYZING`, startup-analysis state returns to `NOT_ANALYZED`, audit log contains `JOB_STARTUP_ANALYSIS_RECONCILED` with `reason: "analysis_interrupted_by_restart"`, and Analyze or Start is available again |
| 19 | Restart restores `READY` when the interrupted startup-analysis cache is still current | Trigger manual Analyze for a job with a stable source tree, restart ECUBE after the reusable snapshot has been persisted but before the manual analyze workflow fully completes, then reopen Job Detail | Job shows `startup_analysis_status: READY`, the previous file and byte totals are still available, audit log contains `JOB_STARTUP_ANALYSIS_RECONCILED` with `reason: "valid_cache_restored_after_restart"`, and Start can proceed without forcing a fresh scan |

#### 12.14.1 Manual Drill-Down for Reconciled Failure Diagnostics

Use this focused checklist when validating the startup-reconciled failure diagnostics end to end.

1. Create a job and start copy so the job is `RUNNING`.
2. Restart ECUBE while that job is still active.
3. Inspect startup logs and verify both lines appear in sequence for the jobs pass: `Startup reconciliation: checking jobs` and `Startup reconciliation: jobs result`.
4. Query audit records and verify a `JOB_RECONCILED` entry exists for the affected job with `old_status`, `new_status`, and `reason: "interrupted by restart"`.
5. Open Job Detail for the reconciled job and verify:
- status is `FAILED`
- failure reason is restart-interruption-specific rather than the generic fallback message
- a related failure entry is present even if no file-log `JOB_FAILED` line is available
6. Confirm operator-visible reason text and related entry do not expose raw host paths or other unsafe internals.

Contributor note: when adding or renumbering QA test cases in this guide, run `python scripts/sync_qa_test_cases.py --sync` and commit the synchronized workbook at `docs/testing/ecube-qa-test-cases.xlsx`.

### 12.15 System Health

`GET /introspection/system-health` requires any authenticated role.

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Healthy response | `GET /introspection/system-health` with valid token | 200, `status: "ok"`, `database: "connected"` |
| 2 | CPU metric present | Inspect response body | `cpu_percent` is a number between 0 and 100 |
| 3 | CPU topology metrics present | Inspect response body on a host where `psutil` reports CPU topology | `physical_cores` and `logical_cpus` are positive integers; `logical_cpus` ≥ `physical_cores` |
| 4 | CPU topology metrics unavailable path | Exercise endpoint where `psutil` is unavailable | `physical_cores` and `logical_cpus` are `null` |
| 5 | System page CPU topology fallback rendering | Open `System` -> `System Health` when backend returns `physical_cores: null` and `logical_cpus: null` | `Physical Cores` and `Logical CPUs` display `N/A`; other host metrics continue rendering normally |
| 6 | Memory metrics present | Inspect response body | `memory_percent` is a number; `memory_used_bytes` and `memory_total_bytes` are positive integers; `memory_used_bytes` ≤ `memory_total_bytes` |
| 7 | Disk I/O metrics present | Inspect response body | `disk_read_bytes` and `disk_write_bytes` are non-negative integers |
| 8 | Active jobs count | Start an export job, call endpoint | `active_jobs` ≥ 1 |
| 9 | Worker queue size | Create a PENDING job (created but not started), call endpoint | `worker_queue_size` ≥ 1 |
| 10 | Worker queue size decrements | Start the pending job, call endpoint again | `worker_queue_size` decreases by 1 (is 0 if no other PENDING jobs exist; job moved out of `PENDING` and can still be in `PREPARING` before it reaches `RUNNING`) |
| 11 | ECUBE process metrics present | Inspect response body | `ecube_process` object exists with `cpu_percent`, `cpu_time_seconds`, `memory_rss_bytes`, `memory_vms_bytes`, `thread_count`, `active_copy_thread_count`, and `active_copy_threads` |
| 12 | Active copy-thread correlation | Run an export job with active copy workers, call endpoint during the run | Each returned `active_copy_threads` row includes `job_id`, `project_id`, `job_status`, `configured_thread_count`, `worker_label`, `elapsed_seconds`, and `cpu_time_seconds` |
| 13 | ECUBE process metrics degrade safely | Exercise the endpoint where process/thread metrics cannot be sampled reliably | `ecube_process` still exists; unavailable per-thread values remain `null` or the list is empty rather than returning unsafe host details |
| 14 | Degraded when DB down | Stop PostgreSQL, call endpoint with valid token | 200, `status: "degraded"`, `database: "error"`, `database_error` is non-null |
| 15 | Unauthenticated rejected | `GET /introspection/system-health` without token | 401 |
| 16 | Processor role allowed | `GET /introspection/system-health` with processor token | 200 |

### 12.15.1 Liveness, Readiness, and Version

| # | Test | How | Expected |
|---|------|-----|----------|
| 1 | Liveness endpoint is public | `GET /health/live` without token | 200, service reports live |
| 2 | Readiness endpoint is public | `GET /health/ready` without token on a healthy system | 200, `status: "ready"`, checks show healthy or initialized dependencies |
| 3 | Readiness reports missing database configuration | Clear DB config or test before configuration, then `GET /health/ready` | 503, `status: "not_ready"`, reason indicates database is not configured |
| 4 | Readiness reports mount or provider problems | Break a configured mount or provider, then `GET /health/ready` | 503, response identifies the failing check without using the generic error schema |
| 5 | Version endpoint is public | `GET /introspection/version` without token | 200, returns version/application metadata |
| 6 | Readiness remains separate from authenticated system health | Compare `GET /health/ready` and authenticated `GET /introspection/system-health` | Readiness stays public and fail-fast; system health returns richer operational metrics |
| 7 | Metrics endpoint enforces read-only observability roles | `GET /metrics` without a token, with a `processor` token, and with an `auditor` or `admin` token | Unauthenticated requests return 401, non-observability roles return 403, and `admin`/`auditor` receive Prometheus text exposition |

### 12.16 Real-World Copy Performance & Hashing Addendum

This addendum defines a reproducible manual QA scenario that exercises ECUBE copy throughput and hashing with publicly available forensic/eDiscovery-style datasets.

#### Public Dataset Sources

- NIST CFReDS: `https://www.cfreds.nist.gov/` (forensic reference images and challenge datasets).
- Digital Corpora: `https://digitalcorpora.org/` (disk images, file corpora, scenarios; bulk download available via AWS Open Data bucket `s3://digitalcorpora/`).
- EDRM datasets: `https://edrm.net/resources/data-sets/` (EDRM micro/file-format/internationalization datasets).

Use only datasets you are authorized to download and handle in your environment.

#### Test Objective

Validate that ECUBE can copy realistic mixed-file corpora to USB media at stable throughput while preserving hash integrity end-to-end.

#### Recommended Test Matrix

| Profile | Dataset Size | File Mix | USB Targets | Thread Count |
|---|---|---|---|---|
| RW-1 (Baseline) | 10-25 GB | Many small + medium files | 1 drive | 4 |
| RW-2 (Throughput) | 50-100 GB | Large files (100 MB to multi-GB) | 1 drive | 4 and 8 |
| RW-3 (Scale-out) | 25-50 GB per destination | Mixed corpus | 4 drives in parallel | 4 per job |

#### Dataset Preparation (Example)

```bash
# Workspace for source corpora
sudo mkdir -p /mnt/test-evidence/public-corpus
sudo chown -R "$USER":"$USER" /mnt/test-evidence/public-corpus

# Example Digital Corpora pull (choose a specific folder to keep size bounded)
aws s3 cp --recursive s3://digitalcorpora/corpora/files/ \
  /mnt/test-evidence/public-corpus/files/

# Optional: add CFReDS/EDRM downloads into the same corpus root
# (use the provider's documented download links/process)

# Build independent source hash manifest
cd /mnt/test-evidence/public-corpus
find . -type f -print0 | sort -z | xargs -0 sha256sum > source.sha256

# Record source footprint
du -sh .
find . -type f | wc -l
```

#### Execution Procedure

1. Enable target USB ports and confirm drives are `AVAILABLE`.
2. Initialize each target drive to a QA project ID (for example `PROJ-RW-COPY-001`).
3. Create one ECUBE job per target drive using the same `source_path`.
4. Start jobs and poll until terminal status.
5. Run `POST /jobs/{job_id}/verify` for each completed job.
6. Download the generated manifest for each cleanly completed job.
7. Prepare-eject each drive and mount read-only on a verifier host.
8. Recompute destination SHA-256 and compare with `source.sha256`.

#### Throughput Capture Method

Capture per-job metrics from ECUBE job payloads and/or audit timestamps:

- `total_bytes`
- `started_at`
- `completed_at`
- `status`

Compute effective throughput per job:

$$
throughput\_MBps = \frac{total\_bytes}{completed\_at - started\_at} \div 1{,}048{,}576
$$

For parallel runs, also report aggregate throughput:

$$
aggregate\_MBps = \sum_{jobs=1}^{n} throughput\_MBps(job)
$$

#### Copy Path Diagnostic Script

Use the repository helper `scripts/copy_path_diagnostic.py` when a mounted-share throughput test, mounted-drive throughput test, or completed job result needs deeper drill-down before repeating a full manual run. The script does not create an ECUBE job or persist database state. It measures isolated share-read throughput, isolated drive-write throughput, and a sampled end-to-end copy through the same `copy_file()` path used by the copy engine.

Run the helper from the repository root and point `target_path` at an ECUBE-managed mounted USB directory under the configured USB mount base. Do not point the diagnostic at arbitrary host directories or reuse the mounted source path as the target.

Use this workflow when collecting contributor-facing copy-engine tuning evidence:

1. Pick a mounted share and mounted destination drive that represent the workload you are investigating.
2. Record the ECUBE settings or per-job overrides you are comparing before each run: `copy_chunk_size_bytes`, `copy_file_fsync_enabled`, and thread count.
3. Run the script in `balanced` mode first so the result approximates the startup-analysis byte-budget sample.
4. Run `small-file-stress` mode when the workload is dominated by small files or when files-per-second is more important than raw sequential throughput.
5. Attach the diagnostic JSON output to the work item or QA artifact together with the completed ECUBE job metrics you are comparing against.
6. Treat the script as a drill-down aid only. It exercises the `copy_file()` path, but it does not create a job, manifest, audit evidence, or end-to-end verification record.

Run the balanced sample mode when you want a quick byte-budget sample that matches the startup-analysis benchmark shape:

```bash
./.venv/bin/python ./scripts/copy_path_diagnostic.py \
  /mnt/ecube-network/demo-case-002 \
  /mnt/ecube/1 \
  --json
```

Run the small-file stress mode when the source tree is dominated by many small files and you need a result that emphasizes files-per-second and metadata churn on the target:

```bash
./.venv/bin/python ./scripts/copy_path_diagnostic.py \
  /mnt/ecube-network/demo-case-002 \
  /mnt/ecube/1 \
  --sample-mode small-file-stress \
  --sample-file-count 2000 \
  --json
```

Capture and attach these fields from the diagnostic output whenever the script is used during QA:

- `sample_mode`
- `source_file_count`
- `source_total_bytes`
- `sample_file_count`
- `sample_small_file_count`
- `share_read_mbps`
- `drive_write_mbps`
- `benchmark_effective_copy_mbps`
- `end_to_end_copy_mbps`
- `sample_copy_files_per_second`
- `copy_chunk_size_bytes`
- `copy_file_fsync_enabled`
- `notes`

Interpret the script output alongside the UI throughput tests and completed job metrics.

- When `share_read_mbps` is healthy but `drive_write_mbps` is much lower, the mounted share or network path is probably not the limiting factor; the target drive, USB enclosure, or controller path is the more likely bottleneck.
- When `drive_write_mbps` is healthy but `share_read_mbps` is much lower, look first at the mounted source share, network path, or source-side storage rather than at copy-engine settings.
- When both isolated legs look healthy but `end_to_end_copy_mbps` is far below `benchmark_effective_copy_mbps`, treat the workload as copy-path overhead bound and inspect directory depth, file-count churn, hashing cost, or `copy_file_fsync_enabled`.
- When `sample_copy_files_per_second` collapses in `small-file-stress` mode and `sample_small_file_count` is high, treat the workload as metadata and per-file overhead bound rather than raw sequential-throughput bound.
- When comparing repeated runs on the same hardware and dataset, keep the source tree, target hardware, and comparison baseline fixed so a change in `copy_chunk_size_bytes`, `copy_file_fsync_enabled`, or thread count is the variable under test.

#### Copy-Engine Efficiency Matrix

Use the following matrix for repeatable copy-engine tuning work. Keep scenario IDs stable across follow-up work so contributors can compare results over time without inventing a new benchmark plan for each ticket.

| Scenario ID | Workload shape | Source characteristics | Target characteristics | ECUBE settings under test | Diagnostic mode | Job configuration or comparison baseline | Measurements to record | Expected comparison focus |
|---|---|---|---|---|---|---|---|---|
| CE-1 | Sequential-heavy large-file corpus | One mounted share with mostly large files and minimal directory depth | One mounted destination drive on the test USB path | Baseline thread count plus current `copy_chunk_size_bytes` and `copy_file_fsync_enabled` | `balanced` | Compare with one completed RW-2-style single-drive job on the same dataset | `share_read_mbps`, `drive_write_mbps`, `benchmark_effective_copy_mbps`, `end_to_end_copy_mbps`, `copy_chunk_size_bytes`, `copy_file_fsync_enabled`, `notes` | Distinguish source-leg limits from target-leg limits on sequential-heavy copies |
| CE-2 | Mixed corpus with nested directories | One mounted share with mixed file sizes and directory depth closer to normal startup analysis | One mounted destination drive on the same hardware used for the comparison job | Baseline settings first, then any proposed tuning delta | `balanced` | Compare with one completed RW-1-style or production-like mixed job on the same source tree | `share_read_mbps`, `drive_write_mbps`, `benchmark_effective_copy_mbps`, `end_to_end_copy_mbps`, `sample_copy_files_per_second`, `notes` | Show whether mixed-workload slowdown comes from source throughput or copy-path overhead |
| CE-3 | Small-file-heavy corpus | One mounted share with many small files where file-count dominates | One mounted destination drive on the same USB path | Run once with current settings and once with the proposed tuning delta | `small-file-stress` | Compare with a completed ECUBE job whose workload is known to be metadata heavy | `sample_file_count`, `sample_small_file_count`, `sample_copy_files_per_second`, `end_to_end_copy_mbps`, `copy_chunk_size_bytes`, `copy_file_fsync_enabled`, `notes` | Surface per-file metadata overhead, hashing cost, and fsync sensitivity |
| CE-4 | Same dataset, fsync comparison | Same mounted share and source tree as CE-2 or CE-3 | Same mounted destination drive and USB path | Hold thread count and chunk size constant; compare `copy_file_fsync_enabled=false` versus `true` | `balanced` or `small-file-stress`, matching the workload under study | Use the exact same dataset and hardware for both runs | `end_to_end_copy_mbps`, `sample_copy_files_per_second`, `copy_file_fsync_enabled`, `notes` | Isolate the throughput penalty of per-file fsync on the same workload |
| CE-5 | Same dataset, chunk-size comparison | Same mounted share and source tree as CE-1 or CE-2 | Same mounted destination drive and USB path | Hold fsync and thread count constant; compare at least two `copy_chunk_size_bytes` values | `balanced` | Use the exact same dataset and hardware for both runs | `share_read_mbps`, `drive_write_mbps`, `benchmark_effective_copy_mbps`, `end_to_end_copy_mbps`, `copy_chunk_size_bytes`, `notes` | Identify chunk-size changes that materially improve or degrade end-to-end throughput |
| CE-6 | Parallel or multi-drive comparison | Same mounted share or equivalent source across parallel jobs | Multiple mounted destination drives or parallel jobs on the same host | Record the live job tuning values used by each job | `balanced` for the script run paired with full ECUBE job metrics | Pair the script result with a completed RW-3-style parallel run | `benchmark_effective_copy_mbps`, `end_to_end_copy_mbps`, aggregate completed-job throughput, `sample_copy_files_per_second`, `notes` | Show where the script predicts a single-path ceiling and where full scale-out behavior must still be validated end-to-end |

For every matrix row, record the following additional columns in the work item, spreadsheet, or QA artifact:

- `Observed bottleneck notes`
- `Follow-up hypothesis`
- The exact command line used
- The completed ECUBE job ID or comparison baseline used for the paired runtime result

When the same scenario is rerun later, preserve the scenario ID and update only the hardware context, settings under test, measurements, and hypothesis so the matrix stays maintainable.

#### Hashing and Integrity Validation

- ECUBE verification step must return success for all files (`POST /jobs/{job_id}/verify`).
- Independent verifier check (`sha256sum -c`) on destination copy must report zero mismatches.
- Any mismatch is a test failure and must include attached audit/job/manifest evidence.

#### Pass/Fail Criteria

| Check | Pass Condition |
|---|---|
| Job completion | All benchmark jobs end in `COMPLETED` |
| ECUBE verify | All jobs return successful verification |
| Independent hash check | 0 SHA-256 mismatches against `source.sha256` |
| Stability | No unexpected job retries/failures attributable to ECUBE logic |
| Performance baseline | Throughput variance between repeated RW-1 runs is within +/-15% on same hardware |
| Scale-out behavior | RW-3 aggregate throughput increases versus RW-1 single-drive baseline |

#### Evidence to Attach to QA Report

- Dataset source and exact download scope (paths/filters/date).
- Any `copy_path_diagnostic.py` command lines and JSON output captured during throughput triage.
- `source.sha256` file and destination hash-check outputs.
- ECUBE job JSON snapshots (`/jobs/{id}`), verify responses, and manifest outputs.
- Audit excerpts for `JOB_CREATED`, `JOB_STARTED`, `JOB_COMPLETED`, verification and manifest events, and `DRIVE_EJECT_PREPARED`.
- Host hardware profile (CPU, RAM, USB controller/hub, drive model).

---

## 13. Environment Reset Between Test Runs

To ensure clean, repeatable results, reset the environment between QA test runs.

### Targeted reset (remove jobs only)

Use these `psql` one-liners when you need to remove a specific QA job without dropping the full database. Run them in reverse dependency order so foreign keys remain valid while cleaning up job history, the stored chain-of-custody snapshot, and any project-scoped drive or mount bindings that only existed for that job.

```bash
# Replace 42 with the job ID you want to remove.

sudo -u postgres psql -d ecube -c "DELETE FROM audit_logs WHERE job_id = 42;"

sudo -u postgres psql -d ecube -c "DELETE FROM job_chain_of_custody_snapshots WHERE job_id = 42;"

sudo -u postgres psql -d ecube -c "UPDATE usb_drives SET current_project_id = NULL WHERE id IN (SELECT drive_id FROM drive_assignments WHERE job_id = 42) AND current_project_id = (SELECT project_id FROM export_jobs WHERE id = 42) AND NOT EXISTS (SELECT 1 FROM drive_assignments da JOIN export_jobs ej ON ej.id = da.job_id WHERE da.drive_id = usb_drives.id AND da.job_id <> 42 AND ej.project_id = usb_drives.current_project_id);"

sudo -u postgres psql -d ecube -c "UPDATE network_mounts SET project_id = 'UNASSIGNED' WHERE project_id = (SELECT project_id FROM export_jobs WHERE id = 42) AND NOT EXISTS (SELECT 1 FROM export_jobs WHERE project_id = network_mounts.project_id AND id <> 42);"

sudo -u postgres psql -d ecube -c "DELETE FROM drive_assignments WHERE job_id = 42;"

sudo -u postgres psql -d ecube -c "DELETE FROM manifests WHERE job_id = 42;"

sudo -u postgres psql -d ecube -c "DELETE FROM export_files WHERE job_id = 42;"

sudo -u postgres psql -d ecube -c "DELETE FROM export_jobs WHERE id = 42;"
```

The `usb_drives` and `network_mounts` updates are intentionally conservative: they only clear the project binding when the deleted job was the last remaining job using that project relationship. If you need to remove multiple jobs, repeat the same commands with each target `job_id`. If you also need to remove broader QA audit history, drives, mounts, hubs, or ports for an entire test project, use the [Cleanup Script (PostgreSQL)](#cleanup-script-postgresql).

### Quick reset (database only)

```bash
# Drop and recreate the database
sudo -u postgres psql -c "DROP DATABASE IF EXISTS ecube;"
sudo -u postgres psql -c "CREATE DATABASE ecube OWNER ecube;"

# Re-run migrations
cd /opt/ecube
sudo -u ecube /opt/ecube/venv/bin/alembic upgrade head
```

### Full reset (database + test data + tokens)

```bash
# 1. Stop the service
sudo systemctl stop ecube

# 2. Drop and recreate the database
sudo -u postgres psql -c "DROP DATABASE IF EXISTS ecube;"
sudo -u postgres psql -c "CREATE DATABASE ecube OWNER ecube;"

# 3. Re-run migrations
cd /opt/ecube
sudo -u ecube /opt/ecube/venv/bin/alembic upgrade head

# 4. (Optional) Re-seed admin role in user_roles table
#    If using DB-managed roles, re-assign after migration:
#    curl -sk -X PUT https://localhost:8443/users/qa-admin/roles \
#      -H "Authorization: Bearer $TOKEN" \
#      -H "Content-Type: application/json" \
#      -d '{"roles": ["admin"]}'

# 4. Clear test evidence data
sudo rm -rf /mnt/test-evidence/case-001

# 5. Physically remove and re-insert any USB drives
#    (this ensures drives start in a clean AVAILABLE state after discovery)

# 6. Start the service
sudo systemctl start ecube

# 7. Re-authenticate (previous tokens are invalid after restart
#    if SECRET_KEY changed, or expired)
TOKEN=$(curl -sk -X POST https://localhost:8443/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "qa-admin", "password": "QaPass-admin!"}' \
  | jq -r '.access_token')
```

> **Tip:** USB drives that were in `IN_USE` state will retain that state
> across restarts (project isolation). To fully reset a drive, drop the
> database as shown above, then re-plug the drive.

---

## 14. Service Management

### Systemd Commands

```bash
# Start / stop / restart
sudo systemctl start ecube
sudo systemctl stop ecube
sudo systemctl restart ecube

# Status
sudo systemctl status ecube

# Stream logs
sudo journalctl -u ecube -f

# View last 100 log lines
sudo journalctl -u ecube -n 100

# Filter errors only
sudo journalctl -u ecube -p err
```

### Useful System Commands

```bash
# List USB devices
lsusb

# Detailed USB info
lsusb -v

# Check block devices
lsblk

# View active mounts
mount | grep /dev/sd

# Check which ports the service is listening on
sudo ss -tlnp | grep 8443
```

---

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---------|---------------|------------|
| Service won't start | Missing `.env` or bad `DATABASE_URL` | Check `sudo journalctl -u ecube -n 50`; verify `/opt/ecube/.env`; test DB with `psql -U ecube -d ecube -h localhost -c "SELECT 1"` |
| Migration fails | Wrong DB credentials or DB doesn't exist | Re-run `CREATE DATABASE` and `CREATE USER` commands from step 3 |
| 401 on all requests | Token expired or wrong `SECRET_KEY` | Re-authenticate via `POST /auth/token`; ensure `.env SECRET_KEY` has not changed since the token was issued |
| 401 on login (`POST /auth/token`) | PAM authentication failed | Verify user exists (`id qa-admin`); verify password (`su - qa-admin`); ensure `ecube` user is in the `shadow` group |
| 403 on all requests | Groups not mapped to roles | Check `LOCAL_GROUP_ROLE_MAP` in `.env`; ensure the OS user belongs to a mapped group (`id qa-admin`) |
| No USB drives detected | `ecube` user lacks permission | Add user to `disk` and `plugdev` groups: `sudo usermod -aG disk,plugdev ecube` then restart |
| `lsusb` shows device but ECUBE doesn't | sysfs path may differ | Check `/sys/bus/usb/devices` is readable by `ecube` user. If running udev mode (`USB_DISCOVERY_INTERVAL=0`), verify monitor health logs; if running polling mode (`USB_DISCOVERY_INTERVAL>0`), wait one interval or trigger manual refresh |
| TLS certificate errors in curl | Self-signed cert | Always use `curl -k` for self-signed certs |
| Port 8443 in use | Another process bound | `sudo ss -tlnp \| grep 8443` to find it; change port in systemd unit if needed |
| Copy job hangs at IN_PROGRESS | Source path unreachable | Verify mount is active: `mount \| grep /mnt/evidence`; check NFS server connectivity |
| Database connection pool exhausted | Too many concurrent requests | Increase `DB_POOL_SIZE` and `DB_POOL_MAX_OVERFLOW` in `.env` |

---

## 16. Version Compatibility

| Component | Tested Version | Notes |
|-----------|---------------|-------|
| Ubuntu | 22.04 LTS | Primary target; Debian 12 also supported |
| Python | 3.11+ | Required; 3.12 also works |
| PostgreSQL | 14+ | Ubuntu 22.04 ships with 14; versions 15 and 16 also work |
| Node.js | Not required | Backend is Python only |
| OpenSSL | 3.0+ | Required for TLS certificate generation |
| USB subsystem | Linux kernel 5.15+ | Required for sysfs-based USB discovery |

Always test against the ECUBE release tag matching your deployment. Check the release notes
for any version-specific migration steps or breaking changes:
`https://github.com/t3knoid/ecube/releases`

## References

- [docs/testing/04-ui-use-cases.md](04-ui-use-cases.md)
- [docs/requirements/04-functional-requirements.md](../requirements/04-functional-requirements.md)

# 20. Copy Engine Implementation

| Field | Value |
|---|---|
| Title | Copy Engine Implementation |
| Purpose | Describes the current production copy-engine algorithm, control loop, worker lifecycle, progress batching, and recovery behavior implemented in ECUBE. |
| Updated on | 12/20/26 |
| Audience | Engineers, implementers, maintainers, performance reviewers, and technical debuggers. |

## 20.1 Scope

This document describes the current implementation in [app/services/copy_engine.py](../../app/services/copy_engine.py). The low-level primitives (`scan_source_files`, `copy_file`, the separate-hashing path and `checksum_only`) live in the shared [ecube-copy-engine](https://github.com/t3knoid/ecube-copy-engine) library, also used by Enclave; `app/services/copy_engine.py` wraps them to apply ECUBE's settings and source-path validation (see [20.2](#202-shared-copy-engine-library)). It explains the active control flow, runtime tuning pickup, retry scheduling, progress batching, and recovery semantics used by the production copy path.

For the startup-analysis workload-profile recommendation thresholds and the tuning bundles behind `Small-file heavy`, `Mixed workload`, `Large-file heavy`, and `Greedy throughput`, see [21-copy-workload-profile-decision-logic.md](21-copy-workload-profile-decision-logic.md).

This document is intentionally different from [19-copy-engine-redesign.md](19-copy-engine-redesign.md). The redesign document captures a proposal space for future staged or strategy-based engines. This document captures the current behavior that the code executes today.

## 20.2 Shared Copy Engine Library

### 20.2.1 Library Identity and Pinning

The per-file copy primitives are not maintained in this repository. They live in the [ecube-copy-engine](https://github.com/t3knoid/ecube-copy-engine) library, which was extracted from `app/services/copy_engine.py` so that ECUBE and [Enclave](https://github.com/t3knoid/enclave) share one implementation.

| Property | Value |
|---|---|
| Distribution name | `ecube-copy-engine` |
| Import name | `ecube_copy_engine` (implementation in `ecube_copy_engine.engine`) |
| Pinned version | `v0.1.0` git tag |
| Python | 3.11+ |
| Runtime dependencies | None. The library uses only the Python standard library. |
| License | AGPL-3.0-only, the same as ECUBE |
| Distribution channel | GitHub only. The library is not published to PyPI. |

ECUBE declares the dependency in [pyproject.toml](../../pyproject.toml) as a direct git reference pinned to a tag:

```toml
[tool.hatch.metadata]
allow-direct-references = true

[project]
dependencies = [
    # ...
    "ecube-copy-engine @ git+https://github.com/t3knoid/ecube-copy-engine@v0.1.0",
]
```

`allow-direct-references = true` is required because hatchling otherwise refuses to build a package that has a direct URL dependency. Because pip resolves the dependency with `git`, every environment that installs ECUBE needs the `git` executable and outbound HTTPS access to `github.com` at install time. This applies to developer virtual environments, CI, the native installer, manual installs and container image builds. The library is not needed at build or packaging time: the release tarball contains ECUBE source only and does not vendor the library. See [13-build-and-deployment.md](13-build-and-deployment.md) for the deployment consequences.

### 20.2.2 Responsibility Split

The library is stateless and has no application settings. Callers pass chunk size, `fsync` behavior and hashing mode explicitly, and must apply their own path policy before calling it.

| Concern | Owned by `ecube-copy-engine` | Owned by ECUBE (`app/services/copy_engine.py`) |
|---|---|---|
| Recursive source enumeration | `scan_source_files()` walks a directory, or returns a one-item list for a single file | Validates the source path against ECUBE's path policy before the library sees it |
| Chunked copy with inline hashing | `copy_file()` creates the destination's parent directories, copies in chunks and hashes the same bytes | Supplies chunk size, `fsync` and hashing mode from ECUBE settings or per-job tuning |
| Separate hashing thread | `copy_file_with_separate_hashing()` hashes on a per-file daemon thread fed through a bounded queue (`maxsize=2`) | Decides whether it is used (`COPY_HASHING_SEPARATE_THREAD_ENABLED`) |
| Checksum without copying | `checksum_only()` | Uses it for checksum-only attempts and for post-copy verification |
| Timeouts | Checks `timeout_seconds` between chunks and raises `TimeoutError` | Catches `TimeoutError`, marks the file `TIMEOUT` and audits it |
| Partial-file cleanup | Deletes the partial destination file on any failure except a timeout | Nothing extra |
| Scheduling, retries, progress, database state, audit logging | Not handled | Everything described in the rest of this document |

### 20.2.3 ECUBE Wrapper Functions

`app/services/copy_engine.py` keeps ECUBE's existing public names, so callers inside ECUBE, such as the job runner and `app/services/copy_path_diagnostic.py`, do not import the library directly.

| ECUBE function | Library call | What the ECUBE wrapper adds |
|---|---|---|
| `scan_source_files(source_path)` | `ecube_copy_engine.scan_source_files` | Runs `validate_source_path(source_path, usb_mount_base_path=settings.usb_mount_base_path)` first. A `FileNotFoundError` for the normalized path is re-raised with the caller's original path, as ECUBE reported it before the extraction. |
| `copy_file(src, dst, ...)` | `ecube_copy_engine.copy_file` | Uses `COPY_CHUNK_SIZE_BYTES` when no `chunk_size` is passed and `COPY_FILE_FSYNC_ENABLED` when `fsync_enabled` is `None`. It always passes `separate_hashing` from `COPY_HASHING_SEPARATE_THREAD_ENABLED`; there is no per-call override. |
| `_checksum_only(src, ...)` | `ecube_copy_engine.checksum_only` | Uses `COPY_CHUNK_SIZE_BYTES` when no `chunk_size` is passed. Always SHA-256. |
| `NativeCopyEngine` | None (ECUBE's own class) | Delegates to the three wrappers above so that settings and path policy always apply. This is not the library's class of the same name. |
| `CopyEngine` | Re-exported from `ecube_copy_engine` | The library's `Protocol` for engine implementations. |

The wrappers read settings on every call. The job runner normally passes the per-attempt chunk size and `fsync` value it resolved from job tuning (see [20.6.3](#2063-control-poll-cadence)), so the settings defaults apply mainly to direct callers such as verification and diagnostics.

### 20.2.4 Result and Error Contract

- `copy_file()` and `checksum_only()` return `(success, checksum_hex, error_message)`.
- A non-timeout failure returns `(False, None, message)`. `copy_file()` removes the partial destination file before returning.
- A timeout raises `TimeoutError` instead of returning a failure tuple, with the message `File copy timed out after {n}s` or `File checksum timed out after {n}s`. The library does not delete the partial destination file on a timeout; behavior is unchanged from before the extraction. `_process_file(...)` catches the exception and records the `TIMEOUT` outcome described in [20.7.4](#2074-attempt-outcomes).
- `scan_source_files()` raises `FileNotFoundError` when the source is missing or disappears during the scan, and re-raises the first other `OSError` encountered while walking an existing source.

### 20.2.5 Changing or Upgrading the Library

Copy-primitive changes (chunk loop, hashing, cleanup, timeout checks) are made in the `ecube-copy-engine` repository, not in ECUBE. Because Enclave consumes the same library, keep the library free of ECUBE-specific settings and policy.

To adopt a new library version in ECUBE:

1. Merge the change in `ecube-copy-engine`, then create and push a new version tag (for example `v0.2.0`).
2. Update the tag in the `ecube-copy-engine @ git+https://...@<tag>` line in [pyproject.toml](../../pyproject.toml). Always pin a tag, never a branch, so that installs are reproducible.
3. Reinstall into your virtual environment with `pip install -e ".[dev]"`.
4. Run `pytest tests/test_copy_engine.py`, then the full test suite. Some tests in [tests/test_copy_engine.py](../../tests/test_copy_engine.py) patch library internals such as `ecube_copy_engine.engine.copy_file_with_separate_hashing`, `ecube_copy_engine.engine.hashlib.new` and `ecube_copy_engine.engine.time.monotonic`. If the library reorganizes its internal module, update those patch targets.

To develop against a local checkout of the library, install it in editable mode into ECUBE's virtual environment after installing ECUBE:

```bash
pip install -e ../ecube-copy-engine
```

Running `pip install -e ".[dev]"` again for ECUBE can restore the pinned version. Re-run the editable install of the library afterwards. Do not commit a local path reference in `pyproject.toml`.

## 20.3 Implementation Summary

- The copy engine uses a per-file worker model driven by a rolling scheduler.
- Each worker invocation processes at most one file attempt.
- The scheduler refills worker capacity after completions rather than dispatching only in fixed batches.
- Failed retryable files do not sleep inside worker threads. They are returned to the scheduler as deferred retries and become eligible again after a delay window.
- Copied-byte progress updates are batched through a dedicated progress writer so the engine does not commit a database transaction for every progress callback.
- Runtime tuning changes are picked up during scheduler control polls before refill, so active file I/O is not interrupted.

## 20.4 Main Components

### 20.4.1 Job Runner

`run_copy_job(job_id)` owns the scheduler loop for a single active job run.

Responsibilities:

- resolve the source path, target path, and current job snapshot
- resolve effective runtime tuning values such as thread count, chunk size, progress flush threshold, and per-file `fsync`
- start the aggregated progress writer
- maintain the pending-file buffer, deferred-retry heap, and active future set
- poll runtime state for pause, stale-run detection, target-full continuation, and tuning changes
- handle job finalization, pause, continuation, and failure transitions after worker activity drains

### 20.4.2 Per-File Worker Attempt

`_process_file(...)` performs at most one attempt for one file.

Responsibilities:

- open an isolated SQLAlchemy session for the worker thread
- validate that the job run is still eligible to process work
- mark the file `COPYING`
- copy the file or checksum-only stream using the current per-attempt tuning values
- report copied-byte deltas through the progress writer
- commit terminal file state or return deferred-retry metadata to the scheduler

### 20.4.3 Aggregated Progress Writer

`_CopyProgressWriter` serializes copied-byte and completed-file counter updates through a single database session.

Responsibilities:

- receive byte deltas and completion counts from workers
- aggregate those updates in memory
- flush them through `FileRepository.apply_copy_progress_batch(...)`
- keep job-level and assignment-level progress counters synchronized without per-chunk transactions

This writer batches database progress accounting only. It is not a file-data pipeline.

## 20.5 Scheduler Data Structures

The scheduler loop maintains these working sets:

- `pending_buffer`: a local list of `PENDING` files fetched from the database in ascending file-id order
- `pending_cursor`: the last file id loaded into the buffer so the next fetch can continue from that point
- `deferred_retries`: a min-heap of `(eligible_at_monotonic, file_id, relative_path, attempt)` entries
- `futures`: a map of active worker futures to file ids
- control-state counters for bounded polling cadence, completion intervals, and refill latency observation

## 20.6 Execution Flow

### 20.6.1 Startup

At the beginning of `run_copy_job` the engine:

1. Loads the current job snapshot and validates the source and active assignment context.
2. Resolves effective runtime tuning from job overrides and configuration defaults.
3. Starts `_CopyProgressWriter`.
4. Performs a startup control poll before dispatching new work.

The startup control poll can immediately terminate the run if:

- a newer resume already owns the job run
- the job is already `PAUSING` or `PAUSED`
- target-full continuation should take control before more work is dispatched

### 20.6.2 Refill Loop

The scheduler loop refills capacity while `len(futures) < max_workers`.

Refill order:

1. Submit deferred retries whose delay window has elapsed.
2. Load additional pending files from the database when the local buffer is empty.
3. Submit buffered pending files until the current effective worker limit is reached.

This produces a rolling refill model where work is added as soon as completions free capacity, subject to control-state checks.

### 20.6.3 Control Poll Cadence

The scheduler polls runtime control state:

- once at startup
- when worker completions reach the configured completion-budget threshold
- when enough wall-clock time has elapsed since the previous poll
- immediately after a worker exception

Each control poll refreshes:

- latest job status
- latest `started_at` ownership marker for stale-run detection
- target-full continuation eligibility
- effective runtime tuning values and their sources

If the tuning values changed, the scheduler applies them to future submissions only. In-flight worker attempts continue with the values they were launched with.

### 20.6.4 Scheduler Flow Diagram

```mermaid
flowchart TD
	A[run_copy_job starts] --> B[Load job snapshot and effective tuning]
	B --> C[Start aggregated progress writer]
	C --> D[Startup control poll]
	D -->|stale run| X[Exit scheduler]
	D -->|pause detected| P[Stop dispatch and drain in-flight work]
	D -->|target-full continuation| T[Stop dispatch for continuation handling]
	D --> E[Main scheduler loop]

	E --> F{Need control poll?}
	F -->|yes| G[Refresh status, ownership, target-full state, and tuning]
	F -->|no| H[Submit ready deferred retries]

	G -->|stale run| X
	G -->|pause| P
	G -->|target-full| T
	G --> H

	H --> I[Load pending files batch from DB when buffer is empty]
	I --> J[Submit worker attempts up to effective thread count]
	J --> K[Worker executes one file attempt]
	K --> L{Attempt outcome}
	L -->|success| M[Mark DONE and record completion]
	L -->|timeout| N[Mark TIMEOUT and continue]
	L -->|retryable failure| O[Mark RETRYING and push deferred retry onto heap]
	L -->|terminal failure| Q[Commit terminal failure]
	M --> R[Handle completion]
	N --> R
	O --> R
	Q --> R
	R --> E

	P --> S[Finalize pause or preserve terminal state]
	T --> U[Continue on another drive or fail with capacity reason]
```

## 20.7 Per-File Attempt Lifecycle

### 20.7.1 Copy Path

For a normal copy attempt, `_process_file(...)`:

1. opens a dedicated worker session
2. reloads the file and job state
3. exits early if the job is paused or pausing
4. marks the file `COPYING`
5. copies data from source to destination in chunks using `copy_file(...)`
6. optionally hashes on a separate thread (the library's `copy_file_with_separate_hashing(...)`) when separate hashing is enabled
7. reports byte progress through the progress callback
8. commits a terminal file outcome or returns a deferred retry

### 20.7.2 Chunked I/O and Hashing

The current copy path is still per-file.

- `copy_file(...)` passes `copy_chunk_size_bytes`, `copy_file_fsync_enabled` and `copy_hashing_separate_thread_enabled` to the shared library, which reads from the source in chunks of that size, writes the same chunk to the destination, and updates the checksum in the same loop.
- The library's `copy_file_with_separate_hashing(...)` keeps the file copy on the worker thread and moves checksum updates onto a dedicated per-file hashing thread backed by a bounded queue.
- Optional per-file `fsync` runs after the file body has been fully written.

The current implementation does not use a cross-file reader or writer pipeline.

### 20.7.3 Progress Reporting

Per-file progress callbacks report byte deltas, not direct database writes.

- Workers accumulate chunk progress until the flush threshold is reached.
- `_CopyProgressWriter` aggregates those deltas and flushes them in batches.
- When an attempt fails after reporting progress, the worker rolls back the previously reported byte count for that attempt before committing the failure state.

### 20.7.4 Attempt Outcomes

Possible outcomes for a worker attempt:

- success: mark `DONE`, persist checksum, and record completion counts
- timeout: mark `TIMEOUT`, audit the timeout, and do not auto-retry
- retryable failure: classify the failure, mark `RETRYING`, and return a `_DeferredRetry` record to the scheduler
- terminal failure: classify the failure, mark the file terminal, and return no deferred retry

## 20.8 Deferred Retry Model

The current implementation does not sleep inside worker threads for retry backoff.

When an attempt fails and retries remain:

1. `_process_file(...)` marks the file `RETRYING` and persists the retry audit event.
2. The worker returns `_DeferredRetry(file_id, relative_path, attempt, eligible_at_monotonic)`.
3. The scheduler pushes that record onto the `deferred_retries` heap.
4. The scheduler re-submits the file only after the delay deadline has elapsed and worker capacity is available.

This keeps worker capacity available for healthy pending files during retry-delay windows.

## 20.9 Control-State Semantics

### 20.9.1 Pause

The scheduler checks for `PAUSING` or `PAUSED` before refill after completions.

- Once pause is detected, the scheduler stops dispatching new work.
- In-flight workers finish their current file attempt.
- The job transitions to `PAUSED` or preserves a terminal state through the surrounding reconciliation and finalization paths.

This bounded check prevents a pause request from dispatching additional queued files after the scheduler regains control.

### 20.9.2 Stale-Run Detection

Each active run captures a normalized `started_at` key.

- If a later control poll observes a different `started_at` for the same job, the active scheduler treats itself as stale.
- The stale scheduler stops dispatching work and exits so the newer resume remains authoritative.

### 20.9.3 Target-Full Continuation

The scheduler checks whether the job has entered a target-full continuation state.

- When continuation should take over, the scheduler stops dispatching additional work.
- The surrounding job-finalization logic decides whether to activate the next eligible overflow assignment or fail the job with the sanitized destination-capacity reason.

## 20.10 Database Progress Batching

`_CopyProgressWriter` is the current progress batching mechanism.

- It batches `copied_bytes` deltas for the parent job.
- It batches `copied_bytes` deltas for the active drive assignment.
- It batches assignment file-count increments for successful copies.
- On SQLite-backed paths, it falls back to synchronous flushing without a background thread.

The progress writer improves transaction efficiency and keeps progress counters synchronized, but it does not change file-copy durability semantics.

## 20.11 Observability Hooks

The implementation emits control-loop metrics defined in [18-metrics-and-observability-design.md](18-metrics-and-observability-design.md).

Relevant scheduler metrics:

- `ecube_job_copy_scheduler_control_polls_total`
- `ecube_job_copy_scheduler_control_poll_interval_seconds`
- `ecube_job_copy_scheduler_completions_per_control_poll`
- `ecube_job_copy_scheduler_refill_latency_seconds`

These metrics describe how often the scheduler regains control, how many completions occur between polls, and how quickly freed worker capacity is refilled.

## 20.12 Current Implementation Boundaries

The current implementation intentionally preserves these boundaries:

- file I/O remains per-file and per-attempt
- progress batching affects database counters, not file payload writes
- retry delay is scheduler-managed, not worker-sleep-based
- runtime tuning changes affect future submissions, not already running file attempts
- per-file copy, hashing and checksum primitives live in the shared `ecube-copy-engine` library, while settings, path policy, scheduling and persistence stay in ECUBE

## 20.13 Relationship to the Redesign Proposal

[19-copy-engine-redesign.md](19-copy-engine-redesign.md) describes possible future staged or strategy-based designs such as reader and writer stages or tar-stream behavior for small-file-heavy workloads.

Those designs are not the current production algorithm. Engineers evaluating performance or correctness issues should treat this document and the implementation in `app/services/copy_engine.py` as the authoritative description of present behavior.

## 20.14 References

- [ecube-copy-engine repository](https://github.com/t3knoid/ecube-copy-engine)
- [13-build-and-deployment.md](13-build-and-deployment.md)
- [18-metrics-and-observability-design.md](18-metrics-and-observability-design.md)
- [04-functional-design.md](04-functional-design.md)
- [../operations/04-configuration-reference.md](../operations/04-configuration-reference.md)
- [../operations/11-api-quick-reference.md](../operations/11-api-quick-reference.md)
- [../development/00-development-guide.md](../development/00-development-guide.md)
- [../development/01-debugging-guide.md](../development/01-debugging-guide.md)
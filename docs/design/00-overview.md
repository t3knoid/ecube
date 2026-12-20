# ECUBE Design Documents

| Field | Value |
|---|---|
| Title | ECUBE Design Documents Overview |
| Purpose | Provides an organized index, reading guide, and design principles for the ECUBE design document set. |
| Updated on | 12/20/26 |
| Audience | Engineers, implementers, maintainers, and technical reviewers. |

## How the Design Set Is Organized

The design documents are grouped by role so readers can move from high-level intent to detailed subsystem design without jumping between unrelated topics.

### Foundations

1. `01-purpose-and-scope.md` — design intent, scope boundaries, and non-functional goals.
2. `02-hardware-design.md` — physical host architecture, model profiles, PCIe topology, and wiring assumptions the product is built around.
3. `03-system-architecture.md` — trust boundaries, runtime structure, platform abstraction, and startup architecture.

### Domain Behavior and Interfaces

4. `04-functional-design.md` — system behavior, state transitions, concurrency expectations, and recovery rules.
5. `05-data-model.md` — persistence model, integrity constraints, and current schema shape.
6. `06-rest-api-requirements.md` — requirements-side behavior, constraints, role expectations, and acceptance criteria.
7. `07-introspection-design.md` — scope and safety model for diagnostic and introspection capabilities.

### Platform, Security, and Cross-Cutting Constraints

8. `08-programming-language-framework-requirements.md` — stack-selection rationale and framework requirements.
9. `09-architectural-invariants.md` — synthesis of the guarantees the system must preserve across implementations.
10. `10-security-and-access-control.md` — identity, authorization, ECUBE-prefixed account isolation, and security control model.

### Quality and Runtime Environment

11. `11-testing-and-validation.md` — validation strategy, testing layers, and acceptance posture.
12. `12-runtime-environment-and-usb-visibility.md` — runtime environment assumptions and USB visibility architecture.
13. `13-build-and-deployment.md` — build artifacts, deployment models, and configuration boundaries.

### Frontend and User Experience

14. `14-ui-wireframes.md` — screen-level UX concepts and workflow layouts.
15. `15-frontend-architecture.md` — frontend application structure, routing, state, and UI runtime design.
16. `16-theme-and-logo-system.md` — theme and branding subsystem design.

### Turnkey Appliance Profiles

17. `17-turnkey-appliance-design.md` — tiered ECUBE appliance hardware profiles (ECUBE-4/8/12), PCIe and USB topology assumptions, thermal and power design, and manufacturing/QA validation skeleton.

### Observability and Metrics

18. `18-metrics-and-observability-design.md` — Prometheus metrics contract (`GET /metrics`), metric catalog, label/cardinality rules, histogram buckets, and periodic copy-throughput sampling behavior.

### Copy Engine Design

19. `19-copy-engine-redesign.md` — proposal space for future staged, small-file-optimized, or strategy-based copy-engine designs.
20. `20-copy-engine-implementation.md` — boundary between ECUBE and the shared `ecube-copy-engine` library, current production copy-engine algorithm, scheduler loop, per-file worker lifecycle, progress batching, deferred retry behavior, and control-state polling semantics.
21. `21-copy-workload-profile-decision-logic.md` — current production workload-profile classification thresholds, recommendation order, profile tuning bundles, and startup-analysis auto-apply guardrails.

## Recommended Reading Order

For most readers, the most efficient path is:

1. `01` through `03` for context and system shape.
2. `04`, `05`, and `06` for core backend behavior and interfaces.
3. `10` and `09` for security posture and non-negotiable guarantees.
4. `11` through `13` for quality and runtime-environment design.
5. `14` through `16` for frontend and UX design.
6. `17` for turnkey appliance tiering and production-hardware profile design.
7. `18` for operational observability contract and metrics implementation details.
8. `20` for the current production copy-engine implementation.
9. `21` for the current workload-profile recommendation logic and tuning bundles.
10. `19` for future redesign options and trade-off analysis.

## Design Principles

- Security-first trust boundaries.
- Deterministic project isolation enforcement.
- Auditable state transitions.
- Fault-tolerant recovery after interruption or restart.
- Clear separation between architecture, behavior, data shape, and operations.
- Observable hardware and job internals without bypassing the system layer.

## References

- [docs/requirements/00-overview.md](../requirements/00-overview.md)

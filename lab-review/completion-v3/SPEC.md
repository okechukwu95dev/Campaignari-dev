# Independent engineering review: Codex completion adapter

## Objective
A private GitHub task is received by a deterministic Python mailbox, staged in SQLite, claimed by one authorized worker and sent to an existing Codex app-server adapter. The final result is published to GitHub. The phone-facing session remains available after ownership is released. Model execution must not be used for polling, routine monitoring, or installation. This package changes only the adapter, not task permissions, scope registration, the database, or any service.

## Observed failure
One live task completed in approximately 33 seconds, but the caller waited roughly 897 seconds to record delivery. The earlier waiter only consumed matching turn/completed notifications from its live queue. The baseline already adds a history fallback; that fallback still misses completion events diverted into its deferred queue, may conflate a server request ID with its own response ID, may swallow ApprovalPending (a subclass of AppServerError), and can accept completed history with no final text. Fresh activity is not proof of progress.

## Design and interfaces
- Single-owner, serialized JSON-RPC request/wait loop. No concurrent readers of the deferred notification queue.
- Exact thread and turn IDs; normal completion events remain the fast path.
- Scan deferred notifications before waiting and after each read-only history probe. Keep unrelated events.
- Every five seconds, even under continuous notification traffic, query thread/turns/list using summary view. Bound the query by the remaining deadline, client timeout and polling interval; after a slow probe allow the stream time to deliver events.
- Require confirmed terminal status. Completed results require nonempty final message evidence, not explicit commentary. A missing final message fails closed instead of reporting success. Native approval requests propagate without answering them. No new turn, resume, retry, or permission expansion in this completion logic.
- Preserve CodexAppServer.wait_turn(thread_id, turn_id, timeout), execute_task, result keys, and existing read-only sandbox/on-request approval policy. One replacement file; Python standard library, Python 3.11+.

## Architecture
```mermaid
flowchart LR
    G[GitHub task] --> M[Python mailbox]
    M --> Q[SQLite durable queue]
    Q --> D[Single authorized dispatcher]
    D --> A[Codex app-server adapter]
    A --> S[Codex session]
    S --> A
    A --> V[Exact terminal result]
    V --> D
    D --> G
    D --> O[Read-only monitoring]
```
Only A is changed here. Existing queue, publisher, authorization, mailbox and monitoring are outside this package.

## Offline reproduction and evidence
Run: python -m unittest -v test_codex_app_server test_turn_wait test_adapter_edges
Actual Linux sandbox result: 30 passed (12 original adapter tests, 15 targeted completion tests, 3 actual adapter routing tests with simulated process streams). The original baseline and original tests were transferred from the pinned repository and verified by their Git blob hashes. The installer was exercised against a temporary deployment: check, apply, repeated apply, rollback, repeated rollback, wrong-version rejection without mutation, and CRLF source compatibility all passed. No model, network, local host, or database access in these tests. No claim of Windows-native or real app-server verification.

Candidate Git blob: 55d98e547819adc51957b0e9adcfdd4fed548801.
Base Git blob: b27dd201adf07035ebb722c4bcb7649eba667cda.
Normalized SHA-256 values are pinned in install_adapter.py.

## Installation contract
Use a separate staging directory and a known idle/stopped worker. Run the offline tests. Use install_adapter.py check --tools <existing deployment tools directory>. A base mismatch is a hard stop: report the installed hash and version, never force overwrite. Only after applicable deployment approval and verified quiescence, run install_adapter.py apply --tools <same directory> --backup <private backup file>. Restart only the existing worker; verify source hash and idle health. Rollback uses the same script with rollback instead of apply, while stopped. The installer does not stop/start services or arbitrate ownership; the operator must exclude concurrent writers. No changes to credentials, database, workspace or task scope.

## Acceptance and external review
Verify the installed app-server version accepts the read-only history call and returns final text for the prior completed turn, without starting a model turn. For the next already-authorized live assignment, prepare the exact inputs in the allowed workspace first; prove one launch and one result with no monitoring chat and no replay. Measure model terminal time versus publication time, not just heartbeat. If a notification is missing, target detection within one polling interval plus RPC and publication latency; do not guarantee hard real-time timing.

Review adversarially. Try to break ID routing, the single-consumer assumption, deferred queue growth, stale messages, conflicting terminal states, missing final text, unsupported history APIs, synchronous telemetry delays, lost responses, timeout bounds, approval propagation, file replacement and rollback on Windows. Run the tests and provide concrete failing traces/patches. Do not approve by reading the test count alone.

## Remaining system defects (not claimed fixed)
Database constructors must not mark live assignments interrupted merely because a monitor opens them; startup recovery belongs to exclusive worker ownership. Historical inbox rows must be filtered before remote authorization checks. Task-specific inputs must be staged before model launch. An end-to-end independent worker trial is still required. These are integration requirements, not reasons to rewrite or broaden permissions. The package does not implement general autonomous coding or PR merging.

# Codex completion adapter — independent review

## Objective
A GitHub-assigned task must start one Codex turn and return its actual result promptly, even if its completion event is delayed or lost. No extra model calls are needed for monitoring. A live process or fresh timestamp is not proof of useful work.

## Observed failure
The model finished a bounded read-only assignment in 33 seconds. The dispatcher returned the result after 897 seconds. The former wait loop relied on turn/completed arriving on its primary message queue. An RPC request could divert asynchronous notifications into a deferred queue. A history fallback also risked swallowing native approval exceptions or returning success without result text. Server-initiated requests and client response IDs must not be confused.

## Scope
This is the complete replacement for the Codex app-server adapter, not the whole orchestration system. Preserve the caller API, existing session ownership, native approval handling, queue state, task authorization, and process lifecycle. No new packages, services, or additional model turns. All tests use simulated transport.

## Design
- Match exact thread and turn IDs. Inspect deferred events before and after read-only reconciliation.
- Check bounded turn history every five seconds while awaiting completion, even if unrelated events continue arriving.
- Recover actual final answer text from the terminal turn or an explicitly final item. Never report a successful empty result.
- Propagate approval requests, including server request IDs that collide with a client request ID. Never auto-approve.
- Keep a single monotonic deadline. Do not resume, restart, retry or create a second turn during reconciliation.
- Preserve unrelated notifications for their original consumers.

## Verify locally
Run in this directory:
    python -m unittest -v test_codex_app_server test_turn_wait

Linux / Python 3.13.5: 31 tests passed (12 original + 19 new), using the production adapter class and simulated transport. Exact tested Git blob IDs:
- codex_app_server.py: 718f51a9e396890234037e8bca99408485e1c494
- test_codex_app_server.py: 96836f2e53fe88328404b06344cc77c47b2eab56
- test_turn_wait.py: 4b92e0ff2928b006adc44f75dcf669a59d04aec9

No live Windows execution or installed app-server protocol compatibility has been established for this replacement. History summary behavior, event schema, and timing need validation against the installed version.

## Reviewer assignment
Review actual code and tests independently. Challenge all assumptions, particularly message ordering, missing or partial history, approval propagation, JSON-RPC ID collisions, memory growth, deadline enforcement, failure recovery, unsupported protocol versions and whether final text is reliably identified. Produce a prioritized defect list with reproductions and minimal fixes; distinguish confirmed defects from hypotheses. Compare the simplicity of the supported CLI approach if relevant. Do not rewrite the system or assume passing mock tests establishes production readiness.

## Remaining system issues (outside this package)
Correct workspace/input preparation, read-only diagnostics, exclusive queue ownership, idle filtering and independent end-to-end dispatch with the supervising chat closed still require separate verification. This component does not resolve them.

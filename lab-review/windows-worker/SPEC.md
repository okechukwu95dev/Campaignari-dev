# Independent clean-room build: Windows Codex worker

## Assignment

Build one small, standalone, plug-and-play component that lets a remote controller submit work through a private GitHub repository, have Codex execute it on a Windows laptop, and retrieve the result from GitHub.

Choose your own language, architecture, supported Codex interface, and implementation. Do not inspect previous implementations or other branches before designing this solution. No architecture is prescribed. Do not build the broader agent platform.

## Actual system requirements

- HP laptop running Windows, with 12 GB RAM. Codex is already installed and authenticated. GitHub access exists. Exact installed versions, executable paths and authentication mechanism are not yet confirmed; detect or validate them rather than assuming.
- The owner controls the system remotely, including from a phone. GitHub is the remote input and output surface.
- New explicitly authorized GitHub assignments must be received and executed automatically without a user pasting prompts or opening, supervising, or keeping any ChatGPT, Claude or Codex conversation active.
- Run appropriate work through the existing authenticated Codex installation, using its supported interfaces. Do not assume that a desktop session's permissions are inherited by another session. Respect native permissions and approval requirements.
- For read-only jobs, return the actual answer to GitHub. For explicitly authorized repository-editing jobs, produce changes and a reviewable PR; do not merge unreviewed work. Start with a harmless read-only acceptance task.
- Report meaningful job state, including queued, executing, awaiting approval, completed, failed or uncertain as appropriate. Return real output, not just a heartbeat.
- Independently handle successive assignments. Avoid duplicate execution, overlapping ownership of the same job and blind replay of work after interruption. Recover safely from process restart or network loss. Status inspection must not modify active task state.
- Run unattended under the existing normal Windows user account after an approved one-time setup. No extra administrative privileges, approval bypass, unrestricted remote shell, credential disclosure or execution of arbitrary untrusted GitHub content. Keep authorization explicit, scoped and revocable; use a configurable trusted repository and approved work boundary.
- No additional paid subscriptions or infrastructure. No model calls for polling, routine health checks or idle operation. Minimize resource use, dependencies and ongoing maintenance.
- Provide one simple setup procedure, preflight checks for the installed software, clear configuration, start/stop instructions and rollback. Missing prerequisites must produce a precise error rather than a prolonged investigation.
- Keep the implementation as small as reasonably possible without sacrificing correctness, safety or reliable execution. Prefer existing supported capabilities over custom infrastructure. Do not prescribe unnecessary services, databases or frameworks.

## Deliverables

1. Complete runnable source, not pseudocode or a conceptual plan. Include every required file, example configuration without secrets, and exact setup commands. Keep this component independent of any other project code.
2. A small acceptance procedure: launch the worker once, close the supervising chat, submit two distinct approved GitHub jobs in succession, verify both actual results and confirm a duplicate does not execute again. Include a safe interrupted-job recovery check. Use real installed-software validation where possible; distinguish what was actually run from simulations.
3. A short decision record: alternatives considered, why you chose the language and execution mechanism, how much custom code is required (actual line count), how completion and authorization work, and what you deliberately did not build. Explain the most important failure modes and the simplest way to verify them.
4. Identify any exact Windows-machine facts needed before installation. Ask only for facts that genuinely block compatibility. Do not invent installed versions, credentials or successful live runs.

Return the completed implementation and decision record. If you have repository write access, place them on this review branch under `lab-review/windows-worker/`; otherwise return the files directly for import.

This is an independent engineering experiment. Do not modify the live laptop, existing private project, or default branch. No live jobs or deployment are authorized by this specification alone.

# Windows Codex worker

One PowerShell script (`worker.ps1`, 204 lines total, 195 non-blank non-comment) plus `config.example.json`. GitHub issues are the job queue and the result channel. Codex runs via `codex exec`. No services, database, or dependencies beyond `git`, `gh`, `codex`.

## Setup (once, normal user, no admin)

```powershell
cd <folder containing worker.ps1>
Copy-Item config.example.json config.json
notepad config.json                 # set control_repo (private), allowed_authors
powershell -ExecutionPolicy Bypass -File .\worker.ps1 preflight   # precise PASS/FAIL per prerequisite
powershell -ExecutionPolicy Bypass -File .\worker.ps1 install     # creates labels, registers + starts logon task "CodexWorker"
```

Config: `control_repo` (private repo holding issues), `allowed_authors` (GitHub logins whose issues may run), `work_repo` (repo Codex works on; defaults to control_repo), `poll_seconds`, `job_timeout_minutes`, `codex_path` (only if not on PATH as .exe/.cmd), `model`.

## Submitting jobs (works from the GitHub phone app)

Create an issue in `control_repo` as an allowed author. Title + body are the prompt. Apply one label:

- `codex:run`      read-only job (sandbox `read-only`); answer is posted as an issue comment.
- `codex:run-edit` edit job (sandbox `workspace-write`) in a throwaway worktree; changes go to branch `codex/issue-N` and a **draft PR**. Never merged by the worker.

Status is visible as labels: `codex:running`, `codex:done`, `codex:failed`, `codex:uncertain`. Queued = trigger label still present.

## Operate

```powershell
.\worker.ps1 status                     # read-only; shows worker up/down and every job
.\worker.ps1 stop                       # graceful: exits after current job
Start-ScheduledTask CodexWorker         # start again
Stop-ScheduledTask  CodexWorker         # hard stop (a running job becomes "uncertain", never replayed)
.\worker.ps1 once                       # single pass, foreground (testing)
```

Revoke: remove a login from `allowed_authors` (effective next poll), or `Stop-ScheduledTask`, or `gh auth logout`.
Rollback: `.\worker.ps1 uninstall`, delete the folder, optionally delete the `codex:*` labels. Nothing else on the machine is modified (no global git config, no registry, no admin).

## Acceptance procedure

1. `preflight` passes; `install`. Then close every Claude/ChatGPT/Codex window.
2. Issue A (label `codex:run`): `List the top-level files and the last 3 commit subjects. Do not modify anything.`
3. Issue B (label `codex:run`): `Summarize README in two sentences. Do not modify anything.`
4. Within ~2 minutes each issue has a result comment, label `codex:done`, and is closed. Confirm answers are real (match repo).
5. Duplicate: reopen issue A and re-add `codex:run`. Expect a comment "Not re-executed", and `data\logs\<A>.last` unchanged.
6. Interrupted job: Issue C (`codex:run`): `Run a read-only investigation that takes several minutes: read every file and write a long summary.` When label `codex:running` appears, `Stop-ScheduledTask CodexWorker`, then `Start-ScheduledTask CodexWorker`. Expect `codex:uncertain` plus a comment saying it was not replayed; `data\logs` shows one execution.
7. Optional edit check: Issue D (`codex:run-edit`): `Add a file HELLO.txt containing "hi".` Expect a draft PR; merge/close it yourself.

## What was actually run here vs not

Run in a Linux sandbox with PowerShell 7.4.6, real `git`, and a local bare repo as origin:
- Preflight, authorization filter (non-allowed author ignored), two successive read-only jobs, duplicate non-replay, edit job -> branch + draft PR, read-only job's file changes discarded, kill mid-job -> `uncertain` and no replay, network outage at start (preflight retry), report retry without re-running Codex, `status` while worker runs.
- Real Codex CLI 0.175.0 (npm, Linux) was used only to confirm the flags the worker depends on exist: `exec --sandbox/--cd/--output-last-message`, prompt from stdin via `-`, and that `codex login status` exits nonzero when unauthenticated.

Simulated: `gh` (a ~35-line fake over a JSON file) and `codex exec` (a fake that echoes sandbox/cwd). 

NOT run: Windows, Windows PowerShell 5.1 (code avoids 7-only syntax, unverified), Task Scheduler install, real `gh` against GitHub, an authenticated real Codex job, Codex's Windows sandbox behavior, the draft-PR path against real GitHub.

## Decision record

**Alternatives.** (a) Codex cloud/GitHub-integration: needs paid/cloud setup and doesn't use the laptop install. (b) GitHub Actions self-hosted runner: official and robust, but is a service install, runs arbitrary workflow code, and needs elevated-ish setup; far more surface than needed. (c) Python/Node poller: testable anywhere but adds a runtime that may not exist on the laptop. (d) `codex exec` driven by a PowerShell poller under Task Scheduler (chosen).

**Language/mechanism.** PowerShell 5.1 ships with Windows, Task Scheduler can run it per-user without admin, and it calls `git`/`gh`/`codex` directly. `codex exec` is Codex's supported non-interactive interface; it reads the prompt from stdin, takes `--sandbox`, and writes the final message to a file, so completion is "exit 0 and non-empty last-message file". `gh` is used instead of raw REST so GitHub auth is whatever the laptop already has, validated by `gh auth status`.

**Authorization.** A job runs only if: the issue is open in `control_repo` (must be private, worker must have write access), its author is in `allowed_authors`, and it carries an explicit trigger label. Edit capability is a separate label. Only the issue title/body are used; comments and other users' content are never read. Prompt is snapshotted at claim (sha256 shown in the result comment).

**Idempotency/ownership.** One JSON file per issue number is the claim; an exclusive-open lock file prevents two workers. State machine: `claimed` (codex not started; safe to retry) -> `running` (persisted before Codex starts) -> `executed` (result saved) -> `reported`. On restart: `claimed` resumes; `running` becomes `uncertain` and is never replayed; `executed` only re-posts the saved result. Re-labelled finished issues are refused. Network errors never fail a job: polling/reporting simply retry next tick.

**Completion.** Local `executed` record, then comment + label + close. Edit jobs: worker (not Codex) commits, pushes `codex/issue-N`, opens a draft PR; Codex never gets push credentials. `GH_TOKEN`/`GITHUB_TOKEN` are stripped from Codex's environment.

**Not built.** Per-job approval prompts (`codex exec` cannot ask; an action needing approval fails and is reported as failed), a web UI, a database, log rotation, parallel jobs, auto-merge, comment-triggered commands, a remote kill-switch beyond removing the author/label or stopping the task, an "awaiting approval" state beyond "label not yet applied".

**Failure modes and the simplest check.**
- Crash mid-job: must not replay -> acceptance step 6.
- Duplicate trigger -> step 5.
- Network loss mid-report: result is saved first, re-posted later (tested by hand-crafted `executed` state).
- Hung Codex: `job_timeout_minutes` kills the process tree -> set it to 1 and give a long prompt.
- Untrusted author: label an issue from another account -> logged "ignored", nothing runs.
- Known residual risks: anyone with write access can edit an allowed author's issue after labelling; job output is posted to GitHub verbatim, so a prompt can exfiltrate anything Codex can read in the work repo (private repo mitigates); logs in `data\` are not rotated; the worker only runs while the user is logged on.

## Facts needed from the Windows machine (blocking only)

Run and send the output:
```powershell
$PSVersionTable.PSVersion
Get-Command codex,gh,git -All | Select Name,Source
codex --version; codex login status
gh --version; gh auth status
```
Specifically: (1) is `codex` a real `.exe`/`.cmd` on PATH (npm install) or only a Store/desktop app alias; if the latter, set `codex_path`; (2) does `codex exec --sandbox read-only` work in Codex's Windows sandbox without an admin-only setup step, since this is unverified here; (3) `gh` installed and authenticated with repo scope.

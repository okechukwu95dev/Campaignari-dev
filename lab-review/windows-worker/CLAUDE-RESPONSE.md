Not overthinking. The script hung in the test run, and I'm isolating it. PowerShell itself starts fine, so the hang is inside preflight. Rerunning with output to a file.

Found it: PowerShell command resolution is case-insensitive and prefers functions, so my `Git` and `GH` wrappers called themselves recursively. Renaming them.

Preflight passes. Now the acceptance run: two authorized read-only jobs plus one unauthorized author.

Real bug caught by the test: a one-element array was unwrapped to a string and splatted per character. Failure left the job safely in `claimed` with no side effects. Fixing the type.

Both jobs executed and reported; the unauthorized issue was ignored. Now duplicate replay, an edit job with a draft PR, and a read-only job attempting a write.

My `pkill -f` pattern matched my own shell. Redoing with the saved PID.

Job 6 is persisted as `running`, which is the interrupted state. Now restart with the network down, then up.

Everything passes in the sandbox. Writing the config example and README (setup, acceptance, decision record).

Delivered: `worker.ps1`, `README.md` (setup, acceptance procedure, decision record), and `config.example.json`. I had no repo write access, so the files are returned directly for import under `lab-review/windows-worker/`.

**What was built**
- One PowerShell script: 204 lines total, 195 non-blank non-comment. Its only dependencies are `git`, `gh` and `codex`.
- Job input and output are GitHub issues in a private repo. The label `codex:run` makes a read-only job. The label `codex:run-edit` makes an edit job that produces a draft PR on `codex/issue-N`, which the worker never merges.
- It runs as a per-user Task Scheduler logon task. No admin rights are needed.

**Major decisions**
- **PowerShell:** It ships with Windows, Task Scheduler can run it per-user, and no runtime install is needed. Python or Node might not exist on the laptop.
- **`codex exec`:** It is Codex's supported non-interactive interface. Completion means exit code 0 plus a non-empty last-message file.
- **`gh`:** It reuses the laptop's existing GitHub login, which preflight validates.
- **Authorization:** A job runs only if the issue is open in the private control repo, its author is in `allowed_authors`, and it carries an explicit trigger label. Only the issue title and body are read.
- **State:** One JSON file per issue number is the idempotency key, and a lock file prevents two workers.
  - `claimed` can be retried safely.
  - `running` is persisted before Codex starts. After an interruption it becomes `uncertain` and is never replayed.
  - `executed` only re-posts the saved result.
- **Edits:** The worker, not Codex, commits, pushes and opens the PR. Codex runs without `GH_TOKEN` or `GITHUB_TOKEN` in its environment.

**Verified here**
- Environment: Linux sandbox, PowerShell 7.4.6, real `git`, and a local bare repo as origin.
- Passed:
  - preflight
  - the author allowlist
  - two successive read-only jobs
  - a reopened and relabelled finished issue is not re-executed
  - an edit job produces a branch and draft PR
  - read-only changes are discarded
  - a job killed mid-run becomes `uncertain` with no replay
  - preflight retries when the network is down at start
  - an executed result is re-posted without re-running Codex
  - `status` is read-only
- Bugs the tests caught, both fixed:
  - My `Git`/`GH` wrapper functions recursed into themselves, which was the hang.
  - A one-element array was splatted character by character.
- Real Codex CLI 0.175.0 was used only to confirm that the flags the worker depends on exist, and that `codex login status` exits nonzero when logged out.

**Simulated or not run**
- `gh` and `codex exec` were fakes.
- Not run: Windows, Windows PowerShell 5.1, Task Scheduler install, real `gh` against GitHub, any authenticated real Codex job, and Codex's Windows sandbox.
- The fake codex does not enforce sandboxing, so sandbox enforcement is untested.

**Machine facts needed before installation**
Run this on the laptop and send the output:
```powershell
$PSVersionTable.PSVersion
Get-Command codex,gh,git -All | Select Name,Source
codex --version; codex login status
gh --version; gh auth status
```
- Is `codex` an `.exe` or `.cmd` on PATH, or only a Store/desktop alias? If it is only an alias, set `codex_path`.
- Does `codex exec --sandbox read-only` work in Codex's Windows sandbox without an admin-only setup step? This is unverified.
- Is `gh` authenticated with repo scope?

**Known residual risks** (also in the README)
- Anyone with write access can edit an allowed author's issue after it is labelled.
- Job output is posted to GitHub verbatim.
- Logs are not rotated.
- The worker runs only while the user is logged on.

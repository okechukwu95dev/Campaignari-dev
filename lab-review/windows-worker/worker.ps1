# worker.ps1 - GitHub issue -> Codex worker. Windows PowerShell 5.1+ / pwsh 7. Needs only git, gh, codex.
param([ValidateSet('preflight','install','uninstall','run','once','status','stop')][string]$Cmd = 'status',
      [string]$Config = (Join-Path $PSScriptRoot 'config.json'))
$ErrorActionPreference = 'Stop'
$env:GIT_TERMINAL_PROMPT = '0'                       # never hang on a credential prompt
$D = Join-Path $PSScriptRoot 'data'; $Task = 'CodexWorker'
$Trig = @{ read = 'codex:run'; edit = 'codex:run-edit' }   # explicit authorization labels
$U8 = New-Object Text.UTF8Encoding $false
$Cred = @('-c','credential.helper=','-c','credential.helper=!gh auth git-credential')  # no global git config change
foreach ($s in 'jobs','logs','work') { New-Item -ItemType Directory -Force (Join-Path $D $s) | Out-Null }

function Log($m) { $l = '{0:u} {1}' -f (Get-Date), $m; Write-Host $l; Add-Content (Join-Path $D 'worker.log') $l }
function Exec([string]$exe, [string[]]$a) {          # run native command; stdout back, throw on nonzero
    $e = [IO.Path]::GetTempFileName()
    try { $o = & $exe @a 2>$e; if ($LASTEXITCODE -ne 0) { throw "$exe $($a -join ' ') -> exit $LASTEXITCODE : $(Get-Content $e -Raw)" }; ($o | Out-String).Trim() }
    finally { Remove-Item $e -ErrorAction SilentlyContinue }
}
function ghx  { Exec 'gh'  $args }
function gitx { Exec 'git' $args }
function Cfg {
    if (-not (Test-Path $Config)) { throw "Missing $Config. Copy config.example.json to config.json and edit it." }
    $c = Get-Content $Config -Raw | ConvertFrom-Json
    if (-not $c.allowed_authors) { throw 'config.allowed_authors is required' }
    if ($c.control_repo -notmatch '^[\w.-]+/[\w.-]+$') { throw 'config.control_repo must be owner/name' }
    if (-not $c.work_repo) { $c | Add-Member work_repo $c.control_repo -Force }
    if ($c.work_repo -notmatch '^[\w.-]+/[\w.-]+$') { throw 'config.work_repo must be owner/name' }
    if (-not $c.poll_seconds) { $c | Add-Member poll_seconds 60 -Force }
    if (-not $c.job_timeout_minutes) { $c | Add-Member job_timeout_minutes 30 -Force }
    $c
}
function CodexPath($c) {
    if ($c.codex_path) { return $c.codex_path }
    $g = Get-Command codex -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $g) { throw 'codex not found on PATH (.exe/.cmd). Set codex_path in config.json.' }
    $g.Source
}

# ---------- preflight / install ----------
function Check($name, [scriptblock]$t) {
    try { Write-Host ("OK   {0} {1}" -f $name, (& $t)) } catch { Write-Host ("FAIL {0}: {1}" -f $name, $_.Exception.Message); $script:fails++ }
}
function Preflight {
    $script:fails = 0; $c = Cfg
    Check 'powershell>=5.1' { if ($PSVersionTable.PSVersion -lt [version]'5.1') { throw "found $($PSVersionTable.PSVersion)" }; $PSVersionTable.PSVersion }
    Check 'git'  { gitx --version }
    Check 'gh'   { ghx --version | Select-Object -First 1 }
    Check 'gh auth' { ghx auth status | Out-Null; 'authenticated' }
    foreach ($r in ($c.control_repo, $c.work_repo | Select-Object -Unique)) {
        Check "repo $r" { $v = ghx repo view $r --json isPrivate,viewerPermission | ConvertFrom-Json
            if (-not $v.isPrivate) { throw 'repo must be private' }
            if ($v.viewerPermission -notin 'WRITE','MAINTAIN','ADMIN') { throw "need write access, have $($v.viewerPermission)" }; $v.viewerPermission }
    }
    Check 'codex' { $script:cx = CodexPath $c; Exec $script:cx @('--version') }
    Check 'codex auth' { Exec $script:cx @('login','status') }
    Check 'codex exec flags' { $h = Exec $script:cx @('exec','--help')
        foreach ($f in '--sandbox','--cd','--output-last-message') { if ($h -notmatch [regex]::Escape($f)) { throw "installed codex lacks $f" } }; 'ok' }
    if ($script:fails) { throw "$($script:fails) preflight check(s) failed" }
}
function Install {
    Preflight; $c = Cfg
    foreach ($l in $Trig.Values + 'codex:running','codex:done','codex:failed','codex:uncertain') { ghx label create $l -R $c.control_repo --force --color 5319e7 | Out-Null }
    $act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSCommandPath`" run -Config `"$Config`""
    $trg = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $set = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 99 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    Register-ScheduledTask $Task -Action $act -Trigger $trg -Settings $set -Description 'Codex GitHub worker (current user, limited)' -Force | Out-Null
    Start-ScheduledTask $Task; Write-Host "Installed and started task $Task."
}

# ---------- job state (one JSON file per issue number; the file is the idempotency key) ----------
function JobPath($n) { Join-Path $D "jobs\$n.json" }
function Put($j) { $p = JobPath $j.n; [IO.File]::WriteAllText("$p.tmp", ($j | ConvertTo-Json -Depth 4), $U8); Move-Item "$p.tmp" $p -Force }
function Comment($c, $n, $text) {
    $f = Join-Path $D "c$n.md"; [IO.File]::WriteAllText($f, $text, $U8)
    try { ghx issue comment $n -R $c.control_repo --body-file $f | Out-Null } finally { Remove-Item $f -ErrorAction SilentlyContinue }
}
function Poll($c) {
    foreach ($kind in 'read','edit') {
        $items = ghx issue list -R $c.control_repo --label $Trig[$kind] --state open --limit 20 --json number,title,body,author | ConvertFrom-Json
        foreach ($i in @($items)) {
            $n = $i.number
            if ($c.allowed_authors -notcontains $i.author.login) { Log "ignored #$n : author $($i.author.login) not allowed"; continue }
            if (Test-Path (JobPath $n)) {
                $j = Get-Content (JobPath $n) -Raw | ConvertFrom-Json
                if ($j.state -eq 'reported') {   # label re-added to a finished job: never re-execute
                    ghx issue edit $n -R $c.control_repo --remove-label $Trig[$kind] | Out-Null
                    Comment $c $n "codex-worker: job #$n already ran ($($j.outcome)). Not re-executed. Open a new issue to run again."
                }
                continue
            }
            $prompt = "$($i.title)`n`n$($i.body)"
            $sha = ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($U8.GetBytes($prompt)))) -replace '-',''
            Put ([pscustomobject]@{ n=$n; kind=$kind; title=$i.title; prompt=$prompt; sha=$sha.ToLower(); state='claimed'; outcome=''; result=''; hasChanges=$false; pr=''; posted=$false; created=(Get-Date -Format o) })
            Log "claimed #$n ($kind)"
        }
    }
}

# ---------- execution ----------
function Kill($p) { if (Get-Command taskkill -ErrorAction SilentlyContinue) { & taskkill /PID $p.Id /T /F | Out-Null } else { Stop-Process -Id $p.Id -Force } }
function Prepare($c, $j) {           # may throw on network loss; job stays 'claimed' and is retried (codex never started)
    $repo = Join-Path $D 'work\repo'; $wt = Join-Path $D "work\job-$($j.n)"
    if (-not (Test-Path $repo)) { ghx repo clone $c.work_repo $repo | Out-Null }
    gitx -C $repo worktree prune | Out-Null
    if (Test-Path $wt) { gitx -C $repo worktree remove --force $wt | Out-Null }
    gitx @Cred -C $repo fetch origin --prune | Out-Null
    $base = gitx -C $repo symbolic-ref --short refs/remotes/origin/HEAD
    [string[]]$wa = if ($j.kind -eq 'edit') { @('-b', "codex/issue-$($j.n)") } else { @('--detach') }
    gitx -C $repo worktree add @wa $wt $base | Out-Null
}
function RunCodex($c, $j) {          # never throws for codex failures; records outcome
    $n = $j.n; $repo = Join-Path $D 'work\repo'; $wt = Join-Path $D "work\job-$n"; $log = Join-Path $D "logs\$n"
    [IO.File]::WriteAllText("$log.prompt", $j.prompt, $U8)
    $sb = if ($j.kind -eq 'edit') { 'workspace-write' } else { 'read-only' }
    $a = @('exec','--sandbox',$sb,'--cd',"`"$wt`"",'--output-last-message',"`"$log.last`"")
    if ($c.model) { $a += @('--model', $c.model) }
    $a += '-'                                            # prompt from stdin: no quoting problems
    $save = @{}; foreach ($v in 'GH_TOKEN','GITHUB_TOKEN') { $save[$v] = [Environment]::GetEnvironmentVariable($v); [Environment]::SetEnvironmentVariable($v, $null) }
    try {
        $p = Start-Process (CodexPath $c) -ArgumentList ($a -join ' ') -RedirectStandardInput "$log.prompt" -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err" -NoNewWindow -PassThru
        $null = $p.Handle
        if ($p.WaitForExit([int]$c.job_timeout_minutes * 60000)) { $code = $p.ExitCode } else { Kill $p; $code = 'timeout' }
    } finally { foreach ($v in $save.Keys) { [Environment]::SetEnvironmentVariable($v, $save[$v]) } }
    $last = if (Test-Path "$log.last") { [IO.File]::ReadAllText("$log.last").Trim() } else { '' }
    if ($code -eq 0 -and $last) { $j.outcome = 'done'; $j.result = $last }
    else { $tail = if (Test-Path "$log.err") { (Get-Content "$log.err" -Tail 30) -join "`n" } else { '' }
           $j.outcome = 'failed'; $j.result = "codex exit=$code`n`n$last`n`n$tail" }
    if ($j.kind -eq 'edit' -and $j.outcome -eq 'done' -and (gitx -C $wt status --porcelain)) {
        gitx -C $wt add -A | Out-Null
        gitx -C $wt -c user.name=codex-worker -c user.email=codex-worker@users.noreply.github.com commit -m "codex: issue #$n" | Out-Null
        $j.hasChanges = $true
    }
    try { gitx -C $repo worktree remove --force $wt | Out-Null } catch { Log "worktree cleanup: $($_.Exception.Message)" }
}
function Report($c, $j) {            # idempotent; retried until it succeeds. Never re-runs codex.
    $n = $j.n; $repo = Join-Path $D 'work\repo'; $br = "codex/issue-$n"
    if ($j.hasChanges -and -not $j.pr) {
        gitx @Cred -C $repo push origin $br | Out-Null
        $pr = ghx pr list -R $c.work_repo --head $br --state all --json url --jq '.[0].url'
        if (-not $pr) {
            $bf = Join-Path $D "pr$n.md"; [IO.File]::WriteAllText($bf, "Generated by codex-worker for $($c.control_repo)#$n. Draft. Review before merging.", $U8)
            $t = ("codex #${n}: " + $j.title) -replace '["\r\n]',' '
            $pr = (ghx pr create -R $c.work_repo --draft --head $br --title $t.Substring(0, [Math]::Min(80, $t.Length)) --body-file $bf) -split "`n" | Select-Object -Last 1
            Remove-Item $bf -ErrorAction SilentlyContinue
        }
        $j.pr = $pr; Put $j
    }
    if (-not $j.posted) {
        $r = [string]$j.result; if ($r.Length -gt 60000) { $r = $r.Substring(0, 60000) + "`n...[truncated; full output in data\logs on the worker]" }
        $txt = "codex-worker | job #$n | $($j.kind) | **$($j.outcome)** | prompt sha256 $($j.sha.Substring(0,12))`n`n$r"
        if ($j.pr) { $txt += "`n`nDraft PR (not merged): $($j.pr)" }
        Comment $c $n $txt; $j.posted = $true; Put $j
    }
    ghx issue edit $n -R $c.control_repo --add-label "codex:$($j.outcome)" --remove-label codex:running | Out-Null
    ghx issue close $n -R $c.control_repo | Out-Null
    $j.state = 'reported'; Put $j; Log "reported #$n ($($j.outcome))"
}
function Advance($c, $j) {
    if ($j.state -eq 'claimed') {
        Prepare $c $j
        ghx issue edit $j.n -R $c.control_repo --add-label codex:running --remove-label $Trig[$j.kind] | Out-Null
        $j.state = 'running'; Put $j                      # persisted BEFORE codex starts
        RunCodex $c $j; $j.state = 'executed'; Put $j
    }
    elseif ($j.state -eq 'running') {                     # worker died mid-job: do NOT replay
        $j.outcome = 'uncertain'; $j.result = "The worker was interrupted while this job was running. It was not replayed. Inspect data\logs\$($j.n).* on the worker; open a new issue to retry."
        $j.state = 'executed'; Put $j
    }
    if ($j.state -eq 'executed') { Report $c $j }
}
function Tick($c) {
    try { Poll $c } catch { Log "poll: $($_.Exception.Message)" }
    Get-ChildItem (Join-Path $D jobs) -Filter *.json | Sort-Object { [int]$_.BaseName } | ForEach-Object {
        $j = Get-Content $_.FullName -Raw | ConvertFrom-Json
        if ($j.state -ne 'reported') { try { Advance $c $j } catch { Log "job #$($j.n) ($($j.state)): $($_.Exception.Message)" } }
    }
}
function RunLoop($once) {
    $c = Cfg; $stop = Join-Path $D 'STOP'
    while ($true) {                                        # tolerate boot-time network loss instead of dying
        try { Preflight; break } catch { if ($once) { throw }; Log "preflight failed, retrying in 60s: $($_.Exception.Message)"; Start-Sleep 60 }
    }
    try { $lock = [IO.File]::Open((Join-Path $D 'lock'), 'OpenOrCreate', 'ReadWrite', 'None') } catch { throw 'Another worker instance is already running.' }
    Log "worker started (repo $($c.control_repo), pid $PID)"
    try { while ($true) {
        if (Test-Path $stop) { Remove-Item $stop; Log 'stop requested'; break }
        Tick $c; if ($once) { break }
        for ($i = 0; $i -lt $c.poll_seconds -and -not (Test-Path $stop); $i++) { Start-Sleep 1 }
    } } finally { $lock.Dispose() }
}
function Status {                    # read-only: never touches job state
    try { [IO.File]::Open((Join-Path $D 'lock'), 'Open', 'Read', 'ReadWrite').Dispose(); 'worker: not running' } catch { 'worker: running' }
    Get-ChildItem (Join-Path $D jobs) -Filter *.json | ForEach-Object { Get-Content $_.FullName -Raw | ConvertFrom-Json } |
        Sort-Object n | Select-Object n, kind, state, outcome, pr, title | Format-Table -AutoSize | Out-String -Width 200
}

switch ($Cmd) {
    'preflight' { Preflight }
    'install'   { Install }
    'uninstall' { Stop-ScheduledTask $Task -ErrorAction SilentlyContinue; Unregister-ScheduledTask $Task -Confirm:$false; 'Task removed. Delete this folder to finish rollback.' }
    'run'       { RunLoop $false }
    'once'      { RunLoop $true }
    'stop'      { New-Item -ItemType File -Force (Join-Path $D 'STOP') | Out-Null; 'Stop requested; worker exits after the current job.' }
    'status'    { Status }
}

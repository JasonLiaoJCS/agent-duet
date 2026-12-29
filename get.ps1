# Agent Duet: download (or update) and install in one step.
#   irm https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.ps1 | iex
$ErrorActionPreference = "Stop"
$dir = if ($env:AGENT_DUET_DIR) { $env:AGENT_DUET_DIR } else { Join-Path $HOME "agent-duet" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git is needed. Install Git for Windows, then run this again." }
$python = $null
foreach ($candidate in @(@("py", "-3"), @("python"), @("python3"))) {
    if (Get-Command $candidate[0] -ErrorAction SilentlyContinue) { $python = $candidate; break }
}
if (-not $python) { throw "Python 3.10+ is needed. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again." }
if (Test-Path (Join-Path $dir ".git")) {
    $origin = git -C $dir remote get-url origin
    $branch = git -C $dir branch --show-current
    $changes = git -C $dir status --porcelain --untracked-files=normal
    if ($LASTEXITCODE -ne 0 -or $changes -or $branch -ne "main" -or
        $origin -notmatch '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)JasonLiaoJCS/agent-duet(\.git)?/?$') {
        throw "Expected a clean Agent Duet main checkout at $dir. Nothing was installed. Set AGENT_DUET_DIR to a fresh directory."
    }
    Write-Host "Updating $dir ..."
    git -C $dir pull --ff-only origin main
    if ($LASTEXITCODE -ne 0) { throw "Could not update $dir (git said so above). Nothing was installed." }
    $local = git -C $dir rev-parse HEAD
    $upstream = git -C $dir rev-parse FETCH_HEAD
    if (-not $local -or $local -ne $upstream) { throw "Local commits differ from the official release. Nothing was installed." }
} else {
    Write-Host "Downloading Agent Duet to $dir ..."
    git clone --depth 1 https://github.com/JasonLiaoJCS/agent-duet.git $dir
    if ($LASTEXITCODE -ne 0) { throw "Could not download Agent Duet (git said so above). Nothing was installed." }
}
$installer = Join-Path $dir "agent-duet\scripts\install.py"
$rest = @()
if ($python.Count -gt 1) { $rest = $python[1..($python.Count - 1)] }
# 4.0 defaults to --auto-update on. Omitting it preserves a previous opt-out.
& $python[0] @rest -X utf8 $installer
if ($LASTEXITCODE -ne 0) { throw "The installer reported an error; read the message above." }

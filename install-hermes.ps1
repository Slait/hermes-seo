$ErrorActionPreference = "Stop"

$RepoUrl = if ($env:HERMES_SEO_REPO) { $env:HERMES_SEO_REPO } else { "https://github.com/Slait/hermes-seo.git" }
$Ref = if ($env:HERMES_SEO_REF) { $env:HERMES_SEO_REF } else { "feature/hermes-seo-russia" }
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $HOME ".hermes" }
$InstallDir = Join-Path $HermesHome "seo-russia"
$SkillsDir = Join-Path $HermesHome "skills/seo-russia"
$Marker = ".hermes-seo-russia-managed"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Git is required." }
if (-not (Get-Command hermes -ErrorAction SilentlyContinue)) { throw "Hermes Agent CLI is required (hermes not found on PATH)." }

New-Item -ItemType Directory -Force -Path $HermesHome | Out-Null
if (Test-Path (Join-Path $InstallDir ".git")) {
    $Status = git -C $InstallDir status --porcelain
    if ($Status) { throw "Refusing to update $InstallDir: local changes are present. Commit or back them up first." }
    git -C $InstallDir fetch origin "+refs/heads/$Ref:refs/remotes/origin/$Ref"
    if ($LASTEXITCODE -ne 0) { throw "git fetch failed." }
    git -C $InstallDir checkout -B $Ref "origin/$Ref"
    if ($LASTEXITCODE -ne 0) { throw "git checkout failed." }
} else {
    if (Test-Path $InstallDir) { throw "Refusing to overwrite non-Git path: $InstallDir" }
    git clone --depth 1 --branch $Ref $RepoUrl $InstallDir
    if ($LASTEXITCODE -ne 0) { throw "git clone failed." }
}

if ((Test-Path $SkillsDir) -and -not (Test-Path (Join-Path $SkillsDir $Marker))) {
    throw "Refusing to overwrite existing unmanaged skills directory: $SkillsDir"
}

Write-Host "Preparing the isolated Python runtime (Chromium is optional)..."
& (Join-Path $InstallDir "scripts/hermes-seo.ps1") setup --skip-browser
if ($LASTEXITCODE -ne 0) {
    throw "Runtime setup failed. The previous installed Skills were left untouched."
}
if (Test-Path $SkillsDir) {
    $BackupRoot = Join-Path $HermesHome "cache"
    New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null
    $Backup = Join-Path $BackupRoot ("seo-russia-skills-backup-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
    Move-Item $SkillsDir $Backup
    Write-Host "Previous managed skills backed up to: $Backup"
}
New-Item -ItemType Directory -Force -Path $SkillsDir | Out-Null
Copy-Item (Join-Path $InstallDir "hermes/skills/*") $SkillsDir -Recurse -Force
New-Item -ItemType File -Path (Join-Path $SkillsDir $Marker) -Force | Out-Null

Write-Host "Hermes SEO Russia installed."
Write-Host "Repository: $InstallDir"
Write-Host "Skills:     $SkillsDir"
Write-Host "Run:        hermes skills list"
Write-Host "Runtime:    $InstallDir/scripts/hermes-seo.ps1 doctor --json"
Write-Host "Optional browser rendering: $InstallDir/scripts/hermes-seo.ps1 setup"

$ErrorActionPreference = "Stop"

$ScriptsDir = $PSScriptRoot
$RepoRoot = Split-Path -Parent $ScriptsDir
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $HOME ".hermes" }

$env:HERMES_SEO_MODE = "1"
$env:HERMES_SEO_ROOT = $RepoRoot
if (-not $env:HERMES_SEO_DATA_DIR) {
    $env:HERMES_SEO_DATA_DIR = Join-Path $HermesHome "seo-russia-data"
}
if (-not $env:HERMES_SEO_PROFILE_DIR -and -not $env:CLAUDE_SEO_PROFILE_DIR) {
    $env:HERMES_SEO_PROFILE_DIR = Join-Path $HOME ".config/hermes-seo-russia"
}
$env:CLAUDE_PLUGIN_ROOT = $RepoRoot
if (-not $env:CLAUDE_PLUGIN_DATA) { $env:CLAUDE_PLUGIN_DATA = $env:HERMES_SEO_DATA_DIR }

$Runtime = Join-Path $ScriptsDir "runtime.py"
$Candidates = [System.Collections.Generic.List[object]]::new()
if ($env:HERMES_SEO_PYTHON) { $Candidates.Add(@($env:HERMES_SEO_PYTHON)) }
elseif ($env:CLAUDE_SEO_PYTHON) { $Candidates.Add(@($env:CLAUDE_SEO_PYTHON)) }
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($Minor in 14..11) { $Candidates.Add(@("py", "-3.$Minor")) }
}
if (Get-Command python3 -ErrorAction SilentlyContinue) { $Candidates.Add(@("python3")) }
if (Get-Command python -ErrorAction SilentlyContinue) { $Candidates.Add(@("python")) }

foreach ($Candidate in $Candidates) {
    $Exe = $Candidate[0]
    $Prefix = @()
    if ($Candidate.Count -gt 1) { $Prefix = $Candidate[1..($Candidate.Count - 1)] }
    try {
        $Version = (& $Exe @Prefix -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null | Out-String).Trim()
        if ($Version -match '^3\.(11|12|13|14)$') {
            & $Exe @Prefix $Runtime @args
            exit $LASTEXITCODE
        }
    } catch {
        continue
    }
}
Write-Error "Hermes SEO Russia requires Python 3.11-3.14. Set HERMES_SEO_PYTHON to a supported interpreter."
exit 2

$ErrorActionPreference = "Stop"

function Resolve-HermesPath([string]$Path) {
    if ($Path -eq "~") {
        $Path = $HOME
    } elseif ($Path.StartsWith("~/") -or $Path.StartsWith("~\")) {
        $Path = Join-Path $HOME $Path.Substring(2)
    }
    return [System.IO.Path]::GetFullPath($Path)
}

$ScriptsDir = $PSScriptRoot
$RepoRoot = Resolve-HermesPath (Split-Path -Parent $ScriptsDir)
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $HOME ".hermes" }
$HermesHome = Resolve-HermesPath $HermesHome

$env:HERMES_SEO_MODE = "1"
$env:HERMES_SEO_ROOT = $RepoRoot
if (-not $env:HERMES_SEO_DATA_DIR) {
    $env:HERMES_SEO_DATA_DIR = Join-Path $HermesHome "seo-russia-data"
}
$env:HERMES_SEO_DATA_DIR = Resolve-HermesPath $env:HERMES_SEO_DATA_DIR
if (-not $env:HERMES_SEO_PROFILE_DIR) {
    $env:HERMES_SEO_PROFILE_DIR = Join-Path $HOME ".config/hermes-seo-russia"
}
$env:HERMES_SEO_PROFILE_DIR = Resolve-HermesPath $env:HERMES_SEO_PROFILE_DIR

$Runtime = Join-Path $ScriptsDir "runtime.py"
if ($env:HERMES_SEO_PYTHON) {
    $Version = (& $env:HERMES_SEO_PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $Version -notmatch '^3\.(11|12|13|14)$') {
        [Console]::Error.WriteLine("HERMES_SEO_PYTHON must be Python 3.11-3.14. Found: $Version")
        exit 2
    }
    & $env:HERMES_SEO_PYTHON $Runtime @args
    exit $LASTEXITCODE
}

$Candidates = [System.Collections.Generic.List[object]]::new()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $Candidates.Add(@("py", "-3"))
    foreach ($Minor in 14..11) { $Candidates.Add(@("py", "-3.$Minor")) }
}
if (Get-Command python3 -ErrorAction SilentlyContinue) { $Candidates.Add(@("python3")) }
if (Get-Command python -ErrorAction SilentlyContinue) { $Candidates.Add(@("python")) }

$Seen = [System.Collections.Generic.List[string]]::new()
foreach ($Candidate in $Candidates) {
    $Exe = $Candidate[0]
    $Prefix = @()
    if ($Candidate.Count -gt 1) { $Prefix = $Candidate[1..($Candidate.Count - 1)] }
    try {
        $Version = (& $Exe @Prefix -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null | Out-String).Trim()
        if ($LASTEXITCODE -eq 0 -and $Version -match '^3\.(11|12|13|14)$') {
            & $Exe @Prefix $Runtime @args
            exit $LASTEXITCODE
        }
        if ($Version) { $Seen.Add("$Version ($Exe)") }
    } catch {
        continue
    }
}

[Console]::Error.WriteLine("Hermes SEO Russia requires Python 3.11-3.14. Found: $($Seen -join ', '). Install a supported Python or set HERMES_SEO_PYTHON.")
exit 2

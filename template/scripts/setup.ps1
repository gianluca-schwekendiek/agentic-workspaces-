#Requires -Version 7.4
<#
.SYNOPSIS
Sets up this workspace on Windows 11 (ADR-015).

.DESCRIPTION
1. Installs missing tools from scripts/bootstrap.psd1 with winget (exact
   versions) and upgrades tools below their minimum version.
2. Installs Copier as a uv tool (exact version).
3. Prepares the workspace: Python from .python-version, `uv sync --frozen`,
   .env from .env.example (if missing), `agentic-sync`, git hooks from
   .githooks (core.hooksPath, ADR-017), pinned downloads from the Vendor list
   in bootstrap.psd1 (SHA256-checked, ADR-018).
4. With -PullModels: pulls the models of local Ollama profiles.

Every system change asks for confirmation (ConfirmImpact High). Use -Yes to
skip the questions, -WhatIf for a dry run. Installed tools that already meet
the minimum version are left alone, even if they differ from the pin.

.PARAMETER Yes
Do not ask for confirmation.

.PARAMETER SkipTools
Skip step 1 (tool installation).

.PARAMETER PullModels
Pull the models of all profiles whose provider is a local Ollama server.

.EXAMPLE
./scripts/setup.ps1

.EXAMPLE
./scripts/setup.ps1 -Yes -PullModels
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [switch] $Yes,
    [switch] $SkipTools,
    [switch] $PullModels
)

Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'
$InformationPreference = 'Continue'
if ($Yes) {
    $ConfirmPreference = 'None'
}

Import-Module -Name (Join-Path -Path $PSScriptRoot -ChildPath 'lib/Workspace.psm1') -Force

$root = Get-WorkspaceRoot
$config = Import-BootstrapConfig -Root $root
$failures = [System.Collections.Generic.List[string]]::new()
$rebootNeeded = $false

function Invoke-Checked {
    # Runs a native command and records a failure instead of stopping.
    param(
        [Parameter(Mandatory)] [string] $Label,
        [Parameter(Mandatory)] [string] $FilePath,
        [string[]] $ArgumentList = @()
    )
    & $FilePath @ArgumentList | Out-Host
    if ($LASTEXITCODE -ne 0) {
        $failures.Add("${Label}: exit $LASTEXITCODE")
        return $false
    }
    return $true
}

# --- 1. Tools -----------------------------------------------------------------
if (-not $SkipTools) {
    Write-Information -MessageData '== Tools'
    $winget = Get-Command -Name 'winget' -CommandType Application -ErrorAction SilentlyContinue
    foreach ($tool in $config.Tools) {
        $detected = Get-ToolVersion -Tool $tool
        $state = Test-ToolVersion -Tool $tool -Detected $detected
        $label = "$($tool.Name) ($($tool.WingetId) $($tool.Version))"
        if ($state -notin 'missing', 'too-old') {
            Write-Information -MessageData "ok      $($tool.Name) $($detected.Version)"
            continue
        }
        if ($tool.ContainsKey('Detect') -and $tool.Detect -eq 'pwsh') {
            # This script already runs in PowerShell 7; an upgrade needs a new session.
            $failures.Add("$($tool.Name) $($detected.Version) is below $($tool.MinVersion); run: winget upgrade --id $($tool.WingetId) --exact --version $($tool.Version)")
            continue
        }
        if ($null -eq $winget) {
            $failures.Add("winget not found; install $label manually")
            continue
        }
        $action = if ($state -eq 'missing') { 'install' } else { 'upgrade' }
        if (-not $PSCmdlet.ShouldProcess($label, "winget $action")) {
            if (-not $tool.Required) {
                Write-Information -MessageData "skipped $($tool.Name) (optional)"
            }
            else {
                $failures.Add("$($tool.Name) not installed (declined)")
            }
            continue
        }
        $result = Invoke-Winget -Action $action -Id $tool.WingetId -Version $tool.Version
        if ($result -eq 'reboot') {
            $rebootNeeded = $true
        }
        elseif ($result -ne 'ok') {
            $failures.Add("winget $action $label $result")
        }
    }
    Sync-SessionPath
}

# --- 2. Copier ----------------------------------------------------------------
Write-Information -MessageData '== Copier'
$uv = Get-Command -Name 'uv' -CommandType Application -ErrorAction SilentlyContinue
if ($null -eq $uv) {
    $failures.Add('uv not found; workspace steps skipped')
}
else {
    $copier = Get-ToolVersion -Tool @{ Command = 'copier'; VersionArgs = @('--version') }
    $wanted = ConvertTo-ToolVersion -Text $config.Copier.Version
    if ($copier.Found -and $copier.Version -eq $wanted) {
        Write-Information -MessageData "ok      copier $($copier.Version)"
    }
    elseif ($PSCmdlet.ShouldProcess("copier==$($config.Copier.Version)", 'uv tool install')) {
        $null = Invoke-Checked -Label 'uv tool install copier' -FilePath 'uv' -ArgumentList @(
            'tool', 'install', '--force', "copier==$($config.Copier.Version)"
        )
    }

    # --- 3. Workspace ---------------------------------------------------------
    Write-Information -MessageData '== Workspace'
    Push-Location -LiteralPath $root
    try {
        if ($PSCmdlet.ShouldProcess($root, 'uv python install; uv sync --frozen')) {
            if (Invoke-Checked -Label 'uv python install' -FilePath 'uv' -ArgumentList @('python', 'install')) {
                $null = Invoke-Checked -Label 'uv sync' -FilePath 'uv' -ArgumentList @('sync', '--frozen')
            }
        }

        $envFile = Join-Path -Path $root -ChildPath '.env'
        $envExample = Join-Path -Path $root -ChildPath '.env.example'
        if (-not (Test-Path -LiteralPath $envFile) -and (Test-Path -LiteralPath $envExample)) {
            if ($PSCmdlet.ShouldProcess($envFile, 'Create from .env.example')) {
                Copy-Item -LiteralPath $envExample -Destination $envFile
                Write-Information -MessageData 'created .env - fill in the values you need'
            }
        }

        if ($PSCmdlet.ShouldProcess($root, 'agentic-sync')) {
            $null = Invoke-Checked -Label 'agentic-sync' -FilePath 'uv' -ArgumentList @(
                'run', '--frozen', 'agentic-sync'
            )
        }

        $git = Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue
        if ($null -ne $git -and (Test-Path -LiteralPath (Join-Path -Path $root -ChildPath '.githooks'))) {
            & git -C $root rev-parse --is-inside-work-tree 2>$null | Out-Null
            if ($LASTEXITCODE -ne 0) {
                Write-Information -MessageData 'skipped git hooks (no git repository yet; run setup.ps1 again after git init)'
            }
            elseif ((& git -C $root config --get core.hooksPath) -eq '.githooks') {
                Write-Information -MessageData 'ok      git hooks (.githooks)'
            }
            elseif ($PSCmdlet.ShouldProcess($root, 'git config core.hooksPath .githooks')) {
                $null = Invoke-Checked -Label 'git config core.hooksPath' -FilePath 'git' -ArgumentList @(
                    '-C', $root, 'config', 'core.hooksPath', '.githooks'
                )
            }
        }

        # Pinned downloads (MCP server bundles that are on no registry).
        foreach ($item in @($config.Vendor)) {
            $target = Join-Path -Path $root -ChildPath $item.Path
            if ((Test-Path -LiteralPath $target) -and
                (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -eq $item.Sha256) {
                Write-Information -MessageData "ok      $($item.Name) $($item.Version)"
                continue
            }
            if (-not $PSCmdlet.ShouldProcess($item.Url, "Download to $($item.Path)")) {
                continue
            }
            $temp = "$target.download"
            try {
                $null = New-Item -ItemType Directory -Path (Split-Path -Path $target -Parent) -Force
                Invoke-WebRequest -Uri $item.Url -OutFile $temp
                $hash = (Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash
                if ($hash -ne $item.Sha256) {
                    $failures.Add("$($item.Name): SHA256 mismatch ($hash), file discarded")
                }
                else {
                    Move-Item -LiteralPath $temp -Destination $target -Force
                    Write-Information -MessageData "ok      $($item.Name) $($item.Version) downloaded"
                }
            }
            catch {
                $failures.Add("$($item.Name): $($_.Exception.Message)")
            }
            finally {
                Remove-Item -LiteralPath $temp -ErrorAction SilentlyContinue
            }
        }

        # --- 4. Models --------------------------------------------------------
        if ($PullModels) {
            Write-Information -MessageData '== Models'
            $ollama = Get-Command -Name 'ollama' -CommandType Application -ErrorAction SilentlyContinue
            if ($null -eq $ollama) {
                $failures.Add('ollama not found; -PullModels skipped')
            }
            else {
                $profiles = (Get-ModelProfile -Root $root).profiles
                $models = foreach ($property in $profiles.PSObject.Properties) {
                    $profileData = $property.Value
                    if ($profileData.provider -like 'ollama-local*') {
                        $profileData.models
                    }
                }
                foreach ($model in @($models | Sort-Object -Unique)) {
                    if ($PSCmdlet.ShouldProcess($model, 'ollama pull')) {
                        $null = Invoke-Checked -Label "ollama pull $model" -FilePath 'ollama' -ArgumentList @('pull', $model)
                    }
                }
            }
        }
    }
    finally {
        Pop-Location
    }
}

# --- Result -------------------------------------------------------------------
if ($rebootNeeded) {
    Write-Warning -Message 'A winget installation requires a restart to finish.'
}
if ($failures.Count -gt 0) {
    foreach ($failure in $failures) {
        Write-Warning -Message $failure
    }
    Write-Information -MessageData 'Setup finished with problems; see warnings above, then run ./scripts/doctor.ps1'
    exit 1
}
Write-Information -MessageData 'Setup finished. Check with ./scripts/doctor.ps1'

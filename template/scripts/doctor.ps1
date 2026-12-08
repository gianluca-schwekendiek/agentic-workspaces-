#Requires -Version 7.4
<#
.SYNOPSIS
Checks this workspace and its tools without changing anything (ADR-015).

.DESCRIPTION
Reports ok / warn / fail per check:
- tools from scripts/bootstrap.psd1 (presence, minimum version, pin)
- Copier version
- generated adapters up to date (`agentic-sync --check`)
- policy engine answers and how long one hook call takes
- .env and the secrets referenced by model profiles and .mcp.json
- vendored files (pinned downloads such as MCP server bundles)
- Claude Code user settings that would override a model profile
- Ollama server, version and the models of local profiles
- knowledge vault path
- git hooks active (core.hooksPath = .githooks)
Exit code 1 if any check fails.

.PARAMETER PassThru
Return the result objects instead of a table.

.EXAMPLE
./scripts/doctor.ps1
#>
[CmdletBinding()]
param(
    [switch] $PassThru
)

Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'

Import-Module -Name (Join-Path -Path $PSScriptRoot -ChildPath 'lib/Workspace.psm1') -Force

$root = Get-WorkspaceRoot
$config = Import-BootstrapConfig -Root $root
$results = [System.Collections.Generic.List[pscustomobject]]::new()

function Add-Result {
    param(
        [Parameter(Mandatory)] [string] $Check,
        [Parameter(Mandatory)] [ValidateSet('ok', 'warn', 'fail')] [string] $Status,
        [string] $Detail = ''
    )
    $results.Add([pscustomobject]@{ Check = $Check; Status = $Status; Detail = $Detail })
}

# --- Tools --------------------------------------------------------------------
foreach ($tool in $config.Tools) {
    $detected = Get-ToolVersion -Tool $tool
    $state = Test-ToolVersion -Tool $tool -Detected $detected
    $missingStatus = if ($tool.Required) { 'fail' } else { 'warn' }
    switch ($state) {
        'missing' { Add-Result -Check $tool.Name -Status $missingStatus -Detail "not found ($($tool.Purpose))" }
        'unknown' { Add-Result -Check $tool.Name -Status 'warn' -Detail "version not readable at $($detected.Source)" }
        'too-old' { Add-Result -Check $tool.Name -Status 'fail' -Detail "$($detected.Version) < minimum $($tool.MinVersion)" }
        'other' { Add-Result -Check $tool.Name -Status 'warn' -Detail "$($detected.Version), pinned $($tool.Version)" }
        'pinned' { Add-Result -Check $tool.Name -Status 'ok' -Detail "$($detected.Version)" }
    }
}

$copier = Get-ToolVersion -Tool @{ Command = 'copier'; VersionArgs = @('--version') }
$copierPin = ConvertTo-ToolVersion -Text $config.Copier.Version
if (-not $copier.Found) {
    Add-Result -Check 'Copier' -Status 'warn' -Detail "not found; needed for copier update (uv tool install copier==$($config.Copier.Version))"
}
elseif ($copier.Version -ne $copierPin) {
    Add-Result -Check 'Copier' -Status 'warn' -Detail "$($copier.Version), pinned $($config.Copier.Version)"
}
else {
    Add-Result -Check 'Copier' -Status 'ok' -Detail "$($copier.Version)"
}

# --- Workspace ----------------------------------------------------------------
$uvFound = $null -ne (Get-Command -Name 'uv' -CommandType Application -ErrorAction SilentlyContinue)
$modelData = $null
if ($uvFound) {
    $syncOutput = & uv run --project $root --frozen --quiet agentic-sync --root $root --check 2>&1 | Out-String
    switch ($LASTEXITCODE) {
        0 { Add-Result -Check 'Adapters' -Status 'ok' -Detail 'up to date' }
        1 { Add-Result -Check 'Adapters' -Status 'fail' -Detail "out of date; run: uv run --frozen agentic-sync`n$($syncOutput.Trim())" }
        default { Add-Result -Check 'Adapters' -Status 'fail' -Detail $syncOutput.Trim() }
    }

    $policyArgs = @(
        'run', '--project', $root, '--frozen', '--quiet', 'policy', '--root', $root,
        'check', '--tool', 'read_file', '--args', '{}', '--no-audit'
    )
    $policyOutput = $null
    $elapsed = Measure-Command -Expression { $script:policyOutput = & uv @policyArgs 2>&1 | Out-String }
    $seconds = [math]::Round($elapsed.TotalSeconds, 2)
    try {
        $decision = ($policyOutput | ConvertFrom-Json).decision
    }
    catch {
        $decision = "unreadable output: $($policyOutput.Trim())"
    }
    if ($decision -ne 'allow') {
        Add-Result -Check 'Policy engine' -Status 'fail' -Detail "read_file -> $decision"
    }
    elseif ($seconds -gt $config.Workspace.HookWarnSeconds) {
        Add-Result -Check 'Policy engine' -Status 'warn' -Detail "hook call takes ${seconds}s (> $($config.Workspace.HookWarnSeconds)s)"
    }
    else {
        Add-Result -Check 'Policy engine' -Status 'ok' -Detail "hook call ${seconds}s"
    }

    try {
        $modelData = Get-ModelProfile -Root $root
        Add-Result -Check 'Model profiles' -Status 'ok' -Detail "active: $($modelData.active_profile)"
    }
    catch {
        Add-Result -Check 'Model profiles' -Status 'fail' -Detail "$_"
    }
}
else {
    Add-Result -Check 'Adapters' -Status 'fail' -Detail 'uv missing; not checked'
}

# --- Secrets ------------------------------------------------------------------
$envFile = Join-Path -Path $root -ChildPath '.env'
$dotEnv = Read-DotEnv -Path $envFile
if (Test-Path -LiteralPath $envFile) {
    Add-Result -Check '.env' -Status 'ok' -Detail 'present'
}
else {
    Add-Result -Check '.env' -Status 'warn' -Detail 'missing; copy .env.example (setup.ps1 does this)'
}

# Variable name -> where it is used
$needed = @{}
function Add-Need {
    param([Parameter(Mandatory)] [string] $Name, [Parameter(Mandatory)] [string] $UsedBy)
    if (-not $needed.ContainsKey($Name)) {
        $needed[$Name] = [System.Collections.Generic.SortedSet[string]]::new()
    }
    $null = $needed[$Name].Add($UsedBy)
}
if ($null -ne $modelData) {
    foreach ($property in $modelData.profiles.PSObject.Properties) {
        $claude = $property.Value.claude_code
        if ($null -eq $claude) {
            continue
        }
        foreach ($secret in $claude.secret_env.PSObject.Properties) {
            Add-Need -Name ([string]$secret.Value) -UsedBy "profile $($property.Name)"
        }
    }
}
# ${VAR:-default} references are optional and not reported.
foreach ($reference in @(Get-McpEnvReference -Root $root)) {
    if (-not $reference.HasDefault) {
        Add-Need -Name $reference.Name -UsedBy '.mcp.json'
    }
}
foreach ($name in ($needed.Keys | Sort-Object)) {
    $value = [Environment]::GetEnvironmentVariable($name)
    if ([string]::IsNullOrEmpty($value) -and $dotEnv.ContainsKey($name)) {
        $value = $dotEnv[$name]
    }
    $usedBy = ($needed[$name] -join ', ')
    if ([string]::IsNullOrEmpty($value)) {
        Add-Result -Check "Secret $name" -Status 'warn' -Detail "not set (used by $usedBy)"
    }
    else {
        Add-Result -Check "Secret $name" -Status 'ok' -Detail "set (used by $usedBy)"
    }
}

# --- Claude Code user settings ------------------------------------------------
if ($config.Workspace.AdapterClaudeCode -and $null -ne $modelData) {
    $configDir = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path -Path $HOME -ChildPath '.claude' }
    $userSettings = Join-Path -Path $configDir -ChildPath 'settings.json'
    $profileKeys = foreach ($property in $modelData.profiles.PSObject.Properties) {
        $claude = $property.Value.claude_code
        if ($null -ne $claude) {
            $claude.env.PSObject.Properties | ForEach-Object { $_.Name }
            $claude.secret_env.PSObject.Properties | ForEach-Object { $_.Name }
        }
    }
    $conflicts = @()
    if (Test-Path -LiteralPath $userSettings) {
        try {
            $settings = Get-Content -LiteralPath $userSettings -Raw -Encoding utf8 | ConvertFrom-Json
            if ($null -ne $settings.PSObject.Properties['env']) {
                $conflicts = @($settings.env.PSObject.Properties | ForEach-Object { $_.Name } |
                        Where-Object { $_ -in $profileKeys })
            }
        }
        catch {
            Add-Result -Check 'Claude user settings' -Status 'warn' -Detail "unreadable: $userSettings"
        }
    }
    if ($conflicts.Count -gt 0) {
        Add-Result -Check 'Claude user settings' -Status 'warn' -Detail "env in $userSettings overrides profiles: $($conflicts -join ', ')"
    }
    else {
        Add-Result -Check 'Claude user settings' -Status 'ok' -Detail 'no env overrides of profile variables'
    }
}

# --- Ollama -------------------------------------------------------------------
if ($config.Workspace.LocalRuntime -eq 'ollama' -and $null -ne $modelData) {
    $localProfiles = @($modelData.profiles.PSObject.Properties | Where-Object { $_.Value.provider -like 'ollama-local*' })
    $baseUrls = @($localProfiles | ForEach-Object { $_.Value.base_url } | Sort-Object -Unique)
    foreach ($baseUrl in $baseUrls) {
        try {
            $server = Invoke-RestMethod -Uri "$($baseUrl.TrimEnd('/'))/api/version" -TimeoutSec 5
            $serverVersion = ConvertTo-ToolVersion -Text ([string]$server.version)
            if ($null -ne $serverVersion -and $serverVersion -ge [version]'0.14.0') {
                Add-Result -Check "Ollama server $baseUrl" -Status 'ok' -Detail "$serverVersion"
            }
            else {
                Add-Result -Check "Ollama server $baseUrl" -Status 'fail' -Detail "$($server.version) < 0.14.0 (no Anthropic API)"
            }
            $tags = Invoke-RestMethod -Uri "$($baseUrl.TrimEnd('/'))/api/tags" -TimeoutSec 5
            $available = @($tags.models | ForEach-Object { $_.name })
            $wanted = @($localProfiles | Where-Object { $_.Value.base_url -eq $baseUrl } |
                    ForEach-Object { $_.Value.models } | Sort-Object -Unique)
            foreach ($model in $wanted) {
                $fullName = if ($model.Contains(':')) { $model } else { "${model}:latest" }
                if ($available -contains $fullName) {
                    Add-Result -Check "Model $model" -Status 'ok' -Detail 'available'
                }
                else {
                    Add-Result -Check "Model $model" -Status 'warn' -Detail 'not pulled; ./scripts/setup.ps1 -PullModels'
                }
            }
        }
        catch {
            Add-Result -Check "Ollama server $baseUrl" -Status 'warn' -Detail "not reachable: $($_.Exception.Message)"
        }
    }
}

# --- Vendored files -----------------------------------------------------------
foreach ($item in @($config.Vendor)) {
    $path = Join-Path -Path $root -ChildPath $item.Path
    if (-not (Test-Path -LiteralPath $path)) {
        Add-Result -Check $item.Name -Status 'warn' -Detail "missing: $($item.Path); run ./scripts/setup.ps1"
        continue
    }
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    if ($hash -eq $item.Sha256) {
        Add-Result -Check $item.Name -Status 'ok' -Detail "$($item.Version) ($($item.Path))"
    }
    else {
        Add-Result -Check $item.Name -Status 'fail' -Detail "SHA256 mismatch: $($item.Path)"
    }
}

# --- Vault --------------------------------------------------------------------
$vault = $config.Workspace.KnowledgePath
if (-not [IO.Path]::IsPathRooted($vault)) {
    $vault = Join-Path -Path $root -ChildPath $vault
}
if (Test-Path -LiteralPath $vault -PathType Container) {
    Add-Result -Check 'Knowledge vault' -Status 'ok' -Detail $vault
}
else {
    Add-Result -Check 'Knowledge vault' -Status 'warn' -Detail "missing: $vault"
}

# --- Git hooks ----------------------------------------------------------------
if ($null -ne (Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue)) {
    $hooksPath = & git -C $root config --get core.hooksPath 2>$null
    if ($hooksPath -eq '.githooks') {
        Add-Result -Check 'Git hooks' -Status 'ok' -Detail '.githooks'
    }
    else {
        Add-Result -Check 'Git hooks' -Status 'warn' -Detail 'not active; run ./scripts/setup.ps1'
    }
}

# --- Output -------------------------------------------------------------------
if ($PassThru) {
    $results
}
else {
    # As string: `exit` would otherwise cut off the deferred table output.
    ($results | Format-Table -AutoSize -Wrap | Out-String -Width 200).TrimEnd()
}
$failed = @($results | Where-Object { $_.Status -eq 'fail' }).Count
exit ([int]($failed -gt 0))

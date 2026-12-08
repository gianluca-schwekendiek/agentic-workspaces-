#Requires -Version 7.4
<#
.SYNOPSIS
Starts Claude Code with a model profile from models.yaml (ADR-016).

.DESCRIPTION
Reads the merged profiles (models.yaml + models.local.yaml) via
`agentic-models`, sets the profile's environment variables for the Claude
Code process only and restores the previous values afterwards.

Secrets are referenced by variable name (secret_env) and taken from the
process environment or from .env. A missing secret is a warning: Claude Code
may still use its own login (for example a claude.ai subscription).

Variables that another profile sets but this one does not are cleared, so a
previously used profile cannot leak (for example ANTHROPIC_BASE_URL).

Variables referenced in .mcp.json (${VAR}, ${VAR:-default}) that are not set
in the process environment are taken from .env, because Claude Code does not
read .env (ADR-018). Claude Code runs in the workspace root, so relative paths
in .mcp.json resolve there.

.PARAMETER ModelProfile
Profile name; default is active_profile from models.yaml / models.local.yaml.

.PARAMETER List
List the profiles and exit.

.PARAMETER ClaudeArgs
Remaining arguments, passed to claude unchanged.

.EXAMPLE
./scripts/start-claude.ps1

.EXAMPLE
./scripts/start-claude.ps1 -ModelProfile local -- --continue
#>
[CmdletBinding(PositionalBinding = $false)]
param(
    [string] $ModelProfile,
    [switch] $List,
    [Parameter(ValueFromRemainingArguments)]
    [string[]] $ClaudeArgs = @()
)

Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'

Import-Module -Name (Join-Path -Path $PSScriptRoot -ChildPath 'lib/Workspace.psm1') -Force

$root = Get-WorkspaceRoot
$data = Get-ModelProfile -Root $root

if ($List) {
    $data.profiles.PSObject.Properties | ForEach-Object {
        [pscustomobject]@{
            Profile     = $_.Name
            Active      = $_.Name -eq $data.active_profile
            ClaudeCode  = $null -ne $_.Value.claude_code
            Provider    = $_.Value.provider
            Description = $_.Value.description
        }
    } | Format-Table -AutoSize | Out-String -Width 200
    exit 0
}

if (-not $ModelProfile) {
    $ModelProfile = $data.active_profile
}
$selected = $data.profiles.PSObject.Properties[$ModelProfile]
if ($null -eq $selected) {
    throw "Unknown profile '$ModelProfile'. Use -List."
}
$claude = $selected.Value.claude_code
if ($null -eq $claude) {
    throw "Profile '$ModelProfile' uses provider '$($selected.Value.provider)' without an Anthropic-compatible API."
}
$claudeCommand = Get-Command -Name 'claude' -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($null -eq $claudeCommand) {
    throw 'claude not found. Run ./scripts/setup.ps1'
}

# Every variable any profile manages.
$managed = [System.Collections.Generic.SortedSet[string]]::new()
foreach ($property in $data.profiles.PSObject.Properties) {
    $other = $property.Value.claude_code
    if ($null -ne $other) {
        foreach ($entry in @($other.env.PSObject.Properties) + @($other.secret_env.PSObject.Properties)) {
            $null = $managed.Add($entry.Name)
        }
    }
}

# Target values; $null means "unset".
$dotEnv = Read-DotEnv -Path (Join-Path -Path $root -ChildPath '.env')
$target = @{}
foreach ($name in $managed) {
    $target[$name] = $null
}
foreach ($entry in $claude.env.PSObject.Properties) {
    $target[$entry.Name] = if ([string]::IsNullOrEmpty($entry.Value)) { $null } else { [string]$entry.Value }
}
foreach ($entry in $claude.secret_env.PSObject.Properties) {
    $source = [string]$entry.Value
    $value = [Environment]::GetEnvironmentVariable($source)
    if ([string]::IsNullOrEmpty($value) -and $dotEnv.ContainsKey($source)) {
        $value = $dotEnv[$source]
    }
    if ([string]::IsNullOrEmpty($value)) {
        Write-Warning -Message "$source is not set (process environment or .env); $($entry.Name) stays unset."
        $value = $null
    }
    $target[$entry.Name] = $value
}

# .mcp.json variables from .env, unless set in the process or by the profile.
foreach ($reference in @(Get-McpEnvReference -Root $root)) {
    $name = $reference.Name
    if ($target.ContainsKey($name) -or -not [string]::IsNullOrEmpty([Environment]::GetEnvironmentVariable($name))) {
        continue
    }
    if ($dotEnv.ContainsKey($name) -and -not [string]::IsNullOrEmpty($dotEnv[$name])) {
        $target[$name] = $dotEnv[$name]
    }
}

function Set-ProcessVariable {
    # $null or '' removes the variable (PowerShell would pass $null to .NET as '').
    [CmdletBinding(SupportsShouldProcess)]
    param([Parameter(Mandatory)] [string] $Name, [AllowNull()] [string] $Value)
    if (-not $PSCmdlet.ShouldProcess("Env:$Name", 'Set for this process')) {
        return
    }
    if ([string]::IsNullOrEmpty($Value)) {
        Remove-Item -LiteralPath "Env:$Name" -ErrorAction SilentlyContinue
    }
    else {
        Set-Item -LiteralPath "Env:$Name" -Value $Value
    }
}

$previous = @{}
foreach ($name in $target.Keys) {
    $previous[$name] = [Environment]::GetEnvironmentVariable($name)
}

$exitCode = 0
Push-Location -LiteralPath $root
try {
    foreach ($name in $target.Keys) {
        Set-ProcessVariable -Name $name -Value $target[$name]
    }
    Write-Verbose -Message "Profile '$ModelProfile': $(($claude.env.PSObject.Properties | ForEach-Object { $_.Name }) -join ', ')"
    & $claudeCommand.Source @ClaudeArgs
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
    foreach ($name in $previous.Keys) {
        Set-ProcessVariable -Name $name -Value $previous[$name]
    }
}
exit $exitCode

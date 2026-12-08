#Requires -Version 7.4
# Shared helpers for setup.ps1, doctor.ps1 and start-claude.ps1.

Set-StrictMode -Version 3.0

# winget exit codes that mean "nothing to do" (see winget-cli returnCodes.md).
$script:WingetOkCodes = @(
    0
    -1978335135 # APPINSTALLER_CLI_ERROR_PACKAGE_ALREADY_INSTALLED
    -1978335189 # APPINSTALLER_CLI_ERROR_UPDATE_NOT_APPLICABLE
    -1978334963 # APPINSTALLER_CLI_ERROR_INSTALL_ALREADY_INSTALLED
)
$script:WingetRebootCode = -1978334967 # APPINSTALLER_CLI_ERROR_INSTALL_REBOOT_REQUIRED_TO_FINISH

function Get-WorkspaceRoot {
    <#
    .SYNOPSIS
    Returns the workspace root (parent of scripts/, must hold AGENTS.md).
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param()

    $root = Split-Path -Path (Split-Path -Path $PSScriptRoot -Parent) -Parent
    if (-not (Test-Path -LiteralPath (Join-Path -Path $root -ChildPath 'AGENTS.md'))) {
        throw "Workspace root not found: no AGENTS.md in $root"
    }
    return $root
}

function Import-BootstrapConfig {
    <#
    .SYNOPSIS
    Loads scripts/bootstrap.psd1.
    #>
    [CmdletBinding()]
    [OutputType([hashtable])]
    param(
        [Parameter(Mandatory)]
        [string] $Root
    )

    $path = Join-Path -Path $Root -ChildPath 'scripts/bootstrap.psd1'
    return Import-PowerShellDataFile -LiteralPath $path
}

function ConvertTo-ToolVersion {
    <#
    .SYNOPSIS
    Extracts the first x.y[.z] version number from text; $null if none.
    #>
    [CmdletBinding()]
    [OutputType([version])]
    param(
        [Parameter(Mandatory)]
        [AllowEmptyString()]
        [string] $Text
    )

    $match = [regex]::Match($Text, '(\d+)\.(\d+)(?:\.(\d+))?')
    if (-not $match.Success) {
        return $null
    }
    $patch = if ($match.Groups[3].Success) { [int]$match.Groups[3].Value } else { 0 }
    return [version]::new([int]$match.Groups[1].Value, [int]$match.Groups[2].Value, $patch)
}

function Get-ToolVersion {
    <#
    .SYNOPSIS
    Detects an installed tool from a bootstrap.psd1 entry.
    .OUTPUTS
    [pscustomobject] with Found, Version (major.minor.patch) and Source.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)]
        [hashtable] $Tool
    )

    $detect = if ($Tool.ContainsKey('Detect')) { $Tool.Detect } else { 'command' }
    switch ($detect) {
        'pwsh' {
            $version = $PSVersionTable.PSVersion
            return [pscustomobject]@{
                Found   = $true
                Version = [version]::new($version.Major, $version.Minor, $version.Patch)
                Source  = $PSHOME
            }
        }
        'file' {
            foreach ($candidate in $Tool.Paths) {
                $path = [Environment]::ExpandEnvironmentVariables($candidate)
                if (Test-Path -LiteralPath $path) {
                    $info = (Get-Item -LiteralPath $path).VersionInfo
                    return [pscustomobject]@{
                        Found   = $true
                        Version = ConvertTo-ToolVersion -Text ([string]$info.ProductVersion)
                        Source  = $path
                    }
                }
            }
            return [pscustomobject]@{ Found = $false; Version = $null; Source = $null }
        }
        default {
            $command = Get-Command -Name $Tool.Command -CommandType Application -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($null -eq $command) {
                return [pscustomobject]@{ Found = $false; Version = $null; Source = $null }
            }
            $versionArgs = @($Tool.VersionArgs)
            $output = & $command.Source @versionArgs 2>&1 | Out-String
            return [pscustomobject]@{
                Found   = $true
                Version = ConvertTo-ToolVersion -Text $output
                Source  = $command.Source
            }
        }
    }
}

function Test-ToolVersion {
    <#
    .SYNOPSIS
    Compares a detected version with MinVersion and the pinned Version.
    .OUTPUTS
    'missing', 'unknown', 'too-old', 'pinned' or 'other'.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)]
        [hashtable] $Tool,

        [Parameter(Mandatory)]
        [pscustomobject] $Detected
    )

    if (-not $Detected.Found) {
        return 'missing'
    }
    if ($null -eq $Detected.Version) {
        return 'unknown'
    }
    if ($Tool.ContainsKey('MinVersion') -and $Detected.Version -lt (ConvertTo-ToolVersion -Text $Tool.MinVersion)) {
        return 'too-old'
    }
    if ($Detected.Version -eq (ConvertTo-ToolVersion -Text $Tool.Version)) {
        return 'pinned'
    }
    return 'other'
}

function Sync-SessionPath {
    <#
    .SYNOPSIS
    Adds new PATH entries from the machine and user environment to this
    session (after winget installs). Existing session entries are kept.
    Windows only; elsewhere a no-op.
    #>
    [CmdletBinding()]
    param()

    if (-not $IsWindows) {
        return
    }
    $separator = [IO.Path]::PathSeparator
    $entries = [System.Collections.Generic.List[string]]::new()
    foreach ($source in @(
            $env:Path
            [Environment]::GetEnvironmentVariable('Path', 'Machine')
            [Environment]::GetEnvironmentVariable('Path', 'User')
        )) {
        foreach ($entry in ([string]$source).Split($separator, [StringSplitOptions]::RemoveEmptyEntries)) {
            if (-not $entries.Contains($entry)) {
                $entries.Add($entry)
            }
        }
    }
    $env:Path = $entries -join $separator
}

function Invoke-Winget {
    <#
    .SYNOPSIS
    Runs winget non-interactively for an exact package id and version.
    .OUTPUTS
    'ok', 'reboot' or 'failed:<exit code>'.
    #>
    [CmdletBinding()]
    [OutputType([string])]
    param(
        [Parameter(Mandatory)]
        [ValidateSet('install', 'upgrade')]
        [string] $Action,

        [Parameter(Mandatory)]
        [string] $Id,

        [Parameter(Mandatory)]
        [string] $Version
    )

    $arguments = @(
        $Action, '--id', $Id, '--exact', '--version', $Version, '--source', 'winget',
        '--silent', '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity'
    )
    & winget @arguments | Out-Host
    $code = $LASTEXITCODE
    if ($script:WingetOkCodes -contains $code) {
        return 'ok'
    }
    if ($code -eq $script:WingetRebootCode) {
        return 'reboot'
    }
    return "failed:$code"
}

function Read-DotEnv {
    <#
    .SYNOPSIS
    Reads KEY=VALUE lines from a .env file (no expansion; # comments; optional
    surrounding quotes). Returns an empty table when the file does not exist.
    #>
    [CmdletBinding()]
    [OutputType([hashtable])]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    $values = @{}
    if (-not (Test-Path -LiteralPath $Path)) {
        return $values
    }
    foreach ($line in Get-Content -LiteralPath $Path -Encoding utf8) {
        $trimmed = $line.Trim()
        if ($trimmed -eq '' -or $trimmed.StartsWith('#')) {
            continue
        }
        $index = $trimmed.IndexOf('=')
        if ($index -lt 1) {
            continue
        }
        $key = $trimmed.Substring(0, $index).Trim()
        $value = $trimmed.Substring($index + 1).Trim()
        if ($value.Length -ge 2 -and ($value[0] -eq '"' -or $value[0] -eq "'") -and $value[-1] -eq $value[0]) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        $values[$key] = $value
    }
    return $values
}

function Get-McpEnvReference {
    <#
    .SYNOPSIS
    Environment variables referenced as ${VAR} or ${VAR:-default} in .mcp.json.
    .OUTPUTS
    [pscustomobject] with Name and HasDefault, one per variable; none if the
    file does not exist.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)]
        [string] $Root
    )

    $path = Join-Path -Path $Root -ChildPath '.mcp.json'
    if (-not (Test-Path -LiteralPath $path)) {
        return
    }
    $text = Get-Content -LiteralPath $path -Raw -Encoding utf8
    $seen = @{}
    foreach ($match in [regex]::Matches($text, '\$\{([A-Z][A-Z0-9_]*)(:-[^}]*)?\}')) {
        $name = $match.Groups[1].Value
        $hasDefault = $match.Groups[2].Success
        # A variable without a default anywhere counts as required.
        if ($seen.ContainsKey($name)) {
            $seen[$name] = $seen[$name] -and $hasDefault
        }
        else {
            $seen[$name] = $hasDefault
        }
    }
    foreach ($name in ($seen.Keys | Sort-Object)) {
        [pscustomobject]@{ Name = $name; HasDefault = $seen[$name] }
    }
}

function Get-ModelProfile {
    <#
    .SYNOPSIS
    Merged model profiles (models.yaml + models.local.yaml) via `agentic-models`.
    #>
    [CmdletBinding()]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory)]
        [string] $Root
    )

    $json = & uv run --project $Root --frozen --quiet agentic-models --root $Root
    if ($LASTEXITCODE -ne 0) {
        throw "agentic-models failed (exit $LASTEXITCODE)"
    }
    return ($json | Out-String | ConvertFrom-Json)
}

Export-ModuleMember -Function @(
    'Get-WorkspaceRoot'
    'Import-BootstrapConfig'
    'ConvertTo-ToolVersion'
    'Get-ToolVersion'
    'Test-ToolVersion'
    'Sync-SessionPath'
    'Invoke-Winget'
    'Read-DotEnv'
    'Get-McpEnvReference'
    'Get-ModelProfile'
)

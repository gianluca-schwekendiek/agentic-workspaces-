# PSScriptAnalyzer settings for scripts/ (ADR-015, ADR-017): all default rules,
# findings of severity Warning or Error fail CI.
@{
    Severity     = @('Error', 'Warning')
    ExcludeRules = @()
}

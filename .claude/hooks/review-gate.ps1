$ErrorActionPreference = 'Stop'

function Write-Denial {
    param([string]$Reason)
    $decision = @{
        hookSpecificOutput = @{
            hookEventName            = 'PreToolUse'
            permissionDecision       = 'deny'
            permissionDecisionReason = $Reason
        }
    }
    Write-Output ($decision | ConvertTo-Json -Depth 4 -Compress)
    exit 0
}

try {
    $payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $projectDir = $env:CLAUDE_PROJECT_DIR
    if (-not $projectDir) { $projectDir = [string]$payload.cwd }
    $root = [System.IO.Path]::GetFullPath($projectDir).TrimEnd('\', '/')

    $target = [string]$payload.tool_input.file_path
    if (-not $target) { $target = [string]$payload.tool_input.notebook_path }
    if (-not $target) { exit 0 }
    if (-not [System.IO.Path]::IsPathRooted($target)) { $target = Join-Path $root $target }
    $fullTarget = [System.IO.Path]::GetFullPath($target)
    $relative = $fullTarget
    if ($fullTarget.StartsWith($root, [System.StringComparison]::OrdinalIgnoreCase)) {
        $relative = $fullTarget.Substring($root.Length).TrimStart('\', '/')
    }
    $relative = $relative -replace '\\', '/'

    $alwaysAllowed = @('docs/MILESTONES.md', 'docs/CHANGELOG.md', 'CLAUDE.md')
    if ($alwaysAllowed -contains $relative -or $relative -like 'docs/reviews/*') { exit 0 }

    $milestones = Join-Path $root 'docs/MILESTONES.md'
    if (-not (Test-Path -LiteralPath $milestones)) { exit 0 }

    $waiting = New-Object System.Collections.Generic.List[string]
    $unreviewed = New-Object System.Collections.Generic.List[string]
    foreach ($line in Get-Content -LiteralPath $milestones) {
        if ($line -notmatch '^\|\s*(M\d+\.\d+)\s*\|.*\|\s*([A-Za-z]+)\s*\|\s*$') { continue }
        $id = $Matches[1]
        $status = $Matches[2].ToLowerInvariant()
        if ($status -eq 'built') { $waiting.Add($id); continue }
        if ($status -ne 'done') { continue }
        $reviewFile = Join-Path $root "docs/reviews/$id.md"
        $review = ''
        if (Test-Path -LiteralPath $reviewFile) { $review = [string](Get-Content -LiteralPath $reviewFile -Raw) }
        $passed = ($review -match '(?im)^verdict:\s*pass\s*$') -and ($review -match '(?im)^reviewer:.*opus')
        if (-not $passed) { $unreviewed.Add($id) }
    }

    if ($waiting.Count -gt 0) {
        $ids = $waiting -join ', '
        Write-Denial "Review gate: $ids is built and waits for an Opus review. Run /clear, then /review-module $($waiting[0])."
    }
    if ($unreviewed.Count -gt 0) {
        $ids = $unreviewed -join ', '
        Write-Denial "Review gate: $ids is marked done without a PASS review by Opus in docs/reviews/. Set it back to built and run /review-module $($unreviewed[0])."
    }
    exit 0
}
catch {
    Write-Denial "Review gate error: $($_.Exception.Message). Check docs/MILESTONES.md and .claude/hooks/review-gate.ps1."
}

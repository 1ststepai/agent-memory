# Install agent-memory skills and the local CLI. Does not enable remote sync.
[CmdletBinding()]
param(
  [switch]$Help
)

$ErrorActionPreference = "Stop"

if ($Help) {
  Write-Host @"
Usage: .\scripts\apply.ps1

Copies the skill into user skill dirs (Cursor, Claude, Codex, Gemini),
copies the Cursor always-apply rule, and installs the CLI under
%USERPROFILE%\.agent-memory. Creates config.json with remoteSync false if missing.
Does not upload anything and does not edit CLAUDE.md or GEMINI.md.
"@
  exit 0
}

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$SkillSrc = Join-Path $Root "skills\agent-memory\SKILL.md"
$RuleSrc = Join-Path $Root "rules\agent-memory.mdc"
$PkgSrc = Join-Path $Root "agent_memory"

if (-not (Test-Path -LiteralPath $SkillSrc)) {
  Write-Error "Missing skill at $SkillSrc"
}

$HomeDir = $env:USERPROFILE
if ([string]::IsNullOrWhiteSpace($HomeDir)) {
  Write-Error "USERPROFILE is not set"
}

function Install-Skill {
  param([string]$DestDir)
  New-Item -ItemType Directory -Force -Path $DestDir | Out-Null
  Copy-Item -LiteralPath $SkillSrc -Destination (Join-Path $DestDir "SKILL.md") -Force
  Write-Host "  installed skill → $(Join-Path $DestDir 'SKILL.md')"
}

Write-Host "Applying agent-memory..."

Install-Skill (Join-Path $HomeDir ".cursor\skills\agent-memory")
Install-Skill (Join-Path $HomeDir ".claude\skills\agent-memory")
Install-Skill (Join-Path $HomeDir ".codex\skills\agent-memory")
Install-Skill (Join-Path $HomeDir ".agents\skills\agent-memory")
Install-Skill (Join-Path $HomeDir ".gemini\skills\agent-memory")

$RuleDest = Join-Path $HomeDir ".cursor\rules"
New-Item -ItemType Directory -Force -Path $RuleDest | Out-Null
Copy-Item -LiteralPath $RuleSrc -Destination (Join-Path $RuleDest "agent-memory.mdc") -Force
Write-Host "  installed rule → $(Join-Path $RuleDest 'agent-memory.mdc')"

$Dest = Join-Path $HomeDir ".agent-memory"
$PkgDest = Join-Path $Dest "agent_memory"
New-Item -ItemType Directory -Force -Path $PkgDest | Out-Null
Copy-Item -Path (Join-Path $PkgSrc "*.py") -Destination $PkgDest -Force
$Launcher = Join-Path $Dest "agent-memory.cmd"
@"
@echo off
set PYTHONPATH=$Dest
python -m agent_memory %*
"@ | Set-Content -LiteralPath $Launcher -Encoding ascii
Write-Host "  installed CLI → $Launcher"

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
  $python = Get-Command python3 -ErrorAction SilentlyContinue
}
if (-not $python) {
  Write-Error "python or python3 not found"
}
$env:PYTHONPATH = $Root
$env:AGENT_MEMORY_HOME = $Dest
& $python.Source -m agent_memory init | Out-Null

Write-Host ""
Write-Host "Success: agent-memory applied."
Write-Host "  Store: $Dest (remote sync off)"
Write-Host "  CLI: $Launcher"
Write-Host "  Skills: %USERPROFILE%\.cursor, .claude, .codex, .agents, .gemini"
Write-Host ""
Write-Host "Remote sync stays off. Nothing was uploaded."

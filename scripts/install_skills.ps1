<#
.SYNOPSIS
  Install curated Blender Agent Skills into local AI agent skill directories
  (Antigravity ~/.gemini/config/skills, Claude Code ~/.claude/skills, Codex ~/.codex/skills).
#>
param(
  [string[]]$Targets = @(
    "$env:USERPROFILE\.gemini\config\skills"
  )
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

$SkillMap = @(
  @{ Name = "blender-closed-loop"; Source = Join-Path $RepoRoot "skills\blender-closed-loop" },
  @{ Name = "dream-loop";          Source = Join-Path $RepoRoot "upstream\dream-loop" },
  @{ Name = "capybala-bpy-skill";  Source = Join-Path $RepoRoot "upstream\capybala-bpy-skill" },
  @{ Name = "blender-director";    Source = Join-Path $RepoRoot "upstream\arjun-blender-skills\.claude\skills\blender-director" },
  @{ Name = "blender-pbr-materials"; Source = Join-Path $RepoRoot "upstream\el4cteo-blender-skills\skills\blender-pbr-materials" },
  @{ Name = "blender-lighting-lookdev"; Source = Join-Path $RepoRoot "upstream\el4cteo-blender-skills\skills\blender-lighting-lookdev" },
  @{ Name = "blender-asset-qa";    Source = Join-Path $RepoRoot "upstream\el4cteo-blender-skills\skills\blender-asset-qa" }
)

foreach ($t in $Targets) {
  New-Item -ItemType Directory -Force -Path $t | Out-Null
  foreach ($s in $SkillMap) {
    if (-not (Test-Path $s.Source)) {
      Write-Warning "Skipping missing skill source: $($s.Source)"
      continue
    }
    $dest = Join-Path $t $s.Name
    if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
    Copy-Item -Recurse -Force $s.Source $dest
    # Remove nested .git folders inside installed skill copies
    Get-ChildItem -Path $dest -Force -Filter ".git*" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
    Write-Host "[INSTALLED] $($s.Name) -> $dest"
  }
}
Write-Host "`nAll Blender skills installed cleanly!"

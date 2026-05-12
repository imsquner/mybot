param(
    [string]$WatcherScriptPath = "D:\mybot\scripts\campus_gateway_watch.ps1",
    [ValidateSet("campus-only", "combined")]
    [string]$Mode = "campus-only"
)

$ErrorActionPreference = "Stop"

$startupDir = [Environment]::GetFolderPath("Startup")
$launcherPath = Join-Path $startupDir "MyBotCampusGatewayWatch.vbs"
$watcherPath = ((Resolve-Path $WatcherScriptPath).Path).Trim()
$watcherArgs = if ($Mode -eq "campus-only") {
    '-NoStartGateway'
} else {
    ''
}
$watcherArgs = $watcherArgs.Trim()
$escapedWatcherPath = $watcherPath.Replace('"', '""')
$extraArgs = if ($watcherArgs) { " $watcherArgs" } else { "" }
$command = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{0}""{1}' -f $escapedWatcherPath, $extraArgs
$runLine = 'shell.Run "{0}", 0, False' -f $command

$launcherContent = @(
    'Set shell = CreateObject("WScript.Shell")',
    $runLine
) -join [Environment]::NewLine

Set-Content -Path $launcherPath -Value $launcherContent -Encoding ASCII
Write-Host "startup launcher installed: $launcherPath"
Write-Host "startup mode: $Mode"
param(
    [string]$ConfigPath = "config/config.json",
    [string]$PythonPath = ".venv/Scripts/python.exe",
    [string]$PortalUrl = $env:MYBOT_CAMPUS_PORTAL_URL,
    [string]$Username = $env:MYBOT_CAMPUS_USERNAME,
    [string]$SecretEnvName = "MYBOT_CAMPUS_PASSWORD",
    [int]$CheckIntervalSeconds = 30,
    [int]$CampusRetryDelaySeconds = 20,
    [int]$GatewayRestartDelaySeconds = 8,
    [switch]$SingleRun,
    [switch]$NoStartGateway
)

$ErrorActionPreference = "Stop"

$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$script:PortalUrl = $PortalUrl
$script:CampusUsername = $Username
$script:SecretEnvName = $SecretEnvName
$script:ResolvedPython = if ([System.IO.Path]::IsPathRooted($PythonPath)) {
    $PythonPath
} else {
    (Resolve-Path (Join-Path $script:RepoRoot $PythonPath)).Path
}
$script:ResolvedConfig = if ([System.IO.Path]::IsPathRooted($ConfigPath)) {
    $ConfigPath
} else {
    (Resolve-Path (Join-Path $script:RepoRoot $ConfigPath)).Path
}
$script:WatchLog = Join-Path $script:RepoRoot "logs/campus-gateway-watch.log"
$script:GatewayOutLog = Join-Path $script:RepoRoot "logs/gateway-stdout.log"
$script:GatewayErrLog = Join-Path $script:RepoRoot "logs/gateway-stderr.log"
$script:WatcherScriptPath = (Resolve-Path $PSCommandPath).Path

function Test-WatcherAlreadyRunning {
    $escapedScriptPath = [Regex]::Escape($script:WatcherScriptPath)
    $duplicates = @(
        Get-CimInstance Win32_Process |
            Where-Object {
                $_.Name -eq "powershell.exe" -and
                [int]$_.ProcessId -ne [int]$PID -and
                $_.CommandLine -match $escapedScriptPath
            }
    )
    return ($duplicates.Count -gt 0)
}

function Get-GatewayProcessInfo {
    $escapedConfig = [Regex]::Escape($script:ResolvedConfig)
    $gatewayPattern = '(-m\s+mybot\s+gateway)|(mybot(\.exe)?"?\s+gateway)'
    $processes = Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -eq "python.exe" -and
            $_.CommandLine -match $gatewayPattern -and
            (
                $_.CommandLine -match 'mybot(\.exe)?"?\s+gateway' -or
                $_.CommandLine -match "--config\s+$escapedConfig"
            )
        } |
        Sort-Object CreationDate
    return @($processes)
}

function Get-GatewayRootProcessIds {
    $processes = Get-GatewayProcessInfo
    if ($processes.Count -eq 0) {
        return @()
    }

    $allIds = @($processes | ForEach-Object { [int]$_.ProcessId })
    $roots = @(
        $processes |
            Where-Object { $allIds -notcontains [int]$_.ParentProcessId } |
            ForEach-Object { [int]$_.ProcessId }
    )
    return $roots
}

function Get-GatewayChainIds {
    param(
        [int]$RootId,
        $Processes
    )

    if ($RootId -le 0) {
        return @()
    }

    $chain = @($RootId)
    while ($true) {
        $children = @(
            $Processes |
                Where-Object {
                    [int]$_.ParentProcessId -in $chain -and
                    [int]$_.ProcessId -notin $chain
                } |
                ForEach-Object { [int]$_.ProcessId }
        )
        if ($children.Count -eq 0) {
            break
        }
        $chain += $children
    }
    return $chain
}

function Get-SingleGatewayProcess {
    param($TrackedProcess)

    $processes = Get-GatewayProcessInfo
    if ($processes.Count -eq 0) {
        return $null
    }

    $rootIds = Get-GatewayRootProcessIds
    if ($rootIds.Count -eq 0) {
        return $null
    }

    $keepId = 0
    if ($null -ne $TrackedProcess) {
        try {
            if (-not $TrackedProcess.HasExited -and $rootIds -contains $TrackedProcess.Id) {
                $keepId = $TrackedProcess.Id
            }
        } catch {
            Write-Verbose "tracked process status unavailable: $($_.Exception.Message)"
        }
    }
    if ($keepId -eq 0) {
        $keepId = $rootIds[0]
    }

    $keepChainIds = Get-GatewayChainIds -RootId $keepId -Processes $processes
    $allProcessIds = @($processes | ForEach-Object { [int]$_.ProcessId })

    foreach ($processId in $allProcessIds) {
        if ($processId -in $keepChainIds) {
            continue
        }
        try {
            Write-WatchLog "Detected duplicate gateway process pid=$processId. Stopping duplicate."
            Stop-Process -Id $processId -Force
        } catch {
            Write-WatchLog "Failed to stop duplicate gateway pid=${processId}: $($_.Exception.Message)"
        }
    }

    try {
        return Get-Process -Id $keepId -ErrorAction Stop
    } catch {
        return $null
    }
}

function Stop-AllGatewayProcesses {
    $processIds = @(
        Get-GatewayProcessInfo |
            Sort-Object CreationDate -Descending |
            ForEach-Object { [int]$_.ProcessId }
    )
    foreach ($processId in $processIds) {
        try {
            Write-WatchLog "Stopping gateway process pid=$processId."
            Stop-Process -Id $processId -Force
        } catch {
            Write-WatchLog "Failed to stop gateway pid=${processId}: $($_.Exception.Message)"
        }
    }
}

function Write-WatchLog {
    param([string]$Message)

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    New-Item -ItemType Directory -Force -Path (Join-Path $script:RepoRoot "logs") | Out-Null
    Add-Content -Path $script:WatchLog -Value $line -Encoding ASCII
    Write-Information $line -InformationAction Continue
}

function Invoke-MybotCommand {
    param([string[]]$Arguments)

    Push-Location $script:RepoRoot
    try {
        $output = & $script:ResolvedPython @Arguments 2>&1 | Out-String
        return [pscustomobject]@{
            ExitCode = $LASTEXITCODE
            Output = $output.Trim()
        }
    } finally {
        Pop-Location
    }
}

function Test-QqGatewayHealth {
    return Invoke-MybotCommand -Arguments @("-m", "mybot", "doctor", "--config", $script:ResolvedConfig)
}

function Invoke-CampusRelogin {
    if ([string]::IsNullOrWhiteSpace($script:PortalUrl)) {
        throw "MYBOT_CAMPUS_PORTAL_URL is not set. Auto campus login cannot continue."
    }
    if ([string]::IsNullOrWhiteSpace($script:CampusUsername)) {
        throw "MYBOT_CAMPUS_USERNAME is not set. Auto campus login cannot continue."
    }
    if ([string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($script:SecretEnvName, "Process")) -and
        [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($script:SecretEnvName, "User"))) {
        throw "$script:SecretEnvName is not set. Auto campus login cannot continue."
    }

    return Invoke-MybotCommand -Arguments @(
        "-m", "mybot", "campus-login",
        "--portal-url", $script:PortalUrl,
        "--username", $script:CampusUsername,
        "--password-env", $script:SecretEnvName
    )
}

function Start-GatewayProcess {
    if ($NoStartGateway) {
        Write-WatchLog "NoStartGateway is set. Skip starting gateway in this run."
        return $null
    }

    $existing = Get-SingleGatewayProcess -TrackedProcess $null
    if ($null -ne $existing) {
        Write-WatchLog "Gateway process already running. Reusing pid=$($existing.Id)."
        return $existing
    }

    New-Item -ItemType Directory -Force -Path (Join-Path $script:RepoRoot "logs") | Out-Null
    Write-WatchLog "Starting gateway process."
    $startArgs = @{
        FilePath = $script:ResolvedPython
        ArgumentList = @("-m", "mybot", "gateway", "--config", $script:ResolvedConfig)
        WorkingDirectory = $script:RepoRoot
        WindowStyle = "Hidden"
        RedirectStandardOutput = $script:GatewayOutLog
        RedirectStandardError = $script:GatewayErrLog
        PassThru = $true
    }
    return Start-Process @startArgs
}

function Stop-GatewayProcess {
    param($Process)

    if ($null -ne $Process) {
        try {
            $Process.Refresh()
            if (-not $Process.HasExited) {
                Write-WatchLog "Stopping previous gateway process."
                Stop-Process -Id $Process.Id -Force
            }
        } catch {
            Write-WatchLog "Ignoring gateway stop exception: $($_.Exception.Message)"
        }
    }

    Stop-AllGatewayProcesses
}

$gatewayProcess = $null

try {
    if (Test-WatcherAlreadyRunning) {
        Write-WatchLog "Another watcher process is already running. Exit current watcher pid=$PID."
        exit 0
    }

    Write-WatchLog "Watcher started. config=$script:ResolvedConfig python=$script:ResolvedPython noStartGateway=$NoStartGateway singleRun=$SingleRun"
    while ($true) {
        if (-not $NoStartGateway) {
            $gatewayProcess = Get-SingleGatewayProcess -TrackedProcess $gatewayProcess

            if ($null -ne $gatewayProcess) {
                try {
                    $gatewayProcess.Refresh()
                } catch {
                    Write-Verbose "gateway process refresh skipped: $($_.Exception.Message)"
                }
            }

            if ($null -ne $gatewayProcess -and $gatewayProcess.HasExited) {
                Write-WatchLog "Gateway exited. Preparing restart."
                $gatewayProcess = $null
                Start-Sleep -Seconds $GatewayRestartDelaySeconds
            }
        }

        $doctor = Test-QqGatewayHealth
        if ($doctor.ExitCode -ne 0) {
            Write-WatchLog "Official QQ gateway connectivity check failed."
            if ($doctor.Output) {
                Write-WatchLog $doctor.Output
            }

            if (-not $NoStartGateway) {
                Stop-GatewayProcess -Process $gatewayProcess
                $gatewayProcess = $null
            }

            while ($true) {
                $login = Invoke-CampusRelogin
                if ($login.Output) {
                    Write-WatchLog $login.Output
                }
                if ($login.ExitCode -eq 0) {
                    Write-WatchLog "Campus network login succeeded."
                    break
                }
                Write-WatchLog "Campus network login failed. Will retry later."
                if ($SingleRun) {
                    exit $login.ExitCode
                }
                Start-Sleep -Seconds $CampusRetryDelaySeconds
            }
        }

        if (-not $NoStartGateway -and $null -eq $gatewayProcess) {
            $gatewayProcess = Start-GatewayProcess
        }

        if ($SingleRun) {
            break
        }

        Start-Sleep -Seconds $CheckIntervalSeconds
    }
} catch {
    Write-WatchLog "Watcher crashed: $($_.Exception.Message)"
    if ($_.ScriptStackTrace) {
        Write-WatchLog $_.ScriptStackTrace
    }
    throw
} finally {
    if ($SingleRun -and -not $NoStartGateway) {
        Stop-GatewayProcess -Process $gatewayProcess
    }
}
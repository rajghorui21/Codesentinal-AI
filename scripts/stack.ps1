param([ValidateSet("start","update","stop","status","restart")] [string]$Action="start")
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path -LiteralPath .env)) {
        python scripts/configure.py init
        if ($LASTEXITCODE) { throw "Could not initialize .env" }
    }
    wsl.exe -d Ubuntu -u root -- systemctl start docker
    if ($LASTEXITCODE) { throw "Could not start Docker in WSL Ubuntu." }
    $options = switch ($Action) {
        "stop" { @("stop") }
        "status" { @("ps","-a") }
        "restart" { @("up","-d","--wait","--wait-timeout","150","app","worker") }
        "update" { @("up","-d","--build","--wait","--wait-timeout","150") }
        "start" { @("up","-d","--wait","--wait-timeout","150") }
    }
    wsl.exe -d Ubuntu -u root -- docker compose @options
    if ($LASTEXITCODE) { throw "Compose command failed. Check docker compose logs in WSL." }
    if ($Action -notin @("stop","status")) {
        # WSL may stop a systemd-only distro after the last terminal closes.
        # Wait for this specific app container. Stopping it ends the helper.
        $container = wsl.exe -d Ubuntu -u root -- docker compose ps -q app
        if ($container -notmatch '^[0-9a-f]{12,64}$') { throw "App container not found" }
        $marker=Join-Path $env:TEMP "codesentinel-$container.pid"
        $watcher=$null
        if (Test-Path -LiteralPath $marker) {
            $watcher=Get-Process -Id ([int](Get-Content -LiteralPath $marker)) -ErrorAction SilentlyContinue
        }
        if (-not $watcher -or $watcher.ProcessName -ne "wsl") {
            $watcher=Start-Process -FilePath wsl.exe -ArgumentList @("-d","Ubuntu","-u","root","--","docker","wait",$container) -WindowStyle Hidden -PassThru
            $watcher.Id | Set-Content -LiteralPath $marker
        }
        $port="8160"
        $entry=Select-String -Path .env -Pattern '^APP_PORT=(\d+)$'
        if ($entry) { $port=$entry.Matches[0].Groups[1].Value }
        $url="http://127.0.0.1:$port"
        $state=Invoke-RestMethod "$url/api/ready" -TimeoutSec 10
        if ($state.status -ne "ready") { throw "API not ready" }
        Write-Output "CodeSentinel is ready at $url"
    }
} finally {
    Pop-Location
}

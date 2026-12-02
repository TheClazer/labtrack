# One-time setup of a local MySQL 8.4 server on Windows (run elevated).
# winget's Oracle.MySQL package installs binaries only; this script
# initialises a data directory, registers the "MySQL84" Windows service,
# starts it and sets the root password from the project's .env file.
param(
    [string]$EnvFile = (Join-Path $PSScriptRoot "..\.env"),
    [string]$MySqlHome = "C:\Program Files\MySQL\MySQL Server 8.4",
    [string]$DataRoot = "C:\ProgramData\MySQL\MySQL Server 8.4",
    [string]$ServiceName = "MySQL84"
)
$ErrorActionPreference = "Stop"
$log = Join-Path $env:TEMP "labtrack_mysql_setup.log"
Start-Transcript -Path $log -Force | Out-Null
try {
    $rootPw = (Get-Content $EnvFile | Where-Object { $_ -match '^MYSQL_ROOT_PASSWORD=' }) -replace '^MYSQL_ROOT_PASSWORD=', ''
    if (-not $rootPw) { throw "MYSQL_ROOT_PASSWORD missing in $EnvFile" }

    $bin = Join-Path $MySqlHome "bin"
    $data = Join-Path $DataRoot "Data"
    $ini = Join-Path $DataRoot "my.ini"

    if (Get-Service $ServiceName -ErrorAction SilentlyContinue) {
        Write-Output "Service $ServiceName already exists; starting it."
        Start-Service $ServiceName
        return
    }

    New-Item -ItemType Directory -Force -Path $DataRoot | Out-Null
    $iniText = @"
[mysqld]
basedir="$($MySqlHome -replace '\\','/')"
datadir="$($data -replace '\\','/')"
port=3306
bind-address=127.0.0.1
character-set-server=utf8mb4
collation-server=utf8mb4_0900_ai_ci
default-time-zone='+05:30'
log_bin_trust_function_creators=1
max_connections=200

[client]
port=3306
default-character-set=utf8mb4
"@
    [IO.File]::WriteAllText($ini, $iniText)

    if (-not (Test-Path (Join-Path $data "mysql"))) {
        Write-Output "Initialising data directory $data"
        & (Join-Path $bin "mysqld.exe") --defaults-file="$ini" --initialize-insecure --console
        if ($LASTEXITCODE -ne 0) { throw "mysqld --initialize failed ($LASTEXITCODE)" }
    }

    & (Join-Path $bin "mysqld.exe") --install $ServiceName --defaults-file="$ini"
    if ($LASTEXITCODE -ne 0) { throw "service install failed ($LASTEXITCODE)" }
    Set-Service $ServiceName -StartupType Automatic
    Start-Service $ServiceName
    Start-Sleep -Seconds 4

    $sql = "ALTER USER 'root'@'localhost' IDENTIFIED BY '$rootPw'; FLUSH PRIVILEGES;"
    & (Join-Path $bin "mysql.exe") -u root --skip-password -e $sql
    if ($LASTEXITCODE -ne 0) { throw "setting root password failed ($LASTEXITCODE)" }
    Write-Output "MySQL service $ServiceName is running on 127.0.0.1:3306"
}
catch {
    Write-Output "ERROR: $_"
    exit 1
}
finally {
    Stop-Transcript | Out-Null
}

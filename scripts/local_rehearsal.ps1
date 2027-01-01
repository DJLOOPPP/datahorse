# Private local MySQL 8 rehearsal. Never starts or stops any Windows service.
param([ValidateSet('load','check','start','stop')][string]$Mode='check')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$homeDir=Join-Path (Get-Location) '.runtime'
if (!(Test-Path -LiteralPath $homeDir)) {
    New-Item -ItemType Directory -Path $homeDir | Out-Null
    $acl=Get-Acl -LiteralPath $homeDir
    $acl.SetAccessRuleProtection($true,$false)
    $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl.AddAccessRule([System.Security.AccessControl.FileSystemAccessRule]::new($me,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
    Set-Acl -LiteralPath $homeDir -AclObject $acl
}
$secretFile=Join-Path $homeDir 'local.key'
$client=Join-Path $homeDir 'client.cnf'
$bootstrap=Join-Path $homeDir 'bootstrap.sql'
$admin=(Get-Command mysqladmin.exe).Source
$server=(Get-Command mysqld.exe).Source
if (!(Test-Path $secretFile)) {
    $pwdText='Aa7!'+[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(30))
    ConvertTo-SecureString $pwdText -AsPlainText -Force | ConvertFrom-SecureString | Set-Content -LiteralPath $secretFile
}
$pwdText=Get-Content $secretFile | ConvertTo-SecureString | ConvertFrom-SecureString -AsPlainText
try {
    "[client]`nprotocol=MEMORY`nshared-memory-base-name=OlistPhase3Lab`nuser=root`npassword=$pwdText" | Set-Content -LiteralPath $client -Encoding ascii
    if ($Mode -eq 'stop') {
        & $admin "--defaults-file=./.runtime/client.cnf" shutdown
        if ($LASTEXITCODE) {throw 'Local shutdown failed'}
        return
    }
    if (!(Test-Path "$homeDir/db")) {
        if ($Mode -ne 'load') {throw 'No local rehearsal database'}
        "ALTER USER 'root'@'localhost' IDENTIFIED BY '$pwdText';" | Set-Content $bootstrap -Encoding ascii
        $init=Start-Process $server -WindowStyle Hidden -WorkingDirectory $homeDir -Wait -PassThru -ArgumentList '--no-defaults','--initialize-insecure','--datadir=./db','--init-file=../bootstrap.sql','--log-error=init.log'
        if ($init.ExitCode) {throw 'Local initialization failed. Check init.log'}
    }
    if (!(Test-Path "$homeDir/db/lab.pid") -or !(Get-Process -Id ([int](Get-Content "$homeDir/db/lab.pid")) -ErrorAction SilentlyContinue)) {
        $p=Start-Process $server -WindowStyle Hidden -WorkingDirectory $homeDir -PassThru -ArgumentList '--no-defaults','--datadir=./db','--skip-networking','--mysqlx=OFF','--shared-memory','--shared-memory-base-name=OlistPhase3Lab','--pid-file=lab.pid','--log-error=lab.log','--skip-log-bin','--secure-file-priv=NULL','--innodb-buffer-pool-size=128M'
        for ($i=0; $i -lt 35; $i++) {
            Start-Sleep 1
            if ($p.HasExited) {throw 'Local MySQL exited. Check lab.log'}
            if ((Test-Path "$homeDir/db/lab.pid") -and ([int](Get-Content "$homeDir/db/lab.pid")) -eq $p.Id) {Start-Sleep 1; break}
        }
    }
    & mysql.exe "--defaults-file=./.runtime/client.cnf" --batch --execute='SELECT VERSION(),@@port,@@skip_networking;'
    if ($LASTEXITCODE) {throw 'Local connection failed'}
    if ($Mode -ne 'start') {
        & D:\anaconda\python.exe scripts/phase3_mysql.py $Mode --defaults-file ./.runtime/client.cnf
        if ($LASTEXITCODE) {throw 'MySQL load/check failed'}
    }
} finally {
    if ($Mode -in @('load','check') -and $p -and !$p.HasExited) {
        & $admin "--defaults-file=./.runtime/client.cnf" shutdown
        $p.WaitForExit(20000) | Out-Null
    }
    foreach ($path in @($client,$bootstrap)) {
        if(Test-Path -LiteralPath $path) {Remove-Item -LiteralPath $path}
    }
}




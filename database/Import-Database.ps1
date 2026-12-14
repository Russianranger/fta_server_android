#requires -Version 5.1
<#
Fresh installation of the supplied populated database seed. This is NOT a repack update.
No database is dropped. Existing tables are refused unless -AllowRestoreNonEmpty is explicit.
#>
[CmdletBinding()]
param(
    [string]$MysqlPath = 'mysql.exe',
    [string]$Server = '127.0.0.1',
    [ValidateRange(1, 65535)][int]$Port = 3306,
    [string]$Username = 'root',
    [string]$DatabaseRoot,
    [switch]$AllowRestoreNonEmpty,
    [switch]$ValidateOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$databaseNames = @('acore_auth', 'acore_characters', 'acore_world')
$helperRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
# fta_server_android: the seed lives in AzerothCore's own layout, data/sql/base/db_auth,
# db_characters and db_world, where the servers' auto-setup and dbimport also find it.
$seedFolders = @{ 'acore_auth' = 'db_auth'; 'acore_characters' = 'db_characters'; 'acore_world' = 'db_world' }
if ([string]::IsNullOrWhiteSpace($DatabaseRoot)) {
    $DatabaseRoot = Join-Path (Join-Path (Join-Path (Split-Path -Parent $helperRoot) 'data') 'sql') 'base'
}
$root = (Resolve-Path -LiteralPath $DatabaseRoot).Path
$allFiles = @{}

foreach ($databaseName in $databaseNames) {
    $directory = Join-Path $root $seedFolders[$databaseName]
    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        throw "Missing seed folder: $directory"
    }
    $tableFiles = @(Get-ChildItem -LiteralPath $directory -File -Filter 'table-*.sql' | Sort-Object Name)
    $triggerFiles = @(Get-ChildItem -LiteralPath $directory -File -Filter 'trigger-*.sql' | Sort-Object Name)
    if ($tableFiles.Count -eq 0) {
        throw "No table-*.sql files found in $directory. Nothing has been imported."
    }
    foreach ($file in @($tableFiles) + @($triggerFiles)) {
        if ($file.Length -eq 0) { throw "Empty seed SQL file: $($file.FullName)" }
    }
    $allFiles[$databaseName] = @{ Tables = $tableFiles; Triggers = $triggerFiles }
    Write-Host "$databaseName : $($tableFiles.Count) table files, $($triggerFiles.Count) trigger files"
}
$createFile = Join-Path $helperRoot 'CreateDatabases.sql'
if (-not (Test-Path -LiteralPath $createFile -PathType Leaf)) {
    throw "Missing bootstrap SQL: $createFile"
}
if ($ValidateOnly) {
    Write-Host 'Seed layout validation passed. No MySQL process was started and nothing was imported.'
    return
}

$mysqlCommand = Get-Command $MysqlPath -ErrorAction Stop
if ($mysqlCommand.CommandType -ne 'Application') { throw 'MysqlPath must resolve to the MySQL client executable.' }
$mysqlExecutable = $mysqlCommand.Source
$credentialDirectory = $null
$plainPassword = $null
$securePassword = $null

function ConvertTo-OptionValue([string]$Value) {
    if ($Value.Contains("`r") -or $Value.Contains("`n") -or $Value.Contains([char]0)) {
        throw 'MySQL option values must not contain newlines or null characters.'
    }
    return '"' + $Value.Replace('\', '\\').Replace('"', '\"') + '"'
}

function Quote-NativeArgument([string]$Value) {
    # CommandLineToArgvW quoting. Used only for client option paths, not shell evaluation.
    return '"' + [regex]::Replace([regex]::Replace($Value, '(\\*)"', '$1$1\"'), '(\\+)$', '$1$1') + '"'
}

function Invoke-SeedMysql([string]$Database, [string]$Query, [string]$InputFile) {
    $arguments = @("--defaults-file=$script:defaultsFile", '--no-login-paths', '--batch', '--skip-column-names',
        '--default-character-set=utf8mb4', '--max-allowed-packet=1G')
    if ($Database) { $arguments += "--database=$Database" }
    if ($Query) { $arguments += "--execute=$Query" }
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = $mysqlExecutable
    $start.Arguments = ($arguments | ForEach-Object { Quote-NativeArgument $_ }) -join ' '
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $start
    $stream = $null
    try {
        [void]$process.Start()
        $outputTask = $process.StandardOutput.ReadToEndAsync()
        $errorTask = $process.StandardError.ReadToEndAsync()
        if ($InputFile) {
            $stream = [System.IO.File]::OpenRead($InputFile)
            $stream.CopyTo($process.StandardInput.BaseStream)
            $stream.Dispose()
            $stream = $null
        }
        $process.StandardInput.Close()
        $process.WaitForExit()
        $outputText = $outputTask.GetAwaiter().GetResult()
        $errorText = $errorTask.GetAwaiter().GetResult()
        if ($process.ExitCode -ne 0) {
            throw "MySQL failed (exit $($process.ExitCode)). $errorText"
        }
        if ($errorText) { Write-Warning $errorText.Trim() }
        return $outputText.Trim()
    }
    finally {
        if ($stream) { $stream.Dispose() }
        $process.Dispose()
    }
}

try {
    Write-Host 'FRESH INSTALL ONLY: the seed contains populated databases. Existing players must use the repack update.'
    $securePassword = Read-Host "MySQL password for $Username (blank is allowed)" -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
    try { $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }

    $credentialDirectory = Join-Path ([IO.Path]::GetTempPath()) ('fta-database-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($credentialDirectory)
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $security = New-Object Security.AccessControl.DirectorySecurity
    $security.SetOwner($identity)
    $security.SetAccessRuleProtection($true, $false)
    $rule = New-Object Security.AccessControl.FileSystemAccessRule($identity, 'FullControl',
        'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $security.AddAccessRule($rule)
    Set-Acl -LiteralPath $credentialDirectory -AclObject $security
    $script:defaultsFile = Join-Path $credentialDirectory 'client.cnf'
    $options = @('[client]', 'protocol=TCP', ('host=' + (ConvertTo-OptionValue $Server)),
        "port=$Port", ('user=' + (ConvertTo-OptionValue $Username)),
        ('password=' + (ConvertTo-OptionValue $plainPassword))) -join "`n"
    [IO.File]::WriteAllText($script:defaultsFile, $options + "`n", (New-Object Text.UTF8Encoding($false)))
    $plainPassword = $null
    $options = $null

    # Preflight every target before creating or modifying any database/table.
    $nonEmpty = @()
    foreach ($databaseName in $databaseNames) {
        $countText = Invoke-SeedMysql '' "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$databaseName';" ''
        [long]$count = 0
        if (-not [long]::TryParse($countText, [ref]$count)) {
            throw "Could not verify that $databaseName is empty; refusing the import."
        }
        if ($count -gt 0) { $nonEmpty += "$databaseName ($count tables/views)" }
    }
    if ($nonEmpty.Count -gt 0 -and -not $AllowRestoreNonEmpty) {
        throw ('REFUSED: existing database content found: ' + ($nonEmpty -join ', ') +
            '. This seed replaces table data. Use the repack update for existing players. ' +
            'Only an intentional destructive restore may use -AllowRestoreNonEmpty.')
    }
    if ($nonEmpty.Count -gt 0) {
        Write-Warning ('DESTRUCTIVE RESTORE explicitly requested: ' + ($nonEmpty -join ', ') +
            '. Supplied tables and their rows will be replaced; this is not an update.')
    }
    [void](Invoke-SeedMysql '' '' $createFile)
    foreach ($databaseName in $databaseNames) {
        foreach ($file in $allFiles[$databaseName].Tables) {
            Write-Host "Importing $databaseName / $($file.Name)"
            [void](Invoke-SeedMysql $databaseName '' $file.FullName)
        }
    }
    foreach ($databaseName in $databaseNames) {
        foreach ($file in $allFiles[$databaseName].Triggers) {
            Write-Host "Importing $databaseName / $($file.Name)"
            [void](Invoke-SeedMysql $databaseName '' $file.FullName)
        }
    }
    Write-Host 'Database import completed. Configure your compiled servers to use these databases.'
    Write-Host 'No authserver/worldserver or database service was started by this helper.'
}
finally {
    $plainPassword = $null
    if ($securePassword) { $securePassword.Dispose() }
    if ($credentialDirectory -and (Test-Path -LiteralPath $credentialDirectory)) {
        $credentialFile = Join-Path $credentialDirectory 'client.cnf'
        if (Test-Path -LiteralPath $credentialFile) { Remove-Item -LiteralPath $credentialFile -Force }
        [IO.Directory]::Delete($credentialDirectory, $false)
    }
}

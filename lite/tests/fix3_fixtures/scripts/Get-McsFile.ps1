<#
 Get-McsFile.ps1 - fetch bank acknowledgement files over SFTP using psftp.
 Exit codes: 0 ok, 3 no files, 4 bad date, 5 transfer failed, 9 usage
#>
param(
    [Parameter(Mandatory = $true)][string]$Date,
    [string]$Dest = 'D:\MCS\inbound',
    [string]$HostName = 'sftp.bank-ach.example',
    [int]$Port = 22,
    [string]$User = 'meridian',
    [string]$KeyFile = 'D:\MCS\keys\bank_ach.ppk'
)

$ErrorActionPreference = 'Stop'
if ($Date -notmatch '^\d{8}$') { Write-Output "ERROR bad date $Date"; exit 4 }
try { [void][datetime]::ParseExact($Date, 'yyyyMMdd', $null) } catch { Write-Output "ERROR bad date $Date"; exit 4 }

if (-not (Test-Path $Dest)) { New-Item -ItemType Directory -Path $Dest | Out-Null }
$batch = Join-Path $env:TEMP ("mcs_get_{0}.txt" -f $Date)
@(
    'cd /outbound',
    "lcd $Dest",
    "mget ACK_${Date}_*.csv",
    'bye'
) | Set-Content -Path $batch -Encoding ASCII

& psftp.exe -batch -P $Port -i $KeyFile -b $batch "$User@$HostName"
if ($LASTEXITCODE -ne 0) { Write-Output "ERROR transfer failed rc=$LASTEXITCODE"; exit 5 }

$got = Get-ChildItem -Path $Dest -Filter "ACK_${Date}_*.csv" -ErrorAction SilentlyContinue
if (-not $got) { Write-Output "NOFILES"; exit 3 }
Write-Output ("OK files={0}" -f @($got).Count)
exit 0

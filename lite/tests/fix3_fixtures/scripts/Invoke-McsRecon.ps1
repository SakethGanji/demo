<#
 Invoke-McsRecon.ps1 - Windows-side reconciliation (fallback when perl is not installed).
 Exit codes: 0 balanced (exact or within tolerance), 2 differences, 3 file error
#>
param(
    [Parameter(Mandatory = $true)][string]$Settle,
    [Parameter(Mandatory = $true)][string]$Ack,
    [int]$Tolerance = 2
)

if (-not (Test-Path $Settle) -or -not (Test-Path $Ack)) { Write-Output "ERROR cannot open input"; exit 3 }

$s = @{}
foreach ($l in Get-Content $Settle) {
    if ($l.StartsWith('S')) {
        $id = $l.Substring(1, 10).Trim()
        $netStr = $l.Substring(1 + 10 + 8 + 8 + 1 + 3 + 5 * 13, 13)
        $s[$id] = [long]$netStr.Replace('+', '')
    }
}
$a = @{}
$lines = Get-Content $Ack
if ($lines[0] -notmatch '^txn_id,merchant,net_cents,status') { Write-Output "ERROR bad ack header"; exit 3 }
foreach ($l in $lines | Select-Object -Skip 1) {
    if ($l.Trim() -eq '') { continue }
    $c = $l.Split(',')
    $a[$c[0]] = @{ net = [long]$c[2]; st = $c[3] }
}

$bad = 0; $ok = 0
foreach ($id in ($s.Keys + $a.Keys | Sort-Object -Unique)) {
    if (-not $s.ContainsKey($id)) { Write-Output "EXTRA|$id"; $bad++; continue }
    if (-not $a.ContainsKey($id)) { Write-Output "MISSING|$id"; $bad++; continue }
    if ($a[$id].st -eq 'REJ') { Write-Output "BANKREJ|$id"; $bad++; continue }
    $d = [math]::Abs($a[$id].net - $s[$id])
    if ($d -gt $Tolerance) { Write-Output "AMOUNT|$id|$d"; $bad++ } else { $ok++ }
}
Write-Output "SUMMARY ok=$ok bad=$bad"
if ($bad -gt 0) { exit 2 }
exit 0

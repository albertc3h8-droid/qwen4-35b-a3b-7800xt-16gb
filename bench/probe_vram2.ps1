$pid_llama = (Get-Process -Name llama-server -ErrorAction SilentlyContinue | Select-Object -First 1).Id
if (-not $pid_llama) { "no llama-server process"; exit 1 }
$ded = @(); $shr = @()
$end = (Get-Date).AddSeconds(45)
$tag = "pid_$pid_llama"
while ((Get-Date) -lt $end) {
    try {
        $c = Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
        foreach ($s in $c.CounterSamples) {
            if ($s.InstanceName -like "*$pid_llama*") { $ded += [double]$s.CookedValue }
        }
    } catch {}
    try {
        $c2 = Get-Counter '\GPU Process Memory(*)\Shared Usage' -ErrorAction SilentlyContinue
        foreach ($s in $c2.CounterSamples) {
            if ($s.InstanceName -like "*$pid_llama*") { $shr += [double]$s.CookedValue }
        }
    } catch {}
    Start-Sleep -Milliseconds 1500
}
function Stats($a) {
    if ($a.Count -eq 0) { return "n/a" }
    $max = ($a | Measure-Object -Maximum).Maximum
    $avg = ($a | Measure-Object -Average).Average
    "{0:N0} avg / {1:N0} max MiB" -f ($avg/1MB), ($max/1MB)
}
"$tag dedicated: " + (Stats $ded)
"$tag shared:    " + (Stats $shr)

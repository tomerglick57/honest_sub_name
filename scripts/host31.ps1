# Runs on the LAN host over SSH (scripts/label31.sh): load the 31b in LM Studio, then watch the host's model switch.
# Exit codes: 3 = the switch is on, now or since; 4 = no room or no model; 0 = the model is gone (TTL, or unloaded).
$ErrorActionPreference = 'SilentlyContinue'; $ProgressPreference = 'SilentlyContinue'
$lms = "$env:USERPROFILE\.lmstudio\bin\lms.exe"; $id = 'google/gemma-4-31b-qat'
$flag = '@SWITCH@'  # a JSON file, {"models": "on" or "off"}; label31.sh fills its path in
function Off { try { (Get-Content $flag -Raw -ErrorAction Stop | ConvertFrom-Json).models -eq 'off' } catch { $false } }  # unreadable counts as on
function State { ((Invoke-RestMethod http://127.0.0.1:1235/api/v0/models -TimeoutSec 10).data | ? { $_.id -eq $id }).state }
# LM Studio loads a model again when a request names it: say so first (label31.sh cuts the route), then unload, and look again
function Gone { foreach ($i in 1..8) { Start-Sleep -Milliseconds 700; if ((State) -ne 'not-loaded') { & $lms unload $id 2>&1 | Out-Null } } }
if (-not (Off)) { 'SWITCH ON'; exit 3 }
if ((State) -ne 'loaded') {
  $free = [int](nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | select -First 1)
  if ($free -lt 23000) { "NO ROOM: $free MB free"; exit 4 }
  # TTL: if this PC or the connection dies, the model leaves by itself
  & $lms load $id --context-length 16384 --parallel 4 --gpu max --ttl 900 -y 2>&1 | Out-Null
}
if ((State) -ne 'loaded') { 'NOT LOADED'; exit 4 }
"READY $(nvidia-smi --query-gpu=memory.free --format=csv,noheader)"
$n = 0
while ($true) {
  if (-not (Off)) { Start-Sleep -Milliseconds 300; if (-not (Off)) { 'SWITCH ON'; Gone; exit 3 } }
  if ((++$n % 15) -eq 0 -and (State) -eq 'not-loaded') { 'UNLOADED'; exit 0 }
  Start-Sleep 2
}

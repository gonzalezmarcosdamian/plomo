# Expulsa el pen de Rekordbox de forma segura, y si Windows se niega dice quien lo tiene.
#
# POR QUE EXISTE (2026-12-14)
# El SanDisk figura como disco FIJO, asi que el verbo "Expulsar" del Explorador no hace nada.
# Hay que pedirle la expulsion al dispositivo USB padre (CM_Request_Device_EjectW). Ese dia
# devolvio veto 6: el evento 225 de Kernel-PnP nombraba a dllhost con vp9fs.dll, que es
# Docker Desktop / WSL montando las unidades por Plan9. Se resolvio con `docker stop` del
# contenedor, `docker desktop stop` y expulsar de nuevo.
#
# SEGURIDAD
# Solo toca un disco USB que no sea de arranque ni de sistema y que tenga la carpeta PIONEER
# (un pen exportado por Rekordbox). El disco de respaldo externo tambien puede ser D: y no
# tiene PIONEER: no lo expulsa.
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File scripts/expulsar_pen.ps1            # D:
#   powershell -ExecutionPolicy Bypass -File scripts/expulsar_pen.ps1 -Letra E
param([string]$Letra = 'D')
$ErrorActionPreference = 'Stop'

$part = Get-Partition -DriveLetter $Letra
$disk = Get-Disk -Number $part.DiskNumber
"disco {0}: {1}, bus {2}, {3:n0} GB" -f $disk.Number, $disk.FriendlyName, $disk.BusType, ($disk.Size / 1GB)
if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem) { throw "${Letra}: no es un disco USB: no lo toco" }
if (-not (Test-Path "${Letra}:\PIONEER")) { throw "${Letra}: no tiene la carpeta PIONEER: no parece el pen de Rekordbox" }

$pnp = (Get-CimInstance Win32_DiskDrive | Where-Object Index -eq $disk.Number).PNPDeviceID
$padre = (Get-PnpDeviceProperty -InstanceId $pnp -KeyName 'DEVPKEY_Device_Parent').Data
"dispositivo $pnp"
"padre       $padre"
if ($padre -notlike 'USB\VID*') { throw "el padre no es el dispositivo USB: $padre" }

Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public static class CfgPen {
 [DllImport("cfgmgr32.dll", CharSet=CharSet.Unicode)] public static extern int CM_Locate_DevNodeW(out uint d, string id, uint f);
 [DllImport("cfgmgr32.dll", CharSet=CharSet.Unicode)] public static extern int CM_Request_Device_EjectW(uint d, out int veto, StringBuilder n, int l, uint f);
}
"@
$antes = Get-Date
$d = [uint32]0
$r = [CfgPen]::CM_Locate_DevNodeW([ref]$d, $padre, 0)
if ($r) { throw "CM_Locate_DevNodeW devolvio $r" }
$veto = 0
$nombre = New-Object System.Text.StringBuilder 512
$r = [CfgPen]::CM_Request_Device_EjectW($d, [ref]$veto, $nombre, 512, 0)
"resultado $r, veto $veto '$nombre'"
Start-Sleep 4

# La post-condicion: la unidad ya no esta. Un resultado 0 sin esto no prueba nada.
if (-not (Test-Path "${Letra}:\")) { "EXPULSADO: ${Letra}: ya no esta. Se puede sacar."; exit 0 }

"NO SE EXPULSO: ${Letra}: sigue montada."
# Quien la tiene: el evento 225 de Kernel-PnP nombra el proceso que veto.
try {
    Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Configuration'; Id = 225; StartTime = $antes.AddSeconds(-5) } -MaxEvents 3 |
        ForEach-Object { "veto: " + ($_.Message -replace '\s+', ' ') }
} catch { "no hay evento 225 que diga quien la tiene" }
"Si aparece dllhost con vp9fs.dll es Docker Desktop / WSL: docker stop <contenedor>, docker desktop stop, y correr esto de nuevo."
"Lo que se pare se avisa para volver a levantarlo."
exit 1

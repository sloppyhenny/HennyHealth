import sys
import os
import platform
import base64
import subprocess
import json
import shutil
import time
import html
import getpass
from datetime import datetime
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QProgressBar, QStackedWidget, QTextEdit, QMessageBox,
    QFileDialog, QGridLayout, QScrollArea
)

APP_NAME = "HennyHealth"
APP_VERSION = "1.3.0"

BLUE = "#2878F0"
BG = "#0B1220"
PANEL = "#121D2E"
PANEL_ALT = "#172438"
TEXT = "#E8EEF7"
MUTED = "#9AAAC0"
GREEN = "#35C58A"
AMBER = "#F2B84B"
RED = "#F06A72"
INFO = "#68A4FF"

STATUS_RANK = {"ok": 1, "info": 2, "warning": 3, "critical": 4}
STATUS_LABEL = {"ok": "OK", "info": "INFO", "warning": "WARNING", "critical": "CRITICAL"}
STATUS_DARK = {
    "ok": ("#35C58A", "#14382B"),
    "info": ("#68A4FF", "#132A45"),
    "warning": ("#F2B84B", "#3D2F12"),
    "critical": ("#F06A72", "#3D1A1F"),
}
STATUS_LIGHT = {
    "ok": ("#166534", "#DCFCE7"),
    "info": ("#1D4ED8", "#DBEAFE"),
    "warning": ("#B45309", "#FEF3C7"),
    "critical": ("#B91C1C", "#FEE2E2"),
}
MEMORY_TYPES = {
    20: "DDR", 21: "DDR2", 22: "DDR2 FB-DIMM", 24: "DDR3", 26: "DDR4",
    27: "LPDDR", 28: "LPDDR2", 29: "LPDDR3", 30: "LPDDR4", 34: "DDR5", 35: "LPDDR5",
}

HARDWARE_PS = r'''
$ErrorActionPreference = 'SilentlyContinue'
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$bb = Get-CimInstance Win32_BaseBoard
$bios = Get-CimInstance Win32_BIOS
$mem = @(Get-CimInstance Win32_PhysicalMemory | ForEach-Object {
    [pscustomobject]@{
        Capacity = $_.Capacity
        Speed = $_.Speed
        ConfiguredClockSpeed = $_.ConfiguredClockSpeed
        Manufacturer = "$($_.Manufacturer)".Trim()
        PartNumber = "$($_.PartNumber)".Trim()
        Slot = "$($_.DeviceLocator)"
        MemoryType = $_.SMBIOSMemoryType
    }
})
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object {
    $res = $null
    if ($_.CurrentHorizontalResolution -and $_.CurrentVerticalResolution) { $res = "$($_.CurrentHorizontalResolution) x $($_.CurrentVerticalResolution)" }
    $driverDate = $null
    if ($_.DriverDate) { $driverDate = $_.DriverDate.ToString('yyyy-MM-dd') }
    [pscustomobject]@{
        Name = "$($_.Name)".Trim()
        AdapterRAM = $_.AdapterRAM
        DriverVersion = "$($_.DriverVersion)"
        DriverDate = $driverDate
        VideoProcessor = "$($_.VideoProcessor)"
        Resolution = $res
        RefreshRate = $_.CurrentRefreshRate
        Vendor = "$($_.AdapterCompatibility)"
        Status = "$($_.Status)"
    }
})
$disks = @(Get-CimInstance Win32_DiskDrive | ForEach-Object {
    [pscustomobject]@{
        Model = "$($_.Model)".Trim()
        Size = $_.Size
        MediaType = "$($_.MediaType)"
        InterfaceType = "$($_.InterfaceType)"
        Status = "$($_.Status)"
    }
})
$volumes = @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    [pscustomobject]@{
        DeviceID = "$($_.DeviceID)"
        VolumeName = "$($_.VolumeName)"
        FileSystem = "$($_.FileSystem)"
        Size = $_.Size
        FreeSpace = $_.FreeSpace
    }
})
$battery = Get-CimInstance Win32_Battery | Select-Object -First 1
$osInstall = $null
if ($os.InstallDate) { $osInstall = $os.InstallDate.ToString('yyyy-MM-dd') }
$osBoot = $null
if ($os.LastBootUpTime) { $osBoot = $os.LastBootUpTime.ToString('yyyy-MM-dd HH:mm') }
$osInfo = [pscustomobject]@{
    Caption = "$($os.Caption)"
    Version = "$($os.Version)"
    Build = "$($os.BuildNumber)"
    InstallDate = $osInstall
    LastBoot = $osBoot
}
$cpuInfo = [pscustomobject]@{
    Name = "$($cpu.Name)".Trim()
    Manufacturer = "$($cpu.Manufacturer)"
    NumberOfCores = $cpu.NumberOfCores
    NumberOfLogicalProcessors = $cpu.NumberOfLogicalProcessors
    MaxClockSpeed = $cpu.MaxClockSpeed
    L2CacheSize = $cpu.L2CacheSize
    L3CacheSize = $cpu.L3CacheSize
}
$biosRelease = $null
if ($bios.ReleaseDate) { $biosRelease = $bios.ReleaseDate.ToString('yyyy-MM-dd') }
$biosInfo = [pscustomobject]@{
    Manufacturer = "$($bios.Manufacturer)"
    Version = "$($bios.SMBIOSBIOSVersion)"
    ReleaseDate = $biosRelease
}
$batteryInfo = $null
if ($battery) {
    $batteryInfo = [pscustomobject]@{
        Name = "$($battery.Name)"
        ChargePercent = $battery.EstimatedChargeRemaining
        StatusCode = $battery.BatteryStatus
    }
}
$result = [pscustomobject]@{
    os = $osInfo
    cs = [pscustomobject]@{ Manufacturer = "$($cs.Manufacturer)"; Model = "$($cs.Model)"; TotalPhysicalMemory = $cs.TotalPhysicalMemory }
    cpu = $cpuInfo
    bb = [pscustomobject]@{ Manufacturer = "$($bb.Manufacturer)"; Product = "$($bb.Product)" }
    bios = $biosInfo
    memory = $mem
    gpus = $gpus
    disks = $disks
    volumes = $volumes
    battery = $batteryInfo
}
ConvertTo-Json -InputObject $result -Depth 5 -Compress
'''

GPU_COUNTER_PS = r'''
$ErrorActionPreference = 'SilentlyContinue'
$util = $null
$eng = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object { $_.Name -match 'engtype_3D' })
if ($eng.Count -gt 0) {
    $sum = ($eng | Measure-Object -Property UtilizationPercentage -Sum).Sum
    if ($null -ne $sum) { $util = [math]::Round([math]::Min([double]$sum, 100), 1) }
}
$mem = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory | Select-Object -First 1
$dedicated = $null
$shared = $null
if ($mem) { $dedicated = $mem.DedicatedUsage; $shared = $mem.SharedUsage }
$info = [pscustomobject]@{
    utilization_percent = $util
    dedicated_usage = $dedicated
    shared_usage = $shared
}
ConvertTo-Json -InputObject $info -Compress
'''

ACPI_TEMP_PS = r'''
$ErrorActionPreference = 'SilentlyContinue'
$t = @(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature | ForEach-Object { $_.CurrentTemperature })
ConvertTo-Json -InputObject $t -Compress
'''

TELEMETRY_PS = r'''
$ErrorActionPreference = 'SilentlyContinue'
$util = $null
$eng = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object { $_.Name -match 'engtype_3D' })
if ($eng.Count -gt 0) {
    $sum = ($eng | Measure-Object -Property UtilizationPercentage -Sum).Sum
    if ($null -ne $sum) { $util = [math]::Round([math]::Min([double]$sum, 100), 1) }
}
$mem = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory | Select-Object -First 1
$dedicated = $null
$shared = $null
if ($mem) { $dedicated = $mem.DedicatedUsage; $shared = $mem.SharedUsage }
$acpi = @(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature | ForEach-Object { $_.CurrentTemperature })
$info = [pscustomobject]@{
    utilization_percent = $util
    dedicated_usage = $dedicated
    shared_usage = $shared
    acpi_temperatures = $acpi
}
ConvertTo-Json -InputObject $info -Compress
'''

DETAILS_PS = r'''
$ErrorActionPreference = 'SilentlyContinue'
$disks = @(Get-PhysicalDisk | ForEach-Object {
    [pscustomobject]@{
        Name = "$($_.FriendlyName)"
        MediaType = "$($_.MediaType)"
        BusType = "$($_.BusType)"
        Health = "$($_.HealthStatus)"
        Operational = "$($_.OperationalStatus -join ', ')"
        Size = $_.Size
    }
})
$defender = $null
$mp = Get-MpComputerStatus
if ($mp) {
    $sigUpdated = $null
    if ($mp.AntivirusSignatureLastUpdated) { $sigUpdated = $mp.AntivirusSignatureLastUpdated.ToString('yyyy-MM-dd HH:mm') }
    $defender = [pscustomobject]@{
        AntivirusEnabled = $mp.AntivirusEnabled
        RealTimeProtectionEnabled = $mp.RealTimeProtectionEnabled
        SignatureAge = $mp.AntivirusSignatureAge
        SignatureLastUpdated = $sigUpdated
        TamperProtected = $mp.IsTamperProtected
    }
}
$avProducts = @(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | ForEach-Object { "$($_.displayName)" })
$ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; Level = 1, 2; StartTime = (Get-Date).AddDays(-7) } -MaxEvents 200)
$events = [pscustomobject]@{
    Count = $ev.Count
    Crashes = @($ev | Where-Object { $_.Id -in 41, 1001, 6008 }).Count
}
$battery = $null
$bat = Get-CimInstance Win32_Battery | Select-Object -First 1
if ($bat) {
    $static = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData | Select-Object -First 1
    $full = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity | Select-Object -First 1
    $design = $null
    $fullCap = $null
    if ($static) { $design = $static.DesignedCapacity }
    if ($full) { $fullCap = $full.FullChargedCapacity }
    $battery = [pscustomobject]@{
        Name = "$($bat.Name)"
        ChargePercent = $bat.EstimatedChargeRemaining
        StatusCode = $bat.BatteryStatus
        DesignCapacity = $design
        FullChargeCapacity = $fullCap
    }
}
$pending = $false
if (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired') { $pending = $true }
if (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name PendingFileRenameOperations) { $pending = $true }
$result = [pscustomobject]@{
    disks = $disks
    defender = $defender
    av_products = $avProducts
    events = $events
    battery = $battery
    pending_reboot = $pending
}
ConvertTo-Json -InputObject $result -Depth 5 -Compress
'''


def _creation_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def system_drive_root():
    if platform.system() == "Windows":
        drive = os.environ.get("SystemDrive") or "C:"
        return drive.rstrip("\\/") + "\\"
    return os.path.abspath(os.sep)


def run_powershell(command, timeout=25):
    if platform.system() != "Windows":
        return ""
    try:
        # Force UTF-8 output and send the script as UTF-16LE base64. This avoids
        # code page mix-ups and command-line quoting problems on Windows.
        wrapped = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "$OutputEncoding = [System.Text.Encoding]::UTF8; " + command
        )
        encoded = base64.b64encode(wrapped.encode("utf-16-le")).decode("ascii")
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, creationflags=_creation_flags(),
        )
        return (result.stdout or "").strip()
    except Exception:
        return ""


def parse_json(text, default=None):
    try:
        return json.loads(text) if text else default
    except Exception:
        return default


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return value
    return []


def _num(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def fmt_bytes(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return "Unavailable"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"
        n /= 1024
    return "Unavailable"


def fmt_mb(value):
    try:
        mb = float(value)
    except (TypeError, ValueError):
        return "Unavailable"
    if mb >= 1024:
        return f"{mb / 1024:.1f} GB"
    return f"{mb:.0f} MB"


def fmt_uptime(seconds):
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return "Unavailable"
    days, rem = divmod(max(0, seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days}d {hours}h {minutes}m"
    return f"{hours}h {minutes}m"


def _gpu_display_name(info):
    names = [str(g.get("name") or "").strip() for g in _as_list(info.get("gpus")) if g.get("name")]
    return " + ".join(dict.fromkeys(names)) if names else "Not detected"


def collect_system_info():
    info = {
        "computer": platform.node() or "Unknown",
        "user": os.environ.get("USERNAME") or (getpass.getuser() if hasattr(getpass, "getuser") else ""),
        "os": platform.platform(),
        "os_name": platform.system(),
        "windows_version": platform.version(),
        "architecture": platform.machine() or "Unknown",
        "processor": platform.processor() or "Not reported by the operating system",
        "cpu_manufacturer": "",
        "physical_cpus": psutil.cpu_count(logical=False) or 0,
        "logical_cpus": psutil.cpu_count(logical=True) or 0,
        "cpu_max_clock_mhz": None,
        "cpu_cache": "",
        "ram_total": psutil.virtual_memory().total,
        "ram_speed_mhz": None,
        "ram_type": "",
        "ram_modules": [],
        "motherboard": "Unavailable",
        "bios": "Unavailable",
        "manufacturer": "",
        "model": "",
        "install_date": None,
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
        "gpu": "Not detected",
        "gpus": [],
        "disks": [],
        "volumes": [],
        "battery": None,
    }
    if platform.system() == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    info["processor"] = line.split(":", 1)[1].strip()
                    break
        except Exception:
            pass
    if platform.system() == "Windows":
        data = parse_json(run_powershell(HARDWARE_PS, timeout=30), {}) or {}
        osd = data.get("os") or {}
        cs = data.get("cs") or {}
        cpud = data.get("cpu") or {}
        bb = data.get("bb") or {}
        bios = data.get("bios") or {}
        if osd.get("Caption"):
            build = osd.get("Build")
            info["os"] = f"{osd.get('Caption')} (build {build})" if build else str(osd.get("Caption"))
            info["os_name"] = str(osd.get("Caption"))
            info["windows_version"] = str(osd.get("Version") or info["windows_version"])
            info["install_date"] = osd.get("InstallDate")
        if cs.get("Manufacturer") or cs.get("Model"):
            info["manufacturer"] = str(cs.get("Manufacturer") or "").strip()
            info["model"] = str(cs.get("Model") or "").strip()
        if cpud.get("Name"):
            info["processor"] = str(cpud.get("Name"))
        info["cpu_manufacturer"] = str(cpud.get("Manufacturer") or "")
        if cpud.get("NumberOfCores"):
            info["physical_cpus"] = int(_num(cpud.get("NumberOfCores"), info["physical_cpus"]) or info["physical_cpus"])
        if cpud.get("NumberOfLogicalProcessors"):
            info["logical_cpus"] = int(_num(cpud.get("NumberOfLogicalProcessors"), info["logical_cpus"]) or info["logical_cpus"])
        if cpud.get("MaxClockSpeed"):
            info["cpu_max_clock_mhz"] = int(_num(cpud.get("MaxClockSpeed"), 0) or 0) or None
        cache_bits = []
        if cpud.get("L2CacheSize"):
            cache_bits.append(f"L2 {fmt_bytes(float(cpud['L2CacheSize']) * 1024)}")
        if cpud.get("L3CacheSize"):
            cache_bits.append(f"L3 {fmt_bytes(float(cpud['L3CacheSize']) * 1024)}")
        info["cpu_cache"] = ", ".join(cache_bits)
        mb = " ".join(x for x in (str(bb.get("Manufacturer") or "").strip(), str(bb.get("Product") or "").strip()) if x)
        if mb:
            info["motherboard"] = mb
        bios_bits = []
        if bios.get("Manufacturer"):
            bios_bits.append(str(bios.get("Manufacturer")).strip())
        if bios.get("Version"):
            bios_bits.append(str(bios.get("Version")).strip())
        if bios.get("ReleaseDate"):
            bios_bits.append(f"({bios.get('ReleaseDate')})")
        if bios_bits:
            info["bios"] = " ".join(bios_bits)

        modules = []
        speeds = []
        types = []
        for m in _as_list(data.get("memory")):
            cap = _num(m.get("Capacity"), 0) or 0
            speed = _num(m.get("ConfiguredClockSpeed"), None) or _num(m.get("Speed"), None)
            mtype = MEMORY_TYPES.get(int(_num(m.get("MemoryType"), 0) or 0), "")
            if speed:
                speeds.append(speed)
            if mtype:
                types.append(mtype)
            modules.append({
                "capacity": int(cap),
                "speed_mhz": int(speed) if speed else None,
                "manufacturer": str(m.get("Manufacturer") or "").strip(),
                "part": str(m.get("PartNumber") or "").strip(),
                "slot": str(m.get("Slot") or "").strip(),
                "type": mtype,
            })
        info["ram_modules"] = modules
        if speeds:
            info["ram_speed_mhz"] = int(max(speeds))
        if types:
            info["ram_type"] = max(set(types), key=types.count)
        if cs.get("TotalPhysicalMemory"):
            info["ram_total"] = int(_num(cs.get("TotalPhysicalMemory"), info["ram_total"]) or info["ram_total"])

        gpus = []
        for g in _as_list(data.get("gpus")):
            name = str(g.get("Name") or "").strip()
            if not name:
                continue
            ram = _num(g.get("AdapterRAM"), None)
            gpus.append({
                "name": name,
                "vram_bytes": int(ram) if ram and ram > 0 else None,
                "driver_version": str(g.get("DriverVersion") or "").strip(),
                "driver_date": g.get("DriverDate"),
                "video_processor": str(g.get("VideoProcessor") or "").strip(),
                "resolution": g.get("Resolution"),
                "refresh_hz": _num(g.get("RefreshRate"), None),
                "vendor": str(g.get("Vendor") or "").strip(),
                "status": str(g.get("Status") or "").strip(),
            })
        info["gpus"] = gpus
        info["gpu"] = _gpu_display_name(info)
        info["disks"] = [{
            "model": str(d.get("Model") or "").strip(),
            "size": int(_num(d.get("Size"), 0) or 0),
            "media_type": str(d.get("MediaType") or "").strip(),
            "interface": str(d.get("InterfaceType") or "").strip(),
            "status": str(d.get("Status") or "").strip(),
        } for d in _as_list(data.get("disks"))]
        info["volumes"] = [{
            "device": str(v.get("DeviceID") or "").strip(),
            "label": str(v.get("VolumeName") or "").strip(),
            "filesystem": str(v.get("FileSystem") or "").strip(),
            "size": int(_num(v.get("Size"), 0) or 0),
            "free": int(_num(v.get("FreeSpace"), 0) or 0),
        } for v in _as_list(data.get("volumes"))]
        bat = data.get("battery")
        if isinstance(bat, dict) and bat.get("Name"):
            info["battery"] = {
                "name": str(bat.get("Name")),
                "charge_percent": _num(bat.get("ChargePercent"), None),
                "status_code": _num(bat.get("StatusCode"), None),
            }
    return info

def _find_nvidia_smi():
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    for cand in (r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
        if os.path.exists(cand):
            return cand
    return None


def collect_gpu_telemetry(gpu_names=None, counters=None):
    result = {"available": False, "source": "unavailable", "adapters": [], "detail": ""}
    if platform.system() != "Windows":
        result["detail"] = "GPU telemetry is Windows-only in this version."
        return result

    if counters is None:
        exe = _find_nvidia_smi()
        if exe:
            try:
                query = "index,name,temperature.gpu,utilization.gpu,utilization.memory,memory.used,memory.total,driver_version"
                proc = subprocess.run(
                    [exe, f"--query-gpu={query}", "--format=csv,noheader,nounits"],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=8, creationflags=_creation_flags(),
                )
                adapters = []
                for line in (proc.stdout or "").strip().splitlines():
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 8:
                        adapters.append({
                            "index": int(_num(parts[0], len(adapters)) or len(adapters)),
                            "name": parts[1],
                            "temperature_c": _num(parts[2]),
                            "utilization_percent": _num(parts[3]),
                            "memory_utilization_percent": _num(parts[4]),
                            "memory_used_mb": _num(parts[5]),
                            "memory_total_mb": _num(parts[6]),
                            "driver": parts[7],
                            "source": "nvidia-smi",
                        })
                if adapters:
                    result.update({
                        "available": True,
                        "source": "nvidia-smi",
                        "adapters": adapters,
                        "detail": "NVIDIA telemetry from nvidia-smi (temperature, utilization and VRAM).",
                    })
                    return result
            except Exception:
                pass
        data = parse_json(run_powershell(GPU_COUNTER_PS, timeout=15), {}) or {}
    else:
        data = counters if isinstance(counters, dict) else {}
    util = _num(data.get("utilization_percent"))
    dedicated = _num(data.get("dedicated_usage"))
    shared = _num(data.get("shared_usage"))
    if util is not None or dedicated is not None:
        name = (gpu_names or [None])[0] or "Graphics adapter"
        adapter = {
            "index": 0,
            "name": name,
            "utilization_percent": util,
            "memory_used_mb": round(dedicated / (1024 * 1024), 0) if dedicated is not None else None,
            "memory_total_mb": None,
            "temperature_c": None,
            "source": "Windows GPU performance counters",
        }
        result.update({
            "available": True,
            "source": "Windows GPU performance counters",
            "adapters": [adapter],
            "shared_bytes": shared,
            "detail": "Utilization comes from Windows 3D GPU engine counters, summed across adapters. Temperature and total VRAM are not exposed by these counters.",
        })
    else:
        result["detail"] = "No GPU telemetry source is available on this system."
    return result


def collect_temperatures(gpu_telemetry=None, acpi_data=None):
    readings = []
    for a in (gpu_telemetry or {}).get("adapters", []):
        temp = _num(a.get("temperature_c"))
        if temp is not None and -20 < temp < 150:
            readings.append({
                "label": f"{a.get('name', 'GPU')} (GPU)",
                "celsius": round(temp, 1),
                "source": a.get("source", "GPU driver"),
                "primary": True,
            })
    try:
        sensors = getattr(psutil, "sensors_temperatures", None)
        if sensors:
            data = sensors() or {}
            for chip, entries in data.items():
                for entry in entries:
                    temp = _num(getattr(entry, "current", None))
                    if temp is not None and -20 < temp < 150:
                        readings.append({
                            "label": getattr(entry, "label", None) or chip,
                            "celsius": round(temp, 1),
                            "source": f"psutil ({chip})",
                            "primary": True,
                        })
    except Exception:
        pass
    has_primary = any(r["primary"] for r in readings)
    if platform.system() == "Windows" and not has_primary:
        if acpi_data is None:
            data = parse_json(run_powershell(ACPI_TEMP_PS, timeout=8), None)
        else:
            data = acpi_data
        for raw_temp in _as_list(data):
            temp = _num(raw_temp)
            if temp is None:
                continue
            celsius = round(temp / 10.0 - 273.15, 1)
            if 0 < celsius < 130:
                readings.append({
                    "label": "ACPI thermal zone",
                    "celsius": celsius,
                    "source": "Windows WMI (ACPI)",
                    "primary": False,
                })
    return readings


def collect_telemetry(gpu_names=None):
    if platform.system() != "Windows":
        gpu = collect_gpu_telemetry(gpu_names)
        return {"gpu": gpu, "temperatures": collect_temperatures(gpu)}
    if _find_nvidia_smi():
        gpu = collect_gpu_telemetry(gpu_names)
        return {"gpu": gpu, "temperatures": collect_temperatures(gpu)}
    # One hidden PowerShell call per refresh: GPU counters and ACPI temperatures.
    combined = parse_json(run_powershell(TELEMETRY_PS, timeout=15), {}) or {}
    gpu = collect_gpu_telemetry(gpu_names, counters=combined)
    temps = collect_temperatures(gpu, acpi_data=combined.get("acpi_temperatures", []))
    return {"gpu": gpu, "temperatures": temps}


def summarize_gpu_telemetry(telemetry):
    adapters = (telemetry or {}).get("gpu", {}).get("adapters", [])
    utils = [a["utilization_percent"] for a in adapters if a.get("utilization_percent") is not None]
    temps = [a["temperature_c"] for a in adapters if a.get("temperature_c") is not None]
    used = [a["memory_used_mb"] for a in adapters if a.get("memory_used_mb") is not None]
    total = [a["memory_total_mb"] for a in adapters if a.get("memory_total_mb") is not None]
    return {
        "utilization_percent": max(utils) if utils else None,
        "temperature_c": max(temps) if temps else None,
        "memory_used_mb": sum(used) if used else None,
        "memory_total_mb": sum(total) if total else None,
    }


def make_check(check_id, name, value, status, detail):
    if status not in STATUS_RANK:
        status = "info"
    return {"id": check_id, "name": name, "value": str(value), "status": status, "detail": str(detail)}


def count_statuses(checks):
    counts = {"critical": 0, "warning": 0, "ok": 0, "info": 0}
    for c in checks:
        if c["status"] in counts:
            counts[c["status"]] += 1
    return counts


def compute_score(checks):
    score = 100
    for c in checks:
        if c["status"] == "critical":
            score -= 25
        elif c["status"] == "warning":
            score -= 10
    return max(0, score)


def collect_quick_scan():
    info = collect_system_info()
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=1)
    system_root = system_drive_root()
    disk = psutil.disk_usage(system_root)
    gpu_names = [g["name"] for g in info.get("gpus", []) if g.get("name")]
    telemetry = collect_telemetry(gpu_names)
    temps = telemetry["temperatures"]
    gpu_tele = telemetry["gpu"]
    gpu_summary = summarize_gpu_telemetry(telemetry)
    checks = []

    if cpu >= 90:
        checks.append(make_check("cpu_load", "CPU load", f"{cpu:.0f}%", "critical",
                                 "CPU load is very high right now. Close heavy apps or check Task Manager to see what is using the CPU."))
    elif cpu >= 75:
        checks.append(make_check("cpu_load", "CPU load", f"{cpu:.0f}%", "warning",
                                 "CPU load is elevated right now. Something is using a lot of CPU. Check Task Manager if this stays high."))
    else:
        checks.append(make_check("cpu_load", "CPU load", f"{cpu:.0f}%", "ok",
                                 f"Current load across {info.get('logical_cpus') or '?'} logical processors is within the expected range."))

    if vm.percent >= 90:
        checks.append(make_check("memory", "Memory use", f"{vm.percent:.0f}%", "critical",
                                 f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)} is in use. Close programs or restart the PC to free memory."))
    elif vm.percent >= 80:
        checks.append(make_check("memory", "Memory use", f"{vm.percent:.0f}%", "warning",
                                 f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)} is in use. Close unused programs if the PC feels slow."))
    else:
        checks.append(make_check("memory", "Memory use", f"{vm.percent:.0f}%", "ok",
                                 f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)} is in use ({fmt_bytes(vm.available)} available)."))

    if disk.percent >= 95:
        checks.append(make_check("system_drive", "System drive use", f"{disk.percent:.0f}%", "critical",
                                 f"Only {fmt_bytes(disk.free)} is free on the Windows drive. Free space now: low disk space can stop updates and slow the PC."))
    elif disk.percent >= 85:
        checks.append(make_check("system_drive", "System drive use", f"{disk.percent:.0f}%", "warning",
                                 f"{fmt_bytes(disk.free)} is free of {fmt_bytes(disk.total)} on the Windows drive. Consider removing old files or apps."))
    else:
        checks.append(make_check("system_drive", "System drive use", f"{disk.percent:.0f}%", "ok",
                                 f"{fmt_bytes(disk.free)} is free of {fmt_bytes(disk.total)} on the Windows drive."))

    primary_temps = [t for t in temps if t.get("primary")]
    if primary_temps:
        hottest = max(primary_temps, key=lambda t: t["celsius"])
        value = f"{hottest['celsius']:.1f} °C"
        detail = f"Highest reading: {hottest['label']} at {hottest['celsius']:.1f} °C ({hottest['source']})."
        if hottest["celsius"] >= 90:
            checks.append(make_check("temperature", "Temperature", value, "critical", detail + " Let the PC cool down and check fans and airflow."))
        elif hottest["celsius"] >= 80:
            checks.append(make_check("temperature", "Temperature", value, "warning", detail + " This is warm. Check fans and airflow if it stays high while idle."))
        else:
            checks.append(make_check("temperature", "Temperature", value, "ok", detail))
    elif temps:
        hottest = max(temps, key=lambda t: t["celsius"])
        checks.append(make_check("temperature", "Temperature", f"{hottest['celsius']:.1f} °C", "info",
                                 f"Only the {hottest['label']} reading is available ({hottest['source']}). It is not a CPU reading and is shown for reference only."))
    else:
        checks.append(make_check("temperature", "Temperature", "Unavailable", "info",
                                 "No temperature sensor is exposed to normal apps on this PC. This is common on Windows and is not treated as a fault."))

    gpus = info.get("gpus", [])
    if gpus:
        gpu_value = _gpu_display_name(info)
        if gpu_summary["temperature_c"] is not None:
            temp = gpu_summary["temperature_c"]
            detail = f"GPU temperature is {temp:.0f} °C."
            if gpu_summary["utilization_percent"] is not None:
                detail += f" Current utilization is {gpu_summary['utilization_percent']:.0f}%."
            if temp >= 95:
                checks.append(make_check("gpu", "Graphics adapter", gpu_value, "critical", detail + " The GPU is very hot. Check case airflow and fan speed."))
            elif temp >= 85:
                checks.append(make_check("gpu", "Graphics adapter", gpu_value, "warning", detail + " The GPU is hot. Check airflow and dust if this is not under heavy load."))
            else:
                checks.append(make_check("gpu", "Graphics adapter", gpu_value, "ok", detail))
        elif gpu_tele.get("available"):
            util = gpu_summary.get("utilization_percent")
            detail = "GPU driver telemetry is available"
            if util is not None:
                detail += f" (current utilization {util:.0f}%)"
            detail += ". GPU temperature is not exposed on this system."
            checks.append(make_check("gpu", "Graphics adapter", gpu_value, "ok", detail))
        else:
            checks.append(make_check("gpu", "Graphics adapter", gpu_value, "info",
                                     "The adapter was detected, but driver telemetry (utilization, temperature, VRAM) is not available on this system."))
    else:
        checks.append(make_check("gpu", "Graphics adapter", "Not detected", "info",
                                 "No graphics adapter was reported by Windows. This can happen in virtual machines."))

    metrics = {
        "cpu_percent": cpu,
        "ram_percent": vm.percent,
        "ram_used": vm.used,
        "ram_total": vm.total,
        "ram_available": vm.available,
        "disk_percent": disk.percent,
        "disk_used": disk.used,
        "disk_total": disk.total,
        "disk_free": disk.free,
        "max_temperature_c": max((t["celsius"] for t in temps), default=None),
        "gpu_utilization_percent": gpu_summary["utilization_percent"],
        "gpu_temperature_c": gpu_summary["temperature_c"],
        "gpu_memory_used_mb": gpu_summary["memory_used_mb"],
        "gpu_memory_total_mb": gpu_summary["memory_total_mb"],
        "uptime_seconds": int(max(0, time.time() - psutil.boot_time())),
    }
    return {
        "app": APP_NAME,
        "version": APP_VERSION,
        "mode": "Quick Scan",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "system": info,
        "telemetry": telemetry,
        "metrics": metrics,
        "checks": checks,
        "score": compute_score(checks),
        "counts": count_statuses(checks),
        "inventory": {},
        "limitations": [
            "The health score is a simple triage indicator based on current readings and checks. It is not a hardware certification or a guarantee that parts are healthy.",
            "Temperature readings depend on sensors exposed by Windows or the graphics driver. Many Windows PCs do not expose CPU temperature to normal apps; missing sensors are not treated as healthy or faulty.",
            "GPU telemetry comes from nvidia-smi when available, or from Windows GPU performance counters. AMD and Intel temperatures are often not available.",
            "This app is read-only. It does not run stress tests, RAM tests, drive self-tests, repairs or driver updates.",
        ],
    }


def collect_windows_details():
    if platform.system() != "Windows":
        return {}
    return parse_json(run_powershell(DETAILS_PS, timeout=35), {}) or {}


def _details_checks(details, info):
    checks = []
    disks = _as_list(details.get("disks"))
    if disks:
        worst = "ok"
        lines = []
        healthy = 0
        for d in disks:
            name = str(d.get("Name") or "Disk").strip()
            health = str(d.get("Health") or "Unknown").strip()
            extra = ", ".join(x for x in (str(d.get("MediaType") or "").strip(), str(d.get("BusType") or "").strip()) if x)
            low = health.lower()
            if low == "healthy":
                st = "ok"
                healthy += 1
            elif low == "warning":
                st = "warning"
            elif low in ("unhealthy", "failed", "predictivefailure"):
                st = "critical"
            else:
                st = "info"
            if STATUS_RANK[st] > STATUS_RANK[worst]:
                worst = st
            lines.append(f"{name}: {health}" + (f" ({extra})" if extra else ""))
        value = f"{healthy} of {len(disks)} healthy" if healthy == len(disks) else f"{len(disks) - healthy} of {len(disks)} need attention"
        detail = "; ".join(lines) + "."
        if worst == "warning":
            detail += " Back up important files and check the drive with the maker's diagnostic tool."
        elif worst == "critical":
            detail += " Back up important files now and run the drive maker's diagnostic tool."
        checks.append(make_check("storage_health", "Storage health", value, worst, detail))

    defender = details.get("defender")
    avs = [str(a) for a in _as_list(details.get("av_products")) if a]
    third_party = [a for a in avs if "defender" not in a.lower()]
    if isinstance(defender, dict):
        rt = defender.get("RealTimeProtectionEnabled")
        av = defender.get("AntivirusEnabled")
        age = _num(defender.get("SignatureAge"))
        updated = defender.get("SignatureLastUpdated")
        if rt is False or av is False:
            if third_party:
                checks.append(make_check("antivirus", "Antivirus protection", "Third-party", "info",
                                         f"Microsoft Defender is off. Third-party antivirus registered: {', '.join(third_party)}."))
            else:
                checks.append(make_check("antivirus", "Antivirus protection", "Off", "warning",
                                         "Microsoft Defender real-time protection is off. Turn it on in Windows Security unless another antivirus is installed."))
        elif age is not None and age > 7:
            checks.append(make_check("antivirus", "Antivirus protection", f"Signatures {int(age)} days old", "warning",
                                     f"Microsoft Defender signatures were last updated {updated or 'more than 7 days ago'}. Update Windows Security."))
        else:
            detail = "Microsoft Defender real-time protection is on."
            if updated:
                detail += f" Signatures updated {updated}."
            if third_party:
                detail += f" Third-party antivirus also registered: {', '.join(third_party)}."
            checks.append(make_check("antivirus", "Antivirus protection", "On", "ok", detail))
    elif avs:
        checks.append(make_check("antivirus", "Antivirus protection", "Registered", "info",
                                 f"Microsoft Defender status is unavailable. Antivirus registered: {', '.join(avs)}."))

    events = details.get("events")
    if isinstance(events, dict):
        count = int(_num(events.get("Count"), 0) or 0)
        crashes = int(_num(events.get("Crashes"), 0) or 0)
        value = f"{count}{'+' if count >= 200 else ''} events in 7 days"
        if crashes > 0:
            checks.append(make_check("system_events", "System event log", value, "warning",
                                     f"{crashes} unexpected shutdown or crash event(s) (Event ID 41, 1001 or 6008) were found in the last 7 days. Check Windows Update, drivers and storage if this repeats."))
        elif count >= 50:
            checks.append(make_check("system_events", "System event log", value, "info",
                                     "Many critical or error events were logged in the last 7 days. Open Event Viewer for details if the PC is acting up."))
        else:
            checks.append(make_check("system_events", "System event log", value, "ok",
                                     "Only a small number of critical or error events were logged in the last 7 days. No crash events were found."))

    bat = details.get("battery")
    if not isinstance(bat, dict) or not bat.get("Name"):
        base_bat = info.get("battery") or {}
        if base_bat.get("name"):
            bat = {
                "Name": base_bat.get("name"),
                "ChargePercent": base_bat.get("charge_percent"),
                "StatusCode": base_bat.get("status_code"),
            }
        else:
            bat = None
    if isinstance(bat, dict) and bat.get("Name"):
        charge = _num(bat.get("ChargePercent"))
        code = _num(bat.get("StatusCode"))
        design = _num(bat.get("DesignCapacity"))
        full = _num(bat.get("FullChargeCapacity"))
        bits = []
        status = "ok"
        value = f"{charge:.0f}% charged" if charge is not None else "Present"
        health = None
        if design and full and design > 0:
            health = round(full / design * 100)
            bits.append(f"Battery health is about {health}% of design capacity ({full:.0f} / {design:.0f} mWh).")
            if health < 60:
                status = "warning"
                bits.append("Capacity has dropped a lot. Consider a battery check if runtime is short.")
        on_ac = code == 2
        low = (code in (4, 5, 8, 9)) or (charge is not None and charge < 20 and not on_ac)
        if on_ac:
            bits.append("The PC is running on AC power.")
        elif low:
            status = "warning"
            bits.append("Battery is low and the PC is running on battery. Plug in the charger.")
        else:
            bits.append("The battery is charging or running on battery power.")
        if not bits:
            bits.append("Battery information was reported by Windows.")
        checks.append(make_check("battery", "Battery", value, status, " ".join(bits)))

    if details.get("pending_reboot") is True:
        checks.append(make_check("pending_reboot", "Windows restart", "Pending", "info",
                                 "Windows has a pending restart from updates or file changes. Restart when convenient."))
    return checks


def collect_detailed_scan():
    result = collect_quick_scan()
    result["mode"] = "Detailed Scan"
    checks = list(result["checks"])
    info = result["system"]
    inventory = {"volumes": info.get("volumes", []), "disk_health": [], "defender": None,
                 "av_products": [], "events": None, "battery": None, "pending_reboot": None}

    sys_drive = (os.environ.get("SystemDrive") or "C:").upper().rstrip("\\")
    for vol in info.get("volumes", []):
        dev = str(vol.get("device") or "").upper().rstrip("\\")
        size = vol.get("size") or 0
        free = vol.get("free") or 0
        if not dev or dev == sys_drive or size <= 0:
            continue
        pct = (size - free) / size * 100
        label = vol.get("label") or ""
        name = f"Drive {dev} use" + (f" ({label})" if label else "")
        detail = f"{fmt_bytes(free)} free of {fmt_bytes(size)}."
        if pct >= 95:
            checks.append(make_check(f"drive_{dev}", name, f"{pct:.0f}%", "critical", detail + " Free space now; low disk space can stop updates and slow the PC."))
        elif pct >= 85:
            checks.append(make_check(f"drive_{dev}", name, f"{pct:.0f}%", "warning", detail + " Consider removing old files or apps."))
        else:
            checks.append(make_check(f"drive_{dev}", name, f"{pct:.0f}%", "ok", detail))

    uptime = int(max(0, time.time() - psutil.boot_time()))
    if uptime >= 14 * 86400:
        checks.append(make_check("uptime", "System uptime", fmt_uptime(uptime), "info",
                                 "The PC has been on for 14 days or more. A restart finishes updates and resets drivers."))
    else:
        checks.append(make_check("uptime", "System uptime", fmt_uptime(uptime), "ok",
                                 "The PC was started recently enough. No action needed."))

    details = collect_windows_details()
    if details:
        checks.extend(_details_checks(details, info))
        inventory.update({
            "disk_health": _as_list(details.get("disks")),
            "defender": details.get("defender"),
            "av_products": _as_list(details.get("av_products")),
            "events": details.get("events"),
            "battery": details.get("battery"),
            "pending_reboot": details.get("pending_reboot"),
        })

    result["checks"] = checks
    result["inventory"] = inventory
    result["score"] = compute_score(checks)
    result["counts"] = count_statuses(checks)
    result["limitations"] = result["limitations"] + [
        "Detailed Scan adds Windows-only checks: storage health, antivirus status, recent event-log summary, battery health and pending restart.",
        "It does not automatically repair files, change settings, run stress tests or guarantee hardware health.",
        "For drive problems, use the drive manufacturer's diagnostic tool as well.",
    ]
    return result

def _theme(export=False):
    if export:
        return {
            "bg": "#F4F6FB", "fg": "#16202E", "panel": "#FFFFFF", "panel2": "#EEF2F8",
            "muted": "#5D6B80", "border": "#D9E0EC", "heading": "#1B1030", "accent": "#2563EB",
        }, STATUS_LIGHT
    return {
        "bg": "#0B1220", "fg": "#E8EEF7", "panel": "#121D2E", "panel2": "#172438",
        "muted": "#9AAAC0", "border": "#26364D", "heading": "#FFFFFF", "accent": "#68A4FF",
    }, STATUS_DARK


def _esc(value):
    return html.escape("" if value is None else str(value))


def _badge(status, status_map):
    fg, bg = status_map.get(status, status_map["info"])
    label = STATUS_LABEL.get(status, "INFO")
    return f'<span style="background-color:{bg}; color:{fg}; font-weight:bold; font-size:8pt;">&nbsp;{label}&nbsp;</span>'


def _section_title(text, t):
    return f'<div style="font-size:12pt; font-weight:bold; color:{t["heading"]}; margin:16px 0 6px 0;">{_esc(text)}</div>'


def _kv_table(rows, t):
    out = [f'<table width="100%" cellspacing="0" cellpadding="6" style="background-color:{t["panel"]}; border:1px solid {t["border"]};">']
    for label, value in rows:
        out.append(
            f'<tr><td width="30%" valign="top" style="color:{t["muted"]}; font-size:9pt;">{_esc(label)}</td>'
            f'<td valign="top" style="color:{t["fg"]}; border-bottom:1px solid {t["border"]};">{_esc(value)}</td></tr>'
        )
    out.append("</table>")
    return "".join(out)


def format_report_html(data, export=False):
    t, status_map = _theme(export)
    s = data.get("system", {})
    m = data.get("metrics", {})
    checks = data.get("checks", [])
    counts = data.get("counts", {})
    telemetry = data.get("telemetry", {})
    gpu = telemetry.get("gpu", {})
    score = data.get("score", 0)
    if score >= 85:
        score_color = status_map["ok"][0]
    elif score >= 60:
        score_color = status_map["warning"][0]
    else:
        score_color = status_map["critical"][0]

    parts = []
    if export:
        parts.append('<!doctype html><html><head><meta charset="utf-8">'
                     '<meta name="viewport" content="width=device-width, initial-scale=1">'
                     '<title>HennyHealth Report</title></head>')
    parts.append(f'<body style="background-color:{t["bg"]}; color:{t["fg"]}; font-family:\'Segoe UI\',Arial,sans-serif; font-size:10pt; margin:0;">')
    parts.append(f'<div style="font-size:17pt; font-weight:bold; color:{t["heading"]};">HennyHealth <span style="color:{t["accent"]};">V{_esc(APP_VERSION)}</span> &mdash; {_esc(data.get("mode", "Scan"))}</div>')
    stamp = str(data.get("timestamp", "")).replace("T", " ")
    parts.append(f'<div style="color:{t["muted"]}; font-size:9pt; margin:2px 0 10px 0;">{_esc(stamp)} &middot; Computer: {_esc(s.get("computer", "Unknown"))} &middot; User: {_esc(s.get("user", ""))}</div>')

    parts.append(f'<table width="100%" cellspacing="0" cellpadding="10" style="background-color:{t["panel"]}; border:1px solid {t["border"]};"><tr>')
    parts.append(
        f'<td width="32%" valign="top"><div style="color:{t["muted"]}; font-size:8pt; font-weight:bold;">INDICATIVE HEALTH SCORE</div>'
        f'<div style="font-size:26pt; font-weight:bold; color:{score_color};">{_esc(score)}<span style="font-size:11pt; color:{t["muted"]};"> / 100</span></div></td>'
    )
    summary = (
        f'<span style="color:{status_map["critical"][0]}; font-weight:bold;">{counts.get("critical", 0)} critical</span> &middot; '
        f'<span style="color:{status_map["warning"][0]}; font-weight:bold;">{counts.get("warning", 0)} warnings</span> &middot; '
        f'<span style="color:{status_map["ok"][0]}; font-weight:bold;">{counts.get("ok", 0)} ok</span> &middot; '
        f'<span style="color:{status_map["info"][0]}; font-weight:bold;">{counts.get("info", 0)} info</span>'
    )
    parts.append(
        f'<td valign="top"><div style="color:{t["muted"]}; font-size:8pt; font-weight:bold;">SUMMARY</div>'
        f'<div style="margin:3px 0 5px 0;">{summary}</div>'
        f'<div style="color:{t["muted"]}; font-size:8.5pt;">Score is a simple triage indicator based on current readings. It is not a hardware certification.</div></td>'
    )
    parts.append('</tr></table>')

    parts.append(_section_title("Diagnostic checks", t))
    parts.append(f'<table width="100%" cellspacing="0" cellpadding="6" style="border-collapse:collapse;">')
    ordered = sorted(checks, key=lambda c: (-STATUS_RANK.get(c.get("status"), 2), c.get("name", "")))
    for c in ordered:
        parts.append(
            f'<tr><td width="84" valign="top">{_badge(c.get("status"), status_map)}</td>'
            f'<td valign="top" style="border-bottom:1px solid {t["border"]};">'
            f'<span style="font-weight:bold; color:{t["heading"]};">{_esc(c.get("name"))}</span> '
            f'<span style="color:{t["fg"]};">&mdash; {_esc(c.get("value"))}</span><br/>'
            f'<span style="color:{t["muted"]}; font-size:9pt;">{_esc(c.get("detail"))}</span></td></tr>'
        )
    parts.append('</table>')

    parts.append(_section_title("System summary", t))
    ram_line = fmt_bytes(s.get("ram_total"))
    if s.get("ram_type"):
        ram_line += f" {s['ram_type']}"
    if s.get("ram_speed_mhz"):
        ram_line += f" at {s['ram_speed_mhz']} MHz"
    cpu_line = str(s.get("processor", "Unknown"))
    if s.get("cpu_max_clock_mhz"):
        cpu_line += f" (up to {s['cpu_max_clock_mhz']} MHz)"
    rows = [
        ("Computer", s.get("computer", "Unknown")),
        ("Operating system", s.get("os", "Unknown")),
        ("Processor", cpu_line),
        ("CPU cores", f"{s.get('physical_cpus', 0)} physical / {s.get('logical_cpus', 0)} logical"),
        ("Installed RAM", ram_line),
        ("Motherboard", s.get("motherboard", "Unavailable")),
        ("BIOS / firmware", s.get("bios", "Unavailable")),
        ("Graphics adapter", s.get("gpu", "Not detected")),
        ("Last boot", s.get("boot_time", "Unknown")),
    ]
    if m.get("uptime_seconds") is not None:
        rows.append(("Uptime", fmt_uptime(m.get("uptime_seconds"))))
    parts.append(_kv_table(rows, t))

    adapters = gpu.get("adapters", [])
    if adapters or gpu.get("detail"):
        parts.append(_section_title("GPU telemetry", t))
        rows = [("Telemetry source", gpu.get("source", "unavailable")), ("Status", gpu.get("detail", ""))]
        for a in adapters:
            bits = []
            if a.get("utilization_percent") is not None:
                bits.append(f"utilization {a['utilization_percent']:.0f}%")
            if a.get("temperature_c") is not None:
                bits.append(f"temperature {a['temperature_c']:.0f} °C")
            if a.get("memory_total_mb"):
                bits.append(f"VRAM {fmt_mb(a.get('memory_used_mb'))} / {fmt_mb(a.get('memory_total_mb'))}")
            elif a.get("memory_used_mb") is not None:
                bits.append(f"VRAM in use {fmt_mb(a.get('memory_used_mb'))}")
            rows.append((str(a.get("name", "Graphics adapter")), ", ".join(bits) or "No readings reported"))
        parts.append(_kv_table(rows, t))

    inv = data.get("inventory") or {}
    if inv:
        volumes = _as_list(inv.get("volumes"))
        if volumes:
            parts.append(_section_title("Volumes", t))
            vrows = []
            for v in volumes:
                size = v.get("size") or 0
                free = v.get("free") or 0
                pct = ((size - free) / size * 100) if size else 0
                label = f" {v.get('label')}" if v.get("label") else ""
                vrows.append((f"{v.get('device', '?')}{label} ({v.get('filesystem', '?')})",
                              f"{fmt_bytes(free)} free of {fmt_bytes(size)} ({pct:.0f}% used)"))
            parts.append(_kv_table(vrows, t))
        disk_health = _as_list(inv.get("disk_health"))
        if disk_health:
            parts.append(_section_title("Physical disks", t))
            drows = []
            for d in disk_health:
                extra = ", ".join(x for x in (str(d.get("MediaType") or ""), str(d.get("BusType") or "")) if x)
                drows.append((str(d.get("Name") or "Disk"), f"{d.get('Health', 'Unknown')} ({extra}) - {fmt_bytes(d.get('Size'))}"))
            parts.append(_kv_table(drows, t))
        modules = _as_list(s.get("ram_modules"))
        if modules:
            parts.append(_section_title("Memory modules", t))
            mrows = []
            for idx, mod in enumerate(modules, 1):
                title = mod.get("slot") or f"Module {idx}"
                bits = [fmt_bytes(mod.get("capacity"))]
                if mod.get("type"):
                    bits.append(str(mod.get("type")))
                if mod.get("speed_mhz"):
                    bits.append(f"{mod['speed_mhz']} MHz")
                if mod.get("manufacturer"):
                    bits.append(str(mod.get("manufacturer")))
                if mod.get("part"):
                    bits.append(str(mod.get("part")))
                mrows.append((title, " · ".join(bits)))
            parts.append(_kv_table(mrows, t))

    parts.append(_section_title("Limitations", t))
    parts.append(f'<div style="color:{t["muted"]}; font-size:9pt; line-height:1.5;">')
    for item in data.get("limitations", []):
        parts.append(f"&bull; {_esc(item)}<br/>")
    parts.append('</div>')
    parts.append('</body></html>')
    return "".join(parts)


def format_hardware_html(info, telemetry=None):
    t = _theme(False)[0]
    gpus = info.get("gpus", [])
    rows = [
        ("Computer", f"{info.get('manufacturer') or ''} {info.get('model') or ''}".strip() or info.get("computer", "Unknown")),
        ("Operating system", info.get("os", "Unknown")),
        ("Architecture", info.get("architecture", "Unknown")),
        ("Motherboard", info.get("motherboard", "Unavailable")),
        ("BIOS / firmware", info.get("bios", "Unavailable")),
        ("Install date", info.get("install_date") or "Unavailable"),
        ("Last boot", info.get("boot_time", "Unknown")),
    ]
    parts = [f'<html><body style="background-color:{t["bg"]}; color:{t["fg"]}; font-family:\'Segoe UI\',Arial,sans-serif; font-size:10pt; margin:0;">']
    parts.append(f'<div style="font-size:13pt; font-weight:bold; color:{t["heading"]};">System</div>')
    parts.append(_kv_table(rows, t))

    parts.append(_section_title("Processor", t))
    cpu_rows = [("Model", info.get("processor", "Unknown")), ("Manufacturer", info.get("cpu_manufacturer") or "Unavailable"),
                ("Cores / threads", f"{info.get('physical_cpus', 0)} physical / {info.get('logical_cpus', 0)} logical")]
    if info.get("cpu_max_clock_mhz"):
        cpu_rows.append(("Max clock", f"{info['cpu_max_clock_mhz']} MHz"))
    if info.get("cpu_cache"):
        cpu_rows.append(("Cache", info["cpu_cache"]))
    parts.append(_kv_table(cpu_rows, t))

    parts.append(_section_title("Memory", t))
    ram = fmt_bytes(info.get("ram_total"))
    if info.get("ram_type"):
        ram += f" {info['ram_type']}"
    if info.get("ram_speed_mhz"):
        ram += f" at {info['ram_speed_mhz']} MHz"
    parts.append(_kv_table([("Installed RAM", ram), ("Modules detected", str(len(info.get("ram_modules", []))))], t))
    if info.get("ram_modules"):
        mrows = []
        for idx, mod in enumerate(info["ram_modules"], 1):
            bits = [fmt_bytes(mod.get("capacity"))]
            if mod.get("type"):
                bits.append(str(mod["type"]))
            if mod.get("speed_mhz"):
                bits.append(f"{mod['speed_mhz']} MHz")
            if mod.get("manufacturer"):
                bits.append(str(mod["manufacturer"]))
            if mod.get("part"):
                bits.append(str(mod["part"]))
            mrows.append((mod.get("slot") or f"Module {idx}", " · ".join(bits)))
        parts.append(_kv_table(mrows, t))

    parts.append(_section_title("Graphics", t))
    if gpus:
        grows = []
        for g in gpus:
            bits = []
            if g.get("vram_bytes"):
                bits.append(f"reported VRAM {fmt_bytes(g['vram_bytes'])}")
            if g.get("driver_version"):
                bits.append(f"driver {g['driver_version']}")
            if g.get("driver_date"):
                bits.append(str(g["driver_date"]))
            if g.get("resolution"):
                res = str(g["resolution"])
                if g.get("refresh_hz"):
                    res += f" @ {g['refresh_hz']:.0f} Hz"
                bits.append(res)
            grows.append((g.get("name", "Graphics adapter"), " · ".join(bits) or "No driver details reported"))
        parts.append(_kv_table(grows, t))
        if telemetry:
            summary = summarize_gpu_telemetry(telemetry)
            bits = []
            if summary["utilization_percent"] is not None:
                bits.append(f"utilization {summary['utilization_percent']:.0f}%")
            if summary["temperature_c"] is not None:
                bits.append(f"temperature {summary['temperature_c']:.0f} °C")
            if summary["memory_used_mb"] is not None:
                if summary["memory_total_mb"]:
                    bits.append(f"VRAM {fmt_mb(summary['memory_used_mb'])} / {fmt_mb(summary['memory_total_mb'])}")
                else:
                    bits.append(f"VRAM in use {fmt_mb(summary['memory_used_mb'])}")
            parts.append(_kv_table([("Live telemetry", ", ".join(bits) or (telemetry.get("gpu", {}).get("detail") or "Unavailable"))], t))
    else:
        parts.append(_kv_table([("Graphics adapter", "Not detected")], t))

    parts.append(_section_title("Storage", t))
    srows = []
    for d in info.get("disks", []):
        bits = [fmt_bytes(d.get("size"))]
        if d.get("media_type"):
            bits.append(str(d["media_type"]))
        if d.get("interface"):
            bits.append(str(d["interface"]))
        if d.get("status"):
            bits.append(str(d["status"]))
        srows.append((d.get("model") or "Disk", " · ".join(bits)))
    for v in info.get("volumes", []):
        size = v.get("size") or 0
        free = v.get("free") or 0
        pct = ((size - free) / size * 100) if size else 0
        label = f" {v['label']}" if v.get("label") else ""
        srows.append((f"Volume {v.get('device', '?')}{label}", f"{fmt_bytes(free)} free of {fmt_bytes(size)} ({pct:.0f}% used)"))
    parts.append(_kv_table(srows or [("Storage", "Not reported")], t))

    bat = info.get("battery")
    if bat:
        rows = [("Battery", bat.get("name", "Battery"))]
        if bat.get("charge_percent") is not None:
            rows.append(("Charge", f"{bat['charge_percent']:.0f}%"))
        parts.append(_section_title("Battery", t))
        parts.append(_kv_table(rows, t))

    parts.append('</body></html>')
    return "".join(parts)

class ScanWorker(QThread):
    finished_scan = Signal(object)
    failed = Signal(str)

    def __init__(self, detailed=False):
        super().__init__()
        self.detailed = detailed

    def run(self):
        try:
            data = collect_detailed_scan() if self.detailed else collect_quick_scan()
            self.finished_scan.emit(data)
        except Exception as exc:
            self.failed.emit(str(exc))


class HardwareWorker(QThread):
    finished_info = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.finished_info.emit(collect_system_info())
        except Exception as exc:
            self.failed.emit(str(exc))


class TelemetryWorker(QThread):
    updated = Signal(object)

    def __init__(self, interval=5.0):
        super().__init__()
        self.interval = interval
        self._running = True
        self.gpu_names = None

    def stop(self):
        self._running = False

    def run(self):
        while self._running:
            try:
                data = collect_telemetry(self.gpu_names)
                if self._running:
                    self.updated.emit(data)
            except Exception:
                pass
            waited = 0.0
            while self._running and waited < self.interval:
                time.sleep(0.25)
                waited += 0.25


def _stop_thread(thread, grace_ms=2000):
    """Make sure a finished QThread is really stopped before Python drops it."""
    if thread is None:
        return
    try:
        if thread.isRunning() and not thread.wait(grace_ms):
            thread.terminate()
            thread.wait(1000)
    except Exception:
        pass


class Card(QFrame):
    def __init__(self, title, value="—", subtitle=""):
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        title_label = QLabel(title.upper())
        title_label.setObjectName("CardTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("CardValue")
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("Muted")
        self.subtitle_label.setWordWrap(True)
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.subtitle_label)

    def set_values(self, value, subtitle=""):
        self.value_label.setText(value)
        self.subtitle_label.setText(subtitle)


class HennyHealth(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HennyHealth | SloppyHenny")
        self.resize(1180, 780)
        self.setMinimumSize(940, 640)
        self.last_result = None
        self.worker = None
        self.hw_worker = None
        self.hardware_info = None
        self.hardware_html = None
        self.system_info = None
        self.latest_telemetry = None

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 18)
        side.setSpacing(8)

        brand = QLabel("HennyHealth")
        brand.setObjectName("Brand")
        sub = QLabel("PC DIAGNOSTICS")
        sub.setObjectName("Muted")
        side.addWidget(brand)
        side.addWidget(sub)
        side.addSpacing(24)

        self.nav_buttons = []
        nav_items = [
            ("Dashboard", 0), ("Quick Scan", 1), ("Detailed Scan", 2),
            ("Hardware", 3), ("Reports", 4), ("Live Monitor", 5)
        ]
        for label, index in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            side.addWidget(btn)
            self.nav_buttons.append(btn)
        side.addStretch()
        footer = QLabel(f"SLOPPYHENNY SOFTWARE\nVersion {APP_VERSION}")
        footer.setObjectName("Muted")
        side.addWidget(footer)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 24, 28, 24)
        content_layout.setSpacing(18)
        self.header = QLabel("Dashboard")
        self.header.setObjectName("PageTitle")
        content_layout.addWidget(self.header)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)

        self.dashboard = self.make_dashboard()
        self.quick_page = self.make_scan_page(False)
        self.detailed_page = self.make_scan_page(True)
        self.hardware_page = self.make_hardware_page()
        self.reports_page = self.make_reports_page()
        self.monitor_page = self.make_monitor_page()

        for page in [self.dashboard, self.quick_page, self.detailed_page, self.hardware_page, self.reports_page, self.monitor_page]:
            self.stack.addWidget(page)

        root.addWidget(sidebar)
        root.addWidget(content, 1)
        self.apply_style()
        self.show_page(0)

        psutil.cpu_percent(interval=None)
        self.net_previous = psutil.net_io_counters()
        self.net_previous_time = time.monotonic()
        self.refresh_live_overview()
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.update_live_monitor)
        self.monitor_timer.start(1500)
        self.update_live_monitor()

        self.telemetry_worker = TelemetryWorker(5.0)
        self.telemetry_worker.updated.connect(self.update_telemetry_cards)
        self.telemetry_worker.start()

    def apply_style(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {BG}; color: {TEXT}; font-family: Segoe UI; font-size: 10pt; }}
            #Sidebar {{ background: #0E1929; border-right: 1px solid #223148; }}
            #Brand {{ font-size: 21pt; font-weight: 700; color: white; }}
            #PageTitle {{ font-size: 23pt; font-weight: 700; color: white; }}
            #Muted {{ color: {MUTED}; font-size: 9pt; }}
            #Card {{ background: {PANEL}; border: 1px solid #26364D; border-radius: 12px; }}
            #CardTitle {{ color: {MUTED}; font-size: 8pt; font-weight: 700; }}
            #CardValue {{ color: white; font-size: 21pt; font-weight: 700; padding-top: 5px; }}
            #NavButton {{ text-align: left; padding: 12px 13px; border: 0; border-radius: 8px; color: #B8C6D9; background: transparent; }}
            #NavButton:hover {{ background: #1A2A40; color: white; }}
            QPushButton {{ background: {BLUE}; color: white; border: 0; border-radius: 8px; padding: 11px 16px; font-weight: 600; }}
            QPushButton:hover {{ background: #438BFA; }}
            QPushButton:disabled {{ background: #34445B; color: #8795A8; }}
            #SecondaryButton {{ background: #1B2A40; border: 1px solid #344A67; }}
            #SecondaryButton:hover {{ background: #243652; }}
            #SectionTitle {{ font-size: 14pt; font-weight: 700; color: white; }}
            QTextEdit {{ background: #101B2B; border: 1px solid #293B54; border-radius: 8px; padding: 10px; color: #D8E2F0; }}
            QProgressBar {{ background: #24344A; border: 0; border-radius: 6px; height: 12px; text-align: center; }}
            QProgressBar::chunk {{ background: {BLUE}; border-radius: 6px; }}
            QScrollArea {{ border: 0; }}
        """)

    def make_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel("System overview and diagnostic tools")
        intro.setObjectName("Muted")
        layout.addWidget(intro)

        grid = QGridLayout()
        self.cpu_card = Card("CPU load", "—", "Current utilization")
        self.ram_card = Card("Memory", "—", "Current RAM use")
        self.disk_card = Card("System drive", "—", "Used space")
        self.gpu_card = Card("Graphics adapter", "—", "Run a scan to detect the GPU")
        for idx, card in enumerate([self.cpu_card, self.ram_card, self.disk_card, self.gpu_card]):
            grid.addWidget(card, idx // 2, idx % 2)
        layout.addLayout(grid)

        score_frame = QFrame()
        score_frame.setObjectName("Card")
        score_layout = QVBoxLayout(score_frame)
        score_layout.setContentsMargins(16, 14, 16, 14)
        score_title = QLabel("LATEST DIAGNOSTIC RESULT")
        score_title.setObjectName("CardTitle")
        self.score_label = QLabel("Not scanned yet")
        self.score_label.setStyleSheet("font-size: 25pt; font-weight: 700; color: white;")
        self.score_counts = QLabel("")
        self.score_counts.setStyleSheet(f"color: {MUTED}; font-size: 9.5pt;")
        self.score_note = QLabel("Run a scan to generate an indicative score and a list of findings.")
        self.score_note.setObjectName("Muted")
        self.score_note.setWordWrap(True)
        self.findings_label = QLabel("")
        self.findings_label.setWordWrap(True)
        self.findings_label.setTextFormat(Qt.RichText)
        self.findings_label.setStyleSheet("font-size: 9.5pt;")
        score_layout.addWidget(score_title)
        score_layout.addWidget(self.score_label)
        score_layout.addWidget(self.score_counts)
        score_layout.addWidget(self.score_note)
        score_layout.addWidget(self.findings_label)
        layout.addWidget(score_frame)

        actions = QHBoxLayout()
        q = QPushButton("Run Quick Scan")
        q.clicked.connect(lambda: self.start_scan(False))
        d = QPushButton("Run Detailed Scan")
        d.setObjectName("SecondaryButton")
        d.clicked.connect(lambda: self.start_scan(True))
        actions.addWidget(q)
        actions.addWidget(d)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        return page

    def make_scan_page(self, detailed):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel("Comprehensive read-only inspection with hardware, storage health and event checks"
                       if detailed else "Fast overview of current system indicators and a diagnostic summary")
        label.setObjectName("Muted")
        layout.addWidget(label)
        button = QPushButton("Start Detailed Scan" if detailed else "Start Quick Scan")
        button.clicked.connect(lambda: self.start_scan(detailed))
        layout.addWidget(button)
        progress = QProgressBar()
        progress.setRange(0, 0)
        progress.hide()
        layout.addWidget(progress)
        output = QTextEdit()
        output.setReadOnly(True)
        output.setPlaceholderText("Scan results will appear here.")
        layout.addWidget(output, 1)
        if detailed:
            self.detail_btn, self.detail_progress, self.detail_output = button, progress, output
        else:
            self.quick_btn, self.quick_progress, self.quick_output = button, progress, output
        return page

    def make_hardware_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Detected hardware inventory", objectName="SectionTitle"))
        self.hardware_output = QTextEdit()
        self.hardware_output.setReadOnly(True)
        self.hardware_output.setPlaceholderText("Open this page to load the hardware inventory.")
        layout.addWidget(self.hardware_output, 1)
        self.hardware_btn = QPushButton("Refresh Hardware Inventory")
        self.hardware_btn.clicked.connect(lambda: self.refresh_hardware(force=True))
        layout.addWidget(self.hardware_btn)
        return page

    def make_reports_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Scan reports", objectName="SectionTitle"))
        self.report_output = QTextEdit()
        self.report_output.setReadOnly(True)
        self.report_output.setPlaceholderText("Run a scan to create a report.")
        layout.addWidget(self.report_output, 1)
        row = QHBoxLayout()
        save_json = QPushButton("Export JSON")
        save_json.clicked.connect(lambda: self.export_report("json"))
        save_html = QPushButton("Export HTML Report")
        save_html.setObjectName("SecondaryButton")
        save_html.clicked.connect(lambda: self.export_report("html"))
        row.addWidget(save_json)
        row.addWidget(save_html)
        row.addStretch()
        layout.addLayout(row)
        return page

    def make_monitor_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel("Live readings refresh automatically while HennyHealth is open. GPU and temperature telemetry refresh every 5 seconds.")
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        grid = QGridLayout()
        self.live_cpu_card = Card("CPU utilization", "—", "Live sample")
        self.live_ram_card = Card("Memory utilization", "—", "Used / installed")
        self.live_disk_card = Card("System drive", "—", "Used space")
        self.live_gpu_card = Card("GPU telemetry", "—", "Checking driver telemetry...")
        self.live_network_card = Card("Network throughput", "—", "Download / upload")
        self.live_uptime_card = Card("System uptime", "—", "Since last boot")
        self.live_temp_card = Card("Temperature", "—", "Checking sensors...")
        cards = [
            self.live_cpu_card, self.live_ram_card, self.live_disk_card, self.live_gpu_card,
            self.live_network_card, self.live_uptime_card, self.live_temp_card
        ]
        for index, card in enumerate(cards):
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)

        note = QLabel(
            "Live monitoring is observational. GPU data comes from nvidia-smi when available, "
            "or from Windows GPU performance counters. Sensor availability varies by computer."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        return page
    def update_live_monitor(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            vm = psutil.virtual_memory()
            disk = psutil.disk_usage(system_drive_root())
            self.live_cpu_card.set_values(f"{cpu:.0f}%", "Current CPU utilization")
            self.live_ram_card.set_values(f"{vm.percent:.0f}%", f"{fmt_bytes(vm.used)} / {fmt_bytes(vm.total)}")
            self.live_disk_card.set_values(f"{disk.percent:.0f}%", f"{fmt_bytes(disk.free)} free")
            self.cpu_card.set_values(f"{cpu:.0f}%", "Current CPU utilization")
            self.ram_card.set_values(f"{vm.percent:.0f}%", f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)}")
            self.disk_card.set_values(f"{disk.percent:.0f}%", f"{fmt_bytes(disk.free)} free")

            current_net = psutil.net_io_counters()
            if current_net is not None and self.net_previous is not None:
                now = time.monotonic()
                elapsed = max(now - self.net_previous_time, 0.001)
                down = max(0, current_net.bytes_recv - self.net_previous.bytes_recv) / elapsed
                up = max(0, current_net.bytes_sent - self.net_previous.bytes_sent) / elapsed
                self.live_network_card.set_values(f"↓ {fmt_bytes(down)}/s", f"↑ {fmt_bytes(up)}/s")
                self.net_previous = current_net
                self.net_previous_time = now

            uptime_seconds = max(0, int(time.time() - psutil.boot_time()))
            self.live_uptime_card.set_values(fmt_uptime(uptime_seconds), "Since last boot")
        except Exception:
            # A temporary unavailable sensor should not crash the interface.
            pass

    def update_telemetry_cards(self, telemetry):
        if not telemetry:
            return
        self.latest_telemetry = telemetry
        gpu = telemetry.get("gpu", {})
        adapters = gpu.get("adapters", [])
        gpu_name = _gpu_display_name(self.system_info) if self.system_info else ""
        if not gpu_name or gpu_name == "Not detected":
            gpu_name = adapters[0].get("name", "") if adapters else "Graphics adapter"
        if adapters:
            a = adapters[0]
            util = a.get("utilization_percent")
            temp = a.get("temperature_c")
            bits = []
            if a.get("memory_total_mb"):
                bits.append(f"{fmt_mb(a.get('memory_used_mb'))} / {fmt_mb(a.get('memory_total_mb'))} VRAM")
            elif a.get("memory_used_mb") is not None:
                bits.append(f"{fmt_mb(a.get('memory_used_mb'))} VRAM in use")
            if temp is not None:
                bits.append(f"{temp:.0f} °C")
            if len(adapters) > 1:
                bits.append(f"{len(adapters)} GPUs")
            self.live_gpu_card.set_values(f"{util:.0f}%" if util is not None else "Active", " · ".join(bits) or gpu_name)
            if util is not None:
                dash_bits = [gpu_name]
                if temp is not None:
                    dash_bits.append(f"{temp:.0f} °C")
                self.gpu_card.set_values(f"{util:.0f}%", " · ".join(dash_bits))
            else:
                self.gpu_card.set_values("Detected", gpu_name + (f" · {temp:.0f} °C" if temp is not None else ""))
        else:
            self.live_gpu_card.set_values("Unavailable", gpu.get("detail") or "GPU telemetry not available")
            if self.system_info and self.system_info.get("gpus"):
                self.gpu_card.set_values("Detected", _gpu_display_name(self.system_info))
        temps = telemetry.get("temperatures", [])
        if temps:
            hottest = max(temps, key=lambda t: t.get("celsius", -999))
            self.live_temp_card.set_values(f"{hottest['celsius']:.1f} °C", f"{hottest['label']} · {hottest['source']}")
        else:
            self.live_temp_card.set_values("Unavailable", "No temperature sensor exposed by this system")

    def show_page(self, index):
        names = ["Dashboard", "Quick Scan", "Detailed Scan", "Hardware", "Reports", "Live Monitor"]
        self.stack.setCurrentIndex(index)
        self.header.setText(names[index])
        if index == 0:
            self.refresh_live_overview()
        elif index == 3:
            self.refresh_hardware(force=False)
        elif index == 5:
            self.update_live_monitor()

    def refresh_live_overview(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            vm = psutil.virtual_memory()
            disk = psutil.disk_usage(system_drive_root())
            self.cpu_card.set_values(f"{cpu:.0f}%", "Current CPU utilization")
            self.ram_card.set_values(f"{vm.percent:.0f}%", f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)}")
            self.disk_card.set_values(f"{disk.percent:.0f}%", f"{fmt_bytes(disk.free)} free")
        except Exception:
            pass

    def refresh_hardware(self, force=False):
        if self.hw_worker and self.hw_worker.isRunning():
            return
        if self.hardware_info and not force:
            self.hardware_html = format_hardware_html(self.hardware_info, self.latest_telemetry)
            self.hardware_output.setHtml(self.hardware_html)
            return
        if self.hardware_html:
            self.hardware_output.setHtml(self.hardware_html)
        else:
            self.hardware_output.setPlainText("Reading hardware inventory... This only reads system information.")
        self.hardware_btn.setEnabled(False)
        self.hw_worker = HardwareWorker()
        self.hw_worker.finished_info.connect(self.on_hardware_ready)
        self.hw_worker.failed.connect(self.on_hardware_failed)
        self.hw_worker.start()

    def on_hardware_ready(self, info):
        _stop_thread(self.hw_worker)
        self.hw_worker = None
        self.hardware_info = info
        self.system_info = info
        self.hardware_html = format_hardware_html(info, self.latest_telemetry)
        self.hardware_output.setHtml(self.hardware_html)
        self.hardware_btn.setEnabled(True)
        if self.latest_telemetry is None and info.get("gpus"):
            self.gpu_card.set_values("Detected", _gpu_display_name(info))

    def on_hardware_failed(self, message):
        _stop_thread(self.hw_worker)
        self.hw_worker = None
        self.hardware_output.setPlainText(f"Could not read the hardware inventory.\n\n{message}")
        self.hardware_btn.setEnabled(True)

    def start_scan(self, detailed):
        if self.worker and self.worker.isRunning():
            return
        self.show_page(2 if detailed else 1)
        progress = self.detail_progress if detailed else self.quick_progress
        output = self.detail_output if detailed else self.quick_output
        progress.show()
        output.setHtml(
            f'<html><body style="background-color:{BG}; color:{MUTED}; font-family:Segoe UI,Arial;">'
            '<p>Scanning... This only reads system information and does not change anything.</p></body></html>'
        )
        self.quick_btn.setEnabled(False)
        self.detail_btn.setEnabled(False)
        self.worker = ScanWorker(detailed)
        self.worker.finished_scan.connect(self.on_scan_finished)
        self.worker.failed.connect(self.on_scan_failed)
        self.worker.start()

    def on_scan_finished(self, data):
        _stop_thread(self.worker)
        self.last_result = data
        self.worker = None
        self.quick_progress.hide()
        self.detail_progress.hide()
        self.quick_btn.setEnabled(True)
        self.detail_btn.setEnabled(True)
        report = format_report_html(data)
        self.quick_output.setHtml(report)
        self.detail_output.setHtml(report)
        self.report_output.setHtml(report)
        self.update_score_panel(data)
        self.system_info = data.get("system", {})
        names = [g.get("name") for g in self.system_info.get("gpus", []) if g.get("name")]
        if names:
            self.telemetry_worker.gpu_names = names
        if isinstance(data.get("telemetry"), dict):
            self.update_telemetry_cards(data["telemetry"])
        self.refresh_live_overview()
        if self.hardware_info:
            self.hardware_html = format_hardware_html(self.hardware_info, self.latest_telemetry)

    def on_scan_failed(self, message):
        _stop_thread(self.worker)
        self.worker = None
        self.quick_progress.hide()
        self.detail_progress.hide()
        self.quick_btn.setEnabled(True)
        self.detail_btn.setEnabled(True)
        QMessageBox.critical(self, "Scan failed", message)

    def update_score_panel(self, data):
        score = data.get("score", 0)
        counts = data.get("counts", {})
        color = GREEN if score >= 85 else (AMBER if score >= 60 else RED)
        self.score_label.setText(f"{score} / 100")
        self.score_label.setStyleSheet(f"font-size: 25pt; font-weight: 700; color: {color};")
        self.score_counts.setText(
            f"{counts.get('critical', 0)} critical  ·  {counts.get('warning', 0)} warnings  ·  "
            f"{counts.get('ok', 0)} ok  ·  {counts.get('info', 0)} info  ·  {data.get('mode', '')}"
        )
        self.score_note.setText("Indicative score based on current readings and checks. It is not a hardware certification.")
        issues = [c for c in data.get("checks", []) if c.get("status") in ("critical", "warning")]
        if issues:
            issues.sort(key=lambda c: -STATUS_RANK.get(c.get("status"), 0))
            bits = []
            for c in issues[:5]:
                col = RED if c.get("status") == "critical" else AMBER
                bits.append(
                    f'<span style="color:{col}; font-weight:bold;">{_esc(c.get("name"))}: {_esc(c.get("value"))}</span><br/>'
                    f'<span style="color:{MUTED};">{_esc(c.get("detail"))}</span><br/>'
                )
            if len(issues) > 5:
                bits.append(f'<span style="color:{MUTED};">+ {len(issues) - 5} more. Open the Reports page for all checks.</span>')
            self.findings_label.setText("<br/>".join(bits))
        else:
            self.findings_label.setText(f'<span style="color:{GREEN}; font-weight:bold;">No warnings or critical findings in this scan.</span>')

    def export_report(self, kind):
        if not self.last_result:
            QMessageBox.information(self, "No report", "Run a scan before exporting a report.")
            return
        suffix = "json" if kind == "json" else "html"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export report", f"HennyHealth_{APP_VERSION}_Report.{suffix}", f"{suffix.upper()} Files (*.{suffix})"
        )
        if not path:
            return
        try:
            if kind == "json":
                Path(path).write_text(json.dumps(self.last_result, indent=2, default=str), encoding="utf-8")
            else:
                Path(path).write_text(format_report_html(self.last_result, export=True), encoding="utf-8")
            QMessageBox.information(self, "Export complete", f"Report saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def closeEvent(self, event):
        try:
            self.monitor_timer.stop()
        except Exception:
            pass
        try:
            self.telemetry_worker.stop()
            _stop_thread(self.telemetry_worker, grace_ms=4000)
        except Exception:
            pass
        for name in ("worker", "hw_worker"):
            thread = getattr(self, name, None)
            if thread is not None:
                _stop_thread(thread)
                setattr(self, name, None)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_NAME} {APP_VERSION}")
    app.setFont(QFont("Segoe UI", 10))
    window = HennyHealth()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

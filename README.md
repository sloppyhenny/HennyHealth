# HennyHealth V1.3

HennyHealth is a Windows-oriented, read-only PC diagnostics desktop app by SloppyHenny.

Version 1.3.0 focuses on bug fixes, better hardware detection, GPU telemetry, and more accurate diagnostics.

## What is new in V1.3

- **Better hardware detection:** friendly CPU name, cores and clock speed, RAM modules with size, type (DDR4/DDR5), speed, slot and part number, motherboard, BIOS version and date, physical disks, volumes and battery.
- **GPU telemetry:** GPU utilization, temperature, VRAM and driver details. It uses `nvidia-smi` for NVIDIA cards and Windows GPU performance counters as a fallback. The Live Monitor page refreshes GPU and temperature readings every 5 seconds.
- **More accurate diagnostics:** every check has a status (**OK**, **INFO**, **WARNING** or **CRITICAL**) and a short explanation. The score now comes from those checks. Detailed Scan adds storage health, antivirus status, recent crash events, battery health, other drive usage, uptime and pending restart checks.
- **Bug fixes:** the Hardware page no longer freezes the window while it reads system data. Scan buttons disable while a scan runs. The ACPI temperature zone is labelled correctly and is not treated as a CPU temperature. Network readings are safe when no counter is present.
- **Better reports:** in-app results and exported HTML reports show status badges, a summary, GPU telemetry, memory modules and volume usage. JSON export is still available.
- **No new dependencies:** it still needs only PySide6 and psutil.

## Checks

Quick Scan:
- CPU load
- Memory use
- System drive use
- Temperature (GPU driver or system sensor when available)
- Graphics adapter (name, temperature, utilization)

Detailed Scan adds:
- Usage for other fixed drives
- System uptime
- Storage health (Windows `Get-PhysicalDisk`)
- Antivirus protection (Microsoft Defender or third-party)
- System event log summary (critical/error events and crash events in the last 7 days)
- Battery charge and health (laptops)
- Pending Windows restart

## Status labels

| Label | Meaning |
| --- | --- |
| OK | The reading is within the expected range. |
| INFO | Information only. Nothing needs fixing. |
| WARNING | Worth a look. The check includes what to do. |
| CRITICAL | Needs attention soon. The check includes what to do. |

The score starts at 100. Each WARNING subtracts 10 and each CRITICAL subtracts 25. It is a simple triage indicator, not a hardware certification.

## Important limitations

- Some sensors and Windows details are not available on every computer.
- Many Windows PCs do not expose CPU temperature to normal apps. Missing sensors are not treated as healthy or faulty.
- AMD and Intel GPU temperature is often not available to normal apps. NVIDIA telemetry needs `nvidia-smi`.
- Scans are read-only. HennyHealth does not run stress tests, RAM tests, drive self-tests, repairs, or driver updates.

## Install (end users)

Option A: installer
1. Download `HennyHealth_Setup_1.3.0.exe`.
2. Run it and follow the steps.
3. Open HennyHealth from the Start Menu or desktop shortcut.
4. To remove it, use Settings > Apps > Installed apps > HennyHealth > Uninstall.

Option B: portable
1. Download `HennyHealth.exe`.
2. Put it in any folder and run it. No install is needed.

Windows SmartScreen may warn you because the app is not code-signed yet. Choose **More info > Run anyway** only if you downloaded it from the official HennyLabs link.

## Run from source (Windows)

1. Install Python 3.11 or newer from python.org. During setup, enable "Add Python to PATH".
2. Open Command Prompt in this folder.
3. Run `python -m pip install -r requirements.txt`.
4. Run `python main.py`.

## Build the portable EXE

Run `build_windows.bat` on a Windows computer. The executable is created at `dist\HennyHealth.exe`.

## Build the installer

1. Build the portable EXE first.
2. Install Inno Setup 6 (version 6.3 or newer) from https://jrsoftware.org/isinfo.php.
3. Open `installer.iss` in Inno Setup and compile it, or run `iscc installer.iss`.
4. The installer is created in `installer_output\HennyHealth_Setup_1.3.0.exe`.

The GitHub Actions workflow `.github/workflows/build-windows.yml` builds both files on every push to `main`.

## Notes

- Building Windows executables and installers must be done on Windows.
- The source is included; release ZIPs do not contain precompiled Windows binaries unless stated.
- Scans are read-only. No scan changes system settings.

## Support

Report bugs or request features at https://github.com/sloppyhenny/HennyHealth/issues. Include the exported JSON or HTML report and your Windows version.

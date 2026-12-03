# HennyHealth V1.1

HennyHealth is a Windows-oriented, read-only PC diagnostics desktop application by SloppyHenny.

## Included in V1
- Professional dark-blue desktop GUI
- Quick Scan and Detailed Scan
- CPU, RAM, system-drive usage readings
- Basic hardware and OS inventory
- GPU name lookup on Windows
- Optional temperature readings when exposed by the platform
- Detailed Windows inventory and recent System critical/error event sample
- Indicative health score with visible limitations
- JSON and HTML report export
- Live Monitor page with CPU, RAM, system drive, network throughput, uptime, and available temperature readings
- Additional read-only Windows inventory for physical disks, Defender status, and logical volumes
- Portable executable and installer build instructions

## Important limitations
The score is a simple triage indicator based on current resource usage and available sensor readings. It is not a medical-style diagnosis or a guarantee that hardware is healthy. This version does not perform hardware stress tests, RAM tests, drive self-tests, automatic repairs, or driver updates. Some sensors and Windows details may not be available on every computer.

## Run from source (Windows)
1. Install Python 3.11 or newer from python.org. During setup, enable "Add Python to PATH".
2. Extract this folder.
3. Open Command Prompt in this folder.
4. Run:
   `python -m pip install -r requirements.txt`
5. Run:
   `python main.py`

## Build the portable EXE
Run `build_windows.bat` on a Windows computer. The executable will be created at:
`dist\HennyHealth.exe`

## Build the installer
1. First build the portable EXE.
2. Install Inno Setup from https://jrsoftware.org/isinfo.php
3. Open `installer.iss` in Inno Setup and compile it.
4. The installer will be created in the `installer_output` folder.

## Notes
- Building Windows executables and installers must be done on Windows.
- The project source is included; this ZIP does not contain precompiled Windows binaries.
- Scans are designed to be read-only. No scan automatically changes system settings.

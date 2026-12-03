import sys
import os
import platform
import subprocess
import json
import shutil
import socket
import time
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
BLUE = "#2878F0"
BG = "#0B1220"
PANEL = "#121D2E"
PANEL_ALT = "#172438"
TEXT = "#E8EEF7"
MUTED = "#9AAAC0"
GREEN = "#35C58A"
AMBER = "#F2B84B"
RED = "#F06A72"


def run_powershell(command, timeout=18):
    if platform.system() != "Windows":
        return ""
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command],
            capture_output=True, text=True, timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        return (result.stdout or "").strip()
    except Exception:
        return ""


def safe_temp_readings():
    try:
        sensors = getattr(psutil, "sensors_temperatures", None)
        if sensors:
            data = sensors()
            values = []
            for entries in data.values():
                for entry in entries:
                    if entry.current is not None:
                        values.append(float(entry.current))
            if values:
                return round(max(values), 1)
    except Exception:
        pass
    return None


def collect_system_info():
    info = {
        "computer": platform.node() or "Unknown",
        "os": platform.platform(),
        "windows_version": platform.version(),
        "architecture": platform.machine(),
        "processor": platform.processor() or "Not reported by Windows",
        "logical_cpus": psutil.cpu_count(logical=True) or 0,
        "physical_cpus": psutil.cpu_count(logical=False) or 0,
        "ram_total": psutil.virtual_memory().total,
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
    }
    if platform.system() == "Windows":
        gpu = run_powershell(
            "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name | ConvertTo-Json -Compress"
        )
        try:
            parsed = json.loads(gpu) if gpu else []
            if isinstance(parsed, str):
                parsed = [parsed]
            info["gpu"] = ", ".join(str(x) for x in parsed if x) or "Not detected"
        except Exception:
            info["gpu"] = "Not detected"
    else:
        info["gpu"] = "Platform-specific detection unavailable"
    return info


def collect_quick_scan():
    info = collect_system_info()
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=1)
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    temps = safe_temp_readings()

    checks = []
    # Scores are deliberately conservative and based on observable indicators, not a claim of hardware certification.
    ram_pct = vm.percent
    checks.append(("Memory usage", ram_pct, "High memory use" if ram_pct >= 90 else "Elevated memory use" if ram_pct >= 80 else "Within expected range"))
    checks.append(("CPU load", cpu, "High current load" if cpu >= 90 else "Elevated current load" if cpu >= 75 else "Within expected range"))
    checks.append(("System drive usage", disk.percent, "Low free space" if disk.percent >= 95 else "Limited free space" if disk.percent >= 85 else "Within expected range"))
    if temps is not None:
        checks.append(("Reported temperature", temps, "High reported temperature" if temps >= 90 else "Elevated reported temperature" if temps >= 80 else "Within expected range"))

    deductions = 0
    warnings = []
    for name, value, status in checks:
        if status.startswith("High") or status.startswith("Low"):
            deductions += 20
            warnings.append(f"{name}: {status} ({value}%)" if "usage" in name or "load" in name or "drive" in name else f"{name}: {status} ({value} °C)")
        elif status.startswith("Elevated") or status.startswith("Limited"):
            deductions += 10
            warnings.append(f"{name}: {status} ({value}%)" if "usage" in name or "load" in name or "drive" in name else f"{name}: {status} ({value} °C)")
    score = max(0, 100 - deductions)

    return {
        "mode": "Quick Scan",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "system": info,
        "metrics": {
            "cpu_percent": cpu,
            "ram_percent": ram_pct,
            "ram_used": vm.used,
            "ram_total": vm.total,
            "disk_percent": disk.percent,
            "disk_used": disk.used,
            "disk_total": disk.total,
            "max_reported_temperature_c": temps,
        },
        "checks": checks,
        "warnings": warnings,
        "score": score,
        "limitations": [
            "A health score is a triage indicator based on current readings, not a hardware pass/fail certification.",
            "Temperature readings depend on sensor support exposed by the operating system; unavailable sensors are not treated as healthy.",
            "This scan does not run a memory stress test, SMART self-test, or hardware stress test."
        ]
    }


def collect_detailed_scan():
    result = collect_quick_scan()
    result["mode"] = "Detailed Scan"
    info = result["system"]
    findings = []

    if platform.system() == "Windows":
        commands = {
            "Windows edition": "(Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Caption)",
            "Last Windows boot": "(Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty LastBootUpTime)",
            "Physical memory modules": "Get-CimInstance Win32_PhysicalMemory | Select-Object BankLabel,Capacity,Speed,Manufacturer | ConvertTo-Json -Compress",
            "Physical disk inventory": "Get-CimInstance Win32_DiskDrive | Select-Object Model,MediaType,Size,Status | ConvertTo-Json -Compress",
            "Battery": "Get-CimInstance Win32_Battery | Select-Object Name,EstimatedChargeRemaining,BatteryStatus | ConvertTo-Json -Compress",
            "Physical disk health status": "Get-PhysicalDisk | Select-Object FriendlyName,MediaType,HealthStatus,OperationalStatus,Size | ConvertTo-Json -Compress",
            "Microsoft Defender status": "Get-MpComputerStatus | Select-Object AMServiceEnabled,AntivirusEnabled,RealTimeProtectionEnabled,AntivirusSignatureLastUpdated | ConvertTo-Json -Compress",
            "Logical volume inventory": "Get-Volume | Select-Object DriveLetter,FileSystemLabel,FileSystem,HealthStatus,Size,SizeRemaining | ConvertTo-Json -Compress",
        }
        for label, command in commands.items():
            output = run_powershell(command, timeout=25)
            findings.append({"name": label, "result": output or "Not available on this system"})
        # Recent critical/error system events, limited to a small read-only sample.
        event_output = run_powershell(
            "Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; StartTime=(Get-Date).AddDays(-7)} "
            "-MaxEvents 15 -ErrorAction SilentlyContinue | Select-Object TimeCreated,ProviderName,Id,LevelDisplayName,Message | ConvertTo-Json -Depth 3 -Compress",
            timeout=30
        )
        findings.append({"name": "Recent System critical/error events (last 7 days)", "result": event_output or "No matching events returned, or access unavailable"})
        # Windows system file check status is intentionally not run: SFC may take a long time and is not a passive query.
    else:
        findings.append({"name": "Windows-specific diagnostics", "result": "Unavailable on this operating system."})

    result["details"] = findings
    result["limitations"] = result["limitations"] + [
        "Detailed Scan gathers additional read-only Windows inventory and recent event-log information.",
        "It does not automatically repair files, change settings, run stress tests, or guarantee hardware health.",
        "For authoritative drive diagnostics, use the drive manufacturer's diagnostic utility."
    ]
    return result


class ScanWorker(QThread):
    finished_scan = Signal(dict)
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
        self.resize(1180, 760)
        self.setMinimumSize(900, 620)
        self.last_result = None
        self.worker = None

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
        footer = QLabel("SLOPPYHENNY SOFTWARE\nVersion 1.1.0")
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
        self.refresh_live_overview()
        self.net_previous = psutil.net_io_counters()
        self.net_previous_time = time.monotonic()
        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.update_live_monitor)
        self.monitor_timer.start(1500)
        self.update_live_monitor()

    def apply_style(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background: {BG}; color: {TEXT}; font-family: Segoe UI; font-size: 10pt; }}
            #Sidebar {{ background: #0E1929; border-right: 1px solid #223148; }}
            #Brand {{ font-size: 21pt; font-weight: 700; color: white; }}
            #PageTitle {{ font-size: 23pt; font-weight: 700; color: white; }}
            #Muted {{ color: {MUTED}; font-size: 9pt; }}
            #Card {{ background: {PANEL}; border: 1px solid #26364D; border-radius: 12px; }}
            #CardTitle {{ color: {MUTED}; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }}
            #CardValue {{ color: white; font-size: 21pt; font-weight: 700; padding-top: 5px; }}
            #NavButton {{ text-align: left; padding: 12px 13px; border: 0; border-radius: 8px; color: #B8C6D9; background: transparent; }}
            #NavButton:hover {{ background: #1A2A40; color: white; }}
            QPushButton {{ background: {BLUE}; color: white; border: 0; border-radius: 8px; padding: 11px 16px; font-weight: 600; }}
            QPushButton:hover {{ background: #438BFA; }}
            QPushButton:disabled {{ background: #34445B; color: #8795A8; }}
            #SecondaryButton {{ background: #1B2A40; border: 1px solid #344A67; }}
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
        self.os_card = Card("Operating system", "—", "Detected platform")
        for idx, card in enumerate([self.cpu_card, self.ram_card, self.disk_card, self.os_card]):
            grid.addWidget(card, idx // 2, idx % 2)
        layout.addLayout(grid)

        score_frame = QFrame()
        score_frame.setObjectName("Card")
        score_layout = QVBoxLayout(score_frame)
        score_title = QLabel("LATEST HEALTH SCORE")
        score_title.setObjectName("CardTitle")
        self.score_label = QLabel("Not scanned yet")
        self.score_label.setStyleSheet("font-size: 25pt; font-weight: 700; color: white;")
        self.score_note = QLabel("Run a scan to generate an indicative score.")
        self.score_note.setObjectName("Muted")
        score_layout.addWidget(score_title)
        score_layout.addWidget(self.score_label)
        score_layout.addWidget(self.score_note)
        layout.addWidget(score_frame)

        actions = QHBoxLayout()
        q = QPushButton("Run Quick Scan")
        q.clicked.connect(lambda: self.start_scan(False))
        d = QPushButton("Run Detailed Scan")
        d.setObjectName("SecondaryButton")
        d.clicked.connect(lambda: self.start_scan(True))
        actions.addWidget(q)
        actions.addWidget(d)
        layout.addLayout(actions)
        layout.addStretch()
        return page

    def make_scan_page(self, detailed):
        page = QWidget()
        layout = QVBoxLayout(page)
        label = QLabel("Comprehensive system inspection" if detailed else "Fast overview of current system indicators")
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
            self.detail_progress, self.detail_output = progress, output
        else:
            self.quick_progress, self.quick_output = progress, output
        return page

    def make_hardware_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Detected hardware inventory", objectName="SectionTitle"))
        self.hardware_output = QTextEdit()
        self.hardware_output.setReadOnly(True)
        layout.addWidget(self.hardware_output)
        btn = QPushButton("Refresh Hardware Inventory")
        btn.clicked.connect(self.refresh_hardware)
        layout.addWidget(btn)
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
        save_html = QPushButton("Export HTML")
        save_html.setObjectName("SecondaryButton")
        save_html.clicked.connect(lambda: self.export_report("html"))
        row.addWidget(save_json)
        row.addWidget(save_html)
        layout.addLayout(row)
        return page

    def make_monitor_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel("Live readings refresh automatically while HennyHealth is open.")
        intro.setObjectName("Muted")
        layout.addWidget(intro)

        grid = QGridLayout()
        self.live_cpu_card = Card("CPU utilization", "—", "Live sample")
        self.live_ram_card = Card("Memory utilization", "—", "Used / installed")
        self.live_disk_card = Card("System drive", "—", "Used space")
        self.live_network_card = Card("Network throughput", "—", "Download / upload")
        self.live_uptime_card = Card("System uptime", "—", "Since last boot")
        self.live_temp_card = Card("Temperature", "—", "Only shown when sensor data is available")
        cards = [
            self.live_cpu_card, self.live_ram_card, self.live_disk_card,
            self.live_network_card, self.live_uptime_card, self.live_temp_card
        ]
        for index, card in enumerate(cards):
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)

        note = QLabel(
            "Live monitoring is observational. Sensor availability varies by computer, "
            "and utilization readings are snapshots rather than hardware health tests."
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
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            self.live_cpu_card.set_values(f"{cpu:.0f}%", "Current CPU utilization")
            self.live_ram_card.set_values(f"{vm.percent:.0f}%", f"{fmt_bytes(vm.used)} / {fmt_bytes(vm.total)}")
            self.live_disk_card.set_values(f"{disk.percent:.0f}%", f"{fmt_bytes(disk.free)} free")

            current_net = psutil.net_io_counters()
            now = time.monotonic()
            elapsed = max(now - self.net_previous_time, 0.001)
            down = max(0, current_net.bytes_recv - self.net_previous.bytes_recv) / elapsed
            up = max(0, current_net.bytes_sent - self.net_previous.bytes_sent) / elapsed
            self.live_network_card.set_values(
                f"↓ {fmt_bytes(down)}/s",
                f"↑ {fmt_bytes(up)}/s"
            )
            self.net_previous = current_net
            self.net_previous_time = now

            uptime_seconds = max(0, int(time.time() - psutil.boot_time()))
            days, remainder = divmod(uptime_seconds, 86400)
            hours, remainder = divmod(remainder, 3600)
            minutes = remainder // 60
            self.live_uptime_card.set_values(f"{days}d {hours}h", f"{minutes} minutes since last boot")

            temp = safe_temp_readings()
            self.live_temp_card.set_values(
                f"{temp:.1f} °C" if temp is not None else "Unavailable",
                "Highest sensor reading exposed by the system" if temp is not None else "No supported temperature sensor readings"
            )
        except Exception:
            # A temporary unavailable sensor should not crash the interface.
            pass

    def show_page(self, index):
        names = ["Dashboard", "Quick Scan", "Detailed Scan", "Hardware", "Reports", "Live Monitor"]
        self.stack.setCurrentIndex(index)
        self.header.setText(names[index])
        if index == 3:
            self.refresh_hardware()
        elif index == 5:
            self.update_live_monitor()

    def refresh_live_overview(self):
        try:
            cpu = psutil.cpu_percent(interval=0.2)
            vm = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            self.cpu_card.set_values(f"{cpu:.0f}%", "Current CPU utilization")
            self.ram_card.set_values(f"{vm.percent:.0f}%", f"{fmt_bytes(vm.used)} of {fmt_bytes(vm.total)}")
            self.disk_card.set_values(f"{disk.percent:.0f}%", f"{fmt_bytes(disk.free)} free")
            self.os_card.set_values(platform.system(), platform.release())
        except Exception:
            pass

    def refresh_hardware(self):
        info = collect_system_info()
        text = [
            f"Computer: {info['computer']}",
            f"Operating system: {info['os']}",
            f"Windows version: {info['windows_version']}",
            f"Architecture: {info['architecture']}",
            f"Processor: {info['processor']}",
            f"Physical cores: {info['physical_cpus']}",
            f"Logical processors: {info['logical_cpus']}",
            f"Installed RAM: {fmt_bytes(info['ram_total'])}",
            f"Graphics adapter: {info.get('gpu', 'Not detected')}",
            f"Last boot: {info['boot_time']}",
        ]
        self.hardware_output.setPlainText("\n".join(text))

    def start_scan(self, detailed):
        if self.worker and self.worker.isRunning():
            return
        self.show_page(2 if detailed else 1)
        progress = self.detail_progress if detailed else self.quick_progress
        output = self.detail_output if detailed else self.quick_output
        progress.show()
        output.clear()
        output.setPlainText("Scanning... Please wait. This application only performs read-only inspection.")
        self.worker = ScanWorker(detailed)
        self.worker.finished_scan.connect(self.on_scan_finished)
        self.worker.failed.connect(self.on_scan_failed)
        self.worker.start()

    def on_scan_finished(self, data):
        self.last_result = data
        detailed = data["mode"] == "Detailed Scan"
        progress = self.detail_progress if detailed else self.quick_progress
        output = self.detail_output if detailed else self.quick_output
        progress.hide()
        output.setPlainText(self.format_report(data))
        self.score_label.setText(f"{data['score']} / 100")
        self.score_note.setText("Indicative score based on available readings; not a hardware certification.")
        self.report_output.setPlainText(self.format_report(data))
        self.refresh_live_overview()

    def on_scan_failed(self, message):
        self.quick_progress.hide()
        self.detail_progress.hide()
        QMessageBox.critical(self, "Scan failed", message)

    def format_report(self, data):
        s = data["system"]
        m = data["metrics"]
        lines = [
            f"{data['mode'].upper()} RESULTS",
            f"Completed: {data['timestamp']}",
            "",
            f"HEALTH SCORE: {data['score']} / 100",
            "Score basis: current CPU load, RAM pressure, system-drive capacity, and available temperature readings.",
            "This is a triage indicator, not a hardware certification or prediction of component lifespan.",
            "",
            "SYSTEM",
            f"Computer: {s['computer']}",
            f"OS: {s['os']}",
            f"CPU: {s['processor']}",
            f"GPU: {s.get('gpu', 'Not detected')}",
            f"RAM installed: {fmt_bytes(s['ram_total'])}",
            "",
            "LIVE INDICATORS",
            f"CPU load: {m['cpu_percent']:.1f}%",
            f"RAM use: {m['ram_percent']:.1f}% ({fmt_bytes(m['ram_used'])} / {fmt_bytes(m['ram_total'])})",
            f"System drive use: {m['disk_percent']:.1f}% ({fmt_bytes(m['disk_used'])} / {fmt_bytes(m['disk_total'])})",
            f"Highest supported temperature reading: {m['max_reported_temperature_c']} °C" if m["max_reported_temperature_c"] is not None else "Temperature: sensor reading unavailable",
            "",
            "WARNINGS",
        ]
        lines.extend(data["warnings"] or ["No warning thresholds were triggered by the available readings."])
        if data.get("details"):
            lines.extend(["", "DETAILED INVENTORY"])
            for item in data["details"]:
                lines.extend([f"\n{item['name']}:", item["result"]])
        lines.extend(["", "LIMITATIONS"])
        lines.extend([f"- {x}" for x in data["limitations"]])
        return "\n".join(lines)

    def export_report(self, kind):
        if not self.last_result:
            QMessageBox.information(self, "No report", "Run a scan before exporting a report.")
            return
        suffix = "json" if kind == "json" else "html"
        path, _ = QFileDialog.getSaveFileName(self, "Export report", f"HennyHealth_Report.{suffix}", f"{suffix.upper()} Files (*.{suffix})")
        if not path:
            return
        try:
            if kind == "json":
                Path(path).write_text(json.dumps(self.last_result, indent=2, default=str), encoding="utf-8")
            else:
                report = self.format_report(self.last_result)
                escaped = (report.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
                html = f"""<!doctype html><html><head><meta charset="utf-8"><title>HennyHealth Report</title>
                <style>body{{font-family:Segoe UI,Arial;background:#0b1220;color:#e8eef7;margin:40px}}
                pre{{white-space:pre-wrap;background:#121d2e;padding:24px;border-radius:12px;line-height:1.5}}
                h1{{color:#68a4ff}}</style></head><body><h1>HennyHealth Report</h1><pre>{escaped}</pre></body></html>"""
                Path(path).write_text(html, encoding="utf-8")
            QMessageBox.information(self, "Export complete", f"Report saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))
    window = HennyHealth()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

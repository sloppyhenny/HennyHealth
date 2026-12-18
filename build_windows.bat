@echo off
setlocal
cd /d "%~dp0"
echo Installing build tools...
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m pip install pyinstaller

echo.
echo Building HennyHealth.exe ...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name HennyHealth --collect-all PySide6 main.py
if errorlevel 1 (
  echo Build failed. Review the error messages above.
  pause
  exit /b 1
)

echo.
echo Portable executable created: dist\HennyHealth.exe
echo.
echo Optional: build the installer with Inno Setup (installer.iss).
pause

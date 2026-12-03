; Inno Setup script for HennyHealth V1
#define MyAppName "HennyHealth"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "SloppyHenny"
#define MyAppExeName "HennyHealth.exe"

[Setup]
AppId={{A90C6A0E-4A22-4A63-A5A4-5E13C4D3C190}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\HennyHealth
DefaultGroupName={#MyAppName}
OutputDir=installer_output
OutputBaseFilename=HennyHealth_Setup_1.1.0
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64

[Files]
Source: "dist\HennyHealth.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\HennyHealth"; Filename: "{app}\HennyHealth.exe"
Name: "{autodesktop}\HennyHealth"; Filename: "{app}\HennyHealth.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\HennyHealth.exe"; Description: "Launch HennyHealth"; Flags: postinstall nowait skipifsilent

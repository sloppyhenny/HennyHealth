; Inno Setup script for HennyHealth V1.3
#define MyAppName "HennyHealth"
#define MyAppVersion "1.3.0"
#define MyAppPublisher "SloppyHenny"
#define MyAppExeName "HennyHealth.exe"
#define MyAppURL "https://github.com/sloppyhenny/HennyHealth"

[Setup]
AppId={{A90C6A0E-4A22-4A63-A5A4-5E13C4D3C190}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
DefaultDirName={autopf}\HennyHealth
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=installer_output
OutputBaseFilename=HennyHealth_Setup_{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
UninstallDisplayName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "dist\HennyHealth.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\HennyHealth"; Filename: "{app}\HennyHealth.exe"
Name: "{group}\Uninstall HennyHealth"; Filename: "{uninstallexe}"
Name: "{autodesktop}\HennyHealth"; Filename: "{app}\HennyHealth.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\HennyHealth.exe"; Description: "Launch HennyHealth"; Flags: postinstall nowait skipifsilent

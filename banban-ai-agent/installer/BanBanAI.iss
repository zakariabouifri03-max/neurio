; Inno Setup installer script for BanBan AI Agent (Windows 11, 64-bit)
; Build:  python scripts/build.py --installer     (requires Inno Setup 6)
; Output: installer\Output\BanBanAI-Setup.exe
#define MyAppName "BanBan AI Agent"
#define MyAppVersion "1.0.0"
#define MyAppExeName "BanBanAI.exe"

[Setup]
AppId={{7B8E3D2A-4F1C-4B6A-9E5D-BANBAN000001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=BanBan
DefaultDirName={autopf}\BanBanAI
DefaultGroupName=BanBan AI Agent
OutputBaseFilename=BanBanAI-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\BanBanAI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BanBan AI Agent"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\BanBan AI Agent"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch BanBan AI Agent"; Flags: nowait postinstall skipifsilent

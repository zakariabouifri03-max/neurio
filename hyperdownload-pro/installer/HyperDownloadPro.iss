; Inno Setup 6 script. Compile with:  iscc installer\HyperDownloadPro.iss
#define MyAppName "HyperDownload Pro"
#define MyAppVersion "1.0.0"
#define MyAppExe "HyperDownloadPro.exe"

[Setup]
AppId={{B6E1C7A4-3D2F-4E8B-9A41-7C5D2E9F0A11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=HyperDownload
DefaultDirName={autopf}\HyperDownloadPro
DefaultGroupName={#MyAppName}
SetupIconFile=..\assets\app.ico
OutputDir=Output
OutputBaseFilename=HyperDownloadPro-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowestpriv
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

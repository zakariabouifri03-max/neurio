; Inno Setup script for NEXORA-SKY-Setup.exe
; Build: iscc packaging\installer.iss   (after pyinstaller produced dist\NEXORA-SKY.exe)
#define AppName "NEXORA SKY"
#define AppVersion "0.1.0"

[Setup]
AppId={{B7E2C1A4-5D0F-4C8B-9E31-NEXORASKY001}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\NEXORA SKY
DefaultGroupName=NEXORA SKY
OutputDir=..\dist
OutputBaseFilename=NEXORA-SKY-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\NEXORA-SKY.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\NEXORA-SKY\NEXORA-SKY.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE*"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\NEXORA SKY"; Filename: "{app}\NEXORA-SKY.exe"
Name: "{group}\Uninstall NEXORA SKY"; Filename: "{uninstallexe}"
Name: "{autodesktop}\NEXORA SKY"; Filename: "{app}\NEXORA-SKY.exe"; Tasks: desktopicon

[UninstallDelete]
; User data (%LOCALAPPDATA%\NexoraSky) is intentionally kept on uninstall.

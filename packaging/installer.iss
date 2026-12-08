; Inno Setup script for the QDAT installer. build.bat (or make-installer.bat)
; compiles it when Inno Setup 6 or 7 is installed (https://jrsoftware.org/isinfo.php).
; It installs for the current user only, so no administrator rights are needed.
; Uninstalling keeps the user's projects in %LOCALAPPDATA%\QDAT.

#define AppName "QDAT"
#define AppVersion "0.1.0"

[Setup]
AppId={{6D3B0C5E-8F0A-4C1B-9E2D-5A7F3C9B1E42}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=QDAT team, Washington State University
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=build\installer
OutputBaseFilename=QDAT-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#AppName}

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "build\dist\QDAT\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\QDAT.exe"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\QDAT.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\QDAT.exe"; Description: "Start QDAT now"; Flags: nowait postinstall skipifsilent

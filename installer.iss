; Inno Setup script: turns dist\IDMPro\ into IDMPro-Setup.exe
; The user needs nothing else installed - no Python, no browser,
; no aria2/ffmpeg setup. Their logins/downloads live in
; %APPDATA%\IDMPro and are kept when updating or uninstalling.

#define MyAppName "IDM Pro"
#ifndef MyAppVersion
#define MyAppVersion "1.0.0"
#endif
#define MyAppExeName "IDMPro.exe"

[Setup]
AppId={{8F3A2C41-6B7D-4E2A-9C51-1D4E5F6A7B80}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Nyiboyz
AppCopyright=Copyright (c) 2026 Nyiboyz. Personal, non-commercial use only.
LicenseFile=LICENSE.txt
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=IDMPro-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
SetupIconFile=icon.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\IDMPro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

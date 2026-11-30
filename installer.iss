; Inno Setup 6 script for the AC Toolkit installer. Built by .github/workflows/build.yml
; after PyInstaller has made dist\AC Toolkit, with the tag on the command line:
;
;     ISCC.exe /DMyAppVersion=1.2.3 /DMyTag=v1.2.3 installer.iss
;
; Installs for the current user only (no administrator rights), into
; %LOCALAPPDATA%\Programs\AC Toolkit. Settings and caches live in the user's own folders,
; never beside the program, so uninstalling leaves them alone.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#ifndef MyTag
  #define MyTag "test"
#endif
#define MyAppName "AC Toolkit"
#define MyAppExe "AC Toolkit.exe"

[Setup]
AppId={{6F0B8C52-3D1A-4E7B-9A64-1C5E2B7D8F43}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=hablahblah
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
LicenseFile=LICENSE
SetupIconFile=shell\icons\AC Toolkit.ico
UninstallDisplayIcon={app}\{#MyAppExe}
OutputDir=installer-output
OutputBaseFilename=AC Toolkit {#MyTag} Setup
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; no "unchecked" flag: the desktop shortcut is ticked by default
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\AC Toolkit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Start {#MyAppName}"; Flags: nowait postinstall skipifsilent

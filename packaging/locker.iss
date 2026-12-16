; Inno Setup recipe for Locker-Setup.exe. Installs for the current user only, so no admin password is needed.
; Your data lives in %USERPROFILE%\.locker and is kept if you uninstall.

#define AppVersion GetEnv("LOCKER_VERSION")
#if AppVersion == ""
  #define AppVersion "1.1.6"
#endif

[Setup]
AppId={{8F3C2A51-6B7E-4D2B-9C1A-3E5F7A9B0C12}
AppName=Locker
AppVersion={#AppVersion}
AppVerName=Locker {#AppVersion}
AppPublisher=Locker
DefaultDirName={localappdata}\Programs\Locker
DefaultGroupName=Locker
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Locker-Setup
SetupIconFile=..\build\locker.ico
UninstallDisplayIcon={app}\Locker.exe
UninstallDisplayName=Locker
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force

[Tasks]
Name: "desktopicon"; Description: "Make a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start Locker when I sign in to Windows"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\Locker\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Locker"; Filename: "{app}\Locker.exe"
Name: "{autodesktop}\Locker"; Filename: "{app}\Locker.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Locker"; \
    ValueData: """{app}\Locker.exe"" --hidden"; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\Locker.exe"; Description: "Open Locker now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM Locker.exe /F"; Flags: runhidden; RunOnceId: "StopLocker"

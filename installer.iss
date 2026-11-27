[Setup]
AppId=dwifauzan.tandur
AppName=Tandur
AppVersion={#GameVersion}
DefaultDirName={localappdata}\Programs\Tandur
DefaultGroupName=Tandur
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=dist
OutputBaseFilename=Tandur-Setup-Windows-x64
Compression=lzma
SolidCompression=yes
UninstallDisplayIcon={app}\Tandur.exe

[Files]
Source: "dist\Tandur\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Tandur"; Filename: "{app}\Tandur.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\Tandur.exe"; Description: "Play Tandur"; Flags: nowait postinstall skipifsilent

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
CloseApplications=force

[InstallDelete]
; an update replaces the whole program folder; saves live in %APPDATA%\TANDUR and are never touched
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Tandur\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Tandur"; Filename: "{app}\Tandur.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\Tandur.exe"; Description: "Play Tandur"; Flags: nowait postinstall skipifsilent
; the in-game updater (core/update.py) installs silently with /relaunch=1, then the new version opens by itself
Filename: "{app}\Tandur.exe"; Flags: nowait skipifnotsilent; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

; Windows installer. Run tools/build.py first (it makes dist\Tandur and the pictures in build\), then:
;   ISCC.exe /DGameVersion=0.4.0 installer.iss
[Setup]
AppId=dwifauzan.tandur
AppName=Tandur
AppVersion={#GameVersion}
AppVerName=Tandur {#GameVersion}
AppPublisher=dwifauzan
AppPublisherURL=https://github.com/dwifauzan/Tandur-Grafika-Computer-
AppSupportURL=https://github.com/dwifauzan/Tandur-Grafika-Computer-/issues
AppUpdatesURL=https://github.com/dwifauzan/Tandur-Grafika-Computer-/releases
VersionInfoVersion={#GameVersion}
VersionInfoDescription=Tandur Setup
DefaultDirName={localappdata}\Programs\Tandur
DefaultGroupName=Tandur
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=dist
OutputBaseFilename=Tandur-Setup-Windows-x64
Compression=lzma
SolidCompression=yes
WizardStyle=modern
SetupIconFile=build\tandur.ico
WizardImageFile=build\wizard.bmp
WizardSmallImageFile=build\wizard_small.bmp
UninstallDisplayIcon={app}\Tandur.exe
CloseApplications=force

; Inno Setup ships no Indonesian translation, so every page a player sees is worded here.
[Messages]
SetupAppTitle=Pemasangan
SetupWindowTitle=Pemasangan %1
UninstallAppTitle=Hapus Tandur
UninstallAppFullTitle=Hapus %1
ButtonBack=< &Kembali
ButtonNext=&Lanjut >
ButtonInstall=&Pasang
ButtonCancel=Batal
ButtonFinish=&Selesai
ButtonWizardBrowse=&Pilih...
ClickNext=Klik Lanjut untuk meneruskan, atau Batal untuk keluar.
WelcomeLabel1=Selamat datang di Tandur
WelcomeLabel2=[name/ver] akan dipasang di komputer ini.%n%n- Tidak butuh hak administrator atau program tambahan.%n- Simpanan permainanmu yang lama tetap aman.%n- Cukup pasang sekali. Pembaruan berikutnya tersedia di layar judul game.
WizardSelectDir=Lokasi pemasangan
SelectDirDesc=Di mana [name] akan dipasang?
SelectDirLabel3=[name] akan dipasang di folder berikut.
SelectDirBrowseLabel=Klik Lanjut kalau sudah sesuai, atau Pilih untuk memakai folder lain.
DiskSpaceMBLabel=Butuh ruang kosong sekitar [mb] MB.
WizardSelectTasks=Pintasan
SelectTasksDesc=Bagaimana kamu ingin membuka [name]?
SelectTasksLabel2=[name] selalu ada di Start Menu. Pilih pintasan tambahan, lalu klik Lanjut.
WizardReady=Siap memasang
ReadyLabel1=[name] siap dipasang di komputermu.
ReadyLabel2a=Klik Pasang untuk mulai, atau Kembali untuk mengubah pilihan.
ReadyLabel2b=Klik Pasang untuk mulai.
ReadyMemoDir=Lokasi:
ReadyMemoTasks=Pintasan tambahan:
WizardPreparing=Menyiapkan pemasangan
PreparingDesc=[name] sedang disiapkan untuk dipasang.
WizardInstalling=Memasang
InstallingLabel=Tunggu sebentar, [name] sedang dipasang.
StatusClosingApplications=Menutup Tandur yang masih terbuka...
StatusCreateDirs=Membuat folder...
StatusExtractFiles=Menyalin berkas...
StatusCreateIcons=Membuat pintasan...
StatusSavingUninstall=Menyimpan informasi penghapusan...
StatusRunProgram=Menyelesaikan...
FinishedHeadingLabel=Tandur siap dimainkan!
FinishedLabelNoIcons=[name] sudah terpasang.
FinishedLabel=[name] sudah terpasang. Buka kapan saja dari Start Menu.
ClickFinish=Klik Selesai untuk menutup jendela ini.
ExitSetupTitle=Batalkan pemasangan
ExitSetupMessage=Pemasangan belum selesai. Kalau keluar sekarang, Tandur belum terpasang.%n%nKeluar dari pemasangan?
ConfirmUninstall=Hapus %1 dari komputer ini? Simpanan permainanmu tidak ikut terhapus.
UninstallStatusLabel=Tunggu sebentar, %1 sedang dihapus.
UninstalledAll=%1 sudah dihapus dari komputermu.

[Tasks]
Name: desktopicon; Description: "Buat pintasan di Desktop"

[InstallDelete]
; an update replaces the whole program folder; saves live in %APPDATA%\TANDUR and are never touched
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Tandur\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Tandur"; Filename: "{app}\Tandur.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Tandur"; Filename: "{app}\Tandur.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Tandur.exe"; Description: "Mainkan Tandur sekarang"; Flags: nowait postinstall skipifsilent
; the in-game updater (core/update.py) installs silently with /relaunch=1, then the new version opens by itself
Filename: "{app}\Tandur.exe"; Flags: nowait skipifnotsilent; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

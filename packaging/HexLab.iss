#define Base GetEnv('HEXLAB_BASE')
#define Models GetEnv('HEXLAB_MODELS')
[Setup]
AppId=HexLab.Desktop
AppName=HexLab
AppVersion=0.1.1
DefaultDirName={localappdata}\Programs\HexLab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=HexLab-0.1.1-win64-Setup
SetupIconFile=HexLab.ico
UninstallDisplayIcon={app}\HexLab.ico
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
DisableDirPage=no
InfoBeforeFile=NOTICE.txt
[Files]
Source: "{#Base}\*.dll"; DestDir: "{app}\runtime"
Source: "{#Base}\python*.exe"; DestDir: "{app}\runtime"
Source: "{#Base}\LICENSE.txt"; DestDir: "{app}\runtime"
Source: "{#Base}\DLLs\*"; DestDir: "{app}\runtime\DLLs"
Source: "{#Base}\Lib\*"; DestDir: "{app}\runtime\Lib"; Excludes: "site-packages,__pycache__,*.pyc"; Flags: recursesubdirs
Source: "..\.venv\Lib\site-packages\*"; DestDir: "{app}\runtime\Lib\site-packages"; Excludes: "__pycache__,*.pyc,*.whl,*.lib,*.pdb,direct_url.json,\PyInstaller,\_pyinstaller_hooks_contrib,\pytest,\_pytest"; Flags: recursesubdirs
Source: "..\.venv\Lib\site-packages\PySide6\msvcp140*.dll"; DestDir: "{app}\runtime"
Source: "{#Models}\PP-OCRv5_mobile_det\inference.*"; DestDir: "{app}\models\PP-OCRv5_mobile_det"
Source: "{#Models}\PP-OCRv5_mobile_rec\inference.*"; DestDir: "{app}\models\PP-OCRv5_mobile_rec"
Source: "..\src\*.py"; DestDir: "{app}\src"; Flags: recursesubdirs
Source: "..\src\database\schema.sql"; DestDir: "{app}\src\database"
Source: "..\assets\bench.npz"; DestDir: "{app}\assets"
Source: "..\data\demo.csv"; DestDir: "{app}\data"
Source: "..\data\aramhex\*.json"; DestDir: "{app}\data\aramhex"
Source: "..\bootstrap.py"; DestDir: "{app}"
Source: "..\main.py"; DestDir: "{app}"
Source: "..\init_db.py"; DestDir: "{app}"
Source: "..\prepare_ocr.py"; DestDir: "{app}"
Source: "NOTICE.txt"; DestDir: "{app}"
Source: "HexLab.ico"; DestDir: "{app}"
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"
[Icons]
Name: "{userprograms}\HexLab"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-E -s -B ""{app}\bootstrap.py"""; WorkingDir: "{app}"; IconFilename: "{app}\HexLab.ico"
Name: "{userdesktop}\HexLab"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-E -s -B ""{app}\bootstrap.py"""; WorkingDir: "{app}"; IconFilename: "{app}\HexLab.ico"; Tasks: desktopicon


[Code]
function OpenEvent(Access: LongWord; Inherit: Boolean; Name: String): LongWord;
  external 'OpenEventW@kernel32.dll stdcall';
function SignalEvent(H: LongWord): Boolean;
  external 'SetEvent@kernel32.dll stdcall';
function ReleaseHandle(H: LongWord): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function Ready(): Boolean;
var H: LongWord; I: Integer; FileName: String; F: TFileStream;
begin
  Result := False;
  if CheckForMutexes('HexLab.Desktop.Active') then begin
    if SuppressibleMsgBox('HexLab 正在运行。是否先安全退出再继续？', mbConfirmation, MB_YESNO, IDNO) <> IDYES then exit;
    H := OpenEvent(2, False, 'HexLab.Desktop.Stop');
    if H <> 0 then begin
      SignalEvent(H);
      ReleaseHandle(H);
    end;
    for I := 1 to 150 do begin
      if not CheckForMutexes('HexLab.Desktop.Active') then break;
      Sleep(100);
    end;
    if CheckForMutexes('HexLab.Desktop.Active') then exit;
  end;
  FileName := ExpandConstant('{app}\runtime\pythonw.exe');
  if FileExists(FileName) then begin
    try
      F := TFileStream.Create(FileName, fmOpenReadWrite or fmShareExclusive);
      F.Free;
    except
      exit;
    end;
  end;
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  if not Ready() then Result := '请从系统托盘退出 HexLab 后重试。' else Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  Result := Ready();
  if not Result then SuppressibleMsgBox('未卸载。请从系统托盘退出 HexLab 后重试。', mbInformation, MB_OK, IDOK);
end;

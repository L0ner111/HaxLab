#define Base GetEnv('HEXLAB_BASE')
#define Models GetEnv('HEXLAB_MODELS')
[Setup]
AppId=HexLab.Desktop
AppName=HexLab
AppVersion=0.2.6
DefaultDirName={localappdata}\Programs\HexLab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
#ifdef Patch
OutputBaseFilename=HexLab-0.2.6-from-0.2.5-Update
#else
OutputBaseFilename=HexLab-0.2.6-win64-Setup
#endif
SetupIconFile=HexLab.ico
UninstallDisplayIcon={app}\HexLab.ico
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
DisableDirPage=no
InfoBeforeFile=NOTICE.txt
[Files]
#ifndef Patch
Source: "{#Base}\*.dll"; DestDir: "{app}\runtime"
Source: "{#Base}\python*.exe"; DestDir: "{app}\runtime"
Source: "{#Base}\LICENSE.txt"; DestDir: "{app}\runtime"
Source: "{#Base}\DLLs\*"; DestDir: "{app}\runtime\DLLs"
Source: "{#Base}\Lib\*"; DestDir: "{app}\runtime\Lib"; Excludes: "site-packages,__pycache__,*.pyc"; Flags: recursesubdirs
Source: "..\.venv\Lib\site-packages\*"; DestDir: "{app}\runtime\Lib\site-packages"; Excludes: "__pycache__,*.pyc,*.whl,*.lib,*.pdb,*.pyi,direct_url.json,tests,\PySide6\translations,\PySide6\typesystems,\PyInstaller,\_pyinstaller_hooks_contrib,\pytest,\_pytest"; Flags: recursesubdirs
Source: "..\.venv\Lib\site-packages\PySide6\msvcp140*.dll"; DestDir: "{app}\runtime"
Source: "{#Models}\PP-OCRv5_mobile_det\inference.*"; DestDir: "{app}\models\PP-OCRv5_mobile_det"
Source: "{#Models}\PP-OCRv5_mobile_rec\inference.*"; DestDir: "{app}\models\PP-OCRv5_mobile_rec"
#endif
Source: "..\src\*.py"; DestDir: "{app}\src"; Flags: recursesubdirs
Source: "..\src\database\schema.sql"; DestDir: "{app}\src\database"
Source: "..\assets\logo.png"; DestDir: "{app}\assets"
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
#ifdef Patch
  if not FileExists(ExpandConstant('{app}\runtime\Lib\site-packages\windows_capture\__init__.py')) or
     not FileExists(ExpandConstant('{app}\runtime\pythonw.exe')) or
     not FileExists(ExpandConstant('{app}\models\PP-OCRv5_mobile_rec\inference.json')) or
     not FileExists(ExpandConstant('{app}\models\PP-OCRv5_mobile_det\inference.json')) then begin
    Result := 'Select the existing HexLab 0.2.5 folder or use the full installer.';
    exit;
  end;
#endif
  if not Ready() then Result := '请从系统托盘退出 HexLab 后重试。' else Result := '';
end;

var PurgeData: Boolean;

function SelectRemoval(): Boolean;
var Dialog: TSetupForm; ProgramBox, DataBox: TNewCheckBox;
    Title, Details: TNewStaticText; CancelBtn, ConfirmBtn: TNewButton;
begin
  Dialog := CreateCustomForm();
  try
    Dialog.Caption := '卸载 HexLab · 海克斯实验室';
    Dialog.ClientWidth := ScaleX(420);
    Dialog.ClientHeight := ScaleY(285);
    Title := TNewStaticText.Create(Dialog);
    Title.Parent := Dialog;
    Title.Caption := '是否确定要卸载 HexLab？';
    Title.Left := ScaleX(20); Title.Top := ScaleY(18);
    ProgramBox := TNewCheckBox.Create(Dialog);
    ProgramBox.Parent := Dialog;
    ProgramBox.SetBounds(ScaleX(20),ScaleY(46),ScaleX(380),ScaleY(22));
    ProgramBox.Caption := '删除程序及运行环境（必选）';
    ProgramBox.Checked := True;
    ProgramBox.Enabled := False;
    DataBox := TNewCheckBox.Create(Dialog);
    DataBox.Parent := Dialog;
    DataBox.SetBounds(ScaleX(20),ScaleY(72),ScaleX(380),ScaleY(22));
    DataBox.Caption := '同时删除个人数据及软件设置';
    DataBox.Checked := False;
    Details := TNewStaticText.Create(Dialog);
    Details.Parent := Dialog;
    Details.AutoSize := False;
    Details.SetBounds(ScaleX(22),ScaleY(106),ScaleX(382),ScaleY(126));
    Details.Caption := '个人数据包括：'#13#10'  · 本地海克斯名称数据库'#13#10 +
      '  · 自定义主题及背景配置（不删除原图）'#13#10 +
      '  · 快捷键及悬浮窗设置'#13#10'  · 本地统计数据及运行日志'#13#10#13#10 +
      '当前用户的各版本共用这些数据，删除后无法恢复。';
    CancelBtn := TNewButton.Create(Dialog);
    CancelBtn.Parent := Dialog;
    CancelBtn.SetBounds(ScaleX(196),ScaleY(240),ScaleX(96),ScaleY(28));
    CancelBtn.Caption := '取消'; CancelBtn.Cancel := True; CancelBtn.ModalResult := mrCancel;
    ConfirmBtn := TNewButton.Create(Dialog);
    ConfirmBtn.Parent := Dialog;
    ConfirmBtn.SetBounds(ScaleX(302),ScaleY(240),ScaleX(96),ScaleY(28));
    ConfirmBtn.Caption := '确认卸载'; ConfirmBtn.ModalResult := mrOk;
    Dialog.ActiveControl := CancelBtn;
    Result := Dialog.ShowModal() = mrOk;
    PurgeData := Result and DataBox.Checked;
  finally
    Dialog.Free;
  end;
end;

function InitializeUninstall(): Boolean;
begin
  PurgeData := False;
  Result := False;
  if not UninstallSilent then
    if not SelectRemoval() then exit;
  Result := Ready();
  if not Result then SuppressibleMsgBox('未卸载。请从系统托盘退出 HexLab 后重试。', mbInformation, MB_OK, IDOK);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Folder, Path: String; Names: TArrayOfString; I: Integer; Failed: Boolean;
begin
  if (CurUninstallStep <> usPostUninstall) or not PurgeData then exit;
  Folder := ExpandConstant('{localappdata}\HexLab');
  if CheckForMutexes('HexLab.Desktop.Active') then begin
    MsgBox('HexLab 已重新运行，已保留个人数据。', mbInformation, MB_OK);
    exit;
  end;
  Failed := False;
  SetArrayLength(Names, 6);
  Names[0] := 'hexlab.db'; Names[1] := 'hexlab.db-journal';
  Names[2] := 'hexlab.db-wal'; Names[3] := 'hexlab.db-shm';
  Names[4] := 'themes.json'; Names[5] := 'startup.log';
  for I := 0 to GetArrayLength(Names)-1 do begin
    Path := Folder + '\' + Names[I];
    if FileExists(Path) and not DeleteFile(Path) then begin
      Failed := True;
      if I = 0 then break;
    end;
  end;
  RemoveDir(Folder);
  if RegKeyExists(HKCU, 'Software\HexLab\Desktop') then
    if not RegDeleteKeyIncludingSubkeys(HKCU, 'Software\HexLab\Desktop') then Failed := True;
  RegDeleteKeyIfEmpty(HKCU, 'Software\HexLab');
  if Failed then MsgBox('部分个人数据未能清除，请检查 ' + Folder + ' 和 HexLab 设置。', mbInformation, MB_OK);
end;

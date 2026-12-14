; Inno Setup script for PLC Logger.
; Build order: pyinstaller packaging/plc_logger.spec --noconfirm
;              ISCC packaging/installer.iss

#define MyAppName "PLC Logger"
#define MyAppVersion "1.4.3"
#define MyAppPublisher "Mojtaba Hosseini"
#define MyAppURL "https://github.com/mojtaba-prj/PLC-Logger"
#define MyAppExeName "PLCLogger.exe"

[Setup]
AppId={{16BF0A8F-DAF1-4D59-93DD-CD00ABD04BDD}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\PLC Logger
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
CloseApplications=yes
RestartApplications=no
OutputDir=..\dist_installer
OutputBaseFilename=PLCLogger-Setup-{#MyAppVersion}
SetupIconFile=icon.ico
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}
VersionInfoVersion=1.4.3.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\PLCLogger\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function IsAppRunning(): Boolean;
var
  ResultCode: Integer;
  TmpFile: String;
  Lines: TArrayOfString;
  I: Integer;
begin
  Result := False;
  TmpFile := ExpandConstant('{tmp}\plclogger_tasks.txt');
  Exec(ExpandConstant('{cmd}'),
    '/c tasklist /FI "IMAGENAME eq {#MyAppExeName}" /NH > "' + TmpFile + '"',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if LoadStringsFromFile(TmpFile, Lines) then
    for I := 0 to GetArrayLength(Lines) - 1 do
      if Pos('{#MyAppExeName}', Lines[I]) > 0 then
        Result := True;
  DeleteFile(TmpFile);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  I: Integer;
begin
  Result := '';
  NeedsRestart := False;
  if not IsAppRunning() then
    exit;

  { Ask the running copy to save data and quit; older versions ignore --quit. }
  Exec(ExpandConstant('{app}\{#MyAppExeName}'), '--quit', '',
    SW_HIDE, ewWaitUntilTerminated, ResultCode);
  I := 0;
  while (I < 30) and IsAppRunning() do
  begin
    Sleep(500);
    I := I + 1;
  end;

  if IsAppRunning() then
  begin
    Exec(ExpandConstant('{sys}\taskkill.exe'),
      '/F /IM {#MyAppExeName}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(800);
  end;

  if IsAppRunning() then
    Result := 'PLC Logger could not be closed. Close it from the tray and run Setup again.';
end;

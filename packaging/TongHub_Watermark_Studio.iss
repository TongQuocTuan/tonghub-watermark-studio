; TongHub Watermark Studio — Inno Setup 6 Installer (Windows 11 x64, Non-Admin)
#ifndef MyAppVersion
  #define MyAppVersion "1.3.0"
#endif
#define MyAppName "TongHub Watermark Studio"
#define MyAppPublisher "TongHub"
#define MyAppURL "https://github.com/TongQuocTuan/tonghub-watermark-studio"
#define StageDir "..\dist\portable_stage"

[Setup]
AppId={{9F6B4C1E-2B55-4E7B-9A3C-7D1E4F2C88A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={code:GetDefaultDir}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=TongHub-Watermark-Studio-v{#MyAppVersion}-Setup-Win64
SetupIconFile=..\assets\tonghub.ico
UninstallDisplayIcon={app}\assets\tonghub.ico
UninstallDisplayName={#MyAppName} v{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create Desktop shortcuts (Web Studio + Drop Watermark)"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
; PyInstaller --onedir runtime
Source: "{#StageDir}\TongHubWatermarkStudio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

; Companion launchers, scripts, docs, assets, samples
Source: "{#StageDir}\*.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\*.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\*.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\*.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\samples\*"; DestDir: "{app}\samples"; Flags: ignoreversion recursesubdirs createallsubdirs

; Preserve user config & working directories across upgrades and uninstall
Source: "{#StageDir}\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Dirs]
Name: "{app}\inbox"; Flags: uninsneveruninstall
Name: "{app}\output"; Flags: uninsneveruninstall
Name: "{app}\watermarks"; Flags: uninsneveruninstall

[Icons]
; Start Menu group (6 items)
Name: "{group}\TongHub Watermark Studio"; Filename: "{app}\Open_Studio.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"; Comment: "Open TongHub Watermark Studio"
Name: "{group}\TongHub Drop Watermark"; Filename: "{app}\Drop_To_Watermark.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"; Comment: "Drag and drop images or folders"
Name: "{group}\TongHub Watch Inbox"; Filename: "{app}\Watch_Inbox.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"; Comment: "Watch inbox folder automatically"
Name: "{group}\Huong dan Windows 11"; Filename: "{app}\HUONG_DAN_WINDOWS11.html"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"
Name: "{group}\Cap nhat TongHub Watermark Studio"; Filename: "{app}\CapNhat_Windows11.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"
Name: "{group}\Go cai dat TongHub Watermark Studio"; Filename: "{uninstallexe}"; IconFilename: "{app}\assets\tonghub.ico"

; Desktop shortcuts (2 items)
Name: "{autodesktop}\TongHub Watermark Studio"; Filename: "{app}\Open_Studio.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"; Tasks: desktopicon
Name: "{autodesktop}\TongHub Drop Watermark"; Filename: "{app}\Drop_To_Watermark.bat"; WorkingDir: "{app}"; IconFilename: "{app}\assets\tonghub.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\HUONG_DAN_WINDOWS11.html"; Description: "Mo huong dan su dung Windows 11 (HUONG_DAN_WINDOWS11.html)"; Flags: postinstall shellexec skipifsilent
Filename: "{app}\Open_Studio.bat"; Description: "Mo TongHub Watermark Studio ngay"; Flags: postinstall nowait skipifsilent unchecked

[Code]
function GetDefaultDir(Param: String): String;
begin
  if DirExists('D:\') then
    Result := 'D:\Tools\Watermark Studio'
  else
    Result := ExpandConstant('{localappdata}\TongHub\Watermark Studio');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Answer: Integer;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Answer := MsgBox(
      'Ban co muon XOA LUON du lieu ca nhan (output\, inbox\, watermarks\, config.json)?' + #13#10 +
      'Chon NO (khuyen dung) de giu lai toan bo anh va cau hinh.',
      mbConfirmation,
      MB_YESNO or MB_DEFBUTTON2
    );
    if Answer = IDYES then
    begin
      DelTree(ExpandConstant('{app}\output'), True, True, True);
      DelTree(ExpandConstant('{app}\inbox'), True, True, True);
      DelTree(ExpandConstant('{app}\watermarks'), True, True, True);
      DeleteFile(ExpandConstant('{app}\config.json'));
      RemoveDir(ExpandConstant('{app}'));
    end;
  end;
end;

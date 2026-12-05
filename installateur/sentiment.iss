#define AppName "sentiment-app"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=A. Larhlimi
AppId={{E0D19E7A-8BF2-4BF7-9B77-5F22C5E6C1B1}
DefaultDirName={localappdata}\Programs\sentiment-app
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=sentiment-app-{#AppVersion}-setup
Compression=lzma
SolidCompression=yes

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "addpath"; Description: "Ajouter sentiment-app au PATH de l'utilisateur"; Flags: checkedonce

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autostartmenu}\sentiment-app\Analyser un avis"; Filename: "cmd.exe"; Parameters: "/k ""sentiment --help"""; WorkingDir: "{app}"
Name: "{autostartmenu}\sentiment-app\Desinstaller"; Filename: "{uninstallexe}"

[Code]
var
  AddToPath: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  OldPath, NewPath, AppPath: string;
begin
  if CurStep = ssPostInstall then
  begin
    if IsTaskSelected('addpath') then
    begin
      AppPath := ExpandConstant('{app}');
      if not RegQueryStringValue(HKCU, 'Environment', 'Path', OldPath) then
        OldPath := '';
      if (OldPath = '') then
        NewPath := AppPath
      else if Pos(LowerCase(AppPath + ';'), LowerCase(OldPath + ';')) > 0 then
        NewPath := OldPath
      else
        NewPath := OldPath + ';' + AppPath;
      RegWriteExpandStringValue(HKCU, 'Environment', 'Path', NewPath);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  OldPath, NewPath, AppPath, Separator: string;
  Position: Integer;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    AppPath := ExpandConstant('{app}');
    if RegQueryStringValue(HKCU, 'Environment', 'Path', OldPath) then
    begin
      Separator := ';';
      NewPath := OldPath;
      while Pos(LowerCase(AppPath), LowerCase(NewPath)) > 0 do
      begin
        Position := Pos(LowerCase(AppPath), LowerCase(NewPath));
        Delete(NewPath, Position, Length(AppPath));
      end;
      while Pos(';;', NewPath) > 0 do
        Delete(NewPath, Pos(';;', NewPath), 1);
      if (Copy(NewPath, 1, 1) = ';') then
        Delete(NewPath, 1, 1);
      if (Copy(NewPath, Length(NewPath), 1) = ';') then
        Delete(NewPath, Length(NewPath), 1);
      RegWriteExpandStringValue(HKCU, 'Environment', 'Path', NewPath);
    end;
  end;
end;

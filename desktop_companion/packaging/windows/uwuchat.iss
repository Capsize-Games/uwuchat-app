; UwUchat per-user installer for x64 Windows.
; Compiled by packaging/windows/build_setup.py, which defines
; UwUchatVersion, UwUchatBundle and UwUchatIcon. Never hand-edit the
; built Setup.exe; rebuild it so the installer and payload agree.
;
; Install policy: current user only, no admin elevation, under
; %LOCALAPPDATA%\UwUchat. Upgrades install over the previous
; version; chat data lives outside the install dir and is preserved.
; Uninstall removes the install dir and shortcuts, keeps chat data
; by default, and only deletes it after an explicit prompt. No
; login autostart is registered; background/tray behavior is a
; runtime choice inside the app. Unsigned build: code signing
; needs an owner decision and is out of scope.

#define UwUchatAppId "{{BD7F21C0-7FF0-4A49-BDB5-FAE1979A4523}"
#define UwUchatName "UwUchat"
#define UwUchatPublisher "Capsize LLC"
#define UwUchatExe "uwuchat.exe"

[Setup]
AppId={#UwUchatAppId}
AppName={#UwUchatName}
AppVersion={#UwUchatVersion}
AppVerName={#UwUchatName} {#UwUchatVersion}
AppPublisher={#UwUchatPublisher}
DefaultDirName={localappdata}\UwUchat
DefaultGroupName={#UwUchatName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0
OutputBaseFilename=UwUchat-Setup-{#UwUchatVersion}-x64
SetupIconFile={#UwUchatIcon}
UninstallDisplayIcon={app}\{#UwUchatExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
CloseApplicationsFilter=*.exe
UsePreviousAppDir=yes

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; \
    GroupDescription: "Additional shortcuts:"

[Files]
Source: "{#UwUchatBundle}\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs restartreplace

[Icons]
Name: "{group}\{#UwUchatName}"; Filename: "{app}\{#UwUchatExe}"
Name: "{autodesktop}\{#UwUchatName}"; Filename: "{app}\{#UwUchatExe}"; \
    Tasks: desktopicon

[Run]
Filename: "{app}\{#UwUchatExe}"; Description: "Launch {#UwUchatName}"; \
    Flags: nowait postinstall skipifsilent

[Code]
const
  { Companion data home on Windows, per the platform module. }
  DataDirName = 'airunner';

function DataDir(): String;
begin
  Result := ExpandConstant('{localappdata}\' + DataDirName);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Answer: Integer;
begin
  if CurUninstallStep <> usUninstall then
    Exit;
  if not DirExists(DataDir()) then
    Exit;
  Answer := MsgBox(
    'Remove your UwUchat chat data and sign-in sessions?' + #13#10
    + DataDir() + #13#10 + #13#10
    + 'Choose Yes to delete it, or No to keep it for a later install.',
    mbConfirmation, MB_YESNO or MB_DEFBUTTON2);
  if Answer = IDYES then
    DelTree(DataDir(), True, True, True);
end;

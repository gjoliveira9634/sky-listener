#ifndef Stage
  #error Passe /DStage com o caminho absoluto da pasta preparada
#endif
[Setup]
AppId={{6DB73423-A39E-4B64-912F-5D7E14DDF6AD}
AppName=Sky Listener
AppVersion=1.1.0
AppPublisher=gjoliveira9634
AppPublisherURL=https://github.com/gjoliveira9634/sky-listener
AppSupportURL=https://github.com/gjoliveira9634/sky-listener/issues
DefaultDirName={localappdata}\Programs\Sky Listener
DefaultGroupName=Sky Listener
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
AllowNoIcons=yes
DisableReadyPage=no
DisableReadyMemo=no
DisableFinishedPage=yes
WizardStyle=modern
OutputBaseFilename=Sky-Listener-Setup-x64
SetupIconFile={#Stage}\sky.ico
UninstallDisplayIcon={app}\sky.ico
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupLogging=no
VersionInfoVersion=1.1.0.0
VersionInfoDescription=Instalador do Sky Listener
[Languages]
Name: "ptBR"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
[Messages]
ReadyLabel1=Sky Listener para Windows
ReadyLabel2b=Clique em Instalar para começar.
FinishedLabel=Sky Listener instalado.
[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Sky Listener"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\listener.py"" --authorize"; WorkingDir: "{app}"; IconFilename: "{app}\sky.ico"
Name: "{userstartup}\Sky Listener (instalado)"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\listener.py"" --authorize"; WorkingDir: "{app}"; IconFilename: "{app}\sky.ico"; Check: WantsStartup
[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\listener.py"" --authorize"; WorkingDir: "{app}"; Flags: nowait skipifsilent
[Code]
var StartBox: TNewCheckBox;

procedure InitializeWizard;
begin
  StartBox := TNewCheckBox.Create(WizardForm);
  StartBox.Parent := WizardForm.ReadyPage;
  StartBox.SetBounds(WizardForm.ReadyMemo.Left, WizardForm.ReadyMemo.Top + WizardForm.ReadyMemo.Height - ScaleY(23), WizardForm.ReadyMemo.Width, ScaleY(21));
  WizardForm.ReadyMemo.Height := WizardForm.ReadyMemo.Height - ScaleY(30);
  StartBox.Caption := 'Iniciar o Sky Listener ao entrar no Windows';
  StartBox.Checked := FileExists(ExpandConstant('{userstartup}\Sky Listener (instalado).lnk'));
end;

function WantsStartup: Boolean;
begin
  Result := StartBox.Checked and not WizardSilent;
end;

function UpdateReadyMemo(Space, NewLine, UserInfo, DirInfo, TypeInfo, ComponentsInfo, GroupInfo, TasksInfo: String): String;
begin
  Result := 'O reconhecimento de voz, o modelo em português e o Python já estão incluídos.' + NewLine + NewLine +
     'O Listener abrirá na bandeja e usará o microfone padrão. Clique no ícone para pausar.' + NewLine + NewLine +
     'O Windows poderá pedir autorização para controlar o Skydive. Você pode recusar e usar Ctrl+D manualmente.' + NewLine + NewLine +
     'Após instalar, diga “Bom dia, Sky!”. Para se despedir, diga “Tchau, Sky!”.';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\listener.py')) and CheckForMutexes('Local\SkyListenerWakePT') then
    Result := 'Feche o Sky Listener pelo ícone da bandeja em Configurações > Sair e tente novamente.';
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  if (not UninstallSilent) and CheckForMutexes('Local\SkyListenerWakePT') then begin
    MsgBox('Feche o Sky Listener em Configurações > Sair antes de desinstalar.', mbInformation, MB_OK);
    Result := False;
  end;
end;

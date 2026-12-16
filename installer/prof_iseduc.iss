#define MyAppName "prof_iseduc"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "prof_iseduc"
#define MyAppExeName "prof_iseduc.exe"

[Setup]
AppId={{8E7A3C65-4F42-4F2E-9C35-2E8C3E7A1001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableDirPage=no
DisableProgramGroupPage=no
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=prof_iseduc_setup
SetupIconFile=..\assets\prof_iseduc.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na &Área de Trabalho"; GroupDescription: "Atalhos:"
Name: "startmenuicon"; Description: "Criar atalho no Menu &Iniciar"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\prof_iseduc\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
; Dados do professor ficam em Documentos\prof_iseduc (fora da pasta do programa).
Name: "{userdocs}\prof_iseduc"; Flags: uninsneveruninstall
Name: "{userdocs}\prof_iseduc\data"; Flags: uninsneveruninstall
Name: "{userdocs}\prof_iseduc\workspaces"; Flags: uninsneveruninstall
Name: "{userdocs}\prof_iseduc\backups"; Flags: uninsneveruninstall
Name: "{userdocs}\prof_iseduc\troca_sysava"; Flags: uninsneveruninstall
Name: "{userdocs}\prof_iseduc\artifacts"; Flags: uninsneveruninstall

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startmenuicon
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent

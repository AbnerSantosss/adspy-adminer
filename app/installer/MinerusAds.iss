; Assistente de instalação do Minerus Ads (Inno Setup 6.7).
; Gerado pelo build.ps1:  ISCC.exe /DVersao=2026.11.30.1700 /DVersaoTexto="..." MinerusAds.iss
; Saída: dist\MinerusAds-Setup.exe
;
; O que faz:
;  1. copia o MinerusAds.exe (instalador + abridor, feito com PyInstaller) para a pasta do app;
;  2. roda esse .exe escondido, em modo assistente (--progresso), e mostra o andamento numa página
;     própria: WSL 2, Docker Desktop, cópia do app, build das imagens, banco, modelo de transcrição;
;  3. se o WSL ou o Docker pedirem reinício, oferece reiniciar (o app continua sozinho no login);
;  4. cria os atalhos e, no fim, abre o app no navegador.
; A desinstalação desliga os contêineres e remove só os atalhos e o .exe: o banco, o .env e as
; fichas ficam na pasta, para uma reinstalação achar tudo.

#ifndef Versao
  #define Versao "1.0.0.0"
#endif
#ifndef VersaoTexto
  #define VersaoTexto Versao
#endif
; /DTeste gera uma variante só para testar o assistente nesta máquina: roda o .exe com --sem-subir,
; não cria atalhos nem desinstalador e não mexe nos contêineres.
#ifdef Teste
  #define ExtraParam " --sem-subir"
#else
  #define ExtraParam ""
#endif

[Setup]
AppId={{6B0C2B7E-5D0B-4E7C-9C4A-4D2F0B9A1E61}
AppName=Minerus Ads
AppVersion={#VersaoTexto}
AppVerName=Minerus Ads
VersionInfoVersion={#Versao}
AppPublisher=Minerus Ads (uso próprio)
DefaultDirName={code:PastaPadrao}
DisableDirPage=yes
DisableProgramGroupPage=yes
DefaultGroupName=Minerus Ads
PrivilegesRequired=lowest
WizardStyle=modern
WizardImageFile=arte\painel-0.bmp,arte\painel-1.bmp,arte\painel-2.bmp,arte\painel-3.bmp,arte\painel-4.bmp
WizardSmallImageFile=arte\cabecalho-0.bmp,arte\cabecalho-1.bmp,arte\cabecalho-2.bmp,arte\cabecalho-3.bmp,arte\cabecalho-4.bmp
WizardImageStretch=no
WizardImageBackColor=$120E04
SetupIconFile=arte\minerus-instalador.ico
UninstallDisplayIcon={app}\minerus-ads.ico
UninstallDisplayName=Minerus Ads
OutputDir=dist
#ifdef Teste
OutputBaseFilename=MinerusAds-Setup-TESTE
Uninstallable=no
#else
OutputBaseFilename=MinerusAds-Setup
#endif
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
CloseApplications=no
RestartIfNeededByRun=no

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
ptbr.WelcomeLabel1=Bem-vindo ao Minerus Ads
ptbr.WelcomeLabel2=Este assistente prepara este computador para rodar o Minerus Ads localmente.%n%nEle confere e instala o que faltar: WSL 2, Docker Desktop, as imagens do app (uns 2 GB), o banco de dados e o modelo de transcrição de vídeo. Na primeira vez leva de 15 a 40 minutos, conforme a internet.%n%nDeixe o computador ligado e conectado. Se o Windows pedir permissão de administrador, aceite.
ptbr.FinishedHeadingLabel=Minerus Ads instalado
ptbr.ReadyLabel2a=Clique em Instalar. O assistente vai baixar e preparar tudo; você acompanha cada passo na próxima tela.

[Files]
Source: "dist\MinerusAds.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\icone\minerus-ads.ico"; DestDir: "{app}"; Flags: ignoreversion

#ifndef Teste
[Icons]
Name: "{autodesktop}\Minerus Ads"; Filename: "{app}\MinerusAds.exe"; WorkingDir: "{app}"; IconFilename: "{app}\minerus-ads.ico"; Comment: "Abre o Minerus Ads (liga o Docker, sobe o app e abre o navegador)"
Name: "{autoprograms}\Minerus Ads\Minerus Ads"; Filename: "{app}\MinerusAds.exe"; WorkingDir: "{app}"; IconFilename: "{app}\minerus-ads.ico"
Name: "{autoprograms}\Minerus Ads\Fechar o Minerus Ads"; Filename: "{app}\MinerusAds.exe"; Parameters: "--fechar"; WorkingDir: "{app}"; IconFilename: "{app}\minerus-ads.ico"; Comment: "Desliga os contêineres do app (os dados ficam guardados)"
Name: "{autoprograms}\Minerus Ads\Pasta do Minerus Ads"; Filename: "{app}"
Name: "{autoprograms}\Minerus Ads\Desinstalar o Minerus Ads"; Filename: "{uninstallexe}"
#endif

[Run]
Filename: "http://127.0.0.1:8000"; Description: "Abrir o Minerus Ads agora"; Flags: postinstall shellexec nowait skipifsilent; Check: InstalouTudo
Filename: "{app}\MinerusAds.exe"; WorkingDir: "{app}"; Description: "Tentar de novo agora (abre a janela do instalador com os detalhes)"; Flags: postinstall nowait skipifsilent unchecked; Check: DeuErro

#ifndef Teste
[UninstallRun]
Filename: "{app}\MinerusAds.exe"; Parameters: "--fechar --silencioso"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "FecharMinerus"
#endif

[Code]
const
  CODIGO_REINICIAR = 3010;

var
  PaginaProgresso: TOutputProgressWizardPage;
  EstadoFinal: String;     { ok | erro | reiniciar }
  DetalheFinal: String;

function PastaPadrao(Param: String): String;
var
  Antiga, Nova: String;
begin
  Antiga := ExpandConstant('{%USERPROFILE}\AdminerAbner');
  Nova := ExpandConstant('{%USERPROFILE}\MinerusAds');
  { Instalação feita com o nome antigo do app: lá estão o .env (senha do banco) e os dados. }
  if DirExists(Antiga) and not DirExists(Nova) then
    Result := Antiga
  else
    Result := Nova;
end;

function InstalouTudo: Boolean;
begin
  Result := EstadoFinal = 'ok';
end;

function DeuErro: Boolean;
begin
  Result := EstadoFinal = 'erro';
end;

function NeedRestart: Boolean;
begin
  Result := EstadoFinal = 'reiniciar';
end;

procedure InitializeWizard;
begin
  EstadoFinal := '';
  PaginaProgresso := CreateOutputProgressPage('Preparando o Minerus Ads',
    'Baixando e instalando o que o app precisa. Não desligue o computador.');
end;

{ Lê o arquivo de progresso gravado pelo MinerusAds.exe:
  linha 1 estado, 2 passo, 3 total, 4 título, 5 detalhe. }
function LerProgresso(Arquivo: String; var Estado, Titulo, Detalhe: String;
  var Passo, Total: Integer): Boolean;
var
  Linhas: TArrayOfString;
begin
  Result := False;
  if not FileExists(Arquivo) then exit;
  if not LoadStringsFromFile(Arquivo, Linhas) then exit;
  if GetArrayLength(Linhas) < 5 then exit;
  Estado := Trim(Linhas[0]);
  Passo := StrToIntDef(Trim(Linhas[1]), 0);
  Total := StrToIntDef(Trim(Linhas[2]), 7);
  if Total < 1 then Total := 7;
  Titulo := Trim(Linhas[3]);
  Detalhe := Trim(Linhas[4]);
  Result := True;
end;

procedure RodarInstalacao;
var
  Exe, Progresso, Fim, Parametros, Estado, Titulo, Detalhe, TextoFim: String;
  Passo, Total, Codigo, Posicao: Integer;
  Inicio: Integer;
  Linhas: TArrayOfString;
begin
  Exe := ExpandConstant('{app}\MinerusAds.exe');
  Progresso := ExpandConstant('{tmp}\progresso.txt');
  Fim := ExpandConstant('{tmp}\fim.txt');
  DeleteFile(Progresso);
  DeleteFile(Fim);

  { O cmd guarda o código de saída do .exe em fim.txt: assim o assistente sabe que ele terminou e como. }
  Parametros := '/c ""' + Exe + '" --progresso "' + Progresso + '"{#ExtraParam} & call echo %^errorlevel% > "' + Fim + '""';

  PaginaProgresso.SetText('Começando...', '');
  PaginaProgresso.SetProgress(0, 700);
  PaginaProgresso.Show;
  try
    if not Exec(ExpandConstant('{cmd}'), Parametros, ExpandConstant('{app}'), SW_HIDE, ewNoWait, Codigo) then
    begin
      EstadoFinal := 'erro';
      DetalheFinal := 'Não consegui iniciar o MinerusAds.exe: ' + SysErrorMessage(Codigo);
      exit;
    end;

    Inicio := 0;
    while not FileExists(Fim) do
    begin
      if LerProgresso(Progresso, Estado, Titulo, Detalhe, Passo, Total) then
      begin
        Posicao := (Passo - 1) * 100 + 50;
        if Posicao < 0 then Posicao := 0;
        PaginaProgresso.SetText(Format('Passo %d de %d: %s', [Passo, Total, Titulo]), Detalhe);
        PaginaProgresso.SetProgress(Posicao, Total * 100);
      end;
      Sleep(400);
      Inicio := Inicio + 1;
    end;
    Sleep(300);

    Codigo := -1;
    if LoadStringsFromFile(Fim, Linhas) and (GetArrayLength(Linhas) > 0) then
      Codigo := StrToIntDef(Trim(Linhas[0]), -1);
    Estado := '';
    Detalhe := '';
    LerProgresso(Progresso, Estado, Titulo, Detalhe, Passo, Total);

    if Codigo = 0 then
    begin
      EstadoFinal := 'ok';
      PaginaProgresso.SetProgress(700, 700);
    end
    else if Codigo = CODIGO_REINICIAR then
      EstadoFinal := 'reiniciar'
    else
    begin
      EstadoFinal := 'erro';
      DetalheFinal := Detalhe;
      if DetalheFinal = '' then
        DetalheFinal := Format('O instalador terminou com o código %d.', [Codigo]);
    end;
  finally
    PaginaProgresso.Hide;
  end;

  if EstadoFinal = 'erro' then
  begin
    TextoFim := 'A preparação parou com um erro:' + #13#10#13#10 + DetalheFinal + #13#10#13#10 +
      'O registro completo está em:' + #13#10 + ExpandConstant('{app}\instalacao.log') + #13#10#13#10 +
      'Depois de resolver, abra o atalho Minerus Ads: ele continua de onde parou.';
    SuppressibleMsgBox(TextoFim, mbError, MB_OK, IDOK);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    RodarInstalacao;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    if EstadoFinal = 'ok' then
      WizardForm.FinishedLabel.Caption :=
        'Tudo pronto. O Minerus Ads está rodando neste computador em http://127.0.0.1:8000.' + #13#10#13#10 +
        'Para abrir nos próximos dias, use o atalho Minerus Ads na área de trabalho: ele liga o Docker, ' +
        'sobe o app e abre o navegador. A coleta roda sozinha das 08:00 às 23:00 com o PC ligado.' + #13#10#13#10 +
        'Para desligar, use "Fechar o Minerus Ads" no Menu Iniciar.'
    else if EstadoFinal = 'reiniciar' then
      WizardForm.FinishedLabel.Caption :=
        'Falta reiniciar o computador para terminar (o Windows acabou de instalar o WSL 2 ou o Docker).' + #13#10#13#10 +
        'Depois do reinício, ao entrar no Windows, a instalação continua sozinha numa janela preta. ' +
        'Se não abrir, use o atalho Minerus Ads na área de trabalho.'
    else
      WizardForm.FinishedLabel.Caption :=
        'Os arquivos foram instalados, mas a preparação não terminou:' + #13#10 + DetalheFinal + #13#10#13#10 +
        'Registro: ' + ExpandConstant('{app}\instalacao.log') + #13#10#13#10 +
        'Depois de resolver, abra o atalho Minerus Ads: ele continua de onde parou.';
  end;
end;

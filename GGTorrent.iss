#ifndef Payload
  #define Payload "dist-next\GGTorrent"
#endif
#define Version GetStringFileInfo(Payload + "\GGTorrent.exe", "ProductVersion")
#define WinVersion GetVersionNumbersString(Payload + "\GGTorrent.exe")
#ifdef Verify
  #define Id "GGTorrentLocalInstallerTestQA"
  #define Base "Software\GGTorrentLocalInstallerTestQA\"
  #define Out "build\wizard-test"
#else
  #define Id "GGTorrent"
  #define Base "Software\"
  #define Out "release"
#endif
[Setup]
AppId={#Id}
AppName=GGTorrent
AppVersion={#Version}
AppVerName=GGTorrent {#Version}
DefaultDirName={localappdata}\Programs\{#Id}
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ShowLanguageDialog=auto
WizardStyle=modern windows11 hidebevels
WizardBackColor=$FFFFFF
DisableWelcomePage=yes
DisableReadyPage=yes
OutputDir={#Out}
OutputBaseFilename=GGTorrent-Setup-{#Version}-x64
VersionInfoVersion={#WinVersion}
VersionInfoProductName=GGTorrent
SetupIconFile=assets\installer\Captain.ico
UninstallDisplayIcon={app}\GGTorrent.exe
Compression=lzma2/fast
SolidCompression=yes
ChangesAssociations=yes
CloseApplications=no
RestartApplications=no
AllowNoIcons=yes
#ifdef Verify
CreateUninstallRegKey=no
#endif

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
en.WelcomeLabel1=Install GGTorrent
en.WelcomeLabel2=Set up GGTorrent for your Windows account.
en.FinishedHeadingLabel=GGTorrent is installed
en.FinishedLabel=Opening a torrent displays the download options. Downloaded files are never launched automatically.
en.FinishedLabelNoIcons=Opening a torrent displays the download options. Downloaded files are never launched automatically.
ru.ButtonBack=&Назад
ru.ButtonNext=&Далее
ru.ButtonFinish=&Готово
ru.ClickFinish=Нажмите «Готово», чтобы закрыть мастер.
ru.ButtonWizardBrowse=&Обзор…
ru.WelcomeLabel1=Установка GGTorrent
ru.WelcomeLabel2=Настройте клиент для своей учётной записи Windows.
ru.WizardSelectDir=Папка установки
ru.SelectDirDesc=Выберите, где будут храниться файлы программы.
ru.DiskSpaceMBLabel=Потребуется [mb] МБ
ru.DiskSpaceGBLabel=Потребуется [gb] ГБ
ru.WizardSelectTasks=Ярлыки и ссылки
ru.SelectTasksLabel2=Выберите нужные ярлыки и способы открытия.
ru.WizardReady=Проверьте настройки
ru.WizardInstalling=Установка GGTorrent
ru.FinishedHeadingLabel=GGTorrent установлен
ru.FinishedLabel=При открытии торрента появится окно добавления задачи. Скачанные файлы не запускаются автоматически.
ru.FinishedLabelNoIcons=При открытии торрента появится окно добавления задачи. Скачанные файлы не запускаются автоматически.
ru.ExitSetupTitle=Прервать установку?
ru.ExitSetupMessage=Мастер остановит установку GGTorrent. Вы сможете запустить её снова позже.%n%nВыйти из мастера?

[Tasks]
Name: "desktop"; Description: "{cm:Label0}"; GroupDescription: "{cm:Label1}"
Name: "startmenu"; Description: "{cm:Label2}"; GroupDescription: "{cm:Label1}"
Name: "torrent"; Description: "{cm:Label3}"; GroupDescription: "{cm:Label4}"
Name: "magnet"; Description: "{cm:Label5}"; GroupDescription: "{cm:Label4}"

[Files]
Source: "assets\installer\haven.png"; Flags: dontcopy noencryption
Source: "assets\installer\folder.png"; Flags: dontcopy noencryption
Source: "assets\installer\link.png"; Flags: dontcopy noencryption
Source: "assets\installer\shield.png"; Flags: dontcopy noencryption
Source: "assets\installer\check.png"; Flags: dontcopy noencryption
Source: "assets\installer\download.png"; Flags: dontcopy noencryption

Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
#ifndef Verify
Name: "{userprograms}\GGTorrent"; Filename: "{app}\GGTorrent.exe"; Tasks: startmenu
Name: "{userdesktop}\GGTorrent"; Filename: "{app}\GGTorrent.exe"; Tasks: desktop
#endif

[Registry]
#ifdef Verify
Root: HKCU; Subkey: "Software\GGTorrentLocalInstallerTestQA"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#Base}Classes"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#Base}Classes\.torrent"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#Base}RegisteredApplications"; Flags: uninsdeletekeyifempty
#endif
Root: HKCU; Subkey: "{#Base}GGTorrent"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#Base}GGTorrent\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "GGTorrent"; Flags: uninsdeletekey; Tasks: torrent or magnet
Root: HKCU; Subkey: "{#Base}GGTorrent\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{cm:Label6}"; Tasks: torrent or magnet
Root: HKCU; Subkey: "{#Base}GGTorrent\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\GGTorrent.exe"",0"; Tasks: torrent or magnet
Root: HKCU; Subkey: "{#Base}RegisteredApplications"; ValueType: string; ValueName: "GGTorrent"; ValueData: "{#Base}GGTorrent\Capabilities"; Flags: uninsdeletevalue; Tasks: torrent or magnet
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Torrent"; ValueType: string; ValueData: "{cm:Label7}"; Flags: uninsdeletekey; Tasks: torrent
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Torrent\DefaultIcon"; ValueType: string; ValueData: """{app}\GGTorrent.exe"",0"; Tasks: torrent
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Torrent\shell\open\command"; ValueType: string; ValueData: """{app}\GGTorrent.exe"" ""%1"""; Tasks: torrent
Root: HKCU; Subkey: "{#Base}GGTorrent\Capabilities\FileAssociations"; ValueType: string; ValueName: ".torrent"; ValueData: "GGTorrent.Torrent"; Tasks: torrent
Root: HKCU; Subkey: "{#Base}Classes\.torrent\OpenWithProgids"; ValueType: binary; ValueName: "GGTorrent.Torrent"; ValueData: ""; Flags: uninsdeletevalue uninsdeletekeyifempty; Tasks: torrent
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Magnet"; ValueType: string; ValueData: "URL:Magnet GGTorrent"; Flags: uninsdeletekey; Tasks: magnet
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Magnet"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""; Tasks: magnet
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Magnet\DefaultIcon"; ValueType: string; ValueData: """{app}\GGTorrent.exe"",0"; Tasks: magnet
Root: HKCU; Subkey: "{#Base}Classes\GGTorrent.Magnet\shell\open\command"; ValueType: string; ValueData: """{app}\GGTorrent.exe"" ""%1"""; Tasks: magnet
Root: HKCU; Subkey: "{#Base}GGTorrent\Capabilities\URLAssociations"; ValueType: string; ValueName: "magnet"; ValueData: "GGTorrent.Magnet"; Tasks: magnet
#ifdef Verify
Root: HKCU; Subkey: "{#Base}RegisteredApplications"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#Base}Classes\.torrent"; Flags: uninsdeletekeyifempty
#endif

[Run]
#ifndef Verify
Filename: "{app}\GGTorrent.exe"; Description: "{cm:Label8}"; Flags: postinstall nowait skipifsilent
Filename: "{code:DefaultsPage}"; Description: "{cm:Label9}"; Flags: postinstall shellexec nowait skipifsilent; Tasks: torrent or magnet
#endif

[CustomMessages]
en.VCRequired=Microsoft Visual C++ 2015–2022 x64 Runtime 14.44 or later is required. Open the Microsoft download page? Install it and restart setup.
ru.VCRequired=Требуется Microsoft Visual C++ 2015–2022 x64 версии 14.44 или новее. Открыть страницу Microsoft? Установите компонент и снова запустите мастер.
en.Label0=Desktop
ru.Label0=На рабочем столе
en.Label1=Create shortcuts
ru.Label1=Создать ярлыки
en.Label2=Start menu
ru.Label2=В меню «Пуск»
en.Label3=.torrent files
ru.Label3=Файлы .torrent
en.Label4=Open with GGTorrent
ru.Label4=Открывать в GGTorrent
en.Label5=Magnet links
ru.Label5=Ссылки magnet:
en.Label6=BitTorrent client for Windows
ru.Label6=Клиент BitTorrent для Windows
en.Label7=GGTorrent torrent
ru.Label7=Торрент GGTorrent
en.Label8=Launch GGTorrent
ru.Label8=Запустить GGTorrent
en.Label9=Set defaults in Windows Settings
ru.Label9=Выбрать GGTorrent в параметрах Windows
en.Label10=Close GGTorrent and try updating again.
ru.Label10=Закройте GGTorrent и повторите обновление.
en.Label11=Program files will be installed here. Choose a download folder in the app.
ru.Label11=Здесь будут храниться файлы программы. Папку для загрузок можно выбрать в клиенте.
en.Label12=&Installation folder
ru.Label12=&Папка установки
en.Label13=Magnet links
ru.Label13=Ссылки magnet
en.Label14=If Windows asks for confirmation, choose GGTorrent in Default apps.
ru.Label14=Если Windows попросит подтвердить выбор, укажите GGTorrent в приложениях по умолчанию.
en.Label15=Your settings and downloads are kept when updating.
ru.Label15=Настройки и список загрузок сохранятся при обновлении.
en.Label16=Version {#Version}
ru.Label16=Версия {#Version}
en.Label17=Install GGTorrent
ru.Label17=Установка GGTorrent
en.Label18=&Install
ru.Label18=&Установить
en.Label19=Preparing to install
ru.Label19=Подготовка к установке
en.Label20=GGTorrent is installed
ru.Label20=GGTorrent установлен
en.Label21=Restart required
ru.Label21=Требуется перезагрузка
en.Label22=To use GGTorrent for these file types, confirm the defaults in Windows Settings.
ru.Label22=Чтобы открывать выбранные типы в GGTorrent, подтвердите выбор в параметрах Windows.
en.Label23=Drop a .torrent file into the app or use the Magnet button to add a link.
ru.Label23=Перетащите файл .torrent в окно клиента или добавьте magnet-ссылку через кнопку Magnet.
en.Label24=Test mode. Shortcuts and default apps were left unchanged.
ru.Label24=Тестовый режим. Ярлыки и приложения по умолчанию остались без изменений.

[Code]
function OpenProcess(Access: Cardinal; Inherit: Boolean; Id: Cardinal): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function WaitForSingleObject(Handle: THandle; Timeout: Cardinal): Cardinal;
  external 'WaitForSingleObject@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';
function RuntimeReady: Boolean;
var High, Low: Cardinal;
begin
  Result := GetVersionNumbers(ExpandConstant('{sys}\vcruntime140.dll'), High, Low);
  if not Result then Exit;
  Result := (High >= ((14 shl 16) + 44)) and
    FileExists(ExpandConstant('{sys}\vcruntime140_1.dll')) and
    FileExists(ExpandConstant('{sys}\msvcp140.dll')) and
    FileExists(ExpandConstant('{sys}\msvcp140_1.dll')) and
    FileExists(ExpandConstant('{sys}\msvcp140_2.dll'));
end;

function InitializeSetup: Boolean;
var Code: Integer;
begin
  Result := RuntimeReady;
  if not Result then begin
    Log(CustomMessage('VCRequired'));
    if not WizardSilent then
      if MsgBox(CustomMessage('VCRequired'), mbConfirmation, MB_YESNO) = IDYES then
        ShellExec('open', 'https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist', '', '', SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  pid: Integer;
  h: THandle;
begin
  Result := '';
  pid := StrToIntDef(ExpandConstant('{param:GGWAIT|0}'), 0);
  if pid > 0 then begin
    h := OpenProcess($00100000, False, pid);
    if h <> 0 then begin
      if WaitForSingleObject(h, 30000) <> 0 then
        Result := CustomMessage('Label10');
      CloseHandle(h);
    end;
  end;
end;
function DefaultsPage(Param: String): String;
begin
  Result := 'ms-settings:defaultapps';
  if GetWindowsVersion >= $0A0055F0 then
    Result := Result + '?registeredAppUser=GGTorrent';
end;

const
  Ink = $221E18;
  Dim = $675A50;
  Jade = $517600;
  Mist = $E3EAE6;
  BodyWidth = 448;
var
  Artwork: TPanel;
  Heading, PercentLabel, FinishNote: TNewStaticText;
  PathReadout: TNewMemo;
  ChoicesLoaded: Boolean;
  PreviousChange: TNotifyEvent;
  DesktopChoice, StartChoice, TorrentChoice, MagnetChoice: TNewCheckBox;

function U(N: Integer): Integer;
begin
  Result := (N * WizardForm.Font.PixelsPerInch + 48) div 96;
end;

procedure Place(C: TControl; X,Y,W,H: Integer);
begin
  C.SetBounds(U(X), U(Y), U(X+W)-U(X), U(Y+H)-U(Y));
end;

procedure Face(F: TFont; Px: Integer; Tone: TColor; Strong: Boolean);
begin
  if Strong then F.Name := 'Segoe UI Semibold' else F.Name := 'Segoe UI';
  F.Style := [];
  F.Height := -U(Px);
  F.Color := Tone;
end;

function TextAt(Host: TWinControl; S: String; X,Y,W,H,Px: Integer; Tone: TColor; Strong: Boolean): TNewStaticText;
begin
  Result := TNewStaticText.Create(WizardForm);
  Result.Parent := Host;
  Result.AutoSize := False;
  Result.WordWrap := True;
  Result.ShowAccelChar := False;
  Result.Caption := S;
  Result.StyleElements := [];
  Result.Color := clWhite;
  Face(Result.Font,Px,Tone,Strong);
  Place(Result,X,Y,W,H);
end;

function Rule(Host: TWinControl; X,Y,W,H: Integer): TPanel;
begin
  Result := TPanel.Create(WizardForm);
  Result.Parent := Host;
  Result.StyleElements := [];
  Result.ParentBackground := False;
  Result.BevelOuter := bvNone;
  Result.Color := Mist;
  Place(Result,X,Y,W,H);
end;

procedure Art(Host: TWinControl; Name: String; X,Y,W,H: Integer);
var
  Pic: TBitmapImage;
begin
  ExtractTemporaryFile(Name+'.png');
  Pic := TBitmapImage.Create(WizardForm);
  Pic.Parent := Host;
  Pic.AutoSize := False;
  Pic.Stretch := True;
  Pic.BackColor := clWhite;
  Pic.PngImage.LoadFromFile(ExpandConstant('{tmp}\')+Name+'.png');
  Place(Pic,X,Y,W,H);
end;

procedure Brand(S: String; Y,Px: Integer; Strong: Boolean);
var L: TLabel;
begin
  L := TLabel.Create(WizardForm);
  L.Parent := Artwork;
  L.AutoSize := False;
  L.Transparent := True;
  L.Alignment := taCenter;
  L.Caption := S;
  L.StyleElements := [];
  Face(L.Font,Px,$394010,Strong);
  Place(L,0,Y,240,Px+12);
end;

function OptionBox(S: String; X,Y: Integer): TNewCheckBox;
begin
  Result := TNewCheckBox.Create(WizardForm);
  Result.Parent := WizardForm.SelectDirPage;
  Result.Caption := S;
  Result.StyleElements := [];
  Result.Color := clWhite;
  Face(Result.Font,15,Ink,False);
  Place(Result,X,Y,211,30);
end;

procedure RefreshPath;
var Measure: TBitmap;
begin
  Measure := TBitmap.Create;
  try
    Face(Measure.Canvas.Font,14,Ink,False);
    if Measure.Canvas.TextWidth(WizardForm.DirEdit.Text) > WizardForm.DirEdit.Width-U(5) then
      PathReadout.Text := WizardForm.DirEdit.Text
    else PathReadout.Text := CustomMessage('Label11');
    PathReadout.SelStart := 0;
  finally
    Measure.Free;
  end;
end;

procedure UpdateDir(Sender: TObject);
begin
  if PreviousChange <> nil then PreviousChange(Sender);
  RefreshPath;
end;

#include "installer-buttons.iss"

procedure LayoutPages;
var Note: TNewStaticText;
begin
  with WizardForm do begin
    SelectDirBitmapImage.Hide;
    SelectDirLabel.Hide;
    SelectDirBrowseLabel.Hide;
    Note := TextAt(SelectDirPage,CustomMessage('Label12'),0,3,200,25,16,Ink,True);
    Note.ShowAccelChar := True;
    Note.FocusControl := DirEdit;
    DiskSpaceLabel.AutoSize := False;
    DiskSpaceLabel.StyleElements := [];
    DiskSpaceLabel.Color := clWhite;
    DiskSpaceLabel.Alignment := taRightJustify;
    Face(DiskSpaceLabel.Font,13,Dim,False);
    Place(DiskSpaceLabel,193,5,255,25);
    Face(DirEdit.Font,14,Ink,False);
    Rule(SelectDirPage,0,35,342,36).Color := $F7F6F4;
    DirEdit.StyleElements := [];
    DirEdit.Color := $F7F6F4;
    DirEdit.BorderStyle := bsNone;
    DirEdit.AutoSize := False;
    Place(DirEdit,10,43,323,24);
    DirEdit.BringToFront;
    Face(DirBrowseButton.Font,14,Ink,False);
    Place(DirBrowseButton,350,34,98,39);
    PathReadout := TNewMemo.Create(WizardForm);
    PathReadout.Parent := SelectDirPage;
    PathReadout.ReadOnly := True;
    PathReadout.TabStop := False;
    PathReadout.WordWrap := True;
    PathReadout.BorderStyle := bsNone;
    PathReadout.StyleElements := [];
    PathReadout.Color := clWhite;
    Face(PathReadout.Font,13,Dim,False);
    Place(PathReadout,0,79,BodyWidth,68);
    PreviousChange := DirEdit.OnChange;
    DirEdit.OnChange := @UpdateDir;
    Rule(SelectDirPage,0,150,BodyWidth,1);
    TextAt(SelectDirPage,CustomMessage('Label1'),0,167,210,24,16,Ink,True);
    TextAt(SelectDirPage,CustomMessage('Label4'),230,167,218,24,16,Ink,True);
    DesktopChoice := OptionBox(CustomMessage('Label0'),0,198);
    StartChoice := OptionBox(CustomMessage('Label2'),0,231);
    TorrentChoice := OptionBox(CustomMessage('Label3'),230,198);
    MagnetChoice := OptionBox(CustomMessage('Label13'),230,231);
    TextAt(SelectDirPage,CustomMessage('Label14'),0,275,BodyWidth,44,14,Dim,False);

    Art(InstallingPage,'download',0,41,44,44);
    StatusLabel.AutoSize := False;
    StatusLabel.StyleElements := [];
    StatusLabel.Color := clWhite;
    Face(StatusLabel.Font,16,Ink,True);
    Place(StatusLabel,60,48,302,42);
    PercentLabel := TextAt(InstallingPage,'0 %',364,40,84,38,25,Jade,True);
    PercentLabel.Alignment := taRightJustify;
    Place(ProgressGauge,0,109,BodyWidth,14);
    FilenameLabel.AutoSize := False;
    FilenameLabel.StyleElements := [];
    FilenameLabel.Color := clWhite;
    Face(FilenameLabel.Font,13,Dim,False);
    Place(FilenameLabel,0,141,BodyWidth,53);
    TextAt(InstallingPage,CustomMessage('Label15'),0,215,BodyWidth,54,15,Dim,False);

    WizardBitmapImage2.Hide;
    FinishedHeadingLabel.Hide;
    Art(FinishedPage,'check',0,5,50,50);
    FinishedLabel.AutoSize := False;
    FinishedLabel.WordWrap := True;
    FinishedLabel.StyleElements := [];
    FinishedLabel.Color := clWhite;
    Face(FinishedLabel.Font,15,Ink,False);
    Place(FinishedLabel,66,0,382,92);
    RunList.BorderStyle := bsNone;
    Face(RunList.Font,15,Ink,False);
    RunList.MinItemHeight := U(36);
    Place(RunList,0,105,BodyWidth,97);
    Place(YesRadio,0,100,BodyWidth,36);
    Place(NoRadio,0,143,BodyWidth,36);
    Rule(FinishedPage,0,210,BodyWidth,1);
    FinishNote := TextAt(FinishedPage,'',0,226,BodyWidth,55,14,Dim,False);
  end;
end;

procedure InitializeWizard;
begin
  with WizardForm do begin
    ClientWidth := U(760);
    ClientHeight := U(456);
    Color := clWhite;
    Bevel.Hide;
    Bevel1.Hide;
    MainPanel.Hide;
    Place(OuterNotebook,276,78,BodyWidth,320);
    Place(InnerNotebook,0,0,BodyWidth,320);
    Artwork := Rule(WizardForm,0,0,240,456);
    Artwork.Color := $EFF8E2;
    Art(Artwork,'haven',0,0,240,456);
    Brand('GGTorrent',97,25,True);
    Brand(CustomMessage('Label16'),130,13,False);
    Heading := TextAt(WizardForm,'',276,26,BodyWidth,44,28,Ink,True);
    Rule(WizardForm,276,398,BodyWidth,1);
    Face(NextButton.Font,15,Ink,True);
    Face(BackButton.Font,14,Ink,False);
    Face(CancelButton.Font,14,Ink,False);
    Place(CancelButton,276,406,96,42);
    Place(BackButton,456,406,104,42);
    Place(NextButton,570,406,154,42);
  end;
  LayoutPages;
  StyleWizardButtons;
end;

function TaskPreset(Name, List: String; Fallback: Boolean): Boolean;
begin
  List := ','+Lowercase(List)+',';
  Result := Fallback;
  if (Pos(','+Name+',',List)>0) or (Pos(',*'+Name+',',List)>0) then Result := True;
  if Pos(',!'+Name+',',List)>0 then Result := False;
end;

procedure LoadChoices;
var Saved, Config, Tasks, Overrides: String;
begin
  Saved := 'desktop,startmenu,torrent,magnet';
  if RegQueryStringValue(HKCU,
      'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#Id}_is1',
      'Inno Setup: Selected Tasks',Tasks) then Saved := Tasks;
  Config := ExpandConstant('{param:LOADINF|}');
  if Config <> '' then Saved := GetIniString('Setup','Tasks',Saved,Config);
  Saved := ExpandConstant('{param:TASKS|'+Saved+'}');
  Overrides := ExpandConstant('{param:MERGETASKS|}');
  DesktopChoice.Checked := TaskPreset('desktop',Overrides,TaskPreset('desktop',Saved,False));
  StartChoice.Checked := TaskPreset('startmenu',Overrides,TaskPreset('startmenu',Saved,False));
  TorrentChoice.Checked := TaskPreset('torrent',Overrides,TaskPreset('torrent',Saved,False));
  MagnetChoice.Checked := TaskPreset('magnet',Overrides,TaskPreset('magnet',Saved,False));
end;

function Selection(C: TNewCheckBox; Name: String): String;
begin
  Result := Name;
  if not C.Checked then Result := '!'+Name;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := PageID = wpSelectTasks;
  if Result and not WizardSilent then
    WizardSelectTasks(Selection(DesktopChoice,'desktop')+','+
      Selection(StartChoice,'startmenu')+','+Selection(TorrentChoice,'torrent')+','+
      Selection(MagnetChoice,'magnet'));
end;


procedure CurPageChanged(Page: Integer);
begin
  with WizardForm do begin
    case Page of
      wpSelectDir: begin
        Heading.Caption := CustomMessage('Label17');
        NextButton.Caption := CustomMessage('Label18');
        if not ChoicesLoaded then begin
          LoadChoices;
          ChoicesLoaded := True;
        end;
        WizardForm.ActiveControl := NextButton;
        RefreshPath;
      end;
      wpPreparing: Heading.Caption := CustomMessage('Label19');
      wpInstalling: Heading.Caption := CustomMessage('Label17');
      wpFinished: begin
        Heading.Caption := CustomMessage('Label20');
        if YesRadio.Visible then Heading.Caption := CustomMessage('Label21')
        else begin
          FinishedLabel.Caption := SetupMessage(msgFinishedLabel);
          Place(FinishedLabel,66,0,382,92);
          Place(RunList,0,105,BodyWidth,97);
        end;
        if WizardIsTaskSelected('torrent') or WizardIsTaskSelected('magnet') then
          FinishNote.Caption := CustomMessage('Label22')
        else FinishNote.Caption := CustomMessage('Label23');
#ifdef Verify
        FinishNote.Caption := CustomMessage('Label24');
#endif
      end;
      else Heading.Caption := PageNameLabel.Caption;
    end;
  end;
  Artwork.Repaint;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if (MaxProgress > 0) and (PercentLabel <> nil) then
    PercentLabel.Caption := IntToStr(Round(100.0 * CurProgress / MaxProgress))+' %';
end;


function FileAttributes(Name: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

procedure RemoveLegacyFrame(const Folder, Name, Digest: String);
var Target: String;
begin
  Target := Folder + '\' + Name;
  if not FileExists(Target) or ((FileAttributes(Target) and $400) <> 0) then Exit;
  try
    if CompareText(GetSHA256OfFile(Target), Digest) = 0 then
      if not DeleteFile(Target) then Log('Legacy frame retained: ' + Name);
  except
    Log('Could not inspect legacy frame: ' + Name);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Folder: String;
begin
  if CurStep <> ssPostInstall then Exit;
  Folder := ExpandConstant('{app}');
  if (FileAttributes(Folder) and $400) <> 0 then Exit;
  Folder := Folder + '\_internal';
  if (FileAttributes(Folder) and $400) <> 0 then Exit;
  Folder := Folder + '\assets';
  if (FileAttributes(Folder) and $400) <> 0 then Exit;
  Folder := Folder + '\motion';
  if (FileAttributes(Folder) and $400) <> 0 then Exit;
  #include "legacy-frames.iss"
end;

; SoundClay, l'installatore con Inno Setup 6.
; Autori: Gabriele Battaglia (IZ4APU) & ClaudIA (Claude Opus 5.5, modalità auto).
; Nato il 4 dicembre 2026 con la 1.0.0, sul modello di Ciechino.iss.
;
; Si compila con python setup_maker.py, dopo PyInstaller e zip_maker.py: lo script passa la
; versione di version.py. L'installatore affianca lo zip dell'aggiornamento automatico; si
; installa per utente, senza amministratore, perché l'aggiornamento automatico sostituisce i file
; nella cartella del programma, dove sta anche settings, col token dell'account VCV.
; I dati di SoundClay stanno in %LOCALAPPDATA%\SoundClay, con la cartella di Rack per SoundClay e i
; suoi plugin, e i preset in Documenti\My SoundClay Presets: alla disinstallazione si chiede se
; cancellare la prima e settings; i preset restano sempre.
; SoundClay suona con VCV Rack 2 Free, che si installa a parte: se non c'è, l'installatore lo dice.

#ifndef Versione
  #error Manca la versione: si compila con python setup_maker.py
#endif

[Setup]
; L'identità dell'installazione: non cambia mai, e non è quella di nessun altro programma del parco.
AppId={{22285D2E-A8D2-4348-953E-E0E4B1399F3A}
AppName=SoundClay
AppVersion={#Versione}
AppVerName=SoundClay {#Versione}
AppPublisher=Gabriele Battaglia (IZ4APU)
AppPublisherURL=https://github.com/GabrieleBattaglia/SoundClay
AppSupportURL=https://github.com/GabrieleBattaglia/SoundClay/issues
AppUpdatesURL=https://github.com/GabrieleBattaglia/SoundClay/releases
VersionInfoVersion={#Versione}
LicenseFile=LICENSE
PrivilegesRequired=lowest
DefaultDirName={autopf}\SoundClay
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=.
; Il nome è fisso, senza la versione, perché il link releases/latest/download/SoundClay-Setup.exe
; degli annunci valga per ogni release.
OutputBaseFilename=SoundClay-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no
UninstallDisplayName=SoundClay
UninstallDisplayIcon={app}\SoundClay.exe
; Il mutex che SoundClay tiene finché è aperto, con IstanzaUnica di GBUtils in soundclay.py: installazione e disinstallazione
; chiedono di chiuderlo prima di toccare i file.
AppMutex=SoundClay
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "italiano"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Prima di installare, via le cartelle del programma lasciate da una versione precedente: un
; SoundClay aggiornato da solo ha in _internal il manifesto dello zip, che al primo avvio farebbe
; cancellare i file nuovi che non elenca. settings sta fuori da _internal e resta.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\_internal_vecchio"

[Files]
; Il pacchetto a cartella di PyInstaller, senza i dati che una prova avesse lasciato in dist.
Source: "dist\SoundClay\*"; DestDir: "{app}"; Excludes: "\settings,\selected_language.json,\*.log,\*.tmp,\*.bak"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SoundClay"; Filename: "{app}\SoundClay.exe"
Name: "{autodesktop}\SoundClay"; Filename: "{app}\SoundClay.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SoundClay.exe"; Description: "{cm:LaunchProgram,SoundClay}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\_internal_vecchio"

[Code]
// Il Rack che SoundClay lancia, lo stesso percorso di RACK_PREDEFINITO in rack.py.
function RackInstallato: Boolean;
begin
  Result := FileExists(ExpandConstant('{commonpf64}\VCV\Rack2Free\Rack.exe'));
end;

procedure InitializeWizard;
begin
  if not RackInstallato and not WizardSilent then
    MsgBox('SoundClay suona con VCV Rack 2 Free, che su questo computer non trovo. ' +
        'Puoi installare SoundClay adesso; poi scarica VCV Rack 2 Free, gratis, da vcvrack.com, nella pagina Download, ' +
        'e installalo nella cartella che propone. Fino ad allora SoundClay apre griglia e preset, ma non suona.',
        mbInformation, MB_OK);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
  begin
    if MsgBox('Cancello anche i dati di SoundClay? Le impostazioni, il collegamento all''account VCV, la cartella di Rack per SoundClay ' +
        'con i plugin scaricati e i nomi dati con F2. I preset e le registrazioni nei Documenti restano comunque. ' +
        'Con No restano tutti, e reinstallando SoundClay li ritrovi. ' +
        'Il componente per NVDA, se l''hai installato, resta in NVDA: si toglie da NVDA, nel menu Strumenti, fra i componenti aggiuntivi.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
    begin
      DelTree(ExpandConstant('{app}\settings'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\SoundClay'), True, True, True);
      DeleteFile(ExpandConstant('{app}\auto_updater_error.log'));
    end;
    RemoveDir(ExpandConstant('{app}'));
  end;
end;

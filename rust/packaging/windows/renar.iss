; ------------------------------------------------------------------------------
;+ Authors: 	Ran# <ran.hash@proton.me>
;+ Created: 	2026/12/25 13:45:14.654310
;+ Revised: 	2026/12/27 23:00:19.998650
; ------------------------------------------------------------------------------

; Renar's Windows installer (Inno Setup 6), built by packaging/windows/build_installer.py, which passes every define
; below. For all users, into Program Files with administrator rights; Setup's question (or /CURRENTUSER) offers this
; user alone instead, into %LOCALAPPDATA%\Programs\Renar. An update keeps the mode and the folder the copy has.
;
; The app's own update runs it without a window: crates/platform/update/src/install/windows/setup.rs has the switches,
; update.iss what they do here. The older app was only ever a zip, so there is no older install to upgrade.

#ifndef AppVersion
  #error AppVersion is not defined: build with packaging/windows/build_installer.py
#endif

[Setup]
; Never change: a newer installer upgrades in place, and the app finds its own install by it (APP_ID in
; crates/platform/update/src/install/windows/record.rs; a test checks the two agree). Inno reads "{{" as one "{".
AppId={{D868CDEB-7897-4AEE-BAB9-C6BE332F943F}
AppName=Renar
AppVersion={#AppVersion}
AppVerName=Renar {#AppVersion}
; the plain name in Windows' list of apps: its version has a column of its own
UninstallDisplayName=Renar
UninstallDisplayIcon={app}\renar.ico
AppPublisher=Breren
AppPublisherURL=https://github.com/Ran-n/renar-frontend
AppSupportURL=https://github.com/Ran-n/renar-frontend/issues
AppUpdatesURL=https://github.com/Ran-n/renar-frontend/releases
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\Renar
DisableProgramGroupPage=yes
DisableDirPage=auto
; "dialog" has to stay: without it Setup ignores UsePreviousPrivileges, and a copy for one user that updates itself
; would become a second one, for all users
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
UsePreviousPrivileges=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
; Setup closes a running copy itself and never starts it again but in [Run] and, after an update, in update.iss
CloseApplications=force
RestartApplications=no
LicenseFile={#LicenseText}
SetupIconFile=renar.ico
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBase}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

; Renar's languages but Esperanto, which Inno Setup has no translation for; the Galician one is our own. Setup starts
; in the language Windows is shown in (each file's LanguageID), and in the first one here when it is none of them.
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "galician"; MessagesFile: "Galician.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "brazilian"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#ProgramFile}"; DestDir: "{app}"; DestName: "renar.exe"; Flags: ignoreversion
Source: "renar.ico"; DestDir: "{app}"; Flags: ignoreversion
#ifdef AssetsFolder
Source: "{#AssetsFolder}\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Icons]
Name: "{autoprograms}\Renar"; Filename: "{app}\renar.exe"; IconFilename: "{app}\renar.ico"
Name: "{autodesktop}\Renar"; Filename: "{app}\renar.exe"; IconFilename: "{app}\renar.ico"; Tasks: desktopicon

[Run]
; runasoriginaluser: Setup may have administrator rights, and the app must not take them over
Filename: "{app}\renar.exe"; Description: "{cm:LaunchProgram,Renar}"; Flags: nowait postinstall skipifsilent runasoriginaluser

; What an administrator's update leaves beside the program (crates/platform/update/src/install/windows/setup.rs). The
; settings and the sign-in are the person's: uninstalling never touches them.
[UninstallDelete]
Type: files; Name: "{app}\renar-update-setup*"
Type: files; Name: "{app}\renar-setup.pid"
Type: files; Name: "{app}\renar-update.reason"
Type: filesandordirs; Name: "{app}\renar-update-temp"
; Setup may have made the folder before its own list of what to undo began (KeepToAdministrators in update.iss)
Type: dirifempty; Name: "{app}"

[CustomMessages]
english.StillRunning=Renar is running, here or in another person's session. Close it, then click OK to go on, or Cancel to stop.
galician.StillRunning=Renar está aberto, aquí ou na sesión doutra persoa. Péchao e preme Aceptar para continuar, ou Cancelar para parar.
spanish.StillRunning=Renar está abierto, aquí o en la sesión de otra persona. Ciérralo y pulsa Aceptar para seguir, o Cancelar para parar.
portuguese.StillRunning=O Renar está aberto, aqui ou na sessão de outra pessoa. Feche-o e clique em OK para continuar, ou em Cancelar para parar.
brazilian.StillRunning=O Renar está aberto, aqui ou na sessão de outra pessoa. Feche-o e clique em OK para continuar ou em Cancelar para parar.
english.Elsewhere=Renar is open in another person's session on this computer. Close it there, then try again.
galician.Elsewhere=Renar está aberto na sesión doutra persoa neste computador. Péchao alí e téntao de novo.
spanish.Elsewhere=Renar está abierto en la sesión de otra persona en este ordenador. Ciérralo allí y vuelve a intentarlo.
portuguese.Elsewhere=O Renar está aberto na sessão de outra pessoa neste computador. Feche-o lá e tente novamente.
brazilian.Elsewhere=O Renar está aberto na sessão de outra pessoa neste computador. Feche-o nela e tente novamente.
english.NoWebView=Renar needs Microsoft Edge WebView2, which this computer doesn't seem to have. Renar can be installed now, but it won't open without it.%n%nOpen Microsoft's download page?
galician.NoWebView=Renar precisa Microsoft Edge WebView2, e parece que este computador non o ten. Podes instalar Renar agora, pero sen el non se abrirá.%n%nQueres abrir a páxina de descarga de Microsoft?
spanish.NoWebView=Renar necesita Microsoft Edge WebView2 y parece que este ordenador no lo tiene. Puedes instalar Renar ahora, pero sin él no se abrirá.%n%n¿Quieres abrir la página de descarga de Microsoft?
portuguese.NoWebView=O Renar precisa do Microsoft Edge WebView2 e este computador parece não o ter. Pode instalar o Renar agora, mas sem ele não abrirá.%n%nQuer abrir a página de transferência da Microsoft?
brazilian.NoWebView=O Renar precisa do Microsoft Edge WebView2, e este computador parece não tê-lo. Você pode instalar o Renar agora, mas sem ele o programa não abrirá.%n%nDeseja abrir a página de download da Microsoft?

; its [Code] section
#include "update.iss"

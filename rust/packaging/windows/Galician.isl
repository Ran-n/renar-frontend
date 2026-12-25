; *** Inno Setup version 6.5.0+ Galician messages ***
;
; Renar's own translation: Inno Setup ships none. Its messages and their order are Default.isl's, and the words are
; those of the app (crates/model/i18n/src/locales/gl.rs). A message without a final period gets it from Setup.

[LangOptions]
LanguageName=Galego
LanguageID=$0456
LanguageCodePage=1252

[Messages]

; *** Application titles
SetupAppTitle=Instalación
SetupWindowTitle=Instalación - %1
UninstallAppTitle=Desinstalación
UninstallAppFullTitle=Desinstalación de %1

; *** Misc. common
InformationTitle=Información
ConfirmTitle=Confirmar
ErrorTitle=Erro

; *** SetupLdr messages
SetupLdrStartupMessage=Vaise instalar %1. Queres continuar?
LdrCannotCreateTemp=Non se puido crear un ficheiro temporal. Cancelouse a instalación
LdrCannotExecTemp=Non se puido executar un ficheiro no cartafol temporal. Cancelouse a instalación
HelpTextNote=

; *** Startup error messages
LastErrorMessage=%1.%n%nErro %2: %3
SetupFileMissing=Falta o ficheiro %1 no cartafol de instalación. Corrixe o problema ou consegue unha copia nova do programa.
SetupFileCorrupt=Os ficheiros de instalación están danados. Consegue unha copia nova do programa.
SetupFileCorruptOrWrongVer=Os ficheiros de instalación están danados ou non son compatibles con esta versión do instalador. Corrixe o problema ou consegue unha copia nova do programa.
InvalidParameter=Pasouse un parámetro non válido na liña de ordes:%n%n%1
SetupAlreadyRunning=O instalador xa está aberto.
WindowsVersionNotSupported=Este programa non é compatible coa versión de Windows do teu computador.
WindowsServicePackRequired=Este programa require %1 Service Pack %2 ou posterior.
NotOnThisPlatform=Este programa non funciona en %1.
OnlyOnThisPlatform=Este programa só funciona en %1.
OnlyOnTheseArchitectures=Este programa só se pode instalar en versións de Windows deseñadas para as seguintes arquitecturas de procesador:%n%n%1
WinVersionTooLowError=Este programa require %1 versión %2 ou posterior.
WinVersionTooHighError=Este programa non se pode instalar en %1 versión %2 ou posterior.
AdminPrivilegesRequired=Tes que iniciar sesión como administrador para instalar este programa.
PowerUserPrivilegesRequired=Tes que iniciar sesión como administrador ou como membro do grupo Usuarios avanzados para instalar este programa.
SetupAppRunningError=O instalador detectou que %1 está en execución.%n%nPecha agora todas as súas xanelas e preme Aceptar para continuar, ou Cancelar para saír.
UninstallAppRunningError=O desinstalador detectou que %1 está en execución.%n%nPecha agora todas as súas xanelas e preme Aceptar para continuar, ou Cancelar para saír.

; *** Startup questions
PrivilegesRequiredOverrideTitle=Modo de instalación
PrivilegesRequiredOverrideInstruction=Escolle o modo de instalación
PrivilegesRequiredOverrideText1=%1 pódese instalar para todos os usuarios (require privilexios de administrador) ou só para ti.
PrivilegesRequiredOverrideText2=%1 pódese instalar só para ti ou para todos os usuarios (require privilexios de administrador).
PrivilegesRequiredOverrideAllUsers=Instalar para &todos os usuarios
PrivilegesRequiredOverrideAllUsersRecommended=Instalar para &todos os usuarios (recomendado)
PrivilegesRequiredOverrideCurrentUser=Instalar só para &min
PrivilegesRequiredOverrideCurrentUserRecommended=Instalar só para &min (recomendado)

; *** Misc. errors
ErrorCreatingDir=O instalador non puido crear o cartafol "%1"
ErrorTooManyFilesInDir=Non se puido crear un ficheiro no cartafol "%1" porque contén demasiados ficheiros

; *** Setup common messages
ExitSetupTitle=Saír da instalación
ExitSetupMessage=A instalación non rematou. Se saes agora, o programa non se instalará.%n%nPodes volver abrir o instalador noutro momento para completar a instalación.%n%nQueres saír da instalación?
AboutSetupMenuItem=&Sobre o instalador...
AboutSetupTitle=Sobre o instalador
AboutSetupMessage=%1 versión %2%n%3%n%nPáxina web de %1:%n%4
AboutSetupNote=
TranslatorNote=

; *** Buttons
ButtonBack=< &Anterior
ButtonNext=&Seguinte >
ButtonInstall=&Instalar
ButtonOK=Aceptar
ButtonCancel=Cancelar
ButtonYes=&Si
ButtonYesToAll=Si a &todo
ButtonNo=&Non
ButtonNoToAll=N&on a todo
ButtonFinish=&Rematar
ButtonBrowse=&Examinar...
ButtonWizardBrowse=E&xaminar...
ButtonNewFolder=&Crear un cartafol novo

; *** "Select Language" dialog messages
SelectLanguageTitle=Idioma da instalación
SelectLanguageLabel=Escolle o idioma que se usará durante a instalación.

; *** Common wizard text
ClickNext=Preme Seguinte para continuar ou Cancelar para saír da instalación.
BeveledLabel=
BrowseDialogTitle=Buscar un cartafol
BrowseDialogLabel=Escolle un cartafol da lista e preme Aceptar.
NewFolderName=Novo cartafol

; *** "Welcome" wizard page
WelcomeLabel1=Dámosche a benvida ao instalador de [name]
WelcomeLabel2=Vaise instalar [name/ver] no teu computador.%n%nÉ recomendable que peches todas as demais aplicacións antes de continuar.

; *** "Password" wizard page
WizardPassword=Contrasinal
PasswordLabel1=Esta instalación está protexida cun contrasinal.
PasswordLabel3=Introduce o contrasinal e preme Seguinte para continuar. Os contrasinais distinguen entre maiúsculas e minúsculas.
PasswordEditLabel=&Contrasinal:
IncorrectPassword=O contrasinal que introduciches non é correcto. Téntao de novo.

; *** "License Agreement" wizard page
WizardLicense=Acordo de licenza
LicenseLabel=Le a seguinte información importante antes de continuar.
LicenseLabel3=Le o seguinte acordo de licenza. Tes que aceptar os seus termos antes de continuar coa instalación.
LicenseAccepted=A&cepto o acordo
LicenseNotAccepted=&Non acepto o acordo

; *** "Information" wizard pages
WizardInfoBefore=Información
InfoBeforeLabel=Le a seguinte información importante antes de continuar.
InfoBeforeClickLabel=Cando queiras continuar coa instalación, preme Seguinte.
WizardInfoAfter=Información
InfoAfterLabel=Le a seguinte información importante antes de continuar.
InfoAfterClickLabel=Cando queiras continuar coa instalación, preme Seguinte.

; *** "User Information" wizard page
WizardUserInfo=Información do usuario
UserInfoDesc=Introduce os teus datos.
UserInfoName=Nome de &usuario:
UserInfoOrg=&Organización:
UserInfoSerial=Número de s&erie:
UserInfoNameRequired=Tes que introducir un nome.

; *** "Select Destination Location" wizard page
WizardSelectDir=Cartafol de destino
SelectDirDesc=Onde se debe instalar [name]?
SelectDirLabel3=O instalador instalará [name] no seguinte cartafol.
SelectDirBrowseLabel=Para continuar, preme Seguinte. Se queres escoller outro cartafol, preme Examinar.
DiskSpaceGBLabel=Precísanse polo menos [gb] GB de espazo libre no disco.
DiskSpaceMBLabel=Precísanse polo menos [mb] MB de espazo libre no disco.
CannotInstallToNetworkDrive=O instalador non pode instalar nunha unidade de rede.
CannotInstallToUNCPath=O instalador non pode instalar nunha ruta UNC.
InvalidPath=Tes que introducir unha ruta completa coa letra da unidade; por exemplo:%n%nC:\APP%n%nou unha ruta UNC coa forma:%n%n\\servidor\recurso
InvalidDrive=A unidade ou o recurso UNC que escolliches non existe ou non é accesible. Escolle outro.
DiskSpaceWarningTitle=Non hai espazo suficiente no disco
DiskSpaceWarning=O instalador precisa polo menos %1 KB de espazo libre, pero a unidade escollida só ten %2 KB dispoñibles.%n%nQueres continuar igualmente?
DirNameTooLong=O nome do cartafol ou a ruta son longos de máis.
InvalidDirName=O nome do cartafol non é válido.
BadDirName32=Os nomes de cartafol non poden incluír ningún dos seguintes caracteres:%n%n%1
DirExistsTitle=O cartafol xa existe
DirExists=O cartafol:%n%n%1%n%nxa existe. Queres instalar nese cartafol igualmente?
DirDoesntExistTitle=O cartafol non existe
DirDoesntExist=O cartafol:%n%n%1%n%nnon existe. Queres crealo?

; *** "Select Components" wizard page
WizardSelectComponents=Compoñentes
SelectComponentsDesc=Que compoñentes se deben instalar?
SelectComponentsLabel2=Marca os compoñentes que queres instalar e desmarca os que non. Preme Seguinte cando queiras continuar.
FullInstallation=Instalación completa
; if possible don't translate 'Compact' as 'Minimal' (I mean 'Minimal' in your language)
CompactInstallation=Instalación compacta
CustomInstallation=Instalación personalizada
NoUninstallWarningTitle=Compoñentes xa instalados
NoUninstallWarning=O instalador detectou que os seguintes compoñentes xa están instalados no teu computador:%n%n%1%n%nAínda que os desmarques, non se desinstalarán.%n%nQueres continuar igualmente?
ComponentSize1=%1 KB
ComponentSize2=%1 MB
ComponentsDiskSpaceGBLabel=A selección actual precisa polo menos [gb] GB de espazo no disco.
ComponentsDiskSpaceMBLabel=A selección actual precisa polo menos [mb] MB de espazo no disco.

; *** "Select Additional Tasks" wizard page
WizardSelectTasks=Tarefas adicionais
SelectTasksDesc=Que tarefas adicionais se deben realizar?
SelectTasksLabel2=Marca as tarefas adicionais que queres que faga o instalador ao instalar [name] e preme Seguinte.

; *** "Select Start Menu Folder" wizard page
WizardSelectProgramGroup=Cartafol do menú Inicio
SelectStartMenuFolderDesc=Onde debe colocar o instalador os atallos do programa?
SelectStartMenuFolderLabel3=O instalador creará os atallos do programa no seguinte cartafol do menú Inicio.
SelectStartMenuFolderBrowseLabel=Para continuar, preme Seguinte. Se queres escoller outro cartafol, preme Examinar.
MustEnterGroupName=Tes que introducir un nome de cartafol.
GroupNameTooLong=O nome do cartafol ou a ruta son longos de máis.
InvalidGroupName=O nome do cartafol non é válido.
BadGroupName=O nome do cartafol non pode incluír ningún dos seguintes caracteres:%n%n%1
NoProgramGroupCheck2=&Non crear un cartafol no menú Inicio

; *** "Ready to Install" wizard page
WizardReady=Todo listo para instalar
ReadyLabel1=O instalador xa está listo para instalar [name] no teu computador.
ReadyLabel2a=Preme Instalar para continuar coa instalación, ou Anterior se queres revisar ou cambiar algunha opción.
ReadyLabel2b=Preme Instalar para continuar coa instalación.
ReadyMemoUserInfo=Información do usuario:
ReadyMemoDir=Cartafol de destino:
ReadyMemoType=Tipo de instalación:
ReadyMemoComponents=Compoñentes escollidos:
ReadyMemoGroup=Cartafol do menú Inicio:
ReadyMemoTasks=Tarefas adicionais:

; *** TDownloadWizardPage wizard page and DownloadTemporaryFile
DownloadingLabel2=Descargando ficheiros...
ButtonStopDownload=&Parar a descarga
StopDownload=Seguro que queres parar a descarga?
ErrorDownloadAborted=Cancelouse a descarga
ErrorDownloadFailed=Fallou a descarga: %1 %2
ErrorDownloadSizeFailed=Non se puido obter o tamaño: %1 %2
ErrorProgress=Progreso non válido: %1 de %2
ErrorFileSize=Tamaño de ficheiro non válido: agardábase %1, atopouse %2

; *** TExtractionWizardPage wizard page and ExtractArchive
ExtractingLabel=Extraendo ficheiros...
ButtonStopExtraction=&Parar a extracción
StopExtraction=Seguro que queres parar a extracción?
ErrorExtractionAborted=Cancelouse a extracción
ErrorExtractionFailed=Fallou a extracción: %1

; *** Archive extraction failure details
ArchiveIncorrectPassword=O contrasinal non é correcto
ArchiveIsCorrupted=O ficheiro comprimido está danado
ArchiveUnsupportedFormat=O formato do ficheiro comprimido non é compatible

; *** "Preparing to Install" wizard page
WizardPreparing=Preparando a instalación
PreparingDesc=O instalador estase preparando para instalar [name] no teu computador.
PreviousInstallNotCompleted=Non se completou a instalación ou desinstalación dun programa anterior. Tes que reiniciar o computador para completala.%n%nDespois de reinicialo, abre de novo o instalador para completar a instalación de [name].
CannotContinue=O instalador non pode continuar. Preme Cancelar para saír.
ApplicationsFound=As seguintes aplicacións están usando ficheiros que o instalador ten que actualizar. É recomendable que lle permitas ao instalador pechalas automaticamente.
ApplicationsFound2=As seguintes aplicacións están usando ficheiros que o instalador ten que actualizar. É recomendable que lle permitas ao instalador pechalas automaticamente. Cando remate a instalación, o instalador tentará abrilas de novo.
CloseApplications=&Pechar automaticamente as aplicacións
DontCloseApplications=&Non pechar as aplicacións
ErrorCloseApplications=O instalador non puido pechar automaticamente todas as aplicacións. Antes de continuar, é recomendable que peches todas as que usen ficheiros que o instalador ten que actualizar.
PrepareToInstallNeedsRestart=O instalador ten que reiniciar o teu computador. Despois de reinicialo, abre de novo o instalador para completar a instalación de [name].%n%nQueres reiniciar agora?

; *** "Installing" wizard page
WizardInstalling=Instalando
InstallingLabel=Agarda mentres se instala [name] no teu computador.

; *** "Setup Completed" wizard page
FinishedHeadingLabel=Rematou a instalación de [name]
FinishedLabelNoIcons=O instalador rematou de instalar [name] no teu computador.
FinishedLabel=O instalador rematou de instalar [name] no teu computador. Podes abrir a aplicación cos atallos instalados.
ClickFinish=Preme Rematar para saír da instalación.
FinishedRestartLabel=Para completar a instalación de [name], o instalador ten que reiniciar o teu computador. Queres reiniciar agora?
FinishedRestartMessage=Para completar a instalación de [name], o instalador ten que reiniciar o teu computador.%n%nQueres reiniciar agora?
ShowReadmeCheck=Si, quero ver o ficheiro README
YesRadio=&Si, reiniciar o computador agora
NoRadio=&Non, reiniciarei o computador máis tarde
; used for example as 'Run MyProg.exe'
RunEntryExec=Executar %1
; used for example as 'View Readme.txt'
RunEntryShellExec=Ver %1

; *** "Setup Needs the Next Disk" stuff
ChangeDiskTitle=O instalador precisa o seguinte disco
SelectDiskLabel2=Introduce o disco %1 e preme Aceptar.%n%nSe os ficheiros deste disco están nun cartafol distinto do que aparece abaixo, introduce a ruta correcta ou preme Examinar.
PathLabel=&Ruta:
FileNotInDir2=Non se atopou o ficheiro "%1" en "%2". Introduce o disco correcto ou escolle outro cartafol.
SelectDirectoryLabel=Indica onde está o seguinte disco.

; *** Installation phase messages
SetupAborted=Non se completou a instalación.%n%nCorrixe o problema e abre de novo o instalador.
AbortRetryIgnoreSelectAction=Escolle unha acción
AbortRetryIgnoreRetry=&Tentar de novo
AbortRetryIgnoreIgnore=&Ignorar o erro e continuar
AbortRetryIgnoreCancel=Cancelar a instalación
RetryCancelSelectAction=Escolle unha acción
RetryCancelRetry=&Tentar de novo
RetryCancelCancel=Cancelar

; *** Installation status messages
StatusClosingApplications=Pechando aplicacións...
StatusCreateDirs=Creando cartafoles...
StatusExtractFiles=Extraendo ficheiros...
StatusDownloadFiles=Descargando ficheiros...
StatusCreateIcons=Creando atallos...
StatusCreateIniEntries=Creando entradas INI...
StatusCreateRegistryEntries=Creando entradas do rexistro...
StatusRegisterFiles=Rexistrando ficheiros...
StatusSavingUninstall=Gardando a información de desinstalación...
StatusRunProgram=Rematando a instalación...
StatusRestartingApplications=Abrindo de novo as aplicacións...
StatusRollback=Desfacendo os cambios...

; *** Misc. errors
ErrorInternal2=Erro interno: %1
ErrorFunctionFailedNoCode=Fallou %1
ErrorFunctionFailed=Fallou %1; código %2
ErrorFunctionFailedWithMessage=Fallou %1; código %2.%n%3
ErrorExecutingProgram=Non se puido executar o ficheiro:%n%1

; *** Registry errors
ErrorRegOpenKey=Erro ao abrir a chave do rexistro:%n%1\%2
ErrorRegCreateKey=Erro ao crear a chave do rexistro:%n%1\%2
ErrorRegWriteKey=Erro ao escribir na chave do rexistro:%n%1\%2

; *** INI errors
ErrorIniEntry=Erro ao crear unha entrada INI no ficheiro "%1".

; *** File copying errors
FileAbortRetryIgnoreSkipNotRecommended=&Saltar este ficheiro (non recomendado)
FileAbortRetryIgnoreIgnoreNotRecommended=&Ignorar o erro e continuar (non recomendado)
SourceIsCorrupted=O ficheiro de orixe está danado
SourceDoesntExist=O ficheiro de orixe "%1" non existe
SourceVerificationFailed=Fallou a verificación do ficheiro de orixe: %1
VerificationSignatureDoesntExist=O ficheiro de sinatura "%1" non existe
VerificationSignatureInvalid=O ficheiro de sinatura "%1" non é válido
VerificationKeyNotFound=O ficheiro de sinatura "%1" usa unha chave descoñecida
VerificationFileNameIncorrect=O nome do ficheiro non é correcto
VerificationFileTagIncorrect=A etiqueta do ficheiro non é correcta
VerificationFileSizeIncorrect=O tamaño do ficheiro non é correcto
VerificationFileHashIncorrect=A suma de comprobación do ficheiro non é correcta
ExistingFileReadOnly2=Non se puido substituír o ficheiro existente porque está marcado como de só lectura.
ExistingFileReadOnlyRetry=&Quitar o atributo de só lectura e tentalo de novo
ExistingFileReadOnlyKeepExisting=&Conservar o ficheiro existente
ErrorReadingExistingDest=Produciuse un erro ao tentar ler o ficheiro existente:
FileExistsSelectAction=Escolle unha acción
FileExists2=O ficheiro xa existe.
FileExistsOverwriteExisting=&Substituír o ficheiro existente
FileExistsKeepExisting=&Conservar o ficheiro existente
FileExistsOverwriteOrKeepAll=&Facer o mesmo cos seguintes conflitos
ExistingFileNewerSelectAction=Escolle unha acción
ExistingFileNewer2=O ficheiro existente é máis novo ca o que o instalador tenta instalar.
ExistingFileNewerOverwriteExisting=&Substituír o ficheiro existente
ExistingFileNewerKeepExisting=&Conservar o ficheiro existente (recomendado)
ExistingFileNewerOverwriteOrKeepAll=&Facer o mesmo cos seguintes conflitos
ErrorChangingAttr=Produciuse un erro ao tentar cambiar os atributos do ficheiro existente:
ErrorCreatingTemp=Produciuse un erro ao tentar crear un ficheiro no cartafol de destino:
ErrorReadingSource=Produciuse un erro ao tentar ler o ficheiro de orixe:
ErrorCopying=Produciuse un erro ao tentar copiar un ficheiro:
ErrorDownloading=Produciuse un erro ao tentar descargar un ficheiro:
ErrorExtracting=Produciuse un erro ao tentar extraer un ficheiro comprimido:
ErrorReplacingExistingFile=Produciuse un erro ao tentar substituír o ficheiro existente:
ErrorRestartReplace=Fallou RestartReplace:
ErrorRenamingTemp=Produciuse un erro ao tentar cambiar o nome dun ficheiro no cartafol de destino:
ErrorRegisterServer=Non se puido rexistrar a DLL ou OCX: %1
ErrorRegSvr32Failed=Fallou RegSvr32 co código de saída %1
ErrorRegisterTypeLib=Non se puido rexistrar a biblioteca de tipos: %1

; *** Uninstall display name markings
; used for example as 'My Program (32-bit)'
UninstallDisplayNameMark=%1 (%2)
; used for example as 'My Program (32-bit, All users)'
UninstallDisplayNameMarks=%1 (%2, %3)
UninstallDisplayNameMark32Bit=32 bits
UninstallDisplayNameMark64Bit=64 bits
UninstallDisplayNameMarkAllUsers=Todos os usuarios
UninstallDisplayNameMarkCurrentUser=Usuario actual

; *** Post-installation errors
ErrorOpeningReadme=Produciuse un erro ao tentar abrir o ficheiro README.
ErrorRestartingComputer=O instalador non puido reiniciar o computador. Reiníciao ti.

; *** Uninstaller messages
UninstallNotFound=O ficheiro "%1" non existe. Non se pode desinstalar.
UninstallOpenError=Non se puido abrir o ficheiro "%1". Non se pode desinstalar
UninstallUnsupportedVer=O ficheiro de rexistro da desinstalación "%1" ten un formato que esta versión do desinstalador non recoñece. Non se pode desinstalar
UninstallUnknownEntry=Atopouse unha entrada descoñecida (%1) no rexistro da desinstalación
ConfirmUninstall=Seguro que queres retirar completamente %1 e todos os seus compoñentes?
UninstallOnlyOnWin64=Esta instalación só se pode desinstalar nun Windows de 64 bits.
OnlyAdminCanUninstall=Esta instalación só a pode desinstalar un usuario con privilexios de administrador.
UninstallStatusLabel=Agarda mentres se retira %1 do teu computador.
UninstalledAll=%1 retirouse correctamente do teu computador.
UninstalledMost=Rematou a desinstalación de %1.%n%nNon se puideron retirar algúns elementos. Pódelos eliminar ti.
UninstalledAndNeedsRestart=Para completar a desinstalación de %1, hai que reiniciar o teu computador.%n%nQueres reiniciar agora?
UninstallDataCorrupted=O ficheiro "%1" está danado. Non se pode desinstalar

; *** Uninstallation phase messages
ConfirmDeleteSharedFileTitle=Eliminar o ficheiro compartido?
ConfirmDeleteSharedFile2=O sistema indica que ningún programa usa xa o seguinte ficheiro compartido. Queres que o desinstalador o elimine?%n%nSe algún programa aínda o usa e se elimina, pode que ese programa non funcione ben. Se non o sabes con certeza, escolle Non. Deixar o ficheiro no sistema non causará ningún problema.
SharedFileNameLabel=Nome do ficheiro:
SharedFileLocationLabel=Localización:
WizardUninstalling=Estado da desinstalación
StatusUninstalling=Desinstalando %1...

; *** Shutdown block reasons
ShutdownBlockReasonInstallingApp=Instalando %1.
ShutdownBlockReasonUninstallingApp=Desinstalando %1.

; The custom messages below aren't used by Setup itself, but if you make
; use of them in your scripts, you'll want to translate them.

[CustomMessages]

NameAndVersion=%1 versión %2
AdditionalIcons=Atallos adicionais:
CreateDesktopIcon=Crear un atallo no &escritorio
CreateQuickLaunchIcon=Crear un atallo no Inicio &rápido
ProgramOnTheWeb=%1 na web
UninstallProgram=Desinstalar %1
LaunchProgram=Abrir %1
AssocFileExtension=&Asociar %1 coa extensión de ficheiro %2
AssocingFileExtension=Asociando %1 coa extensión de ficheiro %2...
AutoStartProgramGroupDescription=Inicio:
AutoStartProgram=Abrir %1 automaticamente
AddonHostProgramNotFound=Non se atopou %1 no cartafol que escolliches.%n%nQueres continuar igualmente?

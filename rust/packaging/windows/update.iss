; ------------------------------------------------------------------------------
;+ Authors: 	Ran# <ran.hash@proton.me>
;+ Created: 	2026/12/25 13:45:26.918055
;+ Revised: 	2026/12/27 23:00:20.047011
; ------------------------------------------------------------------------------

; The code of renar.iss, which includes this file last: it says when WebView2 is missing, knows a running copy by its
; mark, keeps the folder of a copy for all users to administrators, and does what the app's own update asks of Setup.

[Code]
// The update passes (crates/platform/update/src/install/windows/setup.rs):
//   /DIR=<folder>        the folder the copy is in
//   /WAITQUIT=<seconds>  wait this long for the closing copy to end; past it Setup stops before changing anything
//   /PENDING=<file>      the file to delete once the install finished; with it, the app is opened again at the end
// A person who runs Setup passes none of them.

// Whether this computer has WebView2, which draws the app: the version Microsoft's own updater writes down, for the
// whole computer or for this person (learn.microsoft.com/microsoft-edge/webview2/concepts/distribution).
function HasWebView(): Boolean;
var
  Key, Version: String;
begin
  Key := 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  // HKLM32: a 64-bit Windows keeps it under WOW6432Node
  Result := (RegQueryStringValue(HKLM32, Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0')) or
    (RegQueryStringValue(HKCU, Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
end;

// Without WebView2 Setup says so and offers Microsoft's page. It downloads nothing itself, and goes on either way.
function InitializeSetup(): Boolean;
var
  Code: Integer;
begin
  Result := True;
  if HasWebView() then
    Exit;
  Log('This computer has no WebView2.');
  if WizardSilent then
    Exit;
  if MsgBox(CustomMessage('NoWebView'), mbConfirmation, MB_YESNO) = IDYES then
    if not ShellExecAsOriginalUser('open', 'https://developer.microsoft.com/microsoft-edge/webview2/consumer/', '', '', SW_SHOWNORMAL, ewNoWait, Code) then
      Log('The page of WebView2 could not be opened: ' + SysErrorMessage(Code));
end;

// The mark of a copy running in Folder, as the app names it (mark_name in
// crates/platform/update/src/install/windows/mark.rs). A copy running anywhere else doesn't count.
function MarkName(const Folder: String): String;
var
  Path: String;
begin
  Path := Lowercase(Folder);
  StringChangeEx(Path, '\', '/', True);
  // CheckForMutexes takes a list with commas between the names
  StringChangeEx(Path, ',', ';', True);
  while (Length(Path) > 0) and (Path[Length(Path)] = '/') do
    Delete(Path, Length(Path), 1);
  Result := 'renar-running:' + Path;
end;

function RunningHere(const Folder: String): Boolean;
begin
  Result := CheckForMutexes(MarkName(Folder));
end;

// In any person's session: the plain mark is only seen in the session of who opened the copy.
function RunningAnywhere(const Folder: String): Boolean;
begin
  Result := CheckForMutexes(MarkName(Folder) + ',Global\' + MarkName(Folder));
end;

function SwitchValue(const Name: String): String;
begin
  Result := ExpandConstant('{param:' + Name + '|}');
end;

// An administrator's Setup only deletes in the program's own folder: the downloads folder is the person's, and any
// program of theirs could make a link of it that leads the delete elsewhere.
procedure DeleteNote();
var
  Note: String;
begin
  Note := SwitchValue('PENDING');
  if (Note = '') or not FileExists(Note) then
    Exit;
  if IsAdminInstallMode and
    (CompareText(ExtractFileDir(Note), RemoveBackslashUnlessRoot(SwitchValue('DIR'))) <> 0) then
    Exit;
  if not DeleteFile(Note) then
    Log('The update''s note could not be deleted: ' + Note);
end;

// A copy that is closing to update is waited for, so it ends by itself. Setup closes any other copy of this session
// (CloseApplications), but not one of another person's.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Seconds, Waited: Integer;
  Folder: String;
begin
  Result := '';
  Folder := ExpandConstant('{app}');
  Seconds := StrToIntDef(SwitchValue('WAITQUIT'), 0);
  Waited := 0;
  // a closing copy lets go of both its marks at once; another person's copy isn't waited for
  while (Waited < Seconds * 4) and (RunningHere(Folder) or ((Waited < 20) and RunningAnywhere(Folder))) do
  begin
    Sleep(250);
    Waited := Waited + 1;
  end;
  if (Seconds > 0) and RunningHere(Folder) then
    Result := 'The running copy did not close within ' + IntToStr(Seconds) + ' seconds.'
  else if RunningAnywhere(Folder) and not RunningHere(Folder) then
    Result := CustomMessage('Elsewhere');
end;

function IsUnder(const Folder, Parent: String): Boolean;
begin
  Result := Pos(Lowercase(AddBackslash(Parent)), Lowercase(AddBackslash(Folder))) = 1;
end;

// Whether Folder is Renar's alone, so its rights are Setup's to change: called Renar, or new, or empty. Never a link,
// nor the root of a drive.
function IsRenarsOwn(const Folder: String): Boolean;
var
  Found: TFindRec;
begin
  Result := False;
  if CompareText(ExtractFileDir(Folder), Folder) = 0 then
    Exit;
  Result := True;
  if not FindFirst(Folder, Found) then
    Exit;
  try
    // $400: a link to another folder
    Result := (Found.Attributes and $400) = 0;
  finally
    FindClose(Found);
  end;
  if (CompareText(ExtractFileName(Folder), 'Renar') = 0) or not FindFirst(AddBackslash(Folder) + '*', Found) then
    Exit;
  try
    repeat
      if (Found.Name <> '.') and (Found.Name <> '..') then
        Result := False;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

function ChangeRights(const Folder, Change: String): Boolean;
var
  Code: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\icacls.exe'), '"' + Folder + '" ' + Change, '', SW_HIDE, ewWaitUntilTerminated, Code)
    and (Code = 0);
  if not Result then
    Log('The rights of the folder could not be changed (' + Change + '): ' + IntToStr(Code));
end;

// A copy for all users is updated with administrator rights from its own folder, so nobody else may write there. In
// Program Files that is so; a folder anywhere else takes the rights of its drive, where everybody may write. A failure
// only leaves them as they were.
procedure KeepToAdministrators(const Folder: String);
begin
  if IsUnder(Folder, ExpandConstant('{commonpf32}')) or IsUnder(Folder, ExpandConstant('{commonpf64}')) then
    Exit;
  if not IsRenarsOwn(Folder) then
  begin
    Log('The folder holds other things too: its rights stay as they are, and others may be able to write in it.');
    Exit;
  end;
  if not ForceDirectories(Folder) then
    Exit; // Setup says why when it copies the files
  // the owner first, who could give the rights back; then what the folder had of its own; then the system and the
  // administrators may do anything, and everybody else read and run
  if ChangeRights(Folder, '/setowner *S-1-5-32-544') and ChangeRights(Folder, '/reset') then
    ChangeRights(Folder, '/inheritance:r /grant:r *S-1-5-18:(OI)(CI)F *S-1-5-32-544:(OI)(CI)F *S-1-5-32-545:(OI)(CI)RX');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  // before any file is copied
  if (CurStep = ssInstall) and IsAdminInstallMode then
    KeepToAdministrators(RemoveBackslashUnlessRoot(ExpandConstant('{app}')));
  // only a finished install deletes the note: one that stopped leaves it for the app to tell
  if CurStep = ssDone then
    DeleteNote();
end;

// Whose session this is, asked of Windows. Setup is a 32-bit program, so an address fits a Longint.
function WTSQuerySessionInformation(Server: Longint; Session, What: DWORD; var Text: Longint; var Bytes: DWORD): BOOL;
  external 'WTSQuerySessionInformationW@wtsapi32.dll stdcall delayload setuponly';
procedure WTSFreeMemory(Text: Longint);
  external 'WTSFreeMemory@wtsapi32.dll stdcall delayload setuponly';
function CopyText(Into: String; From: Longint; Size: Integer): Longint;
  external 'lstrcpynW@kernel32.dll stdcall setuponly';
function SetEnvironmentVariable(Name, Value: String): BOOL;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall setuponly';

// The session's user (What = 5) or that user's domain (What = 7); empty when Windows doesn't say.
function SessionText(What: DWORD): String;
var
  Text: Longint;
  Bytes: DWORD;
begin
  Result := '';
  if not WTSQuerySessionInformation(0, $FFFFFFFF, What, Text, Bytes) then
    Exit;
  SetLength(Result, Bytes div 2);
  if Length(Result) > 0 then
    CopyText(Result, Text, Length(Result));
  WTSFreeMemory(Text);
  if Pos(#0, Result) > 0 then
    SetLength(Result, Pos(#0, Result) - 1);
end;

// Whether Setup runs as the person whose session this is. It doesn't when Windows asked for an administrator's
// password: the app would then open as that administrator, on somebody else's desktop.
function IsSessionUser(): Boolean;
begin
  try
    Result := (CompareText(SessionText(5), GetUserNameString) = 0) and
      (CompareText(SessionText(7), GetEnv('USERDOMAIN')) = 0);
  except
    Log('Whose session this is could not be told: ' + GetExceptionMessage);
    Result := False;
  end;
end;

// Opens the app with the person's own rights: Explorer has them when Setup runs as an administrator.
procedure OpenApp(const ProgramPath: String);
var
  Code: Integer;
  Opened: Boolean;
begin
  if IsAdminInstallMode then
  begin
    // the folder Setup was given for its own files is an administrator's: the app must not take it over
    SetEnvironmentVariable('TMP', ExpandConstant('{localappdata}\Temp'));
    SetEnvironmentVariable('TEMP', ExpandConstant('{localappdata}\Temp'));
    Opened := Exec(ExpandConstant('{win}\explorer.exe'), '"' + ProgramPath + '"', '', SW_SHOWNORMAL, ewNoWait, Code);
  end
  else
    Opened := Exec(ProgramPath, '', '', SW_SHOWNORMAL, ewNoWait, Code);
  if not Opened then
    Log('The app could not be opened again: ' + SysErrorMessage(Code));
end;

// After the app's own update, finished or not, the app comes back. One still running (Setup stopped before it
// closed) is left alone.
procedure DeinitializeSetup();
var
  Folder, ProgramPath: String;
begin
  Folder := SwitchValue('DIR');
  if (SwitchValue('PENDING') = '') or (Folder = '') then
    Exit;
  // an administrator's note only says that Setup is at work, which ends here whatever came of it
  if IsAdminInstallMode then
    DeleteNote();
  ProgramPath := AddBackslash(Folder) + 'renar.exe';
  if RunningHere(Folder) then
    Log('The app is still running, so it is not opened again.')
  else if not FileExists(ProgramPath) then
    Log('The app could not be opened again: ' + ProgramPath + ' is missing.')
  else if IsAdminInstallMode and not IsSessionUser() then
    Log('The app is not opened again: Setup runs as another account than the session''s.')
  else
    OpenApp(ProgramPath);
end;

// Uninstalling can't remove a running program: ask for it to be closed first. A silent uninstall stops (exit code 1)
// rather than leave half of the files.
function InitializeUninstall(): Boolean;
begin
  Result := True;
  while Result and RunningAnywhere(ExpandConstant('{app}')) do
    Result := SuppressibleMsgBox(CustomMessage('StillRunning'), mbError, MB_OKCANCEL, IDCANCEL) = IDOK;
end;

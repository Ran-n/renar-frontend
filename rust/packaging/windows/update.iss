; ------------------------------------------------------------------------------
;+ Authors: 	Ran# <ran.hash@proton.me>
;+ Created: 	2026/12/25 13:45:26.918055
;+ Revised: 	2026/12/25 13:45:26.918055
; ------------------------------------------------------------------------------

; The code of renar.iss, which includes this file last: it knows a running copy by its mark, and does what the app's
; own update asks of Setup.

[Code]
// The update passes (crates/platform/update/src/install/windows/setup.rs):
//   /DIR=<folder>        the folder the copy is in
//   /WAITQUIT=<seconds>  wait this long for the closing copy to end; past it Setup stops before changing anything
//   /PENDING=<file>      the file to delete once the install finished; with it, the app is opened again at the end
// A person who runs Setup passes none of them.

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

procedure CurStepChanged(CurStep: TSetupStep);
begin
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

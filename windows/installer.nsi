; NexusSpace installer (NSIS 3): per user, no administrator rights.
; Built by tools/build.py --release:  makensis -DVERSION="x.y.z Alpha" -DNUMVERSION=x.y.z -DSRC=<files> -DOUT=<setup.exe> installer.nsi
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include WinVer.nsh
!include FileFunc.nsh

!define APPKEY "Software\NexusSpace"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\NexusSpace"
!define WV2 "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

Var Upd     ; 1 = started by the app for an update (/S /UPDATE)
Var Old     ; copy of the previous program files, only during an update

Name "NexusSpace"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\NexusSpace\app"
InstallDirRegKey HKCU "${APPKEY}" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "NexusSpace ${VERSION}"
VIProductVersion "${NUMVERSION}.0"
VIAddVersionKey "ProductName" "NexusSpace"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "NexusSpace Setup"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 Robby56962354 - MIT License"

!define MUI_ICON "nexusspace.ico"
!define MUI_UNICON "nexusspace.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "installer-side.bmp"
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_NODESC
!define MUI_FINISHPAGE_RUN "$INSTDIR\NexusSpace.exe"
!define MUI_LANGDLL_REGISTRY_ROOT HKCU
!define MUI_LANGDLL_REGISTRY_KEY "${APPKEY}"
!define MUI_LANGDLL_REGISTRY_VALUENAME "InstallerLanguage"

!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "German"

LangString S_APP ${LANG_ENGLISH} "NexusSpace (required)"
LangString S_APP ${LANG_GERMAN} "NexusSpace (erforderlich)"
LangString S_DESK ${LANG_ENGLISH} "Desktop shortcut"
LangString S_DESK ${LANG_GERMAN} "Verknüpfung auf dem Desktop"
LangString S_RUN ${LANG_ENGLISH} "NexusSpace is still running. Please close it (menu ⋯ → Quit NexusSpace), then click OK."
LangString S_RUN ${LANG_GERMAN} "NexusSpace läuft noch. Bitte beenden (Menü ⋯ → NexusSpace beenden), dann auf OK klicken."
LangString S_OS ${LANG_ENGLISH} "NexusSpace needs Windows 10 or later."
LangString S_OS ${LANG_GERMAN} "NexusSpace braucht Windows 10 oder neuer."
LangString S_WV ${LANG_ENGLISH} "NexusSpace needs the free Microsoft Edge WebView2 Runtime, which is missing on this PC.$\r$\n$\r$\nOpen the Microsoft download page now?"
LangString S_WV ${LANG_GERMAN} "NexusSpace braucht die kostenlose Microsoft Edge WebView2-Runtime. Sie fehlt auf diesem PC.$\r$\n$\r$\nDie Download-Seite von Microsoft jetzt öffnen?"
LangString S_KEEP ${LANG_ENGLISH} "NexusSpace was removed. Your notes were kept."
LangString S_KEEP ${LANG_GERMAN} "NexusSpace wurde entfernt. Deine Notizen sind noch da."

!include "${COPYLIST}"     ; macro COPYAPP, only the files listed by tools/build.py

; The app holds this mutex while it is running
!macro WAITCLOSED
  ${Do}
    System::Call 'kernel32::OpenMutexW(i 0x00100000, i 0, w "NexusSpace.App.Single") p .r0'
    ${If} $0 P= 0
      ${ExitDo}
    ${EndIf}
    System::Call 'kernel32::CloseHandle(p r0)'
    MessageBox MB_OKCANCEL|MB_ICONINFORMATION "$(S_RUN)" /SD IDCANCEL IDOK +2
    Abort
  ${Loop}
!macroend

; Update: the app closes itself right after starting this setup. Wait up to 30 seconds until its program file is free.
!macro WAITUPDATE
  StrCpy $1 0
  ${Do}
    ClearErrors
    FileOpen $0 "$INSTDIR\NexusSpace.exe" a
    ${IfNot} ${Errors}
      FileClose $0
      ${ExitDo}
    ${EndIf}
    IntOp $1 $1 + 1
    ${If} $1 > 120
      Quit     ; still in use: nothing was changed
    ${EndIf}
    Sleep 250
  ${Loop}
!macroend

Function .onInit
  StrCpy $Upd 0
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/UPDATE" $1
  ${IfNot} ${Errors}
    StrCpy $Upd 1
    SetSilent silent
  ${EndIf}
  !insertmacro MUI_LANGDLL_DISPLAY
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "$(S_OS)" /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

Section "$(S_APP)" SecApp
  SectionIn RO
  SetShellVarContext current
  ${If} $Upd == 1
    !insertmacro WAITUPDATE
    StrCpy $Old "$LOCALAPPDATA\NexusSpace\update\old"
    RMDir /r "$Old"
    ClearErrors
    !insertmacro COPYAPP "$INSTDIR" "$Old"
    ${If} ${Errors}          ; no safe copy, no update
      Exec '"$INSTDIR\NexusSpace.exe"'
      Quit
    ${EndIf}
    SetOutPath "$INSTDIR"
    ClearErrors
    SetOverwrite try
    File /r "${SRC}\*.*"
    SetOverwrite on
    ${If} ${Errors}          ; put the previous version back
      !insertmacro COPYAPP "$Old" "$INSTDIR"
      Exec '"$INSTDIR\NexusSpace.exe"'
      Quit
    ${EndIf}
  ${Else}
    !insertmacro WAITCLOSED
    SetOutPath "$INSTDIR"
    File /r "${SRC}\*.*"
  ${EndIf}
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\NexusSpace.lnk" "$INSTDIR\NexusSpace.exe" "" "$INSTDIR\nexusspace.ico"
  ; Language for the app: only when German was chosen and nothing is stored yet
  ${If} $LANGUAGE == ${LANG_GERMAN}
  ${AndIfNot} ${FileExists} "$APPDATA\NexusSpace\lang.txt"
  ${AndIf} $Upd == 0
    CreateDirectory "$APPDATA\NexusSpace"
    FileOpen $0 "$APPDATA\NexusSpace\lang.txt" w
    FileWrite $0 "de"
    FileClose $0
  ${EndIf}
  WriteRegStr HKCU "${APPKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "DisplayName" "NexusSpace"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Robby56962354"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\nexusspace.ico"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" "$0"
SectionEnd

Section "$(S_DESK)" SecDesk
  SetShellVarContext current
  ${If} $Upd == 0            ; an update does not bring back a shortcut that was deleted
  CreateShortcut "$DESKTOP\NexusSpace.lnk" "$INSTDIR\NexusSpace.exe" "" "$INSTDIR\nexusspace.ico"
  ${EndIf}
SectionEnd

Section "-WebView2"
  ReadRegStr $0 HKLM "SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\${WV2}" "pv"
  ${If} $0 == ""
    ReadRegStr $0 HKLM "SOFTWARE\Microsoft\EdgeUpdate\Clients\${WV2}" "pv"
  ${EndIf}
  ${If} $0 == ""
    ReadRegStr $0 HKCU "Software\Microsoft\EdgeUpdate\Clients\${WV2}" "pv"
  ${EndIf}
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    MessageBox MB_YESNO|MB_ICONINFORMATION "$(S_WV)" /SD IDNO IDNO +2
    ExecShell "open" "https://developer.microsoft.com/microsoft-edge/webview2/#download"
  ${EndIf}
SectionEnd

Section "-Restart"
  ${If} $Upd == 1
    Exec '"$INSTDIR\NexusSpace.exe"'
  ${EndIf}
SectionEnd

; Removes only the program. Notes (%APPDATA%\NexusSpace or the chosen folder) and the
; browser storage (%LOCALAPPDATA%\NexusSpace\WebView2) are never touched.
Section "Uninstall"
  !insertmacro WAITCLOSED
  SetShellVarContext current
  !include "${FILELIST}"
  Delete "$INSTDIR\Installieren.bat"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\NexusSpace.lnk"
  Delete "$SMPROGRAMS\NexusSpace.lnk"
  DeleteRegKey HKCU "${UNKEY}"
  DeleteRegKey HKCU "${APPKEY}"
  MessageBox MB_OK|MB_ICONINFORMATION "$(S_KEEP)" /SD IDOK
SectionEnd

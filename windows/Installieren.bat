@echo off
setlocal EnableExtensions
rem NexusSpace fuer den aktuellen Windows-Benutzer installieren (ohne Administratorrechte)
rem Kopiert nur die bekannten Programmdateien - keine Notizen, keine fremden Dateien aus dem Ordner.
set "SRC=%~dp0"
set "DST=%LOCALAPPDATA%\NexusSpace\app"
if not exist "%SRC%NexusSpace.exe" (
  echo NexusSpace.exe nicht gefunden. Bitte die ZIP-Datei zuerst entpacken.
  pause
  exit /b 1
)
mkdir "%DST%" 2>nul
mkdir "%DST%\web" 2>nul
for %%F in ("NexusSpace.exe" "NexusSpace.exe.config" "Microsoft.Web.WebView2.Core.dll" "Microsoft.Web.WebView2.WinForms.dll" "nexusspace.ico" "LIESMICH.txt" "LICENSE" "DATENSCHUTZ.md" "THIRD-PARTY-NOTICES.md") do (
  if exist "%SRC%%%~F" copy /Y "%SRC%%%~F" "%DST%\" >nul
)
copy /Y "%SRC%web\NexusSpace.html" "%DST%\web\" >nul
if exist "%SRC%runtimes\" xcopy /E /I /Y /Q "%SRC%runtimes" "%DST%\runtimes\" >nul
set "NX_DST=%DST%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=$env:NX_DST; $w=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ $s=$w.CreateShortcut((Join-Path $d 'NexusSpace.lnk')); $s.TargetPath=(Join-Path $t 'NexusSpace.exe'); $s.WorkingDirectory=$t; $s.IconLocation=(Join-Path $t 'nexusspace.ico'); $s.Save() }"
echo.
echo NexusSpace wurde installiert.
echo Starte es ueber die Verknuepfung "NexusSpace" auf dem Desktop oder im Startmenue.
echo Beim ersten Start fragt NexusSpace, wo deine Notizen gespeichert werden sollen.
pause

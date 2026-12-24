@echo off
setlocal EnableExtensions
rem Install NexusSpace for the current Windows user (no administrator rights required)
rem Copies only the known program files - no notes, no other files from the folder.
set "SRC=%~dp0"
set "DST=%LOCALAPPDATA%\NexusSpace\app"
if not exist "%SRC%NexusSpace.exe" (
  echo NexusSpace.exe not found. Please unzip the ZIP file first.
  pause
  exit /b 1
)
mkdir "%DST%" 2>nul
mkdir "%DST%\web" 2>nul
for %%F in ("NexusSpace.exe" "NexusSpace.exe.config" "Microsoft.Web.WebView2.Core.dll" "Microsoft.Web.WebView2.WinForms.dll" "nexusspace.ico" "README.txt" "LICENSE" "PRIVACY.md" "THIRD-PARTY-NOTICES.md") do (
  if exist "%SRC%%%~F" copy /Y "%SRC%%%~F" "%DST%\" >nul
)
copy /Y "%SRC%web\NexusSpace.html" "%DST%\web\" >nul
if exist "%SRC%runtimes\" xcopy /E /I /Y /Q "%SRC%runtimes" "%DST%\runtimes\" >nul
set "NX_DST=%DST%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=$env:NX_DST; $w=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){ $s=$w.CreateShortcut((Join-Path $d 'NexusSpace.lnk')); $s.TargetPath=(Join-Path $t 'NexusSpace.exe'); $s.WorkingDirectory=$t; $s.IconLocation=(Join-Path $t 'nexusspace.ico'); $s.Save() }"
echo.
echo NexusSpace has been installed.
echo Start it via the "NexusSpace" shortcut on the desktop or in the Start menu.
echo On first start, NexusSpace asks where your notes should be stored.
pause

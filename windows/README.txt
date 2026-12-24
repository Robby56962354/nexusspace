NexusSpace for Windows
======================

Installation
  1. Unzip the ZIP file.
  2. Double-click "Install.bat" -> shortcuts on the desktop and in the Start menu.
     Without installation: start "NexusSpace.exe" directly.
  3. On first start, NexusSpace asks where your notes should be stored.
     Recommended: AppData (%APPDATA%\NexusSpace). Notes from older versions
     (Desktop\App Files\NexusSpace) are copied there automatically.

  Windows may show a SmartScreen warning because the program is not signed
  ("More info" > "Run anyway").
  Requires the Microsoft Edge WebView2 Runtime (included in Windows 11).

Folders (default)
  %APPDATA%\NexusSpace\Daten\nexusspace.json   notes (+ backups every 30 minutes in Daten\Backups)
  %APPDATA%\NexusSpace\Anhänge\                file attachments
  %APPDATA%\NexusSpace\Exporte\                default folder for exports
  Change: Settings > Save & backup > "Change storage location …"

Encryption
  Settings > Encryption > Turn on. Choose your own password.
  Without the password, the notes cannot be recovered.

AI with Ollama (beta, optional)
  Install and start Ollama from ollama.com, then in the terminal:
    ollama pull llama3.2:3b
  NexusSpace detects Ollama automatically – only on this PC (127.0.0.1).

Quit: top right ⋯ > "Quit NexusSpace". Fullscreen on/off: F11.
Privacy: see PRIVACY.md

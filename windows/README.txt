NexusSpace for Windows
======================

Install
  1. Double-click "NexusSpace-<version>-Windows-Setup.exe" (no administrator rights needed).
     Without installing: unzip the portable ZIP and start "NexusSpace.exe".
  2. On first start NexusSpace asks where your notes should be saved.
     Recommended: AppData (%APPDATA%\NexusSpace). Notes from older versions
     (Desktop\App Files\NexusSpace) are copied there automatically.

  Windows may show a SmartScreen warning because the program is not signed
  ("More info" > "Run anyway").
  Needs the Microsoft Edge WebView2 Runtime (included in Windows 11).

Folders (default)
  %APPDATA%\NexusSpace\Daten\nexusspace.json   notes (+ backups every 30 minutes in Daten\Backups)
  %APPDATA%\NexusSpace\Anhänge\                attachments
  %APPDATA%\NexusSpace\Exporte\                default folder for exports
  Change: Settings > Data > "Change storage location …"

Encryption
  Settings > Data > Encryption > Turn on. You choose the password.
  Without the password the notes cannot be recovered.

AI with Ollama (test phase, optional)
  Install and start Ollama from ollama.com, then in the terminal:
    ollama pull llama3.2:3b
  NexusSpace finds Ollama automatically, on this PC only (127.0.0.1).

Language: Settings > General > Language (English or German).
Uninstall: Windows Settings > Apps > NexusSpace. Your notes are kept.
Quit: top right ⋯ > "Quit NexusSpace". Full screen on/off: F11.
Privacy: see PRIVACY.md

# Changelog

## 1.7.5 Alpha
Stickers, bug fixes and easier handling. Your notes stay as they are.

- **Sticker stamp:** a new tool under the pen (key S). Notes, categories and folders get a folded corner; pull at it and the note peels off like a sticker. Drawings are pulled by their line. A sticker stays a sticker until you remove it. Stick it anywhere, also on top of other stickers; stacks move together. An imprint marks the old place and fades after you let go. A right click puts the sticker back or removes only the sticker look. The tool with motifs, which was called stickers before, is now called stamps.
- **No browser menu any more:** a right click never opens the menu of the browser. Text fields have their own menu for cut, copy and paste, and a right click on the page name renames, adds or deletes a page.
- **Categories grow along:** a category is always larger than its content, with the same space on every side. Neighbours make room. It cannot be pulled smaller than its content.
- **Category into category:** what would be covered moves aside, so nothing lies on top of each other.
- **Click and write:** a click into the middle of a note puts the cursor there. A click on its edge selects the note.
- **Lighter dragging:** categories with many notes move smoothly.
- **Photos as a symbol:** pasted photos no longer take up space. The note shows a paper clip on the right, hovering shows a preview and a click shows the large picture. Reading text from a photo is a button there.
- **Notes stay where you drop them:** nothing jumps back. Two loose notes dropped on each other still become a category. In tile categories the order you set by hand is kept.
- **Alignment:** left, centered or justified, in the text bar and in the right-click menu. New notes use your last choice.
- **Eraser next to the pen:** it was hidden under “…”. It also catches thin lines and fast movements.
- **Frame around folders:** the highlight follows the sheets instead of drawing a box around them.
- **Zoom:** a click on the percentage sets the zoom to 100%.
- **Encryption:** if a backup ran during a password change, a backup inside the app could stay with the old password, or unencrypted when encryption was turned on for the first time. Your notes were not affected.

## 1.7.4 Alpha
New: NexusSpace can update itself.

- **Look for updates:** the app asks once at the start. If you say yes, it looks on GitHub at most once a day. You can change this in Settings → General and search there at any time.
- **Update with one click:** “Update now” backs up your notes, replaces the installed version and opens NexusSpace again. Nothing is installed without your click. If something fails, the version you have stays.
- **Works with** the Windows setup, the Linux AppImage and the Arch Linux package. The portable Windows version shows a link to the download page. The web version does not search.
- **Signed:** only files with the developer's signature are installed.
- This version has to be installed by hand once.

## 1.7.3 Alpha
New: help if you forget your password.

- **Forgot your password?** When you turn on encryption you now get a recovery code. It opens your notes and lets you choose a new password. The code is shown once and never stored.
- **Emergency sheet:** save the code as a PDF or print it, with space for your password.
- **Password hint (optional):** it appears after a wrong attempt. It is saved unencrypted and must not contain the password.
- **Already encrypted?** Create the code in Settings → Data → Encryption. Files stay readable with the password in older versions. If an older version saves the file, the code is lost and you create a new one.

## 1.7.2 Alpha
Fixes the start on Linux. Everyone who installed the Arch Linux package should update.

- **Linux:** the app installed with `install.sh` started only once and then failed with “Permission denied”. It took away the right to run its own program file. The error had been there since 1.6.8. Run `install.sh` from the new package once. No notes were affected.

## 1.7.1 Alpha
Fixes possible loss of notes. Please update.

- **Notes are safer:** a damaged or unreadable notes file is never replaced silently. The app keeps an unchanged copy as `nexusspace-beschaedigt-….json` and shows a warning; if the copy fails, nothing is written.
- **Closing right after a change:** on Linux the last change of a large board was missing in the notes file. It is now added at the next start. If the file is newer, it is loaded; if it is not certain which is newer, the app asks and overwrites nothing.
- **Linux:** an interrupted or invalid save no longer replaces the notes file. Boards with many umlauts or emojis are written to the file again. Attachments with long names are saved and keep their ending (the ending on Windows, too).
- **Windows:** switching to a folder that already contains notes loads them first, so they can no longer be overwritten.
- **Encryption:** the number of key rounds stored in a file is kept, so files with a different number can still be opened after saving.
- **One window at a time:** two open windows (Linux) or tabs (web) no longer overwrite each other. A second one shows “NexusSpace is already open” with “Continue here”: the first window saves everything, hands over and is locked, then the second one loads the current state. If the other window does not answer, the app asks first. If it was closed or crashed, the waiting window continues.
- **Timeline on phones:** the “+” button of the period bar is no longer cut off.

## 1.7.0 Alpha
- **New logo and default look “Spectrum”:** black and calm, red to blue as accent. Obsidian glass, Paper and HUD are still available.
- **Six painted backgrounds:** Glow (default), Contours, Horizon, Silk, Waves and Galaxy. Each is drawn once and uses no power afterwards. The starry sky is optional in the new look and much lighter than before.
- **Connections** without arrowheads: a beam of light runs along the line and shows its direction. Lines stay behind the boxes. At most six beams move at once.
- **One small bar** at the note instead of two: color, font, heading and “…”. While writing it shows only the text tools.
- **Tidy top bar:** only the page, search, settings and “…”. Undo and redo moved next to the zoom, file and archive into “…”. A colored dot shows whether your .nx file is saved.
- **Overview** follows the pointer in every frame, keeps its scale while dragging and glides to the place you click.
- **Categories:** click anywhere inside to select the whole category, then drag it from anywhere.
- **Connect tool:** the line hangs on the pointer from the first click until you click the target. Works between notes, folders and categories, including a category and a note inside it.
- **Same grip everywhere:** six dots on every bar and the overview; hovering highlights them and says “Move”.
- **Settings in the top bar:** a gear next to “…”, or Ctrl+comma.
- **Folders on the board:** a stack of sheets in the folder's colour with a preview of the text. After a restart they no longer fall back to the old grey look.
- **Fixed:** text typed into a note right after undo was lost on the next start. Lines sat next to the note after undo. Ctrl+Z stopped working on the board after closing a folder.
- **Kept from the last 1.6.8 update:** damaged copies and saved originals in the browser storage are encrypted too and offered for deletion. The “Storage full” warning stays until you click it. An extra `nxenc` field no longer locks the app. Windows: a file only counts as moved if it exists in the current location, and Windows asks before deleting the old desktop copy for good.
- **Licenses and privacy:** full notices for every part of the AppImage runtime, privacy texts now cover “Report a problem”, camera and clipboard, and `install.sh` installs them next to the app.
- **Windows:** several exports per start work again (only the first one did), the save dialog shows the file type, and closing the window saves first.
- **Text is saved while you write**, at the latest every 4 seconds, not only when you leave the note.
- Ctrl+comma opens the settings in front of an open folder. The storage buttons in the settings are no longer cut off.
- **Export:** headings look like headings in PDF, picture and Markdown, no longer like a note with a checkbox.
- **Tiles per category:** the button at the top right of a category puts its notes side by side without gaps, like windows in Hyprland. Off by default; switching it off brings the old positions back. While it is off nothing is arranged for you: notes stay exactly where you drop them, even across the edge or on top of each other. Drag the gap between two columns to change the split, double-click it to make them equal; headings divide sections.
- **Resize at every corner** of notes and categories; size and position are in the right-click menu, too.
- **Lines meet the middle of a side**, exactly where the connection dots sit. Of the 16 pairs of side midpoints the shortest one wins, recalculated whenever something moves. Lines between items of the same category are not drawn; they return when one of them is moved out.
- **Logo as a handle:** drag it to move the toolbar, or place the logo freely while the bars are hidden.
- **New editor for folders:** write formatted text directly, like in a word processor. Paragraph styles, font size, colors, highlighter, underline, alignment, nested lists, checklists, tables (pick a size, add and remove rows and columns), pictures (button, paste or drop), links, note boxes, page breaks. “/” opens an insert menu, Markdown shortcuts such as `# ` or `**bold**` work while typing. Find and replace, outline, zoom, word count and reading time, own undo steps, light or dark paper, font and line spacing per folder. Everything is still stored as Markdown; paragraphs you do not touch stay exactly as they were. “Show Markdown” brings back the source view.
- **Tour for new people:** seven short steps on the board, then “What's new” and “What else there is” to try out. Always available under “…”.
- **Report a problem** under “…”: write the text in the app, GitHub opens with it filled in. Only version, system and look are attached, and you can switch that off.
- Categories that grow push their neighbours aside instead of covering them.
- **Corners by formula**: concentric radii (outer = inner + padding) and a continuous superellipse curve instead of a plain arc (Spectrum and Obsidian; browsers without `corner-shape` keep the arc).
- Line next to the logo: same distance to the logo and to the first button.
- Background is darker by default and has a brightness slider in the settings (0–100 %).
- **Selection** with a fine gradient outline and soft glow.
- **Sharper boxes:** stronger borders, board aligned to whole screen pixels, and the Inter font is included so text looks the same on every computer.
- **Menus** in glass with line icons instead of emojis, also in search, folders and toolbars.
- **Logo** turns while the pointer is on it and has a short click animation. A gap and a fine gradient line separate it from the tools.
- **Much smoother:** large boards move without stutter, and an idle app needs far less power. Twinkling stars are now off by default and can be turned on.
- **Starts as a window** with minimize, maximize and close at the top right. F11 or the setting switches to full screen. On Linux desktops without title bars the app shows its own buttons.
- **Setup on first start:** choose language, look, effects and tools; optional example board with three tips.
- **Speed check** (Settings → Performance): turns each effect off briefly and names the main cause of lag on your computer. A hint appears if moving the board gets slow.
- **Tidy toolbar:** six main tools, everything else under “More”. Settings are sorted into tabs.
- **New tool “Connect”** (Q): click one item, then another.
- **English is the main language.** German is its own file and is only loaded when you select it.
- **Windows installer** (per user, no administrator rights, with uninstaller; notes are kept). Replaces `Installieren.bat`. The ZIP is now portable.
- **AppImage** for all Linux distributions. The launcher also finds Chromium as Flatpak or Snap and falls back to your default browser.

Entries up to 1.6.9 are in German.

## 1.6.9
- Leisten passen sich jedem Monitorformat an (quer, hochkant, ultrabreit, quadratisch, flach, kleine Fenster): Werkzeuge in mehreren Spalten, obere Leiste kompakter oder umgebrochen, Auswahlleiste und Übersicht weichen aus.
- Monitor drehen, wechseln oder Fenstergröße ändern: Die Mitte des Boards bleibt in der Mitte, auch beim nächsten Start auf einem anderen Monitor.
- Neue Einstellung „Größe der Bedienung“ (Automatisch, Klein, Normal, Groß, Sehr groß).
- Windows: Vollbild passt sich beim Drehen oder Umstecken des Monitors neu an, scharfe Darstellung bei unterschiedlicher Skalierung je Monitor, sinnvolle Fenstergröße beim Verkleinern.

## 1.6.8
- Optionale Verschlüsselung mit eigenem Passwort (AES-256-GCM, PBKDF2) für Notizen, Backups, Browser-Speicher, `.nx`-Dateien und JSON-Export.
- Windows: Speicherort wird beim ersten Start abgefragt, Standard `%APPDATA%\NexusSpace`. Bisherige Daten vom Desktop werden kopiert. Speicherort später in den Einstellungen änderbar, Warnung bei OneDrive.
- Ollama nur noch auf dem eigenen Rechner erlaubt (App, Windows-Programm und Linux-Dienst prüfen das). Ollama wird automatisch gesucht.
- Obsidian-Glas ist wieder der Standard-Look; der Speicher-Tipp verdeckt die obere Leiste nicht mehr.
- Linux: Hyprland-Einrichtung jetzt optional (`./install.sh --hyprland`), Dateien nur für den eigenen Benutzer lesbar.
- Windows-Programm als Quellcode im Repository (C#, .NET Framework 4.6.2, WebView2).
- Web-Version mit Beispielen für Netlify, Caddy und nginx inkl. Zugangsschutz.

### Sicherheitsprüfung (vor der Veröffentlichung)
- Import und geladene Dateien werden vor der Übernahme geprüft (Typen, IDs, Farben, Zahlen). Alle Werte aus Dateien werden beim Anzeigen sicher maskiert. Ein Import übernimmt keine Einstellungen mehr; vorher wird automatisch ein Backup angelegt.
- Anhänge werden nur direkt geöffnet, wenn der Dateityp auf einer Erlaubtliste steht (Windows, Linux). Nur Anhänge, die eine Notiz wirklich verwendet, werden gespeichert.
- Links öffnen nur noch `http`, `https` und `mailto`, ohne Zugriff auf die App (`noopener`).
- Content-Security-Policy ohne `unsafe-inline` für Skripte (Prüfsummen, unter Linux zusätzlich Nonce).
- Linux: neuer Zugangsschlüssel bei jedem Start, nicht mehr in der Prozessliste; Prüfung, ob wirklich NexusSpace auf dem Port läuft; Host-Prüfung bei allen Anfragen; Rechte 700/600 beim Start.
- Ollama-Brücke (Windows, Linux): nur Port 11434 und `/api/`, keine Weiterleitungen, kein Proxy.
- Speicherfehler werden angezeigt statt verschluckt. Unlesbare Daten beim Start werden aufgehoben statt überschrieben.
- Beim Einschalten der Verschlüsselung: Angebot, alte unverschlüsselte Backups (und unter Windows die alte Desktop-Kopie) zu löschen.
- Windows: Warnung bei allen bekannten Cloud-Ordnern. `Installieren.bat` kopiert nur die Programmdateien.
- Linux: `install.sh` mit `umask 077`, Pakete nur nach Bestätigung.
- Web-Beispiele (Netlify, Caddy, nginx): Sicherheits-Header inkl. CSP `frame-ancestors 'none'` auf allen Seiten.
- Build: Actions auf feste Commits, NuGet-Lock-Datei, `SHA256SUMS.txt` zu jedem Release.
- Dokumentation: vollständige Angaben, was unverschlüsselt bleibt und wann doch Netzverbindungen entstehen; vollständiger OFL-Lizenztext für Rajdhani.

### Nachbesserung
- Inhalte werden beim Laden/Import nie mehr gekürzt (Text, HTML, Mappen, Striche, Anhänge, Verknüpfungen). Unbekannte Felder bleiben erhalten. Werden ungültige Einträge übersprungen, warnt die App und sichert das unveränderte Original. JSON-Export warnt, wenn Anhänge über 60 MB nicht hineinpassen.
- Windows: Alte Desktop-Kopie wird nur noch angeboten, wenn jede Datei nachweislich im neuen Speicherort liegt, und dann in den Papierkorb verschoben. Nie, wenn der Speicherort im alten Ordner liegt. Übernahme kopiert jetzt auch `Exporte`. Anhang-IDs wie in der App (`A–Z a–z 0–9 _ -`).
- Linux/Hyprland: feste Startdatei, damit die Fensterregel unter Wayland greift (geprüft: App-ID `chrome-…nexusspace-start.html-Default`).

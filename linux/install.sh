#!/usr/bin/env bash
# NexusSpace für Arch Linux installieren (nur für deinen Benutzer, ohne root)
#   ./install.sh               App installieren
#   ./install.sh --hyprland    zusätzlich Hyprland einrichten (Tastenkürzel, Fensterregel, Datei-Portale)
#   ./install.sh --ollama      zusätzlich Ollama (lokale KI, Testphase) einrichten – fragt nach sudo
#   ./install.sh --remove      App (und Hyprland-Einrichtung) entfernen – deine Daten in ~/NexusSpace bleiben
set -euo pipefail
umask 077   # alle angelegten Dateien nur für den eigenen Benutzer lesbar
cd "$(dirname "$(readlink -f "$0")")"

APP="${XDG_DATA_HOME:-$HOME/.local/share}/nexusspace/app"
BIN="$HOME/.local/bin"
DESK="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
HYPRDIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr"
HYPRCONF="$HYPRDIR/hyprland.conf"
NXCONF="$HYPRDIR/nexusspace.conf"
SRCLINE="source = $NXCONF"
has(){ local a; for a in "${ARGS[@]}"; do [[ "$a" == "$1" ]] && return 0; done; return 1; }
ARGS=("$@")

say(){ printf '\033[1;35m»\033[0m %s\n' "$*"; }
warn(){ printf '\033[1;33m!\033[0m %s\n' "$*"; }

if has --remove; then
  rm -rf "$APP" "$BIN/nexusspace" "$DESK/nexusspace.desktop" "$ICON/nexusspace.png"
  if [[ -f "$HYPRCONF" ]] && grep -qF "$SRCLINE" "$HYPRCONF"; then
    cp "$HYPRCONF" "$HYPRCONF.nexus-backup"
    grep -vF -e "$SRCLINE" -e "# NexusSpace (Fensterregeln + Tastenkürzel)" "$HYPRCONF.nexus-backup" > "$HYPRCONF" || true
  fi
  rm -f "$NXCONF"
  [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]] && hyprctl reload >/dev/null 2>&1 || true
  command -v update-desktop-database >/dev/null && update-desktop-database "$DESK" 2>/dev/null || true
  say "NexusSpace entfernt. Deine Daten liegen weiterhin in ~/NexusSpace."
  exit 0
fi

# ---------- Voraussetzungen ----------
need=()
command -v python3 >/dev/null || need+=(python)
browser=""
for b in chromium google-chrome-stable brave vivaldi-stable microsoft-edge-stable; do
  command -v "$b" >/dev/null && { browser="$b"; break; }
done
[[ -z "$browser" ]] && need+=(chromium)
command -v xdg-open >/dev/null || need+=(xdg-utils)
command -v notify-send >/dev/null || need+=(libnotify)
HYPR=0
if has --hyprland; then
  HYPR=1
  # Datei-Dialoge (.nx öffnen/speichern, Anhänge) laufen unter Hyprland über xdg-desktop-portal:
  # -hyprland für Bildschirm/Fenster, -gtk für die Datei-Auswahl
  if command -v pacman >/dev/null; then
    for p in xdg-desktop-portal-hyprland xdg-desktop-portal-gtk; do pacman -Q "$p" >/dev/null 2>&1 || need+=("$p"); done
  fi
fi
if ((${#need[@]})); then
  say "Fehlende Pakete: ${need[*]}"
  if ! command -v pacman >/dev/null; then
    warn "Kein pacman gefunden (kein Arch?). Bitte diese Pakete selbst installieren: ${need[*]}"; exit 1
  fi
  sudo pacman -S --needed "${need[@]}"
  [[ -z "$browser" ]] && browser=chromium
fi
say "Fenster läuft über: $browser"

# ---------- App kopieren ----------
mkdir -p "$APP" "$BIN" "$DESK" "$ICON" "$HOME/NexusSpace"
install -m 755 nexusspace.py "$APP/nexusspace.py"
install -m 644 NexusSpace.html "$APP/NexusSpace.html"
install -m 644 nexusspace.png "$ICON/nexusspace.png"
ln -sf "$APP/nexusspace.py" "$BIN/nexusspace"

cat > "$DESK/nexusspace.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=NexusSpace
GenericName=Whiteboard
Comment=Notizen, verbundene Aufgaben und Mappen auf einem unendlichen Whiteboard
Exec=$APP/nexusspace.py
Icon=nexusspace
Terminal=false
Categories=Office;Utility;
Keywords=whiteboard;notizen;aufgaben;mappen;
StartupWMClass=NexusSpace
Actions=toggle;

[Desktop Action toggle]
Name=Ein-/ausblenden (Scratchpad)
Exec=$APP/nexusspace.py --toggle
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$DESK" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q "${ICON%/256x256/apps}" 2>/dev/null || true

# ---------- Alte Windows-Daten übernehmen (wenn nexusspace.json daneben liegt) ----------
if [[ -f nexusspace.json && ! -f "$HOME/NexusSpace/Daten/nexusspace.json" ]]; then
  mkdir -p "$HOME/NexusSpace/Daten"; cp nexusspace.json "$HOME/NexusSpace/Daten/"
  say "Deine bisherigen Daten (nexusspace.json) wurden übernommen."
fi

# ---------- Hyprland: Fensterregeln + Tastenkürzel ----------
if (( HYPR )); then
  say "Richte Hyprland ein …"
  mkdir -p "$HYPRDIR"
  # Hyprland-Version: ab 0.53 gilt die neue windowrule-Schreibweise
  ver=$( { hyprctl version -j 2>/dev/null || true; } | python3 -c 'import json,re,sys
try:
    d=json.load(sys.stdin); m=re.search(r"(\d+)\.(\d+)",d.get("tag") or d.get("version") or "")
    print(int(m[1])*1000+int(m[2]))
except Exception: print(0)' 2>/dev/null || echo 0)
  # Freie Tastenkürzel suchen (Super=64, Shift=1, Strg=4, Alt=8)
  free_bind(){  # $1 = Liste "MOD:Maske" → gibt die erste freie Kombination für Taste N aus
    local cand
    for cand in "$@"; do
      if ! { hyprctl binds -j 2>/dev/null || true; } | python3 -c 'import json,sys
m=int(sys.argv[1]); b=json.load(sys.stdin)
sys.exit(0 if any(x.get("key","").upper()=="N" and x.get("modmask")==m for x in b) else 1)' "${cand##*:}" 2>/dev/null; then
        echo "${cand%%:*}"; return
      fi
    done
    echo "${1%%:*}"
  }
  if [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" && ! -f "$NXCONF" ]]; then
    K_OPEN=$(free_bind "SUPER:64" "SUPER ALT:72" "SUPER CTRL:68")
    K_TOGGLE=$(free_bind "SUPER SHIFT:65" "SUPER ALT SHIFT:73" "SUPER CTRL SHIFT:69")
  else
    K_OPEN="SUPER"; K_TOGGLE="SUPER SHIFT"
    if [[ -f "$NXCONF" ]]; then  # beim Aktualisieren die bisherigen Kürzel behalten
      K_OPEN=$(sed -n 's/^bind = \(.*\), N, exec, .*nexusspace.py$/\1/p' "$NXCONF" | head -1); K_OPEN=${K_OPEN:-SUPER}
      K_TOGGLE=$(sed -n 's/^bind = \(.*\), N, exec, .*nexusspace.py --toggle$/\1/p' "$NXCONF" | head -1); K_TOGGLE=${K_TOGGLE:-SUPER SHIFT}
    fi
  fi
  NX='^(NexusSpace|nexusspace|.*127\.0\.0\.1__.*|.*nexusspace.start\.html.*)$'
  write_conf(){  # $1 = new | old | none
    {
      echo "# NexusSpace für Hyprland – von install.sh erstellt, darf angepasst werden."
      echo "# Kürzel ändern: einfach die Zeilen unten bearbeiten, dann  hyprctl reload"
      echo ""
      echo "# $K_OPEN + N        NexusSpace öffnen (läuft es schon: nach vorne holen)"
      echo "bind = $K_OPEN, N, exec, $APP/nexusspace.py"
      echo "# $K_TOGGLE + N  als Scratchpad ein-/ausblenden (schwebt über allen Arbeitsbereichen)"
      echo "bind = $K_TOGGLE, N, exec, $APP/nexusspace.py --toggle"
      echo ""
      case "$1" in
        new) echo "# Fenster nicht maximieren lassen – Hyprland kachelt es wie jedes andere Fenster"
             echo "windowrule = suppress_event maximize, match:class $NX";;
        old) echo "# Fenster nicht maximieren lassen – Hyprland kachelt es wie jedes andere Fenster"
             echo "windowrulev2 = suppressevent maximize, class:$NX";;
      esac
    } > "$NXCONF"
  }
  if (( ver == 0 || ver >= 53 )); then style=new; else style=old; fi
  write_conf "$style"
  if [[ -f "$HYPRCONF" ]] && ! grep -qF "$SRCLINE" "$HYPRCONF"; then
    cp "$HYPRCONF" "$HYPRCONF.nexus-backup"
    printf '\n# NexusSpace (Fensterregeln + Tastenkürzel)\n%s\n' "$SRCLINE" >> "$HYPRCONF"
    say "In $HYPRCONF eingebunden (Sicherung: hyprland.conf.nexus-backup)"
  elif [[ ! -f "$HYPRCONF" ]]; then
    warn "Keine $HYPRCONF gefunden – füge selbst ein:  $SRCLINE"
  fi
  if [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
    hyprctl reload >/dev/null 2>&1 || true; sleep 0.5
    if grep -q nexusspace.conf <<<"$(hyprctl configerrors 2>/dev/null || true)"; then
      [[ $style == new ]] && style=old || style=new
      write_conf "$style"; hyprctl reload >/dev/null 2>&1 || true; sleep 0.5
      if grep -q nexusspace.conf <<<"$(hyprctl configerrors 2>/dev/null || true)"; then
        write_conf none; hyprctl reload >/dev/null 2>&1 || true
        warn "Fensterregel passt nicht zu deiner Hyprland-Version – weggelassen (Tastenkürzel gehen trotzdem)."
      fi
    fi
  fi
  say "Hyprland: $K_OPEN+N öffnet NexusSpace, $K_TOGGLE+N blendet es als Scratchpad ein/aus."
fi

# ---------- Ollama (lokale KI, Testphase) ----------
if has --ollama; then
  say "Richte Ollama ein (läuft nur auf diesem Rechner, 127.0.0.1) …"
  pkg=ollama
  if command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1; then pkg=ollama-cuda
  elif command -v lspci >/dev/null && lspci | grep -qiE 'vga.*(amd|radeon)'; then pkg=ollama-rocm; fi
  sudo pacman -S --needed "$pkg"
  sudo systemctl enable --now ollama.service
  for i in {1..20}; do curl -fs http://127.0.0.1:11434/api/tags >/dev/null && break; sleep 1; done
  model="llama3.2:3b"
  ollama pull "$model" || warn "Modell konnte nicht geladen werden – später mit: ollama pull $model"
  say "Ollama ($pkg) läuft. NexusSpace findet es automatisch (Einstellungen → KI-Textkorrektur)."
fi

say "Fertig! NexusSpace im Startmenü öffnen oder im Terminal: nexusspace"
case ":$PATH:" in *":$BIN:"*) ;; *) warn "~/.local/bin ist nicht im PATH – das Startmenü funktioniert trotzdem.";; esac

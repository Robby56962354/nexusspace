#!/usr/bin/env bash
# Install NexusSpace on Linux (for your user only, no root)
#   ./install.sh               install the app
#   ./install.sh --hyprland    also set up Hyprland (shortcuts, window rule, file portals)
#   ./install.sh --ollama      also set up Ollama (local AI, test phase, Arch only) – asks for sudo
#   ./install.sh --update      only replace the program files (used by the update in the app)
#   ./install.sh --remove      remove the app (and the Hyprland setup) – your data in ~/NexusSpace stays
set -euo pipefail
umask 077   # files are readable by your user only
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
    grep -vF -e "$SRCLINE" -e "# NexusSpace (Fensterregeln + Tastenkürzel)" -e "# NexusSpace (window rules + shortcuts)" "$HYPRCONF.nexus-backup" > "$HYPRCONF" || true
  fi
  rm -f "$NXCONF"
  [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]] && hyprctl reload >/dev/null 2>&1 || true
  command -v update-desktop-database >/dev/null && update-desktop-database "$DESK" 2>/dev/null || true
  say "NexusSpace removed. Your data is still in ~/NexusSpace."
  exit 0
fi

# ---------- Requirements ----------
HYPR=0
need=()
if ! has --update; then   # an update runs without a terminal and must not ask for anything
command -v python3 >/dev/null || need+=(python)
browser=""
for b in chromium chromium-browser google-chrome-stable google-chrome brave brave-browser vivaldi-stable microsoft-edge-stable; do
  command -v "$b" >/dev/null && { browser="$b"; break; }
done
[[ -z "$browser" ]] && need+=(chromium)
command -v xdg-open >/dev/null || need+=(xdg-utils)
command -v notify-send >/dev/null || need+=(libnotify)
if has --hyprland; then
  HYPR=1
  # File dialogs run through xdg-desktop-portal in Hyprland: -hyprland for screens/windows, -gtk for the file picker
  if command -v pacman >/dev/null; then
    for p in xdg-desktop-portal-hyprland xdg-desktop-portal-gtk; do pacman -Q "$p" >/dev/null 2>&1 || need+=("$p"); done
  fi
fi
if ((${#need[@]})); then
  say "Missing packages: ${need[*]}"
  if command -v pacman >/dev/null; then
    sudo pacman -S --needed "${need[@]}"
    [[ -z "$browser" ]] && browser=chromium
  else
    # Other distributions: only Python is required, the rest is recommended
    command -v python3 >/dev/null || { warn "Python 3 is required. Please install it with your package manager."; exit 1; }
    warn "Please install them with your package manager. Without Chromium, NexusSpace opens in your default browser."
  fi
fi
say "Window runs in: ${browser:-your default browser}"
fi

# ---------- Copy the app ----------
mkdir -p "$APP" "$BIN" "$DESK" "$ICON" "$HOME/NexusSpace"
install -m 755 nexusspace.py "$APP/nexusspace.py"
install -m 644 NexusSpace.html "$APP/NexusSpace.html"
install -m 644 NexusSpace.de.html "$APP/NexusSpace.de.html"   # only loaded when German is selected
install -m 600 LICENSE THIRD-PARTY-NOTICES.md PRIVACY.md DATENSCHUTZ.md "$APP/"   # licenses and privacy, readable by your user only
install -m 644 nexusspace.png "$ICON/nexusspace.png"
ln -sf "$APP/nexusspace.py" "$BIN/nexusspace"

cat > "$DESK/nexusspace.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=NexusSpace
GenericName=Whiteboard
Comment=Notes, connected tasks and folders on an infinite whiteboard
Comment[de]=Notizen, verbundene Aufgaben und Mappen auf einem unendlichen Whiteboard
Exec=$APP/nexusspace.py
Icon=nexusspace
Terminal=false
Categories=Office;Utility;
Keywords=whiteboard;notes;tasks;mindmap;notizen;aufgaben;
StartupWMClass=NexusSpace
Actions=toggle;

[Desktop Action toggle]
Name=Show/hide (scratchpad)
Name[de]=Ein-/ausblenden (Scratchpad)
Exec=$APP/nexusspace.py --toggle
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$DESK" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q "${ICON%/256x256/apps}" 2>/dev/null || true

# ---------- Take over Windows data (if nexusspace.json is next to this script) ----------
if [[ -f nexusspace.json && ! -f "$HOME/NexusSpace/Daten/nexusspace.json" ]]; then
  mkdir -p "$HOME/NexusSpace/Daten"; cp nexusspace.json "$HOME/NexusSpace/Daten/"
  say "Your existing data (nexusspace.json) was taken over."
fi

# ---------- Hyprland: window rules + shortcuts ----------
if (( HYPR )); then
  say "Setting up Hyprland …"
  mkdir -p "$HYPRDIR"
  # Hyprland 0.53 and later use the new windowrule syntax
  ver=$( { hyprctl version -j 2>/dev/null || true; } | python3 -c 'import json,re,sys
try:
    d=json.load(sys.stdin); m=re.search(r"(\d+)\.(\d+)",d.get("tag") or d.get("version") or "")
    print(int(m[1])*1000+int(m[2]))
except Exception: print(0)' 2>/dev/null || echo 0)
  # Find free shortcuts (Super=64, Shift=1, Ctrl=4, Alt=8)
  free_bind(){  # $1 = list "MOD:mask" → prints the first free combination for key N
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
    if [[ -f "$NXCONF" ]]; then  # keep the existing shortcuts when updating
      K_OPEN=$(sed -n 's/^bind = \(.*\), N, exec, .*nexusspace.py$/\1/p' "$NXCONF" | head -1); K_OPEN=${K_OPEN:-SUPER}
      K_TOGGLE=$(sed -n 's/^bind = \(.*\), N, exec, .*nexusspace.py --toggle$/\1/p' "$NXCONF" | head -1); K_TOGGLE=${K_TOGGLE:-SUPER SHIFT}
    fi
  fi
  NX='^(NexusSpace|nexusspace|.*127\.0\.0\.1__.*|.*nexusspace.start\.html.*)$'
  write_conf(){  # $1 = new | old | none
    {
      echo "# NexusSpace for Hyprland – created by install.sh, feel free to edit."
      echo "# Change shortcuts: edit the lines below, then run  hyprctl reload"
      echo ""
      echo "# $K_OPEN + N        open NexusSpace (already running: bring to front)"
      echo "bind = $K_OPEN, N, exec, $APP/nexusspace.py"
      echo "# $K_TOGGLE + N  show/hide as scratchpad (floats above all workspaces)"
      echo "bind = $K_TOGGLE, N, exec, $APP/nexusspace.py --toggle"
      echo ""
      case "$1" in
        new) echo "# Do not let the window maximize – Hyprland tiles it like any other window"
             echo "windowrule = suppress_event maximize, match:class $NX";;
        old) echo "# Do not let the window maximize – Hyprland tiles it like any other window"
             echo "windowrulev2 = suppressevent maximize, class:$NX";;
      esac
    } > "$NXCONF"
  }
  if (( ver == 0 || ver >= 53 )); then style=new; else style=old; fi
  write_conf "$style"
  if [[ -f "$HYPRCONF" ]] && ! grep -qF "$SRCLINE" "$HYPRCONF"; then
    cp "$HYPRCONF" "$HYPRCONF.nexus-backup"
    printf '\n# NexusSpace (window rules + shortcuts)\n%s\n' "$SRCLINE" >> "$HYPRCONF"
    say "Added to $HYPRCONF (backup: hyprland.conf.nexus-backup)"
  elif [[ ! -f "$HYPRCONF" ]]; then
    warn "No $HYPRCONF found – add this line yourself:  $SRCLINE"
  fi
  if [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
    hyprctl reload >/dev/null 2>&1 || true; sleep 0.5
    if grep -q nexusspace.conf <<<"$(hyprctl configerrors 2>/dev/null || true)"; then
      [[ $style == new ]] && style=old || style=new
      write_conf "$style"; hyprctl reload >/dev/null 2>&1 || true; sleep 0.5
      if grep -q nexusspace.conf <<<"$(hyprctl configerrors 2>/dev/null || true)"; then
        write_conf none; hyprctl reload >/dev/null 2>&1 || true
        warn "Window rule does not match your Hyprland version – left out (shortcuts still work)."
      fi
    fi
  fi
  say "Hyprland: $K_OPEN+N opens NexusSpace, $K_TOGGLE+N shows/hides it as scratchpad."
fi

# ---------- Ollama (local AI, test phase) ----------
if has --ollama && ! command -v pacman >/dev/null; then
  warn "--ollama is only automated on Arch. Please install Ollama from https://ollama.com yourself."
elif has --ollama; then
  say "Setting up Ollama (runs on this computer only, 127.0.0.1) …"
  pkg=ollama
  if command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1; then pkg=ollama-cuda
  elif command -v lspci >/dev/null && lspci | grep -qiE 'vga.*(amd|radeon)'; then pkg=ollama-rocm; fi
  sudo pacman -S --needed "$pkg"
  sudo systemctl enable --now ollama.service
  for i in {1..20}; do curl -fs http://127.0.0.1:11434/api/tags >/dev/null && break; sleep 1; done
  model="llama3.2:3b"
  ollama pull "$model" || warn "Could not download the model – try later: ollama pull $model"
  say "Ollama ($pkg) is running. NexusSpace finds it automatically (Settings → AI)."
fi

say "Done! Open NexusSpace from the app menu or run: nexusspace"
case ":$PATH:" in *":$BIN:"*) ;; *) warn "~/.local/bin is not in your PATH – the app menu works anyway.";; esac

#!/usr/bin/env bash
# Instala Spotatui Visualizer para el usuario actual. No usa sudo.
#
# Uso:
#   ./install.sh                  # servidor + plugin + lanzador; pregunta por el kiosco
#   ./install.sh --no-kiosk       # sin preguntar por el kiosco
#   ./install.sh --kiosk          # instala y activa tambien el kiosco a pantalla completa
#   ./install.sh --kiosk --kiosk-position=1920,0
#
# El kiosco es opcional y nunca se instala por defecto sin confirmacion.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

PORT=47621
PYTHON_BIN=/usr/bin/python3
PLUGIN_NAME="visualizer-bridge.lua"
KIOSK_MODE="ask"
KIOSK_POSITION="${VIZ_KIOSK_POSITION:-0,0}"

CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"

PLUGIN_SRC="$ROOT/plugin/$PLUGIN_NAME"
PLUGIN_DEST="$CONFIG_HOME/spotatui/plugins/$PLUGIN_NAME"
DESKTOP_DEST="$DATA_HOME/applications/spotatui-visualizer.desktop"
UNIT_DIR="$CONFIG_HOME/systemd/user"
UNIT_DEST="$UNIT_DIR/spotatui-visualizer.service"
KIOSK_UNIT_DEST="$UNIT_DIR/spotatui-visualizer-kiosk.service"
SERVICE_TEMPLATE="$ROOT/spotatui-visualizer.service"
CHROME_PROFILE="$CACHE_HOME/spotatui-visualizer/chrome"

usage() {
  cat <<'EOF'
Uso: ./install.sh [opciones]

Opciones:
  --kiosk                 Instala y activa el kiosco de Chrome a pantalla completa.
  --no-kiosk              No instala el kiosco (tampoco pregunta).
  --kiosk-position=X,Y    Posicion de la ventana del kiosco (por defecto 0,0).
                          Para una segunda pantalla a la derecha: 1920,0.
  -h, --help              Muestra esta ayuda.

Variables de entorno:
  VIZ_KIOSK_POSITION      Equivalente a --kiosk-position.
  XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME  Respetadas si estan definidas.

El script no pide sudo ni modifica el proyecto. Si ya existen el lanzador, la
unidad o el plugin, guarda una copia .bak antes de sustituirlos.
EOF
}

warn() { printf 'Aviso: %s\n' "$*" >&2; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

for arg in "$@"; do
  case "$arg" in
    --kiosk) KIOSK_MODE="yes" ;;
    --no-kiosk) KIOSK_MODE="no" ;;
    --kiosk-position=*) KIOSK_POSITION="${arg#*=}" ;;
    -h|--help) usage; exit 0 ;;
    *)
      printf 'Opcion desconocida: %s\n\n' "$arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ ! "$KIOSK_POSITION" =~ ^-?[0-9]+,-?[0-9]+$ ]]; then
  fail "--kiosk-position debe tener el formato X,Y (por ejemplo 1920,0)."
fi

printf 'Spotatui Visualizer - instalacion local\n\n'

# --- Comprobaciones ---------------------------------------------------------
command -v python3 >/dev/null 2>&1 || fail "python3 no esta en el PATH."
[[ -f "$ROOT/server.py" ]] || fail "No se encuentra $ROOT/server.py."
[[ -f "$PLUGIN_SRC" ]] || fail "No se encuentra el plugin $PLUGIN_SRC."
[[ -f "$SERVICE_TEMPLATE" ]] || fail "No se encuentra la unidad $SERVICE_TEMPLATE."

if [[ ! -x "$PYTHON_BIN" ]]; then
  warn "$PYTHON_BIN no existe o no es ejecutable."
  warn "La unidad usa ExecStart=$PYTHON_BIN; editala o instala python3 en esa ruta."
fi

BROWSER_BIN="$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)"
if [[ -z "$BROWSER_BIN" ]]; then
  warn "No se encontro Google Chrome ni Chromium."
  warn "run.sh intentara xdg-open; el kiosco no se puede instalar sin navegador."
fi

CURL_BIN="$(command -v curl || true)"
if [[ -z "$CURL_BIN" ]]; then
  warn "No se encontro curl; run.sh esperara de otra forma y el kiosco no comprobara el puerto."
fi

# --- Utilidades -------------------------------------------------------------
backup_if_exists() {
  local file="$1" backup="$1.bak" stamp
  [[ -e "$file" ]] || return 0
  if [[ -e "$backup" ]]; then
    stamp="$(date +%Y%m%d-%H%M%S)"
    backup="${file}.bak.${stamp}"
    local n=1
    while [[ -e "$backup" ]]; do
      backup="${file}.bak.${stamp}.${n}"
      n=$((n + 1))
    done
  fi
  cp -p -- "$file" "$backup"
  printf '  Copia de seguridad: %s\n' "$backup"
}

systemd_available() {
  command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1
}

# Reescribe la ruta del proyecto en la plantilla. WorkingDirectory no lleva
# comillas (systemd acepta espacios ahi); ExecStart si las necesita.
render_service() {
  local src="$1" dest="$2" doc_url
  doc_url="$(python3 - "$ROOT" <<'PY'
import sys
from pathlib import Path
uri = Path(sys.argv[1]).as_uri() + "/docs/PACKAGING.md"
print(uri.replace("%", "%%"))
PY
)"

  WD="$ROOT" \
  EXEC="$PYTHON_BIN \"$ROOT/server.py\" --port $PORT" \
  DOC="$doc_url" \
  awk '
    /^WorkingDirectory=/ { print "WorkingDirectory=" ENVIRON["WD"]; next }
    /^ExecStart=/       { print "ExecStart=" ENVIRON["EXEC"]; next }
    /^Documentation=/   { print "Documentation=" ENVIRON["DOC"]; next }
    { print }
  ' "$src" > "$dest"
  chmod 0644 "$dest"
}

write_kiosk_unit() {
  local dest="$1" browser="$2" curl_bin="$3" position="$4"
  {
    printf '%s\n' \
      '# Generado por install.sh. Si cambias de pantalla, vuelve a ejecutar' \
      '#   ./install.sh --kiosk --kiosk-position=X,Y' \
      '# o edita ExecStart. Deten el kiosco antes de abrir run.sh a mano:' \
      '#   systemctl --user disable --now spotatui-visualizer-kiosk.service' \
      '' \
      '[Unit]' \
      'Description=Spotatui Visualizer kiosk (Chrome/Chromium)' \
      'After=spotatui-visualizer.service' \
      'Wants=spotatui-visualizer.service' \
      '' \
      '[Service]' \
      'Type=simple'
    if [[ -n "$curl_bin" ]]; then
      printf 'ExecStartPre="%s" --silent --fail --output /dev/null --retry 30 --retry-delay 1 --retry-connrefused "http://127.0.0.1:%s/api/state"\n' \
        "$curl_bin" "$PORT"
    fi
    printf 'ExecStart="%s" --app="http://127.0.0.1:%s" "--user-data-dir=%s" --window-position="%s" --start-fullscreen --no-first-run --no-default-browser-check\n' \
      "$browser" "$PORT" "$CHROME_PROFILE" "$position"
    printf '%s\n' \
      'Restart=on-failure' \
      'RestartSec=2' \
      '' \
      '[Install]' \
      'WantedBy=default.target'
  } > "$dest"
  chmod 0644 "$dest"
}

# --- Plugin de Spotatui -----------------------------------------------------
printf '== Plugin de Spotatui ==\n'
mkdir -p -- "$(dirname -- "$PLUGIN_DEST")"
backup_if_exists "$PLUGIN_DEST"
install -m 0644 -- "$PLUGIN_SRC" "$PLUGIN_DEST"
printf '  Instalado: %s\n' "$PLUGIN_DEST"

# --- Lanzador del menu de aplicaciones --------------------------------------
printf '\n== Lanzador .desktop ==\n'
mkdir -p -- "$(dirname -- "$DESKTOP_DEST")"
backup_if_exists "$DESKTOP_DEST"
{
  printf '%s\n' \
    '[Desktop Entry]' \
    'Type=Application' \
    'Version=1.0' \
    'Name=Spotatui Visualizer' \
    'GenericName=Music visualizer' \
    'Comment=Visualizador local conectado a Spotatui' \
    "Exec=\"$ROOT/run.sh\"" \
    "Path=$ROOT" \
    'Terminal=false' \
    'Categories=AudioVideo;Audio;Player;' \
    'StartupNotify=false' \
    'Icon=audio-x-generic'
} > "$DESKTOP_DEST"
chmod 0644 "$DESKTOP_DEST"
printf '  Instalado: %s\n' "$DESKTOP_DEST"

# --- Servicio systemd de usuario -------------------------------------------
printf '\n== Servicio systemd de usuario ==\n'
mkdir -p -- "$UNIT_DIR"
backup_if_exists "$UNIT_DEST"
render_service "$SERVICE_TEMPLATE" "$UNIT_DEST"
printf '  Instalado: %s\n' "$UNIT_DEST"

SYSTEMD_READY=0
if systemd_available; then
  SYSTEMD_READY=1
  if systemctl --user daemon-reload; then
    if systemctl --user enable --now spotatui-visualizer.service; then
      printf '  Servicio activado y arrancado.\n'
    else
      warn "No se pudo activar spotatui-visualizer.service; revisa: systemctl --user status spotatui-visualizer.service"
    fi
  else
    warn "systemctl --user daemon-reload fallo; la unidad queda instalada para el proximo inicio de sesion."
  fi
else
  warn "systemd de usuario no disponible: la unidad queda instalada, pero no se activo."
  warn "Puedes arrancar el visualizer con $ROOT/run.sh."
fi

# --- Kiosco opcional --------------------------------------------------------
KIOSK_INSTALLED=0
if [[ "$KIOSK_MODE" == "ask" ]]; then
  if [[ -t 0 ]]; then
    reply=""
    read -r -p $'\n¿Instalar el autostart del kiosco (Chrome a pantalla completa)? [s/N] ' reply || reply=""
    if [[ "$reply" =~ ^[sSyY] ]]; then
      KIOSK_MODE="yes"
    else
      KIOSK_MODE="no"
    fi
  else
    KIOSK_MODE="no"
  fi
fi

if [[ "$KIOSK_MODE" == "yes" ]]; then
  printf '\n== Kiosco opcional ==\n'
  if [[ -z "$BROWSER_BIN" ]]; then
    warn "Se omite el kiosco: no hay Google Chrome ni Chromium."
  else
    backup_if_exists "$KIOSK_UNIT_DEST"
    write_kiosk_unit "$KIOSK_UNIT_DEST" "$BROWSER_BIN" "$CURL_BIN" "$KIOSK_POSITION"
    printf '  Instalado: %s\n' "$KIOSK_UNIT_DEST"
    printf '  Navegador: %s\n' "$BROWSER_BIN"
    printf '  Posicion:  %s\n' "$KIOSK_POSITION"
    KIOSK_INSTALLED=1

    if (( SYSTEMD_READY )); then
      if systemctl --user daemon-reload \
        && systemctl --user enable --now spotatui-visualizer-kiosk.service; then
        printf '  Kiosco activado y arrancado.\n'
      else
        warn "No se pudo activar el kiosco; revisa: systemctl --user status spotatui-visualizer-kiosk.service"
      fi
    else
      warn "systemd de usuario no disponible: el kiosco queda instalado sin activar."
    fi
  fi
fi

# --- Resumen ----------------------------------------------------------------
cat <<EOF

== Resumen ==
  Proyecto:  $ROOT
  Plugin:    $PLUGIN_DEST
  Lanzador:  $DESKTOP_DEST
  Unidad:    $UNIT_DEST
EOF

if (( KIOSK_INSTALLED )); then
  cat <<EOF
  Kiosco:    $KIOSK_UNIT_DEST
EOF
fi

cat <<EOF

  Abrir a mano:      $ROOT/run.sh
  Estado del puente: systemctl --user status spotatui-visualizer.service
  Registro:          journalctl --user -u spotatui-visualizer.service -f

Reinicia Spotatui para que cargue el plugin visualizer-bridge.lua.
Si el servicio ya estaba en marcha, la nueva unidad se aplica en el proximo
arranque de sesion (o con: systemctl --user restart spotatui-visualizer.service).

El kiosco comparte el perfil de Chrome con run.sh: no los uses a la vez.
Para desinstalar sin tocar el plugin: $ROOT/uninstall.sh --keep-plugin
EOF

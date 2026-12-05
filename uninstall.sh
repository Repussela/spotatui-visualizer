#!/usr/bin/env bash
# Desinstala Spotatui Visualizer para el usuario actual. No usa sudo.
#
# No borra el proyecto, los backups .bak ni la configuracion de Spotatui.
# El plugin solo se elimina si lo confirmas; --keep-plugin lo conserva.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

KEEP_PLUGIN=0
PURGE_CACHE=0

CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"

PLUGIN_DEST="$CONFIG_HOME/spotatui/plugins/visualizer-bridge.lua"
DESKTOP_DEST="$DATA_HOME/applications/spotatui-visualizer.desktop"
UNIT_DIR="$CONFIG_HOME/systemd/user"
UNIT_DEST="$UNIT_DIR/spotatui-visualizer.service"
KIOSK_UNIT_DEST="$UNIT_DIR/spotatui-visualizer-kiosk.service"
CACHE_DIR="$CACHE_HOME/spotatui-visualizer"

usage() {
  cat <<'EOF'
Uso: ./uninstall.sh [opciones]

Opciones:
  --keep-plugin     Conserva el plugin de Spotatui (no pregunta).
  --purge-cache     Borra ~/.cache/spotatui-visualizer (incluye el perfil de
                    Chrome del visualizer y analysis.json). No se borra por defecto.
  -h, --help        Muestra esta ayuda.

Desinstala la unidad systemd de usuario, la unidad opcional del kiosco y el
lanzador .desktop. Pregunta antes de borrar el plugin. Nunca borra el proyecto
ni los backups .bak.
EOF
}

warn() { printf 'Aviso: %s\n' "$*" >&2; }

for arg in "$@"; do
  case "$arg" in
    --keep-plugin) KEEP_PLUGIN=1 ;;
    --purge-cache) PURGE_CACHE=1 ;;
    -h|--help) usage; exit 0 ;;
    *)
      printf 'Opcion desconocida: %s\n\n' "$arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

printf 'Spotatui Visualizer - desinstalacion local\n\n'

systemd_available() {
  command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1
}

remove_path() {
  local path="$1"
  if [[ -e "$path" || -L "$path" ]]; then
    rm -f -- "$path"
    printf '  Eliminado: %s\n' "$path"
  else
    printf '  No existe: %s\n' "$path"
  fi
}

# --- Servicios --------------------------------------------------------------
printf '== Servicios systemd de usuario ==\n'
if systemd_available; then
  for unit in spotatui-visualizer-kiosk.service spotatui-visualizer.service; do
    systemctl --user disable --now "$unit" >/dev/null 2>&1 || true
  done
  printf '  Servicios detenidos y desactivados (si estaban activos).\n'
else
  warn "systemd de usuario no disponible; solo se eliminan los archivos de unidad."
fi

remove_path "$KIOSK_UNIT_DEST"
remove_path "$UNIT_DEST"

if systemd_available; then
  if systemctl --user daemon-reload; then
    printf '  systemctl --user daemon-reload completado.\n'
  else
    warn "systemctl --user daemon-reload fallo; ejecutalo manualmente."
  fi
fi

# --- Lanzador .desktop ------------------------------------------------------
printf '\n== Lanzador .desktop ==\n'
remove_path "$DESKTOP_DEST"
if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "$DATA_HOME/applications" ]]; then
  update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
fi

# --- Plugin de Spotatui -----------------------------------------------------
printf '\n== Plugin de Spotatui ==\n'
remove_plugin=0
if (( KEEP_PLUGIN )); then
  printf '  Conservado por --keep-plugin: %s\n' "$PLUGIN_DEST"
elif [[ -e "$PLUGIN_DEST" ]]; then
  if [[ -t 0 ]]; then
    reply=""
    read -r -p "  ¿Borrar el plugin $PLUGIN_DEST? [s/N] " reply || reply=""
    if [[ "$reply" =~ ^[sSyY]$ ]]; then
      remove_plugin=1
    fi
  else
    printf '  Entrada no interactiva: se conserva el plugin.\n'
    printf '  Usa --keep-plugin para no ver este aviso o borralo a mano si lo deseas.\n'
  fi
  if (( remove_plugin )); then
    rm -f -- "$PLUGIN_DEST"
    printf '  Eliminado: %s\n' "$PLUGIN_DEST"
  else
    printf '  Conservado: %s\n' "$PLUGIN_DEST"
  fi
else
  printf '  No existe: %s\n' "$PLUGIN_DEST"
fi

# --- Cache ------------------------------------------------------------------
printf '\n== Cache ==\n'
if (( PURGE_CACHE )); then
  if [[ -e "$CACHE_DIR" ]]; then
    rm -rf -- "$CACHE_DIR"
    printf '  Eliminada: %s\n' "$CACHE_DIR"
  else
    printf '  No existe: %s\n' "$CACHE_DIR"
  fi
else
  printf '  Conservada: %s\n' "$CACHE_DIR"
  printf '  Usa --purge-cache para borrarla (perfil de Chrome, analysis.json y ajustes).\n'
fi

# --- Resumen ----------------------------------------------------------------
cat <<EOF

== Resumen ==
  Proyecto conservado: $ROOT
  Backups .bak:        se conservan junto a cada archivo sustituido.
  Config de Spotatui:  $CONFIG_HOME/spotatui (el resto no se toca).

Reinicia Spotatui para que deje de cargar el plugin.
EOF

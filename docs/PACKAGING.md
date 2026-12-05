# Empaquetado e instalación

Spotatui Visualizer se instala **para el usuario actual** y sin `sudo`. El
código se queda en el proyecto; el instalador solo copia el plugin de Spotatui y
crea un lanzador y unidades de systemd que apuntan a la ruta absoluta del
proyecto.

> Importante: si mueves o renombras la carpeta del proyecto después de instalar,
> vuelve a ejecutar `./install.sh`. Las unidades guardan rutas absolutas.

## Qué instala

| Elemento | Origen | Destino |
|---|---|---|
| Plugin de Spotatui | `plugin/visualizer-bridge.lua` | `~/.config/spotatui/plugins/visualizer-bridge.lua` |
| Lanzador de escritorio | generado por `install.sh` | `~/.local/share/applications/spotatui-visualizer.desktop` |
| Servicio del puente | `spotatui-visualizer.service` | `~/.config/systemd/user/spotatui-visualizer.service` |
| Kiosco (opcional) | generado por `install.sh` | `~/.config/systemd/user/spotatui-visualizer-kiosk.service` |

Se respetan `XDG_CONFIG_HOME`, `XDG_DATA_HOME` y `XDG_CACHE_HOME` si están
definidas. La caché y el perfil de Chrome viven en
`~/.cache/spotatui-visualizer/`.

## Requisitos

- Linux con sesión gráfica (para el kiosco) y, preferiblemente, systemd de
  usuario.
- Python 3.10 o posterior. La unidad usa `/usr/bin/python3`; si tu Python está
  en otra ruta, edita `ExecStart` después de instalar.
- Google Chrome o Chromium para el modo app. Sin ellos, `run.sh` recurre a
  `xdg-open`.
- `curl` para que `run.sh` espere al servidor (y para el kiosco).
- Spotatui Desktop 0.48 o posterior con scripting habilitado.
- `ffmpeg` es opcional: solo se usa para estimar BPM.

## Instalación con el script

Desde la raíz del proyecto:

```sh
cd "/ruta/a/spotatui-visualizer"
chmod +x install.sh uninstall.sh
./install.sh
```

El script:

1. Comprueba `python3` y busca Google Chrome o Chromium.
2. Copia el plugin y crea el directorio de Spotatui si no existe.
3. Genera el lanzador `.desktop` con la ruta absoluta de `run.sh`.
4. Copia la unidad systemd sustituyendo `WorkingDirectory` y `ExecStart` por la
   ruta real del proyecto.
5. Ejecuta `systemctl --user daemon-reload` y
   `systemctl --user enable --now spotatui-visualizer.service` si systemd de
   usuario está disponible. Si no, avisa y deja los archivos instalados.
6. Pregunta si quieres el kiosco (solo si hay terminal interactiva; por defecto
   **no**).

Antes de sustituir un plugin, un `.desktop` o una unidad existente guarda una
copia al lado: `archivo.bak`. Si ese `.bak` ya existía, usa
`archivo.bak.AAAAMMDD-HHMMSS`.

### Opciones

```sh
./install.sh --no-kiosk
./install.sh --kiosk
./install.sh --kiosk --kiosk-position=1920,0
```

| Opción | Efecto |
|---|---|
| `--kiosk` | Instala y activa el kiosco de Chrome a pantalla completa. |
| `--no-kiosk` | No instala el kiosco ni pregunta. |
| `--kiosk-position=X,Y` | Coloca la ventana del kiosco en esas coordenadas. |
| `-h`, `--help` | Ayuda. |

También puedes usar `VIZ_KIOSK_POSITION=1920,0 ./install.sh --kiosk`.

Al terminar, **reinicia Spotatui** para que cargue el plugin. Comprueba el
puente con:

```sh
systemctl --user status spotatui-visualizer.service
curl -s http://127.0.0.1:47621/api/state
```

El lanzador aparece en el menú de aplicaciones como **Spotatui Visualizer**.

## Instalación manual

Equivale a lo que hace el script, por si prefieres controlar cada paso.

### 1. Plugin

```sh
mkdir -p ~/.config/spotatui/plugins
cp plugin/visualizer-bridge.lua ~/.config/spotatui/plugins/
```

### 2. Lanzador

Crea `~/.local/share/applications/spotatui-visualizer.desktop`:

```ini
[Desktop Entry]
Type=Application
Version=1.0
Name=Spotatui Visualizer
Comment=Visualizador local conectado a Spotatui
Exec="/ruta/a/spotatui-visualizer/run.sh"
Path=/ruta/a/spotatui-visualizer
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupNotify=false
Icon=audio-x-generic
```

Las comillas en `Exec` son necesarias si la ruta tiene espacios.

### 3. Servicio systemd de usuario

Copia `spotatui-visualizer.service` y edita `WorkingDirectory=` y
`ExecStart=` con tu ruta absoluta:

```sh
mkdir -p ~/.config/systemd/user
cp spotatui-visualizer.service ~/.config/systemd/user/
```

```ini
[Service]
Type=simple
WorkingDirectory=/ruta/a/spotatui-visualizer
ExecStart=/usr/bin/python3 "/ruta/a/spotatui-visualizer/server.py" --port 47621
Restart=on-failure
RestartSec=2
```

`WorkingDirectory` va sin comillas (systemd admite espacios ahí); la ruta del
script en `ExecStart` sí va entre comillas. No uses rutas relativas.

Actívalo:

```sh
systemctl --user daemon-reload
systemctl --user enable --now spotatui-visualizer.service
```

### 4. Sin systemd

El visualizer no depende de systemd para funcionar:

```sh
./run.sh
# o solo el puente, sin navegador:
python3 server.py --port 47621
```

## Arranque automático

`WantedBy=default.target` hace que la unidad arranque al iniciar la sesión del
usuario. Para comprobarlo o controlarlo:

```sh
systemctl --user is-enabled spotatui-visualizer.service
systemctl --user restart spotatui-visualizer.service
systemctl --user disable --now spotatui-visualizer.service
journalctl --user -u spotatui-visualizer.service -f
```

El servicio solo levanta el puente en `127.0.0.1:47621`; no abre ninguna
ventana. El lanzador del menú o el kiosco se encargan del navegador.

Si quieres que el puente arranque al encender el equipo aunque no inicies
sesión gráfica:

```sh
loginctl enable-linger "$USER"
```

Eso no basta para el kiosco: Chrome necesita una sesión gráfica y sus variables
`DISPLAY`/`WAYLAND_DISPLAY`. Para el kiosco, inicia sesión normalmente.

No mezcles el servicio con otra unidad que ejecute `run.sh`: ambos intentarían
usar el puerto 47621. El segundo servidor falla, pero es mejor tener una sola
forma de arranque. Si usas el lanzador del menú con el servicio activo, el
navegador se conecta al servidor que ya está en marcha.

Alternativa de escritorio (sin systemd): copia el `.desktop` a
`~/.config/autostart/`. No lo hagas a la vez que el servicio.

## Kiosco en una pantalla concreta

El kiosco es **opcional**. `install.sh` lo pregunta y, si no hay terminal
interactiva, no lo instala. Para activarlo:

```sh
./install.sh --kiosk --kiosk-position=1920,0
```

La unidad generada arranca Chrome/Chromium con:

- `--app=http://127.0.0.1:47621`
- `--user-data-dir=~/.cache/spotatui-visualizer/chrome` (el mismo perfil que
  `run.sh`, para conservar ajustes)
- `--window-position=X,Y`
- `--start-fullscreen`
- `--no-first-run --no-default-browser-check`

`--start-fullscreen` ocupa el monitor donde cae la ventana. La posición se mide
en píxeles desde la esquina superior izquierda del escritorio virtual:

| Disposición | Posición |
|---|---|
| Monitor único | `0,0` |
| Segundo monitor a la derecha de uno de 1920 px | `1920,0` |
| Segundo monitor a la izquierda (según el compositor) | `-1920,0` |
| Monitor superior | `0,-1080` |

Averigua la geometría con la configuración de pantallas de tu escritorio o,
en X11, con `xrandr`. Cambiar de pantalla es volver a ejecutar el instalador
(guarda `.bak`) o editar `ExecStart` y reiniciar:

```sh
systemctl --user daemon-reload
systemctl --user restart spotatui-visualizer-kiosk.service
systemctl --user status spotatui-visualizer-kiosk.service
```

Para detenerlo sin desinstalarlo:

```sh
systemctl --user disable --now spotatui-visualizer-kiosk.service
```

### Ejemplo manual de la unidad del kiosco

```ini
[Unit]
Description=Spotatui Visualizer kiosk (Chrome/Chromium)
After=spotatui-visualizer.service
Wants=spotatui-visualizer.service

[Service]
Type=simple
ExecStartPre=/usr/bin/curl --silent --fail --retry 30 --retry-delay 1 \
  --retry-connrefused http://127.0.0.1:47621/api/state
ExecStart=/usr/bin/google-chrome --app=http://127.0.0.1:47621 \
  --user-data-dir=%h/.cache/spotatui-visualizer/chrome \
  --window-position=1920,0 --start-fullscreen \
  --no-first-run --no-default-browser-check
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
```

`%h` es el directorio home del usuario. En una unidad de usuario también
funciona una ruta absoluta.

### Wayland y el posicionamiento

Bajo Wayland, algunos compositores (GNOME, por ejemplo) ignoran
`--window-position` para ventanas nuevas. Opciones:

- Iniciar la sesión en X11/Xorg, donde el posicionamiento funciona de forma
  más fiable.
- Forzar Chrome por XWayland: añade `--ozone-platform=x11` al `ExecStart`.
- Usar las reglas de ventanas del compositor (KDE, Sway, Hyprland, etc.) para
  colocar la ventana en el monitor deseado.

Comprueba también que el monitor esté conectado y activo antes de que arranque
el kiosco; si no, Chrome puede abrirse en el monitor principal.

## Evitar que se apague la pantalla

El visualizer no reproduce vídeo, así que el navegador puede no inhibir el
salvapantallas por sí solo.

### GNOME

```sh
gsettings set org.gnome.desktop.session idle-delay 0
gsettings set org.gnome.desktop.screensaver lock-enabled false
gsettings set org.gnome.desktop.screensaver idle-activation-enabled false
```

`idle-delay 0` desactiva el apagado por inactividad. Desactivar el bloqueo tiene
implicaciones de seguridad; si el equipo es compartido, valora solo
`idle-delay` y un salvapantallas sin bloqueo. Para volver a los valores
habituales:

```sh
gsettings reset org.gnome.desktop.session idle-delay
gsettings reset org.gnome.desktop.screensaver lock-enabled
gsettings reset org.gnome.desktop.screensaver idle-activation-enabled
```

### systemd-inhibit

Puedes envolver el navegador del kiosco para bloquear el idle mientras esté
abierto. En `ExecStart`:

```ini
ExecStart=/usr/bin/systemd-inhibit --what=idle --who=spotatui-visualizer \
  --why="Kiosco del visualizer" --mode=block \
  /usr/bin/google-chrome --app=http://127.0.0.1:47621 \
  --user-data-dir=%h/.cache/spotatui-visualizer/chrome \
  --window-position=1920,0 --start-fullscreen
```

`--what=idle` evita el salvapantallas y el apagado por inactividad. Añade
`sleep` si también quieres impedir la suspensión del equipo:

```ini
--what=idle:sleep
```

Comprueba los inhibidores activos con:

```sh
systemd-inhibit --list
```

Debe tener acceso a logind; en una unidad de usuario normal suele funcionar.
Si `systemd-inhibit` no funciona en tu escritorio, usa `gsettings` o la
extensión Caffeine.

### X11

Como último recurso, en una sesión X11:

```sh
xset s off -dpms
```

No es persistente; tendrías que repetirlo al iniciar sesión.

## Desinstalación

```sh
./uninstall.sh
```

El script:

- detiene y desactiva las unidades de usuario (kiosco y puente) si systemd está
  disponible;
- elimina las dos unidades y el lanzador `.desktop`;
- ejecuta `systemctl --user daemon-reload`;
- **pregunta** antes de borrar el plugin de Spotatui.

El plugin se conserva si respondes que no, si no hay terminal interactiva, o si
pasas `--keep-plugin`:

```sh
./uninstall.sh --keep-plugin
```

La caché no se toca por defecto. Incluye el perfil de Chrome (ajustes,
`localStorage`) y `analysis.json`:

```sh
./uninstall.sh --purge-cache
```

Nunca se borra el proyecto ni los `.bak`. Si quieres una limpieza total, elimina
a mano los `.bak` que ya no necesites y, si lo deseas, la carpeta del proyecto.
Después de desinstalar, reinicia Spotatui para que deje de cargar el plugin.

### Desinstalación manual

```sh
systemctl --user disable --now spotatui-visualizer-kiosk.service 2>/dev/null || true
systemctl --user disable --now spotatui-visualizer.service 2>/dev/null || true
rm -f ~/.config/systemd/user/spotatui-visualizer-kiosk.service
rm -f ~/.config/systemd/user/spotatui-visualizer.service
rm -f ~/.local/share/applications/spotatui-visualizer.desktop
rm -f ~/.config/spotatui/plugins/visualizer-bridge.lua
systemctl --user daemon-reload
update-desktop-database ~/.local/share/applications 2>/dev/null || true
```

## Solución de problemas

### El puerto 47621 está ocupado

Síntomas: `OSError: [Errno 98] Address already in use`, el servicio entra en
bucle de reinicio o la página no se actualiza.

```sh
ss -ltnp 'sport = :47621'
# o, si no tienes ss:
lsof -i :47621
systemctl --user status spotatui-visualizer.service
```

Suele haber dos servidores: el servicio systemd y otro `run.sh`/`server.py`
abierto a mano. Detén uno:

```sh
systemctl --user stop spotatui-visualizer.service
# o mata solo el proceso duplicado que hayas identificado
```

No cambies el puerto salvo que sepas lo que haces: el plugin tiene
`http://127.0.0.1:47621/api/state` escrito en `plugin/visualizer-bridge.lua`.
Si lo cambias, actualiza también `run.sh` (`VIZ_PORT`), la unidad
(`--port`) y vuelve a copiar el plugin.

### FUSE no aplica aquí

Este proyecto no es un AppImage, un Flatpak ni una imagen squashfs: no monta
nada con FUSE y no necesita `libfuse`. Si viste un error de FUSE, viene de otra
aplicación. Lo que sí importa es que la carpeta del proyecto siga en la misma
ruta absoluta: las unidades no usan rutas relativas.

### El perfil de Chrome está bloqueado

Síntomas: Chrome no arranca, avisa de que el perfil está en uso, o el kiosco
queda en blanco. `run.sh` y el kiosco comparten
`~/.cache/spotatui-visualizer/chrome`.

```sh
# Cierra kiosco y ventanas del visualizer
systemctl --user stop spotatui-visualizer-kiosk.service
pkill -f 'chrome.*spotatui-visualizer'   # revisa antes qué procesos aparecen
```

Si no queda ningún Chrome usando ese perfil, elimina los restos:

```sh
rm -f ~/.cache/spotatui-visualizer/chrome/SingletonLock
rm -f ~/.cache/spotatui-visualizer/chrome/SingletonCookie
rm -f ~/.cache/spotatui-visualizer/chrome/SingletonSocket
```

No borres esos archivos mientras Chrome esté abierto. No ejecutes el kiosco y
`run.sh` a la vez: comparten perfil y puerto.

### El servicio no arranca

```sh
systemctl --user status spotatui-visualizer.service
journalctl --user -u spotatui-visualizer.service -n 100 --no-pager
```

Revisa:

- que `/usr/bin/python3` exista (la unidad lo usa explícitamente);
- que `WorkingDirectory` y la ruta de `server.py` sean correctas;
- que el puerto no esté ocupado;
- que el usuario tenga permiso de lectura sobre el proyecto y escritura en
  `~/.cache/spotatui-visualizer/`.

Si `systemctl --user` no está disponible (contenedores, sesiones sin systemd),
arranca con `./run.sh` o `python3 server.py --port 47621`.

### El puente no conecta (`bridge_connected: false`)

1. Comprueba que el plugin está en
   `~/.config/spotatui/plugins/visualizer-bridge.lua`.
2. Reinicia Spotatui: el plugin solo se carga al arrancar.
3. Verifica que Spotatui tiene scripting habilitado y la API 6.
4. Comprueba el puente:

   ```sh
   curl -s http://127.0.0.1:47621/api/state
   ```

5. Si el puerto responde pero no hay datos, reproduce algo en Spotatui y vuelve
   a mirar. El plugin reintenta cada segundo.

### El kiosco abre en el monitor equivocado

Ajusta `--window-position` o vuelve a instalar con
`--kiosk-position=X,Y`. En Wayland puede ignorarse; prueba X11, añade
`--ozone-platform=x11` o usa reglas del compositor. Asegúrate de que el monitor
está activo antes de iniciar el kiosco.

### El kiosco no encuentra Chrome

El instalador detecta `google-chrome`, `chromium` o `chromium-browser` y escribe
su ruta absoluta en la unidad. Si cambias de navegador, vuelve a ejecutar
`./install.sh --kiosk`. Si usas Chrome como Flatpak, la ruta y el directorio de
perfil son distintos; este instalador no lo configura.

### La pantalla se apaga o se bloquea

Aplica las opciones de `gsettings` o `systemd-inhibit` de la sección anterior.
Comprueba también la configuración de energía del escritorio y la BIOS/DPMS del
monitor.

### Verificar los archivos sin instalar

```sh
bash -n install.sh
bash -n uninstall.sh
systemd-analyze verify --user spotatui-visualizer.service
```

La unidad del kiosco se genera al instalar; si ya existe, puedes verificarla
igual:

```sh
systemd-analyze verify --user ~/.config/systemd/user/spotatui-visualizer-kiosk.service
```

`systemd-analyze` puede avisar de claves desconocidas en unidades de otros
paquetes; eso no afecta a estas unidades.

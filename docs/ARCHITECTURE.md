# Arquitectura — Spotatui Visualizer

Documento de la implementación actual (versión `0.18.0`). Explica las piezas, el
flujo de datos, las cachés, las decisiones y los límites reales del código.

## Vista general

```
┌──────────────────────────────────────────────────────────────┐
│ Spotatui Desktop                                             │
│ plugin/visualizer-bridge.lua                                 │
│  · spotatui.playback() cada 1 s                              │
│  · spotatui.get_lyrics() + fallback LRCLIB                   │
│  · spotatui.get_search_results() para la portada             │
│  · lee el token de ~/.cache/spotatui-visualizer/token        │
└──────────────────────┬───────────────────────────────────────┘
                       │ POST /api/state  (JSON, ≤ 1 MB)
                       │ X-Visualizer-Token: …
                       │ http://127.0.0.1:47621
                       ▼
┌──────────────────────────────────────────────────────────────┐
│ server.py — ThreadingHTTPServer                              │
│  · token local; STATE; configuración; rutas /api/*           │
│  · sirve index.html (inyecta el token), app.js y style.css   │
│                                                              │
│  analysis.py ──► netguard ──► iTunes Search                  │
│                              preview *.apple.com             │
│                              ffmpeg (decodifica)             │
│                                                              │
│  stats.py ──► ~/.local/state/spotatui/history/listens.jsonl  │
│           └─► ~/.cache/spotatui-visualizer/stats.sqlite      │
└──────────────────────┬───────────────────────────────────────┘
                       │ GET /api/state cada 180 ms
                       │ GET/PUT /api/config, /api/stats,
                       │ /api/cover, /api/analysis
                       ▼
┌──────────────────────────────────────────────────────────────┐
│ Chrome/Chromium lanzado por run.sh (--app)                   │
│  index.html + app.js + style.css                             │
│  · pinta pista, letra, progreso, barras y estadísticas       │
│  · calcula la paleta en un canvas                            │
│  · guarda ajustes en localStorage y en el servidor           │
└──────────────────────────────────────────────────────────────┘
```

El plugin también habla con LRCLIB a través de Spotatui. La etiqueta `<img>`
carga la portada directamente desde su CDN; el servidor solo la descarga para
extraer la paleta. El servidor no habla con Spotify.

## Responsabilidades por archivo

| Archivo | Responsabilidad |
|---|---|
| `plugin/visualizer-bridge.lua` | Vive dentro de Spotatui. Lee `spotatui.playback()`, normaliza la pista, resuelve la portada si el snapshot no trae `image_url`, pide letras a Spotatui y, si no hay, a LRCLIB. Publica el estado por HTTP local cada segundo y ante eventos (`start`, `track_change`, `playback_state_change`, `seek`). Lee el token del archivo local y lo envía en `X-Visualizer-Token`. |
| `server.py` | Servidor HTTP de loopback. Genera/carga el token local, mantiene un único `STATE` en memoria, autentica las APIs, sirve estáticos y expone estado, configuración, portada, análisis y estadísticas. También inyecta el token en `index.html`. |
| `netguard.py` | Cliente HTTP saliente común. Solo permite `http`/`https`, **no sigue redirecciones**, exige `200`, comprueba que la IP conectada sea pública (protege frente a DNS rebinding) y limita el tamaño de la respuesta. |
| `analysis.py` | Análisis opcional de tempo/energía/tono. Busca la canción en iTunes Search, descarga el preview público de 30 s, lo decodifica con `ffmpeg` y estima BPM, confianza, energía, brillo y tonalidad. Cachea en memoria y en disco. |
| `stats.py` | Índice incremental del historial local de Spotatui. Lee las líneas nuevas de `listens.jsonl`, las deduplica, las guarda en SQLite y calcula resúmenes por periodo, rankings, horas, días y rachas. |
| `recap.py` | Recap anual y logros sobre el índice de `stats.py`: totales, día/hora/mes más activos, rachas con fechas, artistas nuevos, “en este día” y umbrales de logros. |
| `art.py` | Búsqueda de carátulas en iTunes (600×600) con caché en memoria y disco; los artistas usan su álbum más conocido porque iTunes no devuelve foto de artista. |
| `server.py` (órdenes) | Cola en memoria de comandos de reproducción con caducidad (20 s) y tope (32). El plugin los recibe en la respuesta de su `POST /api/state`; el servidor no abre otro puerto ni habla con Spotify. |
| `server.py` (reproductor) | Caché de cola/disco actual y lista de dispositivos enviada por el plugin (`POST /api/player`) y adjunta a `GET /api/state`; el navegador pinta el modo Reproductor y puede pedir `transfer` para mover la reproducción. |
| `spotatui_info.py` | Lee `playback_engine`, `soloist_audio_quality` y `streaming_device_name` de `config.yml` de Spotatui para mostrar el motor en el reproductor; caché por mtime. |
| `translate.py` | Traducción y romanización bajo demanda de líneas de letra con Google Translate, por lotes y con reintento línea a línea si cambian los saltos. |
| `graph.py` | Construye el grafo local del modo Mapa a partir de `listens`, artistas, álbumes, pistas y contextos; añade nodos recomendados y convierte los artistas relacionados de Deezer en nodos/aristas. Sin llamadas a Spotify. |
| `video.py` | Busca un vídeo de YouTube para la canción (`<artist> <title> lyrics`), devuelve varios candidatos y los cachea. Solo lee la página pública de resultados; no descarga vídeo ni audio. |
| `stats.py`/web | `heatmap(365)` prepara el calendario diario; la web lo pinta como 53 semanas × 7 días. |
| `history_import.py` | Importa el historial oficial de Spotify (extendido, clásico, podcasts y audiolibros), con ZIP seguro, previsualización y la misma deduplicación que `stats.py`. |
| `lyrics.py` | Cadena de respaldo de letras: LRCLIB, NetEase (LRC), Genius (texto HTML) y Lyrics.ovh, con caché mensual, orden configurable y parser LRC compartido. |
| `related.py` | Artistas parecidos vía Deezer para el top del periodo: dos consultas por semilla (búsqueda + relacionados), ejecución en paralelo y caché mensual. Aislado de `/api/insights` para que la red no bloquee las estadísticas locales. |
| `insights.py` | Contextos escuchados, fuentes, escucha completa y recomendaciones locales (redescubre, joyas ocultas, artistas nuevos y artistas que suenan juntos). |
| `web/index.html` | Esqueleto del DOM: cabecera, panel de pista, panel de letra, panel de estadísticas, recap, progreso, espectro y ajustes. Incluye el meta `viz-token` que el servidor rellena y los `?v=12` de caché. La lista de modos la genera `app.js`. |
| `web/app.js` | Lógica de cliente: envoltorio `api()` con token, polling de estado, render de pista/letra, karaoke, reloj con corrección de deriva, petición de análisis, paleta desde la portada, UI de estadísticas, recap, mapa y Flow, selector de dispositivos, sincronización de configuración, desfase por canción, modos y atajos. |
| `web/style.css` | Layout general y variantes por modo mediante `.app[data-mode="…"]`, incluidas las tarjetas y barras de estadísticas. |
| `run.sh` | Arranca `server.py`, espera a que `/api/state` responda y lanza Chrome/Chromium en modo `--app` con un perfil dedicado en la caché. Si no hay navegador compatible, usa `xdg-open`. |
| `install.sh`, `uninstall.sh`, `spotatui-visualizer.service` | Instalación local: plugin en Spotatui, lanzador `.desktop`, servicio systemd de usuario y kiosco opcional. Véase `docs/PACKAGING.md`. |
| `tests/test_server.py` | Pruebas del servidor: token, endpoints públicos, POST del plugin, configuración y rechazo de destinos locales/privados en el proxy de portadas. |
| `tests/test_analysis.py` | Pruebas de BPM, análisis espectral y normalización de la clave de caché. |
| `tests/test_stats.py` | Pruebas del índice de historial: ingesta incremental, deduplicación, periodos, episodios, agregados y calendario. |
| `tests/test_graph.py` | Pruebas del grafo: nodos/aristas locales, recomendaciones y artistas relacionados. |
| `tests/test_video.py` | Pruebas de la búsqueda de vídeo: candidatos, caché y fallos sin resultados. |
| `tests/test_recap.py` | Pruebas del recap y los logros: rango anual, rachas, artistas nuevos y “en este día”. |
| `README.md`, `ROADMAP.md`, `docs/` | Documentación y planificación; no participan en ejecución. |

## Flujo de datos

1. **Arranque del servidor.** `server.py` crea o carga el token en
   `~/.cache/spotatui-visualizer/token` (permisos `0600`). Sirve `/` inyectando
   ese token en `<meta name="viz-token">`, y publica `/api/health` y
   `/api/version` sin autenticación.
2. **Arranque del plugin.** Al cargarse lee el token del mismo archivo, registra
   los eventos de Spotatui y un intervalo de 1 s. En cada tick vuelve a
   publicar; así el navegador puede abrirse después que Spotatui y recuperar el
   estado en menos de un segundo.
3. **Cambio de pista.** El plugin compara `uri` (o título + artistas) con la
   pista activa. Si cambió, limpia portada y letra, lanza la búsqueda de portada
   y de letra, y publica de inmediato.
4. **Construcción y envío del estado.** `publish()` arma `bridge_version = 1`,
   `track`, `is_playing`, `progress_ms`, `duration_ms` y `lyrics`, y lo envía a
   `http://127.0.0.1:47621/api/state` con `X-Visualizer-Token`.
5. **Recepción.** El servidor exige token válido, `Content-Length` entre 1 y
   1 000 000 bytes, un objeto JSON y `bridge_version == 1`. Si `track` o
   `lyrics` no son objetos, los normaliza. Añade `updated_at_ms` con la hora de
   recepción y reemplaza **todo** el `STATE`.
6. **Lectura y reloj.** La página hace `GET /api/state` cada 180 ms con el
   token. El servidor copia el estado y calcula
   `bridge_connected = now - updated_at_ms < 3000`. La página extrapola la
   posición con `updated_at_ms` y su reloj, y corrige la deriva suavemente
   (`driftMs`, máximo ±900 ms) para que el karaoke no salte.
7. **Portada y paleta.** La etiqueta `<img>` carga directamente
   `track.cover_url`. Para extraer colores, `app.js` pide la misma URL a
   `/api/cover`; el servidor la descarga con `netguard`, y el canvas local de
   56×56 agrupa colores por tono. Se aplican un acento, un secundario y tres
   colores de ambiente como variables CSS. Si falla, se usa una paleta estable
   derivada de la pista.
8. **Análisis.** Al cambiar de pista, `app.js` llama a
   `GET /api/analysis?artist=…&title=…&duration_ms=…`. El servidor consulta su
   caché; si no hay entrada, busca el preview, lo descarga con `netguard`, lo
   decodifica con `ffmpeg` y estima las features. El BPM se usa para el pulso y
   la energía para la amplitud de las barras. Es opcional: si falla, todo lo
   demás sigue.
9. **Letra.** El plugin intenta primero `spotatui.get_lyrics()`. Si Spotatui no
   devuelve líneas, consulta LRCLIB con el primer artista y el título. Las
   líneas viajan dentro del POST como `lyrics.lines`; la página las sincroniza
   con `progress_ms`, el desfase global o el desfase por canción, y rellena la
   línea o las palabras según los tiempos disponibles.
10. **Estadísticas.** El modo `stats` pide `GET /api/stats?period=…`. El
    servidor ejecuta `stats.refresh()` (lee solo lo añadido a
    `listens.jsonl`), consulta el índice SQLite y devuelve `summary` y `daily`.
    La página pinta tarjetas y se refresca cada 60 s mientras el modo está
    activo.
11. **Configuración.** `app.js` carga primero `localStorage`; después pide
    `GET /api/config`. Si el servidor tiene configuración guardada, sus valores
    mandan; si no, la copia local se envía con `PUT /api/config` (debounce de
    400 ms). El servidor valida, recorta y escribe
    `~/.config/spotatui-visualizer/config.json`.
12. **Estáticos.** `/`, `/index.html`, `/app.js` y `/style.css` se sirven desde
    `web/` con `Cache-Control: no-store`; los `?v=10` del HTML son un seguro
    extra contra cachés antiguas.

## Cachés y almacenamiento

| Caché / dato | Dónde | Clave | Vigencia / límite | Contenido |
|---|---|---|---|---|
| Token local | `~/.cache/spotatui-visualizer/token` | Único | Persistente; `0600` | Secreto compartido por la página y el plugin |
| Configuración | `~/.config/spotatui-visualizer/config.json` y una copia en `localStorage` | `spotatui-visualizer:config` en el navegador | Persistente | Modo, líneas, desfase global, intensidad, efectos, tempo, visibilidad y `offsets` por canción |
| Estado de reproducción | Memoria de `server.py` (`STATE`) | Única, global | Hasta el siguiente POST; se pierde al reiniciar | Pista, progreso, duración, letras y `updated_at_ms` |
| Portadas | Memoria de `server.py` (`COVER_CACHE`) | URL exacta | 1 h; máximo 32 imágenes; 8 MiB por imagen | Bytes de la imagen y su `Content-Type` |
| Análisis en memoria | Memoria de `analysis.py` (`MEMORY`) | `artista\|título\|segundos` normalizados | 30 días; sin límite explícito de entradas | Resultado completo del análisis |
| Análisis en disco | `$XDG_CACHE_HOME/spotatui-visualizer/analysis.json` o `~/.cache/spotatui-visualizer/analysis.json` | Igual que la anterior | 30 días; máximo 500 entradas | Claves y resultados de análisis |
| Índice de estadísticas | `$XDG_CACHE_HOME/spotatui-visualizer/stats.sqlite` o `~/.cache/spotatui-visualizer/stats.sqlite` (+ `-wal`/`-shm`) | Ruta del historial en `sources` | Persistente; crece con el historial | Copia indexada de las escuchas, artistas y offsets de lectura |
| Estadísticas en la página | Memoria de `app.js` | Periodo | 15 s entre peticiones; refresco forzado cada 60 s en modo `stats` | Último `summary`/`daily` recibido |
| Análisis en la página | `analysisCache` (Map) | `artistas\|título` | Duración de la pestaña | Último resultado recibido |
| Caché HTTP del navegador | Perfil de Chrome de `run.sh` | URL de portada / respuestas | Según cabeceras; el proxy de portada envía 1 h | Copias gestionadas por Chrome |

La letra no se cachea en disco desde este proyecto: vive en la memoria del
plugin y en el `STATE` del servidor. El historial original de Spotatui no se
modifica; `stats.py` solo lo lee y mantiene su propio índice.

## Decisiones de diseño

### Sin captura de audio

La música puede sonar en otro equipo o en el móvil. Capturar audio en el
servidor no sería posible ni fiable, y añadiría permisos y latencia. Por eso el
visualizer es un **consumidor de metadatos**: pista, progreso, letra y portada.
Las barras no son un espectro real; son una animación coherente con el estado y
el tiempo.

### Paleta desde la portada

La portada es la única señal visual estable de la canción. Se extrae en el
navegador, no en el servidor, para no añadir una dependencia de imagen (Pillow)
ni enviar píxeles a un servicio externo. El proxy `/api/cover` existe para que
el canvas pueda leer los píxeles sin quedar "tainted" por CORS. Si no hay
portada, color legible o red, se usa una paleta determinista derivada del
título/URI.

### BPM desde un preview público

Sin audio local, la única forma de estimar tempo es buscar un preview de 30 s en
iTunes y analizarlo. `ffmpeg` decodifica a PCM mono de 8 kHz; el BPM sale de la
autocorrelación de la envolvente de ataques, y la tonalidad de un perfil de
croma. Es una **estimación**: puede confundir mitad/doble tempo y no está
alineada con la fase de la canción. Si no hay coincidencia, `ffmpeg` o red, se
devuelve `404` y el pulso sigue con la letra y el progreso.

### Token local y salidas controladas

El token evita que una página web cualquiera pueda leer o escribir la API local
sin conocerlo. `netguard` cierra la otra mitad: las descargas salientes no
siguen redirecciones, solo aceptan `200`, comprueban la IP conectada y tienen
límite de tamaño. El token **no** es una frontera entre procesos del mismo
equipo: `/` se sirve sin autenticación y contiene el token inyectado.

### Un solo estado, polling y reloj suavizado

Un único `STATE` global y un `GET` cada 180 ms bastan para una pantalla local y
evitan mantener conexiones, sesiones o WebSockets. La posición se extrapola con
`updated_at_ms` y se corrige la deriva para que el karaoke no acumule error. A
cambio, el último POST gana y no hay multi-cliente real.

### Estadísticas con índice incremental

`listens.jsonl` puede crecer mucho; parsearlo entero en cada petición sería
caro. `stats.py` guarda el offset, tamaño, mtime e inodo de la última lectura y
solo procesa bytes nuevos, con una clave de deduplicación. SQLite permite
responder agregados sin recorrer el archivo. El coste es un índice local más que
contiene metadatos de escucha (véase `PRIVACY.md`).

### Configuración en servidor y desfase por canción

La copia del servidor permite que el modo y los ajustes sobrevivan a otro perfil
de Chrome, y el desfase por canción evita corregir la letra una y otra vez. El
servidor sanea los valores y recorta los rangos; la copia local sigue
funcionando si el servidor no está disponible.

## Límites actuales

| Límite | Situación real |
|---|---|
| Usuarios / clientes | Un solo usuario y un solo `STATE` global. Dos pestañas o dos reproductores se pisan; el último POST gana. |
| Red | El servidor escucha solo en `127.0.0.1` (por defecto, puerto 47621). No es accesible desde la LAN. |
| TLS | No hay TLS en el puerto local. El tráfico no sale del equipo, pero otro proceso local puede leerlo. |
| Token | Protege frente a llamadas ciegas sin token, no frente a procesos locales: `/`, `/app.js` y `/style.css` son públicos y `/` inyecta el token. Además, cualquier ruta autorizada acepta `?t=` (pensado para `<img>`), así que una URL con token puede quedar en historiales o registros. |
| Endpoints públicos | `/api/health` y `/api/version` no requieren token. Los estáticos tampoco. |
| Estadísticas | Leer `/api/stats` recorre el historial y crea/actualiza `stats.sqlite` con títulos, artistas, álbumes, URIs y timestamps. No hay interruptor de privacidad para ello; solo se ejecuta al pedir el endpoint o abrir el modo `stats`. |
| Formato del historial | `stats.py` asume el formato de `listens.jsonl` (una línea JSON por escucha). Cambios de esquema, pausas, episodios o zonas horarias pueden requerir ajustes; la zona local se calcula al indexar. |
| Índice de estadísticas | El primer análisis puede tardar si el historial es grande; después solo lee lo añadido. No vigila el archivo en segundo plano: se actualiza cuando se pide `/api/stats`. |
| Configuración | El servidor descarta claves desconocidas y modos que no estén en su conjunto `MODES`. Si añades un modo solo en el frontend, el servidor lo guardará como `cover`. |
| Permisos | El token se crea `0600`; `config.json`, `analysis.json` y `stats.sqlite` usan los permisos por defecto del sistema (sin `chmod` restrictivo). |
| Estado | No se persiste: reiniciar el servidor lo vacía. El cuerpo del POST está limitado a 1 MB; la configuración a 200 KB. |
| Letras | Sin caché en disco ni límite de líneas; comparten el megabyte del POST con el resto del estado. |
| Análisis | Un `ANALYSIS_LOCK` serializa los análisis; uno lento puede retrasar a los demás hasta agotar los timeouts (8 s de búsqueda + 8 s de descarga + 30 s de `ffmpeg`). |
| Portada / descargas | Solo `http`/`https`, sin redirecciones, IP final pública, máximo 8 MiB de portada y 6 MiB de preview; `netguard` usa timeout de 8 s. |
| Navegador | El arranque cómodo asume Chrome o Chromium; `run.sh` cae a `xdg-open` si no los encuentra. La UI usa `createImageBitmap`, canvas y `color-mix`. |
| Tempo / letras | El interruptor «Seguir el tempo» solo controla si el BPM marca el pulso; «Mostrar letra» solo oculta el panel. Ninguno detiene las peticiones de análisis o de letras (ver `PRIVACY.md`). |

## Cómo añadir un modo

Un modo visual toca el frontend y, desde la configuración en servidor, también
la lista de modos válidos del backend.

### 1. Registrar el modo en `web/app.js` y `server.py`

En `web/app.js`, añade una entrada al array `MODES`:

```js
const MODES = [
  { id: "cover", label: "Portada + letra", hint: "…" },
  // …
  { id: "nuevo", label: "Nuevo", hint: "Descripción corta para el selector" },
];
```

En `server.py`, añade el mismo `id` al conjunto que sanea la configuración:

```python
MODES = {"cover", "karaoke", "visualizer", "cinematic", "minimal", "stats", "nuevo"}
```

Si falta en el servidor, `POST/PUT /api/config` guardará `cover` y el modo no
sobrevivirá a una recarga. El orden del array de `app.js` define los atajos
numéricos (`1`–`9`) y el selector; el `id` no debe renombrarse sin migrar la
configuración.

### 2. Añadir estilos en `web/style.css`

`applyConfig()` hace `app.dataset.mode = config.mode`; el modo se activa con
selectores de atributo:

```css
.app[data-mode="nuevo"] .stage {
  grid-template-columns: minmax(0, 1fr);
}

.app[data-mode="nuevo"] .lyrics-panel {
  display: none;
}
```

Parte del layout base (`.app`, `.stage`, `.track-panel`, `.lyrics-panel`,
`.bottom`) y sobrescribe solo lo necesario. Añade reglas responsive en los
`@media` del final si el modo debe comportarse distinto en pantallas pequeñas.
El modo `stats` es el ejemplo completo: tiene reglas propias y oculta pista,
letra y barra inferior.

### 3. Añadir DOM y lógica de modo si hace falta

- **DOM nuevo:** añade el elemento dentro de `.app` en `web/index.html` con un
  `id` y recógelo con `document.querySelector` en `app.js`. El panel
  `#stats-panel` es el patrón: existe siempre y se muestra u oculta.
- **Visibilidad:** en `applyConfig()` está el interruptor real. Para un panel
  nuevo, añade algo como `nuevoPanel.hidden = config.mode !== "nuevo";`. Si el
  modo necesita cargar datos, llama ahí a su función (como `loadStats()`).
- **Lógica:** lee `snapshot` o `analysis` dentro de `render()`/`animate()`, o
  añade una función que se invoque desde `applyConfig()`. Evita duplicar el
  polling: ya hay un único `GET /api/state` cada 180 ms.

### 4. Añadir un ajuste (si el modo lo necesita)

En `app.js`: declara el valor en `DEFAULT_CONFIG`, valídalo en `loadConfig()`,
refléjalo en `applyConfig()` y guárdalo en su listener con `saveConfig()`. En
`server.py`: añade la misma clave a `DEFAULT_CONFIG` y su validación/recorte a
`_sanitize_config()`; si no, el servidor la descartará al guardar. Para datos
por canción, sigue el patrón de `offsets` (mapa con límite de 500 entradas y
valores entre −2000 y 2000 ms).

### 5. Endpoint nuevo (solo si el modo lo requiere)

Añade la ruta en `Handler.do_GET` **después** de `_require_token(parsed)`, para
que herede la autenticación. Documenta su contrato en `docs/PROTOCOL.md` y
añade una prueba en `tests/test_server.py`. Si lee historial, reutiliza
`stats.py` y el patrón de `STATS_LOCK`.

### 6. Comprobar

1. Sube el `?v=10` de `web/index.html` (líneas del `<link>` y del `<script>`) si
   editas `app.js` o `style.css`.
2. Recarga sin caché (`Ctrl+Shift+R`) en `http://127.0.0.1:47621`.
3. Prueba `http://127.0.0.1:47621/?mode=nuevo` (no cambia el guardado).
4. Cambia con el selector, con Ajustes y con la tecla numérica; recarga y
   comprueba que el servidor conserva el modo.
5. Revisa 1280×800 y, si aplica, 800×480.
6. Ejecuta las pruebas:

   ```sh
   python3 -m unittest discover -s tests
   ```

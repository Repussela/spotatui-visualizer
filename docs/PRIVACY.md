# Privacidad — Spotatui Visualizer

Resumen: el visualizer escucha **solo** en `127.0.0.1`, no captura ni reproduce
audio y no tiene cuentas, telemetría ni analítica. Lo único que sale del equipo
son las consultas necesarias para portada, letras y preview de tempo. Además,
esta versión **lee el historial local de Spotatui** para el modo Estadísticas y
guarda un índice SQLite de esas escuchas en la caché.

## Datos que se guardan en el equipo

| Dato | Dónde | Qué contiene | Cuánto dura | Cómo borrarlo |
|---|---|---|---|---|
| Token local | `~/.cache/spotatui-visualizer/token` | Secreto compartido por la página y el plugin; permisos `0600` | Hasta borrarlo; se regenera al arrancar | Borrar el archivo (y reiniciar el servidor) |
| Configuración | `~/.config/spotatui-visualizer/config.json` y una copia en `localStorage` | `mode`, `lyricLines`, `showLyrics`, `effects`, `intensity`, `offsetMs`, `tempo`, `externalLyrics`, `lyricsSource`, `translateTarget`, `fontFamily`, `fontScale`, `flowVideo` y `offsets` (desfase por canción, con URI/título como clave) | Persistente | Borrar el archivo y el `localStorage` |
| Caché de vídeos | `~/.cache/spotatui-visualizer/videos.json` | Consulta `artista título lyrics` y los identificadores/portadas de los candidatos de YouTube | 30 días los aciertos; 1 hora los fallos | Borrar el archivo |
| Caché de traducciones | `~/.cache/spotatui-visualizer/translations.json` | Texto de las líneas de letra y su traducción/romanización, indexado por un hash | 180 días | Borrar el archivo |
| Caché de relacionados | `~/.cache/spotatui-visualizer/related.json` | Nombres de artistas y fotos devueltas por Deezer | 30 días | Borrar el archivo |
| Caché de análisis | `~/.cache/spotatui-visualizer/analysis.json` | Claves `artista\|título\|segundos` normalizados (texto plano) y valores numéricos: BPM, confianza, energía, brillo, tonalidad, `analyzed_at`, `source` | 30 días; máximo 500 entradas | Borrar el archivo |
| Índice de estadísticas | `~/.cache/spotatui-visualizer/stats.sqlite` (+ `-wal`/`-shm`) | Copia indexada del historial: títulos, artistas, álbumes, URIs, timestamps, duración escuchada, tipo de elemento, contexto y fuente | Persistente; crece con el historial | Borrar `stats.sqlite*` |
| Historial de Spotatui | `~/.local/state/spotatui/history/listens.jsonl` | Lo escribe Spotatui, no este proyecto. Aquí solo se **lee** | Según Spotatui | Gestionarlo desde Spotatui o borrarlo a mano |
| Estado de reproducción | Memoria de `server.py` | Pista actual, progreso, duración y letra completa | Hasta el siguiente POST; se pierde al reiniciar | Reiniciar `server.py` |
| Caché de portadas | Memoria de `server.py` | Bytes de hasta 32 imágenes y su tipo MIME | 1 h por imagen; se pierde al reiniciar | Reiniciar `server.py` |
| Letra en memoria | Plugin y `server.py` | Líneas y tiempos de la canción actual | Hasta cambiar de pista o reiniciar | Cambiar de pista o reiniciar |
| Perfil de Chrome | `~/.cache/spotatui-visualizer/chrome` | Perfil dedicado de Chrome (`--user-data-dir`): configuración, `localStorage`, caché, cookies y metadatos que Chrome decida escribir | Hasta borrar la carpeta | Cerrar Chrome y borrar la carpeta |
| Preview temporal | Directorio temporal del sistema (normalmente `/tmp`) | Audio del preview de 30 s en un archivo `.m4a` | Se borra en el bloque `finally` tras decodificar; solo queda si el proceso muere de forma abrupta | Borrar el archivo temporal si quedó |

Notas:

- Los paths usan `XDG_CONFIG_HOME`, `XDG_CACHE_HOME` y `XDG_STATE_HOME` cuando
  son rutas absolutas; si no, se usan `~/.config`, `~/.cache` y
  `~/.local/state`. El token se crea con `0600`; la configuración, el análisis y
  la base de datos usan los permisos por defecto del sistema (sin `chmod`
  restrictivo). En un equipo multiusuario pueden ser legibles por otros
  usuarios locales.
- La configuración del servidor se crea en la primera carga de la página si no
  existía: `loadServerConfig()` envía la copia local con `PUT /api/config`.
- `stats.sqlite` **no** existe hasta que se pide `/api/stats` (por ejemplo, al
  abrir el modo Estadísticas). A partir de ahí guarda una copia de los metadatos
  de escucha, no solo agregados anónimos.
- El servidor silencia su log de acceso (`log_message` no escribe nada), así que
  no deja un historial de peticiones con títulos ni letras. El plugin solo
  registra un aviso genérico («local page is not running») como máximo una vez
  por minuto.

### Qué se lee del historial de Spotatui

`stats.py` lee `listens.jsonl` y usa, cuando están presentes, estos campos:
`started_at`, `ended_at`, `listened_ms`, `duration_ms`, `qualified`, `title`,
`album`, `item_uri`, `item_kind`, `artists`, `item_id`, `context_uri` y
`source`. Con ellos rellena las tablas `listens`, `listen_artists`, `artists` y
`sources` de SQLite.

El índice guarda títulos, artistas y álbumes en texto plano, las URIs de la
pista y del contexto, la fuente, el tipo (`track`/`episode`), los timestamps UTC
y los buckets locales de fecha, hora y día de la semana. No guarda el audio ni
el contenido de la letra. El archivo original de Spotatui no se modifica.

## Consultas que salen a internet

| Destino | La inicia | Qué se envía exactamente | Cuándo | ¿Se puede evitar desde la UI? |
|---|---|---|---|---|
| `itunes.apple.com` (iTunes Search API) | `analysis.py`, dentro del servidor, vía `netguard` | `GET /search?term=<artista> <título>&entity=song&limit=10&country=US`; término URL-encoded. Cabeceras `User-Agent: SpotatuiVisualizer/2` y `Accept: */*`. No se envía duración, álbum, historial ni token. | Al pedir `/api/analysis` para una pista nueva | **No.** El interruptor de tempo no detiene esta consulta en el código actual |
| Preview `*.apple.com` | `analysis.py`, dentro del servidor, vía `netguard` | `GET` de la URL de preview devuelta por iTunes, con `User-Agent: SpotatuiVisualizer/2` y `Accept: */*`. La URL la elige Apple y puede contener identificadores del preview. | Tras encontrar una coincidencia en iTunes | **No** desde la UI |
| Host de la portada (p. ej. CDN de Spotify) | El servidor, para la paleta, y el navegador, para el `<img>` | El servidor hace `GET <cover_url>` con `User-Agent: SpotatuiVisualizer/2` y `Accept: */*`. El navegador carga la misma URL directamente con sus cabeceras habituales (puede incluir `Referer` y cookies del perfil para ese dominio). | La primera vez que aparece una URL de portada; después se sirve de la caché del servidor/navegador (1 h). La página reintenta la petición local en cada render. | **No** hay interruptor; se evita bloqueando el host o sin red |
| `itunes.apple.com` (iTunes Search API, carátulas) | `art.py`, dentro del servidor, vía `netguard` | `GET /search?term=<artista> <título o álbum>&entity=song|album&limit=8&country=US`. Solo nombres; no se envía historial, duración, token ni identificadores de Spotatui. | Al pedir una carátula que no está en caché (`/api/art`) | **No** hay interruptor; se evita bloqueando el host o sin red |
| `api.deezer.com` (Deezer, fotos y relacionados) | `art.py` y `related.py`, dentro del servidor, vía `netguard` | `GET /search/artist`, `/search/track`, `/search/album` y `/artist/<id>/related` con el nombre del artista, título o álbum. No se envía historial, token ni posición de reproducción. | Al resolver una foto/carátula ausente o al abrir Descubrir para artistas no cacheados | **No** hay interruptor; se evita bloqueando el host o sin red |
| CDN de carátulas (`*.mzstatic.com`, `*.dzcdn.net`, imágenes de playlists) | El navegador | `GET` de la imagen tras el `302` de `/api/art`, con `referrerPolicy="no-referrer"`, sin cookies de este proyecto. | Al mostrar una carátula que no está en la caché del navegador | **No** desde la UI |
| `lrclib.net` (búsqueda de respaldo) | `lyrics.py`, dentro del servidor, vía `netguard` | `GET /api/search` con artista, título, álbum y duración cuando el plugin no encontró letra. | Al pulsar una pista sin letra y con fuentes externas activas | Sí: **Buscar letras externas** en Ajustes |
| `music.163.com` (NetEase) | `lyrics.py`, dentro del servidor, vía `netguard` | Búsqueda y letra por identificador con artista/título; cabeceras de navegador y `Referer` de NetEase. | Tras fallar LRCLIB y si las fuentes externas están activas | Sí: **Buscar letras externas** |
| `genius.com` (Genius, no oficial) | `lyrics.py`, dentro del servidor, vía `netguard` | Búsqueda de la canción y descarga de su página para extraer el texto. Solo artista/título; no se envía historial ni token. | Tras fallar las fuentes con tiempos y si las fuentes externas están activas | Sí: **Buscar letras externas** |
| `translate.googleapis.com` (Google Translate, no oficial) | `translate.py`, dentro del servidor, vía `netguard` | `GET translate_a/single` con las líneas de la letra visible y el idioma destino. No se envía historial ni token. | Al abrir los modos Traducción o Flow, al cambiar de idioma o al pulsar el botón de la cabecera | Sí: no entres a esos modos ni pulses el botón |
| `www.youtube.com` (búsqueda) y `youtube-nocookie.com` (reproductor) | `video.py` en el servidor y un `<iframe>` en la página | `GET /results?search_query=<artista> <título> lyrics`; el iframe carga el vídeo elegido en modo silenciado (`mute=1`). Solo viajan artista y título; no se envía historial, token ni posición. | Al entrar en Flow con «Vídeo» activo y al cambiar de canción | Sí: botón **Vídeo** de Flow o **Vídeo en Flow** en Ajustes |
| `api.deezer.com` (relacionados del mapa) | `related.py`, dentro del servidor, vía `netguard` | Búsqueda del artista y `/artist/<id>/related`; solo nombres y el top del periodo. | Al cargar el mapa y después de pintar el grafo local | Sí: bloqueando Deezer; el mapa local sigue funcionando |
| `api.lyrics.ovh` | `lyrics.py`, dentro del servidor, vía `netguard` | `GET /v1/<artista>/<título>`; solo esos dos nombres. | Último recurso de la cadena y si las fuentes externas están activas | Sí: **Buscar letras externas** |
| `lrclib.net` | El plugin, a través de `spotatui.http_get` | `GET /api/get?artist_name=<primer artista>&track_name=<título>`, ambos URL-encoded. El plugin no añade álbum, duración, letra ni credenciales; las cabeceras adicionales las decide Spotatui. | Solo si Spotatui no devuelve letra para la pista | **No** hay interruptor; ocultar la letra no detiene la consulta |
| API de búsqueda de Spotatui/Spotify | El plugin, mediante `spotatui.get_search_results` | Consulta de búsqueda formada por `título + artistas`. La ejecuta Spotatui con su sesión; este repositorio no controla cabeceras ni parámetros internos. | Solo para pistas de Spotify sin `image_url`, para resolver la portada | **No** desde esta UI |
| Proveedor de letras de Spotatui | `spotatui.get_lyrics()` | Definido por Spotatui, no por este repositorio. Puede implicar una consulta a su proveedor de letras. | En cada cambio de pista | Se rige por la configuración de Spotatui, no por este proyecto |

`netguard` no sigue redirecciones, solo acepta `200`, comprueba que la IP
conectada sea pública y limita el tamaño de la respuesta. Como cualquier
cliente HTTP, el sistema también resuelve DNS para esos hosts. El historial
**no** se envía como archivo ni base de datos: las consultas de carátulas y
artistas parecidos mandan nombres concretos de artista, título o álbum, nunca
el listado completo, la posición de reproducción ni el token.

**Carátulas y artistas parecidos.** Al abrir Estadísticas o Descubrir, el
navegador pide `/api/art` para las imágenes que faltan; el servidor consulta
iTunes y, si no hay coincidencia, Deezer. Descubrir pide además
`/api/insights/related`, que busca el top de artistas del periodo y consulta
Deezer para obtener parecidos. Solo viajan los nombres necesarios; la caché
mensual evita repetir consultas y los fallos de red no se almacenan.

**Reproductor.** Los controles viajan solo por loopback: la página llama a
`POST /api/command`, el servidor guarda la orden en memoria y el plugin la lee
en su siguiente `POST /api/state`. No se envía nada a Spotify por un canal
nuevo: el plugin ejecuta las acciones de Spotatui sobre el dispositivo elegido.
La cola, el disco actual y la lista de dispositivos se piden con
`get_queue`/`get_saved_albums`/`get_devices` y se publican en `POST /api/player`,
también en loopback. Al elegir otro dispositivo, la orden `transfer` ejecuta
`spotatui.transfer_playback` con su identificador; no se cambia el dispositivo
guardado en Spotatui.

**Importación del historial.** Los archivos se envían por loopback a
`POST /api/import/upload`, se guardan temporalmente en
`~/.cache/spotatui-visualizer/imports/<sesión>/` y se borran al confirmar,
cancelar o a las 24 horas. El servidor extrae los JSON del ZIP en memoria y
guarda las escuchas en la misma base SQLite local que el historial de Spotatui.
No se envía nada a Spotify ni a otro servicio. La traducción se guarda en
`~/.cache/spotatui-visualizer/translations.json` para no repetir peticiones.

### Detalle por flujo

**Tempo y energía.** La página pide al servidor local
`/api/analysis?artist=…&title=…&duration_ms=…`. El servidor consulta iTunes con
el artista y el título, elige la mejor coincidencia (título 60 %, artista 40 %,
duración a menos de 20 s), descarga el preview público y lo analiza con
`ffmpeg`. No se sube audio: el audio se **descarga**, no se captura ni se
transmite. El preview se descarta tras el análisis; solo quedan los números en
la caché.

**Portada.** Hay dos caminos:

1. La etiqueta `<img>` de la página carga `track.cover_url` directamente desde
   el host externo. Ese host ve la IP del equipo y las cabeceras del navegador.
2. Para extraer la paleta, la página pide la misma URL a `/api/cover`. El
   servidor la descarga y la devuelve; el canvas local lee los píxeles. El host
   ve la IP del equipo, el `User-Agent` del servidor y `Accept: */*`. El
   servidor rechaza conexiones cuya IP final no sea pública y solo acepta
   `image/*`, pero **no** puede evitar que el host externo sepa que alguien
   pidió la imagen.

**Letras.** El plugin pide primero la letra a Spotatui. Si no hay resultado,
consulta LRCLIB enviando **solo** el primer artista y el título. La letra
recibida se queda en memoria y viaja al servidor local dentro de
`/api/state`; no se envía a ningún servicio. Si la fuente es LRCLIB, la página
muestra `· LRCLIB`; si es Spotatui, `· SPOTATUI`.

**Búsqueda de portada.** Para pistas de Spotify, el snapshot de reproducción
puede no traer `image_url`. En ese caso el plugin busca `título + artistas` con
`spotatui.get_search_results` y toma la imagen del resultado cuyo `id` coincide.
Esa búsqueda la hace Spotatui/Spotify, no el servidor Python. El servidor solo
recibe la URL final.

**Estadísticas.** El modo `stats` pide `/api/stats` al servidor local. El
servidor lee el historial local, actualiza SQLite y devuelve agregados y
rankings. Todo ocurre en el equipo; no hay subida a ningún servicio.

## Cómo desactivarlo

### Tempo / BPM

- **Ajustes → «Seguir el tempo (BPM)»** desactiva que el BPM marque el pulso y
  la velocidad de la escena (`config.tempo` solo se consulta para decidir el
  `beat` de `animate()`).
- **No detiene la consulta a iTunes ni la petición a `/api/analysis`.** En el
  código actual `showTrack()` llama a `requestAnalysis()` siempre que hay pista,
  y `updateMeta()` sigue mostrando el BPM y la tonalidad si el análisis llegó.
  Es una diferencia conocida respecto al README.
- Para impedir de verdad esa red en esta versión: bloquear
  `itunes.apple.com` y `*.apple.com` en el firewall/DNS, ejecutar sin red, o
  modificar `app.js` para no llamar a `requestAnalysis()` cuando
  `config.tempo` sea `false`. La UI, por sí sola, no lo hace.
- Si el análisis ya está en caché, no se repite la consulta externa para esa
  pista, pero los datos siguen en `analysis.json`.

### Letras

- **«Mostrar letra» / tecla `L`** solo oculta el panel. El plugin sigue
  llamando a `spotatui.get_lyrics()` y, si falla, a LRCLIB en cada cambio de
  pista.
- Para detener la consulta a LRCLIB: bloquear `lrclib.net`, o quitar/desactivar
  el plugin en Spotatui (lo que también detiene todo el estado). La consulta
  propia de Spotatui a su proveedor de letras se controla en Spotatui, si su
  configuración lo permite.
- No hay un interruptor «no buscar letras» en esta aplicación.

### Estadísticas / historial

- No hay un interruptor de privacidad para el historial. El servidor **no** lo
  lee al arrancar; solo lo hace cuando alguien pide `/api/stats`, lo que ocurre
  al abrir el modo Estadísticas y cada 60 s mientras permanece activo.
- Para no indexarlo: cambia a otro modo (y guarda la configuración) y no llames
  a `/api/stats`. Si el modo `stats` está guardado en el servidor, se cargará al
  iniciar la página; cámbialo primero.
- Para borrar lo ya indexado: elimina `stats.sqlite`, `stats.sqlite-wal` y
  `stats.sqlite-shm`; el historial original de Spotatui no se toca. Si vuelves a
  abrir Estadísticas, se reconstruirá desde `listens.jsonl`.
- La única forma de que el índice no se cree es no invocar el endpoint; no hay
  un flag de configuración para desactivarlo.

### Portada

- No hay interruptor. Sin red, la etiqueta `<img>` falla y `/api/cover`
  devuelve `404`; la página usa la paleta de respaldo derivada de la pista.
- Para evitar también la búsqueda de portada que hace el plugin en Spotify,
  hay que desactivar el plugin o bloquear esa búsqueda en Spotatui.

### Todo el tráfico saliente

- Desconectar la red o aplicar un firewall de salida. El puente local sigue
  funcionando: la página muestra pista, progreso, estadísticas locales y la
  letra que ya tenga el plugin; la paleta cae al respaldo. El análisis devolverá
  `404` salvo que ya esté en caché, y las letras nuevas pueden faltar.
- **Detener el servidor no detiene al plugin.** `Ctrl+C` en `run.sh` cierra el
  servidor (y normalmente la ventana de Chrome lanzada por el script), pero el
  plugin sigue dentro de Spotatui y seguirá haciendo sus consultas de
  letra/portada al cambiar de pista; solo dejará de llegar su estado al
  servidor. Para parar también eso, quita o desactiva el plugin en Spotatui.

### Borrar datos

```sh
# Token local (se regenera al arrancar el servidor)
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/spotatui-visualizer/token"

# Caché de análisis
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/spotatui-visualizer/analysis.json"

# Índice de estadísticas y sus archivos WAL/SHM
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/spotatui-visualizer/stats.sqlite"*

# Configuración del servidor
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/spotatui-visualizer/config.json"

# Perfil de Chrome: configuración local, caché y almacenamiento del sitio
# (cierra antes la ventana del visualizer)
rm -rf "${XDG_CACHE_HOME:-$HOME/.cache}/spotatui-visualizer/chrome"
```

`./uninstall.sh --purge-cache` borra `~/.cache/spotatui-visualizer` (token,
análisis, SQLite y perfil de Chrome), pero **no** borra
`~/.config/spotatui-visualizer/config.json`; elimínalo a mano si quieres borrar
también la configuración. El plugin solo se elimina si se confirma o si no se
usa `--keep-plugin`.

Reiniciar `server.py` borra el estado y la caché de portadas en memoria.
Reiniciar Spotatui borra la letra y la portada que el plugin tenga en memoria.
El preview temporal se elimina solo; si el proceso murió de forma abrupta,
puede quedar un `.m4a` en el directorio temporal del sistema.

## Loopback, token y alcance local

- `server.py` hace `ThreadingHTTPServer(("127.0.0.1", puerto))`: escucha **solo**
  en la interfaz de loopback. No es accesible desde la LAN ni desde otra
  máquina.
- El plugin tiene la URL `http://127.0.0.1:47621/api/state` fija y lee el token
  del archivo local. La página recibe el token inyectado en el HTML.
- **No hay TLS** en el puerto local, porque el tráfico no sale del equipo. En
  un equipo multiusuario, cualquier proceso local puede conectarse a
  `127.0.0.1:47621`.
- El token **no es una frontera entre procesos locales**: `/`, `/app.js` y
  `/style.css` se sirven sin autenticación, y `/` contiene el token inyectado.
  Cualquier proceso local puede obtenerlo y llamar a la API. El token sirve
  sobre todo para que una página web remota no pueda leer o escribir la API sin
  conocerlo. `/api/health` y `/api/version` también son públicos.
- El token se acepta como cabecera `X-Visualizer-Token` o como `?t=` en
  cualquier ruta autorizada. Evita compartir URLs con `t=`: pueden quedar en
  historiales o registros.
- Las estadísticas no añaden una protección extra: cualquier proceso local con
  el token puede pedir `/api/stats` y leer los agregados del historial.

## Terceros

Las consultas anteriores llegan a servicios ajenos:

- **Apple/iTunes** para la búsqueda y el preview.
- **LRCLIB** para la letra de respaldo.
- **YouTube** para la búsqueda y el vídeo silenciado de Flow.
- **Deezer** para artistas relacionados.
- **Spotify** (a través de Spotatui) para reproducción, búsqueda y portada.
- El **CDN de la portada** que corresponda a la URL recibida.

Sus políticas de privacidad y retención se aplican a esas peticiones. Este
proyecto no controla qué guardan ni durante cuánto tiempo. Chrome/Chromium
también puede hacer conexiones propias (actualizaciones, Safe Browsing, etc.)
ajenas a esta aplicación.

## Lo que este proyecto no hace

- No captura, graba ni reproduce audio. El vídeo de Flow se incrusta silenciado
  y sin controles; la aplicación no descarga ni reproduce su audio.
- No envía el historial ni las estadísticas a ningún servicio externo; solo los
  lee y los indexa en el equipo.
- No envía la letra a LRCLIB ni a ningún otro servicio: solo artista y título.
- No envía el historial, la posición de reproducción ni la duración a iTunes;
  la búsqueda solo lleva el artista y el título como datos de la pista, además
  de parámetros fijos (`entity`, `limit`, `country`).
- No tiene cuentas, telemetría, analítica, anuncios ni cookies propias. El
  servidor no emite `Set-Cookie`.
- No lee ni transmite tokens de Spotify. Las llamadas a Spotatui las hace
  Spotatui con su propia sesión.

## Diferencias conocidas con el README

El `README.md` afirma que desactivar «Seguir el tempo» evita la consulta a
iTunes. En el código actual **no** es así: el análisis se pide igualmente al
cambiar de pista y el BPM se sigue mostrando; el interruptor solo afecta al
pulso. Del mismo modo, «Mostrar letra» solo oculta el panel: no impide que el
plugin busque la letra. Este documento refleja el comportamiento real del
código.
